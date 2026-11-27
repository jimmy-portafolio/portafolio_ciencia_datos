"""K-means.

Idea en una frase
-----------------
Busca *k* centros y asigna cada observación al centro más cercano, moviendo los centros
hasta que dejan de cambiar.

Matemática
----------
Minimiza la **inercia**: ``Σ_i || x_i − μ_c(i) ||²`` (suma de distancias euclídeas al
cuadrado de cada punto al centro de su grupo). Alterna dos pasos: (1) asignar cada punto
al centro más cercano, (2) recalcular cada centro como la media de sus puntos.

Cuándo sirve / cuándo no
------------------------
Sirve con grupos de forma más o menos esférica y tamaño parecido. No detecta formas
alargadas ni ruido, y exige indicar *k*. Usa distancias: necesita variables numéricas en una
escala comparable (por eso el perfil escala con `standard` y codifica las categóricas con One-Hot).

Datos nuevos: sí (`predict`, `transform`).
"""

from __future__ import annotations

from src.algorithms.base import Capabilities, ClusteringAlgorithm, PreparedData


class KMeansClustering(ClusteringAlgorithm):
    name = "kmeans"
    cost_name = "inercia"
    capabilities = Capabilities(
        has_predict=True, has_transform=True, only_fit_predict=False, needs_refit=False, reusable=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada. Una categoría no vista "
                     "queda con todas sus columnas One-Hot en 0 (handle_unknown=ignore). Los centros no se "
                     "actualizan: si cambia la población, conviene reajustar."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.cluster import KMeans
        model = KMeans(**params).fit(prepared.X)
        extra = {"cost": float(model.inertia_), "cost_name": self.cost_name, "n_iter": int(model.n_iter_)}
        return model, model.labels_, extra, []

    @classmethod
    def predict_prepared(cls, model, prepared_new):
        return model.predict(prepared_new)

    def evaluation_space(self, prepared, result, max_gb=None):
        return self.matrix_space(prepared, "euclidean")

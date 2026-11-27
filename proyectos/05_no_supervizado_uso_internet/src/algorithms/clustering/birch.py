"""BIRCH: agrupamiento incremental para datasets grandes.

Idea en una frase
-----------------
Recorre los datos una vez y los resume en un árbol de pequeños "subgrupos" (resúmenes de media y tamaño);
después agrupa esos subgrupos en *k* grupos finales con otro algoritmo (por defecto, jerárquico).

Parámetros clave
----------------
- ``threshold``: radio máximo de un subgrupo (más pequeño = más subgrupos, más detalle).
- ``branching_factor``: máximo de subgrupos por nodo del árbol.
- ``n_clusters``: grupos finales (``null`` = se devuelven los subgrupos tal cual).

Cuándo sirve
------------
Con muchísimas filas (memoria acotada, admite `partial_fit`). Es sensible a la escala y asume grupos
aproximadamente esféricos. Datos nuevos: sí (`predict`).
"""

from __future__ import annotations

from src.algorithms.base import Capabilities, ClusteringAlgorithm, PreparedData


class BirchClustering(ClusteringAlgorithm):
    name = "birch"
    capabilities = Capabilities(
        has_predict=True, has_transform=True, only_fit_predict=False, needs_refit=False, reusable=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada. Puede seguir aprendiendo con "
                     "partial_fit, pero la plantilla no lo hace automáticamente."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.cluster import Birch
        model = Birch(**params).fit(prepared.X)
        extra = {"n_subclusters": int(len(model.subcluster_centers_))}
        warnings = []
        if params.get("n_clusters") is None:
            warnings.append("n_clusters=null: las etiquetas son los subgrupos de BIRCH, no un número elegido de grupos.")
        return model, model.labels_, extra, warnings

    @classmethod
    def predict_prepared(cls, model, prepared_new):
        return model.predict(prepared_new)

    def evaluation_space(self, prepared, result, max_gb=None):
        return self.matrix_space(prepared, "euclidean")

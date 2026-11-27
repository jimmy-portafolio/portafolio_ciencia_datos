"""K-Modes (biblioteca opcional `kmodes`) — solo variables categóricas.

Idea en una frase
-----------------
Como K-means pero para categorías: el "centro" de cada grupo es su **moda** (la categoría más
frecuente de cada variable) y la distancia es el número de variables en que dos observaciones difieren.

Matemática
----------
``d(a, b) = nº de variables j con a_j ≠ b_j``  (disimilitud de coincidencias).
Minimiza la suma de ``d`` entre cada observación y la moda de su grupo.

Diferencia con K-Prototypes
---------------------------
K-Modes ignora las variables numéricas (el perfil de preparación las excluye). Si tus datos tienen
numéricas relevantes, K-Prototypes las aprovecha; K-Modes solo tiene sentido con datasets (casi) 100 %
categóricos. Las ordinales se tratan como categorías, perdiendo su orden.

Datos nuevos: sí (`predict`).
"""

from __future__ import annotations

from src.algorithms.base import Capabilities, ClusteringAlgorithm, EvaluationSpace, PreparedData
from src.algorithms.distances import matching_dissimilarity_matrix


def _cao_warning(params: dict) -> list[str]:
    """kmodes fuerza n_init=1 con init='Cao' (lo hace su constructor): se avisa para no aparentar repeticiones."""
    if params.get("init") == "Cao" and params.get("n_init", 1) > 1:
        return ["init='Cao' es determinista y kmodes ejecuta UNA sola repetición aunque n_init sea mayor. "
                "Para varias repeticiones con distintos inicios usa init: Huang o random."]
    return []


class KModesClustering(ClusteringAlgorithm):
    name = "kmodes"
    cost_name = "coste de K-Modes"
    capabilities = Capabilities(
        has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
        limitations=("Los datos nuevos deben tener las mismas columnas categóricas. Una categoría no vista "
                     "cuenta como distinta de todas las modas."))

    def _fit(self, prepared: PreparedData, params: dict):
        from kmodes.kmodes import KModes
        model = KModes(**params)
        labels = model.fit_predict(prepared.X.X)
        extra = {"cost": float(model.cost_), "cost_name": self.cost_name, "n_iter": int(model.n_iter_)}
        return model, labels, extra, _cao_warning(params)

    @classmethod
    def predict_prepared(cls, model, prepared_new):
        return model.predict(prepared_new.X)

    def evaluation_space(self, prepared, result, max_gb: float | None = None) -> EvaluationSpace:
        d = matching_dissimilarity_matrix(prepared.X.X_categorical, max_gb)
        return EvaluationSpace(
            kind="precomputed", data=d, metric="precomputed", key="disimilitud_kmodes",
            description="disimilitud de K-Modes (número de variables categóricas distintas): la misma que el algoritmo minimiza",
            euclidean=False)

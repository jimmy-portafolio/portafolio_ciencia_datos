"""K-Prototypes (biblioteca opcional `kmodes`).

Idea en una frase
-----------------
Es K-means para datos MIXTOS: usa la media en las variables numéricas y la moda (la categoría
más frecuente) en las categóricas, con una sola medida de distancia para ambas.

Matemática
----------
``d(a, b) = Σ_numéricas (a_j − b_j)²  +  gamma × (nº de categóricas en que a y b difieren)``

Minimiza la suma de ``d`` entre cada observación y el "prototipo" (medias + modas) de su grupo.
`gamma` equilibra ambas partes (ver `adapters/kprototypes_adapter.py`).

Diferencia con K-means
----------------------
K-means necesita convertir las categorías en columnas 0/1 (One-Hot), lo que cambia las
distancias. K-Prototypes conserva las categorías originales y las compara directamente.

Datos nuevos: sí (`predict`). Una categoría no vista se compara como "distinta de todas".
"""

from __future__ import annotations

from src.algorithms.base import Capabilities, ClusteringAlgorithm, PreparedData
from src.algorithms.distances import kprototypes_dissimilarity_matrix
from src.algorithms.base import EvaluationSpace


def _cao_warning(params: dict) -> list[str]:
    """Con init='Cao' las repeticiones dan el mismo resultado (se comprobó con varias semillas)."""
    if params.get("init") == "Cao" and params.get("n_init", 1) > 1:
        return ["init='Cao' es una inicialización determinista: repetir con n_init mayor no cambia el resultado "
                "y solo consume tiempo. Para repeticiones con distintos inicios usa init: Huang o random."]
    return []


class KPrototypesClustering(ClusteringAlgorithm):
    name = "kprototypes"
    cost_name = "coste de K-Prototypes"
    capabilities = Capabilities(
        has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada (misma escala numérica). "
                     "Una categoría no vista cuenta como distinta de todos los prototipos. gamma queda fijo."))

    def forced_params(self, prepared: PreparedData) -> dict:
        source = "configurado en el YAML" if prepared.preparer.gamma_source_ == "configured" else \
            "estimado por la plantilla (0.5 × media de las desviaciones estándar de las numéricas escaladas)"
        return {"gamma": (prepared.preparer.gamma_, f"gamma {source}; es el mismo valor de la Fase 2")}

    def _fit(self, prepared: PreparedData, params: dict):
        from kmodes.kprototypes import KPrototypes
        data = prepared.X
        model = KPrototypes(**params)
        labels = model.fit_predict(data.X, categorical=data.categorical_indices)
        extra = {"cost": float(model.cost_), "cost_name": self.cost_name, "n_iter": int(model.n_iter_),
                 "gamma": float(model.gamma), "gamma_source": prepared.preparer.gamma_source_}
        return model, labels, extra, _cao_warning(params)

    @classmethod
    def predict_prepared(cls, model, prepared_new):
        return model.predict(prepared_new.X, categorical=prepared_new.categorical_indices)

    def evaluation_space(self, prepared, result, max_gb: float | None = None) -> EvaluationSpace:
        gamma = float(result.extra["gamma"])
        d = kprototypes_dissimilarity_matrix(prepared.X, gamma, max_gb)
        return EvaluationSpace(
            kind="precomputed", data=d, metric="precomputed", key="disimilitud_kprototypes",
            description=(f"disimilitud de K-Prototypes (Σ diferencias numéricas² + gamma={gamma:.4g} × "
                         "categóricas distintas): la misma que el algoritmo minimiza"),
            euclidean=False, squared_distances=True)

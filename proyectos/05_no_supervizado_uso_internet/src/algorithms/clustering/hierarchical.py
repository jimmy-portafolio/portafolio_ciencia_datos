"""Clustering jerárquico aglomerativo.

Idea en una frase
-----------------
Empieza con cada observación como un grupo y va uniendo los dos grupos más parecidos, una y otra
vez, hasta que queda uno solo; luego "corta" ese árbol (dendrograma) para obtener *k* grupos.

Matemática
----------
Cada unión usa un criterio de enlace (`linkage`):
- ``ward``: une los grupos cuya unión aumenta menos la varianza interna (exige distancia euclídea).
- ``average``: media de las distancias entre todos los pares de puntos de ambos grupos.
- ``complete``: la mayor distancia entre puntos de ambos grupos.
- ``single``: la menor distancia (tiende a formar cadenas).

Jerárquico vs particional (K-means)
-----------------------------------
- El jerárquico NO necesita fijar *k* antes: el dendrograma muestra la estructura a todos los niveles.
- Es determinista (sin semilla) pero no puede deshacer una unión ya hecha y necesita la matriz de
  distancias completa: memoria y tiempo crecen con n².
- No ofrece `predict`: para datos nuevos hay que volver a ejecutarlo.

Extra: se calcula la **correlación cofenética** (cuánto respeta el dendrograma las distancias originales;
cercana a 1 es mejor).
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, ClusteringAlgorithm, EvaluationSpace, PreparedData
from src.algorithms.distances import gower_distance_matrix

_SCIPY_METRIC = {"euclidean": "euclidean", "manhattan": "cityblock", "cosine": "cosine", "chebyshev": "chebyshev"}


def linkage_matrix_from_model(model) -> np.ndarray:
    """Matriz de enlace estilo SciPy (n-1 x 4) a partir de un AgglomerativeClustering con distancias."""
    n = len(model.labels_)
    counts = np.zeros(model.children_.shape[0])
    for i, (a, b) in enumerate(model.children_):
        counts[i] = sum(1 if child < n else counts[child - n] for child in (a, b))
    return np.column_stack([model.children_, model.distances_, counts]).astype(float)


class HierarchicalClustering(ClusteringAlgorithm):
    name = "hierarchical"
    cost_name = None
    capabilities = Capabilities(
        has_predict=False, has_transform=False, only_fit_predict=True, needs_refit=True, reusable=False,
        limitations=("Solo ofrece fit_predict: no puede asignar observaciones nuevas sin volver a ejecutar "
                     "todo el procedimiento (y los grupos pueden cambiar). El modelo guardado sirve para "
                     "documentar y reproducir, no para predecir."))

    def __init__(self, yaml_params, profile, seed):
        super().__init__(yaml_params, profile, seed)
        self.max_distance_gb: float | None = None

    @property
    def uses_gower(self) -> bool:
        return self.profile.distance == "gower"

    def forced_params(self, prepared):
        forced = {"compute_distances": (True, "se necesita para dibujar el dendrograma y calcular la correlación cofenética")}
        if self.uses_gower:
            forced["metric"] = ("precomputed", "con distance: gower la matriz de distancias se calcula antes del ajuste")
        return forced

    def _fit(self, prepared: PreparedData, params: dict):
        from scipy.cluster.hierarchy import cophenet
        from scipy.spatial.distance import pdist, squareform
        from sklearn.cluster import AgglomerativeClustering

        model = AgglomerativeClustering(**params)
        if self.uses_gower:
            self._distance_cache = gower_distance_matrix(prepared.X, self.max_distance_gb)
            model.fit(self._distance_cache)
            condensed = squareform(self._distance_cache, checks=False)
        else:
            dense = prepared.X.toarray() if hasattr(prepared.X, "toarray") else np.asarray(prepared.X)
            model.fit(dense)
            condensed = pdist(dense, metric=_SCIPY_METRIC[params.get("metric", "euclidean")])
        z = linkage_matrix_from_model(model)
        coph = float(cophenet(z, condensed)[0])
        extra = {"linkage_matrix": z, "cophenetic_correlation": coph,
                 "n_clusters_found": int(model.n_clusters_)}
        return model, model.labels_, extra, []

    def evaluation_space(self, prepared, result, max_gb: float | None = None) -> EvaluationSpace:
        if self.uses_gower:
            d = self._distance_cache if self._distance_cache is not None else gower_distance_matrix(prepared.X, max_gb)
            return EvaluationSpace(
                kind="precomputed", data=d, metric="precomputed", key="gower",
                description="distancia de Gower (variables numéricas por rango y categóricas por coincidencia)",
                euclidean=False)
        return self.matrix_space(prepared, result.params_used.get("metric", "euclidean"))

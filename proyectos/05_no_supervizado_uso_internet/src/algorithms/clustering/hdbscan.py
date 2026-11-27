"""HDBSCAN (implementación integrada en scikit-learn).

Idea en una frase
-----------------
Versión "jerárquica" de DBSCAN: construye una jerarquía de grupos densos con todos los radios posibles y
conserva los grupos más **estables**; lo demás es ruido (-1).

Diferencia con DBSCAN
---------------------
- No necesita `eps`: el parámetro principal es `min_cluster_size` (tamaño mínimo de un grupo).
- Encuentra grupos de densidades distintas.
- Entrega una "fuerza de pertenencia" (0 a 1) para cada observación (`probabilities_`); el ruido tiene 0.

Datos nuevos: la implementación de scikit-learn instalada NO tiene `predict` (se comprobó); solo fit_predict.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, ClusteringAlgorithm, PreparedData


class HDBSCANClustering(ClusteringAlgorithm):
    name = "hdbscan"
    supports_noise = True
    capabilities = Capabilities(
        has_predict=False, has_transform=False, only_fit_predict=True, needs_refit=True, reusable=False,
        limitations=("La implementación de scikit-learn solo ofrece fit_predict: no asigna observaciones nuevas. "
                     "Con datos nuevos hay que volver a ejecutarlo."))

    def forced_params(self, prepared):
        # scikit-learn avisa de que el valor por defecto de `copy` cambiará (1.10). Se fija para que el
        # resultado no dependa de la versión y para que el algoritmo nunca modifique la matriz preparada.
        return {"copy": (True, "evita modificar la matriz preparada y que el resultado dependa de la versión de scikit-learn")}

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.cluster import HDBSCAN
        model = HDBSCAN(**params).fit(prepared.X)
        labels = model.labels_
        extra = {"membership_strength": np.asarray(model.probabilities_, dtype=float),
                 "noise_pct": float(100.0 * np.mean(labels == -1))}
        warnings = []
        if (labels != -1).sum() == 0:
            warnings.append("Todas las observaciones quedaron como ruido: prueba un min_cluster_size menor.")
        return model, labels, extra, warnings

    def evaluation_space(self, prepared, result, max_gb=None):
        return self.matrix_space(prepared, result.params_used.get("metric", "euclidean"))

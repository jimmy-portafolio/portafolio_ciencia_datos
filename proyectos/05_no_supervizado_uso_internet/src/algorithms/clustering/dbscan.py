"""DBSCAN: agrupamiento por densidad.

Idea en una frase
-----------------
Un grupo es una zona densa de puntos separada de otras por zonas vacías; los puntos que no
pertenecen a ninguna zona densa son **ruido** (etiqueta -1).

Matemática
----------
Dos parámetros: ``eps`` (radio) y ``min_samples`` (mínimo de vecinos). Un punto es *núcleo* si tiene al
menos ``min_samples`` puntos (él incluido) a distancia ≤ ``eps``. Los grupos son las componentes
conexas de puntos núcleo, más los puntos "frontera" alcanzables desde ellos.

Cómo elegir `eps`
-----------------
La plantilla NO lo elige por ti. El gráfico **k-distance** (distancia de cada punto a su vecino número
`min_samples`, ordenada) ayuda: suele elegirse en el "codo" de la curva.

DBSCAN vs HDBSCAN
-----------------
DBSCAN usa UN solo `eps` para todos los grupos (le cuesta con densidades distintas). HDBSCAN prueba
todos los radios y no necesita `eps`.

Datos nuevos: no (solo fit_predict). Nota: con muchas columnas One-Hot las distancias se concentran y
`eps` es difícil de ajustar.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, ClusteringAlgorithm, PreparedData


class DBSCANClustering(ClusteringAlgorithm):
    name = "dbscan"
    supports_noise = True
    capabilities = Capabilities(
        has_predict=False, has_transform=False, only_fit_predict=True, needs_refit=True, reusable=False,
        limitations=("Solo ofrece fit_predict: no asigna observaciones nuevas. Con datos nuevos hay que volver a "
                     "ejecutarlo y los grupos (y el ruido) pueden cambiar."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.cluster import DBSCAN
        model = DBSCAN(**params).fit(prepared.X)
        labels = model.labels_
        extra = {"n_core_samples": int(len(model.core_sample_indices_)),
                 "noise_pct": float(100.0 * np.mean(labels == -1))}
        warnings = []
        if (labels != -1).sum() == 0:
            warnings.append("Todas las observaciones quedaron como ruido: eps es probablemente demasiado pequeño.")
        return model, labels, extra, warnings

    def evaluation_space(self, prepared, result, max_gb=None):
        return self.matrix_space(prepared, result.params_used.get("metric", "euclidean"))

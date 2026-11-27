"""Matrices de distancia para datos mixtos.

Se usan en tres lugares:

1. **Gower** — entrada del clustering jerárquico cuando configuras
   ``preparation.algorithms.<algoritmo>.distance: gower``.
2. **Disimilitud de K-Prototypes** — para calcular el Silhouette con la MISMA medida
   que el algoritmo minimiza (así la métrica es coherente con el método).
3. **Disimilitud de K-Modes** (coincidencias) — igual, para K-Modes.

Todas son matrices cuadradas n x n: ocupan ``n² × 8`` bytes. Antes de crearlas se
comprueba el límite ``validation.max_distance_matrix_gb``; si no cabe, la plantilla se
detiene en lugar de dejar el equipo sin memoria.

Distancia de Gower
------------------
Para dos observaciones *a* y *b* con *p* variables:

    d(a, b) = (1/p) × Σ_j  s_j(a, b)

- variable numérica (u ordinal como posición):  s_j = |a_j − b_j| / rango_j
  (rango_j = máximo − mínimo de esa variable en los datos de ajuste; queda en [0, 1]).
  Si la variable es constante (rango 0) aporta 0.
- variable categórica:  s_j = 0 si son iguales, 1 si son distintas.

Todas las variables pesan lo mismo (no se usan pesos en datos mixtos). El resultado está
en [0, 1]: 0 = idénticas, 1 = distintas en todas las variables.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import euclidean_distances

from src.preparation.adapters.kprototypes_adapter import MixedData
from src.preparation.errors import PreparationError

BYTES_PER_FLOAT = 8
GB = 1024 ** 3


def check_distance_matrix_memory(n_rows: int, max_gb: float, what: str = "La matriz de distancias") -> None:
    """Detiene si la matriz n x n no cabe en el límite configurado."""
    needed = n_rows ** 2 * BYTES_PER_FLOAT / GB
    if needed > max_gb:
        raise PreparationError(
            f"{what} ocuparía ≈{needed:.2f} GB (límite {max_gb} GB, validation.max_distance_matrix_gb). "
            "Reduce el número de filas, usa otro algoritmo o sube el límite si tu equipo tiene memoria.")


def _category_codes(column: np.ndarray) -> np.ndarray:
    """Convierte categorías (texto) en enteros solo para compararlas rápido; no tienen orden ni significado."""
    return pd.factorize(pd.Series(column.astype(str)))[0]


def gower_distance_matrix(data: MixedData, max_gb: float | None = None) -> np.ndarray:
    """Matriz de distancias de Gower (n x n, simétrica, diagonal 0) para datos mixtos."""
    n = len(data)
    if max_gb is not None:
        check_distance_matrix_memory(n, max_gb, "La matriz de distancias de Gower")
    n_num, n_cat = data.X_numeric.shape[1], data.X_categorical.shape[1]
    p = n_num + n_cat
    if p == 0:
        raise PreparationError("No hay variables para calcular la distancia de Gower.")
    total = np.zeros((n, n), dtype=np.float64)
    work = np.empty((n, n), dtype=np.float64)
    for j in range(n_num):
        col = data.X_numeric[:, j].astype(np.float64)
        value_range = float(col.max() - col.min())
        if value_range == 0.0:
            continue                                   # variable constante: no aporta
        np.subtract.outer(col, col, out=work)
        np.abs(work, out=work)
        work /= value_range
        total += work
    for j in range(n_cat):
        codes = _category_codes(data.X_categorical[:, j])
        total += (codes[:, None] != codes[None, :])
    total /= p
    np.fill_diagonal(total, 0.0)
    return total


def kprototypes_dissimilarity_matrix(data: MixedData, gamma: float, max_gb: float | None = None) -> np.ndarray:
    """Disimilitud de K-Prototypes entre todos los pares de observaciones (n x n).

    ``d(a, b) = Σ (a_num − b_num)² + gamma × (número de categóricas distintas)``

    Es la medida que `kmodes` minimiza (se comprobó que reproduce su `cost_` exactamente).
    Contiene distancias AL CUADRADO en la parte numérica, por eso no cumple la desigualdad
    triangular: sirve para el Silhouette (que solo necesita disimilitudes) pero no es una métrica.
    """
    n = len(data)
    if max_gb is not None:
        check_distance_matrix_memory(n, max_gb, "La matriz de disimilitudes de K-Prototypes")
    total = np.zeros((n, n), dtype=np.float64)
    if data.X_numeric.shape[1]:
        total += euclidean_distances(data.X_numeric.astype(np.float64), squared=True)
    total += gamma * matching_dissimilarity_matrix(data.X_categorical, max_gb=None)
    np.fill_diagonal(total, 0.0)
    return total


def matching_dissimilarity_matrix(x_categorical: np.ndarray, max_gb: float | None = None) -> np.ndarray:
    """Número de variables categóricas en que difieren dos observaciones (n x n).

    Es la disimilitud de K-Modes ("matching" o distancia de Hamming sin normalizar).
    """
    n = x_categorical.shape[0]
    if max_gb is not None:
        check_distance_matrix_memory(n, max_gb, "La matriz de disimilitudes de K-Modes")
    total = np.zeros((n, n), dtype=np.float64)
    for j in range(x_categorical.shape[1]):
        codes = _category_codes(x_categorical[:, j])
        total += (codes[:, None] != codes[None, :])
    return total

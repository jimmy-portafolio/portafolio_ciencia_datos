"""Proyección a 2 dimensiones SOLO para dibujar.

La proyección es una ayuda visual: dos ejes no pueden mostrar todas las dimensiones, así que las distancias
del gráfico son aproximadas. Los grupos se formaron en el espacio completo del algoritmo, no en esta proyección.

* Espacio matricial -> PCA (con matrices dispersas, SVD truncada sin centrar).
* Espacio de distancias (K-Prototypes, K-Modes, Gower) -> coordenadas principales (PCoA / MDS clásico).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
from sklearn.decomposition import PCA, TruncatedSVD

from src.algorithms.base import EvaluationSpace


@dataclass
class Projection2D:
    coords: np.ndarray            # (n_muestra, 2)
    index: np.ndarray             # posiciones de las filas originales dibujadas
    method: str
    explained: tuple[float, float] | None
    sampled: bool
    n_total: int


def sample_indices(n: int, max_points: int, seed: int) -> np.ndarray:
    if n <= max_points:
        return np.arange(n)
    return np.sort(np.random.default_rng(seed).choice(n, size=max_points, replace=False))


def pcoa_2d(distances: np.ndarray, squared: bool) -> tuple[np.ndarray, tuple[float, float]]:
    """MDS clásico: autovalores de la matriz de distancias² doblemente centrada."""
    d2 = np.asarray(distances, dtype="float64")
    if not squared:
        d2 = d2 ** 2
    n = d2.shape[0]
    j = np.eye(n) - np.ones((n, n)) / n
    b = -0.5 * j @ d2 @ j
    vals, vecs = np.linalg.eigh((b + b.T) / 2)
    order = np.argsort(vals)[::-1]
    vals, vecs = vals[order], vecs[:, order]
    pos = np.clip(vals, 0, None)
    coords = vecs[:, :2] * np.sqrt(pos[:2])
    total = pos.sum()
    explained = (float(pos[0] / total), float(pos[1] / total)) if total > 0 else (0.0, 0.0)
    if coords.shape[1] < 2:
        coords = np.hstack([coords, np.zeros((n, 2 - coords.shape[1]))])
    return coords, explained


def project_2d(space: EvaluationSpace, max_points: int, seed: int) -> Projection2D:
    n = space.data.shape[0]
    idx = sample_indices(n, max_points, seed)
    sampled = len(idx) < n
    if space.kind == "precomputed":
        coords, explained = pcoa_2d(space.data[np.ix_(idx, idx)], space.squared_distances)
        return Projection2D(coords, idx, "coordenadas principales (PCoA) de las distancias", explained, sampled, n)
    data = space.data[idx]
    if sp.issparse(data):
        svd = TruncatedSVD(n_components=min(2, data.shape[1] - 1) or 1, random_state=seed)
        coords = svd.fit_transform(data)
        ratio = tuple(float(v) for v in svd.explained_variance_ratio_)
        method = "SVD truncada (matriz dispersa)"
    else:
        k = min(2, data.shape[1], data.shape[0])
        pca = PCA(n_components=k, random_state=seed)
        coords = pca.fit_transform(data)
        ratio = tuple(float(v) for v in pca.explained_variance_ratio_)
        method = "PCA"
    if coords.shape[1] < 2:
        coords = np.hstack([coords, np.zeros((len(coords), 2 - coords.shape[1]))])
        ratio = (ratio + (0.0, 0.0))[:2]
    return Projection2D(coords, idx, method, (ratio[0], ratio[1]), sampled, n)

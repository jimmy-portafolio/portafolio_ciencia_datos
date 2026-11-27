"""Registro de los algoritmos de reducción de dimensionalidad."""

from __future__ import annotations

from src.algorithms.dimensionality.base import DimensionalityAlgorithm, DimensionalityResult
from src.algorithms.dimensionality.nmf import NMFReduction
from src.algorithms.dimensionality.pca import PCAReduction
from src.algorithms.dimensionality.truncated_svd import TruncatedSVDReduction
from src.algorithms.dimensionality.tsne import TSNEReduction
from src.algorithms.dimensionality.umap import UMAPReduction

REGISTRY: dict[str, type[DimensionalityAlgorithm]] = {
    "pca": PCAReduction,
    "tsne": TSNEReduction,
    "umap": UMAPReduction,
    "nmf": NMFReduction,
    "truncated_svd": TruncatedSVDReduction,
}


def get_dimensionality_class(name: str) -> type[DimensionalityAlgorithm]:
    return REGISTRY[name]


__all__ = ["REGISTRY", "get_dimensionality_class", "DimensionalityAlgorithm", "DimensionalityResult"]

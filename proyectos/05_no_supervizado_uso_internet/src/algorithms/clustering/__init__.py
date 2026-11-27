"""Registro de los algoritmos de clustering.

Los módulos se importan solo cuando se piden (`get_algorithm_class`), así que la plantilla funciona
aunque no estén instaladas las bibliotecas opcionales (kmodes).
"""

from __future__ import annotations

import importlib

from src.algorithms.base import ClusteringAlgorithm

# {nombre en settings.yaml: (módulo, clase)}
REGISTRY: dict[str, tuple[str, str]] = {
    "kmeans": ("src.algorithms.clustering.kmeans", "KMeansClustering"),
    "kprototypes": ("src.algorithms.clustering.kprototypes", "KPrototypesClustering"),
    "kmodes": ("src.algorithms.clustering.kmodes", "KModesClustering"),
    "hierarchical": ("src.algorithms.clustering.hierarchical", "HierarchicalClustering"),
    "dbscan": ("src.algorithms.clustering.dbscan", "DBSCANClustering"),
    "hdbscan": ("src.algorithms.clustering.hdbscan", "HDBSCANClustering"),
    "gaussian_mixture": ("src.algorithms.clustering.gaussian_mixture", "GaussianMixtureClustering"),
    "birch": ("src.algorithms.clustering.birch", "BirchClustering"),
}


def get_clustering_class(name: str) -> type[ClusteringAlgorithm]:
    """Devuelve la clase del algoritmo `name`."""
    if name not in REGISTRY:
        raise KeyError(f"Algoritmo de clustering desconocido: {name}")
    module, cls = REGISTRY[name]
    return getattr(importlib.import_module(module), cls)

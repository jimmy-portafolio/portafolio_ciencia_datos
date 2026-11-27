"""Catálogo de algoritmos y sus requisitos mínimos de entrada.

¿Para qué sirve?
----------------
Antes de entrenar nada necesitamos saber, para cada algoritmo:

1. Qué familia es (clustering, reducción de dimensionalidad, anomalías).
2. Si su biblioteca está instalada (algunas son opcionales).
3. Qué mínimos de columnas exige (por ejemplo, K-Prototypes necesita al menos
   una columna numérica y una categórica).
4. Si construye una matriz de distancias n x n (consume mucha memoria).

Esto NO es todavía la preparación de datos (codificación y escalado): eso es la
Fase 2. Aquí solo se comprueba que los datos "caben" en el algoritmo.

Nota sobre fiabilidad
---------------------
Los nombres de clases de scikit-learn se verifican con las pruebas
automáticas (`tests/test_settings.py`) contra la versión REALMENTE instalada.
Las bibliotecas opcionales (kmodes, umap-learn) se
verifican solo si están instaladas.
"""

from __future__ import annotations

import importlib
import importlib.util
from dataclasses import dataclass

CLUSTERING = "clustering"
DIM_REDUCTION = "dimensionality_reduction"
ANOMALY = "anomaly_detection"

FAMILIES = (CLUSTERING, DIM_REDUCTION, ANOMALY)

# Política de variables categóricas de cada algoritmo:
#   "encoded"          -> se pueden usar si se codifican (One-Hot/Ordinal).
#   "native"           -> el algoritmo las usa tal cual (K-Prototypes, K-Modes).
#   "numeric_only"     -> el algoritmo está pensado para numéricas; las categóricas
#                         se advierten como limitación.
CAT_ENCODED = "encoded"
CAT_NATIVE = "native"
CAT_NUMERIC_ONLY = "numeric_only"


@dataclass(frozen=True)
class AlgorithmSpec:
    """Descripción estática de un algoritmo."""

    name: str
    family: str
    display_name: str
    # Ruta completa de la clase de scikit-learn (si existe) para validar parámetros.
    sklearn_class: str | None = None
    # Módulo externo opcional que debe estar instalado (si no es de scikit-learn)
    # y ruta de su clase principal (para validar nombres de parámetros).
    optional_module: str | None = None
    external_class: str | None = None
    install_hint: str = ""
    # Mínimo de columnas numéricas y categóricas (nominales + ordinales).
    min_numeric: int = 0
    min_categorical: int = 0
    categorical_policy: str = CAT_ENCODED
    builds_distance_matrix: bool = False
    notes: str = ""


ALGORITHMS: dict[str, AlgorithmSpec] = {
    # ------------------------------------------------------------ clustering
    "kmeans": AlgorithmSpec(
        "kmeans", CLUSTERING, "K-means", sklearn_class="sklearn.cluster.KMeans",
        categorical_policy=CAT_ENCODED,
        notes="One-Hot genera muchas dimensiones y altera las distancias.",
    ),
    "kprototypes": AlgorithmSpec(
        "kprototypes", CLUSTERING, "K-Prototypes", optional_module="kmodes",
        external_class="kmodes.kprototypes.KPrototypes",
        install_hint="pip install kmodes", min_numeric=1, min_categorical=1,
        categorical_policy=CAT_NATIVE,
        notes="Exige variables numéricas Y categóricas.",
    ),
    "kmodes": AlgorithmSpec(
        "kmodes", CLUSTERING, "K-Modes (opcional)", optional_module="kmodes",
        external_class="kmodes.kmodes.KModes",
        install_hint="pip install kmodes", min_categorical=1,
        categorical_policy=CAT_NATIVE,
        notes="Solo usa variables categóricas.",
    ),
    "hierarchical": AlgorithmSpec(
        "hierarchical", CLUSTERING, "Clustering jerárquico",
        sklearn_class="sklearn.cluster.AgglomerativeClustering",
        builds_distance_matrix=True,
        notes="Ward exige distancia euclídea.",
    ),
    "dbscan": AlgorithmSpec(
        "dbscan", CLUSTERING, "DBSCAN", sklearn_class="sklearn.cluster.DBSCAN",
        notes="Sensible a escala, densidad y dimensionalidad.",
    ),
    "hdbscan": AlgorithmSpec(
        "hdbscan", CLUSTERING, "HDBSCAN", sklearn_class="sklearn.cluster.HDBSCAN",
        notes="Se usa la implementación integrada en scikit-learn.",
    ),
    "gaussian_mixture": AlgorithmSpec(
        "gaussian_mixture", CLUSTERING, "Gaussian Mixture (GMM)",
        sklearn_class="sklearn.mixture.GaussianMixture", min_numeric=1,
        categorical_policy=CAT_NUMERIC_ONLY,
        notes="One-Hot no equivale a modelar una variable categórica de forma probabilística.",
    ),
    "birch": AlgorithmSpec(
        "birch", CLUSTERING, "BIRCH", sklearn_class="sklearn.cluster.Birch",
        min_numeric=1, categorical_policy=CAT_NUMERIC_ONLY,
        notes="Sensible a la escala y al umbral.",
    ),
    # ----------------------------------------------- reducción de dimensionalidad
    "pca": AlgorithmSpec(
        "pca", DIM_REDUCTION, "PCA", sklearn_class="sklearn.decomposition.PCA",
        min_numeric=1, categorical_policy=CAT_NUMERIC_ONLY,
        notes="No es un método especializado para datos categóricos mixtos.",
    ),
    "tsne": AlgorithmSpec(
        "tsne", DIM_REDUCTION, "t-SNE", sklearn_class="sklearn.manifold.TSNE",
        min_numeric=1, categorical_policy=CAT_NUMERIC_ONLY,
        notes="Pensado para visualización; no transforma registros nuevos.",
    ),
    "umap": AlgorithmSpec(
        "umap", DIM_REDUCTION, "UMAP", optional_module="umap",
        external_class="umap.UMAP",
        install_hint="pip install umap-learn", min_numeric=1,
        categorical_policy=CAT_NUMERIC_ONLY,
        notes="Justificar su uso con datos mixtos.",
    ),
    "nmf": AlgorithmSpec(
        "nmf", DIM_REDUCTION, "NMF", sklearn_class="sklearn.decomposition.NMF",
        min_numeric=1, categorical_policy=CAT_NUMERIC_ONLY,
        notes="Exige datos no negativos.",
    ),
    "truncated_svd": AlgorithmSpec(
        "truncated_svd", DIM_REDUCTION, "TruncatedSVD",
        sklearn_class="sklearn.decomposition.TruncatedSVD",
        categorical_policy=CAT_ENCODED,
        notes="No centra los datos; apta para matrices dispersas.",
    ),
    # ------------------------------------------------------ detección de anomalías
    "isolation_forest": AlgorithmSpec(
        "isolation_forest", ANOMALY, "Isolation Forest",
        sklearn_class="sklearn.ensemble.IsolationForest",
        categorical_policy=CAT_ENCODED,
    ),
    "local_outlier_factor": AlgorithmSpec(
        "local_outlier_factor", ANOMALY, "Local Outlier Factor (LOF)",
        sklearn_class="sklearn.neighbors.LocalOutlierFactor",
        categorical_policy=CAT_ENCODED,
    ),
    "one_class_svm": AlgorithmSpec(
        "one_class_svm", ANOMALY, "One-Class SVM",
        sklearn_class="sklearn.svm.OneClassSVM", categorical_policy=CAT_ENCODED,
        notes="Sensible a escala e hiperparámetros.",
    ),
    "elliptic_envelope": AlgorithmSpec(
        "elliptic_envelope", ANOMALY, "Elliptic Envelope",
        sklearn_class="sklearn.covariance.EllipticEnvelope", min_numeric=1,
        categorical_policy=CAT_NUMERIC_ONLY,
        notes="Sensible a colinealidad y a la cantidad de características.",
    ),
}


def algorithms_of(family: str) -> list[str]:
    """Nombres de los algoritmos de una familia, en orden de definición."""
    return [n for n, s in ALGORITHMS.items() if s.family == family]


def _import_class(path: str):
    module_name, _, class_name = path.rpartition(".")
    module = importlib.import_module(module_name)
    return getattr(module, class_name)


def get_sklearn_class(spec: AlgorithmSpec):
    """Devuelve la clase de scikit-learn o ``None`` si no existe en esta versión."""
    if not spec.sklearn_class:
        return None
    try:
        return _import_class(spec.sklearn_class)
    except (ImportError, AttributeError):
        return None


def get_algorithm_class(spec: AlgorithmSpec):
    """Clase real del algoritmo (scikit-learn o biblioteca externa instalada).

    Importar bibliotecas externas como UMAP puede tardar unos segundos, por eso
    solo se llama para algoritmos habilitados.
    """
    if spec.sklearn_class:
        return get_sklearn_class(spec)
    if spec.external_class and importlib.util.find_spec(spec.optional_module) is not None:
        try:
            return _import_class(spec.external_class)
        except (ImportError, AttributeError):
            return None
    return None


def check_availability(spec: AlgorithmSpec) -> tuple[bool, str]:
    """¿Está disponible la biblioteca del algoritmo en este entorno?

    Devuelve ``(disponible, motivo)``. No importa módulos pesados: usa
    ``find_spec`` para los opcionales.
    """
    if spec.sklearn_class:
        if get_sklearn_class(spec) is None:
            return False, (
                f"{spec.sklearn_class} no existe en la versión instalada de scikit-learn"
            )
        return True, ""
    if spec.optional_module:
        if importlib.util.find_spec(spec.optional_module) is None:
            return False, (
                f"Falta la biblioteca opcional '{spec.optional_module}' "
                f"(instálala con: {spec.install_hint})"
            )
    return True, ""


def valid_parameter_names(spec: AlgorithmSpec) -> set[str] | None:
    """Nombres de parámetros aceptados por el constructor real instalado.

    Devuelve ``None`` si no se puede comprobar (biblioteca no instalada).
    Evita que el YAML contenga parámetros inventados.
    """
    import inspect

    cls = get_algorithm_class(spec)
    if cls is None:
        return None
    params = inspect.signature(cls.__init__).parameters
    return {p for p in params if p != "self"}

"""Validación de RANGOS y TIPOS de los parámetros de cada algoritmo, antes de ejecutar.

En la Fase 1 se comprobó que los NOMBRES de los parámetros existen en la biblioteca
instalada. Aquí se comprueba que sus VALORES tienen sentido (por ejemplo,
``n_clusters`` debe ser un entero mayor o igual que 2 y menor que el número de filas).

Si un parámetro no tiene regla aquí, no se rechaza: la biblioteca lo validará al
ajustar. Las listas de opciones (``choices``) solo contienen valores que la biblioteca
documenta; una prueba automática las compara con las que declara scikit-learn.

Los mensajes nombran el parámetro del YAML y nunca incluyen valores de los datos.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.preparation.preparation_profiles import PreparationProfile
from src.validation.algorithm_requirements import ALGORITHMS, ANOMALY, CLUSTERING

# Métricas de distancia habilitadas en la Fase 3 (las que scikit-learn calcula tanto en el
# algoritmo como en Silhouette). Otras métricas no se habilitan para no mezclar espacios.
METRICS = ("euclidean", "manhattan", "cosine", "chebyshev")


@dataclass(frozen=True)
class Rule:
    """Regla para un parámetro. ``kind``: 'int', 'float', 'str' o 'bool'."""

    kind: str
    minimum: float | None = None
    maximum: float | None = None
    exclusive_min: bool = False      # True: el valor debe ser estrictamente mayor que `minimum`
    choices: tuple | None = None
    nullable: bool = False           # ¿se admite null?
    extra_str: tuple = ()            # textos adicionales válidos para un parámetro numérico (ej. "auto")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_value(value, rule: Rule) -> str | None:
    """Devuelve el problema (texto) o ``None`` si el valor cumple la regla."""
    if value is None:
        return None if rule.nullable else "no puede estar vacío (null)"
    if isinstance(value, str) and value in rule.extra_str:
        return None
    if rule.kind == "bool":
        return None if isinstance(value, bool) else "debe ser true o false"
    if rule.kind == "str":
        if not isinstance(value, str):
            return "debe ser un texto"
        if rule.choices and value not in rule.choices:
            return f"'{value}' no es válido; opciones: {', '.join(rule.choices)}"
        return None
    if rule.kind == "int":
        if not _is_int(value):
            return "debe ser un número entero" + (f" (o {', '.join(rule.extra_str)})" if rule.extra_str else "")
    elif rule.kind == "float":
        if not _is_number(value):
            return "debe ser un número"
    if rule.minimum is not None:
        if rule.exclusive_min and not value > rule.minimum:
            return f"debe ser mayor que {rule.minimum:g}"
        if not rule.exclusive_min and value < rule.minimum:
            return f"debe ser al menos {rule.minimum:g}"
    if rule.maximum is not None and value > rule.maximum:
        return f"debe ser como máximo {rule.maximum:g}"
    return None


_N_CLUSTERS = Rule("int", minimum=2)
_N_INIT_AUTO = Rule("int", minimum=1, extra_str=("auto",))
_MAX_ITER = Rule("int", minimum=1)
_METRIC = Rule("str", choices=METRICS)
_NN_ALGORITHM = Rule("str", choices=("auto", "ball_tree", "kd_tree", "brute"))

# {algoritmo: {parámetro: regla}}
RULES: dict[str, dict[str, Rule]] = {
    "kmeans": {
        "n_clusters": _N_CLUSTERS,
        "init": Rule("str", choices=("k-means++", "random")),
        "n_init": _N_INIT_AUTO,
        "max_iter": _MAX_ITER,
        "tol": Rule("float", minimum=0),
        "algorithm": Rule("str", choices=("lloyd", "elkan")),
    },
    "kprototypes": {
        "n_clusters": _N_CLUSTERS,
        "init": Rule("str", choices=("Huang", "Cao", "random")),
        "n_init": Rule("int", minimum=1),
        "max_iter": _MAX_ITER,
        "gamma": Rule("float", minimum=0, exclusive_min=True, nullable=True),
        "n_jobs": Rule("int", minimum=-1),
    },
    "kmodes": {
        "n_clusters": _N_CLUSTERS,
        "init": Rule("str", choices=("Huang", "Cao", "random")),
        "n_init": Rule("int", minimum=1),
        "max_iter": _MAX_ITER,
        "n_jobs": Rule("int", minimum=-1),
    },
    "hierarchical": {
        "n_clusters": Rule("int", minimum=2, nullable=True),
        "linkage": Rule("str", choices=("ward", "complete", "average", "single")),
        "metric": _METRIC,
        "distance_threshold": Rule("float", minimum=0, exclusive_min=True, nullable=True),
    },
    "dbscan": {
        "eps": Rule("float", minimum=0, exclusive_min=True),
        "min_samples": Rule("int", minimum=1),
        "metric": _METRIC,
        "algorithm": _NN_ALGORITHM,
        "leaf_size": Rule("int", minimum=1),
        "n_jobs": Rule("int", minimum=-1, nullable=True),
    },
    "hdbscan": {
        "min_cluster_size": Rule("int", minimum=2),
        "min_samples": Rule("int", minimum=1, nullable=True),
        "metric": _METRIC,
        "cluster_selection_epsilon": Rule("float", minimum=0),
        "max_cluster_size": Rule("int", minimum=2, nullable=True),
        "alpha": Rule("float", minimum=0, exclusive_min=True),
        "algorithm": _NN_ALGORITHM,
        "cluster_selection_method": Rule("str", choices=("eom", "leaf")),
        "allow_single_cluster": Rule("bool"),
        "leaf_size": Rule("int", minimum=1),
    },
    "gaussian_mixture": {
        "n_components": Rule("int", minimum=1),
        "covariance_type": Rule("str", choices=("full", "tied", "diag", "spherical")),
        "tol": Rule("float", minimum=0, exclusive_min=True),
        "reg_covar": Rule("float", minimum=0),
        "max_iter": _MAX_ITER,
        "n_init": Rule("int", minimum=1),
        "init_params": Rule("str", choices=("kmeans", "k-means++", "random", "random_from_data")),
    },
    "birch": {
        "threshold": Rule("float", minimum=0, exclusive_min=True),
        "branching_factor": Rule("int", minimum=2),
        "n_clusters": Rule("int", minimum=2, nullable=True),
        "compute_labels": Rule("bool"),
    },
    # ------------------------------------------------ reducción de dimensionalidad (Fase 4)
    # `n_components` de PCA, NMF y TruncatedSVD se valida en las comprobaciones cruzadas porque
    # sus límites dependen del solver y del tamaño de la matriz.
    "pca": {
        "svd_solver": Rule("str", choices=("auto", "full", "covariance_eigh", "arpack", "randomized")),
        "whiten": Rule("bool"),
        "copy": Rule("bool"),
        "tol": Rule("float", minimum=0),
        "iterated_power": Rule("int", minimum=0, extra_str=("auto",)),
        "n_oversamples": Rule("int", minimum=1),
        "power_iteration_normalizer": Rule("str", choices=("auto", "QR", "LU", "none")),
    },
    "tsne": {
        "n_components": Rule("int", minimum=1),
        "perplexity": Rule("float", minimum=0, exclusive_min=True),
        "early_exaggeration": Rule("float", minimum=1),
        "learning_rate": Rule("float", minimum=0, exclusive_min=True, extra_str=("auto",)),
        "max_iter": Rule("int", minimum=250),
        "n_iter_without_progress": Rule("int", minimum=-1),
        "min_grad_norm": Rule("float", minimum=0),
        "metric": _METRIC,
        "init": Rule("str", choices=("pca", "random")),
        "method": Rule("str", choices=("barnes_hut", "exact")),
        "angle": Rule("float", minimum=0, maximum=1),
    },
    "umap": {
        "n_neighbors": Rule("int", minimum=2),
        "n_components": Rule("int", minimum=1),
        "metric": _METRIC,
        "min_dist": Rule("float", minimum=0),
        "spread": Rule("float", minimum=0, exclusive_min=True),
        "n_epochs": Rule("int", minimum=1, nullable=True),
        "learning_rate": Rule("float", minimum=0, exclusive_min=True),
        "negative_sample_rate": Rule("int", minimum=1),
        "set_op_mix_ratio": Rule("float", minimum=0, maximum=1),
        "repulsion_strength": Rule("float", minimum=0),
    },
    "nmf": {
        "init": Rule("str", choices=("random", "nndsvd", "nndsvda", "nndsvdar"), nullable=True),
        "solver": Rule("str", choices=("cd", "mu")),
        "beta_loss": Rule("str", choices=("frobenius", "kullback-leibler", "itakura-saito")),
        "tol": Rule("float", minimum=0),
        "max_iter": _MAX_ITER,
        "alpha_W": Rule("float", minimum=0),
        "alpha_H": Rule("float", minimum=0, extra_str=("same",)),
        "l1_ratio": Rule("float", minimum=0, maximum=1),
        "shuffle": Rule("bool"),
    },
    "truncated_svd": {
        "n_components": Rule("int", minimum=1),
        "algorithm": Rule("str", choices=("randomized", "arpack")),
        "n_iter": Rule("int", minimum=0),
        "n_oversamples": Rule("int", minimum=1),
        "power_iteration_normalizer": Rule("str", choices=("auto", "QR", "LU", "none")),
        "tol": Rule("float", minimum=0),
    },
    "isolation_forest": {
        "n_estimators": Rule("int", minimum=1),
        # int >= 1 (número de filas) o decimal en (0, 1] (proporción): la comprobación cruzada distingue ambos.
        "max_samples": Rule("float", minimum=0, exclusive_min=True, extra_str=("auto",)),
        "contamination": Rule("float", minimum=0, maximum=0.5, exclusive_min=True, extra_str=("auto",)),
        "max_features": Rule("float", minimum=0, exclusive_min=True),
        "bootstrap": Rule("bool"),
        "warm_start": Rule("bool"),
        "n_jobs": Rule("int", minimum=-1, nullable=True),
    },
    "local_outlier_factor": {
        "n_neighbors": Rule("int", minimum=1),
        "algorithm": _NN_ALGORITHM,
        "leaf_size": Rule("int", minimum=1),
        "p": Rule("float", minimum=0, exclusive_min=True, nullable=True),
        "metric": Rule("str", choices=("minkowski",) + METRICS),
        "contamination": Rule("float", minimum=0, maximum=0.5, exclusive_min=True, extra_str=("auto",)),
        "novelty": Rule("bool"),
        "n_jobs": Rule("int", minimum=-1, nullable=True),
    },
    "one_class_svm": {
        "kernel": Rule("str", choices=("rbf", "linear", "poly", "sigmoid")),
        "degree": Rule("int", minimum=0),
        "gamma": Rule("float", minimum=0, extra_str=("scale", "auto")),
        "coef0": Rule("float"),
        "tol": Rule("float", minimum=0, exclusive_min=True),
        # nu=1 es aceptado por scikit-learn pero el ajuste falla (verificado): se exige nu < 1.
        "nu": Rule("float", minimum=0, maximum=1, exclusive_min=True),
        "shrinking": Rule("bool"),
        "cache_size": Rule("float", minimum=0, exclusive_min=True),
        "max_iter": Rule("int", minimum=-1),
    },
    "elliptic_envelope": {
        "store_precision": Rule("bool"),
        "assume_centered": Rule("bool"),
        "support_fraction": Rule("float", minimum=0, maximum=1, exclusive_min=True, nullable=True),
        "contamination": Rule("float", minimum=0, maximum=0.5, exclusive_min=True),
    },
}


def _dimensionality_cross_checks(algorithm: str, params: dict, n_rows: int, n_features: int | None,
                                 is_sparse: bool | None) -> list[tuple[str, str]]:
    """Comprobaciones de reducción de dimensionalidad (verificadas contra scikit-learn 1.9 y umap-learn 0.6)."""
    problems: list[tuple[str, str]] = []
    limit = min(n_rows, n_features) if n_features else n_rows
    shape_txt = f"min(filas, columnas) = {limit}" if n_features else f"el número de filas ({n_rows})"

    def num(name):
        v = params.get(name)
        return v if _is_number(v) else None

    nc = params.get("n_components")

    if algorithm == "pca":
        solver = params.get("svd_solver", "auto")
        if _is_int(nc):
            if nc < 1:
                problems.append(("n_components", "debe ser al menos 1"))
            elif nc > limit:
                problems.append(("n_components", f"no puede superar {shape_txt}"))
            elif solver == "arpack" and nc >= limit:
                problems.append(("n_components", f"con svd_solver arpack debe ser menor que {shape_txt}"))
        elif isinstance(nc, float):
            if not 0 < nc < 1:
                problems.append(("n_components", "un decimal debe estar entre 0 y 1 (fracción de varianza a conservar)"))
            elif solver not in ("auto", "full", "covariance_eigh"):
                problems.append(("n_components", "una fracción de varianza exige svd_solver auto, full o covariance_eigh"))
        elif isinstance(nc, str):
            if nc != "mle":
                problems.append(("n_components", "el único texto válido es 'mle'"))
            elif solver not in ("auto", "full", "covariance_eigh"):
                problems.append(("n_components", "'mle' exige svd_solver auto, full o covariance_eigh"))
            elif n_features and n_rows < n_features:
                problems.append(("n_components", "'mle' exige al menos tantas filas como columnas"))
        if is_sparse and solver in ("full", "randomized"):
            problems.append(("svd_solver", f"con una matriz dispersa (columnas One-Hot) el solver '{solver}' no funciona; "
                                           "usa auto, arpack o covariance_eigh, o pon preparation.defaults.sparse_output: false"))
    elif algorithm == "truncated_svd":
        algo = params.get("algorithm", "randomized")
        if _is_int(nc) and n_features:
            if algo == "arpack" and nc >= limit:
                problems.append(("n_components", f"con algorithm arpack debe ser menor que {shape_txt}"))
            elif algo == "randomized" and nc > n_features:
                problems.append(("n_components", f"no puede superar el número de columnas preparadas ({n_features})"))
    elif algorithm == "nmf":
        if params.get("solver", "cd") == "cd" and params.get("beta_loss", "frobenius") != "frobenius":
            problems.append(("beta_loss", "con solver cd solo se admite frobenius; usa solver: mu para otras pérdidas"))
        if _is_int(nc) and nc < 1:
            problems.append(("n_components", "debe ser al menos 1"))
        if _is_int(nc) and params.get("init") in ("nndsvd", "nndsvda", "nndsvdar") and nc > limit:
            problems.append(("n_components", f"con init {params['init']} no puede superar {shape_txt}"))
    elif algorithm == "tsne":
        perp = num("perplexity")
        if perp is not None and perp >= n_rows:
            problems.append(("perplexity", f"debe ser menor que el número de filas ({n_rows})"))
        if _is_int(nc) and nc > 3 and params.get("method", "barnes_hut") == "barnes_hut":
            problems.append(("n_components", "con method barnes_hut debe ser como máximo 3; usa method: exact para más"))
    elif algorithm == "umap":
        if _is_int(nc) and nc >= n_rows:
            problems.append(("n_components", f"debe ser menor que el número de filas ({n_rows})"))
        nn = num("n_neighbors")
        if nn is not None and nn >= n_rows:
            problems.append(("n_neighbors", f"debe ser menor que el número de filas ({n_rows})"))
        md, sp_ = num("min_dist"), num("spread")
        if md is not None and sp_ is not None and md > sp_:
            problems.append(("min_dist", "no puede ser mayor que spread"))
    return problems


def _anomaly_cross_checks(algorithm: str, params: dict, n_rows: int, n_features: int | None,
                          is_sparse: bool | None) -> list[tuple[str, str]]:
    """Comprobaciones de detección de anomalías que dependen de varios parámetros o de la matriz."""
    problems: list[tuple[str, str]] = []

    def num(name):
        v = params.get(name)
        return v if _is_number(v) else None

    if algorithm == "isolation_forest":
        for name in ("max_samples", "max_features"):
            v = params.get(name)
            if _is_number(v) and not _is_int(v) and v > 1:
                problems.append((name, "un decimal debe estar en (0, 1] (proporción); para un número de "
                                       "observaciones usa un entero"))
        v = params.get("max_features")
        if _is_int(v) and n_features is not None and v > n_features:
            problems.append(("max_features", f"no puede superar el número de columnas preparadas ({n_features})"))
    if algorithm == "one_class_svm":
        nu = num("nu")
        if nu is not None and nu >= 1:
            problems.append(("nu", "debe ser menor que 1: con nu = 1 scikit-learn lo acepta pero el ajuste falla "
                                   "(coeficientes no finitos)"))
    if algorithm == "local_outlier_factor":
        k = num("n_neighbors")
        if k is not None and k >= n_rows:
            problems.append(("n_neighbors", f"debe ser menor que el número de filas ({n_rows})"))
        if params.get("metric") == "cosine" and params.get("algorithm") in ("kd_tree", "ball_tree"):
            problems.append(("metric", "la métrica cosine no existe con algorithm kd_tree ni ball_tree; usa "
                                       "algorithm auto o brute"))
        p = num("p")
        if p is not None and p < 1:
            problems.append(("p", "debe ser al menos 1 (con 0 < p < 1 Minkowski no es una distancia)"))
    if algorithm == "elliptic_envelope":
        if n_features is not None and n_rows <= n_features:
            problems.append(("contamination", f"Elliptic Envelope exige más filas ({n_rows}) que columnas "
                                              f"preparadas ({n_features}): con n ≤ p la covarianza es singular"))
        if is_sparse:
            problems.append(("contamination", "Elliptic Envelope no admite matrices dispersas"))
        s = num("support_fraction")
        if s is not None and n_features is not None and s * n_rows <= n_features:
            problems.append(("support_fraction", "el subconjunto robusto resultante tendría no más filas que columnas "
                                                 f"({s * n_rows:.0f} ≤ {n_features})"))
    return problems


def _cross_checks(algorithm: str, params: dict, n_rows: int, profile: PreparationProfile | None) -> list[tuple[str, str]]:
    """Comprobaciones que dependen de varios parámetros o del número de filas: [(parámetro, problema)]."""
    problems: list[tuple[str, str]] = []
    gower = profile is not None and profile.distance == "gower"

    def num(name):
        v = params.get(name)
        return v if _is_number(v) else None

    # El número de grupos debe ser menor que el de filas (si no, no hay agrupamiento).
    for name in ("n_clusters", "n_components"):
        v = num(name)
        if v is not None and algorithm != "birch" and v >= n_rows:
            problems.append((name, f"debe ser menor que el número de filas ({n_rows})"))
    if algorithm == "birch" and num("n_clusters") is not None and num("n_clusters") >= n_rows:
        problems.append(("n_clusters", f"debe ser menor que el número de filas ({n_rows})"))

    if algorithm == "hierarchical":
        has_k, has_t = params.get("n_clusters") is not None, params.get("distance_threshold") is not None
        if has_k == has_t:
            problems.append(("n_clusters", "indica n_clusters o distance_threshold (exactamente uno de los dos; "
                                           "el otro debe ser null)"))
        if params.get("linkage") == "ward":
            if gower:
                problems.append(("linkage", "ward exige distancia euclídea y no es compatible con la distancia de "
                                            "Gower; usa average, complete o single"))
            elif params.get("metric", "euclidean") != "euclidean":
                problems.append(("metric", "con linkage ward la métrica debe ser euclidean"))
    if algorithm == "dbscan" and num("min_samples") is not None and num("min_samples") > n_rows:
        problems.append(("min_samples", f"no puede superar el número de filas ({n_rows})"))
    if algorithm == "hdbscan":
        for name in ("min_cluster_size", "min_samples"):
            if num(name) is not None and num(name) > n_rows:
                problems.append((name, f"no puede superar el número de filas ({n_rows})"))
    if algorithm == "birch" and params.get("compute_labels") is False:
        problems.append(("compute_labels", "debe ser true: la plantilla necesita las etiquetas de cada fila"))
    return problems


def check_params(algorithm: str, params: dict, n_rows: int,
                 profile: PreparationProfile | None = None, n_features: int | None = None,
                 is_sparse: bool | None = None) -> list[str]:
    """Valida los parámetros del YAML de `algorithm`. Devuelve la lista de problemas (vacía = válido).

    `n_features` e `is_sparse` describen la matriz preparada y solo importan en reducción de dimensionalidad
    y en detección de anomalías.
    """
    spec = ALGORITHMS[algorithm]
    where = f"{spec.family}.{algorithm}.params"
    problems: list[str] = []
    rules = RULES.get(algorithm, {})
    for name, value in (params or {}).items():
        rule = rules.get(name)
        if rule is None:
            continue
        issue = _check_value(value, rule)
        if issue:
            problems.append(f"{where}.{name}: {issue}.")
    # Solo se hacen comprobaciones cruzadas con valores que ya pasaron su regla individual.
    clean = {k: v for k, v in (params or {}).items()
             if k not in rules or _check_value(v, rules[k]) is None}
    if spec.family == CLUSTERING:
        cross = _cross_checks(algorithm, clean, n_rows, profile)
    elif spec.family == ANOMALY:
        cross = _anomaly_cross_checks(algorithm, clean, n_rows, n_features, is_sparse)
    else:
        cross = _dimensionality_cross_checks(algorithm, clean, n_rows, n_features, is_sparse)
    for name, issue in cross:
        problems.append(f"{where}.{name}: {issue}.")
    return problems

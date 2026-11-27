"""Reajustar un algoritmo con otra semilla o con otros parámetros (usado por estabilidad y barridos).

Las etapas de las Fases 3 a 5 ajustan cada algoritmo UNA vez, con los parámetros del YAML. La Fase 6 necesita
repetir el ajuste (con otra semilla en la estabilidad, con otro k o n_components en los barridos) sobre **los mismos
datos ya preparados** y obtener las mismas medidas. Este módulo reúne ese camino común para no duplicarlo.

Reglas
------
* La matriz preparada NO se vuelve a calcular ni se modifica: solo cambian la semilla o los parámetros.
* No se guardan modelos ni se escriben resultados por fila aquí; quien llama decide qué escribir.
* Un fallo de un ajuste se devuelve como mensaje (sin valores de los datos); no detiene a los demás.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import scipy.sparse as sp

from src.algorithms.anomaly_detection import get_anomaly_class
from src.algorithms.base import AlgorithmError, NotSupportedError, PreparedData
from src.algorithms.clustering import get_clustering_class
from src.algorithms.dimensionality import get_dimensionality_class
from src.evaluation.anomaly_metrics import evaluate_anomalies
from src.evaluation.clustering_metrics import evaluate_clustering
from src.evaluation.dimensionality_metrics import evaluate_dimensionality

FAMILY_CLUSTERING = "clustering"
FAMILY_DR = "dimensionality_reduction"
FAMILY_ANOMALY = "anomaly_detection"
FAMILIES = (FAMILY_CLUSTERING, FAMILY_DR, FAMILY_ANOMALY)

CLUSTERING_MEASURES = ("silhouette", "davies_bouldin", "calinski_harabasz", "cost", "aic", "bic")
DR_MEASURES = ("explained_variance_ratio_total", "reconstruction_r2", "reconstruction_rel_error", "kl_divergence")
DR_NEIGHBOR_MEASURES = ("trustworthiness", "continuity", "knn_preservation")


@dataclass
class FitOutcome:
    """Resultado de un reajuste: el resultado crudo, su evaluación y las medidas escalares."""

    result: object = None
    evaluation: object = None
    measures: dict = field(default_factory=dict)
    error: str | None = None            # el ajuste falló (no hay `result`)
    invalid_params: bool = False        # los parámetros no pasaron la validación previa (no se intentó ajustar)
    eval_problem: str | None = None     # el ajuste funcionó, pero no se pudieron calcular las medidas


def get_class(family: str, algorithm: str):
    if family == FAMILY_CLUSTERING:
        return get_clustering_class(algorithm)
    if family == FAMILY_DR:
        return get_dimensionality_class(algorithm)
    if family == FAMILY_ANOMALY:
        return get_anomaly_class(algorithm)
    raise ValueError(f"Familia desconocida: {family}")


def params_with_free_seed(yaml_params: dict | None) -> tuple[dict, bool]:
    """Copia de los parámetros con `random_state` liberado (None) para que mande la semilla de la repetición.

    Devuelve ``(parámetros, estaba_fijado)``: `estaba_fijado` es True si el YAML fijaba un `random_state`.
    """
    params = dict(yaml_params or {})
    fixed = params.get("random_state") is not None
    if "random_state" in params:
        params["random_state"] = None
    return params, fixed


def fit_once(family: str, algorithm: str, params: dict | None, prepared: PreparedData, seed: int, settings: dict,
             evaluate: bool = True, reference=None, measure_memory: bool = False,
             check_params: bool = False) -> FitOutcome:
    """Ajusta `algorithm` con `params` y `seed` y (opcionalmente) calcula sus medidas escalares.

    Con ``check_params=True`` se validan antes los VALORES de los parámetros (como en las etapas de las Fases 3 a 5);
    si no son válidos no se ajusta y se devuelve ``invalid_params=True`` con el motivo en `error`.
    """
    cls = get_class(family, algorithm)
    algo = cls(params, prepared.profile, seed)
    if family == FAMILY_CLUSTERING and hasattr(algo, "max_distance_gb"):
        algo.max_distance_gb = settings["validation"]["max_distance_matrix_gb"]
    if check_params:
        if family == FAMILY_CLUSTERING:
            problems = algo.check_params(algo.params_to_check(), prepared.n_rows, prepared.profile)
        else:
            problems = algo.check_params(algo.params_to_check(), prepared.n_rows, prepared.profile,
                                         n_features=int(prepared.X.shape[1]), is_sparse=sp.issparse(prepared.X))
        if problems:
            return FitOutcome(error=" | ".join(problems), invalid_params=True)
    try:
        result = algo.fit(prepared, measure_memory=measure_memory)
    except (AlgorithmError, NotSupportedError, MemoryError) as exc:
        return FitOutcome(error=str(exc) or type(exc).__name__)
    except Exception as exc:                                # noqa: BLE001 - sin valores de datos
        return FitOutcome(error=f"{type(exc).__name__} al ajustar.")
    out = FitOutcome(result=result)
    out.measures = base_measures(family, result)
    if not evaluate:
        return out
    try:
        if family == FAMILY_CLUSTERING:
            space = algo.evaluation_space(prepared, result, max_gb=settings["validation"]["max_distance_matrix_gb"])
            out.evaluation = evaluate_clustering(result, space, algo.supports_noise, settings,
                                                 algo.cost_lower_is_better)
            for key in CLUSTERING_MEASURES:
                out.measures[key] = out.evaluation.value(key)
            out.measures["evaluation_space"] = space.key
        elif family == FAMILY_DR:
            out.evaluation = evaluate_dimensionality(result, prepared, cls, settings, seed)
            k = settings["evaluation"]["dimensionality_reduction"]["headline_k"]
            for key in DR_MEASURES:
                out.measures[key] = out.evaluation.value(key)
            for key in DR_NEIGHBOR_MEASURES:
                out.measures[key] = out.evaluation.value(key, k=k)
        else:
            out.evaluation = evaluate_anomalies(result, settings, reference)
            if reference is not None:
                out.measures["roc_auc"] = out.evaluation.value("roc_auc")
    except (AlgorithmError, MemoryError, ValueError) as exc:
        out.eval_problem = str(exc) or type(exc).__name__
    return out


def base_measures(family: str, result) -> dict:
    """Medidas que no cuestan nada (no necesitan evaluar)."""
    if family == FAMILY_CLUSTERING:
        n = len(result.labels)
        return {"n_clusters": result.n_clusters, "noise_pct": round(100 * result.n_noise / n, 4) if n else 0.0}
    if family == FAMILY_DR:
        return {"n_components": result.n_components}
    return {"n_anomalies": result.n_anomalies, "anomaly_pct": round(100 * result.anomaly_fraction, 4),
            "threshold": float(result.threshold)}


def is_sparse(prepared: PreparedData) -> bool:
    return sp.issparse(prepared.X)

"""Métricas internas de clustering.

"Internas" significa que se calculan solo con los datos y las etiquetas, sin usar etiquetas reales.
Ninguna métrica interna dice cuál es el "mejor" modelo por sí sola: miden aspectos distintos y tienen
limitaciones. La plantilla las calcula, las explica y deja claro en qué ESPACIO se calcularon.

Guía rápida (también se escribe en los reportes)
------------------------------------------------
| Métrica              | Rango     | Mejor      | Qué mide                                       |
|----------------------|-----------|------------|------------------------------------------------|
| Silhouette           | [-1, 1]   | mayor      | cohesión interna frente a separación del vecino |
| Davies-Bouldin       | [0, ∞)    | menor      | parecido medio entre cada grupo y su más cercano |
| Calinski-Harabasz    | [0, ∞)    | mayor      | dispersión entre grupos / dentro de grupos      |
| Inercia (K-means)    | [0, ∞)    | menor      | suma de distancias² a los centros               |
| Coste (K-Prototypes…)| [0, ∞)    | menor      | la función que ese algoritmo minimiza           |
| AIC / BIC (GMM)      | (-∞, ∞)   | menor      | ajuste penalizado por nº de parámetros          |
| Cofenética           | [-1, 1]   | mayor      | fidelidad del dendrograma a las distancias      |

Reglas que se cumplen
---------------------
1. **Espacio**: las métricas usan el espacio y la distancia del algoritmo (matriz preparada, disimilitud de
   K-Prototypes, Gower...). Davies-Bouldin y Calinski-Harabasz solo se calculan en espacio euclídeo.
2. **Ruido** (DBSCAN/HDBSCAN): la etiqueta -1 NO es un grupo. Por defecto las métricas se calculan sin el
   ruido y queda registrado qué se hizo (`noise_policy`).
3. **Validez**: Silhouette, Davies-Bouldin y Calinski-Harabasz exigen entre 2 y n-1 grupos. Si no se cumple, la
   métrica queda "no_calculada" con el motivo; nunca se inventa un valor.
4. **Errores**: cualquier fallo al calcular una métrica se captura y se informa (sin valores de los datos).
5. **Comparabilidad**: el coste, la inercia, AIC y BIC dependen del algoritmo y del número de grupos; no se
   comparan entre algoritmos.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score

from src.algorithms.base import NOISE_LABEL, ClusteringResult, EvaluationSpace

BYTES_PER_FLOAT = 8
GB = 1024 ** 3

CALCULATED = "calculada"
NOT_CALCULATED = "no_calculada"
NOT_APPLICABLE = "no_aplica"

NOISE_EXCLUDED = "excluido"
NOISE_INCLUDED = "incluido"
NOISE_NA = "no_aplica"

# Texto explicativo de cada métrica: (nombre, rango, dirección, qué mide, limitaciones)
METRIC_INFO: dict[str, dict[str, str]] = {
    "silhouette": {
        "name": "Silhouette", "range": "[-1, 1]", "direction": "mayor es mejor",
        "meaning": "Compara, para cada observación, su distancia media a su grupo con la de su grupo vecino más cercano.",
        "limitations": "Favorece grupos compactos y convexos; es costosa (n x n); poco fiable con grupos alargados o por densidad."},
    "davies_bouldin": {
        "name": "Davies-Bouldin", "range": "[0, ∞)", "direction": "menor es mejor",
        "meaning": "Promedia, por grupo, la razón entre su dispersión y la distancia al grupo más parecido.",
        "limitations": "Supone grupos convexos en espacio euclídeo; no distingue bien formas irregulares."},
    "calinski_harabasz": {
        "name": "Calinski-Harabasz", "range": "[0, ∞)", "direction": "mayor es mejor",
        "meaning": "Razón entre la dispersión entre grupos y la dispersión dentro de los grupos.",
        "limitations": "Tiende a crecer con el número de grupos; favorece grupos esféricos; solo en espacio euclídeo."},
    "cost": {
        "name": "Coste / inercia", "range": "[0, ∞)", "direction": "menor es mejor",
        "meaning": "Valor de la función que el propio algoritmo minimiza (inercia en K-means, coste en K-Prototypes/K-Modes).",
        "limitations": "Siempre baja al aumentar el número de grupos; no es comparable entre algoritmos ni entre distintos k."},
    "aic": {
        "name": "AIC (GMM)", "range": "(-∞, ∞)", "direction": "menor es mejor",
        "meaning": "Ajuste de la mezcla de gaussianas penalizado por el número de parámetros.",
        "limitations": "Solo compara modelos GMM sobre los MISMOS datos; tiende a preferir más componentes que BIC."},
    "bic": {
        "name": "BIC (GMM)", "range": "(-∞, ∞)", "direction": "menor es mejor",
        "meaning": "Como el AIC pero con una penalización mayor por parámetro (favorece modelos más simples).",
        "limitations": "Solo compara modelos GMM sobre los MISMOS datos."},
    "cophenetic_correlation": {
        "name": "Correlación cofenética", "range": "[-1, 1]", "direction": "mayor es mejor",
        "meaning": "Correlación entre las distancias originales y las alturas a las que el dendrograma une cada par.",
        "limitations": "Solo describe qué tan bien el dendrograma resume las distancias; no valida los grupos elegidos."},
}


@dataclass
class MetricRow:
    """Una métrica de un algoritmo (formato largo, apto para CSV)."""

    algorithm: str
    key: str
    metric: str
    value: float | None
    status: str
    reason: str
    direction: str
    evaluation_space: str
    noise_policy: str
    n_evaluated: int
    note: str = ""


@dataclass
class ClusteringEvaluation:
    """Resultado de evaluar un agrupamiento."""

    algorithm: str
    n_rows: int
    n_clusters: int
    n_noise: int
    noise_pct: float
    noise_policy: str
    n_evaluated: int
    evaluation_space: str
    evaluation_space_description: str
    silhouette_sampled: bool
    cluster_sizes: dict[int, int]
    smallest_cluster_pct: float | None
    largest_cluster_pct: float | None
    rows: list[MetricRow] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def value(self, key: str) -> float | None:
        for r in self.rows:
            if r.key == key and r.status == CALCULATED:
                return r.value
        return None

    def to_rows(self) -> list[dict]:
        return [r.__dict__.copy() for r in self.rows]


def _mask_of_evaluation(labels: np.ndarray, supports_noise: bool, exclude_noise: bool) -> tuple[np.ndarray, str]:
    """Observaciones que entran en las métricas y qué se hizo con el ruido."""
    if not supports_noise:
        return np.ones(len(labels), dtype=bool), NOISE_NA
    if exclude_noise:
        return labels != NOISE_LABEL, NOISE_EXCLUDED
    return np.ones(len(labels), dtype=bool), NOISE_INCLUDED


def _subset(space: EvaluationSpace, mask: np.ndarray):
    """Recorta el espacio de evaluación a las observaciones de `mask`."""
    if mask.all():
        return space.data
    idx = np.flatnonzero(mask)
    if space.kind == "precomputed":
        return space.data[np.ix_(idx, idx)]
    return space.data[idx]


def _validity_problem(n_labels: int, n_eval: int) -> str | None:
    if n_eval < 3:
        return f"hay solo {n_eval} observaciones para evaluar"
    if n_labels < 2:
        return f"hay {n_labels} grupo(s); la métrica exige al menos 2"
    if n_labels > n_eval - 1:
        return f"hay {n_labels} grupos para {n_eval} observaciones; la métrica exige como máximo n-1"
    return None


def evaluate_clustering(
    result: ClusteringResult, space: EvaluationSpace, supports_noise: bool, settings: dict,
    cost_lower_is_better: bool = True,
) -> ClusteringEvaluation:
    """Calcula todas las métricas internas aplicables a `result` en su `space`."""
    cfg = settings["evaluation"]["clustering"]
    labels = result.labels
    n = len(labels)
    mask, noise_policy = _mask_of_evaluation(labels, supports_noise, cfg["exclude_noise"])
    eval_labels = labels[mask]
    n_eval = int(mask.sum())
    n_labels = len(set(eval_labels.tolist()))

    real = labels[labels != NOISE_LABEL]
    sizes = {int(k): int(v) for k, v in zip(*np.unique(real, return_counts=True))}
    n_noise = int((labels == NOISE_LABEL).sum())
    noise_pct = 100.0 * n_noise / n if n else 0.0
    smallest = 100.0 * min(sizes.values()) / n if sizes else None
    largest = 100.0 * max(sizes.values()) / n if sizes else None

    ev = ClusteringEvaluation(
        algorithm=result.algorithm, n_rows=n, n_clusters=len(sizes), n_noise=n_noise, noise_pct=noise_pct,
        noise_policy=noise_policy, n_evaluated=n_eval, evaluation_space=space.key,
        evaluation_space_description=space.description, silhouette_sampled=False, cluster_sizes=sizes,
        smallest_cluster_pct=smallest, largest_cluster_pct=largest)

    # ---- avisos sobre la estructura del agrupamiento
    if smallest is not None and smallest < cfg["min_cluster_pct_warning"]:
        ev.warnings.append(f"Hay un grupo con solo {smallest:.2f}% de las observaciones "
                           f"(umbral de aviso {cfg['min_cluster_pct_warning']}%): puede ser ruido o un grupo poco fiable.")
    if supports_noise and noise_pct > cfg["max_noise_pct_warning"]:
        ev.warnings.append(f"{noise_pct:.1f}% de las observaciones quedaron como ruido (umbral de aviso "
                           f"{cfg['max_noise_pct_warning']}%): los parámetros de densidad probablemente no son adecuados.")
    if len(sizes) == 1:
        ev.warnings.append("Solo se formó un grupo.")
    if noise_policy == NOISE_INCLUDED and n_noise:
        ev.warnings.append("El ruido se incluyó como un grupo más en las métricas (evaluation.clustering.exclude_noise: false): "
                           "es un grupo artificial y distorsiona los valores.")
    if noise_policy == NOISE_EXCLUDED and n_noise:
        ev.warnings.append(f"Las métricas internas se calcularon sin las {n_noise} observaciones de ruido; "
                           "miden solo la calidad de lo que SÍ se agrupó.")

    def add(key, value, status, reason="", note="", direction=None, name=None):
        info = METRIC_INFO.get(key, {})
        ev.rows.append(MetricRow(
            algorithm=result.algorithm, key=key, metric=name or info.get("name", key), value=value, status=status,
            reason=reason, direction=direction or info.get("direction", ""), evaluation_space=space.key,
            noise_policy=noise_policy, n_evaluated=n_eval, note=note))

    problem = _validity_problem(n_labels, n_eval)

    # ---- Silhouette (admite espacios precomputados y matrices dispersas)
    if problem:
        add("silhouette", None, NOT_CALCULATED, problem)
    else:
        try:
            data = _subset(space, mask)
            kwargs = {"metric": space.metric}
            size = cfg["silhouette_sample_size"]
            note = ""
            if size is not None and n_eval > size:
                kwargs.update(sample_size=size, random_state=result.params_used.get("random_state", 0) or 0)
                ev.silhouette_sampled = True
                note = f"calculado con una muestra de {size} de {n_eval} observaciones"
            if space.squared_distances:
                note = (note + "; " if note else "") + "disimilitud con diferencias al cuadrado (no es una métrica)"
            add("silhouette", float(silhouette_score(data, eval_labels, **kwargs)), CALCULATED, note=note)
        except Exception as exc:                       # noqa: BLE001
            add("silhouette", None, NOT_CALCULATED, f"falló el cálculo ({type(exc).__name__})")

    # ---- Davies-Bouldin y Calinski-Harabasz (solo espacio euclídeo y datos densos)
    for key, func in (("davies_bouldin", davies_bouldin_score), ("calinski_harabasz", calinski_harabasz_score)):
        if not space.euclidean or space.kind != "matrix":
            add(key, None, NOT_APPLICABLE,
                f"exige un espacio euclídeo; este algoritmo se evalúa en '{space.key}'")
        elif problem:
            add(key, None, NOT_CALCULATED, problem)
        else:
            try:
                data = _subset(space, mask)
                if sp.issparse(data):
                    needed = data.shape[0] * data.shape[1] * BYTES_PER_FLOAT / GB
                    limit = settings["validation"]["max_dense_matrix_gb"]
                    if needed > limit:
                        add(key, None, NOT_CALCULATED,
                            f"exige matriz densa de ≈{needed:.2f} GB (límite {limit} GB, validation.max_dense_matrix_gb)")
                        continue
                    data = data.toarray()
                note = "supone grupos convexos: poco fiable con agrupamientos por densidad" if supports_noise else ""
                add(key, float(func(data, eval_labels)), CALCULATED, note=note)
            except Exception as exc:                   # noqa: BLE001
                add(key, None, NOT_CALCULATED, f"falló el cálculo ({type(exc).__name__})")

    # ---- métricas propias del algoritmo
    extra = result.extra
    if "cost" in extra:
        direction = "menor es mejor" if cost_lower_is_better else "mayor es mejor"
        add("cost", float(extra["cost"]), CALCULATED, name=str(extra.get("cost_name") or "coste"),
            direction=direction, note="no comparable entre algoritmos ni entre distintos k")
    for key in ("aic", "bic", "cophenetic_correlation"):
        if key in extra:
            add(key, float(extra[key]), CALCULATED, note="")
    return ev

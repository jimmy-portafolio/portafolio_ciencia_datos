"""Métricas de evaluación de la reducción de dimensionalidad.

Ninguna métrica es válida para todos los métodos. La plantilla calcula cada una SOLO donde tiene sentido y,
si no aplica, deja la fila con estado ``no_aplica`` y el motivo (nunca un valor inventado ni un cero).

| Métrica                      | Rango        | Mejor | Qué mide                                              | Aplica a                       |
|------------------------------|--------------|-------|-------------------------------------------------------|--------------------------------|
| Varianza explicada (ratio)   | [0, 1]       | mayor | parte de la variación de los datos que recoge cada    | PCA, TruncatedSVD              |
|                              |              |       | componente                                            |                                |
| Varianza explicada acumulada | [0, 1]       | mayor | suma de las anteriores hasta el componente k          | PCA, TruncatedSVD              |
| Error de reconstrucción      | [0, ∞) / ... | menor | diferencia entre la matriz preparada y la             | PCA, TruncatedSVD, NMF         |
| (RMSE, relativo, R²)         |              |       | reconstruida desde la representación                  | (UMAP: aproximado, no se usa)  |
| Trustworthiness              | [0, 1]       | mayor | ¿los vecinos que aparecen cerca en la representación  | todos                          |
|                              |              |       | eran vecinos en el espacio original? (falsos vecinos) |                                |
| Continuidad                  | [0, 1]       | mayor | ¿los vecinos originales siguen cerca? (vecinos        | todos                          |
|                              |              |       | perdidos); es trustworthiness con los papeles         |                                |
|                              |              |       | intercambiados                                        |                                |
| Conservación de k vecinos    | [0, 1]       | mayor | fracción media de los k vecinos originales que siguen | todos                          |
|                              |              |       | entre los k vecinos de la representación              |                                |
| Divergencia KL               | [0, ∞)       | menor | función que t-SNE minimiza                            | solo t-SNE                     |

Reglas que se cumplen
---------------------
1. **Espacio**: la vecindad original se mide en la matriz preparada del algoritmo y con la métrica del propio
   algoritmo cuando la tiene (t-SNE/UMAP con ``metric``); en la representación se usa la distancia euclídea.
2. **Escala de las medidas**: la varianza explicada de PCA y de TruncatedSVD no son equivalentes (SVD no
   centra); la divergencia KL no se compara entre perplexities distintas; el error de reconstrucción se mide en
   el espacio PREPARADO (escalado), no en unidades originales.
3. **Muestreo**: las métricas de vecindad cuestan O(n²). Por encima de ``max_rows_neighborhood`` se usa una
   muestra aleatoria con semilla fija y queda registrado (``n_evaluated``, ``sampled``).
4. **Validez de k**: ``trustworthiness`` de scikit-learn exige k < n/2. Si no se cumple, la fila queda
   ``no_calculada`` con el motivo.
5. **Sin "mejor método"**: estas medidas no se suman ni se ordenan en una sola puntuación.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

from src.evaluation.clustering_metrics import CALCULATED, NOT_APPLICABLE, NOT_CALCULATED

GB = 1024 ** 3
BYTES_PER_FLOAT = 8
SAFE_METRICS = ("euclidean", "manhattan", "cosine", "chebyshev", "l1", "l2", "cityblock")

# Texto explicativo de cada métrica: nombre, rango, dirección, qué mide, limitaciones.
METRIC_INFO: dict[str, dict[str, str]] = {
    "explained_variance_ratio_total": {
        "name": "Varianza explicada acumulada", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "Parte de la variación de los datos preparados que recogen, juntas, las dimensiones elegidas.",
        "limitations": "Describe variación, no utilidad para tu objetivo; en TruncatedSVD (sin centrar) no equivale a la de PCA."},
    "reconstruction_rmse": {
        "name": "Error de reconstrucción (RMSE)", "range": "[0, ∞)", "direction": "menor es mejor",
        "meaning": "Raíz del error cuadrático medio por celda entre la matriz preparada y la reconstruida.",
        "limitations": "En unidades de la matriz PREPARADA (escalada), no en unidades originales."},
    "reconstruction_rel_error": {
        "name": "Error de reconstrucción relativo", "range": "[0, ∞)", "direction": "menor es mejor",
        "meaning": "Norma de la diferencia dividida por la norma de la matriz preparada.",
        "limitations": "Si los datos no tienen media 0 la norma incluye la media y el error parece pequeño; mira también R²."},
    "reconstruction_r2": {
        "name": "R² de reconstrucción", "range": "(-∞, 1]", "direction": "mayor es mejor",
        "meaning": "1 − (error de reconstrucción / variación de cada columna respecto a su media).",
        "limitations": "En PCA coincide con la varianza explicada acumulada; en NMF y SVD puede ser menor e incluso negativo."},
    "trustworthiness": {
        "name": "Trustworthiness", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "Penaliza los 'falsos vecinos': puntos cercanos en la representación que no lo eran en el espacio original.",
        "limitations": "Mide estructura LOCAL con un k concreto; no dice nada de distancias globales."},
    "continuity": {
        "name": "Continuidad", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "Penaliza los vecinos originales que quedaron lejos en la representación (vecinos perdidos).",
        "limitations": "Mide estructura LOCAL con un k concreto; se calcula como trustworthiness con los papeles intercambiados."},
    "knn_preservation": {
        "name": "Conservación de k vecinos", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "Fracción media de los k vecinos originales que siguen siendo k vecinos en la representación.",
        "limitations": "Más estricta que trustworthiness (no mira rangos); sensible a empates y a la dimensión intrínseca."},
    "kl_divergence": {
        "name": "Divergencia KL (t-SNE)", "range": "[0, ∞)", "direction": "menor es mejor",
        "meaning": "Valor final de la función que t-SNE minimiza entre vecindades originales y del dibujo.",
        "limitations": "No es comparable entre perplexities distintas ni con las otras métricas; no mide la calidad del dibujo por sí sola."},
}


@dataclass
class DRMetricRow:
    """Una métrica de un método de reducción (formato largo, apto para CSV)."""

    algorithm: str
    key: str
    metric: str
    value: float | None
    status: str
    reason: str
    direction: str
    evaluation_space: str
    k: int | None
    n_evaluated: int
    sampled: bool
    note: str = ""


@dataclass
class DimensionalityEvaluation:
    """Resultado de evaluar una representación reducida."""

    algorithm: str
    n_rows: int
    n_features: int
    n_components: int
    evaluation_space: str
    n_evaluated: int
    sampled: bool
    headline_k: int
    rows: list[DRMetricRow] = field(default_factory=list)
    component_rows: list[dict] = field(default_factory=list)
    neighborhood_curve: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def value(self, key: str, k: int | None = None) -> float | None:
        for r in self.rows:
            if r.key == key and r.status == CALCULATED and (k is None or r.k == k):
                return r.value
        return None

    def to_rows(self) -> list[dict]:
        return [r.__dict__.copy() for r in self.rows]


# --------------------------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------------------------
def _row(alg, key, value, status, reason, space, k=None, n_eval=0, sampled=False, note="") -> DRMetricRow:
    info = METRIC_INFO[key]
    return DRMetricRow(alg, key, info["name"], None if value is None else float(value), status, reason,
                       info["direction"], space, k, n_eval, sampled, note)


def _neighborhood_metric(params: dict) -> str:
    """Métrica con la que el algoritmo midió la vecindad original ('euclidean' si no tiene)."""
    metric = params.get("metric", "euclidean")
    return metric if isinstance(metric, str) and metric in SAFE_METRICS else "euclidean"


def _to_dense_if_small(X, limit_gb: float):
    """Devuelve `X` denso si cabe en `limit_gb`; si no, ``None``."""
    if not sp.issparse(X):
        return np.asarray(X, dtype="float64")
    if X.shape[0] * X.shape[1] * BYTES_PER_FLOAT > limit_gb * GB:
        return None
    return np.asarray(X.todense(), dtype="float64")


def _reconstruction_rows(alg, algo_cls, result, X, space, limit_gb) -> list[DRMetricRow]:
    keys = ("reconstruction_rmse", "reconstruction_rel_error", "reconstruction_r2")
    caps = result.capabilities
    if alg == "umap":
        why = "inverse_transform de UMAP es aproximado: no se usa como medida de calidad."
    elif not caps.has_inverse_transform:
        why = "el método no dispone de inverse_transform()."
    else:
        why = ""
    if why:
        return [_row(alg, k, None, NOT_APPLICABLE, why, space) for k in keys]
    dense = _to_dense_if_small(X, limit_gb)
    if dense is None:
        return [_row(alg, k, None, NOT_CALCULATED,
                     f"la matriz densa superaría {limit_gb} GB (validation.max_dense_matrix_gb).", space) for k in keys]
    n = dense.shape[0]
    try:
        back = np.asarray(algo_cls.inverse_prepared(result.model, result.embedding), dtype="float64")
        diff = dense - back
        sse = float((diff ** 2).sum())
        total_norm = float((dense ** 2).sum())
        centered = float(((dense - dense.mean(axis=0)) ** 2).sum())
    except Exception as exc:                                  # noqa: BLE001
        return [_row(alg, k, None, NOT_CALCULATED, f"falló el cálculo ({type(exc).__name__}).", space) for k in keys]
    rows = [_row(alg, "reconstruction_rmse", np.sqrt(sse / dense.size), CALCULATED, "", space, n_eval=n)]
    if total_norm > 0:
        rows.append(_row(alg, "reconstruction_rel_error", np.sqrt(sse / total_norm), CALCULATED, "", space, n_eval=n))
    else:
        rows.append(_row(alg, "reconstruction_rel_error", None, NOT_CALCULATED, "la matriz preparada es toda ceros.", space))
    if centered > 0:
        rows.append(_row(alg, "reconstruction_r2", 1.0 - sse / centered, CALCULATED, "", space, n_eval=n))
    else:
        rows.append(_row(alg, "reconstruction_r2", None, NOT_CALCULATED, "las columnas no varían (varianza total 0).", space))
    return rows


def _knn_preservation(X, Z, k: int, metric: str) -> float:
    """Fracción media de los k vecinos originales que siguen entre los k vecinos de la representación."""
    from sklearn.neighbors import NearestNeighbors

    nn_x = NearestNeighbors(n_neighbors=k + 1, metric=metric, algorithm="brute").fit(X)
    nn_z = NearestNeighbors(n_neighbors=k + 1, metric="euclidean").fit(Z)
    ix = nn_x.kneighbors(X, return_distance=False)[:, 1:]
    iz = nn_z.kneighbors(Z, return_distance=False)[:, 1:]
    hits = [len(set(a.tolist()) & set(b.tolist())) for a, b in zip(ix, iz)]
    return float(np.mean(hits) / k)


def _neighborhood_rows(alg, result, X, space, cfg, params, seed) -> tuple[list[DRMetricRow], list[dict], int, bool]:
    from sklearn.manifold import trustworthiness

    n_total = result.embedding.shape[0]
    cap = cfg["max_rows_neighborhood"]
    sampled = n_total > cap
    if sampled:
        idx = np.sort(np.random.default_rng(seed).choice(n_total, size=cap, replace=False))
        X_eval, Z_eval = X[idx], result.embedding[idx]
    else:
        X_eval, Z_eval = X, result.embedding
    n_eval = int(Z_eval.shape[0])
    metric = _neighborhood_metric(params)
    ks = sorted(set(cfg["neighbors_k_curve"]) | {cfg["headline_k"]})
    rows: list[DRMetricRow] = []
    curve: list[dict] = []
    note = f"muestra de {n_eval} de {n_total} filas (semilla {seed})" if sampled else ""
    for k in ks:
        keys = ("trustworthiness", "continuity", "knn_preservation")
        if 2 * k >= n_eval:
            reason = f"k={k} exige k < n/2 y hay {n_eval} observaciones evaluadas."
            rows += [_row(alg, key, None, NOT_CALCULATED, reason, space, k=k, n_eval=n_eval, sampled=sampled) for key in keys]
            continue
        try:
            t = trustworthiness(X_eval, Z_eval, n_neighbors=k, metric=metric)
            c = trustworthiness(Z_eval, X_eval, n_neighbors=k, metric="euclidean") if metric == "euclidean" else \
                _continuity(X_eval, Z_eval, k, metric)
            p = _knn_preservation(X_eval, Z_eval, k, metric)
        except Exception as exc:                                  # noqa: BLE001
            reason = f"falló el cálculo ({type(exc).__name__})."
            rows += [_row(alg, key, None, NOT_CALCULATED, reason, space, k=k, n_eval=n_eval, sampled=sampled) for key in keys]
            continue
        rows += [_row(alg, "trustworthiness", t, CALCULATED, "", space, k, n_eval, sampled, note),
                 _row(alg, "continuity", c, CALCULATED, "", space, k, n_eval, sampled, note),
                 _row(alg, "knn_preservation", p, CALCULATED, "", space, k, n_eval, sampled, note)]
        curve.append({"algorithm": alg, "k": k, "trustworthiness": float(t), "continuity": float(c),
                      "knn_preservation": float(p), "n_evaluated": n_eval, "sampled": sampled})
    return rows, curve, n_eval, sampled


def _continuity(X, Z, k: int, metric: str) -> float:
    """Continuidad con una métrica de distancia original distinta de la euclídea.

    ``trustworthiness(Z, X)`` de scikit-learn usa la misma métrica en ambos espacios; aquí se calcula con
    la métrica del algoritmo en el espacio original y la euclídea en la representación.
    """
    from sklearn.metrics import pairwise_distances

    n = X.shape[0]
    dist_x = pairwise_distances(X, metric=metric)
    dist_z = pairwise_distances(Z, metric="euclidean")
    np.fill_diagonal(dist_x, np.inf)
    np.fill_diagonal(dist_z, np.inf)
    rank_z = np.argsort(np.argsort(dist_z, axis=1), axis=1) + 1          # rango de cada punto respecto a i en Z
    nn_x = np.argsort(dist_x, axis=1)[:, :k]
    ranks = np.take_along_axis(rank_z, nn_x, axis=1)
    penalty = np.maximum(ranks - k, 0).sum()
    return float(1.0 - 2.0 / (n * k * (2 * n - 3 * k - 1)) * penalty)


# --------------------------------------------------------------------------------------------
# Función principal
# --------------------------------------------------------------------------------------------
def evaluate_dimensionality(result, prepared, algo_cls, settings: dict, seed: int) -> DimensionalityEvaluation:
    """Calcula las métricas aplicables al resultado de un método de reducción.

    ``prepared`` es el `PreparedData` con el que se ajustó (la matriz preparada es el espacio original).
    """
    cfg = settings["evaluation"]["dimensionality_reduction"]
    alg = result.algorithm
    X = prepared.X
    n_rows, n_features = int(X.shape[0]), int(X.shape[1])
    space = f"matriz preparada ({n_rows} x {n_features})"
    rows: list[DRMetricRow] = []
    warnings: list[str] = []
    components: list[dict] = []

    # --- varianza explicada ---------------------------------------------------------------------
    evr = result.extra.get("explained_variance_ratio")
    if evr is not None:
        evr = np.asarray(evr, dtype="float64")
        cum = np.cumsum(evr)
        ev = np.asarray(result.extra.get("explained_variance", np.full(len(evr), np.nan)), dtype="float64")
        for i in range(len(evr)):
            components.append({"algorithm": alg, "component": i + 1, "explained_variance": float(ev[i]),
                               "explained_variance_ratio": float(evr[i]), "cumulative_ratio": float(cum[i])})
        rows.append(_row(alg, "explained_variance_ratio_total", cum[-1], CALCULATED, "", space, n_eval=n_rows,
                         note="; ".join(f"≥{int(t * 100)}%: " + (f"{int(np.argmax(cum >= t)) + 1} comp."
                                                                  if (cum >= t).any() else "no alcanzado")
                                        for t in cfg["variance_thresholds"])))
        if cum[-1] < cfg["min_cumulative_variance_warning"]:
            warnings.append(
                f"Las {len(evr)} dimensiones recogen solo {cum[-1]:.1%} de la varianza (umbral de aviso configurable: "
                f"{cfg['min_cumulative_variance_warning']:.0%}). No es un criterio de calidad: avisa de que la "
                "representación resume poco de la variación de los datos preparados.")
        if alg == "truncated_svd":
            warnings.append("TruncatedSVD no centra los datos: su varianza explicada no es comparable con la de PCA.")
    else:
        rows.append(_row(alg, "explained_variance_ratio_total", None, NOT_APPLICABLE,
                         "el método no es una descomposición lineal con varianza explicada.", space))

    # --- reconstrucción ----------------------------------------------------------------------
    rows += _reconstruction_rows(alg, algo_cls, result, X, space, settings["validation"]["max_dense_matrix_gb"])

    # --- vecindad --------------------------------------------------------------------------------
    nb_rows, curve, n_eval, sampled = _neighborhood_rows(alg, result, X, space, cfg, result.params_used, seed)
    rows += nb_rows
    if sampled:
        warnings.append(f"Las métricas de vecindad se calcularon con una muestra de {n_eval} filas de {n_rows} "
                        f"(evaluation.dimensionality_reduction.max_rows_neighborhood={cfg['max_rows_neighborhood']}).")
    t = next((r.value for r in nb_rows if r.key == "trustworthiness" and r.k == cfg["headline_k"]
              and r.status == CALCULATED), None)
    if t is not None and t < cfg["min_trustworthiness_warning"]:
        warnings.append(f"Trustworthiness con k={cfg['headline_k']} es {t:.3f} (umbral de aviso configurable: "
                        f"{cfg['min_trustworthiness_warning']}): muchos puntos cercanos en la representación no eran "
                        "vecinos en el espacio original.")

    # --- KL (solo t-SNE) -------------------------------------------------------------------------
    if "kl_divergence" in result.extra:
        rows.append(_row(alg, "kl_divergence", result.extra["kl_divergence"], CALCULATED, "", space, n_eval=n_rows,
                         note="no comparable entre perplexities distintas"))
    else:
        rows.append(_row(alg, "kl_divergence", None, NOT_APPLICABLE, "solo t-SNE minimiza una divergencia KL.", space))

    return DimensionalityEvaluation(
        algorithm=alg, n_rows=n_rows, n_features=n_features, n_components=result.n_components,
        evaluation_space=space, n_evaluated=n_eval, sampled=sampled, headline_k=cfg["headline_k"],
        rows=rows, component_rows=components, neighborhood_curve=curve, warnings=warnings)


# --------------------------------------------------------------------------------------------
# Diagnóstico de la matriz preparada (no es una métrica del modelo)
# --------------------------------------------------------------------------------------------
def scree_diagnostic(X, max_components: int = 30) -> dict | None:
    """Varianza explicada de TODOS los componentes de la matriz preparada (diagnóstico, solo matrices densas).

    Sirve para ver cuántas dimensiones tiene realmente la variación de los datos, independientemente de las
    que se hayan pedido. Devuelve ``None`` si la matriz es dispersa.
    """
    if sp.issparse(X):
        return None
    from sklearn.decomposition import PCA

    X = np.asarray(X, dtype="float64")
    k = int(min(max_components, X.shape[0], X.shape[1]))
    if k < 1:
        return None
    pca = PCA(n_components=k, svd_solver="full").fit(X)
    ratio = pca.explained_variance_ratio_
    return {"ratio": ratio, "cumulative": np.cumsum(ratio), "n_features": int(X.shape[1]), "n_shown": k}

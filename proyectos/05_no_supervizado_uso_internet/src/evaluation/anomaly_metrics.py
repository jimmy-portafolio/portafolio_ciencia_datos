"""Evaluación de detectores de anomalías.

Hay dos tipos de medidas y NO se mezclan:

1. **Internas** (no necesitan etiquetas reales): cuántas observaciones se marcaron, qué porcentaje es, cómo se
   distribuyen las puntuaciones y si hay muchos empates. Describen lo que el detector HIZO; no dicen si acertó.
   El porcentaje marcado casi siempre lo decide el supuesto `contamination` (o `nu`): un detector que marca el 5 %
   porque se le pidió el 5 % no demuestra nada sobre la calidad.
2. **Externas** (solo si existe una columna con la etiqueta real y se configuró): ROC-AUC, precisión media,
   precisión/recall/F1 de la marca y precisión entre las k observaciones más anómalas. Se calculan DESPUÉS de
   ajustar, con una columna que ningún detector usó (si la usó, se bloquean por circulares). Miden coincidencia
   con la etiqueta, no causas: una "anomalía" estadística puede ser un caso legítimo y una etiqueta real puede
   ser errónea.

Reglas que se cumplen
---------------------
- Las puntuaciones se usan en su dirección original (más baja = más anómala); ROC-AUC y precisión media usan la
  puntuación cambiada de signo para que "más alto = más anómalo" sin tocar el valor guardado.
- Las puntuaciones de algoritmos distintos no se comparan: aquí cada detector se evalúa solo contra sí mismo y
  contra la etiqueta real.
- Una métrica que no se puede calcular queda como "no_calculada" con su motivo; nunca se inventa un valor.
- Los avisos nombran porcentajes y columnas, nunca valores de registros.
- Ninguna medida elige por sí sola el "mejor" detector.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from src.algorithms.anomaly_detection.base import AnomalyResult
from src.evaluation.clustering_metrics import CALCULATED, NOT_APPLICABLE, NOT_CALCULATED

INTERNAL = "interna"
EXTERNAL = "externa"

REFERENCE_NOT_CONFIGURED = "no_configurada"
REFERENCE_NOT_FOUND = "no_encontrada"
REFERENCE_BLOCKED = "bloqueada"
REFERENCE_SINGLE_CLASS = "una_sola_clase"
REFERENCE_AVAILABLE = "disponible"

QUANTILES = (0, 1, 5, 25, 50, 75, 95, 100)
TIE_WARNING_FRACTION = 0.05

METRIC_INFO: dict[str, dict[str, str]] = {
    "n_anomalies": {
        "name": "Observaciones marcadas", "range": "[0, n]", "direction": "descriptiva",
        "meaning": "Cuántas filas quedaron por debajo del umbral del modelo.",
        "limitations": "Depende del supuesto contamination/nu: no mide calidad."},
    "anomaly_pct": {
        "name": "% marcado", "range": "[0, 100]", "direction": "descriptiva",
        "meaning": "Proporción de filas marcadas.",
        "limitations": "Con contamination numérico coincide con ese valor por construcción."},
    "tied_fraction": {
        "name": "Fracción de puntuaciones empatadas", "range": "[0, 1]", "direction": "menor es más informativa",
        "meaning": "Parte de las filas cuya puntuación se repite en otra fila (duplicados o valores idénticos).",
        "limitations": "Con muchos empates el orden entre filas empatadas es arbitrario."},
    "roc_auc": {
        "name": "ROC-AUC (externa)", "range": "[0, 1]", "direction": "mayor es mejor (0,5 = azar)",
        "meaning": "Probabilidad de que una anomalía real tenga puntuación más anómala que una fila normal.",
        "limitations": "Necesita etiqueta real. No depende del umbral. Con muy pocas anomalías reales es inestable."},
    "average_precision": {
        "name": "Precisión media (externa)", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "Resumen de la precisión a lo largo de todos los umbrales posibles.",
        "limitations": "Necesita etiqueta real. Su valor 'de azar' es la proporción de anomalías reales."},
    "precision": {
        "name": "Precisión de la marca (externa)", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "De las filas marcadas, qué fracción es anomalía real.",
        "limitations": "Depende del umbral elegido (contamination/nu)."},
    "recall": {
        "name": "Recall de la marca (externa)", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "De las anomalías reales, qué fracción quedó marcada.",
        "limitations": "Depende del umbral elegido; se puede subir marcando más, a costa de la precisión."},
    "f1": {
        "name": "F1 de la marca (externa)", "range": "[0, 1]", "direction": "mayor es mejor",
        "meaning": "Media armónica de precisión y recall.",
        "limitations": "Depende del umbral; ignora las verdaderas normales correctamente no marcadas."},
    "precision_at_k": {
        "name": "Precisión entre las k más anómalas (externa)", "range": "[0, 1]",
        "direction": "mayor es mejor",
        "meaning": "Con k = número de anomalías reales: fracción de las k filas de puntuación más baja que son anomalías reales.",
        "limitations": "No depende del umbral. Los empates en la puntuación se resuelven por el orden de las filas."},
}


@dataclass
class AnomalyMetricRow:
    """Una medida de un detector (formato largo, apto para CSV)."""

    algorithm: str
    key: str
    metric: str
    kind: str                    # "interna" o "externa"
    value: float | None
    status: str
    reason: str
    direction: str
    note: str = ""


@dataclass
class ReferenceLabels:
    """Etiqueta real de anomalía para la evaluación EXTERNA (posterior al ajuste)."""

    status: str
    column: str | None = None
    positive_value: object = None
    y_true: np.ndarray | None = None          # bool por fila (alineado con el dataset); False donde `valid` es False
    valid: np.ndarray | None = None           # filas con etiqueta conocida
    message: str = ""

    @property
    def n_positive(self) -> int:
        return 0 if self.y_true is None else int((self.y_true & self.valid).sum())

    @property
    def n_negative(self) -> int:
        return 0 if self.y_true is None else int((~self.y_true & self.valid).sum())


@dataclass
class AnomalyEvaluation:
    """Resultado de evaluar un detector de anomalías."""

    algorithm: str
    n_rows: int
    n_anomalies: int
    n_normal: int
    anomaly_pct: float
    threshold: float
    score_summary: dict[str, float]
    reference: ReferenceLabels
    confusion: dict[str, int] | None = None
    rows: list[AnomalyMetricRow] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def value(self, key: str) -> float | None:
        for r in self.rows:
            if r.key == key and r.status == CALCULATED:
                return r.value
        return None

    def to_rows(self) -> list[dict]:
        return [r.__dict__.copy() for r in self.rows]


def _as_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def label_matches(series: pd.Series, positive) -> pd.Series:
    """Marca las filas cuyo valor equivale a `positive`.

    Si toda la columna (sin contar vacíos) es numérica o booleana y `positive` es un número, compara como número
    (así 1, 1.0 y True coinciden); en otro caso compara como texto sin distinguir mayúsculas ni espacios.
    """
    target = float(positive) if isinstance(positive, bool) else _as_number(positive)
    numeric = series.astype(float) if series.dtype == bool else pd.to_numeric(series, errors="coerce")
    if target is not None and numeric.notna().sum() == series.notna().sum():
        return numeric.eq(target)
    return series.astype(str).str.strip().str.lower().eq(str(positive).strip().lower())


def resolve_reference(df: pd.DataFrame, settings: dict, used_columns: list[str]) -> ReferenceLabels:
    """Lee la etiqueta real configurada, SOLO para evaluar después de ajustar.

    Se bloquea si algún detector usó esa columna como variable (la evaluación sería circular).
    """
    cfg = settings["evaluation"]["anomaly_detection"]
    column = cfg.get("reference_label_column")
    positive = cfg.get("reference_label_positive")
    if not column:
        return ReferenceLabels(REFERENCE_NOT_CONFIGURED, message="No se configuró una etiqueta real: no hay evaluación externa.")
    if column not in df.columns:
        return ReferenceLabels(REFERENCE_NOT_FOUND, column, positive,
                               message=f"La columna de referencia '{column}' no existe en el dataset: se omite la evaluación externa.")
    if column in used_columns:
        return ReferenceLabels(
            REFERENCE_BLOCKED, column, positive,
            message=(f"La columna de referencia '{column}' es una variable que usa algún detector: evaluar contra ella sería "
                     "circular. Se omite la evaluación externa (declárala como auxiliar o exclúyela)."))
    series = df[column]
    valid = series.notna().to_numpy()
    y_true = label_matches(series, positive).to_numpy(dtype=bool) & valid
    ref = ReferenceLabels(REFERENCE_AVAILABLE, column, positive, y_true, valid)
    if ref.n_positive == 0 or ref.n_negative == 0:
        ref.status = REFERENCE_SINGLE_CLASS
        ref.message = (f"La columna de referencia '{column}' tiene una sola clase tras aplicar el valor positivo "
                       f"({positive!r}): hay {ref.n_positive} anomalías reales y {ref.n_negative} normales; "
                       "las medidas externas no se pueden calcular.")
    return ref


def _row(algorithm, key, value, kind, status=CALCULATED, reason="", note="") -> AnomalyMetricRow:
    info = METRIC_INFO.get(key, {})
    name = info.get("name", key)
    return AnomalyMetricRow(algorithm, key, name, kind, value, status, reason, info.get("direction", ""), note)


def evaluate_anomalies(result: AnomalyResult, settings: dict, reference: ReferenceLabels | None = None) -> AnomalyEvaluation:
    """Calcula las medidas internas y, si hay etiqueta real utilizable, las externas."""
    cfg = settings["evaluation"]["anomaly_detection"]
    alg = result.algorithm
    scores = result.scores
    n = result.n_rows
    n_anom = result.n_anomalies
    pct = 100.0 * n_anom / n if n else 0.0
    summary = {f"p{q:02d}" if 0 < q < 100 else ("min" if q == 0 else "max"): float(np.percentile(scores, q))
               for q in QUANTILES}
    reference = reference or ReferenceLabels(REFERENCE_NOT_CONFIGURED)
    ev = AnomalyEvaluation(algorithm=alg, n_rows=n, n_anomalies=n_anom, n_normal=n - n_anom, anomaly_pct=pct,
                           threshold=result.threshold, score_summary=summary, reference=reference)

    ev.rows += [_row(alg, "n_anomalies", float(n_anom), INTERNAL), _row(alg, "anomaly_pct", pct, INTERNAL)]
    tied = 1.0 - len(np.unique(scores)) / n if n else 0.0
    ev.rows.append(_row(alg, "tied_fraction", float(tied), INTERNAL))
    for name, value in summary.items():
        ev.rows.append(AnomalyMetricRow(alg, f"score_{name}", f"Puntuación original ({name})", INTERNAL, value, CALCULATED, "",
                                        "descriptiva", "Escala propia de este algoritmo; no comparable con otros."))

    # ------------------------------------------------------------------ avisos internos
    if n_anom == 0:
        ev.warnings.append("No se marcó ninguna observación: el umbral dejó todo como normal.")
    elif pct > float(cfg["max_flagged_pct_warning"]):
        ev.warnings.append(f"Se marcó el {pct:.1f} % de las observaciones, por encima del umbral de aviso "
                           f"({cfg['max_flagged_pct_warning']:g} %): revisa contamination/nu; marcar tanto deja de ser 'raro'.")
    if tied > TIE_WARNING_FRACTION:
        ev.warnings.append(f"{100 * tied:.1f} % de las puntuaciones están empatadas (duplicados o valores idénticos): "
                           "el orden entre filas empatadas es arbitrario.")

    # ------------------------------------------------------------------ externas
    if reference.status != REFERENCE_AVAILABLE:
        reason = reference.message
        status = NOT_APPLICABLE if reference.status == REFERENCE_NOT_CONFIGURED else NOT_CALCULATED
        for key in ("roc_auc", "average_precision", "precision", "recall", "f1", "precision_at_k"):
            ev.rows.append(_row(alg, key, None, EXTERNAL, status, reason))
        if reference.status != REFERENCE_NOT_CONFIGURED:
            ev.warnings.append(reason)
        return ev

    valid = reference.valid
    y = reference.y_true[valid]
    s = scores[valid]
    flagged = result.is_anomaly[valid]
    tp = int((flagged & y).sum())
    fp = int((flagged & ~y).sum())
    fn = int((~flagged & y).sum())
    tn = int((~flagged & ~y).sum())
    ev.confusion = {"true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
                    "n_reference_positive": int(y.sum()), "n_reference_negative": int((~y).sum()),
                    "n_without_label": int((~valid).sum())}
    ev.rows.append(_row(alg, "roc_auc", float(roc_auc_score(y, -s)), EXTERNAL))
    ev.rows.append(_row(alg, "average_precision", float(average_precision_score(y, -s)), EXTERNAL,
                        note=f"Valor de azar ≈ {y.mean():.3f} (proporción de anomalías reales)."))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    ev.rows.append(_row(alg, "precision", precision, EXTERNAL, CALCULATED if precision is not None else NOT_CALCULATED,
                        "" if precision is not None else "no se marcó ninguna observación"))
    ev.rows.append(_row(alg, "recall", recall, EXTERNAL))
    ev.rows.append(_row(alg, "f1", f1, EXTERNAL, CALCULATED if f1 is not None else NOT_CALCULATED,
                        "" if f1 is not None else "no hay marcas ni anomalías reales"))
    k = int(y.sum())
    order = np.argsort(s, kind="mergesort")[:k]
    ev.rows.append(_row(alg, "precision_at_k", float(y[order].mean()), EXTERNAL,
                        note=f"k = {k} (número de anomalías reales)."))
    return ev

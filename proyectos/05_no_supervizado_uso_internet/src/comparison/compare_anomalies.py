"""Comparación entre los detectores de anomalías ejecutados.

Qué hace
--------
* Tabla resumen: modo (outlier / novelty), número y porcentaje de filas marcadas, cómo se fijó el umbral,
  si puntúa datos nuevos, columnas usadas, tiempo y memoria.
* **Coincidencias entre las marcas**: índice de Jaccard entre cada par de conjuntos marcados.
* **Coincidencias entre los órdenes**: de las k filas más anómalas de cada detector, cuántas coinciden (k configurable),
  y la correlación de rangos de Spearman entre sus puntuaciones (solo el ORDEN; el valor de la puntuación se ignora).
* **Consenso por fila**: cuántos detectores marcaron cada observación y cuáles. Es un recuento de coincidencias,
  no una probabilidad de ser anomalía real.
* Medidas externas lado a lado, solo si se configuró una etiqueta real (cada una calculada contra esa etiqueta).

Qué NO hace
-----------
- **No compara puntuaciones**: Isolation Forest (≈ −1…0), LOF (−1 = normal), One-Class SVM (positivas) y Elliptic Envelope
  (−distancia² de Mahalanobis) tienen escalas distintas. Promediarlas o ponerlas en un mismo eje carece de sentido.
- **No elige un "mejor" detector.** El número de filas marcadas lo decide en gran parte `contamination`/`nu`; los
  detectores miran cosas distintas (aislamiento, densidad local, frontera, distancia a una elipse); y sin etiqueta real
  no hay un criterio objetivo de acierto. Incluso con etiqueta real, una sola medida no decide.
- No elimina filas ni decide cuáles son errores.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.algorithms.anomaly_detection.base import MODE_TEXT, AnomalyResult
from src.evaluation.anomaly_metrics import AnomalyEvaluation

EXTERNAL_KEYS = ("roc_auc", "average_precision", "precision", "recall", "f1", "precision_at_k")


@dataclass
class AnomalyEntry:
    algorithm: str
    display_name: str
    result: AnomalyResult
    evaluation: AnomalyEvaluation
    prepared: object


@dataclass
class AnomalyComparison:
    summary: pd.DataFrame
    external: pd.DataFrame
    jaccard: pd.DataFrame
    topk_overlap: pd.DataFrame
    rank_correlation: pd.DataFrame
    consensus: pd.DataFrame            # una fila por observación (mismo orden que el dataset)
    top_k: int = 0
    warnings: list[str] = field(default_factory=list)


def _used_columns(entry: AnomalyEntry) -> list[str]:
    sel = getattr(entry.prepared.preparer, "selection", None)
    return list(sel.used) if sel is not None else []


def _matrix(names: list[str], func) -> pd.DataFrame:
    values = np.full((len(names), len(names)), np.nan)
    for i in range(len(names)):
        for j in range(len(names)):
            values[i, j] = func(i, j)
    return pd.DataFrame(values, index=names, columns=names)


def compare_anomalies(entries: list[AnomalyEntry], settings: dict) -> AnomalyComparison:
    names = [e.display_name for e in entries]
    n = entries[0].result.n_rows
    k = max(1, min(int(settings["evaluation"]["anomaly_detection"]["agreement_top_k"]), n))
    flags = [np.asarray(e.result.is_anomaly, dtype=bool) for e in entries]
    scores = [np.asarray(e.result.scores, dtype="float64") for e in entries]
    top = [set(np.argsort(s, kind="mergesort")[:k].tolist()) for s in scores]

    def jaccard(i, j):
        union = int((flags[i] | flags[j]).sum())
        return float((flags[i] & flags[j]).sum() / union) if union else np.nan

    def topk(i, j):
        return len(top[i] & top[j]) / k

    def rho(i, j):
        if i == j:
            return 1.0
        if np.ptp(scores[i]) == 0 or np.ptp(scores[j]) == 0:
            return np.nan
        return float(spearmanr(scores[i], scores[j])[0])

    rows = []
    for e in entries:
        r, caps = e.result, e.result.capabilities
        rows.append({
            "algoritmo": e.display_name, "modo": MODE_TEXT.get(r.detection_mode, r.detection_mode),
            "n_anomalias": r.n_anomalies, "porcentaje_marcado": round(100 * r.anomaly_fraction, 3),
            "umbral_original": r.threshold, "regla_del_umbral": r.threshold_rule,
            "puntuacion_original": r.score_name, "direccion": "más baja = más anómala",
            "puntua_datos_nuevos": caps.has_score_samples, "reutilizable": caps.reusable,
            "escalado_numerico": e.prepared.profile.numeric_scaling, "columnas_usadas": ", ".join(_used_columns(e)),
            "tiempo_ajuste_s": round(r.fit_seconds, 4),
            "pico_memoria_mb": None if r.peak_memory_mb is None else round(r.peak_memory_mb, 2),
            # columnas internas para los gráficos
            "display_name": e.display_name, "n_anomalies": r.n_anomalies, "anomaly_pct": 100 * r.anomaly_fraction})
    summary = pd.DataFrame(rows)

    ext_rows = []
    for e in entries:
        row = {"algoritmo": e.display_name}
        for key in EXTERNAL_KEYS:
            row[key] = e.evaluation.value(key)
        ext_rows.append(row)
    external = pd.DataFrame(ext_rows)

    stack = np.vstack(flags)
    flagged_by = [", ".join(entries[i].display_name for i in range(len(entries)) if stack[i, row]) for row in range(n)]
    consensus = pd.DataFrame({"n_algorithms_flagged": stack.sum(axis=0).astype(int),
                              "n_algorithms_compared": len(entries), "flagged_by": flagged_by})

    warnings = [
        "Las puntuaciones de algoritmos distintos tienen escalas y significados propios: NO se comparan ni se promedian. "
        "Se comparan los conjuntos marcados y los órdenes.",
        "Esta comparación no elige un 'mejor' detector: el número de marcas lo decide en gran parte contamination/nu y "
        "cada algoritmo detecta un tipo distinto de rareza.",
    ]
    pcts = summary["porcentaje_marcado"]
    if len(entries) > 1 and pcts.max() - pcts.min() > 1.0:
        warnings.append(f"Los detectores marcaron porcentajes distintos ({pcts.min():.1f} %–{pcts.max():.1f} %): el índice de "
                        "Jaccard penaliza esa diferencia aunque ordenen parecido. Mira también el solapamiento top-k y la "
                        "correlación de rangos.")
    used = {e.display_name: set(_used_columns(e)) for e in entries}
    if len({frozenset(v) for v in used.values()}) > 1:
        detail = "; ".join(f"{name}: {len(cols)} variables" for name, cols in used.items())
        warnings.append(f"Los detectores no usaron las mismas variables ({detail}): ven datos distintos y no son del todo "
                        "comparables (por ejemplo, Elliptic Envelope solo admite numéricas).")
    if any(not e.result.capabilities.has_score_samples for e in entries):
        warnings.append("Algún detector (LOF con novelty=false) solo detecta atípicos en estos datos y no puede puntuar "
                        "observaciones nuevas; los demás sí.")
    if len(entries) < 2:
        warnings.append("Solo se ejecutó un detector: no hay nada con qué compararlo.")
    return AnomalyComparison(
        summary=summary, external=external, jaccard=_matrix(names, jaccard), topk_overlap=_matrix(names, topk),
        rank_correlation=_matrix(names, rho), consensus=consensus, top_k=k, warnings=warnings)


def _table(df: pd.DataFrame, floatfmt: str = "{:.2f}") -> list[str]:
    names = list(df.columns)
    out = ["| | " + " | ".join(names) + " |", "|---|" + "|".join("---:" for _ in names) + "|"]
    for a in df.index:
        out.append(f"| {a} | " + " | ".join("—" if pd.isna(v) else floatfmt.format(v) for v in df.loc[a]) + " |")
    return out


def render_anomaly_comparison_markdown(cmp: AnomalyComparison) -> str:
    out = ["# Comparación de detectores de anomalías", "", "## Avisos de comparabilidad", ""]
    out += [f"- {w}" for w in cmp.warnings] + ["", "## Resumen", ""]
    cols = ["algoritmo", "modo", "n_anomalias", "porcentaje_marcado", "puntua_datos_nuevos", "reutilizable",
            "escalado_numerico", "tiempo_ajuste_s", "pico_memoria_mb"]
    out += ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in cmp.summary[cols].iterrows():
        out.append("| " + " | ".join("—" if pd.isna(v) else str(v) for v in r) + " |")
    out += ["", "La regla del umbral de cada detector y las variables que usó están en `anomaly_comparison_summary.csv`.", ""]
    if len(cmp.jaccard) > 1:
        out += ["## Coincidencia entre las observaciones marcadas (índice de Jaccard)", "",
                "Intersección / unión de los conjuntos marcados (1 = mismo conjunto, 0 = ninguna en común; «—» = ninguno marcó nada).", ""]
        out += _table(cmp.jaccard) + [""]
        out += [f"## Coincidencia entre las {cmp.top_k} observaciones más anómalas de cada detector", "",
                "Fracción de esas filas que coincide (no depende de contamination/nu).", ""]
        out += _table(cmp.topk_overlap) + [""]
        out += ["## Correlación de rangos de Spearman entre las puntuaciones", "",
                "Solo compara el ORDEN de las filas (no los valores): 1 = mismo orden, 0 = sin relación, −1 = orden inverso.", ""]
        out += _table(cmp.rank_correlation) + [""]
    counts = cmp.consensus["n_algorithms_flagged"].value_counts().sort_index()
    out += ["## Consenso por observación", "", "| Marcada por | Observaciones |", "|--:|--:|"]
    out += [f"| {int(k)} de {int(cmp.consensus['n_algorithms_compared'].iloc[0])} detectores | {int(v)} |" for k, v in counts.items()]
    out += ["", "El recuento por fila está en `enriched_dataset/anomaly_flags_scores.csv`. Que varios detectores coincidan "
                "no prueba que la fila sea un error o un fraude.", ""]
    if cmp.external[list(cmp.external.columns[1:])].notna().any().any():
        out += ["## Medidas externas (contra la etiqueta real configurada)", "",
                "Calculadas DESPUÉS de ajustar; ninguna decide por sí sola cuál es mejor.", ""]
        ext = cmp.external.set_index("algoritmo")
        out += _table(ext, "{:.3f}") + [""]
    return "\n".join(out)


"""Comparación entre los algoritmos de clustering ejecutados.

Qué hace
--------
* Tabla resumen: parámetros, perfil de preparación, columnas usadas, espacio de evaluación, nº de grupos,
  % de ruido, tiempo y memoria.
* Métricas internas lado a lado, con su espacio de evaluación al lado.
* Concordancia entre agrupamientos: **ARI** (Adjusted Rand Index) y **NMI** (información mutua normalizada)
  entre cada par de algoritmos. ARI = 1 significa la misma partición; ≈ 0, el nivel de una asignación al azar.
  Solo se comparan las observaciones que NINGUNO de los dos marcó como ruido (se informa cuántas son).
* Avisos sobre todo lo que hace que dos resultados NO sean directamente comparables.

Qué NO hace
-----------
**No elige un "mejor" modelo.** Las métricas internas miden cosas distintas, dependen del espacio, del escalado,
de la codificación, de las variables usadas y del número de grupos. Un valor de Silhouette en el espacio de
K-means no se puede comparar con el de K-Prototypes (otra distancia) ni con el de DBSCAN sin su ruido. La
decisión final depende del objetivo del análisis y de la interpretación de los grupos.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from src.algorithms.base import NOISE_LABEL, ClusteringResult, PreparedData
from src.evaluation.clustering_metrics import ClusteringEvaluation

METRIC_ORDER = ("silhouette", "davies_bouldin", "calinski_harabasz", "cost", "aic", "bic", "cophenetic_correlation")


@dataclass
class ComparisonEntry:
    """Todo lo que la comparación necesita saber de un algoritmo ya ejecutado."""

    algorithm: str
    display_name: str
    result: ClusteringResult
    evaluation: ClusteringEvaluation
    prepared: PreparedData


@dataclass
class ComparisonResult:
    summary: pd.DataFrame
    metrics: pd.DataFrame                     # formato ancho: una fila por algoritmo
    ari: pd.DataFrame
    nmi: pd.DataFrame
    n_common: pd.DataFrame
    warnings: list[str] = field(default_factory=list)


def _used_columns(entry: ComparisonEntry) -> list[str]:
    sel = getattr(entry.prepared.preparer, "selection", None)
    return list(sel.used) if sel is not None else []


def agreement(labels_a: np.ndarray, labels_b: np.ndarray) -> tuple[float | None, float | None, int]:
    """(ARI, NMI, nº de observaciones comparadas) sin las observaciones que cualquiera marcó como ruido."""
    both = (labels_a != NOISE_LABEL) & (labels_b != NOISE_LABEL)
    n = int(both.sum())
    if n < 2:
        return None, None, n
    a, b = labels_a[both], labels_b[both]
    return float(adjusted_rand_score(a, b)), float(normalized_mutual_info_score(a, b)), n


def compare_clusterings(entries: list[ComparisonEntry]) -> ComparisonResult:
    names = [e.algorithm for e in entries]
    rows, metric_rows, warnings = [], [], []
    for e in entries:
        p, ev, r = e.prepared.profile, e.evaluation, e.result
        rows.append({
            "algoritmo": e.algorithm, "nombre": e.display_name, "grupos": ev.n_clusters,
            "ruido_pct": round(ev.noise_pct, 2), "observaciones_evaluadas": ev.n_evaluated,
            "politica_ruido": ev.noise_policy, "espacio_evaluacion": ev.evaluation_space,
            "representacion": p.representation, "escalado_numerico": p.numeric_scaling,
            "codificacion_categorica": p.categorical_encoding, "columnas_usadas": ", ".join(_used_columns(e)),
            "tiempo_ajuste_s": round(r.fit_seconds, 4),
            "pico_memoria_mb": None if r.peak_memory_mb is None else round(r.peak_memory_mb, 2),
            "parametros": "; ".join(f"{k}={v}" for k, v in sorted(r.params_used.items(), key=lambda kv: kv[0])),
        })
        m = {"algoritmo": e.algorithm}
        for key in METRIC_ORDER:
            m[key] = ev.value(key)
        m["espacio_evaluacion"] = ev.evaluation_space
        metric_rows.append(m)
    summary = pd.DataFrame(rows)
    metrics = pd.DataFrame(metric_rows)

    n = len(entries)
    ari = pd.DataFrame(np.nan, index=names, columns=names)
    nmi = ari.copy()
    common = pd.DataFrame(0, index=names, columns=names, dtype="int64")
    for i, a in enumerate(entries):
        for j, b in enumerate(entries):
            if i == j:
                ari.iloc[i, j] = nmi.iloc[i, j] = 1.0
                common.iloc[i, j] = int((a.result.labels != NOISE_LABEL).sum())
                continue
            if j < i:
                ari.iloc[i, j], nmi.iloc[i, j], common.iloc[i, j] = ari.iloc[j, i], nmi.iloc[j, i], common.iloc[j, i]
                continue
            ar, nm, k = agreement(a.result.labels, b.result.labels)
            ari.iloc[i, j] = np.nan if ar is None else ar
            nmi.iloc[i, j] = np.nan if nm is None else nm
            common.iloc[i, j] = k

    # ---- avisos de comparabilidad
    warnings.append("Esta comparación NO elige un mejor modelo: las métricas internas miden aspectos distintos y "
                    "dependen del espacio, la preparación y el número de grupos.")
    if n < 2:
        warnings.append("Solo hay un algoritmo: no hay nada que comparar (se listan sus resultados).")
    spaces = summary["espacio_evaluacion"].unique().tolist()
    if len(spaces) > 1:
        warnings.append("Las métricas se calcularon en ESPACIOS DISTINTOS (" + ", ".join(spaces) + "): sus valores "
                        "(Silhouette, Davies-Bouldin, Calinski-Harabasz) no son directamente comparables.")
    if summary["escalado_numerico"].nunique() > 1 or summary["codificacion_categorica"].nunique() > 1 \
            or summary["representacion"].nunique() > 1:
        warnings.append("Los algoritmos usaron preparaciones distintas (escalado, codificación o representación): "
                        "cada uno vio los datos de forma diferente.")
    col_sets = {e.algorithm: set(_used_columns(e)) for e in entries}
    if len({frozenset(v) for v in col_sets.values()}) > 1:
        union = set().union(*col_sets.values())
        for alg, cols in col_sets.items():
            miss = sorted(union - cols)
            if miss:
                warnings.append(f"{alg} NO usó estas columnas que otros sí usaron: {', '.join(miss)}.")
    if summary["grupos"].nunique() > 1:
        warnings.append("Los algoritmos produjeron distinto número de grupos; Silhouette, Davies-Bouldin y "
                        "Calinski-Harabasz dependen de ese número.")
    if summary["politica_ruido"].isin(["excluido", "incluido"]).any() and summary["ruido_pct"].gt(0).any():
        warnings.append("Algunos algoritmos marcaron ruido: sus métricas se calcularon con otro conjunto de "
                        "observaciones (columna observaciones_evaluadas) y el ARI/NMI excluye ese ruido.")
    if metrics[["cost"]].notna().sum().iloc[0] > 1:
        warnings.append("El coste/inercia lo define cada algoritmo; no se compara entre algoritmos.")
    return ComparisonResult(summary=summary, metrics=metrics, ari=ari, nmi=nmi, n_common=common, warnings=warnings)


def render_comparison_markdown(cmp: ComparisonResult) -> str:
    out = ["# Comparación de algoritmos de clustering", ""]
    out.append("## Avisos de comparabilidad")
    out.append("")
    out.extend(f"- {w}" for w in cmp.warnings)
    out.append("")
    out.append("## Resumen")
    out.append("")
    cols = ["algoritmo", "grupos", "ruido_pct", "espacio_evaluacion", "escalado_numerico",
            "codificacion_categorica", "tiempo_ajuste_s", "pico_memoria_mb"]
    out.append("| " + " | ".join(cols) + " |")
    out.append("|" + "|".join("---" for _ in cols) + "|")
    for _, r in cmp.summary[cols].iterrows():
        out.append("| " + " | ".join("—" if pd.isna(v) else str(v) for v in r) + " |")
    out.append("")
    out.append("## Métricas internas (cada fila en su propio espacio)")
    out.append("")
    mcols = [c for c in cmp.metrics.columns if c not in ("espacio_evaluacion",)]
    out.append("| " + " | ".join(mcols + ["espacio_evaluacion"]) + " |")
    out.append("|" + "|".join("---" for _ in mcols + ["x"]) + "|")
    for _, r in cmp.metrics.iterrows():
        cells = [r["algoritmo"]] + ["—" if pd.isna(r[c]) else f"{r[c]:.4g}" for c in mcols[1:]]
        out.append("| " + " | ".join(cells + [str(r["espacio_evaluacion"])]) + " |")
    out.append("")
    out.append("«—» = no calculada o no aplica (el motivo está en `metrics/clustering_metrics.csv`).")
    out.append("")
    if len(cmp.ari) > 1:
        out.append("## Concordancia entre agrupamientos (ARI)")
        out.append("")
        out.append("ARI = 1: misma partición; ≈ 0: nivel del azar. Solo observaciones agrupadas por ambos algoritmos.")
        out.append("")
        names = list(cmp.ari.index)
        out.append("| | " + " | ".join(names) + " |")
        out.append("|---|" + "|".join("---:" for _ in names) + "|")
        for a in names:
            out.append(f"| {a} | " + " | ".join("—" if pd.isna(cmp.ari.loc[a, b]) else f"{cmp.ari.loc[a, b]:.2f}"
                                                  for b in names) + " |")
        out.append("")
    return "\n".join(out)

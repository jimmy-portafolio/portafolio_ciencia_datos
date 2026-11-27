"""Comparación entre los métodos de reducción de dimensionalidad ejecutados.

Qué hace
--------
* Tabla resumen: tipo (lineal / no lineal), dimensiones, perfil de preparación, columnas usadas, capacidades
  con datos nuevos, tiempo y memoria.
* Medidas de calidad lado a lado, cada una en el espacio de su propio método, con las que NO aplican como «—».
* Conservación de vecindad frente a k (curvas) de todos los métodos.
* **Solapamiento de vecindades** entre cada par de representaciones: fracción media de los k vecinos de una
  observación que coinciden en las dos representaciones. Los ejes de métodos distintos no se pueden comparar
  (cada uno define los suyos), pero la estructura de vecinos sí; un valor alto indica que dos métodos
  "ven" casi las mismas vecindades.
* Avisos de comparabilidad.

Qué NO hace
-----------
**No elige un "mejor" método.** Cada medida tiene un significado distinto: la varianza explicada solo existe
en PCA y TruncatedSVD (y no es equivalente entre ellos); el error de reconstrucción no existe en t-SNE ni en
UMAP; la divergencia KL solo en t-SNE. Además, un método de visualización (t-SNE, UMAP) y una representación
reutilizable (PCA, SVD, NMF) responden a objetivos distintos. La decisión depende del objetivo del análisis.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

from src.algorithms.dimensionality.base import DimensionalityResult
from src.evaluation.dimensionality_metrics import DimensionalityEvaluation

METRIC_COLUMNS = ("explained_variance_ratio_total", "reconstruction_r2", "reconstruction_rmse",
                  "reconstruction_rel_error", "trustworthiness", "continuity", "knn_preservation", "kl_divergence")


@dataclass
class RepresentationEntry:
    """Todo lo que la comparación necesita saber de un método ya ejecutado."""

    algorithm: str
    display_name: str
    linear: bool
    result: DimensionalityResult
    evaluation: DimensionalityEvaluation
    prepared: object


@dataclass
class RepresentationComparison:
    summary: pd.DataFrame
    metrics: pd.DataFrame
    curves: pd.DataFrame
    overlap: pd.DataFrame
    warnings: list[str] = field(default_factory=list)


def _used_columns(entry: RepresentationEntry) -> list[str]:
    sel = getattr(entry.prepared.preparer, "selection", None)
    return list(sel.used) if sel is not None else []


def neighbor_overlap(z_a: np.ndarray, z_b: np.ndarray, k: int) -> float | None:
    """Fracción media de los k vecinos de cada observación que coinciden en las representaciones A y B."""
    n = z_a.shape[0]
    if n < 3 or k < 1 or k >= n:
        return None
    ia = NearestNeighbors(n_neighbors=k + 1).fit(z_a).kneighbors(z_a, return_distance=False)[:, 1:]
    ib = NearestNeighbors(n_neighbors=k + 1).fit(z_b).kneighbors(z_b, return_distance=False)[:, 1:]
    return float(np.mean([len(set(a.tolist()) & set(b.tolist())) / k for a, b in zip(ia, ib)]))


def compare_representations(entries: list[RepresentationEntry], settings: dict, seed: int) -> RepresentationComparison:
    cfg = settings["evaluation"]["dimensionality_reduction"]
    k = cfg["headline_k"]
    names = [e.algorithm for e in entries]
    rows, metric_rows, curve_rows, warnings = [], [], [], []
    for e in entries:
        p, r, ev = e.prepared.profile, e.result, e.evaluation
        caps = r.capabilities
        rows.append({
            "algoritmo": e.algorithm, "nombre": e.display_name, "tipo": "lineal" if e.linear else "no lineal",
            "dimensiones": r.n_components, "columnas_preparadas": ev.n_features,
            "escalado_numerico": p.numeric_scaling, "codificacion_categorica": p.categorical_encoding,
            "representacion": p.representation, "columnas_usadas": ", ".join(_used_columns(e)),
            "transform_datos_nuevos": caps.has_transform, "transform_aproximado": e.algorithm == "umap",
            "inverse_transform": caps.has_inverse_transform, "solo_fit_transform": caps.only_fit_transform,
            "reutilizable": caps.reusable, "tiempo_ajuste_s": round(r.fit_seconds, 4),
            "pico_memoria_mb": None if r.peak_memory_mb is None else round(r.peak_memory_mb, 2),
            "parametros": "; ".join(f"{a}={b}" for a, b in sorted(r.params_used.items())),
        })
        m = {"algoritmo": e.algorithm}
        for key in METRIC_COLUMNS:
            m[key] = ev.value(key, k=k) if key in ("trustworthiness", "continuity", "knn_preservation") else ev.value(key)
        m["k_vecindad"] = k
        m["observaciones_evaluadas"] = ev.n_evaluated
        m["espacio_evaluacion"] = ev.evaluation_space
        metric_rows.append(m)
        curve_rows += ev.neighborhood_curve
    summary, metrics = pd.DataFrame(rows), pd.DataFrame(metric_rows)
    curves = pd.DataFrame(curve_rows)

    # ---- solapamiento de vecindades (muestra con semilla fija si hay muchas filas)
    n = entries[0].result.embedding.shape[0]
    cap = cfg["max_rows_neighborhood"]
    idx = np.arange(n) if n <= cap else np.sort(np.random.default_rng(seed).choice(n, size=cap, replace=False))
    overlap = pd.DataFrame(np.nan, index=names, columns=names)
    for i, a in enumerate(entries):
        for j, b in enumerate(entries):
            if j < i:
                overlap.iloc[i, j] = overlap.iloc[j, i]
            elif i == j:
                overlap.iloc[i, j] = 1.0
            else:
                v = neighbor_overlap(a.result.embedding[idx], b.result.embedding[idx], k)
                overlap.iloc[i, j] = np.nan if v is None else v

    # ---- avisos de comparabilidad
    warnings.append("Esta comparación NO elige un mejor método: las medidas son distintas, no todas existen en todos "
                    "los métodos y dependen del objetivo (visualizar, resumir, reutilizar con datos nuevos).")
    if len(entries) < 2:
        warnings.append("Solo hay un método: no hay nada que comparar (se listan sus resultados).")
    if summary["dimensiones"].nunique() > 1:
        warnings.append("Los métodos produjeron distinto número de dimensiones: la varianza explicada, el error de "
                        "reconstrucción y la vecindad dependen de ese número.")
    if summary["escalado_numerico"].nunique() > 1 or summary["codificacion_categorica"].nunique() > 1 \
            or summary["representacion"].nunique() > 1:
        warnings.append("Los métodos usaron preparaciones distintas (escalado, codificación o representación): la "
                        "vecindad 'original' de cada uno se mide en SU propia matriz preparada.")
    col_sets = {e.algorithm: set(_used_columns(e)) for e in entries}
    if len({frozenset(v) for v in col_sets.values()}) > 1:
        union = set().union(*col_sets.values())
        for alg, cols in col_sets.items():
            miss = sorted(union - cols)
            if miss:
                warnings.append(f"{alg} NO usó estas columnas que otros sí usaron: {', '.join(miss)}.")
    if "pca" in names and "truncated_svd" in names:
        warnings.append("La varianza explicada de PCA y de TruncatedSVD no es equivalente (SVD no centra los datos).")
    if any(not e.linear for e in entries) and any(e.linear for e in entries):
        warnings.append("Se mezclan métodos lineales y no lineales: los primeros ofrecen pesos por variable; los "
                        "segundos solo describen vecindad local y sus ejes no tienen significado propio.")
    for e in entries:
        if e.result.capabilities.only_fit_transform:
            warnings.append(f"{e.algorithm}: solo fit_transform; no proyecta datos nuevos ni se guarda como modelo.")
        if e.algorithm == "umap":
            warnings.append("umap: transform() aproximado; no reproduce exactamente la representación de entrenamiento.")
    if metrics["observaciones_evaluadas"].nunique() > 1:
        warnings.append("Las medidas de vecindad se calcularon con distinto número de observaciones.")
    if n > cap:
        warnings.append(f"El solapamiento de vecindades usa una muestra de {cap} de {n} observaciones (semilla {seed}).")
    return RepresentationComparison(summary=summary, metrics=metrics, curves=curves, overlap=overlap, warnings=warnings)


def render_comparison_markdown(cmp: RepresentationComparison, k: int) -> str:
    out = ["# Comparación de métodos de reducción de dimensionalidad", "", "## Avisos de comparabilidad", ""]
    out += [f"- {w}" for w in cmp.warnings] + ["", "## Resumen", ""]
    cols = ["algoritmo", "tipo", "dimensiones", "columnas_preparadas", "escalado_numerico", "transform_datos_nuevos",
            "inverse_transform", "reutilizable", "tiempo_ajuste_s", "pico_memoria_mb"]
    out += ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in cmp.summary[cols].iterrows():
        out.append("| " + " | ".join("—" if pd.isna(v) else str(v) for v in r) + " |")
    out += ["", f"## Medidas de calidad (vecindad con k={k}; cada fila en su propio espacio)", ""]
    mcols = ["algoritmo"] + list(METRIC_COLUMNS) + ["observaciones_evaluadas"]
    out += ["| " + " | ".join(mcols) + " |", "|" + "|".join("---" for _ in mcols) + "|"]
    for _, r in cmp.metrics.iterrows():
        cells = [str(r["algoritmo"])] + ["—" if pd.isna(r[c]) else f"{r[c]:.4g}" for c in mcols[1:]]
        out.append("| " + " | ".join(cells) + " |")
    out += ["", "«—» = no calculada o no aplica a ese método (el motivo está en "
                "`metrics/dimensionality_reduction_metrics.csv`).", ""]
    if len(cmp.overlap) > 1:
        names = list(cmp.overlap.index)
        out += [f"## Solapamiento de vecindades (k={k})", "",
                "Fracción media de los k vecinos que coinciden entre dos representaciones (1 = mismas vecindades).", "",
                "| | " + " | ".join(names) + " |", "|---|" + "|".join("---:" for _ in names) + "|"]
        for a in names:
            out.append(f"| {a} | " + " | ".join("—" if pd.isna(cmp.overlap.loc[a, b]) else f"{cmp.overlap.loc[a, b]:.2f}"
                                                  for b in names) + " |")
        out.append("")
    return "\n".join(out)

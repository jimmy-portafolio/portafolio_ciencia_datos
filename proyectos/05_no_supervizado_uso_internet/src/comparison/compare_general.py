"""Comparación GENERAL entre familias (Fase 6).

Qué responde
------------
1. **Panorama:** qué algoritmos se ejecutaron (de cualquier familia), con qué preparación, cuántas columnas
   preparadas y qué variables originales usó cada uno, cuánto tardaron y si permiten procesar datos nuevos.
2. **Variables usadas:** una matriz «algoritmo × variable» (para ver quién ignoró qué).
3. **Relación entre grupos y anomalías (descriptiva):** para cada algoritmo de clustering y cada detector, cuántas
   filas marcadas hay dentro de cada grupo; y, para DBSCAN/HDBSCAN, cuánto coincide el ruido con las filas marcadas.
4. **Estabilidad y barridos:** el resumen de las etapas de la Fase 6, para tener todo en un sitio.
5. **Avisos de comparabilidad** de todo lo anterior.

Qué NO hace
-----------
* **No elige un «mejor» modelo, ni de una familia ni entre familias.** Las métricas de familias distintas miden cosas
  distintas (cohesión de grupos, fidelidad de una representación, rareza de una fila) y **no se comparan** entre sí.
* No suma ni promedia puntuaciones o métricas de algoritmos distintos.
* La relación entre grupos y anomalías es **descriptiva**: que un grupo pequeño concentre filas marcadas no prueba que
  esas filas sean errores, fraudes ni casos que deban eliminarse.

Privacidad: los informes solo contienen nombres de algoritmos y de variables, recuentos y porcentajes agregados.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.export.unified_dataset import CLUSTER_PREFIX, UnifiedDataset
from src.validation.algorithm_requirements import ALGORITHMS, algorithms_of

FAMILY_TITLE = {"clustering": "Clustering", "dimensionality_reduction": "Reducción de dimensionalidad",
                "anomaly_detection": "Detección de anomalías"}
FAMILIES = tuple(FAMILY_TITLE)
MIN_CLUSTER_ROWS_FOR_SHARE = 5


@dataclass
class GeneralComparison:
    overview: pd.DataFrame
    variables_used: pd.DataFrame
    cluster_anomaly: pd.DataFrame
    noise_anomaly: pd.DataFrame
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _used_columns(art: dict | None) -> list[str]:
    preparer = (art or {}).get("preparer")
    selection = getattr(preparer, "selection", None)
    return list(selection.used) if selection is not None else []


def _overview(stage_results: dict, prep_results: dict, artifacts: dict) -> pd.DataFrame:
    rows = []
    for family in FAMILIES:
        for algorithm in algorithms_of(family):
            state = (stage_results.get(family, {}) or {}).get(algorithm)
            if state is None:
                continue
            art = artifacts.get(algorithm)
            profile = art["profile"] if art else None
            prep = prep_results.get(algorithm, {}) or {}
            if family == "clustering":
                result_text = f"{state.get('n_clusters')} grupos" if state.get("n_clusters") is not None else ""
                reusable_new = bool(state.get("has_predict"))
            elif family == "dimensionality_reduction":
                result_text = f"{state.get('n_components')} dimensiones" if state.get("n_components") is not None else ""
                reusable_new = bool(state.get("has_transform"))
            else:
                result_text = (f"{state.get('n_anomalies')} marcadas" if state.get("n_anomalies") is not None else "")
                reusable_new = bool(state.get("has_score_samples"))
            rows.append({
                "family": family, "algorithm": algorithm, "name": ALGORITHMS[algorithm].display_name,
                "status": state.get("status"), "result": result_text,
                "numeric_scaling": getattr(profile, "numeric_scaling", None),
                "categorical_encoding": getattr(profile, "categorical_encoding", None),
                "representation": getattr(profile, "representation", None),
                "n_prepared_columns": prep.get("n_resulting_columns"),
                "n_original_variables": len(_used_columns(art)),
                "original_variables": ", ".join(_used_columns(art)),
                "fit_seconds": state.get("fit_seconds"), "peak_memory_mb": state.get("peak_memory_mb"),
                "processes_new_data": reusable_new, "reusable_model": bool(state.get("reusable")),
                "model_file": state.get("model_file"), "reason": state.get("reason") or ""})
    return pd.DataFrame(rows)


def _variables_matrix(overview: pd.DataFrame, original_columns: list[str]) -> pd.DataFrame:
    fitted = overview[overview["status"] == "ajustado"]
    data = {}
    for _, row in fitted.iterrows():
        used = {c.strip() for c in str(row["original_variables"]).split(",") if c.strip()}
        data[f"{row['family']}/{row['algorithm']}"] = [int(c in used) for c in original_columns]
    return pd.DataFrame(data, index=original_columns).rename_axis("variable")


def _cross_family(unified: UnifiedDataset) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Filas marcadas por detector dentro de cada grupo, y coincidencia del ruido con las marcadas."""
    frame, dictionary = unified.frame, unified.dictionary
    results = dictionary[dictionary["origin"] == "resultado"]
    cluster_cols = results[results["kind"] == "label"][["column", "algorithm"]].values.tolist()
    flag_cols = results[results["kind"] == "flag"][["column", "algorithm"]].values.tolist()
    notes: list[str] = []
    rows, noise_rows = [], []
    for ccol, calg in cluster_cols:
        labels = frame[ccol].to_numpy()
        for fcol, dalg in flag_cols:
            flags = frame[fcol].to_numpy().astype(bool)
            for group in sorted(set(labels.tolist())):
                members = labels == group
                n_rows = int(members.sum())
                n_flagged = int((flags & members).sum())
                rows.append({
                    "clustering_algorithm": calg, "cluster": int(group), "is_noise": int(group) == -1,
                    "detector": dalg, "n_rows": n_rows, "n_flagged": n_flagged,
                    "pct_flagged_in_cluster": round(100 * n_flagged / n_rows, 3) if n_rows else None,
                    "pct_of_all_flagged": round(100 * n_flagged / flags.sum(), 3) if flags.sum() else None})
            if (labels == -1).any():
                noise = labels == -1
                union = int((noise | flags).sum())
                noise_rows.append({
                    "clustering_algorithm": calg, "detector": dalg, "n_noise": int(noise.sum()),
                    "n_flagged": int(flags.sum()), "n_both": int((noise & flags).sum()),
                    "jaccard": round(float((noise & flags).sum() / union), 4) if union else None})
    if not cluster_cols or not flag_cols:
        notes.append("No hay a la vez un algoritmo de clustering y un detector de anomalías ajustados: no se relacionan "
                     "grupos y anomalías.")
    return pd.DataFrame(rows), pd.DataFrame(noise_rows), notes


def compare_general(stage_results: dict, prep_results: dict, artifacts: dict, unified: UnifiedDataset,
                    original_columns: list[str], stability: dict | None = None, sweeps: dict | None = None
                    ) -> GeneralComparison:
    overview = _overview(stage_results, prep_results, artifacts)
    fitted = overview[overview["status"] == "ajustado"] if not overview.empty else overview
    variables = _variables_matrix(overview, original_columns) if not fitted.empty else pd.DataFrame()
    cluster_anomaly, noise_anomaly, notes = _cross_family(unified)
    result = GeneralComparison(overview=overview, variables_used=variables, cluster_anomaly=cluster_anomaly,
                               noise_anomaly=noise_anomaly, notes=notes)
    w = result.warnings
    w.append("Esta comparación NO elige un mejor modelo, ni dentro de una familia ni entre familias. Las métricas de "
             "familias distintas miden cosas distintas (cohesión de grupos, fidelidad de una representación, rareza de "
             "una fila) y no se comparan, promedian ni suman entre sí.")
    if fitted.empty:
        w.append("No hay ningún algoritmo ajustado: no hay nada que comparar.")
        return result
    for family in FAMILIES:
        part = fitted[fitted["family"] == family]
        if len(part) > 1:
            if part["numeric_scaling"].nunique() > 1:
                w.append(f"{FAMILY_TITLE[family]}: se usaron escalados distintos ("
                         + ", ".join(f"{r['algorithm']}={r['numeric_scaling']}" for _, r in part.iterrows())
                         + "): sus resultados parten de matrices distintas.")
            if part["categorical_encoding"].nunique() > 1:
                w.append(f"{FAMILY_TITLE[family]}: se usaron codificaciones de categóricas distintas.")
    sets = {f"{r['family']}/{r['algorithm']}": frozenset(str(r["original_variables"]).split(", ")) for _, r in fitted.iterrows()}
    if len(set(sets.values())) > 1:
        sizes = ", ".join(f"{k.split('/')[1]}: {len(v - {''})}" for k, v in sets.items())
        w.append(f"No todos los algoritmos usaron las mismas variables originales ({sizes} variables): ven datos distintos "
                 "(consulta `general_variables_used.csv`).")
    never = [c for c in original_columns if variables.shape[1] and c in variables.index and variables.loc[c].sum() == 0]
    if never:
        w.append("Estas columnas no las usó ningún algoritmo (identificadores, auxiliares, excluidas o de otro tipo): "
                 + ", ".join(never) + ".")
    if "n_prepared_columns" in fitted and fitted["n_prepared_columns"].nunique() > 1:
        w.append("Las matrices preparadas tienen distinto número de columnas según el algoritmo (la codificación One-Hot "
                 "aumenta columnas): sus distancias no son equivalentes.")
    no_new = fitted[~fitted["processes_new_data"].astype(bool)]
    if len(no_new):
        w.append("No procesan datos nuevos: " + ", ".join(no_new["name"]) + ". Para datos nuevos hay que volver a ejecutarlos "
                 "y el resultado cambia; la plantilla no inventa un método para ello.")
    if not cluster_anomaly.empty:
        small = cluster_anomaly[(~cluster_anomaly["is_noise"]) & (cluster_anomaly["n_rows"] < MIN_CLUSTER_ROWS_FOR_SHARE)]
        if len(small):
            w.append(f"Hay grupos con menos de {MIN_CLUSTER_ROWS_FOR_SHARE} filas: sus porcentajes de marcadas son muy inestables.")
        w.append("La relación entre grupos y anomalías es descriptiva: un grupo con muchas filas marcadas no prueba que sean "
                 "errores ni fraudes, y un detector distinto puede marcar otras filas.")
    if stability:
        unstable = [r.display_name for r in stability.values() if r.level == "baja"]
        if unstable:
            w.append("Estabilidad baja frente a la semilla en: " + ", ".join(unstable)
                     + ". Sus resultados dependen del azar; interprétalos con cautela o repite con más semillas.")
    return result


# --------------------------------------------------------------------------------------------
# Informe en texto
# --------------------------------------------------------------------------------------------
def _cell(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)) or (not isinstance(v, str) and pd.isna(v)):
        return "—"
    if isinstance(v, (bool, np.bool_)):
        return "sí" if v else "no"
    return f"{v:.4g}" if isinstance(v, float) else str(v)


def _md_table(df: pd.DataFrame, columns: list[tuple[str, str]]) -> list[str]:
    out = ["| " + " | ".join(label for _, label in columns) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join(_cell(row[c]) for c, _ in columns) + " |")
    return out


def render_general_report(cmp: GeneralComparison, run_id: str, stability: dict | None = None,
                          sweeps: dict | None = None) -> str:
    out = ["# Comparación general", "", f"Ejecución: `{run_id}`.", "", "## Avisos de comparabilidad", ""]
    out += [f"- {w}" for w in cmp.warnings] + [""]
    out += ["## Qué se ejecutó", ""]
    if cmp.overview.empty:
        out += ["No se ejecutó ningún algoritmo.", ""]
    else:
        for family in FAMILIES:
            part = cmp.overview[cmp.overview["family"] == family]
            if part.empty:
                continue
            out += [f"### {FAMILY_TITLE[family]}", ""]
            out += _md_table(part, [("name", "Algoritmo"), ("status", "Estado"), ("result", "Resultado"),
                                    ("numeric_scaling", "Escalado"), ("categorical_encoding", "Categóricas"),
                                    ("n_prepared_columns", "Cols. preparadas"), ("n_original_variables", "Variables usadas"),
                                    ("fit_seconds", "Tiempo (s)"), ("processes_new_data", "Datos nuevos"),
                                    ("reusable_model", "Modelo guardado")])
            out.append("")
            reasons = part[part["reason"].astype(str).str.len() > 0]
            for _, r in reasons.iterrows():
                out.append(f"- {r['name']}: {r['reason']}")
            if len(reasons):
                out.append("")
    out += ["## Relación entre grupos y anomalías (descriptiva)", ""]
    if cmp.cluster_anomaly.empty:
        out += [n for n in cmp.notes] or ["No hay datos para relacionar grupos y anomalías."]
        out.append("")
    else:
        out += ["Para cada algoritmo de clustering y detector: filas marcadas dentro de cada grupo. "
                "Los porcentajes son por grupo (qué parte del grupo se marcó), no la probabilidad de que sea un error.", ""]
        for (calg, dalg), part in cmp.cluster_anomaly.groupby(["clustering_algorithm", "detector"], sort=False):
            out += [f"**{ALGORITHMS[calg].display_name} × {ALGORITHMS[dalg].display_name}**", ""]
            shown = part.copy()
            shown["grupo"] = np.where(shown["is_noise"], "ruido (-1)", shown["cluster"].astype(str))
            out += _md_table(shown, [("grupo", "Grupo"), ("n_rows", "Filas"), ("n_flagged", "Marcadas"),
                                     ("pct_flagged_in_cluster", "% del grupo marcado"),
                                     ("pct_of_all_flagged", "% de todas las marcadas")])
            out.append("")
        if not cmp.noise_anomaly.empty:
            out += ["**Ruido de clustering frente a filas marcadas**", ""]
            out += _md_table(cmp.noise_anomaly, [("clustering_algorithm", "Clustering"), ("detector", "Detector"),
                                                 ("n_noise", "Ruido"), ("n_flagged", "Marcadas"), ("n_both", "En ambos"),
                                                 ("jaccard", "Jaccard")])
            out += ["", "El ruido de DBSCAN/HDBSCAN (puntos sin vecindad densa) y una anomalía (fila rara según un detector) "
                        "son ideas parecidas pero NO equivalentes.", ""]
    if stability:
        out += ["## Estabilidad frente a la semilla (resumen)", ""]
        out += ["| Algoritmo | Familia | Estado | Medida principal media | Nivel |", "|---|---|---|---:|---|"]
        for r in stability.values():
            out.append(f"| {r.display_name} | {FAMILY_TITLE[r.family]} | {r.status} | {_cell(r.primary_mean)} | {r.level} |")
        out += ["", "Detalle en `stability/informe_estabilidad.md`. Estabilidad no es calidad.", ""]
    if sweeps:
        done = [s for s in sweeps.values() if s.status == "barrido"]
        if done:
            out += ["## Barridos de k y n_components", "",
                    "Se barrió: " + ", ".join(f"{s.display_name} ({s.parameter})" for s in done)
                    + ". Detalle en `sweeps/informe_barridos.md`; los barridos no eligen ningún valor.", ""]
    out += ["## Dónde está cada comparación", "",
            "- Dentro de cada familia: `comparison/informe_comparacion.md` (clustering), "
            "`comparison/informe_comparacion_reduccion.md` (reducción), `comparison/informe_comparacion_anomalias.md` (anomalías).",
            "- Resultados fila por fila de todas las familias en un solo archivo: `export/dataset_enriquecido.csv` "
            "(con `export/column_dictionary.csv` para saber de dónde sale cada columna).", ""]
    return "\n".join(out)


__all__ = ["GeneralComparison", "compare_general", "render_general_report", "CLUSTER_PREFIX"]

"""Etapa de barridos de la Fase 6 (k en clustering, n_components en reducción de dimensionalidad).

Para cada algoritmo YA ajustado en su etapa y que tenga un número que barrer, repite el ajuste con la misma matriz
preparada, la misma semilla y los mismos parámetros, variando solo ese número (ver `src/comparison/sweeps.py`).
Los valores que no pasan la validación de parámetros se registran como no ajustados, con su motivo, y no detienen
el barrido. Escribe en `sweeps/` y en `visualizations/sweeps/`. Sin identificadores ni valores de filas.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.algorithms.base import PreparedData
from src.algorithms.refit import FAMILY_CLUSTERING, FAMILY_DR, fit_once
from src.comparison.sweeps import (
    CLUSTERING_K_PARAM, DR_COMPONENT_PARAM, STATUS_DONE, STATUS_SKIPPED, SweepResult, candidate_values, measures_for,
    render_sweeps_report)
from src.validation.algorithm_requirements import ALGORITHMS, algorithms_of
from src.visualization import sweep_plots
from src.visualization.clustering_plots import figure_path

PARAM_MAP = {FAMILY_CLUSTERING: CLUSTERING_K_PARAM, FAMILY_DR: DR_COMPONENT_PARAM}


def _skipped(family: str, algorithm: str, parameter: str, reason: str) -> SweepResult:
    return SweepResult(family, algorithm, ALGORITHMS[algorithm].display_name, parameter, STATUS_SKIPPED, reason=reason)


def _sweep_one(family: str, algorithm: str, parameter: str, prepared: PreparedData, yaml_params: dict | None,
               settings: dict, logger: logging.Logger) -> SweepResult:
    seed = int(settings["run"]["random_seed"])
    base = dict(yaml_params or {})
    if family == FAMILY_CLUSTERING and base.get("distance_threshold") is not None:
        return _skipped(family, algorithm, parameter, "el YAML usa `distance_threshold`, que es incompatible con fijar "
                                                      "el número de grupos.")
    n_features = None if family == FAMILY_CLUSTERING else int(prepared.X.shape[1])
    values = candidate_values(family, settings, prepared.n_rows, n_features)
    if not values:
        return _skipped(family, algorithm, parameter, "el rango pedido no cabe con el número de observaciones o columnas.")
    wanted_measures = [k for k, _, _ in measures_for(family)]
    rows = []
    for value in values:
        outcome = fit_once(family, algorithm, {**base, parameter: value}, prepared, seed, settings,
                           evaluate=True, check_params=True)
        row = {"value": value, "status": "ajustado", "reason": ""}
        if outcome.error:
            row.update(status="no_ajustado", reason=outcome.error)
        else:
            if outcome.eval_problem:
                row["reason"] = f"medidas no calculadas: {outcome.eval_problem}"
            row.update({k: outcome.measures.get(k) for k in wanted_measures})
            row.update({k: v for k, v in outcome.measures.items() if k not in wanted_measures and k != "evaluation_space"})
            row["fit_seconds"] = round(outcome.result.fit_seconds, 4)
            if "evaluation_space" in outcome.measures:
                row["evaluation_space"] = outcome.measures["evaluation_space"]
        rows.append(row)
    table = pd.DataFrame(rows)
    sweep = SweepResult(family, algorithm, ALGORITHMS[algorithm].display_name, parameter, STATUS_DONE, table=table)
    if (table["status"] == "ajustado").sum() < 2:
        sweep.status = STATUS_SKIPPED
        sweep.reason = "menos de dos valores se ajustaron correctamente; no hay curva que mostrar."
    if family == FAMILY_CLUSTERING and "n_clusters" in table.columns:
        fitted = table[table["status"] == "ajustado"]
        differs = fitted[pd.to_numeric(fitted["n_clusters"], errors="coerce") != fitted["value"]]
        if len(differs):
            sweep.notes.append("En algunos valores el algoritmo devolvió un número de grupos distinto del pedido "
                               "(columna n_clusters de la tabla CSV).")
    logger.info("Barrido %-18s: %s de %d a %d (%d ajustados)", algorithm, parameter, min(values), max(values),
                int((table["status"] == "ajustado").sum()))
    return sweep


def run_sweeps_stage(df, roles, settings: dict, stage_results: dict, artifacts: dict, run_dir: Path,
                     logger: logging.Logger) -> dict[str, SweepResult]:
    """Ejecuta los barridos. Devuelve ``{"familia/algoritmo": SweepResult}`` (vacío si no hay nada que barrer)."""
    cfg = settings["sweeps"]
    if not cfg["enabled"]:
        return {}
    results: dict[str, SweepResult] = {}
    for family in (FAMILY_CLUSTERING, FAMILY_DR):
        if family not in cfg["families"]:
            continue
        done = stage_results.get(family, {}) or {}
        for algorithm in algorithms_of(family):
            if algorithm not in done or done[algorithm].get("status") != "ajustado":
                continue
            if cfg["algorithms"] and algorithm not in cfg["algorithms"]:
                continue
            parameter = PARAM_MAP[family].get(algorithm)
            if parameter is None:
                continue                                  # DBSCAN, HDBSCAN, t-SNE, UMAP: nada que barrer
            art = artifacts.get(algorithm)
            if art is None:
                continue
            main_seconds = (done[algorithm].get("fit_seconds") or 0)
            if main_seconds > cfg["max_fit_seconds"]:
                results[f"{family}/{algorithm}"] = _skipped(
                    family, algorithm, parameter, f"el ajuste principal tardó {main_seconds:.0f} s (límite: "
                                                  f"{cfg['max_fit_seconds']} s, sweeps.max_fit_seconds) y el barrido lo "
                                                  "ajustaría muchas veces.")
                logger.warning("Barrido %s: omitido (el ajuste tardó %.0f s > %s s).", algorithm, main_seconds,
                               cfg["max_fit_seconds"])
                continue
            prepared = PreparedData(algorithm, art["preparer"], art["X"], art["profile"])
            results[f"{family}/{algorithm}"] = _sweep_one(
                family, algorithm, parameter, prepared, settings[family][algorithm].get("params"), settings, logger)
    if not results:
        logger.info("Barridos: no hay algoritmos con un número de grupos o componentes que barrer.")
        return results
    out_dir = run_dir / "sweeps"
    out_dir.mkdir(parents=True, exist_ok=True)
    ordered = list(results.values())
    pd.DataFrame([r.to_row() for r in ordered]).to_csv(out_dir / "sweeps_summary.csv", index=False, encoding="utf-8-sig")
    (out_dir / "informe_barridos.md").write_text(render_sweeps_report(ordered, settings), encoding="utf-8")
    for r in ordered:
        if r.status != STATUS_DONE:
            continue
        sub = out_dir / r.family
        sub.mkdir(parents=True, exist_ok=True)
        r.table.to_csv(sub / f"{r.algorithm}_sweep.csv", index=False, encoding="utf-8-sig")
        if settings["visualization"]["enabled"]:
            try:
                sweep_plots.plot_sweep(r, figure_path(run_dir / "visualizations" / "sweeps",
                                                      f"sweep_{r.algorithm}", settings), settings)
            except Exception as exc:                      # noqa: BLE001 - sin valores de datos
                logger.warning("Gráfico del barrido de %s no generado (%s).", r.algorithm, type(exc).__name__)
    return results

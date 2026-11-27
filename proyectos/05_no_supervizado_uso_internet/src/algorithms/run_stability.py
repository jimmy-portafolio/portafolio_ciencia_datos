"""Etapa de estabilidad de la Fase 6.

Para cada algoritmo YA ajustado correctamente en su etapa (clustering, reducción, anomalías):

* si la biblioteca no tiene parámetro de semilla, lo informa como determinista y no lo repite;
* si lo tiene, lo reajusta `stability.n_runs` veces con semillas distintas sobre **la misma matriz preparada** y los
  mismos parámetros del YAML (liberando `random_state`, que de otro modo anularía la semilla), y compara las
  repeticiones de dos en dos (ver `src/comparison/stability.py`).

Escribe en `stability/` (resumen, informe, tablas por algoritmo), `metrics/stability_metrics.csv` y gráficos en
`visualizations/stability/`. Los archivos por fila (solo anomalías) llevan identificadores; el informe y el log no.
Un algoritmo que falla en una repetición no detiene a los demás.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.algorithms.base import PreparedData
from src.algorithms.refit import FAMILIES, FAMILY_ANOMALY, FAMILY_CLUSTERING, FAMILY_DR, fit_once, params_with_free_seed
from src.comparison.stability import (
    STATUS_ERROR, STATUS_EVALUATED, StabilityResult, assemble_stability, deterministic_result, depends_on_seed,
    not_run_result, render_stability_report, resolve_seeds)
from src.evaluation.anomaly_metrics import resolve_reference
from src.preparation.column_roles import ColumnRoles, build_id_frame
from src.validation.algorithm_requirements import algorithms_of
from src.visualization import stability_plots as sp_plots
from src.visualization.clustering_plots import figure_path

SUMMARY_COLUMNS = ["family", "algorithm", "status", "n_runs", "primary_measure", "primary_mean", "primary_min",
                   "level", "identical_runs", "reason"]


def _selected(family: str, settings: dict, stage_results: dict) -> list[str]:
    """Algoritmos de la familia que se ajustaron bien en su etapa (y que el usuario no excluyó)."""
    wanted = settings["stability"]["algorithms"]
    done = stage_results.get(family, {}) or {}
    return [a for a in algorithms_of(family) if a in done and done[a].get("status") == "ajustado"
            and (not wanted or a in wanted)]


def _neighbor_index(n_rows: int, settings: dict, seed: int):
    cap = settings["evaluation"]["dimensionality_reduction"]["max_rows_neighborhood"]
    if n_rows <= cap:
        return None
    return np.sort(np.random.default_rng(seed).choice(n_rows, size=cap, replace=False))


def run_stability_stage(df: pd.DataFrame, roles: ColumnRoles, settings: dict, stage_results: dict, artifacts: dict,
                        run_dir: Path, logger: logging.Logger) -> dict[str, StabilityResult]:
    """Ejecuta la estabilidad. Devuelve ``{"familia/algoritmo": StabilityResult}`` (vacío si no hay nada que hacer)."""
    cfg = settings["stability"]
    if not cfg["enabled"]:
        return {}
    seeds = resolve_seeds(settings)
    base_seed = int(settings["run"]["random_seed"])
    id_frame = build_id_frame(df, roles)
    out_dir = run_dir / "stability"
    results: dict[str, StabilityResult] = {}

    for family in FAMILIES:
        if family not in cfg["families"]:
            continue
        for algorithm in _selected(family, settings, stage_results):
            key = f"{family}/{algorithm}"
            yaml_params = settings[family][algorithm].get("params")
            if not depends_on_seed(algorithm):
                results[key] = deterministic_result(family, algorithm)
                logger.info("Estabilidad %-20s: determinista (sin semilla); no se repite.", algorithm)
                continue
            art = artifacts.get(algorithm)
            if art is None:
                results[key] = not_run_result(family, algorithm, "No hay matriz preparada de este algoritmo.")
                continue
            main_seconds = (stage_results[family][algorithm].get("fit_seconds") or 0)
            if main_seconds > cfg["max_fit_seconds"]:
                results[key] = not_run_result(
                    family, algorithm, f"El ajuste principal tardó {main_seconds:.0f} s (límite de repetición: "
                                       f"{cfg['max_fit_seconds']} s, stability.max_fit_seconds): no se repite para no "
                                       "multiplicar el tiempo.")
                logger.warning("Estabilidad %s: no se repite (el ajuste tardó %.0f s > %s s).", algorithm, main_seconds,
                               cfg["max_fit_seconds"])
                continue
            prepared = PreparedData(algorithm, art["preparer"], art["X"], art["profile"])
            params, was_fixed = params_with_free_seed(yaml_params)
            notes = []
            if was_fixed:
                notes.append("El YAML fija `random_state`; para medir la estabilidad se sustituyó por la semilla de "
                             "cada repetición.")
            reference = None
            if family == FAMILY_ANOMALY:
                reference = resolve_reference(df, settings, list(prepared.preparer.selection.used))
                if reference.status != "disponible":
                    reference = None
            fits, measures = [], []
            for seed in seeds:
                outcome = fit_once(family, algorithm, params, prepared, seed, settings,
                                   evaluate=cfg["evaluate_each_run"], reference=reference)
                if outcome.error:
                    notes.append(f"La repetición con semilla {seed} falló y se descartó: {outcome.error}")
                    logger.warning("Estabilidad %s: semilla %d falló.", algorithm, seed)
                    continue
                if outcome.eval_problem:
                    notes.append(f"Semilla {seed}: no se pudieron calcular las medidas internas ({outcome.eval_problem}).")
                fits.append(outcome.result)
                measures.append({"seed": seed, **outcome.measures})
            neighbor_index = _neighbor_index(prepared.n_rows, settings, base_seed) if family == FAMILY_DR else None
            if neighbor_index is not None:
                notes.append(f"El solapamiento de vecindades usa una muestra de {len(neighbor_index)} de "
                             f"{prepared.n_rows} observaciones.")
            res = assemble_stability(family, algorithm, [m["seed"] for m in measures], fits, measures, settings,
                                     notes, neighbor_index)
            if res.status == STATUS_ERROR:
                logger.error("Estabilidad %s: %s", algorithm, res.reason)
            else:
                logger.info("Estabilidad %-20s: %s = %.3f (nivel %s, %d repeticiones)", algorithm, res.primary,
                            res.primary_mean if res.primary_mean is not None else float("nan"), res.level, len(fits))
            results[key] = res

    if not results:
        logger.info("Estabilidad: no hay algoritmos que repetir.")
        return results
    _write_outputs(results, seeds, id_frame, settings, run_dir, out_dir, logger)
    return results


def _write_outputs(results: dict, seeds: list[int], id_frame: pd.DataFrame, settings: dict, run_dir: Path,
                   out_dir: Path, logger: logging.Logger) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    ordered = list(results.values())
    pd.DataFrame([r.to_row() for r in ordered], columns=SUMMARY_COLUMNS).to_csv(
        out_dir / "stability_summary.csv", index=False, encoding="utf-8-sig")
    (out_dir / "informe_estabilidad.md").write_text(render_stability_report(ordered, settings, seeds), encoding="utf-8")
    metric_rows = []
    for r in ordered:
        if r.status != STATUS_EVALUATED:
            continue
        sub = out_dir / r.family / r.algorithm
        sub.mkdir(parents=True, exist_ok=True)
        r.runs.to_csv(sub / "runs.csv", index=False, encoding="utf-8-sig")
        r.pairs.to_csv(sub / "pairs.csv", index=False, encoding="utf-8-sig")
        r.summary.to_csv(sub / "summary.csv", index=False, encoding="utf-8-sig")
        if r.row_level is not None:
            frame = id_frame.copy()
            frame.insert(0, "row_index", range(len(frame)))
            for col in r.row_level.columns[1:]:
                frame[col] = r.row_level[col].to_numpy()
            frame.to_csv(sub / "flag_frequency.csv", index=False, encoding="utf-8-sig")
        for _, row in r.summary.iterrows():
            metric_rows.append({"family": r.family, "algorithm": r.algorithm, **row.to_dict()})
    if metric_rows:
        metrics_dir = run_dir / "metrics"
        metrics_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(metric_rows).to_csv(metrics_dir / "stability_metrics.csv", index=False, encoding="utf-8-sig")
    if settings["visualization"]["enabled"]:
        viz = run_dir / "visualizations" / "stability"
        names = {FAMILY_CLUSTERING: "Clustering", FAMILY_DR: "Reducción de dimensionalidad",
                 FAMILY_ANOMALY: "Detección de anomalías"}
        for family in FAMILIES:
            if not any(r.family == family and r.status == STATUS_EVALUATED for r in ordered):
                continue
            try:
                sp_plots.plot_stability(ordered, family, f"{names[family]}: estabilidad frente a la semilla",
                                        figure_path(viz, f"stability_{family}", settings), settings)
            except Exception as exc:                          # noqa: BLE001 - sin valores de datos
                logger.warning("Gráfico de estabilidad de %s no generado (%s).", family, type(exc).__name__)

"""Etapa de detección de anomalías de la Fase 5.

Para cada detector habilitado, compatible y ya preparado:

1. valida los VALORES de sus parámetros contra la matriz real (filas, columnas, dispersa o no),
2. lo ajusta con la matriz que preparó la Fase 2 (en memoria),
3. lee la etiqueta real (si se configuró) SOLO para evaluar después de ajustar,
4. evalúa (medidas internas y, si procede, externas),
5. interpreta con los valores originales,
6. genera gráficos,
7. guarda el modelo con Joblib SOLO si puede puntuar observaciones nuevas (LOF con novelty=false no),
8. escribe todo en `reports/<ejecución>/...` (nada se sobrescribe).

Reglas que se cumplen
---------------------
- NUNCA se elimina ninguna observación ni se modifica el dataset limpio.
- Las puntuaciones se guardan tal como las entrega la biblioteca y no se comparan entre algoritmos.
- Cada fila de resultado conserva sus identificadores (no depende del orden).
- Un detector que falla no detiene a los demás: queda como "error", "bloqueado" u "omitido" con su motivo.
- Los registros (log) y los informes en texto contienen solo recuentos, nombres de columnas y parámetros;
  los identificadores y valores por fila están únicamente en los CSV por fila (`scores.csv`, `top_anomalies.csv`,
  `enriched_dataset/anomaly_flags_scores.csv`).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd
import scipy.sparse as sp

from src.algorithms.anomaly_detection import REGISTRY, get_anomaly_class
from src.algorithms.anomaly_report import render_anomaly_report
from src.algorithms.base import AlgorithmError, EvaluationSpace, NotSupportedError, PreparedData
from src.algorithms.clustering_report import scalar_extras
from src.algorithms.persistence import save_model_bundle
from src.comparison.compare_anomalies import AnomalyEntry, compare_anomalies, render_anomaly_comparison_markdown
from src.evaluation.anomaly_metrics import REFERENCE_AVAILABLE, evaluate_anomalies, resolve_reference
from src.interpretation.anomaly_analysis import analyze_anomalies
from src.preparation.column_roles import ColumnRoles, build_id_frame
from src.validation.algorithm_requirements import ALGORITHMS
from src.validation.report import ValidationReport
from src.visualization import anomaly_plots as ap
from src.visualization.clustering_plots import figure_path
from src.visualization.projection import project_2d

SUMMARY_COLUMNS = [
    "algorithm", "status", "detection_mode", "n_rows", "n_anomalies", "anomaly_pct", "threshold", "score_name",
    "score_direction", "n_features_prepared", "has_predict", "has_score_samples", "only_fit_predict", "needs_refit",
    "reusable", "model_file", "reference_status", "roc_auc", "average_precision", "precision_at_k", "fit_seconds",
    "peak_memory_mb", "n_plots", "reason",
]


DENSE_FOR_PLOT_MAX_CELLS = 20_000_000      # ~160 MB como float64: límite para densificar solo al dibujar


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _scores_frame(id_frame: pd.DataFrame, result) -> pd.DataFrame:
    frame = id_frame.copy()
    frame.insert(0, "row_index", range(len(frame)))
    frame["score"] = result.scores
    frame["threshold"] = result.threshold
    frame["margin"] = result.margin
    frame["rank"] = result.rank
    frame["is_anomaly"] = result.is_anomaly.astype(int)
    return frame


def _unique_name(name: str, taken) -> str:
    return name if name not in taken else f"{name}_anomaly"


def _make_plots(algorithm, prepared, result, interp, settings, viz_dir, seed, logger) -> list[str]:
    """Genera los gráficos aplicables. Un gráfico que falla se avisa y no detiene la etapa."""
    made: list[str] = []
    display = ALGORITHMS[algorithm].display_name
    top_n = settings["visualization"]["top_n_variables"]

    def attempt(label, func):
        try:
            made.append(Path(func()).name)
        except Exception as exc:                          # noqa: BLE001 - sin valores de datos en el log
            logger.warning("Gráfico '%s' de %s no se pudo generar (%s).", label, algorithm, type(exc).__name__)

    def path(stem):
        return figure_path(viz_dir, f"{algorithm}_{stem}", settings)

    attempt("distribución", lambda: ap.plot_score_distribution(
        result.scores, result.threshold, result.is_anomaly, f"{display}: distribución de las puntuaciones",
        path("puntuaciones"), settings, result.threshold_rule))
    attempt("ordenadas", lambda: ap.plot_ranked_scores(
        result.scores, result.threshold, f"{display}: puntuaciones ordenadas", path("puntuaciones_ordenadas"), settings))

    def scatter():
        data = prepared.X
        # Con una matriz dispersa pequeña se densifica para usar PCA (centrado); la SVD sin centrar dibuja sobre todo
        # la dirección de la media y no se parece a la estructura de los datos.
        if sp.issparse(data) and data.shape[0] * data.shape[1] <= DENSE_FOR_PLOT_MAX_CELLS:
            data = data.toarray()
        space = EvaluationSpace(kind="matrix", data=data, metric="euclidean", key="matriz_preparada",
                                description="matriz preparada", euclidean=True)
        proj = project_2d(space, settings["visualization"]["max_points_scatter"], seed)
        return ap.plot_scatter(proj, result.is_anomaly, f"{display}: normales y marcadas (proyección 2D)",
                               path("dispersion_2d"), settings)

    attempt("dispersión", scatter)
    if interp is not None and not interp.variable_differences.empty:
        attempt("variables", lambda: ap.plot_top_variables(
            interp.variable_differences, f"{display}: variables que más diferencian a las marcadas",
            path("variables"), settings, top_n=top_n))
    return made


def run_anomaly_stage(
    df: pd.DataFrame,
    roles: ColumnRoles,
    settings: dict,
    report: ValidationReport,
    prep_results: dict,
    artifacts: dict,
    run_dir: Path,
    models_dir: Path,
    template_version: str,
    logger: logging.Logger,
) -> dict:
    """Ejecuta la detección de anomalías. Devuelve ``{algoritmo: fila_resumen}``."""
    cfg_all = settings["anomaly_detection"]
    seed = settings["run"]["random_seed"]
    id_frame = build_id_frame(df, roles)
    top_n = settings["interpretation"]["top_n_variables"]
    top_obs = settings["evaluation"]["anomaly_detection"]["top_n_observations"]

    an_dir = run_dir / "anomaly_detection"
    viz_dir = run_dir / "visualizations" / "anomaly_detection"
    metrics_dir = run_dir / "metrics"
    cmp_dir = run_dir / "comparison"
    enriched_dir = run_dir / "enriched_dataset"

    results: dict[str, dict] = {}
    entries: list[AnomalyEntry] = []
    all_metric_rows: list[dict] = []
    any_enabled = False
    reference_notes_logged: set[str] = set()

    for algorithm in REGISTRY:
        cfg = cfg_all.get(algorithm, {})
        if not cfg.get("enabled"):
            continue
        any_enabled = True
        row = {c: None for c in SUMMARY_COLUMNS}
        row["algorithm"] = algorithm
        results[algorithm] = row
        display = ALGORITHMS[algorithm].display_name

        val_status = report.algorithm_status.get(algorithm, {})
        prep_status = prep_results.get(algorithm, {})
        if val_status.get("status") != "compatible" or prep_status.get("status") != "preparado" \
                or algorithm not in artifacts:
            why = prep_status.get("reason") or f"validación: {val_status.get('status')} ({val_status.get('reason')})"
            row.update(status="omitido", reason=f"No se ejecutó: {why}")
            logger.warning("Detector %s omitido: %s", algorithm, row["reason"])
            continue

        art = artifacts[algorithm]
        prepared = PreparedData(algorithm, art["preparer"], art["X"], art["profile"])
        algo_cls = get_anomaly_class(algorithm)
        algo = algo_cls(cfg.get("params"), prepared.profile, seed)
        n_features = int(prepared.X.shape[1])

        # --- 1. validar valores de parámetros contra la matriz real
        problems = algo.check_params(algo.params_to_check(), prepared.n_rows, prepared.profile,
                                     n_features=n_features, is_sparse=sp.issparse(prepared.X))
        if problems:
            row.update(status="bloqueado", reason=" | ".join(problems))
            for p in problems:
                logger.error("Parámetros inválidos: %s", p)
            continue

        # --- 2. ajustar
        try:
            result = algo.fit(prepared, measure_memory=settings["comparison"]["measure_memory"])
        except (AlgorithmError, NotSupportedError, MemoryError) as exc:
            row.update(status="error", reason=str(exc) or type(exc).__name__)
            logger.error("Detector %s falló: %s", algorithm, row["reason"])
            continue
        logger.info("Detector %-20s: %d marcadas de %d (%.2f %%), %.2f s", algorithm, result.n_anomalies, result.n_rows,
                    100 * result.anomaly_fraction, result.fit_seconds)
        for w in result.warnings:
            logger.warning("%s: %s", algorithm, w)

        selection = prepared.preparer.selection
        used = list(selection.used)

        # --- 3. etiqueta real (solo para evaluar DESPUÉS de ajustar) y 4. evaluar
        reference = resolve_reference(df, settings, used)
        if reference.status != "no_configurada" and reference.message and reference.message not in reference_notes_logged:
            reference_notes_logged.add(reference.message)
            logger.warning("Evaluación externa: %s", reference.message)
        evaluation, eval_problem = None, None
        try:
            evaluation = evaluate_anomalies(result, settings, reference)
        except (ValueError, MemoryError) as exc:
            eval_problem = str(exc) or type(exc).__name__
            logger.error("No se pudieron calcular las métricas de %s: %s", algorithm, eval_problem)
        for w in (evaluation.warnings if evaluation else []):
            if w != reference.message:
                logger.warning("%s: %s", algorithm, w)

        # --- 5. interpretar con los valores originales
        interp = None
        try:
            interp = analyze_anomalies(result, df, id_frame, list(selection.numeric),
                                       list(selection.ordinal) + list(selection.nominal), top_obs)
        except (ValueError, KeyError) as exc:
            logger.warning("Interpretación de %s no generada (%s).", algorithm, type(exc).__name__)

        # --- 6. escribir resultados
        out = an_dir / algorithm
        out.mkdir(parents=True, exist_ok=True)
        _scores_frame(id_frame, result).to_csv(out / "scores.csv", index=False, encoding="utf-8-sig")
        if interp is not None:
            interp.top_observations.to_csv(out / "top_anomalies.csv", index=False, encoding="utf-8-sig")
            if not interp.variable_differences.empty:
                interp.variable_differences.to_csv(out / "variable_differences.csv", index=False, encoding="utf-8-sig")
        _write_json(out / "params_used.json", {
            "algorithm": algorithm, "params_used": result.params_used,
            "params_library_defaults_not_set": result.params_library_defaults,
            "forced_by_template": result.forced_params, "capabilities": result.capabilities.to_dict(),
            "score": {"name": result.score_name, "direction": "lower_is_more_anomalous",
                      "threshold": result.threshold, "threshold_rule": result.threshold_rule,
                      "detection_mode": result.detection_mode},
            "results": scalar_extras(result.extra), "warnings": result.warnings})
        (out / "informe.md").write_text(render_anomaly_report(
            result, evaluation, interp, prepared.profile, used, algo_cls.reading_notes, top_n), encoding="utf-8")

        plots: list[str] = []
        if settings["visualization"]["enabled"]:
            plots = _make_plots(algorithm, prepared, result, interp, settings, viz_dir, seed, logger)

        # --- 7. guardar el modelo SOLO si puede puntuar observaciones nuevas
        model_file = None
        if result.capabilities.reusable:
            model_file = save_model_bundle(result, prepared.preparer, models_dir / f"anomaly_{algorithm}.joblib",
                                           template_version).name

        caps = result.capabilities
        row.update(
            status="ajustado", detection_mode=result.detection_mode, n_rows=result.n_rows, n_anomalies=result.n_anomalies,
            anomaly_pct=round(100 * result.anomaly_fraction, 4), threshold=result.threshold, score_name=result.score_name,
            score_direction="lower_is_more_anomalous", n_features_prepared=n_features, has_predict=caps.has_predict,
            has_score_samples=caps.has_score_samples, only_fit_predict=caps.only_fit_predict, needs_refit=caps.needs_refit,
            reusable=caps.reusable, model_file=model_file, reference_status=reference.status,
            fit_seconds=round(result.fit_seconds, 4),
            peak_memory_mb=None if result.peak_memory_mb is None else round(result.peak_memory_mb, 2),
            n_plots=len(plots), reason=eval_problem or "")
        if evaluation and reference.status == REFERENCE_AVAILABLE:
            def r6(v):
                return None if v is None else round(v, 6)

            row.update(roc_auc=r6(evaluation.value("roc_auc")), average_precision=r6(evaluation.value("average_precision")),
                       precision_at_k=r6(evaluation.value("precision_at_k")))
        if evaluation:
            all_metric_rows += evaluation.to_rows()
            entries.append(AnomalyEntry(algorithm, display, result, evaluation, prepared))

    # --- 8. resultados conjuntos
    if not any_enabled:
        logger.info("No hay detectores de anomalías habilitados.")
        return results
    an_dir.mkdir(parents=True, exist_ok=True)
    summary = pd.DataFrame(list(results.values()), columns=SUMMARY_COLUMNS)
    for col in ("n_rows", "n_anomalies", "n_features_prepared", "n_plots"):
        summary[col] = pd.to_numeric(summary[col]).astype("Int64")
    summary.to_csv(an_dir / "anomaly_detection_summary.csv", index=False, encoding="utf-8-sig")
    summary[["algorithm", "status", "detection_mode", "has_predict", "has_score_samples", "only_fit_predict", "needs_refit",
             "reusable", "model_file"]].to_csv(an_dir / "anomaly_detection_capabilities.csv", index=False, encoding="utf-8-sig")
    if all_metric_rows:
        metrics_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(all_metric_rows).to_csv(metrics_dir / "anomaly_detection_metrics.csv", index=False, encoding="utf-8-sig")

    cmp = None
    if settings["comparison"]["enabled"] and entries:
        cmp_dir.mkdir(parents=True, exist_ok=True)
        cmp = compare_anomalies(entries, settings)
        public = [c for c in cmp.summary.columns if c not in ("display_name", "n_anomalies", "anomaly_pct")]
        cmp.summary[public].to_csv(cmp_dir / "anomaly_comparison_summary.csv", index=False, encoding="utf-8-sig")
        cmp.external.to_csv(cmp_dir / "anomaly_comparison_external_metrics.csv", index=False, encoding="utf-8-sig")
        cmp.jaccard.to_csv(cmp_dir / "anomaly_flag_jaccard.csv", encoding="utf-8-sig")
        cmp.topk_overlap.to_csv(cmp_dir / "anomaly_topk_overlap.csv", encoding="utf-8-sig")
        cmp.rank_correlation.to_csv(cmp_dir / "anomaly_rank_correlation.csv", encoding="utf-8-sig")
        (cmp_dir / "informe_comparacion_anomalias.md").write_text(render_anomaly_comparison_markdown(cmp), encoding="utf-8")
        for w in cmp.warnings[2:]:
            logger.warning("Comparación: %s", w)
        if settings["visualization"]["enabled"] and len(entries) > 1:
            cdir = run_dir / "visualizations" / "comparison"
            for label, func in (
                ("marcadas", lambda: ap.plot_flag_counts(
                    cmp.summary, "Observaciones marcadas por detector", figure_path(cdir, "anomaly_marcadas", settings), settings)),
                ("jaccard", lambda: ap.plot_agreement_heatmap(
                    cmp.jaccard, "Coincidencia entre las observaciones marcadas", figure_path(cdir, "anomaly_jaccard", settings), settings)),
                ("top-k", lambda: ap.plot_agreement_heatmap(
                    cmp.topk_overlap, f"Coincidencia entre las {cmp.top_k} más anómalas de cada detector",
                    figure_path(cdir, "anomaly_topk", settings), settings, measure="Fracción coincidente")),
            ):
                try:
                    func()
                except Exception as exc:                  # noqa: BLE001
                    logger.warning("Gráfico comparativo '%s' no generado (%s).", label, type(exc).__name__)

    # --- 9. dataset enriquecido: el dataset limpio (todas sus variables) + puntuaciones y marcas por detector
    if entries:
        enriched = df.reset_index(drop=True).copy()
        base_columns = set(enriched.columns)
        for e in entries:
            r = e.result
            for suffix, values in (("score", r.scores), ("is_anomaly", r.is_anomaly.astype(int)), ("rank", r.rank)):
                enriched[_unique_name(f"{e.algorithm}_{suffix}", base_columns)] = values
        if cmp is not None:
            enriched[_unique_name("n_algorithms_flagged", base_columns)] = cmp.consensus["n_algorithms_flagged"].to_numpy()
            enriched[_unique_name("flagged_by", base_columns)] = cmp.consensus["flagged_by"].to_numpy()
        enriched_dir.mkdir(parents=True, exist_ok=True)
        enriched.to_csv(enriched_dir / "anomaly_flags_scores.csv", index=False, encoding="utf-8-sig")
    return results

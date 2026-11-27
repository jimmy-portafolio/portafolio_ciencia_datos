"""Etapa de reducción de dimensionalidad de la Fase 4.

Para cada método habilitado, compatible y ya preparado:

1. valida los VALORES de sus parámetros contra la matriz real (filas, columnas, dispersa o no),
2. ajusta el método con la matriz que preparó la Fase 2 (en memoria),
3. evalúa la representación con las medidas que aplican a ese método,
4. interpreta con los valores originales (pesos por variable y asociaciones),
5. genera gráficos,
6. guarda el modelo con Joblib SOLO si permite transformar datos nuevos (t-SNE no),
7. escribe todo en `reports/<ejecución>/...` (nada se sobrescribe).

La representación reducida NO se usa como entrada de ningún otro modelo: eso exige una decisión explícita y
justificada del usuario, fuera de esta etapa. Un método que falla no detiene a los demás: queda como "error" o
"bloqueado" con su motivo. Los registros (log) solo contienen recuentos, nombres de columnas y parámetros.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd
import scipy.sparse as sp

from src.algorithms.base import AlgorithmError, NotSupportedError, PreparedData
from src.algorithms.clustering_report import scalar_extras
from src.algorithms.dimensionality import REGISTRY, get_dimensionality_class
from src.algorithms.dimensionality_report import render_dimensionality_report
from src.algorithms.persistence import save_model_bundle
from src.comparison.compare_representations import (
    RepresentationEntry, compare_representations, render_comparison_markdown)
from src.evaluation.dimensionality_metrics import evaluate_dimensionality, scree_diagnostic
from src.interpretation.dimensionality_profiles import interpret_dimensionality
from src.preparation.column_roles import ColumnRoles, build_id_frame
from src.validation.algorithm_requirements import ALGORITHMS
from src.validation.report import ValidationReport
from src.visualization import dimensionality_plots as dp
from src.visualization.clustering_plots import figure_path

SUMMARY_COLUMNS = [
    "algorithm", "status", "n_components", "n_features_prepared", "explained_variance_total", "reconstruction_r2",
    "trustworthiness", "continuity", "knn_preservation", "kl_divergence", "neighborhood_k", "fit_seconds",
    "peak_memory_mb", "has_transform", "has_inverse_transform", "only_fit_transform", "reusable", "model_file",
    "n_plots", "reason",
]


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _embedding_frame(id_frame: pd.DataFrame, embedding) -> pd.DataFrame:
    frame = id_frame.copy()
    frame.insert(0, "row_index", range(len(frame)))
    for j in range(embedding.shape[1]):
        frame[f"dim_{j + 1}"] = embedding[:, j]
    return frame


def _make_plots(algorithm, algo_cls, prepared, result, evaluation, interp, coloring, settings, viz_dir, logger) -> list[str]:
    """Genera los gráficos aplicables. Un gráfico que falla se avisa y no detiene la etapa."""
    made: list[str] = []
    display = ALGORITHMS[algorithm].display_name
    local_only = algorithm in ("tsne", "umap")
    top_n = settings["interpretation"]["top_n_variables"]

    def attempt(label, func):
        try:
            made.append(Path(func()).name)
        except Exception as exc:                          # noqa: BLE001 - sin valores de datos en el log
            logger.warning("Gráfico '%s' de %s no se pudo generar (%s).", label, algorithm, type(exc).__name__)

    def path(stem):
        return figure_path(viz_dir, f"{algorithm}_{stem}", settings)

    emb = result.embedding
    if evaluation is not None and evaluation.component_rows:
        diag = scree_diagnostic(prepared.X) if algorithm == "pca" else None
        note = ("Línea punteada: espectro completo de la matriz preparada (diagnóstico). "
                "TruncatedSVD no centra: su varianza no equivale a la de PCA." if algorithm == "truncated_svd" else
                "Línea punteada: espectro completo de la matriz preparada (diagnóstico)." if diag is not None else None)
        attempt("varianza", lambda: dp.plot_variance(
            evaluation.component_rows, f"{display}: varianza explicada", path("varianza"), settings, diag, note))
    if emb.shape[1] >= 2:
        attempt("dispersión", lambda: dp.plot_embedding(
            emb, coloring, f"{display}: dimensiones 1 y 2", path("dispersion_2d"), settings, local_only=local_only))
    if emb.shape[1] >= 3:
        attempt("pares", lambda: dp.plot_embedding_pairs(
            emb, coloring, f"{display}: pares de dimensiones", path("pares"), settings, local_only=local_only))
        attempt("3D", lambda: dp.plot_embedding_3d(
            emb, coloring, f"{display}: vista 3D", path("dispersion_3d"), settings, local_only=local_only))
    if interp is not None and interp.loadings is not None:
        attempt("pesos", lambda: dp.plot_loadings(
            interp.loadings, f"{display}: pesos por componente", path("pesos"), settings,
            top_n=max(top_n, 3), nonnegative=(algorithm == "nmf")))
    if evaluation is not None and evaluation.neighborhood_curve:
        attempt("vecindad", lambda: dp.plot_neighborhood_curve(
            pd.DataFrame(evaluation.neighborhood_curve), f"{display}: conservación de la vecindad",
            path("vecindad"), settings))
    return made


def run_dimensionality_stage(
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
    """Ejecuta la reducción de dimensionalidad. Devuelve ``{algoritmo: fila_resumen}``."""
    dr_cfg = settings["dimensionality_reduction"]
    seed = settings["run"]["random_seed"]
    id_frame = build_id_frame(df, roles)
    top_n = settings["interpretation"]["top_n_variables"]

    dr_dir = run_dir / "dimensionality_reduction"
    viz_dir = run_dir / "visualizations" / "dimensionality_reduction"
    metrics_dir = run_dir / "metrics"
    cmp_dir = run_dir / "comparison"
    enriched_dir = run_dir / "enriched_dataset"

    coloring = dp.make_coloring(df, settings["visualization"]["color_embedding_by"], list(roles.numeric))
    if coloring.note:
        logger.warning(coloring.note)

    results: dict[str, dict] = {}
    entries: list[RepresentationEntry] = []
    all_metric_rows: list[dict] = []
    all_components: list[dict] = []
    embeddings: dict[str, object] = {}
    enriched = id_frame.copy()
    enriched.insert(0, "row_index", range(len(enriched)))
    any_enabled = False

    for algorithm in REGISTRY:
        cfg = dr_cfg.get(algorithm, {})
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
            logger.warning("Reducción %s omitida: %s", algorithm, row["reason"])
            continue

        art = artifacts[algorithm]
        prepared = PreparedData(algorithm, art["preparer"], art["X"], art["profile"])
        algo_cls = get_dimensionality_class(algorithm)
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
            logger.error("Reducción %s falló: %s", algorithm, row["reason"])
            continue
        logger.info("Reducción %-14s: %d dimensiones desde %d columnas, %.2f s", algorithm, result.n_components,
                    n_features, result.fit_seconds)
        for w in result.warnings:
            logger.warning("%s: %s", algorithm, w)

        # --- 3. evaluar
        evaluation, eval_problem = None, None
        try:
            evaluation = evaluate_dimensionality(result, prepared, algo_cls, settings, seed)
        except (AlgorithmError, MemoryError, ValueError) as exc:
            eval_problem = str(exc) or type(exc).__name__
            logger.error("No se pudieron calcular las métricas de %s: %s", algorithm, eval_problem)
        for w in (evaluation.warnings if evaluation else []):
            logger.warning("%s: %s", algorithm, w)

        # --- 4. interpretar con los valores originales
        interp = None
        try:
            interp = interpret_dimensionality(result, prepared, df, algo_cls)
        except (ValueError, KeyError) as exc:
            logger.warning("Interpretación de %s no generada (%s).", algorithm, type(exc).__name__)
        used = list(prepared.preparer.selection.used)

        # --- 5. escribir resultados
        out = dr_dir / algorithm
        out.mkdir(parents=True, exist_ok=True)
        _embedding_frame(id_frame, result.embedding).to_csv(out / "embedding.csv", index=False, encoding="utf-8-sig")
        if evaluation and evaluation.component_rows:
            pd.DataFrame(evaluation.component_rows).to_csv(out / "explained_variance.csv", index=False, encoding="utf-8-sig")
        if evaluation and evaluation.neighborhood_curve:
            pd.DataFrame(evaluation.neighborhood_curve).to_csv(out / "neighborhood_curve.csv", index=False, encoding="utf-8-sig")
        if interp is not None:
            if interp.loadings is not None:
                interp.loadings.to_csv(out / "loadings.csv", index=False, encoding="utf-8-sig")
                interp.variable_share.to_csv(out / "variable_share.csv", index=False, encoding="utf-8-sig")
            interp.associations.to_csv(out / "dimension_associations.csv", index=False, encoding="utf-8-sig")
        _write_json(out / "params_used.json", {
            "algorithm": algorithm, "params_used": result.params_used,
            "params_library_defaults_not_set": result.params_library_defaults,
            "forced_by_template": result.forced_params, "capabilities": result.capabilities.to_dict(),
            "results": scalar_extras(result.extra), "warnings": result.warnings})
        (out / "informe.md").write_text(render_dimensionality_report(
            result, evaluation, interp, prepared.profile, used, algo_cls.reading_notes, top_n), encoding="utf-8")
        for j in range(result.n_components):
            enriched[f"{algorithm}_dim_{j + 1}"] = result.embedding[:, j]
        embeddings[algorithm] = result.embedding

        plots: list[str] = []
        if settings["visualization"]["enabled"]:
            plots = _make_plots(algorithm, algo_cls, prepared, result, evaluation, interp, coloring, settings,
                                viz_dir, logger)

        # --- 6. guardar el modelo SOLO si permite transformar datos nuevos
        model_file = None
        if result.capabilities.reusable:
            model_file = save_model_bundle(result, prepared.preparer, models_dir / f"dimensionality_{algorithm}.joblib",
                                           template_version).name

        k = settings["evaluation"]["dimensionality_reduction"]["headline_k"]
        row.update(
            status="ajustado", n_components=result.n_components, n_features_prepared=n_features,
            neighborhood_k=k, fit_seconds=round(result.fit_seconds, 4),
            peak_memory_mb=None if result.peak_memory_mb is None else round(result.peak_memory_mb, 2),
            has_transform=result.capabilities.has_transform,
            has_inverse_transform=result.capabilities.has_inverse_transform,
            only_fit_transform=result.capabilities.only_fit_transform, reusable=result.capabilities.reusable,
            model_file=model_file, n_plots=len(plots), reason=eval_problem or "")
        if evaluation:
            def r6(v):
                return None if v is None else round(v, 6)

            row.update(explained_variance_total=r6(evaluation.value("explained_variance_ratio_total")),
                       reconstruction_r2=r6(evaluation.value("reconstruction_r2")),
                       trustworthiness=r6(evaluation.value("trustworthiness", k=k)),
                       continuity=r6(evaluation.value("continuity", k=k)),
                       knn_preservation=r6(evaluation.value("knn_preservation", k=k)),
                       kl_divergence=r6(evaluation.value("kl_divergence")))
            all_metric_rows += evaluation.to_rows()
            all_components += evaluation.component_rows
            entries.append(RepresentationEntry(algorithm, display, algo_cls.linear, result, evaluation, prepared))

    # --- 7. resultados conjuntos
    if not any_enabled:
        logger.info("No hay métodos de reducción de dimensionalidad habilitados.")
        return results
    dr_dir.mkdir(parents=True, exist_ok=True)
    summary = pd.DataFrame(list(results.values()), columns=SUMMARY_COLUMNS)
    for col in ("n_components", "n_features_prepared", "neighborhood_k", "n_plots"):
        summary[col] = pd.to_numeric(summary[col]).astype("Int64")
    summary.to_csv(dr_dir / "dimensionality_reduction_summary.csv", index=False, encoding="utf-8-sig")
    summary[["algorithm", "status", "has_transform", "has_inverse_transform", "only_fit_transform", "reusable",
             "model_file"]].to_csv(dr_dir / "dimensionality_reduction_capabilities.csv", index=False, encoding="utf-8-sig")
    if all_metric_rows:
        metrics_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(all_metric_rows).to_csv(metrics_dir / "dimensionality_reduction_metrics.csv", index=False,
                                             encoding="utf-8-sig")
    if len(enriched.columns) > len(id_frame.columns) + 1:
        enriched_dir.mkdir(parents=True, exist_ok=True)
        enriched.to_csv(enriched_dir / "dimensionality_embeddings.csv", index=False, encoding="utf-8-sig")

    if settings["comparison"]["enabled"] and entries:
        cmp_dir.mkdir(parents=True, exist_ok=True)
        cmp = compare_representations(entries, settings, seed)
        k = settings["evaluation"]["dimensionality_reduction"]["headline_k"]
        cmp.summary.to_csv(cmp_dir / "dimensionality_comparison_summary.csv", index=False, encoding="utf-8-sig")
        cmp.metrics.to_csv(cmp_dir / "dimensionality_comparison_metrics.csv", index=False, encoding="utf-8-sig")
        cmp.curves.to_csv(cmp_dir / "dimensionality_neighborhood_curves.csv", index=False, encoding="utf-8-sig")
        cmp.overlap.to_csv(cmp_dir / "dimensionality_neighborhood_overlap.csv", encoding="utf-8-sig")
        (cmp_dir / "informe_comparacion_reduccion.md").write_text(render_comparison_markdown(cmp, k), encoding="utf-8")
        for w in cmp.warnings[1:]:
            logger.warning("Comparación: %s", w)
        if settings["visualization"]["enabled"] and len(entries) > 1:
            cdir = run_dir / "visualizations" / "comparison"
            for label, func in (
                ("curvas", lambda: dp.plot_neighborhood_curve(
                    cmp.curves, "Conservación de la vecindad por método", figure_path(cdir, "dimensionality_vecindad", settings), settings)),
                ("cuadrícula", lambda: dp.plot_embeddings_grid(
                    embeddings, coloring, "Representaciones 2D por método", figure_path(cdir, "dimensionality_embeddings", settings),
                    settings, local_only={a for a in embeddings if a in ("tsne", "umap")})),
                ("solapamiento", lambda: dp.plot_overlap_heatmap(
                    cmp.overlap, k, "Solapamiento de vecindades entre métodos",
                    figure_path(cdir, "dimensionality_solapamiento", settings), settings)),
            ):
                try:
                    func()
                except Exception as exc:                  # noqa: BLE001
                    logger.warning("Gráfico comparativo '%s' no generado (%s).", label, type(exc).__name__)
    return results

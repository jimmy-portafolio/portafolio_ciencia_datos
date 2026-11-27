"""Etapa de clustering de la Fase 3.

Para cada algoritmo de clustering habilitado, compatible y ya preparado:

1. valida los VALORES de sus parámetros (rangos, tipos y combinaciones) antes de ajustar,
2. ajusta el algoritmo con la matriz que le preparó la Fase 2 (en memoria),
3. calcula las métricas internas en el espacio propio del algoritmo,
4. perfila los grupos con los valores originales del dataset limpio,
5. genera gráficos,
6. guarda el modelo con Joblib SOLO si es reutilizable con datos nuevos,
7. escribe todo en `reports/<ejecución>/...` (nada se sobrescribe).

Un algoritmo que falla no detiene a los demás: queda registrado como "error" o "bloqueado" con su motivo.
Los registros (log) solo contienen recuentos, nombres de columnas y parámetros; nunca valores de los datos.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from src.algorithms.base import AlgorithmError, NotSupportedError, PreparedData
from src.algorithms.clustering import REGISTRY, get_clustering_class
from src.algorithms.clustering_report import render_algorithm_report, scalar_extras
from src.algorithms.persistence import save_model_bundle
from src.comparison.compare_models import ComparisonEntry, compare_clusterings, render_comparison_markdown
from src.evaluation.clustering_metrics import evaluate_clustering
from src.interpretation.cluster_profiles import profile_clusters
from src.preparation.column_roles import ColumnRoles, build_id_frame
from src.validation.algorithm_requirements import ALGORITHMS
from src.validation.report import ValidationReport
from src.visualization import clustering_plots as cp
from src.visualization.projection import project_2d

SUMMARY_COLUMNS = [
    "algorithm", "status", "n_clusters", "noise_pct", "fit_seconds", "peak_memory_mb", "evaluation_space",
    "silhouette", "davies_bouldin", "calinski_harabasz", "cost", "has_predict", "has_transform",
    "only_fit_predict", "reusable", "model_file", "n_plots", "reason",
]


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _labels_frame(id_frame: pd.DataFrame, labels, extra: dict) -> pd.DataFrame:
    """Etiquetas por fila (con ids). Si el algoritmo da una probabilidad o fuerza de pertenencia, se añade."""
    frame = id_frame.copy()
    frame.insert(0, "row_index", range(len(frame)))
    frame["cluster"] = labels
    n = len(frame)
    probs = extra.get("probabilities")
    if probs is not None and getattr(probs, "shape", (0,))[0] == n and probs.ndim == 2:
        for j in range(probs.shape[1]):
            frame[f"prob_cluster_{j}"] = probs[:, j]
    for key in ("max_probability", "membership_strength"):
        values = extra.get(key)
        if values is not None and len(values) == n:
            frame[key] = values
    return frame


def _make_plots(algorithm, algo, prepared, result, space, profile, df, settings, viz_dir, logger) -> list[str]:
    """Genera los gráficos aplicables. Un gráfico que falla se avisa y no detiene la etapa."""
    vcfg = settings["visualization"]
    made: list[str] = []
    display = ALGORITHMS[algorithm].display_name
    seed = settings["run"]["random_seed"]

    def attempt(label, func):
        try:
            path = func()
            if path is not None:
                made.append(str(Path(path).name))
        except Exception as exc:                          # noqa: BLE001 - sin valores de datos en el log
            logger.warning("Gráfico '%s' de %s no se pudo generar (%s).", label, algorithm, type(exc).__name__)

    attempt("tamaños", lambda: cp.plot_cluster_sizes(
        profile.sizes, f"{display}: tamaño de cada grupo", cp.figure_path(viz_dir, f"{algorithm}_tamanos", settings), settings))
    if space is not None:
        def scatter():
            proj = project_2d(space, vcfg["max_points_scatter"], seed)
            return cp.plot_scatter(
                proj, result.labels, f"{display}: grupos en 2D", cp.figure_path(viz_dir, f"{algorithm}_dispersion", settings),
                settings, space_description=space.description)
        attempt("dispersión", scatter)
    attempt("variables", lambda: cp.plot_variable_distributions(
        df, result.labels, profile, f"{display}: variables que más diferencian a los grupos",
        cp.figure_path(viz_dir, f"{algorithm}_variables", settings), settings, vcfg["top_n_variables"]))
    if "linkage_matrix" in result.extra:
        n_clusters = result.params_used.get("n_clusters")
        attempt("dendrograma", lambda: cp.plot_dendrogram(
            result.extra["linkage_matrix"], n_clusters, f"{display}: dendrograma",
            cp.figure_path(viz_dir, f"{algorithm}_dendrograma", settings), settings))
    if algorithm == "dbscan" and not hasattr(prepared.X, "categorical_indices"):
        attempt("k-distancia", lambda: cp.plot_k_distance(
            prepared.X, int(result.params_used.get("min_samples", 5)), result.params_used.get("metric", "euclidean"),
            result.params_used.get("eps"), "DBSCAN: distancia al k-ésimo vecino",
            cp.figure_path(viz_dir, f"{algorithm}_k_distancia", settings), settings, seed))
    return made


def run_clustering_stage(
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
    """Ejecuta el clustering. Devuelve ``{algoritmo: fila_resumen}``."""
    clustering_cfg = settings["clustering"]
    seed = settings["run"]["random_seed"]
    id_frame = build_id_frame(df, roles)
    ordinal_orders = dict(roles.ordinal_orders)
    profile_categorical = roles.categorical + roles.ordinal
    top_n = settings["interpretation"]["top_n_variables"]
    max_cat = settings["interpretation"]["max_categories_listed"]
    max_gb = settings["validation"]["max_distance_matrix_gb"]

    clus_dir = run_dir / "clustering"
    viz_dir = run_dir / "visualizations" / "clustering"
    metrics_dir = run_dir / "metrics"
    cmp_dir = run_dir / "comparison"
    enriched_dir = run_dir / "enriched_dataset"

    results: dict[str, dict] = {}
    entries: list[ComparisonEntry] = []
    all_metric_rows: list[dict] = []
    enriched = id_frame.copy()
    enriched.insert(0, "row_index", range(len(enriched)))
    any_enabled = False

    for algorithm in REGISTRY:
        cfg = clustering_cfg.get(algorithm, {})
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
            logger.warning("Clustering %s omitido: %s", algorithm, row["reason"])
            continue

        art = artifacts[algorithm]
        prepared = PreparedData(algorithm, art["preparer"], art["X"], art["profile"])
        algo = get_clustering_class(algorithm)(cfg.get("params"), prepared.profile, seed)
        if hasattr(algo, "max_distance_gb"):
            algo.max_distance_gb = max_gb

        # --- 1. validar valores de parámetros (antes de ajustar)
        problems = algo.check_params(algo.params_to_check(), prepared.n_rows, prepared.profile)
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
            logger.error("Clustering %s falló: %s", algorithm, row["reason"])
            continue
        logger.info("Clustering %-18s: %d grupos, ruido=%d, %.2f s", algorithm, result.n_clusters, result.n_noise,
                    result.fit_seconds)
        for w in result.warnings:
            logger.warning("%s: %s", algorithm, w)

        # --- 3. evaluar (en el espacio propio del algoritmo)
        space, evaluation, eval_problem = None, None, None
        try:
            space = algo.evaluation_space(prepared, result, max_gb=max_gb)
            evaluation = evaluate_clustering(result, space, algo.supports_noise, settings, algo.cost_lower_is_better)
        except (AlgorithmError, MemoryError, ValueError) as exc:
            eval_problem = str(exc) or type(exc).__name__
            logger.error("No se pudieron calcular las métricas de %s: %s", algorithm, eval_problem)
        for w in (evaluation.warnings if evaluation else []):
            logger.warning("%s: %s", algorithm, w)

        # --- 4. perfilar grupos con los valores originales
        used = list(getattr(prepared.preparer, "selection").used)
        profile = profile_clusters(df, result.labels, algorithm, roles.numeric, profile_categorical,
                                   ordinal_orders, used)

        # --- 5. escribir resultados
        out = clus_dir / algorithm
        out.mkdir(parents=True, exist_ok=True)
        _labels_frame(id_frame, result.labels, result.extra).to_csv(out / "labels.csv", index=False, encoding="utf-8-sig")
        profile.sizes.to_csv(out / "profile_sizes.csv", index=False, encoding="utf-8-sig")
        profile.numeric.to_csv(out / "profile_numeric.csv", index=False, encoding="utf-8-sig")
        profile.categorical.to_csv(out / "profile_categorical.csv", index=False, encoding="utf-8-sig")
        profile.differentiation.to_csv(out / "profile_differentiation.csv", index=False, encoding="utf-8-sig")
        _write_json(out / "params_used.json", {
            "algorithm": algorithm, "params_used": result.params_used,
            "params_library_defaults_not_set": result.params_library_defaults,
            "forced_by_template": result.forced_params, "capabilities": result.capabilities.to_dict(),
            "results": scalar_extras(result.extra), "warnings": result.warnings})
        (out / "informe.md").write_text(render_algorithm_report(
            result, evaluation, profile, prepared.profile, used, top_n, max_cat), encoding="utf-8")
        enriched[f"cluster_{algorithm}"] = result.labels

        plots: list[str] = []
        if settings["visualization"]["enabled"]:
            plots = _make_plots(algorithm, algo, prepared, result, space, profile, df, settings, viz_dir, logger)

        # --- 6. guardar el modelo SOLO si es reutilizable
        model_file = None
        if result.capabilities.reusable:
            model_file = save_model_bundle(result, prepared.preparer, models_dir / f"clustering_{algorithm}.joblib",
                                           template_version).name

        row.update(
            status="ajustado", n_clusters=result.n_clusters,
            noise_pct=round(evaluation.noise_pct, 2) if evaluation else round(100 * result.n_noise / len(result.labels), 2),
            fit_seconds=round(result.fit_seconds, 4),
            peak_memory_mb=None if result.peak_memory_mb is None else round(result.peak_memory_mb, 2),
            evaluation_space=space.key if space else "no_disponible",
            has_predict=result.capabilities.has_predict, has_transform=result.capabilities.has_transform,
            only_fit_predict=result.capabilities.only_fit_predict, reusable=result.capabilities.reusable,
            model_file=model_file, n_plots=len(plots), reason=eval_problem or "")
        if evaluation:
            for key in ("silhouette", "davies_bouldin", "calinski_harabasz", "cost"):
                row[key] = evaluation.value(key)
            all_metric_rows += evaluation.to_rows()
            entries.append(ComparisonEntry(algorithm, display, result, evaluation, prepared))

    # --- 7. resultados conjuntos
    if not any_enabled:
        logger.info("No hay algoritmos de clustering habilitados.")
        return results
    clus_dir.mkdir(parents=True, exist_ok=True)
    summary = pd.DataFrame(list(results.values()), columns=SUMMARY_COLUMNS)
    for col in ("n_clusters", "n_plots"):
        summary[col] = pd.to_numeric(summary[col]).astype("Int64")
    summary.to_csv(clus_dir / "clustering_summary.csv", index=False, encoding="utf-8-sig")
    summary[["algorithm", "status", "has_predict", "has_transform", "only_fit_predict", "reusable", "model_file"]] \
        .to_csv(clus_dir / "clustering_capabilities.csv", index=False, encoding="utf-8-sig")
    if all_metric_rows:
        metrics_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(all_metric_rows).to_csv(metrics_dir / "clustering_metrics.csv", index=False, encoding="utf-8-sig")
    if len(enriched.columns) > len(id_frame.columns) + 1:
        enriched_dir.mkdir(parents=True, exist_ok=True)
        enriched.to_csv(enriched_dir / "clustering_labels.csv", index=False, encoding="utf-8-sig")

    if settings["comparison"]["enabled"] and entries:
        cmp_dir.mkdir(parents=True, exist_ok=True)
        cmp = compare_clusterings(entries)
        cmp.summary.to_csv(cmp_dir / "clustering_comparison_summary.csv", index=False, encoding="utf-8-sig")
        cmp.metrics.to_csv(cmp_dir / "clustering_comparison_metrics.csv", index=False, encoding="utf-8-sig")
        cmp.ari.to_csv(cmp_dir / "clustering_ari.csv", encoding="utf-8-sig")
        cmp.nmi.to_csv(cmp_dir / "clustering_nmi.csv", encoding="utf-8-sig")
        cmp.n_common.to_csv(cmp_dir / "clustering_n_common.csv", encoding="utf-8-sig")
        (cmp_dir / "informe_comparacion.md").write_text(render_comparison_markdown(cmp), encoding="utf-8")
        for w in cmp.warnings[1:]:
            logger.warning("Comparación: %s", w)
        if settings["visualization"]["enabled"] and len(cmp.ari) > 1:
            try:
                cp.plot_ari_heatmap(cmp.ari, "Concordancia entre algoritmos (ARI)",
                                    cp.figure_path(run_dir / "visualizations" / "comparison", "clustering_ari", settings),
                                    settings)
            except Exception as exc:                      # noqa: BLE001
                logger.warning("Mapa de calor ARI no generado (%s).", type(exc).__name__)
    return results

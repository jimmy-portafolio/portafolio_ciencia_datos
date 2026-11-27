"""Punto de entrada de unsupervised_ml_template.

Uso (PowerShell, desde la carpeta raíz del proyecto, con el entorno virtual activo):

    python main.py --config config/settings.yaml

FASE 6 (esta versión, la última): carga el dataset limpio, identifica el rol de cada
columna, valida la entrada, PREPARA los datos en memoria para cada algoritmo
compatible y EJECUTA los algoritmos habilitados de clustering (métricas,
perfiles de grupos, gráficos, comparación), de reducción de dimensionalidad
(varianza explicada, reconstrucción, conservación de vecindad, pesos por
variable, gráficos, comparación) y de detección de anomalías (puntuaciones
originales, umbral, observaciones más anómalas con sus valores, variables que
las diferencian, gráficos y coincidencias entre detectores), con modelos
guardados solo cuando permiten procesar datos nuevos. NUNCA se elimina una
observación. Además (Fase 6): estabilidad frente a la semilla, barridos
descriptivos de k y n_components, un dataset enriquecido único, la comparación
general entre familias, la exportación (CSV, Excel, Parquet) y el manifiesto de
trazabilidad (`run_manifest.json`).

Otras opciones:

    python main.py --list-runs        lista las ejecuciones anteriores (no ejecuta nada)

Códigos de salida:
    0  todo correcto (puede haber advertencias)
    2  la validación, la preparación o algún algoritmo encontraron errores
       (datos, parámetros inválidos o un algoritmo que falló)
    3  error de configuración o de lectura del archivo (no se pudo empezar)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

from src.data_access.load_clean_data import (
    DataLoadError,
    load_clean_data,
    load_type_detection,
    read_preproc_run_info,
)
from src.algorithms.run_anomaly import run_anomaly_stage
from src.algorithms.run_clustering import run_clustering_stage
from src.algorithms.run_dimensionality import run_dimensionality_stage
from src.algorithms.run_stability import run_stability_stage
from src.algorithms.run_sweeps import run_sweeps_stage
from src.comparison.run_general import run_general_comparison_stage
from src.export.export_results import run_export_stage
from src.export.unified_dataset import build_unified_dataset
from src.preparation.column_roles import resolve_column_roles
from src.preparation.run_preparation import run_preparation_stage
from src.tracking.experiment_tracking import build_manifest, format_runs, list_runs, write_manifest
from src.utils.logging_config import setup_logging
from src.utils.reproducibility import (
    create_unique_run_dir,
    get_environment_info,
    set_global_seed,
    sha256_file,
)
from src.utils.settings import ConfigError, load_settings, resolve_path
from src.validation.export_validation import write_validation_outputs
from src.validation.validate_model_input import validate_model_input

TEMPLATE_VERSION = "0.6.0-fase6"

EXIT_OK = 0
EXIT_VALIDATION_ERRORS = 2
EXIT_CONFIG_OR_LOAD_ERROR = 3


def run(config_path: str | Path, base_dir: Path | None = None) -> int:
    """Ejecuta la plantilla (Fases 1 a 6) y devuelve el código de salida."""
    base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent
    config_path = Path(config_path)
    if not config_path.is_absolute():
        config_path = (Path.cwd() / config_path) if (Path.cwd() / config_path).exists() else (base_dir / config_path)

    # --- 1. Configuración -------------------------------------------------
    try:
        settings = load_settings(config_path)
    except ConfigError as exc:
        print(f"[ERROR DE CONFIGURACION] {exc}")
        return EXIT_CONFIG_OR_LOAD_ERROR

    run_cfg = settings["run"]
    started = datetime.now()
    run_id, run_dir = create_unique_run_dir(resolve_path(run_cfg["output_dir"], base_dir), started)
    logger = setup_logging(resolve_path(run_cfg["log_dir"], base_dir), run_id, run_cfg["log_level"])
    set_global_seed(run_cfg["random_seed"])
    logger.info("Inicio de %s (plantilla %s). Semilla=%s", run_id, TEMPLATE_VERSION, run_cfg["random_seed"])

    # Copia de la configuración efectiva para reproducir la ejecución.
    shutil.copyfile(config_path, run_dir / "configuracion_usada.yaml")

    # --- 2. Carga del dataset limpio ---------------------------------------
    try:
        loaded = load_clean_data(settings["input"], base_dir, settings["columns"]["id_columns"])
    except DataLoadError as exc:
        logger.error("No se pudo cargar el dataset: %s", exc)
        return EXIT_CONFIG_OR_LOAD_ERROR
    logger.info("Dataset leido: formato=%s, filas=%d, columnas=%d, sha256=%s...",
                loaded.file_format, loaded.n_rows, loaded.n_columns, loaded.sha256[:12])

    # --- 3. deteccion_de_tipos.csv y trazabilidad con preproc_template (opcionales) ---
    extra_issues = []
    type_hints: dict[str, str] = {}
    td_file = settings["input"]["type_detection_file"]
    if td_file:
        type_hints, td_issues = load_type_detection(
            resolve_path(td_file, base_dir), settings["type_detection"])
        extra_issues += td_issues

    preproc_info = None
    if settings["input"]["preproc_run_dir"]:
        preproc_info = read_preproc_run_info(resolve_path(settings["input"]["preproc_run_dir"], base_dir))

    # --- 4. Roles y validación (el DataFrame NO se modifica) ----------------
    roles = resolve_column_roles(loaded.df, settings, type_hints)
    report = validate_model_input(loaded.df, roles, settings, extra_issues)
    out_paths = write_validation_outputs(report, roles, run_dir / "validation")

    # --- 5. Preparación interna por algoritmo (Fase 2) -------------------------
    prep_results: dict = {}
    artifacts: dict = {}
    models_dir = resolve_path(run_cfg["models_dir"], base_dir) / run_id
    if not report.global_errors:
        prep_results = run_preparation_stage(
            loaded.df, roles, settings, report, run_dir, models_dir, TEMPLATE_VERSION, logger, artifacts)
    else:
        logger.error("Se omite la preparacion: hay errores de datos que afectan a todos los algoritmos.")
    blocked_in_preparation = [a for a, r in prep_results.items() if r["status"] == "bloqueado"]

    # --- 5b. Clustering (Fase 3) ----------------------------------------------
    clustering_results: dict = {}
    if not report.global_errors:
        clustering_results = run_clustering_stage(
            loaded.df, roles, settings, report, prep_results, artifacts, run_dir, models_dir,
            TEMPLATE_VERSION, logger)
    failed_clustering = [a for a, r in clustering_results.items() if r["status"] in ("bloqueado", "error")]

    # --- 5c. Reducción de dimensionalidad (Fase 4) -----------------------------
    dimensionality_results: dict = {}
    if not report.global_errors:
        dimensionality_results = run_dimensionality_stage(
            loaded.df, roles, settings, report, prep_results, artifacts, run_dir, models_dir,
            TEMPLATE_VERSION, logger)
    failed_dimensionality = [a for a, r in dimensionality_results.items() if r["status"] in ("bloqueado", "error")]

    # --- 5d. Detección de anomalías (Fase 5) -----------------------------------
    anomaly_results: dict = {}
    if not report.global_errors:
        anomaly_results = run_anomaly_stage(
            loaded.df, roles, settings, report, prep_results, artifacts, run_dir, models_dir,
            TEMPLATE_VERSION, logger)
    failed_anomaly = [a for a, r in anomaly_results.items() if r["status"] in ("bloqueado", "error")]

    # --- 5e. Estabilidad frente a la semilla (Fase 6) ---------------------------
    stage_results = {"clustering": clustering_results, "dimensionality_reduction": dimensionality_results,
                     "anomaly_detection": anomaly_results}
    stability_results: dict = {}
    if not report.global_errors:
        stability_results = run_stability_stage(loaded.df, roles, settings, stage_results, artifacts, run_dir, logger)

    # --- 5f. Barridos de k y de n_components (Fase 6) ---------------------------
    sweep_results: dict = {}
    if not report.global_errors:
        sweep_results = run_sweeps_stage(loaded.df, roles, settings, stage_results, artifacts, run_dir, logger)

    # --- 5g. Dataset enriquecido, comparación general y exportación (Fase 6) ----
    unified = None
    if not report.global_errors and any(rows for rows in stage_results.values()):
        try:
            unified = build_unified_dataset(loaded.df, roles, run_dir, run_id, stage_results)
            for warning in unified.warnings:
                logger.warning("Dataset enriquecido: %s", warning)
            logger.info("Dataset enriquecido: %d filas, %d columnas, unido por %s; %d resultado(s) unido(s), %d sin unir.",
                        len(unified.frame), unified.frame.shape[1], unified.join_method, len(unified.joined),
                        len(unified.not_joined))
        except Exception as exc:  # no debe tumbar la ejecución: los resultados por algoritmo ya existen
            logger.error("No se pudo construir el dataset enriquecido (%s): %s", type(exc).__name__, exc)
    general = None
    if not report.global_errors:
        general = run_general_comparison_stage(
            settings, stage_results, prep_results, artifacts, unified, list(loaded.df.columns), run_dir, run_id,
            logger, stability_results, sweep_results)
    export_status = run_export_stage(settings, unified, stage_results, stability_results, sweep_results, general,
                                     run_dir, logger) if not report.global_errors else {}

    # --- 6. Registro de la ejecución ---------------------------------------
    run_info = {
        "run_id": run_id,
        "template_version": TEMPLATE_VERSION,
        "phase": 6,
        "started_at": started.isoformat(timespec="seconds"),
        "random_seed": run_cfg["random_seed"],
        "config_file": str(config_path),
        "config_sha256": sha256_file(config_path),
        "input": {
            "file": str(loaded.path),
            "dataset_name": loaded.path.stem,
            "format": loaded.file_format,
            "sha256": loaded.sha256,
            "n_rows": loaded.n_rows,
            "n_columns": loaded.n_columns,
        },
        "columns": {
            "used_for_modeling": roles.modeling_columns,
            "id": roles.ids,
            "excluded_by_user": roles.excluded,
            "auxiliary": roles.auxiliary,
            "date_excluded": roles.dates,
            "unresolved": roles.unresolved,
        },
        "validation": {"errors": len(report.errors), "warnings": len(report.warnings),
                       "infos": len(report.infos)},
        "preparation": {a: {"status": r["status"], "n_columns": r["n_resulting_columns"],
                            "model_file": r["model_file"]} for a, r in prep_results.items()},
        "clustering": {a: {"status": r["status"], "n_clusters": None if r["n_clusters"] is None else int(r["n_clusters"]),
                           "evaluation_space": r["evaluation_space"], "reusable": r["reusable"],
                           "model_file": r["model_file"], "reason": r["reason"]}
                       for a, r in clustering_results.items()},
        "dimensionality_reduction": {
            a: {"status": r["status"], "n_components": None if r["n_components"] is None else int(r["n_components"]),
                "reusable": r["reusable"], "only_fit_transform": r["only_fit_transform"],
                "model_file": r["model_file"], "reason": r["reason"]}
            for a, r in dimensionality_results.items()},
        "anomaly_detection": {
            a: {"status": r["status"], "detection_mode": r["detection_mode"],
                "n_anomalies": None if r["n_anomalies"] is None else int(r["n_anomalies"]),
                "threshold": r["threshold"], "reusable": r["reusable"], "model_file": r["model_file"],
                "reference_status": r["reference_status"], "reason": r["reason"]}
            for a, r in anomaly_results.items()},
        "stability": {k: r.to_row() for k, r in stability_results.items()},
        "sweeps": {k: r.to_row() for k, r in sweep_results.items()},
        "export": export_status,
        "preproc_template_trace": preproc_info,
        "generated_files": [str(p.relative_to(run_dir)) for p in out_paths.values()],
        "environment": get_environment_info(),
    }
    (run_dir / "run_info.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False), encoding="utf-8")
    try:  # el manifiesto se escribe el último: lista (con hash) todo lo que hay en la carpeta
        manifest = build_manifest(run_info, settings, stage_results, artifacts, prep_results, run_dir, models_dir,
                                  stability_results, sweep_results, export_status, unified)
        write_manifest(run_dir, manifest)
    except Exception as exc:
        logger.error("No se pudo escribir run_manifest.json (%s): %s", type(exc).__name__, exc)

    # --- 7. Resumen en pantalla (solo recuentos y nombres) -------------------
    logger.info("Validacion: %d error(es), %d advertencia(s), %d informacion(es).",
                len(report.errors), len(report.warnings), len(report.infos))
    for issue in report.errors + report.warnings:
        target = f" [{issue.column or issue.algorithm}]" if (issue.column or issue.algorithm) else ""
        logger.log(40 if issue.severity == "ERROR" else 30, "%s%s %s", issue.code, target, issue.message)
    for alg, st in report.algorithm_status.items():
        logger.info("Algoritmo %-22s -> %s (%s)", alg, st["status"], st["reason"])
    logger.info("Reportes en: %s", run_dir)

    # Resumen claro de qué se ejecutó y qué no (útil cuando la ejecución queda parcial)
    n_fitted = sum(1 for rows in stage_results.values() for r in (rows or {}).values() if r.get("status") == "ajustado")
    not_run = [(fam, alg, r) for fam, rows in stage_results.items() for alg, r in (rows or {}).items()
               if r.get("status") != "ajustado"]
    logger.info("Resumen: %d algoritmo(s) ajustado(s); %d no se ejecutaron.", n_fitted, len(not_run))
    for fam, alg, r in not_run:
        logger.warning("No se ejecutó %s (%s): %s", alg, fam, str(r.get("reason") or r.get("status"))[:300])
    if report.global_errors:
        logger.error("NINGÚN algoritmo se ejecutó: hay errores en los datos que afectan a todos (ver arriba). "
                     "La plantilla no limpia ni imputa datos: corrige el dataset (por ejemplo con preproc_template) "
                     "o declara las columnas en settings.yaml.")
    elif n_fitted and (report.has_errors or blocked_in_preparation or failed_clustering or failed_dimensionality
                       or failed_anomaly):
        logger.warning("EJECUCIÓN PARCIAL: %d algoritmo(s) sí terminaron y sus resultados son válidos; los demás "
                       "quedaron sin ejecutar por el motivo indicado arriba (se devuelve el código %d para que lo "
                       "notes).", n_fitted, EXIT_VALIDATION_ERRORS)

    if report.has_errors or blocked_in_preparation or failed_clustering or failed_dimensionality or failed_anomaly:
        logger.error("Hay errores de validacion, de preparacion o de algun algoritmo. Corrigelos y vuelve a "
                     "ejecutar; consulta validation/informe_validacion.md, preparation/preparation_summary.csv, "
                     "clustering/clustering_summary.csv y "
                     "dimensionality_reduction/dimensionality_reduction_summary.csv y "
                     "anomaly_detection/anomaly_detection_summary.csv.")
        return EXIT_VALIDATION_ERRORS
    logger.info("Fase 6 completada. Empieza por %s/comparison/informe_comparacion_general.md y %s/run_manifest.json.",
                run_dir.name, run_dir.name)
    return EXIT_OK


def list_previous_runs(config_path: str | Path, base_dir: Path | None = None) -> int:
    """Muestra una tabla con las ejecuciones anteriores. No crea carpetas ni modifica nada."""
    base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent
    config_path = Path(config_path)
    if not config_path.is_absolute():
        config_path = (Path.cwd() / config_path) if (Path.cwd() / config_path).exists() else (base_dir / config_path)
    try:
        settings = load_settings(config_path)
    except ConfigError as exc:
        print(f"[ERROR DE CONFIGURACION] {exc}")
        return EXIT_CONFIG_OR_LOAD_ERROR
    print(format_runs(list_runs(resolve_path(settings["run"]["output_dir"], base_dir))))
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    # En Windows la consola puede usar cp1252: forzamos UTF-8 para no fallar con tildes.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="unsupervised_ml_template - Fase 6: validacion, preparacion, clustering, reduccion de dimensionalidad, "
                    "deteccion de anomalias, estabilidad, comparacion general, exportacion y trazabilidad.")
    parser.add_argument("--config", default="config/settings.yaml",
                        help="Ruta de settings.yaml (por defecto config/settings.yaml).")
    parser.add_argument("--list-runs", action="store_true",
                        help="Lista las ejecuciones anteriores (carpeta run.output_dir) y termina, sin ejecutar nada.")
    args = parser.parse_args(argv)
    if args.list_runs:
        return list_previous_runs(args.config)
    return run(args.config)


if __name__ == "__main__":
    sys.exit(main())

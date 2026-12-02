"""Punto de entrada del EDA (CRISP-DM: Data Understanding).

Uso (Windows, con el entorno virtual activado)::

    python main.py --config config/default.yaml
    python main.py --config config/example_sales.yaml

Flujo: configuración -> logger -> carga -> validación -> análisis -> reportes.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import matplotlib

matplotlib.use("Agg")  # backend sin ventanas: solo se guardan archivos

import pandas as pd  # noqa: E402
from pandas.api import types as ptypes  # noqa: E402

from src.analysis.categorical_analysis import run_categorical_analysis  # noqa: E402
from src.analysis.correlation_analysis import run_correlation_analysis  # noqa: E402
from src.analysis.datetime_analysis import (  # noqa: E402
    convert_datetime_columns,
    detect_datetime_columns,
    run_datetime_analysis,
)
from src.analysis.duplicates import run_duplicate_analysis  # noqa: E402
from src.analysis.missing_values import run_missing_analysis  # noqa: E402
from src.analysis.numeric_analysis import run_numeric_analysis  # noqa: E402
from src.analysis.outlier_analysis import run_outlier_analysis  # noqa: E402
from src.analysis.numeric_analysis import coerce_numeric_columns  # noqa: E402
from src.analysis.overview import classify_columns, run_overview_analysis  # noqa: E402
from src.config.config_loader import PROJECT_ROOT, ConfigError, load_config  # noqa: E402
from src.data.loaders import (  # noqa: E402
    DataLoadError,
    load_local_tabular_file,
    reject_remote_path,
)
from src.data.validators import DataValidationError, validate_dataframe  # noqa: E402
from src.reporting.dashboard import DASHBOARD_FILE_NAME, write_dashboard  # noqa: E402
from src.reporting.html_report import write_html_report  # noqa: E402
from src.reporting.markdown_report import (  # noqa: E402
    build_report_sections,
    generate_findings,
    generate_recommendations,
    write_markdown_report,
)
from src.utils.file_utils import OutputPaths, build_output_paths, persist_table, resolve_path  # noqa: E402
from src.utils.logger import setup_logger  # noqa: E402
from src.visualization.report_plots import save_column_types_figure  # noqa: E402

logger = logging.getLogger("src.main")

EXIT_OK = 0
EXIT_UNEXPECTED_ERROR = 1
EXIT_CONFIG_ERROR = 2
EXIT_DATA_ERROR = 3
EXIT_VALIDATION_ERROR = 4

MARKDOWN_REPORT_NAME = "eda_report.md"
HTML_REPORT_NAME = "eda_report.html"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Lee los argumentos de la terminal."""
    parser = argparse.ArgumentParser(
        description="Plantilla de EDA (Análisis Exploratorio de Datos) para archivos CSV, Excel y Parquet.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/default.yaml"),
        help="Ruta del archivo YAML de configuración (por defecto: config/default.yaml).",
    )
    return parser.parse_args(argv)


def resolve_config_path(config_arg: Path) -> Path:
    """Resuelve la ruta del YAML: primero relativa a la carpeta actual y luego a la raíz del proyecto."""
    candidate = Path(config_arg).expanduser()
    if candidate.is_file():
        return candidate.resolve()
    alternative = PROJECT_ROOT / candidate
    return alternative.resolve() if alternative.is_file() else candidate


def _run_step(
    name: str,
    func: Callable[[], Any],
    results: dict[str, Any],
) -> None:
    """Ejecuta un análisis; si falla, registra el error y continúa con el resto."""
    try:
        results[name] = func()
    except Exception as exc:  # noqa: BLE001 - un análisis fallido no debe tumbar todo el EDA
        logger.exception("Falló el análisis '%s'", name)
        results[name] = None
        results.setdefault("errors", {})[name] = f"{type(exc).__name__}: {exc}"


def run_analyses(
    df: pd.DataFrame, cfg: Mapping[str, Any], outputs: OutputPaths | None
) -> dict[str, Any]:
    """Ejecuta los análisis habilitados en la configuración y devuelve todos los resultados.

    El DataFrame original NO se modifica: las columnas de fecha se convierten en una copia.
    """
    analysis_cfg = cfg["analysis"]
    results: dict[str, Any] = {"skipped": [], "errors": {}}

    def enabled(config_name: str, result_key: str) -> bool:
        """¿Está habilitado el análisis? Si no, deja su resultado en None y lo registra como omitido."""
        is_enabled = bool(analysis_cfg.get(config_name, {}).get("enabled", True))
        if not is_enabled:
            logger.info("Análisis '%s' desactivado en la configuración.", config_name)
            results["skipped"].append(result_key)
            results[result_key] = None
        return is_enabled

    # Conversión de fechas (sobre una copia) -----------------------------------------------
    datetime_cfg = analysis_cfg.get("datetime", {})
    date_columns: list[str] = []
    df_typed = df
    if datetime_cfg.get("enabled", True):
        dayfirst = datetime_cfg.get("dayfirst", "auto")
        date_columns = detect_datetime_columns(
            df, datetime_cfg.get("date_columns", []), bool(datetime_cfg.get("autodetect", True)), dayfirst=dayfirst
        )
        df_typed = convert_datetime_columns(df, date_columns, dayfirst)
        # Una columna en analysis.exclude_columns tampoco se analiza como fecha.
        user_excluded = set(analysis_cfg.get("exclude_columns", []) or [])
        date_columns = [c for c in date_columns if c not in user_excluded]
    # Conversión a número de columnas de texto "sucias" (opcional, también sobre la copia)
    coerce_columns = list(analysis_cfg.get("numeric", {}).get("coerce_columns", []) or [])
    results["numeric_conversion"] = None
    if coerce_columns:
        df_typed, numeric_conversion = coerce_numeric_columns(df_typed, coerce_columns)
        results["numeric_conversion"] = numeric_conversion
        if outputs is not None and not numeric_conversion.empty:
            persist_table(numeric_conversion, outputs, "numeric_conversion_invalid")
    results["converted_date_columns"] = [
        c for c in date_columns if c in df.columns and not ptypes.is_datetime64_any_dtype(df[c])
    ]

    # Resumen general ---------------------------------------------------------------------
    def overview_step() -> dict[str, Any]:
        overview = run_overview_analysis(df_typed, analysis_cfg.get("overview", {}), outputs)
        figure = save_column_types_figure(overview["type_counts"], outputs)
        overview["figures"] = {"column_types": figure} if figure is not None else {}
        return overview

    if enabled("overview", "overview"):
        _run_step("overview", overview_step, results)

    # Clasificación de columnas (si el resumen falló o está desactivado, se calcula igual) ---
    overview_cfg = analysis_cfg.get("overview", {})
    column_types = (results.get("overview") or {}).get("column_types") or classify_columns(
        df_typed,
        float(overview_cfg.get("text_unique_ratio_threshold", 0.5)),
        int(overview_cfg.get("text_min_unique", 20)),
    )
    excluded = set(analysis_cfg.get("exclude_columns", []))
    unknown_excluded = excluded - set(df.columns)
    if unknown_excluded:
        logger.warning("analysis.exclude_columns contiene columnas inexistentes: %s", sorted(unknown_excluded))
    empty_columns: list[str] = []
    if bool(analysis_cfg.get("skip_empty_columns", True)):
        empty_columns = [c for c in df.columns if df[c].isna().all() and c not in excluded]
        if empty_columns:
            logger.warning(
                "%d columna(s) 100%% nulas se omiten de los análisis por variable: %s",
                len(empty_columns), ", ".join(map(str, empty_columns[:10])) + (" ..." if len(empty_columns) > 10 else ""),
            )
    results["empty_columns"] = empty_columns
    excluded = excluded | set(empty_columns)
    numeric_columns = [c for c in column_types["numeric"] if c not in excluded]
    # Las columnas booleanas se analizan como categóricas (frecuencias de True/False)
    categorical_columns = [
        c for c in column_types["categorical"] + column_types["boolean"] if c not in excluded
    ]

    # Datos para el dashboard (se guardan en memoria; no se escriben a disco)
    results["analysis_frame"] = df_typed
    results["column_types"] = column_types
    results["analysis_columns"] = {
        "numeric": numeric_columns,
        "categorical": categorical_columns,
        "datetime": [c for c in df_typed.columns if ptypes.is_datetime64_any_dtype(df_typed[c]) and c not in excluded],
        "excluded": sorted(excluded),
    }

    if enabled("missing_values", "missing"):
        _run_step("missing", lambda: run_missing_analysis(df, analysis_cfg.get("missing_values", {}), outputs), results)
    if enabled("duplicates", "duplicates"):
        _run_step("duplicates", lambda: run_duplicate_analysis(df, analysis_cfg.get("duplicates", {}), outputs), results)
    if enabled("numeric", "numeric"):
        _run_step("numeric", lambda: run_numeric_analysis(df_typed, numeric_columns, analysis_cfg.get("numeric", {}), outputs), results)
    if enabled("categorical", "categorical"):
        _run_step("categorical", lambda: run_categorical_analysis(df_typed, categorical_columns, analysis_cfg.get("categorical", {}), outputs), results)
    if enabled("datetime", "datetime"):
        _run_step("datetime", lambda: run_datetime_analysis(df_typed, df, date_columns, datetime_cfg, outputs), results)
    if enabled("correlation", "correlation"):
        _run_step("correlation", lambda: run_correlation_analysis(df_typed, numeric_columns, analysis_cfg.get("correlation", {}), outputs), results)
    if enabled("outliers", "outliers"):
        _run_step("outliers", lambda: run_outlier_analysis(df_typed, numeric_columns, analysis_cfg.get("numeric", {}), outputs), results)
    return results


def run_profiling(df: pd.DataFrame, cfg: Mapping[str, Any], base_dir: Path) -> Path | None:
    """Genera el reporte opcional con ydata-profiling (``profiling.enabled``).

    ydata-profiling es una dependencia opcional: si no está instalada se registra un error
    y el EDA continúa.
    """
    profiling_cfg = cfg.get("profiling", {})
    if not profiling_cfg.get("enabled", False):
        return None
    try:
        from ydata_profiling import ProfileReport  # import perezoso: dependencia opcional
    except ImportError as exc:
        logger.error(
            "profiling.enabled = true, pero no se pudo importar ydata-profiling (%s). "
            "Instala las dependencias con: pip install -r requirements.txt",
            exc,
        )
        return None

    output_file = resolve_path(profiling_cfg.get("output_file", "outputs/reports/ydata_profile.html"), base_dir)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    minimal = bool(profiling_cfg.get("minimal", True))
    logger.info("Generando reporte ydata-profiling (minimal=%s)...", minimal)
    profile = ProfileReport(df, title=f"{cfg['project']['name']} - ydata-profiling", minimal=minimal)
    profile.to_file(output_file)
    logger.info("Reporte ydata-profiling generado: %s", output_file)
    return output_file


def generate_reports(
    results: dict[str, Any],
    cfg: Mapping[str, Any],
    outputs: OutputPaths,
    meta: Mapping[str, Any],
    df: pd.DataFrame | None = None,
) -> dict[str, Path]:
    """Genera los reportes Markdown, HTML y el dashboard habilitados."""
    outputs_cfg = cfg["outputs"]
    max_rows = int(outputs_cfg.get("report_max_table_rows", 50))
    sections = build_report_sections(results, cfg)
    paths: dict[str, Path] = {}
    if outputs_cfg.get("generate_markdown_report", True):
        paths["markdown"] = write_markdown_report(sections, meta, outputs.reports_dir / MARKDOWN_REPORT_NAME, max_rows)
    if outputs_cfg.get("generate_html_report", True):
        theme = str(cfg.get("report", {}).get("html_theme", "auto"))
        paths["html"] = write_html_report(sections, meta, outputs.reports_dir / HTML_REPORT_NAME, max_rows, theme)
    if df is not None and cfg.get("dashboard", {}).get("enabled", True):
        try:
            paths["dashboard"] = write_dashboard(df, cfg, results, meta, outputs.reports_dir / DASHBOARD_FILE_NAME)
        except Exception as exc:  # noqa: BLE001 - el dashboard no debe tumbar el resto de reportes
            logger.exception("Falló la generación del dashboard")
            results.setdefault("errors", {})["dashboard"] = f"{type(exc).__name__}: {exc}"
    return paths


def run_pipeline(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ejecuta el flujo completo: carga, validación, análisis, profiling y reportes.

    Args:
        cfg: Configuración cargada con ``load_config``.

    Returns:
        Diccionario con todos los resultados (incluye ``report_paths`` y ``findings``).

    Raises:
        FileNotFoundError, ValueError, DataLoadError: Problemas al cargar el dataset.
        DataValidationError: El dataset no cumple las reglas de validación.
    """
    started = time.perf_counter()
    base_dir: Path = cfg["_runtime"]["base_dir"]
    dataset_cfg = cfg["dataset"]
    reject_remote_path(dataset_cfg["path"])  # antes de resolver: así se detecta la URL original
    dataset_path = resolve_path(dataset_cfg["path"], base_dir)

    logger.info("Proyecto: %s v%s", cfg["project"]["name"], cfg["project"].get("version", ""))
    df = load_local_tabular_file(dataset_path, dataset_cfg["format"], dataset_cfg)

    validation = validate_dataframe(df, cfg["validation"])
    outputs = build_output_paths(cfg["outputs"], base_dir)

    results = run_analyses(df, cfg, outputs)
    results["validation"] = validation
    results["profiling"] = None
    try:
        results["profiling"] = run_profiling(df, cfg, base_dir)
    except Exception as exc:  # noqa: BLE001 - el profiling es opcional
        logger.exception("Falló la generación del reporte ydata-profiling")
        results["errors"]["profiling"] = f"{type(exc).__name__}: {exc}"

    results["findings"] = generate_findings(results, cfg)
    results["recommendations"] = generate_recommendations(results["findings"])

    meta = {
        "title": f"{cfg['project']['name']} - Reporte EDA",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "dataset_path": str(dataset_path),
        "file_format": str(dataset_cfg["format"]).lower(),
        "n_rows": int(df.shape[0]),
        "n_cols": int(df.shape[1]),
        "config_path": str(cfg["_runtime"]["config_path"]),
        "project_version": cfg["project"].get("version", ""),
        "profiling_path": str(results["profiling"]) if results["profiling"] else "",
    }
    results["meta"] = meta
    results["report_paths"] = generate_reports(results, cfg, outputs, meta, df)

    logger.info(
        "EDA completado en %.1f s | hallazgos=%d | reportes=%s",
        time.perf_counter() - started,
        len(results["findings"]),
        {k: str(v) for k, v in results["report_paths"].items()},
    )
    return results


def main(argv: Sequence[str] | None = None) -> int:
    """Función principal. Devuelve el código de salida del proceso."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    args = parse_args(argv)
    config_path = resolve_config_path(args.config)

    try:
        cfg = load_config(config_path)
    except (FileNotFoundError, ConfigError) as exc:
        print(f"ERROR de configuración: {exc}", file=sys.stderr)
        return EXIT_CONFIG_ERROR

    base_dir: Path = cfg["_runtime"]["base_dir"]
    log_cfg = cfg["logging"]
    log_file = resolve_path(log_cfg["log_file"], base_dir) if log_cfg.get("log_file") else None
    setup_logger(str(log_cfg.get("level", "INFO")), log_file)
    for message in cfg["_runtime"].get("unknown_keys", []):
        logger.warning("Configuración: %s", message)

    try:
        run_pipeline(cfg)
    except DataValidationError as exc:
        logger.error("%s", exc)
        return EXIT_VALIDATION_ERROR
    except (FileNotFoundError, ValueError, DataLoadError) as exc:
        logger.error("No se pudo cargar el dataset: %s", exc)
        return EXIT_DATA_ERROR
    except Exception:  # noqa: BLE001
        logger.exception("Error inesperado durante el EDA")
        return EXIT_UNEXPECTED_ERROR
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())

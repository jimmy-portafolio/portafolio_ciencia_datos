"""Carga, fusión con valores por defecto y validación del archivo de configuración YAML."""

from __future__ import annotations

import copy
import difflib
import logging
from pathlib import Path
from typing import Any, Mapping

import yaml

logger = logging.getLogger(__name__)

#: Raíz del proyecto (carpeta que contiene ``config/``, ``src/`` y ``main.py``).
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
#: Configuración por defecto: todo YAML de usuario se fusiona sobre ella.
DEFAULT_CONFIG_PATH: Path = PROJECT_ROOT / "config" / "default.yaml"

REQUIRED_SECTIONS = ("project", "dataset", "validation", "analysis", "outputs", "logging")
VALID_OUTLIER_METHODS = ("iqr", "zscore")
VALID_CORRELATION_METHODS = ("pearson", "spearman")
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
VALID_FIGURE_FORMATS = ("png", "jpg", "jpeg", "svg")
VALID_TIME_RESOLUTIONS = ("auto", "D", "W", "M", "Y")
VALID_HTML_THEMES = ("auto", "light", "dark")


class ConfigError(Exception):
    """Error en el archivo de configuración (sintaxis YAML o valores inválidos)."""


class _UniqueKeyLoader(yaml.SafeLoader):
    """Cargador YAML que rechaza claves repetidas (PyYAML se queda en silencio con la última)."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise ConfigError(
                    f"La clave '{key}' está repetida en el YAML (línea {key_node.start_mark.line + 1}). "
                    "Une ambos bloques en uno solo: si no, el segundo reemplaza al primero sin avisar."
                )
            seen.add(key)
        return super().construct_mapping(node, deep)


def read_yaml(path: Path) -> dict[str, Any]:
    """Lee un archivo YAML y devuelve su contenido como diccionario.

    Raises:
        FileNotFoundError: Si el archivo no existe.
        ConfigError: Si el YAML es inválido o su raíz no es un mapa.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"No se encontró el archivo de configuración: '{path}'. "
            "Verifica la ruta pasada en --config."
        )
    try:
        with path.open("r", encoding="utf-8") as handle:
            content = yaml.load(handle, Loader=_UniqueKeyLoader)  # noqa: S506 - loader basado en SafeLoader
    except yaml.YAMLError as exc:
        raise ConfigError(f"El archivo YAML '{path}' tiene errores de sintaxis: {exc}") from exc
    if content is None:
        return {}
    if not isinstance(content, dict):
        raise ConfigError(
            f"El archivo YAML '{path}' debe contener un mapa (clave: valor) en su raíz, "
            f"pero contiene un valor de tipo {type(content).__name__}."
        )
    return content


def merge_with_defaults(
    user_cfg: Mapping[str, Any], default_cfg: Mapping[str, Any]
) -> dict[str, Any]:
    """Fusiona recursivamente ``user_cfg`` sobre ``default_cfg``.

    Los diccionarios se fusionan clave a clave; cualquier otro valor (listas incluidas)
    del usuario reemplaza al valor por defecto. No modifica los argumentos.
    """
    merged: dict[str, Any] = copy.deepcopy(dict(default_cfg))
    for key, value in user_cfg.items():
        if value is None and isinstance(merged.get(key), (dict, list)):
            # Un bloque o lista vacíos en el YAML ("duplicates:" o "exclude_columns:" sin nada debajo,
            # típico al comentar todos sus elementos) se interpretan como "sin cambios": se conservan
            # los valores por defecto en lugar de romper el análisis.
            continue
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = merge_with_defaults(value, merged[key])
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def find_unknown_keys(
    user_cfg: Mapping[str, Any], default_cfg: Mapping[str, Any], prefix: str = ""
) -> list[str]:
    """Claves del YAML del usuario que no existen en la configuración por defecto.

    Detecta errores de tipeo (``analisis``, ``outlier_methd``) que de otro modo se ignorarían en
    silencio. Los bloques que en ``default.yaml`` están vacíos (``expected_types: {}``,
    ``numeric_ranges: {}``...) admiten cualquier clave (nombres de columna) y no se revisan.

    Returns:
        Mensajes en español, uno por clave desconocida, con una sugerencia cuando hay una parecida.
    """
    messages: list[str] = []
    for key, value in user_cfg.items():
        path = f"{prefix}{key}"
        if key not in default_cfg:
            known = [str(k) for k in default_cfg]
            close = difflib.get_close_matches(str(key), known, n=1, cutoff=0.6)
            hint = f" ¿Quisiste decir '{prefix}{close[0]}'?" if close else ""
            messages.append(f"La clave '{path}' no existe en la configuración y se ignora.{hint}")
        elif isinstance(value, Mapping) and isinstance(default_cfg[key], Mapping) and default_cfg[key]:
            messages.extend(find_unknown_keys(value, default_cfg[key], f"{path}."))
    return messages


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_config_schema(cfg: Mapping[str, Any]) -> None:
    """Valida la estructura y los valores de la configuración.

    Raises:
        ConfigError: Con la lista completa de problemas encontrados.
    """
    errors: list[str] = []

    for section in REQUIRED_SECTIONS:
        if not isinstance(cfg.get(section), Mapping):
            errors.append(f"Falta la sección '{section}' o no es un mapa (clave: valor).")
    if errors:
        raise ConfigError("Configuración inválida:\n  - " + "\n  - ".join(errors))

    dataset = cfg["dataset"]
    if not isinstance(dataset.get("path"), str) or not dataset["path"].strip():
        errors.append("dataset.path debe ser un texto no vacío con la ruta del archivo.")
    if not isinstance(dataset.get("format"), str) or not dataset["format"].strip():
        errors.append("dataset.format debe ser un texto: 'csv', 'xlsx' o 'parquet'.")
    use_columns = dataset.get("use_columns", [])
    if not isinstance(use_columns, list) or not all(isinstance(c, str) for c in use_columns):
        errors.append("dataset.use_columns debe ser una lista de nombres de columna.")
    for option_section in ("csv_options", "excel_options", "parquet_options"):
        if not isinstance(dataset.get(option_section, {}), Mapping):
            errors.append(f"dataset.{option_section} debe ser un mapa.")
        elif not isinstance(dataset.get(option_section, {}).get("na_values", []) or [], list):
            errors.append(f"dataset.{option_section}.na_values debe ser una lista de textos.")

    validation = cfg["validation"]
    for key in ("required_columns", "forbidden_columns", "key_columns", "date_columns"):
        if not isinstance(validation.get(key, []), list):
            errors.append(f"validation.{key} debe ser una lista.")
    for key in ("expected_types", "numeric_ranges", "allowed_categories"):
        if not isinstance(validation.get(key, {}), Mapping):
            errors.append(f"validation.{key} debe ser un mapa.")
    max_missing = validation.get("max_missing_percentage", 100)
    limits = max_missing.values() if isinstance(max_missing, Mapping) else [max_missing]
    for limit in limits:
        if not _is_number(limit) or not 0 <= limit <= 100:
            errors.append(
                "validation.max_missing_percentage debe ser un número entre 0 y 100 "
                "(o un mapa columna -> número)."
            )
            break

    analysis = cfg["analysis"]
    numeric = analysis.get("numeric", {})
    if numeric.get("outlier_method", "iqr") not in VALID_OUTLIER_METHODS:
        errors.append(
            f"analysis.numeric.outlier_method debe ser uno de {list(VALID_OUTLIER_METHODS)}, "
            f"pero es '{numeric.get('outlier_method')}'."
        )
    for key in ("iqr_factor", "zscore_threshold"):
        if not _is_number(numeric.get(key, 1)) or numeric.get(key, 1) <= 0:
            errors.append(f"analysis.numeric.{key} debe ser un número mayor que 0.")

    coerce = numeric.get("coerce_columns", [])
    if not isinstance(coerce, list) or not all(isinstance(c, str) for c in coerce):
        errors.append("analysis.numeric.coerce_columns debe ser una lista de nombres de columna.")

    if not isinstance(analysis.get("skip_empty_columns", True), bool):
        errors.append("analysis.skip_empty_columns debe ser true o false.")
    for section_name in ("numeric", "categorical"):
        max_plots = analysis.get(section_name, {}).get("max_plots", 50)
        if not isinstance(max_plots, int) or isinstance(max_plots, bool) or max_plots < 1:
            errors.append(f"analysis.{section_name}.max_plots debe ser un entero >= 1.")

    categorical = analysis.get("categorical", {})
    max_plot = categorical.get("max_categories_to_plot", 20)
    if not isinstance(max_plot, int) or isinstance(max_plot, bool) or max_plot < 1:
        errors.append("analysis.categorical.max_categories_to_plot debe ser un entero >= 1.")
    rare = categorical.get("rare_category_threshold", 0.01)
    if not _is_number(rare) or not 0 <= rare <= 1:
        errors.append("analysis.categorical.rare_category_threshold debe estar entre 0 y 1.")

    datetime_cfg = analysis.get("datetime", {})
    if not isinstance(datetime_cfg.get("date_columns", []), list):
        errors.append("analysis.datetime.date_columns debe ser una lista.")
    dayfirst_value = datetime_cfg.get("dayfirst", "auto")
    if not (isinstance(dayfirst_value, bool) or dayfirst_value == "auto"):
        errors.append('analysis.datetime.dayfirst debe ser true, false o "auto".')
    if datetime_cfg.get("time_resolution", "auto") not in VALID_TIME_RESOLUTIONS:
        errors.append(
            f"analysis.datetime.time_resolution debe ser uno de {list(VALID_TIME_RESOLUTIONS)}."
        )

    correlation = analysis.get("correlation", {})
    if correlation.get("method", "pearson") not in VALID_CORRELATION_METHODS:
        errors.append(
            f"analysis.correlation.method debe ser uno de {list(VALID_CORRELATION_METHODS)}, "
            f"pero es '{correlation.get('method')}'."
        )
    threshold = correlation.get("high_correlation_threshold", 0.8)
    if not _is_number(threshold) or not 0 < threshold <= 1:
        errors.append("analysis.correlation.high_correlation_threshold debe estar en (0, 1].")

    if not isinstance(analysis.get("exclude_columns", []), list):
        errors.append("analysis.exclude_columns debe ser una lista.")

    outputs = cfg["outputs"]
    for key in ("figures_directory", "reports_directory", "tables_directory"):
        if not isinstance(outputs.get(key), str) or not outputs[key].strip():
            errors.append(f"outputs.{key} debe ser un texto no vacío.")
    if str(outputs.get("figure_format", "png")).lower().lstrip(".") not in VALID_FIGURE_FORMATS:
        errors.append(f"outputs.figure_format debe ser uno de {list(VALID_FIGURE_FORMATS)}.")

    report = cfg.get("report", {})
    if not isinstance(report, Mapping):
        errors.append("La sección 'report' debe ser un mapa.")
    else:
        for key in ("include_findings", "include_recommendations"):
            if not isinstance(report.get(key, False), bool):
                errors.append(f"report.{key} debe ser true o false.")
        if report.get("html_theme", "auto") not in VALID_HTML_THEMES:
            errors.append(f"report.html_theme debe ser uno de {list(VALID_HTML_THEMES)}.")

    dashboard = cfg.get("dashboard", {})
    if not isinstance(dashboard, Mapping):
        errors.append("La sección 'dashboard' debe ser un mapa.")
    else:
        for key in ("enabled", "include_alerts"):
            if not isinstance(dashboard.get(key, True), bool):
                errors.append(f"dashboard.{key} debe ser true o false.")
        if dashboard.get("default_theme", "auto") not in VALID_HTML_THEMES:
            errors.append(f"dashboard.default_theme debe ser uno de {list(VALID_HTML_THEMES)}.")
        if not isinstance(dashboard.get("title", ""), str):
            errors.append("dashboard.title debe ser un texto.")
        minimums = {
            "histogram_bins": 3, "top_categories": 1, "max_columns_profiled": 1, "max_correlation_columns": 2,
            "scatter_sample_size": 10, "scatter_max_columns": 2, "preview_rows": 1, "preview_max_columns": 1,
        }
        for key, minimum in minimums.items():
            value = dashboard.get(key)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < minimum):
                errors.append(f"dashboard.{key} debe ser un entero mayor o igual a {minimum}.")
        ts_cfg = dashboard.get("time_series", {})
        if not isinstance(ts_cfg, Mapping):
            errors.append("dashboard.time_series debe ser un mapa.")
        else:
            if not isinstance(ts_cfg.get("enabled", True), bool):
                errors.append("dashboard.time_series.enabled debe ser true o false.")
            if not isinstance(ts_cfg.get("columns", []) or [], list):
                errors.append("dashboard.time_series.columns debe ser una lista.")
            for key, minimum, maximum in (("max_columns", 1, 8), ("max_points", 30, 20000), ("max_date_columns", 1, 5)):
                value = ts_cfg.get(key)
                if value is not None and (isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum):
                    errors.append(f"dashboard.time_series.{key} debe ser un entero entre {minimum} y {maximum}.")

    profiling = cfg.get("profiling", {})
    if not isinstance(profiling, Mapping):
        errors.append("La sección 'profiling' debe ser un mapa.")

    if str(cfg["logging"].get("level", "INFO")).upper() not in VALID_LOG_LEVELS:
        errors.append(f"logging.level debe ser uno de {list(VALID_LOG_LEVELS)}.")

    if errors:
        raise ConfigError("Configuración inválida:\n  - " + "\n  - ".join(errors))


def load_config(
    config_path: Path,
    default_path: Path | None = DEFAULT_CONFIG_PATH,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Carga un YAML de configuración, lo fusiona con los valores por defecto y lo valida.

    Las rutas relativas del YAML se interpretan respecto a ``base_dir`` (por defecto, la raíz
    del proyecto), de modo que el programa funciona igual sin importar desde qué carpeta se
    ejecute.

    Args:
        config_path: Ruta del YAML del usuario.
        default_path: YAML con valores por defecto (``None`` para no fusionar).
        base_dir: Carpeta base para rutas relativas.

    Returns:
        Diccionario de configuración. Incluye la clave ``_runtime`` con ``base_dir`` y
        ``config_path``.

    Raises:
        FileNotFoundError: Si algún YAML no existe.
        ConfigError: Si el YAML o sus valores son inválidos.
    """
    config_path = Path(config_path).expanduser().resolve()
    user_cfg = read_yaml(config_path)

    unknown_keys: list[str] = []
    if default_path is not None and Path(default_path).resolve() != config_path:
        default_cfg = read_yaml(Path(default_path))
        unknown_keys = find_unknown_keys(user_cfg, default_cfg)
        cfg = merge_with_defaults(user_cfg, default_cfg)
    else:
        cfg = user_cfg

    validate_config_schema(cfg)

    cfg["_runtime"] = {
        "base_dir": Path(base_dir).resolve() if base_dir is not None else PROJECT_ROOT,
        "config_path": config_path,
        "unknown_keys": unknown_keys,
    }
    logger.info("Configuración cargada desde %s", config_path)
    return cfg

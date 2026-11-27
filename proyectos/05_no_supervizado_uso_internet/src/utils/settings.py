"""Lectura y validación estructural de `config/settings.yaml`.

¿Qué hace este módulo?
----------------------
1. Lee el archivo YAML.
2. Lo combina con valores por defecto (así, si borras una clave opcional, la
   plantilla sigue funcionando).
3. Rechaza claves desconocidas. Esto es importante: si escribes ``colums:`` en
   lugar de ``columns:``, un programa descuidado lo ignoraría en silencio y
   ejecutaría con valores que no querías. Aquí se detiene y te avisa.
4. Comprueba los tipos de las claves principales (texto, número, lista...).

Lo que NO hace (todavía)
------------------------
La validación de rangos de los parámetros de cada algoritmo (por ejemplo,
``n_clusters >= 1``) se completa en las fases de cada familia. En la Fase 1 solo
se verifica que los NOMBRES de los parámetros existan en la biblioteca instalada
(ver `src/validation/validate_model_input.py`).
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from src.preparation.preparation_profiles import validate_overrides
from src.validation.algorithm_requirements import FAMILIES, algorithms_of

# Roles de columna válidos (se usan también en `type_detection.label_map`).
VALID_ROLES = ("id", "numeric", "categorical", "ordinal", "date", "excluded", "auxiliary")


class ConfigError(Exception):
    """Error en `settings.yaml`. El mensaje está escrito para una persona."""


# --------------------------------------------------------------------------
# Valores por defecto
# --------------------------------------------------------------------------
def _default_algorithm_sections() -> dict:
    return {
        family: {name: {"enabled": False, "params": {}} for name in algorithms_of(family)}
        for family in FAMILIES
    }


DEFAULT_SETTINGS: dict[str, Any] = {
    "run": {
        "random_seed": 42,
        "output_dir": "reports",
        "log_dir": "logs",
        "models_dir": "models",
        "log_level": "INFO",
    },
    "input": {
        "path": None,
        "format": "auto",
        "encoding": "utf-8",
        "separator": ",",
        "decimal": ".",
        "excel_sheet": 0,
        "keep_default_na": True,
        "type_detection_file": None,
        "preproc_run_dir": None,
    },
    "columns": {
        "id_columns": [],
        "numeric": [],
        "categorical": [],
        "ordinal": [],
        "date": [],
        "excluded": [],
        "auxiliary": [],
        "auxiliary_patterns": ["es_duplicado", "__*"],
        "on_unresolved": "stop",
        "inference": {
            "ambiguous_int_max_unique": 10,
            "id_like_unique_ratio": 0.9,
            "id_like_min_unique": 30,
            "numeric_text_ratio": 0.9,
            "date_text_ratio": 0.9,
            "sample_size": 1000,
        },
    },
    "type_detection": {
        "encoding": "utf-8-sig",
        "separator": ",",
        "column_field": None,
        "type_field": None,
        "label_map": {
            "numeric": ["numerico", "numerica", "numeric", "entero", "int", "integer",
                        "float", "decimal", "continuo", "continua"],
            "categorical": ["categorico", "categorica", "categorical", "nominal", "texto",
                            "string", "object", "categoria", "booleano", "bool"],
            "ordinal": ["ordinal"],
            "date": ["fecha", "date", "datetime", "fecha_hora", "temporal"],
            "id": ["id", "identificador", "clave"],
        },
    },
    "validation": {
        "min_rows": 20,
        "require_unique_id": True,
        "max_distance_matrix_gb": 2.0,
        "max_dense_matrix_gb": 2.0,
        "max_rows_by_algorithm": {"kprototypes": 5000},
    },
    "preparation": {
        "defaults": {
            "categorical_encoding": "onehot",
            "ordinal_treatment": "rank",
            "numeric_scaling": "standard",
            "max_onehot_categories": 20,
            "handle_unknown": "ignore",
            "min_frequency": None,
            "max_categories": None,
            "sparse_output": True,
            "export_prepared_matrix": False,
        },
        "ordinal_orders": {},
        "weights": {},
        "algorithms": {},
    },
    # Fase 3: evaluación, interpretación, gráficos y comparación de clustering
    "evaluation": {
        "clustering": {
            "exclude_noise": True,
            "silhouette_sample_size": None,
            "min_cluster_pct_warning": 1.0,
            "max_noise_pct_warning": 50.0,
        },
        "dimensionality_reduction": {
            "headline_k": 10,
            "neighbors_k_curve": [5, 10, 20, 50],
            "max_rows_neighborhood": 3000,
            "variance_thresholds": [0.8, 0.9, 0.95],
            "min_cumulative_variance_warning": 0.5,
            "min_trustworthiness_warning": 0.8,
        },
        "anomaly_detection": {
            "reference_label_column": None,
            "reference_label_positive": 1,
            "top_n_observations": 20,
            "max_flagged_pct_warning": 30.0,
            "agreement_top_k": 20,
        },
    },
    "interpretation": {
        "top_n_variables": 5,
        "max_categories_listed": 15,
    },
    "visualization": {
        "enabled": True,
        "dpi": 120,
        "image_format": "png",
        "max_points_scatter": 5000,
        "top_n_variables": 4,
        "color_embedding_by": None,
    },
    "comparison": {
        "enabled": True,
        "measure_memory": True,
        "general": True,
    },
    # Fase 6: estabilidad, barridos, exportación y trazabilidad
    "stability": {
        "enabled": True,
        "n_runs": 5,
        "seeds": None,
        "families": ["clustering", "dimensionality_reduction", "anomaly_detection"],
        "algorithms": [],
        "evaluate_each_run": True,
        "neighbors_k": 10,
        "max_fit_seconds": 30,
        "high_agreement": 0.9,
        "low_agreement": 0.7,
    },
    "sweeps": {
        "enabled": True,
        "families": ["clustering", "dimensionality_reduction"],
        "algorithms": [],
        "k_min": 2,
        "k_max": 8,
        "n_components_max": 10,
        "max_fit_seconds": 30,
    },
    "export": {
        "enabled": True,
        "excel_summary": True,
        "excel_dataset": True,
        "excel_dataset_max_rows": 100000,
        "parquet": True,
    },
    "tracking": {
        "hash_outputs": True,
        "max_hash_file_mb": 200,
    },
    **_default_algorithm_sections(),
}

# Tipos permitidos y valores válidos de las claves simples.
# (ruta, tipos permitidos, valores permitidos o None)
_RULES: list[tuple[str, tuple, tuple | None]] = [
    ("run.random_seed", (int,), None),
    ("run.output_dir", (str,), None),
    ("run.log_dir", (str,), None),
    ("run.models_dir", (str,), None),
    ("run.log_level", (str,), ("DEBUG", "INFO", "WARNING", "ERROR")),
    ("input.path", (str,), None),
    ("input.format", (str,), ("auto", "csv", "excel", "parquet")),
    ("input.encoding", (str,), None),
    ("input.separator", (str,), None),
    ("input.decimal", (str,), None),
    ("input.excel_sheet", (int, str), None),
    ("input.keep_default_na", (bool,), None),
    ("input.type_detection_file", (str, type(None)), None),
    ("input.preproc_run_dir", (str, type(None)), None),
    ("columns.id_columns", (list,), None),
    ("columns.numeric", (list,), None),
    ("columns.categorical", (list,), None),
    ("columns.ordinal", (list,), None),
    ("columns.date", (list,), None),
    ("columns.excluded", (list,), None),
    ("columns.auxiliary", (list,), None),
    ("columns.auxiliary_patterns", (list,), None),
    ("columns.on_unresolved", (str,), ("stop", "exclude")),
    ("columns.inference.ambiguous_int_max_unique", (int,), None),
    ("columns.inference.id_like_unique_ratio", (int, float), None),
    ("columns.inference.id_like_min_unique", (int,), None),
    ("columns.inference.numeric_text_ratio", (int, float), None),
    ("columns.inference.date_text_ratio", (int, float), None),
    ("columns.inference.sample_size", (int,), None),
    ("type_detection.encoding", (str,), None),
    ("type_detection.separator", (str,), None),
    ("type_detection.column_field", (str, type(None)), None),
    ("type_detection.type_field", (str, type(None)), None),
    ("type_detection.label_map", (dict,), None),
    ("validation.min_rows", (int,), None),
    ("validation.require_unique_id", (bool,), None),
    ("validation.max_distance_matrix_gb", (int, float), None),
    ("validation.max_dense_matrix_gb", (int, float), None),
    ("validation.max_rows_by_algorithm", (dict,), None),
    ("preparation.defaults.categorical_encoding", (str,), ("onehot", "original")),
    ("preparation.defaults.ordinal_treatment", (str,), ("rank", "onehot", "categorical")),
    ("preparation.defaults.numeric_scaling", (str,), ("standard", "minmax", "robust", "none")),
    ("preparation.defaults.max_onehot_categories", (int,), None),
    ("preparation.defaults.handle_unknown", (str,), ("ignore", "error", "infrequent_if_exist")),
    ("preparation.defaults.min_frequency", (int, float, type(None)), None),
    ("preparation.defaults.max_categories", (int, type(None)), None),
    ("preparation.defaults.sparse_output", (bool,), None),
    ("preparation.defaults.export_prepared_matrix", (bool,), None),
    ("preparation.ordinal_orders", (dict,), None),
    ("preparation.weights", (dict,), None),
    ("preparation.algorithms", (dict,), None),
    ("evaluation.clustering.exclude_noise", (bool,), None),
    ("evaluation.clustering.silhouette_sample_size", (int, type(None)), None),
    ("evaluation.clustering.min_cluster_pct_warning", (int, float), None),
    ("evaluation.clustering.max_noise_pct_warning", (int, float), None),
    ("evaluation.dimensionality_reduction.headline_k", (int,), None),
    ("evaluation.dimensionality_reduction.neighbors_k_curve", (list,), None),
    ("evaluation.dimensionality_reduction.max_rows_neighborhood", (int,), None),
    ("evaluation.dimensionality_reduction.variance_thresholds", (list,), None),
    ("evaluation.dimensionality_reduction.min_cumulative_variance_warning", (int, float), None),
    ("evaluation.dimensionality_reduction.min_trustworthiness_warning", (int, float), None),
    ("evaluation.anomaly_detection.reference_label_column", (str, type(None)), None),
    ("evaluation.anomaly_detection.reference_label_positive", (bool, int, float, str), None),
    ("evaluation.anomaly_detection.top_n_observations", (int,), None),
    ("evaluation.anomaly_detection.max_flagged_pct_warning", (int, float), None),
    ("evaluation.anomaly_detection.agreement_top_k", (int,), None),
    ("interpretation.top_n_variables", (int,), None),
    ("interpretation.max_categories_listed", (int,), None),
    ("visualization.enabled", (bool,), None),
    ("visualization.dpi", (int,), None),
    ("visualization.image_format", (str,), ("png", "svg", "pdf")),
    ("visualization.max_points_scatter", (int,), None),
    ("visualization.top_n_variables", (int,), None),
    ("visualization.color_embedding_by", (str, type(None)), None),
    ("comparison.enabled", (bool,), None),
    ("comparison.measure_memory", (bool,), None),
    ("comparison.general", (bool,), None),
    ("stability.enabled", (bool,), None),
    ("stability.n_runs", (int,), None),
    ("stability.seeds", (list, type(None)), None),
    ("stability.families", (list,), None),
    ("stability.algorithms", (list,), None),
    ("stability.evaluate_each_run", (bool,), None),
    ("stability.neighbors_k", (int,), None),
    ("stability.max_fit_seconds", (int, float), None),
    ("stability.high_agreement", (int, float), None),
    ("stability.low_agreement", (int, float), None),
    ("sweeps.enabled", (bool,), None),
    ("sweeps.families", (list,), None),
    ("sweeps.algorithms", (list,), None),
    ("sweeps.k_min", (int,), None),
    ("sweeps.k_max", (int,), None),
    ("sweeps.n_components_max", (int,), None),
    ("sweeps.max_fit_seconds", (int, float), None),
    ("export.enabled", (bool,), None),
    ("export.excel_summary", (bool,), None),
    ("export.excel_dataset", (bool,), None),
    ("export.excel_dataset_max_rows", (int,), None),
    ("export.parquet", (bool,), None),
    ("tracking.hash_outputs", (bool,), None),
    ("tracking.max_hash_file_mb", (int, float), None),
]


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def deep_merge(base: dict, override: dict) -> dict:
    """Combina dos diccionarios. Lo que está en `override` gana.

    No modifica los diccionarios originales: devuelve uno nuevo.
    """
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def get_path(settings: dict, dotted: str, default: Any = None) -> Any:
    """Lee ``settings['a']['b']`` con la notación ``'a.b'``."""
    node: Any = settings
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def resolve_path(path_like: str | Path, base_dir: Path) -> Path:
    """Convierte una ruta del YAML en ruta absoluta.

    Las rutas relativas se interpretan desde la carpeta raíz del proyecto
    (donde está `main.py`), no desde la carpeta en la que abriste PowerShell.
    """
    p = Path(path_like).expanduser()
    return p if p.is_absolute() else (base_dir / p).resolve()


# --------------------------------------------------------------------------
# Validación estructural
# --------------------------------------------------------------------------
def _check_unknown_keys(user: dict, reference: dict, where: str, errors: list[str]) -> None:
    """Detecta claves que no existen en la plantilla (típicamente, errores de tipeo)."""
    free_form = {"preparation.ordinal_orders", "preparation.weights",
                 "preparation.algorithms", "type_detection.label_map"}
    for key, value in user.items():
        path = f"{where}.{key}" if where else key
        if key not in reference:
            errors.append(f"Clave desconocida en settings.yaml: '{path}'. Revisa la ortografía.")
            continue
        if path in free_form or path.endswith(".params"):
            continue
        if isinstance(value, dict) and isinstance(reference[key], dict):
            _check_unknown_keys(value, reference[key], path, errors)


def _check_algorithm_sections(user: dict, errors: list[str]) -> None:
    for family in FAMILIES:
        section = user.get(family)
        if section is None:
            continue
        if not isinstance(section, dict):
            errors.append(f"'{family}' debe ser un diccionario de algoritmos.")
            continue
        for name, cfg in section.items():
            if name not in algorithms_of(family):
                valid = ", ".join(algorithms_of(family))
                errors.append(
                    f"Algoritmo desconocido '{family}.{name}'. Algoritmos válidos: {valid}."
                )
                continue
            if not isinstance(cfg, dict):
                errors.append(f"'{family}.{name}' debe contener 'enabled' y, opcionalmente, 'params'.")
                continue
            for k in cfg:
                if k not in ("enabled", "params"):
                    errors.append(f"Clave desconocida '{family}.{name}.{k}' (solo 'enabled' y 'params').")
            if "enabled" in cfg and not isinstance(cfg["enabled"], bool):
                errors.append(f"'{family}.{name}.enabled' debe ser true o false.")
            if "params" in cfg and cfg["params"] is not None and not isinstance(cfg["params"], dict):
                errors.append(f"'{family}.{name}.params' debe ser un diccionario.")


def _type_name(types: tuple) -> str:
    names = {int: "número entero", float: "número", str: "texto", bool: "true/false",
             list: "lista", dict: "diccionario", type(None): "vacío (null)"}
    return " o ".join(names.get(t, t.__name__) for t in types)


def validate_settings(settings: dict) -> list[str]:
    """Devuelve la lista de errores de `settings` (vacía si todo está bien)."""
    errors: list[str] = []

    for path, types, choices in _RULES:
        value = get_path(settings, path, default=KeyError)
        if value is KeyError:
            continue
        # En Python `True` es también un `int`; no queremos aceptar true como número.
        if isinstance(value, bool) and bool not in types:
            errors.append(f"'{path}' debe ser {_type_name(types)} (se recibió true/false).")
            continue
        if not isinstance(value, types):
            errors.append(f"'{path}' debe ser {_type_name(types)}.")
            continue
        if choices is not None and value not in choices:
            errors.append(f"'{path}' = {value!r} no es válido. Opciones: {', '.join(choices)}.")

    # Listas de columnas: deben contener solo texto.
    for key in ("id_columns", "numeric", "categorical", "ordinal", "date",
                "excluded", "auxiliary", "auxiliary_patterns"):
        items = get_path(settings, f"columns.{key}", [])
        if isinstance(items, list) and not all(isinstance(x, str) for x in items):
            errors.append(f"'columns.{key}' solo puede contener nombres (texto).")

    # Órdenes ordinales: {columna: [categoría1, categoría2, ...]}
    for col, order in (get_path(settings, "preparation.ordinal_orders", {}) or {}).items():
        if not isinstance(order, list) or not order:
            errors.append(f"'preparation.ordinal_orders.{col}' debe ser una lista no vacía de categorías.")

    # Pesos de variables y perfiles por algoritmo (Fase 2)
    weights = get_path(settings, "preparation.weights", {}) or {}
    if isinstance(weights, dict):
        for col, w in weights.items():
            if isinstance(w, bool) or not isinstance(w, (int, float)) or w <= 0:
                errors.append(f"'preparation.weights.{col}' debe ser un número mayor que 0.")
    errors += validate_overrides(get_path(settings, "preparation.algorithms", {}) or {})

    # Mapa de etiquetas del archivo deteccion_de_tipos.csv
    for role, labels in (get_path(settings, "type_detection.label_map", {}) or {}).items():
        if role not in VALID_ROLES:
            errors.append(f"'type_detection.label_map.{role}' no es un rol válido ({', '.join(VALID_ROLES)}).")
        elif not isinstance(labels, list):
            errors.append(f"'type_detection.label_map.{role}' debe ser una lista de etiquetas.")

    if not (0 < float(get_path(settings, "columns.inference.id_like_unique_ratio", 0.9)) <= 1):
        errors.append("'columns.inference.id_like_unique_ratio' debe estar entre 0 y 1.")
    if get_path(settings, "validation.min_rows", 1) < 1:
        errors.append("'validation.min_rows' debe ser al menos 1.")

    # Rangos de las secciones de resultados (Fase 3). Solo se miran los que tienen el tipo correcto
    # (los de tipo incorrecto ya se informaron arriba).
    def _num(path):
        v = get_path(settings, path)
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    ranges = [
        ("evaluation.clustering.silhouette_sample_size", 2, None, True),
        ("evaluation.clustering.min_cluster_pct_warning", 0, 100, False),
        ("evaluation.clustering.max_noise_pct_warning", 0, 100, False),
        ("evaluation.dimensionality_reduction.headline_k", 1, None, False),
        ("evaluation.dimensionality_reduction.max_rows_neighborhood", 20, None, False),
        ("evaluation.dimensionality_reduction.min_cumulative_variance_warning", 0, 1, False),
        ("evaluation.dimensionality_reduction.min_trustworthiness_warning", 0, 1, False),
        ("evaluation.anomaly_detection.top_n_observations", 1, None, False),
        ("evaluation.anomaly_detection.max_flagged_pct_warning", 0, 100, False),
        ("evaluation.anomaly_detection.agreement_top_k", 1, None, False),
        ("stability.n_runs", 2, 200, False),
        ("stability.neighbors_k", 1, None, False),
        ("stability.max_fit_seconds", 1, None, False),
        ("sweeps.max_fit_seconds", 1, None, False),
        ("stability.high_agreement", 0, 1, False),
        ("stability.low_agreement", 0, 1, False),
        ("sweeps.k_min", 2, None, False),
        ("sweeps.k_max", 2, 100, False),
        ("sweeps.n_components_max", 1, None, False),
        ("export.excel_dataset_max_rows", 1, 1048575, False),
        ("tracking.max_hash_file_mb", 1, None, False),
        ("interpretation.top_n_variables", 1, None, False),
        ("interpretation.max_categories_listed", 1, None, False),
        ("visualization.dpi", 50, 600, False),
        ("visualization.max_points_scatter", 10, None, False),
        ("visualization.top_n_variables", 1, 12, False),
    ]
    for path, low, high, bounded_list in (
            ("evaluation.dimensionality_reduction.neighbors_k_curve", 1, None, True),
            ("evaluation.dimensionality_reduction.variance_thresholds", 0, 1, False)):
        values = get_path(settings, path)
        if not isinstance(values, list):
            continue
        ok = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values) and len(values) > 0
        if ok and bounded_list:
            ok = all(isinstance(v, int) and v >= low for v in values)
        if ok and not bounded_list:
            ok = all(low < v <= high for v in values)
        if not ok:
            what = "enteros positivos" if bounded_list else "números mayores que 0 y como máximo 1"
            errors.append(f"'{path}' debe ser una lista no vacía de {what}.")
    # Fase 6: listas de familias / algoritmos, semillas y relaciones entre umbrales
    for path in ("stability.families", "sweeps.families"):
        values = get_path(settings, path)
        if isinstance(values, list):
            bad = [v for v in values if v not in FAMILIES]
            if bad:
                errors.append(f"'{path}' contiene familias no válidas: {bad}. Opciones: {', '.join(FAMILIES)}.")
    all_algorithms = [a for f in FAMILIES for a in algorithms_of(f)]
    for path in ("stability.algorithms", "sweeps.algorithms"):
        values = get_path(settings, path)
        if isinstance(values, list):
            bad = [v for v in values if v not in all_algorithms]
            if bad:
                errors.append(f"'{path}' contiene algoritmos desconocidos: {bad}. "
                              f"Opciones: {', '.join(all_algorithms)}.")
    limits = get_path(settings, "validation.max_rows_by_algorithm")
    if isinstance(limits, dict):
        bad = sorted(str(k) for k in limits if k not in all_algorithms)
        if bad:
            errors.append(f"'validation.max_rows_by_algorithm' contiene algoritmos desconocidos: {bad}. "
                          f"Opciones: {', '.join(all_algorithms)}.")
        wrong = sorted(str(k) for k, v in limits.items() if not isinstance(v, int) or isinstance(v, bool) or v < 1)
        if wrong:
            errors.append(f"'validation.max_rows_by_algorithm': el límite de {wrong} debe ser un entero de al menos 1.")
    seeds = get_path(settings, "stability.seeds")
    if isinstance(seeds, list) and seeds:
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in seeds) or len(set(seeds)) != len(seeds) \
                or len(seeds) < 2:
            errors.append("'stability.seeds' debe ser una lista de al menos 2 enteros distintos (o null).")
    elif isinstance(seeds, list):
        errors.append("'stability.seeds' no puede ser una lista vacía (usa null para semillas automáticas).")
    hi, lo = _num("stability.high_agreement"), _num("stability.low_agreement")
    if hi is not None and lo is not None and lo > hi:
        errors.append("'stability.low_agreement' no puede ser mayor que 'stability.high_agreement'.")
    kmin, kmax = _num("sweeps.k_min"), _num("sweeps.k_max")
    if kmin is not None and kmax is not None and kmin > kmax:
        errors.append("'sweeps.k_min' no puede ser mayor que 'sweeps.k_max'.")
    for path, low, high, nullable in ranges:
        value = get_path(settings, path)
        if value is None and nullable:
            continue
        number = _num(path)
        if number is None:
            continue
        if number < low or (high is not None and number > high):
            bounds = f"entre {low} y {high}" if high is not None else f"al menos {low}"
            errors.append(f"'{path}' debe estar {bounds} (se recibió {number}).")
    return errors


def load_settings(config_path: str | Path) -> dict:
    """Lee `settings.yaml`, aplica valores por defecto y valida su estructura.

    Lanza `ConfigError` con un mensaje claro si algo está mal.
    """
    path = Path(config_path)
    if not path.is_file():
        raise ConfigError(f"No se encontró el archivo de configuración: {path}")

    try:
        with path.open("r", encoding="utf-8") as fh:
            user_settings = yaml.safe_load(fh) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"El archivo YAML tiene un error de sintaxis: {exc}") from exc

    if not isinstance(user_settings, dict):
        raise ConfigError("El archivo settings.yaml debe contener un diccionario en su nivel superior.")

    errors: list[str] = []
    _check_unknown_keys(user_settings, DEFAULT_SETTINGS, "", errors)
    _check_algorithm_sections(user_settings, errors)

    settings = deep_merge(DEFAULT_SETTINGS, user_settings)

    # Un YAML con `numeric:` vacío se lee como None; lo tratamos como lista vacía.
    for key in ("id_columns", "numeric", "categorical", "ordinal", "date",
                "excluded", "auxiliary", "auxiliary_patterns"):
        if settings["columns"].get(key) is None:
            settings["columns"][key] = []
    for key in ("ordinal_orders", "weights", "algorithms"):
        if settings["preparation"].get(key) is None:
            settings["preparation"][key] = {}
    for family in FAMILIES:
        for cfg in settings[family].values():
            if cfg.get("params") is None:
                cfg["params"] = {}

    errors += validate_settings(settings)
    if not settings["input"].get("path"):
        errors.append("Falta 'input.path' (ruta del dataset limpio).")

    if errors:
        bullet = "\n  - ".join(errors)
        raise ConfigError(f"Se encontraron {len(errors)} problema(s) en {path.name}:\n  - {bullet}")
    return settings

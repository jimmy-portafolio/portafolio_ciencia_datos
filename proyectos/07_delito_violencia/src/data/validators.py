"""Validaciones configurables del dataset previas al EDA.

Cada regla ``check_*`` devuelve una lista de mensajes de error (vacía si la regla se cumple).
``validate_dataframe`` ejecuta todas las reglas configuradas, registra cada error en el log y,
si hay alguno, lanza ``DataValidationError`` con el detalle completo (columna, regla y valor).
"""

from __future__ import annotations

import logging
import re
import warnings
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

logger = logging.getLogger(__name__)

#: Cuántos valores de ejemplo se muestran en los mensajes de error.
MAX_EXAMPLES_IN_MESSAGE = 5

VALID_TYPE_NAMES: tuple[str, ...] = (
    "int", "float", "numeric", "str", "category", "bool", "datetime",
)
_TYPE_ALIASES: dict[str, str] = {
    "integer": "int",
    "string": "str",
    "text": "str",
    "object": "str",
    "categorical": "category",
    "boolean": "bool",
    "date": "datetime",
}


class DataValidationError(Exception):
    """El dataset no cumple una o más reglas de validación."""

    def __init__(self, errors: Sequence[str]) -> None:
        self.errors: list[str] = list(errors)
        detail = "\n".join(f"  {i}. {msg}" for i, msg in enumerate(self.errors, start=1))
        super().__init__(
            f"La validación del dataset falló con {len(self.errors)} error(es):\n{detail}"
        )


# --------------------------------------------------------------------------- utilidades
_YEAR_FIRST = re.compile(r"^\s*\d{4}[-/.]\d")
_DAY_MONTH = re.compile(r"^\s*(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}(?!\d)")


def day_month_order(series: pd.Series) -> str:
    """Orden de día y mes en fechas de texto tipo ``15/03/2024``.

    Devuelve ``"day"`` (día/mes: algún primer número supera 12 y ningún segundo), ``"month"``
    (mes/día: al revés), ``"ambiguous"`` (todos los números ≤ 12 o hay evidencia en ambos
    sentidos) o ``"none"`` (no hay fechas con ese formato).
    """
    text = series.dropna()
    if text.empty or ptypes.is_numeric_dtype(text) or ptypes.is_datetime64_any_dtype(text):
        return "none"
    pairs = text.astype(str).str.extract(_DAY_MONTH).dropna()
    if pairs.empty:
        return "none"
    first, second = pairs[0].astype(int), pairs[1].astype(int)
    first_big, second_big = bool((first > 12).any()), bool((second > 12).any())
    if first_big and not second_big:
        return "day"
    if second_big and not first_big:
        return "month"
    return "ambiguous"


def parse_datetime_series(series: pd.Series, dayfirst: bool | str | None = None) -> pd.Series:
    """Interpreta una serie como fechas; los valores no interpretables quedan como ``NaT``.

    Primero se infiere un único formato (rápido). Los valores que no lo cumplen se reintentan
    uno a uno con ``format="mixed"``, de modo que formatos mezclados no se marquen como inválidos.
    Los valores numéricos se interpretan como texto (por ejemplo ``20240131``).

    Args:
        series: Serie a convertir.
        dayfirst: ``True`` = ``15/03/2024`` es día/mes/año; ``False`` = mes/día/año;
            ``None`` o ``"auto"`` = se deduce de los datos (si algún día supera 12) y, si es
            ambiguo (``03/04/2024``), se asume mes/día como pandas. Las fechas que empiezan por
            el año (``2024-03-15``) nunca se ven afectadas.
    """
    if ptypes.is_datetime64_any_dtype(series):
        return series
    if ptypes.is_bool_dtype(series):
        return pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]", name=series.name)

    values = series.astype("string") if ptypes.is_numeric_dtype(series) else series
    if dayfirst is None or (isinstance(dayfirst, str) and dayfirst.lower() == "auto"):
        day_first = day_month_order(series) == "day"
    else:
        day_first = bool(dayfirst)

    def _parse(chunk: pd.Series, first: bool) -> pd.Series:
        parsed = pd.to_datetime(chunk, errors="coerce", dayfirst=first)
        pending = (parsed.isna() & chunk.notna()).to_numpy()
        if pending.any():
            retry = pd.to_datetime(chunk[pending], errors="coerce", format="mixed", dayfirst=first)
            parsed = parsed.copy()
            parsed[pending] = retry.to_numpy()
        return parsed

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if not day_first:
            return _parse(values, False)
        # dayfirst solo aplica a fechas tipo dd/mm/aaaa: las que empiezan por el año siguen su orden ISO.
        year_first = values.astype("string").str.match(_YEAR_FIRST).fillna(False).to_numpy(dtype=bool)
        if year_first.all():
            return _parse(values, False)
        result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]", name=series.name)
        if year_first.any():
            result[year_first] = _parse(values[year_first], False).to_numpy()
        rest = ~year_first & values.notna().to_numpy()
        if rest.any():
            result[rest] = _parse(values[rest], True).to_numpy()
        return result


def _format_examples(values: Sequence[Any], limit: int = MAX_EXAMPLES_IN_MESSAGE) -> str:
    shown = ", ".join(repr(v) for v in list(values)[:limit])
    extra = len(values) - limit
    return f"{shown}{f' (y {extra} más)' if extra > 0 else ''}"


def _is_whole_number_series(series: pd.Series) -> bool:
    valid = series.dropna()
    return bool((valid == np.floor(valid)).all())


def _is_string_like(series: pd.Series) -> bool:
    if ptypes.is_string_dtype(series.dtype) and not ptypes.is_object_dtype(series.dtype):
        return True
    if ptypes.is_object_dtype(series.dtype):
        return bool(series.dropna().map(lambda v: isinstance(v, str)).all())
    return False


def _matches_type(series: pd.Series, expected: str) -> bool:
    dtype = series.dtype
    if expected == "int":
        if ptypes.is_bool_dtype(dtype):
            return False
        if ptypes.is_integer_dtype(dtype):
            return True
        # Una columna entera con nulos se carga como float: se acepta si todos son enteros.
        return bool(ptypes.is_float_dtype(dtype) and _is_whole_number_series(series))
    if expected == "float":
        return bool(ptypes.is_float_dtype(dtype))
    if expected == "numeric":
        return bool(ptypes.is_numeric_dtype(dtype) and not ptypes.is_bool_dtype(dtype))
    if expected == "str":
        return _is_string_like(series)
    if expected == "category":
        return isinstance(dtype, pd.CategoricalDtype) or _is_string_like(series)
    if expected == "bool":
        return bool(ptypes.is_bool_dtype(dtype))
    if expected == "datetime":
        if ptypes.is_datetime64_any_dtype(dtype):
            return True
        if _is_string_like(series) or ptypes.is_numeric_dtype(dtype):
            parsed = parse_datetime_series(series)
            return bool(parsed.notna().sum() == series.notna().sum())
        return False
    return False


# --------------------------------------------------------------------------- reglas
def check_not_empty(df: pd.DataFrame) -> list[str]:
    """El DataFrame debe tener al menos una fila y una columna."""
    if df.shape[1] == 0:
        return ["[not_empty] El dataset no tiene columnas."]
    if df.shape[0] == 0:
        return ["[not_empty] El dataset no tiene filas (solo encabezados)."]
    return []


def check_required_columns(df: pd.DataFrame, required_columns: Sequence[str]) -> list[str]:
    """Todas las columnas obligatorias deben existir."""
    missing = [c for c in required_columns if c not in df.columns]
    if not missing:
        return []
    return [
        f"[required_columns] Faltan columnas obligatorias: {missing}. "
        f"Columnas disponibles: {list(df.columns)}."
    ]


def check_forbidden_columns(df: pd.DataFrame, forbidden_columns: Sequence[str]) -> list[str]:
    """Ninguna columna prohibida puede estar presente."""
    present = [c for c in forbidden_columns if c in df.columns]
    if not present:
        return []
    return [f"[forbidden_columns] El dataset contiene columnas no permitidas: {present}."]


def check_expected_types(df: pd.DataFrame, expected_types: Mapping[str, str]) -> list[str]:
    """Cada columna debe tener el tipo esperado (int, float, numeric, str, category, bool, datetime)."""
    errors: list[str] = []
    for column, declared in expected_types.items():
        expected = _TYPE_ALIASES.get(str(declared).lower(), str(declared).lower())
        if expected not in VALID_TYPE_NAMES:
            errors.append(
                f"[expected_types] Tipo esperado '{declared}' no reconocido para la columna "
                f"'{column}'. Tipos válidos: {list(VALID_TYPE_NAMES)}."
            )
        elif column not in df.columns:
            errors.append(f"[expected_types] La columna '{column}' no existe en el dataset.")
        elif not _matches_type(df[column], expected):
            errors.append(
                f"[expected_types] La columna '{column}' tiene tipo '{df[column].dtype}' "
                f"pero se esperaba '{declared}'."
            )
    return errors


def check_max_missing(
    df: pd.DataFrame, max_missing_percentage: float | Mapping[str, float]
) -> list[str]:
    """El porcentaje de nulos de cada columna no debe superar el máximo permitido.

    ``max_missing_percentage`` puede ser un número (aplica a todas las columnas) o un mapa
    ``{columna: porcentaje}`` con la clave opcional ``default`` para el resto.
    """
    if isinstance(max_missing_percentage, Mapping):
        default_limit = float(max_missing_percentage.get("default", 100))
        overrides = {k: float(v) for k, v in max_missing_percentage.items() if k != "default"}
    else:
        default_limit = float(max_missing_percentage)
        overrides = {}

    errors = [
        f"[max_missing_percentage] La columna '{c}' no existe en el dataset."
        for c in overrides
        if c not in df.columns
    ]
    total = len(df)
    for column in df.columns:
        limit = overrides.get(column, default_limit)
        nulls = int(df[column].isna().sum())
        pct = nulls / total * 100 if total else 0.0
        if pct > limit:
            errors.append(
                f"[max_missing_percentage] La columna '{column}' tiene {pct:.2f}% de valores "
                f"nulos ({nulls} de {total}), por encima del máximo permitido de {limit:g}%."
            )
    return errors


def check_key_uniqueness(df: pd.DataFrame, key_columns: Sequence[str]) -> list[str]:
    """La combinación de columnas llave no debe repetirse."""
    if not key_columns:
        return []
    missing = [c for c in key_columns if c not in df.columns]
    if missing:
        return [f"[key_columns] Las columnas llave {missing} no existen en el dataset."]
    duplicated = df.duplicated(subset=list(key_columns), keep=False)
    if not duplicated.any():
        return []
    examples = (
        df.loc[duplicated, list(key_columns)]
        .drop_duplicates()
        .head(MAX_EXAMPLES_IN_MESSAGE)
        .to_dict("records")
    )
    n_groups = int(df.loc[duplicated, list(key_columns)].drop_duplicates().shape[0])
    return [
        f"[key_columns] La llave {list(key_columns)} tiene {int(duplicated.sum())} filas con "
        f"valores repetidos en {n_groups} grupo(s). Ejemplos: {examples}."
    ]


def check_numeric_ranges(
    df: pd.DataFrame, numeric_ranges: Mapping[str, Mapping[str, float]]
) -> list[str]:
    """Los valores numéricos deben estar dentro de [min, max] (cualquiera de los dos es opcional)."""
    errors: list[str] = []
    for column, bounds in numeric_ranges.items():
        if column not in df.columns:
            errors.append(f"[numeric_ranges] La columna '{column}' no existe en el dataset.")
            continue
        if not ptypes.is_numeric_dtype(df[column]) or ptypes.is_bool_dtype(df[column]):
            errors.append(
                f"[numeric_ranges] La columna '{column}' no es numérica (tipo {df[column].dtype})."
            )
            continue
        series = df[column].dropna()
        minimum, maximum = bounds.get("min"), bounds.get("max")
        if minimum is not None:
            below = series[series < minimum]
            if not below.empty:
                errors.append(
                    f"[numeric_ranges] La columna '{column}' tiene {len(below)} valor(es) por "
                    f"debajo del mínimo {minimum} (el menor es {below.min()})."
                )
        if maximum is not None:
            above = series[series > maximum]
            if not above.empty:
                errors.append(
                    f"[numeric_ranges] La columna '{column}' tiene {len(above)} valor(es) por "
                    f"encima del máximo {maximum} (el mayor es {above.max()})."
                )
    return errors


def check_allowed_categories(
    df: pd.DataFrame, allowed_categories: Mapping[str, Sequence[Any]]
) -> list[str]:
    """Los valores de la columna deben pertenecer a la lista de categorías permitidas."""
    errors: list[str] = []
    for column, allowed in allowed_categories.items():
        if column not in df.columns:
            errors.append(f"[allowed_categories] La columna '{column}' no existe en el dataset.")
            continue
        series = df[column].dropna()
        invalid = series[~series.isin(list(allowed))]
        if not invalid.empty:
            unique_invalid = list(invalid.unique())
            errors.append(
                f"[allowed_categories] La columna '{column}' tiene {len(invalid)} valor(es) no "
                f"permitidos: {_format_examples(unique_invalid)}. Permitidos: {list(allowed)}."
            )
    return errors


def check_date_parsing(df: pd.DataFrame, date_columns: Sequence[str]) -> list[str]:
    """Los valores no nulos de las columnas de fecha deben poder interpretarse como fecha."""
    errors: list[str] = []
    for column in date_columns:
        if column not in df.columns:
            errors.append(f"[date_columns] La columna '{column}' no existe en el dataset.")
            continue
        original = df[column]
        parsed = parse_datetime_series(original)
        invalid = original[original.notna() & parsed.isna()]
        if not invalid.empty:
            errors.append(
                f"[date_columns] La columna '{column}' tiene {len(invalid)} valor(es) que no "
                f"se pueden interpretar como fecha: {_format_examples(list(invalid.unique()))}."
            )
    return errors


# --------------------------------------------------------------------------- orquestador
def validate_dataframe(df: pd.DataFrame, validation_cfg: Mapping[str, Any]) -> dict[str, Any]:
    """Ejecuta las validaciones configuradas en ``validation_cfg``.

    Si alguna falla, registra cada error en el log y lanza ``DataValidationError``;
    el análisis no debe continuar.

    Args:
        df: Dataset a validar.
        validation_cfg: Sección ``validation`` del YAML.

    Returns:
        Resumen ``{"enabled", "passed", "rules_checked"}`` (para el reporte).

    Raises:
        DataValidationError: Si alguna regla no se cumple.
    """
    if not validation_cfg.get("enabled", True):
        logger.warning("La validación está desactivada (validation.enabled = false).")
        return {"enabled": False, "passed": None, "rules_checked": []}

    errors = check_not_empty(df)
    rules_checked = ["not_empty"]

    if not errors:  # el resto de reglas no tiene sentido sobre un dataset vacío
        rule_runners = [
            ("required_columns", validation_cfg.get("required_columns"), check_required_columns),
            ("forbidden_columns", validation_cfg.get("forbidden_columns"), check_forbidden_columns),
            ("expected_types", validation_cfg.get("expected_types"), check_expected_types),
            ("max_missing_percentage", validation_cfg.get("max_missing_percentage"), check_max_missing),
            ("key_columns", validation_cfg.get("key_columns"), check_key_uniqueness),
            ("numeric_ranges", validation_cfg.get("numeric_ranges"), check_numeric_ranges),
            ("allowed_categories", validation_cfg.get("allowed_categories"), check_allowed_categories),
            ("date_columns", validation_cfg.get("date_columns"), check_date_parsing),
        ]
        for name, rule_cfg, runner in rule_runners:
            # Se omiten las reglas sin configurar (vacías) y el máximo de nulos de 100 %.
            if rule_cfg in (None, [], {}):
                continue
            if name == "max_missing_percentage" and rule_cfg == 100:
                continue
            rules_checked.append(name)
            errors.extend(runner(df, rule_cfg))  # type: ignore[operator]

    if errors:
        for message in errors:
            logger.error("Validación fallida: %s", message)
        raise DataValidationError(errors)

    logger.info("Validación superada. Reglas evaluadas: %s", ", ".join(rules_checked))
    return {"enabled": True, "passed": True, "rules_checked": rules_checked}

"""Conversión de texto a número (por ejemplo "1.234,50" -> 1234.5).

Solo se convierten textos que son NÚMEROS COMPLETOS. Lo demás ("N/D", "12 kg", "12%")
NO se adivina: queda como nulo y se cuenta como "no convertible" (se puede marcar).
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from preproc.numeric.common import SUFFIX_NOT_CONVERTIBLE, is_numeric_dtype, new_column_name

_EXPONENT = r"(?:[eE][+-]?\d+)?"


def _patterns(decimal: str, thousands: str | None) -> tuple[re.Pattern, re.Pattern | None]:
    dec = re.escape(decimal)
    plain = re.compile(rf"^[+-]?(?:\d+(?:{dec}\d*)?|{dec}\d+){_EXPONENT}$")
    if thousands is None:
        return plain, None
    th = re.escape(thousands)
    # Miles bien formados: 1.234 / 12.345.678 (grupos de 3 dígitos), con decimales opcionales.
    grouped = re.compile(rf"^[+-]?\d{{1,3}}(?:{th}\d{{3}})+(?:{dec}\d*)?$")
    return plain, grouped


def parse_numeric_text(series: pd.Series, decimal: str = ".", thousands: str | None = None) -> tuple[pd.Series, pd.Series, int]:
    """Convierte un texto a número, sin adivinar.

    Devuelve ``(valores_float, no_convertible, n_con_texto)``:
    - ``valores_float``: float64; NaN donde había nulo, vacío o no se pudo convertir.
    - ``no_convertible``: máscara de los textos que NO eran números (no cuenta nulos ni vacíos).
    - ``n_con_texto``: cuántos valores tenían contenido.
    """
    if decimal == thousands:
        raise ValueError("El separador decimal y el de miles no pueden ser iguales.")
    plain, grouped = _patterns(decimal, thousands)
    out = pd.Series(np.nan, index=series.index, dtype="float64")
    bad = pd.Series(False, index=series.index)

    present = series.notna()
    texts = series[present].astype(str).str.strip()
    texts = texts[texts != ""]
    if texts.empty:
        return out, bad, 0

    def to_float(text: str) -> float:
        if grouped is not None and grouped.match(text):
            text = text.replace(thousands, "")
        elif not plain.match(text):
            return float("nan")
        if decimal != ".":
            text = text.replace(decimal, ".")
        try:
            return float(text)
        except ValueError:  # p. ej. "1e999" desborda: no es un valor usable
            return float("nan")

    # Se convierte cada valor distinto una sola vez (mucho más rápido con datos repetidos).
    unique = pd.Series(texts.unique())
    mapping = {t: to_float(t) for t in unique}
    values = texts.map(mapping).astype("float64")
    values[~np.isfinite(values.to_numpy(dtype="float64"))] = np.nan  # "1e999" y similares
    out.loc[texts.index] = values
    bad.loc[texts.index] = values.isna()
    return out, bad, int(len(texts))


def convert_columns(df: pd.DataFrame, spec_by_column: dict[str, dict[str, Any]]) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Convierte las columnas pedidas. Devuelve (DataFrame nuevo, filas de resumen)."""
    result = df.copy()
    rows: list[dict[str, Any]] = []
    for col, spec in spec_by_column.items():
        if is_numeric_dtype(result[col]):
            rows.append({"columna": col, "n_con_texto": 0, "n_convertidos": 0, "n_no_convertibles": 0,
                         "decimal": "", "separador_miles": "", "nota": "ya era numérica: no se cambió nada"})
            continue
        decimal = spec.get("decimal", ".")
        thousands = spec.get("separador_miles")
        values, bad, n_text = parse_numeric_text(result[col], decimal, thousands)
        n_bad = int(bad.sum())
        flag_wanted = spec.get("marcar_no_convertibles", True) and n_bad > 0
        flag_name = new_column_name(result, col, SUFFIX_NOT_CONVERTIBLE) if flag_wanted else None
        result[col] = values
        if flag_name:
            result[flag_name] = bad.astype("int8")
        rows.append({
            "columna": col, "n_con_texto": n_text, "n_convertidos": n_text - n_bad, "n_no_convertibles": n_bad,
            "decimal": decimal, "separador_miles": thousands or "",
            "nota": f"indicador: {flag_name}" if flag_name else "",
        })
    return result, rows

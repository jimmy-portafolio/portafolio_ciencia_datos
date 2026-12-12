"""Valores infinitos (+inf / -inf), típicos de dividir entre cero."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from preproc.numeric.common import is_numeric_dtype


def handle_infinities(df: pd.DataFrame, columns: list[str], action: str) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """``a_nulo`` convierte ±inf en nulo (después se pueden imputar); ``conservar`` solo cuenta."""
    result = df.copy()
    rows: list[dict[str, Any]] = []
    for col in columns:
        if not is_numeric_dtype(result[col]):
            continue
        arr = result[col].to_numpy(dtype="float64", na_value=np.nan)
        pos, neg = int(np.isposinf(arr).sum()), int(np.isneginf(arr).sum())
        if pos + neg == 0:
            continue
        if action == "a_nulo":
            result[col] = result[col].astype("float64").where(np.isfinite(arr), np.nan)
        rows.append({"columna": col, "n_mas_infinito": pos, "n_menos_infinito": neg, "accion": action})
    return result, rows

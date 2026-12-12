"""Qué dataset es "el final" y cómo describir sus columnas (incluidas las que creó la plantilla)."""

from __future__ import annotations

import pandas as pd

from preproc.core.context import PipelineContext
from preproc.detection import roles as R
from preproc.profiling.stage import ensure_detection


def final_dataset(ctx: PipelineContext) -> tuple[str, pd.DataFrame]:
    """El último dataset que generó el proceso: el limpio, si no el original (nada que comparar)."""
    if ctx.df_clean is not None:
        return "limpio", ctx.df_clean
    assert ctx.df_raw is not None
    return "original", ctx.df_raw


def role_from_dtype(series: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(series):
        return R.TEMPORAL
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        return R.NUMERIC
    return R.CATEGORICAL


def final_detection(ctx: PipelineContext, df: pd.DataFrame) -> pd.DataFrame:
    """Tabla de tipos para ``df``: lo detectado al cargar para las columnas que siguen y, para las nuevas, el tipo según su dtype."""
    base = ensure_detection(ctx).set_index("columna")
    rows = []
    for col in df.columns:
        if col in base.index:
            rec = base.loc[col].to_dict()
            rec["columna"] = col
        else:
            role = role_from_dtype(df[col])
            if role == R.NUMERIC and set(pd.unique(df[col].dropna())) <= {0, 1}:
                role = "indicador"        # marca 0/1 de la limpieza: no es una variable, no entra en los perfiles numéricos
            rec = {"columna": col, "rol": role, "origen": "derivada", "subtipo": "",
                   "criterio": ctx.derived_columns.get(col, "columna creada por la plantilla"),
                   "formato_fecha": "", "observacion": ""}
        rows.append(rec)
    cols = ["columna", "rol", "origen", "subtipo", "criterio", "formato_fecha", "observacion"]
    return pd.DataFrame(rows, columns=cols)

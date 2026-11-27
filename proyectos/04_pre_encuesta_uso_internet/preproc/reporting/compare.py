"""Tablas "antes y después": se comparan dos diagnósticos (el del dataset cargado y el del dataset final).

Solo mide y describe. Todas las tablas están en formato largo (columna, indicador, antes, después) para que se lean bien
en Markdown y en Excel.
"""

from __future__ import annotations

import pandas as pd

from preproc.core.transform_log import DATASET_LEVEL, TransformLog
from preproc.profiling.diagnostics import Diagnostics

NUMERIC_METRICS = ("n_nulos", "n_infinitos", "n_texto_no_numerico", "media", "desv_est", "minimo", "maximo", "n_atipicos_iqr")
CATEGORICAL_METRICS = ("n_validos", "n_unicos", "inconsistencias_formato", "categorias_raras_menos_1pct", "moda_pct")
TEMPORAL_METRICS = ("n_no_nulos", "n_invalidas", "minimo", "maximo", "periodos_faltantes", "fechas_repetidas")


def _delta(before, after):
    try:
        if pd.isna(before) or pd.isna(after):
            return None
        return round(float(after) - float(before), 4)
    except (TypeError, ValueError):
        return None


KEPT_NULLS = "Celdas ausentes (solo columnas que existen antes y después)"
DUP_ROWS = "Filas duplicadas exactas (repeticiones después de la primera)"


def summary_table(before: Diagnostics, after: Diagnostics, before_df: pd.DataFrame, after_df: pd.DataFrame) -> pd.DataFrame:
    b = before.tables["resumen_general"].set_index("indicador")["valor"].astype(object)
    a = after.tables["resumen_general"].set_index("indicador")["valor"].astype(object)
    common = [c for c in before_df.columns if c in after_df.columns]
    # Las columnas nuevas (por ejemplo ``es_duplicado``) harían distintas a dos filas iguales: los duplicados se cuentan sin ellas.
    b[DUP_ROWS], a[DUP_ROWS] = int(before_df[common].duplicated().sum()), int(after_df[common].duplicated().sum())
    b[KEPT_NULLS] = int(before_df[common].isna().sum().sum())
    a[KEPT_NULLS] = int(after_df[common].isna().sum().sum())
    rows = [{"indicador": ind, "antes": b[ind], "despues": a.get(ind), "cambio": _delta(b[ind], a.get(ind))} for ind in b.index]
    return pd.DataFrame(rows, columns=["indicador", "antes", "despues", "cambio"])


def columns_table(before: Diagnostics, after: Diagnostics, derived: dict[str, str]) -> pd.DataFrame:
    """Una fila por columna: conservada, eliminada o nueva (con cómo se creó)."""
    tb = before.tables["tipos_y_nulos"].set_index("columna")
    ta = after.tables["tipos_y_nulos"].set_index("columna")
    rows = []
    for col in list(tb.index) + [c for c in ta.index if c not in tb.index]:
        in_b, in_a = col in tb.index, col in ta.index
        state = "conservada" if in_b and in_a else ("eliminada" if in_b else "nueva")
        rb, ra = (tb.loc[col] if in_b else None), (ta.loc[col] if in_a else None)
        rows.append({
            "columna": col, "estado": state,
            "rol_antes": rb["rol"] if rb is not None else "", "rol_despues": ra["rol"] if ra is not None else "",
            "dtype_antes": rb["dtype"] if rb is not None else "", "dtype_despues": ra["dtype"] if ra is not None else "",
            "nulos_antes": rb["n_nulos"] if rb is not None else None, "nulos_despues": ra["n_nulos"] if ra is not None else None,
            "pct_nulos_antes": rb["pct_nulos"] if rb is not None else None, "pct_nulos_despues": ra["pct_nulos"] if ra is not None else None,
            "unicos_antes": rb["n_unicos"] if rb is not None else None, "unicos_despues": ra["n_unicos"] if ra is not None else None,
            "como_se_creo": derived.get(col, "") if state == "nueva" else "",
        })
    return pd.DataFrame(rows)


def _long(before: pd.DataFrame | None, after: pd.DataFrame | None, metrics: tuple[str, ...]) -> pd.DataFrame:
    """Compara las columnas que están en las dos tablas (por nombre). Una fila por columna e indicador."""
    cols = ["columna", "indicador", "antes", "despues", "cambio"]
    if before is None or after is None or before.empty or after.empty:
        return pd.DataFrame(columns=cols)
    b, a = before.set_index("columna"), after.set_index("columna")
    rows = []
    for col in [c for c in b.index if c in a.index]:
        for m in metrics:
            if m not in b.columns and m not in a.columns:
                continue
            vb = b.at[col, m] if m in b.columns else None
            va = a.at[col, m] if m in a.columns else None
            rows.append({"columna": col, "indicador": m, "antes": vb, "despues": va, "cambio": _delta(vb, va)})
    return pd.DataFrame(rows, columns=cols)


def numeric_table(before: Diagnostics, after: Diagnostics) -> pd.DataFrame:
    return _long(before.tables.get("numericas"), after.tables.get("numericas"), NUMERIC_METRICS)


def categorical_table(before: Diagnostics, after: Diagnostics) -> pd.DataFrame:
    return _long(before.tables.get("categoricas"), after.tables.get("categoricas"), CATEGORICAL_METRICS)


def temporal_table(before: Diagnostics, after: Diagnostics) -> pd.DataFrame:
    return _long(before.tables.get("temporales"), after.tables.get("temporales"), TEMPORAL_METRICS)


def duplicates_table(before: Diagnostics, after: Diagnostics, before_df: pd.DataFrame, after_df: pd.DataFrame) -> pd.DataFrame:
    """Duplicados antes y después. La fila completa se compara sin las columnas nuevas (que podrían distinguir filas iguales)."""
    common = [c for c in before_df.columns if c in after_df.columns]
    label = "(fila completa, sin columnas nuevas)"
    b, a = before.tables["duplicados"].copy(), after.tables["duplicados"].copy()
    for table, frame in ((b, before_df), (a, after_df)):
        mask = table["tipo"] == "fila completa"
        table.loc[mask, "columnas"] = label
        table.loc[mask, "filas_repetidas"] = int(frame[common].duplicated().sum())
        table.loc[mask, "filas_involucradas"] = int(frame[common].duplicated(keep=False).sum())
    merged = b.merge(a, on=["tipo", "columnas"], how="outer", suffixes=("_antes", "_despues"))
    return merged.rename(columns={"filas_repetidas_antes": "repetidas_antes", "filas_repetidas_despues": "repetidas_despues",
                                  "filas_involucradas_antes": "involucradas_antes", "filas_involucradas_despues": "involucradas_despues"})


def operations_table(tlog: TransformLog) -> pd.DataFrame:
    """Qué operaciones se aplicaron (cantidades; el registro nunca guarda valores de filas)."""
    cols = ["modulo", "operacion", "veces", "columnas", "filas_afectadas"]
    df = tlog.to_dataframe()
    if df.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for (module, op), g in df.groupby(["module", "operation"], sort=False):
        named = g.loc[g["column"] != DATASET_LEVEL, "column"]
        rows.append({"modulo": module, "operacion": op, "veces": int(len(g)), "columnas": int(named.nunique()),
                     "filas_afectadas": int(g["rows_affected"].fillna(0).sum())})
    return pd.DataFrame(rows, columns=cols)

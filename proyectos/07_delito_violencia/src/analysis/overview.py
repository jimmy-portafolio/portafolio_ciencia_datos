"""Análisis general del dataset: dimensiones, tipos de columnas, memoria y resúmenes."""

from __future__ import annotations

import logging
from typing import Any, Mapping, Sequence

import pandas as pd
from pandas.api import types as ptypes

from src.utils.file_utils import OutputPaths, persist_table

logger = logging.getLogger(__name__)

COLUMN_TYPE_NAMES: tuple[str, ...] = ("numeric", "categorical", "boolean", "datetime", "text", "other")


def safe_nunique(series: pd.Series) -> int:
    """Valores únicos sin contar nulos; tolera columnas con valores no hashables (listas)."""
    try:
        return int(series.nunique(dropna=True))
    except TypeError:
        return int(series.astype(str).nunique(dropna=True))


def get_shape(df: pd.DataFrame) -> tuple[int, int]:
    """Devuelve ``(filas, columnas)``."""
    return int(df.shape[0]), int(df.shape[1])


def get_memory_usage(df: pd.DataFrame) -> dict[str, float]:
    """Tamaño aproximado en memoria (incluye el contenido de columnas de texto)."""
    total_bytes = int(df.memory_usage(deep=True).sum())
    return {"bytes": total_bytes, "megabytes": total_bytes / (1024 ** 2)}


def get_dtypes_table(df: pd.DataFrame) -> pd.DataFrame:
    """Tipo de dato, no nulos, nulos y valores únicos por columna."""
    return pd.DataFrame(
        {
            "column": list(df.columns),
            "dtype": [str(t) for t in df.dtypes],
            "non_null": [int(df[c].notna().sum()) for c in df.columns],
            "nulls": [int(df[c].isna().sum()) for c in df.columns],
            "unique": [safe_nunique(df[c]) for c in df.columns],
        }
    )


def classify_columns(
    df: pd.DataFrame,
    text_unique_ratio_threshold: float = 0.5,
    text_min_unique: int = 20,
) -> dict[str, list[str]]:
    """Clasifica las columnas en numéricas, categóricas, booleanas, fecha, texto u otras.

    Una columna de strings se considera *texto* (y no categórica) cuando casi todos sus valores
    son distintos: ratio de únicos / no nulos mayor a ``text_unique_ratio_threshold`` y al menos
    ``text_min_unique`` valores únicos. Es el caso típico de IDs en texto, nombres o comentarios.
    """
    result: dict[str, list[str]] = {name: [] for name in COLUMN_TYPE_NAMES}
    for column in df.columns:
        series = df[column]
        dtype = series.dtype
        if ptypes.is_bool_dtype(dtype):
            result["boolean"].append(column)
        elif ptypes.is_datetime64_any_dtype(dtype):
            result["datetime"].append(column)
        elif ptypes.is_numeric_dtype(dtype):
            result["numeric"].append(column)
        elif isinstance(dtype, pd.CategoricalDtype):
            result["categorical"].append(column)
        elif ptypes.is_object_dtype(dtype) or ptypes.is_string_dtype(dtype):
            non_null = int(series.notna().sum())
            unique = safe_nunique(series)
            is_text = (
                non_null > 0
                and unique >= text_min_unique
                and unique / non_null > text_unique_ratio_threshold
            )
            result["text" if is_text else "categorical"].append(column)
        else:
            result["other"].append(column)
    return result


def get_unique_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Cantidad de valores únicos (sin nulos) por columna."""
    return pd.DataFrame(
        {"column": list(df.columns), "unique": [safe_nunique(df[c]) for c in df.columns]}
    )


def get_head_tail(df: pd.DataFrame, n_head: int = 5, n_tail: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Primeras y últimas filas del dataset."""
    return df.head(n_head), df.tail(n_tail)


def numeric_summary(df: pd.DataFrame, columns: Sequence[str] | None = None) -> pd.DataFrame:
    """Resumen estadístico (count, mean, std, min, cuartiles, max) de variables numéricas."""
    cols = list(columns) if columns is not None else [
        c for c in df.columns if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c])
    ]
    if not cols:
        return pd.DataFrame()
    summary = df[cols].astype("float64").describe().T
    summary["count"] = summary["count"].astype("int64")  # un conteo no lleva decimales
    summary.index.name = "column"
    return summary.reset_index()


def categorical_summary(df: pd.DataFrame, columns: Sequence[str] | None = None) -> pd.DataFrame:
    """Resumen de variables categóricas: únicos, categoría más frecuente y nulos."""
    cols = list(columns) if columns is not None else [
        c for c in df.columns
        if ptypes.is_object_dtype(df[c]) or ptypes.is_string_dtype(df[c])
        or isinstance(df[c].dtype, pd.CategoricalDtype)
    ]
    rows: list[dict[str, Any]] = []
    for column in cols:
        series = df[column]
        counts = series.astype(str).where(series.notna()).value_counts()
        non_null = int(series.notna().sum())
        rows.append(
            {
                "column": column,
                "unique": safe_nunique(series),
                "top": counts.index[0] if not counts.empty else None,
                "top_freq": int(counts.iloc[0]) if not counts.empty else 0,
                "top_pct": float(counts.iloc[0] / non_null * 100) if non_null else 0.0,
                "missing": int(series.isna().sum()),
            }
        )
    return pd.DataFrame(
        rows, columns=["column", "unique", "top", "top_freq", "top_pct", "missing"]
    )


def build_overview(df: pd.DataFrame, overview_cfg: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Calcula todo el resumen general del dataset.

    Args:
        df: Dataset (con las columnas de fecha ya convertidas, si aplica).
        overview_cfg: Sección ``analysis.overview`` del YAML.

    Returns:
        Diccionario con ``n_rows``, ``n_cols``, ``memory``, ``columns``, ``dtypes``,
        ``column_types``, ``type_counts``, ``unique_counts``, ``head``, ``tail``,
        ``numeric_summary`` y ``categorical_summary``.
    """
    cfg = overview_cfg or {}
    n_rows, n_cols = get_shape(df)
    column_types = classify_columns(
        df,
        text_unique_ratio_threshold=float(cfg.get("text_unique_ratio_threshold", 0.5)),
        text_min_unique=int(cfg.get("text_min_unique", 20)),
    )
    head, tail = get_head_tail(df, int(cfg.get("head_rows", 5)), int(cfg.get("tail_rows", 5)))
    overview = {
        "n_rows": n_rows,
        "n_cols": n_cols,
        "memory": get_memory_usage(df),
        "columns": list(df.columns),
        "dtypes": get_dtypes_table(df),
        "column_types": column_types,
        "type_counts": {name: len(cols) for name, cols in column_types.items()},
        "unique_counts": get_unique_counts(df),
        "head": head,
        "tail": tail,
        "numeric_summary": numeric_summary(df, column_types["numeric"]),
        "categorical_summary": categorical_summary(
            df, column_types["categorical"] + column_types["text"]
        ),
    }
    logger.info(
        "Resumen general | filas=%d | columnas=%d | memoria=%.2f MB | tipos=%s",
        n_rows,
        n_cols,
        overview["memory"]["megabytes"],
        overview["type_counts"],
    )
    return overview


def run_overview_analysis(
    df: pd.DataFrame,
    overview_cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Calcula el resumen general y guarda sus tablas en CSV."""
    overview = build_overview(df, overview_cfg)
    tables = [
        persist_table(overview["dtypes"], outputs, "overview_dtypes"),
        persist_table(overview["unique_counts"], outputs, "overview_unique_counts"),
        persist_table(overview["numeric_summary"], outputs, "overview_numeric_summary"),
        persist_table(overview["categorical_summary"], outputs, "overview_categorical_summary"),
    ]
    overview["tables"] = [t for t in tables if t is not None]
    return overview

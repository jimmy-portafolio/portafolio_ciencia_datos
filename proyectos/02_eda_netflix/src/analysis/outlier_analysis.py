"""Análisis de outliers (IQR como método principal, z-score como alternativa).

Solo identifica y documenta outliers; NUNCA los elimina ni los modifica.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import apply_style

import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)

VALID_METHODS: tuple[str, ...] = ("iqr", "zscore")
METHOD_LABELS: dict[str, str] = {"iqr": "IQR", "zscore": "z-score"}


def _as_float(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("float64")


def iqr_bounds(series: pd.Series, factor: float = 1.5) -> tuple[float, float]:
    """Límites ``(Q1 - factor*IQR, Q3 + factor*IQR)``. ``(nan, nan)`` si no hay datos."""
    valid = _as_float(series).dropna()
    if valid.empty:
        return math.nan, math.nan
    q1, q3 = valid.quantile(0.25), valid.quantile(0.75)
    iqr = q3 - q1
    return float(q1 - factor * iqr), float(q3 + factor * iqr)


def zscore_bounds(series: pd.Series, threshold: float = 3.0) -> tuple[float, float]:
    """Límites equivalentes a ``|z| > threshold``: ``media ± threshold * desviación``.

    Usa la desviación estándar muestral (ddof=1). ``(nan, nan)`` si no hay variación.
    """
    valid = _as_float(series).dropna()
    if len(valid) < 2:
        return math.nan, math.nan
    mean, std = float(valid.mean()), float(valid.std())
    if not std or math.isnan(std):
        return math.nan, math.nan
    return mean - threshold * std, mean + threshold * std


def get_outlier_bounds(
    series: pd.Series,
    method: str = "iqr",
    iqr_factor: float = 1.5,
    zscore_threshold: float = 3.0,
) -> tuple[float, float]:
    """Límites inferior y superior según el método elegido.

    Raises:
        ValueError: Si el método no es ``iqr`` ni ``zscore``.
    """
    method = str(method).lower()
    if method == "iqr":
        return iqr_bounds(series, iqr_factor)
    if method == "zscore":
        return zscore_bounds(series, zscore_threshold)
    raise ValueError(
        f"Método de outliers '{method}' no válido. Métodos disponibles: {list(VALID_METHODS)}."
    )


def detect_outliers(
    series: pd.Series,
    method: str = "iqr",
    iqr_factor: float = 1.5,
    zscore_threshold: float = 3.0,
) -> pd.Series:
    """Máscara booleana (mismo índice que ``series``) que marca los outliers; los nulos son ``False``."""
    lower, upper = get_outlier_bounds(series, method, iqr_factor, zscore_threshold)
    values = _as_float(series)
    if math.isnan(lower) or math.isnan(upper):
        return pd.Series(False, index=series.index)
    return ((values < lower) | (values > upper)).fillna(False)


def outlier_summary(
    df: pd.DataFrame,
    columns: Sequence[str],
    method: str = "iqr",
    iqr_factor: float = 1.5,
    zscore_threshold: float = 3.0,
) -> pd.DataFrame:
    """Tabla con límites, cantidad y porcentaje de outliers por columna numérica."""
    rows: list[dict[str, Any]] = []
    for column in columns:
        series = _as_float(df[column])
        valid = series.dropna()
        lower, upper = get_outlier_bounds(series, method, iqr_factor, zscore_threshold)
        mask = detect_outliers(series, method, iqr_factor, zscore_threshold)
        count = int(mask.sum())
        rows.append(
            {
                "column": column,
                "method": METHOD_LABELS[str(method).lower()],
                "n_valid": int(len(valid)),
                "lower_bound": lower,
                "upper_bound": upper,
                "min": float(valid.min()) if len(valid) else math.nan,
                "max": float(valid.max()) if len(valid) else math.nan,
                "outlier_count": count,
                "outlier_pct": count / len(valid) * 100 if len(valid) else 0.0,
                "below_lower": int((series < lower).sum()) if not math.isnan(lower) else 0,
                "above_upper": int((series > upper).sum()) if not math.isnan(upper) else 0,
            }
        )
    return pd.DataFrame(
        rows,
        columns=[
            "column", "method", "n_valid", "lower_bound", "upper_bound", "min", "max",
            "outlier_count", "outlier_pct", "below_lower", "above_upper",
        ],
    )


def plot_outlier_boxplot(
    series: pd.Series,
    column: str,
    method: str = "iqr",
    iqr_factor: float = 1.5,
    zscore_threshold: float = 3.0,
) -> Figure:
    """Boxplot de una variable con sus límites de outliers marcados (líneas rojas discontinuas).

    Los puntos fuera de los límites son los outliers según el método elegido.
    """
    apply_style()
    values = _as_float(series).dropna()
    lower, upper = get_outlier_bounds(series, method, iqr_factor, zscore_threshold)
    count = int(detect_outliers(series, method, iqr_factor, zscore_threshold).sum())

    fig, axis = plt.subplots(figsize=(8, 3.6))
    sns.boxplot(x=values, whis=iqr_factor, color="#55A868", ax=axis)
    for label, bound in (("Límite inferior", lower), ("Límite superior", upper)):
        if not math.isnan(bound):
            axis.axvline(bound, color="#C44E52", linestyle="--", linewidth=1.2, label=f"{label}: {bound:,.2f}")
    if axis.get_legend_handles_labels()[0]:
        axis.legend(loc="upper right", fontsize=8)
    axis.set_title(f"Outliers de {column} ({METHOD_LABELS[str(method).lower()]}): {count} de {len(values)} valores")
    axis.set_xlabel(column)
    return fig


def run_outlier_analysis(
    df: pd.DataFrame,
    columns: Sequence[str],
    numeric_cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis de outliers sobre las columnas numéricas indicadas.

    Args:
        df: Dataset.
        columns: Columnas numéricas a analizar.
        numeric_cfg: Sección ``analysis.numeric`` (método, ``iqr_factor``, ``zscore_threshold``).
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = numeric_cfg or {}
    method = str(cfg.get("outlier_method", "iqr")).lower()
    iqr_factor = float(cfg.get("iqr_factor", 1.5))
    zscore_threshold = float(cfg.get("zscore_threshold", 3))
    max_plots = int(cfg.get("max_plots", 50))

    summary = outlier_summary(df, columns, method, iqr_factor, zscore_threshold)
    figures: dict[str, Path] = {}
    for column in list(columns)[:max_plots]:
        if df[column].notna().sum() == 0:
            continue
        fig = plot_outlier_boxplot(df[column], column, method, iqr_factor, zscore_threshold)
        path = persist_figure(fig, outputs, f"outliers_{column}_boxplot")
        if path is not None:
            figures[column] = path
    table = persist_table(summary, outputs, "outliers_summary")

    with_outliers = int((summary["outlier_count"] > 0).sum()) if not summary.empty else 0
    logger.info(
        "Outliers (%s) | columnas analizadas=%d | columnas con outliers=%d",
        METHOD_LABELS[method], len(columns), with_outliers,
    )
    return {
        "method": method,
        "method_label": METHOD_LABELS[method],
        "iqr_factor": iqr_factor,
        "zscore_threshold": zscore_threshold,
        "summary": summary,
        "figures": figures,
        "tables": [table] if table is not None else [],
    }

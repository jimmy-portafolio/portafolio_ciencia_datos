"""Análisis de valores nulos."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import plot_bar, plot_barh, plot_heatmap

logger = logging.getLogger(__name__)

#: Máximo de columnas que se dibujan en el gráfico de barras de nulos (el resto está en la tabla).
MAX_BAR_COLUMNS = 40


def missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Cantidad y porcentaje de nulos por columna, ordenado de mayor a menor porcentaje."""
    total = len(df)
    counts = df.isna().sum()
    summary = pd.DataFrame(
        {
            "column": list(df.columns),
            "dtype": [str(t) for t in df.dtypes],
            "missing_count": counts.to_numpy(dtype="int64"),
        }
    )
    summary["missing_pct"] = summary["missing_count"] / total * 100 if total else 0.0
    return summary.sort_values(
        ["missing_pct", "column"], ascending=[False, True], kind="stable"
    ).reset_index(drop=True)


def count_rows_with_missing(df: pd.DataFrame) -> int:
    """Número de filas con al menos un valor nulo."""
    return int(df.isna().any(axis=1).sum())


def complete_rows_percentage(df: pd.DataFrame) -> float:
    """Porcentaje de filas sin ningún valor nulo (100.0 si el dataset está vacío)."""
    total = len(df)
    if total == 0:
        return 100.0
    return float((total - count_rows_with_missing(df)) / total * 100)


def plot_missing_heatmap(df: pd.DataFrame, max_rows: int = 500) -> Figure:
    """Mapa de calor de nulos (azul oscuro = nulo). Muestrea filas de forma uniforme si hay muchas."""
    if len(df) > max_rows > 0:
        positions = np.linspace(0, len(df) - 1, max_rows).astype(int)
        sample = df.iloc[positions]
        title = f"Mapa de valores nulos (muestra uniforme de {max_rows} de {len(df)} filas)"
    else:
        sample = df
        title = "Mapa de valores nulos"
    return plot_heatmap(
        sample.isna().astype(int),
        title=title,
        cmap="Blues",
        vmin=0,
        vmax=1,
        cbar=False,
        show_yticklabels=False,
        figsize=(min(40.0, max(6.0, 0.7 * sample.shape[1] + 2)), 6.0),
    )


def plot_missing_bar(summary: pd.DataFrame) -> Figure:
    """Porcentaje de nulos por columna (horizontal si hay muchas columnas)."""
    shown = summary.head(MAX_BAR_COLUMNS)  # el resumen ya viene ordenado de más a menos nulos
    labels, values = list(shown["column"]), list(shown["missing_pct"])
    title = "Porcentaje de valores nulos por columna"
    if len(summary) > len(shown):
        title += f" (las {len(shown)} con más nulos de {len(summary)})"
    kwargs: dict[str, Any] = dict(
        title=title,
        annotate=True,
        value_format="{:.1f}%",
    )
    if len(labels) > 12:
        return plot_barh(labels, values, xlabel="% de nulos", **kwargs)
    return plot_bar(labels, values, ylabel="% de nulos", **kwargs)


def run_missing_analysis(
    df: pd.DataFrame,
    cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis de nulos; guarda gráficos y la tabla de resumen.

    Args:
        df: Dataset.
        cfg: Sección ``analysis.missing_values`` del YAML.
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = cfg or {}
    summary = missing_summary(df)
    n_missing_rows = count_rows_with_missing(df)
    total = len(df)

    figures: dict[str, Path] = {}
    heatmap = persist_figure(
        plot_missing_heatmap(df, int(cfg.get("heatmap_max_rows", 500))), outputs, "missing_heatmap"
    )
    bar = persist_figure(plot_missing_bar(summary), outputs, "missing_percentage_bar")
    if heatmap is not None:
        figures["heatmap"] = heatmap
    if bar is not None:
        figures["bar"] = bar

    table = persist_table(summary, outputs, "missing_values_summary")
    result = {
        "summary": summary,
        "rows_with_missing": n_missing_rows,
        "rows_with_missing_pct": n_missing_rows / total * 100 if total else 0.0,
        "complete_rows": total - n_missing_rows,
        "complete_rows_pct": complete_rows_percentage(df),
        "total_missing_cells": int(df.isna().sum().sum()),
        "figures": figures,
        "tables": [table] if table is not None else [],
    }
    logger.info(
        "Nulos | columnas con nulos=%d | filas con nulos=%d | filas completas=%.1f%%",
        int((summary["missing_count"] > 0).sum()),
        n_missing_rows,
        result["complete_rows_pct"],
    )
    return result

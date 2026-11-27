"""Análisis de variables categóricas: frecuencias, cardinalidad y categorías raras."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
from matplotlib.figure import Figure

from src.analysis.overview import safe_nunique
from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import plot_bar, plot_barh

logger = logging.getLogger(__name__)


def frequency_table(series: pd.Series) -> pd.DataFrame:
    """Frecuencias absoluta y relativa por categoría (solo valores no nulos), de mayor a menor.

    Columnas: ``category``, ``absolute_freq``, ``relative_freq`` (proporción 0-1) y
    ``relative_pct`` (porcentaje).
    """
    valid = series.dropna()
    counts = valid.astype(str).value_counts(sort=True)
    total = int(counts.sum())
    table = pd.DataFrame(
        {
            "category": counts.index.astype(str),
            "absolute_freq": counts.to_numpy(dtype="int64"),
        }
    )
    table["relative_freq"] = table["absolute_freq"] / total if total else 0.0
    table["relative_pct"] = table["relative_freq"] * 100
    return table


def categorical_stats(
    series: pd.Series,
    rare_threshold: float = 0.01,
    n_least_frequent: int = 5,
) -> dict[str, Any]:
    """Estadísticos de una variable categórica.

    Una categoría es *rara* si su frecuencia relativa es menor que ``rare_threshold``.
    """
    freq = frequency_table(series)
    total = int(freq["absolute_freq"].sum())
    rare = freq[freq["relative_freq"] < rare_threshold]
    least = freq.sort_values(["absolute_freq", "category"], kind="stable").head(n_least_frequent)
    return {
        "column": series.name,
        "n_unique": safe_nunique(series),
        "n_missing": int(series.isna().sum()),
        "top_category": freq["category"].iloc[0] if total else None,
        "top_count": int(freq["absolute_freq"].iloc[0]) if total else 0,
        "top_pct": float(freq["relative_pct"].iloc[0]) if total else 0.0,
        "least_frequent": [(r.category, int(r.absolute_freq)) for r in least.itertuples()],
        "rare_threshold": rare_threshold,
        "rare_count": int(len(rare)),
        "rare_rows_pct": float(rare["relative_pct"].sum()) if total else 0.0,
    }


def plot_top_categories(
    freq: pd.DataFrame,
    column: str,
    max_categories: int = 20,
    horizontal_threshold: int = 10,
) -> Figure:
    """Barras con las categorías principales; horizontales cuando hay muchas categorías."""
    n_unique = len(freq)
    top = freq.head(max_categories)
    shown = len(top)
    suffix = f" (top {shown} de {n_unique})" if n_unique > shown else ""
    title = f"Frecuencia de {column}{suffix}"
    labels, values = list(top["category"]), list(top["absolute_freq"])
    if n_unique > horizontal_threshold:
        return plot_barh(labels, values, title=title, xlabel="Frecuencia", annotate=True,
                         value_format="{:.0f}")
    return plot_bar(labels, values, title=title, ylabel="Frecuencia", annotate=True,
                    value_format="{:.0f}")


def run_categorical_analysis(
    df: pd.DataFrame,
    columns: Sequence[str],
    cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis categórico; guarda un gráfico por variable y las tablas CSV.

    Args:
        df: Dataset.
        columns: Columnas categóricas a analizar.
        cfg: Sección ``analysis.categorical`` del YAML.
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = cfg or {}
    rare_threshold = float(cfg.get("rare_category_threshold", 0.01))
    max_categories = int(cfg.get("max_categories_to_plot", 20))
    horizontal_threshold = int(cfg.get("horizontal_bar_threshold", 10))
    n_least = int(cfg.get("n_least_frequent", 5))
    max_plots = int(cfg.get("max_plots", 50))

    stats_rows: list[dict[str, Any]] = []
    frequencies: dict[str, pd.DataFrame] = {}
    figures: dict[str, Path] = {}
    for column in columns:
        freq = frequency_table(df[column])
        frequencies[column] = freq
        stats = categorical_stats(df[column], rare_threshold, n_least)
        stats_rows.append(
            {
                "column": column,
                "n_unique": stats["n_unique"],
                "top_category": stats["top_category"],
                "top_count": stats["top_count"],
                "top_pct": stats["top_pct"],
                "least_frequent": "; ".join(f"{c} ({n})" for c, n in stats["least_frequent"]),
                "rare_categories": stats["rare_count"],
                "rare_rows_pct": stats["rare_rows_pct"],
                "n_missing": stats["n_missing"],
            }
        )
        if not freq.empty and len(figures) < max_plots:
            path = persist_figure(
                plot_top_categories(freq, column, max_categories, horizontal_threshold),
                outputs,
                f"categorical_{column}_frequency",
            )
            if path is not None:
                figures[column] = path

    stats_table = pd.DataFrame(
        stats_rows,
        columns=[
            "column", "n_unique", "top_category", "top_count", "top_pct", "least_frequent",
            "rare_categories", "rare_rows_pct", "n_missing",
        ],
    )
    long_frequencies = (
        pd.concat(
            [f.assign(column=c)[["column", *f.columns]] for c, f in frequencies.items()],
            ignore_index=True,
        )
        if frequencies
        else pd.DataFrame(columns=["column", "category", "absolute_freq", "relative_freq", "relative_pct"])
    )
    tables = [
        persist_table(stats_table, outputs, "categorical_summary"),
        persist_table(long_frequencies, outputs, "categorical_frequencies"),
    ]
    plots_truncated = len(figures) < sum(1 for f in frequencies.values() if not f.empty)
    if plots_truncated:
        logger.warning(
            "Se graficaron %d de %d variables categóricas (analysis.categorical.max_plots).",
            len(figures), len(columns),
        )
    logger.info("Variables categóricas analizadas: %d", len(columns))
    return {
        "columns": list(columns),
        "stats": stats_table,
        "frequencies": frequencies,
        "rare_threshold": rare_threshold,
        "figures": figures,
        "plots_truncated": plots_truncated,
        "tables": [t for t in tables if t is not None],
    }

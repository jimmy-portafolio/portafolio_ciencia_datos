"""Primitivas de visualización reutilizables (Matplotlib + Seaborn).

Todas las funciones devuelven un ``Figure`` y NO lo guardan: guardar es responsabilidad de
quien las llama (ver ``src.utils.file_utils.persist_figure``). Si se pasa ``ax`` la función
dibuja sobre ese eje, lo que permite componer paneles con varios gráficos.
"""

from __future__ import annotations

from typing import Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.axes import Axes
from matplotlib.figure import Figure

_STYLE_APPLIED = False
MAX_LABEL_LENGTH = 30
#: Tamaño máximo (pulgadas) de un gráfico: a 120 ppp, 40 pulgadas son 4800 px; matplotlib falla sobre 65 535 px.
MAX_FIGURE_INCHES = 40.0
#: Con más columnas que esto el mapa de calor no escribe los nombres de las columnas (serían ilegibles).
MAX_LABELLED_COLUMNS = 60


def apply_style() -> None:
    """Aplica una sola vez el estilo visual común a todos los gráficos."""
    global _STYLE_APPLIED
    if not _STYLE_APPLIED:
        sns.set_theme(style="whitegrid", context="notebook")
        _STYLE_APPLIED = True


def _get_axes(ax: Axes | None, figsize: tuple[float, float]) -> tuple[Figure, Axes]:
    apply_style()
    if ax is not None:
        return ax.figure, ax  # type: ignore[return-value]
    fig, new_ax = plt.subplots(figsize=figsize)
    return fig, new_ax


def _shorten(label: object, max_length: int = MAX_LABEL_LENGTH) -> str:
    text = str(label)
    return text if len(text) <= max_length else text[: max_length - 1] + "…"


def plot_histogram(
    series: pd.Series,
    title: str | None = None,
    bins: int | str = "auto",
    ax: Axes | None = None,
    figsize: tuple[float, float] = (6, 4),
) -> Figure:
    """Histograma de una serie numérica (ignora nulos)."""
    fig, axis = _get_axes(ax, figsize)
    sns.histplot(x=series.dropna().astype(float), bins=bins, color="#4C72B0", ax=axis)
    axis.set_title(title or f"Histograma de {series.name}")
    axis.set_xlabel(str(series.name))
    axis.set_ylabel("Frecuencia")
    return fig


def plot_boxplot(
    series: pd.Series,
    title: str | None = None,
    whis: float = 1.5,
    ax: Axes | None = None,
    figsize: tuple[float, float] = (6, 2.5),
) -> Figure:
    """Boxplot horizontal; ``whis`` es el factor IQR de los bigotes."""
    fig, axis = _get_axes(ax, figsize)
    sns.boxplot(x=series.dropna().astype(float), whis=whis, color="#55A868", ax=axis)
    axis.set_title(title or f"Boxplot de {series.name}")
    axis.set_xlabel(str(series.name))
    return fig


def plot_density(
    series: pd.Series,
    title: str | None = None,
    ax: Axes | None = None,
    figsize: tuple[float, float] = (6, 4),
) -> Figure:
    """Gráfico de densidad (KDE) de una serie numérica."""
    fig, axis = _get_axes(ax, figsize)
    sns.kdeplot(x=series.dropna().astype(float), fill=True, color="#C44E52", ax=axis)
    axis.set_title(title or f"Densidad de {series.name}")
    axis.set_xlabel(str(series.name))
    axis.set_ylabel("Densidad")
    return fig


def plot_bar(
    labels: Sequence[object],
    values: Sequence[float],
    title: str,
    xlabel: str = "",
    ylabel: str = "",
    annotate: bool = False,
    value_format: str = "{:.1f}",
    rotation: int = 45,
    ax: Axes | None = None,
    figsize: tuple[float, float] = (8, 4.5),
) -> Figure:
    """Gráfico de barras verticales."""
    fig, axis = _get_axes(ax, figsize)
    positions = np.arange(len(values))
    bars = axis.bar(positions, list(values), color="#4C72B0")
    axis.set_xticks(positions)
    axis.set_xticklabels(
        [_shorten(label) for label in labels],
        rotation=rotation,
        ha="right" if rotation else "center",
    )
    axis.set_title(title)
    axis.set_xlabel(xlabel)
    axis.set_ylabel(ylabel)
    if annotate:
        axis.bar_label(bars, labels=[value_format.format(v) for v in values], padding=2, fontsize=8)
    return fig


def plot_barh(
    labels: Sequence[object],
    values: Sequence[float],
    title: str,
    xlabel: str = "",
    ylabel: str = "",
    annotate: bool = False,
    value_format: str = "{:.1f}",
    ax: Axes | None = None,
    figsize: tuple[float, float] | None = None,
) -> Figure:
    """Gráfico de barras horizontales (la primera etiqueta queda arriba)."""
    size = figsize or (8, min(MAX_FIGURE_INCHES, max(3.0, 0.32 * len(values) + 1.5)))
    fig, axis = _get_axes(ax, size)
    positions = np.arange(len(values))
    bars = axis.barh(positions, list(values), color="#4C72B0")
    axis.set_yticks(positions)
    axis.set_yticklabels([_shorten(label) for label in labels])
    axis.invert_yaxis()
    axis.set_title(title)
    axis.set_xlabel(xlabel)
    axis.set_ylabel(ylabel)
    if annotate:
        axis.bar_label(bars, labels=[value_format.format(v) for v in values], padding=2, fontsize=8)
    return fig


def plot_heatmap(
    matrix: pd.DataFrame,
    title: str,
    cmap: str = "coolwarm",
    vmin: float | None = None,
    vmax: float | None = None,
    center: float | None = None,
    annot: bool = False,
    fmt: str = ".2f",
    cbar: bool = True,
    show_yticklabels: bool = True,
    ax: Axes | None = None,
    figsize: tuple[float, float] | None = None,
) -> Figure:
    """Mapa de calor genérico (matrices de correlación, mapas de nulos...)."""
    n_rows, n_cols = matrix.shape
    size = figsize or (max(6.0, 0.6 * n_cols + 2), max(4.0, 0.5 * min(n_rows, 40) + 2))
    size = (min(size[0], MAX_FIGURE_INCHES), min(size[1], MAX_FIGURE_INCHES))
    fig, axis = _get_axes(ax, size)
    sns.heatmap(
        matrix,
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        center=center,
        annot=annot,
        fmt=fmt,
        cbar=cbar,
        xticklabels=n_cols <= MAX_LABELLED_COLUMNS,
        yticklabels=show_yticklabels and n_rows <= MAX_LABELLED_COLUMNS,
        linewidths=0.4 if annot else 0,
        ax=axis,
    )
    axis.set_title(title)
    plt.setp(axis.get_xticklabels(), rotation=45, ha="right")
    return fig


def plot_time_series(
    x: Sequence[object] | pd.Index,
    y: Sequence[float] | pd.Series,
    title: str,
    xlabel: str = "",
    ylabel: str = "",
    ax: Axes | None = None,
    figsize: tuple[float, float] = (9, 4),
) -> Figure:
    """Línea de evolución temporal."""
    fig, axis = _get_axes(ax, figsize)
    axis.plot(list(x), list(y), marker="o", markersize=3, linewidth=1.5, color="#4C72B0")
    axis.set_title(title)
    axis.set_xlabel(xlabel)
    axis.set_ylabel(ylabel)
    fig.autofmt_xdate()
    return fig

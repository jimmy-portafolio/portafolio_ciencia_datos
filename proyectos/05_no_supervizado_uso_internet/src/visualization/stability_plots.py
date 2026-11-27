"""Gráfico de estabilidad frente a la semilla (una figura por familia).

Cada punto es un PAR de repeticiones; el rombo grande es la media de ese algoritmo. Cada algoritmo usa una forma
distinta además de un color (el color nunca es la única señal). Las líneas verticales marcan los umbrales
descriptivos `stability.low_agreement` y `stability.high_agreement`: no son criterios de calidad.
No lleva identificadores ni valores de filas.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from src.comparison.stability import MEASURE_TEXT, PRIMARY_MEASURE, StabilityResult
from src.visualization.clustering_plots import save_figure
from src.visualization.style import CATEGORICAL, INK, INK_SECONDARY, MARKERS, apply_style


def plot_stability(results: list[StabilityResult], family: str, title: str, path: Path, settings: dict) -> Path:
    """Puntos por par de repeticiones y media por algoritmo, en la medida principal de la familia."""
    apply_style()
    cfg = settings["stability"]
    measure = PRIMARY_MEASURE[family]
    usable = [r for r in results if r.family == family and not r.pairs.empty and measure in r.pairs.columns]
    if not usable:
        raise ValueError("No hay repeticiones comparables para dibujar.")
    fig, ax = plt.subplots(figsize=(7.4, 0.9 * len(usable) + 2.6))
    fig.subplots_adjust(left=0.3, bottom=0.34, top=0.86, right=0.97)
    labels = []
    for i, r in enumerate(usable):
        values = r.pairs[measure].dropna().to_numpy(dtype=float)
        color, marker = CATEGORICAL[i % len(CATEGORICAL)], MARKERS[i % len(MARKERS)]
        jitter = np.linspace(-0.12, 0.12, len(values)) if len(values) > 1 else np.zeros(1)
        ax.scatter(values, np.full(len(values), i) + jitter, s=34, color=color, marker=marker, alpha=0.7,
                   edgecolors="#fcfcfb", linewidths=0.5, zorder=3)
        if len(values):
            ax.scatter([values.mean()], [i], s=130, color=color, marker="D", edgecolors=INK, linewidths=1.0, zorder=4)
        labels.append(textwrap.fill(f"{r.display_name} ({len(r.seeds)} rep.)", 26))
    for value, text in ((cfg["low_agreement"], "baja"), (cfg["high_agreement"], "alta")):
        label = f"< {value:g}: baja" if text == "baja" else f"≥ {value:g}: alta"
        ax.axvline(value, color=INK_SECONDARY, linestyle="--", linewidth=0.9, zorder=1)
        ax.text(value, len(usable) - 0.5 + 0.12, label, ha="center", va="top", fontsize=8,
                color=INK_SECONDARY, bbox={"facecolor": "#fcfcfb", "edgecolor": "none", "pad": 1.0})
    ax.set_yticks(range(len(usable)), labels=labels)
    ax.set_ylim(len(usable) - 0.5 + 0.55, -0.5)
    ax.set_xlim(min(0.0, np.nanmin([r.pairs[measure].min() for r in usable]) - 0.05), 1.05)
    ax.set_xlabel(textwrap.fill(MEASURE_TEXT[measure], 70))
    ax.grid(axis="y", visible=False)
    ax.set_title(title)
    fig.text(0.01, 0.02, textwrap.fill(
        "Cada punto = un par de repeticiones con distinta semilla; rombo = media. Estabilidad no es calidad: solo mide "
        "cuánto cambia el resultado al cambiar la semilla. Las líneas son umbrales descriptivos.", 95),
        fontsize=8, color=INK_SECONDARY, ha="left", va="bottom")
    return save_figure(fig, path, settings)

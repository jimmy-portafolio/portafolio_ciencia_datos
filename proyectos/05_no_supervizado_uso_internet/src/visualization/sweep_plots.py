"""Gráficos de barridos de k y de n_components: una figura por algoritmo, un panel por medida.

Cada panel muestra UNA medida frente al valor barrido, con marcadores en cada punto. Se indica en el título del panel
qué significa un valor más alto o más bajo, y NO se marca ningún «mejor» punto (el barrido no elige). Las curvas de
algoritmos distintos nunca comparten eje. Sin identificadores ni valores de filas.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.comparison.sweeps import MEASURE_NOTE, SweepResult, measures_for
from src.visualization.clustering_plots import save_figure
from src.visualization.style import CATEGORICAL, INK, INK_SECONDARY, MARKERS, apply_style


def plot_sweep(sweep: SweepResult, path: Path, settings: dict) -> Path:
    apply_style()
    table = sweep.table[sweep.table["status"] == "ajustado"]
    panels = [(k, label) for k, label, _ in measures_for(sweep.family) if k in table.columns
              and pd.to_numeric(table[k], errors="coerce").notna().sum() >= 2]
    if not panels:
        raise ValueError("No hay medidas calculadas para al menos dos valores.")
    n = len(panels)
    cols = min(3, n)
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(4.3 * cols, 3.1 * rows + 1.3), squeeze=False)
    fig.subplots_adjust(wspace=0.35, hspace=0.95, top=0.88, bottom=0.2)
    x_label = "número de grupos (k)" if sweep.family == "clustering" else "número de componentes"
    for i, (key, label) in enumerate(panels):
        ax = axes[i // cols][i % cols]
        values = pd.to_numeric(table[key], errors="coerce")
        ax.plot(table["value"], values, color=CATEGORICAL[i % len(CATEGORICAL)], marker=MARKERS[i % len(MARKERS)],
                markersize=6, linewidth=1.6)
        ax.set_xticks(sorted(table["value"].astype(int).tolist()))
        ax.set_xlabel(x_label)
        ax.set_title(label, fontsize=10.5)
        ax.text(0.0, -0.3, textwrap.fill(MEASURE_NOTE[key], 42), transform=ax.transAxes, fontsize=7.6,
                color=INK_SECONDARY, va="top")
    for j in range(n, rows * cols):
        axes[j // cols][j % cols].axis("off")
    fig.suptitle(f"{sweep.display_name}: medidas al variar {sweep.parameter}", x=0.01, ha="left", fontsize=12, color=INK)
    fig.text(0.01, 0.0, "El barrido describe curvas; no elige un valor. Las medidas se contradicen a menudo y cada una "
                         "mide algo distinto.", fontsize=8, color=INK_SECONDARY, ha="left", va="bottom")
    return save_figure(fig, path, settings)

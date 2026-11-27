"""Gráficos de detección de anomalías. Cada función guarda un archivo y devuelve su ruta.

Gráficos disponibles
--------------------
  * distribución de las puntuaciones con el umbral (barras azules = normales, barras naranjas rayadas = marcadas),
  * puntuaciones ordenadas de la más anómala a la menos anómala, con el umbral,
  * dispersión 2D (proyección PCA de la matriz preparada) con las marcadas destacadas,
  * variables que más diferencian a las marcadas de las normales,
  * comparación entre detectores: cuántas filas marca cada uno y solapamiento (Jaccard) de los conjuntos marcados.

Reglas de lectura
-----------------
- El eje de puntuación es SIEMPRE el original de la biblioteca (más bajo = más anómalo): no se invierte ni se
  normaliza, y los gráficos lo avisan. No se dibujan puntuaciones de dos algoritmos en un mismo eje.
- Normales y marcadas se distinguen por color Y por forma/trama (el color nunca es la única señal).
- Los gráficos no incluyen identificadores ni valores de filas concretas.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.visualization.clustering_plots import save_figure
from src.visualization.projection import Projection2D
from src.visualization.style import CATEGORICAL, GRID, INK, INK_SECONDARY, apply_style

def _axis_note(ax, text: str | None, width: int = 95) -> None:
    """Nota explicativa como etiqueta inferior del eje: se coloca debajo de las marcas y nunca se superpone."""
    if text:
        ax.set_xlabel(ax.get_xlabel() + "\n\n" + textwrap.fill(text, width), fontsize=8.5, color=INK_SECONDARY, labelpad=8)


NORMAL_COLOR = CATEGORICAL[0]
ANOMALY_COLOR = CATEGORICAL[1]
DIRECTION_NOTE = "Puntuación original de la biblioteca (más baja = más anómala); no es comparable con la de otros algoritmos."


def plot_score_distribution(scores: np.ndarray, threshold: float, is_anomaly: np.ndarray, title: str, path: Path,
                            settings: dict, threshold_rule: str = "") -> Path:
    apply_style()
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    bins = np.histogram_bin_edges(scores, bins=min(40, max(10, int(np.sqrt(len(scores))) * 2)))
    n_norm, n_anom = int((~is_anomaly).sum()), int(is_anomaly.sum())
    ax.hist(scores[~is_anomaly], bins=bins, color=NORMAL_COLOR, edgecolor="#fcfcfb", linewidth=0.5,
            label=f"normales ({n_norm})")
    if n_anom:
        ax.hist(scores[is_anomaly], bins=bins, color=ANOMALY_COLOR, edgecolor="#fcfcfb", linewidth=0.5, hatch="///",
                label=f"marcadas como anómalas ({n_anom})")
    ax.axvline(threshold, color=INK, linestyle="--", linewidth=1.2, label=f"umbral del modelo ({threshold:.4g})")
    ax.set_xlabel("Puntuación original (← más anómala)")
    ax.set_ylabel("Observaciones")
    ax.set_title(title)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9)
    ax.grid(axis="x", visible=False)
    _axis_note(ax, " ".join(t for t in (DIRECTION_NOTE, threshold_rule) if t))
    return save_figure(fig, path, settings)


def plot_ranked_scores(scores: np.ndarray, threshold: float, title: str, path: Path, settings: dict) -> Path:
    apply_style()
    order = np.sort(scores)
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    x = np.arange(1, len(order) + 1)
    below = order < threshold
    ax.plot(x, order, color=NORMAL_COLOR, linewidth=1.6)
    if below.any():
        ax.scatter(x[below], order[below], s=22, color=ANOMALY_COLOR, marker="X", zorder=4,
                   label=f"marcadas ({int(below.sum())})")
    ax.axhline(threshold, color=INK, linestyle="--", linewidth=1.2, label=f"umbral ({threshold:.4g})")
    ax.set_xlabel("Posición (1 = la más anómala)")
    ax.set_ylabel("Puntuación original")
    ax.set_title(title)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9)
    ax.grid(axis="x", visible=False)
    _axis_note(ax, DIRECTION_NOTE + " Un salto brusco al inicio indica pocas filas claramente separadas del resto.")
    return save_figure(fig, path, settings)


def plot_scatter(proj: Projection2D, is_anomaly: np.ndarray, title: str, path: Path, settings: dict) -> Path:
    apply_style()
    flag = is_anomaly[proj.index]
    fig, ax = plt.subplots(figsize=(7, 5.4))
    ax.scatter(proj.coords[~flag, 0], proj.coords[~flag, 1], s=22, alpha=0.65, c=NORMAL_COLOR, marker="o",
               linewidths=0.4, edgecolors="#fcfcfb", label=f"normales ({int((~flag).sum())})")
    if flag.any():
        ax.scatter(proj.coords[flag, 0], proj.coords[flag, 1], s=64, c=ANOMALY_COLOR, marker="X", linewidths=0.8,
                   edgecolors=INK, zorder=5, label=f"marcadas como anómalas ({int(flag.sum())})")
    exp = proj.explained
    ax.set_xlabel("Componente 1" + (f" ({100 * exp[0]:.0f}% de la varianza)" if exp else ""))
    ax.set_ylabel("Componente 2" + (f" ({100 * exp[1]:.0f}% de la varianza)" if exp else ""))
    ax.set_title(title)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9)
    note = (f"Proyección: {proj.method} de la matriz preparada (si no está escalada, la variable de mayor escala domina). "
            "Solo para dibujar: el detector usó el espacio completo, así que una anomalía puede no verse separada en 2 dimensiones.")
    if proj.sampled:
        note += f" Se dibuja una muestra de {len(proj.index)} de {proj.n_total} observaciones."
    _axis_note(ax, note, width=80)
    return save_figure(fig, path, settings)


def plot_top_variables(differences: pd.DataFrame, title: str, path: Path, settings: dict, top_n: int = 5) -> Path:
    """Dos paneles (numéricas: |d|; categóricas/ordinales: V de Cramér) porque sus escalas no son comparables."""
    apply_style()
    panels = [("numérica", "|d| = diferencia estandarizada", "Numéricas"),
              ("categórica/ordinal", "V de Cramér", "Categóricas y ordinales")]
    available = [(t, x, name) for t, x, name in panels if not differences[differences.tipo == t].dropna(subset=["efecto"]).empty]
    if not available:
        raise ValueError("No hay variables con diferencias calculables.")
    fig, axes = plt.subplots(1, len(available), figsize=(5.6 * len(available), 0.55 * top_n + 2.8), squeeze=False)
    fig.subplots_adjust(wspace=0.75, top=0.82, bottom=0.3)
    for ax, (kind, xlabel, name) in zip(axes[0], available):
        part = differences[differences.tipo == kind].dropna(subset=["efecto"]).sort_values("efecto", ascending=False).head(top_n)
        part = part.iloc[::-1]
        bars = ax.barh(part["variable"], part["efecto"], color=ANOMALY_COLOR, height=0.55)
        for bar, value in zip(bars, part["efecto"]):
            ax.annotate(f"{value:.2f}", (bar.get_width(), bar.get_y() + bar.get_height() / 2), xytext=(3, 0),
                        textcoords="offset points", va="center", fontsize=9, color=INK_SECONDARY)
        ax.set_xlabel(xlabel)
        ax.set_title(name)
        ax.grid(axis="y", visible=False)
        ax.margins(x=0.25)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    fig.text(0.01, 0.02, "Descriptivo: diferencia entre marcadas y normales, no causa. Las dos escalas no son comparables entre sí.",
             fontsize=8.5, color=INK_SECONDARY, ha="left", va="bottom")
    return save_figure(fig, path, settings)


# --------------------------------------------------------------------------------- comparación entre detectores
def plot_flag_counts(summary: pd.DataFrame, title: str, path: Path, settings: dict) -> Path:
    """Barras con el número de filas marcadas por cada detector (no compara puntuaciones)."""
    apply_style()
    fig, ax = plt.subplots(figsize=(max(5.5, 1.3 * len(summary) + 2), 4.2))
    names = list(summary["display_name"])
    bars = ax.bar(names, summary["n_anomalies"], color=ANOMALY_COLOR, width=0.55)
    for bar, n, pct in zip(bars, summary["n_anomalies"], summary["anomaly_pct"]):
        ax.annotate(f"{int(n)}\n({pct:.1f} %)", (bar.get_x() + bar.get_width() / 2, bar.get_height()), ha="center",
                    va="bottom", fontsize=9, color=INK_SECONDARY, xytext=(0, 2), textcoords="offset points")
    ax.set_ylabel("Observaciones marcadas")
    ax.set_title(title)
    ax.grid(axis="x", visible=False)
    ax.margins(y=0.2)
    ax.set_xticks(range(len(names)), labels=[textwrap.fill(n, 14) for n in names])
    _axis_note(ax, "El número marcado depende sobre todo de contamination/nu: no indica cuál detector es mejor.", width=70)
    return save_figure(fig, path, settings)


def plot_agreement_heatmap(matrix: pd.DataFrame, title: str, path: Path, settings: dict,
                           measure: str = "Jaccard de los conjuntos marcados") -> Path:
    apply_style()
    n = len(matrix)
    fig, ax = plt.subplots(figsize=(1.3 * n + 3.2, 1.1 * n + 2.4))
    values = matrix.to_numpy(dtype="float64")
    image = ax.imshow(values, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(n), labels=[textwrap.fill(c, 14) for c in matrix.columns])
    ax.set_yticks(range(n), labels=[textwrap.fill(c, 18) for c in matrix.index])
    ax.grid(False)
    for i in range(n):
        for j in range(n):
            v = values[i, j]
            ax.text(j, i, "—" if np.isnan(v) else f"{v:.2f}", ha="center", va="center", fontsize=10,
                    color="#fcfcfb" if (not np.isnan(v) and v > 0.55) else INK)
    ax.set_title(title)
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04, label=measure)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    _axis_note(ax, "0 = nada en común; 1 = mismo conjunto. Coincidir no prueba que las filas sean anomalías reales.", width=60)
    return save_figure(fig, path, settings)

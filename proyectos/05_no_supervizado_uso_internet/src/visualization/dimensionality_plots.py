"""Gráficos de reducción de dimensionalidad. Cada función guarda un archivo y devuelve su ruta.

Gráficos disponibles:
  * varianza explicada por componente y acumulada (PCA, TruncatedSVD), con el espectro completo de la matriz
    preparada como diagnóstico cuando se conoce,
  * representación en 2D (y en 3D o en pares de dimensiones si hay 3 o más), coloreada por una variable del
    dataset si se pidió (``visualization.color_embedding_by``),
  * pesos (cargas) por componente de los métodos lineales,
  * conservación de vecindad frente a k (trustworthiness, continuidad, conservación de k vecinos),
  * cuadrícula de representaciones lado a lado para comparar métodos.

Reglas de lectura que se escriben en cada gráfico donde importan:
  * t-SNE y UMAP: las distancias globales y el tamaño de los grupos del dibujo no son fiables.
  * Los ejes de t-SNE y UMAP no tienen significado propio.
  * Colorear por una variable es solo para LEER el dibujo: no interviene en el ajuste.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.visualization.clustering_plots import _footnote, save_figure
from src.visualization.projection import sample_indices
from src.visualization.style import CATEGORICAL, INK, INK_SECONDARY, OVERFLOW, apply_style

LOCAL_ONLY_NOTE = ("Dibujo para ver vecindad LOCAL: las distancias entre grupos lejanos y el tamaño o la densidad de los "
                   "grupos no equivalen a los del espacio original. Los ejes no tienen significado propio.")
MAX_LEGEND_CATEGORIES = 8


@dataclass
class Coloring:
    """Cómo colorear un dibujo: ``kind`` es 'none', 'categorical' o 'numeric'."""

    kind: str = "none"
    label: str = ""
    values: np.ndarray | None = None
    note: str | None = None


def make_coloring(df: pd.DataFrame, column: str | None, numeric_columns: list[str]) -> Coloring:
    """Crea la especificación de color a partir de una columna del dataset limpio (o ninguna)."""
    if not column:
        return Coloring()
    if column not in df.columns:
        return Coloring(note=f"La columna '{column}' (visualization.color_embedding_by) no existe: se dibuja sin color.")
    if column in numeric_columns:
        return Coloring("numeric", column, pd.to_numeric(df[column], errors="coerce").to_numpy(dtype="float64"))
    return Coloring("categorical", column, df[column].astype(str).to_numpy())


def _categorical_colors(values: np.ndarray) -> tuple[dict[str, str], str | None]:
    """Un color por categoría, en orden alfabético (el color sigue a la categoría, no a su frecuencia)."""
    cats = sorted(set(values.tolist()))
    mapping = {c: (CATEGORICAL[i] if i < len(CATEGORICAL) else OVERFLOW) for i, c in enumerate(cats)}
    note = (f"Hay {len(cats)} categorías: a partir de la {MAX_LEGEND_CATEGORIES + 1}ª se dibujan en gris oscuro y no "
            "se distinguen entre sí.") if len(cats) > len(CATEGORICAL) else None
    return mapping, note


def _draw_points(ax, xy: np.ndarray, coloring: Coloring, idx: np.ndarray, legend: bool = True):
    """Dibuja puntos 2D y devuelve (mappable para barra de color | None, nota)."""
    note = None
    mappable = None
    if coloring.kind == "categorical":
        vals = coloring.values[idx]
        mapping, note = _categorical_colors(coloring.values)
        for cat in sorted(set(vals.tolist())):
            m = vals == cat
            ax.scatter(xy[m, 0], xy[m, 1], s=24, alpha=0.8, linewidths=0.4, edgecolors="#fcfcfb", c=mapping[cat],
                       label=f"{cat} ({int(m.sum())})")
        if legend:
            ax.legend(title=coloring.label, loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=8, title_fontsize=9)
    elif coloring.kind == "numeric":
        mappable = ax.scatter(xy[:, 0], xy[:, 1], s=24, alpha=0.85, c=coloring.values[idx], cmap="Blues",
                              linewidths=0.4, edgecolors="#898781")
    else:
        ax.scatter(xy[:, 0], xy[:, 1], s=24, alpha=0.8, c=CATEGORICAL[0], linewidths=0.4, edgecolors="#fcfcfb")
    return mappable, note


# --------------------------------------------------------------------------------------------
def plot_variance(component_rows: list[dict], title: str, path: Path, settings: dict,
                  diagnostic: dict | None = None, footnote: str | None = None) -> Path:
    """Barras de varianza explicada por componente + línea acumulada (y espectro completo como diagnóstico)."""
    apply_style()
    comp = pd.DataFrame(component_rows)
    fig, ax = plt.subplots(figsize=(max(5.5, 0.55 * len(comp) + 4), 4.2))
    x = comp["component"].to_numpy()
    ax.bar(x, comp["explained_variance_ratio"], color=CATEGORICAL[0], width=0.6, label="por componente")
    ax.plot(x, comp["cumulative_ratio"], color=CATEGORICAL[1], marker="o", markersize=5, linewidth=2,
            label="acumulada")
    for xi, v in zip(x, comp["cumulative_ratio"]):
        ax.annotate(f"{v:.0%}", (xi, v), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8,
                    color=INK_SECONDARY)
    if diagnostic is not None and diagnostic["n_shown"] > len(comp):
        xs = np.arange(1, diagnostic["n_shown"] + 1)
        ax.plot(xs, diagnostic["ratio"], color="#898781", linestyle=":", linewidth=1.5, marker=".",
                label="espectro completo (diagnóstico)")
        ax.set_xlim(0.4, diagnostic["n_shown"] + 0.6)
    ax.set_xticks(x if len(x) <= 20 else np.linspace(1, x.max(), 10, dtype=int))
    ax.set_xlabel("Componente")
    ax.set_ylabel("Proporción de la varianza")
    ax.set_ylim(0, 1.08)
    ax.set_title(title)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="center right", fontsize=9)
    _footnote(fig, footnote)
    return save_figure(fig, path, settings)


def plot_embedding(embedding: np.ndarray, coloring: Coloring, title: str, path: Path, settings: dict,
                   dims: tuple[int, int] = (0, 1), local_only: bool = False, extra_note: str | None = None) -> Path:
    """Dispersión 2D de dos dimensiones de la representación."""
    apply_style()
    n = embedding.shape[0]
    idx = sample_indices(n, settings["visualization"]["max_points_scatter"], settings["run"]["random_seed"])
    xy = embedding[idx][:, list(dims)]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    mappable, note = _draw_points(ax, xy, coloring, idx)
    if mappable is not None:
        fig.colorbar(mappable, ax=ax, fraction=0.046, pad=0.04, label=coloring.label)
    ax.set_xlabel(f"Dimensión {dims[0] + 1}")
    ax.set_ylabel(f"Dimensión {dims[1] + 1}")
    ax.set_title(title)
    notes = []
    if local_only:
        notes.append(LOCAL_ONLY_NOTE)
    if coloring.kind != "none":
        notes.append(f"El color ({coloring.label}) solo ayuda a leer el dibujo: no se usó para ajustar el método.")
    if len(idx) < n:
        notes.append(f"Se dibuja una muestra de {len(idx)} de {n} observaciones.")
    for t in (note, coloring.note, extra_note):
        if t:
            notes.append(t)
    _footnote(fig, "\n".join(notes))
    return save_figure(fig, path, settings)


def plot_embedding_3d(embedding: np.ndarray, coloring: Coloring, title: str, path: Path, settings: dict,
                      local_only: bool = False) -> Path:
    """Dispersión 3D estática de las tres primeras dimensiones (apoyo: la lectura fiable es la de los pares 2D)."""
    apply_style()
    n = embedding.shape[0]
    idx = sample_indices(n, settings["visualization"]["max_points_scatter"], settings["run"]["random_seed"])
    pts = embedding[idx][:, :3]
    fig = plt.figure(figsize=(7.5, 6))
    ax = fig.add_subplot(111, projection="3d")
    ax.grid(True)
    if coloring.kind == "categorical":
        mapping, _ = _categorical_colors(coloring.values)
        vals = coloring.values[idx]
        for cat in sorted(set(vals.tolist())):
            m = vals == cat
            ax.scatter(pts[m, 0], pts[m, 1], pts[m, 2], s=18, alpha=0.8, c=mapping[cat], label=f"{cat} ({int(m.sum())})")
        ax.legend(title=coloring.label, loc="upper left", bbox_to_anchor=(1.02, 1), fontsize=8, title_fontsize=9)
    elif coloring.kind == "numeric":
        sc = ax.scatter(pts[:, 0], pts[:, 1], pts[:, 2], s=18, alpha=0.85, c=coloring.values[idx], cmap="Blues")
        fig.colorbar(sc, ax=ax, fraction=0.04, pad=0.1, label=coloring.label)
    else:
        ax.scatter(pts[:, 0], pts[:, 1], pts[:, 2], s=18, alpha=0.8, c=CATEGORICAL[0])
    ax.set_xlabel("Dimensión 1")
    ax.set_ylabel("Dimensión 2")
    ax.set_zlabel("Dimensión 3")
    ax.set_title(title, loc="left")
    notes = ["Vista 3D estática: la perspectiva puede engañar; contrasta con los gráficos 2D por pares."]
    if local_only:
        notes.append(LOCAL_ONLY_NOTE)
    _footnote(fig, "\n".join(notes))
    return save_figure(fig, path, settings)


def plot_embedding_pairs(embedding: np.ndarray, coloring: Coloring, title: str, path: Path, settings: dict,
                         local_only: bool = False) -> Path:
    """Paneles 2D de los pares de las tres primeras dimensiones (1-2, 1-3, 2-3)."""
    apply_style()
    n = embedding.shape[0]
    idx = sample_indices(n, settings["visualization"]["max_points_scatter"], settings["run"]["random_seed"])
    pairs = [(0, 1), (0, 2), (1, 2)]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    mappable, note = None, None
    for ax, (a, b) in zip(axes, pairs):
        mappable, note = _draw_points(ax, embedding[idx][:, [a, b]], coloring, idx, legend=False)
        ax.set_xlabel(f"Dimensión {a + 1}")
        ax.set_ylabel(f"Dimensión {b + 1}")
    if coloring.kind == "categorical":
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, title=coloring.label, loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=8)
    elif mappable is not None:
        fig.colorbar(mappable, ax=list(axes), fraction=0.02, pad=0.02, label=coloring.label)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    notes = []
    if local_only:
        notes.append(LOCAL_ONLY_NOTE)
    if note:
        notes.append(note)
    _footnote(fig, "\n".join(notes))
    return save_figure(fig, path, settings)


def plot_loadings(loadings: pd.DataFrame, title: str, path: Path, settings: dict, top_n: int,
                  nonnegative: bool) -> Path:
    """Pesos de las columnas preparadas con mayor valor absoluto, un panel por componente."""
    apply_style()
    comps = sorted(loadings["component"].unique())[:4]
    fig, axes = plt.subplots(1, len(comps), figsize=(4.6 * len(comps), 0.45 * top_n + 2.2), squeeze=False)
    for ax, c in zip(axes[0], comps):
        part = loadings[loadings.component == c]
        part = part.reindex(part["loading"].abs().sort_values(ascending=False).index).head(top_n).iloc[::-1]
        colors = [CATEGORICAL[0] if v >= 0 else CATEGORICAL[1] for v in part["loading"]]
        ax.barh(part["feature"], part["loading"], color=colors, height=0.6)
        for y, v in enumerate(part["loading"]):
            ax.annotate(f"{v:+.2f}", (v, y), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                        ha="left" if v >= 0 else "right", va="center", fontsize=8, color=INK_SECONDARY)
        ax.axvline(0, color="#898781", linewidth=0.8)
        ax.set_title(f"Componente {c}")
        ax.grid(axis="y", visible=False)
        ax.margins(x=0.25)
        ax.set_xlabel("Peso")
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    note = ("Todos los pesos son ≥ 0 (NMF): cada componente es una suma de partes." if nonnegative else
            "Azul: peso positivo; naranja: negativo. El signo global de un componente es arbitrario; importa el sentido "
            "relativo entre variables.")
    _footnote(fig, note + " Pesos sobre la matriz preparada (escalada).")
    return save_figure(fig, path, settings)


def plot_neighborhood_curve(curves: pd.DataFrame, title: str, path: Path, settings: dict) -> Path:
    """Conservación de vecindad frente a k, un panel por medida y una línea por método."""
    apply_style()
    measures = [("trustworthiness", "Trustworthiness"), ("continuity", "Continuidad"),
                ("knn_preservation", "Conservación de k vecinos")]
    algs = list(dict.fromkeys(curves["algorithm"]))
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    markers = ["o", "s", "^", "D", "v"]
    for ax, (key, name) in zip(axes, measures):
        for i, alg in enumerate(algs):
            part = curves[curves.algorithm == alg].sort_values("k")
            ax.plot(part["k"], part[key], color=CATEGORICAL[i % len(CATEGORICAL)], marker=markers[i % len(markers)],
                    markersize=5, linewidth=2, label=alg)
        ax.set_xlabel("k (vecinos)")
        ax.set_title(name)
        ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("Valor (1 = vecindad conservada)")
    axes[-1].legend(loc="lower right", fontsize=9)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    _footnote(fig, "Mide estructura LOCAL. Una línea alta no significa que el método sea 'mejor' para tu objetivo: "
                   "los métodos no son comparables con una sola medida.")
    return save_figure(fig, path, settings)


def plot_embeddings_grid(embeddings: dict[str, np.ndarray], coloring: Coloring, title: str, path: Path,
                         settings: dict, local_only: set[str] | None = None) -> Path:
    """Representaciones 2D (dimensiones 1 y 2) de varios métodos lado a lado, con el mismo coloreado."""
    apply_style()
    names = list(embeddings)
    cols = min(3, len(names))
    rows = int(np.ceil(len(names) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(4.8 * cols + 1.5, 4.2 * rows), squeeze=False)
    n = len(next(iter(embeddings.values())))
    idx = sample_indices(n, settings["visualization"]["max_points_scatter"], settings["run"]["random_seed"])
    mappable = None
    for ax, name in zip(axes.ravel(), names):
        mp, _ = _draw_points(ax, embeddings[name][idx][:, :2], coloring, idx, legend=False)
        mappable = mp or mappable
        ax.set_title(name + (" *" if local_only and name in local_only else ""))
        ax.set_xlabel("Dimensión 1")
        ax.set_ylabel("Dimensión 2")
    for ax in axes.ravel()[len(names):]:
        ax.axis("off")
    if coloring.kind == "categorical":
        handles, labels = axes[0, 0].get_legend_handles_labels()
        if not handles:                                   # sin leyenda en los paneles: se construye una global
            mapping, _ = _categorical_colors(coloring.values)
            handles = [plt.Line2D([], [], marker="o", linestyle="", color=c) for c in mapping.values()]
            labels = list(mapping)
        fig.legend(handles, labels, title=coloring.label, loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=8)
    elif mappable is not None:
        fig.colorbar(mappable, ax=axes.ravel().tolist(), fraction=0.02, pad=0.02, label=coloring.label)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    notes = ["Los ejes de cada panel NO son comparables entre métodos (cada uno define sus propias dimensiones)."]
    if local_only:
        notes.append("* " + LOCAL_ONLY_NOTE)
    _footnote(fig, "\n".join(notes))
    return save_figure(fig, path, settings)


def plot_overlap_heatmap(overlap: pd.DataFrame, k: int, title: str, path: Path, settings: dict) -> Path:
    """Solapamiento de vecindades entre representaciones (secuencial de un solo tono; el valor va en cada celda)."""
    apply_style()
    n = len(overlap)
    fig, ax = plt.subplots(figsize=(max(4.5, 0.9 * n + 2.5), max(4, 0.8 * n + 2)))
    data = overlap.to_numpy(dtype="float64")
    im = ax.imshow(np.nan_to_num(data, nan=0.0), cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(n), overlap.columns, rotation=40, ha="right")
    ax.set_yticks(range(n), overlap.index)
    ax.grid(False)
    for i in range(n):
        for j in range(n):
            v = data[i, j]
            ax.text(j, i, "—" if np.isnan(v) else f"{v:.2f}", ha="center", va="center", fontsize=9,
                    color="#ffffff" if (not np.isnan(v) and v > 0.55) else "#0b0b0b")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label=f"vecinos compartidos (k={k})")
    ax.set_title(title)
    _footnote(fig, "1 = mismas vecindades en las dos representaciones. Los ejes de métodos distintos no son "
                   "comparables; la estructura de vecinos sí.")
    return save_figure(fig, path, settings)

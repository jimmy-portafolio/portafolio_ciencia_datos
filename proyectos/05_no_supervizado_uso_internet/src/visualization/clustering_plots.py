"""Gráficos de clustering. Cada función guarda un archivo y devuelve su ruta.

Gráficos disponibles (los que aplican a cada algoritmo):
  * tamaños de grupo (con cantidad y porcentaje; el ruido en gris),
  * dispersión 2D con la proyección PCA/PCoA (con el centro de cada grupo),
  * dendrograma truncado (jerárquico),
  * distancia al k-ésimo vecino ordenada (ayuda para elegir `eps` en DBSCAN),
  * distribución de las variables más diferenciadoras por grupo (cajas y barras apiladas).

Todos usan los valores ORIGINALES del dataset limpio, salvo la dispersión y la k-distancia, que usan el
espacio del algoritmo (y lo indican en el gráfico).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import dendrogram
from sklearn.neighbors import NearestNeighbors

from src.algorithms.base import NOISE_LABEL
from src.interpretation.cluster_profiles import ClusterProfile
from src.visualization.projection import Projection2D, sample_indices
from src.visualization.style import (
    INK_SECONDARY, NOISE, apply_style, color_of, group_name, marker_of, overflow_note)


def figure_path(directory: Path, stem: str, settings: dict) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{stem}.{settings['visualization']['image_format']}"


def save_figure(fig, path: Path, settings: dict) -> Path:
    fig.savefig(path, dpi=settings["visualization"]["dpi"], bbox_inches="tight")
    plt.close(fig)
    return path


def _footnote(fig, text: str | None) -> None:
    if text:
        fig.text(0.01, -0.02, text, fontsize=8, color=INK_SECONDARY, ha="left", va="top", wrap=True)


# --------------------------------------------------------------------------
def plot_cluster_sizes(sizes: pd.DataFrame, title: str, path: Path, settings: dict) -> Path:
    apply_style()
    fig, ax = plt.subplots(figsize=(max(5, 0.9 * len(sizes) + 2), 4))
    ids = [NOISE_LABEL if g == "ruido" else int(g) for g in sizes["grupo"]]
    bars = ax.bar([group_name(g) for g in ids], sizes["n"], color=[color_of(g) for g in ids], width=0.6)
    for bar, n, pct in zip(bars, sizes["n"], sizes["porcentaje"]):
        ax.annotate(f"{n}\n({pct:.1f}%)", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    ha="center", va="bottom", fontsize=9, color=INK_SECONDARY, xytext=(0, 2), textcoords="offset points")
    ax.set_ylabel("Observaciones")
    ax.set_title(title)
    ax.grid(axis="x", visible=False)
    ax.margins(y=0.18)
    _footnote(fig, overflow_note(ids))
    return save_figure(fig, path, settings)


def plot_scatter(proj: Projection2D, labels: np.ndarray, title: str, path: Path, settings: dict,
                 space_description: str = "") -> Path:
    apply_style()
    lab = labels[proj.index]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    groups = sorted(set(lab.tolist()), key=lambda g: (g == NOISE_LABEL, g))
    for g in groups:
        m = lab == g
        kw = dict(s=26, alpha=0.8, linewidths=0.4, edgecolors="#fcfcfb") if g != NOISE_LABEL else dict(s=22, alpha=0.7)
        ax.scatter(proj.coords[m, 0], proj.coords[m, 1], c=color_of(g), marker=marker_of(g),
                   label=f"{group_name(g)} ({int(m.sum())})", **kw)
        if g != NOISE_LABEL and m.any():
            cx, cy = proj.coords[m, 0].mean(), proj.coords[m, 1].mean()
            ax.scatter([cx], [cy], marker="*", s=220, c=color_of(g), edgecolors="#0b0b0b", linewidths=1.0, zorder=5)
    exp = proj.explained
    xl = "Componente 1" + (f" ({100 * exp[0]:.0f}% de la varianza)" if exp else "")
    yl = "Componente 2" + (f" ({100 * exp[1]:.0f}% de la varianza)" if exp else "")
    ax.set_xlabel(xl)
    ax.set_ylabel(yl)
    ax.set_title(title)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9)
    notes = [f"Proyección: {proj.method}. Solo para dibujar: los grupos se formaron en el espacio completo.",
             "La estrella (★) marca el centro de cada grupo en esta proyección."]
    if proj.sampled:
        notes.append(f"Se dibuja una muestra de {len(proj.index)} de {proj.n_total} observaciones.")
    if space_description:
        notes.append(f"Espacio del algoritmo: {space_description}.")
    over = overflow_note(groups)
    if over:
        notes.append(over)
    _footnote(fig, "\n".join(notes))
    return save_figure(fig, path, settings)


def plot_dendrogram(z: np.ndarray, n_clusters: int | None, title: str, path: Path, settings: dict,
                    max_leaves: int = 30) -> Path:
    apply_style()
    fig, ax = plt.subplots(figsize=(9, 4.8))
    n_obs = z.shape[0] + 1
    truncated = n_obs > max_leaves
    kwargs = dict(truncate_mode="lastp", p=max_leaves, show_leaf_counts=True) if truncated else {}
    dendrogram(z, ax=ax, color_threshold=0, above_threshold_color="#2a78d6", no_labels=not truncated, **kwargs)
    if n_clusters and 1 < n_clusters < n_obs:
        cut = (z[-n_clusters, 2] + z[-n_clusters + 1, 2]) / 2
        ax.axhline(cut, color="#eb6834", linewidth=1.4, linestyle="--", label=f"corte en {n_clusters} grupos")
        ax.legend(loc="upper right", fontsize=9)
    ax.set_ylabel("Distancia de unión")
    ax.set_xlabel("Observaciones" + (" (hojas agrupadas: el número entre paréntesis es su tamaño; sin paréntesis = una observación)" if truncated else ""))
    ax.set_title(title)
    ax.grid(axis="x", visible=False)
    return save_figure(fig, path, settings)


def plot_k_distance(data, k: int, metric: str, eps: float | None, title: str, path: Path, settings: dict,
                    seed: int, max_points: int = 20000) -> Path:
    """Distancia de cada observación a su k-ésimo vecino, ordenada de menor a mayor.

    Un "codo" marca una distancia por encima de la cual los puntos empiezan a ser aislados:
    valor orientativo para `eps`. Es una guía, no una regla.
    """
    apply_style()
    n = data.shape[0]
    idx = sample_indices(n, max_points, seed)
    sub = data[idx]
    k_eff = min(k, len(idx) - 1)
    if k_eff < 1:
        raise ValueError("Muy pocas observaciones para la gráfica de k-distancia.")
    nn = NearestNeighbors(n_neighbors=k_eff + 1, metric=metric).fit(sub)
    dist, _ = nn.kneighbors(sub)
    kd = np.sort(dist[:, -1])
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(np.arange(len(kd)), kd, color="#2a78d6", linewidth=2)
    if eps is not None:
        ax.axhline(eps, color="#eb6834", linestyle="--", linewidth=1.4, label=f"eps actual = {eps:g}")
        ax.legend(fontsize=9)
    ax.set_xlabel("Observaciones ordenadas por distancia")
    ax.set_ylabel(f"Distancia al vecino número {k_eff}")
    ax.set_title(title)
    notes = [f"Distancia: {metric}, en la matriz preparada. El vecino cuenta sin la propia observación."]
    if len(idx) < n:
        notes.append(f"Se usó una muestra de {len(idx)} de {n} observaciones.")
    _footnote(fig, "\n".join(notes))
    return save_figure(fig, path, settings)


def plot_variable_distributions(df: pd.DataFrame, labels: np.ndarray, profile: ClusterProfile, title: str,
                                path: Path, settings: dict, top_n: int) -> Path | None:
    """Una gráfica por variable: cajas (numéricas) o barras apiladas de proporción (categóricas/ordinales)."""
    top = profile.differentiation.head(top_n)
    if top.empty:
        return None
    apply_style()
    groups = sorted(set(labels.tolist()), key=lambda g: (g == NOISE_LABEL, g))
    ncols = min(2, len(top))
    nrows = int(np.ceil(len(top) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(6.2 * ncols, 3.8 * nrows), squeeze=False)
    for ax, (_, d) in zip(axes.ravel(), top.iterrows()):
        var = d["variable"]
        if d["tipo"] == "numérica":
            data = [df[var].to_numpy(dtype="float64", na_value=np.nan)[labels == g] for g in groups]
            bp = ax.boxplot(data, patch_artist=True, widths=0.55, medianprops=dict(color="#0b0b0b", linewidth=1.5),
                            flierprops=dict(marker="o", markersize=3, markerfacecolor=NOISE, alpha=0.5, markeredgecolor="none"))
            for patch, g in zip(bp["boxes"], groups):
                patch.set_facecolor(color_of(g))
                patch.set_alpha(0.85)
                patch.set_edgecolor("#52514e")
            ax.set_xticks(range(1, len(groups) + 1), [group_name(g) for g in groups], rotation=30 if len(groups) > 4 else 0)
            ax.set_ylabel(var)
            ax.set_title(f"{var} — η² = {d['valor']:.2f}")
            ax.grid(axis="x", visible=False)
        else:
            cat = profile.categorical[profile.categorical.variable == var]
            cats = list(dict.fromkeys(cat["categoria"]))
            max_cat = settings["interpretation"]["max_categories_listed"]
            if len(cats) > max_cat:
                keep = cat.groupby("categoria")["n"].sum().sort_values(ascending=False).head(max_cat).index
                cats = [c for c in cats if c in set(keep)]
            shades = plt.get_cmap("Blues")(np.linspace(0.25, 0.9, max(len(cats), 2)))
            bottom = np.zeros(len(groups))
            for ci, c in enumerate(cats):
                vals = np.array([cat[(cat.grupo == ("ruido" if g == NOISE_LABEL else str(g))) & (cat.categoria == c)]
                                 ["proporcion"].sum() for g in groups])
                ax.bar(range(len(groups)), vals, bottom=bottom, color=shades[ci], edgecolor="#fcfcfb", linewidth=1.2,
                       label=str(c), width=0.6)
                bottom += vals
            ax.set_xticks(range(len(groups)), [group_name(g) for g in groups], rotation=30 if len(groups) > 4 else 0)
            ax.set_ylabel("Proporción dentro del grupo")
            ax.set_ylim(0, 1.02)
            ax.set_title(f"{var} — V de Cramér = {d['valor']:.2f}")
            ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=8, title="categoría", title_fontsize=8)
            ax.grid(axis="x", visible=False)
    for ax in axes.ravel()[len(top):]:
        ax.set_visible(False)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12)
    fig.tight_layout()
    return save_figure(fig, path, settings)


def plot_ari_heatmap(ari: pd.DataFrame, title: str, path: Path, settings: dict) -> Path:
    """Matriz de concordancia ARI entre algoritmos (secuencial de un solo tono; el valor va escrito en cada celda)."""
    apply_style()
    n = len(ari)
    fig, ax = plt.subplots(figsize=(max(4.5, 0.9 * n + 2.5), max(4, 0.8 * n + 2)))
    data = ari.to_numpy(dtype="float64")
    im = ax.imshow(np.nan_to_num(data, nan=0.0), cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(n), ari.columns, rotation=40, ha="right")
    ax.set_yticks(range(n), ari.index)
    ax.grid(False)
    for i in range(n):
        for j in range(n):
            v = data[i, j]
            txt = "—" if np.isnan(v) else f"{v:.2f}"
            ax.text(j, i, txt, ha="center", va="center", fontsize=9,
                    color="#ffffff" if (not np.isnan(v) and v > 0.55) else "#0b0b0b")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="ARI")
    ax.set_title(title)
    _footnote(fig, "ARI=1: misma partición. Sin ruido. «—»: no calculable (pocas observaciones comunes).")
    return save_figure(fig, path, settings)

"""Gráficos PNG del diagnóstico (matplotlib, sin ventanas).

Reglas de diseño: un solo color de datos (azul), un color de resalte (naranja),
rejilla discreta, sin leyendas innecesarias (cada gráfico lleva su título) y
nombres de columna tal como están en el dataset. Los gráficos muestran
distribuciones y conteos; no se imprimen valores individuales de filas.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from preproc.detection import roles as R
from preproc.detection.type_detector import normalize_name
from preproc.profiling.diagnostics import (
    IQR_FACTOR,
    Diagnostics,
    _FREQ_CODES,
    _to_float,
)

logger = logging.getLogger(__name__)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SOFT = "#52514e"
GRID = "#e4e3df"
BLUE = "#2a78d6"
MUTED = "#a7a6a0"
ORANGE = "#eb6834"


def _pyplot():
    import matplotlib

    matplotlib.use("Agg", force=True)  # sin ventanas: solo guarda archivos
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID, "axes.labelcolor": INK_SOFT, "xtick.color": INK_SOFT, "ytick.color": INK_SOFT,
        "text.color": INK, "axes.titlecolor": INK, "axes.titleweight": "bold", "axes.titlesize": 11,
        "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "font.size": 9,
    })
    return plt


class _Namer:
    """Nombres de archivo seguros y sin repetir (el nombre de columna puede traer espacios o tildes)."""

    def __init__(self) -> None:
        self.used: set[str] = set()

    def __call__(self, prefix: str, column: str) -> str:
        base = re.sub(r"[^a-z0-9_]+", "_", normalize_name(column))[:60] or "columna"
        name, i = f"{prefix}_{base}.png", 2
        while name in self.used:
            name, i = f"{prefix}_{base}_{i}.png", i + 1
        self.used.add(name)
        return name


def _save(fig, path: Path, dpi: int, plt) -> str:
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path.name


from matplotlib.colors import ListedColormap  # noqa: E402


def plot_missing(df: pd.DataFrame, out_dir: Path, dpi: int, plt) -> list[str]:
    files = []
    n_rows, n_cols = df.shape
    if not n_rows or not n_cols:
        return files
    # Mapa de ausentes: filas (muestreadas si son muchas) x columnas.
    step = max(1, n_rows // 400)
    mask = df.iloc[::step].isna().to_numpy()
    fig, ax = plt.subplots(figsize=(max(5.0, 0.55 * n_cols + 1.5), 5.0))
    ax.imshow(mask, aspect="auto", cmap=ListedColormap(["#efeeea", ORANGE]), interpolation="nearest")
    ax.set_xticks(range(n_cols))
    ax.set_xticklabels([str(c) for c in df.columns], rotation=60, ha="right")
    ax.set_ylabel("filas" + (f" (se muestra 1 de cada {step})" if step > 1 else ""))
    ax.set_title("Mapa de valores ausentes (naranja = ausente)")
    ax.grid(False)
    files.append(_save(fig, out_dir / "mapa_de_ausentes.png", dpi, plt))

    pct = (df.isna().mean() * 100).sort_values()
    fig, ax = plt.subplots(figsize=(7.0, max(2.5, 0.32 * n_cols + 1.2)))
    ax.barh([str(c) for c in pct.index], pct.to_numpy(), color=BLUE, height=0.6)
    ax.set_xlabel("% de valores ausentes")
    ax.set_title("Valores ausentes por columna")
    ax.set_xlim(0, max(1.0, float(pct.max()) * 1.1))
    ax.grid(axis="y", visible=False)
    files.append(_save(fig, out_dir / "ausentes_por_columna.png", dpi, plt))
    return files


def histogram_values(finite: pd.Series) -> tuple[pd.Series, int]:
    """Valores que se dibujan en el histograma y cuántos se omiten.

    Con valores extremadamente lejanos (a más de 3·IQR de los cuartiles) el histograma queda
    aplastado en una sola barra: se dibuja sin ellos y se avisa. El boxplot SÍ los muestra todos.
    """
    q1, q3 = float(finite.quantile(0.25)), float(finite.quantile(0.75))
    iqr = q3 - q1
    if iqr <= 0:
        return finite, 0
    shown = finite[(finite >= q1 - 3 * iqr) & (finite <= q3 + 3 * iqr)]
    return shown, int(len(finite) - len(shown))


def plot_numeric(df: pd.DataFrame, col: str, namer: _Namer, out_dir: Path, dpi: int, plt) -> str | None:
    values, _, _ = _to_float(df[col])
    arr = values.to_numpy(dtype="float64")
    finite = values[np.isfinite(arr)]
    if len(finite) < 2:
        return None
    q1, q3 = float(finite.quantile(0.25)), float(finite.quantile(0.75))
    low, high = q1 - IQR_FACTOR * (q3 - q1), q3 + IQR_FACTOR * (q3 - q1)
    shown, n_far = histogram_values(finite)
    fig, (ax_h, ax_b) = plt.subplots(2, 1, figsize=(6.5, 4.6), gridspec_kw={"height_ratios": [3, 1]})
    ax_h.hist(shown, bins="auto", color=BLUE, edgecolor=SURFACE, linewidth=1.2)
    ax_h.set_ylabel("frecuencia")
    ax_h.set_title(f"{col}: distribución")
    if n_far:
        ax_h.set_xlabel(f"el histograma omite {n_far} valor(es) muy extremos (a más de 3·IQR); el boxplot de abajo los muestra")
    flier = dict(marker="o", markersize=4, markerfacecolor=ORANGE, markeredgecolor=SURFACE, linestyle="none")
    box_style = dict(widths=0.6, whis=IQR_FACTOR, flierprops=flier, boxprops=dict(color=BLUE),
                     medianprops=dict(color=INK), whiskerprops=dict(color=BLUE), capprops=dict(color=BLUE))
    try:
        ax_b.boxplot(finite, orientation="horizontal", **box_style)  # matplotlib 3.10 o superior
    except TypeError:
        ax_b.boxplot(finite, vert=False, **box_style)  # matplotlib 3.8 y 3.9
    ax_b.set_yticks([])
    ax_b.set_xlabel(f"naranja = posible atípico (fuera de [{low:.4g}; {high:.4g}], regla IQR; solo se detecta)")
    ax_b.set_xlim(float(finite.min()) - 0.02 * (float(finite.max()) - float(finite.min())),
                  float(finite.max()) + 0.02 * (float(finite.max()) - float(finite.min())) + 1e-12)
    ax_b.grid(axis="y", visible=False)
    fig.tight_layout()
    return _save(fig, out_dir / namer("numerica", col), dpi, plt)


def plot_categorical(freq: pd.DataFrame, col: str, namer: _Namer, out_dir: Path, dpi: int, plt) -> str | None:
    sub = freq[freq["columna"] == col]
    if sub.empty:
        return None
    labels = [str(c).strip('"') for c in sub["categoria"]][::-1]
    counts = sub["n"].to_numpy()[::-1]
    fig, ax = plt.subplots(figsize=(6.5, max(2.4, 0.34 * len(labels) + 1.2)))
    colors = [MUTED if str(lab).startswith("(otras ") else BLUE for lab in labels]
    ax.barh(labels, counts, color=colors, height=0.65)
    ax.set_xlabel("cantidad de filas")
    ax.set_title(f"{col}: frecuencia por categoría (como están escritas)")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return _save(fig, out_dir / namer("categorica", col), dpi, plt)


def plot_temporal(diag: Diagnostics, col: str, namer: _Namer, out_dir: Path, dpi: int, plt) -> str | None:
    tp = diag.temporal[col]
    valid = tp.parsed.dropna()
    if len(valid) < 2:
        return None
    freq = tp.frequency if tp.frequency in _FREQ_CODES else "M"
    periods = valid.dt.to_period(freq)
    if (periods.max() - periods.min()).n + 1 > 600:
        freq = "M"
        periods = valid.dt.to_period(freq)
    counts = periods.value_counts().sort_index()
    full = pd.period_range(periods.min(), periods.max(), freq=freq)
    counts = counts.reindex(full, fill_value=0)  # los periodos sin registros aparecen como 0
    x = counts.index.to_timestamp()
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ax.plot(x, counts.to_numpy(), color=BLUE, linewidth=2, marker="o" if len(counts) <= 60 else None, markersize=3.5)
    zero = counts.to_numpy() == 0
    if zero.any():
        ax.plot(x[zero], counts.to_numpy()[zero], linestyle="none", marker="o", markersize=7,
                markerfacecolor=ORANGE, markeredgecolor=SURFACE, markeredgewidth=1.5)
    ax.set_ylabel("registros")
    ax.set_title(f"{col}: registros por periodo ({freq})")
    if zero.any():
        ax.set_xlabel("naranja = periodo sin registros")
    ax.set_ylim(bottom=0)
    ax.grid(axis="x", visible=False)
    fig.autofmt_xdate()
    fig.tight_layout()
    return _save(fig, out_dir / namer("temporal", col), dpi, plt)


def make_initial_plots(
    df: pd.DataFrame, roles: dict[str, str], diag: Diagnostics, out_dir: Path, *, dpi: int, max_per_type: int,
) -> tuple[list[str], list[str]]:
    """Genera los PNG. Devuelve (archivos creados, avisos). Solo grafica los tipos que existen."""
    notices: list[str] = []
    try:
        plt = _pyplot()
    except ImportError:
        return [], ["No se generaron gráficos porque matplotlib no está instalado (pip install matplotlib)."]
    out_dir.mkdir(parents=True, exist_ok=True)
    namer = _Namer()
    files: list[str] = []

    files += plot_missing(df, out_dir, dpi, plt)

    def run(columns: list[str], kind: str, fn: Callable[[str], str | None]) -> None:
        if len(columns) > max_per_type:
            notices.append(
                f"Se graficaron {max_per_type} de {len(columns)} columnas {kind} "
                "(límite reportes.graficos.max_por_tipo)."
            )
        for col in columns[:max_per_type]:
            try:
                name = fn(col)
            except Exception as exc:  # un gráfico fallido no debe detener el proceso
                notices.append(f"No se pudo graficar '{col}': {type(exc).__name__}.")
                continue
            if name:
                files.append(name)

    num_cols = [c for c in df.columns if roles.get(c) == R.NUMERIC]
    run(num_cols, "numéricas", lambda c: plot_numeric(df, c, namer, out_dir, dpi, plt))
    cat_cols = [c for c in df.columns if roles.get(c) == R.CATEGORICAL]
    freq = diag.tables.get("frecuencias_categoricas")
    if freq is not None:
        run(cat_cols, "categóricas", lambda c: plot_categorical(freq, c, namer, out_dir, dpi, plt))
    run(list(diag.temporal), "temporales", lambda c: plot_temporal(diag, c, namer, out_dir, dpi, plt))
    return files, notices

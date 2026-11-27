"""Gráficos "antes y después" (PNG). Gris = antes, azul = después; cada gráfico lleva leyenda y título.

Solo se grafican columnas que existen en los dos datasets con el mismo nombre. Los gráficos muestran distribuciones y conteos,
nunca valores de filas individuales.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from preproc.detection import roles as R
from preproc.profiling.diagnostics import _FREQ_CODES, Diagnostics, _to_float
from preproc.profiling.plots import BLUE, MUTED, SURFACE, _Namer, _pyplot, _save, histogram_values

logger = logging.getLogger(__name__)

BEFORE, AFTER = MUTED, BLUE
MAX_CATEGORIES = 10


def plot_missing_compare(before: pd.DataFrame, after: pd.DataFrame, out_dir: Path, dpi: int, plt, max_columns: int) -> str | None:
    """% de ausentes por columna, antes y después (solo columnas que están en los dos y que tienen ausentes en alguno)."""
    common = [c for c in before.columns if c in after.columns]
    if not common or not len(before) or not len(after):
        return None
    pb = (before[common].isna().mean() * 100)
    pa = (after[common].isna().mean() * 100)
    worst = pd.concat([pb, pa], axis=1).max(axis=1)
    keep = worst[worst > 0].sort_values(ascending=False).head(max_columns).index.tolist()
    if not keep:
        return None
    keep = keep[::-1]
    y = np.arange(len(keep))
    fig, ax = plt.subplots(figsize=(7.0, max(2.6, 0.5 * len(keep) + 1.3)))
    ax.barh(y + 0.19, pb[keep].to_numpy(), height=0.36, color=BEFORE, label="Antes")
    ax.barh(y - 0.19, pa[keep].to_numpy(), height=0.36, color=AFTER, label="Después")
    ax.set_yticks(y)
    ax.set_yticklabels([str(c) for c in keep])
    ax.set_xlabel("% de valores ausentes")
    ax.set_title("Valores ausentes por columna: antes y después")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return _save(fig, out_dir / "comparacion_ausentes.png", dpi, plt)


def plot_numeric_compare(before: pd.DataFrame, after: pd.DataFrame, col: str, namer: _Namer, out_dir: Path, dpi: int, plt) -> str | None:
    vb, _, _ = _to_float(before[col])
    va, _, _ = _to_float(after[col])
    fb, fa = vb[np.isfinite(vb.to_numpy(dtype="float64"))], va[np.isfinite(va.to_numpy(dtype="float64"))]
    if len(fb) < 2 or len(fa) < 2:
        return None
    shown, n_far = histogram_values(pd.concat([fb, fa], ignore_index=True))
    lo, hi = float(shown.min()), float(shown.max())
    if hi <= lo:
        return None
    edges = np.histogram_bin_edges(shown, bins="auto", range=(lo, hi))
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    # Después = barras azules; Antes = contorno gris encima (así se ve la diferencia aunque casi coincidan).
    ax.hist(fa[(fa >= lo) & (fa <= hi)], bins=edges, color=AFTER, alpha=0.75, edgecolor=SURFACE, linewidth=0.8, label=f"Después (n={len(fa)})")
    ax.hist(fb[(fb >= lo) & (fb <= hi)], bins=edges, histtype="step", color="#5f5e59", linewidth=2.0, label=f"Antes (n={len(fb)})")
    ax.set_ylabel("frecuencia")
    ax.set_title(f"{col}: antes y después")
    if n_far:
        ax.set_xlabel(f"se omiten {n_far} valor(es) muy extremos (a más de 3·IQR) para que se vea la forma")
    ax.legend(frameon=False)
    fig.tight_layout()
    return _save(fig, out_dir / namer("comparacion_numerica", col), dpi, plt)


def plot_categorical_compare(before: pd.DataFrame, after: pd.DataFrame, col: str, namer: _Namer, out_dir: Path, dpi: int, plt) -> str | None:
    def counts(s: pd.Series) -> pd.Series:
        t = s.dropna().astype(str)
        return t[t.str.strip() != ""].value_counts()

    cb, ca = counts(before[col]), counts(after[col])
    if cb.empty and ca.empty:
        return None
    union = pd.concat([cb, ca], axis=1).fillna(0).astype(int)
    union.columns = ["antes", "despues"]
    top = union.assign(m=union.max(axis=1)).sort_values("m", ascending=False).head(MAX_CATEGORIES).drop(columns="m")
    top = top.iloc[::-1]
    y = np.arange(len(top))
    fig, ax = plt.subplots(figsize=(6.8, max(2.6, 0.55 * len(top) + 1.3)))
    ax.barh(y + 0.19, top["antes"].to_numpy(), height=0.36, color=BEFORE, label="Antes")
    ax.barh(y - 0.19, top["despues"].to_numpy(), height=0.36, color=AFTER, label="Después")
    ax.set_yticks(y)
    ax.set_yticklabels([str(i) for i in top.index])
    ax.set_xlabel("cantidad de filas")
    extra = len(union) - len(top)
    ax.set_title(f"{col}: categorías, antes y después" + (f" (las {MAX_CATEGORIES} más frecuentes de {len(union)})" if extra > 0 else ""))
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return _save(fig, out_dir / namer("comparacion_categorica", col), dpi, plt)


def _period_counts(parsed: pd.Series, freq: str) -> pd.Series:
    return parsed.dropna().dt.to_period(freq).value_counts().sort_index()


def plot_temporal_compare(before: Diagnostics, after: Diagnostics, col: str, namer: _Namer, out_dir: Path, dpi: int, plt) -> str | None:
    tb, ta = before.temporal.get(col), after.temporal.get(col)
    if tb is None or ta is None or tb.parsed.notna().sum() < 2 or ta.parsed.notna().sum() < 2:
        return None
    freq = tb.frequency if tb.frequency in _FREQ_CODES else "M"
    both = pd.concat([tb.parsed.dropna(), ta.parsed.dropna()])
    periods = both.dt.to_period(freq)
    if (periods.max() - periods.min()).n + 1 > 600:
        freq = "M"
        periods = both.dt.to_period(freq)
    full = pd.period_range(periods.min(), periods.max(), freq=freq)
    cb, ca = (_period_counts(t.parsed, freq).reindex(full, fill_value=0) for t in (tb, ta))
    x = full.to_timestamp()
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ax.plot(x, cb.to_numpy(), color=BEFORE, linewidth=4.5, label="Antes")           # más ancha y debajo: se ve donde difieren
    ax.plot(x, ca.to_numpy(), color=AFTER, linewidth=1.6, label="Después")
    ax.set_ylabel("registros")
    ax.set_title(f"{col}: registros por periodo ({freq}), antes y después")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    fig.autofmt_xdate()
    fig.tight_layout()
    return _save(fig, out_dir / namer("comparacion_temporal", col), dpi, plt)


def make_comparison_plots(
    before: pd.DataFrame, after: pd.DataFrame, roles_before: dict[str, str], roles_after: dict[str, str],
    diag_before: Diagnostics, diag_after: Diagnostics, out_dir: Path, *, dpi: int, max_per_type: int,
) -> tuple[list[str], list[str]]:
    """Devuelve (archivos creados, avisos)."""
    try:
        plt = _pyplot()
    except ImportError:
        return [], ["No se generaron gráficos porque matplotlib no está instalado (pip install matplotlib)."]
    out_dir.mkdir(parents=True, exist_ok=True)
    namer, files, notices = _Namer(), [], []

    def run(columns: list[str], kind: str, fn: Callable[[str], str | None]) -> None:
        if len(columns) > max_per_type:
            notices.append(f"Se graficaron {max_per_type} de {len(columns)} columnas {kind} (límite reportes.graficos.max_por_tipo).")
        for col in columns[:max_per_type]:
            try:
                name = fn(col)
            except Exception as exc:  # un gráfico fallido no debe detener el proceso
                notices.append(f"No se pudo graficar '{col}': {type(exc).__name__}.")
                continue
            if name:
                files.append(name)

    try:
        name = plot_missing_compare(before, after, out_dir, dpi, plt, max_per_type)
        if name:
            files.append(name)
    except Exception as exc:  # noqa: BLE001
        notices.append(f"No se pudo graficar los valores ausentes: {type(exc).__name__}.")

    def both(role: str) -> list[str]:
        return [c for c in before.columns if c in after.columns and roles_before.get(c) == role and roles_after.get(c) == role]

    run(both(R.NUMERIC), "numéricas", lambda c: plot_numeric_compare(before, after, c, namer, out_dir, dpi, plt))
    run(both(R.CATEGORICAL), "categóricas", lambda c: plot_categorical_compare(before, after, c, namer, out_dir, dpi, plt))
    run([c for c in diag_before.temporal if c in diag_after.temporal], "temporales",
        lambda c: plot_temporal_compare(diag_before, diag_after, c, namer, out_dir, dpi, plt))
    return files, notices

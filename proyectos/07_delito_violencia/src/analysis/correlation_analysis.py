"""Análisis de correlaciones entre variables numéricas."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import plot_heatmap

logger = logging.getLogger(__name__)

VALID_METHODS: tuple[str, ...] = ("pearson", "spearman")
#: Con más variables que esto el heatmap no muestra los valores dentro de las celdas.
MAX_ANNOTATED_COLUMNS = 15
#: Máximo de variables dibujadas en el heatmap (la matriz completa va en el CSV).
MAX_HEATMAP_COLUMNS = 40


def compute_correlation_matrix(
    df: pd.DataFrame, columns: Sequence[str], method: str = "pearson"
) -> pd.DataFrame:
    """Matriz de correlación (Pearson o Spearman) entre las columnas numéricas indicadas.

    Raises:
        ValueError: Si el método no es ``pearson`` ni ``spearman``.
    """
    method = str(method).lower()
    if method not in VALID_METHODS:
        raise ValueError(
            f"Método de correlación '{method}' no válido. Métodos disponibles: {list(VALID_METHODS)}."
        )
    if len(columns) < 2:
        return pd.DataFrame()
    numeric = df[list(columns)].apply(pd.to_numeric, errors="coerce").astype("float64")
    return numeric.corr(method=method)  # type: ignore[arg-type]


def find_high_correlations(corr: pd.DataFrame, threshold: float = 0.8) -> pd.DataFrame:
    """Pares de variables con ``|correlación| >= threshold``, ordenados por valor absoluto.

    Cada par aparece una sola vez (triángulo superior de la matriz).
    """
    columns = ["column_a", "column_b", "correlation", "abs_correlation"]
    if corr.empty:
        return pd.DataFrame(columns=columns)
    names = np.asarray(corr.columns, dtype=object)
    values = corr.to_numpy(dtype="float64")
    rows_idx, cols_idx = np.triu_indices(len(names), k=1)  # triángulo superior: cada par una sola vez
    pair_values = values[rows_idx, cols_idx]
    keep = np.isfinite(pair_values) & (np.abs(pair_values) >= threshold)
    result = pd.DataFrame(
        {
            "column_a": names[rows_idx[keep]],
            "column_b": names[cols_idx[keep]],
            "correlation": pair_values[keep],
        }
    )
    result["abs_correlation"] = result["correlation"].abs()
    return result.sort_values("abs_correlation", ascending=False, kind="stable").reset_index(drop=True)


def plot_correlation_heatmap(corr: pd.DataFrame, method: str = "pearson") -> Figure:
    """Heatmap de la matriz de correlación (escala -1 a 1, centrada en 0).

    Con más de ``MAX_HEATMAP_COLUMNS`` variables solo se dibujan las más correlacionadas con las
    demás (la matriz completa sigue guardada en CSV): un mapa de cientos de columnas es ilegible.
    """
    title = f"Matriz de correlación ({method.capitalize()})"
    if len(corr) > MAX_HEATMAP_COLUMNS:
        strength = corr.abs().where(~np.eye(len(corr), dtype=bool)).max(axis=1).fillna(0)
        top = strength.sort_values(ascending=False, kind="stable").head(MAX_HEATMAP_COLUMNS).index
        corr = corr.loc[top, top]
        title += f" - las {MAX_HEATMAP_COLUMNS} variables más correlacionadas"
    return plot_heatmap(
        corr,
        title=title,
        cmap="coolwarm",
        vmin=-1,
        vmax=1,
        center=0,
        annot=len(corr) <= MAX_ANNOTATED_COLUMNS,
        fmt=".2f",
    )


def run_correlation_analysis(
    df: pd.DataFrame,
    columns: Sequence[str],
    cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis de correlaciones; guarda la matriz en CSV y el heatmap.

    Args:
        df: Dataset.
        columns: Columnas numéricas a correlacionar.
        cfg: Sección ``analysis.correlation`` del YAML.
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = cfg or {}
    method = str(cfg.get("method", "pearson")).lower()
    threshold = float(cfg.get("high_correlation_threshold", 0.8))

    if len(columns) < 2:
        reason = "Se necesitan al menos 2 variables numéricas para calcular correlaciones."
        logger.warning(reason)
        return {"method": method, "threshold": threshold, "columns": list(columns),
                "matrix": pd.DataFrame(), "high_pairs": find_high_correlations(pd.DataFrame(), threshold),
                "skipped_reason": reason, "figures": {}, "tables": []}

    matrix = compute_correlation_matrix(df, columns, method)
    high_pairs = find_high_correlations(matrix, threshold)

    figures: dict[str, Path] = {}
    heatmap = persist_figure(plot_correlation_heatmap(matrix, method), outputs, f"correlation_heatmap_{method}")
    if heatmap is not None:
        figures["heatmap"] = heatmap
    tables = [
        persist_table(matrix.reset_index(names="column"), outputs, f"correlation_matrix_{method}"),
        persist_table(high_pairs, outputs, "correlation_high_pairs"),
    ]
    logger.info("Correlaciones (%s) | pares con |r| >= %.2f: %d", method, threshold, len(high_pairs))
    return {
        "method": method,
        "threshold": threshold,
        "columns": list(columns),
        "matrix": matrix,
        "high_pairs": high_pairs,
        "skipped_reason": None,
        "figures": figures,
        "tables": [t for t in tables if t is not None],
    }

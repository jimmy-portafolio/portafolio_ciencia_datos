"""Análisis de variables numéricas: estadísticos, forma de la distribución y gráficos."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
from matplotlib.figure import Figure
from pandas.api import types as ptypes

from src.analysis.outlier_analysis import METHOD_LABELS, detect_outliers
from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import plot_boxplot, plot_density, plot_histogram

logger = logging.getLogger(__name__)


def get_numeric_columns(df: pd.DataFrame) -> list[str]:
    """Columnas numéricas (excluye booleanas)."""
    return [
        c for c in df.columns
        if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c])
    ]


def _to_float(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("float64")


def describe_numeric(
    df: pd.DataFrame,
    columns: Sequence[str] | None = None,
    iqr_factor: float = 1.5,
    zscore_threshold: float = 3.0,
    include_zscore: bool = False,
) -> pd.DataFrame:
    """Estadísticos descriptivos completos por columna numérica.

    Incluye count, mean, median, std, min, q1, q3, max, range, skewness, kurtosis (exceso,
    definición de Fisher), ceros, negativos y outliers por IQR (y por z-score si se pide).
    Los porcentajes se calculan sobre los valores NO nulos de cada columna.
    """
    cols = list(columns) if columns is not None else get_numeric_columns(df)
    rows: list[dict[str, Any]] = []
    for column in cols:
        series = _to_float(df[column])
        valid = series.dropna()
        n = len(valid)
        pct = (lambda count: count / n * 100 if n else 0.0)  # noqa: E731
        zeros = int((valid == 0).sum())
        negatives = int((valid < 0).sum())
        iqr_count = int(detect_outliers(series, "iqr", iqr_factor, zscore_threshold).sum())

        row: dict[str, Any] = {
            "column": column,
            "count": n,
            "mean": valid.mean() if n else math.nan,
            "median": valid.median() if n else math.nan,
            "std": valid.std() if n > 1 else math.nan,
            "min": valid.min() if n else math.nan,
            "q1": valid.quantile(0.25) if n else math.nan,
            "q3": valid.quantile(0.75) if n else math.nan,
            "max": valid.max() if n else math.nan,
            "range": (valid.max() - valid.min()) if n else math.nan,
            "skewness": valid.skew() if n > 2 else math.nan,
            "kurtosis": valid.kurt() if n > 3 else math.nan,
            "zeros_count": zeros,
            "zeros_pct": pct(zeros),
            "negatives_count": negatives,
            "negatives_pct": pct(negatives),
            "iqr_outliers_count": iqr_count,
            "iqr_outliers_pct": pct(iqr_count),
        }
        if include_zscore:
            z_count = int(detect_outliers(series, "zscore", iqr_factor, zscore_threshold).sum())
            row["zscore_outliers_count"] = z_count
            row["zscore_outliers_pct"] = pct(z_count)
        rows.append(row)
    return pd.DataFrame(rows)


#: Etiqueta en español y nombre de archivo de cada gráfico individual.
FIGURE_KINDS: dict[str, str] = {
    "histogram": "Histograma",
    "boxplot": "Boxplot",
    "density": "Densidad",
}


def plot_numeric_figures(
    series: pd.Series,
    iqr_factor: float = 1.5,
    density_min_unique: int = 10,
) -> dict[str, Figure]:
    """Genera por separado el histograma, el boxplot y (si es apropiado) la densidad de una variable.

    Cada gráfico es una figura independiente, de tamaño completo, para verlo con más detalle.
    La densidad solo se dibuja si la variable tiene al menos ``density_min_unique`` valores
    distintos y variación; en variables casi discretas o constantes un KDE sería engañoso.

    Returns:
        Diccionario ``{"histogram": Figure, "boxplot": Figure, "density": Figure}`` (la clave
        ``density`` solo aparece cuando corresponde).
    """
    valid = _to_float(series).dropna().rename(str(series.name))
    name = str(series.name)
    figures: dict[str, Figure] = {
        "histogram": plot_histogram(valid, title=f"Histograma de {name}", figsize=(8, 4.5)),
        "boxplot": plot_boxplot(valid, title=f"Boxplot de {name}", whis=iqr_factor, figsize=(8, 3.2)),
    }
    if valid.nunique() >= density_min_unique and valid.std() > 0:
        figures["density"] = plot_density(valid, title=f"Densidad de {name}", figsize=(8, 4.5))
    return figures


def coerce_numeric_columns(
    df: pd.DataFrame, columns: Sequence[str], max_examples: int = 5
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Convierte columnas de texto a número SIN modificar el original.

    Los valores que no se pueden interpretar (``"cincuenta"``, ``"N/D"``, ``"Bs 120,50"``) pasan a
    ``NaN`` y se documentan en el reporte devuelto: es un EDA, no una limpieza, así que no se
    "arreglan" valores ni se adivina el separador decimal.

    Returns:
        ``(df_convertido, reporte)``; el reporte tiene una fila por columna con nulos, inválidos
        (no nulos en el original pero ``NaN`` al convertir), porcentaje y ejemplos.
    """
    converted = df.copy()
    rows: list[dict[str, Any]] = []
    for column in columns:
        if column not in df.columns:
            logger.warning("analysis.numeric.coerce_columns contiene una columna inexistente: %s", column)
            continue
        original = df[column]
        if ptypes.is_datetime64_any_dtype(original):
            # Convertir una fecha a número la destruye (época en nanosegundos): se deja como está.
            logger.warning(
                "analysis.numeric.coerce_columns incluye '%s', que ya es una columna de fecha: se ignora. "
                "Quítala de coerce_columns.", column,
            )
            continue
        cleaned = original
        if ptypes.is_object_dtype(original) or ptypes.is_string_dtype(original):
            cleaned = original.map(lambda v: v.strip() if isinstance(v, str) else v)
        numeric = pd.to_numeric(cleaned, errors="coerce")
        converted[column] = numeric
        invalid_mask = original.notna() & numeric.isna()
        non_null = int(original.notna().sum())
        null_count = int(original.isna().sum())
        rows.append({
            "column": column,
            "null_count": null_count,
            "null_pct": null_count / len(original) * 100 if len(original) else 0.0,
            "invalid_count": int(invalid_mask.sum()),
            "invalid_pct": int(invalid_mask.sum()) / non_null * 100 if non_null else 0.0,
            "invalid_examples": "; ".join(original[invalid_mask].astype(str).unique()[:max_examples]),
        })
        if invalid_mask.any():
            logger.warning(
                "Columna '%s': %d valor(es) no se pudieron convertir a número (quedan como NaN).",
                column, int(invalid_mask.sum()),
            )
    report = pd.DataFrame(
        rows, columns=["column", "null_count", "null_pct", "invalid_count", "invalid_pct", "invalid_examples"]
    )
    return converted, report


def run_numeric_analysis(
    df: pd.DataFrame,
    columns: Sequence[str],
    cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis numérico y guarda 3 gráficos independientes por variable.

    Args:
        df: Dataset.
        columns: Columnas numéricas a analizar.
        cfg: Sección ``analysis.numeric`` del YAML.
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = cfg or {}
    method = str(cfg.get("outlier_method", "iqr")).lower()
    iqr_factor = float(cfg.get("iqr_factor", 1.5))
    zscore_threshold = float(cfg.get("zscore_threshold", 3))
    include_zscore = bool(cfg.get("zscore_enabled", False)) or method == "zscore"
    max_plots = int(cfg.get("max_plots", 50))
    density_min_unique = int(cfg.get("density_min_unique", 10))

    summary = describe_numeric(df, columns, iqr_factor, zscore_threshold, include_zscore)

    figures: dict[str, dict[str, Path]] = {}
    for column in list(columns)[:max_plots]:
        if df[column].notna().sum() == 0:
            logger.warning("La columna '%s' no tiene valores; se omiten sus gráficos.", column)
            continue
        column_figures: dict[str, Path] = {}
        for kind, fig in plot_numeric_figures(df[column], iqr_factor, density_min_unique).items():
            path = persist_figure(fig, outputs, f"numeric_{column}_{kind}")
            if path is not None:
                column_figures[kind] = path
        if column_figures:
            figures[column] = column_figures
    plots_truncated = len(columns) > max_plots
    if plots_truncated:
        logger.warning(
            "Se graficaron %d de %d variables numéricas (analysis.numeric.max_plots).",
            max_plots, len(columns),
        )

    table = persist_table(summary, outputs, "numeric_summary")
    logger.info("Variables numéricas analizadas: %d", len(columns))
    return {
        "columns": list(columns),
        "summary": summary,
        "outlier_method": method,
        "outlier_method_label": METHOD_LABELS[method],
        "iqr_factor": iqr_factor,
        "zscore_threshold": zscore_threshold,
        "include_zscore": include_zscore,
        "figures": figures,
        "plots_truncated": plots_truncated,
        "tables": [table] if table is not None else [],
    }

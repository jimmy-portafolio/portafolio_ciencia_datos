"""Análisis de columnas de fecha: rango, distribución por período y evolución temporal."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from pandas.api import types as ptypes

from src.data.validators import day_month_order, parse_datetime_series
from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import plot_bar, plot_time_series

logger = logging.getLogger(__name__)

PERIODS: tuple[str, ...] = ("year", "month", "weekday", "hour")
MONTH_LABELS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
WEEKDAY_LABELS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
#: Alias de pandas para cada resolución configurable.
_RESAMPLE_ALIASES: dict[str, str] = {"D": "D", "W": "W", "M": "MS", "Y": "YS"}
_RESOLUTION_NAMES: dict[str, str] = {"D": "día", "W": "semana", "M": "mes", "Y": "año"}
_DATE_LIKE = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{8}")


def _looks_like_dates(series: pd.Series, sample_size: int, min_ratio: float, dayfirst: bool | str | None = None) -> bool:
    """Heurística: ¿la mayoría de los valores de texto tiene forma de fecha y se puede parsear?"""
    non_null = series.dropna()
    if non_null.empty:
        return False
    positions = np.linspace(0, len(non_null) - 1, min(sample_size, len(non_null))).astype(int)
    sample = non_null.iloc[positions].astype(str)
    if sample.str.contains(_DATE_LIKE).mean() < min_ratio:
        return False
    return bool(parse_datetime_series(sample, dayfirst).notna().mean() >= min_ratio)


def detect_datetime_columns(
    df: pd.DataFrame,
    configured: Sequence[str] | None = None,
    autodetect: bool = True,
    sample_size: int = 1000,
    min_ratio: float = 0.9,
    dayfirst: bool | str | None = None,
) -> list[str]:
    """Detecta columnas de fecha: las de tipo datetime, las configuradas y (opcional) las autodetectadas.

    La autodetección solo considera columnas de texto cuyos valores tienen forma de fecha
    (por ejemplo ``2024-03-15`` o ``15/03/2024``) en al menos ``min_ratio`` de una muestra.
    """
    configured = list(configured or [])
    for column in configured:
        if column not in df.columns:
            logger.warning("La columna de fecha configurada '%s' no existe en el dataset.", column)

    detected: list[str] = []
    for column in df.columns:
        series = df[column]
        if ptypes.is_datetime64_any_dtype(series.dtype) or column in configured:
            detected.append(column)
        elif autodetect and (
            ptypes.is_object_dtype(series.dtype) or ptypes.is_string_dtype(series.dtype)
        ) and _looks_like_dates(series, sample_size, min_ratio, dayfirst):
            detected.append(column)
    return detected


def convert_datetime_columns(
    df: pd.DataFrame, columns: Sequence[str], dayfirst: bool | str | None = None
) -> pd.DataFrame:
    """Devuelve una COPIA del DataFrame con las columnas indicadas convertidas a datetime.

    Los valores no interpretables pasan a ``NaT``. El DataFrame original no se modifica.
    ``dayfirst`` indica si ``03/04/2024`` es 3 de abril (``True``) o 4 de marzo (``False``);
    con ``None``/``"auto"`` se deduce de los datos y, si es ambiguo, se avisa en el log.
    """
    converted = df.copy()
    for column in columns:
        if column not in converted.columns:
            continue
        before_nulls = int(converted[column].isna().sum())
        if dayfirst in (None, "auto") and day_month_order(converted[column]) == "ambiguous":
            logger.warning(
                "Columna '%s': las fechas dd/mm/aaaa son ambiguas (todos los números son ≤ 12); se interpretan "
                "como mes/día. Si en tu archivo el día va primero, pon analysis.datetime.dayfirst: true.",
                column,
            )
        converted[column] = parse_datetime_series(converted[column], dayfirst)
        new_invalid = int(converted[column].isna().sum()) - before_nulls
        if new_invalid > 0:
            logger.warning(
                "Columna '%s': %d valor(es) no se pudieron interpretar como fecha (quedan como NaT).",
                column, new_invalid,
            )
    return converted


def datetime_range(series: pd.Series) -> dict[str, Any]:
    """Fecha mínima, máxima y amplitud en días de una serie datetime."""
    valid = series.dropna()
    if valid.empty:
        return {"min": None, "max": None, "span_days": None, "n_valid": 0}
    return {
        "min": valid.min(),
        "max": valid.max(),
        "span_days": float((valid.max() - valid.min()).total_seconds() / 86400),
        "n_valid": int(len(valid)),
    }


def has_time_component(series: pd.Series) -> bool:
    """¿Algún valor tiene hora distinta de 00:00:00?"""
    valid = series.dropna()
    return bool((valid != valid.dt.normalize()).any()) if not valid.empty else False


def records_by_period(series: pd.Series, period: str) -> pd.DataFrame:
    """Cantidad de registros por año, mes (1-12), día de la semana (0=lunes) u hora (0-23).

    Se incluyen los valores sin registros dentro del rango natural del período (por ejemplo los
    12 meses), para que los gráficos sean comparables.
    """
    valid = series.dropna()
    if period == "year":
        values = valid.dt.year
        full = range(int(values.min()), int(values.max()) + 1) if not values.empty else []
        labels = {v: str(v) for v in full}
    elif period == "month":
        values, full = valid.dt.month, range(1, 13)
        labels = {v: MONTH_LABELS[v - 1] for v in full}
    elif period == "weekday":
        values, full = valid.dt.dayofweek, range(7)
        labels = {v: WEEKDAY_LABELS[v] for v in full}
    elif period == "hour":
        values, full = valid.dt.hour, range(24)
        labels = {v: f"{v:02d}h" for v in full}
    else:
        raise ValueError(f"Período '{period}' no válido. Períodos disponibles: {list(PERIODS)}.")

    counts = values.value_counts().reindex(list(full), fill_value=0).sort_index()
    total = int(counts.sum())
    return pd.DataFrame(
        {
            "value": counts.index.astype(int),
            "label": [labels[v] for v in counts.index],
            "count": counts.to_numpy(dtype="int64"),
            "pct": counts.to_numpy() / total * 100 if total else 0.0,
        }
    )


def invalid_dates_report(
    original: pd.DataFrame, converted: pd.DataFrame, columns: Sequence[str], max_examples: int = 5
) -> pd.DataFrame:
    """Nulos e inválidos por columna: inválido = no nulo en el original pero ``NaT`` al convertir."""
    rows: list[dict[str, Any]] = []
    for column in columns:
        orig, conv = original[column], converted[column]
        null_count = int(orig.isna().sum())
        invalid_mask = orig.notna() & conv.isna()
        non_null = int(orig.notna().sum())
        examples = list(orig[invalid_mask].astype(str).unique()[:max_examples])
        rows.append(
            {
                "column": column,
                "null_count": null_count,
                "null_pct": null_count / len(orig) * 100 if len(orig) else 0.0,
                "invalid_count": int(invalid_mask.sum()),
                "invalid_pct": int(invalid_mask.sum()) / non_null * 100 if non_null else 0.0,
                "invalid_examples": "; ".join(examples),
            }
        )
    return pd.DataFrame(
        rows,
        columns=["column", "null_count", "null_pct", "invalid_count", "invalid_pct", "invalid_examples"],
    )


def _resolve_resolution(span_days: float, requested: str) -> str:
    if requested in _RESAMPLE_ALIASES:
        return requested
    if span_days <= 90:
        return "D"
    if span_days <= 730:
        return "W"
    return "M"


def plot_time_evolution(series: pd.Series, column: str, resolution: str = "auto") -> Figure | None:
    """Registros por período a lo largo del tiempo. ``None`` si no hay datos suficientes."""
    valid = series.dropna()
    if len(valid) < 2 or valid.min() == valid.max():
        return None
    span_days = (valid.max() - valid.min()).total_seconds() / 86400
    chosen = _resolve_resolution(span_days, resolution)
    if getattr(valid.dt, "tz", None) is not None:
        valid = valid.dt.tz_localize(None)
    counts = pd.Series(1, index=pd.DatetimeIndex(valid)).resample(_RESAMPLE_ALIASES[chosen]).sum()
    return plot_time_series(
        counts.index, counts.to_numpy(),
        title=f"Registros por {_RESOLUTION_NAMES[chosen]} según {column}",
        xlabel=column, ylabel="Cantidad de registros",
    )


#: Etiqueta de cada gráfico de fechas (y orden en que se muestran).
FIGURE_LABELS: dict[str, str] = {
    "evolution": "Evolución temporal",
    "year": "Registros por año",
    "month": "Registros por mes",
    "weekday": "Registros por día de la semana",
    "hour": "Registros por hora",
}


def plot_period_figures(series: pd.Series, column: str) -> dict[str, Figure]:
    """Un gráfico de barras independiente por período: año, mes, día de la semana y hora.

    La hora solo se genera si los datos tienen componente horaria.
    """
    periods = ["year", "month", "weekday"] + (["hour"] if has_time_component(series) else [])
    figures: dict[str, Figure] = {}
    for period in periods:
        table = records_by_period(series, period)
        figures[period] = plot_bar(
            list(table["label"]),
            list(table["count"]),
            title=f"{FIGURE_LABELS[period]} según {column}",
            ylabel="Registros",
            rotation=90 if period == "hour" else 0,
        )
    return figures


def run_datetime_analysis(
    df_typed: pd.DataFrame,
    df_original: pd.DataFrame,
    columns: Sequence[str],
    cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis de fechas sobre las columnas indicadas.

    Args:
        df_typed: Dataset con las columnas de fecha ya convertidas a datetime.
        df_original: Dataset original (para contar nulos e inválidos reales).
        columns: Columnas de fecha.
        cfg: Sección ``analysis.datetime`` del YAML.
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = cfg or {}
    resolution = str(cfg.get("time_resolution", "auto"))
    valid_columns = [c for c in columns if c in df_typed.columns]

    invalid = invalid_dates_report(df_original, df_typed, valid_columns)
    range_rows: list[dict[str, Any]] = []
    by_period: dict[str, dict[str, pd.DataFrame]] = {}
    figures: dict[str, dict[str, Path]] = {}
    long_rows: dict[str, list[pd.DataFrame]] = {p: [] for p in PERIODS}

    for column in valid_columns:
        series = df_typed[column]
        info = datetime_range(series)
        range_rows.append({"column": column, **info, "has_time": has_time_component(series)})
        if info["n_valid"] == 0:
            continue
        by_period[column] = {}
        for period in PERIODS:
            if period == "hour" and not has_time_component(series):
                continue
            table = records_by_period(series, period)
            by_period[column][period] = table
            long_rows[period].append(table.assign(column=column)[["column", *table.columns]])

        column_figures: dict[str, Path] = {}
        evolution = plot_time_evolution(series, column, resolution)
        if evolution is not None:
            path = persist_figure(evolution, outputs, f"datetime_{column}_evolution")
            if path is not None:
                column_figures["evolution"] = path
        for period, fig in plot_period_figures(series, column).items():
            path = persist_figure(fig, outputs, f"datetime_{column}_by_{period}")
            if path is not None:
                column_figures[period] = path
        figures[column] = column_figures

    summary = pd.DataFrame(range_rows)
    if not summary.empty:
        summary = summary.merge(invalid, on="column", how="left")

    tables: list[Path | None] = [persist_table(summary, outputs, "datetime_summary")] if not summary.empty else []
    for period, frames in long_rows.items():
        if frames:
            tables.append(persist_table(pd.concat(frames, ignore_index=True), outputs, f"datetime_records_by_{period}"))

    logger.info("Columnas de fecha analizadas: %s", valid_columns or "ninguna")
    return {
        "columns": valid_columns,
        "summary": summary,
        "invalid": invalid,
        "by_period": by_period,
        "figures": figures,
        "tables": [t for t in tables if t is not None],
    }

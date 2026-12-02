"""Series de tiempo para el dashboard: valor de las variables numéricas a lo largo del tiempo.

Para cada columna de fecha se precalculan agregados (promedio, mínimo, máximo, suma, último) en
varias frecuencias (hora, día, semana, mes, año), la estacionalidad (mes, día de la semana, hora),
estadísticos de tendencia y los huecos de la serie. Todo funciona con cualquier dataset: si no hay
fechas o variables numéricas, simplemente devuelve ``None`` y la pestaña no aparece.
"""

from __future__ import annotations

import logging
import math
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

logger = logging.getLogger(__name__)

# (id, etiqueta, alias de período de pandas, duración aproximada en segundos)
GRAINS: tuple[tuple[str, str, str, float], ...] = (
    ("H", "Hora", "h", 3600.0),
    ("D", "Día", "D", 86400.0),
    ("W", "Semana", "W", 7 * 86400.0),
    ("M", "Mes", "M", 30.4375 * 86400.0),
    ("Y", "Año", "Y", 365.25 * 86400.0),
)
AGGREGATES = ("mean", "min", "max", "sum", "last")
EPOCH = pd.Timestamp("1970-01-01")
DEFAULT_GRAIN_POINTS = 400   # frecuencia inicial: la más fina que no pase de ~400 puntos
MIN_VALID_POINTS = 3


def _arr(values: Sequence[float]) -> list[float | None]:
    """Lista JSON-segura: NaN/inf pasan a ``None`` (hueco)."""
    out: list[float | None] = []
    for v in values:
        if v is None:
            out.append(None)
            continue
        f = float(v)
        out.append(None if (math.isnan(f) or math.isinf(f)) else round(f, 6))
    return out


def _epoch_ms(index: pd.DatetimeIndex) -> list[int]:
    return [int(v) for v in ((index - EPOCH) // pd.Timedelta(milliseconds=1))]


def _naive(series: pd.Series) -> pd.Series:
    out = pd.to_datetime(series, errors="coerce")
    if getattr(out.dt, "tz", None) is not None:
        out = out.dt.tz_convert("UTC").dt.tz_localize(None)
    return out


def pick_value_columns(
    frame: pd.DataFrame, numeric_columns: Sequence[str], excluded: set[str], date_columns: Sequence[str],
    requested: Sequence[str], max_columns: int,
) -> tuple[list[str], int]:
    """Elige las variables numéricas a graficar. Devuelve (columnas, total de candidatas)."""
    candidates = [
        c for c in numeric_columns
        if c in frame.columns and c not in excluded and c not in date_columns
        and ptypes.is_numeric_dtype(frame[c]) and not ptypes.is_bool_dtype(frame[c])
        and frame[c].replace([np.inf, -np.inf], np.nan).nunique(dropna=True) > 1
    ]
    if requested:
        chosen = [c for c in requested if c in candidates]
        missing = [c for c in requested if c not in candidates]
        if missing:
            logger.warning("dashboard.time_series.columns: se ignoran columnas inexistentes o no numéricas: %s", missing)
        if chosen:
            return chosen[:max_columns], len(candidates)
    return candidates[:max_columns], len(candidates)


def analyze_gaps(timestamps: pd.Series) -> dict[str, Any]:
    """Regularidad de la serie y mayores huecos entre registros consecutivos."""
    unique = np.sort(timestamps.dropna().unique())
    if len(unique) < 3:
        return {"median_step_seconds": None, "largest": [], "significant": False}
    diffs = np.diff(unique).astype("timedelta64[s]").astype(np.int64)
    median = float(np.median(diffs))
    span = float((unique[-1] - unique[0]) / np.timedelta64(1, "s"))
    threshold = max(10.0 * median, span / 200.0, 1.0)
    order = np.argsort(diffs)[::-1][:5]
    largest = [
        {
            "from": str(pd.Timestamp(unique[i]))[:19], "to": str(pd.Timestamp(unique[i + 1]))[:19],
            "days": round(float(diffs[i]) / 86400.0, 3), "seconds": int(diffs[i]),
        }
        for i in order if diffs[i] >= threshold
    ]
    significant = bool(largest) and float(diffs[order[0]]) >= max(10.0 * median, span / 50.0)
    return {"median_step_seconds": round(median, 3), "largest": largest, "significant": significant}


def _trend(times: list[int], mean: list[float | None], mn: list[float | None], mx: list[float | None]) -> dict[str, Any] | None:
    valid = [(i, v) for i, v in enumerate(mean) if v is not None]
    if len(valid) < MIN_VALID_POINTS:
        return None
    x = np.array([i for i, _ in valid], dtype=float)
    y = np.array([v for _, v in valid], dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    ss_res, ss_tot = float(np.sum((y - fitted) ** 2)), float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    first, last = float(y[0]), float(y[-1])
    scale = abs(float(y.mean())) or 1.0
    fit_change_pct = float(slope * (x[-1] - x[0])) / scale * 100.0
    if r2 < 0.1 or abs(fit_change_pct) < 5.0:
        direction = "flat"
    else:
        direction = "up" if slope > 0 else "down"
    prev, nxt = y[:-1], y[1:]
    ok = prev != 0
    changes = (nxt[ok] / prev[ok] - 1.0) * 100.0
    volatility = float(np.std(changes)) if len(changes) > 1 else None
    max_vals = [(v, t) for v, t in zip(mx, times) if v is not None]
    min_vals = [(v, t) for v, t in zip(mn, times) if v is not None]
    peak = max(max_vals, key=lambda p: p[0]) if max_vals else None
    low = min(min_vals, key=lambda p: p[0]) if min_vals else None
    return {
        "first": round(first, 6), "last": round(last, 6), "change_abs": round(last - first, 6),
        "change_pct": round((last - first) / abs(first) * 100.0, 3) if first != 0 else None,
        "slope": round(float(slope), 8), "r2": round(float(r2), 4), "direction": direction,
        "fit_change_pct": round(fit_change_pct, 3),
        "volatility_pct": round(volatility, 3) if volatility is not None else None,
        "max": {"v": round(peak[0], 6), "t": peak[1]} if peak else None,
        "min": {"v": round(low[0], 6), "t": low[1]} if low else None,
    }


def _seasonal(work: pd.DataFrame, dates: pd.Series, columns: Sequence[str], span_days: float) -> dict[str, Any]:
    """Promedio por mes del año, día de la semana y hora, solo cuando aporta información."""
    keys: dict[str, tuple[pd.Series, range]] = {}
    if span_days >= 60 and dates.dt.month.nunique() >= 2:
        keys["month"] = (dates.dt.month, range(1, 13))
    if span_days >= 14 and dates.dt.dayofweek.nunique() >= 2:
        keys["weekday"] = (dates.dt.dayofweek, range(0, 7))
    if dates.dt.hour.nunique() >= 2:
        keys["hour"] = (dates.dt.hour, range(0, 24))
    out: dict[str, Any] = {}
    for name, (key, domain) in keys.items():
        grouped = work.groupby(key.to_numpy()).mean().reindex(list(domain))
        counts = work.groupby(key.to_numpy()).size().reindex(list(domain)).fillna(0).astype(int)
        out[name] = {
            "keys": list(domain), "n": counts.tolist(),
            "values": {c: _arr(grouped[c].to_numpy()) for c in columns},
        }
    return out


def _build_grain(work: pd.DataFrame, dates: pd.Series, columns: Sequence[str], gid: str, label: str, freq: str) -> dict[str, Any]:
    periods = dates.dt.to_period(freq)
    grouped = work.groupby(periods.to_numpy())
    agg = grouped.agg(list(AGGREGATES))
    counts = grouped.size()
    valid_counts = grouped.count()
    full = pd.period_range(counts.index.min(), counts.index.max(), freq=freq)
    agg = agg.reindex(full)
    valid_counts = valid_counts.reindex(full)
    for c in columns:   # suma de un período sin ningún dato = hueco (no 0)
        agg[(c, "sum")] = agg[(c, "sum")].where(valid_counts[c] > 0)
    counts = counts.reindex(full).fillna(0).astype(int)
    cols: dict[str, dict[str, list[float | None]]] = {}
    for c in columns:
        cols[c] = {a: _arr(agg[(c, a)].to_numpy()) for a in AGGREGATES}
    return {"id": gid, "label": label, "t": _epoch_ms(full.start_time), "n": counts.tolist(), "cols": cols}


def build_date_series(
    frame: pd.DataFrame, date_column: str, value_columns: Sequence[str], max_points: int,
) -> dict[str, Any] | None:
    """Series de una columna de fecha. ``None`` si no hay suficientes fechas válidas."""
    dates_all = _naive(frame[date_column])
    mask = dates_all.notna()
    if int(mask.sum()) < MIN_VALID_POINTS:
        return None
    work = frame.loc[mask, list(value_columns)].replace([np.inf, -np.inf], np.nan).astype(float)
    dates = dates_all[mask]
    order = np.argsort(dates.to_numpy(), kind="stable")
    work, dates = work.iloc[order].reset_index(drop=True), dates.iloc[order].reset_index(drop=True)
    start, end = dates.iloc[0], dates.iloc[-1]
    span_seconds = float((end - start) / pd.Timedelta(seconds=1))
    if span_seconds <= 0:
        return None
    gaps = analyze_gaps(dates)
    step = gaps["median_step_seconds"] or 0.0

    grains: list[dict[str, Any]] = []
    for gid, label, freq, per_seconds in GRAINS:
        estimated = span_seconds / per_seconds + 1
        if estimated < 2 or estimated > max_points:
            continue
        if per_seconds < 0.5 * step:   # más fino que la propia resolución de los datos: sin información nueva
            continue
        grains.append(_build_grain(work, dates, value_columns, gid, label, freq))
    if not grains:   # span enorme respecto a max_points: usar la más gruesa
        gid, label, freq, _ = GRAINS[-1]
        grains.append(_build_grain(work, dates, value_columns, gid, label, freq))
    default = next((g for g in grains if len(g["t"]) <= DEFAULT_GRAIN_POINTS), grains[-1])
    if len(default["t"]) < 2 and len(grains) > 1:
        default = next((g for g in grains if len(g["t"]) >= 2), default)

    stats = {c: _trend(default["t"], default["cols"][c]["mean"], default["cols"][c]["min"], default["cols"][c]["max"]) for c in value_columns}
    span_days = span_seconds / 86400.0
    return {
        "name": date_column, "min": str(start)[:19], "max": str(end)[:19], "span_days": round(span_days, 3),
        "rows": int(mask.sum()), "grains": grains, "default_grain": default["id"], "stats": stats,
        "seasonal": _seasonal(work, dates, value_columns, span_days), "gaps": gaps,
    }


def build_timeseries(
    frame: pd.DataFrame,
    date_columns: Sequence[str],
    numeric_columns: Sequence[str],
    excluded: set[str],
    dash_cfg: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Bloque ``timeseries`` del payload o ``None`` si no aplica (desactivado, sin fechas o sin números)."""
    ts_cfg = dash_cfg.get("time_series", {}) or {}
    if not ts_cfg.get("enabled", True):
        return None
    dates = [c for c in date_columns if c in frame.columns and c not in excluded]
    max_columns = int(ts_cfg.get("max_columns", 8))
    values, total = pick_value_columns(frame, numeric_columns, excluded, dates, list(ts_cfg.get("columns", []) or []), max_columns)
    if not dates or not values:
        return None
    max_points = int(ts_cfg.get("max_points", 1000))
    series = []
    for name in dates[: int(ts_cfg.get("max_date_columns", 2))]:
        try:
            built = build_date_series(frame, name, values, max_points)
        except Exception:  # noqa: BLE001 - una fecha problemática no debe tumbar el dashboard
            logger.exception("No se pudo construir la serie de tiempo para '%s'", name)
            continue
        if built:
            series.append(built)
    if not series:
        return None
    return {"value_columns": values, "total_numeric": total, "default_columns": values[:3], "date_columns": series}

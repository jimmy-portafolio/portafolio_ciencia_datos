"""Construcción de los datos (payload JSON) que alimentan el dashboard interactivo.

Este módulo NO dibuja nada: calcula, para cualquier DataFrame, un diccionario serializable con
KPIs, calidad, perfil de cada columna, correlaciones, series de fechas, una muestra para el
gráfico de dispersión y una vista previa de filas. El HTML (``dashboard.py``) lo incrusta y el
JavaScript lo dibuja.

Principios:
    * Funciona con cualquier dataset: si no hay columnas numéricas, fechas, etc., esas secciones
      simplemente quedan vacías (``None`` o listas vacías) y el dashboard oculta su pestaña.
    * Todo el contenido es JSON estricto: sin ``NaN``/``inf``, fechas en ISO, tipos de numpy
      convertidos a tipos de Python.
    * Los límites (columnas perfiladas, filas de vista previa, tamaño de la muestra) salen de la
      sección ``dashboard`` del YAML para que un dataset enorme no genere un HTML gigante.
"""

from __future__ import annotations

import json
import logging
import math
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from src.analysis.overview import classify_columns, safe_nunique
from src.reporting.dashboard_timeseries import build_timeseries

logger = logging.getLogger(__name__)

# Severidades en orden de gravedad (las mismas del reporte; el JS las muestra con icono + texto).
SEVERITIES: tuple[str, ...] = ("critical", "serious", "warning", "good")
WEEKDAY_LABELS: tuple[str, ...] = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
MONTH_LABELS: tuple[str, ...] = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")
DISCRETE_MAX_UNIQUE = 12          # una numérica con <= N valores distintos se muestra como barras
MAX_DAILY_POINTS_SPAN_DAYS = 4000  # más allá de este rango, la serie de fechas se agrega por mes
MAX_LABEL_LENGTH = 80


# --------------------------------------------------------------------------- utilidades JSON
def _clean(value: Any) -> Any:
    """Convierte cualquier valor a algo serializable en JSON estricto (sin NaN/inf)."""
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (pd.Timestamp,)):
        return None if pd.isna(value) else value.isoformat()
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [_clean(v) for v in value]
    if value is pd.NaT:
        return None
    if isinstance(value, str):
        return value
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def _round(value: float | None, digits: int = 6) -> float | None:
    """Redondea a cifras significativas (no a decimales) para mantener liviano el JSON."""
    if value is None or not math.isfinite(value):
        return None
    if value == 0:
        return 0.0
    magnitude = math.floor(math.log10(abs(value)))
    return round(value, max(0, digits - 1 - magnitude))


def _text(value: Any, limit: int = MAX_LABEL_LENGTH) -> str:
    """Texto seguro y acotado para etiquetas y celdas."""
    text = "" if value is None else str(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def dumps_payload(payload: Mapping[str, Any]) -> str:
    """Serializa el payload a JSON **seguro para incrustar dentro de ``<script>``**.

    Escapa ``<``, ``>``, ``&`` y los separadores de línea Unicode para que ningún valor del dataset
    pueda cerrar la etiqueta ``</script>`` ni romper el JavaScript.
    """
    raw = json.dumps(_clean(payload), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return (
        raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    )


# --------------------------------------------------------------------------- perfil por columna
def _kind_of(column: str, column_types: Mapping[str, Sequence[str]]) -> str:
    for kind, columns in column_types.items():
        if column in columns:
            return kind
    return "other"


def _numeric_values(series: pd.Series) -> np.ndarray:
    values = pd.to_numeric(series, errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
    return values[np.isfinite(values)]


def _histogram(values: np.ndarray, max_bins: int) -> dict[str, Any] | None:
    if values.size == 0:
        return None
    low, high = float(values.min()), float(values.max())
    if low == high:
        return {"edges": [low, high], "counts": [int(values.size)]}
    bins = int(np.clip(len(np.histogram_bin_edges(values, bins="auto")) - 1, 8, max(8, max_bins)))
    counts, edges = np.histogram(values, bins=bins)
    return {"edges": [_round(float(e)) for e in edges], "counts": [int(c) for c in counts]}


def profile_numeric(series: pd.Series, cfg: Mapping[str, Any], max_bins: int) -> dict[str, Any] | None:
    """Estadísticos, outliers e histogramas (completo y recortado a P1-P99) de una variable numérica."""
    values = _numeric_values(series)
    if values.size == 0:
        return None
    q1, median, q3 = (float(v) for v in np.percentile(values, [25, 50, 75]))
    p1, p99 = (float(v) for v in np.percentile(values, [1, 99]))
    mean = float(values.mean())
    std = float(values.std(ddof=1)) if values.size > 1 else 0.0
    method = str(cfg.get("outlier_method", "iqr")).lower()
    if method == "zscore":
        threshold = float(cfg.get("zscore_threshold", 3))
        lower, upper = mean - threshold * std, mean + threshold * std
    else:
        factor = float(cfg.get("iqr_factor", 1.5))
        lower, upper = q1 - factor * (q3 - q1), q3 + factor * (q3 - q1)
    outlier_mask = (values < lower) | (values > upper) if std > 0 or method == "iqr" else np.zeros(values.size, bool)
    unique_values = np.unique(values)
    skew = float(pd.Series(values).skew()) if values.size > 2 and std > 0 else 0.0
    profile: dict[str, Any] = {
        "count": int(values.size),
        "min": _round(float(values.min())), "max": _round(float(values.max())),
        "mean": _round(mean), "median": _round(median), "std": _round(std),
        "q1": _round(q1), "q3": _round(q3), "p1": _round(p1), "p99": _round(p99),
        "skew": _round(skew, 4),
        "zeros": int((values == 0).sum()), "negatives": int((values < 0).sum()),
        "is_integer": bool(np.all(np.mod(values, 1) == 0)),
        "outliers": {
            "method": "zscore" if method == "zscore" else "iqr",
            "count": int(outlier_mask.sum()),
            "pct": float(outlier_mask.sum() / values.size * 100),
            "lower": _round(lower), "upper": _round(upper),
            # Bigotes del boxplot: el dato más extremo dentro de los límites
            "whisker_low": _round(float(values[(values >= lower)].min())) if (values >= lower).any() else _round(float(values.min())),
            "whisker_high": _round(float(values[(values <= upper)].max())) if (values <= upper).any() else _round(float(values.max())),
        },
    }
    if unique_values.size <= DISCRETE_MAX_UNIQUE:
        counts = pd.Series(values).value_counts().sort_index()
        profile["discrete"] = [[_round(float(k)), int(v)] for k, v in counts.items()]
    else:
        profile["hist"] = _histogram(values, max_bins)
        inside = values[(values >= p1) & (values <= p99)]
        profile["hist_trim"] = _histogram(inside, max_bins) if inside.size and p1 < p99 else None
    return profile


def profile_categorical(series: pd.Series, top_n: int, rare_threshold: float) -> dict[str, Any] | None:
    """Frecuencias de las categorías más comunes y métricas de concentración."""
    non_null = series.dropna()
    if non_null.empty:
        return None
    try:
        counts = non_null.astype(str).value_counts()
    except TypeError:
        return None
    total = int(counts.sum())
    shares = counts / total
    top = counts.head(top_n)
    return {
        "n_categories": int(counts.size),
        "top": [[_text(k), int(v)] for k, v in top.items()],
        "other_count": int(total - top.sum()),
        "mode": _text(counts.index[0]),
        "mode_pct": float(shares.iloc[0] * 100),
        "rare_count": int((shares < rare_threshold).sum()),
        "rare_rows": int(counts[shares < rare_threshold].sum()),
        "entropy_norm": float(-(shares * np.log(shares)).sum() / math.log(counts.size)) if counts.size > 1 else 0.0,
    }


def _to_naive(series: pd.Series) -> pd.Series:
    valid = series.dropna()
    if getattr(valid.dt, "tz", None) is not None:
        valid = valid.dt.tz_convert("UTC").dt.tz_localize(None)
    return valid


def profile_datetime(series: pd.Series) -> dict[str, Any] | None:
    """Rango, conteos por año/mes/día de la semana/hora y una serie temporal (diaria o mensual)."""
    valid = _to_naive(series)
    if valid.empty:
        return None
    first, last = valid.min(), valid.max()
    span_days = float((last - first).total_seconds() / 86400)
    years = valid.dt.year.value_counts()
    year_range = range(int(years.index.min()), int(years.index.max()) + 1)
    has_time = bool((valid != valid.dt.normalize()).any())
    profile: dict[str, Any] = {
        "min": first.isoformat(), "max": last.isoformat(), "span_days": _round(span_days, 5),
        "count": int(valid.size), "has_time": has_time,
        "by_year": [[str(y), int(years.get(y, 0))] for y in year_range] if len(year_range) <= 60 else [],
        "by_month": [[MONTH_LABELS[m - 1], int((valid.dt.month == m).sum())] for m in range(1, 13)],
        "by_weekday": [[WEEKDAY_LABELS[d], int((valid.dt.dayofweek == d).sum())] for d in range(7)],
    }
    if has_time:
        hours = valid.dt.hour.value_counts()
        profile["by_hour"] = [[f"{h:02d}", int(hours.get(h, 0))] for h in range(24)]
    if span_days <= MAX_DAILY_POINTS_SPAN_DAYS:
        daily = valid.dt.normalize().value_counts().sort_index()
        profile["grain"] = "day"
        profile["series"] = [[ts.strftime("%Y-%m-%d"), int(n)] for ts, n in daily.items()]
    else:
        monthly = valid.dt.to_period("M").value_counts().sort_index()
        profile["grain"] = "month"
        profile["series"] = [[f"{p.year:04d}-{p.month:02d}-01", int(n)] for p, n in monthly.items()]
    return profile


def profile_text(series: pd.Series) -> dict[str, Any] | None:
    non_null = series.dropna().astype(str)
    if non_null.empty:
        return None
    lengths = non_null.str.len()
    return {
        "avg_len": _round(float(lengths.mean()), 4), "max_len": int(lengths.max()),
        "examples": [_text(v, 60) for v in non_null.drop_duplicates().head(4)],
    }


def profile_column(
    name: str, series: pd.Series, kind: str, excluded: bool, n_rows: int, cfg: Mapping[str, Any],
    analysis_cfg: Mapping[str, Any],
) -> dict[str, Any]:
    """Perfil completo de una columna: metadatos comunes + bloque específico de su tipo."""
    null_count = int(series.isna().sum())
    unique = safe_nunique(series)
    non_null = n_rows - null_count
    entry: dict[str, Any] = {
        "name": str(name), "kind": kind, "dtype": str(series.dtype), "excluded": excluded,
        "null_count": null_count, "null_pct": null_count / n_rows * 100 if n_rows else 0.0,
        "unique": unique, "unique_pct": unique / non_null * 100 if non_null else 0.0,
        "constant": bool(non_null > 0 and unique <= 1),
    }
    if excluded or non_null == 0:
        return entry
    try:
        if kind == "numeric":
            entry["numeric"] = profile_numeric(series, analysis_cfg.get("numeric", {}), int(cfg.get("histogram_bins", 24)))
        elif kind in ("categorical", "boolean"):
            rare = float(analysis_cfg.get("categorical", {}).get("rare_category_threshold", 0.01))
            entry["categorical"] = profile_categorical(series, int(cfg.get("top_categories", 12)), rare)
        elif kind == "datetime":
            entry["datetime"] = profile_datetime(series)
        elif kind == "text":
            entry["text"] = profile_text(series)
            entry["categorical"] = None
        else:
            entry["text"] = profile_text(series)
    except Exception:  # noqa: BLE001 - una columna rara no debe tumbar todo el dashboard
        logger.exception("Dashboard: no se pudo perfilar la columna '%s'", name)
    return entry


# --------------------------------------------------------------------------- bloques globales
def build_correlation(
    frame: pd.DataFrame, numeric_columns: Sequence[str], analysis_cfg: Mapping[str, Any], max_columns: int
) -> dict[str, Any] | None:
    """Matriz de correlación (Pearson/Spearman) y pares más relacionados."""
    corr_cfg = analysis_cfg.get("correlation", {})
    if not corr_cfg.get("enabled", True):
        return None
    candidates = [c for c in numeric_columns if safe_nunique(frame[c]) > 1][:max_columns]
    if len(candidates) < 2:
        return None
    method = str(corr_cfg.get("method", "pearson")).lower()
    method = method if method in ("pearson", "spearman") else "pearson"
    matrix = frame[candidates].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    corr = matrix.corr(method=method, min_periods=3)
    threshold = float(corr_cfg.get("high_correlation_threshold", 0.8))
    pairs: list[dict[str, Any]] = []
    for i, a in enumerate(candidates):
        for j in range(i + 1, len(candidates)):
            r = corr.iloc[i, j]
            if pd.notna(r):
                pairs.append({"a": a, "b": candidates[j], "r": _round(float(r), 4)})
    pairs.sort(key=lambda p: -abs(p["r"] or 0))
    return {
        "method": method, "threshold": threshold, "columns": list(candidates),
        "matrix": [[_round(float(v), 4) if pd.notna(v) else None for v in row] for row in corr.to_numpy()],
        "pairs": pairs[:60],
        "truncated": len([c for c in numeric_columns if safe_nunique(frame[c]) > 1]) > max_columns,
    }


def build_scatter(
    frame: pd.DataFrame, columns: Sequence[str], sample_size: int, max_columns: int
) -> dict[str, Any] | None:
    """Muestra reproducible (semilla fija) de filas para el explorador de dispersión."""
    chosen = list(columns)[:max_columns]
    if len(chosen) < 2:
        return None
    numeric = frame[chosen].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    sample = numeric.sample(n=min(sample_size, len(numeric)), random_state=42) if len(numeric) else numeric
    return {
        "columns": chosen, "sample_size": int(len(sample)), "total_rows": int(len(numeric)),
        "rows": [[_round(float(v)) if pd.notna(v) else None for v in row] for row in sample.to_numpy()],
    }


def build_missing_blocks(df: pd.DataFrame, max_columns: int = 40, max_rows: int = 60) -> dict[str, Any]:
    """Nulos por fila (distribución) y una muestra de la máscara de nulos para el mapa de calor."""
    n_rows, n_cols = df.shape
    mask = df.isna()
    per_row_pct = mask.sum(axis=1) / max(n_cols, 1) * 100 if n_cols else pd.Series(dtype=float)
    edges = [(0, 0, "0 %"), (0, 10, "≤ 10 %"), (10, 25, "10-25 %"), (25, 50, "25-50 %"), (50, 75, "50-75 %"), (75, 100, "> 75 %")]
    row_hist: list[list[Any]] = []
    for low, high, label in edges:
        count = int((per_row_pct == 0).sum()) if high == 0 else int(((per_row_pct > low) & (per_row_pct <= high)).sum())
        row_hist.append([label, count])
    with_nulls = mask.sum().sort_values(ascending=False)
    heat_columns = [str(c) for c in with_nulls[with_nulls > 0].head(max_columns).index]
    heat_rows: list[str] = []
    if heat_columns and n_rows:
        positions = np.linspace(0, n_rows - 1, num=min(max_rows, n_rows)).astype(int)
        sampled = mask.iloc[positions][[c for c in with_nulls[with_nulls > 0].head(max_columns).index]]
        heat_rows = ["".join("1" if v else "0" for v in row) for row in sampled.to_numpy()]
    return {
        "rows_with_nulls": int(mask.any(axis=1).sum()), "complete_rows": int((~mask.any(axis=1)).sum()),
        "row_hist": row_hist, "heat_columns": heat_columns, "heat_rows": heat_rows,
        "heat_total_columns": int((with_nulls > 0).sum()),
    }


def _format_cell(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d") if value == value.normalize() else value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, (float, np.floating)):
        return f"{float(value):.6g}"
    return _text(value, 60)


def build_preview(df: pd.DataFrame, rows: int, max_columns: int) -> dict[str, Any]:
    """Primeras, últimas y muestra aleatoria de filas (acotadas) para la pestaña de datos."""
    columns = list(df.columns)[:max_columns]
    view = df[columns]

    def to_rows(part: pd.DataFrame) -> list[list[str | None]]:
        return [[_format_cell(v) for v in row] for row in part.itertuples(index=False, name=None)]

    random_part = view.sample(n=min(rows * 2, len(view)), random_state=42).sort_index() if len(view) else view
    return {
        "columns": [str(c) for c in columns], "total_columns": int(df.shape[1]),
        "head": to_rows(view.head(rows)), "tail": to_rows(view.tail(rows)), "sample": to_rows(random_part),
    }


# --------------------------------------------------------------------------- calidad y alertas
def _alert(severity: str, kind: str, title: str, detail: str, columns: Sequence[str] = ()) -> dict[str, Any]:
    return {"severity": severity, "kind": kind, "title": title, "detail": detail, "columns": [str(c) for c in columns][:30]}


def build_alerts(
    columns: Sequence[Mapping[str, Any]], kpis: Mapping[str, Any], results: Mapping[str, Any],
    correlation: Mapping[str, Any] | None, analysis_cfg: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Alertas de calidad de datos con umbrales tomados de ``analysis.findings`` y ``categorical``."""
    thresholds = analysis_cfg.get("findings", {})
    warn_missing = float(thresholds.get("missing_warning_percentage", 5))
    crit_missing = float(thresholds.get("missing_critical_percentage", 30))
    warn_dup = float(thresholds.get("duplicate_warning_percentage", 1))
    warn_out = float(thresholds.get("outlier_warning_percentage", 0))
    warn_skew = float(thresholds.get("skewness_warning", 1.0))
    high_card = int(analysis_cfg.get("categorical", {}).get("high_cardinality_threshold", 50))
    alerts: list[dict[str, Any]] = []
    active = [c for c in columns if not c["excluded"]]

    empty = [c["name"] for c in columns if c["null_pct"] >= 100 and c["null_count"] > 0]
    if empty:
        alerts.append(_alert("critical", "empty_columns", f"{len(empty)} columna(s) 100 % vacías", "No aportan información; considera eliminarlas.", empty))
    critical = [c["name"] for c in active if crit_missing <= c["null_pct"] < 100]
    if critical:
        alerts.append(_alert("serious", "missing_critical", f"{len(critical)} columna(s) con ≥ {crit_missing:g} % de nulos", "Faltan muchos valores: revisa si es un patrón esperado (p. ej. preguntas que no aplican) o un error de captura.", critical))
    moderate = [c["name"] for c in active if warn_missing < c["null_pct"] < crit_missing]
    if moderate:
        alerts.append(_alert("warning", "missing_moderate", f"{len(moderate)} columna(s) con {warn_missing:g}-{crit_missing:g} % de nulos", "Nulos moderados; decide una estrategia de imputación o descarte en la preparación de datos.", moderate))
    if kpis["duplicate_pct"] > warn_dup:
        alerts.append(_alert("serious" if kpis["duplicate_pct"] >= 10 else "warning", "duplicates", f"{kpis['duplicate_rows']:,} filas duplicadas ({kpis['duplicate_pct']:.1f} %)".replace(",", " "), "Filas completamente idénticas a otra. Se documentan, no se eliminan."))
    key_dups = (results.get("duplicates") or {}).get("by_key") if isinstance(results.get("duplicates"), Mapping) else None
    for item in key_dups or []:
        if item.get("duplicate_rows", 0) > 0:
            alerts.append(_alert("serious", "duplicate_keys", f"Llave {item.get('label')}: {item['duplicate_rows']} repetidos", "La llave que debería ser única tiene valores repetidos.", item.get("subset") or []))
    constant = [c["name"] for c in active if c["constant"]]
    if constant:
        alerts.append(_alert("warning", "constant", f"{len(constant)} columna(s) con un solo valor", "Una constante no distingue ningún registro.", constant))
    heavy_outliers = [c for c in active if c.get("numeric") and c["numeric"]["outliers"]["pct"] > max(warn_out, 5)]
    if heavy_outliers:
        alerts.append(_alert("warning", "outliers", f"{len(heavy_outliers)} variable(s) con más de 5 % de outliers", "Valores atípicos frecuentes; verifica si son errores o casos reales.", [c["name"] for c in heavy_outliers]))
    skewed = [c["name"] for c in active if c.get("numeric") and abs(c["numeric"]["skew"] or 0) > max(warn_skew, 2) and c["numeric"].get("hist")]
    if skewed:
        alerts.append(_alert("warning", "skew", f"{len(skewed)} variable(s) muy asimétricas", "Distribución con cola larga: considera transformación (log) antes de modelar.", skewed))
    high_cardinality = [c["name"] for c in active if c["kind"] == "categorical" and c["unique"] > high_card]
    if high_cardinality:
        alerts.append(_alert("warning", "high_cardinality", f"{len(high_cardinality)} categórica(s) con más de {high_card} categorías", "Suelen ser identificadores o texto libre, no categorías reales.", high_cardinality))
    if correlation:
        strong = [p for p in correlation["pairs"] if abs(p["r"] or 0) >= correlation["threshold"]]
        if strong:
            alerts.append(_alert("warning", "correlation", f"{len(strong)} par(es) de variables muy correlacionadas", f"|r| ≥ {correlation['threshold']:g}: pueden ser redundantes.", sorted({c for p in strong for c in (p["a"], p["b"])})))
    conversion = results.get("numeric_conversion")
    if isinstance(conversion, pd.DataFrame) and not conversion.empty:
        bad = conversion[conversion["invalid_count"] > 0]
        if not bad.empty:
            alerts.append(_alert("warning", "numeric_invalid", f"{int(bad['invalid_count'].sum())} valores no numéricos convertidos a nulo", "En columnas de texto convertidas a número (analysis.numeric.coerce_columns).", bad["column"].tolist()))
    datetime_result = results.get("datetime")
    invalid = datetime_result.get("invalid") if isinstance(datetime_result, Mapping) else None
    if isinstance(invalid, pd.DataFrame) and not invalid.empty:
        bad = invalid[invalid["invalid_count"] > 0]
        if not bad.empty:
            alerts.append(_alert("serious", "date_invalid", f"{int(bad['invalid_count'].sum())} fechas no interpretables", "Texto que no se pudo leer como fecha (p. ej. 31/02/2025).", bad["column"].tolist()))
    if not alerts:
        alerts.append(_alert("good", "all_good", "Sin alertas de calidad", "Con los umbrales actuales no se detectaron problemas."))
    alerts.sort(key=lambda a: SEVERITIES.index(a["severity"]))
    return alerts


def build_quality(kpis: Mapping[str, Any], columns: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Puntaje 0-100 transparente: completitud, unicidad, estructura y atípicos (pesos fijos)."""
    active = [c for c in columns if not c["excluded"]]
    numeric = [c for c in active if c.get("numeric")]
    completeness = kpis["completeness_pct"]
    uniqueness = max(0.0, 100.0 - kpis["duplicate_pct"])
    problematic = [c for c in columns if c["null_pct"] >= 100 or c["constant"]]
    structure = 100.0 - len(problematic) / max(len(columns), 1) * 100
    outlier_pct = float(np.mean([c["numeric"]["outliers"]["pct"] for c in numeric])) if numeric else 0.0
    outliers_health = max(0.0, 100.0 - outlier_pct * 4)  # 25 % de outliers promedio = 0 puntos
    components = [
        {"name": "Completitud", "weight": 40, "value": completeness, "hint": "% de celdas con dato"},
        {"name": "Unicidad", "weight": 20, "value": uniqueness, "hint": "100 − % de filas duplicadas"},
        {"name": "Estructura", "weight": 20, "value": structure, "hint": "% de columnas útiles (ni vacías ni constantes)"},
        {"name": "Atípicos", "weight": 20, "value": outliers_health, "hint": "100 − 4 × % medio de outliers"},
    ]
    score = sum(c["weight"] * c["value"] for c in components) / 100
    label = "Excelente" if score >= 90 else "Buena" if score >= 75 else "Regular" if score >= 60 else "Crítica"
    return {"score": score, "label": label, "components": components}


def build_kpis(df: pd.DataFrame, frame: pd.DataFrame, columns: Sequence[Mapping[str, Any]], column_types: Mapping[str, Sequence[str]]) -> dict[str, Any]:
    n_rows, n_cols = df.shape
    cells = n_rows * n_cols
    missing_cells = int(df.isna().sum().sum()) if cells else 0
    try:
        duplicate_rows = int(df.duplicated().sum())
    except TypeError:  # columnas con valores no hashables (listas, dicts)
        duplicate_rows = 0
    return {
        "rows": int(n_rows), "cols": int(n_cols), "cells": int(cells),
        "memory_mb": float(df.memory_usage(deep=True).sum() / 1024 ** 2),
        "missing_cells": missing_cells, "completeness_pct": 100.0 - missing_cells / cells * 100 if cells else 100.0,
        "columns_with_nulls": int(sum(1 for c in columns if c["null_count"] > 0)),
        "duplicate_rows": duplicate_rows, "duplicate_pct": duplicate_rows / n_rows * 100 if n_rows else 0.0,
        "type_counts": {kind: len(cols) for kind, cols in column_types.items() if cols},
    }


# --------------------------------------------------------------------------- punto de entrada
def build_dashboard_payload(
    df: pd.DataFrame, cfg: Mapping[str, Any], results: Mapping[str, Any], meta: Mapping[str, Any]
) -> dict[str, Any]:
    """Arma el payload completo del dashboard para cualquier DataFrame.

    Args:
        df: DataFrame original (para nulos, duplicados y memoria).
        cfg: Configuración completa (usa ``dashboard.*`` y ``analysis.*``).
        results: Resultados de ``run_analyses`` (se aprovechan ``analysis_frame``, tipos y alertas).
        meta: Metadatos de la corrida (título, fecha, ruta del dataset...).
    """
    dash_cfg = cfg.get("dashboard", {})
    analysis_cfg = cfg.get("analysis", {})
    frame: pd.DataFrame = results.get("analysis_frame") if isinstance(results.get("analysis_frame"), pd.DataFrame) else df
    overview_cfg = analysis_cfg.get("overview", {})
    column_types = results.get("column_types") or classify_columns(
        frame, float(overview_cfg.get("text_unique_ratio_threshold", 0.5)), int(overview_cfg.get("text_min_unique", 20))
    )
    analysis_columns = results.get("analysis_columns") or {}
    excluded = set(analysis_columns.get("excluded", analysis_cfg.get("exclude_columns", [])))
    numeric_columns = list(analysis_columns.get("numeric", column_types.get("numeric", [])))
    max_profiled = int(dash_cfg.get("max_columns_profiled", 500))

    n_rows = len(frame)
    profiles = [
        profile_column(c, frame[c], _kind_of(c, column_types), c in excluded, n_rows, dash_cfg, analysis_cfg)
        for c in list(frame.columns)[:max_profiled]
    ]
    kpis = build_kpis(df, frame, profiles, column_types)
    correlation = build_correlation(frame, numeric_columns, analysis_cfg, int(dash_cfg.get("max_correlation_columns", 30)))
    scatter_columns = correlation["columns"] if correlation else [c for c in numeric_columns if safe_nunique(frame[c]) > 1]
    scatter = build_scatter(frame, scatter_columns, int(dash_cfg.get("scatter_sample_size", 1000)), int(dash_cfg.get("scatter_max_columns", 15)))
    alerts = build_alerts(profiles, kpis, results, correlation, analysis_cfg) if dash_cfg.get("include_alerts", True) else []
    date_columns = list(analysis_columns.get("datetime", [c for c in frame.columns if ptypes.is_datetime64_any_dtype(frame[c])]))
    timeseries = build_timeseries(frame, date_columns, numeric_columns, excluded, dash_cfg)
    if timeseries and dash_cfg.get("include_alerts", True):
        for item in timeseries["date_columns"]:
            gaps = item["gaps"]
            if gaps["significant"]:
                big = gaps["largest"][0]
                alerts.append(_alert(
                    "warning", "time_gap", f"Huecos en la serie de tiempo «{item['name']}»",
                    f"El mayor hueco entre registros dura {big['days']:.1f} días (de {big['from'][:10]} a {big['to'][:10]}); "
                    "el paso típico es mucho menor. Revisa la pestaña Series de tiempo.", [item["name"]],
                ))
        alerts.sort(key=lambda a: SEVERITIES.index(a["severity"]))
    title = str(dash_cfg.get("title") or cfg.get("project", {}).get("name") or "Dashboard EDA")

    return {
        "meta": {
            "title": title, "generated_at": meta.get("generated_at"), "dataset": str(meta.get("dataset_path", "")),
            "format": meta.get("file_format"), "config": str(meta.get("config_path", "")),
            "version": meta.get("project_version", ""), "profiled_columns": len(profiles),
            "total_columns": int(df.shape[1]), "default_theme": str(dash_cfg.get("default_theme", "auto")),
            "outlier_method": str(analysis_cfg.get("numeric", {}).get("outlier_method", "iqr")),
        },
        "kpis": kpis,
        "quality": build_quality(kpis, profiles),
        "alerts": alerts,
        "columns": profiles,
        "missing": build_missing_blocks(df),
        "correlation": correlation,
        "scatter": scatter,
        "timeseries": timeseries,
        "preview": build_preview(frame, int(dash_cfg.get("preview_rows", 50)), int(dash_cfg.get("preview_max_columns", 60))),
    }

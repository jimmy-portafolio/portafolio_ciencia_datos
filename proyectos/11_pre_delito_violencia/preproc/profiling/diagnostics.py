"""Diagnóstico inicial: SOLO mide y describe. No modifica el dataset.

Cada función recibe el DataFrame y devuelve tablas (DataFrames) con números.
Los umbrales de este módulo (IQR 1.5, |z| > 3, categoría rara < 1 %) son los de
uso habitual y sirven para DETECTAR. En la Fase 4 y 5, cada técnica de limpieza
tendrá sus propios umbrales configurables en el ``settings.yaml``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from preproc.config.loader import Settings
from preproc.detection import roles as R
from preproc.detection.type_detector import DetectionParams, _best_date_format, normalize_label
from preproc.categorical.suggestions import categorical_suggestions
from preproc.numeric.suggestions import numeric_suggestions
from preproc.temporal.suggestions import temporal_suggestions

logger = logging.getLogger(__name__)

IQR_FACTOR = 1.5
Z_LIMIT = 3.0
RARE_CATEGORY_PROP = 0.01
MAX_GROUP_ROWS = 50
MAX_PERIODS = 5_000_000  # protección: no construir rangos de fechas gigantes
_FREQ_CODES = ("D", "W", "M", "Q", "Y", "h")


@dataclass
class TemporalParsed:
    """Resultado de interpretar una columna como fecha (sin tocar el dataset)."""

    column: str
    fmt: str
    parsed: pd.Series          # datetime64, mismo índice que el dataset (NaT = ausente o inválida)
    n_non_null: int
    n_invalid: int
    frequency: str = "indeterminada"


@dataclass
class Diagnostics:
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    temporal: dict[str, TemporalParsed] = field(default_factory=dict)
    findings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# Generales
# --------------------------------------------------------------------------
def general_summary(df: pd.DataFrame) -> pd.DataFrame:
    n_rows, n_cols = df.shape
    nulls = int(df.isna().sum().sum())
    all_null = int((df.isna().all()).sum()) if n_rows else 0
    constant = int((df.nunique(dropna=True) <= 1).sum()) if n_rows else 0
    cells = n_rows * n_cols
    rows = [
        ("Filas", n_rows),
        ("Columnas", n_cols),
        ("Filas duplicadas exactas (repeticiones después de la primera)", int(df.duplicated().sum())),
        ("Columnas con todos los valores ausentes", all_null),
        ("Columnas constantes o vacías (0 o 1 valor distinto)", constant),
        ("Celdas ausentes (total)", nulls),
        ("Celdas ausentes (% del total)", round(100 * nulls / cells, 2) if cells else 0.0),
        ("Columnas con al menos un valor ausente", int((df.isna().any()).sum())),
    ]
    return pd.DataFrame(rows, columns=["indicador", "valor"])


def types_and_nulls(df: pd.DataFrame, detection: pd.DataFrame) -> pd.DataFrame:
    info = detection.set_index("columna")
    out = []
    for col in df.columns:
        n_null = int(df[col].isna().sum())
        out.append({
            "columna": col,
            "rol": info.at[col, "rol"],
            "dtype": str(df[col].dtype),
            "n_nulos": n_null,
            "pct_nulos": round(100 * n_null / len(df), 2) if len(df) else 0.0,
            "n_unicos": int(df[col].nunique(dropna=True)),
        })
    return pd.DataFrame(out)


def duplicates_table(df: pd.DataFrame, settings: Settings, ignore: tuple[str, ...] = ()) -> pd.DataFrame:
    """Duplicados. La "fila completa" no cuenta las columnas ``ignore`` (las marcas 0/1 que crea la limpieza podrían distinguir filas iguales)."""
    rows: list[dict[str, Any]] = []
    own = df.drop(columns=[c for c in ignore if c in df.columns])

    def add(kind: str, columns: list[str]) -> None:
        base = own if not columns else df
        mask_all = base.duplicated(subset=columns or None, keep=False)
        mask_extra = base.duplicated(subset=columns or None, keep="first")
        rows.append({
            "tipo": kind,
            "columnas": ", ".join(columns) if columns else "(fila completa)",
            "filas_repetidas": int(mask_extra.sum()),
            "filas_involucradas": int(mask_all.sum()),
        })

    add("fila completa", [])
    for col in settings.get("dataset.identificadores", []) or []:
        if col in df.columns:
            add("identificador repetido", [col])
    key = settings.get("limpieza.fechas.clave_temporal", []) or []
    if isinstance(key, list) and key and all(isinstance(k, str) and k in df.columns for k in key):
        add("clave temporal repetida", list(key))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Numéricas
# --------------------------------------------------------------------------
def _to_float(series: pd.Series) -> tuple[pd.Series, int, int]:
    """(valores como float, cantidad no convertible desde texto, cantidad guardada como texto)."""
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        return pd.to_numeric(series, errors="coerce").astype("float64"), 0, 0
    texts = series.dropna().astype(str).str.strip()
    texts = texts[texts != ""]
    converted = pd.to_numeric(texts, errors="coerce")
    out = pd.Series(np.nan, index=series.index, dtype="float64")
    out.loc[converted.index] = converted.astype("float64")
    return out, int(converted.isna().sum()), int(len(texts))


NUMERIC_TABLE_COLUMNS = [
    "columna", "n_validos", "n_nulos", "n_infinitos", "n_texto_no_numerico", "media", "desv_est", "minimo", "q1", "mediana", "q3",
    "maximo", "asimetria", "n_negativos", "n_ceros", "limite_iqr_inf", "limite_iqr_sup", "n_atipicos_iqr", "pct_atipicos_iqr",
    "n_atipicos_z",
]


def numeric_table(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    rows = []
    for col in columns:
        values, not_convertible, as_text = _to_float(df[col])
        arr = values.to_numpy(dtype="float64")
        n_inf = int(np.isinf(arr).sum())
        finite = values[np.isfinite(arr)]
        row: dict[str, Any] = {
            "columna": col,
            "n_validos": int(len(finite)),
            "n_nulos": int(df[col].isna().sum()),
            "n_infinitos": n_inf,
            "n_texto_no_numerico": not_convertible,
        }
        if len(finite):
            q1, med, q3 = (float(finite.quantile(q)) for q in (0.25, 0.5, 0.75))
            iqr = q3 - q1
            low, high = q1 - IQR_FACTOR * iqr, q3 + IQR_FACTOR * iqr
            std = float(finite.std()) if len(finite) > 1 else float("nan")
            z_out = int((np.abs((finite - finite.mean()) / std) > Z_LIMIT).sum()) if std and std == std and std > 0 else 0
            n_iqr = int(((finite < low) | (finite > high)).sum())
            row.update({
                "media": float(finite.mean()), "desv_est": std, "minimo": float(finite.min()),
                "q1": q1, "mediana": med, "q3": q3, "maximo": float(finite.max()),
                "asimetria": float(finite.skew()) if len(finite) > 2 else float("nan"),
                "n_negativos": int((finite < 0).sum()), "n_ceros": int((finite == 0).sum()),
                "limite_iqr_inf": low, "limite_iqr_sup": high,
                "n_atipicos_iqr": n_iqr, "pct_atipicos_iqr": round(100 * n_iqr / len(finite), 2),
                "n_atipicos_z": z_out,
            })
        rows.append(row)
    # Si ninguna columna tiene valores válidos, la tabla debe conservar igual todas sus columnas (vacías): los informes y el dashboard
    # las leen por nombre.
    return pd.DataFrame(rows, columns=NUMERIC_TABLE_COLUMNS)


# --------------------------------------------------------------------------
# Categóricas
# --------------------------------------------------------------------------
def categorical_tables(df: pd.DataFrame, columns: list[str], max_categories: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary, freq_rows = [], []
    for col in columns:
        series = df[col].dropna()
        texts = series.astype(str)
        texts = texts[texts.str.strip() != ""]
        n = len(texts)
        raw_counts = texts.value_counts()
        norm = texts.map(normalize_label)
        norm_counts = norm.value_counts()
        n_rare = int((norm_counts / n < RARE_CATEGORY_PROP).sum()) if n else 0
        mode_label = raw_counts.index[0] if len(raw_counts) else ""
        summary.append({
            "columna": col,
            "n_validos": n,
            "n_unicos": int(raw_counts.size),
            "n_unicos_normalizados": int(norm_counts.size),
            "inconsistencias_formato": int(raw_counts.size - norm_counts.size),
            "moda": f'"{mode_label}"',
            "moda_pct": round(100 * raw_counts.iloc[0] / n, 2) if n else 0.0,
            "categorias_raras_menos_1pct": n_rare,
        })
        # Etiquetas tal como están escritas: así se ven las inconsistencias ("la paz", "La Paz ").
        for label, count in raw_counts.head(max_categories).items():
            freq_rows.append({
                "columna": col, "categoria": f'"{label}"', "n": int(count),
                "pct": round(100 * count / n, 2),
            })
        if raw_counts.size > max_categories:
            rest = int(raw_counts.iloc[max_categories:].sum())
            freq_rows.append({
                "columna": col, "categoria": f"(otras {raw_counts.size - max_categories} categorías)",
                "n": rest, "pct": round(100 * rest / n, 2),
            })
    # Con columnas vacías (todo nulo) no hay filas de frecuencia: la tabla debe conservar sus columnas igual.
    return pd.DataFrame(summary), pd.DataFrame(freq_rows, columns=["columna", "categoria", "n", "pct"])


# --------------------------------------------------------------------------
# Temporales
# --------------------------------------------------------------------------
def infer_frequency(dates: pd.Series) -> str:
    """Frecuencia dominante a partir de la mediana de la separación entre fechas distintas."""
    unique = pd.Series(dates.dropna().unique()).sort_values()
    if len(unique) < 3:
        return "indeterminada"
    median_days = float(unique.diff().dropna().dt.total_seconds().median()) / 86400.0
    if 0.9 / 24 <= median_days <= 1.1 / 24:
        return "h"
    for code, low, high in (("D", 0.9, 1.1), ("W", 6.5, 7.5), ("M", 27, 32), ("Q", 88, 93), ("Y", 360, 370)):
        if low <= median_days <= high:
            return code
    return "irregular"


def _period_stats(dates: pd.Series, freq: str) -> tuple[int, int] | None:
    """(períodos esperados, períodos observados) entre la primera y la última fecha."""
    dates = dates.dropna()
    if dates.empty or freq not in _FREQ_CODES:
        return None
    periods = dates.dt.to_period(freq)
    expected = (periods.max() - periods.min()).n + 1
    if expected > MAX_PERIODS:
        return None
    return int(expected), int(periods.nunique())


def parse_temporal(df: pd.DataFrame, col: str, detection_row: pd.Series, params: DetectionParams) -> TemporalParsed | None:
    """Interpreta una columna como fecha SIN adivinar formatos: solo los de ``deteccion.formatos_fecha``."""
    series = df[col]
    if pd.api.types.is_datetime64_any_dtype(series):
        parsed = series.dt.tz_localize(None) if getattr(series.dt, "tz", None) is not None else series
        fmt = "(tipo fecha)"
        n_non_null = int(series.notna().sum())
    elif pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return None  # componente de fecha (año, mes…): no es una fecha completa
    else:
        texts = series.dropna().astype(str).str.strip()
        texts = texts[texts != ""]
        fmt = str(detection_row.get("formato_fecha", "") or "")
        if not fmt:
            fmt, ratio = _best_date_format(texts.head(params.max_filas_muestra), params.formatos_fecha)
            if ratio < 0.5:
                fmt = ""
        if not fmt:
            return TemporalParsed(col, "", pd.Series(pd.NaT, index=df.index, dtype="datetime64[us]"), int(len(texts)), int(len(texts)))
        converted = pd.to_datetime(texts, format=fmt, errors="coerce")
        parsed = pd.Series(pd.NaT, index=df.index, dtype="datetime64[us]")
        parsed.loc[converted.index] = converted.astype("datetime64[us]")
        n_non_null = int(len(texts))
    n_invalid = n_non_null - int(parsed.notna().sum())
    result = TemporalParsed(col, fmt, parsed, n_non_null, n_invalid)
    result.frequency = infer_frequency(parsed)
    return result


def _fmt_ts(ts: pd.Timestamp, all_values: pd.Series) -> str:
    """Muestra solo la fecha si ninguna fecha de la columna trae hora."""
    has_time = bool((all_values.dt.normalize() != all_values).any())
    return ts.strftime("%Y-%m-%d %H:%M:%S") if has_time else ts.strftime("%Y-%m-%d")


def temporal_tables(df: pd.DataFrame, parsed: dict[str, TemporalParsed], group_cols: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary, groups = [], []
    for col, tp in parsed.items():
        valid = tp.parsed.dropna()
        row: dict[str, Any] = {
            "columna": col, "formato": tp.fmt or "(no reconocido)",
            "n_no_nulos": tp.n_non_null, "n_invalidas": tp.n_invalid,
            "pct_invalidas": round(100 * tp.n_invalid / tp.n_non_null, 2) if tp.n_non_null else 0.0,
        }
        if len(valid):
            tz_free = valid
            row.update({
                "minimo": _fmt_ts(tz_free.min(), tz_free), "maximo": _fmt_ts(tz_free.max(), tz_free),
                "rango_dias": int((tz_free.max() - tz_free.min()).days),
                "ordenada_en_el_archivo": bool(valid.is_monotonic_increasing),
                "fechas_repetidas": int(valid.duplicated().sum()),
                "frecuencia_inferida": tp.frequency,
            })
            stats = _period_stats(valid, tp.frequency)
            if stats:
                row.update({"periodos_esperados": stats[0], "periodos_observados": stats[1],
                            "periodos_faltantes": stats[0] - stats[1]})
        elif tp.fmt == "":
            row["observacion"] = "Formato no reconocido: agrégalo en deteccion.formatos_fecha."
        summary.append(row)

        # Periodos faltantes por grupo (por ejemplo, por sucursal).
        if group_cols and tp.frequency in _FREQ_CODES:
            keys = df.loc[valid.index, group_cols]
            # Con una sola columna se agrupa por nombre (no por lista): así la clave es un valor simple
            # en cualquier versión de pandas.
            by = group_cols[0] if len(group_cols) == 1 else group_cols
            for gkey, idx in keys.groupby(by, observed=True, dropna=True).groups.items():
                if len(groups) >= MAX_GROUP_ROWS * max(1, len(parsed)):
                    break
                dates = valid.loc[idx]
                stats = _period_stats(dates, tp.frequency)
                if not stats:
                    continue
                label = " | ".join(map(str, gkey)) if isinstance(gkey, tuple) else str(gkey)
                groups.append({
                    "columna_fecha": col, "grupo": label, "frecuencia": tp.frequency,
                    "inicio": str(dates.min()), "fin": str(dates.max()),
                    "periodos_esperados": stats[0], "periodos_observados": stats[1],
                    "periodos_faltantes": stats[0] - stats[1], "fechas_repetidas": int(dates.duplicated().sum()),
                })
    return pd.DataFrame(summary), pd.DataFrame(groups)


# --------------------------------------------------------------------------
# Orquestación
# --------------------------------------------------------------------------
def _group_columns(df: pd.DataFrame, settings: Settings) -> list[str]:
    cols = settings.get("limpieza.fechas.agrupar_por", []) or []
    if isinstance(cols, list) and cols and all(isinstance(c, str) and c in df.columns for c in cols):
        return list(cols)
    return []


def build_diagnostics(df: pd.DataFrame, detection: pd.DataFrame, settings: Settings) -> Diagnostics:
    diag = Diagnostics()
    roles = detection.set_index("columna")["rol"]
    det_rows = detection.set_index("columna")
    params = DetectionParams.from_settings(settings)
    max_cats = int(settings.get("reportes.frecuencias_max_categorias", 15))

    t = diag.tables
    derived = tuple(detection.loc[detection["origen"] == "derivada", "columna"]) if "origen" in detection.columns else ()
    t["resumen_general"] = general_summary(df.drop(columns=[c for c in derived if c in df.columns]))   # sin las marcas 0/1: no son columnas del dataset
    t["tipos_y_nulos"] = types_and_nulls(df, detection)
    t["duplicados"] = duplicates_table(df, settings, ignore=derived)
    t["revision_manual"] = detection.loc[
        detection["rol"] == R.MANUAL_REVIEW, ["columna", "subtipo", "criterio", "observacion"]
    ].reset_index(drop=True)

    num_cols = [c for c in df.columns if roles[c] == R.NUMERIC]
    if num_cols:
        t["numericas"] = numeric_table(df, num_cols)
        t["sugerencias_numericas"] = numeric_suggestions(t["numericas"], t["tipos_y_nulos"])
    cat_cols = [c for c in df.columns if roles[c] == R.CATEGORICAL]
    if cat_cols:
        t["categoricas"], t["frecuencias_categoricas"] = categorical_tables(df, cat_cols, max_cats)
    cat_sug = categorical_suggestions(t.get("categoricas", pd.DataFrame()), t["tipos_y_nulos"], t["duplicados"])
    if len(cat_sug):
        t["sugerencias_categoricas"] = cat_sug

    temp_cols = [c for c in df.columns if roles[c] == R.TEMPORAL]
    for col in temp_cols:
        tp = parse_temporal(df, col, det_rows.loc[col], params)
        if tp is not None:
            diag.temporal[col] = tp
    if diag.temporal:
        t["temporales"], groups = temporal_tables(df, diag.temporal, _group_columns(df, settings))
        if not groups.empty:
            t["periodos_faltantes_por_grupo"] = groups
        tmp_sug = temporal_suggestions(t["temporales"], groups if not groups.empty else None)
        if len(tmp_sug):
            t["sugerencias_temporales"] = tmp_sug

    diag.findings = _findings(t)
    return diag


def _findings(t: dict[str, pd.DataFrame]) -> list[str]:
    out: list[str] = []
    tn = t["tipos_y_nulos"]
    with_nulls = tn[tn["n_nulos"] > 0]
    if len(with_nulls):
        worst = with_nulls.sort_values("pct_nulos", ascending=False).iloc[0]
        out.append(f"{len(with_nulls)} columna(s) tienen valores ausentes; la peor es '{worst['columna']}' ({worst['pct_nulos']}%).")
    dup = t["duplicados"]
    full = dup[dup["tipo"] == "fila completa"]["filas_repetidas"].iloc[0]
    if full:
        out.append(f"Hay {int(full)} fila(s) duplicadas exactas.")
    if "numericas" in t:
        num = t["numericas"]
        flagged = num[num.get("n_atipicos_iqr", 0) > 0] if "n_atipicos_iqr" in num else num.iloc[0:0]
        if len(flagged):
            out.append("Posibles valores atípicos (regla IQR) en: " + ", ".join(map(str, flagged["columna"])) + ". Solo se detectan; no se tocan.")
        inf_cols = num[num["n_infinitos"] > 0]["columna"].tolist()
        if inf_cols:
            out.append("Hay valores infinitos en: " + ", ".join(map(str, inf_cols)) + ".")
        neg = num[num.get("n_negativos", 0) > 0]["columna"].tolist() if "n_negativos" in num else []
        if neg:
            out.append("Hay valores negativos en: " + ", ".join(map(str, neg)) + " (confirma si son válidos para tu negocio).")
    if "categoricas" in t:
        cat = t["categoricas"]
        bad = cat[cat["inconsistencias_formato"] > 0]["columna"].tolist()
        if bad:
            out.append("Etiquetas escritas de varias formas (mayúsculas/espacios) en: " + ", ".join(map(str, bad)) + ".")
    if "temporales" in t:
        tt = t["temporales"]
        inv = tt[tt["n_invalidas"] > 0]["columna"].tolist()
        if inv:
            out.append("Fechas que no se pudieron interpretar en: " + ", ".join(map(str, inv)) + ".")
        if "periodos_faltantes" in tt:
            miss = tt[tt["periodos_faltantes"].fillna(0) > 0]["columna"].tolist()
            if miss:
                out.append("Periodos sin registros (huecos en la serie) en: " + ", ".join(map(str, miss)) + ". No se rellenan automáticamente.")
    rev = t["revision_manual"]
    if len(rev):
        out.append("Columnas que necesitan tu decisión de tipo: " + ", ".join(map(str, rev["columna"])) + ".")
    return out

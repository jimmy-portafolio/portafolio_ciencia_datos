"""Limpieza de fechas: texto -> fecha con un formato EXPLÍCITO.

- No se adivinan formatos: lo que no coincide con ``formato`` queda como fecha vacía (NaT) y se cuenta como inválido.
- ``zona_horaria``: las horas del dato se interpretan en esa zona (una hora que no existe o es ambigua por cambio de horario
  queda vacía y se cuenta).
- ``rango_esperado``: fechas fuera de [mínimo, máximo] se cuentan y se conservan, se marcan o se vuelven vacías. Nunca se borran filas.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from preproc.categorical.common import text_view
from preproc.temporal.common import FREQ_ALIAS, MAX_GRID_ROWS, TemporalConfigError, is_datetime, wall_time

SUFFIX_INVALID = "invalida"
SUFFIX_OUT_OF_RANGE = "fuera_de_rango"
KEY_FLAG = "es_clave_temporal_repetida"


def _fmt_stamp(ts: pd.Timestamp, with_time: bool) -> str:
    return ts.strftime("%Y-%m-%d %H:%M:%S") if with_time else ts.strftime("%Y-%m-%d")


def parse_column(series: pd.Series, column: str, spec: dict[str, Any]) -> tuple[pd.Series, dict[str, pd.Series], dict[str, Any]]:
    """Devuelve (columna como fecha, indicadores {sufijo: serie 0/1}, resumen)."""
    info: dict[str, Any] = {
        "columna": column, "formato": "", "zona_horaria": spec.get("zona_horaria") or "", "n_no_nulos": 0, "n_convertidas": 0,
        "n_invalidas": 0, "n_hora_no_valida": 0, "minimo": "", "maximo": "", "rango_esperado": "", "n_fuera_de_rango": 0,
        "accion_fuera_de_rango": "", "nota": "",
    }
    flags: dict[str, pd.Series] = {}
    zone = spec.get("zona_horaria")

    if is_datetime(series):
        parsed = series
        info["formato"] = "(ya era fecha)"
        info["n_no_nulos"] = int(series.notna().sum())
        n_invalid = 0
    elif pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        raise TemporalConfigError(
            f"La columna '{column}' es numérica ({series.dtype}), no texto ni fecha. limpieza.fechas solo convierte texto con un "
            "formato (por ejemplo \"2025-01-31\") o columnas que ya son fecha.")
    else:
        fmt = spec.get("formato")
        if not fmt:
            raise TemporalConfigError(
                f"La columna '{column}' es texto y falta su 'formato' en limpieza.fechas.por_columna.{column}. "
                "La plantilla no adivina formatos: escribe, por ejemplo, formato: \"%Y-%m-%d\".")
        texts = text_view(series).str.strip()
        texts = texts.mask(texts.notna() & (texts == ""), pd.NA)
        converted = pd.to_datetime(texts.astype(object).where(texts.notna(), None), format=fmt, errors="coerce")
        if not is_datetime(converted):
            raise TemporalConfigError(
                f"El formato '{fmt}' de '{column}' produce zonas horarias distintas en la misma columna. Quita %z del formato "
                "y usa la clave 'zona_horaria'.")
        bad = texts.notna() & converted.isna()
        n_invalid = int(bad.sum())
        parsed = converted
        info["formato"] = fmt
        info["n_no_nulos"] = int(texts.notna().sum())
        if spec.get("marcar_invalidas", True) and n_invalid:
            flags[SUFFIX_INVALID] = bad.astype("int8")

    info["n_invalidas"] = n_invalid

    if zone:
        if getattr(parsed.dt, "tz", None) is None:
            localized = parsed.dt.tz_localize(zone, ambiguous="NaT", nonexistent="NaT")
            info["n_hora_no_valida"] = int((parsed.notna() & localized.isna()).sum())
            parsed = localized
        else:
            parsed = parsed.dt.tz_convert(zone)
            info["nota"] = "ya tenía zona horaria: se convirtió a la indicada"

    info["n_convertidas"] = int(parsed.notna().sum())

    wall = wall_time(parsed)
    valid = wall.dropna()
    if len(valid):
        with_time = bool((valid.dt.normalize() != valid).any())
        info["minimo"], info["maximo"] = _fmt_stamp(valid.min(), with_time), _fmt_stamp(valid.max(), with_time)

    rng = spec.get("rango_esperado")
    if rng is not None:
        lo = pd.Timestamp(rng[0]) if rng[0] is not None else None
        hi = pd.Timestamp(rng[1]) if rng[1] is not None else None
        out = pd.Series(False, index=series.index)
        if lo is not None:
            out |= (wall < lo).fillna(False)
        if hi is not None:
            out |= (wall > hi).fillna(False)
        action = spec.get("accion_fuera_de_rango", "marcar")
        info["rango_esperado"] = f"{rng[0] if rng[0] is not None else '…'} a {rng[1] if rng[1] is not None else '…'}"
        info["accion_fuera_de_rango"] = action
        info["n_fuera_de_rango"] = int(out.sum())
        if action == "marcar":
            flags[SUFFIX_OUT_OF_RANGE] = out.astype("int8")
        elif action == "a_nulo" and out.any():
            parsed = parsed.mask(out)
    return parsed, flags, info


def key_duplicates(df: pd.DataFrame, columns: list[str]) -> pd.Series:
    """True en las filas que repiten una clave ya vista (la primera aparición no se marca).

    Una fila con algún campo de la clave vacío (fecha inválida, grupo nulo) NO cuenta: una clave desconocida no se puede
    comparar, así que no es "repetida".
    """
    complete = df[columns].notna().all(axis=1)
    repeated = df.duplicated(subset=columns, keep="first")
    return repeated & complete


def missing_periods_table(parsed: pd.Series, column: str, freq_name: str, group_values: dict[Any, np.ndarray] | None = None
                          ) -> pd.DataFrame:
    """Periodos esperados / observados / faltantes por grupo (o en total). NO rellena nada."""
    alias = FREQ_ALIAS[freq_name]
    wall = wall_time(parsed)
    rows: list[dict[str, Any]] = []
    groups = group_values if group_values is not None else {"(todo el dataset)": np.arange(len(wall))}
    for label, positions in groups.items():
        part = wall.iloc[positions].dropna()
        if part.empty:
            continue
        ords = part.dt.to_period(alias).array.asi8
        expected = int(ords.max() - ords.min() + 1)
        if expected > MAX_GRID_ROWS:
            raise TemporalConfigError(f"'{column}': el rango de fechas abarca {expected:,} periodos de frecuencia {freq_name}; "
                                      "revisa la frecuencia o el rango.")
        observed = int(np.unique(ords).size)
        rows.append({
            "columna": column, "grupo": label if isinstance(label, str) else " | ".join(map(str, np.atleast_1d(label))),
            "frecuencia": freq_name, "inicio": str(part.min()), "fin": str(part.max()),
            "periodos_esperados": expected, "periodos_observados": observed, "periodos_faltantes": expected - observed,
            "filas_en_periodo_repetido": int(len(ords) - observed),
        })
    return pd.DataFrame(rows)

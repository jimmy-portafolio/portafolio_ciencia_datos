"""Pasos del módulo temporal (Fase 6). Los orquesta ``preproc.core.data_stages``.

``dates_cleaning_step``           -> limpieza: texto a fecha, rango esperado, zona horaria, claves repetidas y periodos faltantes.

Mismos principios que los demás módulos: se valida TODO antes de cambiar nada, nunca se modifica ``ctx.df_raw``, las columnas
nuevas se anotan como "derivada" y en los registros solo van cantidades (no fechas ni valores).
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from preproc.core.context import PipelineContext
from preproc.core.report_sections import add_section as _add_section
from preproc.detection import roles as R
from preproc.temporal.common import TemporalConfigError, is_datetime, new_column_name, require_columns
from preproc.temporal.dates import KEY_FLAG, key_duplicates, missing_periods_table, parse_column

logger = logging.getLogger(__name__)

# Roles con los que una columna puede convertirse a fecha si el usuario la nombra (lo que escribes manda sobre la detección).
DATE_OK_ROLES = (R.TEMPORAL, R.UNCLASSIFIED, R.MANUAL_REVIEW, R.CATEGORICAL)


def add_section(ctx, key, title, table, note="", md_rows=30):
    _add_section(ctx, "temporal", key, title, table, note, md_rows)


def _warn(ctx: PipelineContext, message: str) -> None:
    logger.warning(message)
    ctx.warnings.append(message)


def _on(ctx: PipelineContext, path: str) -> bool:
    return bool(ctx.settings.get(f"{path}.activar", False))


def _register(ctx: PipelineContext, name: str, how: str) -> None:
    ctx.derived_columns[name] = how
    ctx.column_roles[name] = R.DERIVED


def _group_labels(df: pd.DataFrame, cols: list[str]) -> dict[Any, np.ndarray]:
    by: Any = cols[0] if len(cols) == 1 else list(cols)
    return {k: v for k, v in df.groupby(by, sort=True, dropna=True).indices.items()}


# --------------------------------------------------------------------------
# Limpieza de fechas
# --------------------------------------------------------------------------
def validate_dates_cleaning(ctx: PipelineContext, df: pd.DataFrame) -> list[str]:
    if not _on(ctx, "limpieza.fechas"):
        return []
    s = ctx.settings
    plan = dict(s.get("limpieza.fechas.por_columna", {}) or {})
    problems = require_columns(df, list(plan), "limpieza.fechas")
    for col, spec in plan.items():
        if col not in df.columns:
            continue
        role = ctx.column_roles.get(col, R.UNCLASSIFIED)
        if role not in DATE_OK_ROLES:
            problems.append(f"limpieza.fechas: la columna '{col}' no se puede tratar como fecha. Su tipo es '{role}'. "
                            "Si sí es una fecha, escríbela en variables.temporales; si no, quítala de este bloque.")
        elif not is_datetime(df[col]) and not (spec or {}).get("formato") and not (
                pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col])):
            problems.append(f"limpieza.fechas: la columna '{col}' es texto y falta su 'formato' (por ejemplo \"%Y-%m-%d\"). "
                            "La plantilla no adivina formatos.")
    extra = list(s.get("limpieza.fechas.clave_temporal", []) or []) + list(s.get("limpieza.fechas.agrupar_por", []) or [])
    problems += require_columns(df, extra, "limpieza.fechas")
    return problems


def dates_cleaning_step(ctx: PipelineContext) -> None:
    if not _on(ctx, "limpieza.fechas"):
        return
    assert ctx.df is not None
    s = ctx.settings
    start = ctx.df
    plan = {c: dict(spec or {}) for c, spec in (s.get("limpieza.fechas.por_columna", {}) or {}).items()}
    df = start.copy()
    rows: list[dict[str, Any]] = []
    missing_tables: list[pd.DataFrame] = []
    group_cols = list(s.get("limpieza.fechas.agrupar_por", []) or [])
    taken = set(df.columns)

    for col in [c for c in df.columns if c in plan]:  # orden del dataset: el orden del YAML no cambia el resultado
        spec = plan[col]
        parsed, flags, info = parse_column(start[col], col, spec)
        df[col] = parsed
        ctx.column_roles[col] = R.TEMPORAL
        for suffix, series in flags.items():
            name = new_column_name(df, col, suffix, taken)
            df[name] = series
            taken.add(name)
            _register(ctx, name, "indicador de fecha inválida" if suffix == "invalida" else "indicador de fecha fuera de rango")
        info["indicadores"] = ", ".join(f"{col}__{k}" for k in flags)
        rows.append(info)
        # Con indicador la pérdida queda a la vista (columna + informe): basta un aviso en el log. Sin indicador, es un aviso fuerte.
        if info["n_invalidas"] and "invalida" in flags:
            logger.info("'%s': %d texto(s) no coinciden con el formato; quedaron vacíos y marcados en '%s__invalida'.", col,
                        info["n_invalidas"], col)
        elif info["n_invalidas"]:
            _warn(ctx, f"'{col}': {info['n_invalidas']} texto(s) no coinciden con el formato '{info['formato']}' y quedaron como fecha vacía "
                       "(revisa el formato o los datos).")
        if info["n_fuera_de_rango"] and "fuera_de_rango" in flags:
            logger.info("'%s': %d fecha(s) fuera del rango esperado; marcadas en '%s__fuera_de_rango'.", col,
                        info["n_fuera_de_rango"], col)
        elif info["n_fuera_de_rango"]:
            _warn(ctx, f"'{col}': {info['n_fuera_de_rango']} fecha(s) fuera del rango esperado ({info['rango_esperado']}); acción: "
                       f"{info['accion_fuera_de_rango']}.")
        if info["n_hora_no_valida"]:
            _warn(ctx, f"'{col}': {info['n_hora_no_valida']} hora(s) no existen o son ambiguas en la zona '{info['zona_horaria']}' "
                       "(cambio de horario) y quedaron vacías.")
        ctx.tlog.add("temporal.dates", "convertir_texto_a_fecha", column=col,
                     params={"formato": info["formato"], "zona_horaria": info["zona_horaria"] or None,
                             "invalidas": info["n_invalidas"], "fuera_de_rango": info["n_fuera_de_rango"]},
                     rows_affected=info["n_convertidas"], detail=info["nota"])
        if spec.get("frecuencia"):
            labels = _group_labels(df, group_cols) if group_cols else None
            table = missing_periods_table(parsed, col, spec["frecuencia"], labels)
            if len(table):
                missing_tables.append(table)

    key_cols = list(s.get("limpieza.fechas.clave_temporal", []) or [])
    if key_cols:
        mask = key_duplicates(df, key_cols)
        n = int(mask.sum())
        action = s.get("limpieza.fechas.duplicados_clave", "reportar")
        if action == "marcar":
            if KEY_FLAG in df.columns:
                raise TemporalConfigError(f"No se puede crear la columna '{KEY_FLAG}' porque ya existe. La plantilla nunca sobrescribe columnas.")
            df[KEY_FLAG] = mask.astype("int8")
            _register(ctx, KEY_FLAG, "indicador de clave temporal repetida")
        if n:
            _warn(ctx, f"Se encontraron {n} fila(s) con la clave temporal repetida ({', '.join(key_cols)}); acción: {action}. "
                       "Para borrarlas usa limpieza.duplicados (con autorización).")
        ctx.tlog.add("temporal.dates", "clave_temporal_repetida", params={"columnas": key_cols, "repetidas": n, "accion": action},
                     rows_affected=n, detail="")
        add_section(ctx, "temporal_claves", "Clave temporal repetida",
                    pd.DataFrame([{"clave": ", ".join(key_cols), "filas": int(len(df)), "n_repetidas": n, "accion": action}]),
                    "Una fila repite la clave si otra anterior tiene la misma combinación (la primera no se cuenta). Nunca se borran filas aquí.")

    if rows:
        add_section(ctx, "temporal_fechas", "Conversión y revisión de fechas", pd.DataFrame(rows),
                    "Las fechas que no coinciden con el formato quedan vacías (no se adivina). 'minimo' y 'maximo' son las fechas extremas "
                    "ya convertidas; sirven para detectar fechas imposibles.")
    if missing_tables:
        add_section(ctx, "temporal_periodos_faltantes", "Periodos faltantes (solo reporte)", pd.concat(missing_tables, ignore_index=True),
                    "Periodos esperados entre la primera y la última fecha de cada grupo. Solo es un reporte: la plantilla no rellena ni "
                    "agrega filas.")
    ctx.df = df
    logger.info("Limpieza de fechas terminada: %d columna(s).", len(rows))

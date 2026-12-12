"""Utilidades compartidas por los pasos temporales (Fase 6).

Mismas reglas que los demás módulos: nunca se modifica el DataFrame recibido, nunca se pisa una columna y en los
registros solo van cantidades (no fechas ni valores de filas).
"""

from __future__ import annotations

import pandas as pd

from preproc.utils.errors import PreprocError
from preproc.utils.helpers import suggest

# Frecuencia (como se escribe en el YAML) -> alias de periodo de pandas. Las semanas van de lunes a domingo (como las semanas ISO).
FREQ_ALIAS = {"diaria": "D", "semanal": "W-SUN", "mensual": "M", "trimestral": "Q-DEC", "anual": "Y", "horaria": "h"}
MAX_GRID_ROWS = 2_000_000   # protección: el reporte de periodos faltantes se omite si habría más periodos que esto


class TemporalConfigError(PreprocError):
    """La configuración temporal no es compatible con los datos."""


def new_column_name(df_or_cols, source: str, suffix: str, taken: set[str] | None = None) -> str:
    """Nombre ``<fuente>__<sufijo>``; falla si ya existe (nunca se sobrescribe una columna)."""
    existing = set(df_or_cols.columns) if hasattr(df_or_cols, "columns") else set(df_or_cols)
    name = f"{source}__{suffix}"
    if name in existing or (taken and name in taken):
        raise TemporalConfigError(
            f"No se puede crear la columna '{name}' porque ya existe (en el dataset o entre las columnas nuevas). "
            "La plantilla nunca sobrescribe columnas: renombra o quita esa columna."
        )
    return name


def is_datetime(series: pd.Series) -> bool:
    return pd.api.types.is_datetime64_any_dtype(series)


def wall_time(series: pd.Series) -> pd.Series:
    """La fecha-hora "como se lee en el reloj" (sin zona horaria). Con zona horaria, es la hora local de esa zona."""
    if getattr(series.dt, "tz", None) is not None:
        return series.dt.tz_localize(None)
    return series


def missing_hint(name: str, columns) -> str:
    hint = suggest(name, list(columns))
    return f" ¿Quisiste decir '{hint}'?" if hint else ""


def require_columns(df: pd.DataFrame, columns: list[str], where: str) -> list[str]:
    """Problemas (lista de textos) de columnas que no existen."""
    problems = []
    for col in columns:
        if col not in df.columns:
            problems.append(f"{where}: la columna '{col}' no existe en el dataset.{missing_hint(col, df.columns)}")
    return problems

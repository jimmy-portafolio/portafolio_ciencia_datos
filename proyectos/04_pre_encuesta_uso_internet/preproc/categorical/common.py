"""Utilidades compartidas por los pasos categóricos (Fase 5).

Mismas reglas que el módulo numérico: nunca se modifica el DataFrame recibido, nunca se pisa una columna
y en los registros solo van cantidades (no valores de filas ni nombres de categorías).
"""

from __future__ import annotations

import pandas as pd

from preproc.detection import roles as R
from preproc.utils.errors import PreprocError
from preproc.utils.helpers import suggest

SUFFIX_NULL_FLAG = "era_nulo"
DUPLICATE_FLAG = "es_duplicado"


class CategoricalConfigError(PreprocError):
    """La configuración categórica no es compatible con los datos."""


def new_column_name(df_or_cols, source: str, suffix: str, taken: set[str] | None = None) -> str:
    """Nombre ``<fuente>__<sufijo>``; falla si ya existe (nunca se sobrescribe una columna)."""
    existing = set(df_or_cols.columns) if hasattr(df_or_cols, "columns") else set(df_or_cols)
    name = f"{source}__{suffix}"
    if name in existing or (taken and name in taken):
        raise CategoricalConfigError(
            f"No se puede crear la columna '{name}' porque ya existe (en el dataset o entre las columnas nuevas). "
            "La plantilla nunca sobrescribe columnas: renombra o quita esa columna."
        )
    return name


def is_text_dtype(series: pd.Series) -> bool:
    return pd.api.types.is_string_dtype(series) or isinstance(series.dtype, pd.CategoricalDtype)


def text_view(series: pd.Series) -> pd.Series:
    """Las etiquetas como texto (nulos intactos). Un 3 entero se ve como "3"."""
    if isinstance(series.dtype, pd.CategoricalDtype):
        series = series.astype(object)
    return series.astype("string")


def require_categorical(df: pd.DataFrame, roles: dict[str, str], columns: list[str], where: str) -> None:
    """Comprueba que cada columna existe y puede recibir un tratamiento categórico."""
    problems: list[str] = []
    for col in columns:
        if col not in df.columns:
            hint = suggest(col, list(df.columns))
            extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
            problems.append(f"{where}: la columna '{col}' no existe en el dataset.{extra}")
            continue
        role = roles.get(col, R.UNCLASSIFIED)
        if role in (R.CATEGORICAL, R.UNCLASSIFIED):
            continue
        if role == R.MANUAL_REVIEW:
            fix = "Decide su tipo y escríbela en variables.categoricas (si de verdad es una categoría)."
        else:
            fix = (f"Su tipo es '{role}', no 'categorica'. Si sí es una categoría, escríbela en variables.categoricas; "
                   "si no, quítala de este bloque.")
        problems.append(f"{where}: la columna '{col}' no se puede tratar como categoría. {fix}")
    if problems:
        raise CategoricalConfigError("\n".join(problems))


def categorical_columns(df: pd.DataFrame, roles: dict[str, str]) -> list[str]:
    """Todas las columnas con rol categórica (el valor por defecto de ``columnas: []``)."""
    return [c for c in df.columns if roles.get(c) == R.CATEGORICAL]

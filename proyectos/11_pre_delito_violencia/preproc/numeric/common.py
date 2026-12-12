"""Utilidades compartidas por los pasos numéricos (Fase 4).

Reglas que se cumplen en todo el módulo:
- Nunca se modifica el DataFrame que se recibe: cada paso devuelve uno nuevo.
- Nunca se pisa una columna existente al crear una nueva (se detiene con un error claro).
- En los registros solo se guardan cantidades y parámetros, no valores de filas.
"""

from __future__ import annotations

import pandas as pd

from preproc.detection import roles as R
from preproc.utils.errors import PreprocError
from preproc.utils.helpers import suggest

# Sufijos de las columnas nuevas (siempre "<columna>__<sufijo>").
SUFFIX_NULL_FLAG = "era_nulo"
SUFFIX_OUTLIER_FLAG = "atipico"
SUFFIX_NOT_CONVERTIBLE = "no_convertible"


class NumericConfigError(PreprocError):
    """La configuración numérica no es compatible con los datos (columna que no existe, no numérica…)."""


def is_numeric_dtype(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def new_column_name(df: pd.DataFrame, source: str, suffix: str) -> str:
    """Nombre ``<fuente>__<sufijo>``; falla si ya existe (nunca se sobrescribe una columna)."""
    name = f"{source}__{suffix}"
    if name in df.columns:
        raise NumericConfigError(
            f"No se puede crear la columna '{name}' porque ya existe en el dataset. "
            "La plantilla nunca sobrescribe columnas: renombra o quita esa columna del dataset."
        )
    return name


def finite_values(series: pd.Series) -> pd.Series:
    """Valores válidos: sin nulos y sin infinitos."""
    s = series.dropna()
    return s[~s.isin([float("inf"), float("-inf")])]


def has_infinite(series: pd.Series) -> bool:
    return bool(series.isin([float("inf"), float("-inf")]).any())


def require_columns(df: pd.DataFrame, roles: dict[str, str], columns: list[str], where: str, *,
                    allow_text: bool = False, will_be_numeric: frozenset[str] = frozenset()) -> None:
    """Comprueba que cada columna existe y puede recibir un tratamiento numérico.

    ``allow_text=True`` (conversión de texto a número): se acepta una columna de texto, y también
    la que la detección dejó en ``revision_manual`` porque tenía texto mezclado con números.
    ``will_be_numeric``: columnas de texto que un paso anterior (conversión) va a volver numéricas.
    """
    problems: list[str] = []
    for col in columns:
        if col not in df.columns:
            hint = suggest(col, list(df.columns))
            extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
            problems.append(f"{where}: la columna '{col}' no existe en el dataset.{extra}")
            continue
        role = roles.get(col, R.UNCLASSIFIED)
        allowed = {R.NUMERIC, R.UNCLASSIFIED, R.DERIVED}
        if allow_text or col in will_be_numeric:
            allowed.add(R.MANUAL_REVIEW)
        if role not in allowed:
            if role == R.MANUAL_REVIEW:
                fix = "Decide su tipo y escríbela en variables.numericas (si de verdad es una cantidad)."
            else:
                fix = (f"Su tipo es '{role}', no 'numerica'. Si sí es una cantidad, escríbela en variables.numericas; "
                       "si no, quítala de este bloque.")
            problems.append(f"{where}: la columna '{col}' no se puede tratar como número. {fix}")
            continue
        if not allow_text and col not in will_be_numeric and not is_numeric_dtype(df[col]):
            problems.append(
                f"{where}: la columna '{col}' está guardada como texto. Primero conviértela con "
                f"limpieza.conversion_numerica (por_columna: {col}: {{}})."
            )
    if problems:
        raise NumericConfigError("\n".join(problems) if len(problems) > 1 else problems[0])

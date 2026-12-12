"""Limpieza de etiquetas categóricas.

Orden dentro de una columna (fijo, para que el resultado sea predecible):
    1) espacios      quitar espacios al inicio/final y repetidos en medio; un texto en blanco pasa a nulo
    2) mapa          reemplazos EXACTOS que escribió el usuario (distingue mayúsculas; no hay "parecidos")
    3) mayúsculas    titulo / mayusculas / minusculas
    4) nulos         constante / moda / conservar / eliminar_controlado
    5) raras         juntar categorías poco frecuentes en una etiqueta

Nada se "adivina": el mapa solo corrige lo que está escrito en el YAML.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from preproc.categorical.common import (
    SUFFIX_NULL_FLAG, CategoricalConfigError, new_column_name, text_view,
)

_SPACES = re.compile(r"\s+")
_INVISIBLE = re.compile("[\u200b\u2060\ufeff]")


_CONNECTORS = frozenset({"de", "del", "la", "las", "el", "los", "y", "e", "o", "u"})


def _title(text: str) -> str:
    """Primera letra de cada palabra en mayúscula y el resto en minúscula ("la PAZ" -> "La Paz").

    Los conectores del español (de, la, del, y…) quedan en minúscula salvo al inicio:
    "santa cruz DE LA sierra" -> "Santa Cruz de la Sierra".
    """
    words = text.split(" ")
    out = []
    for i, word in enumerate(words):
        low = word.lower()
        out.append(low if i > 0 and low in _CONNECTORS else word[:1].upper() + low[1:])
    return " ".join(out)


def clean_labels(series: pd.Series, *, spaces: bool, mapping: dict[str, str] | None, case: str | None
                 ) -> tuple[pd.Series, dict[str, Any]]:
    """Aplica espacios -> mapa -> mayúsculas. Devuelve (serie nueva, estadísticas)."""
    original = text_view(series)
    current = original.copy()
    stats: dict[str, Any] = {"n_cambiados_espacios": 0, "n_vacios_a_nulo": 0, "n_cambiados_mapa": 0,
                             "n_cambiados_mayusculas": 0, "claves_mapa_sin_uso": []}

    if spaces:
        # Además de los espacios: "José" escrito con la tilde como letra aparte (NFD, típico de Mac/Excel) y "José" normal (NFC) se
        # ven idénticos pero contaban como dos categorías; y los caracteres invisibles de ancho cero tampoco se ven. Se unifican.
        stripped = (current.str.normalize("NFC").str.replace(_INVISIBLE, "", regex=True)
                    .str.strip().str.replace(_SPACES, " ", regex=True))
        blank = stripped.notna() & (stripped == "")
        stats["n_vacios_a_nulo"] = int(blank.sum())
        stripped = stripped.mask(blank, pd.NA)
        stats["n_cambiados_espacios"] = int(_changed(current, stripped).sum())
        current = stripped

    if mapping:
        present = set(current.dropna().unique())
        stats["claves_mapa_sin_uso"] = [k for k in mapping if k not in present]
        mapped = current.map(lambda v: mapping.get(v, v) if pd.notna(v) else v).astype("string")
        stats["n_cambiados_mapa"] = int(_changed(current, mapped).sum())
        current = mapped

    if case:
        if case == "titulo":
            cased = current.map(lambda v: _title(v) if pd.notna(v) else v).astype("string")
        elif case == "mayusculas":
            cased = current.str.upper()
        else:
            cased = current.str.lower()
        stats["n_cambiados_mayusculas"] = int(_changed(current, cased).sum())
        current = cased

    stats["n_categorias_antes"] = int(original.nunique())
    stats["n_categorias_despues"] = int(current.nunique())
    changed_any = bool(_changed(original, current).any())
    if not changed_any:
        return series, stats  # sin cambios: se conserva la columna tal cual (y su tipo)
    out = current.astype(series.dtype) if _is_plain_text(series) else current
    return out, stats


def _is_plain_text(series: pd.Series) -> bool:
    return pd.api.types.is_string_dtype(series) and not isinstance(series.dtype, pd.CategoricalDtype)


def _changed(a: pd.Series, b: pd.Series) -> pd.Series:
    """True donde el valor cambió (un nulo que sigue nulo no cuenta como cambio)."""
    both_null = a.isna() & b.isna()
    return ~both_null & ~((a == b).fillna(False))


# --------------------------------------------------------------------------
# Nulos
# --------------------------------------------------------------------------
def fill_nulls(series: pd.Series, spec: dict[str, Any], column: str) -> tuple[pd.Series, pd.Series, dict[str, Any]]:
    """Devuelve (serie, filas_a_eliminar, resumen)."""
    strategy = spec["estrategia"]
    text = text_view(series)
    missing = text.isna()
    n_missing = int(missing.sum())
    info: dict[str, Any] = {"columna": column, "estrategia": strategy, "n_nulos_antes": n_missing, "n_imputados": 0,
                            "n_a_eliminar": 0, "parametro": ""}
    drop = pd.Series(False, index=series.index)
    if n_missing == 0 or strategy == "conservar":
        info["parametro"] = "sin nulos" if n_missing == 0 else "se conservan los nulos"
        return series, drop, info
    if strategy == "eliminar_controlado":
        drop = missing
        info["n_a_eliminar"] = n_missing
        info["parametro"] = "filas eliminadas (autorizado)"
        return series, drop, info
    if strategy == "constante":
        value = spec["valor"]
        info["parametro"] = f"constante = {value!r}"
    else:  # moda
        counts = text.dropna().value_counts()
        if counts.empty:
            raise CategoricalConfigError(f"La columna '{column}' no tiene ningún valor válido: no se puede calcular la moda.")
        top = counts[counts == counts.max()].index
        value = sorted(top)[0]  # empate: gana el primero en orden alfabético
        info["parametro"] = f"moda = {value!r}" + (" (hubo empate: gana el primero alfabético)" if len(top) > 1 else "")
    filled = text.fillna(value)
    info["n_imputados"] = n_missing
    out = filled.astype(series.dtype) if _is_plain_text(series) else filled
    return out, drop, info


def add_null_flag(df: pd.DataFrame, original: pd.Series, column: str) -> str:
    name = new_column_name(df, column, SUFFIX_NULL_FLAG)
    df[name] = text_view(original).isna().astype("int8")
    return name


# --------------------------------------------------------------------------
# Categorías raras
# --------------------------------------------------------------------------
def group_rare(series: pd.Series, min_freq: float, label: str, column: str
               ) -> tuple[pd.Series, pd.DataFrame, str]:
    """Junta en ``label`` las categorías con frecuencia < ``min_freq``. Devuelve (serie, tabla, aviso)."""
    text = text_view(series)
    counts = text.dropna().value_counts()
    total = int(counts.sum())
    empty = pd.DataFrame(columns=["columna", "categoria", "n", "proporcion"])
    if total == 0:
        return series, empty, f"'{column}' no tiene valores: no hay categorías que agrupar."
    props = counts / total
    rare = props[props < min_freq]
    if len(rare) == 0:
        return series, empty, ""
    if len(rare) == 1:
        return series, empty, (f"'{column}': solo 1 categoría es rara; agruparla solo la renombraría a '{label}'. No se cambió nada.")
    if len(rare) == len(props):
        return series, empty, (f"'{column}': TODAS las categorías son raras con frecuencia_minima={min_freq}; agruparlas dejaría "
                               "una sola categoría. No se cambió nada (baja frecuencia_minima).")
    warning = ""
    if label in set(counts.index) and label not in rare.index:
        warning = (f"'{column}': ya existía una categoría llamada '{label}'; las raras se sumaron a ella.")
    table = pd.DataFrame({"columna": column, "categoria": rare.index, "n": counts[rare.index].to_numpy(dtype=int),
                          "proporcion": rare.to_numpy(dtype=float).round(6)})
    out = text.where(~text.isin(set(rare.index)), label)
    out = out.astype(series.dtype) if _is_plain_text(series) else out
    return out, table, warning

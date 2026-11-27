"""Filas duplicadas: DETECTAR y TRATAR por separado.

Una fila es "duplicada" si repite a otra (todas las columnas, o solo las de ``subset``). La primera
aparición (o la última, según ``conservar``) se considera la original y NO se marca.

- accion "marcar":   agrega ``es_duplicado`` (0/1). No se borra nada.
- accion "eliminar": borra las repeticiones; exige ``autorizar_eliminacion: true``.

Los nulos se consideran iguales entre sí (dos filas con el mismo nulo en la misma columna coinciden).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from preproc.categorical.common import DUPLICATE_FLAG, CategoricalConfigError
from preproc.utils.helpers import suggest


def find_duplicate_rows(df: pd.DataFrame, subset: list[str], keep: str) -> pd.Series:
    """Máscara: True en las repeticiones (no en la fila que se conserva)."""
    missing = [c for c in subset if c not in df.columns]
    if missing:
        hints = []
        for c in missing:
            h = suggest(c, list(df.columns))
            hints.append(f"'{c}'" + (f" (¿'{h}'?)" if h else ""))
        raise CategoricalConfigError(f"limpieza.duplicados.subset: no existe(n) la(s) columna(s) {', '.join(hints)}.")
    return df.duplicated(subset=subset or None, keep=keep)


def handle_duplicates(df: pd.DataFrame, spec: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    """Devuelve (df nuevo, resumen, filas eliminadas con columnas fila_original y motivo)."""
    subset = list(spec.get("subset", []) or [])
    keep = spec.get("conservar", "first")
    action = spec.get("accion", "marcar")
    repeated = find_duplicate_rows(df, subset, keep)
    involved = df.duplicated(subset=subset or None, keep=False)
    n = int(repeated.sum())
    info: dict[str, Any] = {
        "criterio": ", ".join(subset) if subset else "fila completa", "conservar": keep, "accion": action,
        "n_filas": int(len(df)), "n_repeticiones": n, "n_filas_involucradas": int(involved.sum()), "n_tratadas": 0, "nota": "",
    }
    deleted = pd.DataFrame(columns=["fila_original", "motivo"])
    result = df.copy()
    if action == "marcar":
        if DUPLICATE_FLAG in result.columns:
            raise CategoricalConfigError(
                f"No se puede crear la columna '{DUPLICATE_FLAG}' porque ya existe. La plantilla nunca sobrescribe columnas.")
        result[DUPLICATE_FLAG] = repeated.astype("int8")
        info["n_tratadas"] = n
        info["nota"] = f"indicador: {DUPLICATE_FLAG}"
    elif action == "eliminar" and n:
        idx = list(df.index[repeated])
        deleted = pd.DataFrame({"fila_original": np.asarray(idx) + 1, "motivo": "fila duplicada (" + info["criterio"] + ")"})
        result = result.drop(index=idx)
        info["n_tratadas"] = n
        info["nota"] = "filas eliminadas (autorizado)"
    return result, info, deleted

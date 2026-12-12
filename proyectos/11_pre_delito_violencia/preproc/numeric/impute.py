"""Imputación de nulos numéricos (una estrategia por columna).

Estrategias: media, mediana, moda, constante, por_grupo y knn.
Cada estrategia devuelve la columna completa y un resumen con SOLO parámetros agregados
(por ejemplo "mediana = 41"), nunca valores de filas individuales.

Aviso (fuga de datos): estos valores se calculan con TODO el dataset. Si luego vas a separar
entrenamiento y prueba, primero sepáralos y calcula los valores solo con entrenamiento.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.impute import KNNImputer
from sklearn.preprocessing import StandardScaler

from preproc.numeric.common import (
    SUFFIX_NULL_FLAG, NumericConfigError, finite_values, has_infinite, is_numeric_dtype, new_column_name,
)

_STAT = {"media": lambda s: float(s.mean()), "mediana": lambda s: float(s.median())}


def _mode(values: pd.Series) -> float:
    """Moda; si hay empate gana el valor MENOR (así el resultado siempre es el mismo)."""
    return float(values.mode().sort_values().iloc[0])


def _stat(values: pd.Series, name: str) -> float:
    return _mode(values) if name == "moda" else _STAT[name](values)


def impute_series(df: pd.DataFrame, col: str, spec: dict[str, Any]) -> tuple[pd.Series, dict[str, Any]]:
    """Devuelve (columna imputada, resumen). No modifica ``df``."""
    series = df[col].astype("float64")
    if has_infinite(series):
        raise NumericConfigError(
            f"La columna '{col}' tiene valores infinitos: no se puede imputar con seguridad. "
            "Activa limpieza.infinitos (accion: a_nulo) para convertirlos en nulos primero."
        )
    missing = series.isna()
    n_missing = int(missing.sum())
    strategy = spec["estrategia"]
    info: dict[str, Any] = {"columna": col, "estrategia": strategy, "n_nulos_antes": n_missing,
                            "n_imputados": 0, "n_sin_imputar": 0, "parametro": ""}
    if n_missing == 0:
        info["parametro"] = "sin nulos: no se imputó nada"
        return series, info
    valid = series.dropna()

    if strategy in ("media", "mediana", "moda"):
        if valid.empty:
            raise NumericConfigError(f"La columna '{col}' no tiene ningún valor válido: no se puede calcular la {strategy}.")
        value = _stat(valid, strategy)
        filled = series.fillna(value)
        info["parametro"] = f"{strategy} = {value:.6g}"
    elif strategy == "constante":
        value = float(spec["valor"])
        filled = series.fillna(value)
        info["parametro"] = f"constante = {value:.6g}"
    elif strategy == "por_grupo":
        filled, info["parametro"] = _by_group(df, col, series, spec)
    elif strategy == "knn":
        filled, info["parametro"] = _knn(df, col, series, spec)
    else:  # el esquema del YAML ya lo impide
        raise NumericConfigError(f"Estrategia de imputación desconocida: {strategy!r}.")

    info["n_sin_imputar"] = int(filled.isna().sum())
    info["n_imputados"] = n_missing - info["n_sin_imputar"]
    return filled, info


def _by_group(df: pd.DataFrame, col: str, series: pd.Series, spec: dict[str, Any]) -> tuple[pd.Series, str]:
    group_cols: list[str] = spec["agrupar_por"]
    stat_name = spec.get("estadistico", "mediana")
    fallback = spec.get("respaldo", "global")
    missing_cols = [g for g in group_cols if g not in df.columns]
    if missing_cols:
        raise NumericConfigError(
            f"limpieza.nulos_numericos: '{col}' se agrupa por {missing_cols}, que no existe(n) en el dataset."
        )
    # observed/dropna: las filas sin grupo (nulo en la columna de grupo) reciben el valor de respaldo.
    grouped = series.groupby([df[g] for g in group_cols], dropna=True, observed=True)
    stat_by_group = grouped.transform(lambda s: _stat(s.dropna(), stat_name) if s.notna().any() else np.nan)
    filled = series.where(series.notna(), stat_by_group)
    n_groups = int(grouped.ngroups)
    note = f"{stat_name} por grupo de {', '.join(group_cols)} ({n_groups} grupos)"
    if fallback == "global":
        valid = series.dropna()
        if len(valid) and filled.isna().any():
            global_value = _stat(valid, stat_name)
            n_back = int(filled.isna().sum())
            filled = filled.fillna(global_value)
            note += f"; {n_back} fila(s) sin grupo válido usaron el valor global {global_value:.6g}"
    else:
        note += "; sin respaldo: las filas sin grupo válido quedan nulas"
    return filled, note


def _knn(df: pd.DataFrame, col: str, series: pd.Series, spec: dict[str, Any]) -> tuple[pd.Series, str]:
    aux: list[str] = spec["columnas_auxiliares"]
    for a in aux:
        if a not in df.columns:
            raise NumericConfigError(f"limpieza.nulos_numericos: la columna auxiliar '{a}' (de '{col}') no existe.")
        if not is_numeric_dtype(df[a]):
            raise NumericConfigError(f"limpieza.nulos_numericos: la columna auxiliar '{a}' (de '{col}') no es numérica.")
        if has_infinite(df[a].astype("float64")):
            raise NumericConfigError(
                f"La columna auxiliar '{a}' tiene infinitos. Activa limpieza.infinitos antes de usar KNN."
            )
    k = int(spec.get("n_vecinos", 5))
    weights = "distance" if spec.get("pesos", "uniforme") == "distancia" else "uniform"
    X = pd.concat([series] + [df[a].astype("float64") for a in aux], axis=1)
    X.columns = [col] + aux
    if X.iloc[:, 0].notna().sum() == 0:
        raise NumericConfigError(f"La columna '{col}' no tiene valores válidos para que KNN aprenda.")
    empty_aux = [a for a in aux if X[a].notna().sum() == 0]
    if empty_aux:
        raise NumericConfigError(f"Las columnas auxiliares {empty_aux} no tienen ningún valor válido.")
    # Se estandarizan las columnas para que ninguna "pese" más solo por tener números más grandes.
    scaler = StandardScaler().fit(X)
    scaled = scaler.transform(X)
    imputed = KNNImputer(n_neighbors=k, weights=weights).fit_transform(scaled)
    restored = imputed[:, 0] * scaler.scale_[0] + scaler.mean_[0]
    filled = pd.Series(restored, index=series.index, dtype="float64")
    filled = series.where(series.notna(), filled)
    return filled, f"KNN con k={k}, pesos={spec.get('pesos', 'uniforme')}, auxiliares: {', '.join(aux)}"


def impute_columns(df: pd.DataFrame, plan: dict[str, dict[str, Any]], add_flags: bool) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Aplica la imputación columna por columna.

    Todas las columnas se calculan sobre el dataset de ENTRADA (no sobre el ya imputado), así el orden
    de las columnas en el YAML no cambia el resultado.
    """
    result = df.copy()
    rows: list[dict[str, Any]] = []
    for col, spec in plan.items():
        filled, info = impute_series(df, col, spec)
        flag_wanted = spec.get("agregar_indicador", add_flags) and info["n_nulos_antes"] > 0
        if flag_wanted:
            flag = new_column_name(result, col, SUFFIX_NULL_FLAG)
            result[flag] = df[col].isna().astype("int8")
            info["indicador"] = flag
        else:
            info["indicador"] = ""
        # Sin nulos no hay nada que imputar: la columna queda EXACTAMENTE como estaba (un entero sigue siendo entero).
        if info["n_nulos_antes"] > 0:
            result[col] = filled
        rows.append(info)
    return result, rows

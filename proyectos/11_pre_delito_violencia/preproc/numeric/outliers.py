"""Valores atípicos: DETECTAR y TRATAR son dos decisiones separadas.

1) ``detect_outliers`` solo calcula quién es atípico y cuáles son los límites. No cambia nada.
2) ``apply_outliers`` aplica la acción elegida por columna:

   conservar   no cambia nada (solo queda en el reporte)
   marcar      agrega una columna 0/1 ``<col>__atipico``
   limitar     recorta al límite (inferior/superior)
   a_nulo      convierte el valor en nulo (luego se puede imputar)
   eliminar    borra la FILA completa; solo si limpieza.outliers.autorizar_eliminacion es true

Los datos faltantes y los infinitos nunca cuentan como atípicos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from preproc.numeric.common import SUFFIX_OUTLIER_FLAG, finite_values, new_column_name

IQR_FACTOR_DEFAULT = 1.5
Z_LIMIT_DEFAULT = 3.0
WINSOR_DEFAULTS = (0.01, 0.99)


@dataclass
class Detection:
    column: str
    method: str
    mask: pd.Series  # True = atípico
    lower: float | None = None
    upper: float | None = None
    skipped_reason: str = ""
    n_valid: int = 0


def detect_outliers(series: pd.Series, column: str, spec: dict[str, Any]) -> Detection:
    """Calcula la máscara de atípicos. No toca los datos."""
    values = series.astype("float64")
    # Los infinitos se tratan en limpieza.infinitos; aquí se ignoran para no falsear los límites.
    valid = finite_values(values)
    method = spec["metodo"]
    det = Detection(column=column, method=method, mask=pd.Series(False, index=series.index), n_valid=int(len(valid)))
    if valid.empty:
        det.skipped_reason = "no hay valores válidos"
        return det

    if method == "iqr":
        factor = float(spec.get("factor", IQR_FACTOR_DEFAULT))
        q1, q3 = float(valid.quantile(0.25)), float(valid.quantile(0.75))
        iqr = q3 - q1
        if iqr == 0:
            det.skipped_reason = "el rango intercuartílico (IQR) es 0: casi todos los valores son iguales y el método no sirve"
            return det
        det.lower, det.upper = q1 - factor * iqr, q3 + factor * iqr
    elif method == "zscore":
        threshold = float(spec.get("umbral", Z_LIMIT_DEFAULT))
        std = float(valid.std()) if len(valid) > 1 else float("nan")
        if not std or std != std:
            det.skipped_reason = "la desviación estándar es 0 o no se puede calcular (menos de 2 valores)"
            return det
        mean = float(valid.mean())
        det.lower, det.upper = mean - threshold * std, mean + threshold * std
    elif method == "regla_negocio":
        det.lower = float(spec["minimo"]) if "minimo" in spec else None
        det.upper = float(spec["maximo"]) if "maximo" in spec else None
    elif method == "winsor":
        lo_p, hi_p = spec.get("percentil_inferior", WINSOR_DEFAULTS[0]), spec.get("percentil_superior", WINSOR_DEFAULTS[1])
        det.lower, det.upper = float(valid.quantile(lo_p)), float(valid.quantile(hi_p))
    else:
        raise ValueError(f"Método de atípicos desconocido: {method!r}")

    finite = np.isfinite(values.to_numpy(dtype="float64", na_value=np.nan))
    mask = pd.Series(False, index=series.index)
    if det.lower is not None:
        mask |= (values < det.lower) & finite
    if det.upper is not None:
        mask |= (values > det.upper) & finite
    det.mask = mask
    return det


def apply_outliers(
    df: pd.DataFrame, plan: dict[str, dict[str, Any]], *, add_flags: bool, authorized_delete: bool,
) -> tuple[pd.DataFrame, list[dict[str, Any]], pd.DataFrame, pd.DataFrame, list[str]]:
    """Detecta y trata. Devuelve (df nuevo, resumen, detalle de atípicos, filas eliminadas, avisos).

    La detección de TODAS las columnas se hace sobre el dataset de entrada; así el orden en el YAML
    no cambia qué se considera atípico.
    """
    result = df.copy()
    summary: list[dict[str, Any]] = []
    detail_parts: list[pd.DataFrame] = []
    warnings: list[str] = []
    drop_reasons: dict[Any, list[str]] = {}

    for col, spec in plan.items():
        det = detect_outliers(df[col], col, spec)
        action = spec.get("accion", "conservar")
        n = int(det.mask.sum())
        row: dict[str, Any] = {
            "columna": col, "metodo": det.method, "accion": action,
            "limite_inferior": det.lower, "limite_superior": det.upper,
            "n_validos": det.n_valid, "n_atipicos": n,
            "pct_atipicos": round(100 * n / det.n_valid, 2) if det.n_valid else 0.0,
            "n_tratados": 0, "nota": "",
        }
        if det.skipped_reason:
            row["nota"] = f"OMITIDA: {det.skipped_reason}"
            msg = f"Atípicos de '{col}' ({det.method}) omitidos: {det.skipped_reason}."
            warnings.append(msg)
            summary.append(row)
            continue

        if n:
            idx = det.mask[det.mask].index
            vals = df.loc[idx, col].astype("float64").to_numpy()
            below = vals < det.lower if det.lower is not None else np.zeros(len(vals), dtype=bool)
            detail_parts.append(pd.DataFrame({
                "fila_original": np.asarray(idx) + 1, "columna": col, "valor": vals,
                "direccion": np.where(below, "bajo", "alto"), "metodo": det.method, "accion": action,
            }))

        flag_wanted = spec.get("agregar_indicador", add_flags) and action not in ("conservar", "eliminar")
        if action == "marcar":
            flag_wanted = True
        if flag_wanted:
            flag = new_column_name(result, col, SUFFIX_OUTLIER_FLAG)
            result[flag] = det.mask.astype("int8")
            row["nota"] = f"indicador: {flag}"

        if action == "limitar" and n:
            result[col] = result[col].astype("float64").clip(lower=det.lower, upper=det.upper)
            row["n_tratados"] = n
        elif action == "a_nulo" and n:
            result[col] = result[col].astype("float64").mask(det.mask)
            row["n_tratados"] = n
        elif action == "marcar":
            row["n_tratados"] = n
        elif action == "eliminar" and n:
            if not authorized_delete:  # el esquema ya lo impide; defensa extra
                raise ValueError("Se pidió 'eliminar' sin autorización.")
            for i in det.mask[det.mask].index:
                drop_reasons.setdefault(i, []).append(f"{col} ({det.method})")
        summary.append(row)

    deleted = pd.DataFrame(columns=["fila_original", "motivo"])
    if drop_reasons:
        idx = list(drop_reasons)
        deleted = pd.DataFrame({
            "fila_original": np.asarray(idx) + 1,
            "motivo": ["atípico en " + ", ".join(drop_reasons[i]) for i in idx],
        })
        result = result.drop(index=idx)
        for row in summary:
            if row["accion"] == "eliminar":
                row["n_tratados"] = row["n_atipicos"]
        n_rows = len(idx)
        warnings.append(f"Se eliminaron {n_rows} fila(s) completas por valores atípicos (autorizado en el YAML). "
                        "Quedan listadas en reportes/filas_eliminadas.csv.")

    detail = pd.concat(detail_parts, ignore_index=True) if detail_parts else pd.DataFrame(
        columns=["fila_original", "columna", "valor", "direccion", "metodo", "accion"])
    return result, summary, detail, deleted, warnings

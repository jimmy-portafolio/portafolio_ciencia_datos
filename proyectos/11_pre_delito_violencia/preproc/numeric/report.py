"""Tabla "antes y después" de los pasos numéricos.

(El armado y la escritura de los informes está en ``preproc.core.report_sections``.)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from preproc.numeric.common import is_numeric_dtype


def before_after_table(before: pd.DataFrame, after: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Estadísticas simples de cada columna antes y después del paso (una fila por columna y momento)."""
    rows = []
    for col in columns:
        for moment, frame in (("antes", before), ("después", after)):
            if col not in frame.columns:
                continue
            series = frame[col]
            row: dict[str, object] = {"columna": col, "momento": moment, "n_filas": int(len(series)),
                                      "n_nulos": int(series.isna().sum())}
            if is_numeric_dtype(series):
                finite = series.astype("float64").replace([np.inf, -np.inf], np.nan).dropna()
                row["n_infinitos"] = int(np.isinf(series.astype("float64")).sum())
                if len(finite):
                    row.update({
                        "media": float(finite.mean()), "desv_est": float(finite.std()) if len(finite) > 1 else float("nan"),
                        "minimo": float(finite.min()), "mediana": float(finite.median()), "maximo": float(finite.max()),
                    })
            else:
                row["nota"] = "texto: sin estadísticas numéricas"
            rows.append(row)
    return pd.DataFrame(rows)

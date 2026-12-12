"""Sugerencias temporales a partir del diagnóstico inicial. SOLO sugieren: no cambian ningún dato."""

from __future__ import annotations

import pandas as pd

EMPTY_COLUMNS = ["columna", "sugerencia", "motivo", "bloque_yaml"]
FREQ_NAME = {"D": "diaria", "W": "semanal", "M": "mensual", "Q": "trimestral", "Y": "anual", "h": "horaria"}


def _count(value: object) -> int:
    """Convierte a entero un conteo que puede venir vacío (NaN)."""
    return 0 if value is None or pd.isna(value) else int(value)  # type: ignore[arg-type]


def temporal_suggestions(temporales: pd.DataFrame, groups: pd.DataFrame | None = None) -> pd.DataFrame:
    rows: list[dict[str, str]] = []

    def add(col: str, suggestion: str, reason: str, block: str) -> None:
        rows.append({"columna": col, "sugerencia": suggestion, "motivo": reason, "bloque_yaml": block})

    for r in temporales.to_dict("records"):
        col = r["columna"]
        fmt = r.get("formato")
        freq = FREQ_NAME.get(str(r.get("frecuencia_inferida")), None)
        if fmt and fmt != "(no reconocido)":
            add(col, f"Convertir a fecha con el formato {fmt}", "la columna está guardada como texto; convertirla con un formato explícito evita "
                "confundir día y mes", "limpieza.fechas.por_columna")
        n_inv = _count(r.get("n_invalidas"))
        if n_inv:
            add(col, "Revisar los textos que no son fecha (quedarán vacíos y marcados al convertir)",
                f"{n_inv} valor(es) no coinciden con el formato", "limpieza.fechas.por_columna")
        n_rep = _count(r.get("fechas_repetidas"))
        if n_rep:
            add(col, "Definir una clave temporal (fecha + grupo) para detectar repetidos", f"{n_rep} fecha(s) repetida(s) en la columna; "
                "pueden ser grupos distintos (normal) o datos duplicados", "limpieza.fechas.clave_temporal")
        n_miss = _count(r.get("periodos_faltantes"))
        if n_miss and freq:
            add(col, f"Revisar periodos faltantes (frecuencia {freq}): hay huecos en el calendario",
                f"faltan {n_miss} periodo(s) entre la primera y la última fecha", "limpieza.fechas.por_columna")
        if r.get("ordenada_en_el_archivo") is False:
            add(col, "No dependas del orden del archivo: ordena por fecha antes de usar los datos en series de tiempo",
                "las filas no están ordenadas por fecha", "limpieza.fechas.por_columna")
    if groups is not None and len(groups):
        bad = groups[groups["periodos_faltantes"].fillna(0) > 0]
        if len(bad):
            add(", ".join(sorted(set(bad["columna_fecha"]))), "Hay grupos con periodos faltantes (huecos en el calendario de cada grupo)",
                f"{len(bad)} grupo(s) con huecos", "limpieza.fechas.agrupar_por")
    return pd.DataFrame(rows, columns=EMPTY_COLUMNS)

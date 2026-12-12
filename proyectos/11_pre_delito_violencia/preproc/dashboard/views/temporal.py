"""Página 6 · Variables temporales."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from . import common as c

FREQ = {"Día": "D", "Semana": "W", "Mes": "M", "Trimestre": "Q", "Año": "Y"}


def render() -> None:
    run = c.current_run()
    c.header("Variables temporales", "Cobertura, huecos, repeticiones y estacionalidad de las columnas de fecha.", run)
    dates = run.columns_of("temporal", "despues") or run.columns_of("temporal", "antes")
    if not dates:
        c.missing("columnas temporales", "La plantilla no detectó ninguna columna de fecha en este dataset.")
        return
    ft = run.table("temporal_fechas")
    diag = run.table("diagnostico_final_temporales")
    if not ft.empty:
        st.subheader("Calidad de las fechas")
        show = [k for k in ("columna", "formato", "n_no_nulos", "n_invalidas", "pct_invalidas", "minimo", "maximo", "rango_dias", "ordenada_en_el_archivo", "fechas_repetidas", "frecuencia_inferida") if k in ft.columns]
        c.table(ft[show], run)
        bad = int(ft["n_invalidas"].sum()) if "n_invalidas" in ft.columns else 0
        if bad:
            st.warning(f"{bad} fecha(s) no coincidían con el formato y quedaron vacías (no se adivina ninguna).")
    elif not diag.empty:
        st.subheader("Resumen de las fechas")
        c.table(diag, run)

    col = c.column_picker("Columna de fecha", dates, "tmp_col")
    if col is None:
        return
    after = run.typed("despues")
    before = run.typed("antes")
    a = after[col].dropna() if after is not None and col in after.columns else None
    b = before[col].dropna() if before is not None and col in before.columns else None
    main = a if a is not None else b
    if main is None or main.empty or not pd.api.types.is_datetime64_any_dtype(main):
        c.missing("fechas válidas en esa columna")
        return
    k = st.columns(4)
    k[0].metric("Desde", str(main.min().date()), border=True)
    k[1].metric("Hasta", str(main.max().date()), border=True)
    k[2].metric("Días cubiertos", c.fmt((main.max() - main.min()).days + 1), border=True)
    k[3].metric("Fechas distintas", c.fmt(main.nunique()), border=True)
    span = (main.max() - main.min()).days
    default = "Día" if span <= 120 else "Semana" if span <= 730 else "Mes" if span <= 3650 else "Año"
    label = st.radio("Agrupar por", list(FREQ), index=list(FREQ).index(default), horizontal=True, key="tmp_freq")
    cmp_ = a is not None and b is not None and st.toggle("Comparar con el original", value=False, key="tmp_cmp")
    try:
        c.plot(charts.time_counts(main, FREQ[label], col, before=b if cmp_ else None), key="tmp_ts")
    except Exception as exc:  # frecuencia inválida para un rango raro
        st.warning(f"No se pudo graficar con esa agrupación: {exc}")
    if span >= 60:
        c.plot(charts.calendar_heat(main, col), key="tmp_cal")
    miss = run.table("temporal_periodos_faltantes")
    if not miss.empty:
        st.subheader("Periodos que faltan")
        m = miss[miss["columna"] == col] if "columna" in miss.columns else miss
        if m.empty or not (m["periodos_faltantes"].fillna(0) > 0).any():
            st.success("No faltan periodos en esta columna.")
        else:
            c.table(m, run)
            c.tip("La plantilla solo informa los huecos; no inventa filas para rellenarlos.")
    keys = run.table("temporal_claves")
    if not keys.empty:
        st.subheader("Claves temporales repetidas")
        c.table(keys, run)

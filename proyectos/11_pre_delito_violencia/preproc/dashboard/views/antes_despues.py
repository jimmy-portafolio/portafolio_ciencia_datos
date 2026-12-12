"""Página 2 · Antes vs después: qué cambió entre el dataset original y el limpio."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from . import common as c


def _motivo_group(text: str) -> str:
    base = str(text).split("(")[0].split(":")[0].strip()
    return base[:1].upper() + base[1:] if base else "Sin motivo"


def render() -> None:
    run = c.current_run()
    c.header("Antes vs después", "Compara el dataset original con el limpio: filas, columnas, vacíos y estadísticos.", run)
    s = run.summary
    comp = run.table("comparacion_resumen")
    if not comp.empty:
        st.subheader("Indicadores generales")
        cols = st.columns(min(4, len(comp)))
        for i, row in comp.reset_index(drop=True).iterrows():
            with cols[i % len(cols)]:
                after, before = row["despues"], row["antes"]
                st.metric(str(row["indicador"]), c.fmt(after, 0 if float(after).is_integer() else 2), c.delta(after, before, 0 if float(after).is_integer() else 2),
                          delta_color="off", border=True, help=f"Antes: {c.fmt(before, 0 if float(before).is_integer() else 2)}")
    else:
        c.missing("comparación", "Activa `exportacion.generar.reporte_final: true` en settings.yaml y vuelve a ejecutar.")

    # --- filas -------------------------------------------------------------------------------------------------------
    removed = run.table("filas_eliminadas")
    fi, ff = s.get("filas_iniciales"), s.get("filas_finales")
    if fi is not None and ff is not None:
        st.subheader("Qué pasó con las filas")
        if not removed.empty and "motivo" in removed.columns:
            g = removed["motivo"].map(_motivo_group).value_counts().rename_axis("motivo").reset_index(name="n")
            c.plot(charts.row_waterfall(int(fi), g, int(ff)), key="ad_wf")
            with st.expander(f"Ver las {len(removed):,} filas eliminadas con su motivo".replace(",", " ")):
                c.table(removed, run)
                c.download_csv("Descargar filas eliminadas", removed, "filas_eliminadas.csv", "dl_rm")
        else:
            st.success(f"Se conservaron todas las filas ({c.fmt(ff)}).") if fi == ff else st.info(f"Pasó de {c.fmt(fi)} a {c.fmt(ff)} filas.")

    # --- vacíos por columna --------------------------------------------------------------------------------------------
    cc = run.table("comparacion_columnas")
    if not cc.empty and {"pct_nulos_antes", "pct_nulos_despues"} <= set(cc.columns):
        st.subheader("Celdas vacías por columna")
        d = cc[cc["estado"].astype(str) != "creada"][["columna", "pct_nulos_antes", "pct_nulos_despues"]].rename(columns={"pct_nulos_antes": "pct_antes", "pct_nulos_despues": "pct_despues"})
        c.plot(charts.missing_by_column(d), key="ad_miss")

    # --- columnas ----------------------------------------------------------------------------------------------------
    if not cc.empty:
        st.subheader("Qué pasó con cada columna")
        cc = cc.assign(estado=cc["estado"].replace({"nueva": "nueva (va en marcas_de_limpieza)"}))
        counts = cc["estado"].value_counts()
        c.chips([f"{k}: <b>{v}</b>" for k, v in counts.items()])
        pick = st.multiselect("Filtrar por estado", list(counts.index), default=[], key="ad_state", placeholder="Todas")
        view = cc[cc["estado"].isin(pick)] if pick else cc
        show = [k for k in ("columna", "estado", "rol_antes", "rol_despues", "dtype_antes", "dtype_despues", "nulos_antes", "nulos_despues", "unicos_antes", "unicos_despues", "como_se_creo") if k in view.columns]
        c.table(view[show], run)

    # --- estadísticos --------------------------------------------------------------------------------------------------
    num = run.table("comparacion_numericas")
    if not num.empty:
        st.subheader("Cambios en los estadísticos numéricos")
        c.tip("Una imputación con la mediana, por ejemplo, baja la desviación estándar. Aquí ves cuánto movió la limpieza a cada columna.")
        ind = [i for i in ("media", "mediana", "desv_est", "minimo", "maximo", "n_nulos") if i in set(num["indicador"])]
        pick_i = st.selectbox("Indicador", ind or sorted(set(num["indicador"])), key="ad_ind")
        v = num[num["indicador"] == pick_i].copy()
        v["cambio_%"] = (100 * (v["despues"] - v["antes"]) / v["antes"].abs().replace(0, pd.NA)).astype(float).round(2)
        c.table(v[["columna", "antes", "despues", "cambio", "cambio_%"]].sort_values("cambio_%", key=lambda s_: s_.abs(), ascending=False), run,
                column_config={"cambio_%": st.column_config.NumberColumn("Cambio %", format="%.2f %%")})
    cat = run.table("comparacion_categoricas")
    if not cat.empty:
        with st.expander("Cambios en las columnas categóricas"):
            c.table(cat, run)

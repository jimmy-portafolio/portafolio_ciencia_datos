"""Página 9 · Validación: reglas de calidad definidas en settings.yaml."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from . import common as c


def render() -> None:
    run = c.current_run()
    c.header("Validación", "Resultado de las reglas que escribiste en `validacion.reglas`, antes y después de limpiar.", run)
    res = run.table("validacion_resultados")
    if res.empty:
        c.missing("validación", "Activa `validacion.activar: true` y agrega reglas en settings.yaml para ver esta página.")
        return
    res = res.copy()
    res["_ok"] = res["resultado"].astype(str).str.strip().str.lower() == "cumple"
    k = st.columns(4)
    k[0].metric("Reglas evaluadas", c.fmt(len(res)), border=True)
    k[1].metric("Cumplen", c.fmt(int(res["_ok"].sum())), f"{100 * res['_ok'].mean():.0f} %", delta_color="off", border=True)
    k[2].metric("No cumplen", c.fmt(int((~res["_ok"]).sum())), border=True)
    revision = run.table("validacion_filas_para_revision")
    k[3].metric("Filas para revisión", c.fmt(revision["fila_original"].nunique() if not revision.empty and "fila_original" in revision.columns else 0), border=True)

    stack = res.assign(resultado=res["resultado"].astype(str).str.strip().str.lower().str.replace(" ", "_")).groupby(["dataset", "resultado"]).size().reset_index(name="n")
    c.plot(charts.validation_stack(stack), key="val_stack")

    st.subheader("Reglas")
    only_bad = st.toggle("Mostrar solo las que no cumplen", value=bool((~res["_ok"]).any()), key="val_bad")
    view = res[~res["_ok"]] if only_bad else res
    icon = {"ERROR": "⛔ ERROR", "WARNING": "⚠️ WARNING", "REVIEW": "🔍 REVIEW"}
    view = view.assign(severidad=view["severidad"].map(lambda s: icon.get(str(s), "—") if pd.notna(s) else "—"))
    show = [x for x in ("dataset", "regla", "tipo", "columna", "severidad", "resultado", "filas_que_fallan", "descripcion", "detalle") if x in view.columns]
    c.table(view[show], run)
    c.tip("ERROR: debería detener tu análisis. WARNING: conviene revisar. REVIEW: la fila queda señalada (`requiere_revision`) para que una persona decida.")

    if not revision.empty:
        st.subheader("Filas señaladas para revisión")
        c.table(revision, run)
        c.download_csv("Descargar filas para revisión", revision, "filas_para_revision.csv", "dl_rev")
    summary = run.table("validacion_resumen")
    if not summary.empty:
        with st.expander("Resumen por dataset"):
            c.table(summary, run)
    md = run.text("reportes/informe_validacion.md")
    if md:
        with st.expander("Informe de validación (texto)"):
            st.markdown(md)

"""Página 1 · Resumen: lo más importante de la ejecución en una sola pantalla."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts, theme
from ..theme import LEVEL_COLOR
from ..data import ROLE_LABELS, flag_kind
from ..insights import LEVEL_ICON, LEVEL_LABEL, build_insights
from . import common as c

DIM_LABELS = {"completitud": "Completitud (celdas con dato)", "unicidad": "Unicidad (sin filas repetidas)",
              "atipicos": "Sin atípicos (regla IQR)", "validez": "Validez (reglas que cumplen)"}


def render() -> None:
    run = c.current_run()
    title = run.dash("titulo") or run.project
    c.header(f"Resumen · {title}", "Qué tenía el dataset, qué hizo la plantilla y cómo quedó. Todo se calcula de los archivos de esta ejecución.", run)
    s = run.summary
    q = run.quality()

    if not run.has_table("comparacion_resumen"):
        st.info("Esta ejecución no incluye el reporte final, así que faltan las comparaciones antes/después y el puntaje de calidad. "
                "Activa `exportacion.generar.reporte_final: true` en settings.yaml y vuelve a ejecutar.", icon="ℹ️")

    # --- indicadores --------------------------------------------------------------------------------------------------
    fi, ff = s.get("filas_iniciales"), s.get("filas_finales")
    ci, cf = s.get("columnas_iniciales"), s.get("columnas_finales")
    n0, c0 = run.missing_cells("inicial")
    n1, c1 = run.missing_cells("final")
    marks = run.frame("marcas")
    flagged = None
    if marks is not None and len(marks):
        flags = [col for col in marks.columns if col != "fila_original" and set(pd.unique(marks[col].dropna())) <= {0, 1}]
        flagged = int((marks[flags].sum(axis=1) > 0).sum()) if flags else 0
    cols = st.columns(5)
    with cols[0]:
        st.metric("Filas finales", c.fmt(ff), c.delta(ff, fi), delta_color="off", border=True, help="Filas del dataset limpio. La diferencia es contra el original.")
    with cols[1]:
        n_final_cols = len(run.frame("despues").columns) if run.frame("despues") is not None else cf
        st.metric("Columnas finales", c.fmt(n_final_cols), c.delta(n_final_cols, ci), delta_color="off", border=True,
                  help="Si no cambió, el dataset limpio tiene las mismas columnas que el original (las marcas van en un archivo aparte).")
    with cols[2]:
        st.metric("Celdas vacías", c.fmt(n1), c.delta(n1, n0), delta_color="inverse", border=True, help=f"Antes: {c.fmt(n0)} de {c.fmt(c0)} celdas.")
    with cols[3]:
        st.metric("Puntaje de calidad", f"{q['despues']['total']:.1f}" if q["despues"]["total"] is not None else "—",
                  c.delta(q["despues"]["total"], q["antes"]["total"], 1), border=True,
                  help="Guía de 0 a 100 que combina completitud, unicidad, atípicos y validez. Sirve para comparar antes y después, no es un estándar.")
    with cols[4]:
        st.metric("Filas con alguna marca", c.fmt(flagged) if flagged is not None else "—", border=True,
                  help="Filas con al menos una marca de la limpieza (imputado, atípico, duplicado…). Ver 'Marcas de limpieza'.")

    # --- hallazgos y calidad -------------------------------------------------------------------------------------------
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Lo que conviene saber")
        insights = build_insights(run)
        if not insights:
            st.success("No hay hallazgos que reportar.")
        for ins in insights:
            color = LEVEL_COLOR[ins.level]
            st.markdown(f'<div class="pp-insight" style="--pp-c:{color}"><b>{LEVEL_ICON[ins.level]} {ins.title}</b>'
                        f'<span>{ins.text}</span><br><small>{LEVEL_LABEL[ins.level]} · ver «{ins.page}»</small></div>', unsafe_allow_html=True)
    with right:
        st.subheader("Calidad antes y después")
        dims_b, dims_a = q["antes"]["dimensiones"], q["despues"]["dimensiones"]
        if any(v is not None for v in {**dims_b, **dims_a}.values()):
            c.plot(charts.quality_dimensions(dims_b, dims_a, DIM_LABELS), key="res_quality")
            c.tip("El total compara solo las dimensiones que existen antes y después. «Validez» aparece solo si activaste la validación.")
        else:
            c.missing("calidad")

    # --- tipos de columna -----------------------------------------------------------------------------------------------
    st.subheader("Cómo se leyeron las columnas")
    roles = {k: v for k, v in run.roles().items() if v in ROLE_LABELS}
    counts = c.kind_counts(roles)
    if counts:
        c.chips([f"{ROLE_LABELS.get(r, r)}: <b>{n}</b>" for r, n in sorted(counts.items(), key=lambda t: -t[1])])
    inv = _inventory(run)
    if not inv.empty:
        c.table(inv, run, column_config={
            "Distribución": st.column_config.BarChartColumn("Distribución", help="Histograma pequeño de los valores (solo numéricas)."),
            "% vacíos antes": st.column_config.ProgressColumn("% vacíos antes", min_value=0, max_value=100, format="%.1f"),
            "% vacíos después": st.column_config.ProgressColumn("% vacíos después", min_value=0, max_value=100, format="%.1f"),
        })
        c.download_csv("Descargar inventario de columnas", inv.drop(columns=["Distribución"], errors="ignore"), "inventario_de_columnas.csv", "dl_inv")

    # --- datos de la ejecución -----------------------------------------------------------------------------------------------
    with st.expander("Datos de la ejecución"):
        d = s.get("dataset", {}) or {}
        info = {
            "Archivo": d.get("archivo"), "Formato": d.get("formato"), "Tamaño": f"{(d.get('bytes') or 0) / 1024:,.0f} KB".replace(",", " "),
            "Plantilla": s.get("version_plantilla"), "Configuración": s.get("configuracion"),
            "Inicio": str(s.get("inicio", ""))[:19].replace("T", " "), "Duración": f"{s.get('duracion_segundos', '—')} s",
            "Huella (sha256)": (d.get("sha256") or "")[:16],
        }
        st.table(pd.DataFrame({"Dato": list(info), "Valor": [str(v) for v in info.values()]}).set_index("Dato"))
    marks_kinds = []
    if marks is not None:
        marks_kinds = sorted({flag_kind(col) for col in marks.columns if col != "fila_original" and col in marks.columns and set(pd.unique(marks[col].dropna())) <= {0, 1}})
    if marks_kinds:
        c.tip("Tipos de marca presentes: " + ", ".join(marks_kinds) + ".")
    _ = theme  # (colores se aplican dentro de los gráficos)


def _inventory(run) -> pd.DataFrame:
    tn_f = run.table("diagnostico_final_tipos_y_nulos")
    tn_i = run.table("diagnostico_inicial_tipos_y_nulos")
    base = tn_f if not tn_f.empty else tn_i
    if base.empty:
        return pd.DataFrame()
    out = pd.DataFrame({"Columna": base["columna"], "Tipo": base["rol"].map(lambda r: ROLE_LABELS.get(r, r)), "Valores distintos": base["n_unicos"]})
    if not tn_i.empty:
        out["% vacíos antes"] = out["Columna"].map(tn_i.set_index("columna")["pct_nulos"])
    if not tn_f.empty:
        out["% vacíos después"] = out["Columna"].map(tn_f.set_index("columna")["pct_nulos"])
    used, df = run.best("despues")
    if df is not None:
        out["Distribución"] = [charts.sparkline_values(df[col]) if col in df.columns and run.roles().get(col) == "numerica" else None for col in out["Columna"]]
    keep = ["Columna", "Tipo", "Valores distintos", "% vacíos antes", "% vacíos después", "Distribución"]
    return out[[k for k in keep if k in out.columns]]

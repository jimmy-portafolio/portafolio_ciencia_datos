"""Página 11 · Trazabilidad: qué hizo la plantilla, con qué configuración y qué archivos dejó."""

from __future__ import annotations

import io
import json
import zipfile

import pandas as pd
import streamlit as st

from preproc.config.defaults import DEFAULTS

from .. import charts
from ..data import flatten
from . import common as c

REPORT_ORDER = ["reporte_final", "diagnostico_inicial", "diagnostico_final", "informe_numerico", "informe_categorico", "informe_temporal", "informe_validacion"]


def render() -> None:
    run = c.current_run()
    c.header("Trazabilidad", "Cada paso queda registrado: qué se hizo, con qué configuración y qué archivos se generaron.", run)
    tabs = st.tabs(["Operaciones", "Avisos", "Configuración", "Informes", "Gráficos de la plantilla", "Archivos"])

    with tabs[0]:
        reg = run.table("registro_transformaciones", "logs")
        ops = run.table("operaciones_aplicadas")
        if reg.empty and ops.empty:
            c.missing("operaciones")
        else:
            if not ops.empty:
                d = ops.assign(etiqueta=ops["modulo"] + " · " + ops["operacion"])
                if (d["filas_afectadas"] > 0).any():
                    c.plot(charts.operations_bar(d), key="tr_ops")
                st.markdown("**Resumen por operación**")
                c.table(ops, run)
            if not reg.empty:
                with st.expander(f"Registro completo ({len(reg):,} pasos)".replace(",", " ")):
                    cols = [x for x in ("step", "module", "column", "operation", "rows_affected", "detail", "timestamp") if x in reg.columns]
                    mod = st.multiselect("Filtrar por módulo", sorted(reg["module"].dropna().unique()), key="tr_mod", placeholder="Todos")
                    c.table(reg[reg["module"].isin(mod)][cols] if mod else reg[cols], run)
            c.tip("El registro guarda cantidades y nombres de columnas, nunca valores de tus filas.")

    with tabs[1]:
        warns = run.summary.get("advertencias", []) or []
        not_avail = run.summary.get("etapas_pedidas_no_disponibles", []) or []
        if not warns and not not_avail:
            st.success("La ejecución no dejó advertencias.")
        for w in warns:
            st.warning(w)
        for e in not_avail:
            st.info(f"Etapa pedida pero no disponible: {e}")
        log = run.text("logs/ejecucion.log", 200_000)
        if log:
            with st.expander("Registro de ejecución (ejecucion.log)"):
                st.code(log, language="text", height=360)

    with tabs[2]:
        if not run.config:
            c.missing("configuración")
        else:
            used = flatten(run.config)
            base = flatten(DEFAULTS)
            changed = pd.DataFrame([{"opción": k, "tu valor": json.dumps(v, ensure_ascii=False, default=str), "valor por defecto": json.dumps(base.get(k), ensure_ascii=False, default=str)}
                                    for k, v in used.items() if base.get(k, "__none__") != v and not k.startswith("dashboard.")])
            st.markdown(f"**{len(changed)} opciones** de tu `settings.yaml` son distintas de la plantilla base. Esto es lo que hace único a este proyecto.")
            c.table(changed, run)
            with st.expander("Configuración completa usada (YAML)"):
                st.code(run.text("configuracion_usada.yaml"), language="yaml", height=420)

    with tabs[3]:
        reports = [p for p in run.run_dir.rglob("*.md")]
        names = {p.stem: p for p in reports}
        ordered = [n for n in REPORT_ORDER if n in names] + sorted(n for n in names if n not in REPORT_ORDER)
        if not ordered:
            c.missing("informes en texto")
        else:
            pick = st.selectbox("Informe", ordered, key="tr_md")
            st.markdown(names[pick].read_text(encoding="utf-8", errors="replace")[:300_000])

    with tabs[4]:
        pics = sorted((run.run_dir / "reportes" / "graficos").rglob("*.png")) if (run.run_dir / "reportes" / "graficos").exists() else []
        if not pics:
            c.missing("gráficos PNG", "Se generan si `reportes.graficos` está activo.")
        else:
            groups = sorted({p.parent.name for p in pics})
            g = st.radio("Momento", groups, horizontal=True, key="tr_g")
            sel = [p for p in pics if p.parent.name == g]
            cols = st.columns(2)
            for i, p in enumerate(sel):
                with cols[i % 2]:
                    st.image(str(p), caption=p.stem.replace("_", " "))

    with tabs[5]:
        files = run.files()
        total = files["kb"].sum() if not files.empty else 0
        st.metric("Archivos generados", c.fmt(len(files)), f"{total / 1024:.1f} MB en total", delta_color="off", border=True)
        folder = st.multiselect("Carpeta", sorted(files["carpeta"].unique()), key="tr_folder", placeholder="Todas")
        c.table(files[files["carpeta"].isin(folder)] if folder else files, run, height=360)
        if st.button("Preparar .zip de toda la ejecución", key="tr_zip_btn", icon=":material/folder_zip:"):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for p in run.run_dir.rglob("*"):
                    if p.is_file():
                        zf.write(p, p.relative_to(run.run_dir.parent).as_posix())
            st.session_state["tr_zip"] = buf.getvalue()
        if st.session_state.get("tr_zip"):
            st.download_button("Descargar el .zip", st.session_state["tr_zip"], file_name=f"{run.name}.zip", mime="application/zip", key="tr_zip_dl", icon=":material/download:")

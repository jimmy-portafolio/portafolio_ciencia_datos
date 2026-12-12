"""Aplicación Streamlit del dashboard. No se ejecuta directamente: usa ``python -m preproc.dashboard``."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from preproc import TEMPLATE_VERSION
from preproc.dashboard import theme
from preproc.dashboard.data import STATUS_LABELS, discover_runs, load_run
from preproc.dashboard.views import antes_despues, calidad, categoricas, common, explorador, historial, marcas, numericas, relaciones, resumen, temporal, trazabilidad, validacion

STATUS_ICON = {"OK": "🟢", "CON_AVISOS": "🟠", "ERROR": "🔴", "DETENIDO": "⚪"}

PAGES = {
    "Visión general": [
        (resumen.render, "Resumen", ":material/dashboard:", "resumen"),
        (antes_despues.render, "Antes vs después", ":material/compare_arrows:", "antes-despues"),
        (calidad.render, "Calidad de datos", ":material/verified:", "calidad"),
    ],
    "Variables": [
        (numericas.render, "Numéricas", ":material/pin:", "numericas"),
        (categoricas.render, "Categóricas", ":material/category:", "categoricas"),
        (temporal.render, "Temporal", ":material/calendar_month:", "temporal"),
        (relaciones.render, "Relaciones", ":material/hub:", "relaciones"),
    ],
    "Datos": [
        (explorador.render, "Explorador de datos", ":material/table_view:", "explorador"),
        (marcas.render, "Marcas de limpieza", ":material/flag:", "marcas"),
    ],
    "Control": [
        (validacion.render, "Validación", ":material/rule:", "validacion"),
        (trazabilidad.render, "Trazabilidad", ":material/history_edu:", "trazabilidad"),
        (historial.render, "Historial", ":material/timeline:", "historial"),
    ],
}


def _empty_state(root: Path) -> None:
    st.markdown(theme.CSS, unsafe_allow_html=True)
    st.title("Dashboard de preprocesamiento")
    st.info(f"Todavía no hay ejecuciones en `{root}`.", icon="ℹ️")
    st.markdown("**Qué hacer**\n\n1. Abre otra ventana de la terminal en la carpeta del proyecto y activa el entorno (`.venv\\Scripts\\activate`).\n"
                "2. Ejecuta la plantilla: `python -m preproc`\n3. Vuelve aquí y pulsa **Volver a leer** en la barra lateral.")


def main() -> None:
    st.set_page_config(page_title="Dashboard · preprocesamiento", page_icon="🧹", layout="wide", initial_sidebar_state="expanded")
    root = Path(os.environ.get("PREPROC_DASH_SALIDAS", "salidas")).resolve()
    wanted = os.environ.get("PREPROC_DASH_EJECUCION", "")
    runs = discover_runs(root)
    with st.sidebar:
        st.markdown("## 🧹 Preprocesamiento")
        st.caption(f"Plantilla v{TEMPLATE_VERSION} · solo lectura")
        if st.button("Volver a leer la carpeta", icon=":material/refresh:", key="sb_refresh"):
            st.cache_data.clear()
            st.cache_resource.clear()
            st.rerun()
    if not runs:
        _empty_state(root)
        return

    labels = {}
    for p in runs:
        info = common._load(str(p), (p / "resumen_ejecucion.json").stat().st_mtime if (p / "resumen_ejecucion.json").exists() else 0.0)
        labels[p.name] = f"{STATUS_ICON.get(info.status, '⚪')} {info.project} · {p.name.replace('ejecucion_', '')}"
    names = [p.name for p in runs]
    default = names.index(wanted) if wanted in names else 0
    with st.sidebar:
        pick = st.selectbox("Ejecución", names, index=default, format_func=lambda n: labels[n], key="sb_run", help="Las más nuevas primero. Cada ejecución es una carpeta distinta.")
    st.session_state["run_path"] = str(root / pick)
    st.session_state["all_run_paths"] = [str(p) for p in runs]
    run = common.current_run()
    with st.sidebar:
        st.markdown(f"**{STATUS_ICON.get(run.status, '⚪')} {STATUS_LABELS.get(run.status, run.status)}**")
        filas = run.summary.get("filas_finales")
        limpio = run.frame("despues")
        columnas = limpio.shape[1] if limpio is not None else run.summary.get("columnas_finales", "?")
        if filas is not None:
            st.caption(f"{filas:,} filas × {columnas} columnas".replace(",", " "))
        st.divider()

    nav = st.navigation({section: [st.Page(fn, title=title, icon=icon, url_path=url, default=(url == "resumen")) for fn, title, icon, url in items] for section, items in PAGES.items()})
    nav.run()
    with st.sidebar:
        st.divider()
        st.caption("Este panel solo lee la carpeta de salidas; nunca modifica tus datos.")


main()

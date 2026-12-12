"""Página 12 · Historial: compara todas las ejecuciones guardadas en la carpeta de salidas."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from ..data import load_run
from . import common as c


@st.cache_data(show_spinner="Leyendo ejecuciones…", max_entries=4)
def _history(paths: tuple[str, ...], stamps: tuple[float, ...]) -> pd.DataFrame:
    rows = [load_run(p).run_metrics() for p in paths]
    return pd.DataFrame(rows).sort_values("ejecucion").reset_index(drop=True)


def render() -> None:
    run = c.current_run()
    c.header("Historial de ejecuciones", "Cada vez que ejecutas la plantilla se guarda una carpeta nueva. Aquí ves cómo evolucionan tus resultados.", run)
    paths = c.all_runs()
    if len(paths) < 1:
        c.missing("ejecuciones")
        return
    stamps = tuple((p / "resumen_ejecucion.json").stat().st_mtime if (p / "resumen_ejecucion.json").exists() else 0.0 for p in paths)
    hist = _history(tuple(str(p) for p in paths), stamps)
    projects = sorted(hist["proyecto"].dropna().unique())
    if len(projects) > 1:
        sel = st.multiselect("Proyecto", projects, default=[run.project] if run.project in projects else projects[:1], key="hist_proj")
        hist = hist[hist["proyecto"].isin(sel)] if sel else hist
    if hist.empty:
        c.missing("ejecuciones de ese proyecto")
        return
    st.metric("Ejecuciones", c.fmt(len(hist)), border=True)
    if len(hist) >= 2:
        l, r = st.columns(2)
        with l:
            c.plot(charts.history_lines(hist, {"calidad_antes": "Antes", "calidad_despues": "Después"}, "Puntaje de calidad", "Puntaje (0–100)"), key="hist_q")
        with r:
            c.plot(charts.history_lines(hist, {"filas_iniciales": "Filas iniciales", "filas_finales": "Filas finales"}, "Filas por ejecución", "Filas"), key="hist_rows")
    else:
        st.info("Solo hay una ejecución; con dos o más aparecen las tendencias.", icon="ℹ️")
    show = hist.assign(inicio=hist["inicio"].astype(str).str[:19])
    c.table(show.sort_values("ejecucion", ascending=False), run, column_config={
        "calidad_despues": st.column_config.ProgressColumn("Calidad después", min_value=0, max_value=100, format="%.1f"),
        "calidad_antes": st.column_config.ProgressColumn("Calidad antes", min_value=0, max_value=100, format="%.1f")})
    c.download_csv("Descargar historial", hist, "historial_ejecuciones.csv", "dl_hist")

    names = list(hist["ejecucion"].sort_values(ascending=False))
    if len(names) < 2:
        return
    st.subheader("Comparar dos ejecuciones")
    a, b = st.columns(2)
    ea = a.selectbox("Ejecución A", names, index=1 if len(names) > 1 else 0, key="hist_a")
    eb = b.selectbox("Ejecución B", names, index=0, key="hist_b")
    ra = hist[hist["ejecucion"] == ea].iloc[0]
    rb = hist[hist["ejecucion"] == eb].iloc[0]
    keys = [k for k in hist.columns if k not in ("ejecucion", "inicio", "proyecto", "estado")]
    comp = pd.DataFrame({"indicador": keys, "A": [ra[k] for k in keys], "B": [rb[k] for k in keys]})
    comp["B − A"] = pd.to_numeric(comp["B"], errors="coerce") - pd.to_numeric(comp["A"], errors="coerce")
    c.table(comp, run)
    ca, cb = load_run(next(p for p in paths if p.name == ea)), load_run(next(p for p in paths if p.name == eb))
    cfg_a, cfg_b = ca.config, cb.config
    from ..data import flatten
    fa, fb = flatten(cfg_a), flatten(cfg_b)
    diff = pd.DataFrame([{"opción": k, "A": str(fa.get(k)), "B": str(fb.get(k))} for k in sorted(set(fa) | set(fb)) if fa.get(k) != fb.get(k) and not k.startswith(("proyecto.", "dashboard."))])
    st.markdown(f"**Diferencias de configuración:** {len(diff)}")
    if not diff.empty:
        c.table(diff, run)
    else:
        st.success("Las dos ejecuciones usaron la misma configuración.")

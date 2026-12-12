"""Página 4 · Variables numéricas: resumen de todas y análisis columna por columna."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from . import common as c


def render() -> None:
    run = c.current_run()
    c.header("Variables numéricas", "Distribución, forma y valores extremos de cada columna numérica (antes y después de la limpieza).", run)
    nums = run.columns_of("numerica", "despues") or run.columns_of("numerica", "antes")
    if not nums:
        c.missing("columnas numéricas", "La plantilla no detectó ninguna columna numérica.")
        return
    tab_all, tab_one = st.tabs(["Todas las numéricas", "Una columna a fondo"])

    with tab_all:
        base = run.table("diagnostico_final_numericas")
        if base.empty:
            base = run.table("diagnostico_inicial_numericas")
        _, df = run.best("despues")
        if base.empty:
            c.missing("diagnóstico numérico")
        else:
            t = base[base["columna"].isin(nums)].copy()
            if df is not None:
                t.insert(1, "Distribución", [charts.sparkline_values(df[col]) if col in df.columns else None for col in t["columna"]])
            show = [k for k in ("columna", "Distribución", "n_validos", "media", "mediana", "desv_est", "minimo", "maximo", "asimetria", "pct_atipicos_iqr", "n_ceros", "n_negativos") if k in t.columns]
            c.table(t[show], run, column_config={
                "Distribución": st.column_config.BarChartColumn("Distribución"),
                "pct_atipicos_iqr": st.column_config.ProgressColumn("% atípicos", min_value=0, max_value=100, format="%.1f"),
                "asimetria": st.column_config.NumberColumn("Asimetría", format="%.2f", help="0 = simétrica; positiva = cola larga a la derecha; |valor| > 1 ya es notable."),
                "media": st.column_config.NumberColumn(format="%.2f"), "mediana": st.column_config.NumberColumn(format="%.2f"), "desv_est": st.column_config.NumberColumn("Desv. estándar", format="%.2f"),
            })
            c.download_csv("Descargar este resumen", t[show].drop(columns=["Distribución"], errors="ignore"), "resumen_numericas.csv", "dl_num")
            if "asimetria" in t.columns:
                skew = t[t["asimetria"].abs() >= 1]
                if len(skew):
                    st.info(f"{len(skew)} columna(s) con asimetría fuerte (|asimetría| ≥ 1): " + ", ".join(f"`{x}`" for x in skew["columna"].head(6)) +
                            ". Si vas a modelar, conviene una transformación (logaritmo) o un escalado robusto: eso se hace en tu plantilla de modelos, no aquí.", icon="💡")

    with tab_one:
        col = c.column_picker("Columna", nums, "num_col")
        if col is None:
            return
        after_df = run.typed("despues")
        before_df = run.typed("antes")
        after = after_df[col] if after_df is not None and col in after_df.columns else None
        before = before_df[col] if before_df is not None and col in before_df.columns else None
        if after is None and before is None:
            c.missing("datos de la columna")
            return
        main = after if after is not None else before
        v = pd.to_numeric(main, errors="coerce").dropna()
        k = st.columns(6)
        stats = [("Válidos", c.fmt(len(v))), ("Promedio", c.fmt(v.mean(), 2)), ("Mediana", c.fmt(v.median(), 2)), ("Desv. estándar", c.fmt(v.std(), 2)),
                 ("Mínimo", c.fmt(v.min(), 2)), ("Máximo", c.fmt(v.max(), 2))]
        for slot, (label, val) in zip(k, stats):
            slot.metric(label, val, border=True)
        for which, label in (("antes", "el original"), ("despues", "el dataset limpio")):
            n_inf = run.infinite_counts(which).get(col, 0)
            if n_inf:
                st.warning(f"{c.fmt(n_inf)} valor(es) infinito(s) (±∞) en {label}: no se dibujan ni entran en los promedios de esta página.", icon="♾️")
        use_before = before is not None and after is not None and st.toggle("Comparar con el original", value=True, key="num_cmp")
        log_y = st.toggle("Eje vertical logarítmico (útil con colas largas)", value=False, key="num_log")
        bins = st.slider("Cantidad de barras", 10, 100, 40, key="num_bins")
        c1, c2 = st.columns(2)
        with c1:
            c.plot(charts.histogram(main, before if use_before else None, name=col, bins=bins, log_y=log_y), key="num_hist")
        with c2:
            c.plot(charts.qq_like(main, col), key="num_ecdf")
        frames = {"Antes": before, "Después": after} if use_before else {"Después" if after is not None else "Antes": main}
        c.plot(charts.boxes(frames, col), key="num_box")
        # lo que hizo la plantilla con esta columna
        imp = run.table("numerico_imputacion")
        if not imp.empty and (imp["columna"] == col).any():
            r = imp[imp["columna"] == col].iloc[0]
            st.markdown(f"**Vacíos:** había **{c.fmt(r['n_nulos_antes'])}** y se imputaron **{c.fmt(r['n_imputados'])}** con la estrategia `{r['estrategia']}` ({r.get('parametro', '')}).")
        ao = run.table("numerico_atipicos_resumen")
        if not ao.empty and (ao["columna"] == col).any():
            r = ao[ao["columna"] == col].iloc[0]
            st.markdown(f"**Atípicos:** {c.fmt(r['n_atipicos'])} ({r['pct_atipicos']:.1f} %); acción aplicada: `{r['accion']}`.")

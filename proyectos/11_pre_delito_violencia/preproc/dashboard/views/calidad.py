"""Página 3 · Calidad de datos: vacíos, duplicados, atípicos y consistencia."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from . import common as c


def render() -> None:
    run = c.current_run()
    c.header("Calidad de datos", "Dónde faltan datos, qué se repite, qué valores se salen de lo normal y qué quedó inconsistente.", run)
    tab_v, tab_d, tab_a, tab_c = st.tabs(["Vacíos", "Duplicados", "Atípicos", "Consistencia"])

    # --- vacíos ------------------------------------------------------------------------------------------------------
    with tab_v:
        ti, tf = run.table("diagnostico_inicial_tipos_y_nulos"), run.table("diagnostico_final_tipos_y_nulos")
        if ti.empty and tf.empty:
            c.missing("vacíos")
        else:
            n0, c0 = run.missing_cells("inicial")
            n1, c1 = run.missing_cells("final")
            a, b, d = st.columns(3)
            a.metric("Celdas vacías al inicio", c.fmt(n0), f"{100 * n0 / c0:.1f} % de las celdas" if c0 else None, delta_color="off", border=True)
            b.metric("Celdas vacías al final", c.fmt(n1), f"{100 * n1 / c1:.1f} % de las celdas" if c1 else None, delta_color="off", border=True)
            d.metric("Columnas con vacíos al final", c.fmt(int((tf["n_nulos"] > 0).sum()) if not tf.empty else None), border=True)
            m = pd.DataFrame({"columna": (ti if not ti.empty else tf)["columna"]})
            if not ti.empty:
                m["pct_antes"] = m["columna"].map(ti.set_index("columna")["pct_nulos"])
            if not tf.empty:
                m["pct_despues"] = m["columna"].map(tf.set_index("columna")["pct_nulos"])
            c.plot(charts.missing_by_column(m), key="cal_miss")
            used, df = run.best("antes")
            if df is not None and len(df) and df.isna().any().any():
                with st.expander(f"Mapa de vacíos del dataset {'original' if used == 'antes' else 'limpio'}", expanded=False):
                    c.plot(charts.missing_matrix(df), key="cal_matrix")
                    c.tip("Cada fila del gráfico agrupa varias filas del dataset. Las franjas oscuras que se repiten en varias columnas suelen indicar un mismo motivo (por ejemplo, una pregunta que no se hizo a ese grupo).")
            imp_n, imp_c = run.table("numerico_imputacion"), run.table("categorico_nulos")
            for label, t in (("Numéricas", imp_n), ("Categóricas", imp_c)):
                if not t.empty:
                    st.markdown(f"**Estrategia aplicada · {label}**")
                    cols = [k for k in ("columna", "estrategia", "n_nulos_antes", "n_imputados", "n_a_eliminar", "n_sin_imputar", "parametro") if k in t.columns]
                    c.table(t[cols], run)

    # --- duplicados --------------------------------------------------------------------------------------------------
    with tab_d:
        dd = run.table("comparacion_duplicados")
        if dd.empty:
            c.missing("duplicados")
        else:
            c.table(dd.rename(columns={"tipo": "Tipo", "columnas": "Se compara por", "repetidas_antes": "Repetidas antes", "repetidas_despues": "Repetidas después",
                                       "involucradas_antes": "Filas involucradas antes", "involucradas_despues": "Filas involucradas después"}), run)
            c.tip("«Repetidas» son las filas sobrantes (la primera aparición no cuenta). «Involucradas» incluye también la primera de cada grupo.")
        for name, label in (("categorico_duplicados", "Detalle de duplicados (categóricas)"), ("temporal_claves", "Claves temporales repetidas")):
            t = run.table(name)
            if not t.empty:
                st.markdown(f"**{label}**")
                c.table(t, run)

    # --- atípicos ------------------------------------------------------------------------------------------------------
    with tab_a:
        nf = run.table("diagnostico_final_numericas")
        ni = run.table("diagnostico_inicial_numericas")
        if nf.empty and ni.empty:
            c.missing("columnas numéricas")
        else:
            base = nf if not nf.empty else ni
            if "pct_atipicos_iqr" in base.columns:
                t = base[["columna", "pct_atipicos_iqr"]].rename(columns={"pct_atipicos_iqr": "pct"}).dropna()
                c.plot(charts.outlier_bars(t), key="cal_out")
            else:
                st.info("Ninguna columna numérica tiene valores válidos, así que no hay atípicos que calcular.", icon="ℹ️")
            c.tip("Regla IQR: un valor es atípico si está más allá de 1,5 veces el rango intercuartílico desde el primer o tercer cuartil. "
                  "Un atípico no es un error: puede ser un caso real extremo. La plantilla solo los trata si lo pides en `limpieza.numericos.outliers`.")
            show = [k for k in ("columna", "n_validos", "minimo", "q1", "mediana", "q3", "maximo", "limite_iqr_inf", "limite_iqr_sup", "n_atipicos_iqr", "pct_atipicos_iqr", "asimetria") if k in base.columns]
            c.table(base[show], run, column_config={"pct_atipicos_iqr": st.column_config.ProgressColumn("% atípicos", min_value=0, max_value=100, format="%.2f")})
            ar = run.table("numerico_atipicos_resumen")
            if not ar.empty:
                st.markdown("**Tratamiento aplicado**")
                c.table(ar, run)

    # --- consistencia ----------------------------------------------------------------------------------------------------
    with tab_c:
        cf = run.table("diagnostico_final_categoricas")
        if cf.empty:
            c.missing("columnas categóricas")
        else:
            bad = cf[cf["inconsistencias_formato"].fillna(0) > 0] if "inconsistencias_formato" in cf.columns else pd.DataFrame()
            if bad.empty:
                st.success("Ninguna categórica tiene inconsistencias de formato (mayúsculas, espacios o tildes distintas para lo mismo).")
            else:
                st.warning(f"{len(bad)} columna(s) con inconsistencias de formato.")
                c.table(bad, run)
            rare = cf[cf.get("categorias_raras_menos_1pct", pd.Series(dtype=float)).fillna(0) > 0] if "categorias_raras_menos_1pct" in cf.columns else pd.DataFrame()
            if not rare.empty:
                st.markdown("**Columnas con categorías raras (menos de 1 % de las filas)**")
                c.table(rare[["columna", "n_unicos", "categorias_raras_menos_1pct", "moda", "moda_pct"]], run)
        for name, label in (("diagnostico_final_sugerencias_numericas", "Sugerencias · numéricas"), ("diagnostico_final_sugerencias_categoricas", "Sugerencias · categóricas")):
            t = run.table(name)
            if not t.empty:
                with st.expander(label):
                    c.table(t, run)

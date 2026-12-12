"""Página 5 · Variables categóricas."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from ..data import entropy_balance
from . import common as c


def render() -> None:
    run = c.current_run()
    c.header("Variables categóricas", "Cuántas categorías tiene cada columna, qué tan balanceadas están y cómo cambiaron.", run)
    cats = run.columns_of("categorica", "despues") or run.columns_of("categorica", "antes")
    if not cats:
        c.missing("columnas categóricas", "La plantilla no detectó ninguna columna categórica.")
        return
    top = int(run.dash("top_categorias"))
    _, df = run.best("despues")
    tab_all, tab_one = st.tabs(["Todas las categóricas", "Una columna a fondo"])

    with tab_all:
        rows = []
        if df is not None:
            for col in cats:
                if col in df.columns:
                    vc = df[col].value_counts(dropna=True)
                    rows.append({"columna": col, "n_categorias": int(len(vc)), "balance": round(entropy_balance(vc), 3),
                                 "categoría más común": str(vc.index[0]) if len(vc) else "—", "% de la más común": round(100 * vc.iloc[0] / vc.sum(), 1) if len(vc) else None,
                                 "vacíos": int(df[col].isna().sum())})
        if not rows:
            c.missing("datos categóricos")
        else:
            t = pd.DataFrame(rows)
            c.plot(charts.balance_scatter(t), key="cat_bal")
            c.tip("Balance cerca de 1: las categorías pesan parecido. Cerca de 0: casi todas las filas están en una sola categoría y la columna aporta poco a un modelo.")
            c.table(t.sort_values("balance"), run, column_config={
                "balance": st.column_config.ProgressColumn("Balance", min_value=0, max_value=1, format="%.2f"),
                "% de la más común": st.column_config.ProgressColumn("% de la más común", min_value=0, max_value=100, format="%.1f")})
            base = run.table("diagnostico_final_categoricas")
            if not base.empty and "inconsistencias_formato" in base.columns and (base["inconsistencias_formato"].fillna(0) > 0).any():
                st.warning("Hay columnas con inconsistencias de formato; mira «Calidad de datos › Consistencia».")

    with tab_one:
        col = c.column_picker("Columna", cats, "cat_col")
        if col is None:
            return
        after = run.typed("despues")
        before = run.typed("antes")
        a = after[col].dropna() if after is not None and col in after.columns else None
        b = before[col].dropna() if before is not None and col in before.columns else None
        main = a if a is not None else b
        if main is None:
            c.missing("datos de la columna")
            return
        vc = main.value_counts()
        k = st.columns(4)
        k[0].metric("Categorías", c.fmt(len(vc)), border=True)
        k[1].metric("Más común", str(vc.index[0]) if len(vc) else "—", f"{100 * vc.iloc[0] / vc.sum():.1f} % de las filas" if len(vc) else None, delta_color="off", border=True)
        k[2].metric("Balance", f"{entropy_balance(vc):.2f}", border=True, help="1 = categorías parejas; 0 = casi todo en una.")
        k[3].metric("Vacíos", c.fmt(int((after[col] if after is not None else before[col]).isna().sum())), border=True)
        compare = a is not None and b is not None and st.toggle("Comparar con el original", value=True, key="cat_cmp")
        n_top = st.slider("Cuántas categorías mostrar", 5, 40, top, key="cat_top")
        if compare:
            c.plot(charts.category_compare(b, a, top=n_top, name=col), key="cat_cmp_chart")
        else:
            c.plot(charts.top_categories(vc, top=n_top, name=col), key="cat_top_chart")
        fr = run.table("diagnostico_final_frecuencias_categoricas")
        if not fr.empty and (fr["columna"] == col).any():
            with st.expander("Tabla de frecuencias"):
                c.table(fr[fr["columna"] == col][["categoria", "n", "pct"]], run)
        nul = run.table("categorico_nulos")
        if not nul.empty and (nul["columna"] == col).any():
            r = nul[nul["columna"] == col].iloc[0]
            st.markdown(f"**Vacíos:** había **{c.fmt(r['n_nulos_antes'])}**; estrategia `{r['estrategia']}` ({r.get('parametro', '')}).")

"""Página 7 · Relaciones entre columnas: correlación, asociación y dispersión."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from .. import charts
from ..data import RunData, cramers_v, eta_squared
from . import common as c

MAX_COLS = 30


@st.cache_data(show_spinner="Calculando correlaciones…", max_entries=16)
def _corr(_run: RunData, key: str, cols: tuple[str, ...], method: str) -> pd.DataFrame:
    return _run.sample("despues" if _run.has_frame("despues") else "antes")[list(cols)].corr(method=method, numeric_only=True)


@st.cache_data(show_spinner="Calculando asociación entre categóricas…", max_entries=16)
def _cramer(_run: RunData, key: str, cols: tuple[str, ...]) -> pd.DataFrame:
    df = _run.sample("despues" if _run.has_frame("despues") else "antes")
    m = pd.DataFrame(np.eye(len(cols)), index=cols, columns=cols)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            m.loc[a, b] = m.loc[b, a] = cramers_v(df[a], df[b])
    return m


@st.cache_data(show_spinner="Calculando η² (número ↔ categoría)…", max_entries=16)
def _eta(_run: RunData, key: str, nums: tuple[str, ...], cats: tuple[str, ...]) -> pd.DataFrame:
    df = _run.sample("despues" if _run.has_frame("despues") else "antes")
    return pd.DataFrame({cat: [eta_squared(df[n], df[cat]) for n in nums] for cat in cats}, index=list(nums))


def _top_pairs(m: pd.DataFrame, absolute: bool = True, n: int = 15) -> pd.DataFrame:
    rows = []
    cols = list(m.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            v = m.loc[a, b]
            if pd.notna(v):
                rows.append({"columna A": a, "columna B": b, "valor": float(v), "fuerza": abs(float(v)) if absolute else float(v)})
    return pd.DataFrame(rows).sort_values("fuerza", ascending=False).head(n).drop(columns="fuerza") if rows else pd.DataFrame(columns=["columna A", "columna B", "valor"])


def _verbal(r: float) -> str:
    a = abs(r)
    return "casi idénticas" if a >= 0.9 else "fuerte" if a >= 0.7 else "moderada" if a >= 0.4 else "débil" if a >= 0.2 else "casi nula"


def render() -> None:
    run = c.current_run()
    c.header("Relaciones entre columnas", "Qué columnas se mueven juntas. Sirve para detectar redundancias antes de modelar.", run)
    used, df = run.best("despues")
    if df is None:
        c.needs_frame(run)
        return
    nums = [x for x in run.columns_of("numerica", used) if df[x].nunique(dropna=True) > 1]
    cats = [x for x in run.columns_of("categorica", used) if 2 <= df[x].nunique(dropna=True) <= 30]
    key = f"{run.name}:{used}"
    t1, t2, t3, t4 = st.tabs(["Correlación numérica", "Asociación entre categóricas", "Número ↔ categoría", "Dispersión libre"])

    with t1:
        if len(nums) < 2:
            c.missing("al menos dos columnas numéricas")
        else:
            if len(nums) > MAX_COLS:
                st.caption(f"Hay {len(nums)} columnas numéricas; se usan las {MAX_COLS} con más variación relativa.")
                spread = (df[nums].std() / df[nums].mean().abs().replace(0, np.nan)).abs().sort_values(ascending=False)
                nums = list(spread.head(MAX_COLS).index)
            method = st.radio("Método", ["pearson", "spearman"], index=0 if run.dash("correlacion_metodo") == "pearson" else 1, horizontal=True, key="rel_method",
                              help="Pearson mide relación en línea recta; Spearman mide si una sube cuando la otra sube (aunque no sea recta) y resiste mejor los atípicos.")
            corr = _corr(run, key, tuple(nums), method)
            c.plot(charts.corr_heatmap(corr, f"Correlación de {method.capitalize()}"), key="rel_corr")
            top = _top_pairs(corr)
            if not top.empty:
                top["lectura"] = top["valor"].map(lambda v: f"{_verbal(v)} ({'positiva' if v > 0 else 'negativa'})")
                st.markdown("**Los pares más relacionados**")
                c.table(top, run, column_config={"valor": st.column_config.NumberColumn("r", format="%.2f")})
                if top["valor"].abs().iloc[0] >= 0.85:
                    st.info("Un par con |r| ≥ 0,85 mide casi lo mismo. En un clustering o un modelo lineal pesa doble; considera dejar solo una de las dos.", icon="💡")
            c.tip("Correlación no es causa: dos columnas pueden moverse juntas por una tercera.")

    with t2:
        if len(cats) < 2:
            c.missing("al menos dos columnas categóricas")
        else:
            use = cats[:MAX_COLS]
            m = _cramer(run, key, tuple(use))
            c.plot(charts.assoc_heatmap(m, "V de Cramér (0 = independientes, 1 = una determina la otra)", "V"), key="rel_cramer")
            top = _top_pairs(m)
            if not top.empty:
                st.markdown("**Los pares más asociados**")
                c.table(top, run, column_config={"valor": st.column_config.NumberColumn("V", format="%.2f")})
            a, b = st.columns(2)
            ca = a.selectbox("Columna A", use, key="rel_ca")
            cb = b.selectbox("Columna B", [x for x in use if x != ca] or use, key="rel_cb")
            tab = pd.crosstab(df[ca], df[cb])
            if tab.shape[0] <= 30 and tab.shape[1] >= 1:
                c.plot(charts.stacked_share(tab.loc[tab.sum(axis=1).sort_values(ascending=False).head(20).index], ca, cb), key="rel_stack")

    with t3:
        if not nums or not cats:
            c.missing("una columna numérica y una categórica")
        else:
            n_use, c_use = nums[:MAX_COLS], cats[:MAX_COLS]
            e = _eta(run, key, tuple(n_use), tuple(c_use))
            c.plot(charts.assoc_heatmap(e.fillna(0), "η² · cuánto de la variación de un número explica una categoría", "η²"), key="rel_eta")
            a, b = st.columns(2)
            num = a.selectbox("Número", n_use, key="rel_en")
            cat = b.selectbox("Categoría", c_use, key="rel_ec")
            c.plot(charts.group_box(df, num, cat), key="rel_gbox")

    with t4:
        both = [x for x in run.columns_of("numerica", used) if df[x].notna().sum() > 2]
        if len(both) < 2:
            c.missing("al menos dos columnas numéricas")
        else:
            a, b, d = st.columns(3)
            x = a.selectbox("Eje X", both, index=0, key="rel_x")
            y = b.selectbox("Eje Y", [v for v in both if v != x], key="rel_y")
            color = d.selectbox("Color por (opcional)", ["(ninguno)"] + cats, key="rel_color")
            smp = run.sample(used)
            c.plot(charts.scatter(smp, x, y, None if color == "(ninguno)" else color), key="rel_scatter")
            if len(smp) < len(df):
                c.tip(f"Se grafica una muestra de {len(smp):,} filas para que sea rápido.".replace(",", " "))

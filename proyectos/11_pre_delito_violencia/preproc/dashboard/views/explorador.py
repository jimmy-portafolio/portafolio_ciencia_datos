"""Página 10 · Explorador de datos: filtra, busca y descarga cualquiera de los datasets de la ejecución."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ..data import ROLE_LABELS
from . import common as c

MAX_FILTERS = 6


def render() -> None:
    run = c.current_run()
    c.header("Explorador de datos", "Mira las filas, filtra por columnas y descarga la parte que necesites. No modifica ningún archivo.", run)
    options = {label: which for label, which in (("Dataset limpio", "despues"), ("Dataset original (sin cambios)", "antes"), ("Marcas de limpieza", "marcas")) if run.has_frame(which)}
    if not options:
        c.missing("datasets", "Activa la exportación de `dataset_limpio`, `dataset_sin_cambios` o `marcas_de_limpieza` en settings.yaml.")
        return
    label = st.radio("Dataset", list(options), horizontal=True, key="exp_ds")
    which = options[label]
    df = run.typed(which) if which != "marcas" else run.frame("marcas")
    if df is None or df.empty:
        c.missing("filas")
        return
    roles = run.roles()

    with st.sidebar:
        st.markdown("### Filtros del explorador")
        chosen = st.multiselect("Columnas a filtrar", list(df.columns), max_selections=MAX_FILTERS, key="exp_filter_cols", help=f"Hasta {MAX_FILTERS}.")
    mask = pd.Series(True, index=df.index)
    for col in chosen:
        s = df[col]
        with st.sidebar:
            if pd.api.types.is_datetime64_any_dtype(s) and s.notna().any():
                lo, hi = s.min().date(), s.max().date()
                r = st.date_input(col, (lo, hi), min_value=lo, max_value=hi, key=f"exp_f_{col}")
                if isinstance(r, tuple) and len(r) == 2:
                    mask &= s.between(pd.Timestamp(r[0]), pd.Timestamp(r[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)) | s.isna()
            elif pd.api.types.is_numeric_dtype(s) and s.nunique() > 12 and s.notna().any():
                lo, hi = float(s.min()), float(s.max())
                if lo < hi:
                    a, b = st.slider(col, lo, hi, (lo, hi), key=f"exp_f_{col}")
                    mask &= s.between(a, b) | s.isna()
            else:
                vals = s.dropna().astype(str).value_counts().head(200).index.tolist()
                pick = st.multiselect(col, vals, key=f"exp_f_{col}", placeholder="Todos")
                if pick:
                    mask &= s.astype(str).isin(pick)
    q = st.text_input("Buscar texto en cualquier columna", key="exp_search", placeholder="Ej.: La Paz")
    if q:
        mask &= df.astype(str).apply(lambda col: col.str.contains(q, case=False, na=False, regex=False)).any(axis=1)
    view = df[mask]

    k = st.columns(4)
    k[0].metric("Filas mostradas", c.fmt(len(view)), f"{100 * len(view) / len(df):.0f} % del total", delta_color="off", border=True)
    k[1].metric("Columnas", c.fmt(view.shape[1]), border=True)
    k[2].metric("Celdas vacías", c.fmt(int(view.isna().sum().sum())), border=True)
    k[3].metric("Filas repetidas", c.fmt(int(view.duplicated().sum())), border=True)

    shown_cols = st.multiselect("Columnas a mostrar", list(view.columns), default=list(view.columns)[:40], key="exp_cols")
    cfg = {}
    for col in shown_cols:
        if pd.api.types.is_numeric_dtype(view[col]) and roles.get(col) == "numerica":
            cfg[col] = st.column_config.NumberColumn(col, format="%.4g")
    c.table(view[shown_cols] if shown_cols else view, run, height=460, column_config=cfg)
    out = view[shown_cols] if shown_cols else view
    csv = run.cfg("exportacion.csv", {}) or {}
    st.download_button("Descargar lo que se ve (CSV)", out.to_csv(index=False, sep=csv.get("separador", ","), decimal=csv.get("decimal", ".")).encode(csv.get("codificacion", "utf-8-sig")),
                       file_name="seleccion.csv", mime="text/csv", key="dl_exp", icon=":material/download:")

    with st.expander("Perfil rápido de una columna"):
        col = st.selectbox("Columna", list(view.columns), key="exp_prof")
        s = view[col]
        st.markdown(f"**Tipo detectado:** {ROLE_LABELS.get(roles.get(col, 'otra'), 'Otra')} · **Vacíos:** {int(s.isna().sum())} · **Distintos:** {s.nunique()}")
        if pd.api.types.is_numeric_dtype(s):
            st.dataframe(s.describe().to_frame("valor").T, hide_index=True)
        else:
            st.dataframe(s.value_counts().head(15).rename_axis(col).reset_index(name="filas"), hide_index=True)

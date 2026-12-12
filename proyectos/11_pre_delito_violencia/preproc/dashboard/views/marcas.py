"""Página 8 · Marcas de limpieza: qué celdas y filas tocó la plantilla (y cómo excluirlas)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import charts
from ..data import RunData, flag_base, flag_kind
from . import common as c


def flag_columns(run: RunData, marks: pd.DataFrame) -> list[str]:
    ids = set(run.cfg("dataset.identificadores", []) or [])
    return [col for col in marks.columns if col != "fila_original" and col not in ids and set(pd.unique(marks[col].dropna())) <= {0, 1}]


def render() -> None:
    run = c.current_run()
    c.header("Marcas de limpieza", "La plantilla no cambia tus datos sin avisar: cada imputación, atípico o duplicado queda marcado con 0/1.", run)
    marks = run.frame("marcas")
    if marks is None or marks.empty:
        c.missing("marcas", "En esta ejecución no se guardó `marcas_de_limpieza` (o no hubo nada que marcar). Se controla en `exportacion.marcas_de_limpieza`.")
        return
    flags = flag_columns(run, marks)
    if not flags:
        st.success("No hay marcas: la limpieza no tuvo que tocar nada.")
        return
    any_flag = marks[flags].sum(axis=1) > 0
    kinds = pd.DataFrame({"columna": [flag_base(f) for f in flags], "tipo": [flag_kind(f) for f in flags], "filas": [int(marks[f].sum()) for f in flags], "marca": flags})
    k = st.columns(4)
    k[0].metric("Filas con alguna marca", c.fmt(int(any_flag.sum())), f"{100 * any_flag.mean():.1f} % de las filas", delta_color="off", border=True)
    k[1].metric("Total de marcas", c.fmt(int(kinds["filas"].sum())), border=True, help="Suma de celdas/filas marcadas (una fila puede tener varias).")
    k[2].metric("Columnas de marca", c.fmt(len(flags)), border=True)
    k[3].metric("Tipos de marca", c.fmt(kinds["tipo"].nunique()), border=True)

    tab_a, tab_b, tab_c = st.tabs(["Resumen", "Filas marcadas", "Excluir y descargar"])
    with tab_a:
        c1, c2 = st.columns(2)
        with c1:
            c.plot(charts.flags_by_kind(kinds.groupby("tipo", as_index=False)["filas"].sum()), key="mk_kind")
        with c2:
            c.plot(charts.flags_by_column(kinds[kinds["filas"] > 0]), key="mk_col")
        types = kinds.groupby("tipo")["marca"].apply(list).to_dict()
        if len(types) >= 2:
            any_by_type = {t: (marks[cols].sum(axis=1) > 0) for t, cols in types.items()}
            co = pd.DataFrame({b: [100 * (any_by_type[a] & any_by_type[b]).sum() / max(any_by_type[a].sum(), 1) for a in any_by_type] for b in any_by_type}, index=list(any_by_type))
            c.plot(charts.flags_cooccurrence(co), key="mk_co")
            c.tip("Lee cada fila: «de las filas que tienen la marca de la izquierda, ¿qué % tiene también la de arriba?».")
        if "fila_original" in marks.columns:
            pos = marks.loc[any_flag, "fila_original"]
            if len(pos):
                c.plot(charts.flags_by_position(pos, int(marks["fila_original"].max())), key="mk_pos")
        with st.expander("Qué significa cada tipo"):
            st.markdown("- **Valor imputado**: la celda estaba vacía y se rellenó.\n- **Atípico**: valor fuera de la regla IQR (se marca; no se corrige).\n"
                        "- **Fecha inválida / fuera de rango**: texto que no era fecha o fecha fuera del rango permitido.\n- **No convertible a número**: texto en una columna numérica.\n"
                        "- **Fila duplicada / clave repetida**: filas repetidas según tu configuración.\n- **Requiere revisión**: una regla de validación con severidad REVIEW la señaló.")

    with tab_b:
        pick = st.multiselect("Mostrar solo filas con estos tipos de marca", sorted(kinds["tipo"].unique()), key="mk_pick", placeholder="Todos")
        cols = [m for m in flags if not pick or flag_kind(m) in pick]
        mask = marks[cols].sum(axis=1) > 0
        st.caption(f"{c.fmt(int(mask.sum()))} filas cumplen.")
        shown = marks.loc[mask, [x for x in marks.columns if x not in flags or x in cols]]
        c.table(shown, run)
        c.download_csv("Descargar estas filas", shown, "filas_marcadas.csv", "dl_mk")

    with tab_c:
        st.markdown("Quita del dataset limpio las filas que tengan ciertas marcas y descárgalo. **El original y el limpio no se modifican**; es una copia.")
        limpio = run.frame("despues")
        if limpio is None or len(limpio) != len(marks):
            st.info("Para esto hace falta que `dataset_limpio` y `marcas_de_limpieza` estén exportados (mismo número de filas).")
            return
        drop_kinds = st.multiselect("Excluir filas con alguna de estas marcas", sorted(kinds["tipo"].unique()), key="mk_drop")
        drop_cols = [m for m in flags if flag_kind(m) in drop_kinds]
        keep = ~(marks[drop_cols].sum(axis=1) > 0) if drop_cols else pd.Series(True, index=marks.index)
        st.metric("Filas que quedarían", c.fmt(int(keep.sum())), f"{int((~keep).sum())} menos", delta_color="off", border=True)
        out = limpio[keep.to_numpy()]
        csv = run.cfg("exportacion.csv", {}) or {}
        st.download_button("Descargar dataset limpio filtrado (CSV)", out.to_csv(index=False, sep=csv.get("separador", ","), decimal=csv.get("decimal", ".")).encode(csv.get("codificacion", "utf-8-sig")),
                           file_name="dataset_limpio_filtrado.csv", mime="text/csv", key="dl_mk_clean", icon=":material/download:")

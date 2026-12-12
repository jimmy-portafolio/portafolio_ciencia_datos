"""Piezas compartidas por las páginas (encabezado, gráficos, descargas, ejecución actual)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from .. import theme
from ..data import ROLE_LABELS, STATUS_LABELS, RunData, load_run

PLOT_CONFIG = {"displaylogo": False, "toImageButtonOptions": {"format": "png", "scale": 2}, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


@st.cache_resource(show_spinner=False, max_entries=8)
def _load(path: str, stamp: float) -> RunData:
    return load_run(path)


def current_run() -> RunData:
    """Ejecución elegida en la barra lateral (se vuelve a leer si cambió el resumen en disco)."""
    path = Path(st.session_state["run_path"])
    summary = path / "resumen_ejecucion.json"
    stamp = summary.stat().st_mtime if summary.exists() else 0.0
    return _load(str(path), stamp)


def all_runs() -> list[Path]:
    return [Path(p) for p in st.session_state.get("all_run_paths", [])]


def _inline_code(text: str) -> str:
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def header(title: str, subtitle: str, run: RunData | None = None) -> None:
    st.markdown(theme.CSS, unsafe_allow_html=True)
    subtitle = _inline_code(subtitle)
    st.markdown(f'<div class="pp-hero"><h1>{title}</h1><div class="pp-sub">{subtitle}</div></div>', unsafe_allow_html=True)
    if run is not None:
        st.caption(f"Proyecto **{run.project}** · ejecución `{run.name}` · estado: {STATUS_LABELS.get(run.status, run.status)}")


def plot(fig: Any, key: str | None = None) -> None:
    st.plotly_chart(fig, theme=None, config=PLOT_CONFIG, key=key)


def tip(text: str) -> None:
    st.markdown(f'<div class="pp-help">{_inline_code(text)}</div>', unsafe_allow_html=True)


def chips(items: list[str]) -> None:
    st.markdown("".join(f'<span class="pp-chip">{i}</span>' for i in items), unsafe_allow_html=True)


def missing(what: str, hint: str = "") -> None:
    st.info(f"No hay datos de **{what}** en esta ejecución. {hint}".strip(), icon="ℹ️")


def download_csv(label: str, df: pd.DataFrame, filename: str, key: str) -> None:
    st.download_button(label, df.to_csv(index=False).encode("utf-8-sig"), file_name=filename, mime="text/csv", key=key, icon=":material/download:")


def table(df: pd.DataFrame, run: RunData, height: int | None = None, **kwargs: Any) -> None:
    limit = int(run.dash("max_filas_tabla"))
    if len(df) > limit:
        st.caption(f"Se muestran las primeras {limit:,} de {len(df):,} filas (el límite se cambia en `dashboard.max_filas_tabla`).".replace(",", " "))
        df = df.head(limit)
    if height is not None:
        kwargs["height"] = height
    st.dataframe(df, hide_index=True, **kwargs)


def fmt(x: float | int | None, decimals: int = 0) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:,.{decimals}f}".replace(",", " ")


def delta(after: float | None, before: float | None, decimals: int = 0, invert: bool = False) -> str | None:
    if after is None or before is None:
        return None
    d = after - before
    return None if d == 0 else f"{d:+,.{decimals}f}".replace(",", " ")


def role_label(role: str) -> str:
    return ROLE_LABELS.get(role, role)


def column_picker(label: str, options: list[str], key: str, help: str | None = None) -> str | None:
    if not options:
        return None
    return st.selectbox(label, options, key=key, help=help)


def needs_frame(run: RunData, which: str = "despues") -> pd.DataFrame | None:
    used, df = run.best(which)
    if df is None:
        missing("los datos", "Activa `exportacion.dataset_limpio` o `exportacion.dataset_sin_cambios` en settings.yaml y vuelve a ejecutar.")
        return None
    if used != which:
        st.caption(f"ℹ️ Esta ejecución no exportó {'el dataset limpio' if which == 'despues' else 'el dataset sin cambios'}; se usa {'el original' if used == 'antes' else 'el limpio'}.")
    return df


def kind_counts(role_map: dict[str, str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in role_map.values():
        out[r] = out.get(r, 0) + 1
    return out

"""Colores, plantilla de Plotly y estilos del dashboard (claro y oscuro).

Los colores salen de una paleta categórica de 8 posiciones validada con el script de accesibilidad del skill ``dataviz``
(separación para daltonismo, banda de luminosidad y contraste, en modo claro y en modo oscuro). Reglas que se respetan:

* "Antes" siempre gris y "después" siempre azul (igual que los reportes PNG de la plantilla).
* Las categorías usan los colores en orden fijo; si hay más de 8, se agrupan en "Otras".
* Los estados (correcto / atención / grave / crítico) llevan ícono y texto, nunca solo color.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import plotly.io as pio

# --- paletas ----------------------------------------------------------------------------------------------------------
CATEGORICAL = {
    "light": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"],
    "dark": ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"],
}
INK = {
    "light": {"primary": "#0b0b0b", "secondary": "#52514e", "muted": "#8a8984", "grid": "#e4e3df", "surface": "#fcfcfb"},
    "dark": {"primary": "#f0efec", "secondary": "#c3c2b7", "muted": "#8d8c85", "grid": "#33332f", "surface": "#1a1a19"},
}
BEFORE = {"light": "#9a9993", "dark": "#7d7c76"}   # gris: "antes"
AFTER = {"light": "#2a78d6", "dark": "#3987e5"}    # azul: "después"
SEQUENTIAL = {
    "light": ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"],
    "dark": ["#0d366b", "#184f95", "#256abf", "#3987e5", "#6da7ec", "#9ec5f4", "#cde2fb"],
}
DIVERGING = {  # azul <-> gris <-> rojo
    "light": ["#2a78d6", "#8fb8ea", "#f0efec", "#f0a3a2", "#e34948"],
    "dark": ["#3987e5", "#2a5a96", "#383835", "#9a3d3c", "#e66767"],
}
STATUS = {"ok": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b", "info": "#2a78d6"}
STATUS_ICON = {"ok": "✅", "warning": "⚠️", "serious": "🟠", "critical": "⛔", "info": "ℹ️"}
OTHERS = "#b9b8b2"   # el grupo "Otras" no usa un color de la paleta


def is_dark() -> bool:
    """¿El tema de Streamlit es oscuro? (cae a claro si no se puede saber)."""
    try:
        import streamlit as st

        return getattr(st.context.theme, "type", "light") == "dark"
    except Exception:
        return False


def mode() -> str:
    return "dark" if is_dark() else "light"


def categorical(n: int | None = None, dark: bool | None = None) -> list[str]:
    cols = CATEGORICAL["dark" if (is_dark() if dark is None else dark) else "light"]
    return cols if n is None else cols[:n]


def color_map(names: list[str], dark: bool | None = None) -> dict[str, str]:
    """Un color fijo por nombre (en el orden recibido); a partir del 9.º, gris neutro ("Otras")."""
    cols = categorical(dark=dark)
    return {str(n): (cols[i] if i < len(cols) else OTHERS) for i, n in enumerate(names)}


def sequential(dark: bool | None = None) -> list[list[Any]]:
    cols = SEQUENTIAL["dark" if (is_dark() if dark is None else dark) else "light"]
    return [[i / (len(cols) - 1), c] for i, c in enumerate(cols)]


def diverging(dark: bool | None = None) -> list[list[Any]]:
    cols = DIVERGING["dark" if (is_dark() if dark is None else dark) else "light"]
    return [[i / (len(cols) - 1), c] for i, c in enumerate(cols)]


def before_after(dark: bool | None = None) -> tuple[str, str]:
    m = "dark" if (is_dark() if dark is None else dark) else "light"
    return BEFORE[m], AFTER[m]


def accent(dark: bool | None = None) -> str:
    return AFTER["dark" if (is_dark() if dark is None else dark) else "light"]


# --- plantilla de Plotly ----------------------------------------------------------------------------------------------
def plotly_template(dark: bool | None = None) -> go.layout.Template:
    m = "dark" if (is_dark() if dark is None else dark) else "light"
    ink = INK[m]
    return go.layout.Template(layout=dict(
        font=dict(family="Source Sans, Segoe UI, system-ui, sans-serif", size=13, color=ink["secondary"]),
        title=dict(font=dict(size=15, color=ink["primary"]), x=0, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        colorway=CATEGORICAL[m],
        xaxis=dict(gridcolor=ink["grid"], zerolinecolor=ink["grid"], linecolor=ink["grid"], tickcolor=ink["grid"],
                   title=dict(font=dict(size=12, color=ink["secondary"])), automargin=True),
        yaxis=dict(gridcolor=ink["grid"], zerolinecolor=ink["grid"], linecolor=ink["grid"], tickcolor=ink["grid"],
                   title=dict(font=dict(size=12, color=ink["secondary"])), automargin=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=12, color=ink["secondary"]), title=dict(text="")),
        hoverlabel=dict(bgcolor=ink["surface"], font=dict(color=ink["primary"], size=12), bordercolor=ink["grid"]),
        margin=dict(l=8, r=8, t=56, b=8),
        bargap=0.25, bargroupgap=0.08,
        coloraxis=dict(colorbar=dict(outlinewidth=0, thickness=12, tickfont=dict(color=ink["secondary"]))),
    ))


def style(fig: go.Figure, title: str | None = None, height: int | None = 380, dark: bool | None = None, legend: bool | None = None) -> go.Figure:
    """Aplica la plantilla (claro/oscuro), el título y la altura. Marcas finas y redondeadas como pide la guía de estilo."""
    d = is_dark() if dark is None else dark
    fig.update_layout(template=plotly_template(d))
    if title is not None:
        fig.update_layout(title_text=title)
    if height:
        fig.update_layout(height=height)
    if legend is not None:
        fig.update_layout(showlegend=legend)
    fig.update_traces(selector=dict(type="bar"), marker_cornerradius=4)
    fig.update_traces(selector=dict(type="scatter", mode="lines"), line=dict(width=2))
    return fig


def empty_figure(message: str, height: int = 200) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=14))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, height=height, legend=False)


pio.templates.default = "plotly"

# --- CSS --------------------------------------------------------------------------------------------------------------
CSS = """
<style>
/* tarjetas de métricas con borde suave */
div[data-testid="stMetric"] { padding: .15rem .1rem; }
div[data-testid="stMetricLabel"] p { font-size: .82rem; opacity: .75; letter-spacing: .01em; }
/* encabezado de cada página */
.pp-hero { margin: 0 0 .4rem 0; }
.pp-hero h1 { font-size: 1.9rem; margin-bottom: .1rem; }
.pp-hero .pp-sub { opacity: .7; font-size: .95rem; }
/* hallazgos */
.pp-insight { border-left: 4px solid var(--pp-c, #2a78d6); padding: .45rem .8rem; margin: .35rem 0;
              background: color-mix(in srgb, var(--pp-c, #2a78d6) 7%, transparent); border-radius: 0 8px 8px 0; }
.pp-insight b { display: block; font-size: .98rem; }
.pp-insight span { opacity: .8; font-size: .88rem; }
.pp-insight small { opacity: .55; }
/* chips */
.pp-chip { display: inline-block; padding: .08rem .55rem; border-radius: 999px; font-size: .78rem; margin: 0 .25rem .25rem 0;
           border: 1px solid color-mix(in srgb, currentColor 25%, transparent); opacity: .85; }
/* texto de ayuda bajo los gráficos */
.pp-help { opacity: .65; font-size: .82rem; margin: -.2rem 0 .6rem 0; }
</style>
"""

LEVEL_COLOR = {"critical": STATUS["critical"], "warning": STATUS["warning"], "info": STATUS["info"], "ok": STATUS["ok"]}

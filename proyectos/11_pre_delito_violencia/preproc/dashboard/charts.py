"""Constructores de gráficos Plotly (funciones puras: reciben datos y devuelven una figura). No conocen ningún dataset."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import theme

OTHERS_LABEL = "Otras"


def _ba() -> tuple[str, str]:
    return theme.before_after()


# ----------------------------------------------------------------------------------------------------------------------
# Calidad y vacíos
# ----------------------------------------------------------------------------------------------------------------------
def quality_dimensions(before: dict[str, float | None], after: dict[str, float | None], labels: dict[str, str]) -> go.Figure:
    keys = [k for k in labels if before.get(k) is not None or after.get(k) is not None]
    cb, ca = _ba()
    fig = go.Figure()
    fig.add_bar(y=[labels[k] for k in keys], x=[before.get(k) for k in keys], orientation="h", name="Antes", marker_color=cb,
                text=[None if before.get(k) is None else f"{before[k]:.1f}" for k in keys], textposition="outside", cliponaxis=False)
    fig.add_bar(y=[labels[k] for k in keys], x=[after.get(k) for k in keys], orientation="h", name="Después", marker_color=ca,
                text=[None if after.get(k) is None else f"{after[k]:.1f}" for k in keys], textposition="outside", cliponaxis=False)
    fig.update_layout(barmode="group", xaxis=dict(range=[0, 108], title="Puntaje (0–100)"), yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Calidad por dimensión", height=70 + 70 * len(keys))


def missing_by_column(t: pd.DataFrame, top: int = 25) -> go.Figure:
    """``t`` con columnas: columna, pct_antes, pct_despues (cualquiera puede faltar)."""
    cb, ca = _ba()
    d = t.copy()
    d["_max"] = d[[c for c in ("pct_antes", "pct_despues") if c in d.columns]].max(axis=1)
    d = d.sort_values("_max", ascending=False).head(top)
    d = d[d["_max"] > 0]
    if d.empty:
        return theme.empty_figure("No hay celdas vacías en ninguna columna 🎉")
    fig = go.Figure()
    if "pct_antes" in d:
        fig.add_bar(y=d["columna"], x=d["pct_antes"], orientation="h", name="Antes", marker_color=cb, hovertemplate="%{y}<br>Antes: %{x:.1f} %<extra></extra>")
    if "pct_despues" in d:
        fig.add_bar(y=d["columna"], x=d["pct_despues"], orientation="h", name="Después", marker_color=ca, hovertemplate="%{y}<br>Después: %{x:.1f} %<extra></extra>")
    fig.update_layout(barmode="group", xaxis_title="% de celdas vacías", yaxis=dict(autorange="reversed", automargin=True))
    return theme.style(fig, "Celdas vacías por columna", height=140 + 38 * len(d))


def missing_matrix(df: pd.DataFrame, max_cols: int = 40, bands: int = 120) -> go.Figure:
    """Mapa de vacíos: filas agrupadas en franjas (eje Y) y columnas (eje X). Color = % de vacíos de la franja."""
    cols = list(df.columns)
    nulls = df.isna().mean().sort_values(ascending=False)
    cols = [c for c in nulls.index if nulls[c] > 0][:max_cols] or list(nulls.index[:max_cols])
    sub = df[cols].isna()
    n = len(sub)
    bands = max(1, min(bands, n))
    edges = np.linspace(0, n, bands + 1).astype(int)
    z = np.vstack([sub.iloc[a:b].mean().to_numpy() * 100 if b > a else np.zeros(len(cols)) for a, b in zip(edges[:-1], edges[1:])])
    ytxt = [f"filas {a + 1}–{b}" for a, b in zip(edges[:-1], edges[1:])]
    fig = go.Figure(go.Heatmap(z=z, x=cols, y=ytxt, colorscale=theme.sequential(), zmin=0, zmax=100,
                               colorbar=dict(title="% vacío"), hovertemplate="%{x}<br>%{y}<br>%{z:.0f} % vacío<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showticklabels=False)
    fig.update_xaxes(tickangle=-45)
    return theme.style(fig, "Dónde faltan datos (cada fila del gráfico agrupa varias filas del dataset)", height=460)


def row_waterfall(initial: int, removed: pd.DataFrame, final: int) -> go.Figure:
    """Cascada: filas iniciales → quitadas por motivo → filas finales. ``removed`` con columnas motivo, n."""
    cb, ca = _ba()
    labels = ["Filas iniciales"] + list(removed["motivo"]) + ["Filas finales"]
    vals = [initial] + [-int(v) for v in removed["n"]] + [final]
    fig = go.Figure(go.Waterfall(
        x=labels, y=vals, measure=["absolute"] + ["relative"] * len(removed) + ["total"],
        text=[f"{abs(v):,}".replace(",", " ") for v in vals], textposition="outside",
        connector=dict(line=dict(color=theme.INK[theme.mode()]["grid"])),
        increasing=dict(marker=dict(color=cb)), decreasing=dict(marker=dict(color=theme.STATUS["serious"])),
        totals=dict(marker=dict(color=ca)),
    ))
    fig.update_layout(yaxis_title="Filas", showlegend=False)
    fig.update_xaxes(tickangle=-20)
    return theme.style(fig, "Qué pasó con las filas", height=380, legend=False)


# ----------------------------------------------------------------------------------------------------------------------
# Numéricas
# ----------------------------------------------------------------------------------------------------------------------
def histogram(after: pd.Series, before: pd.Series | None = None, name: str = "", bins: int = 40, log_y: bool = False) -> go.Figure:
    cb, ca = _ba()
    a = pd.to_numeric(after, errors="coerce").dropna()
    fig = go.Figure()
    if before is not None:
        b = pd.to_numeric(before, errors="coerce").dropna()
        lo, hi = float(min(a.min(), b.min())), float(max(a.max(), b.max()))
        size = (hi - lo) / bins if hi > lo else 1
        fig.add_histogram(x=b, name="Antes", marker_color=cb, opacity=.55, xbins=dict(start=lo, end=hi, size=size))
        fig.add_histogram(x=a, name="Después", marker_color=ca, opacity=.75, xbins=dict(start=lo, end=hi, size=size))
        fig.update_layout(barmode="overlay")
    else:
        fig.add_histogram(x=a, name="Valores", marker_color=ca, nbinsx=bins)
    fig.update_layout(xaxis_title=name, yaxis_title="Cantidad de filas", yaxis_type="log" if log_y else "linear")
    fig.update_traces(marker_line_width=0)
    return theme.style(fig, f"Distribución de {name}", height=360, legend=before is not None)


def boxes(frames: dict[str, pd.Series], name: str = "") -> go.Figure:
    cb, ca = _ba()
    fig = go.Figure()
    for label, s in frames.items():
        fig.add_box(x=pd.to_numeric(s, errors="coerce").dropna(), name=label, marker_color=cb if label == "Antes" else ca, boxmean=True, orientation="h")
    fig.update_layout(xaxis_title=name, yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Caja y bigotes (la cruz es el promedio)", height=200 + 60 * len(frames), legend=False)


def outlier_bars(t: pd.DataFrame, top: int = 20) -> go.Figure:
    """``t`` con columnas: columna, pct."""
    d = t.sort_values("pct", ascending=False).head(top)
    d = d[d["pct"] > 0]
    if d.empty:
        return theme.empty_figure("Ninguna columna tiene atípicos según la regla IQR")
    fig = go.Figure(go.Bar(y=d["columna"], x=d["pct"], orientation="h", marker_color=theme.accent(), text=d["pct"].map(lambda v: f"{v:.1f} %"),
                           textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x:.2f} %<extra></extra>"))
    fig.update_layout(xaxis=dict(title="% de valores fuera de la regla IQR", range=[0, float(d["pct"].max()) * 1.2]), yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Atípicos por columna", height=120 + 36 * len(d), legend=False)


def qq_like(s: pd.Series, name: str = "") -> go.Figure:
    """ECDF (curva acumulada): más fácil de leer que un histograma cuando hay colas largas."""
    v = np.sort(pd.to_numeric(s, errors="coerce").dropna().to_numpy())
    if len(v) == 0:
        return theme.empty_figure("Sin datos")
    step = max(1, len(v) // 800)
    fig = go.Figure(go.Scatter(x=v[::step], y=np.arange(1, len(v) + 1)[::step] / len(v) * 100, mode="lines", line=dict(color=theme.accent(), width=2, shape="hv"),
                               hovertemplate=f"{name}: %{{x}}<br>%{{y:.1f}} % de las filas ≤ ese valor<extra></extra>"))
    fig.update_layout(xaxis_title=name, yaxis_title="% acumulado de filas")
    return theme.style(fig, "Curva acumulada", height=360, legend=False)


# ----------------------------------------------------------------------------------------------------------------------
# Categóricas
# ----------------------------------------------------------------------------------------------------------------------
def top_categories(counts: pd.Series, top: int = 15, name: str = "") -> go.Figure:
    counts = counts.sort_values(ascending=False)
    total = float(counts.sum())
    shown = counts.head(top)
    rest = float(counts.iloc[top:].sum()) if len(counts) > top else 0.0
    labels = [str(i) for i in shown.index] + ([f"{OTHERS_LABEL} ({len(counts) - top})"] if rest else [])
    vals = list(shown.to_numpy()) + ([rest] if rest else [])
    colors = [theme.accent()] * len(shown) + ([theme.OTHERS] if rest else [])
    fig = go.Figure(go.Bar(y=labels, x=vals, orientation="h", marker_color=colors,
                           text=[f"{100 * v / total:.1f} %" if total else "" for v in vals], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>%{x:,} filas<extra></extra>"))
    fig.update_layout(xaxis=dict(title="Cantidad de filas", range=[0, float(max(vals)) * 1.18]), yaxis=dict(autorange="reversed"))
    return theme.style(fig, f"Categorías de {name}", height=120 + 32 * len(labels), legend=False)


def category_compare(before: pd.Series | None, after: pd.Series, top: int = 12, name: str = "") -> go.Figure:
    cb, ca = _ba()
    a = after.value_counts(normalize=True) * 100
    cats = list(a.head(top).index)
    fig = go.Figure()
    if before is not None:
        b = before.value_counts(normalize=True) * 100
        cats = list(dict.fromkeys(cats + list(b.head(top).index)))[: top + 3]
        fig.add_bar(y=[str(c) for c in cats], x=[float(b.get(c, 0)) for c in cats], orientation="h", name="Antes", marker_color=cb)
    fig.add_bar(y=[str(c) for c in cats], x=[float(a.get(c, 0)) for c in cats], orientation="h", name="Después", marker_color=ca)
    fig.update_layout(barmode="group", xaxis_title="% de filas", yaxis=dict(autorange="reversed"))
    return theme.style(fig, f"{name}: antes y después", height=120 + 40 * len(cats), legend=before is not None)


def balance_scatter(t: pd.DataFrame) -> go.Figure:
    """``t`` con columnas: columna, n_categorias, balance (0-1)."""
    fig = go.Figure(go.Scatter(x=t["n_categorias"], y=t["balance"], mode="markers+text", text=t["columna"], textposition="top center",
                               marker=dict(size=11, color=theme.accent(), line=dict(width=2, color=theme.INK[theme.mode()]["surface"])),
                               hovertemplate="%{text}<br>%{x} categorías<br>balance %{y:.2f}<extra></extra>", textfont=dict(size=10)))
    fig.update_layout(xaxis_title="Cantidad de categorías", yaxis=dict(title="Balance (1 = parejas, 0 = casi todo en una)", range=[-0.05, 1.1]))
    fig.add_hline(y=0.3, line_dash="dot", line_color=theme.INK[theme.mode()]["muted"], annotation_text="muy desbalanceada", annotation_position="bottom right")
    return theme.style(fig, "Variedad y balance de cada categórica", height=420, legend=False)


# ----------------------------------------------------------------------------------------------------------------------
# Temporal
# ----------------------------------------------------------------------------------------------------------------------
def time_counts(s: pd.Series, freq: str, name: str = "", before: pd.Series | None = None) -> go.Figure:
    cb, ca = _ba()

    def agg(x: pd.Series) -> pd.Series:
        x = x.dropna()
        return x.dt.to_period(freq).value_counts().sort_index().pipe(lambda v: v.set_axis(v.index.to_timestamp()))

    fig = go.Figure()
    if before is not None:
        b = agg(before)
        fig.add_scatter(x=b.index, y=b.values, name="Antes", mode="lines", line=dict(color=cb, width=2))
    a = agg(s)
    fig.add_scatter(x=a.index, y=a.values, name="Después", mode="lines", line=dict(color=ca, width=2), fill="tozeroy" if before is None else None,
                    fillcolor="rgba(42,120,214,.12)")
    fig.update_layout(xaxis_title=name, yaxis_title="Registros por periodo", hovermode="x unified")
    fig.update_xaxes(rangeslider=dict(visible=True, thickness=0.06))
    return theme.style(fig, f"Registros a lo largo del tiempo ({name})", height=420, legend=before is not None)


def calendar_heat(s: pd.Series, name: str = "") -> go.Figure:
    """Mapa por día de la semana y mes: cuándo se concentran los registros."""
    d = s.dropna()
    t = pd.crosstab(d.dt.day_of_week, d.dt.month).reindex(index=range(7), columns=range(1, 13), fill_value=0)
    days = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    months = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    fig = go.Figure(go.Heatmap(z=t.to_numpy(), x=months, y=days, colorscale=theme.sequential(), colorbar=dict(title="Filas"),
                               hovertemplate="%{y} de %{x}: %{z} filas<extra></extra>", xgap=2, ygap=2))
    fig.update_yaxes(autorange="reversed")
    return theme.style(fig, f"¿Cuándo ocurren? ({name})", height=330, legend=False)


# ----------------------------------------------------------------------------------------------------------------------
# Relaciones
# ----------------------------------------------------------------------------------------------------------------------
def corr_heatmap(corr: pd.DataFrame, title: str = "Correlación entre columnas numéricas") -> go.Figure:
    labels = [str(c) for c in corr.columns]
    short = [c if len(c) <= 22 else c[:21] + "…" for c in labels]
    fig = go.Figure(go.Heatmap(z=corr.to_numpy(), x=short, y=short, zmin=-1, zmax=1, zmid=0, colorscale=theme.diverging(),
                               text=np.round(corr.to_numpy(), 2), texttemplate="%{text}" if len(labels) <= 14 else None, textfont=dict(size=10),
                               customdata=np.array([[a + " ↔ " + b for b in labels] for a in labels]),
                               hovertemplate="%{customdata}<br>r = %{z:.2f}<extra></extra>", xgap=1, ygap=1, colorbar=dict(title="r")))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(tickangle=-45)
    return theme.style(fig, title, height=max(380, 120 + 34 * len(labels)), legend=False)


def assoc_heatmap(m: pd.DataFrame, title: str, bar_title: str = "0 a 1") -> go.Figure:
    labels = [str(c) for c in m.columns]
    short = [c if len(c) <= 22 else c[:21] + "…" for c in labels]
    fig = go.Figure(go.Heatmap(z=m.to_numpy(), x=short, y=short, zmin=0, zmax=1, colorscale=theme.sequential(),
                               text=np.round(m.to_numpy(), 2), texttemplate="%{text}" if len(labels) <= 14 else None, textfont=dict(size=10),
                               customdata=np.array([[a + " ↔ " + b for b in labels] for a in labels]),
                               hovertemplate="%{customdata}<br>%{z:.2f}<extra></extra>", xgap=1, ygap=1, colorbar=dict(title=bar_title)))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(tickangle=-45)
    return theme.style(fig, title, height=max(380, 120 + 34 * len(labels)), legend=False)


def scatter(df: pd.DataFrame, x: str, y: str, color: str | None = None, trend: bool = True) -> go.Figure:
    fig = go.Figure()
    if color and color in df.columns:
        order = list(df[color].value_counts().head(8).index)
        cmap = theme.color_map([str(o) for o in order])
        for key in order:
            sub = df[df[color] == key]
            fig.add_scatter(x=sub[x], y=sub[y], mode="markers", name=str(key), marker=dict(size=6, opacity=.55, color=cmap[str(key)]))
    else:
        fig.add_scatter(x=df[x], y=df[y], mode="markers", name="Filas", marker=dict(size=6, opacity=.5, color=theme.accent()))
    if trend:
        d = df[[x, y]].dropna()
        if len(d) > 2 and d[x].nunique() > 1:
            k, b = np.polyfit(d[x].astype(float), d[y].astype(float), 1)
            xs = np.array([d[x].min(), d[x].max()], dtype=float)
            fig.add_scatter(x=xs, y=k * xs + b, mode="lines", name="Tendencia", line=dict(color=theme.INK[theme.mode()]["primary"], width=2, dash="dash"))
    fig.update_layout(xaxis_title=x, yaxis_title=y)
    return theme.style(fig, f"{y} según {x}", height=440, legend=True)


def group_box(df: pd.DataFrame, num: str, cat: str, top: int = 10) -> go.Figure:
    order = list(df[cat].value_counts().head(top).index)
    cmap = theme.color_map([str(o) for o in order])
    fig = go.Figure()
    for key in order:
        fig.add_box(y=df.loc[df[cat] == key, num], name=str(key), marker_color=cmap[str(key)], boxmean=True)
    fig.update_layout(yaxis_title=num, xaxis_title=cat)
    return theme.style(fig, f"{num} por {cat}", height=420, legend=False)


def stacked_share(tab: pd.DataFrame, x_name: str, y_name: str) -> go.Figure:
    """Barras 100 % apiladas a partir de un crosstab (filas = x, columnas = y)."""
    pct = tab.div(tab.sum(axis=1), axis=0) * 100
    cols = list(pct.columns)[:8]
    cmap = theme.color_map([str(c) for c in cols])
    fig = go.Figure()
    for c in cols:
        fig.add_bar(y=[str(i) for i in pct.index], x=pct[c], orientation="h", name=str(c), marker_color=cmap[str(c)],
                    hovertemplate="%{y}<br>" + str(c) + ": %{x:.1f} %<extra></extra>", marker_line=dict(width=2, color=theme.INK[theme.mode()]["surface"]))
    fig.update_layout(barmode="stack", xaxis=dict(title="% de filas", range=[0, 100]), yaxis=dict(autorange="reversed"))
    return theme.style(fig, f"{y_name} dentro de cada {x_name}", height=150 + 36 * len(pct), legend=True)


# ----------------------------------------------------------------------------------------------------------------------
# Marcas de limpieza
# ----------------------------------------------------------------------------------------------------------------------
def flags_by_kind(t: pd.DataFrame) -> go.Figure:
    """``t`` con columnas: tipo, filas."""
    d = t.sort_values("filas", ascending=False)
    cmap = theme.color_map(list(d["tipo"]))
    fig = go.Figure(go.Bar(y=d["tipo"], x=d["filas"], orientation="h", marker_color=[cmap[str(k)] for k in d["tipo"]],
                           text=d["filas"].map(lambda v: f"{v:,}".replace(",", " ")), textposition="outside", cliponaxis=False))
    fig.update_layout(xaxis=dict(title="Celdas o filas marcadas", range=[0, float(d["filas"].max()) * 1.2]), yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Qué marcó la limpieza", height=110 + 44 * len(d), legend=False)


def flags_by_column(t: pd.DataFrame, top: int = 20) -> go.Figure:
    """``t`` con columnas: columna, tipo, filas (para apilar por tipo)."""
    totals = t.groupby("columna")["filas"].sum().sort_values(ascending=False).head(top)
    d = t[t["columna"].isin(totals.index)]
    kinds = list(d.groupby("tipo")["filas"].sum().sort_values(ascending=False).index)
    cmap = theme.color_map(kinds)
    fig = go.Figure()
    for k in kinds:
        sub = d[d["tipo"] == k].set_index("columna")["filas"].reindex(totals.index).fillna(0)
        fig.add_bar(y=list(totals.index), x=sub.values, orientation="h", name=k, marker_color=cmap[k],
                    marker_line=dict(width=2, color=theme.INK[theme.mode()]["surface"]))
    fig.update_layout(barmode="stack", xaxis_title="Marcas", yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Marcas por columna", height=120 + 34 * len(totals), legend=True)


def flags_cooccurrence(m: pd.DataFrame) -> go.Figure:
    """Co-ocurrencia entre tipos de marca: % de filas con la marca fila que también tienen la marca columna."""
    labels = list(m.columns)
    fig = go.Figure(go.Heatmap(z=m.to_numpy(), x=labels, y=labels, zmin=0, zmax=100, colorscale=theme.sequential(),
                               text=np.round(m.to_numpy(), 0), texttemplate="%{text:.0f}", xgap=2, ygap=2,
                               hovertemplate="De las filas con «%{y}», %{z:.0f} % también tienen «%{x}»<extra></extra>", colorbar=dict(title="%")))
    fig.update_yaxes(autorange="reversed")
    return theme.style(fig, "¿Qué marcas aparecen juntas?", height=max(320, 140 + 46 * len(labels)), legend=False)


def flags_by_position(pos: pd.Series, total: int, bins: int = 60) -> go.Figure:
    """Dónde (en el orden del archivo original) caen las filas marcadas."""
    fig = go.Figure(go.Histogram(x=pos, nbinsx=bins, marker_color=theme.accent(), marker_line_width=0,
                                 hovertemplate="filas %{x}<br>%{y} marcadas<extra></extra>"))
    fig.update_layout(xaxis=dict(title="Posición de la fila en el archivo original", range=[0, total]), yaxis_title="Filas con alguna marca")
    return theme.style(fig, "¿Las marcas se concentran en alguna parte del archivo?", height=300, legend=False)


# ----------------------------------------------------------------------------------------------------------------------
# Validación y trazabilidad
# ----------------------------------------------------------------------------------------------------------------------
def validation_stack(t: pd.DataFrame) -> go.Figure:
    """``t`` con columnas: dataset, resultado, n (conteo)."""
    results = ["cumple", "no_cumple", "no_aplicable"]
    present = [r for r in results if r in set(t["resultado"])] + [r for r in sorted(set(t["resultado"])) if r not in results]
    colors = {"cumple": theme.STATUS["ok"], "no_cumple": theme.STATUS["critical"], "no_aplicable": theme.OTHERS}
    fig = go.Figure()
    for r in present:
        sub = t[t["resultado"] == r]
        fig.add_bar(y=sub["dataset"], x=sub["n"], orientation="h", name=r.replace("_", " "), marker_color=colors.get(r, theme.accent()),
                    marker_line=dict(width=2, color=theme.INK[theme.mode()]["surface"]))
    fig.update_layout(barmode="stack", xaxis=dict(title="Reglas", dtick=1, rangemode="tozero"), yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Resultado de las reglas de validación", height=240, legend=True)


def operations_bar(t: pd.DataFrame, top: int = 25) -> go.Figure:
    """``t`` con columnas: etiqueta, filas_afectadas."""
    d = t.sort_values("filas_afectadas", ascending=False).head(top)
    fig = go.Figure(go.Bar(y=d["etiqueta"], x=d["filas_afectadas"], orientation="h", marker_color=theme.accent(),
                           hovertemplate="%{y}<br>%{x:,} filas afectadas<extra></extra>"))
    fig.update_layout(xaxis_title="Filas afectadas", yaxis=dict(autorange="reversed"))
    return theme.style(fig, "Operaciones que más filas tocaron", height=120 + 28 * len(d), legend=False)


def history_lines(t: pd.DataFrame, columns: dict[str, str], title: str, yaxis: str) -> go.Figure:
    x = t["ejecucion"].str.replace("ejecucion_", "", regex=False)
    names = list(columns)
    cmap = theme.color_map(names)
    fig = go.Figure()
    for k in names:
        fig.add_scatter(x=x, y=t[k], name=columns[k], mode="lines+markers", line=dict(color=cmap[k], width=2),
                        marker=dict(size=9, line=dict(width=2, color=theme.INK[theme.mode()]["surface"])))
    fig.update_layout(xaxis=dict(title="Ejecución", type="category"), yaxis_title=yaxis, hovermode="x unified")
    return theme.style(fig, title, height=340, legend=len(names) > 1)


def sparkline_values(s: pd.Series, bins: int = 16) -> list[float]:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) < 3 or v.min() == v.max():
        return []
    counts, _ = np.histogram(v, bins=bins)
    return [float(c) for c in counts]


__all__ = [n for n in dir() if not n.startswith("_")]

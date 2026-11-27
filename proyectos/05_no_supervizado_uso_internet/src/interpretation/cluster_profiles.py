"""Perfiles de grupos (clusters) con los valores ORIGINALES de las variables.

La interpretación se hace sobre el dataset limpio (escalas y categorías originales), nunca sobre la matriz
codificada o escalada. Así "ingreso medio 5 200" es un ingreso real y no un valor estandarizado.

Qué se calcula
--------------
* Tamaño de cada grupo (cantidad y porcentaje). El ruido (-1) se informa aparte, no es un grupo.
* Variables numéricas: media, mediana, mínimo, máximo, desviación estándar y percentiles (5, 25, 75, 95)
  por grupo y en general.
* Variables categóricas y ordinales: categoría modal, frecuencia y proporción por grupo y en general,
  y el *lift* (proporción en el grupo / proporción general). Las ordinales se tratan como categorías en su
  orden declarado; no se les inventa una escala numérica.
* Variables que más diferencian a los grupos, con medidas descriptivas (sin valores p):
    - numéricas: **eta cuadrado** (η²) = parte de la varianza total explicada por el grupo, entre 0 y 1;
    - categóricas: **V de Cramér** entre 0 (sin relación) y 1 (la categoría determina el grupo).
  Los valores p no se usan: los grupos se formaron a partir de esos mismos datos, así que la prueba sería
  circular (siempre "significativa").

Reglas
------
1. Las medidas de diferenciación y los valores "generales" se calculan solo con las observaciones agrupadas
   (sin ruido). El ruido se perfila por separado.
2. Se perfilan TODAS las variables de modelado, también las que el algoritmo no usó (por ejemplo las categóricas
   en K-means), marcadas con ``usada_por_algoritmo``. Sirven para describir los grupos, no para formarlos.
3. Una diferencia describe los grupos; no demuestra una causa. No se inventan nombres de negocio.
4. Los informes de perfil contienen categorías agregadas (por ejemplo "color: rojo"), pero nunca filas
   individuales ni identificadores.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.algorithms.base import NOISE_LABEL

PERCENTILES = (5, 25, 75, 95)


@dataclass
class ClusterProfile:
    """Todas las tablas de interpretación de un agrupamiento."""

    algorithm: str
    sizes: pd.DataFrame                  # grupo, es_ruido, n, porcentaje
    numeric: pd.DataFrame                # variable, grupo, n, media, mediana, minimo, maximo, desv_est, p05.. (+ 'general')
    categorical: pd.DataFrame            # variable, grupo, categoria, n, proporcion, proporcion_general, lift, es_modal
    differentiation: pd.DataFrame        # variable, tipo, medida, valor, usada_por_algoritmo, posicion
    numeric_z: pd.DataFrame              # variable, grupo, z (media del grupo - media general) / desv. est. general
    used_columns: list[str] = field(default_factory=list)
    n_grouped: int = 0
    n_noise: int = 0
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# Medidas de diferenciación
# --------------------------------------------------------------------------
def eta_squared(values: np.ndarray, groups: np.ndarray) -> float:
    """η² = suma de cuadrados entre grupos / suma de cuadrados total (0 si la variable es constante)."""
    values = np.asarray(values, dtype="float64")
    total = float(((values - values.mean()) ** 2).sum())
    if total == 0.0:
        return 0.0
    between = 0.0
    for g in np.unique(groups):
        v = values[groups == g]
        between += len(v) * (v.mean() - values.mean()) ** 2
    return float(min(max(between / total, 0.0), 1.0))


def cramers_v(categories: pd.Series, groups: np.ndarray) -> float:
    """V de Cramér sin corrección de sesgo (tiende a sobrestimar con pocas observaciones)."""
    table = pd.crosstab(categories.astype(str).to_numpy(), groups).to_numpy(dtype="float64")
    n = table.sum()
    r, c = table.shape
    if n == 0 or min(r, c) < 2:
        return 0.0
    expected = table.sum(axis=1, keepdims=True) @ table.sum(axis=0, keepdims=True) / n
    chi2 = float(((table - expected) ** 2 / expected).sum())
    return float(min(np.sqrt(chi2 / (n * (min(r, c) - 1))), 1.0))


# --------------------------------------------------------------------------
# Perfil
# --------------------------------------------------------------------------
def _numeric_stats(values: np.ndarray) -> dict:
    out = {"n": int(len(values)), "media": float(values.mean()), "mediana": float(np.median(values)),
           "minimo": float(values.min()), "maximo": float(values.max()),
           "desv_est": float(values.std(ddof=1)) if len(values) > 1 else 0.0}
    for p, v in zip(PERCENTILES, np.percentile(values, PERCENTILES)):
        out[f"p{p:02d}"] = float(v)
    return out


def _group_label(g: int) -> str:
    return "ruido" if g == NOISE_LABEL else str(g)


def profile_clusters(
    df: pd.DataFrame, labels: np.ndarray, algorithm: str, numeric_columns: list[str],
    categorical_columns: list[str], ordinal_orders: dict[str, list], used_columns: list[str],
) -> ClusterProfile:
    """Construye el perfil de cada grupo. `df` debe estar en el mismo orden que `labels`."""
    if len(df) != len(labels):
        raise ValueError("df y labels deben tener la misma longitud.")
    labels = np.asarray(labels)
    grouped = labels != NOISE_LABEL
    n = len(labels)
    n_noise = int((~grouped).sum())
    group_ids = sorted(int(g) for g in np.unique(labels[grouped]))
    notes: list[str] = []
    if n_noise:
        notes.append("El ruido (-1) no es un grupo: se perfila aparte y no entra en los valores generales "
                     "ni en las medidas de diferenciación.")

    # ---- tamaños
    rows = [{"grupo": str(g), "es_ruido": False, "n": int((labels == g).sum()),
             "porcentaje": 100.0 * (labels == g).sum() / n} for g in group_ids]
    if n_noise:
        rows.append({"grupo": "ruido", "es_ruido": True, "n": n_noise, "porcentaje": 100.0 * n_noise / n})
    sizes = pd.DataFrame(rows)

    all_groups = group_ids + ([NOISE_LABEL] if n_noise else [])
    used = set(used_columns)

    # ---- numéricas
    num_rows, z_rows, diff_rows = [], [], []
    for col in numeric_columns:
        values = df[col].to_numpy(dtype="float64", na_value=np.nan)
        if np.isnan(values).any():
            notes.append(f"'{col}' tiene valores faltantes y no se perfiló (esta plantilla no imputa).")
            continue
        if grouped.sum() == 0:
            continue
        general = _numeric_stats(values[grouped])
        num_rows.append({"variable": col, "grupo": "general", **general})
        for g in all_groups:
            sel = labels == g
            num_rows.append({"variable": col, "grupo": _group_label(g), **_numeric_stats(values[sel])})
            if g != NOISE_LABEL:
                sd = general["desv_est"]
                z_rows.append({"variable": col, "grupo": str(g),
                               "z": (float(values[sel].mean()) - general["media"]) / sd if sd > 0 else 0.0})
        diff_rows.append({"variable": col, "tipo": "numérica", "medida": "eta_cuadrado",
                          "valor": eta_squared(values[grouped], labels[grouped]),
                          "usada_por_algoritmo": col in used})

    # ---- categóricas y ordinales
    cat_rows = []
    for col in categorical_columns:
        series = df[col]
        if series.isna().any():
            notes.append(f"'{col}' tiene valores faltantes y no se perfiló (esta plantilla no imputa).")
            continue
        if grouped.sum() == 0:
            continue
        as_text = series.astype(str)
        order = [str(v) for v in ordinal_orders.get(col, [])]
        gen_counts = as_text[grouped].value_counts()
        categories = ([c for c in order if c in gen_counts.index] + sorted(c for c in gen_counts.index if c not in order)
                      if order else list(gen_counts.index))
        n_grouped = int(grouped.sum())
        for g in all_groups:
            sel = labels == g
            counts = as_text[sel].value_counts()
            modal = counts.idxmax() if len(counts) else None
            for cat in categories:
                k = int(counts.get(cat, 0))
                prop = k / int(sel.sum())
                prop_gen = float(gen_counts[cat]) / n_grouped
                cat_rows.append({"variable": col, "grupo": _group_label(g), "categoria": cat, "n": k,
                                 "proporcion": prop, "proporcion_general": prop_gen,
                                 "lift": prop / prop_gen if prop_gen > 0 else np.nan,
                                 "es_modal": cat == modal})
        diff_rows.append({"variable": col, "tipo": "ordinal" if col in ordinal_orders else "categórica",
                          "medida": "v_cramer", "valor": cramers_v(as_text[grouped], labels[grouped]),
                          "usada_por_algoritmo": col in used})

    diff = pd.DataFrame(diff_rows, columns=["variable", "tipo", "medida", "valor", "usada_por_algoritmo"])
    if len(diff):
        diff = diff.sort_values("valor", ascending=False, kind="stable").reset_index(drop=True)
        diff["posicion"] = np.arange(1, len(diff) + 1)
    else:
        diff["posicion"] = pd.Series(dtype="int64")
    notes.append("η² y V de Cramér no son comparables entre sí de forma estricta (escalas distintas); el orden "
                 "mezcla ambas solo como guía. Son medidas descriptivas, no pruebas de significancia.")

    return ClusterProfile(
        algorithm=algorithm, sizes=sizes, numeric=pd.DataFrame(num_rows), categorical=pd.DataFrame(cat_rows),
        differentiation=diff, numeric_z=pd.DataFrame(z_rows), used_columns=list(used_columns),
        n_grouped=int(grouped.sum()), n_noise=n_noise, notes=notes)


# --------------------------------------------------------------------------
# Informe en texto
# --------------------------------------------------------------------------
def _fmt(x: float) -> str:
    if x == 0 or (1e-3 <= abs(x) < 1e6):
        return f"{x:,.3f}".rstrip("0").rstrip(".") if abs(x) < 1000 else f"{x:,.1f}"
    return f"{x:.3g}"


def describe_group(profile: ClusterProfile, group: str, top_n: int, max_categories: int) -> list[str]:
    """Líneas descriptivas (valores reales) de un grupo, centradas en las variables que más diferencian."""
    lines: list[str] = []
    top = profile.differentiation.head(top_n)
    for _, d in top.iterrows():
        var = d["variable"]
        if d["tipo"] == "numérica":
            g = profile.numeric[(profile.numeric.variable == var) & (profile.numeric.grupo == group)]
            o = profile.numeric[(profile.numeric.variable == var) & (profile.numeric.grupo == "general")]
            if g.empty or o.empty:
                continue
            g, o = g.iloc[0], o.iloc[0]
            z = profile.numeric_z[(profile.numeric_z.variable == var) & (profile.numeric_z.grupo == group)]
            z_txt = f", z={z.iloc[0]['z']:+.2f}" if len(z) else ""
            lines.append(f"- **{var}**: media {_fmt(g['media'])} (mediana {_fmt(g['mediana'])}, rango "
                         f"{_fmt(g['minimo'])}–{_fmt(g['maximo'])}) frente a {_fmt(o['media'])} en general{z_txt}.")
        else:
            c = profile.categorical[(profile.categorical.variable == var) & (profile.categorical.grupo == group)]
            if c.empty:
                continue
            modal = c[c.es_modal].iloc[0]
            shown = c.sort_values("n", ascending=False, kind="stable").head(max_categories)
            freq = ", ".join(f"{r.categoria} {100 * r.proporcion:.0f}%" for r in shown.itertuples() if r.n > 0)
            lines.append(f"- **{var}**: categoría modal «{modal['categoria']}» ({100 * modal['proporcion']:.0f}% del grupo "
                         f"vs {100 * modal['proporcion_general']:.0f}% en general, lift {modal['lift']:.2f}). "
                         f"Distribución: {freq}.")
    return lines


def render_profile_markdown(profile: ClusterProfile, display_name: str, top_n: int, max_categories: int) -> str:
    """Informe Markdown factual del perfil de los grupos."""
    out = [f"# Perfil de los grupos — {display_name}", ""]
    out.append(f"Observaciones agrupadas: **{profile.n_grouped}**" +
               (f" · ruido: **{profile.n_noise}**" if profile.n_noise else "") + ".")
    out.append("")
    out.append("| Grupo | Observaciones | % del total |")
    out.append("|---|---:|---:|")
    for r in profile.sizes.itertuples():
        out.append(f"| {r.grupo} | {r.n} | {r.porcentaje:.1f}% |")
    out.append("")
    out.append("## Variables que más diferencian a los grupos")
    out.append("")
    out.append("| # | Variable | Tipo | Medida | Valor | Usada por el algoritmo |")
    out.append("|--:|---|---|---|--:|:-:|")
    for r in profile.differentiation.head(top_n).itertuples():
        out.append(f"| {r.posicion} | {r.variable} | {r.tipo} | {r.medida} | {r.valor:.3f} | "
                   f"{'sí' if r.usada_por_algoritmo else 'no'} |")
    out.append("")
    out.append("η² (numéricas): fracción de la varianza explicada por el grupo. V de Cramér (categóricas): "
               "asociación entre categoría y grupo. 0 = sin diferencia, 1 = diferencia total.")
    out.append("")
    out.append("## Descripción de cada grupo")
    out.append("")
    for r in profile.sizes.itertuples():
        out.append(f"### Grupo {r.grupo} ({r.n} observaciones, {r.porcentaje:.1f}%)")
        out.append("")
        out.extend(describe_group(profile, r.grupo, top_n, max_categories) or ["(sin variables para describir)"])
        out.append("")
    out.append("## Cómo leer este informe")
    out.append("")
    out.append("- Las diferencias describen a los grupos; **no demuestran causas**.")
    out.append("- No se asignan nombres de negocio: ponerlos es una decisión tuya, con conocimiento del tema.")
    out.append("- También se perfilan variables que el algoritmo no usó (columna «Usada por el algoritmo»): "
               "sirven para describir los grupos, no influyeron en su formación.")
    for note in profile.notes:
        out.append(f"- {note}")
    out.append("")
    return "\n".join(out)

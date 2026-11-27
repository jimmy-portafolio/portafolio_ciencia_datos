"""Interpretación de un detector de anomalías con los valores ORIGINALES del dataset limpio.

Qué responde
------------
1. Cuántas observaciones son normales y cuántas se marcaron como anómalas (y qué proporción).
2. Cuáles son las observaciones con mayor grado de anomalía (puntuación más baja), con sus valores originales.
3. En qué variables difieren, **en promedio**, las marcadas de las normales, y en cuáles destaca cada observación.

Medidas (descriptivas)
----------------------
- Variables numéricas: diferencia estandarizada ``d = (media marcadas − media normales) / desviación de las normales``.
  Con signo: positivo = las marcadas tienen valores más altos. Con muy pocas marcadas es muy inestable.
- Variables categóricas y ordinales (las ordinales se tratan como categorías; no se les inventa una escala):
  V de Cramér entre la variable y la marca (0 = sin relación, 1 = total) y la categoría MÁS sobrerrepresentada entre
  las marcadas (su proporción entre marcadas, entre normales y su cociente).
- Por observación: variables numéricas con puntuación z robusta alta respecto a las normales
  (``(x − mediana) / (1,4826 · MAD)``; si el MAD es 0 se usa la desviación) y categorías muy raras entre las normales.

Qué NO se afirma
----------------
Estas diferencias son **descriptivas**: no demuestran causa y no dicen que una observación sea un error, un fraude o
un caso que deba eliminarse. Una anomalía estadística puede ser perfectamente legítima. Nada se elimina ni se corrige.
Las variables que "destacan" son las que mejor distinguen los grupos, no necesariamente las que el algoritmo usó para
decidir (Isolation Forest y LOF combinan variables; la anomalía puede estar en la combinación).

Privacidad
----------
El informe en texto contiene solo nombres de variables y estadísticas agregadas por grupo. Los valores de cada fila
y los identificadores viven únicamente en `top_anomalies.csv`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.interpretation.cluster_profiles import cramers_v

MIN_ANOMALIES_FOR_STABLE_DIFFERENCES = 5
Z_THRESHOLD = 2.0
RARE_CATEGORY_SHARE = 0.05
MAX_SALIENT = 3


@dataclass
class AnomalyInterpretation:
    algorithm: str
    n_rows: int
    n_anomalies: int
    n_normal: int
    anomaly_pct: float
    variable_differences: pd.DataFrame = field(default_factory=pd.DataFrame)
    top_observations: pd.DataFrame = field(default_factory=pd.DataFrame)
    notes: list[str] = field(default_factory=list)


def _robust_scale(values: np.ndarray) -> tuple[float, float]:
    """(mediana, escala robusta). La escala cae a la desviación estándar si el MAD es 0; 0 si tampoco hay variación."""
    center = float(np.nanmedian(values))
    mad = float(np.nanmedian(np.abs(values - center))) * 1.4826
    if mad > 0:
        return center, mad
    std = float(np.nanstd(values))
    return center, std


def numeric_differences(df: pd.DataFrame, flagged: np.ndarray, numeric: list[str]) -> list[dict]:
    rows = []
    for col in numeric:
        x = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype="float64")
        a, n = x[flagged], x[~flagged]
        a, n = a[~np.isnan(a)], n[~np.isnan(n)]
        if len(a) == 0 or len(n) == 0:
            continue
        sd = float(n.std(ddof=1)) if len(n) > 1 else 0.0
        d = float((a.mean() - n.mean()) / sd) if sd > 0 else np.nan
        rows.append({
            "variable": col, "tipo": "numérica", "medida": "diferencia estandarizada (d)", "valor": d,
            "efecto": abs(d) if not np.isnan(d) else np.nan,
            "media_normales": float(n.mean()), "media_marcadas": float(a.mean()),
            "mediana_normales": float(np.median(n)), "mediana_marcadas": float(np.median(a)),
            "categoria_mas_sobrerrepresentada": "", "proporcion_marcadas": np.nan, "proporcion_normales": np.nan,
            "cociente": np.nan})
    return rows


def categorical_differences(df: pd.DataFrame, flagged: np.ndarray, categorical: list[str]) -> list[dict]:
    rows = []
    for col in categorical:
        cat = df[col].astype(str)
        v = cramers_v(cat, flagged.astype(int)) if len(np.unique(flagged)) > 1 else np.nan
        share_a = cat[flagged].value_counts(normalize=True)
        share_n = cat[~flagged].value_counts(normalize=True)
        best, best_lift = "", -np.inf
        for category, pa in share_a.items():
            pn = float(share_n.get(category, 0.0))
            lift = pa / pn if pn > 0 else np.inf
            if (lift, pa) > (best_lift, share_a.get(best, 0.0)):
                best, best_lift = category, lift
        pa_best = float(share_a.get(best, np.nan)) if best != "" else np.nan
        pn_best = float(share_n.get(best, 0.0)) if best != "" else np.nan
        rows.append({
            "variable": col, "tipo": "categórica/ordinal", "medida": "V de Cramér", "valor": v, "efecto": v,
            "media_normales": np.nan, "media_marcadas": np.nan, "mediana_normales": np.nan, "mediana_marcadas": np.nan,
            "categoria_mas_sobrerrepresentada": best, "proporcion_marcadas": pa_best, "proporcion_normales": pn_best,
            "cociente": float(best_lift) if np.isfinite(best_lift) else np.inf if best != "" else np.nan})
    return rows


def _salient_variables(row_pos: int, df: pd.DataFrame, normals: np.ndarray, numeric: list[str],
                       categorical: list[str], scales: dict, rare: dict) -> str:
    """Texto con las variables en las que la fila `row_pos` se aleja de las normales (solo para el CSV por fila)."""
    items: list[tuple[float, str]] = []
    for col in numeric:
        if col not in scales:
            continue
        center, scale = scales[col]
        value = pd.to_numeric(df[col].iloc[row_pos], errors="coerce")
        if scale > 0 and not np.isnan(value):
            z = (float(value) - center) / scale
            if abs(z) >= Z_THRESHOLD:
                items.append((abs(z), f"{col} (z={z:+.1f})"))
    for col in categorical:
        share = rare.get(col)
        if share is None:
            continue
        category = str(df[col].iloc[row_pos])
        p = share.get(category, 0.0)
        if p < RARE_CATEGORY_SHARE:
            items.append((1.0 + (RARE_CATEGORY_SHARE - p) / RARE_CATEGORY_SHARE, f"{col}={category!r} ({100 * p:.1f} % de las normales)"))
    items.sort(key=lambda t: t[0], reverse=True)
    if not items:
        return "ninguna variable destaca por sí sola (puede ser una combinación de valores)"
    return "; ".join(text for _, text in items[:MAX_SALIENT])


def analyze_anomalies(result, df: pd.DataFrame, id_frame: pd.DataFrame, numeric: list[str], categorical: list[str],
                      top_n_observations: int) -> AnomalyInterpretation:
    """Interpreta el resultado de un detector con los valores originales de `df` (no se modifica)."""
    flagged = np.asarray(result.is_anomaly, dtype=bool)
    n = len(flagged)
    interp = AnomalyInterpretation(
        algorithm=result.algorithm, n_rows=n, n_anomalies=int(flagged.sum()), n_normal=int((~flagged).sum()),
        anomaly_pct=100.0 * float(flagged.mean()) if n else 0.0)
    both_groups = interp.n_anomalies > 0 and interp.n_normal > 0
    used = list(numeric) + list(categorical)

    if both_groups:
        diffs = pd.DataFrame(numeric_differences(df, flagged, numeric) + categorical_differences(df, flagged, categorical))
        if not diffs.empty:
            diffs["orden_en_su_tipo"] = diffs.groupby("tipo")["efecto"].rank(ascending=False, method="min")
            diffs = diffs.sort_values(["tipo", "orden_en_su_tipo"]).reset_index(drop=True)
        interp.variable_differences = diffs
        if interp.n_anomalies < MIN_ANOMALIES_FOR_STABLE_DIFFERENCES:
            interp.notes.append(f"Solo {interp.n_anomalies} observaciones marcadas: las diferencias por variable son muy "
                                "inestables y pueden deberse al azar.")
    else:
        interp.notes.append("No hay observaciones marcadas o no hay normales: no se pueden comparar los dos grupos.")

    # --- observaciones con mayor grado de anomalía (puntuación más baja primero)
    k = min(top_n_observations, n)
    order = np.argsort(result.scores, kind="mergesort")[:k]
    scales, rare = {}, {}
    if both_groups:
        for col in numeric:
            x = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype="float64")[~flagged]
            if np.isfinite(x).any():
                scales[col] = _robust_scale(x)
        for col in categorical:
            rare[col] = df[col].astype(str)[~flagged].value_counts(normalize=True).to_dict()
    top = id_frame.iloc[order].reset_index(drop=True)
    top.insert(0, "row_index", order)
    top.insert(1, "rank", result.rank[order])
    top["score"] = result.scores[order]
    top["margin"] = result.margin[order]
    top["is_anomaly"] = flagged[order].astype(int)
    for col in used:
        top[col] = df[col].iloc[order].to_numpy()
    top["variables_destacadas"] = [
        _salient_variables(int(pos), df, ~flagged, numeric, categorical, scales, rare) if both_groups
        else "no calculado (no hay dos grupos)" for pos in order]
    interp.top_observations = top
    if k < interp.n_anomalies:
        interp.notes.append(f"top_anomalies.csv lista las {k} observaciones de puntuación más baja; hay "
                            f"{interp.n_anomalies} marcadas (el resto está en scores.csv).")
    interp.notes.append("Las diferencias son descriptivas: no demuestran causa ni indican fraude o error. Una anomalía "
                        "estadística puede ser un caso legítimo. Nada se elimina ni se corrige.")
    return interp


# --------------------------------------------------------------------------------------------
# Informe en texto (sin identificadores ni valores de filas)
# --------------------------------------------------------------------------------------------
def _fmt(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    if isinstance(x, float) and np.isinf(x):
        return "∞"
    return f"{x:.6g}"


def render_anomaly_interpretation(interp: AnomalyInterpretation, display_name: str, top_n: int) -> str:
    out = [f"# Interpretación de {display_name}", "",
           "## Cuántas observaciones", "",
           f"- Normales: **{interp.n_normal}** · marcadas como anómalas: **{interp.n_anomalies}** "
           f"({interp.anomaly_pct:.2f} % de {interp.n_rows}).",
           "- La lista de las observaciones más anómalas, con sus identificadores y valores originales, está en "
           "`top_anomalies.csv` (el informe no incluye registros).", ""]
    diffs = interp.variable_differences
    if not diffs.empty:
        num = diffs[diffs.tipo == "numérica"].head(top_n)
        if not num.empty:
            out += ["## Variables numéricas que más diferencian a las marcadas", "",
                    "| Variable | d (marcadas − normales, en desviaciones de las normales) | Media normales | Media marcadas | "
                    "Mediana normales | Mediana marcadas |", "|---|--:|--:|--:|--:|--:|"]
            for _, r in num.iterrows():
                out.append(f"| {r.variable} | {_fmt(r.valor)} | {_fmt(r.media_normales)} | {_fmt(r.media_marcadas)} | "
                           f"{_fmt(r.mediana_normales)} | {_fmt(r.mediana_marcadas)} |")
            out.append("")
        cat = diffs[diffs.tipo != "numérica"].head(top_n)
        if not cat.empty:
            out += ["## Variables categóricas/ordinales que más diferencian a las marcadas", "",
                    "| Variable | V de Cramér | Categoría más sobrerrepresentada | % entre marcadas | % entre normales | Cociente |",
                    "|---|--:|---|--:|--:|--:|"]
            for _, r in cat.iterrows():
                out.append(f"| {r.variable} | {_fmt(r.valor)} | {r.categoria_mas_sobrerrepresentada} | "
                           f"{100 * r.proporcion_marcadas:.1f} % | {100 * r.proporcion_normales:.1f} % | {_fmt(r.cociente)} |")
            out.append("")
        out.append("Las medidas de variables numéricas (d) y categóricas (V) tienen escalas distintas: no se comparan entre sí. "
                   "La tabla completa está en `variable_differences.csv`.")
        out.append("")
    out += ["## Cómo leer esto", ""] + [f"- {n}" for n in interp.notes] + [""]
    return "\n".join(out)

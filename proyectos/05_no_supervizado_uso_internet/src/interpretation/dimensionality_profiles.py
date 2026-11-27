"""Interpretación de una representación reducida con valores REALES.

Dos herramientas, según el método:

1. **Pesos (cargas) de los métodos lineales** — PCA, TruncatedSVD, NMF.
   Cada componente es una combinación de las columnas de la matriz preparada. Se informan:
   * los pesos por columna preparada (con su variable original; una variable categórica puede tener varias
     columnas One-Hot), y
   * la **participación** de cada variable original en el componente: la parte de su "tamaño" que aporta cada
     variable. En PCA y SVD el vector de cada componente tiene norma 1, de modo que la participación de una
     variable es la suma de los cuadrados de sus pesos (y las participaciones de un componente suman 1). En NMF
     los pesos son ≥ 0 y la participación es el peso de la variable dividido por la suma de todos los pesos.
   El **signo** de un componente es arbitrario (invertirlo todo da la misma representación): lo informativo es
   qué variables pesan y si lo hacen en el mismo sentido o en el opuesto. Los pesos hablan de la matriz
   PREPARADA (escalada): una variable con mucha variación original no pesa más por eso si se estandarizó.

2. **Asociación de cada dimensión con las variables originales** — todos los métodos.
   * numéricas: correlación de Pearson (con signo) entre la dimensión y la variable;
   * categóricas y ordinales: **η²** (parte de la varianza de la dimensión que explican las categorías, de 0 a
     1). Las ordinales se tratan como categorías: no se les inventa una escala numérica.
   Es **descriptiva**: no usa valores p ni demuestra causa. En t-SNE y UMAP las dimensiones no tienen
   significado propio (los ejes son arbitrarios): la asociación sirve solo para explorar qué variables se
   reflejan en el dibujo.

Privacidad: los informes contienen nombres de variables y categorías agregadas, nunca filas ni identificadores.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.interpretation.cluster_profiles import eta_squared

LINEAR_METHODS = ("pca", "truncated_svd", "nmf")


@dataclass
class DimensionalityInterpretation:
    algorithm: str
    loadings: pd.DataFrame | None = None            # component, feature, variable, loading
    variable_share: pd.DataFrame | None = None      # component, variable, share, n_features, signed_loading_sum
    associations: pd.DataFrame = field(default_factory=pd.DataFrame)   # dimension, variable, tipo, medida, valor
    notes: list[str] = field(default_factory=list)


def loadings_tables(components: np.ndarray, feature_names: list[str], feature_sources: list[str],
                    nonnegative: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pesos por columna preparada y participación por variable original, por componente."""
    components = np.asarray(components, dtype="float64")
    k, p = components.shape
    if len(feature_names) != p or len(feature_sources) != p:
        raise ValueError("El número de nombres de columnas no coincide con los pesos del modelo.")
    long = pd.DataFrame({
        "component": np.repeat(np.arange(1, k + 1), p),
        "feature": np.tile(feature_names, k),
        "variable": np.tile(feature_sources, k),
        "loading": components.reshape(-1)})
    rows = []
    for c in range(k):
        w = components[c]
        denom = w.sum() if nonnegative else float((w ** 2).sum())
        for var in dict.fromkeys(feature_sources):                       # conserva el orden de aparición
            mask = np.asarray([s == var for s in feature_sources])
            part = w[mask].sum() if nonnegative else float((w[mask] ** 2).sum())
            rows.append({"component": c + 1, "variable": var, "share": float(part / denom) if denom > 0 else 0.0,
                         "n_features": int(mask.sum()), "signed_loading_sum": float(w[mask].sum())})
    return long, pd.DataFrame(rows)


def associate_dimensions(df: pd.DataFrame, embedding: np.ndarray, numeric: list[str],
                         categorical: list[str]) -> pd.DataFrame:
    """Asociación de cada dimensión con cada variable original (valores del dataset limpio, sin modificarlo).

    ``categorical`` incluye nominales y ordinales (las ordinales se tratan como categorías).
    """
    rows = []
    for d in range(embedding.shape[1]):
        z = np.asarray(embedding[:, d], dtype="float64")
        for col in numeric:
            x = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype="float64")
            ok = ~np.isnan(x) & ~np.isnan(z)
            if ok.sum() < 3 or np.std(x[ok]) == 0 or np.std(z[ok]) == 0:
                value = np.nan
            else:
                value = float(np.corrcoef(x[ok], z[ok])[0, 1])
            rows.append({"dimension": d + 1, "variable": col, "tipo": "numérica",
                         "medida": "correlación de Pearson", "valor": value,
                         "valor_absoluto": abs(value) if not np.isnan(value) else np.nan})
        for col in categorical:
            codes = pd.factorize(df[col].astype(str))[0]
            value = eta_squared(z, codes) if len(np.unique(codes)) > 1 else np.nan
            rows.append({"dimension": d + 1, "variable": col, "tipo": "categórica/ordinal",
                         "medida": "η²", "valor": value, "valor_absoluto": value})
    return pd.DataFrame(rows)


def interpret_dimensionality(result, prepared, df: pd.DataFrame, algo_cls) -> DimensionalityInterpretation:
    """Construye la interpretación de un resultado de reducción con las variables originales de `df`."""
    sel = prepared.preparer.selection
    out = DimensionalityInterpretation(algorithm=result.algorithm)
    components = algo_cls.components_of(result.model)
    if components is not None and getattr(prepared.preparer, "feature_names_", None) is not None:
        out.loadings, out.variable_share = loadings_tables(
            components, list(prepared.preparer.feature_names_), list(prepared.preparer.feature_sources_),
            nonnegative=(result.algorithm == "nmf"))
        out.notes.append("El signo de cada componente es arbitrario; interpreta qué variables pesan y en qué "
                         "sentido relativo, no el signo absoluto.")
        out.notes.append("Los pesos describen la matriz PREPARADA (escalada), no las unidades originales.")
    else:
        out.notes.append("Este método no es lineal: no hay pesos por variable. Las asociaciones son solo "
                         "exploratorias (los ejes del dibujo no tienen significado propio).")
    out.associations = associate_dimensions(df, result.embedding, list(sel.numeric), list(sel.ordinal) + list(sel.nominal))
    out.notes.append("Las asociaciones son descriptivas (correlación y η²): no demuestran causa ni se acompañan de "
                     "valores p porque la representación se construyó con esos mismos datos.")
    return out


# --------------------------------------------------------------------------------------------
# Informe en texto
# --------------------------------------------------------------------------------------------
def _fmt(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:+.3f}"


def render_interpretation_markdown(interp: DimensionalityInterpretation, display_name: str, top_n: int,
                                   explained: np.ndarray | None = None) -> str:
    lines = [f"# Interpretación de {display_name}", ""]
    if interp.variable_share is not None and interp.loadings is not None:
        lines += ["## Variables que más pesan en cada componente", ""]
        n_comp = int(interp.variable_share["component"].max())
        for c in range(1, n_comp + 1):
            share = interp.variable_share[interp.variable_share.component == c].sort_values("share", ascending=False)
            head = f"### Componente {c}"
            if explained is not None and c <= len(explained):
                head += f" ({explained[c - 1]:.1%} de la varianza)"
            lines += [head, ""]
            for _, r in share.head(top_n).iterrows():
                extra = f" ({int(r.n_features)} columnas)" if r.n_features > 1 else f", peso {_fmt(r.signed_loading_sum)}"
                lines.append(f"- **{r.variable}**: participación {r.share:.1%}{extra}")
            lines.append("")
    if not interp.associations.empty:
        lines += ["## Asociación de cada dimensión con las variables originales", ""]
        for d in sorted(interp.associations["dimension"].unique()):
            part = interp.associations[interp.associations.dimension == d].dropna(subset=["valor_absoluto"]) \
                .sort_values("valor_absoluto", ascending=False).head(top_n)
            lines += [f"### Dimensión {d}", ""]
            for _, r in part.iterrows():
                lines.append(f"- {r.variable} ({r.medida}): {_fmt(r.valor) if r.medida != 'η²' else f'{r.valor:.3f}'}")
            lines.append("")
    lines += ["## Cómo leer esto", ""] + [f"- {n}" for n in interp.notes] + [""]
    return "\n".join(lines)

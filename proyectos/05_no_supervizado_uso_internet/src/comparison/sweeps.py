"""Barridos: cómo cambian las medidas al variar k (clustering) o n_components (reducción). Fase 6.

Para qué sirven
---------------
Elegir el número de grupos o de dimensiones es una decisión **tuya**. Un barrido ajusta el MISMO algoritmo, con la
MISMA preparación, semilla y demás parámetros, variando solo ese número, y muestra las curvas de las medidas.

Qué NO hacen
------------
* **No eligen k ni n_components.** Las medidas internas se contradicen con frecuencia (p. ej. Silhouette favorece
  k=2 y Calinski-Harabasz otro valor) y ninguna decide sola. El informe lista dónde alcanza cada medida su valor
  más favorable solo como descripción, y avisa de si coinciden o no.
* La inercia / el coste **siempre mejora al subir k** (más grupos = menor dispersión interna): no sirve por sí sola
  para elegir. Se muestra para buscar un «codo» a ojo, que a menudo no existe.
* Comparan valores **solo dentro de un mismo algoritmo y espacio**. Nunca se superponen curvas de algoritmos
  distintos en un mismo eje.

Qué se barre
------------
* Clustering: `n_clusters` (K-means, K-Prototypes, K-Modes, jerárquico, BIRCH) o `n_components` (GMM).
  DBSCAN y HDBSCAN no tienen un número de grupos que fijar.
* Reducción: `n_components` de PCA, TruncatedSVD y NMF. t-SNE y UMAP se usan para dibujar en 2 o 3 dimensiones;
  barrer sus dimensiones no tiene sentido y no se hace.
* Anomalías: no hay un número comparable que barrer (`contamination` y `nu` solo mueven el umbral).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


CLUSTERING_K_PARAM = {
    "kmeans": "n_clusters", "kprototypes": "n_clusters", "kmodes": "n_clusters",
    "hierarchical": "n_clusters", "birch": "n_clusters", "gaussian_mixture": "n_components",
}
DR_COMPONENT_PARAM = {"pca": "n_components", "truncated_svd": "n_components", "nmf": "n_components"}

# (clave, texto corto, dirección: "max" = más alto es más favorable, "min" = más bajo es más favorable)
CLUSTERING_MEASURES = [
    ("silhouette", "Silhouette", "max"), ("davies_bouldin", "Davies-Bouldin", "min"),
    ("calinski_harabasz", "Calinski-Harabasz", "max"), ("cost", "Inercia / coste", None),
    ("aic", "AIC", "min"), ("bic", "BIC", "min"),
]
DR_MEASURES = [
    ("explained_variance_ratio_total", "Varianza explicada acumulada", "max"),
    ("reconstruction_r2", "R² de reconstrucción", "max"), ("reconstruction_rel_error", "Error relativo de reconstrucción", "min"),
    ("trustworthiness", "Trustworthiness", "max"), ("continuity", "Continuidad", "max"),
]
MEASURE_NOTE = {
    "silhouette": "más alto = grupos más compactos y separados",
    "davies_bouldin": "más bajo = grupos más compactos y separados",
    "calinski_harabasz": "más alto = mayor dispersión entre grupos que dentro de ellos",
    "cost": "siempre baja al subir k: no decide por sí sola; busca un codo",
    "aic": "más bajo = mejor ajuste penalizando la complejidad (solo GMM)",
    "bic": "más bajo = mejor ajuste penalizando más la complejidad (solo GMM)",
    "explained_variance_ratio_total": "siempre sube al añadir componentes",
    "reconstruction_r2": "siempre sube al añadir componentes",
    "reconstruction_rel_error": "siempre baja al añadir componentes",
    "trustworthiness": "más alto = los vecinos de la representación lo son también en el espacio original",
    "continuity": "más alto = los vecinos originales siguen cerca en la representación",
}

STATUS_DONE = "barrido"
STATUS_SKIPPED = "omitido"


@dataclass
class SweepResult:
    family: str
    algorithm: str
    display_name: str
    parameter: str
    status: str
    table: pd.DataFrame = field(default_factory=pd.DataFrame)       # una fila por valor probado
    notes: list[str] = field(default_factory=list)
    reason: str = ""

    def to_row(self) -> dict:
        valid = int(self.table["status"].eq("ajustado").sum()) if not self.table.empty else 0
        values = self.table["value"] if not self.table.empty else []
        return {"family": self.family, "algorithm": self.algorithm, "parameter": self.parameter, "status": self.status,
                "values_tried": 0 if self.table.empty else len(self.table), "values_fitted": valid,
                "min_value": None if self.table.empty else int(min(values)),
                "max_value": None if self.table.empty else int(max(values)), "reason": self.reason}


def measures_for(family: str):
    return CLUSTERING_MEASURES if family == "clustering" else DR_MEASURES


def candidate_values(family: str, settings: dict, n_rows: int, n_features: int | None = None) -> list[int]:
    """Valores a probar: k_min..k_max (clustering) o 1..n_components_max limitado a las columnas (reducción)."""
    cfg = settings["sweeps"]
    if family == "clustering":
        high = min(int(cfg["k_max"]), n_rows - 1)
        return list(range(int(cfg["k_min"]), high + 1)) if high >= int(cfg["k_min"]) else []
    high = min(int(cfg["n_components_max"]), int(n_features or 1))
    return list(range(1, high + 1))


def favourable_values(sweep: SweepResult) -> list[dict]:
    """Dónde alcanza cada medida su valor más favorable (descriptivo; con direcciones conocidas)."""
    out = []
    if sweep.family != "clustering":
        # En reducción todas las medidas mejoran (casi) siempre al añadir componentes: un «máximo» en el último
        # valor probado no informa nada. Ahí se describen umbrales de varianza y el compromiso, no un óptimo.
        return out
    table = sweep.table[sweep.table["status"] == "ajustado"] if not sweep.table.empty else sweep.table
    for key, label, direction in measures_for(sweep.family):
        if direction is None or key not in table.columns:
            continue
        col = pd.to_numeric(table[key], errors="coerce")
        if col.notna().sum() < 2:
            continue
        best = col.idxmax() if direction == "max" else col.idxmin()
        out.append({"measure": key, "label": label, "value": int(table.loc[best, "value"]),
                    "measure_value": float(col.loc[best]), "direction": direction})
    return out


def variance_thresholds(sweep: SweepResult, thresholds) -> list[dict]:
    """Componentes mínimos que alcanzan cada umbral de varianza explicada (solo PCA y TruncatedSVD)."""
    table = sweep.table
    if table.empty or "explained_variance_ratio_total" not in table.columns:
        return []
    col = pd.to_numeric(table["explained_variance_ratio_total"], errors="coerce")
    if col.notna().sum() == 0:
        return []
    rows = []
    for t in thresholds:
        reached = table.loc[col >= t, "value"]
        rows.append({"threshold": t, "min_components": None if reached.empty else int(reached.min())})
    return rows


def _fmt(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:.4g}" if isinstance(x, float) else str(x)


def render_sweeps_report(sweeps: list[SweepResult], settings: dict) -> str:
    out = ["# Barridos de k y de n_components", "",
           "> **Cómo leerlo.** Cada tabla ajusta el mismo algoritmo, con la misma preparación, semilla y parámetros, "
           "variando solo el número de grupos o de componentes. **El informe no elige ningún valor**: las medidas "
           "internas se contradicen con frecuencia y la decisión depende de tu objetivo y de cómo interpretes los "
           "grupos. Las curvas de un algoritmo no se comparan con las de otro.", ""]
    for family, title in (("clustering", "Clustering: número de grupos"),
                          ("dimensionality_reduction", "Reducción de dimensionalidad: número de componentes")):
        group = [s for s in sweeps if s.family == family]
        if not group:
            continue
        out += [f"## {title}", ""]
        for sw in group:
            out += [f"### {sw.display_name} (`{sw.parameter}`)", ""]
            if sw.status != STATUS_DONE:
                out += [f"No se barrió: {sw.reason}", ""]
                continue
            cols = [(k, label) for k, label, _ in measures_for(family) if k in sw.table.columns
                    and pd.to_numeric(sw.table[k], errors="coerce").notna().any()]
            header = ["valor", "estado"] + [label for _, label in cols]
            out += ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
            for _, row in sw.table.iterrows():
                cells = [str(int(row["value"])), str(row["status"])] + [_fmt(row.get(k)) for k, _ in cols]
                out.append("| " + " | ".join(cells) + " |")
            out.append("")
            skipped = sw.table[sw.table["status"] != "ajustado"]
            for _, row in skipped.iterrows():
                out.append(f"- Valor {int(row['value'])} no ajustado: {row['reason']}")
            if len(skipped):
                out.append("")
            fav = favourable_values(sw)
            if fav:
                out += ["Dónde alcanza cada medida su valor más favorable (**descriptivo, no es una recomendación**):", ""]
                out += [f"- {f['label']}: {f['value']} ({_fmt(f['measure_value'])}; {MEASURE_NOTE[f['measure']]})." for f in fav]
                distinct = {f["value"] for f in fav}
                out.append(f"- Las medidas {'coinciden' if len(distinct) == 1 else 'NO coinciden'} en un mismo valor "
                           f"({', '.join(str(v) for v in sorted(distinct))}).")
                out.append("")
            if family == "dimensionality_reduction":
                thr = variance_thresholds(sw, settings["evaluation"]["dimensionality_reduction"]["variance_thresholds"])
                if thr:
                    out += ["Componentes mínimos para alcanzar cada varianza explicada acumulada: " + "; ".join(
                        f"{int(100 * t['threshold'])} % → " + ("no se alcanza en el rango" if t["min_components"] is None
                                                              else str(t["min_components"])) for t in thr) + ".", ""]
            if family == "dimensionality_reduction":
                out += ["Todas estas medidas tienden a mejorar al añadir componentes, así que **no hay un número «mejor»**: "
                        "elegir es un compromiso entre una representación más simple y una más fiel. Mira dónde la "
                        "ganancia al añadir un componente deja de ser relevante para tu objetivo.", ""]
            hints = [f"{label}: {MEASURE_NOTE[k]}" for k, label in cols if k in ("cost", "explained_variance_ratio_total")]
            for h in hints:
                out.append(f"- {h}.")
            for n in sw.notes:
                out.append(f"- {n}")
            out.append("")
    out += ["## Condiciones", "",
            "- Misma matriz preparada, misma semilla (`run.random_seed`, salvo `random_state` fijo en el YAML) y demás "
            "parámetros del YAML; solo cambia el número barrido.",
            "- Las medidas de cada tabla están en el espacio propio del algoritmo (ver `metrics/` de su familia).", ""]
    return "\n".join(out)

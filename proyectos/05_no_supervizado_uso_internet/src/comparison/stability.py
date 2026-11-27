"""Estabilidad de los resultados frente a la semilla aleatoria (Fase 6).

Qué mide
--------
Muchos algoritmos usan azar (inicialización de K-means, árboles de Isolation Forest, t-SNE...). Si cambias la
semilla, ¿cambian los resultados? Este módulo repite un algoritmo con varias semillas **sobre los mismos datos
preparados** y compara las repeticiones **de dos en dos**:

=================  ============================================================  ==============================
Familia            Medidas por par de repeticiones                               Medida principal (nivel)
=================  ============================================================  ==============================
Clustering         ARI y NMI (sin las observaciones que cualquiera marcó ruido)  ARI medio
Reducción          solapamiento de vecindades (k) y disparidad de Procrustes     solapamiento medio
Anomalías          Jaccard de los conjuntos marcados, correlación de rangos      Jaccard medio
                   (Spearman) y solapamiento top-k
=================  ============================================================  ==============================

Por qué estas medidas y no otras
--------------------------------
Las etiquetas de un grupo no tienen nombre propio (el "grupo 0" de una repetición puede ser el "grupo 2" de otra),
por eso se usa ARI/NMI, que no dependen de cómo se numeren los grupos. Los ejes de una representación reducida
tampoco son únicos (pueden girar o cambiar de signo), por eso se compara la **estructura de vecinos** y la
disparidad tras la mejor rotación (Procrustes: 0 = idénticas, 1 = sin relación). En anomalías se compara qué filas
se marcan y cómo se ordenan, nunca los valores de las puntuaciones.

Qué NO significa
----------------
* Estabilidad NO es calidad: un resultado muy estable puede ser inútil (p. ej. una partición que ignora la
  estructura real) y uno inestable avisa de que el resultado depende del azar.
* Solo se varía la **semilla**; no se varían los datos (remuestreo) ni los parámetros.
* Un algoritmo sin parámetro de semilla (DBSCAN, jerárquico, LOF, One-Class SVM...) es determinista con estos
  datos: no se repite, se informa como tal.
* Si todas las repeticiones salen idénticas, el algoritmo es **en la práctica determinista con esos parámetros**
  (por ejemplo PCA con solver completo) y el resultado se anota.

Los niveles «alta / moderada / baja» solo **describen** el valor medio de la medida principal frente a los umbrales
`stability.high_agreement` y `stability.low_agreement`; no son un criterio de calidad.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.spatial import procrustes
from scipy.stats import spearmanr

from src.comparison.compare_models import agreement
from src.comparison.compare_representations import neighbor_overlap
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class

STATUS_EVALUATED = "evaluada"
STATUS_DETERMINISTIC = "determinista"
STATUS_NOT_RUN = "no_ejecutada"
STATUS_ERROR = "error"

PRIMARY_MEASURE = {
    "clustering": "ari",
    "dimensionality_reduction": "neighbor_overlap",
    "anomaly_detection": "jaccard_flagged",
}
PAIR_MEASURES = {
    "clustering": ("ari", "nmi", "n_compared"),
    "dimensionality_reduction": ("neighbor_overlap", "procrustes_disparity"),
    "anomaly_detection": ("jaccard_flagged", "spearman_scores", "topk_overlap"),
}
MEASURE_TEXT = {
    "ari": "ARI entre repeticiones (1 = misma partición; ≈0 = como al azar)",
    "nmi": "NMI entre repeticiones (1 = misma información)",
    "n_compared": "observaciones comparadas (sin ruido)",
    "neighbor_overlap": "solapamiento de los k vecinos (1 = mismas vecindades)",
    "procrustes_disparity": "disparidad de Procrustes (0 = idénticas tras rotar; 1 = sin relación)",
    "jaccard_flagged": "Jaccard de las filas marcadas (1 = mismo conjunto)",
    "spearman_scores": "correlación de rangos de las puntuaciones (1 = mismo orden)",
    "topk_overlap": "solapamiento de las k filas más anómalas (1 = mismas filas)",
}
LOWER_IS_BETTER = {"procrustes_disparity"}
# Por qué algunos algoritmos con `random_state` dan siempre lo mismo con los parámetros por defecto.
IDENTICAL_HINTS = {
    "tsne": "t-SNE con `init: pca` arranca de forma determinista; con `init: random` la semilla sí cambia el dibujo.",
    "nmf": "NMF con su inicialización por defecto (`nndsvda`) es determinista; con `init: random` la semilla sí influye.",
    "pca": "PCA con solver completo es determinista; la semilla solo importa con solvers aleatorizados (`randomized`, `arpack`).",
    "truncated_svd": "TruncatedSVD con `algorithm: arpack` es determinista; con `randomized` la semilla sí influye.",
}


# --------------------------------------------------------------------------------------------
# Semillas y dependencia del azar
# --------------------------------------------------------------------------------------------
def resolve_seeds(settings: dict) -> list[int]:
    """Semillas de las repeticiones: la lista explícita o `random_seed`, +1, +2... (n_runs en total)."""
    cfg = settings["stability"]
    if cfg["seeds"]:
        return [int(s) for s in cfg["seeds"]]
    base = int(settings["run"]["random_seed"])
    return [base + i for i in range(int(cfg["n_runs"]))]


def depends_on_seed(algorithm: str) -> bool:
    """¿La biblioteca del algoritmo acepta `random_state`? Si no, no hay nada que variar."""
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    if cls is None:
        return False
    return "random_state" in inspect.signature(cls.__init__).parameters


def describe_level(value: float | None, high: float, low: float) -> str:
    """«alta», «moderada» o «baja» según los umbrales configurados (descriptivo)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "no calculable"
    if value >= high:
        return "alta"
    if value < low:
        return "baja"
    return "moderada"


# --------------------------------------------------------------------------------------------
# Resultado
# --------------------------------------------------------------------------------------------
@dataclass
class StabilityResult:
    family: str
    algorithm: str
    display_name: str
    status: str
    seeds: list[int] = field(default_factory=list)
    runs: pd.DataFrame = field(default_factory=pd.DataFrame)       # una fila por repetición
    pairs: pd.DataFrame = field(default_factory=pd.DataFrame)      # una fila por par de repeticiones
    summary: pd.DataFrame = field(default_factory=pd.DataFrame)    # una fila por medida: media, desv., mín., máx.
    row_level: pd.DataFrame | None = None                          # solo anomalías: frecuencia de marca por fila
    primary: str = ""
    primary_mean: float | None = None
    primary_min: float | None = None
    level: str = "no calculable"
    identical_runs: bool = False
    notes: list[str] = field(default_factory=list)
    reason: str = ""

    def to_row(self) -> dict:
        return {
            "family": self.family, "algorithm": self.algorithm, "status": self.status,
            "n_runs": len(self.seeds), "primary_measure": self.primary,
            "primary_mean": self.primary_mean, "primary_min": self.primary_min, "level": self.level,
            "identical_runs": self.identical_runs, "reason": self.reason,
        }


# --------------------------------------------------------------------------------------------
# Medidas por par
# --------------------------------------------------------------------------------------------
def clustering_pair(a, b) -> dict:
    ari, nmi, n = agreement(np.asarray(a.labels), np.asarray(b.labels))
    return {"ari": ari, "nmi": nmi, "n_compared": n}


def dimensionality_pair(a, b, k: int, index: np.ndarray | None = None) -> dict:
    za, zb = np.asarray(a.embedding), np.asarray(b.embedding)
    if index is not None:
        za, zb = za[index], zb[index]
    overlap = neighbor_overlap(za, zb, min(k, max(1, za.shape[0] - 1)))
    disparity = None
    if za.shape == zb.shape and za.shape[0] >= 3 and za.shape[1] >= 1:
        try:
            if np.ptp(za, axis=0).min() > 0 and np.ptp(zb, axis=0).min() > 0:
                disparity = float(procrustes(za, zb)[2])
        except ValueError:
            disparity = None
    return {"neighbor_overlap": overlap, "procrustes_disparity": disparity}


def anomaly_pair(a, b, top_k: int) -> dict:
    fa, fb = np.asarray(a.is_anomaly, dtype=bool), np.asarray(b.is_anomaly, dtype=bool)
    union = int((fa | fb).sum())
    # Si ninguna de las dos marcó nada, los conjuntos vacíos son idénticos: Jaccard = 1.
    jaccard = float((fa & fb).sum() / union) if union else 1.0
    sa, sb = np.asarray(a.scores, dtype="float64"), np.asarray(b.scores, dtype="float64")
    rho = None
    if np.ptp(sa) > 0 and np.ptp(sb) > 0:
        rho = float(spearmanr(sa, sb)[0])
    k = max(1, min(top_k, len(sa)))
    ta = set(np.argsort(sa, kind="mergesort")[:k].tolist())
    tb = set(np.argsort(sb, kind="mergesort")[:k].tolist())
    return {"jaccard_flagged": jaccard, "spearman_scores": rho, "topk_overlap": len(ta & tb) / k}


# --------------------------------------------------------------------------------------------
# Ensamblado
# --------------------------------------------------------------------------------------------
def _spread(frame: pd.DataFrame, columns, scope: str) -> list[dict]:
    rows = []
    for col in columns:
        if col not in frame.columns:
            continue
        values = pd.to_numeric(frame[col], errors="coerce").dropna()
        if values.empty:
            continue
        rows.append({"scope": scope, "measure": col, "n": int(len(values)), "mean": float(values.mean()),
                     "std": float(values.std(ddof=1)) if len(values) > 1 else 0.0,
                     "min": float(values.min()), "max": float(values.max())})
    return rows


def assemble_stability(family: str, algorithm: str, seeds: list[int], results: list, run_measures: list[dict],
                       settings: dict, notes: list[str] | None = None, neighbor_index: np.ndarray | None = None
                       ) -> StabilityResult:
    """Une las repeticiones de un algoritmo en un `StabilityResult` (pares, resumen y nivel)."""
    cfg = settings["stability"]
    display = ALGORITHMS[algorithm].display_name
    notes = list(notes or [])
    result = StabilityResult(family=family, algorithm=algorithm, display_name=display,
                             status=STATUS_EVALUATED, seeds=list(seeds), notes=notes,
                             primary=PRIMARY_MEASURE[family])
    if len(results) < 2:
        result.status = STATUS_ERROR
        result.reason = "Menos de dos repeticiones se ajustaron correctamente: no hay nada que comparar."
        return result

    result.runs = pd.DataFrame(run_measures)
    top_k = int(settings["evaluation"]["anomaly_detection"]["agreement_top_k"])
    pair_rows = []
    for (i, a), (j, b) in combinations(list(enumerate(results)), 2):
        row = {"seed_a": seeds[i], "seed_b": seeds[j]}
        if family == "clustering":
            row.update(clustering_pair(a, b))
        elif family == "dimensionality_reduction":
            row.update(dimensionality_pair(a, b, int(cfg["neighbors_k"]), neighbor_index))
        else:
            row.update(anomaly_pair(a, b, top_k))
        pair_rows.append(row)
    result.pairs = pd.DataFrame(pair_rows)

    measures = PAIR_MEASURES[family]
    spread = _spread(result.pairs, measures, "pares de repeticiones")
    run_cols = [c for c in result.runs.columns if c != "seed"]
    spread += _spread(result.runs, run_cols, "cada repetición")
    result.summary = pd.DataFrame(spread)

    primary = pd.to_numeric(result.pairs[result.primary], errors="coerce").dropna()
    if not primary.empty:
        result.primary_mean = float(primary.mean())
        result.primary_min = float(primary.min())
    result.level = describe_level(result.primary_mean, float(cfg["high_agreement"]), float(cfg["low_agreement"]))

    # --- ¿todas las repeticiones idénticas? (determinista en la práctica)
    if not primary.empty and bool((primary >= 1.0 - 1e-12).all()):
        disparity = pd.to_numeric(result.pairs.get("procrustes_disparity", pd.Series(dtype=float)), errors="coerce").dropna()
        if family != "dimensionality_reduction" or disparity.empty or bool((disparity <= 1e-9).all()):
            result.identical_runs = True
            result.notes.append("Todas las repeticiones fueron idénticas: con estos parámetros el algoritmo se "
                                "comporta de forma determinista (la semilla no cambia el resultado).")
            hint = IDENTICAL_HINTS.get(algorithm)
            if hint:
                result.notes.append(hint)

    # --- aviso de lectura específico
    if family == "clustering":
        n_clusters = pd.to_numeric(result.runs.get("n_clusters", pd.Series(dtype=float)), errors="coerce").dropna()
        if len(n_clusters) and n_clusters.nunique() > 1:
            result.notes.append(f"El número de grupos cambió entre repeticiones ({int(n_clusters.min())} a "
                                f"{int(n_clusters.max())}): el ARI compara particiones con distinto número de grupos.")
        if result.pairs["n_compared"].min() < len(results[0].labels):
            result.notes.append("Para el ARI/NMI se excluyeron las observaciones que alguna repetición marcó como ruido.")
    if family == "dimensionality_reduction" and result.algorithm in ("tsne", "umap"):
        result.notes.append("En t-SNE y UMAP las distancias globales no son fiables y los ejes no tienen significado: "
                            "por eso se compara la estructura de vecinos y no las coordenadas.")
    if family == "anomaly_detection":
        flagged = pd.to_numeric(result.runs.get("n_anomalies", pd.Series(dtype=float)), errors="coerce").dropna()
        if len(flagged) and flagged.nunique() > 1:
            result.notes.append(f"El número de filas marcadas varió entre repeticiones ({int(flagged.min())} a "
                                f"{int(flagged.max())}): el umbral depende de la muestra de árboles o de la covarianza robusta.")
        result.notes.append("Que una fila se marque siempre no prueba que sea una anomalía real: solo que el detector "
                            "la marca con independencia de la semilla.")
        flags = np.vstack([np.asarray(r.is_anomaly, dtype=bool) for r in results])
        freq = flags.sum(axis=0)
        result.row_level = pd.DataFrame({"row_index": np.arange(flags.shape[1]),
                                         "n_runs_flagged": freq.astype(int), "n_runs": len(results),
                                         "share_flagged": freq / len(results)})
    result.notes.append("Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.")
    return result


def deterministic_result(family: str, algorithm: str) -> StabilityResult:
    """Un algoritmo sin parámetro de semilla: no se repite."""
    return StabilityResult(
        family=family, algorithm=algorithm, display_name=ALGORITHMS[algorithm].display_name,
        status=STATUS_DETERMINISTIC, primary=PRIMARY_MEASURE[family], level="determinista",
        reason="No tiene parámetro de semilla (random_state): con los mismos datos y parámetros da siempre el mismo "
               "resultado, así que no se repite.")


def not_run_result(family: str, algorithm: str, reason: str, status: str = STATUS_NOT_RUN) -> StabilityResult:
    return StabilityResult(family=family, algorithm=algorithm, display_name=ALGORITHMS[algorithm].display_name,
                           status=status, primary=PRIMARY_MEASURE[family], level="no calculable", reason=reason)


# --------------------------------------------------------------------------------------------
# Informe en texto (sin ids ni valores de filas)
# --------------------------------------------------------------------------------------------
def _fmt(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:.4g}" if isinstance(x, float) else str(x)


FAMILY_TITLE = {"clustering": "Clustering", "dimensionality_reduction": "Reducción de dimensionalidad",
                "anomaly_detection": "Detección de anomalías"}


def render_stability_report(results: list[StabilityResult], settings: dict, seeds: list[int]) -> str:
    cfg = settings["stability"]
    out = ["# Estabilidad frente a la semilla aleatoria", "",
           f"Semillas usadas: {', '.join(str(s) for s in seeds)} ({len(seeds)} repeticiones por algoritmo que usa azar). "
           "Cada repetición usa **los mismos datos preparados**; solo cambia la semilla.", "",
           "> **Cómo leerlo.** La estabilidad dice cuánto se parecen los resultados al cambiar la semilla. "
           "**No es calidad**: un resultado muy estable puede ser igualmente poco útil. "
           f"«Alta» ≥ {cfg['high_agreement']}, «baja» < {cfg['low_agreement']} son solo descripciones de la medida "
           "principal media, no criterios de decisión. No se elige ningún «mejor» algoritmo.", ""]
    for family in FAMILY_TITLE:
        group = [r for r in results if r.family == family]
        if not group:
            continue
        out += [f"## {FAMILY_TITLE[family]}", "",
                f"Medida principal: **{MEASURE_TEXT[PRIMARY_MEASURE[family]]}**.", "",
                "| Algoritmo | Estado | Repeticiones | Medida principal (media) | Peor par | Nivel |",
                "|---|---|---:|---:|---:|---|"]
        for r in group:
            out.append(f"| {r.display_name} | {r.status} | {len(r.seeds)} | {_fmt(r.primary_mean)} | "
                       f"{_fmt(r.primary_min)} | {r.level} |")
        out.append("")
        for r in group:
            lines = []
            if r.reason:
                lines.append(r.reason)
            lines += r.notes
            if r.status == STATUS_EVALUATED and not r.summary.empty:
                pair = r.summary[r.summary["scope"] == "pares de repeticiones"]
                if not pair.empty:
                    lines.append("Entre pares de repeticiones: " + "; ".join(
                        f"{row.measure} media {_fmt(row['mean'])} (mín. {_fmt(row['min'])}, máx. {_fmt(row['max'])})"
                        for _, row in pair.iterrows()) + ".")
                spread = (r.summary["max"] - r.summary["min"]).abs()
                scale = r.summary[["min", "max"]].abs().max(axis=1).clip(lower=1.0)
                runs = r.summary[(r.summary["scope"] == "cada repetición") & (spread > 1e-9 * scale)]
                if not runs.empty:
                    lines.append("Medidas internas que variaron entre repeticiones: " + "; ".join(
                        f"{row.measure} de {_fmt(row['min'])} a {_fmt(row['max'])}" for _, row in runs.iterrows()) + ".")
            if lines:
                out += [f"**{r.display_name}**", ""] + [f"- {line}" for line in lines] + [""]
    out += ["## Condiciones de la comparación", "",
            "- Se repite el ajuste con distintas semillas sobre la **misma matriz preparada** y los **mismos parámetros**; "
            "si el YAML fija `random_state`, aquí se sustituye por la semilla de cada repetición.",
            "- No se remuestrean los datos ni se varían los parámetros; esto no mide la robustez frente a otros datos.",
            "- Las medidas se calculan en cada familia con su propia definición y **no son comparables entre familias**.",
            ""]
    return "\n".join(out)

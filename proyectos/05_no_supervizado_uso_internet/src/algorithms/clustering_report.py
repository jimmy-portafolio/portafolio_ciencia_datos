"""Informe en Markdown de un algoritmo de clustering (parámetros, capacidades, métricas, avisos, perfil)."""

from __future__ import annotations

import numpy as np

from src.algorithms.base import ClusteringResult
from src.evaluation.clustering_metrics import (
    CALCULATED, METRIC_INFO, NOISE_EXCLUDED, NOISE_INCLUDED, ClusteringEvaluation)
from src.interpretation.cluster_profiles import ClusterProfile, render_profile_markdown
from src.validation.algorithm_requirements import ALGORITHMS


def scalar_extras(extra: dict) -> dict:
    """Valores simples de `extra` (sin arreglos ni matrices) para registrarlos en JSON."""
    out = {}
    for k, v in extra.items():
        if isinstance(v, (bool, int, float, str)) or v is None:
            out[k] = v
        elif isinstance(v, (np.integer, np.floating)):
            out[k] = v.item()
        elif isinstance(v, list) and all(isinstance(i, (int, float)) for i in v) and len(v) <= 50:
            out[k] = v
    return out


def render_algorithm_report(
    result: ClusteringResult, evaluation: ClusteringEvaluation | None, profile: ClusterProfile,
    prep_profile, columns_used: list[str], top_n: int, max_categories: int,
) -> str:
    name = ALGORITHMS[result.algorithm].display_name
    caps = result.capabilities
    out = [f"# {name} — resultados", ""]

    out += ["## Parámetros usados", "", "| Parámetro | Valor | Origen |", "|---|---|---|"]
    for k, v in sorted(result.params_used.items()):
        if k in result.forced_params:
            origin = f"fijado por la plantilla: {result.forced_params[k]['reason']}"
        elif k == "random_state":
            origin = "semilla de la ejecución (run.random_seed)"
        else:
            origin = "settings.yaml"
        out.append(f"| {k} | {v} | {origin} |")
    if result.params_library_defaults:
        out += ["", "Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: " +
                ", ".join(f"{k}={v}" for k, v in sorted(result.params_library_defaults.items(), key=lambda kv: kv[0])) + "."]
    out += ["", "## Preparación de los datos", "",
            f"- Representación: **{prep_profile.representation}**; escalado numérico: **{prep_profile.numeric_scaling}**; "
            f"categóricas: **{prep_profile.categorical_encoding}**.",
            f"- Columnas que formaron los grupos: {', '.join(columns_used)}.", ""]

    out += ["## Datos nuevos (capacidades)", "",
            f"- predict(): **{'sí' if caps.has_predict else 'no'}** · transform(): "
            f"**{'sí' if caps.has_transform else 'no'}** · solo fit_predict: **{'sí' if caps.only_fit_predict else 'no'}** · "
            f"modelo reutilizable guardado: **{'sí' if caps.reusable else 'no'}**.",
            f"- {caps.limitations}", ""]

    out += ["## Resultado del agrupamiento", "",
            f"- Grupos: **{result.n_clusters}** · tiempo de ajuste: {result.fit_seconds:.3f} s"
            + (f" · pico de memoria (Python/NumPy): {result.peak_memory_mb:.1f} MB" if result.peak_memory_mb is not None else "")
            + ".", ""]

    if evaluation is not None:
        out += ["## Métricas internas", "",
                f"Espacio de evaluación: **{evaluation.evaluation_space}** — {evaluation.evaluation_space_description}.",
                f"Observaciones evaluadas: {evaluation.n_evaluated} de {evaluation.n_rows}."]
        if evaluation.noise_policy in (NOISE_EXCLUDED, NOISE_INCLUDED):
            out.append(f"Ruido: {evaluation.n_noise} observaciones ({evaluation.noise_pct:.1f}%); en las métricas fue "
                       f"**{evaluation.noise_policy}**.")
        out += ["", "| Métrica | Valor | Estado | Cómo leerla |", "|---|--:|---|---|"]
        for r in evaluation.rows:
            info = METRIC_INFO.get(r.key, {})
            value = f"{r.value:.4g}" if r.status == CALCULATED and r.value is not None else "—"
            status = r.status if r.status == CALCULATED else f"{r.status}: {r.reason}"
            how = f"{info.get('direction', r.direction)}. {r.note}".strip()
            out.append(f"| {r.metric} | {value} | {status} | {how} |")
        out += ["", "Ninguna métrica interna decide por sí sola cuál es el modelo adecuado. Los valores solo son "
                    "comparables entre agrupamientos evaluados en el mismo espacio y con el mismo número de grupos.", ""]

    warnings = list(result.warnings) + (evaluation.warnings if evaluation else [])
    if warnings:
        out += ["## Avisos", ""] + [f"- {w}" for w in warnings] + [""]

    out.append(render_profile_markdown(profile, name, top_n, max_categories))
    return "\n".join(out)

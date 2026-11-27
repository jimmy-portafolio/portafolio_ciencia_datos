"""Informe en Markdown de un método de reducción de dimensionalidad (parámetros, capacidades, métricas, lectura)."""

from __future__ import annotations

from src.algorithms.dimensionality.base import DimensionalityResult
from src.evaluation.clustering_metrics import CALCULATED
from src.evaluation.dimensionality_metrics import METRIC_INFO, DimensionalityEvaluation
from src.interpretation.dimensionality_profiles import DimensionalityInterpretation, render_interpretation_markdown
from src.validation.algorithm_requirements import ALGORITHMS


def render_dimensionality_report(
    result: DimensionalityResult, evaluation: DimensionalityEvaluation | None,
    interpretation: DimensionalityInterpretation | None, prep_profile, columns_used: list[str],
    reading_notes: tuple[str, ...], top_n: int,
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
                ", ".join(f"{k}={v}" for k, v in sorted(result.params_library_defaults.items())) + "."]
    out += ["", "## Preparación de los datos", "",
            f"- Representación: **{prep_profile.representation}**; escalado numérico: **{prep_profile.numeric_scaling}**; "
            f"categóricas: **{prep_profile.categorical_encoding}**.",
            f"- Columnas usadas: {', '.join(columns_used)}.", ""]

    yes = lambda b: "sí" if b else "no"                                   # noqa: E731
    out += ["## Datos nuevos (capacidades)", "",
            f"- transform(): **{yes(caps.has_transform)}** · inverse_transform(): **{yes(caps.has_inverse_transform)}** · "
            f"solo fit_transform: **{yes(caps.only_fit_transform)}** · modelo reutilizable guardado: **{yes(caps.reusable)}**.",
            f"- {caps.limitations}", ""]

    out += ["## Resultado", "",
            f"- Dimensiones de la representación: **{result.n_components}** · tiempo de ajuste: {result.fit_seconds:.3f} s"
            + (f" · pico de memoria (Python/NumPy): {result.peak_memory_mb:.1f} MB" if result.peak_memory_mb is not None else "")
            + ".", ""]

    if reading_notes:
        out += ["## Cómo leer (y cómo no leer) esta representación", ""] + [f"- {n}" for n in reading_notes] + [""]

    if evaluation is not None:
        out += ["## Métricas de evaluación", "",
                f"Espacio original: **{evaluation.evaluation_space}**. Observaciones evaluadas en vecindad: "
                f"{evaluation.n_evaluated} de {evaluation.n_rows}.", "",
                "| Métrica | k | Valor | Estado | Cómo leerla |", "|---|--:|--:|---|---|"]
        for r in evaluation.rows:
            info = METRIC_INFO.get(r.key, {})
            value = f"{r.value:.4g}" if r.status == CALCULATED and r.value is not None else "—"
            status = r.status if r.status == CALCULATED else f"{r.status}: {r.reason}"
            how = f"{info.get('direction', r.direction)}. {r.note}".strip()
            out.append(f"| {r.metric} | {'' if r.k is None else r.k} | {value} | {status} | {how} |")
        out += ["", "Ninguna medida decide por sí sola si la representación es adecuada para tu objetivo.", ""]
        if evaluation.component_rows:
            out += ["### Varianza por componente", "", "| Componente | Varianza | Proporción | Acumulada |", "|--:|--:|--:|--:|"]
            for c in evaluation.component_rows:
                out.append(f"| {c['component']} | {c['explained_variance']:.4g} | {c['explained_variance_ratio']:.2%} | "
                           f"{c['cumulative_ratio']:.2%} |")
            out.append("")

    warnings = list(result.warnings) + (evaluation.warnings if evaluation else [])
    if warnings:
        out += ["## Avisos", ""] + [f"- {w}" for w in warnings] + [""]

    if interpretation is not None:
        explained = None
        if "explained_variance_ratio" in result.extra:
            explained = result.extra["explained_variance_ratio"]
        out.append(render_interpretation_markdown(interpretation, name, top_n, explained))
    return "\n".join(out)

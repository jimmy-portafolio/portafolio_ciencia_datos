"""Informe en Markdown de un detector de anomalías (parámetros, modo, umbral, métricas, avisos, interpretación)."""

from __future__ import annotations

from src.algorithms.anomaly_detection.base import MODE_TEXT, SCORE_DIRECTION_TEXT, AnomalyResult
from src.evaluation.anomaly_metrics import EXTERNAL, METRIC_INFO, AnomalyEvaluation
from src.evaluation.clustering_metrics import CALCULATED
from src.interpretation.anomaly_analysis import AnomalyInterpretation, render_anomaly_interpretation
from src.validation.algorithm_requirements import ALGORITHMS


def render_anomaly_report(
    result: AnomalyResult, evaluation: AnomalyEvaluation | None, interpretation: AnomalyInterpretation | None,
    prep_profile, columns_used: list[str], reading_notes: tuple[str, ...], top_n: int,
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
    out += ["## Modo de detección y datos nuevos", "",
            f"- Modo: **{MODE_TEXT.get(result.detection_mode, result.detection_mode)}**.",
            f"- predict(): **{yes(caps.has_predict)}** · puntúa observaciones nuevas (score_samples): **{yes(caps.has_score_samples)}** · "
            f"solo fit_predict: **{yes(caps.only_fit_predict)}** · hay que reajustar con datos nuevos: **{yes(caps.needs_refit)}** · "
            f"modelo reutilizable guardado: **{yes(caps.reusable)}**.",
            f"- {caps.limitations}", ""]

    out += ["## Puntuación y umbral", "",
            f"- Puntuación: `{result.score_name}` de la biblioteca (ORIGINAL, sin transformar): {SCORE_DIRECTION_TEXT}.",
            f"- Umbral del modelo: **{result.threshold:.6g}** (se marca si la puntuación es menor).",
            f"- Cómo se fijó el umbral: {result.threshold_rule}",
            "- Puntuación ≠ etiqueta: la puntuación es continua; la marca solo es una decisión con ese umbral. "
            "La escala de esta puntuación NO es comparable con la de otros algoritmos.", ""]
    if evaluation is not None:
        s = evaluation.score_summary
        out += ["Distribución de las puntuaciones originales: " +
                ", ".join(f"{k} = {v:.4g}" for k, v in s.items()) + ".", ""]

    out += ["## Resultado", "",
            f"- Observaciones: **{result.n_rows}** · normales: **{result.n_rows - result.n_anomalies}** · marcadas: "
            f"**{result.n_anomalies}** ({100 * result.anomaly_fraction:.2f} %).",
            f"- Tiempo de ajuste: {result.fit_seconds:.3f} s"
            + (f" · pico de memoria (Python/NumPy): {result.peak_memory_mb:.1f} MB" if result.peak_memory_mb is not None else "")
            + ".", ""]

    if reading_notes:
        out += ["## Cómo leer (y cómo no leer) estas puntuaciones", ""] + [f"- {n}" for n in reading_notes] + [""]

    if evaluation is not None:
        internal = [r for r in evaluation.rows if r.kind != EXTERNAL and not r.key.startswith("score_")]
        out += ["## Medidas internas (no usan etiquetas reales)", "",
                "| Medida | Valor | Cómo leerla |", "|---|--:|---|"]
        for r in internal:
            info = METRIC_INFO.get(r.key, {})
            value = f"{r.value:.4g}" if r.status == CALCULATED and r.value is not None else "—"
            out.append(f"| {r.metric} | {value} | {info.get('meaning', '')} {info.get('limitations', '')} |")
        out += ["", "Describen lo que el detector hizo, no si acertó: el porcentaje marcado lo decide casi siempre "
                    "contamination/nu.", ""]
        external = [r for r in evaluation.rows if r.kind == EXTERNAL]
        ref = evaluation.reference
        out += ["## Medidas externas (etiqueta real, solo evaluación posterior)", ""]
        if any(r.status == CALCULATED for r in external):
            out += [f"Etiqueta de referencia: columna `{ref.column}` (valor positivo: {ref.positive_value!r}). "
                    f"Anomalías reales: {ref.n_positive} · normales: {ref.n_negative}. Esa columna NO se usó para ajustar.", "",
                    "| Medida | Valor | Cómo leerla |", "|---|--:|---|"]
            for r in external:
                info = METRIC_INFO.get(r.key, {})
                value = f"{r.value:.4g}" if r.status == CALCULATED and r.value is not None else f"— ({r.reason})"
                out.append(f"| {r.metric} | {value} | {info.get('meaning', '')} {r.note} {info.get('limitations', '')} |")
            if evaluation.confusion:
                c = evaluation.confusion
                out += ["", f"Matriz de la marca frente a la etiqueta real: verdaderos positivos {c['true_positive']}, "
                            f"falsos positivos {c['false_positive']}, falsos negativos {c['false_negative']}, "
                            f"verdaderos negativos {c['true_negative']}."]
            out += ["", "Coincidir con la etiqueta no prueba causa, y una etiqueta puede ser imperfecta. Ninguna medida decide "
                        "por sí sola si el detector es adecuado.", ""]
        else:
            out += [f"No calculadas: {ref.message or 'sin etiqueta de referencia'}", ""]

    warnings = list(result.warnings) + (evaluation.warnings if evaluation else [])
    if warnings:
        out += ["## Avisos", ""] + [f"- {w}" for w in warnings] + [""]

    if interpretation is not None:
        out.append(render_anomaly_interpretation(interpretation, name, top_n))
    return "\n".join(out)

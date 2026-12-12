"""Etapas de validación (Fase 7): una PREVIA (antes de limpiar) y una FINAL (sobre el dataset limpio).

Qué hace cada severidad:
    ERROR    el proceso se detiene; antes se escriben el informe de validación y el dataset original
    WARNING  sigue; queda una advertencia en el resumen
    REVIEW   sigue; las filas dudosas se listan en ``validacion_filas_para_revision.csv`` y, si se pide, se marcan con
             la columna ``requiere_revision`` del dataset validado (nunca se borran)
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from preproc.config.schema_validation import selected_datasets
from preproc.core.context import PipelineContext
from preproc.core.report_sections import add_section as _add_section
from preproc.utils.errors import PreprocError
from preproc.validation.gx_adapter import compare_with_gx, require_gx
from preproc.validation.outcomes import ERROR, REVIEW, WARNING, Evaluation, ValidationError, findings_table, review_labels
from preproc.validation.rules import evaluate

logger = logging.getLogger(__name__)

GROUP = "validacion"
FLAG = "requiere_revision"


def add_section(ctx: PipelineContext, key: str, title: str, table: pd.DataFrame, note: str = "", md_rows: int = 30) -> None:
    _add_section(ctx, GROUP, key, title, table, note, md_rows)


def _spec(ctx: PipelineContext) -> dict[str, Any]:
    return dict(ctx.settings.get("validacion", {}) or {})


def _warn(ctx: PipelineContext, message: str) -> None:
    logger.warning(message)
    ctx.warnings.append(message)


def _record(ctx: PipelineContext, ev: Evaluation) -> None:
    """Deja constancia en el registro (solo cantidades y nombres de reglas/columnas) y avisa las WARNING."""
    ctx.validation.append(ev)
    counts = ev.counts()
    logger.info("Validación '%s': %d regla(s) | %d cumplen | ERROR %d | WARNING %d | REVIEW %d", ev.dataset, ev.n_rules, len(ev.passed),
                counts[ERROR], counts[WARNING], counts[REVIEW])
    ctx.tlog.add("validation.summary", "validar", params={"dataset": ev.dataset, "reglas": ev.n_rules, "cumplen": len(ev.passed), **counts},
                 rows_affected=ev.n_rows, detail="")
    for f in ev.findings:
        ctx.tlog.add("validation.rules", "regla_no_cumple" if f.evaluated else "regla_no_evaluable", column=f.column,
                     params={"regla": f.rule_id, "tipo": f.kind, "severidad": f.severity, "dataset": ev.dataset},
                     rows_affected=f.n_failed, detail="")
        if f.severity == WARNING:
            _warn(ctx, f"Validación [{ev.dataset}] {f.rule_id} (WARNING): {f.description} {f.detail}")


def _summary_table(evals: list[Evaluation], flagged: dict[str, int]) -> pd.DataFrame:
    rows = []
    for ev in evals:
        c = ev.counts()
        rows.append({"dataset": ev.dataset, "filas": ev.n_rows, "reglas": ev.n_rules, "cumplen": len(ev.passed), "ERROR": c[ERROR],
                     "WARNING": c[WARNING], "REVIEW": c[REVIEW], "filas_para_revision": flagged.get(ev.dataset, 0)})
    return pd.DataFrame(rows)


def _raise_if_errors(ctx: PipelineContext, evals: list[Evaluation]) -> None:
    bad = [(ev.dataset, f) for ev in evals for f in ev.by_severity(ERROR)]
    if not bad:
        return
    lines = [f"  - [{ds}] {f.rule_id}: {f.description} {f.detail}".rstrip() for ds, f in bad]
    # La validación previa guarda su tabla en otro archivo que la final: se nombra el que de verdad existe.
    files = " y ".join(sorted({"reportes\\validacion_previa.csv" if ds == "previa" else "reportes\\validacion_resultados.csv" for ds, _ in bad}))
    message = (f"La validación encontró {len(bad)} regla(s) con severidad ERROR y el proceso se detuvo:\n" + "\n".join(lines) +
               f"\nEl detalle está en {files}. Corrige los datos o la regla (o baja su severidad a "
               "WARNING/REVIEW si no es crítica) y vuelve a ejecutar.")
    ctx.validation_error = message
    raise ValidationError(message)


# ---------------------------------------------------------------------------------------------------------------------
def validation_pre_stage(ctx: PipelineContext) -> None:
    """Antes de limpiar: columnas obligatorias y número mínimo de filas, sobre el dataset recién cargado."""
    assert ctx.df_raw is not None
    spec = _spec(ctx)
    if spec.get("great_expectations", {}).get("activar"):
        require_gx()                                            # falla temprano, antes de procesar nada
    if not (spec.get("columnas_obligatorias", {}).get("columnas") or spec.get("minimo_filas", {}).get("valor") is not None):
        return
    ev, _ = evaluate(ctx.df_raw, spec, "previa", mode="previa")
    _record(ctx, ev)
    if ev.findings:
        add_section(ctx, "validacion_previa", "Validación previa (antes de limpiar)", findings_table([ev]),
                    "Se revisó el dataset recién cargado: columnas obligatorias y número mínimo de filas.")
    _raise_if_errors(ctx, [ev])


def _target_frames(ctx: PipelineContext, names: list[str]) -> list[tuple[str, pd.DataFrame]]:
    frames = {"original": ctx.df_raw, "limpio": ctx.df_clean}
    out = []
    for name in names:
        frame = frames[name]
        if frame is None:
            raise PreprocError(f"validacion.aplicar_a incluye '{name}', pero ese dataset no se generó en esta ejecución.")
        out.append((name, frame))
    return out


def _review_table(frame: pd.DataFrame, ev: Evaluation, include_values: bool) -> pd.DataFrame:
    labels = review_labels(ev)
    rows = []
    positions = frame.index.get_indexer_for(list(labels)) if frame.index.is_unique else None
    for k, (label, hits) in enumerate(labels.items()):
        rec: dict[str, Any] = {"dataset": ev.dataset,
                               "fila": int(positions[k]) + 1 if positions is not None else None}
        if ev.dataset in ("original", "limpio") and isinstance(label, (int, float)) and not isinstance(label, bool):
            rec["fila_original"] = int(label) + 1
        rec["reglas"] = ", ".join(sorted({h[0] for h in hits}))
        rec["columnas"] = ", ".join(sorted({c for h in hits for c in h[1]}))
        if include_values:
            cols = sorted({c for h in hits for c in h[1] if c in frame.columns})
            rec["valores"] = "; ".join(f"{c}={frame.at[label, c]}" for c in cols) if frame.index.is_unique else ""
        rows.append(rec)
    table = pd.DataFrame(rows)
    return table.sort_values("fila", kind="stable").reset_index(drop=True) if len(table) else table


def _mark_rows(ctx: PipelineContext, dataset: str, ev: Evaluation) -> None:
    """Añade ``requiere_revision`` (0/1) al dataset validado. Nunca sobrescribe una columna existente."""
    holder = {"limpio": "df_clean"}.get(dataset)
    if holder is None:
        return
    frame: pd.DataFrame = getattr(ctx, holder)
    labels = review_labels(ev)
    if not labels:
        return
    if FLAG in frame.columns:
        raise PreprocError(f"No se puede crear la columna '{FLAG}' porque ya existe en el dataset {dataset}. La plantilla nunca "
                           "sobrescribe columnas.")
    marked = frame.copy()
    marked[FLAG] = marked.index.isin(list(labels)).astype("int8")
    setattr(ctx, holder, marked)
    ctx.derived_columns[FLAG] = "fila señalada por una regla REVIEW de la validación"
    ctx.tlog.add("validation.review", "marcar_filas", column=FLAG, params={"dataset": dataset}, rows_affected=int(marked[FLAG].sum()),
                 detail="")


def validation_final_stage(ctx: PipelineContext) -> None:
    """Después de limpiar: reglas de calidad sobre los datasets elegidos en ``validacion.aplicar_a``."""
    spec = _spec(ctx)
    names = selected_datasets(spec.get("aplicar_a"), bool(ctx.settings.get("limpieza.activar", False)))
    include_values = bool(spec.get("incluir_valores_en_reporte"))
    use_gx = bool(spec.get("great_expectations", {}).get("activar"))

    evals: list[Evaluation] = []
    gx_tables: list[pd.DataFrame] = []
    review_tables: list[pd.DataFrame] = []
    flagged: dict[str, int] = {}
    to_mark: list[tuple[str, Evaluation]] = []
    for name, frame in _target_frames(ctx, names):
        ev, rules = evaluate(frame, spec, name, mode="final", exclude=frozenset(ctx.derived_columns))
        if ev.n_rules == 0:
            continue
        _record(ctx, ev)
        evals.append(ev)
        table = _review_table(frame, ev, include_values)
        if len(table):
            review_tables.append(table)
            flagged[name] = len(table)
            to_mark.append((name, ev))
        if use_gx:
            gx = compare_with_gx(frame, rules, ev)
            gx_tables.append(gx)
            for r in gx.loc[gx["coinciden"] == "NO"].itertuples():
                _warn(ctx, f"Great Expectations y Pandera no coinciden en la regla {r.regla} del dataset '{r.dataset}'. "
                           "Suele ser un caso de borde; revisa validacion_great_expectations.csv.")
    if not evals:
        if not ctx.validation:       # ni la previa ni la final tenían reglas: no se ignora en silencio
            _warn(ctx, "validacion.activar es true, pero no hay ninguna regla escrita en el bloque 'validacion' (rangos, valores_aceptados, "
                       "max_proporcion_nulos, etc.), así que no se comprobó nada.")
        return

    add_section(ctx, "validacion_resumen", "Resumen de la validación", _summary_table(evals, flagged),
                "ERROR detiene el proceso; WARNING deja una advertencia; REVIEW separa filas para revisión manual.")
    add_section(ctx, "validacion_resultados", "Resultado de cada regla", findings_table(evals),
                "Cada regla aparece una vez por dataset: las que NO cumplen primero y, al final, las que cumplen. "
                "Los números son cantidades de filas (no se muestran valores de los datos).", md_rows=40)
    if review_tables:
        note = ("Filas que una regla REVIEW señaló para que una persona las revise. 'fila' es la posición (1 = primera fila de datos) en el "
                "dataset validado; 'fila_original' es la posición en el archivo cargado. Las filas NO se eliminaron.")
        if include_values:
            note += " Se incluyeron los valores porque validacion.incluir_valores_en_reporte es true: no compartas este archivo si los datos son sensibles."
        add_section(ctx, "validacion_filas_para_revision", "Filas para revisión manual", pd.concat(review_tables, ignore_index=True), note)
    if gx_tables:
        add_section(ctx, "validacion_great_expectations", "Comparación con Great Expectations (opcional)",
                    pd.concat(gx_tables, ignore_index=True),
                    "Pandera decide el resultado; Great Expectations es una segunda opinión sobre las reglas que sabe expresar.")
    if spec.get("marcar_filas_en_dataset", True):
        for name, ev in to_mark:
            _mark_rows(ctx, name, ev)
    _raise_if_errors(ctx, evals)


def validation_summary(ctx: PipelineContext) -> dict[str, Any]:
    """Resumen para ``resumen_ejecucion.json`` (solo cantidades)."""
    errors = sum(len(e.by_severity(ERROR)) for e in ctx.validation)
    warns = sum(len(e.by_severity(WARNING)) for e in ctx.validation)
    review = sum(len(e.by_severity(REVIEW)) for e in ctx.validation)
    state = "ERROR" if errors else ("CON_AVISOS" if warns or review else "OK")
    return {"estado": state, "datasets": [e.dataset for e in ctx.validation], "reglas_evaluadas": sum(e.n_rules for e in ctx.validation),
            "reglas_que_cumplen": sum(len(e.passed) for e in ctx.validation), "reglas_ERROR": errors, "reglas_WARNING": warns,
            "reglas_REVIEW": review}

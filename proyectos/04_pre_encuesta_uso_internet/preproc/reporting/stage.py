"""Etapas de la Fase 8: diagnóstico final y reporte final (antes y después).

Solo LEEN los datasets: no modifican nada. Si algo falla al escribir un informe, el proceso no se detiene (los datasets
todavía no se han exportado y no deben perderse por un gráfico): queda una advertencia y el detalle técnico en el log.
"""

from __future__ import annotations

import logging
import traceback
from typing import Callable

import pandas as pd

from preproc import TEMPLATE_VERSION
from preproc.core.context import PipelineContext
from preproc.profiling.diagnostics import Diagnostics, build_diagnostics
from preproc.profiling.plots import make_initial_plots
from preproc.profiling.report_io import write_report_csv, write_text
from preproc.profiling.report_md import build_initial_report
from preproc.profiling.stage import ensure_detection
from preproc.reporting import compare
from preproc.reporting.compare import DUP_ROWS, KEPT_NULLS
from preproc.reporting.compare_plots import make_comparison_plots
from preproc.reporting.datasets import final_dataset, final_detection
from preproc.reporting.document import Document, to_html, to_markdown
from preproc.validation.outcomes import ERROR, REVIEW, WARNING
from preproc.validation.stage import validation_summary

logger = logging.getLogger(__name__)

FINAL_PLOTS = ("graficos", "final")
COMPARISON_PLOTS = ("graficos", "comparacion")
MD_ROWS = 60


def _safe(ctx: PipelineContext, what: str, fn: Callable[[PipelineContext], None]) -> None:
    try:
        fn(ctx)
    except Exception as exc:  # noqa: BLE001 — un informe fallido no debe tirar abajo todo el proceso
        msg = f"No se pudo generar {what} ({type(exc).__name__}: {exc}). El resto del proceso continuó; el detalle técnico está en el log."
        logger.error("%s\n%s", msg, traceback.format_exc())
        ctx.warnings.append(msg)


def _roles(detection: pd.DataFrame) -> dict[str, str]:
    return dict(zip(detection["columna"], detection["rol"]))


# --------------------------------------------------------------------------------------------------------------------
def _plot_roles(ctx: PipelineContext, df: pd.DataFrame, detection: pd.DataFrame) -> dict[str, str]:
    """Roles para graficar: los indicadores 0/1 que creó la plantilla (``__era_nulo``, ``es_duplicado``…) no necesitan un histograma cada uno."""
    roles = _roles(detection)
    for col in df.columns:
        if col in ctx.derived_columns and roles.get(col) == "numerica" and df[col].nunique(dropna=True) <= 2:
            roles[col] = "indicador"
    return roles


def _final_diagnostics(ctx: PipelineContext) -> None:
    s = ctx.settings
    name, df = final_dataset(ctx)
    detection = final_detection(ctx, df)
    diag = build_diagnostics(df, detection, s)
    ctx.final_diagnostics = diag.tables

    plots: list[str] = []
    notices: list[str] = []
    if s.get("reportes.graficos.activar"):
        plots, notices = make_initial_plots(df, _plot_roles(ctx, df, detection), diag, ctx.run.reports_dir.joinpath(*FINAL_PLOTS),
                                            dpi=s.get("reportes.graficos.dpi", 120), max_per_type=s.get("reportes.graficos.max_por_tipo", 20))
        for n in notices:
            logger.warning(n)
            ctx.warnings.append(n)
        ctx.outputs.extend({"tipo": "grafico_final", "archivo": "/".join((*FINAL_PLOTS, p))} for p in plots)

    intro = (f"- Este reporte describe el dataset **{name}** (el resultado de las etapas que activaste). Solo **mide y describe**: "
             "no se modificó ningún dato. Para ver qué cambió respecto al inicio, abre `reporte_final.md` "
             "(si lo activaste) o compara con `diagnostico_inicial.md`.\n")
    text = build_initial_report(project=s.get("proyecto.nombre"), run_id=ctx.run.run_id, version=TEMPLATE_VERSION,
                                load_info={"archivo": f"dataset {name}", "filas": df.shape[0], "columnas": df.shape[1]},
                                detection=detection, diag=diag, plots=plots, plot_dir_rel="/".join(FINAL_PLOTS), notices=notices,
                                title="Diagnóstico final", intro=intro)
    path = write_text(text, ctx.run.reports_dir / "diagnostico_final.md")
    ctx.outputs.append({"tipo": "diagnostico_final", "archivo": path.name})
    for table_name, table in diag.tables.items():
        csv_path = write_report_csv(table, ctx.run.reports_dir / f"diagnostico_final_{table_name}.csv", s)
        ctx.outputs.append({"tipo": "tabla_diagnostico_final", "archivo": csv_path.name})
    ctx.tlog.add("profiling", "diagnostico_final", params={"dataset": name, "tablas": sorted(diag.tables), "graficos": len(plots)},
                 rows_affected=0, detail="Solo lectura: el dataset no se modificó.")
    logger.info("Diagnóstico final escrito sobre el dataset '%s' (%d filas × %d columnas).", name, df.shape[0], df.shape[1])


def final_diagnostics_stage(ctx: PipelineContext) -> None:
    _safe(ctx, "el diagnóstico final", _final_diagnostics)


# --------------------------------------------------------------------------------------------------------------------
def _validation_table(ctx: PipelineContext) -> pd.DataFrame:
    rows = []
    for ev in ctx.validation:
        c = ev.counts()
        rows.append({"dataset": ev.dataset, "filas": ev.n_rows, "reglas": ev.n_rules, "cumplen": len(ev.passed),
                     ERROR: c[ERROR], WARNING: c[WARNING], REVIEW: c[REVIEW]})
    return pd.DataFrame(rows)


def _value(table: pd.DataFrame, indicator: str, column: str) -> str:
    """Valor de un indicador para escribirlo en una frase (enteros sin decimales)."""
    row = table.loc[table["indicador"] == indicator, column]
    if not len(row) or pd.isna(row.iloc[0]):
        return "—"
    v = float(row.iloc[0])
    return str(int(v)) if v.is_integer() else f"{v:g}"


def _final_report(ctx: PipelineContext) -> None:
    s = ctx.settings
    assert ctx.df_raw is not None
    name, after_df = final_dataset(ctx)
    before_df = ctx.df_raw
    det_before, det_after = ensure_detection(ctx), final_detection(ctx, after_df)
    d_before = build_diagnostics(before_df, det_before, s)
    d_after = build_diagnostics(after_df, det_after, s)

    tables = {
        "comparacion_resumen": compare.summary_table(d_before, d_after, before_df, after_df),
        "comparacion_columnas": compare.columns_table(d_before, d_after, ctx.derived_columns),
        "comparacion_numericas": compare.numeric_table(d_before, d_after),
        "comparacion_categoricas": compare.categorical_table(d_before, d_after),
        "comparacion_temporales": compare.temporal_table(d_before, d_after),
        "comparacion_duplicados": compare.duplicates_table(d_before, d_after, before_df, after_df),
        "operaciones_aplicadas": compare.operations_table(ctx.tlog),
    }

    plots: list[str] = []
    notices: list[str] = []
    if s.get("reportes.graficos.activar") and name != "original":       # sin limpieza no hay nada que comparar
        plots, notices = make_comparison_plots(
            before_df, after_df, _roles(det_before), _roles(det_after), d_before, d_after,
            ctx.run.reports_dir.joinpath(*COMPARISON_PLOTS), dpi=s.get("reportes.graficos.dpi", 120),
            max_per_type=s.get("reportes.graficos.max_por_tipo", 20))
        for n in notices:
            logger.warning(n)
            ctx.warnings.append(n)
        ctx.outputs.extend({"tipo": "grafico_comparacion", "archivo": "/".join((*COMPARISON_PLOTS, p))} for p in plots)

    summary, cols = tables["comparacion_resumen"], tables["comparacion_columnas"]
    kept, new, removed = (int((cols["estado"] == k).sum()) for k in ("conservada", "nueva", "eliminada"))
    stopped = bool(ctx.validation_error)

    doc = Document(f"Reporte final — {s.get('proyecto.nombre')}")
    doc.para(f"Ejecución `{ctx.run.run_id}` · plantilla v{TEMPLATE_VERSION}")
    doc.para(f"Compara el dataset **original** (tal como se cargó) con el dataset **{name}** (el último que generó el proceso). "
             "El original **no se modificó**. Este informe muestra estadísticas (mínimos, máximos, categorías más frecuentes): "
             "si tus datos son sensibles, no lo compartas.")
    if stopped:
        doc.para("**El proceso se detuvo por la validación** (una regla con severidad ERROR no se cumplió). "
                 "Lo que sigue describe lo que se alcanzó a procesar; el dataset limpio no se entrega salvo que "
                 "pongas `validacion.exportar_si_hay_error: true`.")
    if name == "original":
        doc.para("No activaste la limpieza, así que **antes y después son iguales**.")

    doc.heading("1. Resumen: qué cambió")
    doc.bullets([
        f"Filas: {_value(summary, 'Filas', 'antes')} → {_value(summary, 'Filas', 'despues')}",
        f"Columnas: {_value(summary, 'Columnas', 'antes')} → {_value(summary, 'Columnas', 'despues')} "
        f"({kept} conservadas, {new} nuevas, {removed} eliminadas)",
        f"Celdas ausentes (todas las columnas): {_value(summary, 'Celdas ausentes (total)', 'antes')} → {_value(summary, 'Celdas ausentes (total)', 'despues')}. "
        "Las columnas nuevas (por ejemplo los indicadores de nulo) también cuentan aquí.",
        f"Celdas ausentes (solo columnas que se conservan): {_value(summary, KEPT_NULLS, 'antes')} → {_value(summary, KEPT_NULLS, 'despues')}",
        f"Filas duplicadas exactas (sin contar las columnas nuevas): {_value(summary, DUP_ROWS, 'antes')} → {_value(summary, DUP_ROWS, 'despues')}",
    ])
    doc.table(summary)

    doc.heading("2. Validación de calidad")
    if ctx.validation:
        doc.table(_validation_table(ctx))
        vs = validation_summary(ctx)
        doc.para(f"Estado de la validación: **{vs['estado']}**. El detalle regla por regla está en `informe_validacion.md` "
                 "(y `validacion_resultados.csv`).")
        if stopped:
            doc.para("Motivo del ERROR: " + ctx.validation_error.splitlines()[0])
    else:
        doc.para("No se ejecutó la validación (`validacion.activar: false`).")

    doc.heading("3. Columnas: conservadas, nuevas y eliminadas")
    doc.para("`como_se_creo` explica de dónde viene cada columna nueva. Las columnas nuevas nunca reemplazan a las originales.")
    doc.table(cols, MD_ROWS)

    for number, (key, title, note) in enumerate((
        ("comparacion_numericas", "Variables numéricas", "Solo columnas numéricas que existen antes y después con el mismo nombre. "
                                                          "`cambio` = después − antes."),
        ("comparacion_categoricas", "Variables categóricas", "`inconsistencias_formato` = escrituras distintas de una misma categoría."),
        ("comparacion_temporales", "Variables temporales", "`n_invalidas` = textos que no se pudieron interpretar como fecha."),
        ("comparacion_duplicados", "Duplicados", "Filas repetidas antes y después."),
    ), start=4):
        if tables[key].empty:
            continue
        doc.heading(f"{number}. {title}")
        doc.para(note)
        doc.table(tables[key], MD_ROWS)

    doc.heading("8. Operaciones aplicadas")
    doc.para("Resumen del registro de transformaciones (solo cantidades; el detalle por columna está en `logs/registro_transformaciones.csv`).")
    doc.table(tables["operaciones_aplicadas"], MD_ROWS)

    if plots:
        doc.heading("9. Gráficos antes y después")
        doc.para("Gris = antes · azul = después.")
        for p in plots:
            doc.image("/".join((*COMPARISON_PLOTS, p)), p)
    if ctx.warnings or notices:
        doc.heading("10. Advertencias de esta ejecución")
        doc.bullets(list(ctx.warnings))

    existing = [(f, what) for f, what in (
        ("diagnostico_inicial.md", "cómo llegaron los datos"), ("diagnostico_final.md", "cómo quedaron"),
        ("informe_validacion.md", "reglas de calidad"), ("informe_numerico.md", "lo que se hizo con las numéricas"),
        ("informe_categorico.md", "lo que se hizo con las categóricas"), ("informe_temporal.md", "lo que se hizo con las fechas"),
    ) if (ctx.run.reports_dir / f).exists()]
    doc.heading("Dónde está cada cosa")
    doc.bullets([f"`{f}`: {what}" for f, what in existing] + ["`../resumen_ejecucion.json`: estado, advertencias y archivos generados"])
    doc.para("**Aviso sobre fuga de datos (*data leakage*)**: todas las estadísticas de este informe se calcularon con **todas** las "
             "filas. Si vas a entrenar un modelo, separa entrenamiento y prueba **antes** de calcular medias, escalados o categorías (la plantilla de modelos los calcula), "
             "y calcúlalos solo con entrenamiento. Esta plantilla no entrena modelos.")

    for key, table in tables.items():
        if table.empty:
            continue
        path = write_report_csv(table, ctx.run.reports_dir / f"{key}.csv", s)
        ctx.outputs.append({"tipo": "reporte_final", "archivo": path.name})
    md = write_text(to_markdown(doc), ctx.run.reports_dir / "reporte_final.md")
    ctx.outputs.append({"tipo": "reporte_final", "archivo": md.name})
    if s.get("reportes.html.activar"):
        html_path = write_text(to_html(doc, ctx.run.reports_dir), ctx.run.reports_dir / "reporte_final.html")
        ctx.outputs.append({"tipo": "reporte_final_html", "archivo": html_path.name})
    ctx.tlog.add("reporting", "reporte_final", params={"dataset_final": name, "graficos": len(plots), "html": bool(s.get("reportes.html.activar"))},
                 rows_affected=0, detail="Solo lectura: compara el original con el dataset final.")
    logger.info("Reporte final escrito (%d gráfico(s) antes/después).", len(plots))


def final_report_step(ctx: PipelineContext) -> None:
    if ctx.settings.get("exportacion.generar.reporte_final", False):
        _safe(ctx, "el reporte final", _final_report)

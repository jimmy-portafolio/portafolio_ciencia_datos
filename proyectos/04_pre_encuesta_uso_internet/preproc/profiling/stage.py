"""Etapa del pipeline: diagnóstico inicial (tablas, reporte Markdown y gráficos).

Solo lee ``ctx.df``: no lo modifica.
"""

from __future__ import annotations

import logging

import pandas as pd

from preproc import TEMPLATE_VERSION
from preproc.core.context import PipelineContext
from preproc.detection.roles import UNCLASSIFIED, manual_roles
from preproc.profiling.diagnostics import build_diagnostics
from preproc.profiling.plots import make_initial_plots
from preproc.profiling.report_io import write_report_csv, write_text
from preproc.profiling.report_md import build_initial_report

logger = logging.getLogger(__name__)

PLOTS_SUBDIR = ("graficos", "inicial")


def ensure_detection(ctx: PipelineContext) -> pd.DataFrame:
    """Tabla de detección de tipos del dataset cargado. Si la detección automática está apagada, se describe con los roles manuales."""
    assert ctx.df_raw is not None
    if ctx.detection is None:
        s = ctx.settings
        ctx.detection = pd.DataFrame({
            "columna": list(ctx.df_raw.columns),
            "rol": [ctx.column_roles.get(c, UNCLASSIFIED) for c in ctx.df_raw.columns],
            "origen": ["manual" if c in manual_roles(s) else "sin_detectar" for c in ctx.df_raw.columns],
            "subtipo": "", "criterio": "detección automática apagada (deteccion.activar: false)",
            "formato_fecha": "", "observacion": "",
        })
    return ctx.detection


def initial_diagnostics_stage(ctx: PipelineContext) -> None:
    assert ctx.df is not None
    s = ctx.settings
    ensure_detection(ctx)
    diag = build_diagnostics(ctx.df, ctx.detection, s)
    ctx.diagnostics = diag.tables

    plots: list[str] = []
    notices: list[str] = []
    if s.get("reportes.graficos.activar"):
        plot_dir = ctx.run.reports_dir.joinpath(*PLOTS_SUBDIR)
        plots, notices = make_initial_plots(
            ctx.df, ctx.column_roles, diag, plot_dir,
            dpi=s.get("reportes.graficos.dpi", 120), max_per_type=s.get("reportes.graficos.max_por_tipo", 20),
        )
        for n in notices:
            logger.warning(n)
            ctx.warnings.append(n)
        ctx.outputs.extend({"tipo": "grafico_inicial", "archivo": "/".join((*PLOTS_SUBDIR, p))} for p in plots)
        logger.info("Gráficos iniciales generados: %d", len(plots))

    if s.get("exportacion.generar.reporte_inicial"):
        text = build_initial_report(
            project=s.get("proyecto.nombre"), run_id=ctx.run.run_id, version=TEMPLATE_VERSION,
            load_info=ctx.load_info, detection=ctx.detection, diag=diag,
            plots=plots, plot_dir_rel="/".join(PLOTS_SUBDIR), notices=notices,
        )
        path = write_text(text, ctx.run.reports_dir / "diagnostico_inicial.md")
        ctx.outputs.append({"tipo": "reporte_inicial", "archivo": path.name})
        for name, table in diag.tables.items():
            csv_path = write_report_csv(table, ctx.run.reports_dir / f"diagnostico_inicial_{name}.csv", s)
            ctx.outputs.append({"tipo": "tabla_diagnostico_inicial", "archivo": csv_path.name})

    ctx.tlog.add(
        "profiling", "diagnostico_inicial", params={"tablas": sorted(diag.tables), "graficos": len(plots)},
        rows_affected=0, detail="Solo lectura: el dataset no se modificó.",
    )
    for finding in diag.findings:
        logger.info("Hallazgo: %s", finding)

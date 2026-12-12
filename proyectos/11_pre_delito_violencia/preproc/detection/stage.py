"""Etapa del pipeline: detección de tipos de variables.

Solo CLASIFICA columnas y guarda el resultado en ``ctx.column_roles`` y
``ctx.detection``. No modifica ``ctx.df``.
"""

from __future__ import annotations

import logging
from collections import Counter

from preproc.core.context import PipelineContext
from preproc.detection import roles as R
from preproc.detection.type_detector import detect_types
from preproc.profiling.report_io import write_report_csv

logger = logging.getLogger(__name__)


def detect_types_stage(ctx: PipelineContext) -> None:
    assert ctx.df is not None
    report = detect_types(ctx.df, ctx.settings, extra_text=set(ctx.load_info.get("leidas_como_texto_automatico", []) or []))
    ctx.detection = report
    ctx.column_roles.update(dict(zip(report["columna"], report["rol"])))

    for row in report.itertuples(index=False):
        # Solo se registran nombres, roles y criterios: nunca valores de las filas.
        ctx.tlog.add(
            "detection", "detectar_tipo", column=row.columna,
            params={"rol": row.rol, "origen": row.origen, "subtipo": row.subtipo},
            rows_affected=0, detail=row.criterio,
        )

    counts = Counter(report["rol"])
    resumen = ", ".join(f"{role}: {counts[role]}" for role in R.ALL_ROLES if counts.get(role))
    logger.info("Detección de tipos: %d columnas -> %s", len(report), resumen)

    to_review = report.loc[report["rol"] == R.MANUAL_REVIEW, "columna"].tolist()
    if to_review:
        msg = (
            "Columnas en 'revision_manual' (la plantilla no está segura de su tipo): "
            + ", ".join(map(str, to_review))
            + ". Decide su tipo y escríbelas en la lista que corresponda de 'variables' del settings.yaml."
        )
        logger.warning(msg)
        ctx.warnings.append(msg)

    overridden = report[(report["origen"] == "manual") & (report["rol"] != report["sugerencia_automatica"])]
    if len(overridden):
        logger.info(
            "%d columna(s) con rol manual distinto de la sugerencia automática (se respeta lo manual): %s",
            len(overridden), ", ".join(map(str, overridden["columna"])),
        )

    if ctx.settings.get("exportacion.generar.reporte_deteccion"):
        path = write_report_csv(report, ctx.run.reports_dir / "deteccion_de_tipos.csv", ctx.settings)
        ctx.outputs.append({"tipo": "reporte_deteccion", "archivo": path.name})

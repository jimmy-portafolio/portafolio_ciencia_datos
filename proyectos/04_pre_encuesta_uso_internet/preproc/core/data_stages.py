"""Etapa de limpieza de datos (numérico + categórico + fechas + calidad).

Desde la versión 2.0.0 esta plantilla SOLO limpia. No codifica, no escala y no crea variables derivadas: eso lo hace la
plantilla de modelos, según lo que necesite cada algoritmo.

Orden FIJO dentro de la limpieza (el orden del YAML no lo cambia):

    1) categorías (espacios, mapa, mayúsculas, nulos, raras)
    2) fechas (texto→fecha con formato explícito, rango, zona horaria, claves repetidas)
    3) duplicados (después de unificar etiquetas, para que "la paz" y "La Paz" cuenten como iguales)
    4) numérico (texto→número, infinitos, atípicos, imputación)

Antes de cambiar nada se valida TODO lo configurado; si algo no cuadra con los datos, la ejecución se detiene
con un mensaje que lista todos los problemas.
"""

from __future__ import annotations

import logging

from preproc.categorical.stage import categorical_cleaning_step, duplicates_step, validate_categorical_cleaning
from preproc.core.context import PipelineContext
from preproc.numeric.common import NumericConfigError
from preproc.numeric.stage import NUMERIC_CLEANING_STEPS, numeric_cleaning_step, validate_cleaning
from preproc.profiling.report_io import write_report_csv
from preproc.temporal.stage import dates_cleaning_step, validate_dates_cleaning
from preproc.utils.errors import PreprocError

logger = logging.getLogger(__name__)

CLEANING_STEPS = NUMERIC_CLEANING_STEPS + ("duplicados", "categorias", "fechas")


def _warn(ctx: PipelineContext, message: str) -> None:
    logger.warning(message)
    ctx.warnings.append(message)


def warn_ignored_substeps(ctx: PipelineContext) -> None:
    """Avisa si hay pasos de limpieza encendidos pero el interruptor general ``limpieza.activar`` está apagado."""
    if ctx.settings.get("limpieza.activar", False):
        return
    on = [f"limpieza.{s}" for s in CLEANING_STEPS if ctx.settings.get(f"limpieza.{s}.activar", False)]
    if on:
        _warn(ctx, f"{', '.join(on)} está(n) en true, pero limpieza.activar es false, así que no se aplicó(aron). "
                   "Pon limpieza.activar: true para ejecutar la etapa.")


def _raise_all(problems: list[str]) -> None:
    if problems:
        raise PreprocError("\n".join(problems))


def _flush_deleted_rows(ctx: PipelineContext) -> None:
    """Escribe ``filas_eliminadas.csv`` (una sola vez por ejecución) con todas las filas borradas con autorización."""
    import pandas as pd

    if not ctx.deleted_rows:
        return
    table = pd.concat(ctx.deleted_rows, ignore_index=True).sort_values("fila_original", kind="stable")
    path = write_report_csv(table, ctx.run.reports_dir / "filas_eliminadas.csv", ctx.settings)
    ctx.outputs.append({"tipo": "filas_eliminadas", "archivo": path.name})
    ctx.deleted_rows = []


def cleaning_stage(ctx: PipelineContext) -> None:
    assert ctx.df is not None
    start = ctx.df
    problems: list[str] = []
    try:
        validate_cleaning(ctx, start)
    except NumericConfigError as exc:
        problems.append(str(exc))
    problems += validate_categorical_cleaning(ctx, start)
    problems += validate_dates_cleaning(ctx, start)
    _raise_all(problems)

    categorical_cleaning_step(ctx)
    dates_cleaning_step(ctx)
    duplicates_step(ctx)
    numeric_cleaning_step(ctx)
    _flush_deleted_rows(ctx)
    ctx.df_clean = ctx.df.copy()

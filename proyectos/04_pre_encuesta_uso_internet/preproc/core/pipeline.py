"""Orquestador: ejecuta las etapas en orden.

Flujo (versión 2.0.0, solo limpieza): carga -> detección de tipos -> diagnóstico inicial -> validación previa -> limpieza
-> validación final -> diagnóstico final. Después se escriben los informes, el reporte final antes/después y se exportan los
datasets. Cada etapa se enciende en el ``settings.yaml``. Si pides una etapa que no tiene código (``func=None``), la plantilla
NO la ignora en silencio: avisa con una advertencia.
"""

from __future__ import annotations

import logging
import time
import traceback
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from preproc import TEMPLATE_VERSION
from preproc.config.loader import Settings, load_settings
from preproc.core.context import PipelineContext
from preproc.core.logging_setup import setup_logging, shutdown_logging
from preproc.detection.roles import UNCLASSIFIED, manual_roles
from preproc.detection.stage import detect_types_stage
from preproc.io.readers import load_dataset
from preproc.io.run_manager import (
    RunInfo,
    create_run,
    ensure_output_is_safe,
    write_config_used,
    write_summary,
)
from preproc.io.writers import export_dataframe
from preproc.core.report_sections import write_all_reports
from preproc.core.data_stages import cleaning_stage, warn_ignored_substeps
from preproc.profiling.stage import initial_diagnostics_stage
from preproc.reporting.stage import final_diagnostics_stage, final_report_step
from preproc.utils.errors import PreprocError
from preproc.validation.outcomes import ValidationError
from preproc.validation.stage import validation_final_stage, validation_pre_stage, validation_summary

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Stage:
    name: str
    switch: str  # clave del YAML que enciende la etapa
    func: Callable[[PipelineContext], None] | None  # None = todavía no implementada


# Orden oficial del flujo (ver docs/02_arquitectura_y_hoja_de_ruta.md, sección 4).
STAGES: tuple[Stage, ...] = (
    Stage("detección de tipos de variables (Fase 3)", "deteccion.activar", detect_types_stage),
    Stage("diagnóstico inicial (Fase 3)", "reportes.diagnostico_inicial", initial_diagnostics_stage),
    Stage("validación previa (Fase 7)", "validacion.activar", validation_pre_stage),
    Stage("limpieza: categorías, fechas, duplicados y numéricas (Fases 4-6)", "limpieza.activar", cleaning_stage),
    Stage("validación final (Fase 7)", "validacion.activar", validation_final_stage),
    Stage("diagnóstico final (Fase 8)", "reportes.diagnostico_final", final_diagnostics_stage),
)


@dataclass(frozen=True)
class RunResult:
    status: str  # "OK" o "ERROR"
    exit_code: int  # 0 = bien, 1 = error esperado (config/datos), 2 = error inesperado
    run_dir: Path | None
    message: str


def _run_stages(ctx: PipelineContext) -> list[str]:
    """Ejecuta las etapas encendidas. Devuelve las que se pidieron pero aún no existen."""
    pending: list[str] = []
    for stage in STAGES:
        if not ctx.settings.get(stage.switch, False):
            continue
        if stage.func is None:
            msg = (
                f"Pediste '{stage.switch}: true' ({stage.name}), pero esa etapa aún no está disponible "
                f"en la versión {TEMPLATE_VERSION}. No se aplicó ninguna operación de ese tipo."
            )
            logger.warning(msg)
            ctx.warnings.append(msg)
            pending.append(stage.switch)
            continue
        logger.info("Etapa: %s", stage.name)
        stage.func(ctx)
    return pending


def _split_marks(ctx: PipelineContext, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Separa del dataset limpio las columnas que CREÓ la plantilla (marcas 0/1: ``es_duplicado``, ``<col>__era_nulo``…).

    Según ``exportacion.marcas_de_limpieza``:
    - ``archivo_aparte`` (por defecto): el dataset limpio queda solo con las columnas originales y las marcas van a
      ``marcas_de_limpieza`` (con ``fila_original`` y los identificadores, para poder cruzarlas).
    - ``dentro_del_dataset``: todo en un solo archivo (comportamiento anterior).
    - ``no_guardar``: las marcas no se guardan (siguen contadas en los reportes).
    """
    mode = ctx.settings.get("exportacion.marcas_de_limpieza", "archivo_aparte")
    assert ctx.df_raw is not None
    raw_cols = set(ctx.df_raw.columns)
    flag_cols = [c for c in frame.columns if c not in raw_cols]
    if mode == "dentro_del_dataset" or not flag_cols:
        return frame, None
    clean = frame.drop(columns=flag_cols)
    if mode == "no_guardar":
        return clean, None
    ids = [c for c in ctx.settings.get("dataset.identificadores", []) or [] if c in frame.columns]
    marks = frame[ids + flag_cols].copy()
    if pd.api.types.is_integer_dtype(frame.index):
        marks.insert(0, "fila_original", (frame.index.to_numpy() + 1).astype("int64"))
    return clean, marks.reset_index(drop=True)


def _export_outputs(ctx: PipelineContext) -> None:
    gen = ctx.settings.get("exportacion.generar", {})
    assert ctx.df is not None and ctx.df_raw is not None
    formats = ctx.settings.get("exportacion.formatos")

    # El dataset sin cambios es SIEMPRE el original cargado (df_raw), aunque las etapas hayan modificado df.
    exports = (
        ("dataset_sin_cambios", ctx.df_raw, "Copia del dataset cargado, sin cambios.", None),
        ("dataset_limpio", ctx.df_clean, "Dataset después de la limpieza.", "limpieza.activar"),
    )
    stopped = bool(ctx.validation_error)           # una regla ERROR detuvo el proceso: solo se entrega lo que el usuario pidió explícitamente
    keep_on_error = bool(ctx.settings.get("validacion.exportar_si_hay_error", False))
    for key, frame, detail, switch in exports:
        if not gen.get(key):
            continue
        if stopped and key != "dataset_sin_cambios" and not (keep_on_error and frame is not None):
            continue
        if frame is None:
            msg = (f"exportacion.generar.{key} está en true, pero {switch} está en false, así que ese dataset no se generó. "
                   f"Pon {switch}: true si lo quieres.")
            logger.warning(msg)
            ctx.warnings.append(msg)
            continue
        marks = None
        if key == "dataset_limpio":
            frame, marks = _split_marks(ctx, frame)
        results = export_dataframe(frame, ctx.run.data_dir, key, ctx.settings)
        ctx.outputs.extend({"tipo": key, **r} for r in results)
        ctx.tlog.add("core.pipeline", f"exportar_{key}", params={"formatos": formats, "columnas": int(frame.shape[1])},
                     rows_affected=int(frame.shape[0]), detail=detail)
        if marks is not None:
            results = export_dataframe(marks, ctx.run.data_dir, "marcas_de_limpieza", ctx.settings)
            ctx.outputs.extend({"tipo": "marcas_de_limpieza", **r} for r in results)
            ctx.tlog.add("core.pipeline", "exportar_marcas_de_limpieza",
                         params={"formatos": formats, "columnas": int(marks.shape[1])}, rows_affected=int(marks.shape[0]),
                         detail="Marcas 0/1 de la limpieza (fuera del dataset limpio).")

    # Los reportes de la Fase 3 dependen de que su etapa esté encendida: si no, se avisa (no se ignora en silencio).
    for key, switch in (("reporte_inicial", "reportes.diagnostico_inicial"), ("reporte_deteccion", "deteccion.activar")):
        if gen.get(key) and not ctx.settings.get(switch, False):
            msg = (f"exportacion.generar.{key} está en true, pero {switch} está en false, así que ese reporte no se generó. "
                   f"Pon {switch}: true si lo quieres.")
            logger.warning(msg)
            ctx.warnings.append(msg)

    if gen.get("registro_transformaciones"):
        csv_path = ctx.run.logs_dir / "registro_transformaciones.csv"
        json_path = ctx.run.logs_dir / "registro_transformaciones.json"
        ctx.tlog.save_csv(csv_path)
        ctx.tlog.save_json(json_path)
        ctx.outputs.append({"tipo": "registro_transformaciones", "archivo": csv_path.name})
        ctx.outputs.append({"tipo": "registro_transformaciones", "archivo": json_path.name})


def run_pipeline(config_path: str | Path, base_dir: Path | None = None) -> RunResult:
    """Ejecuta la plantilla completa con el ``settings.yaml`` indicado."""
    started = time.perf_counter()

    # 1) Configuración. Si falla, todavía no existe carpeta de ejecución: se informa por consola.
    try:
        settings: Settings = load_settings(config_path, base_dir=base_dir)
    except PreprocError as exc:
        print(f"ERROR de configuración:\n{exc}")
        return RunResult("ERROR", 1, None, str(exc))

    # 2) Carpeta de ejecución nueva + logging.
    try:
        dataset_path = settings.resolve_dataset_path()
        output_root = settings.resolve_path(settings.get("proyecto.directorio_salida"))
        ensure_output_is_safe(output_root, dataset_path)
        run: RunInfo = create_run(output_root, settings.get("reportes.carpeta", "reportes"))
    except PreprocError as exc:
        print(f"ERROR de configuración:\n{exc}")
        return RunResult("ERROR", 1, None, str(exc))

    log_file = run.logs_dir / "ejecucion.log" if settings.get("exportacion.generar.log_ejecucion") else None
    setup_logging(settings.get("logging.nivel", "INFO"), log_file, settings.get("logging.consola", True))

    ctx = PipelineContext(settings=settings, run=run)
    summary: dict = {
        "proyecto": settings.get("proyecto.nombre"),
        "version_plantilla": TEMPLATE_VERSION,
        "ejecucion": run.run_id,
        "inicio": run.started_at.astimezone().isoformat(timespec="seconds"),
        "configuracion": Path(settings.config_path).name,
        "estado": "EN_CURSO",
    }
    status, exit_code, message = "ERROR", 2, ""
    try:
        logger.info("=== Inicio: proyecto '%s' | plantilla v%s | ejecución %s ===",
                    settings.get("proyecto.nombre"), TEMPLATE_VERSION, run.run_id)
        configured_version = settings.get("proyecto.version_plantilla")
        if configured_version != TEMPLATE_VERSION:
            logger.info("Nota: el settings.yaml indica la versión %s y la plantilla es la %s.",
                        configured_version, TEMPLATE_VERSION)
        if settings.get("exportacion.generar.configuracion_usada"):
            write_config_used(run, settings.raw)

        # 3) Carga.
        loaded = load_dataset(settings, ctx.tlog)
        ctx.df_raw = loaded.df
        ctx.df = loaded.df.copy()
        ctx.load_info = loaded.info
        # Roles que escribiste a mano: valen desde el inicio. El resto queda "sin_clasificar" hasta la detección.
        manual = manual_roles(settings)
        ctx.column_roles = {c: manual.get(c, UNCLASSIFIED) for c in ctx.df.columns}
        ctx.warnings.extend(loaded.warnings)
        summary["dataset"] = loaded.info
        summary["filas_iniciales"] = int(ctx.df.shape[0])
        summary["columnas_iniciales"] = int(ctx.df.shape[1])

        # 4) Etapas (en el orden de STAGES) + informes y 5) exportación.
        stopped_by: ValidationError | None = None
        try:
            pending = _run_stages(ctx)
        except ValidationError as exc:           # ERROR de validación: primero se guardan los informes y el original, luego se detiene
            stopped_by, pending = exc, []
        warn_ignored_substeps(ctx)
        write_all_reports(ctx)
        final_report_step(ctx)                  # compara el original con el dataset final (si lo pediste)
        _export_outputs(ctx)
        if stopped_by is not None:
            raise stopped_by

        summary["filas_finales"] = int(ctx.df.shape[0])
        summary["columnas_finales"] = int(ctx.df.shape[1])
        summary["etapas_pedidas_no_disponibles"] = pending
        summary["tipos_de_columnas"] = dict(Counter(ctx.column_roles.values()))
        summary["columnas_nuevas"] = dict(ctx.derived_columns)
        status, exit_code, message = "OK", 0, "Proceso terminado correctamente."
        logger.info("=== Fin: estado OK | filas %d -> %d | %d advertencia(s) ===",
                    summary["filas_iniciales"], summary["filas_finales"], len(ctx.warnings))
    except PreprocError as exc:
        status, exit_code, message = "ERROR", 1, str(exc)
        logger.error("El procesamiento se detuvo: %s", exc)
    except Exception as exc:  # error inesperado del programa: se guarda el detalle técnico en el log
        status, exit_code, message = "ERROR", 2, f"Error inesperado: {type(exc).__name__}: {exc}"
        logger.error("Error inesperado:\n%s", traceback.format_exc())
    finally:
        summary["estado"] = status
        summary["fin"] = datetime.now().astimezone().isoformat(timespec="seconds")
        summary["duracion_segundos"] = round(time.perf_counter() - started, 2)
        if ctx.validation:
            summary["validacion"] = validation_summary(ctx)
        summary["advertencias"] = ctx.warnings
        summary["archivos_generados"] = ctx.outputs
        summary["mensaje"] = message
        try:
            write_summary(run, summary)
        finally:
            shutdown_logging()

    if status == "ERROR":
        print(f"\nERROR: {message}\nRevisa el detalle en: {run.logs_dir}")
    return RunResult(status, exit_code, run.root, message)

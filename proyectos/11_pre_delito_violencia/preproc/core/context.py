"""Objeto que viaja de una etapa a otra del pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from preproc.config.loader import Settings
from preproc.core.transform_log import TransformLog
from preproc.io.run_manager import RunInfo


@dataclass
class PipelineContext:
    """Todo lo que una etapa necesita saber y puede modificar.

    - ``df_raw``: el dataset tal como se cargó (no se modifica nunca).
    - ``df``: el dataset de trabajo (cambia a medida que avanzan las etapas).
    - ``df_clean``: copia del dataset al terminar la limpieza (se exporta como ``dataset_limpio``).
    - ``column_roles``: clasificación de columnas (los roles manuales se cargan al inicio; la detección completa el resto).
    """

    settings: Settings
    run: RunInfo
    tlog: TransformLog = field(default_factory=TransformLog)
    df_raw: pd.DataFrame | None = None
    df: pd.DataFrame | None = None
    df_clean: pd.DataFrame | None = None
    column_roles: dict[str, str] = field(default_factory=dict)
    derived_columns: dict[str, str] = field(default_factory=dict)  # columna nueva -> cómo se creó
    report_sections: list[Any] = field(default_factory=list)  # tablas de los informes numérico y categórico (Fases 4-5)
    deleted_rows: list[Any] = field(default_factory=list)  # filas eliminadas con autorización (fila_original, motivo)
    detection: pd.DataFrame | None = None  # tabla de detección de tipos (Fase 3)
    diagnostics: dict[str, pd.DataFrame] = field(default_factory=dict)  # tablas del diagnóstico inicial
    final_diagnostics: dict[str, pd.DataFrame] = field(default_factory=dict)  # tablas del diagnóstico final (Fase 8)
    validation: list[Any] = field(default_factory=list)  # resultados de la validación (Fase 7): una Evaluation por dataset
    validation_error: str = ""  # mensaje si una regla ERROR detuvo el proceso (los informes parciales aún se escriben)
    load_info: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    outputs: list[dict[str, Any]] = field(default_factory=list)

"""Carpeta de cada ejecución (versionado de resultados).

Cada vez que ejecutas la plantilla se crea una carpeta NUEVA:

    salidas/ejecucion_20261117_180000/
        datos/  reportes/  logs/  configuracion_usada.yaml  resumen_ejecucion.json

Nunca se reutiliza ni se sobrescribe una carpeta anterior.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from preproc.utils.errors import ConfigError, PreprocError


@dataclass(frozen=True)
class RunInfo:
    run_id: str
    root: Path
    data_dir: Path
    reports_dir: Path
    logs_dir: Path
    started_at: datetime


def create_run(output_root: Path, reports_folder: str = "reportes", now: datetime | None = None) -> RunInfo:
    """Crea la carpeta de una ejecución nueva (con sufijo _02, _03… si ya existiera)."""
    started = now or datetime.now()
    stamp = started.strftime("%Y%m%d_%H%M%S")
    output_root.mkdir(parents=True, exist_ok=True)

    for attempt in range(1, 1000):
        run_id = f"ejecucion_{stamp}" if attempt == 1 else f"ejecucion_{stamp}_{attempt:02d}"
        root = output_root / run_id
        try:
            root.mkdir(exist_ok=False)  # exist_ok=False: si ya existe, falla en vez de reutilizar
        except FileExistsError:
            continue
        data_dir = root / "datos"
        reports_dir = root / reports_folder
        logs_dir = root / "logs"
        for folder in (data_dir, reports_dir, logs_dir):
            folder.mkdir()
        return RunInfo(run_id, root, data_dir, reports_dir, logs_dir, started)
    raise PreprocError(f"No se pudo crear una carpeta de ejecución nueva en {output_root}.")


def ensure_output_is_safe(output_root: Path, dataset_path: Path) -> None:
    """Evita mezclar los resultados con los datos originales.

    La carpeta de salida no puede ser la carpeta del dataset ni una carpeta que la contenga
    (por ejemplo, la raíz del proyecto). Una subcarpeta propia, como "salidas", sí es válida.
    """
    out = output_root.resolve()
    dataset_resolved = dataset_path.resolve()
    if out == dataset_resolved.parent or out in dataset_resolved.parents:
        raise ConfigError(
            "La carpeta de salida no puede ser la misma carpeta del dataset original ni una carpeta que la contenga.\n"
            f"  Salida:  {out}\n  Dataset: {dataset_path.resolve()}\n"
            "  Solución: cambia proyecto.directorio_salida a otra carpeta (por ejemplo \"salidas\")."
        )


def write_config_used(run: RunInfo, raw_config: dict[str, Any]) -> Path:
    """Guarda la configuración EFECTIVA (tu YAML + valores por defecto) de esta ejecución."""
    path = run.root / "configuracion_usada.yaml"
    header = (
        "# Configuración efectiva de esta ejecución (tu settings.yaml + valores por defecto).\n"
        "# Sirve para reproducir exactamente este resultado.\n"
    )
    body = yaml.safe_dump(raw_config, allow_unicode=True, sort_keys=False, default_flow_style=False)
    path.write_text(header + body, encoding="utf-8")
    return path


def write_summary(run: RunInfo, summary: dict[str, Any]) -> Path:
    path = run.root / "resumen_ejecucion.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return path

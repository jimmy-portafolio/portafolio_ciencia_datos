"""Herramientas para que una ejecución se pueda reproducir y auditar.

Incluye:
- Identificador único de ejecución (`ejecucion_AAAAMMDD_HHMMSS`).
- Semilla aleatoria global.
- Hash SHA-256 del archivo de entrada (prueba de que no cambió).
- Versiones de Python y de las bibliotecas usadas.
"""

from __future__ import annotations

import hashlib
import platform
import random
import sys
from datetime import datetime
from importlib import metadata
from pathlib import Path

import numpy as np

# Bibliotecas cuya versión queremos dejar registrada en cada ejecución.
TRACKED_LIBRARIES = (
    "numpy", "pandas", "scipy", "scikit-learn", "PyYAML", "joblib", "pyarrow", "openpyxl",
    "matplotlib", "seaborn", "plotly", "kmodes", "umap-learn", "pytest",
)


def make_run_id(now: datetime | None = None) -> str:
    """Devuelve un identificador como ``ejecucion_20261118_210000``."""
    return (now or datetime.now()).strftime("ejecucion_%Y%m%d_%H%M%S")


def create_unique_run_dir(base_dir: Path, now: datetime | None = None) -> tuple[str, Path]:
    """Crea la carpeta de la ejecución SIN sobrescribir una existente.

    Si ya existe una carpeta con el mismo nombre (dos ejecuciones en el mismo
    segundo) se añade un sufijo ``_2``, ``_3``... Nunca se reutiliza ni se borra
    una carpeta anterior.
    """
    base_dir.mkdir(parents=True, exist_ok=True)
    run_id = make_run_id(now)
    candidate, counter = run_id, 1
    while True:
        run_dir = base_dir / candidate
        try:
            run_dir.mkdir(parents=False, exist_ok=False)  # exist_ok=False => falla si ya existe
            return candidate, run_dir
        except FileExistsError:
            counter += 1
            candidate = f"{run_id}_{counter}"


def set_global_seed(seed: int) -> None:
    """Fija las semillas de `random` y `numpy` para resultados repetibles."""
    random.seed(seed)
    np.random.seed(seed)


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Hash SHA-256 de un archivo (lectura por bloques, sirve para archivos grandes)."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def get_library_versions() -> dict[str, str]:
    """Versiones instaladas de las bibliotecas rastreadas ('no instalada' si faltan)."""
    versions: dict[str, str] = {}
    for lib in TRACKED_LIBRARIES:
        try:
            versions[lib] = metadata.version(lib)
        except metadata.PackageNotFoundError:
            versions[lib] = "no instalada"
    return versions


def get_environment_info() -> dict[str, str]:
    """Datos del entorno: Python, sistema operativo y versiones de bibliotecas."""
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        **{f"lib.{k}": v for k, v in get_library_versions().items()},
    }

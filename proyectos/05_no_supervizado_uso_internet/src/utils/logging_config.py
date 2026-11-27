"""Configuración del registro (logging) de la plantilla.

Regla de privacidad
-------------------
Los logs solo pueden contener recuentos, nombres de columnas, parámetros y
metadatos. NUNCA valores de los registros (nombres de personas, sueldos, etc.).
Quien escriba mensajes de log en otros módulos debe respetar esta regla.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

LOGGER_NAME = "unsupervised_ml_template"


def setup_logging(log_dir: Path, run_id: str, level: str = "INFO") -> logging.Logger:
    """Crea un logger que escribe en consola y en `logs/<run_id>.log`.

    El archivo se abre en modo "x"-equivalente (cada ejecución tiene su propio
    nombre), por lo que no se sobrescriben logs anteriores.
    """
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Quitar manejadores de ejecuciones anteriores en el mismo proceso (útil en pruebas).
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)

    formatter = logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", "%Y-%m-%d %H:%M:%S")

    file_handler = logging.FileHandler(log_dir / f"{run_id}.log", mode="a", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    logger.addHandler(console)

    logger.propagate = False
    return logger


def get_logger() -> logging.Logger:
    """Devuelve el logger de la plantilla (sin configurarlo)."""
    return logging.getLogger(LOGGER_NAME)

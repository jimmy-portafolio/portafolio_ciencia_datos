"""Configuración centralizada de logging.

Todos los módulos del proyecto usan ``logging.getLogger(__name__)``. Como sus
nombres empiezan por ``src.``, basta con configurar el logger ``src`` una sola
vez (en ``main.py``) para controlar consola y archivo de log.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

LOGGER_NAME = "src"
VALID_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def shutdown_logger() -> None:
    """Cierra y elimina los handlers del logger del proyecto.

    En Windows un archivo de log abierto impide borrar o mover el archivo, por
    eso los handlers se cierran explícitamente.
    """
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


def setup_logger(level: str = "INFO", log_file: Path | None = None) -> logging.Logger:
    """Configura el logger del proyecto (consola y, opcionalmente, archivo).

    Args:
        level: Nivel de logging (DEBUG, INFO, WARNING, ERROR o CRITICAL).
        log_file: Ruta del archivo de log. Si es ``None`` solo se registra en consola.

    Returns:
        El logger configurado.

    Raises:
        ValueError: Si el nivel no es válido.
    """
    level_name = str(level).upper()
    if level_name not in VALID_LEVELS:
        raise ValueError(
            f"Nivel de logging '{level}' no válido. Niveles permitidos: {', '.join(VALID_LEVELS)}."
        )

    shutdown_logger()
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level_name)
    logger.propagate = False

    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file is not None:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, mode="a", encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger

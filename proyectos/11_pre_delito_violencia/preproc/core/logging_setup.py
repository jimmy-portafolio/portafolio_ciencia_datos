"""Configuración del registro (logging) de la plantilla.

Reglas de privacidad: los mensajes de log solo deben contener CANTIDADES,
NOMBRES DE COLUMNAS y PARÁMETROS; nunca valores de filas individuales
(nombres de personas, documentos, etc.).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

LOGGER_NAME = "preproc"
_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(level: str = "INFO", log_file: Path | None = None, console: bool = True) -> logging.Logger:
    """Prepara el logger principal ``preproc``.

    - Escribe en consola y/o en un archivo UTF-8.
    - Quita manejadores anteriores (así se puede ejecutar varias veces sin duplicar mensajes).
    """
    shutdown_logging()
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False  # no mezclar con el logger de otras bibliotecas
    formatter = logging.Formatter(_FORMAT, _DATE_FORMAT)

    if console:
        _make_console_safe()
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    if log_file is not None:
        file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    return logger


def shutdown_logging() -> None:
    """Cierra los archivos de log. En Windows, un archivo abierto no se puede borrar ni mover."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        finally:
            logger.removeHandler(handler)


def _make_console_safe() -> None:
    """Evita que la consola de Windows falle con caracteres que no puede mostrar."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        try:
            reconfigure(errors="replace")
        except (ValueError, OSError):  # algunas consolas/entornos no lo permiten
            pass

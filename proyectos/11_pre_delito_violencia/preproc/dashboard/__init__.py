"""Dashboard interactivo (opcional) para explorar el resultado de UNA ejecución de la plantilla.

Es un visor: **solo lee** lo que la plantilla ya generó (``resumen_ejecucion.json``, ``reportes\\*.csv``,
``datos\\*.csv``, ``logs\\*``). No modifica datos ni vuelve a limpiar nada. Como no usa nombres de columnas
fijos, sirve para cualquier dataset que hayas procesado con la plantilla.

Cómo abrirlo (con el entorno activado)::

    python -m preproc.dashboard

Necesita las bibliotecas opcionales de ``requirements-dashboard.txt`` (streamlit y plotly).
"""

from __future__ import annotations

__all__ = ["RunData", "discover_runs", "load_run"]

from .data import RunData, discover_runs, load_run

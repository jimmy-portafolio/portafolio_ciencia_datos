"""Errores de la preparación interna de datos.

Los mensajes de estos errores NUNCA incluyen valores de los registros.
"""


class PreparationError(Exception):
    """Los datos no se pueden preparar para el algoritmo (el algoritmo afectado se detiene)."""

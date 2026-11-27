"""Errores propios de la plantilla.

Todos heredan de ``PreprocError``. Así el programa principal puede distinguir
entre un problema "esperado" (por ejemplo, falta una columna) y un fallo
inesperado del código, y mostrar mensajes claros en español en el primer caso.
"""

from __future__ import annotations


class PreprocError(Exception):
    """Error base de la plantilla."""


class ConfigError(PreprocError):
    """El archivo de configuración (YAML) tiene problemas.

    Guarda TODOS los problemas encontrados, no solo el primero, para que se
    puedan corregir de una sola vez.
    """

    def __init__(self, problems: list[str] | str):
        if isinstance(problems, str):
            problems = [problems]
        self.problems = list(problems)
        super().__init__(self._format())

    def _format(self) -> str:
        if len(self.problems) == 1:
            return self.problems[0]
        lines = [f"Se encontraron {len(self.problems)} problemas en la configuración:"]
        lines += [f"  {i}. {p}" for i, p in enumerate(self.problems, start=1)]
        return "\n".join(lines)


class DataLoadError(PreprocError):
    """No se pudo cargar el dataset o no cumple lo mínimo exigido."""


class ExportError(PreprocError):
    """No se pudo exportar un resultado o no pasó la verificación de relectura."""

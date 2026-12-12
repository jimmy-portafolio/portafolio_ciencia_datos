"""Lectura del ``settings.yaml``.

Pasos: leer el archivo → interpretar YAML de forma SEGURA → combinar con los
valores por defecto → validar. Si algo falla, se lanza ``ConfigError`` con un
mensaje claro.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from preproc.config.defaults import DEFAULTS, deep_merge
from preproc.config.schema import validate_settings
from preproc.utils.errors import ConfigError
from preproc.utils.helpers import normalize_path_text

# Carpeta raíz del proyecto = la que contiene la carpeta "preproc".
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """Configuración ya validada.

    ``raw`` es el diccionario final (tu YAML + valores por defecto).
    """

    raw: dict[str, Any]
    config_path: Path
    base_dir: Path

    def get(self, dotted: str, default: Any = None) -> Any:
        """Lee un valor con ruta separada por puntos: ``settings.get("dataset.csv.separador")``."""
        node: Any = self.raw
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def section(self, name: str) -> dict[str, Any]:
        value = self.raw.get(name, {})
        return value if isinstance(value, dict) else {}

    def resolve_path(self, text: str) -> Path:
        """Ruta absoluta; las relativas se miden desde la carpeta raíz del proyecto."""
        path = Path(normalize_path_text(text))
        return path if path.is_absolute() else (self.base_dir / path)

    def resolve_dataset_path(self) -> Path:
        """Ruta del dataset.

        Si ``dataset.ruta`` es solo un nombre de archivo (sin carpeta), se busca en
        ``proyecto.directorio_entrada``. Si trae carpeta o es absoluta, se usa tal cual.
        """
        text = normalize_path_text(str(self.get("dataset.ruta", "")))
        path = Path(text)
        if path.is_absolute():
            return path
        if len(path.parts) == 1:
            return self.resolve_path(self.get("proyecto.directorio_entrada")) / path
        return self.base_dir / path


_BACKSLASH_HINT = (
    "  Rutas de Windows: dentro de comillas dobles la barra invertida (\\) es un carácter especial. "
    "Escribe la ruta con barras normales, \"C:/Users/tu_usuario/Documents/ventas.csv\", "
    "o con comillas simples, 'C:\\Users\\tu_usuario\\Documents\\ventas.csv'."
)
_DRIVE_PATH_IN_DOUBLE_QUOTES = re.compile(r'"(?:[A-Za-z]:\\|\\\\[^\\"])')


def _check_windows_paths(name: str, text: str) -> None:
    """Una ruta como "C:\\datos\\nuevo.csv" entre comillas dobles se leería MAL sin avisar (\\n = salto de línea)."""
    for number, line in enumerate(text.splitlines(), 1):
        code = line.split(" #", 1)[0]
        if code.lstrip().startswith("#"):
            continue
        if _DRIVE_PATH_IN_DOUBLE_QUOTES.search(code):
            raise ConfigError(
                f"El archivo {name} (línea {number}) tiene una ruta de Windows entre comillas dobles con barras invertidas: "
                f"{code.strip()}\n{_BACKSLASH_HINT}"
            )


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigError(
            f"No se encontró el archivo de configuración: {path.name}\n"
            f"  Se buscó en: {path.parent}\n"
            "  Solución: revisa el nombre o usa --config con la ruta correcta."
        )
    if not path.is_file():
        raise ConfigError(f"La ruta de configuración no es un archivo: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")  # utf-8-sig tolera el BOM del Bloc de notas
    except UnicodeDecodeError as exc:
        raise ConfigError(
            f"El archivo {path.name} no está guardado en UTF-8 (problema cerca del byte {exc.start}).\n"
            "  Solución: ábrelo con tu editor y guárdalo como 'UTF-8'."
        ) from exc
    _check_windows_paths(path.name, text)
    try:
        data = yaml.safe_load(text)  # safe_load: nunca ejecuta código del archivo
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (línea {mark.line + 1}, columna {mark.column + 1})" if mark is not None else ""
        problem = getattr(exc, "problem", None) or str(exc)
        hint = (
            "  Pistas: usa 2 espacios (no tabuladores), escribe entre comillas los textos como \"No\" o \",\", "
            "y revisa que cada clave termine con dos puntos (:)."
        )
        if "escape" in problem:
            hint += "\n" + _BACKSLASH_HINT
        raise ConfigError(f"El archivo {path.name} tiene un error de escritura YAML{where}: {problem}\n{hint}") from exc
    if data is None:  # archivo vacío o solo comentarios
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"El archivo {path.name} debe empezar con bloques (proyecto:, dataset:, …).")
    return data


def load_settings(config_path: str | Path, base_dir: Path | None = None) -> Settings:
    """Carga, combina con los valores por defecto y valida la configuración."""
    path = Path(config_path).expanduser()
    user_cfg = _read_yaml(path)
    merged = deep_merge(DEFAULTS, user_cfg)
    validate_settings(merged)
    return Settings(raw=merged, config_path=path.resolve(), base_dir=(base_dir or PROJECT_ROOT).resolve())

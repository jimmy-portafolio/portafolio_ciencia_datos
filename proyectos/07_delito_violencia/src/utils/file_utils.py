"""Utilidades de archivos: rutas, guardado de tablas/figuras y rutas de salida."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

logger = logging.getLogger(__name__)

# Caracteres no permitidos en nombres de archivo de Windows (y espacios).
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f\s]+')


def ensure_directory(path: Path) -> Path:
    """Crea el directorio (y sus padres) si no existe y lo devuelve."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_path(path: str | Path, base_dir: Path) -> Path:
    """Convierte una ruta relativa en absoluta usando ``base_dir`` como referencia.

    Las rutas absolutas se devuelven sin cambios.
    """
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return candidate
    return (Path(base_dir) / candidate).resolve()


def safe_filename(name: str, max_length: int = 80) -> str:
    """Genera un nombre de archivo seguro para Windows a partir de un texto libre."""
    cleaned = _INVALID_FILENAME_CHARS.sub("_", str(name)).strip("._")
    cleaned = cleaned[:max_length].rstrip("._")
    return cleaned or "unnamed"


def save_dataframe_csv(
    df: pd.DataFrame, path: Path, index: bool = False, decimals: int | None = 6
) -> Path:
    """Guarda un DataFrame como CSV (UTF-8 con BOM, para que Excel abra bien los acentos).

    Args:
        df: DataFrame a guardar.
        path: Ruta de destino.
        index: Si se incluye el índice.
        decimals: Decimales a los que se redondean las columnas flotantes (``None`` = sin redondeo).
    """
    path = Path(path)
    ensure_directory(path.parent)
    to_save = df.round(decimals) if decimals is not None else df
    to_save.to_csv(path, index=index, encoding="utf-8-sig")
    logger.info("Tabla guardada: %s", path)
    return path


def save_figure(fig: Figure, path: Path, dpi: int = 120) -> Path:
    """Guarda una figura de Matplotlib y la cierra para liberar memoria."""
    path = Path(path)
    ensure_directory(path.parent)
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    logger.info("Figura guardada: %s", path)
    return path


@dataclass(frozen=True)
class OutputPaths:
    """Rutas y opciones de salida (figuras, tablas y reportes).

    Dos nombres distintos que se sanean al mismo nombre de archivo (por ejemplo ``a/b`` y
    ``a_b``) reciben archivos distintos: el segundo lleva el sufijo ``_2`` (``_3``...), de modo
    que ninguna figura o tabla se sobrescribe.
    """

    figures_dir: Path
    tables_dir: Path
    reports_dir: Path
    save_csv_tables: bool = True
    figure_dpi: int = 120
    figure_format: str = "png"
    _claimed: dict[Path, str] = field(default_factory=dict, repr=False, compare=False)

    def _unique_path(self, directory: Path, name: str, extension: str) -> Path:
        base = safe_filename(name)
        candidate, counter = directory / f"{base}.{extension}", 1
        # Windows y macOS no distinguen mayúsculas en nombres de archivo: "Monto" y "monto" chocarían.
        while self._claimed.get(Path(str(candidate).lower()), name) != name:
            counter += 1
            candidate = directory / f"{base}_{counter}.{extension}"
        self._claimed[Path(str(candidate).lower())] = name
        return candidate

    def figure_path(self, name: str) -> Path:
        """Ruta de una figura a partir de un nombre sin extensión (única por nombre)."""
        return self._unique_path(self.figures_dir, name, self.figure_format)

    def table_path(self, name: str) -> Path:
        """Ruta de una tabla CSV a partir de un nombre sin extensión (única por nombre)."""
        return self._unique_path(self.tables_dir, name, "csv")


def build_output_paths(outputs_cfg: Mapping[str, Any], base_dir: Path) -> OutputPaths:
    """Construye ``OutputPaths`` desde la sección ``outputs`` del YAML y crea los directorios."""
    paths = OutputPaths(
        figures_dir=resolve_path(outputs_cfg["figures_directory"], base_dir),
        tables_dir=resolve_path(outputs_cfg["tables_directory"], base_dir),
        reports_dir=resolve_path(outputs_cfg["reports_directory"], base_dir),
        save_csv_tables=bool(outputs_cfg.get("save_csv_tables", True)),
        figure_dpi=int(outputs_cfg.get("figure_dpi", 120)),
        figure_format=str(outputs_cfg.get("figure_format", "png")).lower().lstrip("."),
    )
    for directory in (paths.figures_dir, paths.tables_dir, paths.reports_dir):
        ensure_directory(directory)
    return paths


def persist_figure(fig: Figure, outputs: OutputPaths | None, name: str) -> Path | None:
    """Guarda la figura si hay ``outputs``; si no, solo la cierra. Devuelve la ruta o ``None``."""
    if outputs is None:
        plt.close(fig)
        return None
    return save_figure(fig, outputs.figure_path(name), dpi=outputs.figure_dpi)


def persist_table(
    df: pd.DataFrame, outputs: OutputPaths | None, name: str, index: bool = False
) -> Path | None:
    """Guarda la tabla como CSV si hay ``outputs`` y ``save_csv_tables`` está activo."""
    if outputs is None or not outputs.save_csv_tables:
        return None
    return save_dataframe_csv(df, outputs.table_path(name), index=index)

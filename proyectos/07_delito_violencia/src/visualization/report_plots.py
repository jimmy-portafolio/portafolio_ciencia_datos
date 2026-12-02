"""Utilidades de figuras para los reportes: gráficos de resumen, rutas relativas e incrustación."""

from __future__ import annotations

import base64
import logging
import os
from pathlib import Path
from typing import Mapping

from matplotlib.figure import Figure

from src.utils.file_utils import OutputPaths, persist_figure
from src.visualization.plots import plot_bar

logger = logging.getLogger(__name__)

_MIME_TYPES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
}

_TYPE_LABELS: dict[str, str] = {
    "numeric": "Numéricas",
    "categorical": "Categóricas",
    "boolean": "Booleanas",
    "datetime": "Fecha",
    "text": "Texto",
    "other": "Otras",
}


def plot_column_types(type_counts: Mapping[str, int]) -> Figure:
    """Barras con la cantidad de columnas por tipo (solo tipos con al menos una columna)."""
    present = {k: v for k, v in type_counts.items() if v > 0}
    return plot_bar(
        [_TYPE_LABELS.get(k, k) for k in present],
        list(present.values()),
        title="Columnas por tipo de dato",
        ylabel="Cantidad de columnas",
        annotate=True,
        value_format="{:.0f}",
        rotation=0,
        figsize=(6, 4),
    )


def save_column_types_figure(
    type_counts: Mapping[str, int], outputs: OutputPaths | None
) -> Path | None:
    """Genera y guarda el gráfico de tipos de columnas del resumen general."""
    return persist_figure(plot_column_types(type_counts), outputs, "overview_column_types")


def relative_figure_path(figure_path: Path, report_dir: Path) -> str:
    """Ruta de la figura relativa a la carpeta del reporte, con ``/`` (válida en Markdown)."""
    try:
        return Path(os.path.relpath(figure_path, report_dir)).as_posix()
    except ValueError:  # Windows: la figura y el reporte están en discos distintos
        return Path(figure_path).resolve().as_uri()


def image_to_data_uri(figure_path: Path) -> str:
    """Convierte una imagen en un ``data:`` URI base64 para incrustarla en el HTML."""
    path = Path(figure_path)
    mime = _MIME_TYPES.get(path.suffix.lower(), "application/octet-stream")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"

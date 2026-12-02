"""Generación del dashboard interactivo (un único HTML autónomo, sin librerías externas)."""

from __future__ import annotations

import html
import logging
import re
from pathlib import Path
from typing import Any, Mapping

import pandas as pd

from src.reporting.dashboard_data import build_dashboard_payload, dumps_payload
from src.utils.file_utils import ensure_directory

logger = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parent / "dashboard_assets"
DASHBOARD_FILE_NAME = "eda_dashboard.html"
_MARKERS = re.compile(r"__TITLE__|/\*__CSS__\*/|/\*__JS__\*/|__DATA__")


def _read_asset(name: str) -> str:
    return (ASSETS_DIR / name).read_text(encoding="utf-8")


def render_dashboard_html(payload: Mapping[str, Any]) -> str:
    """Inserta CSS, JS y datos en la plantilla HTML.

    Los datos se insertan al final para que ningún texto del dataset pueda
    confundirse con un marcador de la plantilla.
    """
    title = html.escape(str(payload["meta"]["title"]))
    replacements = {
        "__TITLE__": title,
        "/*__CSS__*/": _read_asset("dashboard.css"),
        # '</script' dentro del JS cerraría la etiqueta; el código propio no lo contiene, pero se protege igual.
        "/*__JS__*/": _read_asset("dashboard.js").replace("</script", "<\\/script"),
        "__DATA__": dumps_payload(payload),
    }
    # Una sola pasada: el texto insertado (título, datos) nunca se vuelve a interpretar como marcador.
    return _MARKERS.sub(lambda m: replacements[m.group(0)], _read_asset("dashboard.html"))


def write_dashboard(
    df: pd.DataFrame,
    cfg: Mapping[str, Any],
    results: Mapping[str, Any],
    meta: Mapping[str, Any],
    output_path: Path,
) -> Path:
    """Construye el payload y escribe el dashboard en ``output_path``."""
    payload = build_dashboard_payload(df, cfg, results, meta)
    ensure_directory(output_path.parent)
    output_path.write_text(render_dashboard_html(payload), encoding="utf-8")
    logger.info("Dashboard interactivo generado: %s (%.0f KB)", output_path, output_path.stat().st_size / 1024)
    return output_path

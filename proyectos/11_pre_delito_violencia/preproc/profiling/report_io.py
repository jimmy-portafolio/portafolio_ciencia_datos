"""Escritura de tablas de reporte (CSV y Markdown).

- CSV: mismo separador, decimal y codificación que ``exportacion.csv``
  (por defecto ``utf-8-sig``, para que Excel en Windows muestre bien las tildes).
- Markdown: tabla simple escrita a mano (sin depender de ``tabulate``).
- Nunca se sobrescribe un archivo existente.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from preproc.config.loader import Settings
from preproc.utils.errors import ExportError


def _ensure_new(path: Path) -> None:
    if path.exists():
        raise ExportError(f"El archivo de reporte ya existe y no se sobrescribe: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)


def write_report_csv(df: pd.DataFrame, path: Path, settings: Settings) -> Path:
    _ensure_new(path)
    df.to_csv(
        path,
        index=False,
        sep=settings.get("exportacion.csv.separador", ","),
        encoding=settings.get("exportacion.csv.codificacion", "utf-8-sig"),
        decimal=settings.get("exportacion.csv.decimal", "."),
    )
    return path


def write_text(text: str, path: Path) -> Path:
    _ensure_new(path)
    path.write_text(text, encoding="utf-8")
    return path


def _cell(value: Any) -> str:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ""
    if isinstance(value, (bool, np.bool_)):
        return "sí" if value else "no"
    if isinstance(value, (float, np.floating)):
        value = float(value)
        if value != value:
            return ""
        if value in (float("inf"), float("-inf")):
            return "inf" if value > 0 else "-inf"
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        if abs(value) >= 1000:
            return f"{value:.1f}"
        if abs(value) >= 1e-4:
            return f"{value:.4g}"
        return f"{value:.3e}"
    return str(value).replace("|", "\\|").replace("\n", " ")


def df_to_markdown(df: pd.DataFrame, max_rows: int | None = None) -> str:
    """Tabla en formato Markdown. Si hay más filas que ``max_rows``, se indica cuántas faltan."""
    if df is None or df.empty:
        return "_(sin datos)_\n"
    shown = df if max_rows is None else df.head(max_rows)
    header = "| " + " | ".join(_cell(c) for c in shown.columns) + " |"
    sep = "| " + " | ".join("---" for _ in shown.columns) + " |"
    lines = [header, sep]
    for row in shown.itertuples(index=False):
        lines.append("| " + " | ".join(_cell(v) for v in row) + " |")
    if max_rows is not None and len(df) > max_rows:
        lines.append(f"\n_(se muestran {max_rows} de {len(df)} filas; el resto está en el CSV)_")
    return "\n".join(lines) + "\n"

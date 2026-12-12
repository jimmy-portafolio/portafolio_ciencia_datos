"""Exportación de resultados (CSV, Excel, Parquet) con verificación de relectura.

Reglas:
- Nunca se sobrescribe un archivo: si ya existe, se detiene con un error.
- Después de escribir, el archivo se vuelve a leer y se comprueba que tenga las
  mismas filas, columnas y cantidad de nulos. Si no coincide, es un ERROR.
- CSV: por defecto se guarda en ``utf-8-sig`` para que Excel en Windows muestre bien las tildes.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from preproc.config.loader import Settings
from preproc.utils.errors import ExportError

logger = logging.getLogger(__name__)

EXTENSION = {"csv": ".csv", "excel": ".xlsx", "parquet": ".parquet"}
EXCEL_MAX_ROWS = 1_048_575  # 1 048 576 filas menos la fila del encabezado
EXCEL_MAX_COLS = 16_384


def _require(module: str, purpose: str) -> None:
    try:
        __import__(module)
    except ImportError as exc:
        raise ExportError(
            f"Para {purpose} se necesita el paquete '{module}', que no está instalado.\n"
            f"  Solución: ejecuta  .venv\\Scripts\\python.exe -m pip install {module}  (desde la carpeta del proyecto),\n"
            "  o quita ese formato de exportacion.formatos en settings.yaml."
        ) from exc


def _null_tokens(settings: Settings) -> list[str]:
    """Al releer lo exportado se usan los mismos 'nulos' que al leer el original (más la cadena vacía)."""
    tokens = list(settings.get("dataset.valores_nulos", []))
    if "" not in tokens:
        tokens.append("")
    return tokens


def _check_excel_limits(df: pd.DataFrame) -> None:
    if df.shape[0] > EXCEL_MAX_ROWS or df.shape[1] > EXCEL_MAX_COLS:
        raise ExportError(
            f"El resultado ({df.shape[0]} filas x {df.shape[1]} columnas) no cabe en una hoja de Excel "
            f"(máximo {EXCEL_MAX_ROWS} filas y {EXCEL_MAX_COLS} columnas).\n"
            "  Solución: quita 'excel' de exportacion.formatos y usa 'csv' o 'parquet'."
        )
    tz_cols = [c for c in df.columns if isinstance(df[c].dtype, pd.DatetimeTZDtype)]
    if tz_cols:
        raise ExportError(
            "Excel no admite fechas con zona horaria. Columnas afectadas: " + ", ".join(tz_cols) + ".\n"
            "  Solución: exporta a 'csv' o 'parquet', o convierte esas columnas a fechas sin zona horaria."
        )


def write_dataframe(df: pd.DataFrame, directory: Path, stem: str, fmt: str, settings: Settings) -> Path:
    """Escribe ``df`` en ``directory/stem.<ext>``. Falla si el archivo ya existe."""
    if fmt not in EXTENSION:
        raise ExportError(f"Formato de exportación desconocido: {fmt!r}.")
    path = directory / f"{stem}{EXTENSION[fmt]}"
    if path.exists():
        raise ExportError(f"Ya existe {path.name}; la plantilla nunca sobrescribe archivos.")

    try:
        if fmt == "csv":
            cfg = settings.section("exportacion")["csv"]
            df.to_csv(path, index=False, sep=cfg["separador"], encoding=cfg["codificacion"], decimal=cfg["decimal"], na_rep="")
        elif fmt == "excel":
            _require("openpyxl", "exportar a Excel (.xlsx)")
            _check_excel_limits(df)
            sheet = settings.section("exportacion")["excel"]["hoja_nombre"]
            df.to_excel(path, index=False, sheet_name=sheet, engine="openpyxl")
        else:
            _require("pyarrow", "exportar a Parquet")
            df.to_parquet(path, index=False, engine="pyarrow")
    except UnicodeEncodeError as exc:
        path.unlink(missing_ok=True)       # un archivo a medias engaña: es nuestro (se comprobó arriba que no existía)
        bad = exc.object[exc.start:exc.end] if isinstance(exc.object, str) else "?"
        raise ExportError(
            f"No se pudo escribir {path.name}: el carácter {bad!r} no existe en la codificación '{exc.encoding}' de exportacion.csv.codificacion.\n"
            "  Solución: usa exportacion.csv.codificacion: \"utf-8-sig\" (guarda cualquier carácter y Excel en Windows lo lee bien), "
            "o corrige ese texto en tus datos."
        ) from exc
    except PermissionError as exc:
        path.unlink(missing_ok=True)
        raise ExportError(
            f"No se pudo escribir {path.name}: Windows denegó el permiso.\n"
            "  Solución: cierra el archivo si lo tienes abierto en Excel y revisa los permisos de la carpeta."
        ) from exc
    except OSError as exc:
        path.unlink(missing_ok=True)
        raise ExportError(f"No se pudo escribir {path.name}: {exc}") from exc
    return path


def _read_back(path: Path, fmt: str, settings: Settings) -> pd.DataFrame:
    tokens = _null_tokens(settings)
    if fmt == "csv":
        cfg = settings.section("exportacion")["csv"]
        return pd.read_csv(
            path, sep=cfg["separador"], encoding=cfg["codificacion"], decimal=cfg["decimal"],
            na_values=tokens, keep_default_na=False, low_memory=False,
        )
    if fmt == "excel":
        sheet = settings.section("exportacion")["excel"]["hoja_nombre"]
        return pd.read_excel(path, sheet_name=sheet, engine="openpyxl", na_values=tokens, keep_default_na=False)
    return pd.read_parquet(path, engine="pyarrow")


def verify_roundtrip(df: pd.DataFrame, path: Path, fmt: str, settings: Settings) -> dict[str, Any]:
    """Relee el archivo exportado y lo compara con ``df`` (forma, nombres y nulos por columna)."""
    try:
        back = _read_back(path, fmt, settings)
    except Exception as exc:  # cualquier fallo al releer es un fallo de exportación
        raise ExportError(f"El archivo exportado {path.name} no se pudo volver a cargar: {exc}") from exc

    problems: list[str] = []
    if back.shape != df.shape:
        problems.append(f"forma distinta: original {df.shape}, releído {back.shape}")
    if list(back.columns) != [str(c) for c in df.columns]:
        problems.append("los nombres u orden de columnas no coinciden")
    if not problems:
        for col in df.columns:
            original_nulls = int(df[col].isna().sum())
            reread_nulls = int(back[str(col)].isna().sum())
            if original_nulls != reread_nulls:
                problems.append(f"columna '{col}': {original_nulls} nulos en el original y {reread_nulls} al releer")
    if problems:
        raise ExportError(
            f"La verificación de relectura de {path.name} falló:\n  - " + "\n  - ".join(problems)
        )
    return {"archivo": path.name, "filas": int(back.shape[0]), "columnas": int(back.shape[1]), "relectura_ok": True}


def export_dataframe(df: pd.DataFrame, directory: Path, stem: str, settings: Settings) -> list[dict[str, Any]]:
    """Exporta ``df`` a todos los formatos de ``exportacion.formatos``; devuelve un resumen por archivo."""
    results: list[dict[str, Any]] = []
    verify = settings.get("exportacion.verificar_relectura", True)
    for fmt in settings.get("exportacion.formatos", ["csv"]):
        path = write_dataframe(df, directory, stem, fmt, settings)
        entry: dict[str, Any] = {"archivo": path.name, "formato": fmt, "bytes": path.stat().st_size}
        if verify:
            entry.update(verify_roundtrip(df, path, fmt, settings))
            logger.info("Exportado y verificado: %s (%d filas x %d columnas)", path.name, df.shape[0], df.shape[1])
        else:
            entry["relectura_ok"] = None
            logger.info("Exportado (sin verificar relectura): %s", path.name)
        results.append(entry)
    return results

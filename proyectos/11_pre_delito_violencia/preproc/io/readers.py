"""Carga del dataset (CSV, Excel o Parquet).

Principios:
- El archivo original SOLO se lee; nunca se abre para escribir.
- Las palabras que cuentan como "valor ausente" son explícitas (``dataset.valores_nulos``),
  porque "NA" puede ser un dato real (por ejemplo, Namibia o "No Aplica").
- Si algo no cuadra (falta una columna obligatoria, ruta mala, codificación incorrecta),
  se detiene con un mensaje claro. No se continúa en silencio.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from preproc.config.loader import Settings
from preproc.core.transform_log import TransformLog
from preproc.utils.errors import DataLoadError
from preproc.utils.helpers import sha256_file

logger = logging.getLogger(__name__)

_EXTENSIONS = {
    "csv": (".csv", ".txt", ".tsv"),
    "excel": (".xlsx", ".xlsm"),
    "parquet": (".parquet", ".pq"),
}
_MANGLED = re.compile(r"^(?P<base>.+)\.(?P<n>\d+)$")
# Un número que empieza con 0 y sigue con otro dígito ("007", "05"): casi siempre es un código, no una cantidad.
_LEADING_ZERO = re.compile(r"^\s*[+-]?0\d")
# Con 16 dígitos o más, un decimal (float64) ya no distingue un número de otro: se redondearía en silencio.
_LONG_DIGITS = re.compile(r"^\s*[+-]?\d{16,}\s*$")


@dataclass
class LoadResult:
    df: pd.DataFrame
    info: dict[str, Any]
    warnings: list[str] = field(default_factory=list)


def _require_package(module: str, purpose: str, pip_name: str | None = None) -> None:
    try:
        __import__(module)
    except ImportError as exc:
        raise DataLoadError(
            f"Para {purpose} se necesita el paquete '{pip_name or module}', que no está instalado.\n"
            f"  Solución: ejecuta  .venv\\Scripts\\python.exe -m pip install {pip_name or module}  (desde la carpeta del proyecto)."
        ) from exc


def _check_file(path: Path, fmt: str) -> None:
    if not path.exists():
        raise DataLoadError(
            f"No se encontró el dataset: {path.name}\n"
            f"  Carpeta buscada: {path.parent}\n"
            "  Solución: revisa dataset.ruta en settings.yaml. Si solo escribes el nombre del archivo, "
            "se busca en la carpeta indicada en proyecto.directorio_entrada."
        )
    if not path.is_file():
        raise DataLoadError(f"La ruta del dataset no es un archivo: {path}")
    suffix = path.suffix.lower()
    if suffix == ".xls":
        raise DataLoadError(
            f"El archivo {path.name} está en el formato antiguo .xls, que esta plantilla no lee.\n"
            "  Solución: ábrelo en Excel y guárdalo como .xlsx."
        )
    if suffix not in _EXTENSIONS[fmt]:
        raise DataLoadError(
            f"dataset.formato es '{fmt}' pero el archivo {path.name} tiene extensión '{suffix}'.\n"
            f"  Extensiones esperadas para {fmt}: {', '.join(_EXTENSIONS[fmt])}.\n"
            "  Solución: corrige dataset.formato o el nombre del archivo."
        )


def _dtype_text_map(columns_as_text: list[str]) -> dict[str, str] | None:
    return {col: "str" for col in columns_as_text} or None


def _read_csv(path: Path, ds: dict[str, Any]) -> pd.DataFrame:
    csv_cfg = ds["csv"]
    try:
        return pd.read_csv(
            path,
            sep=csv_cfg["separador"],
            encoding=csv_cfg["codificacion"],
            decimal=csv_cfg["decimal"],
            na_values=ds["valores_nulos"],
            keep_default_na=False,  # solo cuentan como nulos los valores de la lista del YAML
            nrows=ds["muestra_filas"],
            dtype=_dtype_text_map(ds["leer_como_texto"]),
            low_memory=False,
        )
    except UnicodeDecodeError as exc:
        raise DataLoadError(
            f"No se pudo leer {path.name} con la codificación '{csv_cfg['codificacion']}'.\n"
            "  Solución: prueba dataset.csv.codificacion con \"utf-8-sig\", \"cp1252\" o \"latin-1\" "
            "(los CSV guardados desde Excel en español suelen ser cp1252)."
        ) from exc
    except pd.errors.EmptyDataError as exc:
        raise DataLoadError(f"El archivo {path.name} está vacío.") from exc
    except pd.errors.ParserError as exc:
        raise DataLoadError(
            f"No se pudo interpretar {path.name} como CSV: {exc}\n"
            "  Solución: revisa dataset.csv.separador (\",\" o \";\") y que todas las filas tengan las mismas columnas."
        ) from exc


def _read_excel(path: Path, ds: dict[str, Any]) -> pd.DataFrame:
    _require_package("openpyxl", "leer archivos Excel (.xlsx)")
    try:
        return pd.read_excel(
            path,
            sheet_name=ds["excel"]["hoja"],
            engine="openpyxl",
            na_values=ds["valores_nulos"],
            keep_default_na=False,
            nrows=ds["muestra_filas"],
            dtype=_dtype_text_map(ds["leer_como_texto"]),
        )
    except ValueError as exc:
        raise DataLoadError(
            f"No se pudo leer la hoja {ds['excel']['hoja']!r} de {path.name}: {exc}\n"
            "  Solución: revisa dataset.excel.hoja (nombre exacto de la hoja o su posición, 0 = primera)."
        ) from exc


def _read_parquet(path: Path, ds: dict[str, Any]) -> pd.DataFrame:
    _require_package("pyarrow", "leer archivos Parquet")
    df = pd.read_parquet(path, engine="pyarrow")
    if ds["muestra_filas"] is not None:
        df = df.head(ds["muestra_filas"])
    for col in ds["leer_como_texto"]:
        if col in df.columns:
            df[col] = df[col].astype("str")
    return df


def _protect_codes(path: Path, ds: dict[str, Any], df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Relee como TEXTO las columnas que pandas leyó como número pero que perderían información: ceros a la izquierda ("007" -> 7)
    o números de 16+ dígitos (se redondearían). Solo CSV; Excel y Parquet ya guardan el tipo de cada celda."""
    already = set(ds["leer_como_texto"])
    candidates = [c for c in df.columns
                  if c not in already and pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
    if not candidates:
        return df, []
    csv_cfg = ds["csv"]
    try:
        raw = pd.read_csv(path, sep=csv_cfg["separador"], encoding=csv_cfg["codificacion"], na_values=ds["valores_nulos"],
                          keep_default_na=False, nrows=ds["muestra_filas"], usecols=candidates, dtype=str, low_memory=False)
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError):  # p. ej. encabezados repetidos: no se protege, pero no se rompe
        return df, []
    if len(raw) != len(df):
        return df, []
    protected = []
    for col in candidates:
        if col not in raw.columns:
            continue
        values = raw[col].dropna()
        if values.str.match(_LEADING_ZERO).any() or values.str.match(_LONG_DIGITS).any():
            protected.append(col)
    if protected:
        df = df.copy()
        for col in protected:
            df[col] = raw[col]
    return df, protected


def _mangled_duplicates(columns: list[str]) -> list[str]:
    """Detecta columnas que pandas renombró por estar repetidas ("edad" y "edad.1")."""
    names = set(columns)
    found = []
    for col in columns:
        match = _MANGLED.match(col)
        if match and match.group("base") in names:
            found.append(col)
    return found


def load_dataset(settings: Settings, tlog: TransformLog) -> LoadResult:
    """Carga el dataset según ``settings`` y aplica las reglas de columnas del YAML."""
    ds = settings.section("dataset")
    fmt = ds["formato"]
    path = settings.resolve_dataset_path()
    _check_file(path, fmt)

    logger.info("Leyendo dataset: %s (formato %s)", path.name, fmt)
    file_hash = sha256_file(path)
    protected: list[str] = []
    if fmt == "csv":
        df = _read_csv(path, ds)
        if ds.get("proteger_codigos", True):
            df, protected = _protect_codes(path, ds, df)
    elif fmt == "excel":
        df = _read_excel(path, ds)
    else:
        df = _read_parquet(path, ds)

    warnings: list[str] = []
    if df.shape[1] == 0:
        raise DataLoadError(f"El archivo {path.name} no tiene columnas.")
    if df.shape[0] == 0:
        raise DataLoadError(f"El archivo {path.name} tiene encabezados pero ninguna fila de datos.")

    # Nombres de columna: deben ser texto.
    if not all(isinstance(c, str) for c in df.columns):
        df.columns = [str(c) for c in df.columns]
        tlog.add("io.readers", "convertir_nombres_a_texto", params={}, detail="Los encabezados numéricos se convirtieron a texto.")
    columns = list(df.columns)

    repeated = _mangled_duplicates(columns)
    if repeated:
        warnings.append(
            "Posibles columnas repetidas en el archivo (pandas las renombró): " + ", ".join(repeated)
        )
    padded = [c for c in columns if c != c.strip()]
    if padded:
        warnings.append("Nombres de columna con espacios al inicio o al final: " + ", ".join(repr(c) for c in padded))

    rows_read, cols_read = df.shape
    if protected:
        warnings.append(
            "Columnas con ceros a la izquierda o números de 16 dígitos o más (se leyeron como TEXTO para no perder esa información): "
            + ", ".join(protected) + ". Si de verdad son cantidades, ponlas en variables.numericas y limpieza.conversion_numerica; "
            "para desactivar esta protección usa dataset.proteger_codigos: false."
        )

    # --- columnas configuradas deben existir ------------------------------
    present = set(columns)
    required = ds["columnas_obligatorias"]
    missing_required = [c for c in required if c not in present]
    if missing_required:
        raise DataLoadError(
            "Faltan columnas obligatorias en el dataset: " + ", ".join(missing_required) + ".\n"
            f"  Columnas encontradas: {', '.join(columns)}\n"
            "  Solución: revisa dataset.columnas_obligatorias, la hoja/archivo elegido y el separador."
        )

    var = settings.section("variables")
    configured: dict[str, list[str]] = {
        "dataset.identificadores": ds["identificadores"],
        "dataset.columnas_conservar": ds["columnas_conservar"],
        "dataset.leer_como_texto": ds["leer_como_texto"],
    }
    for role, cols in var.items():
        configured[f"variables.{role}"] = cols
    missing_cfg = {where: [c for c in cols if c not in present] for where, cols in configured.items()}
    missing_cfg = {where: cols for where, cols in missing_cfg.items() if cols}
    if missing_cfg:
        lines = [f"  - {where}: {', '.join(cols)}" for where, cols in missing_cfg.items()]
        raise DataLoadError(
            "El settings.yaml menciona columnas que no existen en el dataset:\n"
            + "\n".join(lines)
            + f"\n  Columnas encontradas: {', '.join(columns)}\n"
            "  Solución: revisa mayúsculas, tildes y espacios; los nombres deben coincidir exactamente."
        )

    # --- conservar / excluir ----------------------------------------------
    keep = ds["columnas_conservar"]
    if keep:
        role_columns = [c for cols in var.values() for c in cols]
        wanted = list(dict.fromkeys(keep + required + ds["identificadores"] + role_columns))
        dropped = [c for c in columns if c not in wanted]
        df = df[[c for c in columns if c in wanted]]
        if dropped:
            tlog.add(
                "io.readers", "conservar_solo_columnas_indicadas",
                params={"columnas_descartadas": dropped},
                detail=f"{len(dropped)} columnas no listadas en columnas_conservar quedaron fuera del procesamiento.",
            )
    exclude = ds["columnas_excluir"]
    if exclude:
        absent = [c for c in exclude if c not in df.columns]
        if absent:
            warnings.append("columnas_excluir menciona columnas que no están en el dataset: " + ", ".join(absent))
        to_drop = [c for c in exclude if c in df.columns]
        if to_drop:
            df = df.drop(columns=to_drop)
            tlog.add(
                "io.readers", "excluir_columnas", params={"columnas": to_drop},
                detail=f"{len(to_drop)} columnas excluidas por configuración (el archivo original no se modifica).",
            )

    info = {
        "archivo": path.name,
        "formato": fmt,
        "bytes": path.stat().st_size,
        "sha256": file_hash,
        "filas_leidas": int(rows_read),
        "columnas_leidas": int(cols_read),
        "filas": int(df.shape[0]),
        "columnas": int(df.shape[1]),
        "muestra_filas": ds["muestra_filas"],
        "leidas_como_texto_automatico": protected,
    }
    tlog.add(
        "io.readers", "cargar_dataset",
        params={"archivo": path.name, "formato": fmt, "sha256": file_hash[:16]},
        rows_affected=int(df.shape[0]),
        detail=f"{df.shape[0]} filas x {df.shape[1]} columnas.",
    )
    logger.info("Dataset cargado: %d filas x %d columnas (sha256 %s…)", df.shape[0], df.shape[1], file_hash[:12])
    for message in warnings:
        logger.warning(message)
    return LoadResult(df=df, info=info, warnings=warnings)

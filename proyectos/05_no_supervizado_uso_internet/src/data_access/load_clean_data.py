"""Carga del dataset limpio (salida de `preproc_template`).

Este módulo SOLO lee datos. No limpia, no convierte tipos, no imputa y no
modifica nada: lo que hay en el archivo es lo que recibe la plantilla.

Formatos admitidos: CSV, Excel (.xlsx/.xlsm) y Parquet.

También lee, de forma opcional:
- `deteccion_de_tipos.csv` (reporte de tipos generado por `preproc_template`).
- La carpeta de ejecución de `preproc_template`, solo para dejar trazabilidad.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

from src.utils.reproducibility import sha256_file
from src.validation.report import INFO, WARNING, Issue

CSV_SUFFIXES = {".csv", ".txt", ".tsv"}
EXCEL_SUFFIXES = {".xlsx", ".xlsm"}
PARQUET_SUFFIXES = {".parquet", ".pq"}


class DataLoadError(Exception):
    """No se pudo leer el dataset. El mensaje explica la causa y cómo corregirla."""


@dataclass
class LoadedData:
    """Resultado de la carga: el DataFrame y metadatos de trazabilidad."""

    df: pd.DataFrame
    path: Path
    file_format: str
    sha256: str
    n_rows: int
    n_columns: int


# --------------------------------------------------------------------------
# Dataset limpio
# --------------------------------------------------------------------------
def detect_format(path: Path, declared: str) -> str:
    """Devuelve 'csv', 'excel' o 'parquet' según lo declarado o la extensión."""
    if declared != "auto":
        return declared
    suffix = path.suffix.lower()
    if suffix in CSV_SUFFIXES:
        return "csv"
    if suffix in EXCEL_SUFFIXES:
        return "excel"
    if suffix in PARQUET_SUFFIXES:
        return "parquet"
    raise DataLoadError(
        f"No se pudo deducir el formato de '{path.name}' (extensión '{suffix}'). "
        "Indica input.format: csv, excel o parquet en settings.yaml."
    )


def load_clean_data(input_cfg: dict, base_dir: Path, id_columns: list[str] | None = None) -> LoadedData:
    """Lee el dataset limpio indicado en `input_cfg` (sección `input` del YAML).

    Parámetros
    ----------
    input_cfg:
        Sección ``input`` de settings.yaml.
    base_dir:
        Carpeta raíz del proyecto, para resolver rutas relativas.
    id_columns:
        Columnas identificadoras declaradas. Se leen SIEMPRE como texto para no
        perder ceros a la izquierda (por ejemplo, el código "00123").
    """
    from src.utils.settings import resolve_path

    path = resolve_path(input_cfg["path"], base_dir)
    if not path.is_file():
        raise DataLoadError(
            f"No existe el archivo de entrada: {path}. "
            "Revisa 'input.path' en settings.yaml."
        )

    fmt = detect_format(path, input_cfg.get("format", "auto"))
    id_dtype = {c: str for c in (id_columns or [])}

    try:
        if fmt == "csv":
            df = pd.read_csv(
                path,
                sep=input_cfg.get("separator", ","),
                encoding=input_cfg.get("encoding", "utf-8"),
                decimal=input_cfg.get("decimal", "."),
                dtype=id_dtype or None,
                keep_default_na=input_cfg.get("keep_default_na", True),
                # Lectura exacta de decimales: el valor que se lee es el que está escrito en el archivo
                # (el lector rápido por defecto puede diferir en la última cifra, y los resultados exportados
                # deben conservar tus variables originales sin cambios).
                float_precision="round_trip",
            )
        elif fmt == "excel":
            df = pd.read_excel(
                path,
                sheet_name=input_cfg.get("excel_sheet", 0),
                dtype=id_dtype or None,
                keep_default_na=input_cfg.get("keep_default_na", True),
            )
        else:  # parquet
            df = pd.read_parquet(path)
            for col in id_columns or []:
                if col in df.columns and not pd.api.types.is_string_dtype(df[col]):
                    # Parquet conserva tipos; un id numérico se pasa a texto para unir resultados.
                    df[col] = df[col].astype("string")
    except UnicodeDecodeError as exc:
        raise DataLoadError(
            f"No se pudo leer '{path.name}' con la codificación "
            f"'{input_cfg.get('encoding')}'. Prueba con 'utf-8-sig' o 'latin-1' en input.encoding."
        ) from exc
    except pd.errors.EmptyDataError as exc:
        raise DataLoadError(f"El archivo '{path.name}' está vacío.") from exc
    except pd.errors.ParserError as exc:
        raise DataLoadError(
            f"El archivo '{path.name}' no tiene un formato CSV válido con el separador "
            f"'{input_cfg.get('separator')}'. Revisa input.separator. Detalle: {exc}"
        ) from exc
    except ImportError as exc:
        raise DataLoadError(
            f"Falta una biblioteca para leer el formato '{fmt}': {exc}. "
            "Instálala con: pip install -r requirements.txt"
        ) from exc
    except ValueError as exc:  # p. ej. hoja de Excel inexistente
        raise DataLoadError(f"No se pudo leer '{path.name}': {exc}") from exc

    if isinstance(df, dict):  # excel_sheet=None devuelve un diccionario de hojas
        raise DataLoadError("Indica una sola hoja en input.excel_sheet (número o nombre).")

    if df.shape[1] == 0:
        raise DataLoadError(f"El archivo '{path.name}' no contiene columnas.")

    return LoadedData(
        df=df,
        path=path,
        file_format=fmt,
        sha256=sha256_file(path),
        n_rows=int(df.shape[0]),
        n_columns=int(df.shape[1]),
    )


# --------------------------------------------------------------------------
# deteccion_de_tipos.csv (opcional)
# --------------------------------------------------------------------------
_COLUMN_FIELD_CANDIDATES = ("columna", "column", "variable", "nombre", "name", "campo")
_TYPE_FIELD_CANDIDATES = (
    "tipo_detectado", "tipo_final", "tipo", "type", "dtype", "tipo_variable", "tipo_semantico",
)


def _normalize_label(text: object) -> str:
    """Minúsculas, sin tildes y sin espacios laterales (para comparar etiquetas)."""
    s = unicodedata.normalize("NFKD", str(text).strip().lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def load_type_detection(
    td_path: Path, td_cfg: dict
) -> tuple[dict[str, str], list[Issue]]:
    """Lee `deteccion_de_tipos.csv` y devuelve ``({columna: rol}, hallazgos)``.

    IMPORTANTE: el formato exacto de ese archivo lo define `preproc_template`.
    Esta función es tolerante: busca los nombres de columna más habituales y
    permite fijarlos en settings.yaml (``type_detection.column_field`` y
    ``type_detection.type_field``). Si no logra interpretarlo, lo ignora con
    una advertencia; NUNCA inventa tipos.
    """
    issues: list[Issue] = []
    if not td_path.is_file():
        issues.append(Issue(
            WARNING, "TYPE_DETECTION_NOT_FOUND",
            f"No se encontró el archivo de detección de tipos '{td_path.name}'. Se ignora.",
            "Revisa 'input.type_detection_file' o deja el valor en null.",
        ))
        return {}, issues

    try:
        td = pd.read_csv(td_path, sep=td_cfg.get("separator", ","),
                         encoding=td_cfg.get("encoding", "utf-8-sig"), dtype=str)
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        issues.append(Issue(
            WARNING, "TYPE_DETECTION_UNREADABLE",
            f"No se pudo leer '{td_path.name}' ({type(exc).__name__}). Se ignora.",
            "Ajusta type_detection.encoding / type_detection.separator en settings.yaml.",
        ))
        return {}, issues

    normalized = {_normalize_label(c): c for c in td.columns}
    col_field = td_cfg.get("column_field") or next(
        (normalized[c] for c in _COLUMN_FIELD_CANDIDATES if c in normalized), None)
    type_field = td_cfg.get("type_field") or next(
        (normalized[c] for c in _TYPE_FIELD_CANDIDATES if c in normalized), None)

    if col_field not in td.columns or type_field not in td.columns:
        issues.append(Issue(
            WARNING, "TYPE_DETECTION_UNREADABLE",
            f"No se identificaron las columnas de nombre y tipo en '{td_path.name}'. Se ignora.",
            "Indica type_detection.column_field y type_detection.type_field en settings.yaml.",
        ))
        return {}, issues

    label_to_role: dict[str, str] = {}
    for role, labels in td_cfg.get("label_map", {}).items():
        for label in labels:
            label_to_role[_normalize_label(label)] = role

    mapping: dict[str, str] = {}
    unknown_labels = 0
    for name, label in zip(td[col_field], td[type_field]):
        if pd.isna(name) or pd.isna(label):
            continue
        role = label_to_role.get(_normalize_label(label))
        if role is None:
            unknown_labels += 1
            continue
        mapping[str(name)] = role

    if unknown_labels:
        issues.append(Issue(
            WARNING, "TYPE_DETECTION_UNKNOWN_LABELS",
            f"{unknown_labels} columna(s) de '{td_path.name}' tienen una etiqueta de tipo que "
            "la plantilla no reconoce; se ignoran (se usará la inferencia o lo declarado).",
            "Añade las etiquetas en type_detection.label_map de settings.yaml.",
        ))
    issues.append(Issue(
        INFO, "TYPE_DETECTION_LOADED",
        f"Se leyó '{td_path.name}': {len(mapping)} columna(s) con tipo reconocido.",
    ))
    return mapping, issues


# --------------------------------------------------------------------------
# Trazabilidad con preproc_template (opcional)
# --------------------------------------------------------------------------
def read_preproc_run_info(run_dir: Path) -> dict:
    """Resume la carpeta de ejecución de `preproc_template` para dejar trazabilidad.

    Solo registra metadatos (nombres de archivo y hash de la configuración
    usada); nunca contenido de los datos.
    """
    info: dict = {"preproc_run_dir": str(run_dir), "found": run_dir.is_dir()}
    if not run_dir.is_dir():
        return info

    cfg_file = run_dir / "configuracion_usada.yaml"
    if cfg_file.is_file():
        info["configuracion_usada.yaml"] = {"sha256": sha256_file(cfg_file)}
        try:
            with cfg_file.open("r", encoding="utf-8") as fh:
                cfg = yaml.safe_load(fh) or {}
            # Se busca una versión de la plantilla solo si el archivo la declara.
            for key in ("version", "template_version", "version_plantilla"):
                if isinstance(cfg, dict) and key in cfg:
                    info["preproc_template_version"] = str(cfg[key])
                    break
        except yaml.YAMLError:
            info["configuracion_usada.yaml"]["parse_error"] = True

    reports_dir = run_dir / "reportes"
    if reports_dir.is_dir():
        info["quality_reports"] = sorted(p.name for p in reports_dir.iterdir() if p.is_file())
    logs_dir = run_dir / "logs"
    if logs_dir.is_dir():
        info["logs"] = sorted(p.name for p in logs_dir.iterdir() if p.is_file())
    return info

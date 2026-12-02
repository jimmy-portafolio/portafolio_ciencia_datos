"""Carga de archivos tabulares locales (CSV, Excel y Parquet).

Esta plantilla solo admite archivos locales en tres formatos. Cualquier otro formato,
URL o almacenamiento remoto se rechaza con un mensaje explicativo.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Callable, Mapping

import pandas as pd

logger = logging.getLogger(__name__)

#: Formatos admitidos.
SUPPORTED_FORMATS: tuple[str, ...] = ("csv", "xlsx", "parquet")
#: Extensiones de archivo válidas para cada formato.
FORMAT_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "csv": (".csv",),
    "xlsx": (".xlsx",),
    "parquet": (".parquet",),
}


#: Esquema de URL/almacenamiento remoto (http:, s3:, gs:, abfs:...). Exige 2+ letras para no
#: confundirlo con una unidad de Windows como ``C:``. Path normaliza ``s3://`` a ``s3:/``.
_REMOTE_PATH = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]+:[/\\]")


class DataLoadError(Exception):
    """El archivo existe y el formato es válido, pero no se pudo leer su contenido."""


def reject_remote_path(path: str | Path) -> None:
    """Lanza ``ValueError`` si la ruta apunta a una URL o almacenamiento remoto (HTTP, S3, nube...)."""
    if _REMOTE_PATH.match(str(path).strip()):
        raise ValueError(
            f"'{path}' parece una ruta remota (URL o almacenamiento en la nube). "
            "Esta plantilla solo admite archivos locales: descarga el archivo y usa su ruta local."
        )


def _normalize_format(file_format: str) -> str:
    """Normaliza el formato declarado (minúsculas, sin punto) y verifica que esté soportado.

    Raises:
        ValueError: Si el formato no es csv, xlsx o parquet.
    """
    normalized = str(file_format).strip().lower().lstrip(".")
    if normalized not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Formato '{file_format}' no soportado. Esta plantilla solo admite archivos locales "
            f"en estos formatos: {', '.join(SUPPORTED_FORMATS)}. "
            "No se soportan bases de datos, APIs, JSON, imágenes, audio, video, texto no "
            "estructurado, streaming ni almacenamiento remoto/en la nube."
        )
    return normalized


def _na_values(options: Mapping[str, Any]) -> list[str] | None:
    """Marcadores de nulo adicionales (``NS/NR``, ``N/D``, ``-``...) además de los de pandas."""
    values = options.get("na_values")
    return [str(v) for v in values] if values else None


def _read_csv(path: Path, options: Mapping[str, Any]) -> pd.DataFrame:
    wanted = options.get("_use_columns")
    return pd.read_csv(
        path,
        usecols=(lambda name: name in wanted) if wanted else None,
        sep=options.get("separator", ","),
        encoding=options.get("encoding", "utf-8"),
        decimal=options.get("decimal", "."),
        na_values=_na_values(options),
        low_memory=False,
    )


def _read_excel(path: Path, options: Mapping[str, Any]) -> pd.DataFrame:
    sheet_name = options.get("sheet_name", 0)
    if sheet_name is None:
        raise ValueError(
            "excel_options.sheet_name no puede ser null: indica una sola hoja (índice o nombre)."
        )
    result = pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl", na_values=_na_values(options))
    if isinstance(result, dict):  # sheet_name con lista -> varias hojas
        raise ValueError(
            "excel_options.sheet_name debe referirse a UNA hoja (índice o nombre), no a una lista."
        )
    return result


def _read_parquet(path: Path, options: Mapping[str, Any]) -> pd.DataFrame:
    return pd.read_parquet(path, engine=options.get("engine", "pyarrow"))


_READERS: dict[str, tuple[str, Callable[[Path, Mapping[str, Any]], pd.DataFrame]]] = {
    "csv": ("csv_options", _read_csv),
    "xlsx": ("excel_options", _read_excel),
    "parquet": ("parquet_options", _read_parquet),
}


def load_local_tabular_file(
    file_path: Path,
    file_format: str,
    options: Mapping[str, Any] | None = None,
) -> pd.DataFrame:
    """Carga un archivo tabular local (CSV, Excel o Parquet) como DataFrame.

    Args:
        file_path: Ruta del archivo.
        file_format: Formato declarado: ``"csv"``, ``"xlsx"`` o ``"parquet"``.
        options: Sección ``dataset`` del YAML (con ``csv_options``, ``excel_options`` y
            ``parquet_options``). Opcional: sin ella se usan los valores por defecto de pandas.

    Returns:
        DataFrame de pandas con el contenido del archivo.

    Raises:
        ValueError: Formato no soportado, ruta remota, o extensión que no coincide con el formato.
        FileNotFoundError: El archivo no existe.
        DataLoadError: El archivo no pudo leerse (encoding, separador, archivo corrupto...).
    """
    fmt = _normalize_format(file_format)

    reject_remote_path(file_path)
    path = Path(file_path).expanduser()

    if not path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo '{path}'. Verifica dataset.path en el YAML "
            "(las rutas relativas se interpretan desde la raíz del proyecto)."
        )
    if not path.is_file():
        raise ValueError(f"'{path}' no es un archivo (¿es una carpeta?).")

    extension = path.suffix.lower()
    if extension not in FORMAT_EXTENSIONS[fmt]:
        raise ValueError(
            f"La extensión del archivo '{path.name}' ('{extension or 'sin extensión'}') no coincide "
            f"con el formato declarado en el YAML ('{fmt}'; se esperaba "
            f"{' o '.join(FORMAT_EXTENSIONS[fmt])}). Corrige dataset.format o dataset.path."
        )

    options_key, reader = _READERS[fmt]
    reader_options: Mapping[str, Any] = (options or {}).get(options_key, {}) or {}
    use_columns = [str(c) for c in ((options or {}).get("use_columns") or [])]
    if use_columns:
        reader_options = {**reader_options, "_use_columns": set(use_columns)}  # el CSV solo lee esas columnas

    try:
        df = reader(path, reader_options)
    except PermissionError as exc:
        raise DataLoadError(
            f"Sin permiso para leer '{path}'. Si está abierto en Excel u otro programa, ciérralo."
        ) from exc
    except UnicodeDecodeError as exc:
        raise DataLoadError(
            f"No se pudo decodificar '{path.name}' con encoding "
            f"'{reader_options.get('encoding', 'utf-8')}'. Prueba otro valor en "
            "dataset.csv_options.encoding (por ejemplo 'latin-1' o 'cp1252')."
        ) from exc
    except pd.errors.EmptyDataError as exc:
        raise DataLoadError(f"El archivo '{path.name}' está vacío.") from exc
    except pd.errors.ParserError as exc:
        raise DataLoadError(
            f"No se pudo interpretar '{path.name}' como CSV: {exc}. "
            "Revisa dataset.csv_options.separator."
        ) from exc
    except (ValueError, ImportError, OSError) as exc:
        raise DataLoadError(f"No se pudo leer '{path}' como {fmt}: {exc}") from exc

    if fmt == "csv" and df.shape[1] == 1:
        header = str(df.columns[0])
        for symbol, name in ((";", "punto y coma"), ("\t", "tabulador"), ("|", "barra vertical")):
            if header.count(symbol) >= 1 and len(header.split(symbol)) >= 2 and symbol != reader_options.get("separator", ","):
                raise DataLoadError(
                    f"'{path.name}' se leyó como UNA sola columna ('{header[:60]}'): el archivo parece usar "
                    f"{name} como separador. Pon dataset.csv_options.separator: \"{symbol if symbol != chr(9) else '\\t'}\" "
                    "en el YAML (Excel en español guarda los CSV con \";\" y coma decimal: en ese caso añade también decimal: \",\")."
                )

    non_string_columns = [c for c in df.columns if not isinstance(c, str)]
    if non_string_columns:
        df.columns = [str(c) for c in df.columns]
        logger.warning("Se convirtieron a texto los nombres de columna: %s", non_string_columns)

    if use_columns:
        missing = [c for c in use_columns if c not in df.columns]
        if missing:
            raise DataLoadError(
                f"dataset.use_columns pide columnas que no existen en '{path.name}': {missing}. "
                "Revisa que estén escritas exactamente igual que en el encabezado del archivo."
            )
        df = df[list(dict.fromkeys(use_columns))].copy()  # solo esas columnas, en el orden pedido
        logger.info("dataset.use_columns: se conservan %d de las columnas del archivo.", len(df.columns))

    logger.info(
        "Archivo cargado | ruta=%s | formato=%s | filas=%d | columnas=%d",
        path,
        fmt,
        df.shape[0],
        df.shape[1],
    )
    return df

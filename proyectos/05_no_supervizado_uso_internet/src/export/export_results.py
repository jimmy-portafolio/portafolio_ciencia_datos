"""Exportación final (Fase 6): CSV, Excel y Parquet.

Se escribe en `export/` dentro de la carpeta de la ejecución (nunca se sobrescribe una ejecución anterior):

=================================  ==========================================================================
Archivo                            Contenido
=================================  ==========================================================================
dataset_enriquecido.csv            El dataset limpio + resultados de todos los algoritmos (con identificadores)
column_dictionary.csv              De dónde sale cada columna (original, resultado, trazabilidad)
dataset_enriquecido.parquet        Lo mismo en Parquet (si `export.parquet` y pyarrow están disponibles)
resumen_resultados.xlsx            Libro de Excel SIN datos de filas: panorama, métricas por familia, estabilidad,
                                   barridos, variables usadas, grupos × anomalías y avisos
dataset_enriquecido.xlsx           El dataset enriquecido en Excel (solo si cabe en `export.excel_dataset_max_rows`)
=================================  ==========================================================================

Cuidados con Excel:
* Un texto que empiece por ``=``, ``+``, ``-`` o ``@`` se escribe SIEMPRE como texto (nunca como fórmula): así un valor
  de tus datos no puede ejecutarse como fórmula al abrir el archivo.
* Hoja de Excel: máximo 1.048.576 filas y 16.384 columnas, y nombres de hoja de hasta 31 caracteres.
* Los libros de Excel no pierden los ceros a la izquierda de un identificador porque se escriben como texto.

Nada de esto modifica el dataset de entrada.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.export.unified_dataset import UnifiedDataset

EXCEL_MAX_ROWS = 1_048_576
EXCEL_MAX_COLS = 16_384
SHEET_NAME_MAX = 31
FORMULA_STARTS = ("=", "+", "-", "@")
INVALID_SHEET_CHARS = '[]:*?/\\'


def safe_sheet_name(name: str, taken: set[str]) -> str:
    cleaned = "".join("_" if c in INVALID_SHEET_CHARS else c for c in str(name)).strip("'") or "Hoja"
    cleaned = cleaned[:SHEET_NAME_MAX]
    base, k = cleaned, 2
    while cleaned.lower() in {t.lower() for t in taken}:
        suffix = f"_{k}"
        cleaned = base[:SHEET_NAME_MAX - len(suffix)] + suffix
        k += 1
    taken.add(cleaned)
    return cleaned


def _looks_like_formula(value) -> bool:
    return isinstance(value, str) and value.startswith(FORMULA_STARTS)


def write_sheet(writer: pd.ExcelWriter, frame: pd.DataFrame, sheet: str, index: bool = False) -> None:
    """Escribe una tabla y fuerza que cualquier texto que parezca fórmula quede como texto."""
    frame = frame.reset_index() if index else frame
    frame.to_excel(writer, sheet_name=sheet, index=False)
    ws = writer.sheets[sheet]
    # Solo se recorren las columnas de texto: es lo único que puede parecer una fórmula.
    # (con pandas 3 el texto tiene dtype «str», no «object»: se aceptan los dos)
    text_cols = [j for j, c in enumerate(frame.columns, start=1)
                 if pd.api.types.is_string_dtype(frame[c]) or pd.api.types.is_object_dtype(frame[c])]
    for j in text_cols:
        for i, value in enumerate(frame.iloc[:, j - 1].tolist(), start=2):
            if _looks_like_formula(value):
                cell = ws.cell(row=i, column=j)
                cell.data_type = "s"
    for j, name in enumerate(frame.columns, start=1):  # los títulos también pueden parecer fórmulas
        if _looks_like_formula(str(name)):
            ws.cell(row=1, column=j).data_type = "s"
    ws.freeze_panes = "A2"
    for j, name in enumerate(frame.columns, start=1):
        width = min(max(len(str(name)) + 2, 10), 40)
        ws.column_dimensions[ws.cell(row=1, column=j).column_letter].width = width


def _stage_summary_sheets(stage_results: dict) -> dict[str, pd.DataFrame]:
    names = {"clustering": "Clustering", "dimensionality_reduction": "Reduccion", "anomaly_detection": "Anomalias"}
    out = {}
    for family, sheet in names.items():
        rows = stage_results.get(family) or {}
        if rows:
            out[sheet] = pd.DataFrame(rows.values())
    return out


def build_summary_tables(stage_results: dict, stability: dict | None, sweeps: dict | None, general,
                         ) -> dict[str, pd.DataFrame]:
    """Tablas del libro de resumen. NO incluyen datos de filas ni identificadores."""
    tables: dict[str, pd.DataFrame] = {}
    if general is not None and not general.overview.empty:
        tables["Panorama"] = general.overview.drop(columns=["model_file"], errors="ignore")
    tables.update(_stage_summary_sheets(stage_results))
    if stability:
        tables["Estabilidad"] = pd.DataFrame([r.to_row() for r in stability.values()])
    if sweeps:
        tables["Barridos"] = pd.DataFrame([s.to_row() for s in sweeps.values()])
        parts = [s.table.assign(algorithm=s.algorithm, parameter=s.parameter) for s in sweeps.values()
                 if getattr(s, "table", None) is not None and not s.table.empty]
        if parts:
            tables["Barridos_detalle"] = pd.concat(parts, ignore_index=True)
    if general is not None:
        if not general.variables_used.empty:
            tables["Variables_usadas"] = general.variables_used.reset_index()
        if not general.cluster_anomaly.empty:
            tables["Grupos_x_anomalias"] = general.cluster_anomaly
        if not general.noise_anomaly.empty:
            tables["Ruido_vs_marcadas"] = general.noise_anomaly
        tables["Avisos"] = pd.DataFrame({"aviso": general.warnings})
    return {k: v for k, v in tables.items() if v is not None and not v.empty}


def write_summary_workbook(path: Path, tables: dict[str, pd.DataFrame]) -> list[str]:
    taken: set[str] = set()
    written = []
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, frame in tables.items():
            clipped = frame.iloc[:EXCEL_MAX_ROWS - 1, :EXCEL_MAX_COLS]
            sheet = safe_sheet_name(name, taken)
            write_sheet(writer, clipped, sheet)
            written.append(sheet)
    return written


def write_dataset_workbook(path: Path, unified: UnifiedDataset) -> None:
    taken: set[str] = set()
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        write_sheet(writer, unified.frame, safe_sheet_name("Dataset enriquecido", taken))
        write_sheet(writer, unified.dictionary, safe_sheet_name("Diccionario", taken))


def run_export_stage(settings: dict, unified: UnifiedDataset | None, stage_results: dict,
                     stability: dict | None, sweeps: dict | None, general, run_dir: Path,
                     logger: logging.Logger) -> dict:
    """Escribe los archivos de exportación. Devuelve {archivo: estado} (rutas relativas a la ejecución)."""
    cfg = settings["export"]
    status: dict[str, str] = {}
    if not cfg["enabled"]:
        logger.info("Exportacion final desactivada en el YAML (export.enabled).")
        return status
    out = run_dir / "export"
    out.mkdir(parents=True, exist_ok=True)

    def rel(name: str) -> str:
        return f"export/{name}"

    if unified is not None:
        try:
            unified.frame.to_csv(out / "dataset_enriquecido.csv", index=False, encoding="utf-8")
            unified.dictionary.to_csv(out / "column_dictionary.csv", index=False, encoding="utf-8")
            status[rel("dataset_enriquecido.csv")] = "escrito"
            status[rel("column_dictionary.csv")] = "escrito"
        except Exception as exc:
            logger.error("No se pudo escribir el dataset enriquecido en CSV (%s): %s", type(exc).__name__, exc)
            status[rel("dataset_enriquecido.csv")] = f"error: {type(exc).__name__}"
        if cfg["parquet"]:
            try:
                frame = unified.frame.copy()
                for col in frame.columns[frame.dtypes == object]:
                    frame[col] = frame[col].astype(str).where(frame[col].notna(), None)
                frame.to_parquet(out / "dataset_enriquecido.parquet", index=False)
                status[rel("dataset_enriquecido.parquet")] = "escrito"
            except Exception as exc:  # pyarrow ausente o tipos no admitidos: no detiene la ejecución
                logger.warning("No se escribio el Parquet (%s). El CSV si esta disponible.", type(exc).__name__)
                status[rel("dataset_enriquecido.parquet")] = f"omitido: {type(exc).__name__}"
        if cfg["excel_dataset"]:
            n_rows, n_cols = unified.frame.shape
            limit = min(cfg["excel_dataset_max_rows"], EXCEL_MAX_ROWS - 1)
            if n_rows > limit or n_cols > EXCEL_MAX_COLS:
                logger.warning("El dataset enriquecido (%d filas) supera el limite para Excel (%d): usa el CSV o el "
                               "Parquet.", n_rows, limit)
                status[rel("dataset_enriquecido.xlsx")] = f"omitido: {n_rows} filas > {limit}"
            else:
                try:
                    write_dataset_workbook(out / "dataset_enriquecido.xlsx", unified)
                    status[rel("dataset_enriquecido.xlsx")] = "escrito"
                except Exception as exc:
                    logger.error("No se pudo escribir el Excel del dataset (%s): %s", type(exc).__name__, exc)
                    status[rel("dataset_enriquecido.xlsx")] = f"error: {type(exc).__name__}"
    if cfg["excel_summary"]:
        try:
            tables = build_summary_tables(stage_results, stability, sweeps, general)
            if tables:
                sheets = write_summary_workbook(out / "resumen_resultados.xlsx", tables)
                status[rel("resumen_resultados.xlsx")] = f"escrito ({len(sheets)} hojas)"
            else:
                status[rel("resumen_resultados.xlsx")] = "omitido: sin resultados"
        except Exception as exc:
            logger.error("No se pudo escribir el libro de resumen (%s): %s", type(exc).__name__, exc)
            status[rel("resumen_resultados.xlsx")] = f"error: {type(exc).__name__}"
    logger.info("Exportacion: %s", "; ".join(f"{k}={v}" for k, v in status.items()))
    return status

"""Escritura de los reportes de la Fase 1 en la carpeta de la ejecución.

Archivos generados (dentro de ``reports/ejecucion_AAAAMMDD_HHMMSS/validation/``):

- ``column_roles.csv``      rol asignado a cada columna y de dónde salió la decisión.
- ``validation_issues.csv`` errores, advertencias e informaciones.
- ``input_summary.json``    resumen numérico y estado de cada algoritmo.
- ``informe_validacion.md`` informe legible para una persona.

Los CSV se guardan con ``utf-8-sig`` para que Excel en Windows muestre bien las tildes.
Ningún archivo contiene valores de los registros.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.preparation.column_roles import ColumnRoles
from src.validation.report import ValidationReport


def write_validation_outputs(report: ValidationReport, roles: ColumnRoles, out_dir: Path) -> dict[str, Path]:
    """Escribe los reportes de validación y devuelve ``{nombre: ruta}``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "column_roles": out_dir / "column_roles.csv",
        "validation_issues": out_dir / "validation_issues.csv",
        "input_summary": out_dir / "input_summary.json",
        "informe_validacion": out_dir / "informe_validacion.md",
    }
    for p in paths.values():
        if p.exists():  # no debería ocurrir (carpeta nueva), pero nunca se sobrescribe en silencio
            raise FileExistsError(f"Ya existe {p}; no se sobrescribe.")

    roles.table.to_csv(paths["column_roles"], index=False, encoding="utf-8-sig")
    report.to_dataframe().to_csv(paths["validation_issues"], index=False, encoding="utf-8-sig")
    paths["input_summary"].write_text(
        json.dumps({"summary": report.summary, "algorithm_status": report.algorithm_status},
                   indent=2, ensure_ascii=False),
        encoding="utf-8")
    paths["informe_validacion"].write_text(report.to_markdown(), encoding="utf-8")
    return paths

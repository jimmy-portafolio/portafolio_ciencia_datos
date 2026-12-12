"""Registro de transformaciones (trazabilidad).

Cada operación que se aplica queda como una fila: qué módulo, sobre qué columna,
con qué parámetros y a cuántas filas afectó. Sirve para responder después:
"¿qué se le hizo exactamente a la columna X?".

Privacidad: se guardan cantidades, nombres de columnas y parámetros. No se
guardan valores de filas individuales.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

DATASET_LEVEL = "(dataset completo)"


@dataclass
class TransformRecord:
    step: int
    module: str
    column: str
    operation: str
    params: dict[str, Any]
    rows_affected: int | None
    detail: str
    timestamp: str


@dataclass
class TransformLog:
    records: list[TransformRecord] = field(default_factory=list)

    def add(
        self,
        module: str,
        operation: str,
        column: str | None = None,
        params: dict[str, Any] | None = None,
        rows_affected: int | None = None,
        detail: str = "",
    ) -> TransformRecord:
        record = TransformRecord(
            step=len(self.records) + 1,
            module=module,
            column=column if column is not None else DATASET_LEVEL,
            operation=operation,
            params=params or {},
            rows_affected=rows_affected,
            detail=detail,
            timestamp=datetime.now().isoformat(timespec="seconds"),
        )
        self.records.append(record)
        return record

    def __len__(self) -> int:
        return len(self.records)

    def to_dataframe(self) -> pd.DataFrame:
        columns = ["step", "module", "column", "operation", "params", "rows_affected", "detail", "timestamp"]
        if not self.records:
            return pd.DataFrame(columns=columns)
        rows = []
        for r in self.records:
            row = asdict(r)
            row["params"] = json.dumps(r.params, ensure_ascii=False, default=str, sort_keys=True)
            rows.append(row)
        return pd.DataFrame(rows, columns=columns)

    def operations_by_column(self) -> dict[str, list[str]]:
        """Qué operaciones se aplicaron a cada columna (en orden)."""
        result: dict[str, list[str]] = {}
        for r in self.records:
            result.setdefault(r.column, []).append(r.operation)
        return result

    def save_csv(self, path: Path) -> None:
        # utf-8-sig: Excel en Windows muestra bien las tildes.
        self.to_dataframe().to_csv(path, index=False, encoding="utf-8-sig")

    def save_json(self, path: Path) -> None:
        payload = [asdict(r) for r in self.records]
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

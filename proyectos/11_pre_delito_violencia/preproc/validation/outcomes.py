"""Resultados de la validación: hallazgos, severidades y la excepción que detiene el proceso (ERROR)."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from preproc.utils.errors import PreprocError

ERROR, WARNING, REVIEW = "ERROR", "WARNING", "REVIEW"
SEVERITY_ORDER = {ERROR: 0, WARNING: 1, REVIEW: 2}


class ValidationError(PreprocError):
    """Una regla con severidad ERROR no se cumple: el proceso se detiene (después de guardar el informe)."""


@dataclass
class Finding:
    """Una regla evaluada que NO se cumplió (o que no se pudo evaluar).

    ``rows`` guarda las etiquetas de índice de las filas que fallan (vacío si la regla no señala filas concretas).
    Los registros (logs) solo reciben las cantidades; las filas se escriben solo en los informes.
    """

    rule_id: str
    kind: str
    severity: str
    dataset: str
    column: str
    description: str
    n_failed: int
    detail: str = ""
    rows: list = field(default_factory=list)
    evaluated: bool = True
    cols: list = field(default_factory=list)          # columnas que intervienen (para mostrar sus valores en el informe, si se pide)


@dataclass
class Evaluation:
    """Resultado de validar un dataset (o la validación previa)."""

    dataset: str
    n_rows: int
    n_rules: int = 0
    findings: list[Finding] = field(default_factory=list)
    passed: list[tuple[str, str, str, str]] = field(default_factory=list)  # (rule_id, kind, column, description)

    def by_severity(self, severity: str) -> list[Finding]:
        return [f for f in self.findings if f.severity == severity]

    def counts(self) -> dict[str, int]:
        return {sev: len(self.by_severity(sev)) for sev in (ERROR, WARNING, REVIEW)}


def findings_table(evaluations: list[Evaluation]) -> pd.DataFrame:
    """Una fila por regla evaluada (cumplida o no). Sin valores de datos."""
    rows: list[dict] = []
    for ev in evaluations:
        for f in ev.findings:
            rows.append({"dataset": ev.dataset, "regla": f.rule_id, "tipo": f.kind, "columna": f.column, "severidad": f.severity,
                         "resultado": "NO CUMPLE" if f.evaluated else "NO SE PUDO EVALUAR", "filas_que_fallan": f.n_failed,
                         "descripcion": f.description, "detalle": f.detail})
        for rule_id, kind, column, description in ev.passed:
            rows.append({"dataset": ev.dataset, "regla": rule_id, "tipo": kind, "columna": column, "severidad": "",
                         "resultado": "cumple", "filas_que_fallan": 0, "descripcion": description, "detalle": ""})
    cols = ["dataset", "regla", "tipo", "columna", "severidad", "resultado", "filas_que_fallan", "descripcion", "detalle"]
    table = pd.DataFrame(rows, columns=cols)
    if table.empty:
        return table
    order = table["resultado"].map({"NO CUMPLE": 0, "NO SE PUDO EVALUAR": 1, "cumple": 2})
    return table.assign(_o=order).sort_values(["dataset", "_o", "regla"], kind="stable").drop(columns="_o").reset_index(drop=True)


def review_labels(ev: Evaluation) -> dict:
    """Etiqueta de índice de cada fila señalada por una regla REVIEW -> lista de (regla, columnas)."""
    out: dict = {}
    for f in ev.by_severity(REVIEW):
        for label in f.rows:
            out.setdefault(label, []).append((f.rule_id, f.cols or [f.column]))
    return out

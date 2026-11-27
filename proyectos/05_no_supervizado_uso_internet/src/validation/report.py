"""Estructura común para informar problemas encontrados durante la validación.

¿Para qué sirve este módulo?
----------------------------
Cada vez que la plantilla detecta algo raro (un valor faltante, una columna
constante, un algoritmo incompatible con los datos...) crea un objeto `Issue`
(un "hallazgo"). Todos los hallazgos se juntan en un `ValidationReport`.

Reglas de privacidad
--------------------
Un `Issue` NUNCA debe contener valores de los registros (por ejemplo, un nombre
o un salario concreto). Solo se permiten recuentos, nombres de columnas,
parámetros y metadatos. Así los logs y los informes son seguros de compartir.

Niveles de severidad
--------------------
- ERROR:   el problema impide ejecutar (todos los algoritmos o uno concreto).
- WARNING: la ejecución es posible, pero conviene que revises algo.
- INFO:    información útil, no requiere acción.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import pandas as pd

ERROR = "ERROR"
WARNING = "WARNING"
INFO = "INFO"

_SEVERITY_ORDER = {ERROR: 0, WARNING: 1, INFO: 2}


@dataclass
class Issue:
    """Un hallazgo de validación.

    Atributos
    ---------
    severity:
        ERROR, WARNING o INFO.
    code:
        Identificador corto y estable (por ejemplo ``NAN_IN_COLUMN``). Sirve
        para filtrar hallazgos y para las pruebas automáticas.
    message:
        Explicación en español de qué se encontró (sin valores de registros).
    recommendation:
        Qué hacer para resolverlo (por ejemplo, "corrígelo en preproc_template").
    column:
        Columna afectada, si el hallazgo es de una columna.
    algorithm:
        Algoritmo afectado. Si es ``None`` el hallazgo es global (afecta a
        todos los algoritmos).
    requires_user_decision:
        ``True`` cuando la plantilla NO puede decidir sola y necesita que el
        usuario elija (por ejemplo, qué hacer con una categoría de 300 niveles).
    """

    severity: str
    code: str
    message: str
    recommendation: str = ""
    column: str | None = None
    algorithm: str | None = None
    requires_user_decision: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ValidationReport:
    """Colección de hallazgos más un resumen numérico de la entrada."""

    issues: list[Issue] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    algorithm_status: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ alta
    def add(self, issue: Issue) -> None:
        self.issues.append(issue)

    def extend(self, issues) -> None:
        self.issues.extend(issues)

    # -------------------------------------------------------------- consultas
    def by_severity(self, severity: str) -> list[Issue]:
        return [i for i in self.issues if i.severity == severity]

    @property
    def errors(self) -> list[Issue]:
        return self.by_severity(ERROR)

    @property
    def warnings(self) -> list[Issue]:
        return self.by_severity(WARNING)

    @property
    def infos(self) -> list[Issue]:
        return self.by_severity(INFO)

    @property
    def global_errors(self) -> list[Issue]:
        """Errores que afectan a todos los algoritmos (no tienen algoritmo)."""
        return [i for i in self.errors if i.algorithm is None]

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)

    def codes(self, severity: str | None = None) -> set[str]:
        return {i.code for i in self.issues if severity is None or i.severity == severity}

    # ------------------------------------------------------------ exportación
    def to_dataframe(self) -> pd.DataFrame:
        columns = [
            "severity", "code", "column", "algorithm",
            "requires_user_decision", "message", "recommendation",
        ]
        if not self.issues:
            return pd.DataFrame(columns=columns)
        df = pd.DataFrame([i.to_dict() for i in self.issues])[columns]
        order = df["severity"].map(_SEVERITY_ORDER)
        return df.assign(_o=order).sort_values("_o", kind="stable").drop(columns="_o").reset_index(drop=True)

    def to_markdown(self, title: str = "Informe de validación de la entrada") -> str:
        """Genera un informe legible para una persona (Markdown)."""
        lines: list[str] = [f"# {title}", ""]
        s = self.summary
        if s:
            lines += ["## Resumen de la entrada", ""]
            for key, value in s.items():
                lines.append(f"- **{key}**: {value}")
            lines.append("")

        lines += [
            "## Resultado",
            "",
            f"- Errores: **{len(self.errors)}**",
            f"- Advertencias: **{len(self.warnings)}**",
            f"- Informaciones: **{len(self.infos)}**",
            "",
        ]

        if self.algorithm_status:
            lines += ["## Estado de los algoritmos habilitados", ""]
            lines += ["| Algoritmo | Estado | Motivo |", "|---|---|---|"]
            for alg, st in self.algorithm_status.items():
                lines.append(f"| {alg} | {st['status']} | {st['reason']} |")
            lines.append("")

        for severity, label in ((ERROR, "Errores"), (WARNING, "Advertencias"), (INFO, "Informaciones")):
            items = self.by_severity(severity)
            if not items:
                continue
            lines += [f"## {label}", ""]
            for i in items:
                where = []
                if i.column:
                    where.append(f"columna `{i.column}`")
                if i.algorithm:
                    where.append(f"algoritmo `{i.algorithm}`")
                where_txt = f" ({', '.join(where)})" if where else ""
                lines.append(f"- **[{i.code}]**{where_txt}: {i.message}")
                if i.recommendation:
                    lines.append(f"  - Qué hacer: {i.recommendation}")
                if i.requires_user_decision:
                    lines.append("  - Requiere una decisión tuya.")
            lines.append("")
        return "\n".join(lines)

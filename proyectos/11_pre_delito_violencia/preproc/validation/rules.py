"""Reglas de calidad -> esquema de Pandera -> hallazgos (Finding).

Se construye UN esquema de Pandera con todas las reglas del ``settings.yaml`` y se valida el dataset con
``lazy=True`` (junta TODOS los fallos en una sola pasada). Cada regla es un ``Check`` con un nombre único
(R001, R002, …) que sirve para saber qué regla produjo cada fallo y con qué severidad se trata.

Tipos de regla:
    por fila   rangos, valores_aceptados, identificadores_unicos, sin_infinitos, comparaciones
               -> Pandera devuelve QUÉ filas fallan (permite el resultado REVIEW)
    agregadas  columnas_obligatorias, minimo_filas, max_proporcion_nulos, tipos_esperados
               -> miran la columna o el dataset completo (solo ERROR o WARNING)

Los nulos NO hacen fallar las reglas por fila (un dato vacío no es "fuera de rango"); para eso está
``max_proporcion_nulos``.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pandas as pd
import pandera.pandas as pa

from preproc.utils.errors import PreprocError
from preproc.validation.outcomes import ERROR, REVIEW, WARNING, Evaluation, Finding

OPS: dict[str, Callable[[Any, Any], Any]] = {
    ">": operator.gt, "<": operator.lt, ">=": operator.ge, "<=": operator.le, "==": operator.eq, "!=": operator.ne,
}
TYPE_NAMES = {"numerica": "numérica", "categorica": "categórica", "temporal": "de fecha"}


@dataclass
class _Rule:
    id: str
    kind: str
    severity: str
    column: str
    description: str
    row_level: bool
    scope: str = "column"                 # "column" | "frame" | "required"
    check: pa.Check | None = None
    unevaluable: str = ""                 # motivo si no se puede evaluar (columna ausente, tipo incompatible)
    all_rows_fail: bool = False           # reglas agregadas: si fallan, "afectan" a toda la columna
    cols: tuple = ()                      # columnas que intervienen
    params: dict | None = None            # parámetros de la regla (para compararla con Great Expectations)


def _is_number_dtype(s: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def _is_date_dtype(s: pd.Series) -> bool:
    return pd.api.types.is_datetime64_any_dtype(s)


def _dtype_family(s: pd.Series) -> str:
    if _is_date_dtype(s):
        return "temporal"
    if _is_number_dtype(s):
        return "numerica"
    return "categorica"


def _wall(s: pd.Series) -> pd.Series:
    """Fechas sin zona (la hora que se ve en el reloj), para comparar sin errores de zona."""
    return s.dt.tz_localize(None) if getattr(s.dt, "tz", None) is not None else s


def _naive(ts: pd.Timestamp) -> pd.Timestamp:
    return ts.tz_localize(None) if ts.tzinfo is not None else ts


def _severity_when_unevaluable(severity: str) -> str:
    # Una regla REVIEW separa filas; si no se puede evaluar no hay filas que separar: se avisa como WARNING.
    return WARNING if severity == REVIEW else severity


class _Builder:
    def __init__(self, df: pd.DataFrame, dataset: str, exclude: frozenset[str] = frozenset()) -> None:
        self.df, self.dataset = df, dataset
        self.exclude = exclude          # columnas creadas por la plantilla: no entran en las reglas "para todas las columnas"
        self.rules: list[_Rule] = []

    def new(self, kind: str, severity: str, column: str, description: str, *, row_level: bool, scope: str = "column",
            check: pa.Check | None = None, unevaluable: str = "", all_rows_fail: bool = False, cols: tuple = (),
            params: dict | None = None) -> _Rule:
        rule_id = f"R{len(self.rules) + 1:03d}"
        if check is not None:
            check.name = rule_id
        rule = _Rule(rule_id, kind, severity, column, description, row_level, scope, check, unevaluable, all_rows_fail,
                     cols or (column,), params)
        self.rules.append(rule)
        return rule

    def missing(self, kind: str, severity: str, column: str, description: str, *, row_level: bool) -> None:
        self.new(kind, _severity_when_unevaluable(severity), column, description, row_level=row_level, scope="column",
                 unevaluable=f"la columna '{column}' no existe en el dataset validado ({self.dataset}).")


# ---------------------------------------------------------------------------------------------------------------------
def _add_rows_min(b: _Builder, spec: dict) -> None:
    node = spec.get("minimo_filas") or {}
    n = node.get("valor")
    if n is None:
        return
    b.new("minimo_filas", node.get("severidad", ERROR), "(dataset)", f"El dataset tiene al menos {n} fila(s).", row_level=False,
          scope="frame", check=pa.Check(lambda df, n=n: len(df) >= n, ignore_na=False), all_rows_fail=True, cols=(),
          params={"minimo": n})


def _add_nulls(b: _Builder, spec: dict) -> None:
    node = spec.get("max_proporcion_nulos") or {}
    severity = node.get("severidad", WARNING)
    default, per_col = node.get("por_defecto"), dict(node.get("por_columna") or {})
    plan: dict[str, float] = {}
    if default is not None:
        plan.update({c: default for c in b.df.columns if c not in per_col and c not in b.exclude})
    plan.update(per_col)
    for col, limit in plan.items():
        desc = f"'{col}' tiene como máximo {limit * 100:g} % de vacíos."
        if col not in b.df.columns:
            b.missing("nulos", severity, col, desc, row_level=False)
            continue
        b.new("nulos", severity, col, desc, row_level=False, params={"limite": limit},
              check=pa.Check(lambda s, limit=limit: True if len(s) == 0 else bool(s.isna().mean() <= limit), ignore_na=False))


def _add_ranges(b: _Builder, spec: dict) -> None:
    for col, node in (spec.get("rangos") or {}).items():
        lo, hi, severity = node.get("minimo"), node.get("maximo"), node.get("severidad", REVIEW)
        parts = ([f"≥ {lo}"] if lo is not None else []) + ([f"≤ {hi}"] if hi is not None else [])
        desc = f"'{col}' " + " y ".join(parts) + "."
        if col not in b.df.columns:
            b.missing("rango", severity, col, desc, row_level=True)
            continue
        series = b.df[col]
        bounds_are_dates = any(isinstance(v, str) for v in (lo, hi))
        if _is_date_dtype(series) and bounds_are_dates:
            lo_t = _naive(pd.Timestamp(lo)) if lo is not None else None
            hi_t = _naive(pd.Timestamp(hi)) if hi is not None else None

            def fn(s, lo_t=lo_t, hi_t=hi_t):
                w = _wall(s)
                ok = pd.Series(True, index=s.index)
                if lo_t is not None:
                    ok &= w >= lo_t
                if hi_t is not None:
                    ok &= w <= hi_t
                return ok
        elif _is_number_dtype(series) and not bounds_are_dates:
            def fn(s, lo=lo, hi=hi):
                ok = pd.Series(True, index=s.index)
                if lo is not None:
                    ok &= s >= lo
                if hi is not None:
                    ok &= s <= hi
                return ok
        else:
            if _is_date_dtype(series):
                reason = f"'{col}' es de fecha, pero los límites del rango son números. Para esta columna escribe fechas entre comillas."
            elif _is_number_dtype(series):
                reason = f"'{col}' es numérica, pero los límites del rango son fechas. Para esta columna escribe números."
            else:
                reason = f"'{col}' no es numérica ni de fecha; un rango no tiene sentido. Usa valores_aceptados."
            b.new("rango", _severity_when_unevaluable(severity), col, desc, row_level=True, unevaluable=reason)
            continue
        b.new("rango", severity, col, desc, row_level=True, check=pa.Check(fn, ignore_na=True),
              params={"minimo": lo, "maximo": hi, "es_fecha": bounds_are_dates})


def _add_accepted(b: _Builder, spec: dict) -> None:
    for col, node in (spec.get("valores_aceptados") or {}).items():
        values, severity = list(node["valores"]), node.get("severidad", WARNING)
        desc = f"'{col}' solo toma uno de {len(values)} valor(es) aceptado(s)."
        if col not in b.df.columns:
            b.missing("valores_aceptados", severity, col, desc, row_level=True)
            continue
        b.new("valores_aceptados", severity, col, desc, row_level=True, params={"valores": values},
              check=pa.Check(lambda s, values=values: s.isin(values), ignore_na=True))


def _add_unique(b: _Builder, spec: dict) -> None:
    node = spec.get("identificadores_unicos") or {}
    severity = node.get("severidad", ERROR)
    for col in node.get("columnas", []) or []:
        desc = f"'{col}' no tiene valores repetidos."
        if col not in b.df.columns:
            b.missing("unico", severity, col, desc, row_level=True)
            continue
        b.new("unico", severity, col, desc, row_level=True, check=pa.Check(lambda s: ~s.duplicated(keep=False), ignore_na=True))


def _add_types(b: _Builder, spec: dict) -> None:
    node = spec.get("tipos_esperados") or {}
    severity = node.get("severidad", ERROR)
    for col, expected in (node.get("por_columna") or {}).items():
        desc = f"'{col}' es {TYPE_NAMES[expected]}."
        if col not in b.df.columns:
            b.missing("tipo", severity, col, desc, row_level=False)
            continue
        b.new("tipo", severity, col, desc, row_level=False, all_rows_fail=True,
              check=pa.Check(lambda s, expected=expected: _dtype_family(s) == expected, ignore_na=False))


def _add_infinities(b: _Builder, spec: dict) -> None:
    node = spec.get("sin_infinitos") or {}
    if not node.get("activar"):
        return
    severity = node.get("severidad", ERROR)
    cols = list(node.get("columnas") or []) or [c for c in b.df.columns if _is_number_dtype(b.df[c]) and c not in b.exclude]
    for col in cols:
        desc = f"'{col}' no tiene infinitos."
        if col not in b.df.columns:
            b.missing("infinitos", severity, col, desc, row_level=True)
        elif not _is_number_dtype(b.df[col]):
            b.new("infinitos", _severity_when_unevaluable(severity), col, desc, row_level=True,
                  unevaluable=f"'{col}' no es numérica ({TYPE_NAMES[_dtype_family(b.df[col])]}); no puede tener infinitos.")
        else:
            b.new("infinitos", severity, col, desc, row_level=True,
                  check=pa.Check(lambda s: ~np.isinf(s.astype("float64")), ignore_na=True))


def _add_comparisons(b: _Builder, spec: dict) -> None:
    for item in spec.get("comparaciones") or []:
        left, op, right, severity = item["izquierda"], item["operador"], item["derecha"], item.get("severidad", REVIEW)
        label, desc = f"{left} {op} {right}", f"En cada fila, '{left}' {op} '{right}'."
        absent = [c for c in (left, right) if c not in b.df.columns]
        if absent:
            b.new("comparacion", _severity_when_unevaluable(severity), label, desc, row_level=True, cols=(left, right),
                  unevaluable=f"la columna '{absent[0]}' no existe en el dataset validado ({b.dataset}).")
            continue
        l_ser, r_ser = b.df[left], b.df[right]
        both_num = _is_number_dtype(l_ser) and _is_number_dtype(r_ser)
        both_date = _is_date_dtype(l_ser) and _is_date_dtype(r_ser)
        if not (both_num or both_date):
            b.new("comparacion", _severity_when_unevaluable(severity), label, desc, row_level=True,
                  unevaluable="solo se comparan dos columnas numéricas o dos de fecha "
                              f"('{left}' es {TYPE_NAMES[_dtype_family(l_ser)]} y '{right}' es {TYPE_NAMES[_dtype_family(r_ser)]}).")
            continue

        def fn(df, left=left, right=right, op=op, both_date=both_date):
            a, c = df[left], df[right]
            if both_date:
                a, c = _wall(a), _wall(c)
            return OPS[op](a, c) | a.isna() | c.isna()          # una fila con un dato vacío no se puede comparar: no falla

        b.new("comparacion", severity, label, desc, row_level=True, scope="frame", check=pa.Check(fn, ignore_na=False),
              cols=(left, right))


def _add_required(b: _Builder, spec: dict) -> None:
    node = spec.get("columnas_obligatorias") or {}
    severity = node.get("severidad", ERROR)
    for col in node.get("columnas", []) or []:
        b.new("columna_obligatoria", severity, col, f"La columna '{col}' existe.", row_level=False, scope="required")


# ---------------------------------------------------------------------------------------------------------------------
def build_rules(df: pd.DataFrame, spec: dict, dataset: str, *, mode: str, exclude: frozenset[str] = frozenset()) -> list[_Rule]:
    """``mode='previa'``: columnas obligatorias y mínimo de filas. ``mode='final'``: el resto de reglas de calidad.

    ``exclude``: columnas que creó la plantilla (indicadores, one-hot…): no entran en las reglas que valen "para todas las columnas".
    """
    b = _Builder(df, dataset, exclude)
    if mode == "previa":
        _add_required(b, spec)
        _add_rows_min(b, spec)
    else:
        _add_rows_min(b, spec)
        _add_nulls(b, spec)
        _add_ranges(b, spec)
        _add_accepted(b, spec)
        _add_unique(b, spec)
        _add_types(b, spec)
        _add_infinities(b, spec)
        _add_comparisons(b, spec)
    return b.rules


def _labels(index_values: pd.Series, df_index: pd.Index) -> list:
    clean = index_values.dropna().drop_duplicates()
    if pd.api.types.is_integer_dtype(df_index.dtype):
        clean = clean.astype("int64")
    return clean.tolist()


def _run_pandera(df: pd.DataFrame, rules: list[_Rule]) -> pd.DataFrame:
    """Valida con Pandera (lazy=True) y devuelve la tabla de fallos (vacía si todo cumple)."""
    columns: dict[str, list[pa.Check]] = {}
    required: list[str] = []
    frame_checks: list[pa.Check] = []
    for r in rules:
        if r.unevaluable:
            continue
        if r.scope == "required":
            required.append(r.column)
        elif r.scope == "frame":
            frame_checks.append(r.check)
        else:
            columns.setdefault(r.column, []).append(r.check)
    schema = pa.DataFrameSchema(
        columns={**{c: pa.Column(required=False, nullable=True, checks=chk) for c, chk in columns.items()},
                 **{c: pa.Column(required=True, nullable=True) for c in required if c not in columns}},
        checks=frame_checks, strict=False, coerce=False)
    try:
        schema.validate(df, lazy=True)
    except pa.errors.SchemaErrors as exc:
        return exc.failure_cases
    except Exception as exc:  # noqa: BLE001 — cualquier otro fallo de Pandera se explica en español
        raise PreprocError(f"Pandera no pudo evaluar las reglas de validación: {type(exc).__name__}: {exc}") from exc
    return pd.DataFrame(columns=["schema_context", "column", "check", "check_number", "failure_case", "index"])


def evaluate(df: pd.DataFrame, spec: dict, dataset: str, *, mode: str = "final",
             exclude: frozenset[str] = frozenset()) -> tuple[Evaluation, list[_Rule]]:
    rules = build_rules(df, spec, dataset, mode=mode, exclude=exclude)
    ev = Evaluation(dataset=dataset, n_rows=int(df.shape[0]), n_rules=len(rules))
    if not rules:
        return ev, rules
    failures = _run_pandera(df, rules)
    by_check = {name: grp for name, grp in failures.groupby("check", sort=False)} if len(failures) else {}
    missing_required = set(failures.loc[failures["check"] == "column_in_dataframe", "failure_case"].astype(str)) if len(failures) else set()

    for r in rules:
        if r.unevaluable:
            ev.findings.append(Finding(r.id, r.kind, r.severity, dataset, r.column, r.description, 0, r.unevaluable, evaluated=False))
            continue
        if r.scope == "required":
            if r.column in missing_required:
                ev.findings.append(Finding(r.id, r.kind, r.severity, dataset, r.column, r.description, 0,
                                           "la columna no está en el dataset."))
            else:
                ev.passed.append((r.id, r.kind, r.column, r.description))
            continue
        grp = by_check.get(r.id)
        if grp is None or grp.empty:
            ev.passed.append((r.id, r.kind, r.column, r.description))
            continue
        rows = _labels(grp["index"], df.index) if r.row_level else []
        n = len(rows) if r.row_level else (ev.n_rows if r.all_rows_fail else int(df[r.column].isna().sum()))
        ev.findings.append(Finding(r.id, r.kind, r.severity, dataset, r.column, r.description, n, _detail(r, df, n), rows,
                                   cols=list(r.cols)))
    return ev, rules


def _detail(r: _Rule, df: pd.DataFrame, n: int) -> str:
    """Texto corto con cantidades (nunca valores de los datos)."""
    total = len(df)
    if r.kind == "nulos":
        return f"{n} vacío(s) de {total} fila(s) ({(n / total * 100 if total else 0):.1f} %)."
    if r.kind == "tipo":
        return f"es {TYPE_NAMES[_dtype_family(df[r.column])]}."
    if r.kind == "minimo_filas":
        return f"el dataset tiene {total} fila(s)."
    return f"{n} fila(s) no cumplen ({(n / total * 100 if total else 0):.1f} %)."

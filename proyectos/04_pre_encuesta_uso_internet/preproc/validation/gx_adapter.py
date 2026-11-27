"""Adaptador OPCIONAL de Great Expectations (segunda opinión).

Pandera decide el resultado (ERROR / WARNING / REVIEW). Si activas ``validacion.great_expectations.activar``, las reglas
que Great Expectations sabe expresar se vuelven a evaluar con esa biblioteca y se comparan con el resultado de Pandera.
Si no coinciden, se avisa (suele ser un caso de borde: por ejemplo, un límite exactamente igual al dato).

Great Expectations no viene instalado por defecto: ``pip install great-expectations``.
No se traducen: tipos, infinitos, comparaciones entre columnas ni rangos de fechas (aparecen como "no comparada").
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import warnings

import pandas as pd

from preproc.utils.errors import PreprocError
from preproc.validation.outcomes import Evaluation
from preproc.validation.rules import _Rule

INSTALL_HINT = "Instálalo con:  python -m pip install great-expectations  (o pon validacion.great_expectations.activar: false)."


def gx_available() -> bool:
    return importlib.util.find_spec("great_expectations") is not None


def require_gx() -> None:
    if not gx_available():
        raise PreprocError("validacion.great_expectations.activar está en true, pero Great Expectations no está instalado. " + INSTALL_HINT)


def _expectation(gx, rule: _Rule):
    """La expectativa equivalente, o None si no se sabe traducir."""
    p, e = rule.params or {}, gx.expectations
    if rule.kind == "rango" and not p.get("es_fecha"):
        return e.ExpectColumnValuesToBeBetween(column=rule.column, min_value=p["minimo"], max_value=p["maximo"])
    if rule.kind == "valores_aceptados":
        return e.ExpectColumnValuesToBeInSet(column=rule.column, value_set=list(p["valores"]))
    if rule.kind == "unico":
        return e.ExpectColumnValuesToBeUnique(column=rule.column)
    if rule.kind == "nulos":
        return e.ExpectColumnValuesToNotBeNull(column=rule.column, mostly=1 - p["limite"])
    if rule.kind == "minimo_filas":
        return e.ExpectTableRowCountToBeBetween(min_value=p["minimo"])
    return None


def compare_with_gx(df: pd.DataFrame, rules: list[_Rule], evaluation: Evaluation) -> pd.DataFrame:
    """Tabla regla por regla: ¿Pandera y Great Expectations dicen lo mismo?"""
    require_gx()
    import great_expectations as gx

    failed = {f.rule_id: f for f in evaluation.findings}
    env_before = os.environ.get("TQDM_DISABLE")
    os.environ["TQDM_DISABLE"] = "1"
    rows: list[dict] = []
    try:
        with warnings.catch_warnings(), contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            warnings.simplefilter("ignore")
            context = gx.get_context(mode="ephemeral")
            asset = context.data_sources.add_pandas("preproc").add_dataframe_asset("dataset")
            batch = asset.add_batch_definition_whole_dataframe("completo").get_batch(batch_parameters={"dataframe": df})
            for rule in rules:
                base = {"dataset": evaluation.dataset, "regla": rule.id, "tipo": rule.kind, "columna": rule.column}
                finding = failed.get(rule.id)
                pandera_ok = finding is None
                expectation = None if rule.unevaluable else _expectation(gx, rule)
                if expectation is None:
                    rows.append({**base, "pandera": "—" if rule.unevaluable else ("cumple" if pandera_ok else "NO CUMPLE"),
                                 "great_expectations": "no comparada", "coinciden": ""})
                    continue
                result = batch.validate(expectation)
                gx_ok = bool(result.success)
                rows.append({**base, "pandera": "cumple" if pandera_ok else "NO CUMPLE",
                             "great_expectations": "cumple" if gx_ok else "NO CUMPLE",
                             "coinciden": "sí" if gx_ok == pandera_ok else "NO"})
    finally:
        if env_before is None:
            os.environ.pop("TQDM_DISABLE", None)
        else:
            os.environ["TQDM_DISABLE"] = env_before
    return pd.DataFrame(rows, columns=["dataset", "regla", "tipo", "columna", "pandera", "great_expectations", "coinciden"])

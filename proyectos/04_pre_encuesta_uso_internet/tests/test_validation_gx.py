"""Adaptador opcional de Great Expectations (Fase 7). Las pruebas que lo usan de verdad se saltan si no está instalado."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from preproc.core.pipeline import run_pipeline
from preproc.utils.errors import PreprocError
from preproc.validation import gx_adapter, stage
from preproc.validation.rules import evaluate

needs_gx = pytest.mark.skipif(not gx_adapter.gx_available(), reason="Great Expectations no está instalado (es opcional)")

DF = pd.DataFrame({"a": [1.0, 2.0, 500.0, np.nan], "e": ["x", "y", "z", "x"], "id": [1, 2, 2, 3], "f": pd.to_datetime(["2025-01-01"] * 4)})


def _compare(spec):
    ev, rules = evaluate(DF, spec, "limpio")
    return gx_adapter.compare_with_gx(DF, rules, ev).set_index("regla")


def test_require_gx_sin_instalar(monkeypatch):
    monkeypatch.setattr(gx_adapter, "gx_available", lambda: False)
    with pytest.raises(PreprocError) as exc:
        gx_adapter.require_gx()
    assert "python -m pip install great-expectations" in str(exc.value)


@needs_gx
def test_reglas_que_se_comparan_y_coinciden():
    t = _compare({"rangos": {"a": {"minimo": 0, "maximo": 100}}, "valores_aceptados": {"e": {"valores": ["x", "y"]}},
                  "identificadores_unicos": {"columnas": ["id"]}, "max_proporcion_nulos": {"por_columna": {"a": 0.5}},
                  "minimo_filas": {"valor": 2}})
    assert set(t["coinciden"]) == {"sí"}
    assert t.loc["R002", ["pandera", "great_expectations"]].tolist() == ["cumple", "cumple"]        # nulos 25 % <= 50 %
    assert t.loc["R003", ["pandera", "great_expectations"]].tolist() == ["NO CUMPLE", "NO CUMPLE"]  # rango: 500
    assert t.loc["R005", ["pandera", "great_expectations"]].tolist() == ["NO CUMPLE", "NO CUMPLE"]  # id repetido


@needs_gx
def test_reglas_sin_equivalente_quedan_como_no_comparadas():
    t = _compare({"tipos_esperados": {"por_columna": {"a": "numerica"}}, "sin_infinitos": {"activar": True},
                  "comparaciones": [{"izquierda": "a", "operador": "<", "derecha": "id"}], "rangos": {"nope": {"minimo": 0}}})
    assert set(t["great_expectations"]) == {"no comparada"} and set(t["coinciden"]) == {""}
    assert t.loc["R001", "pandera"] == "—"                                    # la regla no se pudo evaluar (columna ausente)


@needs_gx
def test_rango_de_fechas_no_se_compara():
    t = _compare({"rangos": {"f": {"minimo": "2025-01-01"}}})
    assert t["great_expectations"].tolist() == ["no comparada"]


@needs_gx
def test_no_deja_la_variable_tqdm_cambiada(monkeypatch):
    monkeypatch.delenv("TQDM_DISABLE", raising=False)
    _compare({"minimo_filas": {"valor": 1}})
    import os
    assert "TQDM_DISABLE" not in os.environ
    monkeypatch.setenv("TQDM_DISABLE", "0")
    _compare({"minimo_filas": {"valor": 1}})
    assert os.environ["TQDM_DISABLE"] == "0"


def test_una_discrepancia_se_avisa_como_warning(make_project, monkeypatch):
    monkeypatch.setattr(gx_adapter, "gx_available", lambda: True)
    fake = lambda df, rules, ev: pd.DataFrame([{"dataset": ev.dataset, "regla": "R001", "tipo": "rango", "columna": "edad",
                                                "pandera": "cumple", "great_expectations": "NO CUMPLE", "coinciden": "NO"}])
    monkeypatch.setattr(stage, "compare_with_gx", fake)
    cfg, root = make_project({"limpieza": {"activar": True}, "validacion": {"activar": True, "rangos": {"edad": {"minimo": 0}},
                                                                            "great_expectations": {"activar": True}}})
    r = run_pipeline(cfg, base_dir=root)
    import json
    s = json.loads((r.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))
    assert r.status == "OK" and any("no coinciden en la regla R001" in w for w in s["advertencias"])
    assert (r.run_dir / "reportes" / "validacion_great_expectations.csv").exists()


@needs_gx
def test_una_discrepancia_real_se_marca_como_NO():
    ev, rules = evaluate(DF, {"rangos": {"a": {"minimo": 0, "maximo": 100}}}, "limpio")
    assert len(ev.findings) == 1                       # Pandera: no cumple (500)
    ev.findings.clear()                                # simulamos que Pandera dijo "cumple"
    t = gx_adapter.compare_with_gx(DF, rules, ev)
    assert t["pandera"].tolist() == ["cumple"] and t["great_expectations"].tolist() == ["NO CUMPLE"] and t["coinciden"].tolist() == ["NO"]

"""Validación del YAML de reportes de la Fase 8."""

from __future__ import annotations

import copy

import pytest

from preproc.config.defaults import DEFAULTS, deep_merge
from preproc.config.schema import validate_settings
from preproc.utils.errors import ConfigError


def _cfg(**blocks):
    base = copy.deepcopy(DEFAULTS)
    base["dataset"] = {**base["dataset"], "ruta": "datos/x.csv"}
    return deep_merge(base, blocks)


def _problems(**blocks) -> str:
    with pytest.raises(ConfigError) as exc:
        validate_settings(_cfg(**blocks))
    return "\n".join(exc.value.problems)


def test_defaults_seguros_y_validos():
    assert DEFAULTS["reportes"]["diagnostico_final"] is False and DEFAULTS["reportes"]["html"] == {"activar": False}
    assert DEFAULTS["exportacion"]["generar"]["reporte_final"] is False
    validate_settings(_cfg())


def test_html_exige_reporte_final():
    p = _problems(reportes={"html": {"activar": True}})
    assert "reportes.html.activar" in p and "reporte_final" in p


def test_html_con_reporte_final_es_valido():
    validate_settings(_cfg(reportes={"html": {"activar": True}}, exportacion={"generar": {"reporte_final": True}}))


def test_html_apagado_no_exige_nada():
    validate_settings(_cfg(reportes={"html": {"activar": False}}, exportacion={"generar": {"reporte_final": False}}))


def test_diagnostico_final_debe_ser_booleano():
    assert "diagnostico_final" in _problems(reportes={"diagnostico_final": "si"})


def test_clave_desconocida_en_html():
    assert "activar" in _problems(reportes={"html": {"activarr": True}})

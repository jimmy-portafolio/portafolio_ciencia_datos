"""Validación del YAML del módulo temporal (Fase 6): mensajes claros y todos los problemas juntos."""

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


def _ok(**blocks):
    validate_settings(_cfg(**blocks))


def _fechas(por_columna=None, **node):
    return {"limpieza": {"activar": True, "fechas": {"activar": True, "por_columna": por_columna or {}, **node}}}


class TestDefaultsSeguros:

    def test_defaults_validos(self):
        _ok()


class TestFechas:
    def test_ejemplo_completo_valido(self):
        _ok(**_fechas({"f": {"formato": "%d/%m/%Y", "zona_horaria": "America/La_Paz", "rango_esperado": ["2025-01-01", None],
                             "accion_fuera_de_rango": "a_nulo", "marcar_invalidas": False, "frecuencia": "diaria"}},
                      clave_temporal=["f", "g"], duplicados_clave="marcar", agrupar_por=["g"]))

    def test_clave_desconocida_con_sugerencia(self):
        assert "¿Quisiste decir 'formato'" in _problems(**_fechas({"f": {"formatos": "%Y"}}))

    def test_formato_sin_simbolos_o_con_directiva_mala(self):
        assert "no parece un formato" in _problems(**_fechas({"f": {"formato": "yyyy-mm-dd"}}))
        assert "formato no válido" in _problems(**_fechas({"f": {"formato": "%Y-%Q"}}))

    def test_zona_desconocida(self):
        assert "no es una zona horaria conocida" in _problems(**_fechas({"f": {"formato": "%Y", "zona_horaria": "Marte/Olympus"}}))

    @pytest.mark.parametrize("rng,msg", [
        (["2025-01-01"], "lista de 2 elementos"),
        ([20250101, "2025-12-31"], "texto entre comillas"),
        (["2025-13-45", "2025-12-31"], "no es una fecha válida"),
        ([None, None], "no hay nada que comprobar"),
        (["2026-01-01", "2025-01-01"], "posterior al máximo"),
    ])
    def test_rango_invalido(self, rng, msg):
        assert msg in _problems(**_fechas({"f": {"formato": "%Y-%m-%d", "rango_esperado": rng}}))

    def test_accion_sin_rango(self):
        assert "falta 'rango_esperado'" in _problems(**_fechas({"f": {"formato": "%Y", "accion_fuera_de_rango": "marcar"}}))

    def test_acciones_y_frecuencias_permitidas(self):
        assert "accion_fuera_de_rango" in _problems(**_fechas({"f": {"formato": "%Y", "rango_esperado": ["2020", None], "accion_fuera_de_rango": "borrar"}}))
        assert "frecuencia" in _problems(**_fechas({"f": {"formato": "%Y", "frecuencia": "quincenal"}}))
        assert "duplicados_clave" in _problems(**_fechas(duplicados_clave="eliminar"))  # aquí nunca se borra

    def test_todos_los_problemas_juntos(self):
        text = _problems(**_fechas({"f": {"formato": "xx"}, "g": {"zona_horaria": "Nada/Nada"}, "h": 3}))
        assert text.count("\n") >= 2 and "limpieza.fechas.por_columna.f.formato" in text and "por_columna.g.zona_horaria" in text \
            and "por_columna.h" in text


class TestCruces:
    def _vars(self, **roles):
        return {"variables": {"numericas": [], "categoricas": [], "temporales": [], "identificadoras": [], **roles}}

    def test_columna_declarada_numerica_no_puede_ser_fecha(self):
        text = _problems(**self._vars(numericas=["f"]), **_fechas({"f": {"formato": "%Y"}}))
        assert "variables.numericas" in text and "tratamiento de fecha" in text


    def test_no_se_convierte_a_numero_y_a_fecha_a_la_vez(self):
        cfg = {"limpieza": {"activar": True, "conversion_numerica": {"activar": True, "por_columna": {"f": {}}},
                            "fechas": {"activar": True, "por_columna": {"f": {"formato": "%Y"}}}}}
        assert "no puede convertirse a número y a fecha a la vez" in _problems(**cfg)


    def test_reporte_temporal_es_booleano(self):
        assert "reporte_temporal" in _problems(exportacion={"generar": {"reporte_temporal": "si"}})

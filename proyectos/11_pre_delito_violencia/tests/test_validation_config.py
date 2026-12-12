"""Validación del YAML del bloque ``validacion`` (Fase 7): mensajes claros y todos los problemas juntos."""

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


def _v(**node):
    return {"validacion": {"activar": True, **node}, "limpieza": {"activar": True}}


class TestDefaults:
    def test_defaults_seguros(self):
        v = DEFAULTS["validacion"]
        assert v["activar"] is False and v["aplicar_a"] is None
        assert v["exportar_si_hay_error"] is False            # un ERROR no exporta datasets procesados
        assert v["marcar_filas_en_dataset"] is True
        assert v["incluir_valores_en_reporte"] is False        # privacidad: por defecto no se muestran valores
        assert v["great_expectations"] == {"activar": False}
        assert DEFAULTS["exportacion"]["generar"]["resultados_validacion"] is True

    def test_defaults_validos(self):
        _ok()

    def test_ejemplo_completo_valido(self):
        _ok(**_v(
            columnas_obligatorias={"columnas": ["a"], "severidad": "ERROR"}, minimo_filas={"valor": 10, "severidad": "WARNING"},
            max_proporcion_nulos={"por_defecto": 0.2, "por_columna": {"a": 0.05}, "severidad": "WARNING"},
            rangos={"edad": {"minimo": 0, "maximo": 120, "severidad": "REVIEW"}, "f": {"minimo": "2025-01-01"}},
            valores_aceptados={"e": {"valores": ["A", "B"]}, "n": {"valores": [1, 2]}},
            identificadores_unicos={"columnas": ["id"], "severidad": "ERROR"}, tipos_esperados={"por_columna": {"edad": "numerica"}},
            sin_infinitos={"activar": True, "columnas": ["x"]},
            comparaciones=[{"izquierda": "a", "operador": ">=", "derecha": "b", "severidad": "REVIEW"}],
            aplicar_a=["limpio"], great_expectations={"activar": False}))


class TestEstructura:
    def test_clave_desconocida_con_sugerencia(self):
        assert "¿Quisiste decir 'rangos'" in _problems(**_v(rangoz={}))

    def test_clave_desconocida_dentro_de_un_rango(self):
        assert "minimo" in _problems(**_v(rangos={"a": {"minimmo": 1, "maximo": 2}}))

    def test_bool_en_flags(self):
        p = _problems(**_v(exportar_si_hay_error="si", marcar_filas_en_dataset=1))
        assert "exportar_si_hay_error" in p and "marcar_filas_en_dataset" in p

    def test_varios_problemas_juntos(self):
        p = _problems(**_v(rangos={"a": {"minimo": 5, "maximo": 1}}, minimo_filas={"valor": -1}, aplicar_a="otro"))
        assert "mayor que 'maximo'" in p and "minimo_filas" in p and "aplicar_a" in p


class TestSeveridades:
    @pytest.mark.parametrize("node", [
        {"max_proporcion_nulos": {"por_defecto": 0.1, "severidad": "REVIEW"}},
        {"tipos_esperados": {"por_columna": {"a": "numerica"}, "severidad": "REVIEW"}},
        {"columnas_obligatorias": {"columnas": ["a"], "severidad": "REVIEW"}},
        {"minimo_filas": {"valor": 1, "severidad": "REVIEW"}},
    ])
    def test_review_se_rechaza_en_reglas_agregadas(self, node):
        assert "REVIEW separa FILAS" in _problems(**_v(**node))

    @pytest.mark.parametrize("node", [
        {"rangos": {"a": {"minimo": 0, "severidad": "REVIEW"}}},
        {"valores_aceptados": {"a": {"valores": ["x"], "severidad": "REVIEW"}}},
        {"identificadores_unicos": {"columnas": ["a"], "severidad": "REVIEW"}},
        {"sin_infinitos": {"activar": True, "severidad": "REVIEW"}},
        {"comparaciones": [{"izquierda": "a", "operador": "<", "derecha": "b", "severidad": "REVIEW"}]},
    ])
    def test_review_vale_en_reglas_por_fila(self, node):
        _ok(**_v(**node))

    def test_severidad_inventada(self):
        assert "severidad" in _problems(**_v(rangos={"a": {"minimo": 0, "severidad": "GRAVE"}}))

    def test_severidad_en_minusculas_se_rechaza(self):
        assert "severidad" in _problems(**_v(minimo_filas={"valor": 1, "severidad": "error"}))


class TestRangos:
    def test_sin_limites(self):
        assert "falta 'minimo' o 'maximo'" in _problems(**_v(rangos={"a": {}}))

    def test_minimo_mayor_que_maximo(self):
        assert "mayor que 'maximo'" in _problems(**_v(rangos={"a": {"minimo": 10, "maximo": 1}}))

    def test_minimo_igual_a_maximo_es_valido(self):
        _ok(**_v(rangos={"a": {"minimo": 5, "maximo": 5}, "f": {"minimo": "2025-01-01", "maximo": "2025-01-01"}}))

    def test_fechas_invertidas(self):
        assert "mayor que 'maximo'" in _problems(**_v(rangos={"f": {"minimo": "2026-01-01", "maximo": "2025-01-01"}}))

    def test_tipos_mezclados(self):
        assert "del mismo tipo" in _problems(**_v(rangos={"f": {"minimo": 1, "maximo": "2025-01-01"}}))

    def test_fecha_invalida(self):
        assert "no es una fecha válida" in _problems(**_v(rangos={"f": {"minimo": "no-es-fecha"}}))

    def test_booleano_como_limite(self):
        assert "número o una fecha" in _problems(**_v(rangos={"a": {"minimo": True}}))

    def test_infinito_como_limite(self):
        assert "finito" in _problems(**_v(rangos={"a": {"maximo": float("inf")}}))

    def test_bloque_no_es_diccionario(self):
        assert "debe ser un bloque" in _problems(**_v(rangos={"a": 5}))


class TestValoresAceptados:
    def test_si_no_sin_comillas_se_leen_como_booleanos(self):
        p = _problems(**_v(valores_aceptados={"a": {"valores": [True, False]}}))
        assert "entre comillas" in p and "verdadero/falso" in p

    def test_lista_vacia(self):
        assert "lista no vacía" in _problems(**_v(valores_aceptados={"a": {"valores": []}}))

    def test_mezcla_de_textos_y_numeros(self):
        assert "mezcla textos y números" in _problems(**_v(valores_aceptados={"a": {"valores": ["x", 1]}}))

    def test_falta_valores(self):
        assert "valores" in _problems(**_v(valores_aceptados={"a": {"severidad": "WARNING"}}))


class TestNulosTiposYOtros:
    def test_proporcion_fuera_de_0_1(self):
        assert "por_defecto" in _problems(**_v(max_proporcion_nulos={"por_defecto": 20}))
        assert "por_columna" in _problems(**_v(max_proporcion_nulos={"por_columna": {"a": -0.1}}))

    def test_por_columna_debe_ser_bloque(self):
        assert "{ columna: proporción }" in _problems(**_v(max_proporcion_nulos={"por_columna": [0.1]}))

    def test_tipo_esperado_invalido(self):
        assert "numerica" in _problems(**_v(tipos_esperados={"por_columna": {"a": "entero"}}))

    def test_minimo_filas_debe_ser_entero(self):
        assert "minimo_filas" in _problems(**_v(minimo_filas={"valor": 2.5}))

    def test_comparacion_operador_invalido(self):
        assert "operador" in _problems(**_v(comparaciones=[{"izquierda": "a", "operador": "=>", "derecha": "b"}]))

    def test_comparacion_misma_columna(self):
        assert "la misma columna" in _problems(**_v(comparaciones=[{"izquierda": "a", "operador": "<", "derecha": "a"}]))

    def test_comparaciones_debe_ser_lista(self):
        assert "debe ser una lista" in _problems(**_v(comparaciones={"a": 1}))

    def test_comparacion_incompleta(self):
        assert "derecha" in _problems(**_v(comparaciones=[{"izquierda": "a", "operador": "<"}]))

    def test_great_expectations_clave_desconocida(self):
        assert "activar" in _problems(**_v(great_expectations={"activarr": True}))


class TestAplicarA:
    def test_lista_vacia(self):
        assert "está vacía" in _problems(**_v(aplicar_a=[]))

    def test_tipo_invalido(self):
        assert "null, un texto" in _problems(**_v(aplicar_a=5))

    def test_valor_desconocido(self):
        assert "aplicar_a" in _problems(**_v(aplicar_a="final"))

    def test_limpio_exige_limpieza(self):
        p = _problems(validacion={"activar": True, "aplicar_a": "limpio"}, limpieza={"activar": False})
        assert "limpieza.activar" in p

    def test_transformado_ya_no_existe(self):
        p = _problems(**_v(aplicar_a=["limpio", "transformado"]))
        assert "transformado" in p and "no permitido" in p

    def test_por_defecto_con_limpieza_apagada_valida_el_original(self):
        _ok(validacion={"activar": True}, limpieza={"activar": False})

    def test_original_no_exige_nada(self):
        _ok(validacion={"activar": True, "aplicar_a": "original"}, limpieza={"activar": False})

"""Validación del YAML del módulo categórico y de duplicados (Fase 5): mensajes claros y todos los problemas juntos."""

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


def _cat(**node):
    return {"limpieza": {"activar": True, "categorias": {"activar": True, **node}}}


def _dup(**node):
    return {"limpieza": {"activar": True, "duplicados": {"activar": True, **node}}}


class TestDefaultsSeguros:
    def test_todo_apagado_por_defecto(self):
        assert DEFAULTS["limpieza"]["duplicados"]["activar"] is False
        assert DEFAULTS["limpieza"]["categorias"]["activar"] is False
        assert "transformacion" not in DEFAULTS                                     # desde la 2.0.0 la plantilla solo limpia
        assert DEFAULTS["limpieza"]["duplicados"]["accion"] == "marcar"            # nunca borra por defecto
        assert DEFAULTS["limpieza"]["duplicados"]["autorizar_eliminacion"] is False
        assert DEFAULTS["limpieza"]["categorias"]["nulos"]["autorizar_eliminacion"] is False

    def test_defaults_validos(self):
        _ok()


class TestCategorias:
    def test_configuracion_completa_valida(self):
        _ok(**_cat(columnas=["a"], espacios=True, mayusculas="titulo", mapa_equivalencias={"a": {"x": "y"}},
                   agrupar_raras={"activar": True, "frecuencia_minima": 0.05, "etiqueta": "Otros", "columnas": ["a"]},
                   nulos={"activar": True, "por_columna": {"a": {"estrategia": "constante", "valor": "Desconocido"}}}))

    def test_mayusculas_invalida_sugiere(self):
        assert "¿Quisiste decir 'titulo'?" in _problems(**_cat(mayusculas="Titulo"))

    def test_clave_desconocida_sugiere(self):
        assert "¿Quisiste decir 'columnas'?" in _problems(**_cat(columnass=[]))

    def test_mapa_exige_comillas(self):
        msg = _problems(**_cat(mapa_equivalencias={"depto": {"a": 7}}))
        assert "entre comillas" in msg and "limpieza.categorias.mapa_equivalencias.depto" in msg

    def test_mapa_booleano_de_yaml_sin_comillas(self):
        # En YAML, Sí/No sin comillas ya llegan como True/False: hay que avisar, no aceptarlos en silencio.
        assert "entre comillas" in _problems(**_cat(mapa_equivalencias={"es_activo": {"x": True}}))

    @pytest.mark.parametrize("value", [0, -0.1, 0.9, "1%"])
    def test_frecuencia_minima_fuera_de_rango(self, value):
        assert "frecuencia_minima" in _problems(**_cat(agrupar_raras={"activar": True, "frecuencia_minima": value, "columnas": ["a"]}))

    def test_agrupar_raras_activo_sin_columnas(self):
        assert "nombrar las columnas" in _problems(**_cat(agrupar_raras={"activar": True}))

    def test_agrupar_raras_apagado_sin_columnas_es_valido(self):
        _ok(**_cat(agrupar_raras={"activar": False}))

    def test_constante_necesita_valor_en_texto(self):
        assert "texto no vacío" in _problems(**_cat(nulos={"activar": True, "por_columna": {"g": {"estrategia": "constante"}}}))
        assert "texto no vacío" in _problems(**_cat(nulos={"activar": True, "por_columna": {"g": {"estrategia": "constante", "valor": 5}}}))

    def test_estrategia_invalida(self):
        assert "estrategia" in _problems(**_cat(nulos={"activar": True, "por_columna": {"g": {"estrategia": "media"}}}))

    def test_eliminar_controlado_exige_autorizacion(self):
        nulos = {"activar": True, "por_columna": {"g": {"estrategia": "eliminar_controlado"}}}
        assert "no está autorizado" in _problems(**_cat(nulos=nulos))
        _ok(**_cat(nulos={**nulos, "autorizar_eliminacion": True}))

    def test_columna_de_otro_tipo(self):
        msg = _problems(variables={"numericas": ["x"]}, **_cat(columnas=["x"]))
        assert "variables.numericas" in msg and "tratamiento categórico" in msg


class TestDuplicados:
    def test_valido(self):
        _ok(**_dup(subset=["a", "b"], conservar="last", accion="marcar"))

    def test_conservar_invalido(self):
        assert "first, last" in _problems(**_dup(conservar="middle"))

    def test_eliminar_exige_autorizacion(self):
        assert "no está autorizado" in _problems(**_dup(accion="eliminar"))
        _ok(**_dup(accion="eliminar", autorizar_eliminacion=True))

    def test_subset_debe_ser_lista(self):
        assert "subset" in _problems(**_dup(subset="a"))

    def test_autorizar_debe_ser_booleano(self):
        assert "autorizar_eliminacion" in _problems(**_dup(autorizar_eliminacion="si"))


def test_todos_los_problemas_se_informan_juntos():
    limpieza = {"limpieza": {"activar": True, "categorias": {"activar": True, "mayusculas": "X"},
                             "duplicados": {"activar": True, "conservar": "z"}}}
    limpieza["limpieza"]["categorias"]["agrupar_raras"] = {"activar": True, "frecuencia_minima": 5}
    msg = _problems(**limpieza)
    assert msg.count("\n") >= 2
    assert all(part in msg for part in ("mayusculas", "conservar", "frecuencia_minima"))

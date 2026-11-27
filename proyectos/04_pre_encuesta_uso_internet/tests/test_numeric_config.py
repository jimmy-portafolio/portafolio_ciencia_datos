"""Validación del YAML del módulo numérico (Fase 4): mensajes claros y todos los problemas juntos."""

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


def _nulos(spec):
    return {"limpieza": {"activar": True, "nulos_numericos": {"activar": True, "por_columna": {"c": spec}}}}


def _out(spec, **extra):
    return {"limpieza": {"activar": True, "outliers": {"activar": True, "por_columna": {"c": spec}, **extra}}}


class TestDefaultsYBloques:
    def test_valores_por_defecto_son_validos_y_seguros(self):
        _ok()
        lim = DEFAULTS["limpieza"]
        assert lim["activar"] is False and "transformacion" not in DEFAULTS
        for step in ("conversion_numerica", "infinitos", "nulos_numericos", "outliers"):
            assert lim[step]["activar"] is False
        assert lim["outliers"]["autorizar_eliminacion"] is False
        assert DEFAULTS["exportacion"]["generar"]["dataset_limpio"] is False

    def test_clave_desconocida_en_limpieza_con_sugerencia(self):
        assert "¿Quisiste decir 'outliers'" in _problems(limpieza={"outlier": {"activar": True}})

    def test_el_bloque_transformacion_ya_no_existe(self):
        msg = _problems(transformacion={"activar": False})
        assert "ya no existe desde la versión 2.0.0" in msg and "plantilla de modelos" in msg

    def test_bloque_fechas_revisa_claves_y_activar(self):
        assert "limpieza.fechas.lo_que_sea: clave desconocida" in _problems(limpieza={"fechas": {"activar": True, "lo_que_sea": 1}})
        assert "debe ser true o false" in _problems(limpieza={"fechas": {"activar": "si"}})

    def test_activar_tiene_que_ser_booleano(self):
        assert "limpieza.outliers.activar" in _problems(limpieza={"outliers": {"activar": "true"}})


class TestImputacion:
    def test_estrategias_validas(self):
        for spec in ({"estrategia": "media"}, {"estrategia": "mediana"}, {"estrategia": "moda"},
                     {"estrategia": "constante", "valor": 0}, {"estrategia": "constante", "valor": -1.5},
                     {"estrategia": "por_grupo", "agrupar_por": ["g"]},
                     {"estrategia": "por_grupo", "agrupar_por": ["g", "h"], "estadistico": "media", "respaldo": "ninguno"},
                     {"estrategia": "knn", "columnas_auxiliares": ["a"]},
                     {"estrategia": "knn", "columnas_auxiliares": ["a"], "n_vecinos": 3, "pesos": "distancia"}):
            _ok(**_nulos(spec))

    def test_estrategia_desconocida_con_sugerencia(self):
        assert "¿Quisiste decir 'mediana'" in _problems(**_nulos({"estrategia": "medina"}))

    def test_falta_estrategia(self):
        assert "falta 'estrategia'" in _problems(**_nulos({}))

    def test_constante_necesita_numero(self):
        assert "necesita un número" in _problems(**_nulos({"estrategia": "constante"}))
        assert "necesita un número" in _problems(**_nulos({"estrategia": "constante", "valor": "cero"}))
        assert "necesita un número" in _problems(**_nulos({"estrategia": "constante", "valor": True}))

    def test_clave_que_no_corresponde_a_la_estrategia(self):
        msg = _problems(**_nulos({"estrategia": "media", "valor": 3}))
        assert "c.valor" in msg and "clave desconocida o que no se usa" in msg

    def test_por_grupo_exige_agrupar_por_y_no_a_si_misma(self):
        assert "necesita 'agrupar_por'" in _problems(**_nulos({"estrategia": "por_grupo"}))
        assert "al menos una columna" in _problems(**_nulos({"estrategia": "por_grupo", "agrupar_por": []}))
        assert "sí misma" in _problems(**_nulos({"estrategia": "por_grupo", "agrupar_por": ["c"]}))

    def test_estadistico_y_respaldo_validos(self):
        assert "estadistico" in _problems(**_nulos({"estrategia": "por_grupo", "agrupar_por": ["g"], "estadistico": "max"}))
        assert "respaldo" in _problems(**_nulos({"estrategia": "por_grupo", "agrupar_por": ["g"], "respaldo": "otro"}))

    def test_knn_exige_auxiliares_y_parametros_validos(self):
        assert "columnas_auxiliares" in _problems(**_nulos({"estrategia": "knn"}))
        assert "sí misma" in _problems(**_nulos({"estrategia": "knn", "columnas_auxiliares": ["c"]}))
        assert "n_vecinos" in _problems(**_nulos({"estrategia": "knn", "columnas_auxiliares": ["a"], "n_vecinos": 0}))
        assert "n_vecinos" in _problems(**_nulos({"estrategia": "knn", "columnas_auxiliares": ["a"], "n_vecinos": 2.5}))
        assert "pesos" in _problems(**_nulos({"estrategia": "knn", "columnas_auxiliares": ["a"], "pesos": "x"}))

    def test_la_entrada_de_columna_debe_ser_bloque(self):
        assert "debe ser un bloque" in _problems(limpieza={"nulos_numericos": {"activar": True, "por_columna": {"c": "mediana"}}})


class TestAtipicos:
    def test_combinaciones_validas(self):
        for spec in ({"metodo": "iqr"}, {"metodo": "iqr", "factor": 3, "accion": "marcar"},
                     {"metodo": "zscore", "umbral": 2.5, "accion": "limitar"},
                     {"metodo": "regla_negocio", "minimo": 0, "accion": "a_nulo"},
                     {"metodo": "regla_negocio", "minimo": 0, "maximo": 100, "accion": "limitar"},
                     {"metodo": "winsor", "percentil_inferior": 0.05, "percentil_superior": 0.95, "accion": "limitar"},
                     {"metodo": "winsor"}):
            _ok(**_out(spec))

    def test_falta_metodo_y_metodo_desconocido(self):
        assert "falta 'metodo'" in _problems(**_out({"accion": "marcar"}))
        assert "¿Quisiste decir 'zscore'" in _problems(**_out({"metodo": "zscor"}))

    def test_accion_desconocida(self):
        assert "¿Quisiste decir 'limitar'" in _problems(**_out({"metodo": "iqr", "accion": "limitr"}))

    def test_eliminar_exige_autorizacion(self):
        msg = _problems(**_out({"metodo": "iqr", "accion": "eliminar"}))
        assert "autorizar_eliminacion" in msg and "borra filas completas" in msg
        _ok(**_out({"metodo": "iqr", "accion": "eliminar"}, autorizar_eliminacion=True))

    def test_parametros_de_otro_metodo_no_se_aceptan(self):
        msg = _problems(**_out({"metodo": "iqr", "umbral": 3}))
        assert "c.umbral" in msg
        assert "c.factor" in _problems(**_out({"metodo": "zscore", "factor": 3}))

    def test_funcion_ya_no_existe_en_atipicos(self):
        assert "c.funcion" in _problems(**_out({"metodo": "iqr", "accion": "marcar", "funcion": "log"}))

    def test_factor_y_umbral_positivos(self):
        assert "factor" in _problems(**_out({"metodo": "iqr", "factor": 0}))
        assert "umbral" in _problems(**_out({"metodo": "zscore", "umbral": -1}))

    def test_regla_de_negocio_necesita_limite_y_coherencia(self):
        assert "necesita 'minimo', 'maximo' o ambos" in _problems(**_out({"metodo": "regla_negocio"}))
        assert "no puede ser mayor" in _problems(**_out({"metodo": "regla_negocio", "minimo": 10, "maximo": 5}))
        assert "debe ser un número" in _problems(**_out({"metodo": "regla_negocio", "minimo": "cero"}))

    def test_winsor_percentiles_y_accion(self):
        assert "menor que 'percentil_superior'" in _problems(**_out({"metodo": "winsor", "percentil_inferior": 0.9, "percentil_superior": 0.1}))
        assert "percentil_superior" in _problems(**_out({"metodo": "winsor", "percentil_superior": 5}))
        assert "winsor" in _problems(**_out({"metodo": "winsor", "accion": "a_nulo"}))


class TestConversionEInfinitos:


    def test_conversion_numerica(self):
        _ok(limpieza={"conversion_numerica": {"activar": True, "por_columna": {"m": {"decimal": ",", "separador_miles": "."}, "n": {}}}})
        assert "no pueden ser el mismo" in _problems(limpieza={"conversion_numerica": {"por_columna": {"m": {"decimal": ",", "separador_miles": ","}}}})
        assert "decimal" in _problems(limpieza={"conversion_numerica": {"por_columna": {"m": {"decimal": ";"}}}})
        assert "marcar_no_convertibles" in _problems(limpieza={"conversion_numerica": {"por_columna": {"m": {"marcar_no_convertibles": "si"}}}})
        assert "¿Quisiste decir 'decimal'" in _problems(limpieza={"conversion_numerica": {"por_columna": {"m": {"decimales": ","}}}})

    def test_infinitos(self):
        _ok(limpieza={"infinitos": {"activar": True, "columnas": ["a"], "accion": "conservar"}})
        assert "accion" in _problems(limpieza={"infinitos": {"accion": "borrar"}})


class TestReglasCruzadas:
    def test_columna_categorica_con_tratamiento_numerico(self):
        msg = _problems(variables={"categoricas": ["depto"]},
                        limpieza={"outliers": {"activar": True, "por_columna": {"depto": {"metodo": "iqr"}}}})
        assert "'depto'" in msg and "variables.categoricas" in msg

    def test_identificador_con_tratamiento_numerico(self):
        msg = _problems(dataset={"identificadores": ["id"]}, limpieza={"outliers": {"por_columna": {"id": {"metodo": "iqr"}}}})
        assert "dataset.identificadores" in msg

    def test_auxiliar_knn_no_numerica(self):
        msg = _problems(variables={"temporales": ["fecha"]}, **_nulos({"estrategia": "knn", "columnas_auxiliares": ["fecha"]}))
        assert "'fecha'" in msg

    def test_revision_manual_se_permite_para_conversion(self):
        _ok(variables={"revision_manual": ["monto_texto"]},
            limpieza={"conversion_numerica": {"activar": True, "por_columna": {"monto_texto": {}}}})

    def test_todos_los_problemas_se_reportan_juntos(self):
        with pytest.raises(ConfigError) as exc:
            validate_settings(_cfg(
                limpieza={"nulos_numericos": {"por_columna": {"a": {"estrategia": "xx"}, "b": {"estrategia": "constante"}}},
                          "outliers": {"por_columna": {"c": {"metodo": "iqr", "accion": "eliminar"}, "d": {"metodo": "zz"}}}}))
        assert len(exc.value.problems) >= 4

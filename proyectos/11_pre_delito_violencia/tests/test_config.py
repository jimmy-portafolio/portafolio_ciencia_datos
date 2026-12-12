"""Pruebas de lectura y validación del settings.yaml."""

from __future__ import annotations

from pathlib import Path

import pytest

from preproc.config.defaults import DEFAULTS, deep_merge
from preproc.config.loader import PROJECT_ROOT, load_settings
from preproc.utils.errors import ConfigError

from conftest import write_yaml


def _load(tmp_path: Path, data: dict, **kwargs):
    base = {"dataset": {"ruta": "x.csv"}}
    return load_settings(write_yaml(tmp_path / "s.yaml", deep_merge(base, data)), base_dir=tmp_path, **kwargs)


def test_settings_principal_es_valido():
    settings = load_settings(PROJECT_ROOT / "configs" / "settings.yaml")
    assert settings.get("dataset.formato") == "csv"
    assert settings.get("proyecto.nombre")


@pytest.mark.parametrize("name", ["numerico", "categorico", "temporal", "mixto"])
def test_configs_de_ejemplo_son_validas(name):
    settings = load_settings(PROJECT_ROOT / "configs" / "ejemplos" / f"{name}.yaml")
    assert settings.get("dataset.ruta").endswith(f"{name}.csv")


def test_valores_por_defecto_son_seguros(tmp_path):
    s = _load(tmp_path, {})
    # Las etapas que MODIFICAN datos vienen apagadas. La detección y el diagnóstico solo leen.
    for block in ("limpieza", "validacion"):
        assert s.get(f"{block}.activar") is False
    assert s.get("deteccion.activar") is True and s.get("reportes.diagnostico_inicial") is True
    assert s.get("exportacion.generar.dataset_limpio") is False
    assert s.get("exportacion.verificar_relectura") is True


def test_lista_del_usuario_reemplaza_la_del_defecto(tmp_path):
    s = _load(tmp_path, {"dataset": {"valores_nulos": ["-"]}})
    assert s.get("dataset.valores_nulos") == ["-"]


def test_deep_merge_no_modifica_los_defaults():
    antes = repr(DEFAULTS)
    deep_merge(DEFAULTS, {"dataset": {"csv": {"separador": ";"}}})
    assert repr(DEFAULTS) == antes


def test_bloque_desconocido_sugiere_correccion(tmp_path):
    with pytest.raises(ConfigError) as exc:
        _load(tmp_path, {"datset": {"ruta": "a.csv"}})
    assert "datset" in str(exc.value) and "dataset" in str(exc.value)


def test_clave_desconocida_dentro_de_bloque_sugiere_correccion(tmp_path):
    with pytest.raises(ConfigError) as exc:
        _load(tmp_path, {"dataset": {"csv": {"separdor": ";"}}})
    assert "separdor" in str(exc.value) and "separador" in str(exc.value)


def test_tipos_incorrectos_se_reportan_juntos(tmp_path):
    with pytest.raises(ConfigError) as exc:
        _load(tmp_path, {"limpieza": {"activar": "si"}, "logging": {"nivel": "TRACE"}, "proyecto": {"nombre": 2026}})
    assert len(exc.value.problems) == 3
    text = str(exc.value)
    assert "limpieza.activar" in text and "logging.nivel" in text and "proyecto.nombre" in text


def test_columna_en_dos_roles(tmp_path):
    with pytest.raises(ConfigError, match="dos listas"):
        _load(tmp_path, {"variables": {"numericas": ["a"], "categoricas": ["a"]}})


def test_identificador_con_otro_rol(tmp_path):
    with pytest.raises(ConfigError, match="identificador"):
        _load(tmp_path, {"dataset": {"identificadores": ["a"]}, "variables": {"numericas": ["a"]}})


def test_columna_excluida_usada_en_otro_lugar(tmp_path):
    with pytest.raises(ConfigError, match="excluida"):
        _load(tmp_path, {"dataset": {"columnas_excluir": ["a"], "columnas_obligatorias": ["a"]}})


def test_listas_con_elementos_invalidos_o_repetidos(tmp_path):
    with pytest.raises(ConfigError) as exc:
        _load(tmp_path, {"variables": {"numericas": ["a", "a"], "categoricas": [2025]}})
    text = str(exc.value)
    assert "repetidos" in text and "entre comillas" in text


def test_separador_igual_a_decimal(tmp_path):
    with pytest.raises(ConfigError, match="mismo carácter"):
        _load(tmp_path, {"dataset": {"csv": {"separador": ",", "decimal": ","}}})


def test_codificacion_desconocida(tmp_path):
    with pytest.raises(ConfigError, match="codificación"):
        _load(tmp_path, {"dataset": {"csv": {"codificacion": "no-existe-123"}}})


def test_nombre_de_hoja_excel_invalido(tmp_path):
    with pytest.raises(ConfigError, match="hoja_nombre"):
        _load(tmp_path, {"exportacion": {"excel": {"hoja_nombre": "a/b"}}})


def test_formatos_de_exportacion_vacios(tmp_path):
    with pytest.raises(ConfigError, match="al menos un formato"):
        _load(tmp_path, {"exportacion": {"formatos": []}})


def test_valores_nulos_acepta_cadena_vacia(tmp_path):
    s = _load(tmp_path, {"dataset": {"valores_nulos": ["", "-"]}})
    assert "" in s.get("dataset.valores_nulos")


def test_dataset_sin_ruta_es_error():
    # El defecto de dataset.ruta es vacío: hay que indicarlo siempre.
    from preproc.config.schema import validate_settings

    with pytest.raises(ConfigError, match="dataset.ruta"):
        validate_settings(deep_merge(DEFAULTS, {}))


def test_yaml_con_error_de_sintaxis_indica_la_linea(tmp_path):
    p = tmp_path / "malo.yaml"
    p.write_text("dataset:\n  ruta: [sin cerrar\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="línea"):
        load_settings(p, base_dir=tmp_path)


def test_archivo_inexistente(tmp_path):
    with pytest.raises(ConfigError, match="No se encontró"):
        load_settings(tmp_path / "nada.yaml", base_dir=tmp_path)


def test_archivo_no_utf8(tmp_path):
    p = tmp_path / "ansi.yaml"
    p.write_bytes("proyecto:\n  nombre: \"Ñandú\"\n".encode("cp1252"))
    with pytest.raises(ConfigError, match="UTF-8"):
        load_settings(p, base_dir=tmp_path)


def test_yaml_con_bom_se_lee(tmp_path):
    p = tmp_path / "bom.yaml"
    p.write_bytes("﻿dataset:\n  ruta: \"a.csv\"\n".encode("utf-8"))
    assert load_settings(p, base_dir=tmp_path).get("dataset.ruta") == "a.csv"


def test_yaml_peligroso_no_ejecuta_codigo(tmp_path):
    marker = tmp_path / "hackeado.txt"
    p = tmp_path / "peligro.yaml"
    p.write_text(
        f"dataset:\n  ruta: !!python/object/apply:builtins.open [{str(marker)!r}, 'w']\n", encoding="utf-8"
    )
    with pytest.raises(ConfigError):
        load_settings(p, base_dir=tmp_path)
    assert not marker.exists()


def test_yaml_vacio_usa_defaults_y_exige_ruta(tmp_path):
    p = tmp_path / "vacio.yaml"
    p.write_text("# solo comentarios\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="dataset.ruta"):
        load_settings(p, base_dir=tmp_path)


def test_yaml_no_diccionario(tmp_path):
    p = tmp_path / "lista.yaml"
    p.write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="bloques"):
        load_settings(p, base_dir=tmp_path)


class TestRutas:
    def test_solo_nombre_se_busca_en_directorio_entrada(self, tmp_path):
        s = _load(tmp_path, {"dataset": {"ruta": "ventas.csv"}, "proyecto": {"directorio_entrada": "in"}})
        assert s.resolve_dataset_path() == tmp_path / "in" / "ventas.csv"

    def test_ruta_con_carpeta_es_relativa_a_la_raiz(self, tmp_path):
        s = _load(tmp_path, {"dataset": {"ruta": "datos/ejemplos/a.csv"}})
        assert s.resolve_dataset_path() == tmp_path / "datos" / "ejemplos" / "a.csv"

    def test_barras_invertidas_se_normalizan(self, tmp_path):
        s = _load(tmp_path, {"dataset": {"ruta": "datos\\ejemplos\\a.csv"}})
        assert s.resolve_dataset_path() == tmp_path / "datos" / "ejemplos" / "a.csv"

    def test_ruta_absoluta(self, tmp_path):
        absolute = (tmp_path / "otro" / "a.csv").as_posix()
        s = _load(tmp_path, {"dataset": {"ruta": absolute}})
        assert s.resolve_dataset_path() == Path(absolute)

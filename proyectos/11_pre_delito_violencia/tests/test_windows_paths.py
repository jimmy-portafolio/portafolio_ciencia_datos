"""Rutas de Windows escritas en el YAML: el error clásico de principiantes es usar \\ entre comillas dobles."""

from __future__ import annotations

import pytest
import yaml

from preproc.config.loader import load_settings
from preproc.utils.errors import ConfigError


def _write(tmp_path, ruta_line: str):
    path = tmp_path / "c.yaml"
    path.write_text(f"proyecto:\n  nombre: \"T\"\ndataset:\n  {ruta_line}\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("line", [
    'ruta: "C:\\Users\\jimmy\\Documents\\ventas.csv"',   # \U → YAML no lo entiende
    'ruta: "C:\\datos\\nuevo.csv"',                      # \n → se leería como salto de línea SIN dar error en YAML
    'ruta: "D:\\temp\\tabla.csv"',                       # \t → tabulación en silencio
    'ruta: "\\\\servidor\\carpeta\\ventas.csv"',         # ruta de red
])
def test_ruta_de_windows_con_comillas_dobles_se_rechaza_con_ayuda(tmp_path, line):
    with pytest.raises(ConfigError) as err:
        load_settings(_write(tmp_path, line))
    message = str(err.value)
    assert "línea 4" in message and "barras normales" in message and "comillas simples" in message


@pytest.mark.parametrize("line", [
    'ruta: "C:/Users/jimmy/Documents/ventas.csv"',       # barras normales
    "ruta: 'C:\\Users\\jimmy\\Documents\\ventas.csv'",   # comillas simples
    'ruta: "ventas.csv"',
    'ruta: "datos/entrada/ventas.csv"',
])
def test_formas_correctas_de_escribir_la_ruta(tmp_path, line):
    settings = load_settings(_write(tmp_path, line))
    assert settings.get("dataset.ruta").endswith("ventas.csv")


def test_ruta_relativa_con_barra_invertida_da_pista_de_escape(tmp_path):
    with pytest.raises(ConfigError) as err:
        load_settings(_write(tmp_path, 'ruta: "datos\\entrada\\x.csv"'))   # \e no es un escape válido
    assert "barras normales" in str(err.value)


def test_un_comentario_con_ruta_no_molesta(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text('# ejemplo: "C:\\Users\\x\\a.csv"\nproyecto:\n  nombre: "T"\ndataset:\n  ruta: "a.csv"   # "D:\\otra\\b.csv"\n', encoding="utf-8")
    assert load_settings(path).get("dataset.ruta") == "a.csv"


def test_el_separador_tab_sigue_siendo_valido(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text('proyecto:\n  nombre: "T"\ndataset:\n  ruta: "a.csv"\n  csv:\n    separador: "\\t"\n', encoding="utf-8")
    assert load_settings(path).get("dataset.csv.separador") == "\t"
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["dataset"]["csv"]["separador"] == "\t"

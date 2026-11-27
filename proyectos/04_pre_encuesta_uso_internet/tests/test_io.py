"""Pruebas de lectura, escritura, carpetas de ejecución y registro de transformaciones."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
import yaml

from preproc.config.loader import load_settings
from preproc.core.transform_log import DATASET_LEVEL, TransformLog
from preproc.io import writers
from preproc.io.readers import load_dataset
from preproc.io.run_manager import create_run, ensure_output_is_safe, write_config_used
from preproc.io.writers import export_dataframe, verify_roundtrip, write_dataframe
from preproc.utils.errors import ConfigError, DataLoadError, ExportError


SIN_ROLES = {"numericas": [], "categoricas": [], "temporales": []}


def _settings(make_project, overrides=None, df=None):
    config, base = make_project(overrides, df=df)
    return load_settings(config, base_dir=base)


# --------------------------------------------------------------------------- lectura
class TestReaders:
    def test_lectura_basica(self, make_project):
        result = load_dataset(_settings(make_project), TransformLog())
        assert result.df.shape == (5, 4)
        assert result.info["filas"] == 5 and len(result.info["sha256"]) == 64

    def test_csv_excel_espanol_punto_y_coma_coma_decimal_cp1252(self, make_project, tmp_path):
        text = "id;monto;ciudad\n1;1250,50;Potosí\n2;99,9;Ñuflo de Chávez\n"
        (tmp_path / "datos").mkdir(exist_ok=True)
        (tmp_path / "datos" / "es.csv").write_bytes(text.encode("cp1252"))
        s = _settings(make_project, {
            "dataset": {"ruta": "datos/es.csv", "columnas_obligatorias": ["id"], "identificadores": ["id"],
                        "csv": {"separador": ";", "codificacion": "cp1252", "decimal": ","}},
            "variables": {"numericas": [], "categoricas": [], "temporales": [], "identificadoras": ["id"]},
        })
        df = load_dataset(s, TransformLog()).df
        assert df["monto"].tolist() == [1250.5, 99.9]
        assert "Ñuflo de Chávez" in df["ciudad"].tolist()

    def test_codificacion_equivocada_da_mensaje_util(self, make_project, tmp_path):
        (tmp_path / "datos").mkdir(exist_ok=True)
        (tmp_path / "datos" / "ansi.csv").write_bytes("id,ciudad\n1,Potosí\n".encode("cp1252"))
        s = _settings(make_project, {"dataset": {"ruta": "datos/ansi.csv"}})
        with pytest.raises(DataLoadError, match="cp1252"):
            load_dataset(s, TransformLog())

    def test_na_es_nulo_si_esta_en_la_lista_y_dato_si_no(self, make_project):
        df = pd.DataFrame({"id": [1, 2, 3], "pais": ["Bolivia", "NA", "Perú"]})
        con_na = load_dataset(_settings(make_project, {"variables": SIN_ROLES}, df=df), TransformLog()).df
        assert con_na["pais"].isna().sum() == 1
        sin_na = load_dataset(
            _settings(make_project, {"dataset": {"valores_nulos": [""]}, "variables": SIN_ROLES}, df=df), TransformLog()
        ).df
        assert sin_na["pais"].isna().sum() == 0 and "NA" in sin_na["pais"].tolist()

    def test_leer_como_texto_conserva_ceros(self, make_project):
        df = pd.DataFrame({"id": [1, 2], "codigo": ["007", "012"]})
        s = _settings(make_project, {"dataset": {"leer_como_texto": ["codigo"]}, "variables": SIN_ROLES}, df=df)
        assert load_dataset(s, TransformLog()).df["codigo"].tolist() == ["007", "012"]

    def test_muestra_filas(self, make_project):
        s = _settings(make_project, {"dataset": {"muestra_filas": 2}})
        r = load_dataset(s, TransformLog())
        assert r.df.shape[0] == 2

    def test_archivo_inexistente(self, make_project):
        s = _settings(make_project, {"dataset": {"ruta": "datos/no_existe.csv"}})
        with pytest.raises(DataLoadError, match="No se encontró"):
            load_dataset(s, TransformLog())

    def test_extension_no_coincide_con_formato(self, make_project):
        s = _settings(make_project, {"dataset": {"formato": "parquet"}})
        with pytest.raises(DataLoadError, match="extensión"):
            load_dataset(s, TransformLog())

    def test_xls_antiguo_da_instruccion(self, make_project, tmp_path):
        (tmp_path / "datos").mkdir(exist_ok=True)
        (tmp_path / "datos" / "viejo.xls").write_bytes(b"x")
        s = _settings(make_project, {"dataset": {"ruta": "datos/viejo.xls", "formato": "excel"}})
        with pytest.raises(DataLoadError, match=r"\.xlsx"):
            load_dataset(s, TransformLog())

    def test_columna_obligatoria_faltante_detiene(self, make_project):
        s = _settings(make_project, {"dataset": {"columnas_obligatorias": ["id", "salario"]}})
        with pytest.raises(DataLoadError, match="salario"):
            load_dataset(s, TransformLog())

    def test_columna_de_variables_inexistente(self, make_project):
        s = _settings(make_project, {"variables": {"numericas": ["edad", "fantasma"]}})
        with pytest.raises(DataLoadError, match="fantasma"):
            load_dataset(s, TransformLog())

    def test_archivo_vacio_y_solo_encabezados(self, make_project, tmp_path):
        (tmp_path / "datos").mkdir(exist_ok=True)
        (tmp_path / "datos" / "vacio.csv").write_text("", encoding="utf-8")
        (tmp_path / "datos" / "encabezado.csv").write_text("id,edad\n", encoding="utf-8")
        base = {"variables": {"numericas": [], "categoricas": [], "temporales": [], "identificadoras": []},
                "dataset": {"columnas_obligatorias": [], "identificadores": []}}
        for name, expected in (("vacio", "vacío"), ("encabezado", "ninguna fila")):
            s = _settings(make_project, {**base, "dataset": {**base["dataset"], "ruta": f"datos/{name}.csv"}})
            with pytest.raises(DataLoadError, match=expected):
                load_dataset(s, TransformLog())

    def test_excluir_y_conservar_dejan_registro(self, make_project):
        tlog = TransformLog()
        s = _settings(make_project, {
            "dataset": {"columnas_excluir": ["fecha"]},
            "variables": {"temporales": []},
        })
        df = load_dataset(s, tlog).df
        assert "fecha" not in df.columns
        assert "excluir_columnas" in [r.operation for r in tlog.records]

        tlog2 = TransformLog()
        s2 = _settings(make_project, {"dataset": {"columnas_conservar": ["edad"]}, "variables": {"temporales": [], "categoricas": []}})
        df2 = load_dataset(s2, tlog2).df
        assert set(df2.columns) == {"id", "edad"}  # id: obligatoria e identificador
        assert "conservar_solo_columnas_indicadas" in [r.operation for r in tlog2.records]

    def test_columnas_repetidas_generan_advertencia(self, make_project, tmp_path):
        (tmp_path / "datos").mkdir(exist_ok=True)
        (tmp_path / "datos" / "rep.csv").write_text("id,edad,edad\n1,2,3\n", encoding="utf-8")
        s = _settings(make_project, {"dataset": {"ruta": "datos/rep.csv"},
                                     "variables": {"numericas": [], "categoricas": [], "temporales": []}})
        r = load_dataset(s, TransformLog())
        assert any("repetidas" in w for w in r.warnings)

    def test_excel_y_parquet(self, make_project, tmp_path, sample_df):
        (tmp_path / "datos").mkdir(exist_ok=True)
        sample_df.to_excel(tmp_path / "datos" / "d.xlsx", index=False, sheet_name="Hoja Uno")
        sample_df.to_parquet(tmp_path / "datos" / "d.parquet", index=False)
        s_xlsx = _settings(make_project, {"dataset": {"ruta": "datos/d.xlsx", "formato": "excel", "excel": {"hoja": "Hoja Uno"}}})
        assert load_dataset(s_xlsx, TransformLog()).df.shape == (5, 4)
        s_pq = _settings(make_project, {"dataset": {"ruta": "datos/d.parquet", "formato": "parquet"}})
        assert load_dataset(s_pq, TransformLog()).df.shape == (5, 4)

    def test_hoja_excel_inexistente(self, make_project, tmp_path, sample_df):
        (tmp_path / "datos").mkdir(exist_ok=True)
        sample_df.to_excel(tmp_path / "datos" / "d.xlsx", index=False)
        s = _settings(make_project, {"dataset": {"ruta": "datos/d.xlsx", "formato": "excel", "excel": {"hoja": "Nada"}}})
        with pytest.raises(DataLoadError, match="hoja"):
            load_dataset(s, TransformLog())

    def test_el_original_no_se_modifica(self, make_project, tmp_path):
        s = _settings(make_project)
        path = s.resolve_dataset_path()
        before = path.read_bytes(), path.stat().st_mtime_ns
        load_dataset(s, TransformLog())
        assert (path.read_bytes(), path.stat().st_mtime_ns) == before


# --------------------------------------------------------------------------- escritura
class TestWriters:
    @pytest.fixture
    def df(self):
        return pd.DataFrame({"a": [1.5, None, 3.0], "b": ["Potosí", None, "Ñandú"], "c": [1, 2, 3]})

    @pytest.mark.parametrize("fmt", ["csv", "excel", "parquet"])
    def test_ida_y_vuelta(self, make_project, tmp_path, df, fmt):
        s = _settings(make_project, {"exportacion": {"formatos": [fmt]}})
        out = tmp_path / "out"
        out.mkdir()
        results = export_dataframe(df, out, "resultado", s)
        assert results[0]["relectura_ok"] is True
        assert (out / f"resultado{writers.EXTENSION[fmt]}").exists()

    def test_csv_se_guarda_con_bom_para_excel(self, make_project, tmp_path, df):
        s = _settings(make_project)
        path = write_dataframe(df, tmp_path, "x", "csv", s)
        assert path.read_bytes().startswith(b"\xef\xbb\xbf")

    def test_nunca_sobrescribe(self, make_project, tmp_path, df):
        s = _settings(make_project)
        write_dataframe(df, tmp_path, "x", "csv", s)
        with pytest.raises(ExportError, match="nunca sobrescribe"):
            write_dataframe(df, tmp_path, "x", "csv", s)

    def test_verificacion_detecta_dato_que_se_vuelve_nulo(self, make_project, tmp_path):
        # "NA" como dato real (p. ej. Namibia) se leería como nulo al releer: la verificación lo atrapa.
        s = _settings(make_project)
        df = pd.DataFrame({"pais": ["Bolivia", "NA"]})
        path = write_dataframe(df, tmp_path, "x", "csv", s)
        with pytest.raises(ExportError, match="relectura"):
            verify_roundtrip(df, path, "csv", s)

    def test_excel_demasiado_grande(self, make_project, tmp_path, df, monkeypatch):
        monkeypatch.setattr(writers, "EXCEL_MAX_ROWS", 2)
        s = _settings(make_project, {"exportacion": {"formatos": ["excel"]}})
        with pytest.raises(ExportError, match="no cabe"):
            write_dataframe(df, tmp_path, "x", "excel", s)

    def test_excel_rechaza_fechas_con_zona_horaria(self, make_project, tmp_path):
        s = _settings(make_project)
        df = pd.DataFrame({"t": pd.to_datetime(["2026-01-01"]).tz_localize("America/La_Paz")})
        with pytest.raises(ExportError, match="zona horaria"):
            write_dataframe(df, tmp_path, "x", "excel", s)

    def test_sin_verificacion_de_relectura(self, make_project, tmp_path, df):
        s = _settings(make_project, {"exportacion": {"verificar_relectura": False}})
        results = export_dataframe(df, tmp_path, "x", s)
        assert results[0]["relectura_ok"] is None

    def test_formato_desconocido(self, make_project, tmp_path, df):
        with pytest.raises(ExportError):
            write_dataframe(df, tmp_path, "x", "json", _settings(make_project))


# --------------------------------------------------------------------------- carpetas de ejecución
class TestRunManager:
    def test_dos_ejecuciones_en_el_mismo_segundo_no_chocan(self, tmp_path):
        now = datetime(2026, 11, 17, 18, 0, 0)
        a = create_run(tmp_path, now=now)
        b = create_run(tmp_path, now=now)
        c = create_run(tmp_path, now=now)
        assert len({a.root, b.root, c.root}) == 3
        assert a.run_id == "ejecucion_20261117_180000" and b.run_id.endswith("_02")
        for run in (a, b, c):
            assert run.data_dir.is_dir() and run.reports_dir.is_dir() and run.logs_dir.is_dir()

    def test_carpeta_de_reportes_configurable(self, tmp_path):
        assert create_run(tmp_path, "informes").reports_dir.name == "informes"

    def test_salida_no_puede_ser_la_carpeta_del_dataset(self, tmp_path):
        dataset = tmp_path / "datos" / "a.csv"
        with pytest.raises(ConfigError, match="carpeta de salida"):
            ensure_output_is_safe(tmp_path / "datos", dataset)
        with pytest.raises(ConfigError, match="carpeta de salida"):
            ensure_output_is_safe(tmp_path, dataset)  # contiene a la carpeta del dataset
        ensure_output_is_safe(tmp_path / "salidas", dataset)  # válido
        ensure_output_is_safe(tmp_path / "datos" / "salidas", dataset)  # subcarpeta propia: válido

    def test_configuracion_usada_se_puede_releer(self, tmp_path):
        run = create_run(tmp_path)
        raw = {"proyecto": {"nombre": "Ñandú"}, "dataset": {"valores_nulos": ["", "NA"]}}
        path = write_config_used(run, raw)
        assert yaml.safe_load(path.read_text(encoding="utf-8")) == raw


# --------------------------------------------------------------------------- registro de transformaciones
class TestTransformLog:
    def test_vacio(self):
        assert TransformLog().to_dataframe().empty

    def test_agregar_y_consultar(self, tmp_path):
        log = TransformLog()
        log.add("numeric", "imputar_mediana", column="edad", params={"mediana": 31.0}, rows_affected=3)
        log.add("io", "cargar_dataset")
        assert len(log) == 2
        assert log.operations_by_column() == {"edad": ["imputar_mediana"], DATASET_LEVEL: ["cargar_dataset"]}
        df = log.to_dataframe()
        assert df["step"].tolist() == [1, 2]
        log.save_csv(tmp_path / "r.csv")
        log.save_json(tmp_path / "r.json")
        assert pd.read_csv(tmp_path / "r.csv", encoding="utf-8-sig").shape[0] == 2
        assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))[0]["operation"] == "imputar_mediana"

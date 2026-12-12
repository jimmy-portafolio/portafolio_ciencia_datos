"""Errores encontrados en la revisión a fondo (v2.1.1). Cada prueba nombra el síntoma que tenía el usuario."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from preproc.config.loader import load_settings
from preproc.core.pipeline import run_pipeline
from preproc.core.transform_log import TransformLog
from preproc.detection.type_detector import detect_types
from preproc.io.readers import load_dataset
from preproc.numeric.impute import impute_columns
from preproc.profiling import diagnostics as D
from preproc.config.defaults import deep_merge

from conftest import write_yaml


def _settings(tmp_path, df, extra=None, name="d.csv"):
    (tmp_path / "datos").mkdir(exist_ok=True)
    df.to_csv(tmp_path / "datos" / name, index=False)
    cfg = deep_merge({"dataset": {"ruta": f"datos/{name}"}}, extra or {})
    return load_settings(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)


class TestColumnasVaciasEnElDiagnostico:
    def test_categorica_100_por_ciento_nula_no_rompe_el_informe(self, tmp_path):
        """Antes: KeyError 'columna' al escribir el diagnóstico inicial."""
        df = pd.DataFrame({"id": range(5), "ciudad": [None] * 5})
        s = _settings(tmp_path, df, {"variables": {"categoricas": ["ciudad"]}})
        loaded = load_dataset(s, TransformLog()).df
        diag = D.build_diagnostics(loaded, detect_types(loaded, s), s)
        freq = diag.tables["frecuencias_categoricas"]
        assert list(freq.columns) == ["columna", "categoria", "n", "pct"] and freq.empty

    def test_tabla_numerica_conserva_todas_sus_columnas_sin_datos(self):
        t = D.numeric_table(pd.DataFrame({"a": [np.nan, np.nan]}), ["a"])
        assert list(t.columns) == D.NUMERIC_TABLE_COLUMNS and t.loc[0, "n_validos"] == 0

    def test_tabla_numerica_con_datos_tiene_las_mismas_columnas(self):
        t = D.numeric_table(pd.DataFrame({"a": [1.0, 2.0, 3.0, 40.0]}), ["a"])
        assert list(t.columns) == D.NUMERIC_TABLE_COLUMNS


class TestCodigosConCerosIniciales:
    def _df(self):
        return pd.DataFrame({"id": [1, 2, 3], "cod": ["007", "010", "123"], "edad": [20, 30, 40],
                             "largo": ["12345678901234567", "12345678901234568", "12345678901234569"]})

    def test_los_ceros_a_la_izquierda_se_conservan(self, tmp_path):
        """Antes: '007' se leía como 7 y el dataset_sin_cambios ya no era igual al original."""
        res = load_dataset(_settings(tmp_path, self._df()), TransformLog())
        assert list(res.df["cod"]) == ["007", "010", "123"]
        assert pd.api.types.is_numeric_dtype(res.df["edad"])           # lo demás sigue siendo número
        assert list(res.df["largo"])[0] == "12345678901234567"         # 17 dígitos: un float lo redondearía
        assert set(res.info["leidas_como_texto_automatico"]) == {"cod", "largo"}
        assert any("cod" in w and "TEXTO" in w for w in res.warnings)

    def test_se_puede_desactivar(self, tmp_path):
        res = load_dataset(_settings(tmp_path, self._df(), {"dataset": {"proteger_codigos": False}}), TransformLog())
        assert res.df["cod"].tolist() == [7, 10, 123] and res.info["leidas_como_texto_automatico"] == []

    def test_ceros_decimales_normales_no_se_confunden_con_codigos(self, tmp_path):
        df = pd.DataFrame({"x": [0.5, 0.25, 10.0], "y": [0, 1, 2]})
        res = load_dataset(_settings(tmp_path, df), TransformLog())
        assert pd.api.types.is_numeric_dtype(res.df["x"]) and pd.api.types.is_numeric_dtype(res.df["y"])
        assert res.info["leidas_como_texto_automatico"] == []

    def test_el_dataset_limpio_y_el_original_conservan_los_ceros(self, tmp_path):
        df = self._df()
        (tmp_path / "datos").mkdir()
        df.to_csv(tmp_path / "datos" / "d.csv", index=False)
        cfg = {"proyecto": {"nombre": "T", "directorio_salida": "salidas"}, "dataset": {"ruta": "datos/d.csv"},
               "variables": {"numericas": ["edad"], "categoricas": ["cod"], "identificadoras": ["id"]},
               "logging": {"consola": False}, "limpieza": {"activar": True, "categorias": {"activar": True}},
               "exportacion": {"generar": {"dataset_limpio": True}}, "reportes": {"graficos": {"activar": False}}}
        res = run_pipeline(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)
        assert res.status == "OK", res.message
        for name in ("dataset_sin_cambios", "dataset_limpio"):
            out = pd.read_csv(res.run_dir / "datos" / f"{name}.csv", dtype=str)
            assert out["cod"].tolist() == ["007", "010", "123"], name


class TestImputacionSinNulos:
    def test_columna_entera_sin_nulos_sigue_siendo_entera(self):
        """Antes: una columna con estrategia de imputación pero sin nulos pasaba de 1 a 1.0."""
        df = pd.DataFrame({"n": [1, 2, 3], "x": [1.0, np.nan, 3.0]})
        out, rows = impute_columns(df, {"n": {"estrategia": "media"}, "x": {"estrategia": "media"}}, add_flags=True)
        assert out["n"].dtype == df["n"].dtype and out["n"].tolist() == [1, 2, 3]
        assert out["x"].tolist() == [1.0, 2.0, 3.0]
        assert rows[0]["n_imputados"] == 0 and "n__era_nulo" not in out.columns


class TestKnnEnDatasetsGrandes:
    def test_avisa_antes_de_empezar_si_hay_muchas_filas(self, tmp_path, monkeypatch):
        """Antes: con cientos de miles de filas el proceso parecía colgado, sin ninguna explicación."""
        from preproc.numeric import stage
        monkeypatch.setattr(stage, "KNN_SLOW_ROWS", 10)
        rng = np.random.default_rng(0)
        df = pd.DataFrame({"id": range(40), "a": rng.normal(size=40), "b": rng.normal(size=40), "c": rng.normal(size=40)})
        df.loc[[1, 2], "a"] = np.nan
        (tmp_path / "datos").mkdir()
        df.to_csv(tmp_path / "datos" / "d.csv", index=False)
        cfg = {"proyecto": {"nombre": "K", "directorio_salida": "salidas"}, "dataset": {"ruta": "datos/d.csv"},
               "variables": {"numericas": ["a", "b", "c"], "identificadoras": ["id"]}, "logging": {"consola": False},
               "limpieza": {"activar": True, "nulos_numericos": {"activar": True, "por_columna": {
                   "a": {"estrategia": "knn", "columnas_auxiliares": ["b", "c"], "n_vecinos": 3}}}},
               "reportes": {"graficos": {"activar": False}}}
        res = run_pipeline(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)
        assert res.status == "OK", res.message
        import json
        warns = json.loads((res.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))["advertencias"]
        assert any("KNN" in w and "tardar" in w for w in warns)


class TestMensajeDeValidacion:
    def test_error_previo_apunta_al_archivo_que_si_existe(self, tmp_path):
        """Antes el mensaje decía validacion_resultados.csv, que no se crea cuando la regla falla antes de limpiar."""
        df = pd.DataFrame({"id": range(10), "x": range(10)})
        (tmp_path / "datos").mkdir()
        df.to_csv(tmp_path / "datos" / "d.csv", index=False)
        cfg = {"proyecto": {"nombre": "V", "directorio_salida": "salidas"}, "dataset": {"ruta": "datos/d.csv"},
               "logging": {"consola": False}, "validacion": {"activar": True, "minimo_filas": {"valor": 1000, "severidad": "ERROR"}},
               "reportes": {"graficos": {"activar": False}}}
        res = run_pipeline(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)
        assert res.status == "ERROR" and "validacion_previa.csv" in res.message
        assert (res.run_dir / "reportes" / "validacion_previa.csv").exists()
        assert "validacion_resultados.csv" not in res.message


class TestEtiquetasInvisiblementDistintas:
    def test_tilde_separada_y_caracteres_invisibles_se_unifican(self):
        """Antes: 'José' (NFD) y 'José' (NFC) se veían idénticos pero eran dos categorías."""
        import unicodedata
        from preproc.categorical.labels import clean_labels
        nfc = "José Potosí"
        s = pd.Series([nfc, unicodedata.normalize("NFD", nfc), "La​ Paz", "La Paz"], dtype="str")
        out, stats = clean_labels(s, spaces=True, mapping=None, case=None)
        assert out.nunique() == 2 and out.iloc[0] == out.iloc[1] == nfc and out.iloc[2] == out.iloc[3] == "La Paz"
        assert stats["n_categorias_antes"] == 4 and stats["n_categorias_despues"] == 2

    def test_el_diagnostico_tambien_las_cuenta_como_una_sola(self):
        import unicodedata
        from preproc.detection.type_detector import normalize_label
        assert normalize_label("José") == normalize_label(unicodedata.normalize("NFD", "José"))


class TestExportacionConCodificacionLimitada:
    def test_caracter_no_representable_da_un_error_claro_y_no_deja_archivo_a_medias(self, tmp_path):
        """Antes: 'Error inesperado: UnicodeEncodeError' (código de salida 2) al exportar emoji en cp1252/latin-1."""
        df = pd.DataFrame({"id": range(3), "txt": ["a", "emoji 😀", "c"]})
        (tmp_path / "datos").mkdir()
        df.to_csv(tmp_path / "datos" / "d.csv", index=False)
        cfg = {"proyecto": {"nombre": "U", "directorio_salida": "salidas"}, "dataset": {"ruta": "datos/d.csv"},
               "logging": {"consola": False}, "reportes": {"graficos": {"activar": False}},
               "exportacion": {"csv": {"separador": ";", "codificacion": "cp1252", "decimal": ","}}}
        res = run_pipeline(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)
        assert res.status == "ERROR" and res.exit_code == 1, res.message
        assert "exportacion.csv.codificacion" in res.message and "utf-8-sig" in res.message
        assert not (res.run_dir / "datos" / "dataset_sin_cambios.csv").exists()


class TestEjemploDeCodigos:
    def test_el_ejemplo_de_la_lista_de_comprobacion_funciona(self, tmp_path):
        from conftest import PROJECT_ROOT
        import shutil
        shutil.copytree(PROJECT_ROOT / "datos" / "ejemplos", tmp_path / "datos" / "ejemplos")
        cfg = yaml_load(PROJECT_ROOT / "configs" / "ejemplos" / "codigos.yaml")
        cfg["logging"] = {"consola": False}
        res = run_pipeline(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)
        assert res.status == "OK", res.message
        limpio = pd.read_csv(res.run_dir / "datos" / "dataset_limpio.csv", dtype=str)
        assert limpio["codigo_cliente"].tolist() == ["007", "010", "123", "001", "002", "003"]
        assert limpio["telefono"].iloc[0] == "70012345"


def yaml_load(path):
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8"))

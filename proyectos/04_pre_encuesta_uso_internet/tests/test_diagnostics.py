"""Pruebas del diagnóstico inicial, los reportes y los gráficos (Fase 3).

Los números esperados se calculan AQUÍ de forma independiente (con numpy y Python
puro), no llamando a las mismas funciones que se están probando.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from preproc.config.defaults import deep_merge
from preproc.config.loader import load_settings
from preproc.core.context import PipelineContext
from preproc.core.pipeline import run_pipeline
from preproc.detection import roles as R
from preproc.detection.stage import detect_types_stage
from preproc.detection.type_detector import detect_types
from preproc.io.readers import load_dataset
from preproc.core.transform_log import TransformLog
from preproc.io.run_manager import create_run
from preproc.profiling import diagnostics as D
from preproc.profiling.plots import _Namer, histogram_values, make_initial_plots
from preproc.profiling.report_io import df_to_markdown, write_report_csv, write_text
from preproc.profiling.stage import initial_diagnostics_stage
from preproc.utils.errors import ExportError

from conftest import PROJECT_ROOT, write_yaml

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _settings(tmp_path: Path, df: pd.DataFrame, extra: dict | None = None):
    (tmp_path / "datos").mkdir(exist_ok=True)
    df.to_csv(tmp_path / "datos" / "d.csv", index=False)
    cfg = deep_merge({"dataset": {"ruta": "datos/d.csv"}}, extra or {})
    return load_settings(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)


def _diag(tmp_path: Path, df: pd.DataFrame, extra: dict | None = None):
    settings = _settings(tmp_path, df, extra)
    loaded = load_dataset(settings, TransformLog()).df
    detection = detect_types(loaded, settings)
    return loaded, settings, D.build_diagnostics(loaded, detection, settings)


# --------------------------------------------------------------------------
# Numéricas
# --------------------------------------------------------------------------
class TestNumericas:
    def test_valores_conocidos(self, tmp_path):
        values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 100, -5, 0, 0]
        df = pd.DataFrame({"x": values + [np.nan, np.inf]})
        loaded, _, diag = _diag(tmp_path, df, {"variables": {"numericas": ["x"]}})
        row = diag.tables["numericas"].set_index("columna").loc["x"]

        arr = np.array(values, dtype=float)
        q1, med, q3 = np.percentile(arr, [25, 50, 75])
        low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        z = np.abs(arr - arr.mean()) / arr.std(ddof=1)

        assert row["n_validos"] == len(values)
        assert row["n_nulos"] == 1 and row["n_infinitos"] == 1
        assert row["n_negativos"] == 1 and row["n_ceros"] == 2
        assert row["minimo"] == -5 and row["maximo"] == 100
        assert row["media"] == pytest.approx(arr.mean())
        assert row["desv_est"] == pytest.approx(arr.std(ddof=1))
        assert row["mediana"] == pytest.approx(med)
        assert row["limite_iqr_inf"] == pytest.approx(low) and row["limite_iqr_sup"] == pytest.approx(high)
        assert row["n_atipicos_iqr"] == int(((arr < low) | (arr > high)).sum())
        assert row["n_atipicos_z"] == int((z > 3).sum())

    def test_el_infinito_no_cuenta_como_valor_valido_ni_como_atipico(self, tmp_path):
        df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0, np.inf, -np.inf]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"numericas": ["x"]}})
        row = diag.tables["numericas"].iloc[0]
        assert row["n_infinitos"] == 2 and row["n_validos"] == 5 and row["n_atipicos_iqr"] == 0

    def test_texto_numerico_con_marcadores_se_cuenta_aparte(self, tmp_path):
        df = pd.DataFrame({"m": ["10.5", "20", "N/D", "30", "abc", "40"]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"numericas": ["m"]}, "dataset": {"valores_nulos": [""]}})
        row = diag.tables["numericas"].iloc[0]
        assert row["n_texto_no_numerico"] == 2 and row["n_validos"] == 4

    def test_columna_numerica_sin_valores_no_rompe(self, tmp_path):
        df = pd.DataFrame({"x": [np.nan] * 5, "y": [1.0, 2.0, 3.0, 4.0, 5.0]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"numericas": ["x", "y"]}})
        tbl = diag.tables["numericas"].set_index("columna")
        assert tbl.at["x", "n_validos"] == 0 and tbl.at["y", "n_validos"] == 5

    def test_serie_constante_no_divide_por_cero(self, tmp_path):
        df = pd.DataFrame({"x": [3.0] * 10})
        _, _, diag = _diag(tmp_path, df, {"variables": {"numericas": ["x"]}})
        assert diag.tables["numericas"].iloc[0]["n_atipicos_z"] == 0


# --------------------------------------------------------------------------
# Categóricas, duplicados, resumen
# --------------------------------------------------------------------------
class TestCategoricasYGenerales:
    def test_inconsistencias_y_etiquetas_visibles(self, tmp_path):
        df = pd.DataFrame({"d": ["La Paz", "la paz", "La Paz ", "Oruro"] * 5 + ["Beni"]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"categoricas": ["d"]}})
        row = diag.tables["categoricas"].iloc[0]
        assert (row["n_unicos"], row["n_unicos_normalizados"], row["inconsistencias_formato"]) == (5, 3, 2)
        labels = diag.tables["frecuencias_categoricas"]["categoria"].tolist()
        assert '"La Paz "' in labels  # el espacio sobrante se ve gracias a las comillas

    def test_frecuencias_se_recortan_y_suman_el_resto(self, tmp_path):
        df = pd.DataFrame({"c": [f"cat{i % 6}" for i in range(60)]})
        settings = _settings(tmp_path, df, {"variables": {"categoricas": ["c"]}, "reportes": {"frecuencias_max_categorias": 4}})
        loaded = load_dataset(settings, TransformLog()).df
        diag = D.build_diagnostics(loaded, detect_types(loaded, settings), settings)
        freq = diag.tables["frecuencias_categoricas"]
        assert len(freq) == 5 and freq["n"].sum() == 60
        assert freq.iloc[-1]["categoria"].startswith("(otras 2 categorías)")

    def test_duplicados_exactos_e_identificadores(self, tmp_path):
        df = pd.DataFrame({"id": [1, 2, 2, 3, 3, 3], "v": [10, 20, 20, 30, 31, 30]})
        _, _, diag = _diag(tmp_path, df, {"dataset": {"identificadores": ["id"]}})
        tbl = diag.tables["duplicados"].set_index("tipo")
        assert tbl.at["fila completa", "filas_repetidas"] == int(df.duplicated().sum()) == 2
        assert tbl.at["fila completa", "filas_involucradas"] == 4
        assert tbl.at["identificador repetido", "filas_repetidas"] == 3

    def test_clave_temporal_repetida(self, tmp_path):
        df = pd.DataFrame({"f": ["2026-01-01", "2026-01-01", "2026-01-02"], "s": ["A", "A", "A"], "v": [1, 2, 3]})
        _, _, diag = _diag(tmp_path, df, {"limpieza": {"fechas": {"clave_temporal": ["f", "s"]}}})
        tbl = diag.tables["duplicados"].set_index("tipo")
        assert tbl.at["clave temporal repetida", "filas_repetidas"] == 1

    def test_clave_temporal_con_columna_inexistente_se_ignora(self, tmp_path):
        df = pd.DataFrame({"f": ["2026-01-01"], "v": [1]})
        _, _, diag = _diag(tmp_path, df, {"limpieza": {"fechas": {"clave_temporal": ["no_existe"]}}})
        assert "clave temporal repetida" not in diag.tables["duplicados"]["tipo"].tolist()

    def test_resumen_general(self, tmp_path):
        df = pd.DataFrame({"a": [1, 1, 2, np.nan], "b": ["x"] * 4, "c": [np.nan] * 4})
        _, _, diag = _diag(tmp_path, df)
        s = diag.tables["resumen_general"].set_index("indicador")["valor"]
        assert s["Filas"] == 4 and s["Columnas"] == 3
        assert s["Columnas con todos los valores ausentes"] == 1
        assert s["Celdas ausentes (total)"] == 5
        assert s["Columnas con al menos un valor ausente"] == 2

    def test_hallazgos_en_lenguaje_claro(self, tmp_path):
        df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 2.0, 1.0, 2.0, 3.0, 500.0, np.nan, 2.0]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"numericas": ["x"]}})
        text = " ".join(diag.findings)
        assert "valores ausentes" in text and "atípicos" in text


# --------------------------------------------------------------------------
# Temporales
# --------------------------------------------------------------------------
def _expected_missing(dates: list[dt.date]) -> tuple[int, int]:
    """(esperados, observados) por días, calculado con Python puro."""
    observed = set(dates)
    first, last = min(observed), max(observed)
    return (last - first).days + 1, len(observed)


class TestTemporales:
    def _daily_with_gaps(self):
        start = dt.date(2026, 1, 1)
        all_days = [start + dt.timedelta(days=i) for i in range(30)]
        removed = {all_days[3], all_days[4], all_days[10], all_days[20]}
        kept = [d for d in all_days if d not in removed]
        return kept

    def test_periodos_faltantes_diarios_coinciden_con_el_calculo_independiente(self, tmp_path):
        kept = self._daily_with_gaps()
        df = pd.DataFrame({"fecha": [d.isoformat() for d in kept], "v": range(len(kept))})
        _, _, diag = _diag(tmp_path, df, {"variables": {"temporales": ["fecha"]}})
        row = diag.tables["temporales"].iloc[0]
        expected, observed = _expected_missing(kept)
        assert row["frecuencia_inferida"] == "D"
        assert (row["periodos_esperados"], row["periodos_observados"]) == (expected, observed)
        assert row["periodos_faltantes"] == 4
        assert row["minimo"] == "2026-01-01" and row["maximo"] == kept[-1].isoformat()

    def test_el_orden_del_archivo_no_cambia_el_resultado_pero_se_informa(self, tmp_path):
        kept = self._daily_with_gaps()
        shuffled = list(reversed(kept))
        df = pd.DataFrame({"fecha": [d.isoformat() for d in shuffled]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"temporales": ["fecha"]}})
        row = diag.tables["temporales"].iloc[0]
        assert row["periodos_faltantes"] == 4 and bool(row["ordenada_en_el_archivo"]) is False

    def test_fechas_invalidas_se_cuentan(self, tmp_path):
        days = [dt.date(2026, 1, 1) + dt.timedelta(days=i) for i in range(28)]
        values = [d.isoformat() for d in days] + ["2026-13-45", "ayer"]
        df = pd.DataFrame({"fecha": values})
        _, _, diag = _diag(tmp_path, df, {"variables": {"temporales": ["fecha"]}})
        row = diag.tables["temporales"].iloc[0]
        assert row["n_invalidas"] == 2 and row["n_no_nulos"] == 30

    def test_nulos_no_son_fechas_invalidas(self, tmp_path):
        days = [(dt.date(2026, 1, 1) + dt.timedelta(days=i)).isoformat() for i in range(10)]
        df = pd.DataFrame({"fecha": days + [None, None]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"temporales": ["fecha"]}})
        assert diag.tables["temporales"].iloc[0]["n_invalidas"] == 0

    def test_periodos_faltantes_por_grupo(self, tmp_path):
        a = [dt.date(2026, 3, 1) + dt.timedelta(days=i) for i in range(10)]            # completo
        b = [d for d in a if d not in {dt.date(2026, 3, 4), dt.date(2026, 3, 5), dt.date(2026, 3, 8)}]
        df = pd.DataFrame({
            "fecha": [d.isoformat() for d in a + b],
            "sucursal": ["A"] * len(a) + ["B"] * len(b),
        })
        extra = {"variables": {"temporales": ["fecha"], "categoricas": ["sucursal"]},
                 "limpieza": {"fechas": {"agrupar_por": ["sucursal"]}}}
        _, _, diag = _diag(tmp_path, df, extra)
        groups = diag.tables["periodos_faltantes_por_grupo"].set_index("grupo")
        assert groups.at["A", "periodos_faltantes"] == 0
        assert groups.at["B", "periodos_faltantes"] == 3
        assert groups.at["B", "periodos_esperados"] == _expected_missing(b)[0]

    def test_agrupar_por_con_columna_inexistente_se_ignora(self, tmp_path):
        days = [(dt.date(2026, 1, 1) + dt.timedelta(days=i)).isoformat() for i in range(10)]
        df = pd.DataFrame({"fecha": days})
        extra = {"variables": {"temporales": ["fecha"]}, "limpieza": {"fechas": {"agrupar_por": ["no_existe"]}}}
        _, _, diag = _diag(tmp_path, df, extra)
        assert "periodos_faltantes_por_grupo" not in diag.tables

    @pytest.mark.parametrize("freq, code", [("D", "D"), ("W-MON", "W"), ("MS", "M"), ("QS", "Q"), ("YS", "Y"), ("h", "h")])
    def test_frecuencia_inferida(self, freq, code):
        dates = pd.Series(pd.date_range("2024-01-01", periods=30, freq=freq))
        assert D.infer_frequency(dates) == code

    def test_frecuencia_irregular_e_indeterminada(self):
        irregular = pd.Series(pd.to_datetime(["2026-01-01", "2026-01-03", "2026-01-20", "2026-03-01", "2026-03-04"]))
        assert D.infer_frequency(irregular) == "irregular"
        assert D.infer_frequency(pd.Series(pd.to_datetime(["2026-01-01", "2026-01-02"]))) == "indeterminada"

    def test_frecuencia_mensual_faltantes(self, tmp_path):
        months = pd.date_range("2025-01-01", periods=12, freq="MS").delete([3, 4]).strftime("%Y-%m-%d")
        _, _, diag = _diag(tmp_path, pd.DataFrame({"f": months}), {"variables": {"temporales": ["f"]}})
        row = diag.tables["temporales"].iloc[0]
        assert row["frecuencia_inferida"] == "M" and row["periodos_faltantes"] == 2

    def test_formato_no_reconocido_no_se_adivina(self, tmp_path):
        df = pd.DataFrame({"f": [f"{d:02d}.03.2026" for d in range(1, 29)]})
        _, _, diag = _diag(tmp_path, df, {"variables": {"temporales": ["f"]}})
        row = diag.tables["temporales"].iloc[0]
        assert "no reconocido" in row["formato"] and "formatos_fecha" in row["observacion"]
        assert row["n_invalidas"] == row["n_no_nulos"]

    def test_componente_de_fecha_numerico_no_se_trata_como_fecha_completa(self, tmp_path):
        df = pd.DataFrame({"mes": list(range(1, 13)) * 3})
        _, _, diag = _diag(tmp_path, df)
        assert "temporales" not in diag.tables

    def test_datetime_con_zona_horaria(self, tmp_path):
        loaded = pd.DataFrame({"f": pd.date_range("2026-01-01", periods=20, tz="America/La_Paz")})
        settings = _settings(tmp_path, pd.DataFrame({"x": [1]}))
        det = detect_types(loaded, settings)
        diag = D.build_diagnostics(loaded, det, settings)
        assert diag.tables["temporales"].iloc[0]["periodos_faltantes"] == 0


# --------------------------------------------------------------------------
# Archivos de reporte
# --------------------------------------------------------------------------
class TestReportIO:
    def test_markdown_escapa_barras_y_formatea_numeros(self):
        df = pd.DataFrame({"a": ["x|y", None], "b": [4e4, 0.00001234], "c": [True, False]})
        md = df_to_markdown(df)
        assert "x\\|y" in md and "40000" in md and "1.234e-05" in md and "e+04" not in md
        assert "sí" in md and "no" in md

    def test_markdown_recorta_y_avisa(self):
        md = df_to_markdown(pd.DataFrame({"a": range(10)}), max_rows=3)
        assert "se muestran 3 de 10 filas" in md

    def test_markdown_vacio(self):
        assert "sin datos" in df_to_markdown(pd.DataFrame())

    def test_no_se_sobrescribe(self, tmp_path):
        s = _settings(tmp_path, pd.DataFrame({"x": [1]}))
        write_text("a", tmp_path / "r.md")
        with pytest.raises(ExportError):
            write_text("b", tmp_path / "r.md")
        write_report_csv(pd.DataFrame({"a": [1]}), tmp_path / "t.csv", s)
        with pytest.raises(ExportError):
            write_report_csv(pd.DataFrame({"a": [1]}), tmp_path / "t.csv", s)

    def test_csv_usa_utf8_sig_para_excel(self, tmp_path):
        s = _settings(tmp_path, pd.DataFrame({"x": [1]}))
        path = write_report_csv(pd.DataFrame({"depto": ["Potosí"]}), tmp_path / "t.csv", s)
        assert path.read_bytes().startswith(b"\xef\xbb\xbf")


class TestGraficos:
    def _make(self, tmp_path, df, extra=None, **kw):
        loaded, settings, diag = _diag(tmp_path, df, extra)
        roles = dict(zip(*(detect_types(loaded, settings)[["columna", "rol"]].T.values)))
        files, notices = make_initial_plots(loaded, roles, diag, tmp_path / "g", dpi=60, max_per_type=kw.get("max", 20))
        return files, notices

    def test_se_generan_png_validos_solo_de_los_tipos_presentes(self, tmp_path):
        rng = np.random.default_rng(1)
        df = pd.DataFrame({"x": rng.normal(size=200), "c": rng.choice(["a", "b", "c"], 200)})
        files, notices = self._make(tmp_path, df)
        assert set(files) == {"mapa_de_ausentes.png", "ausentes_por_columna.png", "numerica_x.png", "categorica_c.png"}
        for name in files:
            assert (tmp_path / "g" / name).read_bytes().startswith(PNG_SIGNATURE)
        assert not any(f.startswith("temporal_") for f in files) and notices == []

    def test_nombres_de_archivo_seguros_y_sin_repetirse(self):
        namer = _Namer()
        a, b, c = namer("numerica", "a b"), namer("numerica", "a_b"), namer("numerica", "Ñandú (kg)/año")
        assert len({a, b, c}) == 3
        for name in (a, b, c):
            assert re.fullmatch(r"[a-z0-9_]+\.png", name)

    def test_columna_con_nombre_raro_se_grafica(self, tmp_path):
        rng = np.random.default_rng(2)
        df = pd.DataFrame({"Ñandú (kg)/año": rng.normal(size=100)})
        files, _ = self._make(tmp_path, df, {"variables": {"numericas": ["Ñandú (kg)/año"]}})
        assert any(f.startswith("numerica_") for f in files)

    def test_columna_sin_datos_se_omite_sin_error(self, tmp_path):
        df = pd.DataFrame({"x": [np.nan] * 10, "y": np.arange(10.0)})
        files, notices = self._make(tmp_path, df, {"variables": {"numericas": ["x", "y"]}})
        assert "numerica_y.png" in files and "numerica_x.png" not in files and notices == []

    def test_limite_por_tipo_se_informa(self, tmp_path):
        rng = np.random.default_rng(3)
        df = pd.DataFrame({f"n{i}": rng.normal(size=50) for i in range(5)})
        files, notices = self._make(tmp_path, df, {"variables": {"numericas": list(df.columns)}}, max=2)
        assert sum(f.startswith("numerica_") for f in files) == 2
        assert any("2 de 5" in n for n in notices)

    def test_serie_temporal_con_huecos(self, tmp_path):
        days = pd.date_range("2026-01-01", periods=40).delete([5, 6, 7]).strftime("%Y-%m-%d")
        files, _ = self._make(tmp_path, pd.DataFrame({"f": days}), {"variables": {"temporales": ["f"]}})
        assert "temporal_f.png" in files

    def test_histograma_omite_solo_los_valores_muy_extremos(self):
        values = pd.Series([1.0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 1e6])
        shown, n_far = histogram_values(values)
        assert n_far == 1 and shown.max() == 10
        shown, n_far = histogram_values(pd.Series([1.0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 14]))
        assert n_far == 0 and len(shown) == 11
        shown, n_far = histogram_values(pd.Series([5.0] * 20 + [9.0]))  # IQR = 0: no se recorta nada
        assert n_far == 0 and len(shown) == 21

    def test_valores_extremos_no_rompen_el_histograma(self, tmp_path):
        df = pd.DataFrame({"x": [1.0] * 50 + [2.0] * 50 + [1e9]})
        files, _ = self._make(tmp_path, df, {"variables": {"numericas": ["x"]}})
        assert "numerica_x.png" in files


# --------------------------------------------------------------------------
# Pipeline completo
# --------------------------------------------------------------------------
def _example_config(tmp_path: Path, name: str, extra: dict | None = None) -> Path:
    data = yaml.safe_load((PROJECT_ROOT / "configs" / "ejemplos" / f"{name}.yaml").read_text(encoding="utf-8"))
    data.setdefault("proyecto", {})["directorio_salida"] = str(tmp_path / "salidas")
    data["logging"] = {"nivel": "INFO", "consola": False}
    for key, value in (extra or {}).items():
        data.setdefault(key, {}).update(value)
    return write_yaml(tmp_path / f"{name}.yaml", data)


def _summary(run_dir: Path) -> dict:
    return json.loads((run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


class TestPipelineFase3:
    def test_mixto_genera_reportes_tablas_y_graficos(self, tmp_path):
        result = run_pipeline(_example_config(tmp_path, "mixto"))
        assert result.status == "OK"
        rep = result.run_dir / "reportes"
        for name in ("deteccion_de_tipos.csv", "diagnostico_inicial.md", "diagnostico_inicial_numericas.csv",
                     "diagnostico_inicial_temporales.csv", "diagnostico_inicial_categoricas.csv"):
            assert (rep / name).is_file(), name
        pngs = sorted((rep / "graficos" / "inicial").glob("*.png"))
        assert len(pngs) >= 10 and all(p.read_bytes().startswith(PNG_SIGNATURE) for p in pngs)
        md = (rep / "diagnostico_inicial.md").read_text(encoding="utf-8")
        assert "## 1. Hallazgos principales" in md and "graficos/inicial/mapa_de_ausentes.png" in md
        # Todos los gráficos enlazados existen.
        for link in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", md):
            assert (rep / link).is_file(), link

    def test_el_resumen_incluye_tipos_y_archivos(self, tmp_path):
        result = run_pipeline(_example_config(tmp_path, "mixto"))
        summary = _summary(result.run_dir)
        assert summary["tipos_de_columnas"] == {"identificadora": 1, "temporal": 1, "categorica": 7, "numerica": 5}
        kinds = {o["tipo"] for o in summary["archivos_generados"]}
        assert {"reporte_deteccion", "reporte_inicial", "grafico_inicial", "dataset_sin_cambios"} <= kinds

    def test_el_dataset_exportado_sigue_identico_al_original(self, tmp_path):
        result = run_pipeline(_example_config(tmp_path, "mixto"))
        original = pd.read_csv(PROJECT_ROOT / "datos" / "ejemplos" / "mixto.csv", keep_default_na=False)
        exported = pd.read_csv(result.run_dir / "datos" / "dataset_sin_cambios.csv", encoding="utf-8-sig", keep_default_na=False)
        pd.testing.assert_frame_equal(original, exported)

    def test_las_etapas_no_modifican_el_dataframe_de_trabajo(self, tmp_path):
        cfg = _example_config(tmp_path, "mixto", {"reportes": {"graficos": {"activar": False}}})
        settings = load_settings(cfg)
        run = create_run(tmp_path / "run_out")
        ctx = PipelineContext(settings=settings, run=run)
        loaded = load_dataset(settings, ctx.tlog)
        ctx.df_raw, ctx.df = loaded.df, loaded.df.copy()
        before = ctx.df.copy(deep=True)
        detect_types_stage(ctx)
        initial_diagnostics_stage(ctx)
        pd.testing.assert_frame_equal(ctx.df, before)
        pd.testing.assert_frame_equal(ctx.df_raw, before)

    def test_graficos_apagados_no_crean_png(self, tmp_path):
        result = run_pipeline(_example_config(tmp_path, "numerico", {"reportes": {"graficos": {"activar": False}}}))
        assert not (result.run_dir / "reportes" / "graficos").exists()
        assert (result.run_dir / "reportes" / "diagnostico_inicial.md").is_file()

    def test_revision_manual_genera_advertencia(self, tmp_path):
        result = run_pipeline(_example_config(tmp_path, "numerico"))
        warnings = _summary(result.run_dir)["advertencias"]
        assert any("revision_manual" in w and "version_sistema" in w for w in warnings)

    def test_deteccion_apagada_solo_usa_roles_manuales(self, tmp_path):
        cfg = _example_config(tmp_path, "mixto", {"deteccion": {"activar": False}, "reportes": {"graficos": {"activar": False}}})
        data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        data["variables"]["categoricas"].remove("genero")
        write_yaml(cfg, data)
        result = run_pipeline(cfg)
        assert result.status == "OK"
        assert _summary(result.run_dir)["tipos_de_columnas"]["sin_clasificar"] == 1
        assert not (result.run_dir / "reportes" / "deteccion_de_tipos.csv").exists()
        md = (result.run_dir / "reportes" / "diagnostico_inicial.md").read_text(encoding="utf-8")
        assert "sin_clasificar" in md and "detección automática apagada" in md

    def test_etapas_apagadas_no_generan_nada(self, tmp_path):
        extra = {"deteccion": {"activar": False}, "reportes": {"diagnostico_inicial": False, "diagnostico_final": False}}
        cfg = _example_config(tmp_path, "mixto", extra)
        data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        data["exportacion"] = {"generar": {"reporte_inicial": False, "reporte_deteccion": False, "reporte_final": False}}
        write_yaml(cfg, data)
        result = run_pipeline(cfg)
        assert result.status == "OK" and _summary(result.run_dir)["advertencias"] == []
        assert list((result.run_dir / "reportes").iterdir()) == []

    def test_pedir_reporte_con_la_etapa_apagada_avisa(self, tmp_path):
        cfg = _example_config(tmp_path, "mixto", {"reportes": {"diagnostico_inicial": False}})
        result = run_pipeline(cfg)
        warnings = _summary(result.run_dir)["advertencias"]
        assert any("reporte_inicial" in w and "reportes.diagnostico_inicial" in w for w in warnings)

    def test_formato_de_fecha_desconocido_no_detiene_el_proceso(self, tmp_path):
        df = pd.DataFrame({"f": [f"{d:02d}.03.2026" for d in range(1, 29)], "v": range(28)})
        (tmp_path / "datos").mkdir()
        df.to_csv(tmp_path / "datos" / "d.csv", index=False)
        cfg = write_yaml(tmp_path / "s.yaml", {
            "dataset": {"ruta": "datos/d.csv"}, "variables": {"temporales": ["f"]},
            "logging": {"consola": False}, "reportes": {"graficos": {"activar": False}},
        })
        result = run_pipeline(cfg, base_dir=tmp_path)
        assert result.status == "OK"
        md = (result.run_dir / "reportes" / "diagnostico_inicial.md").read_text(encoding="utf-8")
        assert "no reconocido" in md

    def test_privacidad_el_log_y_el_registro_no_contienen_valores_de_filas(self, tmp_path):
        result = run_pipeline(_example_config(tmp_path, "categorico"))
        df = pd.read_csv(PROJECT_ROOT / "datos" / "ejemplos" / "categorico.csv", dtype=str)
        sensitive = set()
        for col in df.columns.drop("id_cliente"):  # todas las columnas de texto: ningún valor debe filtrarse
            sensitive |= {v.strip() for v in df[col].dropna().unique() if len(v.strip()) >= 4}
        names = " ".join(df.columns).lower()
        sensitive = {v for v in sensitive if v.lower() not in names}
        assert sensitive, "la prueba necesita valores para vigilar"
        for path in (result.run_dir / "logs").iterdir():
            text = path.read_text(encoding="utf-8-sig")
            leaked = [v for v in sensitive if v in text]
            assert not leaked, f"{path.name} contiene valores de filas: {leaked[:3]}"

    def test_todos_los_ejemplos_corren_con_deteccion_y_diagnostico(self, tmp_path):
        for name in ("numerico", "categorico", "temporal", "mixto"):
            sub = tmp_path / name
            sub.mkdir()
            result = run_pipeline(_example_config(sub, name, {"reportes": {"graficos": {"activar": False}}}))
            assert result.status == "OK", name
            assert (result.run_dir / "reportes" / "diagnostico_inicial.md").is_file()

    def test_temporal_ejemplo_tiene_huecos_por_sucursal(self, tmp_path):
        cfg = _example_config(tmp_path, "temporal", {"reportes": {"graficos": {"activar": False}}})
        data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        data["limpieza"]["fechas"]["agrupar_por"] = ["sucursal"]
        write_yaml(cfg, data)
        result = run_pipeline(cfg)
        groups = pd.read_csv(result.run_dir / "reportes" / "diagnostico_inicial_periodos_faltantes_por_grupo.csv",
                             encoding="utf-8-sig")
        # Recalculado de forma independiente a partir del CSV original.
        raw = pd.read_csv(PROJECT_ROOT / "datos" / "ejemplos" / "temporal.csv")
        raw["d"] = pd.to_datetime(raw["fecha"], format="%Y-%m-%d", errors="coerce")
        for _, row in groups[groups["columna_fecha"] == "fecha"].iterrows():
            days = raw[raw["sucursal"] == row["grupo"]]["d"].dropna().dt.date
            expected, observed = _expected_missing(sorted(set(days)))
            assert (row["periodos_esperados"], row["periodos_observados"]) == (expected, observed)
        assert len(groups[groups["columna_fecha"] == "fecha"]) == 2

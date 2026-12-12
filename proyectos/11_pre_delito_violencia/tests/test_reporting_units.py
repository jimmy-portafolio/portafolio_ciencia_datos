"""Pruebas unitarias de la Fase 8: documento Markdown/HTML, dataset final, tablas y gráficos antes/después.

Los valores esperados están calculados a mano a partir de tablas pequeñas.
"""

from __future__ import annotations

from html.parser import HTMLParser

import numpy as np
import pandas as pd
import pytest

from preproc.core.context import PipelineContext
from preproc.core.transform_log import TransformLog
from preproc.detection import roles as R
from preproc.profiling.diagnostics import Diagnostics, TemporalParsed, general_summary, types_and_nulls
from preproc.reporting import compare
from preproc.reporting.compare_plots import make_comparison_plots, plot_missing_compare
from preproc.reporting.datasets import final_dataset, role_from_dtype
from preproc.reporting.document import Document, to_html, to_markdown

nan = np.nan


# ---------------------------------------------------------------------------------------------------------------- documento
def _doc() -> Document:
    d = Document("Título <x>")
    d.heading("1. Sección", 2)
    d.para("Texto con **negrita**, `código` y <script>alert(1)</script>.")
    d.bullets(["uno", "dos & tres"])
    d.table(pd.DataFrame({"a": [1, 2, 3], "b": ["x|y", "<b>", None]}), max_rows=2)
    d.image("graficos/g.png", "mi gráfico")
    return d


class TestDocumento:
    def test_markdown(self):
        md = to_markdown(_doc())
        assert md.startswith("# Título <x>\n")
        assert "## 1. Sección" in md and "- uno\n- dos & tres" in md
        assert "| a | b |" in md and "x\\|y" in md                        # la barra vertical se escapa en la tabla
        assert "se muestran 2 de 3 filas" in md
        assert "![mi gráfico](graficos/g.png)" in md

    def test_bullets_vacios_no_agregan_nada(self):
        d = Document("T")
        d.bullets([])
        assert d.blocks == []

    def test_html_escapa_y_convierte_formato(self, tmp_path):
        html = to_html(_doc(), tmp_path)
        assert "<script>" not in html and "&lt;script&gt;" in html          # nada del texto se ejecuta
        assert "<strong>negrita</strong>" in html and "<code>código</code>" in html
        assert "<li>dos &amp; tres</li>" in html
        assert "<td>x|y</td>" in html and "<td>&lt;b&gt;</td>" in html     # la barra se muestra sin la barra invertida
        assert "se muestran 2 de 3 filas" in html
        assert '<html lang="es">' in html and "<title>Título &lt;x&gt;</title>" in html

    def test_html_incrusta_imagenes(self, tmp_path):
        (tmp_path / "graficos").mkdir()
        (tmp_path / "graficos" / "g.png").write_bytes(b"\x89PNG-falso")
        html = to_html(_doc(), tmp_path)
        assert 'src="data:image/png;base64,' in html and "graficos/g.png" not in html

    def test_html_imagen_ausente_no_falla(self, tmp_path):
        assert "imagen no disponible: graficos/g.png" in to_html(_doc(), tmp_path)

    def test_html_bien_formado(self, tmp_path):
        stack: list[str] = []
        void = {"meta", "img", "br"}

        class P(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag not in void:
                    stack.append(tag)

            def handle_endtag(self, tag):
                assert stack and stack.pop() == tag, tag

        P().feed(to_html(_doc(), tmp_path))
        assert stack == []

    def test_tabla_vacia(self, tmp_path):
        d = Document("T")
        d.table(pd.DataFrame())
        assert "(sin datos)" in to_markdown(d) and "(sin datos)" in to_html(d, tmp_path)


# ---------------------------------------------------------------------------------------------------------- dataset final
class TestDatasetFinal:
    def _ctx(self, tmp_path, make_project_dfs):
        from preproc.config.loader import load_settings
        from preproc.io.run_manager import create_run
        from tests.conftest import write_yaml
        write_yaml(tmp_path / "s.yaml", {"dataset": {"ruta": "d.csv"}})
        pd.DataFrame({"a": [1]}).to_csv(tmp_path / "d.csv", index=False)
        ctx = PipelineContext(settings=load_settings(tmp_path / "s.yaml", base_dir=tmp_path), run=create_run(tmp_path / "out"))
        ctx.df_raw, ctx.df_clean = make_project_dfs
        return ctx

    def test_prioridad_limpio_y_luego_original(self, tmp_path):
        raw, clean = (pd.DataFrame({"a": [i]}) for i in (1, 2))
        assert final_dataset(self._ctx(tmp_path, (raw, clean)))[0] == "limpio"
        name, frame = final_dataset(self._ctx(tmp_path, (raw, None)))
        assert name == "original" and frame is raw

    @pytest.mark.parametrize("values,expected", [
        (pd.Series([1.0, 2.0]), R.NUMERIC), (pd.Series([1, 2], dtype="int8"), R.NUMERIC),
        (pd.Series(pd.to_datetime(["2025-01-01"])), R.TEMPORAL), (pd.Series(["a", "b"]), R.CATEGORICAL),
        (pd.Series([True, False]), R.CATEGORICAL),
    ])
    def test_rol_segun_dtype(self, values, expected):
        assert role_from_dtype(values) == expected

    def test_columnas_conservadas_mantienen_el_rol_detectado(self, tmp_path):
        """Una columna numérica que el usuario declaró categórica (p. ej. un código) NO cambia de rol por su dtype."""
        from preproc.reporting.datasets import final_detection
        raw = pd.DataFrame({"codigo": [1, 2, 3]})
        ctx = self._ctx(tmp_path, (raw, raw))
        ctx.detection = pd.DataFrame({"columna": ["codigo"], "rol": [R.CATEGORICAL], "origen": ["manual"], "subtipo": "",
                                      "criterio": "manual", "formato_fecha": "", "observacion": ""})
        ctx.derived_columns = {"codigo__x": "creada en una prueba"}
        out = final_detection(ctx, pd.DataFrame({"codigo": [1, 2, 3], "codigo__x": [0.5, 1.5, 2.5]})).set_index("columna")
        assert out.loc["codigo", "rol"] == R.CATEGORICAL and out.loc["codigo", "origen"] == "manual"
        assert out.loc["codigo__x", "rol"] == R.NUMERIC and out.loc["codigo__x", "origen"] == "derivada"
        assert out.loc["codigo__x", "criterio"] == "creada en una prueba"

    @pytest.mark.parametrize("before,after", [(nan, 3), (3, nan), (None, 3), (3, None), ("x", 3)])
    def test_cambio_sin_dato_es_vacio(self, before, after):
        assert compare._delta(before, after) is None

    def test_cambio_es_despues_menos_antes(self):
        assert compare._delta(10, 7.5) == -2.5


# ------------------------------------------------------------------------------------------------------------------ tablas
def _diag(df: pd.DataFrame, roles: dict[str, str], **extra_tables) -> Diagnostics:
    det = pd.DataFrame({"columna": list(df.columns), "rol": [roles[c] for c in df.columns]})
    d = Diagnostics()
    d.tables["resumen_general"] = general_summary(df)
    d.tables["tipos_y_nulos"] = types_and_nulls(df, det)
    d.tables["duplicados"] = pd.DataFrame([{"tipo": "fila completa", "columnas": "(fila completa)",
                                            "filas_repetidas": int(df.duplicated().sum()), "filas_involucradas": int(df.duplicated(keep=False).sum())}])
    d.tables.update(extra_tables)
    return d


BEFORE = pd.DataFrame({"x": [1.0, nan, 3.0, 3.0], "y": ["a", "a", "b", "b"], "z": [1, 1, 1, 1]})
AFTER = pd.DataFrame({"x": [1.0, 2.0, 3.0, 3.0], "y": ["a", "a", "b", "b"], "x__era_nulo": [0, 1, 0, 0]})
ROLES = {"x": R.NUMERIC, "y": R.CATEGORICAL, "z": R.NUMERIC, "x__era_nulo": R.NUMERIC}


class TestTablasComparacion:
    def test_resumen(self):
        t = compare.summary_table(_diag(BEFORE, ROLES), _diag(AFTER, ROLES), BEFORE, AFTER).set_index("indicador")
        assert t.loc["Filas", ["antes", "despues", "cambio"]].tolist() == [4, 4, 0]
        assert t.loc["Columnas", ["antes", "despues", "cambio"]].tolist() == [3, 3, 0]
        # ausentes: x tenía 1 (fila 2); en las columnas comunes (x, y) quedan 0
        assert t.loc[compare.KEPT_NULLS, ["antes", "despues", "cambio"]].tolist() == [1, 0, -1]
        assert t.loc["Celdas ausentes (total)", ["antes", "despues"]].tolist() == [1, 0]

    def test_duplicados_se_cuentan_sin_las_columnas_nuevas(self):
        # Antes: (1,a),(nan,a),(3,b),(3,b): una repetición. Después: ninguna fila completa se repite en x, y... salvo (3,b),(3,b).
        # El indicador x__era_nulo vale 0 en las dos filas (3,b): tampoco las distingue. Se prueba con un indicador que SÍ las distingue.
        after = AFTER.assign(es_duplicado=[0, 0, 0, 1])
        t = compare.summary_table(_diag(BEFORE, ROLES), _diag(after, {**ROLES, "es_duplicado": R.NUMERIC}), BEFORE, after).set_index("indicador")
        dup = t.loc[compare.DUP_ROWS]
        assert dup["antes"] == 1 and dup["despues"] == 1                      # con el indicador, la fila completa ya no se repetiría (0)
        raw = general_summary(after).set_index("indicador")["valor"]
        assert raw[compare.DUP_ROWS] == 0                                     # lo que SÍ habría dicho el cálculo ingenuo

    def test_tabla_de_duplicados(self):
        after = AFTER.assign(es_duplicado=[0, 0, 0, 1])
        t = compare.duplicates_table(_diag(BEFORE, ROLES), _diag(after, {**ROLES, "es_duplicado": R.NUMERIC}), BEFORE, after)
        assert t["tipo"].tolist() == ["fila completa"] and t["columnas"].tolist() == ["(fila completa, sin columnas nuevas)"]
        assert t[["repetidas_antes", "involucradas_antes", "repetidas_despues", "involucradas_despues"]].iloc[0].tolist() == [1, 2, 1, 2]

    def test_columnas_conservada_eliminada_nueva(self):
        t = compare.columns_table(_diag(BEFORE, ROLES), _diag(AFTER, ROLES), {"x__era_nulo": "indicador de valor imputado"}).set_index("columna")
        assert t["estado"].to_dict() == {"x": "conservada", "y": "conservada", "z": "eliminada", "x__era_nulo": "nueva"}
        assert t.loc["x", ["nulos_antes", "nulos_despues", "unicos_antes", "unicos_despues"]].tolist() == [1, 0, 2, 3]
        assert t.loc["z", "nulos_despues"] is None or pd.isna(t.loc["z", "nulos_despues"])
        assert t.loc["z", "rol_despues"] == "" and t.loc["x__era_nulo", "rol_antes"] == ""
        assert t.loc["x__era_nulo", "como_se_creo"] == "indicador de valor imputado" and t.loc["x", "como_se_creo"] == ""

    def test_columnas_nuevas_sin_explicacion(self):
        t = compare.columns_table(_diag(BEFORE, ROLES), _diag(AFTER, ROLES), {}).set_index("columna")
        assert t.loc["x__era_nulo", "como_se_creo"] == ""

    def test_tabla_larga_numerica(self):
        nb = pd.DataFrame({"columna": ["x", "q"], "n_nulos": [1, 0], "media": [2.0, 5.0], "maximo": [3.0, 9.0]})
        na = pd.DataFrame({"columna": ["x"], "n_nulos": [0], "media": [2.25], "maximo": [3.0]})
        t = compare.numeric_table(_diag(BEFORE, ROLES, numericas=nb), _diag(AFTER, ROLES, numericas=na))
        assert set(t["columna"]) == {"x"}                                      # q no está después: no se compara
        got = t.set_index("indicador")
        assert got.loc["n_nulos", ["antes", "despues", "cambio"]].tolist() == [1, 0, -1.0]
        assert got.loc["media", "cambio"] == 0.25 and got.loc["maximo", "cambio"] == 0.0
        assert "n_infinitos" not in got.index                                  # un indicador que ninguna tabla trae no se inventa

    def test_tabla_larga_sin_columnas_comunes_o_sin_tabla(self):
        t = compare.categorical_table(_diag(BEFORE, ROLES), _diag(AFTER, ROLES))
        assert t.empty and list(t.columns) == ["columna", "indicador", "antes", "despues", "cambio"]
        tb = pd.DataFrame({"columna": ["f"], "n_invalidas": [3], "minimo": ["2025-01-01"]})
        ta = pd.DataFrame({"columna": ["f"], "n_invalidas": [0], "minimo": ["2025-01-02"]})
        got = compare.temporal_table(_diag(BEFORE, ROLES, temporales=tb), _diag(AFTER, ROLES, temporales=ta)).set_index("indicador")
        assert got.loc["n_invalidas", "cambio"] == -3.0
        assert got.loc["minimo", ["antes", "despues"]].tolist() == ["2025-01-01", "2025-01-02"] and pd.isna(got.loc["minimo", "cambio"])

    def test_operaciones(self):
        log = TransformLog()
        log.add("io.readers", "cargar_dataset", rows_affected=8)
        log.add("numeric", "imputar_mediana", column="a", rows_affected=2)
        log.add("numeric", "imputar_mediana", column="b", rows_affected=3)
        log.add("numeric", "imputar_mediana", column="a", rows_affected=None)
        t = compare.operations_table(log)
        assert t["operacion"].tolist() == ["cargar_dataset", "imputar_mediana"]            # en el orden en que ocurrieron
        row = t.set_index("operacion").loc["imputar_mediana"]
        assert row["veces"] == 3 and row["columnas"] == 2 and row["filas_afectadas"] == 5
        assert t.set_index("operacion").loc["cargar_dataset", ["columnas", "filas_afectadas"]].tolist() == [0, 8]

    def test_operaciones_sin_registro(self):
        t = compare.operations_table(TransformLog())
        assert t.empty and list(t.columns) == ["modulo", "operacion", "veces", "columnas", "filas_afectadas"]


# ------------------------------------------------------------------------------------------------------------------ gráficos
@pytest.fixture
def plt():
    from preproc.profiling.plots import _pyplot
    return _pyplot()


class TestGraficos:
    def test_ausentes_solo_columnas_comunes_con_ausentes(self, tmp_path, plt):
        name = plot_missing_compare(BEFORE, AFTER, tmp_path, 50, plt, 10)
        assert name == "comparacion_ausentes.png" and (tmp_path / name).stat().st_size > 0

    def test_ausentes_sin_ausentes_no_hay_grafico(self, tmp_path, plt):
        clean = BEFORE.fillna(0)
        assert plot_missing_compare(clean, clean, tmp_path, 50, plt, 10) is None
        assert list(tmp_path.iterdir()) == []

    def test_ausentes_sin_filas_o_sin_columnas_comunes(self, tmp_path, plt):
        assert plot_missing_compare(BEFORE.iloc[0:0], AFTER, tmp_path, 50, plt, 10) is None
        assert plot_missing_compare(BEFORE[["z"]], AFTER[["y"]], tmp_path, 50, plt, 10) is None

    def test_conjunto_completo(self, tmp_path):
        before = pd.DataFrame({"n": np.arange(30.0), "c": ["a", "b", "c"] * 10, "f": pd.date_range("2025-01-01", periods=30)})
        after = before.assign(n=before["n"].fillna(0) * 2)
        roles = {"n": R.NUMERIC, "c": R.CATEGORICAL, "f": R.TEMPORAL}
        det = pd.DataFrame({"columna": list(before.columns), "rol": [roles[c] for c in before.columns], "formato_fecha": ""})
        tp = TemporalParsed("f", "(tipo fecha)", before["f"], 30, 0, frequency="D")
        db, da = _diag(before, roles), _diag(after, roles)
        db.temporal, da.temporal = {"f": tp}, {"f": tp}
        files, notices = make_comparison_plots(before, after, roles, roles, db, da, tmp_path, dpi=50, max_per_type=5)
        assert notices == [] and sorted(files) == ["comparacion_categorica_c.png", "comparacion_numerica_n.png", "comparacion_temporal_f.png"]
        assert all((tmp_path / f).stat().st_size > 0 for f in files)

    def test_limite_por_tipo_avisa(self, tmp_path):
        before = pd.DataFrame({f"n{i}": np.arange(10.0) + i for i in range(4)})
        roles = {c: R.NUMERIC for c in before.columns}
        files, notices = make_comparison_plots(before, before * 2, roles, roles, _diag(before, roles), _diag(before * 2, roles), tmp_path,
                                               dpi=50, max_per_type=2)
        assert len(files) == 2 and notices == ["Se graficaron 2 de 4 columnas numéricas (límite reportes.graficos.max_por_tipo)."]

    def test_columna_con_un_solo_valor_se_omite_sin_error(self, tmp_path):
        before = pd.DataFrame({"n": [1.0, 1.0, 1.0]})
        roles = {"n": R.NUMERIC}
        files, notices = make_comparison_plots(before, before, roles, roles, _diag(before, roles), _diag(before, roles), tmp_path, dpi=50, max_per_type=5)
        assert files == [] and notices == []

    def test_un_grafico_que_falla_no_detiene_y_avisa(self, tmp_path, monkeypatch):
        import preproc.reporting.compare_plots as cp
        monkeypatch.setattr(cp, "plot_numeric_compare", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
        before = pd.DataFrame({"n": np.arange(10.0)})
        roles = {"n": R.NUMERIC}
        files, notices = make_comparison_plots(before, before, roles, roles, _diag(before, roles), _diag(before, roles), tmp_path, dpi=50, max_per_type=5)
        assert files == [] and notices == ["No se pudo graficar 'n': ValueError."]

    def test_roles_distintos_antes_y_despues_no_se_grafican(self, tmp_path):
        before = pd.DataFrame({"n": np.arange(10.0)})
        files, _ = make_comparison_plots(before, before, {"n": R.NUMERIC}, {"n": R.CATEGORICAL}, _diag(before, {"n": R.NUMERIC}),
                                         _diag(before, {"n": R.NUMERIC}), tmp_path, dpi=50, max_per_type=5)
        assert files == []

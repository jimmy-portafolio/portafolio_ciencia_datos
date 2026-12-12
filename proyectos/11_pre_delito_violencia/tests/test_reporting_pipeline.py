"""Pruebas de extremo a extremo de la Fase 8: diagnóstico final, reporte final antes/después y HTML.

Los valores esperados están escritos a mano a partir de los datos de prueba (no se calculan con el código probado).
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from preproc.config.defaults import deep_merge
from preproc.core.pipeline import run_pipeline

SECRET = "SECRETO_ETIQUETA_WW"

# edad: 200 es imposible (regla 0-120 -> vacío) y hay 2 vacíos más; la mediana de los 5 valores buenos (20,30,40,50,60) es 40.
EDAD = [20.0, 30.0, None, 40.0, 200.0, 50.0, None, 60.0]
DEPTO = ["La Paz", "la paz ", "LA PAZ", "Oruro", "oruro", "Oruro", SECRET, None]
VARS = {"numericas": ["edad"], "categoricas": ["depto"], "temporales": [], "identificadoras": ["id"]}
PLAN = {
    "variables": VARS,
    "limpieza": {"activar": True,
                 "categorias": {"activar": True, "mayusculas": "titulo"},
                 "outliers": {"activar": True, "agregar_indicador": False,
                              "por_columna": {"edad": {"metodo": "regla_negocio", "minimo": 0, "maximo": 120, "accion": "a_nulo"}}},
                 "nulos_numericos": {"activar": True, "agregar_indicador": False, "por_columna": {"edad": {"estrategia": "mediana"}}}},
    "reportes": {"diagnostico_final": True, "graficos": {"activar": True, "dpi": 50}},
    "exportacion": {"generar": {"reporte_final": True, "dataset_limpio": True}},
}


def _df() -> pd.DataFrame:
    return pd.DataFrame({"id": range(1, 9), "edad": EDAD, "depto": DEPTO})


def _run(make_project, *plans, df=None):
    cfg, root = make_project(deep_merge(PLAN, plans[0]) if plans else PLAN, df=df if df is not None else _df())
    return run_pipeline(cfg, base_dir=root)


PLAIN = {"reportes": {"diagnostico_final": True, "graficos": {"activar": True, "dpi": 50}},
         "exportacion": {"generar": {"reporte_final": True, "dataset_limpio": True}}}


def _run_plain(make_project, plan, df):
    """Corre solo con lo que escribe la prueba (sin el plan numérico/categórico de arriba)."""
    cfg, root = make_project(deep_merge(PLAIN, plan), df=df)
    return run_pipeline(cfg, base_dir=root)


def _csv(result, rel):
    return pd.read_csv(result.run_dir / rel, encoding="utf-8-sig")


def _summary(result):
    return json.loads((result.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


def _exists(result, rel):
    return (result.run_dir / rel).exists()


def _long(result, name, column, indicator):
    t = _csv(result, f"reportes/{name}.csv")
    row = t[(t["columna"] == column) & (t["indicador"] == indicator)].iloc[0]
    return row["antes"], row["despues"]


class TestReporteFinal:
    def test_leyenda_de_colores_en_el_informe(self, make_project):
        r = _run(make_project)
        assert "Gris = antes · azul = después." in (r.run_dir / "reportes" / "reporte_final.md").read_text(encoding="utf-8")

    def test_tablas_del_diagnostico_final_quedan_en_el_contexto(self, make_project, monkeypatch):
        from preproc.core import pipeline
        seen = {}
        original = pipeline.final_report_step

        def spy(ctx):
            seen["tablas"] = set(ctx.final_diagnostics)
            return original(ctx)

        monkeypatch.setattr(pipeline, "final_report_step", spy)
        assert _run(make_project).status == "OK"
        assert {"resumen_general", "tipos_y_nulos", "duplicados"} <= seen["tablas"]

    def test_archivos_y_numeros_a_mano(self, make_project):
        r = _run(make_project)
        assert r.status == "OK", r.message
        for rel in ("reporte_final.md", "comparacion_resumen.csv", "comparacion_columnas.csv", "comparacion_numericas.csv",
                    "comparacion_categoricas.csv", "comparacion_duplicados.csv", "operaciones_aplicadas.csv",
                    "graficos/comparacion/comparacion_ausentes.png", "graficos/comparacion/comparacion_numerica_edad.png",
                    "graficos/comparacion/comparacion_categorica_depto.png"):
            assert _exists(r, f"reportes/{rel}"), rel
        assert not _exists(r, "reportes/comparacion_temporales.csv")             # no hay columnas temporales: no se escribe una tabla vacía
        # edad: 2 vacíos antes (el 200 todavía es un número); después de limpiar (200 -> vacío -> mediana 40) quedan 0.
        assert [float(v) for v in _long(r, "comparacion_numericas", "edad", "n_nulos")] == [2.0, 0.0]
        assert [float(v) for v in _long(r, "comparacion_numericas", "edad", "maximo")] == [200.0, 60.0]
        assert [float(v) for v in _long(r, "comparacion_numericas", "edad", "minimo")] == [20.0, 20.0]
        mean_b, mean_a = _long(r, "comparacion_numericas", "edad", "media")
        assert mean_b == pytest.approx(400 / 6) and mean_a == pytest.approx(40.0)         # (20+30+40+200+50+60)/6 y (20+30+40+40+40+50+40+60)/8

    def test_categorica_a_mano(self, make_project):
        r = _run(make_project)
        # escrituras antes: "La Paz","la paz ","LA PAZ","Oruro","oruro",SECRETO = 6; después: La Paz, Oruro, Secreto... = 3
        assert [int(v) for v in _long(r, "comparacion_categoricas", "depto", "n_unicos")] == [6, 3]
        assert [int(v) for v in _long(r, "comparacion_categoricas", "depto", "inconsistencias_formato")] == [3, 0]
        assert [int(v) for v in _long(r, "comparacion_categoricas", "depto", "n_validos")] == [7, 7]

    def test_resumen_y_columnas(self, make_project):
        r = _run(make_project)
        res = _csv(r, "reportes/comparacion_resumen.csv").set_index("indicador")
        assert res.loc["Filas", ["antes", "despues"]].tolist() == [8, 8]
        cols = _csv(r, "reportes/comparacion_columnas.csv").set_index("columna")
        assert cols.loc[["id", "edad", "depto"], "estado"].tolist() == ["conservada"] * 3
        assert cols.loc["edad", ["nulos_antes", "nulos_despues"]].tolist() == [2, 0]
        assert cols.loc["depto", ["nulos_antes", "nulos_despues"]].tolist() == [1, 1]
        nuevas = set(cols.index[cols["estado"] == "nueva"])
        assert nuevas == set(_summary(r)["columnas_nuevas"])                    # el reporte y el resumen de la ejecución coinciden
        assert res.loc["Columnas", "antes"] == 3 and res.loc["Columnas", "despues"] == 3 + len(nuevas)

    def test_markdown_tiene_las_secciones(self, make_project):
        r = _run(make_project)
        md = (r.run_dir / "reportes/reporte_final.md").read_text(encoding="utf-8")
        for text in ("# Reporte final — Prueba", "## 1. Resumen: qué cambió", "## 2. Validación de calidad", "No se ejecutó la validación",
                     "## 3. Columnas", "## 4. Variables numéricas", "## 5. Variables categóricas", "## 8. Operaciones aplicadas",
                     "## 9. Gráficos antes y después", "![comparacion_numerica_edad.png](graficos/comparacion/comparacion_numerica_edad.png)",
                     "fuga de datos", "`diagnostico_final.md`: cómo quedaron", "- Filas: 8 → 8"):
            assert text in md, text
        assert "Duplicados" not in md.split("## 3.")[0]
        assert "El proceso se detuvo" not in md

    def test_sin_el_flag_no_se_genera(self, make_project):
        r = _run(make_project, {"exportacion": {"generar": {"reporte_final": False}}})
        assert not _exists(r, "reportes/reporte_final.md") and not _exists(r, "reportes/comparacion_resumen.csv")
        assert not _exists(r, "reportes/graficos/comparacion")

    def test_sin_graficos_no_hay_png_pero_si_tablas(self, make_project):
        r = _run(make_project, {"reportes": {"graficos": {"activar": False}}})
        assert _exists(r, "reportes/reporte_final.md") and not _exists(r, "reportes/graficos")
        assert "Gráficos antes y después" not in (r.run_dir / "reportes/reporte_final.md").read_text(encoding="utf-8")

    def test_los_datasets_y_el_original_no_cambian(self, make_project):
        r = _run(make_project)
        raw = _csv(r, "datos/dataset_sin_cambios.csv")
        assert raw["edad"].tolist()[4] == 200.0 and raw["depto"].tolist()[1] == "la paz "            # el original sigue intacto
        assert _csv(r, "datos/dataset_limpio.csv")["edad"].tolist() == [20, 30, 40, 40, 40, 50, 40, 60]

    def test_sin_limpieza_antes_es_igual_a_despues(self, make_project):
        r = _run(make_project, {"limpieza": {"activar": False}})
        md = (r.run_dir / "reportes/reporte_final.md").read_text(encoding="utf-8")
        assert "antes y después son iguales" in md
        assert not _exists(r, "reportes/graficos/comparacion")
        res = _csv(r, "reportes/comparacion_resumen.csv")
        assert (res["cambio"].fillna(0) == 0).all()


class TestFechasInvalidas:
    def test_antes_y_despues(self, make_project):
        fechas = ["2025-01-0%d" % d for d in range(1, 8)] + ["no-es-fecha"]
        df = _df().assign(fecha=fechas)
        plan = {"variables": {"numericas": ["edad"], "categoricas": ["depto"], "temporales": ["fecha"], "identificadoras": ["id"]},
                "limpieza": {"activar": True, "fechas": {"activar": True, "por_columna": {"fecha": {"formato": "%Y-%m-%d"}}}}}
        r = _run_plain(make_project, plan, df)
        assert r.status == "OK", r.message
        assert [float(v) for v in _long(r, "comparacion_temporales", "fecha", "n_invalidas")] == [1.0, 0.0]
        cols = _csv(r, "reportes/comparacion_columnas.csv").set_index("columna")
        assert cols.loc["fecha", ["nulos_antes", "nulos_despues"]].tolist() == [0, 1]       # el texto inválido quedó vacío (marcado)


class TestDiagnosticoFinal:
    def test_archivos_y_valores(self, make_project):
        r = _run(make_project)
        assert _exists(r, "reportes/diagnostico_final.md") and _exists(r, "reportes/diagnostico_inicial.md")
        num = _csv(r, "reportes/diagnostico_final_numericas.csv").set_index("columna")
        assert num.loc["edad", ["n_nulos", "minimo", "maximo"]].tolist() == [0, 20.0, 60.0]
        ini = _csv(r, "reportes/diagnostico_inicial_numericas.csv").set_index("columna")
        assert ini.loc["edad", ["n_nulos", "maximo"]].tolist() == [2, 200.0]            # el diagnóstico inicial no cambió
        tn = _csv(r, "reportes/diagnostico_final_tipos_y_nulos.csv").set_index("columna")
        assert list(tn.index) == ["id", "edad", "depto"] and tn.loc["edad", "rol"] == "numerica"
        md = (r.run_dir / "reportes/diagnostico_final.md").read_text(encoding="utf-8")
        assert md.startswith("# Diagnóstico final — Prueba") and "dataset **limpio**" in md and "![" in md
        assert "graficos/final/" in md and "graficos/inicial/" not in md

    def test_graficos_finales_sin_indicadores_binarios(self, make_project):
        extra = {"limpieza": {"outliers": {"agregar_indicador": True}, "nulos_numericos": {"agregar_indicador": True}}}
        r = _run(make_project, extra)
        names = [p.name for p in (r.run_dir / "reportes/graficos/final").glob("*.png")]
        assert any("edad" in n for n in names)                                         # la columna numérica limpia SÍ se grafica
        assert not any("atipico" in n or "era_nulo" in n for n in names), names        # los indicadores 0/1 no necesitan un histograma
        cols = _csv(r, "reportes/diagnostico_final_tipos_y_nulos.csv")["columna"].tolist()
        assert "edad__atipico" in cols and "edad__era_nulo" in cols                    # pero siguen en las tablas

    def test_apagado_no_genera_nada(self, make_project):
        r = _run(make_project, {"reportes": {"diagnostico_final": False}})
        assert not _exists(r, "reportes/diagnostico_final.md") and not _exists(r, "reportes/graficos/final")

    def test_sobre_el_limpio_cuando_hay_limpieza(self, make_project):
        r = _run(make_project)
        md = (r.run_dir / "reportes/diagnostico_final.md").read_text(encoding="utf-8")
        assert "dataset **limpio**" in md

    def test_sobre_el_original_si_no_hay_nada_mas(self, make_project):
        r = _run(make_project, {"limpieza": {"activar": False}})
        assert "dataset **original**" in (r.run_dir / "reportes/diagnostico_final.md").read_text(encoding="utf-8")


class TestHtml:
    def test_un_solo_archivo_con_imagenes_incrustadas(self, make_project):
        r = _run(make_project, {"reportes": {"html": {"activar": True}}})
        assert r.status == "OK", r.message
        html = (r.run_dir / "reportes/reporte_final.html").read_text(encoding="utf-8")
        assert html.startswith("<!DOCTYPE html>") and "Reporte final — Prueba" in html
        assert html.count("data:image/png;base64,") >= 3 and 'src="graficos' not in html
        assert "<table>" in html and "Resumen: qué cambió" in html

    def test_apagado_no_se_escribe(self, make_project):
        assert not _exists(_run(make_project), "reportes/reporte_final.html")

    def test_el_html_figura_en_el_resumen_de_archivos(self, make_project):
        r = _run(make_project, {"reportes": {"html": {"activar": True}}})
        files = {(o["tipo"], o["archivo"]) for o in _summary(r)["archivos_generados"]}
        assert ("reporte_final_html", "reporte_final.html") in files and ("reporte_final", "reporte_final.md") in files


class TestValidacionYReporte:
    def test_un_error_de_validacion_igual_deja_el_reporte_final(self, make_project):
        extra = {"validacion": {"activar": True, "minimo_filas": {"valor": 100, "severidad": "ERROR"}}}
        r = _run(make_project, extra)
        assert r.status == "ERROR" and r.exit_code == 1
        md = (r.run_dir / "reportes/reporte_final.md").read_text(encoding="utf-8")
        assert "El proceso se detuvo por la validación" in md and "Motivo del ERROR" in md
        assert not _exists(r, "datos/dataset_limpio.csv") and not _exists(r, "reportes/diagnostico_final.md")

    def test_validacion_ok_aparece_en_el_reporte(self, make_project):
        extra = {"validacion": {"activar": True, "rangos": {"edad": {"minimo": 0, "maximo": 120}}}}
        r = _run(make_project, extra)
        md = (r.run_dir / "reportes/reporte_final.md").read_text(encoding="utf-8")
        assert "Estado de la validación: **OK**" in md and "| limpio | 8 |" in md


class TestRobustez:
    def test_un_fallo_del_reporte_final_no_detiene_el_proceso(self, make_project, monkeypatch):
        import preproc.reporting.stage as st
        monkeypatch.setattr(st.compare, "summary_table", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        r = _run(make_project)
        assert r.status == "OK"
        assert any("No se pudo generar el reporte final (RuntimeError: boom)" in w for w in _summary(r)["advertencias"])
        assert _exists(r, "datos/dataset_limpio.csv") and not _exists(r, "reportes/reporte_final.md")      # los datos salieron igual
        assert "Traceback" in (r.run_dir / "logs/ejecucion.log").read_text(encoding="utf-8")

    def test_un_fallo_del_diagnostico_final_no_detiene_el_proceso(self, make_project, monkeypatch):
        import preproc.reporting.stage as st
        monkeypatch.setattr(st, "build_initial_report", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        r = _run(make_project)
        assert r.status == "OK" and any("el diagnóstico final (RuntimeError" in w for w in _summary(r)["advertencias"])
        assert _exists(r, "datos/dataset_limpio.csv") and _exists(r, "reportes/reporte_final.md")      # el reporte final sigue su curso


class TestPrivacidad:
    def test_ningun_valor_en_logs_ni_registro_ni_resumen(self, make_project):
        r = _run(make_project, {"reportes": {"html": {"activar": True}}})
        for rel in ("logs/ejecucion.log", "logs/registro_transformaciones.csv", "logs/registro_transformaciones.json", "resumen_ejecucion.json"):
            assert SECRET not in (r.run_dir / rel).read_text(encoding="utf-8"), rel

    def test_el_registro_guarda_solo_cantidades(self, make_project):
        r = _run(make_project)
        reg = _csv(r, "logs/registro_transformaciones.csv")
        rep = reg[reg["module"].isin(["reporting", "profiling"])]
        assert {"reporte_final", "diagnostico_final"} <= set(rep["operation"])
        assert (reg.loc[reg["operation"].isin(["reporte_final", "diagnostico_final"]), "rows_affected"] == 0).all()

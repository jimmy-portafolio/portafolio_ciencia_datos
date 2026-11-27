"""Pruebas de extremo a extremo de la validación (Fase 7): YAML -> pipeline -> archivos.

Los valores esperados están escritos a mano a partir de los datos de prueba (no se calculan con el código probado).
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from preproc.config.defaults import deep_merge
from preproc.core.pipeline import run_pipeline
from preproc.validation import gx_adapter

SECRET = "SECRETO_CATEGORIA_QQ"      # valor "raro" de una categoría: no debe aparecer en logs, registro ni resúmenes

# fila_original (1-based): 1..6.   edad fuera de 0-120 en las filas 3 (200) y 5 (-3); id repetido en 2 y 3; categoría rara en la 3
ROWS = [
    (1, 20.0, "La Paz", "2026-01-01"), (2, 35.0, "Oruro", "2026-01-02"), (2, 200.0, SECRET, "2026-01-03"),
    (4, 41.0, "La Paz", "2026-01-04"), (5, -3.0, "Oruro", "2026-01-05"), (6, 29.0, "La Paz", "2026-01-06"),
]
VARS = {"numericas": ["edad"], "categoricas": ["departamento"], "temporales": ["fecha"], "identificadoras": ["id"]}


def _df() -> pd.DataFrame:
    return pd.DataFrame(ROWS, columns=["id", "edad", "departamento", "fecha"])


def _run(make_project, validacion=None, *, extra=None, df=None, formatos=None):
    base = {"variables": VARS, "limpieza": {"activar": True},
            "exportacion": {"generar": {"dataset_limpio": True}, **({"formatos": formatos} if formatos else {})},
            "validacion": {"activar": True, **(validacion or {})}}
    cfg, root = make_project(deep_merge(base, extra or {}), df=df if df is not None else _df())
    return run_pipeline(cfg, base_dir=root)


def _csv(result, rel):
    return pd.read_csv(result.run_dir / rel, encoding="utf-8-sig")


def _summary(result):
    return json.loads((result.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


def _exists(result, rel):
    return (result.run_dir / rel).exists()


RANGO = {"rangos": {"edad": {"minimo": 0, "maximo": 120}}}
UNICO_ERROR = {"identificadores_unicos": {"columnas": ["id"], "severidad": "ERROR"}}


class TestTodoBien:
    def test_sin_hallazgos(self, make_project):
        r = _run(make_project, {"rangos": {"edad": {"minimo": -10, "maximo": 500}}, "minimo_filas": {"valor": 3}})
        assert r.status == "OK", r.message
        s = _summary(r)["validacion"]
        assert s["estado"] == "OK" and s["reglas_evaluadas"] == 3 and s["reglas_que_cumplen"] == 3      # mínimo de filas (previa y final) + rango
        assert (s["reglas_ERROR"], s["reglas_WARNING"], s["reglas_REVIEW"]) == (0, 0, 0)
        res = _csv(r, "reportes/validacion_resultados.csv")
        assert set(res["resultado"]) == {"cumple"}
        assert _exists(r, "reportes/informe_validacion.md") and not _exists(r, "reportes/validacion_filas_para_revision.csv")

    def test_validacion_apagada_no_deja_rastro(self, make_project):
        r = _run(make_project, {"activar": False, **RANGO})
        assert r.status == "OK" and "validacion" not in _summary(r)
        assert not _exists(r, "reportes/validacion_resultados.csv")

    def test_resultados_validacion_false_no_escribe_informes(self, make_project):
        r = _run(make_project, RANGO, extra={"exportacion": {"generar": {"resultados_validacion": False}}})
        assert r.status == "OK" and not _exists(r, "reportes/validacion_resultados.csv") and not _exists(r, "reportes/informe_validacion.md")
        assert "validacion" in _summary(r)          # el resumen siempre lo lleva


class TestError:
    def test_detiene_y_guarda_el_informe_y_el_original(self, make_project):
        r = _run(make_project, {**UNICO_ERROR, **RANGO})
        assert r.status == "ERROR" and r.exit_code == 1
        assert "R002" in r.message and "'id' no tiene valores repetidos" in r.message and "validacion_resultados.csv" in r.message
        assert _exists(r, "datos/dataset_sin_cambios.csv")                       # el original sí se guarda
        assert not _exists(r, "datos/dataset_limpio.csv")
        assert _exists(r, "reportes/informe_validacion.md") and _exists(r, "reportes/validacion_resultados.csv")
        assert _exists(r, "resumen_ejecucion.json") and _exists(r, "logs/ejecucion.log")
        res = _csv(r, "reportes/validacion_resultados.csv")
        malos = res[res["resultado"] == "NO CUMPLE"]
        assert malos["regla"].tolist() == ["R001", "R002"] and malos["severidad"].tolist() == ["REVIEW", "ERROR"]
        assert malos["filas_que_fallan"].tolist() == [2, 2]
        s = _summary(r)
        assert s["estado"] == "ERROR" and s["validacion"]["estado"] == "ERROR" and s["validacion"]["reglas_ERROR"] == 1

    def test_el_original_exportado_queda_intacto(self, make_project):
        r = _run(make_project, UNICO_ERROR)
        raw = _csv(r, "datos/dataset_sin_cambios.csv")
        assert raw.shape == (6, 4) and raw["edad"].tolist() == [20.0, 35.0, 200.0, 41.0, -3.0, 29.0]

    def test_exportar_si_hay_error_exporta_tambien_lo_procesado(self, make_project):
        r = _run(make_project, {**UNICO_ERROR, "exportar_si_hay_error": True})
        assert r.status == "ERROR" and _exists(r, "datos/dataset_sin_cambios.csv") and _exists(r, "datos/dataset_limpio.csv")


    def test_varios_errores_se_listan_todos(self, make_project):
        r = _run(make_project, {**UNICO_ERROR, "tipos_esperados": {"por_columna": {"departamento": "numerica"}},
                                "rangos": {"edad": {"minimo": 0, "maximo": 120, "severidad": "ERROR"}}})
        assert r.status == "ERROR" and r.message.count("  - [") == 3 and "3 regla(s)" in r.message


class TestPrevia:
    def test_columna_obligatoria_ausente_detiene_antes_de_limpiar(self, make_project):
        r = _run(make_project, {"columnas_obligatorias": {"columnas": ["id", "monto_total"]}, **RANGO})
        assert r.status == "ERROR" and "monto_total" in r.message and "[previa]" in r.message
        assert _exists(r, "datos/dataset_sin_cambios.csv") and not _exists(r, "datos/dataset_limpio.csv")
        assert not _exists(r, "reportes/validacion_resumen.csv")                     # la validación final nunca corrió
        assert _exists(r, "reportes/validacion_previa.csv")
        assert "Limpieza" not in (r.run_dir / "logs" / "ejecucion.log").read_text(encoding="utf-8")

    def test_minimo_de_filas_previo(self, make_project):
        r = _run(make_project, {"minimo_filas": {"valor": 100}})
        assert r.status == "ERROR" and "[previa]" in r.message and "6 fila(s)" in r.message

    def test_obligatorias_presentes_pasan(self, make_project):
        r = _run(make_project, {"columnas_obligatorias": {"columnas": ["id", "edad"]}})
        assert r.status == "OK", r.message

    def test_obligatoria_con_warning_sigue(self, make_project):
        r = _run(make_project, {"columnas_obligatorias": {"columnas": ["nope"], "severidad": "WARNING"}})
        assert r.status == "OK" and any("nope" in w and "WARNING" in w for w in _summary(r)["advertencias"])


class TestSinReglas:
    def test_activa_sin_reglas_avisa_y_sigue(self, make_project):
        r = _run(make_project)
        assert r.status == "OK" and any("no hay ninguna regla" in w for w in _summary(r)["advertencias"])
        assert "validacion" not in _summary(r)

    def test_con_una_regla_no_avisa(self, make_project):
        r = _run(make_project, {"minimo_filas": {"valor": 1}})
        assert not any("no hay ninguna regla" in w for w in _summary(r)["advertencias"])


class TestWarning:
    def test_queda_en_advertencias_y_no_detiene(self, make_project):
        r = _run(make_project, {"valores_aceptados": {"departamento": {"valores": ["La Paz", "Oruro"]}}})
        assert r.status == "OK" and r.exit_code == 0
        s = _summary(r)
        assert any("R001 (WARNING)" in w for w in s["advertencias"]) and s["validacion"]["estado"] == "CON_AVISOS"
        assert s["validacion"]["reglas_WARNING"] == 1
        assert _exists(r, "datos/dataset_limpio.csv")

    def test_nulos_sobre_el_limite(self, make_project):
        df = _df().assign(edad=[1.0, None, None, 4.0, 5.0, 6.0])
        r = _run(make_project, {"max_proporcion_nulos": {"por_columna": {"edad": 0.1}}}, df=df)
        w = [x for x in _summary(r)["advertencias"] if "(WARNING)" in x]
        assert r.status == "OK" and len(w) == 1 and "2 vacío(s) de 6" in w[0] and "33.3 %" in w[0]


class TestReview:
    def test_lista_filas_y_marca_el_dataset(self, make_project):
        r = _run(make_project, RANGO)
        assert r.status == "OK", r.message
        rev = _csv(r, "reportes/validacion_filas_para_revision.csv")
        assert rev["fila"].tolist() == [3, 5] and rev["fila_original"].tolist() == [3, 5]
        assert rev["reglas"].tolist() == ["R001", "R001"] and rev["columnas"].tolist() == ["edad", "edad"]
        clean = _csv(r, "datos/dataset_limpio.csv")
        assert clean["requiere_revision"].tolist() == [0, 0, 1, 0, 1, 0] and len(clean) == 6        # nada se borra
        assert "requiere_revision" not in _csv(r, "datos/dataset_sin_cambios.csv").columns
        s = _summary(r)
        assert s["validacion"]["estado"] == "CON_AVISOS" and s["validacion"]["reglas_REVIEW"] == 1
        assert any("requiere_revision" in str(c) for c in s["columnas_nuevas"])

    def test_no_marcar_si_se_pide(self, make_project):
        r = _run(make_project, {**RANGO, "marcar_filas_en_dataset": False})
        assert "requiere_revision" not in _csv(r, "datos/dataset_limpio.csv").columns
        assert _exists(r, "reportes/validacion_filas_para_revision.csv")               # la lista de filas se escribe igual

    def test_varias_reglas_sobre_la_misma_fila(self, make_project):
        r = _run(make_project, {**RANGO, "comparaciones": [{"izquierda": "edad", "operador": ">", "derecha": "id"}]})
        # edad > id: fila 1 (20>1) ok, fila 2 (35>2) ok, fila 3 (200>2) ok, fila 4 (41>4) ok, fila 5 (-3>5) NO, fila 6 (29>6) ok
        rev = _csv(r, "reportes/validacion_filas_para_revision.csv")
        assert rev["fila"].tolist() == [3, 5] and rev["reglas"].tolist() == ["R001", "R001, R002"]
        assert rev["columnas"].tolist() == ["edad", "edad, id"]

    def test_no_sobrescribe_una_columna_existente(self, make_project):
        df = _df().assign(requiere_revision=1)
        r = _run(make_project, RANGO, df=df, extra={"variables": {"categoricas": ["departamento", "requiere_revision"]}})
        assert r.status == "ERROR" and "requiere_revision" in r.message and "nunca sobrescribe" in r.message

    def test_fila_original_con_filas_eliminadas_en_la_limpieza(self, make_project):
        # id repetido en las filas 2 y 3: se elimina la 3 (200, categoría rara); la fila -3 (5.ª) pasa a ser la 4.ª del dataset limpio
        extra = {"limpieza": {"activar": True, "duplicados": {"activar": True, "subset": ["id"], "accion": "eliminar", "conservar": "first",
                                                              "autorizar_eliminacion": True}}}
        r = _run(make_project, RANGO, extra=extra)
        assert r.status == "OK", r.message
        rev = _csv(r, "reportes/validacion_filas_para_revision.csv")
        assert rev["fila"].tolist() == [4] and rev["fila_original"].tolist() == [5]
        assert _csv(r, "datos/dataset_limpio.csv")["requiere_revision"].tolist() == [0, 0, 0, 1, 0]


class TestValoresEnElReporte:
    def test_por_defecto_no_se_muestran_valores(self, make_project):
        r = _run(make_project, RANGO)
        rev = _csv(r, "reportes/validacion_filas_para_revision.csv")
        assert "valores" not in rev.columns
        assert "200.0" not in (r.run_dir / "reportes/validacion_filas_para_revision.csv").read_text(encoding="utf-8")

    def test_si_se_piden_aparecen_en_el_reporte_con_aviso(self, make_project):
        r = _run(make_project, {**RANGO, "incluir_valores_en_reporte": True})
        rev = _csv(r, "reportes/validacion_filas_para_revision.csv")
        assert rev["valores"].tolist() == ["edad=200.0", "edad=-3.0"]
        assert "no compartas este archivo" in (r.run_dir / "reportes/informe_validacion.md").read_text(encoding="utf-8")


class TestPrivacidad:
    def test_ningun_valor_de_los_datos_en_logs_ni_registro(self, make_project):
        r = _run(make_project, {"valores_aceptados": {"departamento": {"valores": ["La Paz", "Oruro"], "severidad": "REVIEW"}}, **RANGO,
                                **UNICO_ERROR, "incluir_valores_en_reporte": False})
        assert r.status == "ERROR"
        for rel in ("logs/ejecucion.log", "logs/registro_transformaciones.csv", "logs/registro_transformaciones.json", "resumen_ejecucion.json",
                    "reportes/validacion_resultados.csv", "reportes/validacion_resumen.csv", "reportes/validacion_filas_para_revision.csv",
                    "reportes/informe_validacion.md"):
            assert SECRET not in (r.run_dir / rel).read_text(encoding="utf-8"), rel
        assert SECRET not in r.message

    def test_el_registro_guarda_solo_cantidades(self, make_project):
        r = _run(make_project, RANGO)
        reg = _csv(r, "logs/registro_transformaciones.csv")
        v = reg[reg["module"].astype(str).str.startswith("validation.")]
        assert set(v["module"]) == {"validation.summary", "validation.rules", "validation.review"}
        assert v["rows_affected"].tolist() == [6, 2, 2]                        # cantidades: filas validadas, filas que fallan, filas marcadas
        text = " ".join(v.drop(columns="timestamp").fillna("").astype(str).agg(" ".join, axis=1))
        assert "200" not in text and "-3" not in text


class TestAplicarA:
    def test_por_defecto_valida_el_limpio_si_hay_limpieza(self, make_project):
        r = _run(make_project, RANGO)
        assert _summary(r)["validacion"]["datasets"] == ["limpio"]

    def test_sin_limpieza_valida_el_original(self, make_project):
        r = _run(make_project, RANGO, extra={"limpieza": {"activar": False}})
        assert _summary(r)["validacion"]["datasets"] == ["original"]
        assert "requiere_revision" not in _csv(r, "datos/dataset_sin_cambios.csv").columns       # el original nunca se modifica

    def test_original_explicito(self, make_project):
        r = _run(make_project, {**RANGO, "aplicar_a": "original"})
        assert _summary(r)["validacion"]["datasets"] == ["original"]
        assert _csv(r, "reportes/validacion_filas_para_revision.csv")["fila_original"].tolist() == [3, 5]
        assert "requiere_revision" not in _csv(r, "datos/dataset_limpio.csv").columns

    def test_dos_datasets_a_la_vez(self, make_project):
        r = _run(make_project, {**RANGO, "aplicar_a": ["original", "limpio"]})
        assert r.status == "OK", r.message
        assert _summary(r)["validacion"]["datasets"] == ["original", "limpio"] and _summary(r)["validacion"]["reglas_evaluadas"] == 2
        rev = _csv(r, "reportes/validacion_filas_para_revision.csv")
        assert rev["dataset"].tolist() == ["original", "original", "limpio", "limpio"]
        assert "requiere_revision" in _csv(r, "datos/dataset_limpio.csv").columns

    def test_excluye_las_columnas_creadas_por_la_plantilla(self, make_project):
        # nulos para todas las columnas: las columnas nuevas (indicadores) no deben crear reglas
        extra = {"limpieza": {"activar": True, "fechas": {"activar": True, "por_columna": {"fecha": {"formato": "%Y-%m-%d"}}}}}
        df = _df().assign(fecha=["2026-01-01", "no-es-fecha", "2026-01-03", "2026-01-04", "2026-01-05", "2026-01-06"])
        r = _run(make_project, {"max_proporcion_nulos": {"por_defecto": 0.5}}, extra=extra, df=df)
        assert r.status == "OK", r.message
        assert "fecha__invalida" in _csv(r, "datos/dataset_limpio.csv").columns
        assert _summary(r)["validacion"]["reglas_evaluadas"] == 4          # id, edad, departamento, fecha (no el indicador)


class TestFormatos:
    def test_la_columna_marcada_sobrevive_a_la_exportacion_y_recarga(self, make_project):
        r = _run(make_project, RANGO, formatos=["csv", "excel", "parquet"])
        assert r.status == "OK", r.message
        back = pd.read_parquet(r.run_dir / "datos" / "dataset_limpio.parquet")
        assert back["requiere_revision"].tolist() == [0, 0, 1, 0, 1, 0]


class TestGreatExpectations:
    def test_no_instalado_da_error_claro_antes_de_procesar(self, make_project, monkeypatch):
        monkeypatch.setattr(gx_adapter, "gx_available", lambda: False)
        r = _run(make_project, {**RANGO, "great_expectations": {"activar": True}})
        assert r.status == "ERROR" and "great-expectations" in r.message and "pip install" in r.message
        assert not _exists(r, "datos/dataset_limpio.csv")
        assert "Limpieza" not in (r.run_dir / "logs" / "ejecucion.log").read_text(encoding="utf-8")     # falló ANTES de limpiar

    def test_apagado_no_importa_gx(self, make_project, monkeypatch):
        monkeypatch.setattr(gx_adapter, "gx_available", lambda: False)
        assert _run(make_project, RANGO).status == "OK"

    @pytest.mark.skipif(not gx_adapter.gx_available(), reason="Great Expectations no está instalado (es opcional)")
    def test_coincide_con_pandera(self, make_project):
        r = _run(make_project, {**RANGO, "valores_aceptados": {"departamento": {"valores": ["La Paz", "Oruro"]}},
                                "max_proporcion_nulos": {"por_columna": {"edad": 0.5}}, "minimo_filas": {"valor": 3},
                                "great_expectations": {"activar": True}})
        assert r.status == "OK", r.message
        gx = _csv(r, "reportes/validacion_great_expectations.csv")
        assert len(gx) == 4 and set(gx["coinciden"]) == {"sí"}
        assert gx.loc[gx["tipo"] == "rango", "great_expectations"].iloc[0] == "NO CUMPLE"
        assert not any("no coinciden" in w for w in _summary(r)["advertencias"])

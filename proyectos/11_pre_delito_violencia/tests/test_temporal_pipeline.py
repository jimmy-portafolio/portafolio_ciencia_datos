"""Pruebas de extremo a extremo del módulo temporal (Fase 6): YAML -> pipeline -> archivos.

Los valores esperados están escritos a mano a partir de los datos de prueba (no se calculan con el código probado).
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from preproc.config.defaults import deep_merge
from preproc.core.pipeline import run_pipeline

SECRET = "SECRETO_FECHA_ZZ"      # texto "fecha" inválido: no debe aparecer en logs ni en el registro de transformaciones

ROWS = [
    (1, "2025-01-01", "A", 10.0, 1.0), (2, "2025-01-02", "A", 20.0, 2.0), (3, "2025-01-03", "A", 30.0, 3.0),
    (4, "2025-01-05", "A", 50.0, 4.0), (5, "2025-01-01", "B", 100.0, 5.0), (6, "2025-01-02", "B", 200.0, 6.0),
    (7, SECRET, "A", 70.0, 7.0),
]
VARS = {"numericas": ["v", "otra"], "categoricas": ["g"], "temporales": ["fecha"], "identificadoras": ["id"]}
nan = np.nan


def _df() -> pd.DataFrame:
    return pd.DataFrame(ROWS, columns=["id", "fecha", "g", "v", "otra"])


def _fechas(**node):
    spec = {"fecha": {"formato": "%Y-%m-%d"}}
    return {"limpieza": {"activar": True, "fechas": {"activar": True, "por_columna": spec, **node}}}


def _merge(*parts):
    out: dict = {}
    for p in parts:
        out = deep_merge(out, p)
    return out


def _run(make_project, *plans, df=None, formatos=None):
    gen = {"dataset_limpio": True}
    base = {"variables": VARS, "exportacion": {"generar": gen, **({"formatos": formatos} if formatos else {})}}
    cfg, root = make_project(_merge(base, *plans), df=df if df is not None else _df())
    return run_pipeline(cfg, base_dir=root)


def _csv(result, name):
    return pd.read_csv(result.run_dir / "datos" / f"{name}.csv", encoding="utf-8-sig")


def _summary(result):
    return json.loads((result.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


def _same(got, expected):
    # (los CSV guardan ~15 cifras significativas: se compara con una tolerancia minúscula)
    assert np.allclose(np.asarray(got, dtype="float64"), np.asarray(expected, dtype="float64"), rtol=1e-9, atol=1e-12, equal_nan=True), (list(got), expected)


class TestLimpiezaDeFechas:
    def test_convierte_marca_y_no_toca_el_original(self, make_project):
        r = _run(make_project, _fechas())
        assert r.status == "OK", r.message
        clean = _csv(r, "dataset_limpio")
        assert clean["fecha"].tolist()[:6] == ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-05", "2025-01-01", "2025-01-02"]
        assert pd.isna(clean["fecha"].iloc[6])                                      # el texto inválido quedó vacío (no se adivina)
        assert clean["fecha__invalida"].tolist() == [0, 0, 0, 0, 0, 0, 1]
        raw = _csv(r, "dataset_sin_cambios")
        assert raw["fecha"].iloc[6] == SECRET and "fecha__invalida" not in raw.columns   # el dataset original queda intacto
        assert len(clean) == len(raw) == 7                                          # nunca se borran filas

    def test_la_columna_nueva_es_derivada_y_queda_en_el_registro(self, make_project):
        r = _run(make_project, _fechas())
        reg = pd.read_csv(r.run_dir / "logs" / "registro_transformaciones.csv", encoding="utf-8-sig")
        assert "temporal.dates" in " ".join(reg.fillna("").astype(str).agg(" ".join, axis=1))
        assert any("fecha__invalida" in str(x) for x in _summary(r)["columnas_nuevas"])

    def test_aviso_de_invalidas_solo_si_no_hay_indicador(self, make_project):
        con = _run(make_project, _fechas())
        assert not any("no coinciden con el formato" in w for w in _summary(con)["advertencias"])       # queda marcado: basta el informe
        plan = _fechas()
        plan["limpieza"]["fechas"]["por_columna"]["fecha"]["marcar_invalidas"] = False
        sin = _run(make_project, plan)
        assert any("no coinciden con el formato" in w for w in _summary(sin)["advertencias"])           # sin indicador, la pérdida se avisa
        assert "fecha__invalida" not in _csv(sin, "dataset_limpio").columns

    def test_orden_de_columnas_nuevas_sigue_al_dataset_no_al_yaml(self, make_project):
        df = _df().assign(f2=lambda d: d["fecha"])
        spec = {"formato": "%Y-%m-%d"}
        a = _run(make_project, {"variables": {"temporales": ["fecha", "f2"]}, "limpieza": {"activar": True, "fechas": {
            "activar": True, "por_columna": {"fecha": spec, "f2": spec}}}}, df=df)
        b = _run(make_project, {"variables": {"temporales": ["fecha", "f2"]}, "limpieza": {"activar": True, "fechas": {
            "activar": True, "por_columna": {"f2": spec, "fecha": spec}}}}, df=df)
        assert list(_csv(a, "dataset_limpio").columns) == list(_csv(b, "dataset_limpio").columns)
        assert list(_csv(a, "dataset_limpio").columns)[-2:] == ["fecha__invalida", "f2__invalida"]

    def test_duplicados_se_buscan_con_la_fecha_ya_convertida(self, make_project):
        df = pd.DataFrame([(1, " 2025-01-02 ", "A", 1.0, 1.0), (2, "2025-01-02", "A", 2.0, 2.0), (3, "2025-01-03", "A", 3.0, 3.0)],
                          columns=["id", "fecha", "g", "v", "otra"])
        plan = {"limpieza": {"duplicados": {"activar": True, "subset": ["fecha", "g"], "accion": "marcar"}}}
        clean = _csv(_run(make_project, _fechas(), plan, df=df), "dataset_limpio")
        assert clean["es_duplicado"].tolist() == [0, 1, 0]      # con el texto sin convertir, " 2025-01-02 " y "2025-01-02" serían distintos

    def test_sin_invalidas_no_se_crea_indicador(self, make_project):
        r = _run(make_project, _fechas(), df=_df().iloc[:6])
        assert "fecha__invalida" not in _csv(r, "dataset_limpio").columns

    def test_rango_esperado_marca_y_a_nulo(self, make_project):
        plan = _fechas()
        plan["limpieza"]["fechas"]["por_columna"]["fecha"].update({"rango_esperado": ["2025-01-02", "2025-01-03"]})
        clean = _csv(_run(make_project, plan), "dataset_limpio")
        assert clean["fecha__fuera_de_rango"].tolist() == [1, 0, 0, 1, 1, 0, 0]       # 01-01 y 01-05 fuera; el inválido NO cuenta
        plan["limpieza"]["fechas"]["por_columna"]["fecha"]["accion_fuera_de_rango"] = "a_nulo"
        clean = _csv(_run(make_project, plan), "dataset_limpio")
        assert clean["fecha"].isna().tolist() == [True, False, False, True, True, False, True]
        assert "fecha__fuera_de_rango" not in clean.columns

    def test_clave_temporal_marcar_no_borra_filas(self, make_project):
        df = pd.concat([_df(), pd.DataFrame([(8, "2025-01-02", "A", 99.0, 8.0)], columns=_df().columns)], ignore_index=True)
        r = _run(make_project, _fechas(clave_temporal=["fecha", "g"], duplicados_clave="marcar"), df=df)
        clean = _csv(r, "dataset_limpio")
        assert clean["es_clave_temporal_repetida"].tolist() == [0, 0, 0, 0, 0, 0, 0, 1] and len(clean) == 8
        assert any("clave temporal repetida" in w for w in _summary(r)["advertencias"])

    def test_clave_temporal_solo_reportar_no_agrega_columna(self, make_project):
        df = pd.concat([_df(), pd.DataFrame([(8, "2025-01-02", "A", 99.0, 8.0)], columns=_df().columns)], ignore_index=True)
        r = _run(make_project, _fechas(clave_temporal=["fecha", "g"]), df=df)
        assert "es_clave_temporal_repetida" not in _csv(r, "dataset_limpio").columns
        assert (r.run_dir / "reportes" / "temporal_claves.csv").exists()

    def test_periodos_faltantes_solo_reporte(self, make_project):
        plan = _fechas(agrupar_por=["g"])
        plan["limpieza"]["fechas"]["por_columna"]["fecha"]["frecuencia"] = "diaria"
        r = _run(make_project, plan)
        table = pd.read_csv(r.run_dir / "reportes" / "temporal_periodos_faltantes.csv", encoding="utf-8-sig").set_index("grupo")
        assert table.loc["A", "periodos_faltantes"] == 1 and table.loc["B", "periodos_faltantes"] == 0   # a A le falta el día 4
        assert len(_csv(r, "dataset_limpio")) == 7                                                     # no se rellenó nada

    def test_columna_numerica_a_fecha_es_error_claro(self, make_project):
        plan = {"limpieza": {"activar": True, "fechas": {"activar": True, "por_columna": {"v": {"formato": "%Y"}}}}}
        r = _run(make_project, plan, {"variables": {"numericas": [], "temporales": ["fecha", "v"]}})
        assert r.exit_code == 1 and "numérica" in r.message

    def test_columna_inexistente_con_sugerencia(self, make_project):
        plan = {"limpieza": {"activar": True, "fechas": {"activar": True, "por_columna": {"fechaa": {"formato": "%Y-%m-%d"}}}}}
        r = _run(make_project, plan)
        assert r.exit_code == 1 and "fechaa" in r.message and "fecha" in r.message


class TestSalidasYPrivacidad:
    PLAN = ({"limpieza": {"fechas": {"clave_temporal": ["fecha", "g"], "duplicados_clave": "marcar", "agrupar_por": ["g"]}}},
            {"limpieza": {"fechas": {"por_columna": {"fecha": {"rango_esperado": ["2024-01-01", "2026-12-31"], "frecuencia": "diaria"}}}}})

    def _full(self, make_project, **kw):
        return _run(make_project, _fechas(), *self.PLAN, **kw)

    def test_valores_y_fechas_no_aparecen_en_logs_ni_en_registro(self, make_project):
        r = self._full(make_project)
        assert r.status == "OK", r.message
        for path in (r.run_dir / "logs").glob("*"):
            text = path.read_text(encoding="utf-8")
            assert SECRET.lower() not in text.lower(), f"{path.name} contiene un valor del dataset"
            for day in ("2025-01-03", "2025-01-05"):
                assert day not in text, f"{path.name} contiene la fecha {day}"

    def test_informe_y_tablas_existen_con_aviso_de_fuga(self, make_project):
        r = self._full(make_project)
        md = (r.run_dir / "reportes" / "informe_temporal.md").read_text(encoding="utf-8")
        assert "fuga de datos" in md and "separa **por fecha**" in md
        for name in ("temporal_fechas", "temporal_claves"):
            assert (r.run_dir / "reportes" / f"{name}.csv").exists(), name

    def test_informe_se_puede_apagar(self, make_project):
        r = _run(make_project, _fechas(), {"exportacion": {"generar": {"reporte_temporal": False}}})
        assert not (r.run_dir / "reportes" / "informe_temporal.md").exists()

    def test_sin_pasos_temporales_no_hay_informe(self, make_project):
        r = _run(make_project, {})
        assert not (r.run_dir / "reportes" / "informe_temporal.md").exists()


    def test_dataset_original_no_cambia(self, make_project):
        r = self._full(make_project)
        raw = _csv(r, "dataset_sin_cambios")
        pd.testing.assert_frame_equal(raw[["id", "fecha", "g", "v", "otra"]], _df(), check_dtype=False)


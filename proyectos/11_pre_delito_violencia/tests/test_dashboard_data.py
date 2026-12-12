"""Capa de datos del dashboard (no necesita Streamlit): lee una ejecución y calcula indicadores."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from preproc.config.loader import load_settings
from preproc.dashboard.data import (
    QUALITY_WEIGHTS, RunData, cramers_v, discover_runs, entropy_balance, eta_squared, flag_base, flag_kind, flatten, infer_role, load_run, to_datetime,
)
from preproc.dashboard.insights import build_insights
from preproc.utils.errors import PreprocError
from tests.dashboard_helpers import build_run


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    return build_run(tmp_path_factory.mktemp("dash"))


@pytest.fixture
def run(run_dir) -> RunData:
    return load_run(run_dir)


def test_descubre_ejecuciones_mas_nuevas_primero(tmp_path):
    for name in ("ejecucion_20260101_100000", "ejecucion_20260301_100000", "otra_carpeta"):
        (tmp_path / name / "reportes").mkdir(parents=True)
    assert [p.name for p in discover_runs(tmp_path)] == ["ejecucion_20260301_100000", "ejecucion_20260101_100000"]
    assert discover_runs(tmp_path / "no_existe") == []


def test_datos_basicos_de_la_ejecucion(run):
    assert run.project == "Prueba_Dashboard"
    assert run.status in {"OK", "CON_AVISOS"}
    assert run.has_frame("antes") and run.has_frame("despues") and run.has_frame("marcas")
    assert run.started is not None
    assert not run.files().empty


def test_dataset_limpio_no_trae_marcas_y_roles_son_los_detectados(run):
    limpio, antes = run.frame("despues"), run.frame("antes")
    assert list(limpio.columns) == list(antes.columns)                       # sin columnas nuevas
    roles = run.roles()
    assert roles["edad"] == "numerica" and roles["depto"] == "categorica" and roles["fecha"] == "temporal" and roles["id"] == "identificadora"
    assert run.columns_of("numerica") == ["edad", "ingreso"]
    assert pd.api.types.is_datetime64_any_dtype(run.typed("despues")["fecha"])


def test_las_marcas_no_cuentan_como_variables_en_los_diagnosticos(run):
    """Defecto corregido en 2.1.0: antes las marcas 0/1 aparecían como variables numéricas con 'atípicos'."""
    for name in ("diagnostico_final_numericas", "diagnostico_inicial_numericas"):
        t = run.table(name)
        assert not t.empty
        assert not [c for c in t["columna"] if "__" in c or c.startswith("es_")]


def test_el_resumen_comparativo_no_cuenta_las_marcas_como_columnas(run):
    comp = run.table("comparacion_resumen").set_index("indicador")
    assert comp.loc["Columnas", "despues"] == run.frame("despues").shape[1]


def test_filas_repetidas_del_diagnostico_final_coinciden_con_la_comparacion(run):
    """Defecto corregido en 2.1.0: el diagnóstico final contaba como distintas filas que solo diferían por las marcas."""
    final = run.table("diagnostico_final_duplicados").set_index("tipo").loc["fila completa", "filas_repetidas"]
    comp = run.table("comparacion_duplicados").set_index("tipo").loc["fila completa", "repetidas_despues"]
    assert final == comp == 2


def test_puntaje_de_calidad_es_comparable(run):
    q = run.quality()
    for k in ("antes", "despues"):
        assert 0 <= q[k]["total"] <= 100
        assert q[k]["comunes"]
    assert q["despues"]["total"] >= q["antes"]["total"]        # imputar mejora la completitud
    assert set(QUALITY_WEIGHTS) >= set(q["antes"]["dimensiones"])


def test_celdas_vacias_ignoran_las_marcas(run):
    n0, c0 = run.missing_cells("inicial")
    n1, c1 = run.missing_cells("final")
    assert n0 == 25 + 12 and n1 == 0
    assert c0 == c1 == 242 * 6           # solo las 6 columnas del dataset, sin las marcas


def test_hallazgos_cuentan_las_imputaciones_desde_las_marcas(run):
    marks = run.frame("marcas")
    imputed = int(sum(marks[c].sum() for c in marks.columns if c.endswith("__era_nulo")))
    texts = [i.title for i in build_insights(run)]
    assert any(f"Se imputaron {imputed:,}".replace(",", " ") in t for t in texts)
    assert all(i.level in {"critical", "warning", "info", "ok"} for i in build_insights(run))


def test_metricas_para_el_historial(run):
    m = run.run_metrics()
    assert m["filas_iniciales"] == 242 and m["calidad_despues"] >= m["calidad_antes"]


def test_ejecucion_vacia_no_rompe(tmp_path):
    empty = tmp_path / "ejecucion_20260101_000000"
    empty.mkdir()
    r = RunData(empty)
    assert r.table("lo_que_sea").empty and r.frame("despues") is None and r.best()[1] is None
    assert r.quality()["despues"]["total"] is None
    assert build_insights(r) == []      # no falla y no inventa nada
    assert r.run_metrics()["estado"] == "DESCONOCIDO"


def test_sin_dataset_limpio_se_usa_el_original(tmp_path):
    r = load_run(build_run(tmp_path, despues=False))
    assert not r.has_frame("despues")
    used, df = r.best("despues")
    assert used == "antes" and df is not None


def test_modo_dentro_del_dataset_no_genera_archivo_de_marcas(tmp_path):
    r = load_run(build_run(tmp_path, marks="dentro_del_dataset"))
    assert not r.has_frame("marcas")
    assert any(c.endswith("__era_nulo") for c in r.frame("despues").columns)


def test_nombres_de_marcas():
    assert flag_kind("edad__era_nulo") == "Valor imputado" and flag_base("edad__era_nulo") == "edad"
    assert flag_kind("es_duplicado") == "Fila duplicada" and flag_base("es_duplicado") == "(fila)"
    assert flatten({"a": {"b": 1, "c": {"d": 2}}, "e": []}) == {"a.b": 1, "a.c.d": 2, "e": []}


def test_estadistica_generica():
    x = pd.Series(list("aabbaabb") * 10)
    assert cramers_v(x, x) > 0.9
    rng = np.random.default_rng(0)
    assert cramers_v(pd.Series(rng.choice(list("ab"), 500)), pd.Series(rng.choice(list("xy"), 500))) < 0.1
    v, g = pd.Series([1, 1, 9, 9.0]), pd.Series(["a", "a", "b", "b"])
    assert eta_squared(v, g) == pytest.approx(1.0)
    assert entropy_balance(pd.Series({"a": 50, "b": 50})) == pytest.approx(1.0)
    assert entropy_balance(pd.Series({"a": 99, "b": 1})) < 0.2
    assert infer_role(pd.Series([1.5, 2.5, 3.5, 10.2])) == "numerica"
    assert to_datetime(pd.Series(["2025-01-02", "no es fecha"])).notna().tolist() == [True, False]


def test_bloque_dashboard_de_la_configuracion(tmp_path):
    ok = tmp_path / "ok.yaml"
    base = "dataset:\n  ruta: datos/x.csv\n"
    ok.write_text(base + "dashboard:\n  puerto: 8600\n  correlacion_metodo: spearman\n  titulo: Mi panel\n", encoding="utf-8")
    assert load_settings(ok).get("dashboard.puerto") == 8600
    assert load_settings(ok).get("dashboard.max_filas_tabla") == 2000          # por defecto
    for bad in ("puerto: 80", "correlacion_metodo: kendall", "top_categorias: 1", "titulo: 5", "colorines: 1"):
        f = tmp_path / "bad.yaml"
        f.write_text(base + f"dashboard:\n  {bad}\n", encoding="utf-8")
        with pytest.raises(PreprocError):
            load_settings(f)

"""Páginas, gráficos y lanzador del dashboard (necesitan Streamlit y Plotly: se omiten si no están instalados)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from streamlit.testing.v1 import AppTest  # noqa: E402

from preproc.dashboard import __main__ as launcher  # noqa: E402
from preproc.dashboard import charts, theme  # noqa: E402
from preproc.dashboard.data import load_run  # noqa: E402
from tests.dashboard_helpers import build_run  # noqa: E402

PAGES = ["resumen", "antes_despues", "calidad", "numericas", "categoricas", "temporal", "relaciones", "explorador", "marcas", "validacion", "trazabilidad", "historial"]
SCRIPT = """
import streamlit as st
from preproc.dashboard.views import {page}
st.session_state["run_path"] = {run!r}
st.session_state["all_run_paths"] = [{run!r}]
{page}.render()
"""


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    return build_run(tmp_path_factory.mktemp("dashapp"))


@pytest.mark.parametrize("page", PAGES)
def test_cada_pagina_carga_sin_errores(page, run_dir):
    at = AppTest.from_string(SCRIPT.format(page=page, run=str(run_dir)), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]


def test_paginas_con_ejecucion_sin_datasets_ni_reportes(tmp_path):
    empty = tmp_path / "salidas" / "ejecucion_20260101_000000"
    empty.mkdir(parents=True)
    for page in PAGES:
        at = AppTest.from_string(SCRIPT.format(page=page, run=str(empty)), default_timeout=120).run()
        assert not at.exception, (page, [e.value for e in at.exception])


def test_resumen_muestra_indicadores(run_dir):
    at = AppTest.from_string(SCRIPT.format(page="resumen", run=str(run_dir)), default_timeout=120).run()
    labels = [m.label for m in at.metric]
    assert {"Filas finales", "Columnas finales", "Celdas vacías", "Puntaje de calidad"} <= set(labels)
    assert next(m for m in at.metric if m.label == "Columnas finales").value == "6"


def test_aplicacion_completa_con_navegacion(run_dir, monkeypatch):
    monkeypatch.setenv("PREPROC_DASH_SALIDAS", str(run_dir.parent))
    monkeypatch.setenv("PREPROC_DASH_EJECUCION", run_dir.name)
    at = AppTest.from_file(str(launcher.Path(launcher.__file__).with_name("app.py")), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.sidebar.selectbox[0].value == run_dir.name


def test_aplicacion_sin_ejecuciones(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPROC_DASH_SALIDAS", str(tmp_path))
    monkeypatch.setenv("PREPROC_DASH_EJECUCION", "")
    at = AppTest.from_file(str(launcher.Path(launcher.__file__).with_name("app.py")), default_timeout=60).run()
    assert not at.exception
    assert any("Todavía no hay ejecuciones" in i.value for i in at.info)


# ----------------------------------------------------------------------------------------------------------------------
def test_paletas_y_plantilla_en_claro_y_oscuro():
    for m in ("light", "dark"):
        assert len(theme.CATEGORICAL[m]) == 8 and len(set(theme.CATEGORICAL[m])) == 8
        assert theme.plotly_template(dark=m == "dark").layout.colorway == tuple(theme.CATEGORICAL[m])
    assert theme.color_map([str(i) for i in range(10)], dark=False)["9"] == theme.OTHERS        # el 9.º va en gris, nunca un color inventado
    assert theme.before_after(dark=False)[0] != theme.before_after(dark=False)[1]


@pytest.mark.parametrize("dark", [False, True])
def test_todos_los_graficos_se_construyen(dark, monkeypatch):
    monkeypatch.setattr(theme, "is_dark", lambda: dark)
    rng = __import__("numpy").random.default_rng(0)
    s = pd.Series(rng.normal(size=300))
    dates = pd.Series(pd.date_range("2025-01-01", periods=300, freq="D"))
    corr = pd.DataFrame(rng.uniform(-1, 1, (4, 4)), columns=list("abcd"), index=list("abcd"))
    figs = [
        charts.quality_dimensions({"completitud": 90, "unicidad": 100}, {"completitud": 99, "unicidad": 100}, {"completitud": "C", "unicidad": "U"}),
        charts.missing_by_column(pd.DataFrame({"columna": ["a", "b"], "pct_antes": [10.0, 0.0], "pct_despues": [0.0, 0.0]})),
        charts.missing_by_column(pd.DataFrame({"columna": ["a"], "pct_antes": [0.0], "pct_despues": [0.0]})),
        charts.missing_matrix(pd.DataFrame({"a": [1, None, 3], "b": [None, None, 1]})),
        charts.row_waterfall(100, pd.DataFrame({"motivo": ["x"], "n": [5]}), 95),
        charts.histogram(s, s * 1.1, "x"), charts.histogram(s, None, "x", log_y=True), charts.boxes({"Antes": s, "Después": s}, "x"),
        charts.outlier_bars(pd.DataFrame({"columna": ["a"], "pct": [2.5]})), charts.qq_like(s, "x"),
        charts.top_categories(pd.Series({f"c{i}": 30 - i for i in range(30)}), top=10, name="c"),
        charts.category_compare(pd.Series(list("aabbc")), pd.Series(list("aabcc")), name="c"),
        charts.balance_scatter(pd.DataFrame({"columna": ["a", "b"], "n_categorias": [2, 9], "balance": [0.9, 0.1]})),
        charts.time_counts(dates, "M", "f"), charts.time_counts(dates, "W", "f", before=dates.iloc[:200]), charts.calendar_heat(dates, "f"),
        charts.corr_heatmap(corr), charts.assoc_heatmap(corr.abs(), "t"),
        charts.scatter(pd.DataFrame({"x": s, "y": s * 2 + 1, "g": list("ab") * 150}), "x", "y", "g"),
        charts.group_box(pd.DataFrame({"n": s, "g": list("ab") * 150}), "n", "g"),
        charts.stacked_share(pd.crosstab(pd.Series(list("aabb")), pd.Series(list("xyxy"))), "A", "B"),
        charts.flags_by_kind(pd.DataFrame({"tipo": ["Valor imputado"], "filas": [5]})),
        charts.flags_by_column(pd.DataFrame({"columna": ["a", "a"], "tipo": ["Valor imputado", "Atípico"], "filas": [5, 2]})),
        charts.flags_cooccurrence(pd.DataFrame([[100, 50], [20, 100]], columns=["A", "B"], index=["A", "B"])),
        charts.flags_by_position(pd.Series([1, 5, 9, 30]), 40),
        charts.validation_stack(pd.DataFrame({"dataset": ["limpio", "limpio"], "resultado": ["cumple", "no_cumple"], "n": [3, 1]})),
        charts.operations_bar(pd.DataFrame({"etiqueta": ["a"], "filas_afectadas": [3]})),
        charts.history_lines(pd.DataFrame({"ejecucion": ["ejecucion_1", "ejecucion_2"], "k": [1.0, 2.0]}), {"k": "K"}, "t", "y"),
        theme.empty_figure("nada"),
    ]
    for fig in figs:
        assert fig.to_dict()["data"] is not None
        assert fig.layout.template.layout.paper_bgcolor == "rgba(0,0,0,0)"
    assert charts.sparkline_values(pd.Series([1, 1, 1])) == [] and len(charts.sparkline_values(s)) == 16


# ----------------------------------------------------------------------------------------------------------------------
def test_lanzador_check(run_dir, capsys):
    assert launcher.main(["--check", "--salidas", str(run_dir.parent)]) == 0
    out = capsys.readouterr().out
    assert "Todo listo" in out and "Prueba_Dashboard" in out


def test_lanzador_sin_ejecuciones_y_sin_paquetes(tmp_path, capsys, monkeypatch):
    assert launcher.main(["--check", "--salidas", str(tmp_path)]) == 1
    assert "python -m preproc" in capsys.readouterr().out
    monkeypatch.setattr(launcher, "missing_packages", lambda: ["streamlit"])
    assert launcher.main(["--check", "--salidas", str(tmp_path)]) == 1
    assert "requirements-dashboard.txt" in capsys.readouterr().out


def test_lanzador_toma_salida_y_puerto_del_settings(tmp_path):
    cfg = tmp_path / "s.yaml"
    cfg.write_text("dataset:\n  ruta: datos/x.csv\nproyecto:\n  directorio_salida: mis_salidas\ndashboard:\n  puerto: 8777\n", encoding="utf-8")
    args = launcher.build_parser().parse_args(["--config", str(cfg)])
    root, port = launcher.resolve(args)
    assert root.name == "mis_salidas" and port == 8777
    args = launcher.build_parser().parse_args(["--config", str(cfg), "--puerto", "8600", "--salidas", str(tmp_path)])
    assert launcher.resolve(args) == (tmp_path.resolve(), 8600)


def test_lanzador_rechaza_ejecucion_inexistente(run_dir, capsys):
    assert launcher.main(["--salidas", str(run_dir.parent), "--ejecucion", "no_existe"]) == 1
    assert "No existe la ejecución" in capsys.readouterr().out


def test_el_dashboard_no_modifica_la_ejecucion(run_dir):
    before = {p: p.stat().st_mtime_ns for p in run_dir.rglob("*") if p.is_file()}
    run = load_run(run_dir)
    for page in ("resumen", "explorador", "marcas", "trazabilidad"):
        AppTest.from_string(SCRIPT.format(page=page, run=str(run_dir)), default_timeout=120).run()
    run.quality(), run.files()
    after = {p: p.stat().st_mtime_ns for p in run_dir.rglob("*") if p.is_file()}
    assert before == after


# --------------------------------------------------------------------------------------------------------------------------------------
# Revisión a fondo (v2.1.1): datos extremos que antes rompían el panel
# --------------------------------------------------------------------------------------------------------------------------------------
def _run_with(tmp_path, df, numericas, extra=None):
    import yaml
    from preproc.core.pipeline import run_pipeline
    (tmp_path / "datos").mkdir(exist_ok=True)
    df.to_csv(tmp_path / "datos" / "d.csv", index=False)
    cfg = {"proyecto": {"nombre": "Extremos", "directorio_salida": "salidas"}, "dataset": {"ruta": "datos/d.csv", "identificadores": ["id"]},
           "variables": {"numericas": numericas, "identificadoras": ["id"]}, "logging": {"consola": False},
           "limpieza": {"activar": True, **(extra or {})},
           "exportacion": {"generar": {"dataset_limpio": True, "reporte_final": True}}, "reportes": {"graficos": {"activar": False}}}
    path = tmp_path / "s.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    res = run_pipeline(path, base_dir=tmp_path)
    assert res.status == "OK", res.message
    return res.run_dir


def test_el_dashboard_soporta_infinitos_en_el_original(tmp_path):
    """Antes: 'autodetected range of [-inf, inf] is not finite' en Resumen y Numéricas."""
    df = pd.DataFrame({"id": range(40), "ratio": np.linspace(1, 5, 40)})
    df.loc[[2, 3], "ratio"] = [np.inf, -np.inf]
    run = _run_with(tmp_path, df, ["ratio"], {"infinitos": {"activar": True, "columnas": ["ratio"], "accion": "a_nulo"}})
    assert load_run(run).infinite_counts("antes") == {"ratio": 2}
    assert load_run(run).infinite_counts("despues") == {}
    for page in ("resumen", "numericas", "calidad", "relaciones"):
        at = AppTest.from_string(SCRIPT.format(page=page, run=str(run)), default_timeout=120).run()
        assert not at.exception, (page, [e.value for e in at.exception])
    at = AppTest.from_string(SCRIPT.format(page="numericas", run=str(run)), default_timeout=120).run()
    assert any("infinito" in w.value for w in at.warning) or at.tabs, "la página debe cargar"


def test_el_dashboard_soporta_numericas_sin_ningun_valor(tmp_path):
    """Antes: KeyError 'pct_atipicos_iqr' en Calidad cuando ninguna numérica tenía datos."""
    df = pd.DataFrame({"id": range(10), "vacia": [np.nan] * 10})
    run = _run_with(tmp_path, df, ["vacia"])
    for page in ("resumen", "calidad", "numericas", "antes_despues"):
        at = AppTest.from_string(SCRIPT.format(page=page, run=str(run)), default_timeout=120).run()
        assert not at.exception, (page, [e.value for e in at.exception])

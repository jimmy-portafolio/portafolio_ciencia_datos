"""Tests del análisis de valores nulos y de la generación de reportes.

Incluye el test de integración que genera los reportes Markdown y HTML sobre un dataset sintético.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from main import generate_reports, run_analyses
from src.analysis.missing_values import (
    complete_rows_percentage,
    count_rows_with_missing,
    missing_summary,
    run_missing_analysis,
)
from src.config.config_loader import DEFAULT_CONFIG_PATH, load_config
from src.reporting.markdown_report import (
    build_report_sections,
    dataframe_to_markdown,
    generate_findings,
    generate_recommendations,
    write_markdown_report,
)
from src.utils.file_utils import build_output_paths


@pytest.fixture
def df_with_nulls() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "a": [1.0, np.nan, 3.0, 4.0],
            "b": ["x", None, None, "w"],
            "c": [1, 2, 3, 4],
        }
    )


# --------------------------------------------------------------------------- nulos
def test_missing_summary_counts_and_percentages(df_with_nulls: pd.DataFrame) -> None:
    summary = missing_summary(df_with_nulls).set_index("column")
    assert summary.loc["a", "missing_count"] == 1
    assert summary.loc["a", "missing_pct"] == pytest.approx(25.0)
    assert summary.loc["b", "missing_count"] == 2
    assert summary.loc["b", "missing_pct"] == pytest.approx(50.0)
    assert summary.loc["c", "missing_count"] == 0
    # ordenado de mayor a menor porcentaje
    assert missing_summary(df_with_nulls)["column"].tolist() == ["b", "a", "c"]


def test_rows_with_missing_and_complete_percentage(df_with_nulls: pd.DataFrame) -> None:
    assert count_rows_with_missing(df_with_nulls) == 2  # filas 1 y 2
    assert complete_rows_percentage(df_with_nulls) == pytest.approx(50.0)


def test_missing_on_dataframe_without_nulls_and_empty() -> None:
    clean = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    assert missing_summary(clean)["missing_count"].sum() == 0
    assert complete_rows_percentage(clean) == 100.0
    assert complete_rows_percentage(pd.DataFrame({"a": []})) == 100.0


def test_run_missing_analysis_writes_csv_and_figures(tmp_path: Path, df_with_nulls: pd.DataFrame) -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH, base_dir=tmp_path)
    outputs = build_output_paths(cfg["outputs"], tmp_path)
    result = run_missing_analysis(df_with_nulls, {"heatmap_max_rows": 500}, outputs)
    assert result["rows_with_missing"] == 2
    assert result["complete_rows_pct"] == pytest.approx(50.0)
    assert (outputs.tables_dir / "missing_values_summary.csv").is_file()
    assert result["figures"]["heatmap"].is_file() and result["figures"]["bar"].is_file()
    saved = pd.read_csv(outputs.tables_dir / "missing_values_summary.csv", encoding="utf-8-sig")
    assert saved.loc[0, "column"] == "b" and saved.loc[0, "missing_pct"] == 50.0


def test_csv_tables_can_be_disabled(tmp_path: Path, df_with_nulls: pd.DataFrame) -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH, base_dir=tmp_path)
    cfg["outputs"]["save_csv_tables"] = False
    outputs = build_output_paths(cfg["outputs"], tmp_path)
    run_missing_analysis(df_with_nulls, {}, outputs)
    assert not (outputs.tables_dir / "missing_values_summary.csv").exists()


# --------------------------------------------------------------------------- reporte Markdown
@pytest.fixture
def report_setup(tmp_path: Path) -> tuple[dict[str, Any], dict[str, Any], Any, pd.DataFrame]:
    rng = np.random.default_rng(0)
    n = 200
    df = pd.DataFrame(
        {
            "price": rng.normal(100, 10, n).round(2),
            "qty": rng.integers(1, 5, n).astype(float),
            "region": rng.choice(["N", "S", "E"], n),
            "day": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        }
    )
    df.loc[0, "price"] = 5000.0                    # outlier
    df["double_price"] = df["price"] * 2           # correlación perfecta (se calcula tras el outlier)
    df.loc[:79, "qty"] = np.nan                    # 40 % de nulos
    df = pd.concat([df, df.iloc[[5, 6]]], ignore_index=True)  # 2 duplicados

    cfg = load_config(DEFAULT_CONFIG_PATH, base_dir=tmp_path)
    cfg["analysis"]["duplicates"]["key_columns"] = ["day"]
    cfg["analysis"]["datetime"]["date_columns"] = ["day"]
    cfg["analysis"]["findings"]["duplicate_warning_percentage"] = 0.5  # 2/202 = 0.99 %
    outputs = build_output_paths(cfg["outputs"], tmp_path)
    results = run_analyses(df, cfg, outputs)
    results["validation"] = {"enabled": True, "passed": True, "rules_checked": ["not_empty"]}
    results["findings"] = generate_findings(results, cfg)
    results["recommendations"] = generate_recommendations(results["findings"])
    return results, cfg, outputs, df


def test_findings_contain_expected_messages(report_setup: Any) -> None:
    results, _cfg, _outputs, _df = report_setup
    assert not results["errors"], results["errors"]
    messages = [f.message for f in results["findings"]]
    assert any("La columna qty tiene un 40." in m and "valores nulos" in m for m in messages)
    assert any("presenta outliers según el método IQR" in m and "price" in m for m in messages)
    assert any("correlación alta" in m and "price" in m and "double_price" in m for m in messages)
    assert any("duplicados según la llave day" in m for m in messages)
    severities = [f.severity for f in results["findings"]]
    assert severities == sorted(severities, key=["high", "medium", "low", "info"].index)


def test_markdown_report_is_generated_with_all_sections(report_setup: Any, tmp_path: Path) -> None:
    results, cfg, outputs, df = report_setup
    meta = {
        "title": "Reporte de prueba",
        "generated_at": "2026-01-01T00:00:00",
        "dataset_path": "data/raw/dummy.csv",
        "file_format": "csv",
        "n_rows": len(df),
        "n_cols": df.shape[1],
        "config_path": "config/default.yaml",
    }
    sections = build_report_sections(results, cfg)
    report_path = write_markdown_report(sections, meta, outputs.reports_dir / "eda_report.md")

    assert report_path.is_file()
    text = report_path.read_text(encoding="utf-8")
    for heading in (
        "Resumen general", "Calidad de datos", "Valores nulos", "Duplicados", "Variables numéricas",
        "Variables categóricas", "Variables de fecha", "Correlaciones", "Outliers",
    ):
        assert heading in text, f"falta la sección '{heading}'"
    assert "Reporte de prueba" in text and "data/raw/dummy.csv" in text
    assert "2026-01-01T00:00:00" in text
    assert "](../figures/" in text  # figuras enlazadas con ruta relativa
    # Por defecto NO se incluyen hallazgos ni recomendaciones
    assert "Hallazgos automáticos" not in text
    assert "Recomendaciones preliminares" not in text
    assert "requiere tratamiento antes del modelado" not in text


def test_findings_and_recommendations_sections_can_be_enabled(report_setup: Any, tmp_path: Path) -> None:
    results, cfg, outputs, df = report_setup
    cfg["report"]["include_findings"] = True
    cfg["report"]["include_recommendations"] = True
    meta = {"title": "T", "generated_at": "x", "dataset_path": "x", "file_format": "csv",
            "n_rows": len(df), "n_cols": df.shape[1], "config_path": "c"}
    path = write_markdown_report(build_report_sections(results, cfg), meta, outputs.reports_dir / "con_hallazgos.md")
    text = path.read_text(encoding="utf-8")
    assert "Hallazgos automáticos" in text and "Recomendaciones preliminares" in text
    assert "valores nulos y requiere tratamiento antes del modelado" in text
    assert "Detalle en la sección de hallazgos automáticos" in text


def test_numeric_plots_are_saved_as_separate_figures(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    figures = results["numeric"]["figures"]
    # price tiene muchos valores distintos -> histograma, boxplot y densidad por separado
    assert set(figures["price"]) == {"histogram", "boxplot", "density"}
    # qty solo toma 4 valores distintos -> no se dibuja densidad
    assert set(figures["qty"]) == {"histogram", "boxplot"}
    for column_figures in figures.values():
        for path in column_figures.values():
            assert path.is_file()
    assert (outputs.figures_dir / "numeric_price_histogram.png").is_file()
    assert not list(outputs.figures_dir.glob("numeric_*_distribution.png"))  # ya no hay panel combinado


def test_report_shows_each_numeric_plot_separately(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    meta = {"title": "T", "generated_at": "x", "dataset_path": "x", "file_format": "csv",
            "n_rows": 1, "n_cols": 1, "config_path": "c"}
    text = write_markdown_report(build_report_sections(results, cfg), meta, outputs.reports_dir / "r.md").read_text(encoding="utf-8")
    assert "### Distribución de price" in text
    for kind in ("Histograma", "Boxplot", "Densidad"):
        assert f"![{kind} de price](../figures/numeric_price_" in text


def test_generate_reports_creates_markdown_and_html(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    meta = {"title": "T", "generated_at": "ahora", "dataset_path": "x.csv", "file_format": "csv",
            "n_rows": len(df), "n_cols": df.shape[1], "config_path": "c.yaml"}
    paths = generate_reports(results, cfg, outputs, meta)
    html_text = paths["html"].read_text(encoding="utf-8")
    assert paths["markdown"].name == "eda_report.md" and paths["html"].name == "eda_report.html"
    assert "<html" in html_text and "data:image/png;base64," in html_text
    assert "Hallazgos automáticos" not in html_text
    assert "<h3>Distribución de price</h3>" in html_text


def test_html_report_has_light_and_dark_theme(report_setup: Any) -> None:
    from src.reporting.html_report import build_html_report

    results, cfg, outputs, df = report_setup
    sections = build_report_sections(results, cfg)
    meta = {"title": "T", "generated_at": "x", "dataset_path": "x", "file_format": "csv",
            "n_rows": 1, "n_cols": 1, "config_path": "c"}
    page = build_html_report(sections, meta)
    assert 'id="theme-toggle"' in page and ':root[data-theme="dark"]' in page
    assert "prefers-color-scheme: dark" in page and "var mode = 'auto'" in page
    assert "var mode = 'dark'" in build_html_report(sections, meta, theme="dark")
    assert "var mode = 'light'" in build_html_report(sections, meta, theme="light")
    with pytest.raises(ValueError, match="Tema"):
        build_html_report(sections, meta, theme="sepia")


def test_generate_reports_applies_configured_html_theme(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    cfg["report"]["html_theme"] = "dark"
    meta = {"title": "T", "generated_at": "x", "dataset_path": "x", "file_format": "csv",
            "n_rows": 1, "n_cols": 1, "config_path": "c"}
    paths = generate_reports(results, cfg, outputs, meta)
    assert "var mode = 'dark'" in paths["html"].read_text(encoding="utf-8")


def test_report_respects_disabled_formats(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    cfg["outputs"]["generate_html_report"] = False
    meta = {"title": "T", "generated_at": "ahora", "dataset_path": "x", "file_format": "csv",
            "n_rows": 1, "n_cols": 1, "config_path": "c"}
    assert set(generate_reports(results, cfg, outputs, meta)) == {"markdown"}


def test_dataframe_to_markdown_escapes_pipes_and_formats_numbers() -> None:
    frame = pd.DataFrame({"a|b": [1.23456, np.nan], "t": ["x|y", "z"]})
    text = dataframe_to_markdown(frame, decimals=2)
    assert "a\\|b" in text and "x\\|y" in text and "1.23" in text


def test_datetime_and_outlier_figures_are_separate_files(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    date_figs = results["datetime"]["figures"]["day"]
    assert {"evolution", "year", "month", "weekday"} <= set(date_figs)
    assert (outputs.figures_dir / "datetime_day_by_month.png").is_file()
    assert not list(outputs.figures_dir.glob("datetime_*_periods.png"))  # ya no hay panel 2x2
    outlier_figs = results["outliers"]["figures"]
    assert set(outlier_figs) == set(results["outliers"]["summary"]["column"])  # un boxplot por variable
    assert all(path.is_file() for path in outlier_figs.values())
    assert not (outputs.figures_dir / "outliers_boxplots.png").exists()  # ya no hay cuadrícula


def test_report_lists_each_date_and_outlier_figure(report_setup: Any) -> None:
    results, cfg, outputs, df = report_setup
    meta = {"title": "T", "generated_at": "x", "dataset_path": "x", "file_format": "csv",
            "n_rows": 1, "n_cols": 1, "config_path": "c"}
    text = write_markdown_report(build_report_sections(results, cfg), meta, outputs.reports_dir / "r2.md").read_text(encoding="utf-8")
    assert "### Análisis temporal de day" in text
    assert "![Registros por mes (day)](../figures/datetime_day_by_month.png)" in text
    assert "![Boxplot y límites de outliers de price](../figures/outliers_price_boxplot.png)" in text


def test_null_cells_are_shown_as_nan_not_blank() -> None:
    from src.reporting.markdown_report import dataframe_to_markdown, format_value

    assert format_value(float("nan")) == "NaN" and format_value(None) == "NaN" and format_value(pd.NaT) == "NaN"
    table = dataframe_to_markdown(pd.DataFrame({"a": [None, "x"], "b": [1.5, float("nan")]}))
    assert table.count("NaN") == 2

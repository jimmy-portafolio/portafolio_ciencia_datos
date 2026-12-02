"""Regresiones de la auditoría: errores reales encontrados al revisar el proyecto."""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from src.analysis.correlation_analysis import (
    MAX_HEATMAP_COLUMNS,
    find_high_correlations,
    plot_correlation_heatmap,
)
from src.analysis.datetime_analysis import convert_datetime_columns, detect_datetime_columns
from src.analysis.missing_values import plot_missing_bar, plot_missing_heatmap, missing_summary
from src.config.config_loader import (
    DEFAULT_CONFIG_PATH,
    ConfigError,
    find_unknown_keys,
    load_config,
    read_yaml,
)
from src.data.loaders import DataLoadError, load_local_tabular_file
from src.data.validators import DataValidationError, day_month_order, parse_datetime_series, validate_dataframe
from src.reporting.dashboard import render_dashboard_html
from src.utils.file_utils import OutputPaths

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


# ------------------------------------------------------------------ fechas dd/mm/aaaa
def test_day_first_is_inferred_when_a_day_exceeds_12() -> None:
    s = pd.Series(["03/04/2024", "15/04/2024", "01/05/2024"] * 3)
    assert day_month_order(s) == "day"
    parsed = parse_datetime_series(s)
    assert parsed.iloc[0] == pd.Timestamp("2024-04-03")      # antes: 4 de marzo
    assert parsed.iloc[1] == pd.Timestamp("2024-04-15")
    assert parsed.iloc[2] == pd.Timestamp("2024-05-01")      # antes: 5 de enero


def test_month_first_is_inferred_when_a_second_number_exceeds_12() -> None:
    s = pd.Series(["03/04/2024", "04/15/2024"])
    assert day_month_order(s) == "month"
    assert parse_datetime_series(s).iloc[0] == pd.Timestamp("2024-03-04")


def test_dayfirst_explicit_overrides_ambiguity_and_iso_is_untouched() -> None:
    ambiguous = pd.Series(["03/04/2024", "05/06/2024"])
    assert day_month_order(ambiguous) == "ambiguous"
    assert parse_datetime_series(ambiguous).iloc[0] == pd.Timestamp("2024-03-04")
    assert parse_datetime_series(ambiguous, dayfirst=True).iloc[0] == pd.Timestamp("2024-04-03")
    mixed = pd.Series(["2024-03-04", "15/04/2024"])
    out = parse_datetime_series(mixed, dayfirst=True)
    assert out.iloc[0] == pd.Timestamp("2024-03-04") and out.iloc[1] == pd.Timestamp("2024-04-15")


def test_day_first_handles_times_dots_nulls_and_numbers() -> None:
    s = pd.Series(["15/04/2024 10:30", None, "", "01.05.2024"])
    out = parse_datetime_series(s, dayfirst=True)
    assert out.iloc[0] == pd.Timestamp("2024-04-15 10:30") and pd.isna(out.iloc[1]) and pd.isna(out.iloc[2])
    assert out.iloc[3] == pd.Timestamp("2024-05-01")
    assert parse_datetime_series(pd.Series([20240131])).iloc[0] == pd.Timestamp("2024-01-31")
    assert day_month_order(pd.Series([1, 2, 3])) == "none"


def test_ambiguous_dates_warn_and_config_option_is_used(caplog: pytest.LogCaptureFixture) -> None:
    df = pd.DataFrame({"f": ["03/04/2024", "05/06/2024"] * 5})
    with caplog.at_level("WARNING"):
        convert_datetime_columns(df, ["f"])
    assert "dayfirst" in caplog.text
    assert convert_datetime_columns(df, ["f"], dayfirst=True)["f"].iloc[0] == pd.Timestamp("2024-04-03")
    assert detect_datetime_columns(df, [], True, dayfirst=True) == ["f"]


def test_config_validates_dayfirst(tmp_path: Path) -> None:
    for good in (True, False, "auto"):
        path = tmp_path / "ok.yaml"
        path.write_text(yaml.safe_dump({"analysis": {"datetime": {"dayfirst": good}}}), encoding="utf-8")
        load_config(path)
    path.write_text(yaml.safe_dump({"analysis": {"datetime": {"dayfirst": "si"}}}), encoding="utf-8")
    with pytest.raises(ConfigError, match="dayfirst"):
        load_config(path)


# ------------------------------------------------------------------ separador del CSV
def test_semicolon_csv_gives_clear_error_and_works_with_separator(tmp_path: Path) -> None:
    path = tmp_path / "es.csv"
    path.write_text("id;monto\n1;2,5\n2;3,5\n", encoding="utf-8")
    with pytest.raises(DataLoadError, match="punto y coma"):
        load_local_tabular_file(path, "csv", {})
    df = load_local_tabular_file(path, "csv", {"csv_options": {"separator": ";", "decimal": ","}})
    assert list(df.columns) == ["id", "monto"] and df["monto"].tolist() == [2.5, 3.5]


def test_one_real_column_csv_still_loads(tmp_path: Path) -> None:
    path = tmp_path / "uno.csv"
    path.write_text("x\n1\n2\n", encoding="utf-8")
    assert load_local_tabular_file(path, "csv", {}).shape == (2, 1)


# ------------------------------------------------------------------ claves mal escritas
def test_unknown_keys_are_reported_with_suggestion() -> None:
    default = read_yaml(DEFAULT_CONFIG_PATH)
    user = {"analisis": {}, "dataset": {"csv_option": {}}, "analysis": {"numeric": {"outlier_methd": "zscore"}}}
    messages = " | ".join(find_unknown_keys(user, default))
    assert "'analisis'" in messages and "¿Quisiste decir 'analysis'?" in messages
    assert "dataset.csv_option'" in messages and "dataset.csv_options" in messages
    assert "analysis.numeric.outlier_methd" in messages


def test_free_form_blocks_do_not_trigger_unknown_keys() -> None:
    default = read_yaml(DEFAULT_CONFIG_PATH)
    user = {"validation": {"expected_types": {"mi_columna": "int"}, "numeric_ranges": {"x": {"min": 0}}}}
    assert find_unknown_keys(user, default) == []


@pytest.mark.parametrize("yaml_path", sorted(CONFIG_DIR.glob("*.yaml")), ids=lambda p: p.name)
def test_shipped_yaml_files_have_no_unknown_keys(yaml_path: Path) -> None:
    """Un YAML de ejemplo con una clave inexistente haría creer que una regla está activa."""
    assert load_config(yaml_path)["_runtime"]["unknown_keys"] == []


def test_key_columns_rule_rejects_duplicate_ids() -> None:
    df = pd.DataFrame({"id": [1, 2, 2, 3]})
    cfg = {"enabled": True, "key_columns": ["id"]}
    with pytest.raises(DataValidationError, match="id"):
        validate_dataframe(df, cfg)


# ------------------------------------------------------------------ datasets muy anchos
def test_wide_missing_and_correlation_plots_do_not_exceed_image_limits() -> None:
    rng = np.random.default_rng(0)
    wide = pd.DataFrame(rng.normal(size=(60, 1500)), columns=[f"c{i}" for i in range(1500)])
    wide.iloc[::5, ::3] = np.nan
    fig = plot_missing_heatmap(wide)
    assert max(fig.get_size_inches()) <= 40.0 + 1e-9
    fig.savefig(io.BytesIO(), format="png", dpi=120)
    summary = missing_summary(wide)
    bar = plot_missing_bar(summary)
    assert max(bar.get_size_inches()) <= 40.0 + 1e-9
    corr = wide.iloc[:, :200].corr()
    heat = plot_correlation_heatmap(corr)
    assert max(heat.get_size_inches()) <= 40.0 + 1e-9
    assert f"{MAX_HEATMAP_COLUMNS}" in heat.axes[0].get_title()


def test_find_high_correlations_vectorised_matches_definition() -> None:
    rng = np.random.default_rng(1)
    base = rng.normal(size=200)
    df = pd.DataFrame({"a": base, "b": base * 2 + rng.normal(scale=0.01, size=200), "c": rng.normal(size=200), "k": 1.0})
    pairs = find_high_correlations(df.corr(), 0.8)
    assert pairs[["column_a", "column_b"]].values.tolist() == [["a", "b"]]
    assert pairs["correlation"].iloc[0] > 0.99
    assert find_high_correlations(pd.DataFrame(), 0.8).empty


# ------------------------------------------------------------------ nombres de archivo y plantilla HTML
def test_case_insensitive_name_collisions_get_distinct_files(tmp_path: Path) -> None:
    outputs = OutputPaths(figures_dir=tmp_path, tables_dir=tmp_path, reports_dir=tmp_path)
    a, b = outputs.figure_path("numeric_Monto_histogram"), outputs.figure_path("numeric_monto_histogram")
    assert str(a).lower() != str(b).lower()
    assert outputs.figure_path("numeric_Monto_histogram") == a   # mismo nombre -> misma ruta


def test_dashboard_template_markers_in_title_or_data_are_not_reinterpreted() -> None:
    payload = {"meta": {"title": "x __DATA__ /*__CSS__*/ <b>"}, "k": "__TITLE__ /*__JS__*/"}
    html = render_dashboard_html(payload)
    assert html.count('id="dashboard-data"') == 1
    assert "<b>" not in html.split("<title>")[1].split("</title>")[0]
    body = html.split('id="dashboard-data">')[1].split("</script>")[0]
    assert json.loads(body)["k"] == "__TITLE__ /*__JS__*/"


# ------------------------------------------------------------------ listas vacías y columnas excluidas
def test_blank_list_in_yaml_keeps_defaults(tmp_path: Path) -> None:
    path = tmp_path / "blank.yaml"
    path.write_text("validation:\n  required_columns:\n  key_columns:\nanalysis:\n  exclude_columns:\n", encoding="utf-8")
    cfg = load_config(path)
    assert cfg["validation"]["required_columns"] == [] and cfg["analysis"]["exclude_columns"] == []


def test_null_still_allowed_where_it_means_something(tmp_path: Path) -> None:
    path = tmp_path / "log.yaml"
    path.write_text("logging:\n  log_file: null\n", encoding="utf-8")
    assert load_config(path)["logging"]["log_file"] is None


def test_excluded_date_column_is_not_analysed_as_date() -> None:
    from main import run_analyses

    df = pd.DataFrame({
        "f1": pd.date_range("2024-01-01", periods=30, freq="D"),
        "f2": pd.date_range("2023-01-01", periods=30, freq="D"),
        "v": np.arange(30.0),
    })
    cfg = load_config(DEFAULT_CONFIG_PATH)
    cfg["analysis"]["exclude_columns"] = ["f2"]
    results = run_analyses(df, cfg, None)
    assert results["analysis_columns"]["datetime"] == ["f1"]
    assert list(results["datetime"]["columns"]) == ["f1"]

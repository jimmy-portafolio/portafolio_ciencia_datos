"""Tests de los módulos de análisis y utilidades de archivos.

Agrupa los tests de ``overview``, ``duplicates``, ``numeric_analysis``, ``outlier_analysis``,
``categorical_analysis``, ``datetime_analysis``, ``correlation_analysis`` y ``file_utils``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.analysis.categorical_analysis import (
    categorical_stats,
    frequency_table,
    plot_top_categories,
    run_categorical_analysis,
)
from src.analysis.correlation_analysis import (
    compute_correlation_matrix,
    find_high_correlations,
    run_correlation_analysis,
)
from src.analysis.datetime_analysis import (
    convert_datetime_columns,
    datetime_range,
    detect_datetime_columns,
    has_time_component,
    invalid_dates_report,
    plot_period_figures,
    plot_time_evolution,
    records_by_period,
)
from src.analysis.duplicates import count_duplicates, duplicate_examples, normalize_key_sets
from src.analysis.numeric_analysis import coerce_numeric_columns, describe_numeric, plot_numeric_figures
from src.analysis.outlier_analysis import (
    detect_outliers,
    plot_outlier_boxplot,
    iqr_bounds,
    outlier_summary,
    zscore_bounds,
)
from src.utils.file_utils import OutputPaths, safe_filename
from src.analysis.overview import (
    build_overview,
    classify_columns,
    get_memory_usage,
    get_shape,
)


@pytest.fixture
def mixed_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "num": [1, 2, 3, 4],
            "flt": [1.5, 2.5, np.nan, 4.5],
            "cat": ["a", "b", "a", "b"],
            "flag": [True, False, True, True],
            "when": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]),
        }
    )


# --------------------------------------------------------------------------- overview
def test_shape_and_memory(mixed_df: pd.DataFrame) -> None:
    assert get_shape(mixed_df) == (4, 5)
    memory = get_memory_usage(mixed_df)
    assert memory["bytes"] > 0 and memory["megabytes"] == pytest.approx(memory["bytes"] / 1024**2)


def _is_text(series: pd.Series) -> bool:
    """Columna de texto: dtype object (pandas 2) o str (pandas 3)."""
    return bool(pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series))


def test_classify_columns(mixed_df: pd.DataFrame) -> None:
    types = classify_columns(mixed_df)
    assert types["numeric"] == ["num", "flt"]
    assert types["categorical"] == ["cat"]
    assert types["boolean"] == ["flag"]
    assert types["datetime"] == ["when"]
    assert types["text"] == []


def test_high_uniqueness_strings_are_text() -> None:
    frame = pd.DataFrame({"comment": [f"comentario número {i}" for i in range(30)], "cat": ["x", "y"] * 15})
    types = classify_columns(frame, text_unique_ratio_threshold=0.5, text_min_unique=20)
    assert types["text"] == ["comment"] and types["categorical"] == ["cat"]


def test_build_overview_contents(mixed_df: pd.DataFrame) -> None:
    overview = build_overview(mixed_df, {"head_rows": 2, "tail_rows": 1})
    assert (overview["n_rows"], overview["n_cols"]) == (4, 5)
    assert overview["columns"] == list(mixed_df.columns)
    assert len(overview["head"]) == 2 and len(overview["tail"]) == 1
    assert overview["type_counts"]["numeric"] == 2
    assert overview["unique_counts"].set_index("column").loc["cat", "unique"] == 2
    assert set(overview["numeric_summary"]["column"]) == {"num", "flt"}
    assert overview["categorical_summary"].loc[0, "top_freq"] == 2


# --------------------------------------------------------------------------- duplicados
def test_count_duplicates_full_row() -> None:
    frame = pd.DataFrame({"a": [1, 1, 1, 2, 3], "b": ["x", "x", "x", "y", "z"]})
    result = count_duplicates(frame)
    assert result["duplicate_rows"] == 2  # copias adicionales de (1, x)
    assert result["duplicate_pct"] == pytest.approx(40.0)
    assert result["rows_in_duplicate_groups"] == 3
    assert result["duplicate_groups"] == 1


def test_count_duplicates_by_key() -> None:
    frame = pd.DataFrame({"customer": [1, 1, 2, 2, 3], "amount": [10, 20, 30, 40, 50]})
    assert count_duplicates(frame)["duplicate_rows"] == 0  # filas completas distintas
    by_key = count_duplicates(frame, ["customer"])
    assert by_key["duplicate_rows"] == 2
    assert by_key["duplicate_pct"] == pytest.approx(40.0)
    assert by_key["label"] == "customer"


def test_duplicates_with_unknown_key_raises() -> None:
    with pytest.raises(ValueError, match="inexistentes"):
        count_duplicates(pd.DataFrame({"a": [1]}), ["zzz"])


def test_duplicate_examples_and_no_mutation() -> None:
    frame = pd.DataFrame({"k": [1, 2, 1, 3], "v": [9, 8, 7, 6]})
    before = frame.copy()
    examples = duplicate_examples(frame, ["k"], max_examples=10)
    assert examples["k"].tolist() == [1, 1]
    pd.testing.assert_frame_equal(frame, before)  # nunca se eliminan duplicados


def test_normalize_key_sets() -> None:
    assert normalize_key_sets(None) == []
    assert normalize_key_sets(["a", "b"]) == [["a", "b"]]
    assert normalize_key_sets([["a"], ["b", "c"]]) == [["a"], ["b", "c"]]


# --------------------------------------------------------------------------- outliers
def test_iqr_bounds_and_detection() -> None:
    series = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 100.0])
    lower, upper = iqr_bounds(series, 1.5)
    # Q1 = 3.25, Q3 = 7.75, IQR = 4.5 -> límites (-3.5, 14.5)
    assert lower == pytest.approx(-3.5)
    assert upper == pytest.approx(14.5)
    mask = detect_outliers(series, "iqr", iqr_factor=1.5)
    assert mask.tolist() == [False] * 9 + [True]


def test_iqr_factor_changes_sensitivity() -> None:
    series = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 20.0])
    assert detect_outliers(series, "iqr", iqr_factor=1.5).sum() == 1
    assert detect_outliers(series, "iqr", iqr_factor=5).sum() == 0


def test_zscore_detection_and_bounds() -> None:
    series = pd.Series([10.0] * 20 + [11.0] * 20 + [100.0])
    mask = detect_outliers(series, "zscore", zscore_threshold=3)
    assert mask.sum() == 1 and bool(mask.iloc[-1])
    lower, upper = zscore_bounds(series, 3)
    assert lower < 10 < upper < 100


def test_outliers_ignore_nulls_and_constant_columns() -> None:
    assert detect_outliers(pd.Series([np.nan, np.nan]), "iqr").sum() == 0
    assert detect_outliers(pd.Series([5.0, 5.0, 5.0]), "zscore").sum() == 0
    mask = detect_outliers(pd.Series([1.0, 2.0, np.nan, 3.0, 1000.0]), "iqr")
    assert not mask.iloc[2]


def test_invalid_outlier_method_raises() -> None:
    with pytest.raises(ValueError, match="iqr"):
        detect_outliers(pd.Series([1.0, 2.0]), "mad")


def test_outlier_summary_counts_and_percentages() -> None:
    frame = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 8, 9, 100.0], "y": range(10)})
    summary = outlier_summary(frame, ["x", "y"], "iqr", 1.5).set_index("column")
    assert summary.loc["x", "outlier_count"] == 1
    assert summary.loc["x", "outlier_pct"] == pytest.approx(10.0)
    assert summary.loc["x", "above_upper"] == 1 and summary.loc["x", "below_lower"] == 0
    assert summary.loc["y", "outlier_count"] == 0
    assert (summary["method"] == "IQR").all()


def test_describe_numeric_statistics() -> None:
    frame = pd.DataFrame({"x": [0, 0, 1, 2, 3, -4, 100.0, np.nan]})
    row = describe_numeric(frame, ["x"], include_zscore=True).iloc[0]
    assert row["count"] == 7
    assert row["zeros_count"] == 2 and row["zeros_pct"] == pytest.approx(2 / 7 * 100)
    assert row["negatives_count"] == 1
    assert row["min"] == -4 and row["max"] == 100 and row["range"] == 104
    assert row["median"] == 1
    assert row["iqr_outliers_count"] >= 1
    assert "zscore_outliers_count" in row.index
    assert row["skewness"] > 0


# --------------------------------------------------------------------------- gráficos separados
def test_numeric_figures_are_independent_and_density_is_conditional() -> None:
    many = pd.Series(np.linspace(0, 100, 50), name="x")
    few = pd.Series([1, 2, 3, 1, 2, 3] * 5, name="y")
    constant = pd.Series([4.0] * 30, name="z")
    assert set(plot_numeric_figures(many)) == {"histogram", "boxplot", "density"}
    assert set(plot_numeric_figures(few)) == {"histogram", "boxplot"}
    assert set(plot_numeric_figures(constant)) == {"histogram", "boxplot"}
    # cada figura tiene un único eje (ya no hay paneles con varios gráficos)
    assert all(len(fig.axes) == 1 for fig in plot_numeric_figures(many).values())


def test_outlier_boxplot_is_one_figure_with_bounds() -> None:
    fig = plot_outlier_boxplot(pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 100.0]), "x", "iqr")
    assert len(fig.axes) == 1
    assert "1 de 10" in fig.axes[0].get_title()
    assert len(fig.axes[0].get_legend().get_texts()) == 2  # límite inferior y superior


def test_datetime_period_figures_are_separate() -> None:
    dates = pd.Series(pd.date_range("2023-01-01", periods=200, freq="D"))
    assert set(plot_period_figures(dates, "d")) == {"year", "month", "weekday"}  # sin hora
    with_time = pd.Series(pd.date_range("2023-01-01", periods=200, freq="7h"))
    figs = plot_period_figures(with_time, "d")
    assert set(figs) == {"year", "month", "weekday", "hour"}
    assert all(len(f.axes) == 1 for f in figs.values())


# --------------------------------------------------------------------------- categóricas
def test_frequency_table_absolute_and_relative() -> None:
    freq = frequency_table(pd.Series(["a", "b", "a", "a", None, "c"]))
    assert freq["category"].tolist() == ["a", "b", "c"]
    assert freq["absolute_freq"].tolist() == [3, 1, 1]
    assert freq["relative_freq"].tolist() == pytest.approx([0.6, 0.2, 0.2])  # nulos fuera del denominador
    assert freq["relative_pct"].sum() == pytest.approx(100.0)


def test_categorical_stats_rare_and_least_frequent() -> None:
    series = pd.Series(["a"] * 90 + ["b"] * 9 + ["c"], name="col")
    stats = categorical_stats(series, rare_threshold=0.05, n_least_frequent=2)
    assert stats["n_unique"] == 3 and stats["top_category"] == "a" and stats["top_count"] == 90
    assert stats["rare_count"] == 1 and stats["rare_rows_pct"] == pytest.approx(1.0)
    assert stats["least_frequent"] == [("c", 1), ("b", 9)]


def test_categorical_stats_on_empty_series() -> None:
    stats = categorical_stats(pd.Series([None, None], name="e", dtype="object"))
    assert stats["top_category"] is None and stats["n_unique"] == 0 and stats["n_missing"] == 2


def test_top_categories_plot_switches_to_horizontal_bars() -> None:
    few = frequency_table(pd.Series(list("abc") * 4))
    many = frequency_table(pd.Series([f"c{i}" for i in range(30)] * 2))
    assert plot_top_categories(few, "x", 20, horizontal_threshold=10).axes[0].patches[0].get_width() < 1  # barras verticales
    horizontal = plot_top_categories(many, "x", 20, horizontal_threshold=10)
    assert len(horizontal.axes[0].patches) == 20  # solo las 20 principales
    assert "top 20 de 30" in horizontal.axes[0].get_title()


# --------------------------------------------------------------------------- fechas
def test_detect_and_convert_datetime_columns() -> None:
    frame = pd.DataFrame({
        "iso": [f"2024-01-{i % 28 + 1:02d}" for i in range(50)],
        "latino": [f"{i % 28 + 1:02d}/03/2024" for i in range(50)],
        "ip": [f"192.168.1.{i}" for i in range(50)],
        "version": [f"1.{i % 9}.{i % 5}" for i in range(50)],
        "codigo": [f"{10000 + i}" for i in range(50)],
        "n": range(50),
    })
    assert detect_datetime_columns(frame) == ["iso", "latino"]  # IPs, versiones y códigos NO son fechas
    assert detect_datetime_columns(frame, autodetect=False) == []
    assert detect_datetime_columns(frame, ["n"], autodetect=False) == ["n"]
    converted = convert_datetime_columns(frame, ["iso"])
    assert str(converted["iso"].dtype).startswith("datetime64") and _is_text(frame["iso"])  # original intacto


def test_invalid_dates_report_and_range() -> None:
    original = pd.DataFrame({"d": ["2024-01-05", "ayer", None, "2024-03-01", "31/02/2024"]})
    converted = convert_datetime_columns(original, ["d"])
    report = invalid_dates_report(original, converted, ["d"]).iloc[0]
    assert report["null_count"] == 1 and report["invalid_count"] == 2
    assert report["invalid_pct"] == pytest.approx(50.0)  # 2 de 4 valores no nulos
    assert "ayer" in report["invalid_examples"]
    info = datetime_range(converted["d"])
    assert info["n_valid"] == 2 and info["span_days"] == pytest.approx(56.0)
    assert datetime_range(pd.Series([pd.NaT, pd.NaT]))["min"] is None


def test_records_by_period_fills_missing_values_with_zero() -> None:
    dates = pd.Series(pd.to_datetime(["2024-01-15", "2024-01-20", "2024-03-02", "2026-05-01"]))
    by_month = records_by_period(dates, "month")
    assert len(by_month) == 12 and by_month["count"].sum() == 4
    assert by_month.set_index("label").loc["Ene", "count"] == 2 and by_month.set_index("label").loc["Feb", "count"] == 0
    by_year = records_by_period(dates, "year")
    assert by_year["label"].tolist() == ["2024", "2025", "2026"] and by_year["count"].tolist() == [3, 0, 1]
    assert len(records_by_period(dates, "weekday")) == 7
    with pytest.raises(ValueError, match="Período"):
        records_by_period(dates, "decada")


def test_time_component_and_evolution_plot() -> None:
    assert not has_time_component(pd.Series(pd.to_datetime(["2024-01-01", "2024-01-02"])))
    assert has_time_component(pd.Series(pd.to_datetime(["2024-01-01 10:30:00"])))
    assert plot_time_evolution(pd.Series(pd.to_datetime(["2024-01-01"])), "d") is None  # una sola fecha: no hay evolución
    series = pd.Series(pd.date_range("2022-01-01", periods=400, freq="D"))
    assert plot_time_evolution(series, "d", "auto") is not None
    aware = pd.Series(pd.date_range("2022-01-01", periods=40, freq="D", tz="UTC"))
    assert plot_time_evolution(aware, "d", "W") is not None  # fechas con zona horaria


# --------------------------------------------------------------------------- correlación
def test_correlation_matrix_methods_and_high_pairs() -> None:
    x = np.arange(1, 101, dtype=float)
    frame = pd.DataFrame({"x": x, "y": x ** 3, "z": np.random.default_rng(0).normal(size=100), "neg": -x})
    pearson = compute_correlation_matrix(frame, ["x", "y", "z", "neg"], "pearson")
    spearman = compute_correlation_matrix(frame, ["x", "y", "z", "neg"], "spearman")
    assert pearson.loc["x", "y"] < 0.97 and spearman.loc["x", "y"] == pytest.approx(1.0)  # monótona no lineal
    pairs = find_high_correlations(spearman, 0.9)
    assert len(pairs) == 3  # (x,y), (x,neg), (y,neg), cada par una sola vez
    assert pairs["abs_correlation"].is_monotonic_decreasing
    assert pairs.loc[(pairs.column_a == "x") & (pairs.column_b == "neg"), "correlation"].iloc[0] == pytest.approx(-1.0)
    with pytest.raises(ValueError, match="pearson"):
        compute_correlation_matrix(frame, ["x", "y"], "kendall")


def test_correlation_with_fewer_than_two_columns_is_skipped() -> None:
    result = run_correlation_analysis(pd.DataFrame({"a": [1, 2, 3]}), ["a"], {"method": "pearson"})
    assert result["skipped_reason"] and result["matrix"].empty and result["high_pairs"].empty


# --------------------------------------------------------------------------- nombres de archivo
def test_safe_filename_removes_windows_forbidden_characters() -> None:
    assert safe_filename('a/b:c*d?"e<f>g|h') == "a_b_c_d_e_f_g_h"
    assert safe_filename("Precio (USD)") == "Precio_(USD)"
    assert safe_filename("   ") == "unnamed" and len(safe_filename("x" * 300)) <= 80


def test_output_paths_never_overwrite_colliding_names(tmp_path: Path) -> None:
    outputs = OutputPaths(tmp_path / "f", tmp_path / "t", tmp_path / "r")
    first, second, third = outputs.figure_path("a/b"), outputs.figure_path("a_b"), outputs.figure_path("a b")
    assert len({first, second, third}) == 3
    assert outputs.figure_path("a/b") == first  # mismo nombre -> misma ruta (idempotente)
    assert second.name == "a_b_2.png" and third.name == "a_b_3.png"


# --------------------------------------------------------------------------- booleanos en main
def test_boolean_columns_are_analyzed_as_categorical(tmp_path: Path) -> None:
    from main import run_analyses
    from src.config.config_loader import DEFAULT_CONFIG_PATH, load_config
    from src.utils.file_utils import build_output_paths

    cfg = load_config(DEFAULT_CONFIG_PATH, base_dir=tmp_path)
    outputs = build_output_paths(cfg["outputs"], tmp_path)
    frame = pd.DataFrame({"activo": [True, False, True, True] * 10, "x": np.arange(40.0)})
    results = run_analyses(frame, cfg, outputs)
    assert not results["errors"]
    assert results["categorical"]["columns"] == ["activo"]
    assert results["categorical"]["stats"].loc[0, "top_category"] == "True"


# --------------------------------------------------------------------------- datos crudos
def test_coerce_numeric_columns_reports_invalid_values_and_keeps_original() -> None:
    raw = pd.DataFrame({"edad": ["26", " 30 ", "cincuenta", None, "-4"], "precio": ["1.5", "Bs 120,50", "N/D", "2", "3"], "ok": [1, 2, 3, 4, 5]})
    converted, report = coerce_numeric_columns(raw, ["edad", "precio", "ok"])
    assert _is_text(raw["edad"]) and raw.loc[2, "edad"] == "cincuenta"  # original intacto
    assert converted["edad"].tolist()[:2] == [26.0, 30.0] and pd.isna(converted.loc[2, "edad"])
    by_col = report.set_index("column")
    assert by_col.loc["edad", "invalid_count"] == 1 and by_col.loc["edad", "null_count"] == 1
    assert by_col.loc["edad", "invalid_pct"] == pytest.approx(25.0)  # 1 de 4 no nulos
    assert "Bs 120,50" in by_col.loc["precio", "invalid_examples"] and by_col.loc["ok", "invalid_count"] == 0


def test_coerce_numeric_ignores_unknown_columns() -> None:
    converted, report = coerce_numeric_columns(pd.DataFrame({"a": ["1"]}), ["no_existe", "a"])
    assert report["column"].tolist() == ["a"] and converted["a"].tolist() == [1]


def test_pipeline_analyzes_dirty_numeric_columns_when_coerced(tmp_path: Path) -> None:
    from main import run_analyses
    from src.config.config_loader import DEFAULT_CONFIG_PATH, load_config
    from src.utils.file_utils import build_output_paths

    cfg = load_config(DEFAULT_CONFIG_PATH, base_dir=tmp_path)
    cfg["analysis"]["numeric"]["coerce_columns"] = ["edad"]
    raw = pd.DataFrame({"edad": [str(v) for v in range(20, 60)] + ["cincuenta"]})
    results = run_analyses(raw, cfg, build_output_paths(cfg["outputs"], tmp_path))
    assert results["numeric"]["columns"] == ["edad"]
    assert results["numeric_conversion"].loc[0, "invalid_count"] == 1
    assert _is_text(raw["edad"])  # el DataFrame original no se modifica


# --------------------------------------------------------------------------- datasets anchos (encuestas)
def test_csv_and_excel_na_values_turn_markers_into_nulls(tmp_path: Path) -> None:
    from src.data.loaders import load_local_tabular_file

    csv = tmp_path / "e.csv"
    csv.write_text("a,b\n1,x\nNS/NR,y\n3,N/D\n", encoding="utf-8")
    plain = load_local_tabular_file(csv, "csv")
    assert _is_text(plain["a"])  # sin na_values la columna queda como texto
    loaded = load_local_tabular_file(csv, "csv", {"csv_options": {"na_values": ["NS/NR", "N/D"]}})
    assert loaded["a"].isna().sum() == 1 and str(loaded["a"].dtype).startswith(("int", "float"))
    assert loaded["b"].isna().sum() == 1
    xlsx = tmp_path / "e.xlsx"
    pd.DataFrame({"a": [1, "NS/NR", 3]}).to_excel(xlsx, index=False)
    assert load_local_tabular_file(xlsx, "xlsx", {"excel_options": {"na_values": ["NS/NR"]}})["a"].isna().sum() == 1


def test_categorical_max_plots_limits_figures_but_not_tables(tmp_path: Path) -> None:
    frame = pd.DataFrame({f"c{i}": list("abab") * 5 for i in range(6)})
    outputs = OutputPaths(tmp_path / "f", tmp_path / "t", tmp_path / "r")
    result = run_categorical_analysis(frame, list(frame.columns), {"max_plots": 2}, outputs)
    assert len(result["stats"]) == 6 and len(result["frequencies"]) == 6  # tablas completas
    assert list(result["figures"]) == ["c0", "c1"] and result["plots_truncated"] is True
    assert len(list(outputs.figures_dir.glob("*.png"))) == 2


def test_empty_columns_are_skipped_and_listed(tmp_path: Path) -> None:
    from main import run_analyses
    from src.config.config_loader import DEFAULT_CONFIG_PATH, load_config
    from src.utils.file_utils import build_output_paths

    cfg = load_config(DEFAULT_CONFIG_PATH, base_dir=tmp_path)
    outputs = build_output_paths(cfg["outputs"], tmp_path)
    frame = pd.DataFrame({"x": np.arange(30.0), "vacia_num": np.nan, "vacia_txt": pd.Series([None] * 30, dtype=object)})
    results = run_analyses(frame, cfg, outputs)
    assert sorted(results["empty_columns"]) == ["vacia_num", "vacia_txt"]
    assert results["numeric"]["columns"] == ["x"] and results["categorical"]["columns"] == []
    cfg["analysis"]["skip_empty_columns"] = False
    assert run_analyses(frame, cfg, outputs)["empty_columns"] == []


def test_coerce_numeric_columns_ignores_datetime_columns() -> None:
    """Una fecha en coerce_columns no debe convertirse a número (época en ns)."""
    from src.analysis.numeric_analysis import coerce_numeric_columns

    df = pd.DataFrame({"f": pd.to_datetime(["2024-01-01", "2024-01-02"]), "x": ["1", "2"]})
    converted, report = coerce_numeric_columns(df, ["f", "x"])
    assert pd.api.types.is_datetime64_any_dtype(converted["f"])
    assert converted["x"].dtype.kind in "if"
    assert list(report["column"]) == ["x"]

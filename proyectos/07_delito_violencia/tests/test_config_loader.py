"""Tests de carga, fusión y validación de la configuración YAML."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.config.config_loader import (
    DEFAULT_CONFIG_PATH,
    ConfigError,
    load_config,
    merge_with_defaults,
    read_yaml,
    validate_config_schema,
)


def write_yaml(path: Path, content: dict) -> Path:
    path.write_text(yaml.safe_dump(content, allow_unicode=True), encoding="utf-8")
    return path


def test_default_config_is_valid() -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH)
    assert cfg["dataset"]["format"] == "csv"
    assert cfg["validation"]["enabled"] is True
    assert cfg["_runtime"]["base_dir"].is_dir()


def test_example_sales_config_merges_with_defaults() -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH.parent / "example_sales.yaml")
    assert cfg["dataset"]["path"].endswith("sales_sample.csv")
    # claves no declaradas en el ejemplo se heredan del default
    assert cfg["analysis"]["numeric"]["iqr_factor"] == 1.5
    assert cfg["logging"]["level"] == "INFO"


def test_user_values_override_defaults_recursively(tmp_path: Path) -> None:
    user = write_yaml(tmp_path / "user.yaml", {"analysis": {"numeric": {"iqr_factor": 3.0}}})
    cfg = load_config(user)
    assert cfg["analysis"]["numeric"]["iqr_factor"] == 3.0
    assert cfg["analysis"]["numeric"]["outlier_method"] == "iqr"  # heredado


def test_merge_does_not_mutate_inputs() -> None:
    defaults = {"a": {"b": 1, "c": [1, 2]}}
    user = {"a": {"b": 2}}
    merged = merge_with_defaults(user, defaults)
    assert merged == {"a": {"b": 2, "c": [1, 2]}}
    assert defaults == {"a": {"b": 1, "c": [1, 2]}}


def test_missing_config_file_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="configuración"):
        load_config(tmp_path / "no_existe.yaml")


def test_invalid_yaml_syntax_raises_config_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("dataset: [sin cerrar", encoding="utf-8")
    with pytest.raises(ConfigError, match="sintaxis"):
        load_config(bad)


def test_invalid_outlier_method_reports_clear_error(tmp_path: Path) -> None:
    user = write_yaml(tmp_path / "user.yaml", {"analysis": {"numeric": {"outlier_method": "mad"}}})
    with pytest.raises(ConfigError, match="outlier_method"):
        load_config(user)


def test_validate_schema_lists_all_problems() -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH)
    cfg["analysis"]["correlation"]["method"] = "kendall"
    cfg["logging"]["level"] = "VERBOSE"
    with pytest.raises(ConfigError) as excinfo:
        validate_config_schema(cfg)
    message = str(excinfo.value)
    assert "correlation.method" in message and "logging.level" in message


def test_report_section_defaults_hide_findings_and_recommendations() -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH)
    assert cfg["report"]["include_findings"] is False
    assert cfg["report"]["include_recommendations"] is False
    assert cfg["report"]["html_theme"] == "auto"


def test_report_options_can_be_overridden(tmp_path: Path) -> None:
    user = write_yaml(tmp_path / "user.yaml", {"report": {"include_findings": True, "html_theme": "dark"}})
    cfg = load_config(user)
    assert cfg["report"]["include_findings"] is True
    assert cfg["report"]["include_recommendations"] is False  # heredado


@pytest.mark.parametrize("bad", [{"html_theme": "sepia"}, {"include_findings": "si"}])
def test_invalid_report_options_raise_config_error(tmp_path: Path, bad: dict) -> None:
    user = write_yaml(tmp_path / "user.yaml", {"report": bad})
    with pytest.raises(ConfigError, match="report"):
        load_config(user)


def test_duplicate_yaml_keys_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "dup.yaml"
    path.write_text("analysis:\n  numeric:\n    enabled: true\n  numeric:\n    iqr_factor: 2\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="repetida"):
        read_yaml(path)


def test_coerce_columns_must_be_a_list(tmp_path: Path) -> None:
    path = tmp_path / "c.yaml"
    path.write_text("analysis:\n  numeric:\n    coerce_columns: edad\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="coerce_columns"):
        load_config(path, base_dir=tmp_path)


def test_na_values_and_max_plots_are_validated(tmp_path: Path) -> None:
    for content, key in (
        ("dataset:\n  csv_options:\n    na_values: NS/NR\n", "na_values"),
        ("analysis:\n  categorical:\n    max_plots: 0\n", "max_plots"),
        ("analysis:\n  skip_empty_columns: si\n", "skip_empty_columns"),
    ):
        path = tmp_path / "v.yaml"
        path.write_text(content, encoding="utf-8")
        with pytest.raises(ConfigError, match=key):
            load_config(path, base_dir=tmp_path)


def test_empty_yaml_block_keeps_defaults(tmp_path: Path) -> None:
    """'duplicates:' sin contenido (por ejemplo, con todo comentado debajo) no debe romper la corrida."""
    path = tmp_path / "c.yaml"
    path.write_text("analysis:\n  duplicates:\n  numeric:\n", encoding="utf-8")
    cfg = load_config(path)
    assert isinstance(cfg["analysis"]["duplicates"], dict)
    assert cfg["analysis"]["numeric"]["outlier_method"] in ("iqr", "zscore")

"""Tests de las validaciones previas al EDA."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.validators import (
    DataValidationError,
    check_allowed_categories,
    check_date_parsing,
    check_expected_types,
    check_key_uniqueness,
    check_max_missing,
    check_numeric_ranges,
    parse_datetime_series,
    validate_dataframe,
)


@pytest.fixture
def df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "amount": [10.0, 20.0, np.nan, 40.0],
            "region": ["N", "S", "N", "E"],
            "date": ["2024-01-01", "2024-02-15", "2024-03-30", None],
        }
    )


def test_valid_dataframe_passes(df: pd.DataFrame) -> None:
    cfg = {"enabled": True, "required_columns": ["id", "amount"], "max_missing_percentage": 50}
    summary = validate_dataframe(df, cfg)
    assert summary["passed"] is True
    assert "required_columns" in summary["rules_checked"]


def test_required_columns_failure_names_the_missing_column(df: pd.DataFrame) -> None:
    with pytest.raises(DataValidationError) as excinfo:
        validate_dataframe(df, {"required_columns": ["id", "customer_id", "price"]})
    message = str(excinfo.value)
    assert "required_columns" in message
    assert "customer_id" in message and "price" in message


def test_forbidden_columns(df: pd.DataFrame) -> None:
    with pytest.raises(DataValidationError, match="region"):
        validate_dataframe(df, {"forbidden_columns": ["region"]})


def test_max_missing_percentage_failure(df: pd.DataFrame) -> None:
    # amount tiene 25 % de nulos y date también (1 de 4)
    with pytest.raises(DataValidationError) as excinfo:
        validate_dataframe(df, {"max_missing_percentage": 10})
    message = str(excinfo.value)
    assert "amount" in message and "25.00%" in message
    assert len(excinfo.value.errors) == 2  # amount y date


def test_max_missing_percentage_passes_when_within_limit(df: pd.DataFrame) -> None:
    assert check_max_missing(df, 25) == []


def test_max_missing_percentage_per_column_mapping(df: pd.DataFrame) -> None:
    errors = check_max_missing(df, {"default": 100, "amount": 10})
    assert len(errors) == 1 and "'amount'" in errors[0]


def test_empty_dataframe_fails_and_skips_other_rules() -> None:
    with pytest.raises(DataValidationError) as excinfo:
        validate_dataframe(pd.DataFrame(columns=["a", "b"]), {"required_columns": ["zzz"]})
    assert len(excinfo.value.errors) == 1 and "no tiene filas" in excinfo.value.errors[0]


def test_expected_types(df: pd.DataFrame) -> None:
    assert check_expected_types(df, {"id": "int", "amount": "float", "region": "str", "date": "datetime"}) == []
    errors = check_expected_types(df, {"id": "str", "ghost": "int", "amount": "color"})
    assert len(errors) == 3
    assert any("'id'" in e and "str" in e for e in errors)
    assert any("ghost" in e for e in errors)
    assert any("no reconocido" in e for e in errors)


def test_int_type_accepts_integer_column_with_nulls_loaded_as_float() -> None:
    frame = pd.DataFrame({"qty": [1.0, 2.0, np.nan]})
    assert check_expected_types(frame, {"qty": "int"}) == []
    assert check_expected_types(pd.DataFrame({"qty": [1.5, 2.0]}), {"qty": "int"}) != []


def test_key_uniqueness_reports_duplicated_keys() -> None:
    frame = pd.DataFrame({"order": [1, 2, 2, 3, 3, 3], "x": range(6)})
    errors = check_key_uniqueness(frame, ["order"])
    assert len(errors) == 1
    assert "5 filas" in errors[0] and "2 grupo" in errors[0]
    assert check_key_uniqueness(frame, ["x"]) == []


def test_numeric_ranges() -> None:
    frame = pd.DataFrame({"qty": [-5, 1, 10, 500], "name": ["a", "b", "c", "d"]})
    errors = check_numeric_ranges(frame, {"qty": {"min": 0, "max": 100}, "name": {"min": 0}})
    assert any("mínimo 0" in e and "-5" in e for e in errors)
    assert any("máximo 100" in e and "500" in e for e in errors)
    assert any("no es numérica" in e for e in errors)


def test_allowed_categories(df: pd.DataFrame) -> None:
    errors = check_allowed_categories(df, {"region": ["N", "S"]})
    assert len(errors) == 1 and "'E'" in errors[0]
    assert check_allowed_categories(df, {"region": ["N", "S", "E"]}) == []


def test_date_parsing_detects_invalid_dates() -> None:
    frame = pd.DataFrame({"d": ["2024-01-05", "no es fecha", "2024-02-30", None]})
    errors = check_date_parsing(frame, ["d"])
    assert len(errors) == 1
    assert "no es fecha" in errors[0] and "2024-02-30" in errors[0]


def test_parse_datetime_series_handles_mixed_formats() -> None:
    parsed = parse_datetime_series(pd.Series(["2024-01-05", "05/02/2024 10:30", "basura"]))
    assert parsed.notna().tolist() == [True, True, False]


def test_validation_can_be_disabled() -> None:
    summary = validate_dataframe(pd.DataFrame(), {"enabled": False, "required_columns": ["x"]})
    assert summary == {"enabled": False, "passed": None, "rules_checked": []}


def test_all_errors_are_collected_in_one_exception(df: pd.DataFrame) -> None:
    cfg = {"required_columns": ["nope"], "forbidden_columns": ["id"], "allowed_categories": {"region": ["N"]}}
    with pytest.raises(DataValidationError) as excinfo:
        validate_dataframe(df, cfg)
    assert len(excinfo.value.errors) == 3

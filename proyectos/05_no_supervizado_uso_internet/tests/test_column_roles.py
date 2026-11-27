"""Pruebas de la asignación de roles a columnas."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.preparation.column_roles import (
    CATEGORICAL, DATE, EXCLUDED, ID, INTERNAL_ROW_ID, NUMERIC, ORDINAL, UNRESOLVED,
    build_id_frame, resolve_column_roles,
)
from tests.conftest import make_settings


def role_of(roles, col):
    return roles.table.set_index("column").loc[col, "role"]


def codes(roles):
    return {i.code for i in roles.issues}


# ------------------------------------------------------- declaraciones
def test_declared_roles_are_used(clean_df, settings_for_clean_df):
    roles = resolve_column_roles(clean_df, settings_for_clean_df)
    assert roles.ids == ["id"]
    assert roles.numeric == ["edad", "ingreso"]
    assert roles.categorical == ["ciudad", "plan"]
    assert roles.ordinal == ["nivel"]
    assert roles.dates == ["alta"]
    assert roles.auxiliary == ["es_duplicado"]
    assert roles.modeling_columns == ["edad", "ingreso", "ciudad", "plan", "nivel"]
    assert not any(i.severity == "ERROR" for i in roles.issues)


def test_resolution_does_not_modify_dataframe(clean_df, settings_for_clean_df):
    before = clean_df.copy(deep=True)
    resolve_column_roles(clean_df, settings_for_clean_df)
    pd.testing.assert_frame_equal(clean_df, before)


def test_declared_column_missing_from_dataset(clean_df, settings_for_clean_df):
    settings_for_clean_df["columns"]["numeric"].append("no_existe")
    roles = resolve_column_roles(clean_df, settings_for_clean_df)
    assert "MISSING_DECLARED_COLUMN" in codes(roles)


def test_column_declared_in_two_roles_is_an_error_and_unresolved(clean_df, settings_for_clean_df):
    settings_for_clean_df["columns"]["categorical"].append("edad")  # ya es numérica
    roles = resolve_column_roles(clean_df, settings_for_clean_df)
    assert "ROLE_DECLARED_TWICE" in codes(roles)
    assert role_of(roles, "edad") == UNRESOLVED
    assert "UNRESOLVED_ROLE" not in codes(roles)  # no se duplica el aviso


# ------------------------------------------------------------ ordinales
def test_ordinal_without_declared_order_is_treated_as_nominal(clean_df, settings_for_clean_df):
    settings_for_clean_df["preparation"]["ordinal_orders"] = {}
    roles = resolve_column_roles(clean_df, settings_for_clean_df)
    assert role_of(roles, "nivel") == CATEGORICAL
    assert "ORDINAL_WITHOUT_ORDER" in codes(roles)
    assert roles.ordinal_orders == {}  # nunca se inventa un orden


def test_declaring_order_alone_makes_column_ordinal(clean_df, settings_for_clean_df):
    settings_for_clean_df["columns"]["ordinal"] = []
    roles = resolve_column_roles(clean_df, settings_for_clean_df)
    assert role_of(roles, "nivel") == ORDINAL
    assert roles.ordinal_orders["nivel"] == ["bajo", "medio", "alto"]


# ---------------------------------------------------------- auxiliares
def test_auxiliary_patterns_exclude_quality_flags():
    df = pd.DataFrame({"a": np.arange(30.0), "es_duplicado": False, "__atipico": 0,
                       "__era_nulo": 0, "__no_convertible": 0})
    roles = resolve_column_roles(df, make_settings(columns={"numeric": ["a"]}))
    assert set(roles.auxiliary) == {"es_duplicado", "__atipico", "__era_nulo", "__no_convertible"}
    assert roles.modeling_columns == ["a"]


def test_auxiliary_column_explicitly_declared_as_numeric_warns():
    df = pd.DataFrame({"a": np.arange(30.0), "__atipico": np.arange(30)})
    roles = resolve_column_roles(df, make_settings(columns={"numeric": ["a", "__atipico"]}))
    assert role_of(roles, "__atipico") == NUMERIC          # la declaración del usuario gana
    assert "AUXILIARY_COLUMN_IN_USE" in codes(roles)


# ------------------------------------------- prioridad: settings > tipos > inferencia
def test_settings_override_type_detection_with_warning(clean_df, settings_for_clean_df):
    roles = resolve_column_roles(clean_df, settings_for_clean_df, {"edad": "categorical"})
    assert role_of(roles, "edad") == NUMERIC
    assert "ROLE_SETTINGS_VS_DETECTION" in codes(roles)


def test_type_detection_used_when_not_declared(clean_df):
    settings = make_settings(columns={"id_columns": ["id"]})
    hints = {"edad": "numeric", "ingreso": "numeric", "ciudad": "categorical", "plan": "categorical",
             "nivel": "categorical", "alta": "date"}
    roles = resolve_column_roles(clean_df, settings, hints)
    assert role_of(roles, "edad") == NUMERIC
    assert roles.table.set_index("column").loc["edad", "source"] == "type_detection"
    assert roles.dates == ["alta"]


def test_type_detection_ordinal_without_order_is_nominal(clean_df):
    settings = make_settings(columns={"id_columns": ["id"]})
    roles = resolve_column_roles(clean_df, settings, {"nivel": "ordinal"})
    assert role_of(roles, "nivel") == CATEGORICAL and "ORDINAL_WITHOUT_ORDER" in codes(roles)


def test_type_detection_agreeing_with_settings_is_silent(clean_df, settings_for_clean_df):
    roles = resolve_column_roles(clean_df, settings_for_clean_df, {"edad": "numeric", "nivel": "ordinal"})
    assert "ROLE_SETTINGS_VS_DETECTION" not in codes(roles)


# ---------------------------------------------------------- inferencia
def infer(series: pd.Series, **cols) -> tuple[str, set]:
    roles = resolve_column_roles(pd.DataFrame({"x": series}), make_settings(**cols))
    return role_of(roles, "x"), codes(roles)


def test_inference_float_is_numeric():
    assert infer(pd.Series(np.linspace(0, 1, 50)))[0] == NUMERIC


def test_inference_int_with_many_values_is_numeric():
    assert infer(pd.Series(np.arange(100) % 40))[0] == NUMERIC


def test_inference_int_with_few_values_is_ambiguous():
    role, found = infer(pd.Series([1, 2, 3, 4, 5] * 10))
    assert role == UNRESOLVED and "UNRESOLVED_ROLE" in found


def test_inference_unique_int_looks_like_identifier_and_is_ambiguous():
    assert infer(pd.Series(np.arange(100)))[0] == UNRESOLVED


def test_inference_numeric_text_is_ambiguous_not_converted():
    role, found = infer(pd.Series([str(i) for i in range(200)] * 2))
    assert role == UNRESOLVED and "UNRESOLVED_ROLE" in found


def test_inference_low_cardinality_text_is_categorical():
    assert infer(pd.Series(["a", "b", "c"] * 20))[0] == CATEGORICAL


def test_inference_high_cardinality_text_is_ambiguous():
    assert infer(pd.Series([f"nombre_{i}" for i in range(100)]))[0] == UNRESOLVED


def test_inference_bool_is_categorical():
    assert infer(pd.Series([True, False] * 20))[0] == CATEGORICAL


def test_inference_datetime_and_date_text_are_dates():
    assert infer(pd.Series(pd.date_range("2024-01-01", periods=30)))[0] == DATE
    assert infer(pd.Series(pd.date_range("2024-01-01", periods=30).strftime("%Y-%m-%d")))[0] == DATE
    assert infer(pd.Series(pd.date_range("2024-01-01", periods=30).strftime("%d/%m/%Y")))[0] == DATE


def test_inference_all_null_is_unresolved():
    assert infer(pd.Series([np.nan] * 30))[0] == UNRESOLVED


def test_inference_category_dtype_is_categorical():
    assert infer(pd.Series(["a", "b"] * 20, dtype="category"))[0] == CATEGORICAL


# --------------------------------------------------- política de no resueltas
def test_unresolved_stops_by_default():
    roles = resolve_column_roles(pd.DataFrame({"x": [1, 2, 3] * 20}), make_settings())
    issue = next(i for i in roles.issues if i.code == "UNRESOLVED_ROLE")
    assert issue.severity == "ERROR" and issue.requires_user_decision


def test_unresolved_can_be_excluded_with_warning():
    roles = resolve_column_roles(pd.DataFrame({"x": [1, 2, 3] * 20}),
                                 make_settings(columns={"on_unresolved": "exclude"}))
    issue = next(i for i in roles.issues if i.code == "UNRESOLVED_ROLE")
    assert issue.severity == "WARNING" and role_of(roles, "x") == EXCLUDED
    assert roles.modeling_columns == []


# ------------------------------------------------------------- id frame
def test_build_id_frame_with_composite_ids():
    df = pd.DataFrame({"r": ["a", "a", "b"], "c": [1, 2, 1], "x": [0.1, 0.2, 0.3]})
    roles = resolve_column_roles(df, make_settings(columns={"id_columns": ["r", "c"], "numeric": ["x"]}))
    ids = build_id_frame(df, roles)
    assert list(ids.columns) == ["r", "c"] and len(ids) == 3
    assert roles.table.set_index("column").loc["r", "role"] == ID


def test_build_id_frame_without_ids_uses_internal_index():
    df = pd.DataFrame({"x": np.linspace(0, 1, 30)})
    roles = resolve_column_roles(df, make_settings(columns={"numeric": ["x"]}))
    ids = build_id_frame(df, roles)
    assert list(ids.columns) == [INTERNAL_ROW_ID]
    assert ids[INTERNAL_ROW_ID].tolist() == list(range(30))

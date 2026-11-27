"""Pruebas de la validación de la entrada y de la compatibilidad algoritmo-datos."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.preparation.column_roles import resolve_column_roles
from src.validation import validate_model_input as vmi
from src.validation.report import ValidationReport
from src.validation.validate_model_input import validate_model_input
from tests.conftest import make_settings


def validate(df, settings, hints=None, extra=()):
    roles = resolve_column_roles(df, settings, hints)
    return validate_model_input(df, roles, settings, extra)


def issues_with(report: ValidationReport, code: str):
    return [i for i in report.issues if i.code == code]


@pytest.fixture
def all_algorithms_available(monkeypatch):
    """Simula que kmodes / umap están instalados (para probar sus reglas)."""
    monkeypatch.setattr(vmi, "check_availability", lambda spec: (True, ""))
    monkeypatch.setattr(vmi, "valid_parameter_names", lambda spec: None)


def enable(**algorithms) -> dict:
    """enable(clustering={'kmeans': {'n_clusters': 3}}) -> dict con enabled: True."""
    out = {}
    for family, algs in algorithms.items():
        out[family] = {name: {"enabled": True, "params": params} for name, params in algs.items()}
    return out


# ------------------------------------------------------------- caso feliz
def test_clean_dataset_has_no_errors_or_warnings(clean_df, settings_for_clean_df):
    report = validate(clean_df, settings_for_clean_df)
    assert not report.has_errors
    assert report.warnings == []
    assert report.summary["filas"] == 40
    assert report.summary["columnas_para_modelar"] == 5


def test_validation_never_modifies_the_dataframe(clean_df, settings_for_clean_df):
    clean_df.loc[3, "edad"] = np.nan
    before = clean_df.copy(deep=True)
    validate(clean_df, settings_for_clean_df)
    pd.testing.assert_frame_equal(clean_df, before)


# ---------------------------------------------------------------- tamaño
def test_too_few_rows(clean_df, settings_for_clean_df):
    settings_for_clean_df["validation"]["min_rows"] = 100
    assert "TOO_FEW_ROWS" in validate(clean_df, settings_for_clean_df).codes("ERROR")


def test_no_modeling_columns():
    df = pd.DataFrame({"id": [str(i) for i in range(30)]})
    report = validate(df, make_settings(columns={"id_columns": ["id"]}))
    assert "NO_MODELING_COLUMNS" in report.codes("ERROR")


# ----------------------------------------------------------- identificadores
def test_no_id_column_warns(clean_df, settings_for_clean_df):
    settings_for_clean_df["columns"]["id_columns"] = []
    clean_df = clean_df.drop(columns="id")
    report = validate(clean_df, settings_for_clean_df)
    assert "NO_ID_COLUMN" in report.codes("WARNING")


def test_id_with_nulls_is_error(clean_df, settings_for_clean_df):
    clean_df.loc[0, "id"] = None
    assert "ID_HAS_NULLS" in validate(clean_df, settings_for_clean_df).codes("ERROR")


def test_duplicate_ids_are_error_by_default_and_warning_if_allowed(clean_df, settings_for_clean_df):
    clean_df.loc[1, "id"] = clean_df.loc[0, "id"]
    assert "ID_NOT_UNIQUE" in validate(clean_df, settings_for_clean_df).codes("ERROR")
    settings_for_clean_df["validation"]["require_unique_id"] = False
    report = validate(clean_df, settings_for_clean_df)
    assert "ID_NOT_UNIQUE" in report.codes("WARNING") and not report.has_errors


def test_composite_id_uniqueness(clean_df, settings_for_clean_df):
    settings_for_clean_df["columns"]["id_columns"] = ["ciudad", "plan"]
    settings_for_clean_df["columns"]["categorical"] = []   # un rol por columna
    clean_df = clean_df.drop(columns="id")
    assert "ID_NOT_UNIQUE" in validate(clean_df, settings_for_clean_df).codes("ERROR")


# ------------------------------------------------------- NaN / inf / texto
def test_nan_in_numeric_and_categorical_columns(clean_df, settings_for_clean_df):
    clean_df.loc[[0, 1], "edad"] = np.nan
    clean_df.loc[2, "ciudad"] = None
    report = validate(clean_df, settings_for_clean_df)
    nan = {i.column: i for i in issues_with(report, "NAN_IN_COLUMN")}
    assert set(nan) == {"edad", "ciudad"}
    assert "2 valor(es)" in nan["edad"].message and "preproc_template" in nan["edad"].recommendation


def test_nan_in_unused_columns_is_not_reported(clean_df, settings_for_clean_df):
    clean_df["es_duplicado"] = clean_df["es_duplicado"].astype(object)
    clean_df.loc[0, "alta"] = None
    clean_df.loc[0, "es_duplicado"] = None
    assert not validate(clean_df, settings_for_clean_df).has_errors


def test_infinite_values(clean_df, settings_for_clean_df):
    clean_df.loc[0, "ingreso"] = np.inf
    clean_df.loc[1, "ingreso"] = -np.inf
    issue = issues_with(validate(clean_df, settings_for_clean_df), "INF_IN_COLUMN")[0]
    assert issue.column == "ingreso" and "2 valor(es)" in issue.message


def test_text_inside_numeric_column(clean_df, settings_for_clean_df):
    clean_df["ingreso"] = clean_df["ingreso"].astype(object)
    clean_df.loc[0, "ingreso"] = "mil quinientos"
    issue = issues_with(validate(clean_df, settings_for_clean_df), "TEXT_IN_NUMERIC")[0]
    assert issue.severity == "ERROR" and "1 valor(es) no son números" in issue.message


def test_numeric_stored_as_text_is_not_converted(clean_df, settings_for_clean_df):
    clean_df["ingreso"] = clean_df["ingreso"].astype(str)
    report = validate(clean_df, settings_for_clean_df)
    assert "TEXT_IN_NUMERIC" in report.codes("ERROR")
    assert clean_df["ingreso"].dtype != float          # la plantilla no lo convirtió


# ------------------------------------------------------------ ordinales
def test_ordinal_values_not_in_declared_order(clean_df, settings_for_clean_df):
    settings_for_clean_df["preparation"]["ordinal_orders"]["nivel"] = ["bajo", "alto"]
    issue = issues_with(validate(clean_df, settings_for_clean_df), "ORDINAL_VALUES_NOT_IN_ORDER")[0]
    assert issue.severity == "ERROR" and issue.column == "nivel"


def test_ordinal_order_with_duplicates(clean_df, settings_for_clean_df):
    settings_for_clean_df["preparation"]["ordinal_orders"]["nivel"] = ["bajo", "medio", "medio", "alto"]
    assert "ORDINAL_ORDER_DUPLICATES" in validate(clean_df, settings_for_clean_df).codes("ERROR")


def test_ordinal_declared_categories_missing_in_data_is_info(clean_df, settings_for_clean_df):
    settings_for_clean_df["preparation"]["ordinal_orders"]["nivel"] = ["bajo", "medio", "alto", "extra"]
    report = validate(clean_df, settings_for_clean_df)
    assert "ORDINAL_CATEGORIES_NOT_OBSERVED" in report.codes("INFO") and not report.has_errors


def test_ordinal_numeric_order_matches_numeric_data():
    df = pd.DataFrame({"escala": [1, 2, 3, 1, 2, 3] * 5, "x": np.linspace(0, 1, 30)})
    settings = make_settings(columns={"numeric": ["x"]},
                             preparation={"ordinal_orders": {"escala": [1, 2, 3]}})
    assert not validate(df, settings).has_errors


# ------------------------------------------ constantes / duplicadas / cardinalidad
def test_constant_column_warns_and_is_not_removed(clean_df, settings_for_clean_df):
    clean_df["pais"] = "Bolivia"
    settings_for_clean_df["columns"]["categorical"].append("pais")
    report = validate(clean_df, settings_for_clean_df)
    issue = issues_with(report, "CONSTANT_COLUMN")[0]
    assert issue.severity == "WARNING" and issue.column == "pais" and "columns.excluded" in issue.recommendation
    assert "pais" in clean_df.columns


def test_all_nan_numeric_column_is_reported_as_nan_and_constant(clean_df, settings_for_clean_df):
    clean_df["vacia"] = np.nan
    settings_for_clean_df["columns"]["numeric"].append("vacia")
    report = validate(clean_df, settings_for_clean_df)
    assert {"NAN_IN_COLUMN", "CONSTANT_COLUMN"} <= report.codes()


def test_duplicate_columns_detected(clean_df, settings_for_clean_df):
    clean_df["edad_copia"] = clean_df["edad"]
    settings_for_clean_df["columns"]["numeric"].append("edad_copia")
    issue = issues_with(validate(clean_df, settings_for_clean_df), "DUPLICATE_COLUMN")[0]
    assert issue.column == "edad_copia" and "'edad'" in issue.message


def test_similar_but_different_columns_are_not_flagged(clean_df, settings_for_clean_df):
    clean_df["edad2"] = clean_df["edad"] + 1e-6
    settings_for_clean_df["columns"]["numeric"].append("edad2")
    assert not issues_with(validate(clean_df, settings_for_clean_df), "DUPLICATE_COLUMN")


def test_high_cardinality_requires_user_decision_and_no_automatic_grouping(settings_for_clean_df):
    n = 200
    df = pd.DataFrame({"id": [str(i) for i in range(n)], "x": np.linspace(0, 1, n),
                       "codigo": [f"cat{i % 50}" for i in range(n)]})
    settings = make_settings(columns={"id_columns": ["id"], "numeric": ["x"], "categorical": ["codigo"]})
    before = df.copy(deep=True)
    issue = issues_with(validate(df, settings), "HIGH_CARDINALITY")[0]
    assert issue.requires_user_decision and "50 categorías" in issue.message and "NO agrupa" in issue.recommendation
    pd.testing.assert_frame_equal(df, before)


def test_cardinality_threshold_is_configurable(clean_df, settings_for_clean_df):
    settings_for_clean_df["preparation"]["defaults"]["max_onehot_categories"] = 2
    assert "HIGH_CARDINALITY" in validate(clean_df, settings_for_clean_df).codes("WARNING")  # ciudad: 3


# ------------------------------------------------------ memoria densa / dispersa
def test_dense_matrix_too_large_when_not_sparse(clean_df, settings_for_clean_df):
    settings_for_clean_df["validation"]["max_dense_matrix_gb"] = 1e-9
    settings_for_clean_df["preparation"]["defaults"]["sparse_output"] = False
    report = validate(clean_df, settings_for_clean_df)
    assert "DENSE_MATRIX_TOO_LARGE" in report.codes("WARNING")


def test_dense_matrix_large_but_sparse_is_info(clean_df, settings_for_clean_df):
    settings_for_clean_df["validation"]["max_dense_matrix_gb"] = 1e-9
    report = validate(clean_df, settings_for_clean_df)
    assert "DENSE_MATRIX_LARGE" in report.codes("INFO") and not report.warnings


def test_estimated_columns_if_onehot(clean_df, settings_for_clean_df):
    # 2 numéricas + 1 ordinal + (3 ciudades + 2 planes) = 8
    assert validate(clean_df, settings_for_clean_df).summary["columnas_estimadas_si_onehot"] == 8


# ------------------------------------------------- compatibilidad con algoritmos
def test_disabled_algorithms_are_not_checked(clean_df, settings_for_clean_df):
    assert validate(clean_df, settings_for_clean_df).algorithm_status == {}


def test_unavailable_optional_library_disables_only_that_algorithm(clean_df, settings_for_clean_df, monkeypatch):
    real = vmi.check_availability
    monkeypatch.setattr(vmi, "check_availability",
                        lambda spec: (False, "Falta 'kmodes'") if spec.name == "kprototypes" else real(spec))
    settings_for_clean_df.update(enable(clustering={"kmeans": {}, "kprototypes": {}}))
    report = validate(clean_df, settings_for_clean_df)
    assert report.algorithm_status["kprototypes"]["status"] == "desactivado"
    assert report.algorithm_status["kmeans"]["status"] == "compatible"
    assert "ALGORITHM_UNAVAILABLE" in report.codes("WARNING") and not report.has_errors


def test_unknown_parameter_blocks_only_that_algorithm(clean_df, settings_for_clean_df):
    settings_for_clean_df.update(enable(
        clustering={"kmeans": {"n_clusterz": 3}, "dbscan": {"eps": 0.5}}))
    report = validate(clean_df, settings_for_clean_df)
    assert report.algorithm_status["kmeans"]["status"] == "bloqueado"
    assert report.algorithm_status["dbscan"]["status"] == "compatible"
    assert "n_clusterz" in issues_with(report, "UNKNOWN_PARAMETER")[0].message


def test_kprototypes_needs_numeric_and_categorical(all_algorithms_available, settings_for_clean_df):
    df = pd.DataFrame({"id": [str(i) for i in range(30)], "x": np.linspace(0, 1, 30)})
    settings = make_settings(columns={"id_columns": ["id"], "numeric": ["x"]},
                             **enable(clustering={"kprototypes": {}}))
    assert "INSUFFICIENT_CATEGORICAL_COLUMNS" in validate(df, settings).codes("ERROR")


def test_kmodes_ignores_numeric_columns_with_warning(all_algorithms_available, clean_df, settings_for_clean_df):
    settings_for_clean_df.update(enable(clustering={"kmodes": {}}))
    assert "NUMERIC_COLUMNS_IGNORED" in validate(clean_df, settings_for_clean_df).codes("WARNING")


def test_gmm_without_numeric_columns_is_error(clean_df, settings_for_clean_df):
    settings_for_clean_df["columns"]["numeric"] = []
    clean_df = clean_df.drop(columns=["edad", "ingreso"])
    settings_for_clean_df.update(enable(clustering={"gaussian_mixture": {"n_components": 2}}))
    assert "INSUFFICIENT_NUMERIC_COLUMNS" in validate(clean_df, settings_for_clean_df).codes("ERROR")


def test_gmm_with_predominant_categoricals_suggests_kprototypes(clean_df, settings_for_clean_df):
    settings_for_clean_df.update(enable(clustering={"gaussian_mixture": {"n_components": 2}}))
    issue = issues_with(validate(clean_df, settings_for_clean_df), "CATEGORICAL_PREDOMINATE")[0]
    assert "K-Prototypes" in issue.recommendation


def test_kmeans_with_many_categoricals_warns_about_onehot(clean_df, settings_for_clean_df):
    settings_for_clean_df.update(enable(clustering={"kmeans": {"n_clusters": 3}}))
    assert "ONEHOT_MAY_DOMINATE_DISTANCES" in validate(clean_df, settings_for_clean_df).codes("WARNING")


def test_distance_matrix_memory_check_blocks_algorithm(all_algorithms_available, clean_df, settings_for_clean_df):
    settings_for_clean_df["validation"]["max_distance_matrix_gb"] = 1e-9
    settings_for_clean_df.update(enable(clustering={"hierarchical": {}, "kmeans": {}}))
    report = validate(clean_df, settings_for_clean_df)
    assert report.algorithm_status["hierarchical"]["status"] == "bloqueado"
    assert report.algorithm_status["kmeans"]["status"] == "compatible"   # no construye matriz n x n


def test_row_limit_blocks_slow_algorithm_but_not_others(all_algorithms_available, clean_df, settings_for_clean_df):
    settings_for_clean_df["validation"]["max_rows_by_algorithm"] = {"kprototypes": len(clean_df) - 1}
    settings_for_clean_df.update(enable(clustering={"kprototypes": {}, "kmeans": {}}))
    report = validate(clean_df, settings_for_clean_df)
    assert report.algorithm_status["kprototypes"]["status"] == "bloqueado"
    assert "TOO_MANY_ROWS_FOR_ALGORITHM" in report.codes("ERROR")
    assert report.algorithm_status["kmeans"]["status"] == "compatible"


def test_row_limit_equal_to_rows_is_allowed(all_algorithms_available, clean_df, settings_for_clean_df):
    settings_for_clean_df["validation"]["max_rows_by_algorithm"] = {"kprototypes": len(clean_df)}
    settings_for_clean_df.update(enable(clustering={"kprototypes": {}}))
    assert "TOO_MANY_ROWS_FOR_ALGORITHM" not in validate(clean_df, settings_for_clean_df).codes("ERROR")


def test_nmf_negative_values_are_reported_not_corrected(clean_df, settings_for_clean_df):
    clean_df.loc[0, "ingreso"] = -5.0
    settings_for_clean_df.update(enable(dimensionality_reduction={"nmf": {"n_components": 2}}))
    report = validate(clean_df, settings_for_clean_df)
    assert "NMF_NEGATIVE_VALUES" in report.codes("WARNING")
    assert clean_df.loc[0, "ingreso"] == -5.0


def test_parameters_depending_on_row_count(clean_df, settings_for_clean_df):
    settings_for_clean_df.update(enable(
        clustering={"kmeans": {"n_clusters": 500}},
        dimensionality_reduction={"tsne": {"perplexity": 50.0}},
        anomaly_detection={"local_outlier_factor": {"n_neighbors": 100}}))
    report = validate(clean_df, settings_for_clean_df)
    assert {"PARAM_EXCEEDS_ROWS", "TSNE_PERPLEXITY_TOO_HIGH"} <= report.codes("ERROR")
    assert "LOF_NEIGHBORS_TOO_HIGH" in report.codes("WARNING")


def test_global_data_errors_block_every_enabled_algorithm(clean_df, settings_for_clean_df):
    clean_df.loc[0, "edad"] = np.nan
    settings_for_clean_df.update(enable(clustering={"kmeans": {}}, anomaly_detection={"isolation_forest": {}}))
    status = validate(clean_df, settings_for_clean_df).algorithm_status
    assert {s["status"] for s in status.values()} == {"bloqueado"}
    assert "NAN_IN_COLUMN" in status["kmeans"]["reason"]


# ---------------------------------------------------------------- privacidad
def test_reports_never_contain_record_values(settings_for_clean_df):
    """Ningún mensaje, CSV ni Markdown debe contener valores de los registros."""
    n = 60
    sentinel_cat, sentinel_text, sentinel_id = "VALOR_SENSIBLE_ABC", "TEXTO_SENSIBLE_XYZ", "ID_SECRETO_"
    df = pd.DataFrame({
        "id": [f"{sentinel_id}{i}" for i in range(n)],
        "ingreso": pd.Series([sentinel_text if i == 0 else float(i) for i in range(n)], dtype=object),
        "ciudad": [sentinel_cat if i % 2 else "otra" for i in range(n)],
        "nivel": ["bajo", "medio", "alto", "PERSONA_FUERA_DE_ORDEN"] * 15,
        "edad": [np.nan if i == 3 else 20.0 + i for i in range(n)],
    })
    df.loc[1, "id"] = df.loc[0, "id"]
    settings = make_settings(
        columns={"id_columns": ["id"], "numeric": ["ingreso", "edad"], "categorical": ["ciudad"],
                 "ordinal": ["nivel"]},
        preparation={"ordinal_orders": {"nivel": ["bajo", "medio", "alto"]}, "defaults": {"max_onehot_categories": 1}},
        **enable(clustering={"kmeans": {}}))
    report = validate(df, settings)
    assert report.has_errors
    everything = report.to_markdown() + report.to_dataframe().to_csv() + str(report.summary) \
        + str(report.algorithm_status)
    for secret in (sentinel_cat, sentinel_text, sentinel_id, "PERSONA_FUERA_DE_ORDEN"):
        assert secret not in everything


def test_report_markdown_and_dataframe_render(clean_df, settings_for_clean_df):
    clean_df.loc[0, "edad"] = np.nan
    report = validate(clean_df, settings_for_clean_df)
    md = report.to_markdown()
    assert "NAN_IN_COLUMN" in md and "Errores" in md
    df = report.to_dataframe()
    assert list(df["severity"])[0] == "ERROR"          # errores primero
    assert ValidationReport().to_dataframe().empty

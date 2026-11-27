"""Pruebas del preparador de matrices (Pipeline + ColumnTransformer)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import scipy.sparse as sp

from src.preparation.build_pipeline import MatrixPreparer, make_preparer, select_columns
from src.preparation.errors import PreparationError
from src.preparation.preparation_profiles import resolve_profile
from src.utils.settings import deep_merge
from tests.conftest import make_settings, roles_for


# ------------------------------------------------------------------- ayudas
def build(algorithm, df, settings, **prep):
    """Crea el preparador con cambios opcionales en `preparation`."""
    if prep:
        settings = deep_merge(settings, {"preparation": prep})
    roles = roles_for(df, settings)
    return make_preparer(algorithm, roles, settings)


def dense(X):
    return X.toarray() if sp.issparse(X) else np.asarray(X)


# ------------------------------------------------------------------ forma
def test_kmeans_output_shape_and_names(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    X = prep.fit_transform(clean_df)
    # 2 numéricas + 1 ordinal (rango) + ciudad (3) + plan (2) = 8 columnas
    assert X.shape == (len(clean_df), 8)
    names = prep.get_feature_names_out()
    assert names[:2] == ["edad", "ingreso"] and "nivel" in names
    assert any(n.startswith("ciudad_") for n in names)


def test_every_output_column_maps_to_an_original_column(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    assert len(prep.feature_sources_) == len(prep.feature_names_)
    assert set(prep.feature_sources_) == {"edad", "ingreso", "nivel", "ciudad", "plan"}
    assert prep.trace["features_per_column"]["ciudad"] == 3


def test_id_date_and_auxiliary_columns_never_enter_the_matrix(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    used = set(prep.selection.used)
    assert used.isdisjoint({"id", "alta", "es_duplicado"})


# ------------------------------------------------------- sin fuga de información
def test_scaler_learns_only_from_training_data(clean_df, settings_for_clean_df):
    train, new = clean_df.iloc[:30], clean_df.iloc[30:]
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(train)
    scaler = prep.pipeline_.named_steps["columns"].named_transformers_["numeric"].named_steps["scale"]
    np.testing.assert_allclose(scaler.mean_, train[["edad", "ingreso"]].mean().to_numpy())
    prep.transform(new)  # transformar no vuelve a aprender
    np.testing.assert_allclose(scaler.mean_, train[["edad", "ingreso"]].mean().to_numpy())


def test_transform_uses_training_statistics(clean_df, settings_for_clean_df):
    train, new = clean_df.iloc[:30], clean_df.iloc[30:]
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(train)
    expected = (new["edad"].to_numpy() - train["edad"].mean()) / train["edad"].std(ddof=0)
    np.testing.assert_allclose(dense(prep.transform(new))[:, 0], expected)


def test_dataframe_is_not_modified(clean_df, settings_for_clean_df):
    before = clean_df.copy(deep=True)
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit_transform(clean_df)
    pd.testing.assert_frame_equal(clean_df, before)


def test_transform_before_fit_fails(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    with pytest.raises(PreparationError, match="aún no se ajustó"):
        prep.transform(clean_df)


# ------------------------------------------------------------- escalado
@pytest.mark.parametrize("scaling, check", [
    ("standard", lambda col: abs(col.mean()) < 1e-9 and abs(col.std(ddof=0) - 1) < 1e-9),
    ("minmax", lambda col: abs(col.min()) < 1e-12 and abs(col.max() - 1) < 1e-12),
    ("robust", lambda col: abs(np.median(col)) < 1e-9),
])
def test_scaling_profiles(clean_df, settings_for_clean_df, scaling, check):
    prep = build("kmeans", clean_df, settings_for_clean_df, algorithms={"kmeans": {"numeric_scaling": scaling}})
    X = dense(prep.fit_transform(clean_df))
    assert check(X[:, 0]) and check(X[:, 1])


def test_scaling_none_keeps_original_values(clean_df, settings_for_clean_df):
    prep = build("isolation_forest", clean_df, settings_for_clean_df)
    X = dense(prep.fit_transform(clean_df))
    np.testing.assert_allclose(X[:, 0], clean_df["edad"].to_numpy())


# --------------------------------------------------------- dispersa vs densa
def test_onehot_output_is_sparse_when_algorithm_supports_it(clean_df, settings_for_clean_df):
    X = build("kmeans", clean_df, settings_for_clean_df).fit_transform(clean_df)
    assert sp.issparse(X)


@pytest.mark.parametrize("algorithm", ["hierarchical", "gaussian_mixture", "elliptic_envelope"])
def test_dense_only_algorithms_get_dense_arrays(clean_df, settings_for_clean_df, algorithm):
    s = settings_for_clean_df
    prep = build(algorithm, clean_df, s, algorithms={algorithm: {"include_categorical": True}})
    assert isinstance(prep.fit_transform(clean_df), np.ndarray)


def test_sparse_output_false_forces_dense(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df, defaults={"sparse_output": False})
    assert isinstance(prep.fit_transform(clean_df), np.ndarray)


def test_dense_and_sparse_matrices_have_the_same_values(clean_df, settings_for_clean_df):
    sparse_x = build("kmeans", clean_df, settings_for_clean_df).fit_transform(clean_df)
    dense_x = build("kmeans", clean_df, settings_for_clean_df, defaults={"sparse_output": False}).fit_transform(clean_df)
    np.testing.assert_allclose(sparse_x.toarray(), dense_x)


def test_dense_memory_limit_stops_before_densifying(clean_df, settings_for_clean_df):
    s = make_settings(**{**settings_for_clean_df, "validation": {"min_rows": 10, "max_dense_matrix_gb": 1e-9}})
    prep = build("hierarchical", clean_df, s, algorithms={"hierarchical": {"include_categorical": True}})
    with pytest.raises(PreparationError, match="GB"):
        prep.fit(clean_df)


# ------------------------------------------------------------- ordinales
def test_ordinal_rank_follows_declared_order(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df,
                 algorithms={"kmeans": {"numeric_scaling": "none"}})
    X = dense(prep.fit_transform(clean_df))
    j = prep.get_feature_names_out().index("nivel")
    expected = clean_df["nivel"].map({"bajo": 0, "medio": 1, "alto": 2}).to_numpy()
    np.testing.assert_allclose(X[:, j], expected)


def test_ordinal_onehot_treatment_creates_columns(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df, algorithms={"kmeans": {"ordinal_treatment": "onehot"}})
    prep.fit(clean_df)
    assert sum(n.startswith("nivel_") for n in prep.get_feature_names_out()) == 3
    assert prep.trace["encoding"]["ordinal"] == "onehot"


def test_rank_treatment_adds_equal_spacing_warning(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    assert any("igualmente espaciados" in w for w in prep.trace["warnings"])


def test_undeclared_ordinal_order_is_treated_as_nominal(clean_df, settings_for_clean_df):
    s = make_settings(**{**settings_for_clean_df, "preparation": {}})
    roles = roles_for(clean_df, s)
    # Sin orden declarado, la columna 'nivel' no se considera ordinal (decisión de la Fase 1).
    assert "nivel" not in roles.ordinal


# ------------------------------------------------------------------ pesos
def test_weight_multiplies_the_scaled_column(clean_df, settings_for_clean_df):
    base = build("kmeans", clean_df, settings_for_clean_df)
    weighted = build("kmeans", clean_df, settings_for_clean_df, weights={"edad": 3.0})
    xb, xw = dense(base.fit_transform(clean_df)), dense(weighted.fit_transform(clean_df))
    jb = base.get_feature_names_out().index("edad")
    jw = weighted.get_feature_names_out().index("edad")
    np.testing.assert_allclose(xw[:, jw], 3.0 * xb[:, jb])


def test_weight_on_onehot_column_scales_all_its_columns(clean_df, settings_for_clean_df):
    base = build("kmeans", clean_df, settings_for_clean_df)
    weighted = build("kmeans", clean_df, settings_for_clean_df, weights={"ciudad": 2.0})
    xb, xw = dense(base.fit_transform(clean_df)), dense(weighted.fit_transform(clean_df))
    cols = [i for i, n in enumerate(base.get_feature_names_out()) if n.startswith("ciudad_")]
    colsw = [i for i, n in enumerate(weighted.get_feature_names_out()) if n.startswith("ciudad_")]
    np.testing.assert_allclose(xw[:, colsw], 2.0 * xb[:, cols])


def test_weight_for_missing_column_is_rejected(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df, weights={"no_existe": 2.0})
    with pytest.raises(PreparationError, match="inexistentes"):
        prep.fit(clean_df)


def test_weight_for_unused_column_is_reported_not_applied(clean_df, settings_for_clean_df):
    prep = build("pca", clean_df, settings_for_clean_df, weights={"ciudad": 2.0})
    prep.fit(clean_df)
    assert any("Pesos ignorados" in w for w in prep.trace["warnings"])


# ---------------------------------------------------------- handle_unknown
def test_unknown_category_ignore_gives_zero_row_block(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    new = clean_df.iloc[:2].copy()
    new["ciudad"] = "Cobija"
    X = dense(prep.transform(new))
    cols = [i for i, n in enumerate(prep.get_feature_names_out()) if n.startswith("ciudad_")]
    assert X[:, cols].sum() == 0


def test_unknown_category_error_policy_message_has_no_values(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df, defaults={"handle_unknown": "error"})
    prep.fit(clean_df)
    new = clean_df.iloc[:2].copy()
    new["ciudad"] = "CIUDAD_SECRETA"
    with pytest.raises(PreparationError) as exc:
        prep.transform(new)
    assert "CIUDAD_SECRETA" not in str(exc.value) and "CIUDAD_SECRETA" not in repr(exc.value.__cause__)
    assert exc.value.__suppress_context__


# ----------------------------------------------------------- entradas inválidas
def test_nan_in_used_column_stops_without_imputing(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df.loc[3, "edad"] = np.nan
    with pytest.raises(PreparationError, match="faltante"):
        build("kmeans", clean_df, settings_for_clean_df).fit(df)


def test_inf_in_numeric_column_stops(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df.loc[3, "ingreso"] = np.inf
    with pytest.raises(PreparationError, match="infinitos"):
        build("kmeans", clean_df, settings_for_clean_df).fit(df)


def test_text_in_numeric_column_is_not_converted(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df["edad"] = df["edad"].astype(str)
    with pytest.raises(PreparationError, match="no convierte texto"):
        build("kmeans", clean_df, settings_for_clean_df).fit(df)


def test_nan_in_unused_column_is_ignored(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df["alta"] = df["alta"].astype(object)
    df.loc[2, "alta"] = None            # columna de fecha: el algoritmo no la usa
    build("kmeans", clean_df, settings_for_clean_df).fit(df)


def test_missing_column_at_transform_is_detected(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    with pytest.raises(PreparationError, match="Faltan columnas"):
        prep.transform(clean_df.drop(columns=["edad"]))


def test_numeric_column_turned_text_at_transform_is_detected(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    bad = clean_df.copy()
    bad["edad"] = bad["edad"].astype(str)
    with pytest.raises(PreparationError, match="era numérica"):
        prep.transform(bad)


def test_unmapped_ordinal_value_is_not_invented(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    bad = clean_df.copy()
    bad["nivel"] = "MUY_ALTO_SECRETO"
    with pytest.raises(PreparationError) as exc:
        prep.transform(bad)
    assert "MUY_ALTO_SECRETO" not in str(exc.value)


def test_onehot_cardinality_limit_applies_in_fit(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df, defaults={"max_onehot_categories": 2})
    with pytest.raises(PreparationError, match="demasiadas columnas"):
        prep.fit(clean_df)


# --------------------------------------------------- selección de columnas
def test_numeric_only_profile_excludes_other_roles_with_reason(clean_df, settings_for_clean_df):
    roles = roles_for(clean_df, settings_for_clean_df)
    sel = select_columns(resolve_profile("pca", settings_for_clean_df), roles)
    assert sel.numeric == ["edad", "ingreso"] and not sel.nominal and not sel.ordinal
    excluded = {e["column"]: e for e in sel.excluded}
    assert set(excluded) == {"ciudad", "plan", "nivel"}
    assert "PCA" in excluded["ciudad"]["reason"]


def test_include_flags_can_enable_categoricals_for_pca(clean_df, settings_for_clean_df):
    prep = build("pca", clean_df, settings_for_clean_df, algorithms={"pca": {"include_categorical": True}})
    X = prep.fit_transform(clean_df)
    assert X.shape[1] == 2 + 3 + 2


def test_no_columns_left_raises(clean_df, settings_for_clean_df):
    roles = roles_for(clean_df, settings_for_clean_df)
    s = make_settings(**{**settings_for_clean_df,
                         "preparation": {"algorithms": {"pca": {"include_numeric": False}}}})
    with pytest.raises(PreparationError, match="ninguna columna"):
        select_columns(resolve_profile("pca", s), roles)


# -------------------------------------------------------------------- NMF
def test_nmf_non_negative_check(clean_df, settings_for_clean_df):
    s = settings_for_clean_df
    df = clean_df.copy()
    df["ingreso"] = df["ingreso"] - 3000        # introduce negativos
    prep = build("nmf", df, s)
    X = prep.fit_transform(df)
    with pytest.raises(PreparationError, match="no negativos"):
        prep.check_non_negative(X)


def test_nmf_minmax_override_makes_data_non_negative(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df["ingreso"] = df["ingreso"] - 3000
    prep = build("nmf", df, settings_for_clean_df, algorithms={"nmf": {"numeric_scaling": "minmax"}})
    prep.check_non_negative(prep.fit_transform(df))


# -------------------------------------------------------------- traza
def test_trace_documents_the_preparation(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    t = prep.trace
    assert t["algorithm"] == "kmeans" and t["scaling"] == "standard"
    assert t["n_original_columns"] == 5 and t["n_resulting_columns"] == 8
    assert t["output"] == "sparse" and t["n_rows_fit"] == len(clean_df)
    assert t["columns_excluded_for_algorithm"] == []


def test_trace_contains_no_record_values(clean_df, settings_for_clean_df):
    prep = build("kmeans", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    text = str(prep.trace)
    for value in ("La Paz", "Oruro", "Potosí", "00001"):
        assert value not in text.replace("ciudad_" + value, "")


def test_make_preparer_returns_matrix_preparer_for_matrix_profiles(clean_df, settings_for_clean_df):
    assert isinstance(build("dbscan", clean_df, settings_for_clean_df), MatrixPreparer)

"""Pruebas de la interpretación de representaciones reducidas."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.algorithms.dimensionality import get_dimensionality_class
from src.interpretation.dimensionality_profiles import (
    associate_dimensions, interpret_dimensionality, loadings_tables, render_interpretation_markdown)
from src.utils.settings import deep_merge
from tests.conftest import fit_reduction


@pytest.fixture
def dr_settings(blobs_settings):
    return deep_merge(blobs_settings, {"dimensionality_reduction": {
        "pca": {"enabled": True, "params": {"n_components": 2}},
        "truncated_svd": {"enabled": True, "params": {"n_components": 2}},
        "nmf": {"enabled": True, "params": {"n_components": 2}},
        "tsne": {"enabled": True, "params": {"n_components": 2, "perplexity": 20.0}}},
        "preparation": {"algorithms": {"nmf": {"numeric_scaling": "minmax"}}}})


def interpret(alg, df, settings):
    _, prepared, result = fit_reduction(alg, df, settings)
    return interpret_dimensionality(result, prepared, df, get_dimensionality_class(alg)), prepared, result


def test_pca_shares_sum_to_one_and_match_components(blobs_df, dr_settings):
    interp, prepared, result = interpret("pca", blobs_df, dr_settings)
    shares = interp.variable_share
    np.testing.assert_allclose(shares.groupby("component")["share"].sum(), 1.0)
    # PCA con numéricas: cada variable es una columna, así que su participación es el peso al cuadrado
    c1 = result.extra["components"][0]
    for name, w in zip(prepared.preparer.feature_names_, c1):
        got = shares[(shares.component == 1) & (shares.variable == name)]["share"].iloc[0]
        assert got == pytest.approx(w ** 2)
    assert set(shares.variable) == {"x1", "x2", "ingreso"}


def test_svd_with_onehot_aggregates_columns_by_original_variable(blobs_df, dr_settings):
    interp, prepared, _ = interpret("truncated_svd", blobs_df, dr_settings)
    shares = interp.variable_share
    assert {"color", "forma"} <= set(shares.variable)
    assert shares[shares.variable == "color"]["n_features"].iloc[0] > 1
    np.testing.assert_allclose(shares.groupby("component")["share"].sum(), 1.0)
    assert len(interp.loadings) == 2 * prepared.X.shape[1]


def test_nmf_shares_use_weights_not_squares():
    comps = np.array([[3.0, 1.0, 0.0], [0.0, 2.0, 2.0]])
    long, shares = loadings_tables(comps, ["a_1", "a_2", "b"], ["a", "a", "b"], nonnegative=True)
    s = shares[(shares.component == 1) & (shares.variable == "a")]["share"].iloc[0]
    assert s == pytest.approx(1.0)                        # (3+1)/4
    assert shares[(shares.component == 2) & (shares.variable == "b")]["share"].iloc[0] == pytest.approx(0.5)


def test_loadings_reject_mismatched_names():
    with pytest.raises(ValueError):
        loadings_tables(np.zeros((2, 3)), ["a", "b"], ["a", "b"], nonnegative=False)


def test_associations_are_correct_on_constructed_data():
    rng = np.random.default_rng(0)
    n = 300
    cat = rng.choice(["a", "b", "c"], n)
    num = rng.normal(size=n)
    df = pd.DataFrame({"num": num, "cat": cat, "const": 1.0})
    z = np.column_stack([2 * num + 0.01 * rng.normal(size=n),
                         np.select([cat == "a", cat == "b"], [0.0, 5.0], 10.0) + 0.01 * rng.normal(size=n)])
    assoc = associate_dimensions(df, z, ["num", "const"], ["cat"])
    get = lambda d, v: assoc[(assoc.dimension == d) & (assoc.variable == v)]["valor"].iloc[0]   # noqa: E731
    assert get(1, "num") > 0.99
    assert get(2, "cat") > 0.99 and get(1, "cat") < 0.05
    assert np.isnan(get(1, "const"))                      # constante: sin correlación definida, no se inventa


def test_tsne_has_no_loadings_but_has_exploratory_associations(blobs_df, dr_settings):
    interp, _, _ = interpret("tsne", blobs_df, dr_settings)
    assert interp.loadings is None and interp.variable_share is None
    assert not interp.associations.empty
    assert any("no es lineal" in n for n in interp.notes)


def test_markdown_contains_real_variables_and_reading_notes(blobs_df, dr_settings):
    interp, _, result = interpret("pca", blobs_df, dr_settings)
    text = render_interpretation_markdown(interp, "PCA", 3, result.extra["explained_variance_ratio"])
    assert "Componente 1" in text and "% de la varianza" in text
    assert "ingreso" in text or "x1" in text
    assert "signo" in text
    assert "R0000" not in text                            # nunca identificadores de filas

"""Pruebas de las métricas de evaluación de la reducción de dimensionalidad."""

from __future__ import annotations

import numpy as np
import pytest
from sklearn.manifold import trustworthiness

from src.evaluation.clustering_metrics import CALCULATED, NOT_APPLICABLE, NOT_CALCULATED
from src.evaluation.dimensionality_metrics import (
    METRIC_INFO, _continuity, _knn_preservation, evaluate_dimensionality, scree_diagnostic)
from src.algorithms.dimensionality import get_dimensionality_class
from src.utils.settings import deep_merge, validate_settings
from tests.conftest import fit_reduction


@pytest.fixture
def dr_settings(blobs_settings):
    return deep_merge(blobs_settings, {
        "dimensionality_reduction": {
            "pca": {"enabled": True, "params": {"n_components": 2}},
            "tsne": {"enabled": True, "params": {"n_components": 2, "perplexity": 20.0}},
            "nmf": {"enabled": True, "params": {"n_components": 2}},
            "truncated_svd": {"enabled": True, "params": {"n_components": 3}}},
        "preparation": {"algorithms": {"nmf": {"numeric_scaling": "minmax"}}}})


def evaluate(algorithm, df, settings, seed=42):
    algo, prepared, result = fit_reduction(algorithm, df, settings, seed=seed)
    return evaluate_dimensionality(result, prepared, get_dimensionality_class(algorithm), settings, seed), prepared, result


def status(ev, key, k=None):
    return next(r for r in ev.rows if r.key == key and (k is None or r.k == k))


# ------------------------------------------------------------------ varianza explicada y reconstrucción
def test_pca_r2_of_reconstruction_equals_cumulative_explained_variance(blobs_df, dr_settings):
    ev, _, result = evaluate("pca", blobs_df, dr_settings)
    np.testing.assert_allclose(ev.value("reconstruction_r2"), result.extra["explained_variance_ratio"].sum(), atol=1e-8)
    np.testing.assert_allclose(ev.value("explained_variance_ratio_total"), ev.component_rows[-1]["cumulative_ratio"])
    assert [r["component"] for r in ev.component_rows] == [1, 2]


def test_pca_reconstruction_error_matches_manual_computation(blobs_df, dr_settings):
    ev, prepared, result = evaluate("pca", blobs_df, dr_settings)
    back = get_dimensionality_class("pca").inverse_prepared(result.model, result.embedding)
    manual = np.sqrt(((np.asarray(prepared.X) - back) ** 2).mean())
    np.testing.assert_allclose(ev.value("reconstruction_rmse"), manual)


def test_threshold_note_lists_components_needed(blobs_df, dr_settings):
    ev, _, _ = evaluate("pca", blobs_df, dr_settings)
    note = status(ev, "explained_variance_ratio_total").note
    assert "≥80%" in note and "≥95%" in note


def test_svd_includes_sparse_one_hot_and_variance_warning(blobs_df, dr_settings):
    ev, prepared, _ = evaluate("truncated_svd", blobs_df, dr_settings)
    assert ev.n_features == prepared.X.shape[1]
    assert ev.value("reconstruction_r2") is not None
    assert any("no centra" in w for w in ev.warnings)


def test_reconstruction_not_calculated_when_matrix_too_big(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"validation": {"max_dense_matrix_gb": 1e-9}})
    ev, _, _ = evaluate("truncated_svd", blobs_df, s)
    assert status(ev, "reconstruction_rmse").status == NOT_CALCULATED and "GB" in status(ev, "reconstruction_rmse").reason


# --------------------------------------------------------------------------------- aplicabilidad
def test_tsne_has_no_variance_nor_reconstruction_but_has_kl_and_neighbourhood(blobs_df, dr_settings):
    ev, _, result = evaluate("tsne", blobs_df, dr_settings)
    assert status(ev, "explained_variance_ratio_total").status == NOT_APPLICABLE
    for key in ("reconstruction_rmse", "reconstruction_rel_error", "reconstruction_r2"):
        assert status(ev, key).status == NOT_APPLICABLE and status(ev, key).value is None
    assert ev.value("kl_divergence") == pytest.approx(result.extra["kl_divergence"])
    assert ev.value("trustworthiness", k=10) > 0.9           # tres grupos bien separados


def test_pca_has_no_kl(blobs_df, dr_settings):
    ev, _, _ = evaluate("pca", blobs_df, dr_settings)
    assert status(ev, "kl_divergence").status == NOT_APPLICABLE


def test_nmf_has_reconstruction_but_no_explained_variance(blobs_df, dr_settings):
    df = blobs_df.copy()
    df["x1"] -= df["x1"].min()
    df["x2"] -= df["x2"].min()
    ev, _, _ = evaluate("nmf", df, dr_settings)
    assert status(ev, "explained_variance_ratio_total").status == NOT_APPLICABLE
    assert status(ev, "reconstruction_rmse").status == CALCULATED
    assert ev.component_rows == []


def test_every_metric_key_has_explanation():
    for key, info in METRIC_INFO.items():
        assert {"name", "range", "direction", "meaning", "limitations"} <= set(info)


# --------------------------------------------------------------------------------------- vecindad
def test_neighbourhood_metrics_match_sklearn_trustworthiness(blobs_df, dr_settings):
    ev, prepared, result = evaluate("pca", blobs_df, dr_settings)
    X = np.asarray(prepared.X)
    for k in (5, 10, 20):
        assert ev.value("trustworthiness", k=k) == pytest.approx(trustworthiness(X, result.embedding, n_neighbors=k))
        assert ev.value("continuity", k=k) == pytest.approx(trustworthiness(result.embedding, X, n_neighbors=k))


def test_custom_continuity_agrees_with_sklearn_for_euclidean():
    rng = np.random.default_rng(0)
    X, Z = rng.normal(size=(60, 5)), rng.normal(size=(60, 2))
    assert _continuity(X, Z, 7, "euclidean") == pytest.approx(trustworthiness(Z, X, n_neighbors=7))


def test_identity_embedding_is_perfect_and_random_one_is_poor():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(80, 4))
    assert trustworthiness(X, X, n_neighbors=5) == pytest.approx(1.0)
    assert _knn_preservation(X, X, 5, "euclidean") == pytest.approx(1.0)
    assert _knn_preservation(X, rng.normal(size=(80, 2)), 5, "euclidean") < 0.3


def test_k_too_large_for_few_rows_is_reported_not_invented(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"evaluation": {"dimensionality_reduction": {
        "neighbors_k_curve": [5, 70], "headline_k": 5}}})
    ev, _, _ = evaluate("pca", blobs_df, s)
    r = status(ev, "trustworthiness", k=70)
    assert r.status == NOT_CALCULATED and r.value is None and "n/2" in r.reason
    assert status(ev, "trustworthiness", k=5).status == CALCULATED
    assert [c["k"] for c in ev.neighborhood_curve] == [5]


def test_large_data_is_sampled_and_recorded(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"evaluation": {"dimensionality_reduction": {"max_rows_neighborhood": 60}}})
    ev, _, _ = evaluate("pca", blobs_df, s)
    assert ev.sampled and ev.n_evaluated == 60 and ev.n_rows == len(blobs_df)
    assert status(ev, "trustworthiness", k=10).sampled
    assert any("muestra" in w for w in ev.warnings)
    again, _, _ = evaluate("pca", blobs_df, s)
    assert again.value("trustworthiness", k=10) == ev.value("trustworthiness", k=10)      # semilla fija


def test_cosine_metric_for_umap_like_params_uses_custom_continuity(blobs_df, dr_settings):
    """Con metric='cosine' la vecindad original usa coseno; la continuidad se calcula con la función propia."""
    algo, prepared, result = fit_reduction("pca", blobs_df, dr_settings)
    result.params_used["metric"] = "cosine"
    ev = evaluate_dimensionality(result, prepared, get_dimensionality_class("pca"), dr_settings, 42)
    assert 0 <= ev.value("continuity", k=10) <= 1
    assert ev.value("trustworthiness", k=10) == pytest.approx(
        trustworthiness(np.asarray(prepared.X), result.embedding, n_neighbors=10, metric="cosine"))


def test_low_trustworthiness_and_variance_give_warnings(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"dimensionality_reduction": {"pca": {"params": {"n_components": 1}}},
                                 "evaluation": {"dimensionality_reduction": {
                                     "min_cumulative_variance_warning": 0.999,
                                     "min_trustworthiness_warning": 0.999}}})
    ev, _, _ = evaluate("pca", blobs_df, s)
    assert any("varianza" in w for w in ev.warnings) and any("Trustworthiness" in w for w in ev.warnings)


# ------------------------------------------------------------------------------------ diagnóstico
def test_scree_diagnostic_is_full_spectrum_and_sparse_is_skipped(blobs_df, dr_settings):
    _, prepared, _ = fit_reduction("pca", blobs_df, dr_settings)
    diag = scree_diagnostic(prepared.X)
    assert diag["n_shown"] == 3 and diag["cumulative"][-1] == pytest.approx(1.0)
    import scipy.sparse as sp
    assert scree_diagnostic(sp.csr_matrix(np.eye(5))) is None


# ----------------------------------------------------------------------------------------- ajustes
def test_settings_validation_of_dimensionality_evaluation(blobs_settings):
    ok = validate_settings(deep_merge(blobs_settings, {}))
    assert not [e for e in ok if "dimensionality_reduction" in e]
    bad = deep_merge(blobs_settings, {"evaluation": {"dimensionality_reduction": {
        "neighbors_k_curve": [0, 5], "variance_thresholds": [1.5], "headline_k": 0,
        "min_trustworthiness_warning": 2}}})
    errors = " ".join(validate_settings(bad))
    for name in ("neighbors_k_curve", "variance_thresholds", "headline_k", "min_trustworthiness_warning"):
        assert name in errors

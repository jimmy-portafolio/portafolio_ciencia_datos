"""Pruebas de las métricas internas de clustering."""

import pytest
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score

from src.algorithms.base import NOISE_LABEL
from src.evaluation.clustering_metrics import (
    CALCULATED, NOT_APPLICABLE, NOT_CALCULATED, NOISE_EXCLUDED, NOISE_INCLUDED, NOISE_NA, evaluate_clustering)
from tests.conftest import fit_algorithm


def _eval(algorithm, df, settings, **cfg):
    settings["evaluation"]["clustering"].update(cfg)
    algo, prepared, result = fit_algorithm(algorithm, df, settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    ev = evaluate_clustering(result, space, algo.supports_noise, settings)
    return algo, prepared, result, space, ev


def test_kmeans_metrics_match_sklearn(blobs_df, blobs_settings):
    _, prepared, result, _, ev = _eval("kmeans", blobs_df, blobs_settings)
    X = prepared.X.toarray() if hasattr(prepared.X, 'toarray') else prepared.X
    assert ev.value("silhouette") == pytest.approx(silhouette_score(X, result.labels))
    assert ev.value("davies_bouldin") == pytest.approx(davies_bouldin_score(X, result.labels))
    assert ev.value("calinski_harabasz") == pytest.approx(calinski_harabasz_score(X, result.labels))
    assert ev.value("cost") == pytest.approx(result.extra["cost"])
    assert ev.noise_policy == NOISE_NA and ev.n_noise == 0


def test_precomputed_space_has_no_dbi_ch(blobs_df, blobs_settings):
    pytest.importorskip("kmodes")
    _, _, _, space, ev = _eval("kprototypes", blobs_df, blobs_settings)
    status = {r.key: r.status for r in ev.rows}
    assert status["davies_bouldin"] == NOT_APPLICABLE and status["calinski_harabasz"] == NOT_APPLICABLE
    assert status["silhouette"] == CALCULATED
    assert space.kind == "precomputed"


def test_gmm_reports_aic_bic(blobs_df, blobs_settings):
    _, _, _, _, ev = _eval("gaussian_mixture", blobs_df, blobs_settings)
    assert ev.value("aic") is not None and ev.value("bic") is not None


def test_hierarchical_reports_cophenetic(blobs_df, blobs_settings):
    _, _, _, _, ev = _eval("hierarchical", blobs_df, blobs_settings)
    assert -1 <= ev.value("cophenetic_correlation") <= 1


def test_noise_excluded_by_default_and_recorded(blobs_df, blobs_settings):
    _, _, result, _, ev = _eval("dbscan", blobs_df, blobs_settings)
    assert ev.noise_policy == NOISE_EXCLUDED
    assert ev.n_evaluated == len(result.labels) - ev.n_noise
    assert all(r.noise_policy == NOISE_EXCLUDED for r in ev.rows)


def test_noise_included_when_requested(blobs_df, blobs_settings):
    blobs_settings["clustering"]["dbscan"]["params"]["eps"] = 0.4      # fuerza ruido
    _, _, result, _, ev = _eval("dbscan", blobs_df, blobs_settings, exclude_noise=False)
    assert ev.noise_policy == NOISE_INCLUDED
    assert ev.n_evaluated == len(result.labels)
    if ev.n_noise:
        assert any("grupo artificial" in w for w in ev.warnings)


def test_all_noise_gives_not_calculated_with_reason(blobs_df, blobs_settings):
    blobs_settings["clustering"]["dbscan"]["params"].update(eps=0.01, min_samples=5)
    _, _, result, _, ev = _eval("dbscan", blobs_df, blobs_settings)
    assert (result.labels == NOISE_LABEL).all()
    sil = next(r for r in ev.rows if r.key == "silhouette")
    assert sil.status == NOT_CALCULATED and sil.value is None and sil.reason
    assert any("ruido" in w for w in ev.warnings)


def test_single_cluster_not_calculated(blobs_df, blobs_settings):
    blobs_settings["clustering"]["kmeans"]["params"]["n_clusters"] = 1
    _, _, _, _, ev = _eval("kmeans", blobs_df, blobs_settings)
    for key in ("silhouette", "davies_bouldin", "calinski_harabasz"):
        row = next(r for r in ev.rows if r.key == key)
        assert row.status == NOT_CALCULATED and "al menos 2" in row.reason
    assert any("un grupo" in w for w in ev.warnings)


def test_silhouette_sampling_is_recorded(blobs_df, blobs_settings):
    _, _, _, _, ev = _eval("kmeans", blobs_df, blobs_settings, silhouette_sample_size=50)
    assert ev.silhouette_sampled
    row = next(r for r in ev.rows if r.key == "silhouette")
    assert "muestra" in row.note


def test_small_cluster_warning(blobs_df, blobs_settings):
    _, _, _, _, ev = _eval("kmeans", blobs_df, blobs_settings, min_cluster_pct_warning=99.0)
    assert any("poco fiable" in w for w in ev.warnings)


def test_rows_serializable_and_have_space(blobs_df, blobs_settings):
    _, _, _, space, ev = _eval("kmeans", blobs_df, blobs_settings)
    rows = ev.to_rows()
    assert rows and all(r["evaluation_space"] == space.key for r in rows)

"""Pruebas de los algoritmos de clustering de scikit-learn (K-means, jerárquico, DBSCAN, HDBSCAN, GMM, BIRCH)."""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest
from scipy.cluster.hierarchy import cophenet, fcluster, linkage
from scipy.spatial.distance import pdist
from sklearn.metrics import adjusted_rand_score

from src.algorithms.base import AlgorithmError, NotSupportedError, build_params
from src.algorithms.clustering import REGISTRY, get_clustering_class
from src.utils.settings import deep_merge
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class
from tests.conftest import fit_algorithm, make_settings, prepared_for

CORE = ["kmeans", "hierarchical", "gaussian_mixture", "birch"]


# ------------------------------------------------- recuperan los grupos reales
@pytest.mark.parametrize("algorithm", CORE)
def test_algorithm_recovers_the_true_groups(algorithm, blobs_df, blobs_truth, blobs_settings):
    _, _, result = fit_algorithm(algorithm, blobs_df, blobs_settings)
    assert result.n_clusters == 3 and result.n_noise == 0
    assert adjusted_rand_score(blobs_truth, result.labels) > 0.9


@pytest.mark.parametrize("algorithm", ["dbscan", "hdbscan"])
def test_density_algorithms_find_the_groups_and_mark_noise(algorithm, blobs_df, blobs_truth, blobs_settings):
    _, _, result = fit_algorithm(algorithm, blobs_df, blobs_settings)
    found = result.labels != -1
    assert result.n_clusters >= 2
    assert adjusted_rand_score(blobs_truth[found], result.labels[found]) > 0.8


def test_dbscan_labels_far_away_points_as_noise(blobs_df, blobs_settings):
    df = blobs_df.copy()
    df.loc[0, ["x1", "x2", "ingreso"]] = [500.0, -500.0, 90000.0]      # un punto muy lejano
    _, _, result = fit_algorithm("dbscan", df, blobs_settings)
    assert result.labels[0] == -1 and result.n_noise >= 1


def test_dbscan_all_noise_gives_a_warning_instead_of_crashing(blobs_df, blobs_settings):
    s = deep_merge(blobs_settings, {"clustering": {"dbscan": {"params": {"eps": 0.001, "min_samples": 5}}}})
    _, _, result = fit_algorithm("dbscan", blobs_df, s)
    assert result.n_clusters == 0 and result.n_noise == len(blobs_df)
    assert any("ruido" in w for w in result.warnings)


def test_hdbscan_returns_membership_strength(blobs_df, blobs_settings):
    _, _, result = fit_algorithm("hdbscan", blobs_df, blobs_settings)
    strength = result.extra["membership_strength"]
    assert strength.shape == (len(blobs_df),) and strength.min() >= 0 and strength.max() <= 1
    assert (strength[result.labels == -1] == 0).all()


# ------------------------------------------------------------ reproducibilidad
@pytest.mark.parametrize("algorithm", ["kmeans", "gaussian_mixture"])
def test_same_seed_gives_same_labels_and_other_seed_may_differ(algorithm, blobs_df, blobs_settings):
    a = fit_algorithm(algorithm, blobs_df, blobs_settings, seed=7)[2]
    b = fit_algorithm(algorithm, blobs_df, blobs_settings, seed=7)[2]
    np.testing.assert_array_equal(a.labels, b.labels)
    assert a.params_used["random_state"] == 7


def test_null_random_state_uses_run_seed_but_user_value_wins(blobs_df, blobs_settings):
    params, _, _ = build_params("kmeans", {"n_clusters": 3, "random_state": None}, seed=99)
    assert params["random_state"] == 99
    params, _, _ = build_params("kmeans", {"n_clusters": 3, "random_state": 5}, seed=99)
    assert params["random_state"] == 5


def test_random_state_is_not_injected_where_the_library_has_none():
    params, _, _ = build_params("dbscan", {"eps": 1.0}, seed=42)
    assert "random_state" not in params
    params, _, _ = build_params("hierarchical", {"n_clusters": 3}, seed=42)
    assert "random_state" not in params


def test_library_defaults_are_recorded_separately(blobs_df, blobs_settings):
    _, _, result = fit_algorithm("kmeans", blobs_df, blobs_settings)
    assert "tol" in result.params_library_defaults and "tol" not in result.params_used
    assert result.params_used["n_clusters"] == 3


# ------------------------------------------------------------------ jerárquico
def test_hierarchical_linkage_matrix_reproduces_the_labels(blobs_df, blobs_settings):
    _, _, result = fit_algorithm("hierarchical", blobs_df, blobs_settings)
    z = result.extra["linkage_matrix"]
    assert z.shape == (len(blobs_df) - 1, 4) and z[-1, 3] == len(blobs_df)
    assert adjusted_rand_score(fcluster(z, 3, "maxclust"), result.labels) == pytest.approx(1.0)


def test_hierarchical_cophenetic_matches_scipy(blobs_df, blobs_settings):
    algo, prepared, result = fit_algorithm("hierarchical", blobs_df, blobs_settings)
    x = np.asarray(prepared.X)
    expected = cophenet(linkage(x, "ward"), pdist(x))[0]
    assert result.extra["cophenetic_correlation"] == pytest.approx(expected, abs=1e-6)
    assert 0 < result.extra["cophenetic_correlation"] <= 1


@pytest.mark.parametrize("linkage_name", ["average", "complete", "single", "ward"])
def test_hierarchical_linkages_run(linkage_name, blobs_df, blobs_settings):
    s = deep_merge(blobs_settings, {"clustering": {"hierarchical": {"params": {"linkage": linkage_name}}}})
    _, _, result = fit_algorithm("hierarchical", blobs_df, s)
    assert result.n_clusters == 3


def test_hierarchical_gower_distance(blobs_df, blobs_truth, blobs_settings):
    s = deep_merge(blobs_settings, {
        "preparation": {"algorithms": {"hierarchical": {"distance": "gower"}}},
        "clustering": {"hierarchical": {"params": {"linkage": "average", "metric": "euclidean"}}}})
    algo, prepared, result = fit_algorithm("hierarchical", blobs_df, s)
    assert result.forced_params["metric"]["value"] == "precomputed"
    assert adjusted_rand_score(blobs_truth, result.labels) > 0.8
    space = algo.evaluation_space(prepared, result)
    assert space.kind == "precomputed" and space.key == "gower" and not space.euclidean
    assert space.data.shape == (len(blobs_df), len(blobs_df))


def test_hierarchical_gower_respects_the_memory_limit(blobs_df, blobs_settings):
    from src.algorithms.base import AlgorithmError
    from src.preparation.errors import PreparationError
    s = deep_merge(blobs_settings, {
        "preparation": {"algorithms": {"hierarchical": {"distance": "gower"}}},
        "clustering": {"hierarchical": {"params": {"linkage": "average"}}}})
    s["validation"]["max_distance_matrix_gb"] = 1e-12
    with pytest.raises((PreparationError, AlgorithmError)):
        fit_algorithm("hierarchical", blobs_df, s)


# -------------------------------------------------------------------------- GMM
def test_gmm_probabilities_aic_bic(blobs_df, blobs_settings):
    _, _, result = fit_algorithm("gaussian_mixture", blobs_df, blobs_settings)
    p = result.extra["probabilities"]
    np.testing.assert_allclose(p.sum(axis=1), 1.0)
    np.testing.assert_array_equal(p.argmax(axis=1), result.labels)
    assert np.isfinite(result.extra["aic"]) and np.isfinite(result.extra["bic"])
    assert result.extra["converged"]


def test_gmm_receives_a_dense_matrix(blobs_df, blobs_settings):
    _, prepared, _ = fit_algorithm("gaussian_mixture", blobs_df, blobs_settings)
    assert isinstance(prepared.X, np.ndarray)


# ------------------------------------------------------------------------ BIRCH
def test_birch_reports_subclusters_and_warns_without_n_clusters(blobs_df, blobs_settings):
    _, _, result = fit_algorithm("birch", blobs_df, blobs_settings)
    assert result.extra["n_subclusters"] >= 3
    s = deep_merge(blobs_settings, {})
    s["clustering"]["birch"]["params"]["n_clusters"] = None
    _, _, result2 = fit_algorithm("birch", blobs_df, s)
    assert any("subgrupos" in w for w in result2.warnings)


# ----------------------------------------------------------- datos nuevos / capacidades
def test_capabilities_match_the_real_libraries():
    """Las capacidades declaradas se comparan con los métodos que las bibliotecas realmente tienen."""
    for name in REGISTRY:
        spec = ALGORITHMS[name]
        cls = get_algorithm_class(spec)
        if cls is None:
            continue
        caps = get_clustering_class(name).capabilities
        assert caps.has_predict == hasattr(cls, "predict"), name
        assert caps.has_transform == hasattr(cls, "transform"), name
        assert caps.only_fit_predict == (not caps.has_predict and hasattr(cls, "fit_predict")), name
        assert caps.needs_refit == (not caps.has_predict), name
        assert caps.reusable == caps.has_predict, name
        assert caps.limitations


@pytest.mark.parametrize("algorithm", ["hierarchical", "dbscan", "hdbscan"])
def test_algorithms_without_predict_refuse_instead_of_inventing_one(algorithm):
    cls = get_clustering_class(algorithm)
    assert not cls.capabilities.has_predict
    with pytest.raises(NotSupportedError, match="no dispone de predict"):
        cls.predict_prepared(object(), np.zeros((2, 2)))


@pytest.mark.parametrize("algorithm", ["kmeans", "gaussian_mixture", "birch"])
def test_predict_on_training_data_reproduces_labels(algorithm, blobs_df, blobs_settings):
    _, prepared, result = fit_algorithm(algorithm, blobs_df, blobs_settings)
    cls = get_clustering_class(algorithm)
    np.testing.assert_array_equal(cls.predict_prepared(result.model, prepared.X), result.labels)


# -------------------------------------------------------- tiempo, memoria y errores
def test_time_and_memory_are_measured_only_when_requested(blobs_df, blobs_settings):
    _, _, with_mem = fit_algorithm("kmeans", blobs_df, blobs_settings, measure_memory=True)
    _, _, without = fit_algorithm("kmeans", blobs_df, blobs_settings, measure_memory=False)
    assert with_mem.fit_seconds > 0 and with_mem.peak_memory_mb is not None and with_mem.peak_memory_mb >= 0
    assert without.peak_memory_mb is None and without.fit_seconds > 0
    assert not tracemalloc.is_tracing()          # no deja tracemalloc encendido


def test_library_parameter_error_is_reported_without_data_values(blobs_df, blobs_settings):
    s = deep_merge(blobs_settings, {"clustering": {"kmeans": {"params": {"tol": -5}}}})   # salta la validación previa
    prepared = prepared_for("kmeans", blobs_df, s)
    algo = get_clustering_class("kmeans")(s["clustering"]["kmeans"]["params"], prepared.profile, 42)
    with pytest.raises(AlgorithmError) as exc:
        algo.fit(prepared)
    msg = str(exc.value)
    assert "K-means" in msg and "tol" in msg and "InvalidParameterError" in msg
    assert all(str(round(v, 3)) not in msg for v in blobs_df["x1"].head(5))


def test_works_with_sparse_one_hot_input(blobs_df, blobs_settings):
    import scipy.sparse as sp
    _, prepared, result = fit_algorithm("kmeans", blobs_df, blobs_settings)
    assert sp.issparse(prepared.X) and result.n_clusters == 3


def test_row_count_must_match(blobs_df, blobs_settings):
    from src.algorithms.base import ClusteringAlgorithm

    class Broken(ClusteringAlgorithm):
        name = "kmeans"
        capabilities = get_clustering_class("kmeans").capabilities

        def _fit(self, prepared, params):
            return None, np.zeros(3), {}, []

    prepared = prepared_for("kmeans", blobs_df, blobs_settings)
    with pytest.raises(AlgorithmError, match="número de etiquetas"):
        Broken({"n_clusters": 3}, prepared.profile, 1).fit(prepared)


def test_unavailable_library_raises_clear_error(blobs_df, blobs_settings, monkeypatch):
    import src.algorithms.base as base
    monkeypatch.setattr(base, "get_algorithm_class", lambda spec: None)
    with pytest.raises(AlgorithmError, match="no está disponible"):
        build_params("kmeans", {}, 1)


def test_every_registry_entry_has_an_algorithm_spec_and_methods():
    for name in REGISTRY:
        cls = get_clustering_class(name)
        assert cls.name == name and name in ALGORITHMS and hasattr(cls, "_fit") and hasattr(cls, "evaluation_space")
    with pytest.raises(KeyError):
        get_clustering_class("no_existe")
    assert make_settings()          # sanity: helper disponible


def test_hdbscan_copy_is_fixed_and_no_future_warning(blobs_df, blobs_settings):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        _, _, result = fit_algorithm("hdbscan", blobs_df, blobs_settings)
    assert result.forced_params["copy"]["value"] is True and "copy" in result.params_used


def test_prepared_matrix_is_not_modified_by_the_algorithms(blobs_df, blobs_settings):
    import scipy.sparse as sp
    for algorithm in ("kmeans", "dbscan", "hdbscan", "birch", "hierarchical", "gaussian_mixture"):
        prepared = prepared_for(algorithm, blobs_df, blobs_settings)
        before = prepared.X.toarray().copy() if sp.issparse(prepared.X) else np.array(prepared.X, copy=True)
        algo = get_clustering_class(algorithm)(blobs_settings["clustering"][algorithm]["params"], prepared.profile, 1)
        algo.fit(prepared)
        after = prepared.X.toarray() if sp.issparse(prepared.X) else np.asarray(prepared.X)
        np.testing.assert_array_equal(before, after, err_msg=algorithm)

"""Pruebas de K-Prototypes y K-Modes (bibliotecas opcionales: se omiten si no están instaladas)."""

from __future__ import annotations

import importlib.util
import warnings

import numpy as np
import pytest
from sklearn.metrics import adjusted_rand_score, silhouette_score

from src.algorithms.base import NotSupportedError
from src.algorithms.clustering import get_clustering_class
from src.utils.settings import deep_merge
from tests.conftest import fit_algorithm

has_kmodes = importlib.util.find_spec("kmodes") is not None
needs_kmodes = pytest.mark.skipif(not has_kmodes, reason="kmodes no está instalado")


@pytest.fixture(autouse=True)
def _quiet():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        yield


# ------------------------------------------------------------------ K-Prototypes
@needs_kmodes
def test_kprototypes_recovers_groups_and_uses_phase2_gamma(blobs_df, blobs_truth, blobs_settings):
    algo, prepared, result = fit_algorithm("kprototypes", blobs_df, blobs_settings)
    assert adjusted_rand_score(blobs_truth, result.labels) > 0.9
    assert result.params_used["gamma"] == prepared.preparer.gamma_ == result.extra["gamma"]
    assert result.model.gamma == pytest.approx(prepared.preparer.gamma_)
    assert result.forced_params["gamma"]["reason"].startswith("gamma estimado")
    assert result.extra["gamma_source"] == "estimated"


@needs_kmodes
def test_kprototypes_configured_gamma_is_used(blobs_df, blobs_settings):
    s = deep_merge(blobs_settings, {"clustering": {"kprototypes": {"params": {"gamma": 1.5}}}})
    _, prepared, result = fit_algorithm("kprototypes", blobs_df, s)
    assert result.model.gamma == 1.5 and result.extra["gamma_source"] == "configured"
    assert "configurado" in result.forced_params["gamma"]["reason"]


@needs_kmodes
def test_kprototypes_cost_equals_the_documented_dissimilarity(blobs_df, blobs_settings):
    """El coste real de kmodes = Σ (diferencia numérica)² + gamma × categóricas distintas, hasta el prototipo."""
    algo, prepared, result = fit_algorithm("kprototypes", blobs_df, blobs_settings)
    data = prepared.X
    n_num = len(data.numeric_columns)
    centroids = np.asarray(result.model.cluster_centroids_, dtype=object)
    total = 0.0
    for i, label in enumerate(result.labels):
        c = centroids[label]
        total += np.sum((data.X_numeric[i] - np.asarray(c[:n_num], dtype=float)) ** 2) \
            + result.extra["gamma"] * np.sum(data.X_categorical[i] != np.asarray(c[n_num:]))
    assert total == pytest.approx(result.extra["cost"], rel=1e-6)


@needs_kmodes
def test_kprototypes_evaluation_space_is_the_algorithm_dissimilarity(blobs_df, blobs_settings):
    algo, prepared, result = fit_algorithm("kprototypes", blobs_df, blobs_settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    assert space.kind == "precomputed" and space.squared_distances and not space.euclidean
    assert space.data.shape == (len(blobs_df),) * 2 and "gamma" in space.description
    assert silhouette_score(space.data, result.labels, metric="precomputed") > 0.5


@needs_kmodes
def test_kprototypes_predict_and_unknown_categories(blobs_df, blobs_settings):
    from src.algorithms.clustering.kprototypes import KPrototypesClustering
    _, prepared, result = fit_algorithm("kprototypes", blobs_df, blobs_settings)
    same = KPrototypesClustering.predict_prepared(result.model, prepared.preparer.transform(blobs_df))
    assert adjusted_rand_score(result.labels, same) > 0.95
    new = blobs_df.head(5).copy()
    new["color"] = "COLOR_NUEVO"
    labels = KPrototypesClustering.predict_prepared(result.model, prepared.preparer.transform(new))
    assert len(labels) == 5
    assert prepared.preparer.count_unknown_categories(new)["color"] == 5


@needs_kmodes
def test_kprototypes_is_reproducible(blobs_df, blobs_settings):
    a = fit_algorithm("kprototypes", blobs_df, blobs_settings, seed=3)[2]
    b = fit_algorithm("kprototypes", blobs_df, blobs_settings, seed=3)[2]
    np.testing.assert_array_equal(a.labels, b.labels)


# ----------------------------------------------------------------------- K-Modes
@needs_kmodes
def test_kmodes_uses_only_categorical_columns_and_recovers_groups(blobs_df, blobs_truth, blobs_settings):
    algo, prepared, result = fit_algorithm("kmodes", blobs_df, blobs_settings)
    assert prepared.X.numeric_columns == []
    assert adjusted_rand_score(blobs_truth, result.labels) > 0.85
    centroids = np.asarray(result.model.cluster_centroids_)
    cost = sum(np.sum(prepared.X.X_categorical[i] != centroids[l]) for i, l in enumerate(result.labels))
    assert cost == pytest.approx(result.extra["cost"])


@needs_kmodes
def test_kmodes_evaluation_space_is_matching_dissimilarity(blobs_df, blobs_settings):
    algo, prepared, result = fit_algorithm("kmodes", blobs_df, blobs_settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    assert space.key == "disimilitud_kmodes" and not space.euclidean
    assert space.data.max() <= len(prepared.X.categorical_columns)


@needs_kmodes
def test_kmodes_cao_forces_a_single_run_and_warns(blobs_df, blobs_settings):
    s = deep_merge(blobs_settings, {"clustering": {"kmodes": {"params": {"init": "Cao", "n_init": 5}}}})
    _, _, result = fit_algorithm("kmodes", blobs_df, s)
    assert any("UNA sola repetición" in w for w in result.warnings)
    assert result.model.n_init == 1                       # la propia biblioteca lo reduce
    assert not any("determinista" in w for w in fit_algorithm("kmodes", blobs_df, blobs_settings)[2].warnings)


@needs_kmodes
def test_kprototypes_cao_is_deterministic_so_repeating_adds_nothing(blobs_df, blobs_settings):
    costs = []
    for seed, n_init in ((1, 1), (2, 5), (3, 5)):
        s = deep_merge(blobs_settings, {"clustering": {"kprototypes": {"params": {"init": "Cao", "n_init": n_init}}}})
        _, _, result = fit_algorithm("kprototypes", blobs_df, s, seed=seed)
        costs.append(round(result.extra["cost"], 6))
        assert (n_init > 1) == any("determinista" in w for w in result.warnings)
    assert len(set(costs)) == 1


@needs_kmodes
def test_kmodes_cao_can_get_stuck_in_a_worse_solution_than_huang(blobs_df, blobs_settings):
    """Motivo del valor por defecto Huang: en este dataset Cao termina con un coste mayor (peor)."""
    cao = deep_merge(blobs_settings, {"clustering": {"kmodes": {"params": {"init": "Cao"}}}})
    assert fit_algorithm("kmodes", blobs_df, cao)[2].extra["cost"] > fit_algorithm("kmodes", blobs_df, blobs_settings)[2].extra["cost"]


# ---------------------------------------------------------- sin las bibliotecas
@pytest.mark.skipif(has_kmodes, reason="solo aplica si falta alguna biblioteca opcional")
def test_missing_optional_libraries_do_not_break_importing_the_modules():
    for name in ("kprototypes", "kmodes"):
        assert get_clustering_class(name).name == name


def test_predict_prepared_of_hierarchical_is_blocked_by_capabilities():
    with pytest.raises(NotSupportedError):
        get_clustering_class("hierarchical").predict_prepared(None, None)

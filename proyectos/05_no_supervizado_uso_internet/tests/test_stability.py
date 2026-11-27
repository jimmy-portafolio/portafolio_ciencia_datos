"""Pruebas del núcleo de estabilidad (Fase 6): medidas por par, niveles y ensamblado por familia."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import adjusted_rand_score

from src.algorithms.refit import fit_once, params_with_free_seed
from src.comparison.stability import (
    STATUS_DETERMINISTIC, STATUS_ERROR, STATUS_EVALUATED, anomaly_pair, assemble_stability, clustering_pair,
    deterministic_result, depends_on_seed, describe_level, dimensionality_pair, render_stability_report,
    resolve_seeds)
from tests.conftest import make_settings, prepared_for


# ------------------------------------------------------------------------------------ semillas
def test_seeds_default_to_base_plus_index():
    s = make_settings(run={"random_seed": 10}, stability={"n_runs": 4})
    assert resolve_seeds(s) == [10, 11, 12, 13]


def test_explicit_seeds_are_respected():
    assert resolve_seeds(make_settings(stability={"seeds": [7, 99, 3]})) == [7, 99, 3]


@pytest.mark.parametrize("algorithm,expected", [
    ("kmeans", True), ("gaussian_mixture", True), ("isolation_forest", True), ("elliptic_envelope", True),
    ("tsne", True), ("pca", True), ("nmf", True),
    ("dbscan", False), ("hierarchical", False), ("local_outlier_factor", False), ("one_class_svm", False),
    ("hdbscan", False), ("birch", False),
])
def test_dependence_on_seed_comes_from_the_real_library_signature(algorithm, expected):
    assert depends_on_seed(algorithm) is expected


def test_describe_level_uses_configured_thresholds():
    assert describe_level(0.95, 0.9, 0.7) == "alta"
    assert describe_level(0.9, 0.9, 0.7) == "alta"
    assert describe_level(0.8, 0.9, 0.7) == "moderada"
    assert describe_level(0.5, 0.9, 0.7) == "baja"
    assert describe_level(None, 0.9, 0.7) == "no calculable"
    assert describe_level(float("nan"), 0.9, 0.7) == "no calculable"


def test_fixed_random_state_is_freed_and_reported():
    params, fixed = params_with_free_seed({"n_clusters": 3, "random_state": 1})
    assert params["random_state"] is None and params["n_clusters"] == 3 and fixed
    params, fixed = params_with_free_seed({"n_clusters": 3, "random_state": None})
    assert not fixed
    params, fixed = params_with_free_seed({"eps": 0.5})
    assert "random_state" not in params and not fixed         # no se inventa el parámetro


def test_deterministic_result_is_not_a_repetition():
    r = deterministic_result("clustering", "dbscan")
    assert r.status == STATUS_DETERMINISTIC and r.level == "determinista" and r.pairs.empty
    assert "semilla" in r.reason


# ------------------------------------------------------------------------------------ medidas por par
def test_clustering_pair_ignores_label_names_and_noise():
    a = SimpleNamespace(labels=np.array([0, 0, 1, 1, 2, 2, -1]))
    b = SimpleNamespace(labels=np.array([2, 2, 0, 0, 1, 1, 0]))            # mismos grupos con otros nombres
    out = clustering_pair(a, b)
    assert out["ari"] == pytest.approx(1.0) and out["nmi"] == pytest.approx(1.0) and out["n_compared"] == 6


def test_clustering_pair_matches_scikit_learn():
    rng = np.random.default_rng(0)
    a, b = rng.integers(0, 3, 100), rng.integers(0, 3, 100)
    out = clustering_pair(SimpleNamespace(labels=a), SimpleNamespace(labels=b))
    assert out["ari"] == pytest.approx(adjusted_rand_score(a, b))


def test_dimensionality_pair_is_invariant_to_rotation_and_sign():
    rng = np.random.default_rng(1)
    z = rng.normal(size=(120, 2))
    theta = 0.7
    rot = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
    a = SimpleNamespace(embedding=z)
    b = SimpleNamespace(embedding=(z @ rot) * np.array([1, -1]))
    out = dimensionality_pair(a, b, 10)
    assert out["neighbor_overlap"] == pytest.approx(1.0) and out["procrustes_disparity"] < 1e-9


def test_dimensionality_pair_detects_unrelated_embeddings():
    rng = np.random.default_rng(2)
    a = SimpleNamespace(embedding=rng.normal(size=(150, 2)))
    b = SimpleNamespace(embedding=rng.normal(size=(150, 2)))
    out = dimensionality_pair(a, b, 10)
    assert out["neighbor_overlap"] < 0.2 and out["procrustes_disparity"] > 0.8


def test_anomaly_pair_measures():
    s1 = np.array([-3.0, -2.0, -1.0, 0.0, 1.0, 2.0])
    a = SimpleNamespace(scores=s1, is_anomaly=s1 < -1.5)
    b = SimpleNamespace(scores=s1, is_anomaly=s1 < -1.5)
    out = anomaly_pair(a, b, 2)
    assert out == {"jaccard_flagged": 1.0, "spearman_scores": pytest.approx(1.0), "topk_overlap": 1.0}
    c = SimpleNamespace(scores=-s1, is_anomaly=-s1 < -1.5)
    out = anomaly_pair(a, c, 2)
    assert out["jaccard_flagged"] == 0.0 and out["spearman_scores"] == pytest.approx(-1.0) and out["topk_overlap"] == 0.0


def test_anomaly_pair_with_nothing_flagged_is_identical_not_undefined():
    s = np.linspace(0, 1, 10)
    empty = SimpleNamespace(scores=s, is_anomaly=np.zeros(10, bool))
    assert anomaly_pair(empty, empty, 3)["jaccard_flagged"] == 1.0


def test_anomaly_pair_with_constant_scores_has_no_rank_correlation():
    const = SimpleNamespace(scores=np.zeros(8), is_anomaly=np.zeros(8, bool))
    assert anomaly_pair(const, const, 3)["spearman_scores"] is None


# ------------------------------------------------------------------------------------ ensamblado
def _runs(family, algorithm, results, settings, seeds=None):
    seeds = seeds or list(range(len(results)))
    return assemble_stability(family, algorithm, seeds, results, [{"seed": s} for s in seeds], settings)


def test_identical_clustering_runs_are_flagged_as_practically_deterministic():
    s = make_settings()
    results = [SimpleNamespace(labels=np.array([0, 1, 0, 1, 2, 2])) for _ in range(3)]
    r = _runs("clustering", "kmeans", results, s)
    assert r.status == STATUS_EVALUATED and r.primary == "ari" and r.primary_mean == 1.0 and r.level == "alta"
    assert r.identical_runs and any("idénticas" in n for n in r.notes)
    assert len(r.pairs) == 3                                   # C(3, 2) pares


def test_varying_clustering_runs_are_described_as_unstable():
    s = make_settings()
    rng = np.random.default_rng(3)
    results = [SimpleNamespace(labels=rng.integers(0, 4, 200)) for _ in range(4)]
    r = _runs("clustering", "kmeans", results, s)
    assert r.level == "baja" and not r.identical_runs and r.primary_mean < 0.1
    assert len(r.pairs) == 6


def test_changing_number_of_groups_is_noted():
    s = make_settings()
    a = SimpleNamespace(labels=np.array([0, 0, 1, 1, 2, 2]))
    b = SimpleNamespace(labels=np.array([0, 0, 1, 1, 1, 1]))
    r = assemble_stability("clustering", "kmeans", [0, 1], [a, b],
                           [{"seed": 0, "n_clusters": 3}, {"seed": 1, "n_clusters": 2}], s)
    assert any("número de grupos cambió" in n for n in r.notes)


def test_less_than_two_runs_is_an_error_not_a_fake_result():
    s = make_settings()
    r = _runs("clustering", "kmeans", [SimpleNamespace(labels=np.array([0, 1]))], s)
    assert r.status == STATUS_ERROR and r.primary_mean is None and "dos repeticiones" in r.reason


def test_anomaly_row_level_counts_flags_per_row():
    s = make_settings()
    scores = np.arange(6, dtype=float)
    flags = [np.array([1, 1, 0, 0, 0, 0], bool), np.array([1, 0, 0, 0, 0, 0], bool), np.array([1, 0, 1, 0, 0, 0], bool)]
    results = [SimpleNamespace(scores=scores, is_anomaly=f) for f in flags]
    r = _runs("anomaly_detection", "isolation_forest", results, s)
    assert r.row_level["n_runs_flagged"].tolist() == [3, 1, 1, 0, 0, 0]
    assert r.row_level["share_flagged"].tolist() == pytest.approx([1, 1 / 3, 1 / 3, 0, 0, 0])
    assert any("no prueba" in n for n in r.notes)


def test_summary_spreads_use_runs_and_pairs():
    s = make_settings()
    results = [SimpleNamespace(labels=np.array([0, 1, 0, 1])) for _ in range(2)]
    r = assemble_stability("clustering", "kmeans", [0, 1], results,
                           [{"seed": 0, "silhouette": 0.5}, {"seed": 1, "silhouette": 0.7}], s)
    row = r.summary[(r.summary.scope == "cada repetición") & (r.summary.measure == "silhouette")].iloc[0]
    assert row["mean"] == pytest.approx(0.6) and row["min"] == 0.5 and row["max"] == 0.7


# ------------------------------------------------------------------------------------ con algoritmos reales
def test_kmeans_on_structureless_data_with_one_init_is_unstable(blobs_settings):
    """Sin estructura y con n_init=1, K-means da particiones distintas según la semilla."""
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"id": [f"R{i}" for i in range(200)], "x1": rng.normal(size=200), "x2": rng.normal(size=200),
                       "ingreso": rng.normal(size=200)})
    s = make_settings(columns={"id_columns": ["id"], "numeric": ["x1", "x2", "ingreso"]},
                      validation={"min_rows": 10},
                      clustering={"kmeans": {"enabled": True, "params": {"n_clusters": 6, "n_init": 1}}})
    prepared = prepared_for("kmeans", df, s)
    fits = [fit_once("clustering", "kmeans", params_with_free_seed(s["clustering"]["kmeans"]["params"])[0],
                     prepared, seed, s, evaluate=False).result for seed in range(5)]
    r = _runs("clustering", "kmeans", fits, s)
    assert r.primary_mean < 0.9 and not r.identical_runs


def test_kmeans_on_separated_blobs_is_stable(blobs_df, blobs_settings):
    prepared = prepared_for("kmeans", blobs_df, blobs_settings)
    fits = [fit_once("clustering", "kmeans", params_with_free_seed(blobs_settings["clustering"]["kmeans"]["params"])[0],
                     prepared, seed, blobs_settings, evaluate=True) for seed in range(4)]
    assert all(f.error is None and f.eval_problem is None for f in fits)
    assert {"n_clusters", "silhouette", "evaluation_space"} <= set(fits[0].measures)
    r = _runs("clustering", "kmeans", [f.result for f in fits], blobs_settings)
    assert r.primary_mean == pytest.approx(1.0)


def test_tsne_with_random_init_changes_with_seed_but_keeps_neighbourhoods(blobs_df, blobs_settings):
    s = make_settings(columns=blobs_settings["columns"], preparation=blobs_settings["preparation"],
                      validation={"min_rows": 10},
                      dimensionality_reduction={"tsne": {"enabled": True, "params": {
                          "n_components": 2, "perplexity": 20, "init": "random", "random_state": None}}})
    prepared = prepared_for("tsne", blobs_df, s)
    fits = [fit_once("dimensionality_reduction", "tsne", s["dimensionality_reduction"]["tsne"]["params"], prepared,
                     seed, s, evaluate=False).result for seed in (1, 2, 3)]
    r = _runs("dimensionality_reduction", "tsne", fits, s)
    assert not r.identical_runs and 0.3 < r.primary_mean < 1.0
    assert (r.pairs["procrustes_disparity"] > 1e-6).all()


def test_pca_repetitions_are_identical_and_hint_is_added(blobs_df, blobs_settings):
    s = make_settings(columns=blobs_settings["columns"], preparation=blobs_settings["preparation"],
                      validation={"min_rows": 10},
                      dimensionality_reduction={"pca": {"enabled": True, "params": {"n_components": 2}}})
    prepared = prepared_for("pca", blobs_df, s)
    fits = [fit_once("dimensionality_reduction", "pca", s["dimensionality_reduction"]["pca"]["params"], prepared,
                     seed, s, evaluate=False).result for seed in (1, 2, 3)]
    r = _runs("dimensionality_reduction", "pca", fits, s)
    assert r.identical_runs and any("solver completo" in n for n in r.notes)


def test_isolation_forest_runs_differ_and_report_has_no_row_values(anomaly_df, anomaly_settings):
    s = anomaly_settings
    s["stability"]["n_runs"] = 4
    prepared = prepared_for("isolation_forest", anomaly_df, s)
    params, _ = params_with_free_seed({"contamination": 0.05, "n_estimators": 20})
    outcomes = [fit_once("anomaly_detection", "isolation_forest", params, prepared, seed, s, evaluate=True)
                for seed in range(4)]
    assert all(o.error is None for o in outcomes)
    r = _runs("anomaly_detection", "isolation_forest", [o.result for o in outcomes], s)
    assert r.row_level is not None and r.row_level["n_runs"].eq(4).all()
    text = render_stability_report([r], s, [0, 1, 2, 3])
    assert "R0" not in text
    assert "no es calidad" in text.lower()
    assert "Isolation Forest" in text


def test_failed_fit_is_reported_not_raised(blobs_df, blobs_settings):
    prepared = prepared_for("kmeans", blobs_df, blobs_settings)
    out = fit_once("clustering", "kmeans", {"n_clusters": 10_000}, prepared, 1, blobs_settings, evaluate=False)
    assert out.result is None and out.error

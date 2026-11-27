"""Pruebas del módulo de comparación."""

import numpy as np
import pytest

from src.algorithms.base import NOISE_LABEL
from src.comparison.compare_models import (
    ComparisonEntry, agreement, compare_clusterings, render_comparison_markdown)
from src.evaluation.clustering_metrics import evaluate_clustering
from tests.conftest import fit_algorithm


def _entry(alg, df, settings):
    algo, prepared, result = fit_algorithm(alg, df, settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    ev = evaluate_clustering(result, space, algo.supports_noise, settings)
    return ComparisonEntry(alg, algo.display_name if hasattr(algo, "display_name") else alg, result, ev, prepared)


def test_agreement_is_invariant_to_label_names():
    a = np.array([0, 0, 1, 1, 2, 2])
    b = np.array([5, 5, 7, 7, 9, 9])
    ari, nmi, n = agreement(a, b)
    assert ari == pytest.approx(1.0) and nmi == pytest.approx(1.0) and n == 6


def test_agreement_excludes_noise_from_either_side():
    a = np.array([0, 0, 1, 1, NOISE_LABEL, 0])
    b = np.array([0, 0, 1, 1, 1, NOISE_LABEL])
    ari, _, n = agreement(a, b)
    assert n == 4 and ari == pytest.approx(1.0)


def test_agreement_with_too_few_common_points():
    ari, nmi, n = agreement(np.array([NOISE_LABEL, 0, NOISE_LABEL]), np.array([0, NOISE_LABEL, 1]))
    assert ari is None and nmi is None and n == 0


def test_matrix_shapes_symmetry_and_known_agreement(blobs_df, blobs_settings):
    entries = [_entry(a, blobs_df, blobs_settings) for a in ("kmeans", "hierarchical", "gaussian_mixture")]
    cmp = compare_clusterings(entries)
    assert list(cmp.ari.index) == ["kmeans", "hierarchical", "gaussian_mixture"]
    assert np.allclose(cmp.ari.to_numpy(), cmp.ari.to_numpy().T)
    assert (np.diag(cmp.ari.to_numpy()) == 1).all()
    assert cmp.ari.loc["kmeans", "hierarchical"] > 0.9              # grupos bien separados
    assert len(cmp.summary) == 3 and len(cmp.metrics) == 3


def test_never_picks_a_best_model(blobs_df, blobs_settings):
    cmp = compare_clusterings([_entry(a, blobs_df, blobs_settings) for a in ("kmeans", "birch")])
    text = render_comparison_markdown(cmp).lower()
    assert "no elige un mejor modelo" in text
    assert not any("mejor" in c.lower() or "best" in c.lower() or "rank" in c.lower()
                   for c in list(cmp.summary.columns) + list(cmp.metrics.columns))


def test_warns_about_different_spaces(blobs_df, blobs_settings):
    blobs_settings["clustering"]["dbscan"]["params"]["metric"] = "manhattan"
    blobs_settings["clustering"]["dbscan"]["params"]["eps"] = 4.0
    cmp = compare_clusterings([_entry(a, blobs_df, blobs_settings) for a in ("kmeans", "dbscan")])
    assert any("ESPACIOS DISTINTOS" in w for w in cmp.warnings)


def test_warns_about_noise_and_different_cluster_counts(blobs_df, blobs_settings):
    blobs_settings["clustering"]["kmeans"]["params"]["n_clusters"] = 5
    blobs_settings["clustering"]["dbscan"]["params"].update(eps=0.9)
    cmp = compare_clusterings([_entry(a, blobs_df, blobs_settings) for a in ("kmeans", "dbscan")])
    assert cmp.summary["grupos"].nunique() > 1
    assert any("distinto número de grupos" in w for w in cmp.warnings)
    assert cmp.summary.loc[cmp.summary.algoritmo == "dbscan", "ruido_pct"].iloc[0] > 0
    assert any("marcaron ruido" in w for w in cmp.warnings)


def test_warns_when_columns_differ(blobs_df, blobs_settings):
    pytest.importorskip("kmodes")
    cmp = compare_clusterings([_entry(a, blobs_df, blobs_settings) for a in ("kmeans", "kmodes")])
    assert any("NO usó estas columnas" in w for w in cmp.warnings)


def test_single_algorithm_warns_but_works(blobs_df, blobs_settings):
    cmp = compare_clusterings([_entry("kmeans", blobs_df, blobs_settings)])
    assert any("nada que comparar" in w for w in cmp.warnings)
    render_comparison_markdown(cmp)


def test_time_and_memory_recorded(blobs_df, blobs_settings):
    algo, prepared, result = fit_algorithm("kmeans", blobs_df, blobs_settings, measure_memory=True)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    ev = evaluate_clustering(result, space, False, blobs_settings)
    cmp = compare_clusterings([ComparisonEntry("kmeans", "K-means", result, ev, prepared)])
    row = cmp.summary.iloc[0]
    assert row.tiempo_ajuste_s >= 0 and row.pico_memoria_mb > 0
    assert "n_clusters=3" in row.parametros


def test_ari_heatmap_plot(tmp_path, blobs_df, blobs_settings):
    from src.visualization.clustering_plots import figure_path, plot_ari_heatmap
    cmp = compare_clusterings([_entry(a, blobs_df, blobs_settings) for a in ("kmeans", "birch")])
    path = plot_ari_heatmap(cmp.ari, "ARI", figure_path(tmp_path, "ari", blobs_settings), blobs_settings)
    assert path.exists() and path.stat().st_size > 500

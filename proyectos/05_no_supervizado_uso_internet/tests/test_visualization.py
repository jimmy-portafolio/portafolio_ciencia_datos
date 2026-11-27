"""Pruebas de los gráficos: se generan archivos válidos y se respetan las reglas de muestreo/formato."""

import numpy as np
import pytest

from src.algorithms.base import NOISE_LABEL
from src.interpretation.cluster_profiles import profile_clusters
from src.visualization import clustering_plots as cp
from src.visualization.projection import pcoa_2d, project_2d, sample_indices
from src.visualization.style import CATEGORICAL, color_of, overflow_note
from tests.conftest import fit_algorithm


def _profile(df, labels, used):
    return profile_clusters(df, labels, "kmeans", ["x1", "x2", "ingreso"], ["color", "forma", "nivel"],
                            {"nivel": ["bajo", "medio", "alto"]}, used)


def _nonempty(path):
    assert path.exists() and path.stat().st_size > 500
    return path


def test_sizes_scatter_and_distribution_plots(tmp_path, blobs_df, blobs_settings):
    algo, prepared, result = fit_algorithm("kmeans", blobs_df, blobs_settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    prof = _profile(blobs_df, result.labels, ["x1", "x2", "ingreso"])
    s = blobs_settings
    _nonempty(cp.plot_cluster_sizes(prof.sizes, "tamaños", cp.figure_path(tmp_path, "sizes", s), s))
    proj = project_2d(space, 5000, 42)
    assert proj.coords.shape == (len(blobs_df), 2) and not proj.sampled
    _nonempty(cp.plot_scatter(proj, result.labels, "dispersión", cp.figure_path(tmp_path, "scatter", s), s))
    _nonempty(cp.plot_variable_distributions(blobs_df, result.labels, prof, "variables",
                                             cp.figure_path(tmp_path, "vars", s), s, top_n=4))


def test_noise_is_drawn_and_scatter_samples(tmp_path, blobs_df, blobs_settings):
    algo, prepared, result = fit_algorithm("kmeans", blobs_df, blobs_settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    labels = result.labels.copy()
    labels[:10] = NOISE_LABEL
    proj = project_2d(space, 50, 42)
    assert proj.sampled and len(proj.index) == 50
    _nonempty(cp.plot_scatter(proj, labels, "con ruido", cp.figure_path(tmp_path, "noise", blobs_settings), blobs_settings))
    prof = _profile(blobs_df, labels, ["x1"])
    _nonempty(cp.plot_cluster_sizes(prof.sizes, "con ruido", cp.figure_path(tmp_path, "noise_sizes", blobs_settings), blobs_settings))


def test_image_format_follows_settings(tmp_path, blobs_settings):
    blobs_settings["visualization"]["image_format"] = "svg"
    assert cp.figure_path(tmp_path / "a", "x", blobs_settings).suffix == ".svg"


def test_dendrogram_and_kdistance(tmp_path, blobs_df, blobs_settings):
    from src.algorithms.clustering.hierarchical import linkage_matrix_from_model
    algo, prepared, result = fit_algorithm("hierarchical", blobs_df, blobs_settings)
    z = linkage_matrix_from_model(result.model)
    _nonempty(cp.plot_dendrogram(z, 3, "dendrograma", cp.figure_path(tmp_path, "dendro", blobs_settings), blobs_settings))
    algo2, prepared2, _ = fit_algorithm("dbscan", blobs_df, blobs_settings)
    _nonempty(cp.plot_k_distance(prepared2.X, 5, "euclidean", 2.0, "k-dist",
                                 cp.figure_path(tmp_path, "kdist", blobs_settings), blobs_settings, seed=1))


def test_pcoa_recovers_planar_configuration():
    rng = np.random.default_rng(0)
    pts = rng.normal(size=(30, 2))
    d = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    coords, explained = pcoa_2d(d, squared=False)
    d2 = np.linalg.norm(coords[:, None] - coords[None], axis=2)
    assert np.allclose(d, d2, atol=1e-6) and explained[0] + explained[1] == pytest.approx(1.0)


def test_sampling_is_reproducible():
    a, b = sample_indices(1000, 100, 7), sample_indices(1000, 100, 7)
    assert (a == b).all() and len(a) == 100 and (np.diff(a) > 0).all()


def test_palette_order_fixed_and_overflow_noted():
    assert color_of(0) == CATEGORICAL[0] and color_of(1) == CATEGORICAL[1]
    assert color_of(8) == color_of(20) != CATEGORICAL[0]
    assert overflow_note([0, 1, 2]) is None and "gris" in overflow_note([0, 9])


def test_kprototypes_scatter_uses_pcoa(tmp_path, blobs_df, blobs_settings):
    pytest.importorskip("kmodes")
    algo, prepared, result = fit_algorithm("kprototypes", blobs_df, blobs_settings)
    space = algo.evaluation_space(prepared, result, max_gb=1.0)
    proj = project_2d(space, 5000, 42)
    assert "PCoA" in proj.method
    _nonempty(cp.plot_scatter(proj, result.labels, "kproto", cp.figure_path(tmp_path, "kp", blobs_settings), blobs_settings))

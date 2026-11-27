"""Pruebas de la comparación entre métodos de reducción de dimensionalidad."""

from __future__ import annotations

import numpy as np
import pytest

from src.algorithms.dimensionality import get_dimensionality_class
from src.comparison.compare_representations import (
    RepresentationEntry, compare_representations, neighbor_overlap, render_comparison_markdown)
from src.evaluation.dimensionality_metrics import evaluate_dimensionality
from src.utils.settings import deep_merge
from src.validation.algorithm_requirements import ALGORITHMS
from tests.conftest import fit_reduction


@pytest.fixture
def dr_settings(blobs_settings):
    return deep_merge(blobs_settings, {"dimensionality_reduction": {
        "pca": {"enabled": True, "params": {"n_components": 2}},
        "truncated_svd": {"enabled": True, "params": {"n_components": 3}},
        "tsne": {"enabled": True, "params": {"n_components": 2, "perplexity": 20.0}}}})


def entries_for(algs, df, settings):
    out = []
    for a in algs:
        _, prepared, result = fit_reduction(a, df, settings)
        cls = get_dimensionality_class(a)
        ev = evaluate_dimensionality(result, prepared, cls, settings, 42)
        out.append(RepresentationEntry(a, ALGORITHMS[a].display_name, cls.linear, result, ev, prepared))
    return out


def test_comparison_lists_everything_and_never_picks_a_winner(blobs_df, dr_settings):
    cmp = compare_representations(entries_for(["pca", "truncated_svd", "tsne"], blobs_df, dr_settings), dr_settings, 42)
    assert list(cmp.summary["algoritmo"]) == ["pca", "truncated_svd", "tsne"]
    text = render_comparison_markdown(cmp, 10).lower()
    assert "no elige un mejor" in text
    assert "ganador" not in text and "ranking" not in text and "recomendado" not in text
    assert "best" not in cmp.metrics.columns


def test_metrics_table_has_dashes_where_a_measure_does_not_apply(blobs_df, dr_settings):
    cmp = compare_representations(entries_for(["pca", "tsne"], blobs_df, dr_settings), dr_settings, 42)
    m = cmp.metrics.set_index("algoritmo")
    assert np.isnan(m.loc["tsne", "reconstruction_r2"]) and not np.isnan(m.loc["pca", "reconstruction_r2"])
    assert np.isnan(m.loc["pca", "kl_divergence"]) and not np.isnan(m.loc["tsne", "kl_divergence"])
    assert "—" in render_comparison_markdown(cmp, 10)


def test_capabilities_columns(blobs_df, dr_settings):
    s = compare_representations(entries_for(["pca", "tsne"], blobs_df, dr_settings), dr_settings, 42).summary.set_index("algoritmo")
    assert bool(s.loc["pca", "reutilizable"]) and not bool(s.loc["tsne", "reutilizable"])
    assert bool(s.loc["tsne", "solo_fit_transform"]) and s.loc["pca", "tipo"] == "lineal"


def test_warnings_cover_the_comparability_problems(blobs_df, dr_settings):
    cmp = compare_representations(entries_for(["pca", "truncated_svd", "tsne"], blobs_df, dr_settings), dr_settings, 42)
    text = " ".join(cmp.warnings)
    assert "distinto número de dimensiones" in text           # 2, 3 y 2
    assert "no es equivalente" in text                        # PCA vs SVD
    assert "lineales y no lineales" in text
    assert "solo fit_transform" in text
    assert "NO usó estas columnas" in text                    # SVD usa categóricas, PCA no


def test_overlap_matrix_is_symmetric_with_unit_diagonal(blobs_df, dr_settings):
    ov = compare_representations(entries_for(["pca", "truncated_svd", "tsne"], blobs_df, dr_settings), dr_settings, 42).overlap
    np.testing.assert_allclose(ov.to_numpy(), ov.to_numpy().T)
    np.testing.assert_allclose(np.diag(ov.to_numpy()), 1.0)
    assert ((ov.to_numpy() >= 0) & (ov.to_numpy() <= 1)).all()


def test_neighbor_overlap_known_cases():
    rng = np.random.default_rng(0)
    z = rng.normal(size=(50, 3))
    assert neighbor_overlap(z, z, 5) == pytest.approx(1.0)
    assert neighbor_overlap(z, z * 7.0 + 3.0, 5) == pytest.approx(1.0)       # escalar/trasladar no cambia vecinos
    assert neighbor_overlap(z, rng.normal(size=(50, 3)), 5) < 0.3
    assert neighbor_overlap(z[:2], z[:2], 5) is None


def test_single_method_gets_a_notice(blobs_df, dr_settings):
    cmp = compare_representations(entries_for(["pca"], blobs_df, dr_settings), dr_settings, 42)
    assert any("Solo hay un método" in w for w in cmp.warnings)

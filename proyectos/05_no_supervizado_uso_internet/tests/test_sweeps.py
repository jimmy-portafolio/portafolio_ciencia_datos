"""Pruebas de los barridos de k y n_components (Fase 6)."""

from __future__ import annotations

import logging

import numpy as np
import pytest
from sklearn.metrics import silhouette_score

from src.algorithms.refit import fit_once
from src.algorithms.run_sweeps import _sweep_one
from src.comparison.sweeps import (
    CLUSTERING_K_PARAM, DR_COMPONENT_PARAM, STATUS_DONE, STATUS_SKIPPED, SweepResult, candidate_values,
    favourable_values, render_sweeps_report, variance_thresholds)
from tests.conftest import make_settings, prepared_for

LOGGER = logging.getLogger("test_sweeps")


# ------------------------------------------------------------------------------------ valores a probar
def test_candidate_values_for_clustering_are_limited_by_rows():
    s = make_settings(sweeps={"k_min": 2, "k_max": 8})
    assert candidate_values("clustering", s, 300) == [2, 3, 4, 5, 6, 7, 8]
    assert candidate_values("clustering", s, 5) == [2, 3, 4]              # k < n_filas
    assert candidate_values("clustering", s, 2) == []


def test_candidate_values_for_reduction_are_limited_by_columns():
    s = make_settings(sweeps={"n_components_max": 10})
    assert candidate_values("dimensionality_reduction", s, 300, n_features=4) == [1, 2, 3, 4]
    assert candidate_values("dimensionality_reduction", s, 300, n_features=50) == list(range(1, 11))


def test_only_algorithms_with_a_number_to_sweep_are_mapped():
    assert "dbscan" not in CLUSTERING_K_PARAM and "hdbscan" not in CLUSTERING_K_PARAM
    assert "tsne" not in DR_COMPONENT_PARAM and "umap" not in DR_COMPONENT_PARAM
    assert CLUSTERING_K_PARAM["gaussian_mixture"] == "n_components"


# ------------------------------------------------------------------------------------ con algoritmos reales
def test_kmeans_sweep_reproduces_the_single_fit_and_scikit_learn_silhouette(blobs_df, blobs_settings):
    s = make_settings(**{k: blobs_settings[k] for k in ("columns", "preparation", "validation", "clustering")},
                      sweeps={"k_min": 2, "k_max": 5})
    prepared = prepared_for("kmeans", blobs_df, s)
    sweep = _sweep_one("clustering", "kmeans", "n_clusters", prepared, s["clustering"]["kmeans"]["params"], s, LOGGER)
    assert sweep.status == STATUS_DONE and sweep.table["value"].tolist() == [2, 3, 4, 5]
    assert sweep.table["status"].eq("ajustado").all()
    # el barrido con k=3 coincide con un ajuste individual con los mismos parámetros y semilla
    single = fit_once("clustering", "kmeans", s["clustering"]["kmeans"]["params"], prepared, 42, s, evaluate=True)
    row3 = sweep.table[sweep.table["value"] == 3].iloc[0]
    assert row3["silhouette"] == pytest.approx(single.measures["silhouette"])
    assert row3["silhouette"] == pytest.approx(silhouette_score(prepared.X, single.result.labels))
    # en 3 grupos reales, Silhouette es máximo en k=3, pero el informe solo lo DESCRIBE
    fav = {f["measure"]: f["value"] for f in favourable_values(sweep)}
    assert fav["silhouette"] == 3 and fav["davies_bouldin"] == 3
    text = render_sweeps_report([sweep], s)
    assert "no es una recomendación" in text and "no elige ningún valor" in text
    assert "siempre baja al subir k" in text                    # aviso sobre la inercia


def test_gaussian_mixture_sweep_uses_n_components_and_reports_aic_bic(blobs_df, blobs_settings):
    s = make_settings(**{k: blobs_settings[k] for k in ("columns", "preparation", "validation", "clustering")},
                      sweeps={"k_min": 2, "k_max": 4})
    prepared = prepared_for("gaussian_mixture", blobs_df, s)
    sweep = _sweep_one("clustering", "gaussian_mixture", "n_components", prepared,
                       s["clustering"]["gaussian_mixture"]["params"], s, LOGGER)
    assert sweep.table["aic"].notna().all() and sweep.table["bic"].notna().all()


def test_hierarchical_with_distance_threshold_is_skipped_with_reason(blobs_df, blobs_settings):
    s = make_settings(**{k: blobs_settings[k] for k in ("columns", "preparation", "validation")},
                      clustering={"hierarchical": {"enabled": True, "params": {
                          "n_clusters": None, "distance_threshold": 5.0, "linkage": "ward"}}})
    prepared = prepared_for("hierarchical", blobs_df, s)
    sweep = _sweep_one("clustering", "hierarchical", "n_clusters", prepared,
                       s["clustering"]["hierarchical"]["params"], s, LOGGER)
    assert sweep.status == STATUS_SKIPPED and "distance_threshold" in sweep.reason


def test_pca_sweep_variance_is_monotone_and_thresholds_are_read_from_it(blobs_df, blobs_settings):
    s = make_settings(columns=blobs_settings["columns"], preparation=blobs_settings["preparation"],
                      validation={"min_rows": 10}, sweeps={"n_components_max": 10},
                      dimensionality_reduction={"pca": {"enabled": True, "params": {"n_components": 2}}})
    prepared = prepared_for("pca", blobs_df, s)
    sweep = _sweep_one("dimensionality_reduction", "pca", "n_components", prepared, {}, s, LOGGER)
    assert sweep.table["value"].tolist() == [1, 2, 3]                # solo hay 3 columnas numéricas
    var = sweep.table["explained_variance_ratio_total"].to_numpy(dtype=float)
    assert np.all(np.diff(var) >= -1e-12) and var[-1] == pytest.approx(1.0)
    thr = {t["threshold"]: t["min_components"] for t in variance_thresholds(sweep, [0.8, 0.9, 1.0])}
    assert thr[1.0] == 3 and thr[0.8] <= thr[0.9] <= 3
    assert favourable_values(sweep) == []                              # en reducción no se señala un «óptimo»
    assert "no hay un número «mejor»" in render_sweeps_report([sweep], s)


def test_invalid_values_are_reported_and_do_not_stop_the_sweep(blobs_df, blobs_settings):
    s = make_settings(columns=blobs_settings["columns"], preparation=blobs_settings["preparation"],
                      validation={"min_rows": 10}, sweeps={"n_components_max": 6},
                      dimensionality_reduction={"truncated_svd": {"enabled": True, "params": {
                          "n_components": 2, "algorithm": "arpack"}}})
    prepared = prepared_for("truncated_svd", blobs_df, s)
    n_cols = prepared.X.shape[1]
    sweep = _sweep_one("dimensionality_reduction", "truncated_svd", "n_components", prepared,
                       s["dimensionality_reduction"]["truncated_svd"]["params"], s, LOGGER)
    bad = sweep.table[sweep.table["status"] != "ajustado"]
    assert (sweep.table["value"].max() <= n_cols)
    # con arpack, n_components debe ser menor que el número de columnas: el valor igual a n_cols se rechaza
    if n_cols <= 6:
        assert not bad.empty and "arpack" in bad.iloc[0]["reason"]
    assert sweep.table["status"].eq("ajustado").sum() >= 2


def test_report_lists_skipped_algorithms_with_reason():
    sweep = SweepResult("clustering", "kmeans", "K-means", "n_clusters", STATUS_SKIPPED, reason="motivo de prueba")
    text = render_sweeps_report([sweep], make_settings())
    assert "No se barrió: motivo de prueba" in text


def test_sweep_table_has_no_ids_or_row_values(blobs_df, blobs_settings):
    s = make_settings(**{k: blobs_settings[k] for k in ("columns", "preparation", "validation", "clustering")},
                      sweeps={"k_min": 2, "k_max": 3})
    prepared = prepared_for("kmeans", blobs_df, s)
    sweep = _sweep_one("clustering", "kmeans", "n_clusters", prepared, s["clustering"]["kmeans"]["params"], s, LOGGER)
    blob = sweep.table.to_csv() + render_sweeps_report([sweep], s)
    assert "R0000" not in blob
    assert len(sweep.table) == 2


def test_prepared_matrix_is_not_modified_by_the_sweep(blobs_df, blobs_settings):
    s = make_settings(**{k: blobs_settings[k] for k in ("columns", "preparation", "validation", "clustering")},
                      sweeps={"k_min": 2, "k_max": 4})
    prepared = prepared_for("kmeans", blobs_df, s)
    dense = lambda m: m.toarray() if hasattr(m, "toarray") else np.asarray(m)      # noqa: E731
    before = dense(prepared.X).copy()
    _sweep_one("clustering", "kmeans", "n_clusters", prepared, s["clustering"]["kmeans"]["params"], s, LOGGER)
    np.testing.assert_array_equal(dense(prepared.X), before)

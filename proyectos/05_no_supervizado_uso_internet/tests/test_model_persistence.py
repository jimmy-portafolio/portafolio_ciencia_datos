"""Pruebas del guardado de modelos de clustering y de la asignación de observaciones nuevas."""

from __future__ import annotations

import joblib
import numpy as np
import pytest

from src.algorithms.base import NotSupportedError
from src.algorithms.persistence import FORMAT_VERSION, load_model_bundle, predict_new, save_model_bundle
from src.preparation.errors import PreparationError
from tests.conftest import fit_algorithm


def saved(algorithm, df, settings, tmp_path):
    algo, prepared, result = fit_algorithm(algorithm, df, settings)
    path = save_model_bundle(result, prepared.preparer, tmp_path / f"clustering_{algorithm}.joblib", "0.3.0-test")
    return path, prepared, result


def test_roundtrip_reproduces_assignments(blobs_df, blobs_settings, tmp_path):
    path, _, result = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    bundle = load_model_bundle(path)
    np.testing.assert_array_equal(predict_new(bundle, blobs_df), result.labels)


@pytest.mark.parametrize("algorithm", ["gaussian_mixture", "birch"])
def test_roundtrip_other_algorithms(algorithm, blobs_df, blobs_settings, tmp_path):
    path, _, result = saved(algorithm, blobs_df, blobs_settings, tmp_path)
    np.testing.assert_array_equal(predict_new(load_model_bundle(path), blobs_df), result.labels)


def test_new_rows_with_unseen_category_are_assigned_without_error(blobs_df, blobs_settings, tmp_path):
    bundle = load_model_bundle(saved("kmeans", blobs_df, blobs_settings, tmp_path)[0])
    new = blobs_df.head(4).copy()
    new["color"] = "COLOR_NUEVO"
    assert len(predict_new(bundle, new)) == 4


def test_new_rows_with_missing_values_are_rejected_not_imputed(blobs_df, blobs_settings, tmp_path):
    bundle = load_model_bundle(saved("kmeans", blobs_df, blobs_settings, tmp_path)[0])
    new = blobs_df.head(3).copy()
    new.loc[0, "x1"] = np.nan
    with pytest.raises(PreparationError, match="faltante"):
        predict_new(bundle, new)


def test_new_rows_with_missing_column_are_rejected(blobs_df, blobs_settings, tmp_path):
    bundle = load_model_bundle(saved("kmeans", blobs_df, blobs_settings, tmp_path)[0])
    with pytest.raises(PreparationError, match="Faltan columnas"):
        predict_new(bundle, blobs_df.drop(columns=["x1"]))


def test_bundle_contains_traceability_and_no_training_data(blobs_df, blobs_settings, tmp_path):
    path, _, result = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    bundle = joblib.load(path)
    assert bundle["format_version"] == FORMAT_VERSION and bundle["template_version"] == "0.3.0-test"
    assert bundle["algorithm"] == "kmeans" and bundle["family"] == "clustering"
    assert bundle["params_used"]["n_clusters"] == 3 and bundle["capabilities"]["has_predict"]
    assert {"numpy", "scikit-learn"} <= set(bundle["versions"])
    assert "labels" not in bundle and "X" not in bundle


@pytest.mark.parametrize("algorithm", ["hierarchical", "dbscan", "hdbscan"])
def test_non_reusable_algorithms_are_not_saved_as_models(algorithm, blobs_df, blobs_settings, tmp_path):
    algo, prepared, result = fit_algorithm(algorithm, blobs_df, blobs_settings)
    with pytest.raises(NotSupportedError, match="no es reutilizable"):
        save_model_bundle(result, prepared.preparer, tmp_path / "x.joblib", "t")
    assert not (tmp_path / "x.joblib").exists()


def test_predict_new_refuses_algorithms_without_predict(blobs_df, blobs_settings, tmp_path):
    path, _, _ = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    bundle = load_model_bundle(path)
    bundle["capabilities"] = dict(bundle["capabilities"], has_predict=False)
    bundle["algorithm"] = "dbscan"
    with pytest.raises(NotSupportedError, match="no dispone de predict"):
        predict_new(bundle, blobs_df)


def test_save_never_overwrites(blobs_df, blobs_settings, tmp_path):
    path, prepared, result = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        save_model_bundle(result, prepared.preparer, path, "t")
    assert path.read_bytes() == before


def test_version_mismatch_stops_loading(blobs_df, blobs_settings, tmp_path):
    path, _, _ = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    payload = joblib.load(path)
    payload["versions"]["scikit-learn"] = "0.0.1"
    joblib.dump(payload, path)
    with pytest.raises(PreparationError, match="scikit-learn: guardado 0.0.1"):
        load_model_bundle(path)
    assert load_model_bundle(path, strict_versions=False)["algorithm"] == "kmeans"


def test_unknown_format_is_rejected(blobs_df, blobs_settings, tmp_path):
    path, _, _ = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    payload = joblib.load(path)
    payload["format_version"] = 999
    joblib.dump(payload, path)
    with pytest.raises(PreparationError, match="formato"):
        load_model_bundle(path, strict_versions=False)


@pytest.mark.skipif(__import__("importlib").util.find_spec("kmodes") is None, reason="kmodes no está instalado")
def test_kprototypes_roundtrip(blobs_df, blobs_settings, tmp_path):
    from sklearn.metrics import adjusted_rand_score
    path, _, result = saved("kprototypes", blobs_df, blobs_settings, tmp_path)
    labels = predict_new(load_model_bundle(path), blobs_df)
    assert adjusted_rand_score(result.labels, labels) > 0.95


# ----------------------------------------------------------------- Fase 4: reducción de dimensionalidad
def _dr_settings(blobs_settings):
    from src.utils.settings import deep_merge
    return deep_merge(blobs_settings, {
        "dimensionality_reduction": {
            "pca": {"enabled": True, "params": {"n_components": 3}},
            "tsne": {"enabled": True, "params": {"n_components": 2, "perplexity": 20.0}},
            "nmf": {"enabled": True, "params": {"n_components": 2}},
            "truncated_svd": {"enabled": True, "params": {"n_components": 3}}},
        "preparation": {"algorithms": {"nmf": {"numeric_scaling": "minmax"}}}})


def _saved_dr(algorithm, df, settings, tmp_path):
    from tests.conftest import fit_reduction
    _, prepared, result = fit_reduction(algorithm, df, settings)
    path = save_model_bundle(result, prepared.preparer, tmp_path / f"dr_{algorithm}.joblib", "0.4.0-test")
    return path, prepared, result


@pytest.mark.parametrize("algorithm", ["pca", "truncated_svd"])
def test_dr_roundtrip_reproduces_embedding(algorithm, blobs_df, blobs_settings, tmp_path):
    from src.algorithms.persistence import transform_new
    path, _, result = _saved_dr(algorithm, blobs_df, _dr_settings(blobs_settings), tmp_path)
    bundle = load_model_bundle(path)
    assert bundle["family"] == "dimensionality_reduction"
    np.testing.assert_allclose(transform_new(bundle, blobs_df), result.embedding, atol=1e-6)


def test_tsne_is_not_saved_as_a_model(blobs_df, blobs_settings, tmp_path):
    from tests.conftest import fit_reduction
    _, prepared, result = fit_reduction("tsne", blobs_df, _dr_settings(blobs_settings))
    with pytest.raises(NotSupportedError, match="no es reutilizable"):
        save_model_bundle(result, prepared.preparer, tmp_path / "dr_tsne.joblib", "0.4.0-test")
    assert not (tmp_path / "dr_tsne.joblib").exists()


def test_transform_new_rejects_clustering_bundle(blobs_df, blobs_settings, tmp_path):
    from src.algorithms.persistence import transform_new
    bundle = load_model_bundle(saved("kmeans", blobs_df, blobs_settings, tmp_path)[0])
    with pytest.raises(NotSupportedError, match="reducción"):
        transform_new(bundle, blobs_df)


def test_nmf_new_data_with_negatives_is_stopped(blobs_df, blobs_settings, tmp_path):
    """NMF: la matriz de entrenamiento era ≥ 0; datos nuevos que producen negativos se rechazan, no se corrigen."""
    from src.algorithms.persistence import transform_new
    df = blobs_df.copy()
    df["x1"] -= df["x1"].min()
    df["x2"] -= df["x2"].min()
    path, _, _ = _saved_dr("nmf", df, _dr_settings(blobs_settings), tmp_path)
    bundle = load_model_bundle(path)
    assert transform_new(bundle, df.head(5)).shape == (5, 2)
    new = df.head(3).copy()
    new["x1"] = -100.0                                     # por debajo del mínimo del entrenamiento
    with pytest.raises(PreparationError, match="negativ"):
        transform_new(bundle, new)


def test_dr_new_rows_with_missing_values_are_rejected(blobs_df, blobs_settings, tmp_path):
    from src.algorithms.persistence import transform_new
    bundle = load_model_bundle(_saved_dr("pca", blobs_df, _dr_settings(blobs_settings), tmp_path)[0])
    new = blobs_df.head(3).copy()
    new.loc[0, "x1"] = np.nan
    with pytest.raises(PreparationError, match="faltante"):
        transform_new(bundle, new)


def test_umap_roundtrip_is_approximate(blobs_df, blobs_settings, tmp_path):
    pytest.importorskip("umap")
    from src.algorithms.persistence import transform_new
    from src.utils.settings import deep_merge
    s = deep_merge(_dr_settings(blobs_settings), {"dimensionality_reduction": {
        "umap": {"enabled": True, "params": {"n_components": 2, "n_neighbors": 10}}}})
    path, _, result = _saved_dr("umap", blobs_df, s, tmp_path)
    new = transform_new(load_model_bundle(path), blobs_df.head(10))
    assert new.shape == (10, 2)


# ---------------------------------------------------------------------------
# Fase 5: detección de anomalías
# ---------------------------------------------------------------------------
def _saved_anomaly(algorithm, df, settings, tmp_path, **params):
    from tests.conftest import fit_anomaly
    _, prepared, result = fit_anomaly(algorithm, df, settings, **params)
    path = save_model_bundle(result, prepared.preparer, tmp_path / f"anomaly_{algorithm}.joblib", "0.5.0-test")
    return path, prepared, result


@pytest.mark.parametrize("algorithm", ["isolation_forest", "one_class_svm", "elliptic_envelope"])
def test_anomaly_roundtrip_reproduces_scores(algorithm, anomaly_df, anomaly_settings, tmp_path):
    from src.algorithms.persistence import score_new
    path, _, result = _saved_anomaly(algorithm, anomaly_df, anomaly_settings, tmp_path)
    bundle = load_model_bundle(path)
    assert bundle["family"] == "anomaly_detection" and bundle["capabilities"]["has_score_samples"]
    out = score_new(bundle, anomaly_df)
    np.testing.assert_allclose(out["scores"], result.scores)
    assert out["threshold"] == pytest.approx(result.threshold)
    np.testing.assert_array_equal(out["is_anomaly"], result.is_anomaly)
    np.testing.assert_allclose(out["margin"], result.margin)


def test_lof_novelty_true_roundtrip_scores_new_rows(anomaly_df, anomaly_settings, tmp_path):
    from src.algorithms.persistence import score_new
    path, prepared, result = _saved_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, tmp_path,
                                            novelty=True)
    out = score_new(load_model_bundle(path), anomaly_df.head(10))
    assert out["scores"].shape == (10,) and out["threshold"] == pytest.approx(result.threshold)


def test_lof_novelty_false_is_not_saved_as_a_model(anomaly_df, anomaly_settings, tmp_path):
    from tests.conftest import fit_anomaly
    _, prepared, result = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, novelty=False)
    with pytest.raises(NotSupportedError):
        save_model_bundle(result, prepared.preparer, tmp_path / "x.joblib", "0.5.0-test")
    assert not (tmp_path / "x.joblib").exists()


def test_score_new_rejects_other_families(blobs_df, blobs_settings, tmp_path):
    from src.algorithms.persistence import score_new
    path, _, _ = saved("kmeans", blobs_df, blobs_settings, tmp_path)
    with pytest.raises(NotSupportedError, match="anomal"):
        score_new(load_model_bundle(path), blobs_df)


def test_anomaly_new_rows_with_missing_values_are_rejected_not_imputed(anomaly_df, anomaly_settings, tmp_path):
    from src.algorithms.persistence import score_new
    bundle = load_model_bundle(_saved_anomaly("isolation_forest", anomaly_df, anomaly_settings, tmp_path)[0])
    new = anomaly_df.head(3).copy()
    new.loc[0, "x1"] = np.nan
    with pytest.raises(PreparationError, match="faltante"):
        score_new(bundle, new)


def test_anomaly_bundle_has_traceability(anomaly_df, anomaly_settings, tmp_path):
    path, _, _ = _saved_anomaly("one_class_svm", anomaly_df, anomaly_settings, tmp_path)
    bundle = joblib.load(path)
    assert bundle["algorithm"] == "one_class_svm" and bundle["params_used"]["nu"] == 0.05
    assert bundle["capabilities"]["detection_mode"] == "outlier_and_novelty"
    assert {"numpy", "scikit-learn"} <= set(bundle["versions"])

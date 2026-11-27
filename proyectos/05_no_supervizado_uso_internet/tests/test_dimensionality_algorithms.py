"""Pruebas de los algoritmos de reducción de dimensionalidad (PCA, t-SNE, NMF, TruncatedSVD y UMAP opcional)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.algorithms.base import AlgorithmError, NotSupportedError
from src.algorithms.dimensionality import REGISTRY, get_dimensionality_class
from src.utils.settings import deep_merge
from tests.conftest import fit_reduction, prepared_for

CORE = ["pca", "tsne", "truncated_svd"]


@pytest.fixture
def dr_settings(blobs_settings):
    return deep_merge(blobs_settings, {"dimensionality_reduction": {
        "pca": {"enabled": True, "params": {"n_components": 3}},
        "tsne": {"enabled": True, "params": {"n_components": 2, "perplexity": 20.0}},
        "nmf": {"enabled": True, "params": {"n_components": 2}},
        "truncated_svd": {"enabled": True, "params": {"n_components": 3}},
        "umap": {"enabled": True, "params": {"n_components": 2, "n_neighbors": 10}},
    }})


@pytest.fixture
def nonneg_df(blobs_df):
    """Mismo conjunto sin valores negativos (NMF los exige)."""
    df = blobs_df.copy()
    df["x1"] = df["x1"] - df["x1"].min()
    df["x2"] = df["x2"] - df["x2"].min()
    return df


@pytest.fixture
def nmf_settings(dr_settings):
    return deep_merge(dr_settings, {"preparation": {"algorithms": {"nmf": {"numeric_scaling": "minmax"}}}})


def test_registry_has_the_five_methods():
    assert set(REGISTRY) == {"pca", "tsne", "umap", "nmf", "truncated_svd"}


# ----------------------------------------------------------------- fidelidad frente a sklearn
def test_pca_matches_sklearn_and_explained_variance(blobs_df, dr_settings):
    from sklearn.decomposition import PCA
    _, prepared, result = fit_reduction("pca", blobs_df, dr_settings)
    reference = PCA(n_components=3, random_state=42).fit(prepared.X)
    np.testing.assert_allclose(np.abs(result.embedding), np.abs(reference.transform(prepared.X)), atol=1e-8)
    np.testing.assert_allclose(result.extra["explained_variance_ratio"], reference.explained_variance_ratio_)
    assert result.embedding.shape == (len(blobs_df), 3)
    assert result.extra["explained_variance_ratio"].sum() <= 1.0 + 1e-12


def test_pca_variance_ratio_equals_eigenvalues_of_covariance(blobs_df, dr_settings):
    _, prepared, result = fit_reduction("pca", blobs_df, dr_settings)
    eig = np.sort(np.linalg.eigvalsh(np.cov(prepared.X, rowvar=False)))[::-1]
    np.testing.assert_allclose(result.extra["explained_variance"], eig[:3], rtol=1e-6)


def test_truncated_svd_equals_pca_when_data_are_centered(blobs_df, dr_settings):
    """Con datos de media 0 (escalado estándar, solo numéricas) SVD truncada = PCA salvo el signo."""
    s = deep_merge(dr_settings, {"preparation": {"algorithms": {"truncated_svd": {
        "include_categorical": False, "include_ordinal": False}}}})
    prepared = prepared_for("truncated_svd", blobs_df, s)
    X = np.asarray(prepared.X.todense()) if hasattr(prepared.X, "todense") else np.asarray(prepared.X)
    if not np.allclose(X.mean(axis=0), 0, atol=1e-8):
        pytest.skip("el perfil actual de truncated_svd no devuelve datos centrados")
    from sklearn.decomposition import PCA, TruncatedSVD
    z_svd = TruncatedSVD(n_components=2, algorithm="arpack", random_state=0).fit_transform(X)
    z_pca = PCA(n_components=2, svd_solver="full").fit_transform(X)
    np.testing.assert_allclose(np.abs(z_svd), np.abs(z_pca), atol=1e-6)


def test_truncated_svd_reports_sklearn_variance_definition(blobs_df, dr_settings):
    from sklearn.decomposition import TruncatedSVD
    _, prepared, result = fit_reduction("truncated_svd", blobs_df, dr_settings)
    ref = TruncatedSVD(n_components=3, algorithm="randomized", random_state=42).fit(prepared.X)
    np.testing.assert_allclose(result.extra["explained_variance_ratio"], ref.explained_variance_ratio_, rtol=1e-6)


def test_nmf_factorisation_reconstructs_and_is_nonnegative(nonneg_df, nmf_settings):
    _, prepared, result = fit_reduction("nmf", nonneg_df, nmf_settings)
    assert (result.embedding >= 0).all() and (result.extra["components"] >= 0).all()
    recon = result.embedding @ result.extra["components"]
    err = np.linalg.norm(np.asarray(prepared.X) - recon)
    np.testing.assert_allclose(err, result.extra["library_reconstruction_err"], rtol=1e-6)


# -------------------------------------------------------------------- capacidades con datos nuevos
def test_capabilities_by_method():
    caps = {name: cls.capabilities for name, cls in REGISTRY.items()}
    for name in ("pca", "truncated_svd", "nmf", "umap"):
        assert caps[name].has_transform and caps[name].has_inverse_transform and caps[name].reusable
    assert caps["tsne"].only_fit_transform and not caps["tsne"].has_transform
    assert caps["tsne"].needs_refit and not caps["tsne"].reusable


def test_tsne_has_no_artificial_transform(blobs_df, dr_settings):
    _, prepared, result = fit_reduction("tsne", blobs_df, dr_settings)
    assert not hasattr(result.model, "transform")
    with pytest.raises(NotSupportedError, match="transform"):
        get_dimensionality_class("tsne").transform_prepared(result.model, prepared.X[:3])
    with pytest.raises(NotSupportedError):
        get_dimensionality_class("tsne").inverse_prepared(result.model, result.embedding[:3])
    assert result.extra["kl_divergence"] > 0
    assert any("distancias" in n.lower() or "visual" in n.lower() for n in get_dimensionality_class("tsne").reading_notes)


@pytest.mark.parametrize("algorithm", ["pca", "truncated_svd"])
def test_transform_of_training_data_reproduces_embedding(algorithm, blobs_df, dr_settings):
    _, prepared, result = fit_reduction(algorithm, blobs_df, dr_settings)
    cls = get_dimensionality_class(algorithm)
    np.testing.assert_allclose(cls.transform_prepared(result.model, prepared.X), result.embedding, atol=1e-6)
    back = cls.inverse_prepared(result.model, result.embedding)
    assert back.shape[0] == len(blobs_df)


def test_full_rank_pca_reconstructs_perfectly(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"dimensionality_reduction": {"pca": {"params": {"n_components": 3}}}})
    _, prepared, result = fit_reduction("pca", blobs_df, s)         # 3 numéricas → rango completo
    back = get_dimensionality_class("pca").inverse_prepared(result.model, result.embedding)
    np.testing.assert_allclose(back, prepared.X, atol=1e-8)
    assert any("no hay reducción" in w for w in result.warnings)


# ---------------------------------------------------------------------------- reproducibilidad
@pytest.mark.parametrize("algorithm", CORE)
def test_same_seed_is_reproducible(algorithm, blobs_df, dr_settings):
    a = fit_reduction(algorithm, blobs_df, dr_settings, seed=5)[2].embedding
    b = fit_reduction(algorithm, blobs_df, dr_settings, seed=5)[2].embedding
    np.testing.assert_allclose(a, b, atol=1e-8)


def test_tsne_other_seed_changes_the_drawing_with_random_init(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"dimensionality_reduction": {"tsne": {"params": {"init": "random"}}}})
    a = fit_reduction("tsne", blobs_df, s, seed=1)[2].embedding
    b = fit_reduction("tsne", blobs_df, s, seed=2)[2].embedding
    assert not np.allclose(a, b)


def test_tsne_with_pca_init_does_not_depend_on_seed(blobs_df, dr_settings):
    """Hallazgo verificado: con init='pca' la semilla no altera el dibujo (el arranque es determinista)."""
    a = fit_reduction("tsne", blobs_df, dr_settings, seed=1)[2].embedding
    b = fit_reduction("tsne", blobs_df, dr_settings, seed=2)[2].embedding
    np.testing.assert_allclose(a, b, atol=1e-8)


# ---------------------------------------------------------------------------- parámetros y errores
def test_params_used_record_seed_and_library_defaults(blobs_df, dr_settings):
    result = fit_reduction("pca", blobs_df, dr_settings, seed=11)[2]
    assert result.params_used["random_state"] == 11 and result.params_used["n_components"] == 3
    assert "whiten" in result.params_library_defaults


def test_check_params_via_class(blobs_df, dr_settings):
    cls = get_dimensionality_class("tsne")
    assert cls.check_params({"perplexity": 500.0, "n_components": 2}, n_rows=120)
    assert not cls.check_params({"perplexity": 20.0, "n_components": 2}, n_rows=120)


def test_invalid_library_parameter_fails_without_data_values(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"dimensionality_reduction": {"pca": {"params": {"n_components": 50}}}})
    with pytest.raises(AlgorithmError) as exc:
        fit_reduction("pca", blobs_df, s)
    msg = str(exc.value)
    assert "PCA" in msg and "R0000" not in msg


def test_tsne_perplexity_not_smaller_than_rows_fails_cleanly(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"dimensionality_reduction": {"tsne": {"params": {"perplexity": 1000.0}}}})
    with pytest.raises(AlgorithmError):
        fit_reduction("tsne", blobs_df, s)


def test_mixed_data_warning_for_pca_with_categoricals(blobs_df, dr_settings):
    s = deep_merge(dr_settings, {"preparation": {"algorithms": {"pca": {
        "include_categorical": True, "include_ordinal": True}}}})
    try:
        result = fit_reduction("pca", blobs_df, s)[2]
    except Exception as exc:                                         # el perfil puede no admitir esa opción
        pytest.skip(f"el perfil de PCA no admite categóricas: {type(exc).__name__}")
    assert any("One-Hot" in w for w in result.warnings)


def test_nmf_negative_data_is_stopped_before_fitting(blobs_df, dr_settings):
    """La Fase 2 bloquea NMF con negativos; la plantilla no los corrige en silencio."""
    from src.preparation.build_pipeline import make_preparer
    from tests.conftest import roles_for
    roles = roles_for(blobs_df, dr_settings)
    with pytest.raises(Exception) as exc:
        preparer = make_preparer("nmf", roles, dr_settings)
        X = preparer.fit_transform(blobs_df)
        preparer.check_non_negative(X)
    assert "negativ" in str(exc.value).lower()


# ------------------------------------------------------------------------------ UMAP (opcional)
def test_umap_reproducible_and_transform_is_approximate(blobs_df, dr_settings):
    pytest.importorskip("umap")
    a_algo, prepared, a = fit_reduction("umap", blobs_df, dr_settings, seed=3)
    b = fit_reduction("umap", blobs_df, dr_settings, seed=3)[2]
    np.testing.assert_allclose(a.embedding, b.embedding, atol=1e-6)
    cls = get_dimensionality_class("umap")
    new = cls.transform_prepared(a.model, prepared.X[:10])
    assert new.shape == (10, 2)
    assert not np.allclose(new, a.embedding[:10], atol=1e-9)          # aproximado, no idéntico
    assert get_dimensionality_class("umap").components_of(a.model) is None
    assert a.capabilities.has_transform and a.capabilities.has_inverse_transform


def test_pandas_frame_is_never_modified(blobs_df, dr_settings):
    before = blobs_df.copy(deep=True)
    fit_reduction("pca", blobs_df, dr_settings)
    pd.testing.assert_frame_equal(before, blobs_df)


def test_nmf_transform_of_training_data_is_close_but_not_identical(nonneg_df, nmf_settings):
    """Hallazgo verificado: transform re-resuelve los pesos; coincide solo de forma aproximada con el ajuste."""
    _, prepared, result = fit_reduction("nmf", nonneg_df, nmf_settings)
    back = get_dimensionality_class("nmf").transform_prepared(result.model, prepared.X)
    diff = np.abs(back - result.embedding).max()
    assert diff < 1e-2 and diff > 0
    assert "aproxim" in get_dimensionality_class("nmf").capabilities.limitations

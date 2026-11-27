"""Pruebas del guardado (joblib) de preparadores y de la exportación opcional de la matriz."""

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
import pytest
import scipy.sparse as sp

from src.preparation.build_pipeline import make_preparer
from src.preparation.column_roles import build_id_frame
from src.preparation.errors import PreparationError
from src.preparation.persistence import FORMAT_VERSION, export_prepared_matrix, load_preparer, save_preparer
from tests.conftest import roles_for


def fitted(algorithm, df, settings):
    prep = make_preparer(algorithm, roles_for(df, settings), settings)
    prep.fit(df)
    return prep


def dense(X):
    return X.toarray() if sp.issparse(X) else np.asarray(X)


# ------------------------------------------------------------------ guardar / cargar
def test_roundtrip_gives_identical_transformation(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kmeans", clean_df, settings_for_clean_df)
    path = save_preparer(prep, tmp_path / "preparation_kmeans.joblib", "0.2.0-test")
    loaded = load_preparer(path)["preparer"]
    np.testing.assert_allclose(dense(loaded.transform(clean_df)), dense(prep.transform(clean_df)))
    assert loaded.get_feature_names_out() == prep.get_feature_names_out()


def test_roundtrip_of_mixed_preparer(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kprototypes", clean_df, settings_for_clean_df)
    loaded = load_preparer(save_preparer(prep, tmp_path / "kp.joblib", "t"))["preparer"]
    a, b = prep.transform(clean_df), loaded.transform(clean_df)
    assert (a.X == b.X).all() and a.categorical_indices == b.categorical_indices
    assert loaded.gamma_ == prep.gamma_


def test_payload_contains_traceability_metadata(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kmeans", clean_df, settings_for_clean_df)
    payload = load_preparer(save_preparer(prep, tmp_path / "p.joblib", "0.2.0-test"))
    assert payload["template_version"] == "0.2.0-test" and payload["algorithm"] == "kmeans"
    assert payload["format_version"] == FORMAT_VERSION
    assert {"numpy", "pandas", "scipy", "scikit-learn", "joblib"} <= set(payload["versions"])
    assert payload["schema"].keys() == prep.schema_.keys() and payload["trace"]["algorithm"] == "kmeans"


def test_save_never_overwrites(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kmeans", clean_df, settings_for_clean_df)
    path = save_preparer(prep, tmp_path / "p.joblib", "t")
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        save_preparer(prep, path, "t")
    assert path.read_bytes() == original


def test_cannot_save_an_unfitted_preparer(clean_df, settings_for_clean_df, tmp_path):
    prep = make_preparer("kmeans", roles_for(clean_df, settings_for_clean_df), settings_for_clean_df)
    with pytest.raises(PreparationError, match="aún no se ajustó"):
        save_preparer(prep, tmp_path / "p.joblib", "t")
    assert not (tmp_path / "p.joblib").exists()


def test_save_creates_missing_folders(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kmeans", clean_df, settings_for_clean_df)
    assert save_preparer(prep, tmp_path / "a" / "b" / "p.joblib", "t").exists()


# ----------------------------------------------------------------- versiones
def _tamper(path, **changes):
    payload = joblib.load(path)
    payload.update(changes)
    joblib.dump(payload, path)


def test_version_mismatch_stops_loading_by_default(clean_df, settings_for_clean_df, tmp_path):
    path = save_preparer(fitted("kmeans", clean_df, settings_for_clean_df), tmp_path / "p.joblib", "t")
    payload = joblib.load(path)
    payload["versions"]["scikit-learn"] = "0.0.1"
    joblib.dump(payload, path)
    with pytest.raises(PreparationError, match="scikit-learn: guardado 0.0.1"):
        load_preparer(path)
    # Bajo responsabilidad del usuario, se permite explícitamente.
    assert load_preparer(path, strict_versions=False)["algorithm"] == "kmeans"


def test_unknown_format_version_is_rejected(clean_df, settings_for_clean_df, tmp_path):
    path = save_preparer(fitted("kmeans", clean_df, settings_for_clean_df), tmp_path / "p.joblib", "t")
    _tamper(path, format_version=999)
    with pytest.raises(PreparationError, match="formato"):
        load_preparer(path, strict_versions=False)


# ------------------------------------------------------------ exportar la matriz
def _ids(df, settings):
    return build_id_frame(df, roles_for(df, settings))


def test_export_sparse_matrix(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kmeans", clean_df, settings_for_clean_df)
    X = prep.transform(clean_df)
    paths = export_prepared_matrix(prep, X, _ids(clean_df, settings_for_clean_df), tmp_path / "audit")
    assert paths["matrix"].suffix == ".npz"
    np.testing.assert_allclose(sp.load_npz(paths["matrix"]).toarray(), X.toarray())
    feats = pd.read_csv(paths["features"])
    assert list(feats.columns) == ["feature", "source_column"] and len(feats) == X.shape[1]
    assert len(pd.read_csv(paths["row_ids"], dtype=str)) == len(clean_df)


def test_export_dense_matrix(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("pca", clean_df, settings_for_clean_df)
    X = prep.transform(clean_df)
    paths = export_prepared_matrix(prep, X, _ids(clean_df, settings_for_clean_df), tmp_path)
    np.testing.assert_allclose(np.load(paths["matrix"])["X"], X)


def test_export_mixed_matrix_as_csv(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("kprototypes", clean_df, settings_for_clean_df)
    data = prep.transform(clean_df)
    paths = export_prepared_matrix(prep, data, _ids(clean_df, settings_for_clean_df), tmp_path)
    back = pd.read_csv(paths["matrix"])
    assert list(back.columns) == prep.feature_names_ and len(back) == len(clean_df)


def test_export_keeps_leading_zeros_in_ids(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("pca", clean_df, settings_for_clean_df)
    paths = export_prepared_matrix(prep, prep.transform(clean_df), _ids(clean_df, settings_for_clean_df), tmp_path)
    assert pd.read_csv(paths["row_ids"], dtype=str)["id"].iloc[0] == "00000"


def test_export_never_overwrites(clean_df, settings_for_clean_df, tmp_path):
    prep = fitted("pca", clean_df, settings_for_clean_df)
    X, ids = prep.transform(clean_df), _ids(clean_df, settings_for_clean_df)
    export_prepared_matrix(prep, X, ids, tmp_path)
    with pytest.raises(FileExistsError):
        export_prepared_matrix(prep, X, ids, tmp_path)

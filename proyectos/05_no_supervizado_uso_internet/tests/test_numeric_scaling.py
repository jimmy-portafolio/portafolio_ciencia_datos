"""Pruebas de los escaladores y del multiplicador de pesos."""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler

from src.preparation.numeric_scaling import ScaleBy, ToDense, make_scaler


@pytest.mark.parametrize("name, cls", [("standard", StandardScaler), ("minmax", MinMaxScaler),
                                       ("robust", RobustScaler)])
def test_make_scaler_returns_expected_class(name, cls):
    assert isinstance(make_scaler(name), cls)


def test_make_scaler_none_returns_none():
    assert make_scaler("none") is None


def test_make_scaler_unknown_name():
    with pytest.raises(ValueError):
        make_scaler("logaritmo")


def test_scale_by_multiplies_dense_and_sparse():
    X = np.array([[1.0, 2.0], [3.0, 4.0]])
    np.testing.assert_allclose(ScaleBy(2.5).fit_transform(X), X * 2.5)
    out = ScaleBy(2.5).fit_transform(sp.csr_matrix(X))
    assert sp.issparse(out)
    np.testing.assert_allclose(out.toarray(), X * 2.5)


@pytest.mark.parametrize("bad", [0, -1, "2", None])
def test_scale_by_rejects_invalid_weights(bad):
    with pytest.raises(ValueError):
        ScaleBy(bad).fit(np.ones((2, 2)))


def test_stateless_steps_work_inside_a_pipeline():
    """Regresión: sin atributo `*_` scikit-learn los trataba como no ajustados (NotFittedError)."""
    X = np.arange(6, dtype=float).reshape(3, 2)
    pipe = Pipeline([("w", ScaleBy(2.0)), ("d", ToDense())]).fit(X)
    np.testing.assert_allclose(pipe.transform(X), X * 2.0)


def test_to_dense_converts_sparse():
    X = sp.csr_matrix(np.eye(3))
    out = ToDense().fit_transform(X)
    assert isinstance(out, np.ndarray) and out.shape == (3, 3)

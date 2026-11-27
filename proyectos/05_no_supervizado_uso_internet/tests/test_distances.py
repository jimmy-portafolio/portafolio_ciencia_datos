"""Pruebas de las matrices de distancia (Gower, K-Prototypes, K-Modes)."""

from __future__ import annotations

import importlib.util

import numpy as np
import pytest

from src.algorithms.distances import (
    check_distance_matrix_memory, gower_distance_matrix, kprototypes_dissimilarity_matrix,
    matching_dissimilarity_matrix,
)
from src.preparation.adapters.kprototypes_adapter import MixedData
from src.preparation.errors import PreparationError


def mixed(num, cat):
    num = np.asarray(num, dtype=float).reshape(len(cat), -1) if len(num) else np.empty((len(cat), 0))
    cat = np.asarray(cat, dtype=object).reshape(len(cat), -1)
    x = np.empty((len(cat), num.shape[1] + cat.shape[1]), dtype=object)
    x[:, :num.shape[1]] = num
    x[:, num.shape[1]:] = cat
    return MixedData(X=x, X_numeric=num, X_categorical=cat,
                     numeric_columns=[f"n{i}" for i in range(num.shape[1])],
                     categorical_columns=[f"c{i}" for i in range(cat.shape[1])],
                     categorical_indices=list(range(num.shape[1], x.shape[1])))


# ---------------------------------------------------------------------------- Gower
def test_gower_hand_computed_example():
    # variables: edad (rango 10), color. Observaciones: (0,rojo), (10,azul), (5,rojo)
    data = mixed([[0], [10], [5]], [["rojo"], ["azul"], ["rojo"]])
    d = gower_distance_matrix(data)
    # d(0,1) = (|0-10|/10 + 1) / 2 = 1.0 ; d(0,2) = (0.5 + 0)/2 = 0.25 ; d(1,2) = (0.5 + 1)/2 = 0.75
    np.testing.assert_allclose(d, [[0, 1.0, 0.25], [1.0, 0, 0.75], [0.25, 0.75, 0]])


def test_gower_matches_naive_implementation():
    rng = np.random.default_rng(0)
    n = 30
    num = rng.normal(size=(n, 3)) * [1, 100, 0.01]
    cat = rng.choice(list("abc"), size=(n, 2))
    data = mixed(num, cat)
    d = gower_distance_matrix(data)
    ranges = num.max(axis=0) - num.min(axis=0)
    for i in range(0, n, 7):
        for j in range(n):
            expected = (np.sum(np.abs(num[i] - num[j]) / ranges) + np.sum(cat[i] != cat[j])) / 5
            assert d[i, j] == pytest.approx(expected)


def test_gower_properties():
    rng = np.random.default_rng(1)
    data = mixed(rng.normal(size=(25, 2)), rng.choice(list("xy"), size=(25, 1)))
    d = gower_distance_matrix(data)
    assert np.allclose(d, d.T) and np.allclose(np.diag(d), 0)
    assert d.min() >= 0 and d.max() <= 1


def test_gower_constant_numeric_variable_contributes_zero():
    data = mixed([[5], [5], [5]], [["a"], ["b"], ["a"]])
    d = gower_distance_matrix(data)
    # solo cuenta la categórica; se promedia entre las 2 variables (la constante aporta 0)
    assert d[0, 1] == pytest.approx(0.5) and d[0, 2] == 0


def test_gower_numeric_only_and_categorical_only():
    data = MixedData(X=np.array([[0.0], [10.0]], dtype=object), X_numeric=np.array([[0.0], [10.0]]),
                     X_categorical=np.empty((2, 0), dtype=object), numeric_columns=["n"], categorical_columns=[],
                     categorical_indices=[])
    assert gower_distance_matrix(data)[0, 1] == pytest.approx(1.0)
    cat = mixed([], [["a", "x"], ["a", "y"]])
    assert gower_distance_matrix(cat)[0, 1] == pytest.approx(0.5)


def test_gower_does_not_depend_on_row_order():
    rng = np.random.default_rng(2)
    num, cat = rng.normal(size=(20, 2)), rng.choice(list("ab"), size=(20, 1))
    perm = rng.permutation(20)
    d1 = gower_distance_matrix(mixed(num, cat))
    d2 = gower_distance_matrix(mixed(num[perm], cat[perm]))
    np.testing.assert_allclose(d1[np.ix_(perm, perm)], d2)


def test_memory_limit_stops_before_allocating():
    with pytest.raises(PreparationError, match="GB"):
        check_distance_matrix_memory(100_000, max_gb=1.0)
    data = mixed(np.zeros((5, 1)), [["a"]] * 5)
    with pytest.raises(PreparationError, match="Gower"):
        gower_distance_matrix(data, max_gb=1e-12)


# ------------------------------------------------------------- K-Prototypes / K-Modes
def test_kprototypes_dissimilarity_matches_naive():
    rng = np.random.default_rng(3)
    num, cat = rng.normal(size=(15, 2)), rng.choice(list("abc"), size=(15, 2))
    d = kprototypes_dissimilarity_matrix(mixed(num, cat), gamma=0.7)
    for i in range(15):
        for j in range(15):
            expected = np.sum((num[i] - num[j]) ** 2) + 0.7 * np.sum(cat[i] != cat[j])
            assert d[i, j] == pytest.approx(expected)
    assert np.allclose(np.diag(d), 0) and np.allclose(d, d.T)


def test_matching_dissimilarity_counts_differences():
    cat = np.array([["a", "x"], ["a", "y"], ["b", "y"]], dtype=object)
    np.testing.assert_array_equal(matching_dissimilarity_matrix(cat), [[0, 1, 2], [1, 0, 1], [2, 1, 0]])


@pytest.mark.skipif(importlib.util.find_spec("kmodes") is None, reason="kmodes no está instalado")
def test_dissimilarities_equal_the_ones_used_by_kmodes():
    """Verifica contra las funciones reales de `kmodes`, no contra una suposición."""
    from kmodes.util.dissim import euclidean_dissim, matching_dissim
    rng = np.random.default_rng(4)
    num, cat = rng.normal(size=(12, 3)), rng.choice(list("abc"), size=(12, 2))
    d = kprototypes_dissimilarity_matrix(mixed(num, cat), gamma=0.9)
    for i in range(12):
        for j in range(12):
            expected = euclidean_dissim(num[i:i + 1], num[j:j + 1])[0] + 0.9 * matching_dissim(cat[i:i + 1], cat[j])[0]
            assert d[i, j] == pytest.approx(expected)

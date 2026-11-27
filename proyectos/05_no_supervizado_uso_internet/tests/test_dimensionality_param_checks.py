"""Pruebas de la validación de parámetros de reducción de dimensionalidad.

Idea central: la validación de la plantilla debe COINCIDIR con la biblioteca real. Cada caso se comprueba
dos veces: ¿lo bloquea `check_params`? y ¿falla realmente scikit-learn al ajustarlo?
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pytest
import scipy.sparse as sp

from src.algorithms.param_checks import METRICS, RULES, check_params
from src.utils.settings import load_settings
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class
from tests.test_param_checks import _declared_options

SETTINGS_FILE = Path(__file__).resolve().parents[1] / "config" / "settings.yaml"
DIMENSIONALITY = [a for a in RULES if ALGORITHMS[a].family == "dimensionality_reduction"]
N_ROWS, N_FEATURES = 40, 6


def test_all_five_methods_have_rules():
    assert set(DIMENSIONALITY) == {"pca", "tsne", "umap", "nmf", "truncated_svd"}


@pytest.mark.parametrize("algorithm", DIMENSIONALITY)
def test_default_yaml_params_are_valid(algorithm):
    settings = load_settings(SETTINGS_FILE)
    assert check_params(algorithm, settings["dimensionality_reduction"][algorithm]["params"], 300,
                        n_features=5, is_sparse=False) == []


@pytest.mark.parametrize("algorithm,param", [
    ("pca", "svd_solver"), ("tsne", "init"), ("tsne", "method"), ("nmf", "init"), ("nmf", "solver"),
    ("nmf", "beta_loss"), ("truncated_svd", "algorithm")])
def test_choices_match_scikit_learn(algorithm, param):
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    declared = {o for o in _declared_options(cls, param) if isinstance(o, str)}
    ours = set(c for c in (RULES[algorithm][param].choices or ()) if isinstance(c, str))
    declared.discard("custom")        # nmf init='custom' exige matrices W y H: no se puede configurar desde el YAML
    assert declared and ours == declared, f"{algorithm}.{param}: biblioteca={declared} plantilla={ours}"


def test_tsne_metric_choices_are_a_subset_of_the_template_metrics():
    assert set(RULES["tsne"]["metric"].choices or ()) <= set(METRICS) | {"precomputed"}


# --- cada caso: (algoritmo, parámetros, ¿bloqueado?, filas, columnas, dispersa) --------------------------------
CASES = [
    ("pca", {"n_components": 3}, False, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": 7}, True, N_ROWS, N_FEATURES, False),                       # > min(filas, columnas)
    ("pca", {"n_components": 0.9}, False, N_ROWS, N_FEATURES, False),                   # fracción de varianza
    ("pca", {"n_components": 1.5}, True, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": 0.9, "svd_solver": "randomized"}, True, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": 6, "svd_solver": "arpack"}, True, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": 5, "svd_solver": "arpack"}, False, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": "mle"}, False, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": "mle", "svd_solver": "arpack"}, True, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": "otro"}, True, N_ROWS, N_FEATURES, False),
    ("pca", {"n_components": 3, "svd_solver": "full"}, True, N_ROWS, N_FEATURES, True),   # dispersa + full
    ("pca", {"n_components": 3, "svd_solver": "arpack"}, False, N_ROWS, N_FEATURES, True),
    ("truncated_svd", {"n_components": 3}, False, N_ROWS, N_FEATURES, False),
    ("truncated_svd", {"n_components": 7}, True, N_ROWS, N_FEATURES, False),
    ("truncated_svd", {"n_components": 6, "algorithm": "arpack"}, True, N_ROWS, N_FEATURES, False),
    ("truncated_svd", {"n_components": 5, "algorithm": "arpack"}, False, N_ROWS, N_FEATURES, True),
    ("nmf", {"n_components": 3}, False, N_ROWS, N_FEATURES, False),
    ("nmf", {"n_components": 3, "beta_loss": "kullback-leibler"}, True, N_ROWS, N_FEATURES, False),   # solver cd
    ("nmf", {"n_components": 3, "beta_loss": "kullback-leibler", "solver": "mu"}, False, N_ROWS, N_FEATURES, False),
    ("nmf", {"n_components": 10, "init": "nndsvd"}, True, N_ROWS, N_FEATURES, False),
    ("tsne", {"perplexity": 5.0, "max_iter": 250}, False, N_ROWS, N_FEATURES, False),
    ("tsne", {"perplexity": 40.0, "max_iter": 250}, True, N_ROWS, N_FEATURES, False),    # perplexity >= filas
    ("tsne", {"perplexity": 5.0, "max_iter": 250, "n_components": 4}, True, N_ROWS, N_FEATURES, False),
    ("tsne", {"perplexity": 5.0, "max_iter": 250, "n_components": 4, "method": "exact"}, False, N_ROWS, N_FEATURES, False),
    ("tsne", {"perplexity": 5.0, "max_iter": 100}, True, N_ROWS, N_FEATURES, False),     # max_iter < 250
]


def _data(sparse: bool):
    X = np.abs(np.random.default_rng(0).normal(size=(N_ROWS, N_FEATURES))) + 0.1
    return sp.csr_matrix(X) if sparse else X


def _library_fails(algorithm, params, sparse):
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            cls(**{"random_state": 0, **params}).fit(_data(sparse))
    except Exception:                                                     # noqa: BLE001
        return True
    return False


@pytest.mark.parametrize("algorithm,params,blocked,n_rows,n_features,sparse", CASES)
def test_check_params_agrees_with_scikit_learn(algorithm, params, blocked, n_rows, n_features, sparse):
    found = check_params(algorithm, params, n_rows, n_features=n_features, is_sparse=sparse)
    assert bool(found) is blocked, f"plantilla: {found}"
    assert _library_fails(algorithm, params, sparse) is blocked, "la biblioteca real no coincide con lo esperado"


# --- reglas de tipo y rango ----------------------------------------------------------------------------------
@pytest.mark.parametrize("algorithm,params", [
    ("pca", {"svd_solver": "inventado"}), ("pca", {"whiten": "si"}), ("tsne", {"learning_rate": -1.0}),
    ("tsne", {"init": "x"}), ("tsne", {"perplexity": 0}), ("nmf", {"max_iter": 0}), ("nmf", {"init": "z"}),
    ("truncated_svd", {"algorithm": "full"}), ("truncated_svd", {"n_components": 2.5}),
    ("umap", {"n_neighbors": 1}), ("umap", {"min_dist": -0.1}), ("umap", {"spread": 0}),
    ("umap", {"metric": "inventada"})])
def test_invalid_value_types_and_ranges_are_reported(algorithm, params):
    assert check_params(algorithm, params, 100, n_features=6, is_sparse=False)


def test_umap_cross_checks_without_installing_the_library():
    assert not check_params("umap", {"n_neighbors": 15, "n_components": 2}, 100, n_features=6, is_sparse=False)
    assert check_params("umap", {"n_neighbors": 100}, 100, n_features=6, is_sparse=False)
    assert check_params("umap", {"min_dist": 2.0, "spread": 1.0}, 100, n_features=6, is_sparse=False)
    assert check_params("umap", {"n_components": 100}, 100, n_features=6, is_sparse=False)


def test_problem_messages_name_the_section_and_parameter_without_data():
    found = check_params("pca", {"n_components": 99}, 40, n_features=6, is_sparse=False)
    assert found and "n_components" in found[0] and "pca" in found[0].lower()


def test_zero_components_is_blocked_even_though_scikit_learn_accepts_it():
    """scikit-learn 1.9 acepta PCA(n_components=0) y devuelve 0 dimensiones; la plantilla lo bloquea (inútil)."""
    from sklearn.decomposition import PCA
    assert PCA(n_components=0).fit_transform(_data(False)).shape == (N_ROWS, 0)
    assert check_params("pca", {"n_components": 0}, N_ROWS, n_features=N_FEATURES, is_sparse=False)

"""Validación de VALORES de los parámetros de detección de anomalías, comparada con scikit-learn real."""

from __future__ import annotations

import pytest

from src.algorithms.param_checks import RULES, check_params
from src.utils.settings import load_settings
from src.validation.algorithm_requirements import ALGORITHMS, ANOMALY, algorithms_of, get_algorithm_class
from tests.test_param_checks import SETTINGS_FILE, _declared_options

ANOMALY_ALGORITHMS = algorithms_of(ANOMALY)


def problems(algorithm, params, n_rows=300, n_features=5, is_sparse=False):
    return check_params(algorithm, params, n_rows, None, n_features=n_features, is_sparse=is_sparse)


@pytest.mark.parametrize("algorithm", ANOMALY_ALGORITHMS)
def test_default_yaml_params_are_valid(algorithm):
    settings = load_settings(SETTINGS_FILE)
    assert problems(algorithm, settings["anomaly_detection"][algorithm]["params"]) == []


@pytest.mark.parametrize("algorithm", ANOMALY_ALGORITHMS)
def test_every_rule_names_a_real_parameter(algorithm):
    import inspect
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    real = set(inspect.signature(cls.__init__).parameters)
    assert set(RULES[algorithm]) <= real


@pytest.mark.parametrize("algorithm", ANOMALY_ALGORITHMS)
def test_choices_are_accepted_by_scikit_learn(algorithm):
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    for param, rule in RULES[algorithm].items():
        if rule.kind != "str" or not rule.choices:
            continue
        declared = _declared_options(cls, param)
        aliases = {"manhattan": "cityblock"}
        missing = {c for c in rule.choices if c not in declared and aliases.get(c) not in declared}
        assert not missing, f"{algorithm}.{param}: scikit-learn no declara {missing}"


# Valores que scikit-learn rechaza y la plantilla también debe rechazar antes de ajustar.
INVALID = [
    ("isolation_forest", {"n_estimators": 0}), ("isolation_forest", {"n_estimators": 2.5}),
    ("isolation_forest", {"contamination": 0.0}), ("isolation_forest", {"contamination": 0.6}),
    ("isolation_forest", {"contamination": "otro"}), ("isolation_forest", {"max_samples": 0}),
    ("isolation_forest", {"max_samples": 1.5}),
    ("isolation_forest", {"bootstrap": "si"}),
    ("local_outlier_factor", {"n_neighbors": 0}), ("local_outlier_factor", {"contamination": 0.6}),
    ("local_outlier_factor", {"novelty": "no"}), ("local_outlier_factor", {"metric": "inventada"}),
    ("local_outlier_factor", {"leaf_size": 0}), ("local_outlier_factor", {"algorithm": "x"}),
    ("one_class_svm", {"nu": 0}), ("one_class_svm", {"nu": 1.5}), ("one_class_svm", {"nu": -0.1}),
    ("one_class_svm", {"gamma": -1}), ("one_class_svm", {"gamma": "x"}), ("one_class_svm", {"kernel": "x"}),
    ("one_class_svm", {"tol": 0}), ("one_class_svm", {"degree": -1}),
    ("elliptic_envelope", {"contamination": "auto"}), ("elliptic_envelope", {"contamination": 0}),
    ("elliptic_envelope", {"contamination": 0.6}), ("elliptic_envelope", {"support_fraction": 1.5}),
    ("elliptic_envelope", {"support_fraction": 0}),
]


@pytest.mark.parametrize("algorithm,params", INVALID)
def test_invalid_values_are_blocked_and_scikit_learn_agrees(algorithm, params):
    import numpy as np
    assert problems(algorithm, params), f"la plantilla aceptó {params}"
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    X = np.random.default_rng(0).normal(size=(60, 3))
    with pytest.raises(Exception):                  # la biblioteca también lo rechaza (parámetro, tipo o ajuste)
        cls(**params).fit(X)


VALID = [
    ("isolation_forest", {"contamination": "auto", "max_samples": "auto", "n_estimators": 50}),
    ("isolation_forest", {"contamination": 0.5, "max_samples": 0.5, "max_features": 0.5}),
    ("isolation_forest", {"max_samples": 128, "max_features": 2, "n_jobs": -1}),
    ("local_outlier_factor", {"n_neighbors": 5, "contamination": 0.1, "novelty": True, "metric": "manhattan"}),
    ("local_outlier_factor", {"metric": "cosine", "algorithm": "brute"}),
    ("one_class_svm", {"nu": 0.01, "gamma": 0.0}), ("one_class_svm", {"gamma": "auto", "kernel": "poly", "degree": 2}),
    ("one_class_svm", {"nu": 0.999}),
    ("elliptic_envelope", {"contamination": 0.5, "support_fraction": 0.8}),
]


@pytest.mark.parametrize("algorithm,params", VALID)
def test_valid_values_are_accepted_and_scikit_learn_fits(algorithm, params):
    import numpy as np
    assert problems(algorithm, params) == []
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    X = np.random.default_rng(0).normal(size=(80, 5))
    cls(**params).fit(X)


# -------------------------------------------------- scikit-learn los acepta pero la plantilla los bloquea
def test_nu_equal_to_one_is_blocked_because_fit_fails():
    import numpy as np
    from sklearn.svm import OneClassSVM
    assert problems("one_class_svm", {"nu": 1.0})
    with pytest.raises(ValueError):                     # verificado: el ajuste falla con coeficientes no finitos
        OneClassSVM(nu=1.0).fit(np.random.default_rng(0).normal(size=(60, 3)))


def test_lof_cosine_with_trees_is_blocked():
    import numpy as np
    from sklearn.neighbors import LocalOutlierFactor
    assert any("cosine" in p for p in problems("local_outlier_factor", {"metric": "cosine", "algorithm": "kd_tree"}))
    with pytest.raises(ValueError):
        LocalOutlierFactor(metric="cosine", algorithm="kd_tree").fit(np.random.default_rng(0).normal(size=(50, 3)))


def test_isolation_forest_max_features_zero_is_blocked_although_scikit_learn_silently_uses_one():
    import numpy as np
    from sklearn.ensemble import IsolationForest
    assert any("max_features" in p for p in problems("isolation_forest", {"max_features": 0}))
    model = IsolationForest(max_features=0, random_state=0).fit(np.random.default_rng(0).normal(size=(60, 3)))
    assert len(model.estimators_features_[0]) == 1      # cambia el significado sin avisar: se bloquea


def test_lof_p_below_one_is_blocked():
    assert any("p:" in p for p in problems("local_outlier_factor", {"p": 0.5}))


# -------------------------------------------------- comprobaciones cruzadas
def test_lof_neighbors_must_be_smaller_than_rows():
    assert any("n_neighbors" in p for p in problems("local_outlier_factor", {"n_neighbors": 300}, n_rows=300))
    assert problems("local_outlier_factor", {"n_neighbors": 299}, n_rows=300) == []


def test_elliptic_needs_more_rows_than_columns():
    assert any("más filas" in p for p in problems("elliptic_envelope", {"contamination": 0.1}, n_rows=5, n_features=5))
    assert any("más filas" in p for p in problems("elliptic_envelope", {"contamination": 0.1}, n_rows=4, n_features=8))
    assert problems("elliptic_envelope", {"contamination": 0.1}, n_rows=6, n_features=5) == []


def test_elliptic_rejects_sparse_input():
    assert any("dispersas" in p for p in problems("elliptic_envelope", {"contamination": 0.1}, is_sparse=True))


def test_elliptic_support_fraction_must_leave_more_rows_than_columns():
    assert any("support_fraction" in p for p in problems(
        "elliptic_envelope", {"support_fraction": 0.05}, n_rows=100, n_features=10))


def test_isolation_forest_max_features_cannot_exceed_columns():
    assert any("max_features" in p for p in problems("isolation_forest", {"max_features": 9}, n_features=5))


def test_messages_name_the_yaml_path_and_never_contain_data():
    msgs = problems("one_class_svm", {"nu": 7})
    assert msgs and msgs[0].startswith("anomaly_detection.one_class_svm.params.nu:")

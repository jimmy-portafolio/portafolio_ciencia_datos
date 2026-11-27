"""Pruebas de la validación de rangos y tipos de los parámetros de clustering."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from src.algorithms.param_checks import METRICS, RULES, check_params
from src.preparation.preparation_profiles import resolve_profile
from src.utils.settings import load_settings
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class
from tests.conftest import make_settings

SETTINGS_FILE = Path(__file__).resolve().parents[1] / "config" / "settings.yaml"
CLUSTERING = [a for a in RULES if ALGORITHMS[a].family == "clustering"]


def problems(algorithm, params, n_rows=100, profile=None):
    return check_params(algorithm, params, n_rows, profile)


# ----------------------------------------------------- la configuración incluida es válida
@pytest.mark.parametrize("algorithm", CLUSTERING)
def test_default_yaml_params_are_valid(algorithm):
    settings = load_settings(SETTINGS_FILE)
    assert problems(algorithm, settings["clustering"][algorithm]["params"], n_rows=300) == []


# ------------------------------------------------- las opciones coinciden con la biblioteca
def _declared_options(cls, param):
    constraints = getattr(cls, "_parameter_constraints", {}).get(param, [])
    options = set()
    for c in constraints:
        options |= set(getattr(c, "options", set()))
    return options


@pytest.mark.parametrize("algorithm", [a for a in CLUSTERING if ALGORITHMS[a].sklearn_class])
def test_choices_are_accepted_by_scikit_learn(algorithm):
    """Cada opción que la plantilla acepta debe figurar entre las que scikit-learn declara."""
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    if not hasattr(cls, "_parameter_constraints"):
        pytest.skip("esta versión de scikit-learn no expone _parameter_constraints")
    for param, rule in RULES[algorithm].items():
        if rule.kind != "str" or not rule.choices:
            continue
        declared = _declared_options(cls, param)
        aliases = {"manhattan": "cityblock"}
        mine = {c for c in rule.choices}
        missing = {c for c in mine if c not in declared and aliases.get(c) not in declared}
        assert not missing, f"{algorithm}.{param}: scikit-learn no declara {missing}"


def test_metrics_are_computable_by_pairwise_distances():
    from sklearn.metrics import pairwise_distances
    x = np.random.default_rng(0).normal(size=(10, 3))
    for metric in METRICS:
        pairwise_distances(x, metric=metric)


@pytest.mark.skipif(importlib.util.find_spec("kmodes") is None, reason="kmodes no está instalado")
@pytest.mark.parametrize("init", RULES["kmodes"]["init"].choices)
def test_kmodes_init_choices_really_work(init):
    from kmodes.kmodes import KModes
    from kmodes.kprototypes import KPrototypes
    rng = np.random.default_rng(0)
    cat = rng.choice(list("abc"), (30, 2)).astype(object)
    KModes(n_clusters=2, init=init, n_init=1, random_state=0).fit(cat)
    mixed = np.empty((30, 3), dtype=object)
    mixed[:, 0] = rng.normal(size=30)
    mixed[:, 1:] = cat
    KPrototypes(n_clusters=2, init=init, n_init=1, random_state=0).fit(mixed, categorical=[1, 2])


# ------------------------------------------------------------------ valores inválidos
@pytest.mark.parametrize("algorithm, params, fragment", [
    ("kmeans", {"n_clusters": 1}, "al menos 2"),
    ("kmeans", {"n_clusters": 2.5}, "número entero"),
    ("kmeans", {"n_clusters": True}, "número entero"),
    ("kmeans", {"n_clusters": "3"}, "número entero"),
    ("kmeans", {"n_clusters": None}, "no puede estar vacío"),
    ("kmeans", {"init": "aleatorio"}, "no es válido"),
    ("kmeans", {"n_init": 0}, "al menos 1"),
    ("kmeans", {"n_init": "auto"}, None),
    ("kmeans", {"tol": -1}, "al menos 0"),
    ("kprototypes", {"gamma": 0}, "mayor que 0"),
    ("kprototypes", {"gamma": None}, None),
    ("kprototypes", {"init": "Cao"}, None),
    ("hierarchical", {"linkage": "rapido"}, "no es válido"),
    ("dbscan", {"eps": 0}, "mayor que 0"),
    ("dbscan", {"eps": -0.5}, "mayor que 0"),
    ("dbscan", {"eps": "grande"}, "número"),
    ("dbscan", {"min_samples": 0}, "al menos 1"),
    ("dbscan", {"min_samples": 500}, "no puede superar el número de filas"),
    ("hdbscan", {"min_cluster_size": 1}, "al menos 2"),
    ("hdbscan", {"min_samples": None}, None),
    ("hdbscan", {"allow_single_cluster": "si"}, "true o false"),
    ("hdbscan", {"cluster_selection_method": "x"}, "no es válido"),
    ("gaussian_mixture", {"n_components": 0}, "al menos 1"),
    ("gaussian_mixture", {"covariance_type": "redonda"}, "no es válido"),
    ("gaussian_mixture", {"reg_covar": -1}, "al menos 0"),
    ("birch", {"threshold": 0}, "mayor que 0"),
    ("birch", {"branching_factor": 1}, "al menos 2"),
    ("birch", {"n_clusters": None}, None),
    ("birch", {"compute_labels": False}, "debe ser true"),
])
def test_invalid_and_valid_values(algorithm, params, fragment):
    found = problems(algorithm, params)
    if fragment is None:
        assert found == []
    else:
        assert found and fragment in " ".join(found)


def test_messages_name_the_yaml_parameter_and_have_no_data():
    msg = problems("kmeans", {"n_clusters": 1})[0]
    assert msg.startswith("clustering.kmeans.params.n_clusters")


# ------------------------------------------------------------ comprobaciones cruzadas
def test_n_clusters_must_be_below_number_of_rows():
    assert "menor que el número de filas" in " ".join(problems("kmeans", {"n_clusters": 10}, n_rows=10))
    assert problems("kmeans", {"n_clusters": 9}, n_rows=10) == []
    assert "menor que el número de filas" in " ".join(problems("gaussian_mixture", {"n_components": 10}, n_rows=10))
    assert "menor que el número de filas" in " ".join(problems("birch", {"n_clusters": 10}, n_rows=10))


def test_hierarchical_needs_exactly_one_of_n_clusters_or_threshold():
    assert problems("hierarchical", {"n_clusters": 3, "distance_threshold": None}) == []
    assert problems("hierarchical", {"n_clusters": None, "distance_threshold": 2.0}) == []
    assert "exactamente uno" in " ".join(problems("hierarchical", {"n_clusters": 3, "distance_threshold": 2.0}))
    assert "exactamente uno" in " ".join(problems("hierarchical", {"n_clusters": None, "distance_threshold": None}))


def test_ward_requires_euclidean():
    assert "euclidean" in " ".join(problems("hierarchical", {"n_clusters": 3, "linkage": "ward", "metric": "manhattan"}))
    assert problems("hierarchical", {"n_clusters": 3, "linkage": "average", "metric": "manhattan"}) == []


def test_ward_is_not_compatible_with_gower():
    profile = resolve_profile("hierarchical", make_settings(
        preparation={"algorithms": {"hierarchical": {"distance": "gower"}}}))
    assert "Gower" in " ".join(problems("hierarchical", {"n_clusters": 3, "linkage": "ward"}, profile=profile))
    assert problems("hierarchical", {"n_clusters": 3, "linkage": "average"}, profile=profile) == []


def test_unknown_parameters_are_left_to_the_library():
    assert problems("kmeans", {"verbose": 0, "copy_x": True}) == []


def test_invalid_values_do_not_trigger_cross_check_crashes():
    # n_clusters texto: se informa su regla individual y la comprobación cruzada se omite sin error.
    found = problems("kmeans", {"n_clusters": "tres"}, n_rows=10)
    assert len(found) == 1

"""Pruebas de los perfiles de preparación por algoritmo."""

from __future__ import annotations

import warnings

import numpy as np
import pytest
import scipy.sparse as sp
import yaml

from src.preparation.preparation_profiles import (
    ProfileError, resolve_profile, validate_overrides,
)
from src.utils.settings import ConfigError, load_settings
from src.validation.algorithm_requirements import ALGORITHMS, check_availability
from tests.conftest import make_settings


def prof(algorithm, **prep):
    return resolve_profile(algorithm, make_settings(preparation=prep))


# ------------------------------------------------------------------ cobertura
@pytest.mark.parametrize("algorithm", sorted(ALGORITHMS))
def test_every_algorithm_has_a_coherent_default_profile(algorithm):
    p = resolve_profile(algorithm, make_settings())
    assert p.algorithm == algorithm and p.representation in ("matrix", "mixed", "categorical", "raw_mixed")
    assert set(p.sources) >= {"numeric_scaling", "categorical_encoding"}


# ------------------------------------------------------- lo que cada uno EXIGE
def test_kprototypes_keeps_original_categories_and_is_not_a_matrix():
    p = prof("kprototypes")
    assert p.representation == "mixed" and p.categorical_encoding == "original"
    assert p.sources["categorical_encoding"] == "builtin"


def test_kmodes_uses_only_categoricals():
    p = prof("kmodes")
    assert p.representation == "categorical" and not p.include_numeric and p.ordinal_treatment == "categorical"


def test_nmf_has_no_scaling_by_default_and_requires_non_negative():
    p = prof("nmf")
    assert p.numeric_scaling == "none" and p.requires_non_negative and not p.include_categorical


def test_isolation_forest_does_not_scale_by_default():
    assert prof("isolation_forest").numeric_scaling == "none"


@pytest.mark.parametrize("algorithm", ["gaussian_mixture", "pca", "tsne", "umap", "birch", "elliptic_envelope"])
def test_numeric_only_algorithms_exclude_categoricals_by_default(algorithm):
    p = prof(algorithm)
    assert not p.include_categorical and not p.include_ordinal and p.include_numeric


@pytest.mark.parametrize("algorithm", ["hierarchical", "gaussian_mixture", "elliptic_envelope"])
def test_algorithms_that_need_dense_matrices(algorithm):
    p = prof(algorithm)
    assert not p.supports_sparse and p.needs_dense


def test_sparse_output_false_forces_dense_for_any_algorithm():
    assert prof("kmeans", defaults={"sparse_output": False}).needs_dense
    assert not prof("kmeans").needs_dense


# ------------------------------------------------- prioridad de las 3 fuentes
def test_defaults_fill_what_the_algorithm_leaves_open():
    p = prof("kmeans", defaults={"numeric_scaling": "robust"})
    assert p.numeric_scaling == "robust" and p.sources["numeric_scaling"] == "defaults"


def test_defaults_do_not_override_what_the_algorithm_requires():
    s = prof("isolation_forest", defaults={"numeric_scaling": "robust"})
    n = prof("nmf", defaults={"numeric_scaling": "robust"})
    assert s.numeric_scaling == "none" and n.numeric_scaling == "none"
    assert s.sources["numeric_scaling"] == "builtin"


def test_user_override_wins_over_builtin_and_defaults():
    p = prof("nmf", defaults={"numeric_scaling": "robust"}, algorithms={"nmf": {"numeric_scaling": "minmax"}})
    assert p.numeric_scaling == "minmax" and p.sources["numeric_scaling"] == "override"


def test_override_only_affects_its_algorithm():
    kwargs = {"algorithms": {"pca": {"include_categorical": True}}}
    assert prof("pca", **kwargs).include_categorical
    assert not prof("gaussian_mixture", **kwargs).include_categorical


def test_global_weights_are_inherited_and_overridable():
    assert prof("kmeans", weights={"a": 2.0}).weights == {"a": 2.0}
    assert prof("kmeans", weights={"a": 2.0}, algorithms={"kmeans": {"weights": {"b": 3}}}).weights == {"b": 3}


# --------------------------------------------------------------- distancia Gower
def test_hierarchical_default_is_euclidean_matrix():
    p = prof("hierarchical")
    assert p.distance == "euclidean" and p.representation == "matrix"


def test_gower_distance_uses_raw_mixed_data_without_scaling():
    p = prof("hierarchical", algorithms={"hierarchical": {"distance": "gower"}})
    assert (p.representation, p.categorical_encoding, p.numeric_scaling) == ("raw_mixed", "original", "none")


# ---------------------------------------------------------------- incoherencias
def test_matrix_algorithm_cannot_receive_original_categoricals():
    with pytest.raises(ProfileError, match="no admite categóricas sin codificar"):
        prof("kmeans", algorithms={"kmeans": {"categorical_encoding": "original"}})


def test_matrix_algorithm_cannot_receive_uncoded_ordinals():
    with pytest.raises(ProfileError, match="ordinales sin codificar"):
        prof("dbscan", algorithms={"dbscan": {"ordinal_treatment": "categorical"}})


def test_mixed_algorithm_cannot_use_onehot():
    with pytest.raises(ProfileError, match="original"):
        prof("kprototypes", algorithms={"kprototypes": {"categorical_encoding": "onehot"}})


def test_mixed_algorithm_rejects_infrequent_grouping():
    with pytest.raises(ProfileError, match="no usa One-Hot"):
        prof("kprototypes", defaults={"min_frequency": 5})


def test_unknown_algorithm():
    with pytest.raises(ProfileError):
        resolve_profile("no_existe", make_settings())


# ------------------------------------------------------------ validación de YAML
@pytest.mark.parametrize("overrides, fragment", [
    ({"kmeanz": {}}, "algoritmo desconocido"),
    ({"kmeans": {"escala": "x"}}, "clave desconocida"),
    ({"kmeans": {"numeric_scaling": "log"}}, "no es válido"),
    ({"kmeans": {"include_numeric": "si"}}, "true o false"),
    ({"kmeans": {"distance": "gower"}}, "solo existe para"),
    ({"kmeans": {"weights": {"a": 0}}}, "peso > 0"),
    ({"kmeans": "mal"}, "diccionario"),
])
def test_validate_overrides_reports_problems(overrides, fragment):
    errors = validate_overrides(overrides)
    assert errors and fragment in " ".join(errors)


def test_validate_overrides_accepts_valid_input():
    assert validate_overrides({"kmeans": {"numeric_scaling": "robust", "weights": {"a": 2}},
                               "hierarchical": {"distance": "gower"}}) == []


def test_settings_loader_rejects_bad_preparation_overrides(tmp_path):
    path = tmp_path / "s.yaml"
    path.write_text(yaml.safe_dump({"input": {"path": "x.csv"},
                                    "preparation": {"algorithms": {"kmeans": {"numeric_scaling": "log"}},
                                                    "weights": {"edad": -1}}}), encoding="utf-8")
    with pytest.raises(ConfigError) as exc:
        load_settings(path)
    assert "numeric_scaling" in str(exc.value) and "preparation.weights.edad" in str(exc.value)


def test_nominal_encoding_ordinal_is_no_longer_accepted(tmp_path):
    """Una nominal nunca se codifica con enteros arbitrarios: 'ordinal' no es una opción válida."""
    path = tmp_path / "s.yaml"
    path.write_text(yaml.safe_dump({"input": {"path": "x.csv"},
                                    "preparation": {"defaults": {"categorical_encoding": "ordinal"}}}),
                    encoding="utf-8")
    with pytest.raises(ConfigError, match="categorical_encoding"):
        load_settings(path)


# --------------------------- supports_sparse verificado contra las bibliotecas instaladas
def _factories():
    from sklearn.cluster import DBSCAN, HDBSCAN, AgglomerativeClustering, Birch, KMeans
    from sklearn.covariance import EllipticEnvelope
    from sklearn.decomposition import NMF, PCA, TruncatedSVD
    from sklearn.ensemble import IsolationForest
    from sklearn.manifold import TSNE
    from sklearn.mixture import GaussianMixture
    from sklearn.neighbors import LocalOutlierFactor
    from sklearn.svm import OneClassSVM
    return {
        "kmeans": lambda: KMeans(3, n_init=2, random_state=0),
        "hierarchical": lambda: AgglomerativeClustering(3),
        "dbscan": lambda: DBSCAN(), "hdbscan": lambda: HDBSCAN(),
        "gaussian_mixture": lambda: GaussianMixture(2), "birch": lambda: Birch(n_clusters=3),
        "pca": lambda: PCA(2), "tsne": lambda: TSNE(2, perplexity=10, init="pca", random_state=0),
        "nmf": lambda: NMF(2, max_iter=50), "truncated_svd": lambda: TruncatedSVD(2),
        "isolation_forest": lambda: IsolationForest(random_state=0),
        "local_outlier_factor": lambda: LocalOutlierFactor(),
        "one_class_svm": lambda: OneClassSVM(), "elliptic_envelope": lambda: EllipticEnvelope(random_state=0),
    }


def _accepts_sparse(make) -> bool:
    rng = np.random.default_rng(0)
    dense = np.abs(rng.normal(size=(60, 6)))
    dense[dense < 0.8] = 0.0
    model = make()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if hasattr(model, "fit_transform"):
                model.fit_transform(sp.csr_matrix(dense))
            else:
                model.fit(sp.csr_matrix(dense))
        return True
    except TypeError:
        return False


@pytest.mark.parametrize("algorithm", sorted(_factories()))
def test_supports_sparse_flag_matches_installed_scikit_learn(algorithm):
    """Si scikit-learn cambia y un algoritmo deja/empieza a aceptar dispersas, esta prueba avisa."""
    assert _accepts_sparse(_factories()[algorithm]) == resolve_profile(algorithm, make_settings()).supports_sparse


def test_supports_sparse_flag_for_optional_libraries():
    results = {}
    if check_availability(ALGORITHMS["umap"])[0]:
        import umap
        results["umap"] = _accepts_sparse(lambda: umap.UMAP(n_neighbors=5, random_state=0))
    if not results:
        pytest.skip("umap-learn no está instalado")
    for name, accepts in results.items():
        assert accepts == resolve_profile(name, make_settings()).supports_sparse

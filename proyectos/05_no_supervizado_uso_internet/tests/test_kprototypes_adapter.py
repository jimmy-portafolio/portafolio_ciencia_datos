"""Pruebas del adaptador de datos mixtos (K-Prototypes, K-Modes, Gower)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.preparation.adapters.kprototypes_adapter import MixedData, MixedPreparer
from src.preparation.build_pipeline import make_preparer
from src.preparation.errors import PreparationError
from src.preparation.preparation_profiles import ProfileError
from src.utils.settings import deep_merge
from src.validation.algorithm_requirements import ALGORITHMS, check_availability
from tests.conftest import roles_for


def build(algorithm, df, settings, **changes):
    s = deep_merge(settings, changes) if changes else settings
    return make_preparer(algorithm, roles_for(df, s), s)


# ------------------------------------------------------------------- K-Prototypes
def test_kprototypes_returns_mixed_data(clean_df, settings_for_clean_df):
    prep = build("kprototypes", clean_df, settings_for_clean_df)
    assert isinstance(prep, MixedPreparer)
    data = prep.fit_transform(clean_df)
    assert isinstance(data, MixedData) and len(data) == len(clean_df)
    # numéricas primero (2 numéricas + 1 ordinal como rango), luego categóricas (ciudad, plan)
    assert data.numeric_columns == ["edad", "ingreso", "nivel"]
    assert data.categorical_columns == ["ciudad", "plan"]
    assert data.categorical_indices == [3, 4] and data.X.shape == (len(clean_df), 5)


def test_categorical_indices_point_to_categorical_columns(clean_df, settings_for_clean_df):
    data = build("kprototypes", clean_df, settings_for_clean_df).fit_transform(clean_df)
    for idx, col in zip(data.categorical_indices, data.categorical_columns):
        assert list(data.X[:, idx]) == list(clean_df[col].astype(str))


def test_only_numeric_part_is_scaled_and_categories_stay_original(clean_df, settings_for_clean_df):
    data = build("kprototypes", clean_df, settings_for_clean_df).fit_transform(clean_df)
    assert abs(data.X_numeric[:, 0].mean()) < 1e-9
    assert abs(data.X_numeric[:, 0].std() - 1) < 1e-9
    assert set(data.X_categorical[:, 0]) <= {"La Paz", "Oruro", "Potosí"}      # sin cambiar etiquetas
    assert all(isinstance(v, str) for v in data.X_categorical.ravel())


def test_row_order_is_preserved(clean_df, settings_for_clean_df):
    data = build("kprototypes", clean_df, settings_for_clean_df).fit_transform(clean_df)
    assert list(data.X_categorical[:, 1]) == list(clean_df["plan"])


def test_ordinal_as_rank_goes_to_numeric_part_and_onehot_is_rejected(clean_df, settings_for_clean_df):
    data = build("kprototypes", clean_df, settings_for_clean_df).fit_transform(clean_df)
    assert "nivel" in data.numeric_columns
    data2 = build("kprototypes", clean_df, settings_for_clean_df,
                  preparation={"algorithms": {"kprototypes": {"ordinal_treatment": "categorical"}}}
                  ).fit_transform(clean_df)
    assert "nivel" in data2.categorical_columns and "nivel" not in data2.numeric_columns


def test_dataframe_is_not_modified(clean_df, settings_for_clean_df):
    before = clean_df.copy(deep=True)
    build("kprototypes", clean_df, settings_for_clean_df).fit_transform(clean_df)
    pd.testing.assert_frame_equal(clean_df, before)


# ------------------------------------------------------------------------- gamma
def test_gamma_estimated_with_documented_formula(clean_df, settings_for_clean_df):
    prep = build("kprototypes", clean_df, settings_for_clean_df)
    data = prep.fit_transform(clean_df)
    assert prep.gamma_source_ == "estimated"
    assert prep.gamma_ == pytest.approx(0.5 * np.mean(data.X_numeric.std(axis=0)))
    assert prep.trace["gamma"]["formula"]


def test_gamma_configured_is_used_as_is(clean_df, settings_for_clean_df):
    prep = build("kprototypes", clean_df, settings_for_clean_df,
                 clustering={"kprototypes": {"params": {"gamma": 1.7}}})
    prep.fit(clean_df)
    assert prep.gamma_ == 1.7 and prep.gamma_source_ == "configured"
    assert prep.trace["gamma"]["formula"] is None


@pytest.mark.parametrize("bad", [0, -1, "x", True])
def test_invalid_gamma_is_rejected(clean_df, settings_for_clean_df, bad):
    with pytest.raises(PreparationError, match="gamma"):
        build("kprototypes", clean_df, settings_for_clean_df,
              clustering={"kprototypes": {"params": {"gamma": bad}}})


def test_gamma_depends_on_training_data_only(clean_df, settings_for_clean_df):
    # Sin escalado, la desviación (y por tanto gamma) depende de los datos con que se entrena.
    none = {"preparation": {"algorithms": {"kprototypes": {"numeric_scaling": "none"}}}}
    a = build("kprototypes", clean_df, settings_for_clean_df, **none)
    a.fit(clean_df.iloc[:20])
    b = build("kprototypes", clean_df, settings_for_clean_df, **none)
    b.fit(clean_df.iloc[20:])
    assert a.gamma_ != b.gamma_
    expected = 0.5 * np.mean(a.transform(clean_df.iloc[:20]).X_numeric.std(axis=0))
    assert a.gamma_ == pytest.approx(expected)


def test_gamma_is_half_with_standard_scaling(clean_df, settings_for_clean_df):
    """Con escalado 'standard' cada columna tiene desviación 1, así que gamma estimado = 0.5."""
    prep = build("kprototypes", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    assert prep.gamma_ == pytest.approx(0.5)


def test_constant_numeric_columns_cannot_estimate_gamma(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df["edad"], df["ingreso"] = 1.0, 2.0
    prep = build("kprototypes", df, settings_for_clean_df,
                 preparation={"ordinal_orders": {}},
                 columns={"ordinal": [], "categorical": ["ciudad", "plan", "nivel"]})
    with pytest.raises(PreparationError, match="estimar gamma"):
        prep.fit(df)


# --------------------------------------------------------- fidelidad con `kmodes`
def _kmodes_available() -> bool:
    return check_availability(ALGORITHMS["kprototypes"])[0]


@pytest.mark.skipif(not _kmodes_available(), reason="kmodes no está instalado")
def test_estimated_gamma_equals_the_one_kmodes_computes(clean_df, settings_for_clean_df):
    """Verifica la fórmula de gamma contra la biblioteca real, no contra una suposición."""
    from kmodes.kprototypes import KPrototypes
    prep = build("kprototypes", clean_df, settings_for_clean_df)
    data = prep.fit_transform(clean_df)
    km = KPrototypes(n_clusters=2, init="Cao", n_init=1, random_state=0)
    km.fit(data.X, categorical=data.categorical_indices)
    assert km.gamma == pytest.approx(prep.gamma_)


@pytest.mark.skipif(not _kmodes_available(), reason="kmodes no está instalado")
def test_kmodes_library_accepts_the_prepared_matrix(clean_df, settings_for_clean_df):
    from kmodes.kmodes import KModes
    data = build("kmodes", clean_df, settings_for_clean_df).fit_transform(clean_df)
    labels = KModes(n_clusters=2, init="Cao", n_init=1, random_state=0).fit_predict(data.X)
    assert len(labels) == len(clean_df)


# -------------------------------------------------------------- handle_unknown
def test_unknown_category_ignore_passes_through_and_is_counted(clean_df, settings_for_clean_df):
    prep = build("kprototypes", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    new = clean_df.iloc[:3].copy()
    new["ciudad"] = "Cobija"
    data = prep.transform(new)
    assert list(data.X_categorical[:, 0]) == ["Cobija"] * 3
    assert prep.count_unknown_categories(new) == {"ciudad": 3, "plan": 0}


def test_unknown_category_error_policy_has_no_values_in_message(clean_df, settings_for_clean_df):
    prep = build("kprototypes", clean_df, settings_for_clean_df,
                 preparation={"defaults": {"handle_unknown": "error"}})
    prep.fit(clean_df)
    new = clean_df.iloc[:3].copy()
    new["ciudad"] = "CIUDAD_SECRETA"
    with pytest.raises(PreparationError) as exc:
        prep.transform(new)
    assert "CIUDAD_SECRETA" not in str(exc.value) and "3 fila" in str(exc.value)


def test_infrequent_policy_is_not_valid_for_mixed_data(clean_df, settings_for_clean_df):
    with pytest.raises((PreparationError, ProfileError)):
        build("kprototypes", clean_df, settings_for_clean_df,
              preparation={"defaults": {"handle_unknown": "infrequent_if_exist"}})


# ------------------------------------------------------------------- restricciones
def test_weights_are_not_supported(clean_df, settings_for_clean_df):
    with pytest.raises(PreparationError, match="no admite pesos"):
        build("kprototypes", clean_df, settings_for_clean_df, preparation={"weights": {"edad": 2.0}})


def test_requires_numeric_and_categorical(clean_df, settings_for_clean_df):
    with pytest.raises(PreparationError, match="al menos una columna numérica y una categórica"):
        build("kprototypes", clean_df, settings_for_clean_df,
              preparation={"algorithms": {"kprototypes": {"include_categorical": False,
                                                          "ordinal_treatment": "rank",
                                                          "include_ordinal": True}}})


def test_nan_stops_without_imputing(clean_df, settings_for_clean_df):
    df = clean_df.copy()
    df["ciudad"] = df["ciudad"].astype(object)
    df.loc[1, "ciudad"] = None
    with pytest.raises(PreparationError, match="faltante"):
        build("kprototypes", clean_df, settings_for_clean_df).fit(df)


def test_transform_before_fit_fails(clean_df, settings_for_clean_df):
    with pytest.raises(PreparationError, match="aún no se ajustó"):
        build("kprototypes", clean_df, settings_for_clean_df).transform(clean_df)


# ------------------------------------------------------------- K-Modes y Gower
def test_kmodes_uses_only_categorical_columns(clean_df, settings_for_clean_df):
    prep = build("kmodes", clean_df, settings_for_clean_df)
    data = prep.fit_transform(clean_df)
    assert data.numeric_columns == [] and data.X.shape[1] == len(data.categorical_columns)
    assert prep.gamma_ is None
    assert set(data.categorical_columns) == {"ciudad", "plan", "nivel"}      # ordinal como categoría


def test_gower_representation_keeps_numerics_unscaled(clean_df, settings_for_clean_df):
    data = build("hierarchical", clean_df, settings_for_clean_df,
                 preparation={"algorithms": {"hierarchical": {"distance": "gower"}}}).fit_transform(clean_df)
    np.testing.assert_allclose(data.X_numeric[:, 0], clean_df["edad"].to_numpy())
    assert "ciudad" in data.categorical_columns


# ------------------------------------------------------------------------- traza
def test_trace_has_counts_not_values(clean_df, settings_for_clean_df):
    prep = build("kprototypes", clean_df, settings_for_clean_df)
    prep.fit(clean_df)
    t = prep.trace
    assert t["n_categories_per_column"] == {"ciudad": 3, "plan": 2}
    assert t["categorical_indices"] == [3, 4] and t["output"] == "mixed_object_array"
    text = str(t)
    assert "La Paz" not in text and "Oruro" not in text and "Potosí" not in text

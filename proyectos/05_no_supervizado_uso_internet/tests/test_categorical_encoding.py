"""Pruebas de la codificación categórica (One-Hot, orden declarado, cardinalidad)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.preparation.categorical_encoding import (
    DeclaredOrderEncoder, check_onehot_cardinality, make_onehot_encoder,
)
from src.preparation.errors import PreparationError

ORDERS = {"nivel": ["bajo", "medio", "alto"]}


def frame(values):
    return pd.DataFrame({"nivel": values})


# ----------------------------------------------------------- DeclaredOrderEncoder
def test_rank_follows_declared_order_not_alphabetical():
    # Alfabéticamente sería alto < bajo < medio; el orden DECLARADO es bajo < medio < alto.
    out = DeclaredOrderEncoder(ORDERS).fit_transform(frame(["alto", "bajo", "medio", "alto"]))
    assert out.ravel().tolist() == [2.0, 0.0, 1.0, 2.0]


def test_numeric_looking_categories_are_compared_as_text():
    enc = DeclaredOrderEncoder({"grado": [1, 2, 3]})
    out = enc.fit_transform(pd.DataFrame({"grado": ["3", "1", "2"]}))
    assert out.ravel().tolist() == [2.0, 0.0, 1.0]


def test_unknown_category_raises_without_leaking_values():
    secret = "VALOR_SENSIBLE_XYZ"
    with pytest.raises(PreparationError) as exc:
        DeclaredOrderEncoder(ORDERS).fit(frame(["bajo", secret]))
    msg = str(exc.value)
    assert secret not in msg and "1 fila" in msg and "nivel" in msg


def test_unknown_category_at_transform_time_also_raises():
    enc = DeclaredOrderEncoder(ORDERS).fit(frame(["bajo", "alto"]))
    with pytest.raises(PreparationError, match="orden declarado"):
        enc.transform(frame(["muy alto"]))


def test_missing_values_raise():
    with pytest.raises(PreparationError, match="faltantes"):
        DeclaredOrderEncoder(ORDERS).fit(frame(["bajo", None]))


def test_column_without_declared_order_raises():
    with pytest.raises(PreparationError, match="no tiene orden declarado"):
        DeclaredOrderEncoder({}).fit(frame(["bajo"]))


def test_requires_dataframe_with_column_names():
    with pytest.raises(PreparationError, match="DataFrame"):
        DeclaredOrderEncoder(ORDERS).fit(np.array([["bajo"]]))


def test_feature_names_are_the_original_columns():
    enc = DeclaredOrderEncoder(ORDERS).fit(frame(["bajo"]))
    assert list(enc.get_feature_names_out()) == ["nivel"]


def test_input_frame_is_not_modified():
    df = frame(["alto", "bajo"])
    before = df.copy()
    DeclaredOrderEncoder(ORDERS).fit_transform(df)
    pd.testing.assert_frame_equal(df, before)


# ------------------------------------------------------------------ One-Hot
def cities():
    return pd.DataFrame({"ciudad": ["La Paz", "Oruro", "Potosí", "La Paz"]})


def test_onehot_creates_one_column_per_category_and_is_sparse():
    enc = make_onehot_encoder("ignore", None, None)
    out = enc.fit_transform(cities())
    assert out.shape == (4, 3) and hasattr(out, "tocsr")
    assert set(np.unique(out.toarray())) == {0.0, 1.0}


def test_onehot_ignore_gives_all_zeros_for_unknown():
    enc = make_onehot_encoder("ignore", None, None).fit(cities())
    out = enc.transform(pd.DataFrame({"ciudad": ["Cobija"]})).toarray()
    assert out.sum() == 0


def test_onehot_error_policy_raises_for_unknown():
    enc = make_onehot_encoder("error", None, None).fit(cities())
    with pytest.raises(ValueError):
        enc.transform(pd.DataFrame({"ciudad": ["Cobija"]}))


def test_infrequent_grouping_only_when_user_sets_thresholds():
    df = pd.DataFrame({"c": ["a"] * 10 + ["b"] * 10 + ["rara"]})
    # Sin umbral: 3 columnas con el nombre real de la categoría; nada se agrupa.
    plain = make_onehot_encoder("infrequent_if_exist", None, None).fit(df)
    assert list(plain.get_feature_names_out()) == ["c_a", "c_b", "c_rara"]
    # Con umbral del usuario: la rara pasa a la columna de infrecuentes.
    grouped = make_onehot_encoder("infrequent_if_exist", 2, None).fit(df)
    assert list(grouped.get_feature_names_out()) == ["c_a", "c_b", "c_infrequent_sklearn"]


def test_unknown_goes_to_infrequent_group_when_configured():
    df = pd.DataFrame({"c": ["a"] * 10 + ["b"] * 10 + ["rara"]})
    enc = make_onehot_encoder("infrequent_if_exist", 2, None).fit(df)
    out = enc.transform(pd.DataFrame({"c": ["nueva"]})).toarray()
    assert out.sum() == 1  # cae en el grupo infrecuente, no es todo ceros


# ------------------------------------------------------------- cardinalidad
def test_cardinality_ok_below_limit():
    check_onehot_cardinality(cities(), ["ciudad"], max_categories=3)


def test_cardinality_stops_and_asks_for_user_decision():
    df = pd.DataFrame({"codigo": [f"c{i}" for i in range(50)]})
    with pytest.raises(PreparationError) as exc:
        check_onehot_cardinality(df, ["codigo"], max_categories=10)
    msg = str(exc.value)
    assert "codigo" in msg and "50 categorías" in msg and "no agrupa" in msg
    assert "c7" not in msg  # no se filtran valores


def test_cardinality_ignores_missing_values_in_count():
    df = pd.DataFrame({"x": ["a", "b", None, None]})
    check_onehot_cardinality(df, ["x"], max_categories=2)

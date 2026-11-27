"""Pruebas de la interpretación de grupos."""

import numpy as np
import pandas as pd
import pytest

from src.interpretation.cluster_profiles import (
    cramers_v, eta_squared, profile_clusters, render_profile_markdown)


def _frame():
    df = pd.DataFrame({
        "id": [f"R{i}" for i in range(12)],
        "ingreso": [100, 110, 90, 105, 500, 520, 480, 510, 5, 6, 7, 8],
        "color": ["rojo"] * 4 + ["azul"] * 4 + ["rojo", "azul", "rojo", "azul"],
        "nivel": ["bajo", "bajo", "medio", "bajo", "alto", "alto", "alto", "medio", "bajo", "bajo", "bajo", "bajo"],
        "const": [1.0] * 12,
    })
    labels = np.array([0] * 4 + [1] * 4 + [-1] * 4)
    return df, labels


def _profile(df, labels, used=("ingreso", "const")):
    return profile_clusters(df, labels, "dbscan", ["ingreso", "const"], ["color", "nivel"],
                            {"nivel": ["bajo", "medio", "alto"]}, list(used))


def test_eta_squared_known_values():
    v = np.array([1.0, 1.0, 5.0, 5.0])
    assert eta_squared(v, np.array([0, 0, 1, 1])) == pytest.approx(1.0)
    assert eta_squared(v, np.array([0, 1, 0, 1])) == pytest.approx(0.0)
    assert eta_squared(np.ones(4), np.array([0, 0, 1, 1])) == 0.0


def test_eta_squared_matches_manual_anova():
    rng = np.random.default_rng(0)
    values = np.concatenate([rng.normal(0, 1, 50), rng.normal(2, 1, 50)])
    groups = np.array([0] * 50 + [1] * 50)
    ss_total = ((values - values.mean()) ** 2).sum()
    ss_within = sum(((values[groups == g] - values[groups == g].mean()) ** 2).sum() for g in (0, 1))
    assert eta_squared(values, groups) == pytest.approx(1 - ss_within / ss_total)


def test_cramers_v_extremes():
    cats = pd.Series(["a", "a", "b", "b"])
    assert cramers_v(cats, np.array([0, 0, 1, 1])) == pytest.approx(1.0)
    assert cramers_v(cats, np.array([0, 1, 0, 1])) == pytest.approx(0.0)
    assert cramers_v(pd.Series(["a"] * 4), np.array([0, 0, 1, 1])) == 0.0


def test_sizes_and_noise_reported_separately():
    df, labels = _frame()
    p = _profile(df, labels)
    assert p.n_grouped == 8 and p.n_noise == 4
    sizes = p.sizes.set_index("grupo")
    assert sizes.loc["0", "n"] == 4 and sizes.loc["ruido", "n"] == 4
    assert bool(sizes.loc["ruido", "es_ruido"]) and not bool(sizes.loc["0", "es_ruido"])
    assert sizes.loc["0", "porcentaje"] == pytest.approx(100 * 4 / 12)


def test_numeric_stats_use_real_values_and_general_excludes_noise():
    df, labels = _frame()
    p = _profile(df, labels)
    num = p.numeric.set_index(["variable", "grupo"])
    assert num.loc[("ingreso", "0"), "media"] == pytest.approx(101.25)
    assert num.loc[("ingreso", "1"), "mediana"] == pytest.approx(505.0)
    assert num.loc[("ingreso", "general"), "n"] == 8                       # sin ruido
    assert num.loc[("ingreso", "ruido"), "media"] == pytest.approx(6.5)
    assert num.loc[("ingreso", "general"), "media"] == pytest.approx(df.ingreso[:8].mean())


def test_categorical_proportions_lift_and_modal():
    df, labels = _frame()
    p = _profile(df, labels)
    c = p.categorical
    row = c[(c.variable == "color") & (c.grupo == "0") & (c.categoria == "rojo")].iloc[0]
    assert row.proporcion == 1.0 and row.proporcion_general == 0.5 and row.lift == pytest.approx(2.0)
    assert bool(row.es_modal)
    # ordinal: categorías en el orden declarado
    niv = c[(c.variable == "nivel") & (c.grupo == "0")]["categoria"].tolist()
    assert niv == ["bajo", "medio", "alto"]


def test_differentiation_ranking_and_used_flag():
    df, labels = _frame()
    p = _profile(df, labels, used=("ingreso",))
    d = p.differentiation.set_index("variable")
    assert d.loc["ingreso", "valor"] > 0.99 and d.loc["const", "valor"] == 0.0
    assert d.loc["ingreso", "usada_por_algoritmo"] and not d.loc["color", "usada_por_algoritmo"]
    assert p.differentiation.iloc[0]["variable"] in {"ingreso", "color", "nivel"}
    assert list(p.differentiation["posicion"]) == list(range(1, len(p.differentiation) + 1))
    assert d.loc["color", "tipo"] == "categórica" and d.loc["nivel", "tipo"] == "ordinal"


def test_constant_variable_has_zero_z():
    df, labels = _frame()
    p = _profile(df, labels)
    z = p.numeric_z[p.numeric_z.variable == "const"]["z"]
    assert (z == 0).all()


def test_missing_values_not_profiled_and_noted():
    df, labels = _frame()
    df.loc[0, "ingreso"] = np.nan
    p = _profile(df, labels)
    assert "ingreso" not in set(p.numeric.variable)
    assert any("ingreso" in n and "faltantes" in n for n in p.notes)


def test_markdown_has_real_values_and_no_ids_or_causality_claims():
    df, labels = _frame()
    md = render_profile_markdown(_profile(df, labels), "DBSCAN", top_n=3, max_categories=5)
    assert "media 101.25" in md
    assert "rojo" in md and "ruido" in md
    assert "no demuestran causas" in md
    assert not any(i in md for i in df["id"])


def test_length_mismatch_raises():
    df, labels = _frame()
    with pytest.raises(ValueError):
        _profile(df, labels[:-1])


def test_all_noise_does_not_crash():
    df, _ = _frame()
    p = _profile(df, np.full(12, -1))
    assert p.n_grouped == 0 and p.differentiation.empty
    render_profile_markdown(p, "DBSCAN", 3, 5)


def test_blobs_profile_recovers_structure(blobs_df, blobs_truth):
    p = profile_clusters(blobs_df, blobs_truth, "kmeans", ["x1", "x2", "ingreso"], ["color", "forma", "nivel"],
                         {"nivel": ["bajo", "medio", "alto"]}, ["x1", "x2", "ingreso"])
    d = p.differentiation.set_index("variable")
    assert d.loc["x1", "valor"] > 0.8

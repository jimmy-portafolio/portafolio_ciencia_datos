"""Pruebas de interpretación, comparación y gráficos de detección de anomalías."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.comparison.compare_anomalies import AnomalyEntry, compare_anomalies, render_anomaly_comparison_markdown
from src.evaluation.anomaly_metrics import evaluate_anomalies
from src.interpretation.anomaly_analysis import analyze_anomalies, render_anomaly_interpretation
from src.preparation.column_roles import build_id_frame
from src.visualization import anomaly_plots as ap
from tests.conftest import fit_anomaly, make_settings, roles_for

ALGOS = ("isolation_forest", "local_outlier_factor", "one_class_svm", "elliptic_envelope")


@pytest.fixture(scope="module")
def fitted():
    from tests.conftest import ANOMALY_COLUMNS, make_anomaly_frame
    df, truth = make_anomaly_frame()
    settings = make_settings(
        columns=dict(ANOMALY_COLUMNS), preparation={"ordinal_orders": {"nivel": ["bajo", "medio", "alto"]}},
        validation={"min_rows": 10},
        anomaly_detection={a: {"enabled": True, "params": {}} for a in ALGOS})
    out = {}
    for a in ALGOS:
        params = {"contamination": 0.05} if a in ("isolation_forest", "elliptic_envelope") else {}
        if a == "one_class_svm":
            params = {"nu": 0.05}
        _, prepared, result = fit_anomaly(a, df, settings, **params)
        out[a] = (prepared, result)
    return df, truth, settings, out


# --------------------------------------------------------------------------- interpretación
def test_interpretation_matches_flags_and_keeps_ids(fitted):
    df, truth, settings, out = fitted
    prepared, result = out["isolation_forest"]
    sel = prepared.preparer.selection
    ids = build_id_frame(df, roles_for(df, settings))
    before = df.copy(deep=True)
    interp = analyze_anomalies(result, df, ids, list(sel.numeric), list(sel.nominal) + list(sel.ordinal), 10)
    pd.testing.assert_frame_equal(df, before)                                   # no modifica el dataset
    assert interp.n_anomalies == int(result.is_anomaly.sum()) and interp.n_normal + interp.n_anomalies == len(df)
    top = interp.top_observations
    assert len(top) == 10 and top["score"].is_monotonic_increasing                # más anómala primero
    assert (top["id"].to_numpy() == df["id"].iloc[top["row_index"]].to_numpy()).all()
    np.testing.assert_allclose(top["score"], result.scores[top["row_index"]])
    assert {"x1", "x2", "x3", "color", "nivel", "variables_destacadas"} <= set(top.columns)
    diffs = interp.variable_differences
    assert set(diffs["tipo"]) == {"numérica", "categórica"} or len(diffs) >= 4
    assert any("descriptivas" in n for n in interp.notes)


def test_interpretation_finds_injected_rows_with_salient_variables(fitted):
    df, truth, settings, out = fitted
    prepared, result = out["local_outlier_factor"]
    sel = prepared.preparer.selection
    ids = build_id_frame(df, roles_for(df, settings))
    interp = analyze_anomalies(result, df, ids, list(sel.numeric), list(sel.nominal) + list(sel.ordinal), 12)
    top = interp.top_observations
    assert truth[top["row_index"].to_numpy()].mean() > 0.8
    assert top["variables_destacadas"].str.contains("x1|x2|x3").mean() > 0.8


def test_interpretation_without_flags_does_not_invent_comparison(fitted):
    df, _, settings, out = fitted
    prepared, result = out["isolation_forest"]
    sel = prepared.preparer.selection
    ids = build_id_frame(df, roles_for(df, settings))
    result.is_anomaly = np.zeros(len(df), dtype=bool)
    try:
        interp = analyze_anomalies(result, df, ids, list(sel.numeric), [], 5)
    finally:
        result.is_anomaly = result.scores < result.threshold
    assert interp.n_anomalies == 0 and interp.variable_differences.empty
    assert (interp.top_observations["variables_destacadas"] == "no calculado (no hay dos grupos)").all()


def test_interpretation_report_has_no_record_values_or_ids(fitted):
    df, _, settings, out = fitted
    prepared, result = out["isolation_forest"]
    sel = prepared.preparer.selection
    ids = build_id_frame(df, roles_for(df, settings))
    interp = analyze_anomalies(result, df, ids, list(sel.numeric), list(sel.nominal) + list(sel.ordinal), 20)
    text = render_anomaly_interpretation(interp, "Isolation Forest", 5)
    assert "R0" not in text and "top_anomalies.csv" in text
    assert "fraude" in text                      # aclara que NO se afirma fraude
    for value in df["x1"].iloc[:5]:
        assert f"{value:.4f}" not in text


# --------------------------------------------------------------------------- comparación
def _entries(fitted, names=ALGOS):
    df, truth, settings, out = fitted
    entries = []
    for a in names:
        prepared, result = out[a]
        entries.append(AnomalyEntry(a, a.replace("_", " ").title(), result, evaluate_anomalies(result, settings), prepared))
    return entries


def test_comparison_matrices_are_consistent(fitted):
    df, _, settings, _ = fitted
    cmp = compare_anomalies(_entries(fitted), settings)
    n = len(ALGOS)
    for m in (cmp.jaccard, cmp.topk_overlap, cmp.rank_correlation):
        assert m.shape == (n, n)
    np.testing.assert_allclose(np.diag(cmp.jaccard.to_numpy()), 1.0)
    np.testing.assert_allclose(cmp.jaccard.to_numpy(), cmp.jaccard.to_numpy().T)
    np.testing.assert_allclose(np.diag(cmp.topk_overlap.to_numpy()), 1.0)
    assert len(cmp.consensus) == len(df) and cmp.consensus["n_algorithms_flagged"].between(0, n).all()
    assert cmp.consensus["n_algorithms_compared"].eq(n).all()
    # el consenso es coherente con las marcas individuales
    expected = sum(out_r.is_anomaly.astype(int) for _, out_r in (fitted[3][a] for a in ALGOS))
    np.testing.assert_array_equal(cmp.consensus["n_algorithms_flagged"], expected)
    # no se elige ningún "mejor"
    text = render_anomaly_comparison_markdown(cmp)
    assert "mejor" in text.lower() and "no elige" in " ".join(cmp.warnings).lower()
    assert not any(c in cmp.summary.columns for c in ("ranking", "mejor", "best"))


def test_comparison_warns_about_different_variables_and_scores(fitted):
    cmp = compare_anomalies(_entries(fitted), fitted[2])
    joined = " ".join(cmp.warnings)
    assert "NO se comparan" in joined and "no usaron las mismas variables" in joined


def test_comparison_single_detector_warns(fitted):
    cmp = compare_anomalies(_entries(fitted, ("isolation_forest",)), fitted[2])
    assert any("Solo se ejecutó un detector" in w for w in cmp.warnings)
    assert cmp.jaccard.shape == (1, 1)


def test_comparison_markdown_has_no_ids(fitted):
    text = render_anomaly_comparison_markdown(compare_anomalies(_entries(fitted), fitted[2]))
    assert "R0" not in text


# --------------------------------------------------------------------------- gráficos
def test_plots_are_created_without_ids_and_with_non_color_cues(fitted, tmp_path):
    df, _, settings, out = fitted
    prepared, result = out["isolation_forest"]
    sel = prepared.preparer.selection
    ids = build_id_frame(df, roles_for(df, settings))
    interp = analyze_anomalies(result, df, ids, list(sel.numeric), list(sel.nominal) + list(sel.ordinal), 10)
    paths = [
        ap.plot_score_distribution(result.scores, result.threshold, result.is_anomaly, "t", tmp_path / "a.png", settings),
        ap.plot_ranked_scores(result.scores, result.threshold, "t", tmp_path / "b.png", settings),
        ap.plot_top_variables(interp.variable_differences, "t", tmp_path / "c.png", settings),
    ]
    cmp = compare_anomalies(_entries(fitted), settings)
    paths += [ap.plot_flag_counts(cmp.summary, "t", tmp_path / "d.png", settings),
              ap.plot_agreement_heatmap(cmp.jaccard, "t", tmp_path / "e.png", settings)]
    for p in paths:
        assert p.exists() and p.stat().st_size > 2000


def test_heatmap_tolerates_nan_cells(tmp_path):
    m = pd.DataFrame([[1.0, np.nan], [np.nan, 1.0]], index=["A", "B"], columns=["A", "B"])
    assert ap.plot_agreement_heatmap(m, "t", tmp_path / "h.png", make_settings()).exists()


def test_distribution_plot_with_nothing_flagged(tmp_path):
    scores = np.linspace(0, 1, 50)
    p = ap.plot_score_distribution(scores, -1.0, scores < -1.0, "t", tmp_path / "x.png", make_settings())
    assert p.exists()

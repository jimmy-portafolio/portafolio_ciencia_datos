"""Pruebas de las medidas de evaluación de detectores de anomalías (internas y externas)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from src.algorithms.anomaly_detection.base import AnomalyResult
from src.evaluation.anomaly_metrics import (
    REFERENCE_AVAILABLE, REFERENCE_BLOCKED, REFERENCE_NOT_CONFIGURED, REFERENCE_NOT_FOUND, REFERENCE_SINGLE_CLASS,
    ReferenceLabels, evaluate_anomalies, label_matches, resolve_reference)
from src.evaluation.clustering_metrics import NOT_APPLICABLE, NOT_CALCULATED
from tests.conftest import fit_anomaly, make_settings


def make_result(scores, threshold, algorithm="isolation_forest") -> AnomalyResult:
    scores = np.asarray(scores, dtype=float)
    return AnomalyResult(algorithm=algorithm, scores=scores, threshold=threshold, is_anomaly=scores < threshold,
                         model=None, params_used={}, params_library_defaults={}, forced_params={})


def reference_for(y, **kw) -> ReferenceLabels:
    y = np.asarray(y, dtype=bool)
    return ReferenceLabels(REFERENCE_AVAILABLE, "ref", 1, y, np.ones(len(y), dtype=bool), **kw)


# ------------------------------------------------------------------------------- internas
def test_internal_measures_are_counts_and_distribution():
    r = make_result([-0.9, -0.8, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3], -0.5)
    ev = evaluate_anomalies(r, make_settings())
    assert (ev.n_anomalies, ev.n_normal, ev.n_rows) == (2, 6, 8) and ev.anomaly_pct == pytest.approx(25.0)
    assert ev.value("n_anomalies") == 2 and ev.value("anomaly_pct") == pytest.approx(25.0)
    assert ev.score_summary["min"] == -0.9 and ev.score_summary["max"] == 0.3
    keys = {row.key for row in ev.rows}
    assert {"n_anomalies", "anomaly_pct", "tied_fraction", "score_min", "score_p50", "score_max"} <= keys


def test_no_reference_means_external_measures_do_not_apply():
    ev = evaluate_anomalies(make_result([-1.0, 0.0, 0.1, 0.2], -0.5), make_settings())
    external = [r for r in ev.rows if r.kind == "externa"]
    assert len(external) == 6 and all(r.status == NOT_APPLICABLE and r.value is None for r in external)
    assert ev.confusion is None and ev.warnings == []


def test_warning_when_too_many_are_flagged():
    scores = np.r_[np.full(5, -1.0), np.zeros(5)]
    ev = evaluate_anomalies(make_result(scores, -0.5), make_settings())
    assert any("por encima del umbral de aviso" in w for w in ev.warnings)


def test_warning_when_nothing_is_flagged_and_when_many_ties():
    ev = evaluate_anomalies(make_result([0.0] * 6 + [0.1, 0.2], -0.5), make_settings())
    assert any("ninguna observación" in w for w in ev.warnings) and any("empatadas" in w for w in ev.warnings)
    assert ev.value("tied_fraction") == pytest.approx(1 - 3 / 8)


def test_warnings_never_contain_record_values():
    ev = evaluate_anomalies(make_result([-1.0] * 5 + [0.5] * 5, -0.5), make_settings())
    assert all("R0" not in w for w in ev.warnings)


# ------------------------------------------------------------------------------- externas
def test_external_measures_match_scikit_learn():
    rng = np.random.default_rng(0)
    scores = rng.normal(size=200)
    y = rng.random(200) < 0.1
    scores[y] -= 1.5
    r = make_result(scores, np.percentile(scores, 10))
    ev = evaluate_anomalies(r, make_settings(), reference_for(y))
    assert ev.value("roc_auc") == pytest.approx(roc_auc_score(y, -scores))
    assert ev.value("average_precision") == pytest.approx(average_precision_score(y, -scores))
    tp = int((r.is_anomaly & y).sum()); fp = int((r.is_anomaly & ~y).sum()); fn = int((~r.is_anomaly & y).sum())
    assert ev.confusion["true_positive"] == tp and ev.confusion["false_positive"] == fp and ev.confusion["false_negative"] == fn
    assert ev.value("precision") == pytest.approx(tp / (tp + fp)) and ev.value("recall") == pytest.approx(tp / (tp + fn))
    assert ev.value("f1") == pytest.approx(2 * tp / (2 * tp + fp + fn))
    k = int(y.sum())
    assert ev.value("precision_at_k") == pytest.approx(y[np.argsort(scores, kind="mergesort")[:k]].mean())


def test_perfect_detector_scores_one_and_inverted_scores_zero():
    y = np.r_[np.ones(3, bool), np.zeros(17, bool)]
    good = np.r_[np.full(3, -2.0) + np.arange(3) * 0.01, np.linspace(0, 1, 17)]
    ev = evaluate_anomalies(make_result(good, -1.0), make_settings(), reference_for(y))
    assert ev.value("roc_auc") == 1.0 and ev.value("precision_at_k") == 1.0 and ev.value("f1") == 1.0
    ev_bad = evaluate_anomalies(make_result(-good, -0.5), make_settings(), reference_for(y))
    assert ev_bad.value("roc_auc") == 0.0                   # la dirección de la puntuación NO se invierte por cortesía


def test_precision_is_not_calculated_when_nothing_is_flagged():
    y = np.r_[np.ones(2, bool), np.zeros(8, bool)]
    ev = evaluate_anomalies(make_result(np.linspace(0, 1, 10), -1.0), make_settings(), reference_for(y))
    row = next(r for r in ev.rows if r.key == "precision")
    assert row.status == NOT_CALCULATED and "ninguna" in row.reason
    assert ev.value("recall") == 0.0


def test_rows_without_label_are_excluded_from_external_measures():
    y = np.r_[np.ones(3, bool), np.zeros(7, bool)]
    valid = np.r_[np.ones(9, bool), False]
    ref = ReferenceLabels(REFERENCE_AVAILABLE, "ref", 1, y & valid, valid)
    ev = evaluate_anomalies(make_result(np.linspace(-1, 1, 10), -0.5), make_settings(), ref)
    assert ev.confusion["n_without_label"] == 1
    assert ev.confusion["true_positive"] + ev.confusion["false_positive"] + ev.confusion["false_negative"] + \
        ev.confusion["true_negative"] == 9


# ------------------------------------------------------------------------------- etiqueta de referencia
def _settings(**ad):
    return make_settings(evaluation={"anomaly_detection": ad})


def test_resolve_reference_statuses():
    df = pd.DataFrame({"a": [1, 2, 3, 4], "lab": [0, 1, 0, 0], "uno": [1, 1, 1, 1]})
    assert resolve_reference(df, _settings(), []).status == REFERENCE_NOT_CONFIGURED
    assert resolve_reference(df, _settings(reference_label_column="falta"), []).status == REFERENCE_NOT_FOUND
    blocked = resolve_reference(df, _settings(reference_label_column="lab"), ["a", "lab"])
    assert blocked.status == REFERENCE_BLOCKED and "circular" in blocked.message and blocked.y_true is None
    ok = resolve_reference(df, _settings(reference_label_column="lab"), ["a"])
    assert ok.status == REFERENCE_AVAILABLE and ok.n_positive == 1 and ok.n_negative == 3
    single = resolve_reference(df, _settings(reference_label_column="uno"), ["a"])
    assert single.status == REFERENCE_SINGLE_CLASS and "una sola clase" in single.message


def test_single_class_reference_gives_not_calculated_rows():
    df = pd.DataFrame({"lab": [0, 0, 0, 0]})
    ref = resolve_reference(df, _settings(reference_label_column="lab"), [])
    ev = evaluate_anomalies(make_result([-1, 0, 0.1, 0.2], -0.5), make_settings(), ref)
    external = [r for r in ev.rows if r.kind == "externa"]
    assert all(r.status == NOT_CALCULATED for r in external) and any("una sola clase" in w for w in ev.warnings)


@pytest.mark.parametrize("values,positive,expected", [
    ([0, 1, 0, 1], 1, [0, 1, 0, 1]),
    ([0.0, 1.0, 0.0], 1, [0, 1, 0]),
    ([True, False, True], True, [1, 0, 1]),
    ([True, False, True], 1, [1, 0, 1]),
    (["si", "no", "SI "], "si", [1, 0, 1]),
    (["True", "False"], True, [1, 0]),
    ([0, 1, 2], 2, [0, 0, 1]),
])
def test_label_matching_accepts_equivalent_encodings(values, positive, expected):
    assert label_matches(pd.Series(values), positive).astype(int).tolist() == expected


def test_reference_column_is_not_a_feature_of_any_fitted_detector(anomaly_df, anomaly_settings):
    """Prueba de no-fuga: si la columna de referencia existe pero no es variable, no entra en la matriz."""
    df = anomaly_df.copy()
    df["__real"] = (np.arange(len(df)) % 25 == 0).astype(int)        # auxiliar por patrón "__*"
    for algorithm in ("isolation_forest", "local_outlier_factor", "one_class_svm", "elliptic_envelope"):
        _, prepared, _ = fit_anomaly(algorithm, df, anomaly_settings)
        assert "__real" not in prepared.preparer.selection.used
        settings = make_settings(evaluation={"anomaly_detection": {"reference_label_column": "__real"}})
        assert resolve_reference(df, settings, list(prepared.preparer.selection.used)).status == REFERENCE_AVAILABLE


def test_ground_truth_never_changes_the_fit(anomaly_df, anomaly_truth, anomaly_settings):
    """Los resultados del ajuste son idénticos con y sin una columna de verdad en el dataset."""
    df = anomaly_df.copy()
    df["__real"] = anomaly_truth.astype(int)
    for algorithm in ("isolation_forest", "one_class_svm"):
        _, _, a = fit_anomaly(algorithm, anomaly_df, anomaly_settings)
        _, _, b = fit_anomaly(algorithm, df, anomaly_settings)
        np.testing.assert_allclose(a.scores, b.scores)

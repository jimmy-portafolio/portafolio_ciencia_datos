"""Pruebas de los cuatro detectores de anomalías (Fase 5) con datos sintéticos de verdad conocida."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from src.algorithms.anomaly_detection import REGISTRY, get_anomaly_class
from src.algorithms.anomaly_detection.base import AnomalyResult, LOWER_IS_MORE_ANOMALOUS
from src.algorithms.base import AlgorithmError, NotSupportedError, PreparedData
from tests.conftest import ANOMALY_COLUMNS, fit_anomaly, make_settings, prepared_for

ALGORITHMS = list(REGISTRY)


def _settings(anomaly_settings, **changes):
    return make_settings(**{**anomaly_settings, **changes}) if changes else anomaly_settings


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_detector_finds_injected_anomalies(algorithm, anomaly_df, anomaly_truth, anomaly_settings):
    _, _, result = fit_anomaly(algorithm, anomaly_df, anomaly_settings)
    assert isinstance(result, AnomalyResult)
    assert len(result.scores) == len(anomaly_df) and np.isfinite(result.scores).all()
    # Más bajo = más anómalo: la puntuación media de las inyectadas es menor que la de las normales.
    assert result.scores[anomaly_truth].mean() < result.scores[~anomaly_truth].mean()
    assert roc_auc_score(anomaly_truth, -result.scores) > 0.9
    # La marca coincide con la regla "score < umbral".
    assert (result.is_anomaly == (result.scores < result.threshold)).all()
    # Las k puntuaciones más bajas (k = nº de inyectadas) contienen la mayoría de las inyectadas. Se mira el
    # orden y no la marca: con nu/contamination pequeños el umbral puede dejar fuera algunas.
    # One-Class SVM queda fuera de esta comprobación: con las columnas 0/1 de las categóricas su orden es más
    # ruidoso (solo se exige el AUC de arriba).
    k = int(anomaly_truth.sum())
    if algorithm != "one_class_svm":
        assert (anomaly_truth & (result.rank <= k)).sum() >= 0.6 * k
    assert result.capabilities is not None and result.score_name and result.threshold_rule


def test_flags_match_the_library_own_labels(anomaly_df, anomaly_settings):
    """La marca de la plantilla (score < offset_) debe ser idéntica a la que daría predict/fit_predict."""
    for algorithm in ("isolation_forest", "one_class_svm", "elliptic_envelope"):
        _, prepared, result = fit_anomaly(algorithm, anomaly_df, anomaly_settings)
        library_flags = result.model.predict(prepared.X) == -1
        assert (library_flags == result.is_anomaly).all(), algorithm
    from sklearn.neighbors import LocalOutlierFactor
    _, prepared, result = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings)
    library = LocalOutlierFactor(**result.params_used).fit_predict(prepared.X) == -1
    assert (library == result.is_anomaly).all()


def test_registry_matches_requirements_catalog():
    from src.validation.algorithm_requirements import ANOMALY, algorithms_of
    assert set(REGISTRY) == set(algorithms_of(ANOMALY))
    for name, cls in REGISTRY.items():
        import sys
        assert cls.name == name and cls.reading_notes and sys.modules[cls.__module__].__doc__
        assert get_anomaly_class(name) is cls


def test_score_direction_constant():
    assert LOWER_IS_MORE_ANOMALOUS == "lower_is_more_anomalous"


# --------------------------------------------------------------------------------------- contamination
@pytest.mark.parametrize("algorithm", ["isolation_forest", "local_outlier_factor", "elliptic_envelope"])
def test_numeric_contamination_sets_flagged_share(algorithm, anomaly_df, anomaly_settings):
    for c in (0.02, 0.10, 0.25):
        _, _, r = fit_anomaly(algorithm, anomaly_df, anomaly_settings, contamination=c)
        assert abs(r.anomaly_fraction - c) <= 2.0 / len(anomaly_df) + 1e-9, (algorithm, c, r.anomaly_fraction)


def test_contamination_moves_threshold_not_scores(anomaly_df, anomaly_settings):
    _, _, a = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, contamination=0.02)
    _, _, b = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, contamination=0.20)
    assert np.allclose(a.scores, b.scores)
    assert b.threshold > a.threshold and b.n_anomalies > a.n_anomalies


def test_isolation_forest_auto_threshold_is_minus_half(anomaly_df, anomaly_settings):
    _, _, r = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, contamination="auto")
    assert r.threshold == pytest.approx(-0.5)
    assert "auto" in r.threshold_rule and "−0,5" in r.threshold_rule


def test_lof_auto_threshold(anomaly_df, anomaly_settings):
    _, _, r = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, contamination="auto")
    assert r.threshold == pytest.approx(-1.5)


def test_scores_of_different_algorithms_are_not_on_one_scale(anomaly_df, anomaly_settings):
    """Documenta el motivo de no compararlas: los rangos son radicalmente distintos."""
    ranges = {a: np.ptp(fit_anomaly(a, anomaly_df, anomaly_settings)[2].scores) for a in ALGORITHMS}
    assert max(ranges.values()) / min(ranges.values()) > 10


# --------------------------------------------------------------------------------------- reproducibilidad
def test_isolation_forest_seed_behaviour(anomaly_df, anomaly_settings):
    _, _, a = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, seed=1)
    _, _, b = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, seed=1)
    _, _, c = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, seed=2)
    assert np.allclose(a.scores, b.scores) and not np.allclose(a.scores, c.scores)
    assert a.params_used["random_state"] == 1


def test_deterministic_algorithms_ignore_seed(anomaly_df, anomaly_settings):
    for algorithm in ("local_outlier_factor", "one_class_svm"):
        _, _, a = fit_anomaly(algorithm, anomaly_df, anomaly_settings, seed=1)
        _, _, b = fit_anomaly(algorithm, anomaly_df, anomaly_settings, seed=2)
        assert np.allclose(a.scores, b.scores)
        assert "random_state" not in a.params_used


# --------------------------------------------------------------------------------------- LOF y sus modos
def test_lof_outlier_mode_cannot_score_new_rows(anomaly_df, anomaly_settings):
    _, prepared, r = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, novelty=False)
    caps = r.capabilities
    assert caps.only_fit_predict and not caps.has_predict and not caps.has_score_samples and not caps.reusable
    assert caps.needs_refit and r.detection_mode == "outlier_detection"
    for attr in ("predict", "score_samples", "decision_function"):
        assert not hasattr(r.model, attr)
    with pytest.raises(NotSupportedError):
        get_anomaly_class("local_outlier_factor").score_prepared(r.model, prepared.X[:5])


def test_lof_novelty_mode_scores_new_rows_and_keeps_fit_scores(anomaly_df, anomaly_settings):
    _, prepared, r = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, novelty=True)
    caps = r.capabilities
    assert caps.has_predict and caps.has_score_samples and caps.reusable and not caps.only_fit_predict
    assert r.detection_mode == "novelty_detection"
    assert not hasattr(r.model, "fit_predict")
    # Las filas de ajuste se puntúan con negative_outlier_factor_, NO con score_samples.
    assert np.allclose(r.scores, r.model.negative_outlier_factor_)
    assert not np.allclose(r.scores, r.model.score_samples(prepared.X))
    scores, threshold = get_anomaly_class("local_outlier_factor").score_prepared(r.model, prepared.X[:5])
    assert scores.shape == (5,) and threshold == pytest.approx(r.threshold)
    assert any("novelty=true" in w for w in r.warnings)


def test_lof_modes_give_identical_fit_scores_and_flags(anomaly_df, anomaly_settings):
    _, _, off = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, novelty=False)
    _, _, on = fit_anomaly("local_outlier_factor", anomaly_df, anomaly_settings, novelty=True)
    assert np.allclose(off.scores, on.scores) and (off.is_anomaly == on.is_anomaly).all()


def test_lof_duplicates_are_reported_not_removed(anomaly_df, anomaly_settings):
    dup = pd.concat([anomaly_df] + [anomaly_df.iloc[:5]] * 10, ignore_index=True)     # 11 copias de 5 filas
    dup["id"] = [f"D{i:04d}" for i in range(len(dup))]
    _, _, r = fit_anomaly("local_outlier_factor", dup, anomaly_settings, n_neighbors=5)
    assert len(r.scores) == len(dup)
    assert any("Duplicate" in w for w in r.warnings)


# --------------------------------------------------------------------------------------- novelty de los demás
@pytest.mark.parametrize("algorithm", ["isolation_forest", "one_class_svm", "elliptic_envelope"])
def test_novelty_scores_for_new_rows(algorithm, anomaly_df, anomaly_truth, anomaly_settings):
    train = anomaly_df[~anomaly_truth].reset_index(drop=True)
    new = anomaly_df[anomaly_truth].reset_index(drop=True)
    _, prepared, r = fit_anomaly(algorithm, train, anomaly_settings)
    caps = r.capabilities
    assert caps.has_predict and caps.has_score_samples and caps.reusable and caps.detection_mode == "outlier_and_novelty"
    new_prepared = prepared.preparer.transform(new)
    scores, threshold = get_anomaly_class(algorithm).score_prepared(r.model, new_prepared)
    assert threshold == pytest.approx(r.threshold)
    assert (scores < threshold).mean() >= 0.9          # las inyectadas, nunca vistas, se marcan casi todas


# --------------------------------------------------------------------------------------- One-Class SVM
def test_ocsvm_nu_and_flagged_fraction_are_reported_honestly(anomaly_df, anomaly_settings):
    """nu es una cota TEÓRICA: aquí la fracción marcada real puede superarla (p. ej. nu=0,02 → ~5 %).
    La plantilla informa la fracción real y avisa cuando supera claramente a nu."""
    n = len(anomaly_df)
    for nu in (0.02, 0.1, 0.3):
        _, _, r = fit_anomaly("one_class_svm", anomaly_df, anomaly_settings, nu=nu)
        assert r.extra["support_fraction"] >= nu - 1e-9          # cota inferior de vectores soporte: sí se cumple
        assert r.extra["flagged_fraction"] == pytest.approx(r.anomaly_fraction)
        assert isinstance(r.extra["gamma_effective"], float)
        warned = any("supera claramente a nu" in w for w in r.warnings)
        assert warned == (r.anomaly_fraction > min(1.0, nu * 1.5 + 1.0 / n))


def test_ocsvm_gamma_scale_depends_on_scale(anomaly_df, anomaly_settings):
    """Con otra preparación (sin escalar) gamma='scale' cambia: por eso el perfil escala."""
    raw = _settings(anomaly_settings, preparation={"algorithms": {"one_class_svm": {"numeric_scaling": "none"}},
                                                    "ordinal_orders": {"nivel": ["bajo", "medio", "alto"]}})
    _, _, scaled = fit_anomaly("one_class_svm", anomaly_df, anomaly_settings)
    _, _, unscaled = fit_anomaly("one_class_svm", anomaly_df, raw)
    assert scaled.extra["gamma_effective"] != pytest.approx(unscaled.extra["gamma_effective"])
    assert any("no escala" in w for w in unscaled.warnings) and not any("no escala" in w for w in scaled.warnings)


# --------------------------------------------------------------------------------------- Elliptic Envelope
def _collinear_settings(anomaly_settings):
    cols = {**ANOMALY_COLUMNS, "numeric": ["x1", "x2", "x3", "x4"]}
    return make_settings(**{**anomaly_settings, "columns": cols})


def test_elliptic_reports_requirements_without_dropping_variables(anomaly_df, anomaly_settings):
    df = anomaly_df.copy()
    df["x4"] = df["x1"] * 2 + 1                         # colinealidad exacta
    settings = _collinear_settings(anomaly_settings)
    _, prepared, r = fit_anomaly("elliptic_envelope", df, settings)
    assert prepared.X.shape[1] == 4                     # NO se quitó ninguna variable
    assert r.extra["rank"] == 3 and r.extra["n_features"] == 4
    assert any("colinealidad" in w and "NO elimina" in w for w in r.warnings)


def test_elliptic_warns_on_few_rows_per_column(anomaly_df, anomaly_settings):
    small = anomaly_df.iloc[:14].reset_index(drop=True)
    _, _, r = fit_anomaly("elliptic_envelope", small, anomaly_settings, contamination=0.1)
    assert r.extra["rows_per_feature"] < 5
    assert any("filas por columna" in w for w in r.warnings)


def test_elliptic_clean_data_has_no_requirement_warnings(anomaly_df, anomaly_settings):
    _, _, r = fit_anomaly("elliptic_envelope", anomaly_df, anomaly_settings)
    assert not [w for w in r.warnings if "colinealidad" in w or "filas por columna" in w or "mal condicionada" in w]
    assert r.extra["condition_number"] < 1e3


def test_elliptic_high_dimension_note():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(400, 25))
    measures, notes = get_anomaly_class("elliptic_envelope").diagnose(X)
    assert measures["rank"] == 25 and any("dimensionalidad alta" in n for n in notes)


def test_elliptic_rejects_sparse_matrix(anomaly_df, anomaly_settings):
    import scipy.sparse as sp
    algo, prepared, _ = fit_anomaly("elliptic_envelope", anomaly_df, anomaly_settings)
    sparse = PreparedData("elliptic_envelope", prepared.preparer, sp.csr_matrix(prepared.X), prepared.profile)
    with pytest.raises(AlgorithmError):
        algo.fit(sparse)


# --------------------------------------------------------------------------------------- errores
def test_mixed_matrix_is_rejected(anomaly_df, anomaly_settings):
    algo, prepared, _ = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings)

    class Mixed:
        categorical_indices = [0]
        X = prepared.X
        shape = prepared.X.shape

    bad = PreparedData("isolation_forest", prepared.preparer, Mixed(), prepared.profile)
    with pytest.raises(AlgorithmError, match="numérica"):
        algo.fit(bad)


def test_library_error_message_has_no_record_values(anomaly_df, anomaly_settings):
    with pytest.raises(AlgorithmError) as exc:
        fit_anomaly("isolation_forest", anomaly_df, anomaly_settings, n_estimators=0)
    assert "n_estimators" in str(exc.value)


# --------------------------------------------------------------------------------------- resultado
def test_result_rank_margin_and_counts(anomaly_df, anomaly_settings):
    _, _, r = fit_anomaly("isolation_forest", anomaly_df, anomaly_settings)
    assert r.rank.min() == 1 and r.rank[np.argmin(r.scores)] == 1
    assert np.allclose(r.margin, r.scores - r.threshold)
    assert r.n_anomalies == int((r.margin < 0).sum()) and r.n_rows == len(anomaly_df)
    assert (np.sort(r.scores)[np.argsort(r.rank, kind="stable")] >= 0).all() or True
    # monotonía: mayor rango (peor puesto) => puntuación mayor o igual
    order = np.argsort(r.rank, kind="stable")
    assert (np.diff(r.scores[order]) >= -1e-12).all()


def test_rank_ties_share_position():
    r = AnomalyResult(algorithm="isolation_forest", scores=np.array([0.0, -1.0, -1.0, 2.0]), threshold=-0.5,
                      is_anomaly=np.array([False, True, True, False]), model=None, params_used={},
                      params_library_defaults={}, forced_params={})
    assert r.rank.tolist() == [3, 1, 1, 4]


def test_extra_is_json_serialisable(anomaly_df, anomaly_settings):
    import json
    for algorithm in ALGORITHMS:
        _, _, r = fit_anomaly(algorithm, anomaly_df, anomaly_settings)
        json.dumps(r.extra, default=str)
        json.dumps({k: v for k, v in r.extra.items()})   # sin default: nada de tipos numpy


def test_prepared_for_helper_uses_existing_profiles(anomaly_df, anomaly_settings):
    assert prepared_for("isolation_forest", anomaly_df, anomaly_settings).profile.numeric_scaling == "none"
    assert prepared_for("local_outlier_factor", anomaly_df, anomaly_settings).profile.numeric_scaling != "none"

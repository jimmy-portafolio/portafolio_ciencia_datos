"""Límite de tiempo (Fase 6): la estabilidad y los barridos NO repiten un algoritmo cuyo ajuste principal fue lento."""

from __future__ import annotations

import logging

from src.algorithms.run_stability import run_stability_stage
from src.algorithms.run_sweeps import run_sweeps_stage
from tests.conftest import make_settings, prepared_for, roles_for

LOGGER = logging.getLogger("test_fit_time_limits")


def setup(blobs_df, blobs_settings, seconds: float, **limits):
    s = make_settings(**{k: blobs_settings[k] for k in ("columns", "preparation", "validation", "clustering")},
                      stability={"n_runs": 2, **limits.get("stability", {})},
                      sweeps={"k_min": 2, "k_max": 3, **limits.get("sweeps", {})})
    prepared = prepared_for("kmeans", blobs_df, s)
    artifacts = {"kmeans": {"preparer": prepared.preparer, "X": prepared.X, "profile": prepared.profile}}
    stage = {"clustering": {"kmeans": {"status": "ajustado", "fit_seconds": seconds}},
             "dimensionality_reduction": {}, "anomaly_detection": {}}
    return s, roles_for(blobs_df, s), stage, artifacts


def test_slow_algorithm_is_not_repeated_in_stability(blobs_df, blobs_settings, tmp_path):
    s, roles, stage, arts = setup(blobs_df, blobs_settings, seconds=500)
    res = run_stability_stage(blobs_df, roles, s, stage, arts, tmp_path, LOGGER)
    r = res["clustering/kmeans"]
    assert r.status == "no_ejecutada" and "stability.max_fit_seconds" in r.reason and "500" in r.reason


def test_fast_algorithm_is_repeated_in_stability(blobs_df, blobs_settings, tmp_path):
    s, roles, stage, arts = setup(blobs_df, blobs_settings, seconds=0.2)
    assert run_stability_stage(blobs_df, roles, s, stage, arts, tmp_path, LOGGER)["clustering/kmeans"].status == "evaluada"


def test_limit_can_be_raised_for_stability(blobs_df, blobs_settings, tmp_path):
    s, roles, stage, arts = setup(blobs_df, blobs_settings, seconds=500, stability={"max_fit_seconds": 1000})
    assert run_stability_stage(blobs_df, roles, s, stage, arts, tmp_path, LOGGER)["clustering/kmeans"].status == "evaluada"


def test_slow_algorithm_is_not_swept_and_says_why(blobs_df, blobs_settings, tmp_path):
    s, roles, stage, arts = setup(blobs_df, blobs_settings, seconds=500)
    r = run_sweeps_stage(blobs_df, roles, s, stage, arts, tmp_path, LOGGER)["clustering/kmeans"]
    assert r.status == "omitido" and "sweeps.max_fit_seconds" in r.reason


def test_fast_algorithm_is_swept(blobs_df, blobs_settings, tmp_path):
    s, roles, stage, arts = setup(blobs_df, blobs_settings, seconds=0.2)
    assert run_sweeps_stage(blobs_df, roles, s, stage, arts, tmp_path, LOGGER)["clustering/kmeans"].status == "barrido"

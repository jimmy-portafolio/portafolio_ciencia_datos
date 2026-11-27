"""Integración de la Fase 3: `main.run` con clustering sobre el dataset sintético de ejemplo."""

from __future__ import annotations

import importlib.util
import json

import numpy as np
import pandas as pd
import pytest

import main
from src.algorithms.persistence import load_model_bundle, predict_new
from tests.test_main_integration import EXAMPLE_CSV, edit_settings, only_run_dir


def _run(workspace, mutate=None):
    cfg = edit_settings(workspace, mutate or (lambda c: None))
    code = main.run(cfg, base_dir=workspace)
    return code, only_run_dir(workspace)


def _summary(run_dir):
    return pd.read_csv(run_dir / "clustering" / "clustering_summary.csv", encoding="utf-8-sig").set_index("algorithm")


def test_default_run_writes_all_clustering_outputs(workspace):
    code, run = _run(workspace)
    assert code == main.EXIT_OK
    for rel in ("clustering/clustering_summary.csv", "clustering/clustering_capabilities.csv",
                "clustering/kmeans/labels.csv", "clustering/kmeans/informe.md", "clustering/kmeans/params_used.json",
                "clustering/kmeans/profile_numeric.csv", "clustering/kmeans/profile_categorical.csv",
                "clustering/kmeans/profile_differentiation.csv", "clustering/kmeans/profile_sizes.csv",
                "clustering/dbscan/labels.csv", "metrics/clustering_metrics.csv",
                "comparison/informe_comparacion.md", "comparison/clustering_ari.csv",
                "enriched_dataset/clustering_labels.csv", "visualizations/clustering/kmeans_dispersion.png",
                "visualizations/clustering/dbscan_k_distancia.png", "visualizations/comparison/clustering_ari.png"):
        assert (run / rel).is_file(), rel
    info = json.loads((run / "run_info.json").read_text(encoding="utf-8"))
    assert info["phase"] == 6 and info["clustering"]["kmeans"]["status"] == "ajustado"


def test_labels_keep_id_correspondence_independent_of_row_order(workspace):
    _, run = _run(workspace)
    df = pd.read_csv(EXAMPLE_CSV)
    labels = pd.read_csv(run / "clustering" / "kmeans" / "labels.csv", encoding="utf-8-sig")
    assert list(labels.columns) == ["row_index", "cliente_id", "cluster"] and len(labels) == len(df)
    assert labels["cliente_id"].is_unique and set(labels["cliente_id"]) == set(df["cliente_id"])
    # El perfil publicado debe coincidir con recalcularlo uniendo por id (no por posición).
    merged = df.merge(labels[["cliente_id", "cluster"]], on="cliente_id").sample(frac=1, random_state=3)
    prof = pd.read_csv(run / "clustering" / "kmeans" / "profile_numeric.csv", encoding="utf-8-sig")
    col = prof["variable"].iloc[0]
    for g, grp in merged.groupby("cluster"):
        published = prof[(prof.variable == col) & (prof.grupo == str(g))]["media"].iloc[0]
        assert published == pytest.approx(grp[col].mean())


def test_only_reusable_models_are_saved_and_they_predict(workspace):
    _, run = _run(workspace)
    summary = _summary(run)
    models = workspace / "models" / run.name
    assert (models / "clustering_kmeans.joblib").is_file()
    assert not (models / "clustering_dbscan.joblib").exists()
    assert bool(summary.loc["kmeans", "reusable"]) and not bool(summary.loc["dbscan", "reusable"])
    assert bool(summary.loc["dbscan", "only_fit_predict"])
    bundle = load_model_bundle(models / "clustering_kmeans.joblib")
    df = pd.read_csv(EXAMPLE_CSV)
    pred = predict_new(bundle, df.head(20))
    labels = pd.read_csv(run / "clustering" / "kmeans" / "labels.csv", encoding="utf-8-sig")["cluster"].to_numpy()
    assert (pred == labels[:20]).all()


def test_dbscan_noise_is_reported_and_metrics_record_policy(workspace):
    _, run = _run(workspace)
    summary = _summary(run)
    assert summary.loc["dbscan", "noise_pct"] > 0
    metrics = pd.read_csv(run / "metrics" / "clustering_metrics.csv", encoding="utf-8-sig")
    db = metrics[metrics.algorithm == "dbscan"]
    assert set(db["noise_policy"]) == {"excluido"} and set(metrics[metrics.algorithm == "kmeans"]["noise_policy"]) == {"no_aplica"}
    labels = pd.read_csv(run / "clustering" / "dbscan" / "labels.csv", encoding="utf-8-sig")
    assert (labels["cluster"] == -1).any()


def test_invalid_parameter_blocks_only_that_algorithm(workspace):
    code, run = _run(workspace, lambda c: c["clustering"]["kmeans"]["params"].update(n_clusters=0))
    assert code == main.EXIT_VALIDATION_ERRORS
    summary = _summary(run)
    assert summary.loc["kmeans", "status"] == "bloqueado" and "n_clusters" in summary.loc["kmeans", "reason"]
    assert summary.loc["dbscan", "status"] == "ajustado"
    assert not (run / "clustering" / "kmeans" / "labels.csv").exists()
    assert not (workspace / "models" / run.name / "clustering_kmeans.joblib").exists()


def test_too_many_clusters_for_the_rows_is_blocked(workspace):
    code, run = _run(workspace, lambda c: c["clustering"]["kmeans"]["params"].update(n_clusters=300))
    assert code == main.EXIT_VALIDATION_ERRORS and _summary(run).loc["kmeans", "status"] == "bloqueado"


def test_visualization_and_comparison_can_be_disabled(workspace):
    def mutate(c):
        c["visualization"]["enabled"] = False
        c["comparison"]["enabled"] = False
    code, run = _run(workspace, mutate)
    assert code == main.EXIT_OK
    assert not list(run.rglob("*.png")) and not (run / "comparison").exists()
    assert (run / "clustering" / "kmeans" / "labels.csv").is_file()


def test_disabled_clustering_creates_no_clustering_folders(workspace):
    def mutate(c):
        for a in c["clustering"].values():
            a["enabled"] = False
    code, run = _run(workspace, mutate)
    assert code == main.EXIT_OK and not (run / "clustering").exists()


def test_input_dataset_is_never_modified(workspace):
    from src.utils.reproducibility import sha256_file
    path = workspace / "data" / "clean" / EXAMPLE_CSV.name
    before = sha256_file(path)
    _run(workspace)
    assert sha256_file(path) == before


def test_second_run_never_overwrites_the_first(workspace):
    cfg = edit_settings(workspace, lambda c: None)
    assert main.run(cfg, base_dir=workspace) == 0 and main.run(cfg, base_dir=workspace) == 0
    runs = sorted((workspace / "reports").iterdir())
    assert len(runs) == 2 and all((r / "clustering" / "kmeans" / "labels.csv").is_file() for r in runs)


def test_same_seed_gives_same_labels(workspace):
    cfg = edit_settings(workspace, lambda c: None)
    main.run(cfg, base_dir=workspace)
    main.run(cfg, base_dir=workspace)
    a, b = [pd.read_csv(r / "clustering" / "kmeans" / "labels.csv", encoding="utf-8-sig")["cluster"]
            for r in sorted((workspace / "reports").iterdir())]
    assert (a == b).all()


def test_stage_is_skipped_when_validation_has_global_errors(workspace):
    data = workspace / "data" / "clean" / EXAMPLE_CSV.name
    df = pd.read_csv(data)
    df.loc[0, "edad"] = None
    df.to_csv(data, index=False)
    code, run = _run(workspace)
    assert code == main.EXIT_VALIDATION_ERRORS and not (run / "clustering").exists()


OPTIONAL = importlib.util.find_spec("kmodes") is not None


@pytest.mark.skipif(not OPTIONAL, reason="requiere kmodes")
def test_all_eight_clustering_algorithms_run_end_to_end(workspace):
    def mutate(c):
        for a in c["clustering"].values():
            a["enabled"] = True
        c["clustering"]["dbscan"]["params"]["eps"] = 1.5
    code, run = _run(workspace, mutate)
    summary = _summary(run)
    assert code == main.EXIT_OK, summary[["status", "reason"]]
    assert set(summary["status"]) == {"ajustado"} and len(summary) == 8
    reusable = set(summary.index[summary["reusable"]])
    assert reusable == {"kmeans", "kprototypes", "kmodes", "gaussian_mixture", "birch"}
    saved = {p.stem.removeprefix("clustering_") for p in (workspace / "models" / run.name).glob("clustering_*.joblib")}
    assert saved == reusable
    cmp = pd.read_csv(run / "comparison" / "clustering_ari.csv", index_col=0, encoding="utf-8-sig")
    assert cmp.shape == (8, 8) and np.allclose(np.diag(cmp.to_numpy()), 1.0)
    text = (run / "comparison" / "informe_comparacion.md").read_text(encoding="utf-8")
    assert "ESPACIOS DISTINTOS" in text and "NO elige un mejor modelo" in text


def test_gmm_probabilities_and_hdbscan_strength_are_exported_per_row(workspace):
    def mutate(c):
        c["clustering"]["gaussian_mixture"]["enabled"] = True
        c["clustering"]["hdbscan"]["enabled"] = True
    _, run = _run(workspace, mutate)
    g = pd.read_csv(run / "clustering" / "gaussian_mixture" / "labels.csv", encoding="utf-8-sig")
    probs = g[[c for c in g.columns if c.startswith("prob_cluster_")]]
    assert probs.shape[1] == 3 and np.allclose(probs.sum(axis=1), 1.0)
    assert (g["max_probability"] == probs.max(axis=1)).all()
    assert (probs.to_numpy().argmax(axis=1) == g["cluster"].to_numpy()).all()
    h = pd.read_csv(run / "clustering" / "hdbscan" / "labels.csv", encoding="utf-8-sig")
    assert h["membership_strength"].between(0, 1).all()
    assert list(g.columns[:3]) == ["row_index", "cliente_id", "cluster"]

"""Integración de la Fase 5: `main.run` con detección de anomalías sobre el dataset sintético de ejemplo."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

import main
from src.algorithms.persistence import load_model_bundle, score_new
from src.utils.reproducibility import sha256_file

EXAMPLE_CSV = Path(__file__).resolve().parents[1] / "data" / "clean" / "ejemplo_sintetico_clientes.csv"
AD = "anomaly_detection"
ALGORITHMS = ["isolation_forest", "local_outlier_factor", "one_class_svm", "elliptic_envelope"]


def run_with(workspace: Path, mutate=None) -> tuple[int, Path]:
    path = workspace / "config" / "settings.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    # Para acelerar: solo anomalías (clustering y reducción se prueban en sus propios archivos).
    for section in cfg["clustering"].values():
        section["enabled"] = False
    for section in cfg["dimensionality_reduction"].values():
        section["enabled"] = False
    if mutate:
        mutate(cfg)
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    code = main.run(path, base_dir=workspace)
    return code, sorted((workspace / "reports").iterdir())[-1]


def summary(run: Path) -> pd.DataFrame:
    return pd.read_csv(run / AD / "anomaly_detection_summary.csv", encoding="utf-8-sig").set_index("algorithm")


def models(workspace: Path) -> Path:
    return sorted((workspace / "models").iterdir())[-1]


def project(tmp_path: Path, name: str | None = None) -> Path:
    """Copia el proyecto mínimo a una carpeta (nueva, si se indica `name`)."""
    from tests.conftest import _copy_project
    folder = tmp_path / name if name else tmp_path
    folder.mkdir(parents=True, exist_ok=True)
    return _copy_project(folder)


@pytest.fixture(scope="module")
def default_run(tmp_path_factory):
    """Una sola ejecución con la configuración entregada (anomalías), compartida por varias pruebas."""
    workspace = project(tmp_path_factory.mktemp("anomaly_default"))
    code, run = run_with(workspace)
    return workspace, code, run


# ------------------------------------------------------------------------------------------ éxito
def test_default_run_writes_all_outputs(default_run):
    workspace, code, run = default_run
    assert code == main.EXIT_OK
    expected = [f"{AD}/anomaly_detection_summary.csv", f"{AD}/anomaly_detection_capabilities.csv",
                "metrics/anomaly_detection_metrics.csv", "enriched_dataset/anomaly_flags_scores.csv",
                "comparison/informe_comparacion_anomalias.md", "comparison/anomaly_comparison_summary.csv",
                "comparison/anomaly_flag_jaccard.csv", "comparison/anomaly_topk_overlap.csv",
                "comparison/anomaly_rank_correlation.csv", "comparison/anomaly_comparison_external_metrics.csv",
                "visualizations/comparison/anomaly_jaccard.png", "visualizations/comparison/anomaly_marcadas.png",
                "visualizations/comparison/anomaly_topk.png"]
    for alg in ALGORITHMS:
        expected += [f"{AD}/{alg}/{f}" for f in ("scores.csv", "top_anomalies.csv", "variable_differences.csv",
                                                  "informe.md", "params_used.json")]
        expected += [f"visualizations/{AD}/{alg}_{p}.png" for p in
                     ("puntuaciones", "puntuaciones_ordenadas", "dispersion_2d", "variables")]
    for rel in expected:
        assert (run / rel).is_file(), rel
    info = json.loads((run / "run_info.json").read_text(encoding="utf-8"))
    assert info["phase"] == 6 and info["template_version"] == "0.6.0-fase6"
    assert set(info[AD]) == set(ALGORITHMS) and all(v["status"] == "ajustado" for v in info[AD].values())


def test_summary_describes_each_detector(default_run):
    _, _, run = default_run
    s = summary(run)
    assert (s["status"] == "ajustado").all() and (s["score_direction"] == "lower_is_more_anomalous").all()
    assert s.loc["local_outlier_factor", "detection_mode"] == "outlier_detection"
    assert bool(s.loc["local_outlier_factor", "only_fit_predict"]) and not bool(s.loc["local_outlier_factor", "reusable"])
    for alg in ("isolation_forest", "one_class_svm", "elliptic_envelope"):
        assert bool(s.loc[alg, "has_score_samples"]) and bool(s.loc[alg, "reusable"])
    assert (s["n_anomalies"] > 0).all() and (s["n_anomalies"] < s["n_rows"]).all()
    assert s.loc["isolation_forest", "anomaly_pct"] == pytest.approx(5.0, abs=0.7)


def test_scores_keep_the_id_correspondence_and_original_values(default_run):
    _, _, run = default_run
    df = pd.read_csv(EXAMPLE_CSV)
    for alg in ALGORITHMS:
        scores = pd.read_csv(run / AD / alg / "scores.csv", encoding="utf-8-sig")
        assert len(scores) == len(df) and list(scores["cliente_id"]) == list(df["cliente_id"])
        assert (scores["is_anomaly"] == (scores["score"] < scores["threshold"]).astype(int)).all()
        assert scores["rank"].min() == 1 and scores["row_index"].tolist() == list(range(len(df)))


def test_enriched_dataset_keeps_all_original_variables_and_rows(default_run):
    _, _, run = default_run
    df = pd.read_csv(EXAMPLE_CSV)
    enriched = pd.read_csv(run / "enriched_dataset" / "anomaly_flags_scores.csv", encoding="utf-8-sig")
    assert len(enriched) == len(df)                              # nunca se elimina una observación
    assert list(enriched.columns[:len(df.columns)]) == list(df.columns)
    pd.testing.assert_frame_equal(enriched[df.columns], df, check_dtype=False)
    for alg in ALGORITHMS:
        assert {f"{alg}_score", f"{alg}_is_anomaly", f"{alg}_rank"} <= set(enriched.columns)
    assert enriched["n_algorithms_flagged"].between(0, len(ALGORITHMS)).all()
    assert (enriched["n_algorithms_flagged"] ==
            sum(enriched[f"{a}_is_anomaly"] for a in ALGORITHMS)).all()


def test_top_anomalies_list_original_values_and_salient_variables(default_run):
    _, _, run = default_run
    df = pd.read_csv(EXAMPLE_CSV).set_index("cliente_id")
    top = pd.read_csv(run / AD / "local_outlier_factor" / "top_anomalies.csv", encoding="utf-8-sig")
    assert len(top) == 20 and top["rank"].is_monotonic_increasing
    for _, r in top.head(5).iterrows():
        assert r["ingreso_mensual"] == pytest.approx(df.loc[r["cliente_id"], "ingreso_mensual"])
    assert "variables_destacadas" in top.columns
    # La anomalía más fuerte del ejemplo es un ingreso extremo.
    assert "ingreso_mensual" in top.loc[0, "variables_destacadas"]


def test_external_evaluation_uses_reference_label_only_after_fitting(default_run):
    _, _, run = default_run
    s = summary(run)
    assert (s["reference_status"] == "disponible").all()
    assert s.loc["local_outlier_factor", "roc_auc"] > 0.95
    metrics = pd.read_csv(run / "metrics" / "anomaly_detection_metrics.csv", encoding="utf-8-sig")
    assert {"interna", "externa"} == set(metrics["kind"])
    # La etiqueta real es una columna auxiliar: ningún detector la usó como variable.
    info = json.loads((run / "run_info.json").read_text(encoding="utf-8"))
    assert "__atipico" not in info["columns"]["used_for_modeling"]
    for alg in ALGORITHMS:
        assert "__atipico" not in (run / AD / alg / "informe.md").read_text(encoding="utf-8").split("## Preparación")[1].split("## Modo")[0]


def test_reports_state_direction_threshold_and_mode(default_run):
    _, _, run = default_run
    text = (run / AD / "local_outlier_factor" / "informe.md").read_text(encoding="utf-8")
    assert "MÁS BAJO indica una observación MÁS anómala" in text and "negative_outlier_factor_" in text
    assert "outlier detection" in text and "Puntuación ≠ etiqueta" in text
    assert "No se guarda como modelo" in text
    ocsvm = (run / AD / "one_class_svm" / "informe.md").read_text(encoding="utf-8")
    assert "nu" in ocsvm and "novelty detection" in ocsvm
    cmp = (run / "comparison" / "informe_comparacion_anomalias.md").read_text(encoding="utf-8")
    assert "NO se comparan ni se promedian" in cmp and "no elige un 'mejor' detector" in cmp
    assert "mejor detector:" not in cmp.lower() and "ganador" not in cmp.lower()


def test_models_saved_only_for_detectors_that_score_new_rows(default_run):
    workspace, _, _ = default_run
    saved = {p.name for p in models(workspace).glob("anomaly_*.joblib")}
    assert saved == {"anomaly_isolation_forest.joblib", "anomaly_one_class_svm.joblib", "anomaly_elliptic_envelope.joblib"}


def test_saved_model_reproduces_scores_on_the_original_rows(default_run):
    workspace, _, run = default_run
    df = pd.read_csv(EXAMPLE_CSV)
    for alg in ("isolation_forest", "one_class_svm", "elliptic_envelope"):
        bundle = load_model_bundle(models(workspace) / f"anomaly_{alg}.joblib")
        out = score_new(bundle, df)
        scores = pd.read_csv(run / AD / alg / "scores.csv", encoding="utf-8-sig")
        np.testing.assert_allclose(out["scores"], scores["score"].to_numpy(), rtol=1e-9, atol=1e-9)
        np.testing.assert_array_equal(out["is_anomaly"].astype(int), scores["is_anomaly"].to_numpy())


def test_input_dataset_is_never_modified(default_run):
    workspace, _, _ = default_run
    assert sha256_file(workspace / "data" / "clean" / EXAMPLE_CSV.name) == sha256_file(EXAMPLE_CSV)


# ------------------------------------------------------------------------------------------ configuraciones
def test_lof_novelty_true_is_saved_and_scores_new_rows(tmp_path):
    workspace = project(tmp_path)

    def mutate(cfg):
        cfg[AD]["local_outlier_factor"]["params"]["novelty"] = True
    code, run = run_with(workspace, mutate)
    assert code == main.EXIT_OK
    s = summary(run)
    assert s.loc["local_outlier_factor", "detection_mode"] == "novelty_detection" and bool(s.loc["local_outlier_factor", "reusable"])
    bundle = load_model_bundle(models(workspace) / "anomaly_local_outlier_factor.joblib")
    out = score_new(bundle, pd.read_csv(EXAMPLE_CSV).head(8))
    assert out["scores"].shape == (8,)


def test_invalid_parameters_block_only_that_detector(tmp_path):
    workspace = project(tmp_path)

    def mutate(cfg):
        cfg[AD]["one_class_svm"]["params"]["nu"] = 1.0           # scikit-learn lo acepta; el ajuste falla
        cfg[AD]["local_outlier_factor"]["params"]["n_neighbors"] = 300      # = número de filas
    code, run = run_with(workspace, mutate)
    assert code == main.EXIT_VALIDATION_ERRORS
    s = summary(run)
    assert s.loc["one_class_svm", "status"] == "bloqueado" and "nu" in s.loc["one_class_svm", "reason"]
    assert s.loc["local_outlier_factor", "status"] == "bloqueado" and "n_neighbors" in s.loc["local_outlier_factor", "reason"]
    assert s.loc["isolation_forest", "status"] == "ajustado" and s.loc["elliptic_envelope", "status"] == "ajustado"
    assert (run / AD / "isolation_forest" / "scores.csv").is_file()
    assert not (run / AD / "one_class_svm").exists()
    assert not (models(workspace) / "anomaly_one_class_svm.joblib").exists()


def test_missing_reference_column_is_a_warning_not_an_error(tmp_path):
    workspace = project(tmp_path)

    def mutate(cfg):
        cfg["evaluation"][AD]["reference_label_column"] = "no_existe"
    code, run = run_with(workspace, mutate)
    assert code == main.EXIT_OK
    s = summary(run)
    assert (s["reference_status"] == "no_encontrada").all() and s["roc_auc"].isna().all()
    metrics = pd.read_csv(run / "metrics" / "anomaly_detection_metrics.csv", encoding="utf-8-sig")
    external = metrics[metrics["kind"] == "externa"]
    assert (external["status"] == "no_calculada").all() and external["value"].isna().all()


def test_no_reference_column_configured_skips_external_metrics(tmp_path):
    workspace = project(tmp_path)

    def mutate(cfg):
        cfg["evaluation"][AD]["reference_label_column"] = None
    code, run = run_with(workspace, mutate)
    assert code == main.EXIT_OK
    metrics = pd.read_csv(run / "metrics" / "anomaly_detection_metrics.csv", encoding="utf-8-sig")
    assert (metrics[metrics["kind"] == "externa"]["status"] == "no_aplica").all()


def test_only_enabled_detectors_run_and_none_enabled_creates_nothing(tmp_path):
    workspace = project(tmp_path)

    def mutate(cfg):
        for name, section in cfg[AD].items():
            section["enabled"] = name == "isolation_forest"
    code, run = run_with(workspace, mutate)
    assert code == main.EXIT_OK and list(summary(run).index) == ["isolation_forest"]
    assert not (run / "visualizations" / "comparison" / "anomaly_jaccard.png").exists()   # un solo detector: sin comparación gráfica

    workspace2 = project(tmp_path, "otro")

    def none(cfg):
        for section in cfg[AD].values():
            section["enabled"] = False
    code2, run2 = run_with(workspace2, none)
    assert code2 == main.EXIT_OK and not (run2 / AD).exists()


def test_visualization_disabled_still_writes_tables(tmp_path):
    workspace = project(tmp_path)

    def mutate(cfg):
        cfg["visualization"]["enabled"] = False
    code, run = run_with(workspace, mutate)
    assert code == main.EXIT_OK
    assert (run / AD / "isolation_forest" / "scores.csv").is_file()
    assert not list((run / "visualizations").rglob("*.png")) if (run / "visualizations").exists() else True


def test_two_runs_never_overwrite_each_other(tmp_path):
    workspace = project(tmp_path)
    run_with(workspace)
    run_with(workspace)
    assert len(list((workspace / "reports").iterdir())) == 2
    assert len(list((workspace / "models").iterdir())) == 2


def test_same_seed_gives_identical_scores(tmp_path):
    a = project(tmp_path, "a")
    b = project(tmp_path, "b")
    _, run_a = run_with(a)
    _, run_b = run_with(b)
    for alg in ALGORITHMS:
        sa = pd.read_csv(run_a / AD / alg / "scores.csv", encoding="utf-8-sig")
        sb = pd.read_csv(run_b / AD / alg / "scores.csv", encoding="utf-8-sig")
        pd.testing.assert_frame_equal(sa, sb)


def test_new_settings_keys_are_validated(tmp_path):
    from src.utils.settings import ConfigError, load_settings
    workspace = project(tmp_path)
    path = workspace / "config" / "settings.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key, bad in (("top_n_observations", 0), ("max_flagged_pct_warning", 150), ("agreement_top_k", 0),
                     ("reference_label_column", 5)):
        broken = yaml.safe_load(yaml.safe_dump(cfg))
        broken["evaluation"][AD][key] = bad
        path.write_text(yaml.safe_dump(broken, allow_unicode=True, sort_keys=False), encoding="utf-8")
        with pytest.raises(ConfigError, match=key):
            load_settings(path)

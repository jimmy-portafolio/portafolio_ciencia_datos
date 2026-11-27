"""Integración de la Fase 2: `main.run` prepara los datos de cada algoritmo y deja su rastro."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

import main
from src.preparation.persistence import load_preparer
from src.utils.reproducibility import sha256_file
from tests.test_main_integration import EXAMPLE_CSV, SETTINGS, edit_settings, only_run_dir  # noqa: F401


@pytest.fixture
def workspace(tmp_path) -> Path:
    (tmp_path / "config").mkdir()
    (tmp_path / "data" / "clean").mkdir(parents=True)
    shutil.copyfile(EXAMPLE_CSV, tmp_path / "data" / "clean" / EXAMPLE_CSV.name)
    shutil.copyfile(SETTINGS, tmp_path / "config" / "settings.yaml")
    return tmp_path


def run_ok(workspace):
    assert main.run(workspace / "config" / "settings.yaml", base_dir=workspace) == main.EXIT_OK
    run_dir = only_run_dir(workspace)
    summary = pd.read_csv(run_dir / "preparation" / "preparation_summary.csv", encoding="utf-8-sig")
    return run_dir, summary.set_index("algorithm")


# --------------------------------------------------------------------- archivos
def test_preparation_outputs_exist(workspace):
    run_dir, summary = run_ok(workspace)
    for name in ("preparation_profiles.json", "preparation_traces.json", "preparation_summary.csv"):
        assert (run_dir / "preparation" / name).is_file(), name
    models = workspace / "models" / run_dir.name
    prepared = summary[summary["status"] == "preparado"]
    assert len(prepared) >= 4
    for algorithm, row in prepared.iterrows():
        assert row["model_file"] == f"preparation_{algorithm}.joblib"
        assert (models / row["model_file"]).is_file()


def test_enabled_algorithms_are_prepared_and_the_rest_are_not_listed(workspace):
    _, summary = run_ok(workspace)
    assert summary.loc["kmeans", "status"] == "preparado"
    assert summary.loc["kmeans", "n_resulting_columns"] > summary.loc["kmeans", "n_original_columns"]
    assert summary.loc["pca", "output"] == "dense"
    assert summary.loc["isolation_forest", "numeric_scaling"] == "none"
    assert "hdbscan" not in summary.index                          # desactivado en settings.yaml: no se prepara
    assert not list((workspace / "models").rglob("preparation_hdbscan.joblib"))


def test_summary_counts_are_written_as_integers(workspace):
    run_dir, _ = run_ok(workspace)
    raw = pd.read_csv(run_dir / "preparation" / "preparation_summary.csv", encoding="utf-8-sig", dtype=str)
    kmeans = raw[raw["algorithm"] == "kmeans"].iloc[0]
    assert (kmeans["n_original_columns"], kmeans["n_resulting_columns"], kmeans["n_rows_fit"]) == ("9", "15", "300")


def test_run_info_records_the_preparation(workspace):
    run_dir, summary = run_ok(workspace)
    info = json.loads((run_dir / "run_info.json").read_text(encoding="utf-8"))
    assert info["template_version"].startswith("0.") and "fase" in info["template_version"]
    assert info["preparation"]["kmeans"]["status"] == "preparado"


def test_traces_document_each_algorithm(workspace):
    run_dir, _ = run_ok(workspace)
    traces = json.loads((run_dir / "preparation" / "preparation_traces.json").read_text(encoding="utf-8"))
    kmeans = traces["kmeans"]
    assert kmeans["scaling"] == "standard" and kmeans["output"] == "sparse"
    assert "pais" in {c for cols in kmeans["columns_used"].values() for c in cols}      # constante: se advierte, no se elimina
    pca = traces["pca"]
    excluded = {e["column"] for e in pca["columns_excluded_for_algorithm"]}
    assert {"departamento", "tipo_plan", "nivel_educativo"} <= excluded


# ----------------------------------------------------------- modelos guardados
def test_saved_preparer_reproduces_the_preparation(workspace):
    run_dir, _ = run_ok(workspace)
    payload = load_preparer(workspace / "models" / run_dir.name / "preparation_kmeans.joblib")
    df = pd.read_csv(workspace / "data" / "clean" / EXAMPLE_CSV.name)
    X = payload["preparer"].transform(df)
    assert X.shape[0] == len(df) and X.shape[1] == len(payload["preparer"].feature_names_)
    assert payload["algorithm"] == "kmeans" and payload["template_version"] == main.TEMPLATE_VERSION


def test_input_dataset_untouched_by_preparation(workspace):
    data = workspace / "data" / "clean" / EXAMPLE_CSV.name
    before = (sha256_file(data), data.stat().st_mtime_ns)
    run_ok(workspace)
    assert (sha256_file(data), data.stat().st_mtime_ns) == before


def test_second_run_does_not_overwrite_models(workspace):
    cfg = workspace / "config" / "settings.yaml"
    main.run(cfg, base_dir=workspace)
    main.run(cfg, base_dir=workspace)
    runs = sorted(p.name for p in (workspace / "models").iterdir())
    assert len(runs) == 2 and all(any(p.iterdir()) for p in (workspace / "models").iterdir())


# --------------------------------------------------------------- privacidad
def test_prepared_matrix_is_not_written_by_default(workspace):
    run_dir, _ = run_ok(workspace)
    assert not (run_dir / "preparation" / "audit").exists()
    assert not list(workspace.rglob("*_prepared.*"))


def test_prepared_matrix_is_written_only_when_enabled_and_warns(workspace):
    cfg = edit_settings(workspace, lambda c: c["preparation"].update(
        algorithms={"kmeans": {"export_prepared_matrix": True}}))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_OK
    run_dir = only_run_dir(workspace)
    assert (run_dir / "preparation" / "audit" / "kmeans_prepared.npz").is_file()
    assert not (run_dir / "preparation" / "audit" / "pca_prepared.npz").exists()
    log = (workspace / "logs" / f"{run_dir.name}.log").read_text(encoding="utf-8")
    assert "export_prepared_matrix=true" in log


def test_preparation_reports_and_logs_contain_no_record_values(workspace):
    run_dir, _ = run_ok(workspace)
    df = pd.read_csv(EXAMPLE_CSV)
    secrets = set(df["cliente_id"]) | set(df["departamento"]) | set(df["tipo_plan"]) | set(df["nivel_educativo"])
    blob = "\n".join(p.read_text(encoding="utf-8-sig") for p in (run_dir / "preparation").rglob("*")
                     if p.is_file() and p.suffix in {".json", ".csv"})
    blob += (workspace / "logs" / f"{run_dir.name}.log").read_text(encoding="utf-8")
    assert not [s for s in secrets if s in blob]


# --------------------------------------------------------------------- bloqueos
def test_blocked_preparation_gives_exit_code_2_and_explains(workspace):
    # Se exige One-Hot con un límite de categorías imposible: debe detenerse pidiendo una decisión.
    cfg = edit_settings(workspace, lambda c: c["preparation"]["defaults"].update(max_onehot_categories=2))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_VALIDATION_ERRORS
    run_dir = only_run_dir(workspace)
    summary = pd.read_csv(run_dir / "preparation" / "preparation_summary.csv", encoding="utf-8-sig").set_index("algorithm")
    assert summary.loc["kmeans", "status"] == "bloqueado"
    assert "demasiadas columnas" in summary.loc["kmeans", "reason"]
    assert summary.loc["pca", "status"] == "preparado"            # un bloqueo no impide preparar los demás


def test_incoherent_override_is_a_config_error_and_creates_nothing(workspace):
    cfg = edit_settings(workspace, lambda c: c["preparation"].update(
        algorithms={"kmeans": {"numeric_scaling": "logaritmico"}}))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_CONFIG_OR_LOAD_ERROR
    assert not (workspace / "reports").exists() and not (workspace / "models").exists()


def test_profile_conflict_blocks_only_that_algorithm(workspace):
    cfg = edit_settings(workspace, lambda c: c["preparation"].update(
        algorithms={"kmeans": {"categorical_encoding": "original"}}))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_VALIDATION_ERRORS
    summary = pd.read_csv(only_run_dir(workspace) / "preparation" / "preparation_summary.csv",
                          encoding="utf-8-sig").set_index("algorithm")
    assert summary.loc["kmeans", "status"] == "bloqueado"
    assert "no admite categóricas sin codificar" in summary.loc["kmeans", "reason"]


def test_validation_errors_skip_preparation_entirely(workspace):
    data = workspace / "data" / "clean" / EXAMPLE_CSV.name
    df = pd.read_csv(data)
    df.loc[0, "edad"] = None
    df.to_csv(data, index=False)
    assert main.run(workspace / "config" / "settings.yaml", base_dir=workspace) == main.EXIT_VALIDATION_ERRORS
    assert not (only_run_dir(workspace) / "preparation").exists()
    assert not (workspace / "models").exists()

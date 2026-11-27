"""Pruebas de la trazabilidad (Fase 6): manifiesto, hashes, verificación y listado de ejecuciones."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pandas as pd

from src.preparation.preparation_profiles import PreparationProfile
from src.tracking.experiment_tracking import (
    MANIFEST_NAME, build_manifest, format_runs, list_generated_files, list_runs, verify_manifest, write_manifest)
from src.utils.reproducibility import sha256_file
from tests.conftest import make_settings

SECRET_ROW_VALUE = "VALOR_SECRETO_DE_UNA_FILA"


def make_run(tmp_path, with_models=True):
    run_dir = tmp_path / "reports" / "ejecucion_20260101_000000"
    (run_dir / "clustering" / "kmeans").mkdir(parents=True)
    (run_dir / "clustering" / "kmeans" / "labels.csv").write_text(f"id,cluster\n{SECRET_ROW_VALUE},0\n", encoding="utf-8")
    (run_dir / "informe.md").write_text("# informe\n", encoding="utf-8")
    models_dir = tmp_path / "models" / run_dir.name
    models_dir.mkdir(parents=True)
    if with_models:
        (models_dir / "clustering_kmeans.joblib").write_bytes(b"modelo-falso")
    run_info = {"run_id": run_dir.name, "template_version": "0.6.0-fase6", "phase": 6, "started_at": "2026-01-01T00:00:00",
                "random_seed": 42, "config_file": "config/settings.yaml", "config_sha256": "abc",
                "input": {"file": "data/x.csv", "dataset_name": "x", "sha256": "def", "n_rows": 10, "n_columns": 3},
                "columns": {"used_for_modeling": ["edad"], "id": ["id"]}, "environment": {"python": "3.13"},
                "preproc_template_trace": None, "clustering": {"kmeans": {"status": "ajustado"}}}
    (run_dir / "run_info.json").write_text(json.dumps(run_info), encoding="utf-8")
    stage = {"clustering": {"kmeans": {"status": "ajustado", "model_file": "clustering_kmeans.joblib", "reason": ""}},
             "dimensionality_reduction": {}, "anomaly_detection": {}}
    arts = {"kmeans": {"preparer": SimpleNamespace(selection=SimpleNamespace(used=["edad"])),
                       "profile": PreparationProfile(algorithm="kmeans")}}
    return run_dir, models_dir, run_info, stage, arts


def manifest_for(tmp_path, **kw):
    run_dir, models_dir, run_info, stage, arts = make_run(tmp_path, **kw)
    settings = make_settings(clustering={"kmeans": {"params": {"n_clusters": 3}}})
    m = build_manifest(run_info, settings, stage, arts, {"kmeans": {"n_resulting_columns": 4}}, run_dir, models_dir)
    return run_dir, m


def test_manifest_records_input_config_environment_and_seed(tmp_path):
    _, m = manifest_for(tmp_path)
    assert m["input"]["sha256"] == "def" and m["input"]["n_rows"] == 10
    assert m["configuration"] == {"file": "config/settings.yaml", "sha256": "abc", "random_seed": 42}
    assert m["environment"]["python"] == "3.13" and m["template_version"] == "0.6.0-fase6"
    assert m["columns"]["used_for_modeling"] == ["edad"]


def test_manifest_records_algorithm_parameters_variables_and_preparation(tmp_path):
    _, m = manifest_for(tmp_path)
    rec = m["algorithms"]["clustering/kmeans"]
    assert rec["configured_params"] == {"n_clusters": 3}
    assert rec["original_variables_used"] == ["edad"]
    assert rec["preparation"]["numeric_scaling"] == "standard" and rec["preparation"]["n_prepared_columns"] == 4


def test_generated_files_have_size_and_real_sha256(tmp_path):
    run_dir, m = manifest_for(tmp_path)
    by_name = {f["file"]: f for f in m["generated_files"]}
    assert by_name["informe.md"]["sha256"] == sha256_file(run_dir / "informe.md")
    assert by_name["informe.md"]["bytes"] == (run_dir / "informe.md").stat().st_size
    assert "clustering/kmeans/labels.csv" in by_name                   # rutas relativas con /
    assert MANIFEST_NAME not in by_name                                # el manifiesto no se incluye a sí mismo


def test_models_are_listed_with_their_hash(tmp_path):
    _, m = manifest_for(tmp_path)
    assert m["models"][0]["file"] == "clustering_kmeans.joblib" and len(m["models"][0]["sha256"]) == 64


def test_no_models_gives_empty_list(tmp_path):
    run_dir, models_dir, run_info, stage, arts = make_run(tmp_path, with_models=False)
    stage["clustering"]["kmeans"]["model_file"] = ""
    m = build_manifest(run_info, make_settings(), stage, arts, {}, run_dir, models_dir)
    assert m["models"] == []


def test_large_files_are_listed_without_hash(tmp_path):
    run_dir, *_ = make_run(tmp_path)
    (run_dir / "grande.bin").write_bytes(b"x" * 2048)
    files = {f["file"]: f for f in list_generated_files(run_dir, True, max_hash_mb=0.001)}
    assert files["grande.bin"]["sha256"] is None and files["informe.md"]["sha256"] is not None


def test_hashing_can_be_switched_off(tmp_path):
    run_dir, *_ = make_run(tmp_path)
    assert all(f["sha256"] is None for f in list_generated_files(run_dir, False))


def test_manifest_never_contains_row_values(tmp_path):
    run_dir, m = manifest_for(tmp_path)
    path = write_manifest(run_dir, m)
    text = path.read_text(encoding="utf-8")
    assert SECRET_ROW_VALUE not in text and "no contiene valores de filas" in text


def test_verify_manifest_detects_changes_and_missing_files(tmp_path):
    run_dir, m = manifest_for(tmp_path)
    write_manifest(run_dir, m)
    assert verify_manifest(run_dir) == []
    (run_dir / "informe.md").write_text("# cambiado\n", encoding="utf-8")
    (run_dir / "clustering" / "kmeans" / "labels.csv").unlink()
    problems = verify_manifest(run_dir)
    assert "cambió informe.md" in problems and "falta clustering/kmeans/labels.csv" in problems


def test_verify_without_manifest_reports_it(tmp_path):
    assert verify_manifest(tmp_path)[0].startswith("no existe")


def test_list_runs_summarizes_previous_runs_without_modifying_them(tmp_path):
    run_dir, m = manifest_for(tmp_path)
    write_manifest(run_dir, m)
    before = {p: p.read_bytes() for p in run_dir.rglob("*") if p.is_file()}
    runs = list_runs(tmp_path / "reports")
    assert runs[0]["run_id"] == run_dir.name and runs[0]["n_fitted"] == 1 and runs[0]["has_manifest"]
    assert runs[0]["dataset"] == "x" and runs[0]["seed"] == 42
    assert before == {p: p.read_bytes() for p in run_dir.rglob("*") if p.is_file()}
    assert run_dir.name in format_runs(runs)


def test_list_runs_tolerates_empty_missing_and_broken_folders(tmp_path):
    assert list_runs(tmp_path / "nada") == [] and format_runs([]) == "No hay ejecuciones anteriores."
    broken = tmp_path / "reports" / "rota"
    broken.mkdir(parents=True)
    (broken / "run_info.json").write_text("{no es json", encoding="utf-8")
    (tmp_path / "reports" / "sin_info").mkdir()
    runs = list_runs(tmp_path / "reports")
    assert len(runs) == 1 and runs[0]["problem"] == "run_info.json ilegible"
    assert "ilegible" in format_runs(runs)


def test_manifest_stability_and_sweeps_sections_use_summary_rows(tmp_path):
    run_dir, models_dir, run_info, stage, arts = make_run(tmp_path)
    stab = {"clustering/kmeans": SimpleNamespace(to_row=lambda: {"level": "alta"}, seeds=[1, 2, 3])}
    sw = {"clustering/kmeans": SimpleNamespace(to_row=lambda: {"parameter": "n_clusters"})}
    m = build_manifest(run_info, make_settings(), stage, arts, {}, run_dir, models_dir, stab, sw, {"export/x.csv": "escrito"})
    assert m["stability"]["clustering/kmeans"]["level"] == "alta"
    assert m["stability_seeds"]["clustering/kmeans"] == [1, 2, 3]
    assert m["sweeps"]["clustering/kmeans"]["parameter"] == "n_clusters" and m["export"] == {"export/x.csv": "escrito"}


def test_manifest_includes_enriched_dataset_summary_without_values(tmp_path):
    run_dir, models_dir, run_info, stage, arts = make_run(tmp_path)
    unified = SimpleNamespace(join_method="identificadores: id", joined=["clustering/kmeans"], not_joined={},
                              frame=pd.DataFrame({"a": [SECRET_ROW_VALUE]}))
    m = build_manifest(run_info, make_settings(), stage, arts, {}, run_dir, models_dir, unified=unified)
    assert m["enriched_dataset"] == {"join_method": "identificadores: id", "joined": ["clustering/kmeans"],
                                     "not_joined": {}, "n_rows": 1, "n_columns": 1}
    assert SECRET_ROW_VALUE not in json.dumps(m, default=str)

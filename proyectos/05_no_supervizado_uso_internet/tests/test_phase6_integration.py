"""Integración de la Fase 6: `main.run` completo (estabilidad, barridos, dataset enriquecido, comparación general,
exportación y trazabilidad) sobre el dataset de ejemplo."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml

import main
from src.tracking.experiment_tracking import verify_manifest
from tests.conftest import _copy_project

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = PROJECT_ROOT / "data" / "clean" / "ejemplo_sintetico_clientes.csv"
ID_PATTERN = re.compile(r"\bC\d{4}\b")           # los ids del ejemplo: C0001 ... C0300


@pytest.fixture(scope="module")
def full_run(tmp_path_factory):
    """UNA ejecución completa con el settings.yaml real, compartida por las pruebas de este módulo."""
    workspace = _copy_project(tmp_path_factory.mktemp("fase6"))
    code = main.run(workspace / "config" / "settings.yaml", base_dir=workspace)
    runs = sorted((workspace / "reports").iterdir())
    return SimpleRun(workspace, code, runs[0])


class SimpleRun:
    def __init__(self, workspace: Path, code: int, run_dir: Path):
        self.workspace, self.code, self.run_dir = workspace, code, run_dir
        self.info = json.loads((run_dir / "run_info.json").read_text(encoding="utf-8"))


def test_exit_code_and_version(full_run):
    assert full_run.code == main.EXIT_OK
    assert full_run.info["phase"] == 6 and full_run.info["template_version"] == "0.6.0-fase6"


@pytest.mark.parametrize("relative", [
    "stability/stability_summary.csv", "stability/informe_estabilidad.md", "metrics/stability_metrics.csv",
    "sweeps/sweeps_summary.csv", "sweeps/informe_barridos.md",
    "comparison/informe_comparacion_general.md", "comparison/general_overview.csv",
    "comparison/general_variables_used.csv", "comparison/general_cluster_anomaly.csv",
    "export/dataset_enriquecido.csv", "export/column_dictionary.csv", "export/dataset_enriquecido.parquet",
    "export/dataset_enriquecido.xlsx", "export/resumen_resultados.xlsx", "run_manifest.json", "run_info.json",
])
def test_phase6_files_exist(full_run, relative):
    assert (full_run.run_dir / relative).is_file(), relative


def test_enriched_dataset_keeps_original_columns_and_aligns_results_by_id(full_run):
    original = pd.read_csv(EXAMPLE, dtype=str, keep_default_na=False)
    enriched = pd.read_csv(full_run.run_dir / "export" / "dataset_enriquecido.csv", dtype=str, keep_default_na=False)
    assert len(enriched) == len(original) == 300
    assert list(enriched.columns[:len(original.columns)]) == list(original.columns)
    assert enriched[original.columns].equals(original)                       # originales idénticas, texto a texto
    # La columna del detector coincide, fila a fila por id, con su archivo de resultados (que está en otro orden)
    scores = pd.read_csv(full_run.run_dir / "anomaly_detection" / "isolation_forest" / "scores.csv",
                         dtype={"cliente_id": str})
    merged = enriched[["cliente_id", "isolation_forest_is_anomaly"]].merge(
        scores[["cliente_id", "is_anomaly"]], on="cliente_id", validate="one_to_one")
    assert (merged["isolation_forest_is_anomaly"].str.lower() == merged["is_anomaly"].astype(str).str.lower()).all()
    assert full_run.info["export"]["export/dataset_enriquecido.csv"] == "escrito"


def test_dictionary_covers_every_enriched_column(full_run):
    enriched = pd.read_csv(full_run.run_dir / "export" / "dataset_enriquecido.csv", nrows=1)
    dictionary = pd.read_csv(full_run.run_dir / "export" / "column_dictionary.csv")
    assert sorted(dictionary["column"]) == sorted(enriched.columns)


def test_manifest_matches_the_files_on_disk(full_run):
    assert verify_manifest(full_run.run_dir) == []
    m = json.loads((full_run.run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert m["input"]["sha256"] == full_run.info["input"]["sha256"] and m["run_id"] == full_run.run_dir.name
    assert any(f["file"] == "run_info.json" for f in m["generated_files"])
    assert m["models"] and all(len(x["sha256"]) == 64 for x in m["models"])
    assert m["enriched_dataset"]["not_joined"] == {}


def test_run_info_records_stability_sweeps_and_export(full_run):
    assert full_run.info["stability"] and full_run.info["sweeps"]
    assert any(v["status"] == "evaluada" for v in full_run.info["stability"].values())


def test_comparison_does_not_pick_a_best_model(full_run):
    text = (full_run.run_dir / "comparison" / "informe_comparacion_general.md").read_text(encoding="utf-8")
    assert "NO elige un mejor modelo" in text
    assert "Avisos de comparabilidad" in text and "escalados distintos" in text


def test_reports_and_logs_contain_no_record_ids(full_run):
    """Los .md y los logs llevan solo recuentos y nombres; los ids solo van en los archivos por fila."""
    for path in list(full_run.run_dir.rglob("*.md")) + list((full_run.workspace / "logs").glob("*.log")):
        assert not ID_PATTERN.search(path.read_text(encoding="utf-8")), path.name
    for rel in ("comparison/general_cluster_anomaly.csv", "comparison/general_overview.csv",
                "stability/stability_summary.csv", "run_manifest.json", "run_info.json"):
        assert not ID_PATTERN.search((full_run.run_dir / rel).read_text(encoding="utf-8")), rel


def test_input_dataset_is_untouched(full_run):
    assert (full_run.workspace / "data" / "clean" / EXAMPLE.name).read_bytes() == EXAMPLE.read_bytes()


def test_second_run_never_overwrites_the_first(full_run, tmp_path_factory):
    """Se ejecuta de nuevo (sin las etapas pesadas, para ir rápido) y se comprueba que la primera sigue intacta."""
    ws = full_run.workspace
    path = ws / "config" / "settings.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg["stability"]["enabled"] = False
    cfg["sweeps"]["enabled"] = False
    for family in ("dimensionality_reduction", "anomaly_detection"):
        for section in cfg[family].values():
            section["enabled"] = False
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    first_files = {p: p.read_bytes() for p in full_run.run_dir.rglob("*") if p.is_file()}
    assert main.run(path, base_dir=ws) == main.EXIT_OK
    runs = sorted((ws / "reports").iterdir())
    assert len(runs) >= 2 and runs[0] == full_run.run_dir
    assert {p: p.read_bytes() for p in full_run.run_dir.rglob("*") if p.is_file()} == first_files
    assert verify_manifest(full_run.run_dir) == []
    second = json.loads((runs[-1] / "run_info.json").read_text(encoding="utf-8"))
    assert second["run_id"] != full_run.info["run_id"] and second["stability"] == {}


def test_list_runs_option_lists_without_running(full_run, capsys):
    ws = full_run.workspace
    before = sorted(p.name for p in (ws / "reports").iterdir())
    assert main.list_previous_runs(ws / "config" / "settings.yaml", base_dir=ws) == main.EXIT_OK
    out = capsys.readouterr().out
    assert full_run.run_dir.name in out and "0.6.0-fase6" in out
    assert sorted(p.name for p in (ws / "reports").iterdir()) == before


# ----------------------------------------------------------------- interruptores (rápidas)
def run_fast(workspace: Path, mutate) -> tuple[int, Path]:
    path = workspace / "config" / "settings.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(cfg)
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    code = main.run(path, base_dir=workspace)
    return code, sorted((workspace / "reports").iterdir())[-1]


def test_switches_turn_off_each_phase6_stage(workspace):
    def mutate(cfg):
        cfg["comparison"]["general"] = False
        cfg["stability"]["enabled"] = False
        cfg["sweeps"]["enabled"] = False
        cfg["export"]["enabled"] = False

    code, run = run_fast(workspace, mutate)
    assert code == main.EXIT_OK
    for rel in ("stability", "sweeps", "export", "comparison/informe_comparacion_general.md"):
        assert not (run / rel).exists(), rel
    assert (run / "run_manifest.json").is_file() and (run / "run_info.json").is_file()   # la trazabilidad siempre se escribe


def test_run_with_validation_errors_does_not_crash_phase6(workspace):
    shutil.copyfile(EXAMPLE, workspace / "data" / "clean" / "tiny.csv")
    pd.read_csv(EXAMPLE).head(3).to_csv(workspace / "data" / "clean" / "tiny.csv", index=False)

    def mutate(cfg):
        cfg["input"]["path"] = "data/clean/tiny.csv"

    code, run = run_fast(workspace, mutate)
    assert code == main.EXIT_VALIDATION_ERRORS
    assert (run / "run_manifest.json").is_file()
    assert not (run / "export").exists()

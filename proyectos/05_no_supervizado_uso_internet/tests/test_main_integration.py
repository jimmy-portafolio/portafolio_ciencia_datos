"""Prueba de integración: ejecuta `main.run` de principio a fin con el dataset sintético de ejemplo."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd
import yaml

import main
from src.utils.reproducibility import create_unique_run_dir, sha256_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_CSV = PROJECT_ROOT / "data" / "clean" / "ejemplo_sintetico_clientes.csv"
SETTINGS = PROJECT_ROOT / "config" / "settings.yaml"


def edit_settings(workspace: Path, mutate) -> Path:
    path = workspace / "config" / "settings.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(cfg)
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def only_run_dir(workspace: Path) -> Path:
    runs = sorted((workspace / "reports").iterdir())
    assert len(runs) == 1
    return runs[0]


# --------------------------------------------------------------------- éxito
def test_full_run_on_example_dataset(workspace):
    code = main.run(workspace / "config" / "settings.yaml", base_dir=workspace)
    assert code == main.EXIT_OK

    run_dir = only_run_dir(workspace)
    assert run_dir.name.startswith("ejecucion_")
    for rel in ("configuracion_usada.yaml", "run_info.json", "validation/column_roles.csv",
                "validation/validation_issues.csv", "validation/input_summary.json",
                "validation/informe_validacion.md"):
        assert (run_dir / rel).is_file(), rel
    assert (workspace / "logs" / f"{run_dir.name}.log").is_file()

    info = json.loads((run_dir / "run_info.json").read_text(encoding="utf-8"))
    assert info["input"]["n_rows"] == 300 and info["input"]["n_columns"] == 13
    assert info["input"]["sha256"] == sha256_file(EXAMPLE_CSV)
    assert info["columns"]["id"] == ["cliente_id"]
    assert info["columns"]["date_excluded"] == ["fecha_alta"]
    assert set(info["columns"]["auxiliary"]) == {"es_duplicado", "__atipico"}
    assert "pais" in info["columns"]["used_for_modeling"]          # constante: se advierte, no se elimina
    assert info["environment"]["lib.pandas"] != "no instalada"

    roles = pd.read_csv(run_dir / "validation" / "column_roles.csv", encoding="utf-8-sig")
    by_col = roles.set_index("column")["role"]
    assert by_col["edad"] == "numeric" and by_col["departamento"] == "categorical"
    assert by_col["nivel_educativo"] == "ordinal" and by_col["pais"] == "categorical"

    issues = pd.read_csv(run_dir / "validation" / "validation_issues.csv", encoding="utf-8-sig")
    assert "CONSTANT_COLUMN" in set(issues["code"])
    assert "ERROR" not in set(issues["severity"])


def test_configuration_used_is_copied_unchanged(workspace):
    cfg_path = workspace / "config" / "settings.yaml"
    main.run(cfg_path, base_dir=workspace)
    assert sha256_file(only_run_dir(workspace) / "configuracion_usada.yaml") == sha256_file(cfg_path)


def test_input_dataset_is_never_modified(workspace):
    data = workspace / "data" / "clean" / EXAMPLE_CSV.name
    before = (sha256_file(data), data.stat().st_mtime_ns)
    main.run(workspace / "config" / "settings.yaml", base_dir=workspace)
    assert (sha256_file(data), data.stat().st_mtime_ns) == before


def test_two_runs_never_overwrite_each_other(workspace):
    cfg = workspace / "config" / "settings.yaml"
    main.run(cfg, base_dir=workspace)
    main.run(cfg, base_dir=workspace)
    runs = sorted(p.name for p in (workspace / "reports").iterdir())
    assert len(runs) == 2 and len(set(runs)) == 2
    assert len(list((workspace / "logs").glob("*.log"))) == 2


def test_create_unique_run_dir_adds_suffix_when_name_exists(tmp_path):
    from datetime import datetime
    now = datetime(2026, 1, 1, 10, 0, 0)
    ids = [create_unique_run_dir(tmp_path, now)[0] for _ in range(3)]
    assert ids == ["ejecucion_20260101_100000", "ejecucion_20260101_100000_2", "ejecucion_20260101_100000_3"]


def test_logs_and_reports_contain_no_record_values(workspace_full):
    workspace = workspace_full
    """Política de privacidad (Fase 3):

    * Logs, validación, preparación y run_info: ningún valor de registros (ni ids ni categorías).
    * Los informes de perfil de clustering, de reducción de dimensionalidad y de anomalías (pesos por columna, p. ej.
      "tipo_plan_Premium", o la categoría más sobrerrepresentada entre las marcadas) SÍ muestran categorías
      agregadas, pero nunca identificadores.
    * Los identificadores solo aparecen en los archivos por fila (labels.csv, embedding.csv, scores.csv,
      top_anomalies.csv y enriched_dataset/).
    """
    main.run(workspace / "config" / "settings.yaml", base_dir=workspace)
    df = pd.read_csv(EXAMPLE_CSV)
    ids = set(df["cliente_id"])
    categories = set(df["departamento"]) | set(df["tipo_plan"]) | set(df["nivel_educativo"])

    def rel(p):
        return p.relative_to(workspace).as_posix()

    files = [p for p in workspace.rglob("*")
             if p.is_file() and p.suffix in {".log", ".md", ".json", ".csv"} and p.name != EXAMPLE_CSV.name]
    per_row = [p for p in files if p.name in ("labels.csv", "embedding.csv", "scores.csv", "top_anomalies.csv")
               or "/enriched_dataset/" in rel(p)]
    profile_reports = [p for p in files if ("/clustering/" in rel(p) or "/dimensionality_reduction/" in rel(p)
                                            or "/anomaly_detection/" in rel(p)) and p not in per_row]

    leaked_ids = [i for p in files if p not in per_row for i in ids if i in p.read_text(encoding="utf-8-sig")]
    assert not leaked_ids, f"Identificadores fuera de los archivos por fila: {leaked_ids[:5]}"

    strict = "\n".join(p.read_text(encoding="utf-8-sig") for p in files
                       if p not in per_row and p not in profile_reports)
    leaked = [c for c in categories if c in strict]
    assert not leaked, f"Valores de registros en logs/reportes: {leaked[:5]}"
    assert per_row, "Debe existir al menos un archivo por fila con la correspondencia de identificadores."


# ------------------------------------------------------------------- fallos
def test_validation_errors_give_exit_code_2_and_still_write_reports(workspace):
    data = workspace / "data" / "clean" / EXAMPLE_CSV.name
    df = pd.read_csv(data)
    df.loc[0, "edad"] = None
    df.to_csv(data, index=False)
    code = main.run(workspace / "config" / "settings.yaml", base_dir=workspace)
    assert code == main.EXIT_VALIDATION_ERRORS
    issues = pd.read_csv(only_run_dir(workspace) / "validation" / "validation_issues.csv", encoding="utf-8-sig")
    assert "NAN_IN_COLUMN" in set(issues["code"])


def test_unresolved_column_stops_with_clear_request(workspace):
    cfg = edit_settings(workspace, lambda c: c["columns"].update(
        numeric=[x for x in c["columns"]["numeric"] if x != "satisfaccion"]))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_VALIDATION_ERRORS
    issues = pd.read_csv(only_run_dir(workspace) / "validation" / "validation_issues.csv", encoding="utf-8-sig")
    row = issues[issues["code"] == "UNRESOLVED_ROLE"].iloc[0]
    assert row["column"] == "satisfaccion" and bool(row["requires_user_decision"])


def test_invalid_configuration_gives_exit_code_3_and_creates_nothing(workspace, capsys):
    cfg = edit_settings(workspace, lambda c: c.update(colums={"numeric": ["x"]}))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_CONFIG_OR_LOAD_ERROR
    assert "colums" in capsys.readouterr().out
    assert not (workspace / "reports").exists()


def test_missing_input_file_gives_exit_code_3(workspace):
    cfg = edit_settings(workspace, lambda c: c["input"].update(path="data/clean/no_existe.csv"))
    assert main.run(cfg, base_dir=workspace) == main.EXIT_CONFIG_OR_LOAD_ERROR


def test_type_detection_and_preproc_trace_are_recorded(workspace):
    (workspace / "preproc").mkdir()
    (workspace / "preproc" / "configuracion_usada.yaml").write_text("version: '9.9'\n", encoding="utf-8")
    (workspace / "deteccion_de_tipos.csv").write_text(
        "columna,tipo_detectado\nedad,Numérico\nsatisfaccion,Numérico\n", encoding="utf-8-sig")

    def mutate(c):
        c["input"]["type_detection_file"] = "deteccion_de_tipos.csv"
        c["input"]["preproc_run_dir"] = "preproc"
        c["columns"]["numeric"] = [x for x in c["columns"]["numeric"] if x != "satisfaccion"]
    cfg = edit_settings(workspace, mutate)
    assert main.run(cfg, base_dir=workspace) == main.EXIT_OK        # el tipo detectado resuelve la ambigüedad
    info = json.loads((only_run_dir(workspace) / "run_info.json").read_text(encoding="utf-8"))
    assert info["preproc_template_trace"]["preproc_template_version"] == "9.9"


# ------------------------------------------------------- dataset de ejemplo
def test_example_csv_matches_generator_and_is_deterministic():
    spec = importlib.util.spec_from_file_location("gen", PROJECT_ROOT / "data" / "generate_example_data.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    a, b = gen.build_example_dataset(), gen.build_example_dataset()
    pd.testing.assert_frame_equal(a, b)
    on_disk = pd.read_csv(EXAMPLE_CSV)
    pd.testing.assert_frame_equal(on_disk, a, check_dtype=False)

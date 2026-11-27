"""Pruebas de la exportación (Fase 6): CSV, Excel (con protección contra fórmulas) y Parquet."""

from __future__ import annotations

import logging
from types import SimpleNamespace

import numpy as np
import openpyxl
import pandas as pd

from src.export.export_results import (
    EXCEL_MAX_ROWS, SHEET_NAME_MAX, build_summary_tables, run_export_stage, safe_sheet_name, write_sheet,
    write_summary_workbook)
from src.export.unified_dataset import UnifiedDataset
from tests.conftest import make_settings

LOG = logging.getLogger("test_export")


def unified(n=6, extra: dict | None = None):
    frame = pd.DataFrame({"id": [f"{i:04d}" for i in range(n)], "valor": np.arange(n, dtype=float),
                          "texto": ["a"] * n, "cluster_kmeans": [0, 1] * (n // 2)})
    for k, v in (extra or {}).items():
        frame[k] = v
    dictionary = pd.DataFrame({"column": frame.columns, "origin": "original"})
    return UnifiedDataset(frame=frame, dictionary=dictionary)


def general_stub():
    return SimpleNamespace(
        overview=pd.DataFrame({"family": ["clustering"], "algorithm": ["kmeans"], "model_file": ["x.joblib"], "status": ["ajustado"]}),
        variables_used=pd.DataFrame({"clustering/kmeans": [1, 0]}, index=pd.Index(["edad", "id"], name="variable")),
        cluster_anomaly=pd.DataFrame({"cluster": [0], "n_rows": [3]}), noise_anomaly=pd.DataFrame(),
        warnings=["aviso 1", "aviso 2"], notes=[])


# --------------------------------------------------------------------------------- nombres de hoja
def test_sheet_names_are_valid_and_unique():
    taken: set[str] = set()
    a = safe_sheet_name("x" * 50, taken)
    b = safe_sheet_name("x" * 50, taken)
    assert len(a) <= SHEET_NAME_MAX and len(b) <= SHEET_NAME_MAX and a != b
    assert safe_sheet_name("a/b:c*d?[e]", set()) == "a_b_c_d__e_"
    assert safe_sheet_name("Hoja", taken) != safe_sheet_name("hoja", taken)       # Excel no distingue mayúsculas


# --------------------------------------------------------------------------------- fórmulas
def test_text_starting_with_equals_is_written_as_text_not_formula(tmp_path):
    frame = pd.DataFrame({"id": ["1", "2", "3", "4"], "nota": ["=1+1", "+cmd", "-5x", "@SUM(A1)"], "num": [1, 2, 3, 4]})
    path = tmp_path / "f.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        write_sheet(w, frame, "Hoja")
    ws = openpyxl.load_workbook(path)["Hoja"]
    for row in range(2, 6):
        cell = ws.cell(row=row, column=2)
        assert cell.data_type == "s", (cell.value, cell.data_type)
    assert ws["B2"].value == "=1+1"                                                # el texto se conserva


def test_formula_like_headers_are_text_too(tmp_path):
    frame = pd.DataFrame({"=cmd": [1], "ok": [2]})
    path = tmp_path / "f.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        write_sheet(w, frame, "H")
    assert openpyxl.load_workbook(path)["H"]["A1"].data_type == "s"


def test_ids_with_leading_zeros_survive_in_excel(tmp_path):
    path = tmp_path / "f.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        write_sheet(w, pd.DataFrame({"id": ["00012", "00345"]}), "H")
    assert [c.value for c in openpyxl.load_workbook(path)["H"]["A"][1:]] == ["00012", "00345"]


# --------------------------------------------------------------------------------- resumen sin filas
def test_summary_tables_contain_no_row_ids_or_model_paths():
    stage = {"clustering": {"kmeans": {"algorithm": "kmeans", "status": "ajustado", "n_clusters": 3}}}
    tables = build_summary_tables(stage, None, None, general_stub())
    assert "Panorama" in tables and "model_file" not in tables["Panorama"].columns
    assert {"Clustering", "Variables_usadas", "Grupos_x_anomalias", "Avisos"} <= set(tables)
    assert "Ruido_vs_marcadas" not in tables                                       # vacía: no se escribe


def test_summary_workbook_is_written_with_all_sheets(tmp_path):
    tables = build_summary_tables({}, None, None, general_stub())
    sheets = write_summary_workbook(tmp_path / "r.xlsx", tables)
    assert set(openpyxl.load_workbook(tmp_path / "r.xlsx").sheetnames) == set(sheets)


# --------------------------------------------------------------------------------- etapa completa
def test_export_stage_writes_all_files(tmp_path):
    status = run_export_stage(make_settings(), unified(), {}, None, None, general_stub(), tmp_path, LOG)
    for name in ("dataset_enriquecido.csv", "column_dictionary.csv", "dataset_enriquecido.parquet",
                 "dataset_enriquecido.xlsx", "resumen_resultados.xlsx"):
        assert (tmp_path / "export" / name).is_file(), name
    back = pd.read_csv(tmp_path / "export" / "dataset_enriquecido.csv", dtype={"id": str})
    assert back["id"].tolist()[0] == "0000" and len(back) == 6
    assert all(v.startswith("escrito") for v in status.values())


def test_parquet_roundtrip_keeps_values(tmp_path):
    run_export_stage(make_settings(), unified(), {}, None, None, None, tmp_path, LOG)
    back = pd.read_parquet(tmp_path / "export" / "dataset_enriquecido.parquet")
    assert back["id"].tolist()[:2] == ["0000", "0001"] and back["valor"].tolist()[:3] == [0.0, 1.0, 2.0]


def test_excel_dataset_is_skipped_above_the_row_limit_but_csv_is_written(tmp_path, caplog):
    s = make_settings(export={"excel_dataset_max_rows": 4})
    with caplog.at_level(logging.WARNING):
        status = run_export_stage(s, unified(6), {}, None, None, None, tmp_path, LOG)
    assert not (tmp_path / "export" / "dataset_enriquecido.xlsx").exists()
    assert status["export/dataset_enriquecido.xlsx"].startswith("omitido")
    assert (tmp_path / "export" / "dataset_enriquecido.csv").is_file()


def test_each_format_can_be_switched_off(tmp_path):
    s = make_settings(export={"excel_summary": False, "excel_dataset": False, "parquet": False})
    run_export_stage(s, unified(), {}, None, None, general_stub(), tmp_path, LOG)
    assert sorted(p.name for p in (tmp_path / "export").iterdir()) == ["column_dictionary.csv", "dataset_enriquecido.csv"]


def test_export_disabled_writes_nothing(tmp_path):
    status = run_export_stage(make_settings(export={"enabled": False}), unified(), {}, None, None, None, tmp_path, LOG)
    assert status == {} and not (tmp_path / "export").exists()


def test_parquet_failure_does_not_stop_the_export(tmp_path, monkeypatch):
    def boom(self, *a, **k):
        raise ImportError("sin pyarrow")
    monkeypatch.setattr(pd.DataFrame, "to_parquet", boom)
    status = run_export_stage(make_settings(), unified(), {}, None, None, None, tmp_path, LOG)
    assert status["export/dataset_enriquecido.parquet"].startswith("omitido")
    assert (tmp_path / "export" / "dataset_enriquecido.csv").is_file()


def test_export_without_unified_dataset_still_writes_summary(tmp_path):
    status = run_export_stage(make_settings(), None, {}, None, None, general_stub(), tmp_path, LOG)
    assert "export/dataset_enriquecido.csv" not in status
    assert (tmp_path / "export" / "resumen_resultados.xlsx").is_file()


def test_user_text_that_looks_like_a_formula_is_safe_in_the_dataset_workbook(tmp_path):
    u = unified(4, extra={"comentario": ["=HYPERLINK(\"http://x\")", "ok", "+1", "@x"]})
    run_export_stage(make_settings(), u, {}, None, None, None, tmp_path, LOG)
    ws = openpyxl.load_workbook(tmp_path / "export" / "dataset_enriquecido.xlsx")["Dataset enriquecido"]
    col = [c.value for c in ws[1]].index("comentario") + 1
    assert ws.cell(row=2, column=col).data_type == "s" and ws.cell(row=4, column=col).data_type == "s"


def test_excel_row_limit_constant_is_the_real_one():
    assert EXCEL_MAX_ROWS == 1_048_576


def test_parquet_handles_mixed_type_columns(tmp_path):
    frame = pd.DataFrame({"id": ["a", "b", "c"], "mixta": pd.Series([1, "x", None], dtype=object)})
    u = UnifiedDataset(frame=frame, dictionary=pd.DataFrame({"column": frame.columns}))
    status = run_export_stage(make_settings(export={"excel_dataset": False, "excel_summary": False}), u, {}, None, None,
                              None, tmp_path, LOG)
    assert status["export/dataset_enriquecido.parquet"] == "escrito"
    assert pd.read_parquet(tmp_path / "export" / "dataset_enriquecido.parquet")["mixta"].tolist()[:2] == ["1", "x"]

"""Pruebas de la carga del dataset limpio, deteccion_de_tipos.csv y trazabilidad."""

from __future__ import annotations

import pandas as pd
import pytest
import yaml

from src.data_access.load_clean_data import (
    DataLoadError,
    detect_format,
    load_clean_data,
    load_type_detection,
    read_preproc_run_info,
)
from src.utils.reproducibility import sha256_file
from src.utils.settings import DEFAULT_SETTINGS, deep_merge


def input_cfg(path, **extra) -> dict:
    return deep_merge(DEFAULT_SETTINGS["input"], {"path": str(path), **extra})


@pytest.fixture
def sample() -> pd.DataFrame:
    return pd.DataFrame({
        "id": ["00123", "00456", "07890"],
        "x": [1.5, 2.5, 3.5],
        "ciudad": ["La Paz", "Oruro", "Potosí"],
    })


def test_csv_keeps_leading_zeros_in_ids(tmp_path, sample):
    path = tmp_path / "d.csv"
    sample.to_csv(path, index=False)
    loaded = load_clean_data(input_cfg(path), tmp_path, ["id"])
    assert loaded.df["id"].tolist() == ["00123", "00456", "07890"]
    assert loaded.n_rows == 3 and loaded.n_columns == 3 and loaded.file_format == "csv"


def test_without_declaring_id_zeros_are_lost(tmp_path, sample):
    """Documenta por qué conviene declarar id_columns: pandas lee '00123' como número."""
    path = tmp_path / "d.csv"
    sample.to_csv(path, index=False)
    loaded = load_clean_data(input_cfg(path), tmp_path, [])
    assert loaded.df["id"].tolist() != ["00123", "00456", "07890"]


def test_csv_with_semicolon_and_decimal_comma(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("a;b\n1,5;x\n2,5;y\n", encoding="utf-8")
    loaded = load_clean_data(input_cfg(path, separator=";", decimal=","), tmp_path)
    assert loaded.df["a"].tolist() == [1.5, 2.5]


def test_excel_roundtrip(tmp_path, sample):
    path = tmp_path / "d.xlsx"
    sample.to_excel(path, index=False)
    loaded = load_clean_data(input_cfg(path), tmp_path, ["id"])
    assert loaded.file_format == "excel"
    assert loaded.df["id"].tolist() == ["00123", "00456", "07890"]
    assert loaded.df["x"].tolist() == [1.5, 2.5, 3.5]


def test_parquet_roundtrip_and_numeric_id_becomes_text(tmp_path):
    df = pd.DataFrame({"id": [1, 2, 3], "x": [0.1, 0.2, 0.3]})
    path = tmp_path / "d.parquet"
    df.to_parquet(path)
    loaded = load_clean_data(input_cfg(path), tmp_path, ["id"])
    assert loaded.file_format == "parquet"
    assert loaded.df["id"].astype(str).tolist() == ["1", "2", "3"]
    assert loaded.df["x"].tolist() == [0.1, 0.2, 0.3]


def test_relative_path_resolved_from_base_dir(tmp_path, sample):
    (tmp_path / "data").mkdir()
    sample.to_csv(tmp_path / "data" / "d.csv", index=False)
    loaded = load_clean_data(input_cfg("data/d.csv"), tmp_path)
    assert loaded.path == (tmp_path / "data" / "d.csv").resolve()


def test_missing_file_raises_clear_error(tmp_path):
    with pytest.raises(DataLoadError, match="No existe el archivo"):
        load_clean_data(input_cfg(tmp_path / "nada.csv"), tmp_path)


def test_unknown_extension_with_auto_format(tmp_path):
    path = tmp_path / "d.dat"
    path.write_text("a\n1\n", encoding="utf-8")
    with pytest.raises(DataLoadError, match="formato"):
        load_clean_data(input_cfg(path), tmp_path)
    assert detect_format(path, "csv") == "csv"  # declarado a mano sí funciona


def test_wrong_encoding_gives_actionable_message(tmp_path):
    path = tmp_path / "d.csv"
    path.write_bytes("a,b\nsí,ñandú\n".encode("latin-1"))
    with pytest.raises(DataLoadError, match="codificación"):
        load_clean_data(input_cfg(path, encoding="utf-8"), tmp_path)
    assert load_clean_data(input_cfg(path, encoding="latin-1"), tmp_path).n_rows == 1


def test_empty_file_raises(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(DataLoadError, match="vacío"):
        load_clean_data(input_cfg(path), tmp_path)


def test_missing_excel_sheet(tmp_path, sample):
    path = tmp_path / "d.xlsx"
    sample.to_excel(path, index=False)
    with pytest.raises(DataLoadError):
        load_clean_data(input_cfg(path, excel_sheet="no_existe"), tmp_path)


def test_sha256_is_stable_and_detects_changes(tmp_path, sample):
    path = tmp_path / "d.csv"
    sample.to_csv(path, index=False)
    first = load_clean_data(input_cfg(path), tmp_path)
    assert first.sha256 == sha256_file(path) == load_clean_data(input_cfg(path), tmp_path).sha256
    path.write_text(path.read_text(encoding="utf-8") + "extra,1,x\n", encoding="utf-8")
    assert load_clean_data(input_cfg(path), tmp_path).sha256 != first.sha256


def test_keep_default_na_false_keeps_na_as_text(tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("pais\nNA\nBO\n", encoding="utf-8")
    assert load_clean_data(input_cfg(path), tmp_path).df["pais"].isna().sum() == 1
    assert load_clean_data(input_cfg(path, keep_default_na=False), tmp_path).df["pais"].isna().sum() == 0


# ------------------------------------------------------ deteccion_de_tipos.csv
TD_CFG = DEFAULT_SETTINGS["type_detection"]


def test_type_detection_maps_labels_ignoring_case_and_accents(tmp_path):
    path = tmp_path / "deteccion_de_tipos.csv"
    path.write_text("columna,tipo_detectado\nedad,Numérico\nciudad,CATEGÓRICO\nfecha,Fecha\nnivel,ordinal\n",
                    encoding="utf-8-sig")
    mapping, issues = load_type_detection(path, TD_CFG)
    assert mapping == {"edad": "numeric", "ciudad": "categorical", "fecha": "date", "nivel": "ordinal"}
    assert {i.code for i in issues} == {"TYPE_DETECTION_LOADED"}


def test_type_detection_unknown_labels_are_reported_not_invented(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("columna,tipo\na,numerico\nb,rarisimo\n", encoding="utf-8")
    mapping, issues = load_type_detection(path, TD_CFG)
    assert mapping == {"a": "numeric"}
    assert "TYPE_DETECTION_UNKNOWN_LABELS" in {i.code for i in issues}


def test_type_detection_with_custom_field_names(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("var;clasificacion\na;numerico\n", encoding="utf-8")
    cfg = deep_merge(TD_CFG, {"separator": ";", "column_field": "var", "type_field": "clasificacion"})
    assert load_type_detection(path, cfg)[0] == {"a": "numeric"}


def test_type_detection_unrecognised_format_is_ignored_with_warning(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("foo,bar\n1,2\n", encoding="utf-8")
    mapping, issues = load_type_detection(path, TD_CFG)
    assert mapping == {} and issues[0].code == "TYPE_DETECTION_UNREADABLE"


def test_type_detection_missing_file(tmp_path):
    mapping, issues = load_type_detection(tmp_path / "no.csv", TD_CFG)
    assert mapping == {} and issues[0].code == "TYPE_DETECTION_NOT_FOUND"


# -------------------------------------------------------- trazabilidad preproc
def test_preproc_run_info_records_metadata_only(tmp_path):
    run = tmp_path / "ejecucion_20260101_000000"
    (run / "reportes").mkdir(parents=True)
    (run / "reportes" / "deteccion_de_tipos.csv").write_text("columna,tipo\n", encoding="utf-8")
    (run / "configuracion_usada.yaml").write_text(yaml.safe_dump({"version": "1.2.3"}), encoding="utf-8")
    info = read_preproc_run_info(run)
    assert info["found"] and info["preproc_template_version"] == "1.2.3"
    assert info["quality_reports"] == ["deteccion_de_tipos.csv"]
    assert len(info["configuracion_usada.yaml"]["sha256"]) == 64


def test_preproc_run_info_missing_dir(tmp_path):
    assert read_preproc_run_info(tmp_path / "nada")["found"] is False

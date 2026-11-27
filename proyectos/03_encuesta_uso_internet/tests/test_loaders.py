"""Tests de carga de archivos locales (CSV, Excel y Parquet)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.data.loaders import DataLoadError, load_local_tabular_file, reject_remote_path


@pytest.fixture
def sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": [1, 2, 3],
            "name": ["Ana", "Luis", "María"],
            "amount": [10.5, 20.25, 30.0],
        }
    )


def test_load_csv(tmp_path: Path, sample_df: pd.DataFrame) -> None:
    path = tmp_path / "data.csv"
    sample_df.to_csv(path, index=False)
    loaded = load_local_tabular_file(path, "csv")
    pd.testing.assert_frame_equal(loaded, sample_df)


def test_load_csv_with_custom_options(tmp_path: Path) -> None:
    path = tmp_path / "europeo.csv"
    path.write_text("id;precio\n1;10,5\n2;20,25\n", encoding="latin-1")
    options = {"csv_options": {"separator": ";", "encoding": "latin-1", "decimal": ","}}
    loaded = load_local_tabular_file(path, "csv", options)
    assert list(loaded.columns) == ["id", "precio"]
    assert loaded["precio"].tolist() == [10.5, 20.25]


def test_load_excel_default_and_named_sheet(tmp_path: Path, sample_df: pd.DataFrame) -> None:
    path = tmp_path / "data.xlsx"
    with pd.ExcelWriter(path) as writer:
        sample_df.to_excel(writer, sheet_name="primera", index=False)
        sample_df.assign(extra=1).to_excel(writer, sheet_name="segunda", index=False)
    first = load_local_tabular_file(path, "xlsx", {"excel_options": {"sheet_name": 0}})
    second = load_local_tabular_file(path, "xlsx", {"excel_options": {"sheet_name": "segunda"}})
    pd.testing.assert_frame_equal(first, sample_df)
    assert "extra" in second.columns


def test_load_excel_with_unknown_sheet_raises_load_error(tmp_path: Path, sample_df: pd.DataFrame) -> None:
    path = tmp_path / "data.xlsx"
    sample_df.to_excel(path, index=False)
    with pytest.raises(DataLoadError):
        load_local_tabular_file(path, "xlsx", {"excel_options": {"sheet_name": "inexistente"}})


def test_load_parquet(tmp_path: Path, sample_df: pd.DataFrame) -> None:
    path = tmp_path / "data.parquet"
    sample_df.to_parquet(path, engine="pyarrow")
    loaded = load_local_tabular_file(path, "parquet", {"parquet_options": {"engine": "pyarrow"}})
    pd.testing.assert_frame_equal(loaded, sample_df)


def test_format_is_case_insensitive(tmp_path: Path, sample_df: pd.DataFrame) -> None:
    path = tmp_path / "DATA.CSV"
    sample_df.to_csv(path, index=False)
    assert load_local_tabular_file(path, "CSV").shape == (3, 3)


def test_missing_file_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="No se encontró el archivo"):
        load_local_tabular_file(tmp_path / "no_existe.csv", "csv")


@pytest.mark.parametrize("bad_format", ["json", "sql", "txt", "xls", ""])
def test_unsupported_format_raises_value_error(tmp_path: Path, bad_format: str) -> None:
    path = tmp_path / "data.csv"
    path.write_text("a\n1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="csv, xlsx, parquet"):
        load_local_tabular_file(path, bad_format)


def test_extension_must_match_declared_format(tmp_path: Path, sample_df: pd.DataFrame) -> None:
    path = tmp_path / "data.csv"
    sample_df.to_csv(path, index=False)
    with pytest.raises(ValueError, match="no coincide"):
        load_local_tabular_file(path, "parquet")


@pytest.mark.parametrize(
    "remote", ["s3://bucket/data.csv", "https://example.com/data.csv", "gs://b/x.parquet", "abfs://c/x.csv"]
)
def test_remote_paths_are_rejected(remote: str) -> None:
    with pytest.raises(ValueError, match="remota"):
        load_local_tabular_file(Path(remote), "csv")
    with pytest.raises(ValueError, match="remota"):
        reject_remote_path(remote)


def test_windows_drive_letters_are_not_remote() -> None:
    reject_remote_path("C:\\Datos\\ventas.csv")  # no debe lanzar
    reject_remote_path("D:/datos/ventas.csv")


def test_wrong_encoding_gives_helpful_error(tmp_path: Path) -> None:
    path = tmp_path / "latin.csv"
    path.write_bytes("nombre\nJosé Ñandú\n".encode("latin-1"))
    with pytest.raises(DataLoadError, match="encoding"):
        load_local_tabular_file(path, "csv", {"csv_options": {"encoding": "utf-8"}})


def test_empty_csv_raises_load_error(tmp_path: Path) -> None:
    path = tmp_path / "vacio.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(DataLoadError, match="vacío"):
        load_local_tabular_file(path, "csv")


def test_use_columns_keeps_only_requested_columns_in_requested_order(tmp_path: Path) -> None:
    csv = tmp_path / "u.csv"
    csv.write_text("a,b,c\n1,2,3\n4,5,6\n", encoding="utf-8")
    df = load_local_tabular_file(csv, "csv", {"use_columns": ["c", "a"]})
    assert list(df.columns) == ["c", "a"] and len(df) == 2
    xlsx = tmp_path / "u.xlsx"
    pd.DataFrame({"a": [1], "b": [2], "c": [3]}).to_excel(xlsx, index=False)
    assert list(load_local_tabular_file(xlsx, "xlsx", {"use_columns": ["b"]}).columns) == ["b"]
    assert list(load_local_tabular_file(csv, "csv", {"use_columns": []}).columns) == ["a", "b", "c"]  # vacío = todas


def test_use_columns_with_unknown_column_gives_clear_error(tmp_path: Path) -> None:
    csv = tmp_path / "u.csv"
    csv.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(DataLoadError, match="no existen.*zzz"):
        load_local_tabular_file(csv, "csv", {"use_columns": ["a", "zzz"]})

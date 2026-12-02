"""Los dos ejemplos (dataset crudo y limpio) deben correr de punta a punta."""

from __future__ import annotations

from pathlib import Path

import pytest

from main import run_pipeline
from src.config.config_loader import load_config
from src.data.validators import DataValidationError

ROOT = Path(__file__).resolve().parents[1]


def _cfg(name: str, tmp_path: Path, dataset: str | None = None) -> dict:
    cfg = load_config(ROOT / "config" / name)
    cfg["dataset"]["path"] = str(ROOT / (dataset or cfg["dataset"]["path"]))
    cfg["outputs"].update({
        "figures_directory": str(tmp_path / "figures"),
        "reports_directory": str(tmp_path / "reports"),
        "tables_directory": str(tmp_path / "tables"),
    })
    cfg.setdefault("logging", {})["log_file"] = None
    return cfg


def test_raw_example_documents_the_dirt(tmp_path: Path) -> None:
    results = run_pipeline(_cfg("example_dataset_crudo.yaml", tmp_path))
    assert (tmp_path / "reports" / "eda_dashboard.html").exists()
    assert results["duplicates"]["full_row"]["duplicate_rows"] == 8
    assert "comentarios" in results["empty_columns"]
    conversion = results["numeric_conversion"].set_index("column")
    assert conversion.loc["edad", "invalid_count"] == 2          # "cincuenta" x2 (N/D y NS/NR ya son nulos)
    assert conversion.loc["precio_unitario_bs", "invalid_count"] == 3   # "Bs 120,50" x3


def test_clean_example_passes_strict_validation(tmp_path: Path) -> None:
    results = run_pipeline(_cfg("example_dataset_limpio.yaml", tmp_path))
    assert results["duplicates"]["full_row"]["duplicate_rows"] == 0
    assert (tmp_path / "reports" / "eda_dashboard.html").exists()


def test_strict_config_rejects_raw_data(tmp_path: Path) -> None:
    """La validación estricta del ejemplo limpio debe detener el dataset crudo."""
    cfg = _cfg("example_dataset_limpio.yaml", tmp_path, "data/samples/pedidos_crudo.csv")
    with pytest.raises((DataValidationError, SystemExit)):
        run_pipeline(cfg)


@pytest.mark.parametrize(
    "template, dataset",
    [("plantilla_crudo.yaml", "data/samples/pedidos_crudo.csv"), ("plantilla_limpio.yaml", "data/samples/pedidos_limpio.csv"),
     ("plantilla_crudo.yaml", "data/samples/sales_sample.csv"), ("plantilla_limpio.yaml", "data/samples/sales_sample.csv")],
)
def test_generic_templates_run_with_only_the_path_changed(tmp_path: Path, template: str, dataset: str) -> None:
    """Las plantillas genéricas deben funcionar con cualquier dataset cambiando solo la ruta."""
    results = run_pipeline(_cfg(template, tmp_path, dataset))
    assert (tmp_path / "reports" / "eda_dashboard.html").exists()
    assert results["meta"]["n_rows"] > 0


def test_generic_templates_have_no_duplicate_yaml_keys() -> None:
    for name in ("plantilla_crudo.yaml", "plantilla_limpio.yaml"):
        load_config(ROOT / "config" / name)  # _UniqueKeyLoader lanza ConfigError si hay claves repetidas

"""Utilidades compartidas por las pruebas."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from preproc.config.defaults import deep_merge

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def write_yaml(path: Path, data: dict[str, Any]) -> Path:
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


@pytest.fixture
def sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5],
            "edad": [20.0, 35.0, None, 41.0, 29.0],
            "departamento": ["La Paz", "Oruro", "Potosí", None, "La Paz"],
            "fecha": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04", "2026-01-05"],
        }
    )


@pytest.fixture
def make_project(tmp_path: Path, sample_df: pd.DataFrame):
    """Crea un mini proyecto en una carpeta temporal.

    Devuelve una función ``build(overrides=None, df=None)`` que escribe un CSV y un
    settings.yaml dentro de ``tmp_path`` y entrega ``(config_path, base_dir)``.
    """

    def build(overrides: dict[str, Any] | None = None, df: pd.DataFrame | None = None, name: str = "settings.yaml"):
        data = (df if df is not None else sample_df)
        (tmp_path / "datos").mkdir(exist_ok=True)
        data.to_csv(tmp_path / "datos" / "datos.csv", index=False, encoding="utf-8")
        base: dict[str, Any] = {
            "proyecto": {"nombre": "Prueba", "directorio_salida": "salidas"},
            "dataset": {"ruta": "datos/datos.csv", "formato": "csv", "columnas_obligatorias": ["id"], "identificadores": ["id"]},
            "variables": {
                "numericas": ["edad"],
                "categoricas": ["departamento"],
                "temporales": ["fecha"],
                "identificadoras": ["id"],
            },
            "logging": {"nivel": "INFO", "consola": False},
            # Las pruebas antiguas leen las marcas 0/1 desde dataset_limpio: se les deja el modo "dentro_del_dataset".
            # El modo por defecto ("archivo_aparte") se prueba en test_marcas_de_limpieza.py.
            "exportacion": {"marcas_de_limpieza": "dentro_del_dataset"},
            # Los gráficos tardan: se apagan por defecto en las pruebas y se activan donde se necesitan.
            "reportes": {"graficos": {"activar": False}},
        }
        cfg = deep_merge(base, copy.deepcopy(overrides or {}))
        return write_yaml(tmp_path / name, cfg), tmp_path

    return build

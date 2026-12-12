"""Ejecuciones de ejemplo para probar el dashboard (se generan con la propia plantilla)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from preproc.core.pipeline import run_pipeline


def make_dataset(n: int = 240, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "id": np.arange(1, n + 1),
        "edad": rng.normal(40, 10, n).round(0),
        "ingreso": rng.lognormal(7, 0.6, n).round(1),
        "depto": rng.choice(["La Paz", "Oruro", "Potosí", "Cochabamba"], n, p=[.5, .2, .2, .1]),
        "usa_internet": rng.choice(["Si", "No"], n, p=[.8, .2]),
        "fecha": pd.date_range("2025-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
    })
    df.loc[rng.choice(n, 25, replace=False), "edad"] = np.nan
    df.loc[rng.choice(n, 12, replace=False), "depto"] = np.nan
    df.loc[3, "ingreso"] = 90000.0      # atípico
    df = pd.concat([df, df.iloc[[5, 6]]], ignore_index=True)   # dos filas repetidas
    return df


def build_run(base: Path, marks: str = "archivo_aparte", despues: bool = True) -> Path:
    """Ejecuta la plantilla sobre ``make_dataset`` y devuelve la carpeta de la ejecución."""
    (base / "datos").mkdir(parents=True, exist_ok=True)
    make_dataset().to_csv(base / "datos" / "datos.csv", index=False, encoding="utf-8")
    cfg = {
        "proyecto": {"nombre": "Prueba_Dashboard", "directorio_salida": "salidas"},
        "dataset": {"ruta": "datos/datos.csv", "formato": "csv", "identificadores": ["id"]},
        "variables": {"numericas": ["edad", "ingreso"], "categoricas": ["depto", "usa_internet"], "temporales": ["fecha"], "identificadoras": ["id"]},
        "limpieza": {
            "activar": True,
            "duplicados": {"activar": True, "accion": "marcar"},
            "nulos_numericos": {"activar": True, "por_columna": {"edad": {"estrategia": "mediana"}}, "agregar_indicador": True},
            "categorias": {"activar": True, "nulos": {"activar": True, "por_columna": {"depto": {"estrategia": "moda"}}, "agregar_indicador": True}},
        },
        "exportacion": {"marcas_de_limpieza": marks, "generar": {"dataset_limpio": despues, "dataset_sin_cambios": True, "reporte_final": True}},
        "reportes": {"diagnostico_final": True, "graficos": {"activar": False}},
        "logging": {"nivel": "INFO", "consola": False},
    }
    path = base / "settings.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return run_pipeline(path, base_dir=base).run_dir

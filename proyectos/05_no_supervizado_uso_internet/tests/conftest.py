"""Utilidades compartidas por las pruebas.

Todas las pruebas usan datos SINTÉTICOS creados aquí o en `data/generate_example_data.py`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.preparation.column_roles import resolve_column_roles
from src.utils.settings import DEFAULT_SETTINGS, deep_merge


def make_settings(**overrides) -> dict:
    """Configuración completa (valores por defecto + cambios). Admite claves anidadas como dict."""
    base = deep_merge(DEFAULT_SETTINGS, {"input": {"path": "dummy.csv"}})
    return deep_merge(base, overrides)


@pytest.fixture
def clean_df() -> pd.DataFrame:
    """Dataset sintético limpio y pequeño (40 filas) con todos los tipos de variable."""
    rng = np.random.default_rng(0)
    n = 40
    return pd.DataFrame({
        "id": [f"{i:05d}" for i in range(n)],                      # con ceros a la izquierda
        "edad": rng.integers(18, 70, n).astype(float) + rng.random(n),
        "ingreso": rng.normal(3000, 800, n).round(2),
        "ciudad": rng.choice(["La Paz", "Oruro", "Potosí"], n),
        "plan": rng.choice(["A", "B"], n),
        "nivel": rng.choice(["bajo", "medio", "alto"], n),
        "alta": pd.date_range("2024-01-01", periods=n).strftime("%Y-%m-%d"),
        "es_duplicado": False,
    })


@pytest.fixture
def settings_for_clean_df() -> dict:
    return make_settings(
        columns={
            "id_columns": ["id"],
            "numeric": ["edad", "ingreso"],
            "categorical": ["ciudad", "plan"],
            "ordinal": ["nivel"],
            "date": ["alta"],
        },
        preparation={"ordinal_orders": {"nivel": ["bajo", "medio", "alto"]}},
        validation={"min_rows": 10},
    )


def roles_for(df, settings, hints=None):
    return resolve_column_roles(df, settings, hints)


# ---------------------------------------------------------------------------
# Fase 3: dataset sintético con 3 grupos conocidos (para comprobar que se recuperan)
# ---------------------------------------------------------------------------
def make_blobs_frame(n_per_group: int = 40, seed: int = 1):
    """Devuelve ``(df, grupo_real)``: 3 grupos separados, con variables numéricas, categóricas y ordinal.

    Los grupos reales NUNCA se incluyen como columna del DataFrame (no se usan para ajustar nada):
    solo sirven en las pruebas para evaluar si el algoritmo los recuperó.
    """
    rng = np.random.default_rng(seed)
    centers = np.array([[0.0, 0.0], [8.0, 0.0], [4.0, 8.0]])
    colors = [("rojo", "azul"), ("azul", "verde"), ("verde", "rojo")]
    levels = [("bajo", "medio"), ("medio", "alto"), ("alto", "medio")]
    rows, truth = [], []
    for g, center in enumerate(centers):
        for _ in range(n_per_group):
            x = center + rng.normal(0, 0.6, 2)
            rows.append({
                "x1": float(x[0]), "x2": float(x[1]),
                "ingreso": float(3000 + 1500 * g + rng.normal(0, 200)),     # otra escala (miles)
                "color": colors[g][0] if rng.random() < 0.9 else colors[g][1],
                "forma": ["circulo", "cuadrado", "triangulo"][g] if rng.random() < 0.9 else "circulo",
                "nivel": levels[g][0] if rng.random() < 0.8 else levels[g][1],
            })
            truth.append(g)
    order = rng.permutation(len(rows))                    # mezcla las filas (no dependen del orden)
    df = pd.DataFrame(rows).iloc[order].reset_index(drop=True)
    df.insert(0, "id", [f"R{i:04d}" for i in range(len(df))])
    return df, np.asarray(truth)[order]


BLOBS_COLUMNS = {
    "id_columns": ["id"], "numeric": ["x1", "x2", "ingreso"], "categorical": ["color", "forma"],
    "ordinal": ["nivel"],
}


@pytest.fixture
def blobs():
    return make_blobs_frame()


@pytest.fixture
def blobs_df(blobs):
    return blobs[0]


@pytest.fixture
def blobs_truth(blobs):
    return blobs[1]


@pytest.fixture
def blobs_settings() -> dict:
    return make_settings(
        columns=dict(BLOBS_COLUMNS),
        preparation={"ordinal_orders": {"nivel": ["bajo", "medio", "alto"]}},
        validation={"min_rows": 10},
        clustering={"kmeans": {"enabled": True, "params": {"n_clusters": 3, "n_init": 10}},
                    "hierarchical": {"enabled": True, "params": {"n_clusters": 3, "linkage": "ward"}},
                    "gaussian_mixture": {"enabled": True, "params": {"n_components": 3}},
                    "birch": {"enabled": True, "params": {"n_clusters": 3, "threshold": 0.5}},
                    "dbscan": {"enabled": True, "params": {"eps": 2.0, "min_samples": 5}},
                    "hdbscan": {"enabled": True, "params": {"min_cluster_size": 10}},
                    "kprototypes": {"enabled": True, "params": {"n_clusters": 3, "n_init": 3, "init": "Huang"}},
                    "kmodes": {"enabled": True, "params": {"n_clusters": 3, "n_init": 3, "init": "Huang"}}},
    )


def prepared_for(algorithm: str, df, settings: dict):
    """Ayuda de pruebas: crea `PreparedData` (preparador ajustado + matriz) y el perfil para un algoritmo."""
    from src.algorithms.base import PreparedData
    from src.preparation.build_pipeline import make_preparer
    from src.preparation.preparation_profiles import resolve_profile

    roles = roles_for(df, settings)
    preparer = make_preparer(algorithm, roles, settings)
    X = preparer.fit_transform(df)
    profile = resolve_profile(algorithm, settings)
    return PreparedData(algorithm, preparer, X, profile)


def fit_algorithm(algorithm: str, df, settings: dict, seed: int = 42, measure_memory: bool = False):
    """Ayuda de pruebas: prepara y ajusta un algoritmo. Devuelve ``(algoritmo, preparado, resultado)``."""
    from src.algorithms.clustering import get_clustering_class

    prepared = prepared_for(algorithm, df, settings)
    algo = get_clustering_class(algorithm)(settings["clustering"][algorithm]["params"], prepared.profile, seed)
    if hasattr(algo, "max_distance_gb"):
        algo.max_distance_gb = settings["validation"]["max_distance_matrix_gb"]
    return algo, prepared, algo.fit(prepared, measure_memory=measure_memory)


# ---------------------------------------------------------------------------
# Proyecto mínimo en una carpeta temporal (para pruebas de integración de main.run)
# ---------------------------------------------------------------------------
def _copy_project(tmp_path):
    import shutil
    root = Path(__file__).resolve().parents[1]
    example = root / "data" / "clean" / "ejemplo_sintetico_clientes.csv"
    (tmp_path / "config").mkdir()
    (tmp_path / "data" / "clean").mkdir(parents=True)
    shutil.copyfile(example, tmp_path / "data" / "clean" / example.name)
    shutil.copyfile(root / "config" / "settings.yaml", tmp_path / "config" / "settings.yaml")
    return tmp_path


def _edit_yaml(tmp_path, mutate):
    import yaml
    path = tmp_path / "config" / "settings.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(cfg)
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _disable_phase6_extras(cfg):
    """Apaga estabilidad, barridos y exportación (las pruebas de Fases 1-5 no los necesitan y serían más lentas)."""
    cfg["stability"]["enabled"] = False
    cfg["sweeps"]["enabled"] = False
    cfg["export"]["enabled"] = False


@pytest.fixture
def workspace_phase6(tmp_path):
    """Proyecto mínimo en una carpeta temporal con el `settings.yaml` REAL tal como se entrega (TODAS las etapas,
    incluidas estabilidad, barridos, exportación y trazabilidad de la Fase 6)."""
    return _copy_project(tmp_path)


@pytest.fixture
def workspace_full(tmp_path):
    """Como el `settings.yaml` real, pero sin las etapas pesadas de la Fase 6 (estabilidad, barridos, exportación)."""
    _copy_project(tmp_path)
    _edit_yaml(tmp_path, _disable_phase6_extras)
    return tmp_path


@pytest.fixture
def workspace(tmp_path):
    """Como `workspace_full`, pero con la reducción de dimensionalidad desactivada (acelera las pruebas de las
    etapas anteriores; las de la Fase 4 usan `workspace_full`)."""
    _copy_project(tmp_path)

    def mutate(cfg):
        _disable_phase6_extras(cfg)
        for section in cfg["dimensionality_reduction"].values():
            section["enabled"] = False

    _edit_yaml(tmp_path, mutate)
    return tmp_path


# ---------------------------------------------------------------------------
# Fase 4: reducción de dimensionalidad
# ---------------------------------------------------------------------------
def fit_reduction(algorithm: str, df, settings: dict, seed: int = 42, measure_memory: bool = False):
    """Ayuda de pruebas: prepara y ajusta un método de reducción. Devuelve ``(algoritmo, preparado, resultado)``."""
    from src.algorithms.dimensionality import get_dimensionality_class

    prepared = prepared_for(algorithm, df, settings)
    algo = get_dimensionality_class(algorithm)(
        settings["dimensionality_reduction"][algorithm]["params"], prepared.profile, seed)
    return algo, prepared, algo.fit(prepared, measure_memory=measure_memory)


# ---------------------------------------------------------------------------
# Fase 5: detección de anomalías
# ---------------------------------------------------------------------------
ANOMALY_COLUMNS = {
    "id_columns": ["id"], "numeric": ["x1", "x2", "x3"], "categorical": ["color"], "ordinal": ["nivel"],
}


def make_anomaly_frame(n_normal: int = 250, n_out: int = 12, seed: int = 5):
    """Devuelve ``(df, es_anomalia_real)``: una nube normal con ``n_out`` filas muy alejadas inyectadas.

    La verdad (`es_anomalia_real`) NUNCA es una columna del DataFrame: solo sirve en las pruebas para
    comprobar que el detector encuentra lo inyectado.
    """
    rng = np.random.default_rng(seed)
    base = rng.normal(0, 1, (n_normal, 3))
    base[:, 2] = 0.6 * base[:, 0] + 0.8 * base[:, 2]                 # algo de correlación
    out = rng.normal(0, 1, (n_out, 3)) + rng.choice([-1, 1], (n_out, 3)) * 7
    X = np.vstack([base, out])
    truth = np.r_[np.zeros(n_normal, dtype=bool), np.ones(n_out, dtype=bool)]
    n = len(X)
    df = pd.DataFrame({
        "x1": X[:, 0] * 10 + 100, "x2": X[:, 1] * 1000 + 5000, "x3": X[:, 2],       # escalas muy distintas
        "color": rng.choice(["rojo", "azul", "verde"], n),
        "nivel": rng.choice(["bajo", "medio", "alto"], n),
    })
    order = rng.permutation(n)
    df = df.iloc[order].reset_index(drop=True)
    df.insert(0, "id", [f"R{i:04d}" for i in range(n)])
    return df, truth[order]


@pytest.fixture
def anomaly_data():
    return make_anomaly_frame()


@pytest.fixture
def anomaly_df(anomaly_data):
    return anomaly_data[0]


@pytest.fixture
def anomaly_truth(anomaly_data):
    return anomaly_data[1]


@pytest.fixture
def anomaly_settings() -> dict:
    return make_settings(
        columns=dict(ANOMALY_COLUMNS),
        preparation={"ordinal_orders": {"nivel": ["bajo", "medio", "alto"]}},
        validation={"min_rows": 10},
        anomaly_detection={
            "isolation_forest": {"enabled": True, "params": {"contamination": 0.05}},
            "local_outlier_factor": {"enabled": True, "params": {"n_neighbors": 20, "contamination": 0.05}},
            "one_class_svm": {"enabled": True, "params": {"nu": 0.05}},
            "elliptic_envelope": {"enabled": True, "params": {"contamination": 0.05}},
        },
    )


def fit_anomaly(algorithm: str, df, settings: dict, seed: int = 42, measure_memory: bool = False, **params):
    """Ayuda de pruebas: prepara y ajusta un detector. Devuelve ``(algoritmo, preparado, resultado)``."""
    from src.algorithms.anomaly_detection import get_anomaly_class

    prepared = prepared_for(algorithm, df, settings)
    yaml_params = {**settings["anomaly_detection"][algorithm]["params"], **params}
    algo = get_anomaly_class(algorithm)(yaml_params, prepared.profile, seed)
    return algo, prepared, algo.fit(prepared, measure_memory=measure_memory)

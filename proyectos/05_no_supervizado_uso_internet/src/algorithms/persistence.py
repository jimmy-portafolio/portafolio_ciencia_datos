"""Guardado de modelos (Joblib) de clustering, reducción de dimensionalidad y anomalías, y uso con observaciones nuevas.

Qué se guarda
-------------
Un archivo `.joblib` por algoritmo REUTILIZABLE con el modelo ajustado, su preparador de la Fase 2
(así los datos nuevos pasan por la misma preparación), los parámetros usados, las capacidades y las
versiones de las bibliotecas.

Los algoritmos que no pueden asignar observaciones nuevas (jerárquico, DBSCAN, HDBSCAN), t-SNE (solo `fit_transform`) y LOF con `novelty: false` (solo `fit_predict`) NO se guardan como modelo:
un archivo así no serviría para datos nuevos. Sus parámetros y resultados sí quedan en los reportes.

Seguridad y privacidad
----------------------
- Joblib usa `pickle`: cargar un archivo ejecuta código. **Carga solo archivos que hayas creado tú.**
- Un modelo puede contener valores derivados de tus datos de entrenamiento (centros, las
  categorías aprendidas). UMAP además conserva internamente los datos preparados con los que se ajustó
  (los necesita para `transform`). Trátalo con el mismo cuidado que tus datos.

Datos nuevos
------------
`predict_new` (clustering), `transform_new` (reducción) y `score_new` (anomalías) aplican el preparador guardado
y llaman al método del modelo. Si el algoritmo no lo tiene, lanzan un error claro: no se inventa una asignación ni una proyección.
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.algorithms.base import NotSupportedError
from src.preparation.errors import PreparationError
from src.utils.reproducibility import get_library_versions
from src.validation.algorithm_requirements import ALGORITHMS

FORMAT_VERSION = 1


def save_model_bundle(result, preparer, path: Path, template_version: str) -> Path:
    """Guarda el modelo y su preparador (resultado de clustering o de reducción). No sobrescribe archivos."""
    if not result.capabilities.reusable:
        raise NotSupportedError(
            f"{ALGORITHMS[result.algorithm].display_name} no es reutilizable con datos nuevos; no se guarda como modelo.")
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Ya existe {path}; no se sobrescribe.")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "format_version": FORMAT_VERSION,
        "template_version": template_version,
        "family": ALGORITHMS[result.algorithm].family,
        "algorithm": result.algorithm,
        "model": result.model,
        "preparer": preparer,
        "params_used": result.params_used,
        "forced_params": result.forced_params,
        "capabilities": result.capabilities.to_dict(),
        "python": sys.version.split()[0],
        "versions": {k: v for k, v in get_library_versions().items() if v != "no instalada"},
    }
    joblib.dump(payload, path)
    return path


def load_model_bundle(path: Path, strict_versions: bool = True) -> dict:
    """Carga un modelo guardado. Solo para archivos de confianza (ver aviso del módulo)."""
    payload = joblib.load(Path(path))
    if payload.get("format_version") != FORMAT_VERSION:
        raise PreparationError("El archivo se guardó con un formato de modelo distinto y no se puede cargar.")
    current = get_library_versions()
    relevant = ("numpy", "pandas", "scipy", "scikit-learn", "joblib", "kmodes", "umap-learn")
    different = {k: (v, current.get(k)) for k, v in payload["versions"].items()
                 if k in relevant and current.get(k) != v}
    if different and strict_versions:
        detail = ", ".join(f"{k}: guardado {a}, instalado {b}" for k, (a, b) in different.items())
        raise PreparationError(
            f"Las versiones de las bibliotecas difieren de las usadas al guardar ({detail}). "
            "Reajusta el modelo o usa strict_versions=False bajo tu responsabilidad.")
    return payload


def predict_new(bundle: dict, df_new: pd.DataFrame) -> np.ndarray:
    """Asigna un grupo a observaciones nuevas con un modelo guardado.

    Los datos nuevos deben tener las mismas columnas (y tipos) que los de entrenamiento: el preparador
    guardado lo comprueba y se detiene si falta alguna o hay valores faltantes (no imputa).
    """
    from src.algorithms.clustering import get_clustering_class

    if not bundle["capabilities"]["has_predict"]:
        raise NotSupportedError(
            f"{ALGORITHMS[bundle['algorithm']].display_name} no dispone de predict(): para datos nuevos hay que "
            "volver a ejecutar el algoritmo.")
    prepared_new = bundle["preparer"].transform(df_new)
    return np.asarray(get_clustering_class(bundle["algorithm"]).predict_prepared(bundle["model"], prepared_new))


def transform_new(bundle: dict, df_new: pd.DataFrame) -> np.ndarray:
    """Proyecta observaciones nuevas con un modelo de reducción guardado (PCA, TruncatedSVD, NMF, UMAP).

    Los datos pasan por el MISMO preparador guardado. Con NMF se vuelve a comprobar que la matriz sea no
    negativa y, si no lo es, se detiene (no se corrige). La proyección de UMAP es aproximada.
    """
    from src.algorithms.dimensionality import get_dimensionality_class

    if bundle["family"] != "dimensionality_reduction":
        raise NotSupportedError("Este archivo no es un modelo de reducción de dimensionalidad.")
    if not bundle["capabilities"]["has_transform"]:
        raise NotSupportedError(
            f"{ALGORITHMS[bundle['algorithm']].display_name} no dispone de transform(): para datos nuevos hay que "
            "volver a ejecutarlo con todos los datos y la representación cambia.")
    prepared_new = bundle["preparer"].transform(df_new)
    if bundle["algorithm"] == "nmf":
        bundle["preparer"].check_non_negative(prepared_new)
    return np.asarray(get_dimensionality_class(bundle["algorithm"]).transform_prepared(bundle["model"], prepared_new))


def score_new(bundle: dict, df_new: pd.DataFrame) -> dict:
    """Puntúa observaciones nuevas con un detector de anomalías guardado (novelty detection).

    Devuelve ``{"scores", "threshold", "is_anomaly", "margin"}`` en el orden de `df_new`. La puntuación es la
    ORIGINAL de la biblioteca (más baja = más anómala) y NO es comparable con la de otro algoritmo. Los datos nuevos
    pasan por el MISMO preparador guardado (no se imputa ni se corrige nada).
    """
    from src.algorithms.anomaly_detection import get_anomaly_class

    if bundle["family"] != "anomaly_detection":
        raise NotSupportedError("Este archivo no es un modelo de detección de anomalías.")
    if not bundle["capabilities"]["has_score_samples"]:
        raise NotSupportedError(
            f"{ALGORITHMS[bundle['algorithm']].display_name} no puede puntuar observaciones nuevas en esta "
            "configuración: hay que volver a ejecutarlo con todos los datos.")
    prepared_new = bundle["preparer"].transform(df_new)
    scores, threshold = get_anomaly_class(bundle["algorithm"]).score_prepared(bundle["model"], prepared_new)
    scores = np.asarray(scores, dtype="float64")
    return {"scores": scores, "threshold": float(threshold), "is_anomaly": scores < threshold,
            "margin": scores - threshold}

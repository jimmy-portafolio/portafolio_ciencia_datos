"""Guardado y carga de preparadores (Joblib) y exportación opcional de la matriz preparada.

Qué se guarda
-------------
Un archivo `.joblib` por algoritmo con el preparador YA AJUSTADO (escaladores, codificadores,
categorías aprendidas), su esquema de columnas, su traza, la configuración del perfil y las
versiones de las bibliotecas. Con él puedes preparar datos nuevos exactamente igual que en el
entrenamiento.

Seguridad
---------
Joblib usa `pickle`: cargar un archivo `.joblib` ejecuta código. CARGA SOLO ARCHIVOS QUE
HAYAS CREADO TÚ o que provengan de una fuente de confianza.

Compatibilidad de versiones
---------------------------
Un objeto guardado con una versión de scikit-learn puede no funcionar con otra. Por eso se
registran las versiones y, por defecto, la carga se detiene si no coinciden.

Matriz preparada
----------------
Por defecto NUNCA se escribe a disco (`export_prepared_matrix: false`). Si la activas para
auditoría, el archivo contendrá valores derivados de tus datos: trátalo con el mismo cuidado.
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.preparation.adapters.kprototypes_adapter import MixedData
from src.preparation.errors import PreparationError
from src.utils.reproducibility import get_library_versions

FORMAT_VERSION = 1
_VERSION_KEYS = ("numpy", "pandas", "scipy", "scikit-learn", "joblib")


def save_preparer(preparer, path: Path, template_version: str) -> Path:
    """Guarda un preparador ajustado. No sobrescribe archivos existentes."""
    preparer._require_fitted()
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Ya existe {path}; no se sobrescribe.")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "format_version": FORMAT_VERSION,
        "template_version": template_version,
        "algorithm": preparer.algorithm,
        "preparer": preparer,
        "schema": preparer.schema_,
        "profile": preparer.profile.to_dict(),
        "trace": preparer.trace,
        "python": sys.version.split()[0],
        "versions": {k: v for k, v in get_library_versions().items() if k in _VERSION_KEYS},
    }
    joblib.dump(payload, path)
    return path


def load_preparer(path: Path, strict_versions: bool = True) -> dict:
    """Carga un preparador guardado y devuelve el diccionario completo (clave 'preparer').

    Solo para archivos de confianza (ver el aviso de seguridad al inicio del módulo).
    """
    payload = joblib.load(Path(path))
    if payload.get("format_version") != FORMAT_VERSION:
        raise PreparationError("El archivo se guardó con un formato de preparador distinto y no se puede cargar.")
    current = get_library_versions()
    different = {k: (v, current.get(k)) for k, v in payload["versions"].items() if current.get(k) != v}
    if different and strict_versions:
        detail = ", ".join(f"{k}: guardado {a}, instalado {b}" for k, (a, b) in different.items())
        raise PreparationError(
            f"Las versiones de las bibliotecas difieren de las usadas al guardar ({detail}). "
            "Reentrena la preparación o usa strict_versions=False bajo tu responsabilidad.")
    return payload


def export_prepared_matrix(preparer, X, id_frame: pd.DataFrame, out_dir: Path) -> dict[str, Path]:
    """Escribe la matriz preparada para AUDITORÍA (solo si el usuario lo activó).

    Archivos: la matriz (`.npz` o `.csv`), `feature_names.csv` y `row_ids.csv`.
    Los nombres de columnas One-Hot incluyen etiquetas de categorías, y `row_ids.csv`
    contiene tus identificadores: este material no es "anónimo".
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    alg = preparer.algorithm
    paths = {"features": out_dir / f"{alg}_feature_names.csv", "row_ids": out_dir / f"{alg}_row_ids.csv"}
    if isinstance(X, MixedData):
        paths["matrix"] = out_dir / f"{alg}_prepared.csv"
        matrix_writer = lambda p: pd.DataFrame(X.X, columns=preparer.feature_names_).to_csv(  # noqa: E731
            p, index=False, encoding="utf-8-sig")
    elif hasattr(X, "tocsr"):
        import scipy.sparse as sp
        paths["matrix"] = out_dir / f"{alg}_prepared.npz"
        matrix_writer = lambda p: sp.save_npz(p, X.tocsr())  # noqa: E731
    else:
        paths["matrix"] = out_dir / f"{alg}_prepared.npz"
        matrix_writer = lambda p: np.savez_compressed(p, X=np.asarray(X))  # noqa: E731

    for p in paths.values():
        if p.exists():
            raise FileExistsError(f"Ya existe {p}; no se sobrescribe.")
    matrix_writer(paths["matrix"])
    pd.DataFrame({"feature": preparer.feature_names_, "source_column": preparer.feature_sources_}).to_csv(
        paths["features"], index=False, encoding="utf-8-sig")
    id_frame.to_csv(paths["row_ids"], index=False, encoding="utf-8-sig")
    return paths

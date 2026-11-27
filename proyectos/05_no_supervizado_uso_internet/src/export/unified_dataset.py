"""Dataset enriquecido ÚNICO: el dataset limpio con los resultados de todas las familias (Fase 6).

Qué contiene
------------
* Todas las columnas ORIGINALES del dataset limpio, sin cambios y en su orden (nunca se sustituyen por las
  columnas preparadas).
* Por cada algoritmo ejecutado, sus columnas de resultado:

  =================  =====================================================  ==============================
  Familia            Columnas                                               Archivo de origen
  =================  =====================================================  ==============================
  Clustering         ``cluster_<alg>`` (-1 = ruido) y, si existe, la         ``clustering/<alg>/labels.csv``
                     fuerza de pertenencia ``cluster_<alg>_membership``
  Reducción          ``<alg>_dim_1 … <alg>_dim_k``                           ``.../embedding.csv``
  Anomalías          ``<alg>_score``, ``<alg>_rank``, ``<alg>_is_anomaly``   ``.../scores.csv``
  =================  =====================================================  ==============================

* Con dos o más detectores: ``n_detectors_flagged`` y ``flagged_by`` (consenso; no es una probabilidad de anomalía).
* ``row_index`` (posición interna de la fila en esta ejecución) y ``run_id`` (identificador de la ejecución) al final.

Cómo se unen los resultados (sin depender del orden)
----------------------------------------------------
Cada archivo de resultados trae las columnas identificadoras. Se construye una clave de texto con ellas, se **verifica**
que cada clave del resultado existe en el dataset y que no hay duplicados, y se asigna cada fila por su clave, no por
su posición. Si no hay identificadores únicos se usa ``row_index`` (y se avisa), tras comprobar que el número de filas
coincide. Un archivo cuya correspondencia no se puede verificar **no se une** (se avisa) en lugar de unirse a ciegas.

Diccionario de columnas
-----------------------
``column_dictionary.csv`` describe cada columna: si es original o un resultado, su rol, el algoritmo, el modelo
guardado (si lo hay), la dirección de las puntuaciones y la ejecución. Sirve para saber de dónde sale cada columna.

Privacidad: este dataset contiene tus datos y los identificadores, como los demás archivos por fila. Nunca se escribe
en logs ni en informes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from src.preparation.column_roles import ColumnRoles
from src.validation.algorithm_requirements import ALGORITHMS, algorithms_of

KEY_SEPARATOR = "\x1f"
CLUSTER_PREFIX = "cluster_"


@dataclass
class UnifiedDataset:
    frame: pd.DataFrame
    dictionary: pd.DataFrame
    warnings: list[str] = field(default_factory=list)
    joined: list[str] = field(default_factory=list)        # "familia/algoritmo" unidos con éxito
    not_joined: dict = field(default_factory=dict)         # "familia/algoritmo" -> motivo
    join_method: str = "row_index"


def _key(frame: pd.DataFrame, columns: list[str]) -> pd.Series:
    """Clave de texto por fila a partir de las columnas identificadoras."""
    parts = [frame[c].astype(str).str.strip() for c in columns]
    key = parts[0]
    for part in parts[1:]:
        key = key + KEY_SEPARATOR + part
    return key


def _unique_name(name: str, taken: set[str]) -> str:
    candidate, i = name, 1
    while candidate in taken:
        i += 1
        candidate = f"{name}_resultado" if i == 2 else f"{name}_resultado{i}"
    taken.add(candidate)
    return candidate


def _read_result(path: Path, id_columns: list[str]) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", dtype={c: str for c in id_columns}, keep_default_na=False,
                       na_values=[""])


def _positions(df_key: pd.Series | None, result: pd.DataFrame, id_columns: list[str], n_rows: int
               ) -> tuple[np.ndarray | None, str]:
    """Para cada fila del resultado, la posición de su fila en el dataset (o None + motivo si no se puede verificar)."""
    if df_key is not None:
        res_key = _key(result, id_columns)
        if res_key.duplicated().any():
            return None, "hay identificadores repetidos en el archivo de resultados"
        pos = pd.Index(df_key).get_indexer(res_key)
        if (pos < 0).any():
            return None, "algunos identificadores del resultado no existen en el dataset"
        if len(set(pos.tolist())) != n_rows or len(pos) != n_rows:
            return None, "el resultado no cubre exactamente todas las filas del dataset"
        return pos, ""
    if "row_index" not in result.columns or len(result) != n_rows:
        return None, "no hay identificadores y el número de filas no coincide"
    pos = result["row_index"].to_numpy(dtype=int)
    if sorted(pos.tolist()) != list(range(n_rows)):
        return None, "row_index no es una permutación válida de las filas"
    return pos, ""


def _description(kind: str, algorithm: str, detail: str = "") -> str:
    name = ALGORITHMS[algorithm].display_name
    return {
        "label": f"Grupo asignado por {name} (-1 = ruido, no es un grupo).",
        "membership": f"Fuerza o probabilidad de pertenencia al grupo asignado por {name}.",
        "dimension": f"Dimensión {detail} de la representación reducida de {name} (sus ejes no tienen significado propio).",
        "score": f"Puntuación original de {name}: más baja = más anómala (no comparable entre detectores).",
        "rank": f"Rango de anomalía en {name}: 1 = más anómala; las empatadas comparten el mejor rango.",
        "flag": f"1 si {name} marcó la fila como anómala (puntuación por debajo de su umbral); 0 si no.",
    }[kind]


def build_unified_dataset(df: pd.DataFrame, roles: ColumnRoles, run_dir: Path, run_id: str, stage_results: dict,
                          ) -> UnifiedDataset:
    """Une el dataset limpio con los resultados que las etapas escribieron en `run_dir`."""
    n = len(df)
    frame = df.reset_index(drop=True).copy()
    taken = set(frame.columns)
    ids = list(roles.ids)
    warnings: list[str] = []
    df_key, method = None, "row_index"
    if ids:
        candidate = _key(frame, ids)
        if candidate.duplicated().any():
            warnings.append("Los identificadores del dataset tienen valores repetidos: los resultados se unen por la "
                            "posición de la fila (row_index), no por identificador.")
        else:
            df_key, method = candidate, "identificadores: " + ", ".join(ids)
    else:
        warnings.append("El dataset no tiene identificadores declarados: los resultados se unen por la posición de la "
                        "fila (row_index), que solo es estable dentro de esta ejecución.")

    dictionary: list[dict] = []
    roles_table = roles.table.set_index("column")["role"].to_dict() if not roles.table.empty else {}
    for col in df.columns:
        dictionary.append({"column": col, "origin": "original", "role": roles_table.get(col, ""), "family": "",
                           "algorithm": "", "kind": "", "description": "Columna original del dataset limpio (sin cambios).",
                           "score_direction": "", "model_file": "", "run_id": run_id})

    result = UnifiedDataset(frame=frame, dictionary=pd.DataFrame(), warnings=warnings, join_method=method)

    def add(family: str, algorithm: str, columns: dict[str, tuple[np.ndarray, str, str]]) -> None:
        """columns: {nombre_deseado: (valores_en_orden_del_dataset, tipo, detalle)}"""
        model_file = (stage_results.get(family, {}).get(algorithm, {}) or {}).get("model_file") or ""
        for wanted, (values, kind, detail) in columns.items():
            name = _unique_name(wanted, taken)
            frame[name] = values
            dictionary.append({
                "column": name, "origin": "resultado", "role": "", "family": family, "algorithm": algorithm,
                "kind": kind, "description": _description(kind, algorithm, detail),
                "score_direction": "lower_is_more_anomalous" if kind in ("score", "rank") else "",
                "model_file": model_file, "run_id": run_id})

    def reorder(result_frame: pd.DataFrame, pos: np.ndarray, column: str) -> np.ndarray:
        values = np.empty(n, dtype=object)
        values[pos] = result_frame[column].to_numpy(dtype=object)
        return pd.Series(values).infer_objects().to_numpy()

    flags_by_detector: dict[str, np.ndarray] = {}
    for family, subdir, filename in (("clustering", "clustering", "labels.csv"),
                                     ("dimensionality_reduction", "dimensionality_reduction", "embedding.csv"),
                                     ("anomaly_detection", "anomaly_detection", "scores.csv")):
        for algorithm in algorithms_of(family):
            state = (stage_results.get(family, {}) or {}).get(algorithm)
            if not state or state.get("status") != "ajustado":
                continue
            path = run_dir / subdir / algorithm / filename
            key = f"{family}/{algorithm}"
            if not path.is_file():
                result.not_joined[key] = f"no se encontró {subdir}/{algorithm}/{filename}"
                continue
            res = _read_result(path, ids)
            pos, why = _positions(df_key, res, ids, n)
            if pos is None:
                result.not_joined[key] = why
                warnings.append(f"{key} NO se unió al dataset enriquecido: {why}.")
                continue
            cols: dict[str, tuple] = {}
            if family == "clustering":
                cols[f"{CLUSTER_PREFIX}{algorithm}"] = (reorder(res, pos, "cluster"), "label", "")
                for extra in ("max_probability", "membership_strength"):
                    if extra in res.columns:
                        cols[f"{CLUSTER_PREFIX}{algorithm}_membership"] = (reorder(res, pos, extra), "membership", "")
                        break
            elif family == "dimensionality_reduction":
                dims = sorted([c for c in res.columns if c.startswith("dim_")], key=lambda c: int(c.split("_")[1]))
                for c in dims:
                    cols[f"{algorithm}_{c}"] = (reorder(res, pos, c), "dimension", c.split("_")[1])
            else:
                cols[f"{algorithm}_score"] = (reorder(res, pos, "score"), "score", "")
                cols[f"{algorithm}_rank"] = (reorder(res, pos, "rank"), "rank", "")
                cols[f"{algorithm}_is_anomaly"] = (reorder(res, pos, "is_anomaly"), "flag", "")
                flags_by_detector[algorithm] = reorder(res, pos, "is_anomaly").astype(int)
            add(family, algorithm, cols)
            result.joined.append(key)

    if len(flags_by_detector) >= 2:
        stack = np.vstack(list(flags_by_detector.values()))
        names = list(flags_by_detector)
        frame[_unique_name("n_detectors_flagged", taken)] = stack.sum(axis=0).astype(int)
        frame[_unique_name("flagged_by", taken)] = [
            ", ".join(ALGORITHMS[names[i]].display_name for i in range(len(names)) if stack[i, r]) for r in range(n)]
        for col, text in (("n_detectors_flagged", f"Cuántos de los {len(names)} detectores marcaron la fila (consenso; "
                                                  "no es una probabilidad de anomalía)."),
                          ("flagged_by", "Detectores que marcaron la fila.")):
            dictionary.append({"column": col, "origin": "resultado", "role": "", "family": "anomaly_detection",
                               "algorithm": "", "kind": "consensus", "description": text, "score_direction": "",
                               "model_file": "", "run_id": run_id})

    index_name = _unique_name("row_index", taken)
    frame[index_name] = np.arange(n)
    run_name = _unique_name("run_id", taken)
    frame[run_name] = run_id
    for col, text in ((index_name, "Posición interna de la fila en esta ejecución (no es estable entre ejecuciones)."),
                      (run_name, "Identificador de la ejecución que produjo estos resultados.")):
        dictionary.append({"column": col, "origin": "trazabilidad", "role": "", "family": "", "algorithm": "",
                           "kind": "trace", "description": text, "score_direction": "", "model_file": "",
                           "run_id": run_id})
    result.dictionary = pd.DataFrame(dictionary)
    return result

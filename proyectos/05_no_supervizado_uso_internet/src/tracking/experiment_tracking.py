"""Trazabilidad de una ejecución (Fase 6): `run_manifest.json` y listado de ejecuciones anteriores.

Qué registra el manifiesto (todo son metadatos; NUNCA valores de filas):
  * archivo de entrada, nombre del dataset, filas, columnas y su hash SHA-256;
  * columnas usadas para modelar y columnas excluidas (con su rol), no sus valores;
  * fecha de ejecución, configuración usada (copia del YAML) y su hash, semilla;
  * versiones de Python y de las bibliotecas;
  * por algoritmo: estado, parámetros configurados, columnas originales usadas y perfil de preparación;
  * modelos guardados con su hash;
  * la lista de archivos generados con tamaño y hash SHA-256 (los archivos de más de `tracking.max_hash_file_mb`
    se listan sin hash);
  * la trazabilidad con `preproc_template`, si indicaste su carpeta de ejecución.

`list_runs` recorre la carpeta de reportes y resume las ejecuciones por su `run_info.json`.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from src.utils.reproducibility import sha256_file

MANIFEST_NAME = "run_manifest.json"
MANIFEST_SELF_NOTE = ("run_manifest.json no se incluye en su propia lista (su hash dependería de sí mismo); "
                      "run_info.json se lista porque se escribe antes.")


def list_generated_files(run_dir: Path, hash_outputs: bool = True, max_hash_mb: float = 200) -> list[dict]:
    """Archivos de la ejecución con tamaño y SHA-256 (ordenados por ruta; no incluye el manifiesto)."""
    files = []
    limit = max_hash_mb * 1024 * 1024
    for path in sorted(p for p in run_dir.rglob("*") if p.is_file() and p.name != MANIFEST_NAME):
        size = path.stat().st_size
        entry = {"file": path.relative_to(run_dir).as_posix(), "bytes": size, "sha256": None}
        if hash_outputs and size <= limit:
            entry["sha256"] = sha256_file(path)
        files.append(entry)
    return files


def _algorithm_records(settings: dict, stage_results: dict, artifacts: dict, prep_results: dict) -> dict:
    out: dict = {}
    for family, rows in stage_results.items():
        for algorithm, state in (rows or {}).items():
            art = artifacts.get(algorithm)
            preparer = (art or {}).get("preparer")
            selection = getattr(preparer, "selection", None)
            profile = (art or {}).get("profile")
            cfg = (settings.get(family, {}) or {}).get(algorithm, {}) or {}
            record = {
                "family": family, "status": state.get("status"), "reason": state.get("reason") or "",
                "configured_params": dict(cfg.get("params", {}) or {}),
                "original_variables_used": list(selection.used) if selection is not None else [],
                "preparation": ({"representation": profile.representation,
                                 "numeric_scaling": profile.numeric_scaling,
                                 "categorical_encoding": profile.categorical_encoding,
                                 "ordinal_treatment": profile.ordinal_treatment,
                                 "n_prepared_columns": (prep_results.get(algorithm) or {}).get("n_resulting_columns")}
                                if profile is not None else None),
                "model_file": state.get("model_file") or None,
            }
            out[f"{family}/{algorithm}"] = record
    return out


def _model_records(run_dir: Path, models_dir: Path | None, algorithms: dict, hash_outputs: bool) -> list[dict]:
    records = []
    if models_dir is None or not models_dir.is_dir():
        return records
    for key, rec in algorithms.items():
        name = rec.get("model_file")
        if not name:
            continue
        path = models_dir / Path(str(name)).name
        if not path.is_file():
            path = Path(str(name))
        if path.is_file():
            records.append({"algorithm": key, "file": path.name, "bytes": path.stat().st_size,
                            "sha256": sha256_file(path) if hash_outputs else None})
    return records


def build_manifest(run_info: dict, settings: dict, stage_results: dict, artifacts: dict, prep_results: dict,
                   run_dir: Path, models_dir: Path | None = None, stability: dict | None = None,
                   sweeps: dict | None = None, export_status: dict | None = None,
                   unified=None) -> dict:
    cfg = settings["tracking"]
    algorithms = _algorithm_records(settings, stage_results, artifacts, prep_results)
    manifest = {
        "manifest_version": 1,
        "run_id": run_info["run_id"],
        "template_version": run_info["template_version"],
        "phase": run_info["phase"],
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "started_at": run_info["started_at"],
        "input": run_info["input"],
        "columns": run_info["columns"],
        "configuration": {"file": run_info["config_file"], "sha256": run_info["config_sha256"],
                          "random_seed": run_info["random_seed"]},
        "environment": run_info["environment"],
        "algorithms": algorithms,
        "stability": {k: v.to_row() for k, v in (stability or {}).items()},
        "stability_seeds": {k: list(v.seeds) for k, v in (stability or {}).items()},
        "sweeps": {k: v.to_row() for k, v in (sweeps or {}).items()},
        "export": dict(export_status or {}),
        "enriched_dataset": None if unified is None else {
            "join_method": unified.join_method, "joined": list(unified.joined),
            "not_joined": dict(unified.not_joined), "n_rows": int(len(unified.frame)),
            "n_columns": int(unified.frame.shape[1])},
        "models": _model_records(run_dir, models_dir, algorithms, cfg["hash_outputs"]),
        "preproc_template_trace": run_info.get("preproc_template_trace"),
        "generated_files": list_generated_files(run_dir, cfg["hash_outputs"], cfg["max_hash_file_mb"]),
        "note": MANIFEST_SELF_NOTE,
        "privacy": "Este manifiesto no contiene valores de filas: solo nombres, recuentos, parámetros y hashes.",
    }
    return manifest


def write_manifest(run_dir: Path, manifest: dict) -> Path:
    path = run_dir / MANIFEST_NAME
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def verify_manifest(run_dir: Path) -> list[str]:
    """Compara los archivos de la carpeta con el manifiesto. Devuelve los problemas (vacío = todo coincide)."""
    path = run_dir / MANIFEST_NAME
    if not path.is_file():
        return [f"no existe {MANIFEST_NAME}"]
    manifest = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    for entry in manifest.get("generated_files", []):
        file = run_dir / entry["file"]
        if not file.is_file():
            problems.append(f"falta {entry['file']}")
        elif entry.get("sha256") and sha256_file(file) != entry["sha256"]:
            problems.append(f"cambió {entry['file']}")
    return problems


def list_runs(reports_dir: Path) -> list[dict]:
    """Resumen de las ejecuciones que hay en `reports_dir` (según su run_info.json)."""
    runs = []
    if not reports_dir.is_dir():
        return runs
    for sub in sorted(p for p in reports_dir.iterdir() if p.is_dir()):
        info_path = sub / "run_info.json"
        if not info_path.is_file():
            continue
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            runs.append({"run_id": sub.name, "problem": "run_info.json ilegible"})
            continue
        fitted = [f"{fam}/{a}" for fam in ("clustering", "dimensionality_reduction", "anomaly_detection")
                  for a, r in (info.get(fam) or {}).items() if r.get("status") == "ajustado"]
        runs.append({"run_id": info.get("run_id", sub.name), "started_at": info.get("started_at"),
                     "template_version": info.get("template_version"),
                     "dataset": (info.get("input") or {}).get("dataset_name"),
                     "n_rows": (info.get("input") or {}).get("n_rows"),
                     "seed": info.get("random_seed"), "n_fitted": len(fitted), "fitted": fitted,
                     "has_manifest": (sub / MANIFEST_NAME).is_file()})
    return runs


def format_runs(runs: list[dict]) -> str:
    if not runs:
        return "No hay ejecuciones anteriores."
    lines = [f"{'Ejecución':<32} {'Dataset':<28} {'Filas':>7} {'Semilla':>8} {'Ajustados':>9}  Versión"]
    for r in runs:
        if "problem" in r:
            lines.append(f"{r['run_id']:<32} ({r['problem']})")
            continue
        lines.append(f"{r['run_id']:<32} {str(r['dataset']):<28} {str(r['n_rows']):>7} {str(r['seed']):>8} "
                     f"{r['n_fitted']:>9}  {r['template_version']}")
    return "\n".join(lines)

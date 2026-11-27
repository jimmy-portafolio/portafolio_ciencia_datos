"""Etapa de comparación general (Fase 6): une familias, estabilidad y barridos en un solo informe.

Escribe en `comparison/`:
  informe_comparacion_general.md, general_overview.csv, general_variables_used.csv,
  general_cluster_anomaly.csv, general_noise_vs_flagged.csv

Ningún archivo contiene identificadores ni valores de filas: solo nombres de algoritmos y de variables, recuentos y
porcentajes. No elige un mejor modelo. Se controla con `comparison.general`.
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.comparison.compare_general import GeneralComparison, compare_general, render_general_report
from src.export.unified_dataset import UnifiedDataset


def run_general_comparison_stage(settings: dict, stage_results: dict, prep_results: dict, artifacts: dict,
                                 unified: UnifiedDataset | None, original_columns: list[str], run_dir: Path,
                                 run_id: str, logger: logging.Logger, stability: dict | None = None,
                                 sweeps: dict | None = None) -> GeneralComparison | None:
    cfg = settings["comparison"]
    if not (cfg["enabled"] and cfg["general"]):
        logger.info("Comparacion general desactivada en el YAML (comparison.general).")
        return None
    if unified is None:
        logger.warning("No hay dataset enriquecido: la comparacion general se hace sin relacionar grupos y anomalias.")
        return None
    try:
        result = compare_general(stage_results, prep_results, artifacts, unified, original_columns, stability, sweeps)
        out = run_dir / "comparison"
        out.mkdir(parents=True, exist_ok=True)
        result.overview.to_csv(out / "general_overview.csv", index=False, encoding="utf-8")
        result.variables_used.to_csv(out / "general_variables_used.csv", encoding="utf-8")
        result.cluster_anomaly.to_csv(out / "general_cluster_anomaly.csv", index=False, encoding="utf-8")
        result.noise_anomaly.to_csv(out / "general_noise_vs_flagged.csv", index=False, encoding="utf-8")
        (out / "informe_comparacion_general.md").write_text(
            render_general_report(result, run_id, stability, sweeps), encoding="utf-8")
        logger.info("Comparacion general: %d algoritmo(s) en el panorama, %d aviso(s) de comparabilidad.",
                    len(result.overview), len(result.warnings))
        return result
    except Exception as exc:  # no detiene la ejecución: es un informe de apoyo
        logger.error("La comparacion general fallo (%s): %s", type(exc).__name__, exc)
        return None

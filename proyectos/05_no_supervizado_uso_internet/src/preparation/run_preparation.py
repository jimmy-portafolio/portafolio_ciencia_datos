"""Etapa de preparación de la Fase 2: prepara los datos para cada algoritmo compatible.

Para cada algoritmo habilitado y compatible (según la validación de la Fase 1):

1. resuelve su perfil de preparación efectivo,
2. ajusta el preparador con el dataset limpio (en memoria; el dataset no se modifica),
3. comprueba requisitos propios (por ejemplo, NMF: sin valores negativos),
4. guarda el preparador ajustado con Joblib en `models/<ejecución>/`,
5. registra perfil, traza y resumen en `reports/<ejecución>/preparation/`.

Nada de esto entrena modelos: eso empieza en la Fase 3.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from src.preparation.build_pipeline import make_preparer
from src.preparation.column_roles import ColumnRoles, build_id_frame
from src.preparation.errors import PreparationError
from src.preparation.persistence import export_prepared_matrix, save_preparer
from src.preparation.preparation_profiles import ProfileError, resolve_profile
from src.validation.report import ValidationReport

SUMMARY_COLUMNS = [
    "algorithm", "status", "representation", "n_original_columns", "n_resulting_columns", "output",
    "numeric_scaling", "ordinal_treatment", "handle_unknown", "n_rows_fit", "model_file", "reason",
]


def run_preparation_stage(
    df: pd.DataFrame,
    roles: ColumnRoles,
    settings: dict,
    report: ValidationReport,
    run_dir: Path,
    models_dir: Path,
    template_version: str,
    logger: logging.Logger,
    artifacts: dict | None = None,
) -> dict:
    """Prepara los datos de cada algoritmo compatible. Devuelve ``{algoritmo: resultado}``.

    Si se pasa un diccionario en `artifacts`, se rellena con ``{algoritmo: {"preparer", "X", "profile"}}``
    para que las etapas siguientes (clustering, ...) reutilicen el preparador ya ajustado y la matriz, en
    memoria, sin repetir el trabajo. Esos objetos no se guardan en los reportes.
    """
    out_dir = run_dir / "preparation"
    out_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict] = {}
    profiles: dict[str, dict] = {}
    traces: dict[str, dict] = {}

    for algorithm, status in report.algorithm_status.items():
        row = {c: None for c in SUMMARY_COLUMNS}
        row["algorithm"] = algorithm
        try:
            profile = resolve_profile(algorithm, settings)
            profiles[algorithm] = profile.to_dict()
        except ProfileError as exc:
            row.update(status="bloqueado", reason=str(exc))
            results[algorithm] = row
            logger.error("Preparacion de %s bloqueada: %s", algorithm, exc)
            continue

        row.update(representation=profile.representation, numeric_scaling=profile.numeric_scaling,
                   ordinal_treatment=profile.ordinal_treatment, handle_unknown=profile.handle_unknown)
        if status["status"] != "compatible":
            row.update(status="omitido", reason=f"Validación: {status['status']} ({status['reason']})")
            results[algorithm] = row
            continue

        try:
            preparer = make_preparer(algorithm, roles, settings)
            X = preparer.fit_transform(df)
            if profile.requires_non_negative:
                preparer.check_non_negative(X)
            model_file = save_preparer(preparer, models_dir / f"preparation_{algorithm}.joblib", template_version)
            if profile.export_prepared_matrix:
                export_prepared_matrix(preparer, X, build_id_frame(df, roles), out_dir / "audit")
                logger.warning("export_prepared_matrix=true para %s: los archivos de preparation/audit "
                               "contienen valores derivados de tus datos.", algorithm)
        except (PreparationError, ProfileError) as exc:
            row.update(status="bloqueado", reason=str(exc))
            results[algorithm] = row
            logger.error("Preparacion de %s bloqueada: %s", algorithm, exc)
            continue

        if artifacts is not None:
            artifacts[algorithm] = {"preparer": preparer, "X": X, "profile": profile}
        trace = preparer.trace
        traces[algorithm] = trace
        row.update(status="preparado", n_original_columns=trace["n_original_columns"],
                   n_resulting_columns=trace["n_resulting_columns"], output=trace["output"],
                   n_rows_fit=trace["n_rows_fit"], model_file=str(model_file.name), reason="")
        results[algorithm] = row
        logger.info("Preparacion de %-22s: %d columnas -> %d (%s), escalado=%s",
                    algorithm, trace["n_original_columns"], trace["n_resulting_columns"],
                    trace["output"], trace["scaling"])
        for warning in trace["warnings"]:
            logger.warning("%s: %s", algorithm, warning)

    (out_dir / "preparation_profiles.json").write_text(
        json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "preparation_traces.json").write_text(
        json.dumps(traces, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    summary = pd.DataFrame(list(results.values()), columns=SUMMARY_COLUMNS)
    for col in ("n_original_columns", "n_resulting_columns", "n_rows_fit"):
        summary[col] = pd.to_numeric(summary[col]).astype("Int64")      # enteros, sin ".0"
    summary.to_csv(out_dir / "preparation_summary.csv", index=False, encoding="utf-8-sig")
    return results

"""Análisis de duplicados (solo identifica; NUNCA elimina filas)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
from matplotlib.figure import Figure

from src.utils.file_utils import OutputPaths, persist_figure, persist_table
from src.visualization.plots import plot_bar

logger = logging.getLogger(__name__)

FULL_ROW_LABEL = "fila completa"


def normalize_key_sets(key_columns: Sequence[Any] | None) -> list[list[str]]:
    """Normaliza la configuración de llaves a una lista de llaves (cada una, lista de columnas).

    ``["a", "b"]`` es UNA llave compuesta (a, b); ``[["a"], ["b", "c"]]`` son dos llaves.
    """
    if not key_columns:
        return []
    if all(isinstance(item, (list, tuple)) for item in key_columns):
        return [list(map(str, key)) for key in key_columns if key]
    return [[str(c) for c in key_columns]]


def key_label(subset: Sequence[str] | None) -> str:
    """Nombre legible de una llave: ``customer_id`` o ``(a, b)``."""
    if not subset:
        return FULL_ROW_LABEL
    return subset[0] if len(subset) == 1 else "(" + ", ".join(subset) + ")"


def _check_subset(df: pd.DataFrame, subset: Sequence[str] | None) -> None:
    if subset:
        missing = [c for c in subset if c not in df.columns]
        if missing:
            raise ValueError(
                f"Columnas llave inexistentes en el dataset: {missing}. "
                f"Columnas disponibles: {list(df.columns)}."
            )


def _duplicated_mask(df: pd.DataFrame, subset: Sequence[str] | None, keep: str | bool) -> pd.Series:
    cols = list(subset) if subset else None
    try:
        return df.duplicated(subset=cols, keep=keep)  # type: ignore[arg-type]
    except TypeError:  # columnas con valores no hashables (listas, dicts)
        return df.astype(str).duplicated(subset=cols, keep=keep)  # type: ignore[arg-type]


def count_duplicates(df: pd.DataFrame, subset: Sequence[str] | None = None) -> dict[str, Any]:
    """Cuenta filas duplicadas, considerando todas las columnas o solo las de ``subset``.

    ``duplicate_rows`` cuenta las copias *adicionales* (todas las apariciones salvo la primera);
    ``rows_in_duplicate_groups`` cuenta todas las filas que participan en algún grupo repetido.
    """
    _check_subset(df, subset)
    total = len(df)
    extra = _duplicated_mask(df, subset, keep="first")
    in_groups = _duplicated_mask(df, subset, keep=False)
    duplicate_rows = int(extra.sum())
    rows_in_groups = int(in_groups.sum())
    return {
        "subset": list(subset) if subset else None,
        "label": key_label(subset),
        "total_rows": total,
        "duplicate_rows": duplicate_rows,
        "duplicate_pct": duplicate_rows / total * 100 if total else 0.0,
        "rows_in_duplicate_groups": rows_in_groups,
        "duplicate_groups": rows_in_groups - duplicate_rows,
    }


def duplicate_examples(
    df: pd.DataFrame, subset: Sequence[str] | None = None, max_examples: int = 10
) -> pd.DataFrame:
    """Ejemplos de filas pertenecientes a grupos duplicados, agrupadas para comparar."""
    _check_subset(df, subset)
    in_groups = _duplicated_mask(df, subset, keep=False)
    examples = df.loc[in_groups]
    sort_cols = list(subset) if subset else list(df.columns)
    try:
        examples = examples.sort_values(sort_cols, kind="stable")
    except TypeError:
        pass  # columnas no ordenables: se deja el orden original
    return examples.head(max_examples)


def duplicates_by_keys(df: pd.DataFrame, key_sets: Sequence[Sequence[str]]) -> list[dict[str, Any]]:
    """Resumen de duplicados para cada llave configurada."""
    return [count_duplicates(df, key) for key in key_sets]


def duplicates_summary_table(summaries: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Tabla con un renglón por alcance (fila completa y cada llave)."""
    return pd.DataFrame(
        [
            {
                "scope": s["label"],
                "total_rows": s["total_rows"],
                "duplicate_rows": s["duplicate_rows"],
                "duplicate_pct": s["duplicate_pct"],
                "rows_in_duplicate_groups": s["rows_in_duplicate_groups"],
                "duplicate_groups": s["duplicate_groups"],
            }
            for s in summaries
        ]
    )


def plot_duplicates_summary(summary_table: pd.DataFrame) -> Figure:
    """Barras con el % de duplicados según fila completa y cada llave."""
    return plot_bar(
        list(summary_table["scope"]),
        list(summary_table["duplicate_pct"]),
        title="Porcentaje de filas duplicadas",
        ylabel="% de filas duplicadas",
        annotate=True,
        value_format="{:.2f}%",
        rotation=0,
        figsize=(max(5.0, 1.8 * len(summary_table) + 2), 4.5),
    )


def run_duplicate_analysis(
    df: pd.DataFrame,
    cfg: Mapping[str, Any] | None = None,
    outputs: OutputPaths | None = None,
) -> dict[str, Any]:
    """Ejecuta el análisis de duplicados (fila completa y por llaves configuradas).

    Args:
        df: Dataset.
        cfg: Sección ``analysis.duplicates`` del YAML.
        outputs: Rutas de salida; si es ``None`` no se escribe nada en disco.
    """
    cfg = cfg or {}
    max_examples = int(cfg.get("max_examples", 10))
    key_sets = normalize_key_sets(cfg.get("key_columns"))

    full_row = count_duplicates(df)
    by_key = duplicates_by_keys(df, key_sets)
    summary_table = duplicates_summary_table([full_row, *by_key])

    examples: dict[str, pd.DataFrame] = {FULL_ROW_LABEL: duplicate_examples(df, None, max_examples)}
    for key in key_sets:
        examples[key_label(key)] = duplicate_examples(df, key, max_examples)

    figure_path = persist_figure(plot_duplicates_summary(summary_table), outputs, "duplicates_summary")
    examples_long = pd.concat(
        [ex.assign(scope=label).astype({"scope": str}) for label, ex in examples.items() if not ex.empty],
        ignore_index=True,
    ) if any(not ex.empty for ex in examples.values()) else pd.DataFrame()
    tables = [
        persist_table(summary_table, outputs, "duplicates_summary"),
        persist_table(examples_long, outputs, "duplicates_examples") if not examples_long.empty else None,
    ]

    logger.info(
        "Duplicados | filas duplicadas=%d (%.2f%%) | llaves analizadas=%s",
        full_row["duplicate_rows"],
        full_row["duplicate_pct"],
        [key_label(k) for k in key_sets] or "ninguna",
    )
    return {
        "full_row": full_row,
        "by_key": by_key,
        "summary_table": summary_table,
        "examples": examples,
        "figures": {"summary": figure_path} if figure_path is not None else {},
        "tables": [t for t in tables if t is not None],
    }

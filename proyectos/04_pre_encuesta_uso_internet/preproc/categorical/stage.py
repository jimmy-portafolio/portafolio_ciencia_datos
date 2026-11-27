"""Pasos del módulo categórico y de calidad (Fase 5). Los orquesta ``preproc.core.data_stages``.

``categorical_cleaning_step``   -> espacios, mapa de equivalencias, mayúsculas, nulos y categorías raras.
``duplicates_step``             -> detectar y marcar (o eliminar con autorización) filas duplicadas.

Mismos principios que el módulo numérico: se valida TODO antes de cambiar nada, nunca se modifica ``ctx.df_raw``,
las columnas nuevas se anotan como "derivada" y en los registros solo van cantidades (no etiquetas ni valores).
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from preproc.categorical.common import (
    CategoricalConfigError, categorical_columns, require_categorical,
)
from preproc.categorical.labels import add_null_flag, clean_labels, fill_nulls, group_rare
from preproc.core.context import PipelineContext
from preproc.core.report_sections import add_section as _add_section
from preproc.detection import roles as R
from preproc.quality.duplicates import find_duplicate_rows, handle_duplicates

logger = logging.getLogger(__name__)


def add_section(ctx, key, title, table, note="", md_rows=30):
    _add_section(ctx, "categorico", key, title, table, note, md_rows)


def _warn(ctx: PipelineContext, message: str) -> None:
    logger.warning(message)
    ctx.warnings.append(message)


def _on(ctx: PipelineContext, path: str) -> bool:
    return bool(ctx.settings.get(f"{path}.activar", False))


def _register(ctx: PipelineContext, name: str, how: str) -> None:
    ctx.derived_columns[name] = how
    ctx.column_roles[name] = R.DERIVED


def _category_plan(ctx: PipelineContext, df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Qué se le hace a cada columna en ``limpieza.categorias``, en el orden de las columnas del dataset."""
    s = ctx.settings
    base_cols = list(s.get("limpieza.categorias.columnas", []) or []) or categorical_columns(df, ctx.column_roles)
    mapping = dict(s.get("limpieza.categorias.mapa_equivalencias", {}) or {})
    rare_on = bool(s.get("limpieza.categorias.agrupar_raras.activar", False))
    rare_cols = list(s.get("limpieza.categorias.agrupar_raras.columnas", []) or []) if rare_on else []
    null_on = bool(s.get("limpieza.categorias.nulos.activar", False))
    nulls = dict(s.get("limpieza.categorias.nulos.por_columna", {}) or {}) if null_on else {}
    mentioned = set(base_cols) | set(mapping) | set(rare_cols) | set(nulls)
    plan: dict[str, dict[str, Any]] = {}
    for col in df.columns:  # orden del dataset: el orden del YAML no cambia el resultado
        if col in mentioned:
            plan[col] = {"base": col in base_cols, "mapa": mapping.get(col), "rara": col in rare_cols,
                         "nulos": nulls.get(col)}
    return plan


def validate_categorical_cleaning(ctx: PipelineContext, df: pd.DataFrame) -> list[str]:
    problems: list[str] = []
    s = ctx.settings
    if _on(ctx, "limpieza.categorias"):
        plan_cols = list(s.get("limpieza.categorias.columnas", []) or [])
        extra = list((s.get("limpieza.categorias.mapa_equivalencias", {}) or {}))
        if _on(ctx, "limpieza.categorias.agrupar_raras"):
            extra += list(s.get("limpieza.categorias.agrupar_raras.columnas", []) or [])
        if _on(ctx, "limpieza.categorias.nulos"):
            extra += list((s.get("limpieza.categorias.nulos.por_columna", {}) or {}))
        names = list(dict.fromkeys(plan_cols + extra))
        try:
            require_categorical(df, ctx.column_roles, names, "limpieza.categorias")
        except CategoricalConfigError as exc:
            problems.append(str(exc))
        if _on(ctx, "limpieza.categorias.agrupar_raras") and not s.get("limpieza.categorias.agrupar_raras.columnas", []):
            problems.append("limpieza.categorias.agrupar_raras: con activar: true hay que nombrar las columnas en 'columnas' "
                            "(la plantilla no agrupa categorías raras a ciegas).")
    if _on(ctx, "limpieza.duplicados"):
        subset = list(s.get("limpieza.duplicados.subset", []) or [])
        try:
            find_duplicate_rows(df.head(0), subset, "first")
        except CategoricalConfigError as exc:
            problems.append(str(exc))
    return problems


# --------------------------------------------------------------------------
# Limpieza de categorías
# --------------------------------------------------------------------------
def categorical_cleaning_step(ctx: PipelineContext) -> None:
    if not _on(ctx, "limpieza.categorias"):
        return
    assert ctx.df is not None
    s = ctx.settings
    start = ctx.df
    df = start.copy()
    plan = _category_plan(ctx, start)
    spaces = bool(s.get("limpieza.categorias.espacios", True))
    case = s.get("limpieza.categorias.mayusculas")
    rare_freq = float(s.get("limpieza.categorias.agrupar_raras.frecuencia_minima", 0.02))
    rare_label = s.get("limpieza.categorias.agrupar_raras.etiqueta", "Otros")
    add_flags = bool(s.get("limpieza.categorias.nulos.agregar_indicador", True))
    authorized = bool(s.get("limpieza.categorias.nulos.autorizar_eliminacion", False))

    label_rows: list[dict[str, Any]] = []
    rare_tables: list[pd.DataFrame] = []
    null_rows: list[dict[str, Any]] = []
    drop_reasons: dict[Any, list[str]] = {}
    changed_cols: list[str] = []

    for col, p in plan.items():
        current = start[col]
        stats: dict[str, Any] = {"n_cambiados_espacios": 0, "n_vacios_a_nulo": 0, "n_cambiados_mapa": 0,
                                 "n_cambiados_mayusculas": 0, "claves_mapa_sin_uso": [],
                                 "n_categorias_antes": int(current.nunique()), "n_categorias_despues": int(current.nunique())}
        if p["base"] or p["mapa"]:
            current, stats = clean_labels(current, spaces=spaces and p["base"], mapping=p["mapa"],
                                          case=case if p["base"] else None)
            if stats["claves_mapa_sin_uso"]:
                _warn(ctx, f"'{col}': {len(stats['claves_mapa_sin_uso'])} clave(s) de mapa_equivalencias no aparecen en los datos "
                           "(revisa que estén escritas igual, con las mismas mayúsculas).")
            ctx.tlog.add("categorical.labels", "limpiar_etiquetas", column=col,
                         params={"espacios": spaces and p["base"], "mapa": bool(p["mapa"]), "mayusculas": case if p["base"] else None,
                                 "categorias_antes": stats["n_categorias_antes"], "categorias_despues": stats["n_categorias_despues"]},
                         rows_affected=int(stats["n_cambiados_espacios"] + stats["n_vacios_a_nulo"] + stats["n_cambiados_mapa"]
                                           + stats["n_cambiados_mayusculas"]), detail="")
            label_rows.append({"columna": col, **{k: (", ".join(map(repr, v)) if isinstance(v, list) else v)
                                                  for k, v in stats.items()}})
        spec = p["nulos"]
        if spec is not None:
            before_fill = current
            current, drop, info = fill_nulls(current, dict(spec), col)
            flag_wanted = spec.get("agregar_indicador", add_flags) and info["n_nulos_antes"] > 0 and spec["estrategia"] in ("constante", "moda")
            if flag_wanted:
                name = add_null_flag(df, before_fill, col)
                _register(ctx, name, "indicador de categoría rellenada")
                info["indicador"] = name
            else:
                info["indicador"] = ""
            if int(drop.sum()):
                if not authorized:  # el esquema ya lo impide; defensa extra
                    raise CategoricalConfigError("eliminar_controlado sin autorización.")
                for idx in df.index[drop.to_numpy()]:
                    drop_reasons.setdefault(idx, []).append(col)
            null_rows.append(info)
            ctx.tlog.add("categorical.nulls", f"nulos_{spec['estrategia']}", column=col,
                         params={"sin_valor_antes": info["n_nulos_antes"], "indicador": info["indicador"]},
                         rows_affected=int(info["n_imputados"] + info["n_a_eliminar"]),
                         detail="el valor usado está en informe_categorico.md (los registros no guardan etiquetas)")
        if p["rara"]:
            current, table, warning = group_rare(current, rare_freq, rare_label, col)
            if warning:
                _warn(ctx, warning)
            if len(table):
                rare_tables.append(table)
                ctx.tlog.add("categorical.rare", "agrupar_raras", column=col,
                             params={"frecuencia_minima": rare_freq, "categorias_agrupadas": int(len(table))},
                             rows_affected=int(table["n"].sum()), detail="")
        if current is not start[col]:
            df[col] = current
            changed_cols.append(col)

    if drop_reasons:
        idx = list(drop_reasons)
        deleted = pd.DataFrame({
            "fila_original": [int(i) + 1 for i in idx],
            "motivo": ["nulo en categoría: " + ", ".join(drop_reasons[i]) for i in idx],
        })
        df = df.drop(index=idx)
        ctx.deleted_rows.append(deleted)
        ctx.tlog.add("categorical.nulls", "eliminar_filas", params={"filas": len(idx)}, rows_affected=len(idx),
                     detail="autorizado con autorizar_eliminacion: true")

    if label_rows:
        add_section(ctx, "categorico_etiquetas", "Limpieza de etiquetas", pd.DataFrame(label_rows),
                    "Orden aplicado: espacios → mapa de equivalencias → mayúsculas. 'claves_mapa_sin_uso' son claves del mapa que no "
                    "aparecieron en los datos (probablemente mal escritas).")
    if null_rows:
        add_section(ctx, "categorico_nulos", "Nulos categóricos", pd.DataFrame(null_rows),
                    "Los textos en blanco cuentan como nulos. 'indicador' es la columna 0/1 que recuerda qué filas estaban vacías.")
    if rare_tables:
        add_section(ctx, "categorico_raras", "Categorías raras agrupadas", pd.concat(rare_tables, ignore_index=True),
                    "Estas categorías se juntaron en una sola etiqueta. 'proporcion' es su peso entre los valores no nulos.")
    ctx.df = df
    logger.info("Limpieza categórica terminada: %d columna(s) tocadas, %d fila(s) eliminadas.", len(changed_cols), len(drop_reasons))


# --------------------------------------------------------------------------
# Duplicados
# --------------------------------------------------------------------------
def duplicates_step(ctx: PipelineContext) -> None:
    if not _on(ctx, "limpieza.duplicados"):
        return
    assert ctx.df is not None
    spec = {
        "subset": list(ctx.settings.get("limpieza.duplicados.subset", []) or []),
        "conservar": ctx.settings.get("limpieza.duplicados.conservar", "first"),
        "accion": ctx.settings.get("limpieza.duplicados.accion", "marcar"),
    }
    before = ctx.df
    df, info, deleted = handle_duplicates(before, spec)
    for name in (c for c in df.columns if c not in before.columns):
        _register(ctx, name, "indicador de fila duplicada")
    if len(deleted):
        if not ctx.settings.get("limpieza.duplicados.autorizar_eliminacion", False):  # el esquema ya lo impide
            raise CategoricalConfigError("Eliminar duplicados exige limpieza.duplicados.autorizar_eliminacion: true.")
        ctx.deleted_rows.append(deleted)
    if info["n_repeticiones"]:  # informativo (no es una advertencia): el detalle está en informe_categorico.md
        logger.info("Duplicados: %d fila(s) repetida(s) (criterio: %s); acción: %s.", info["n_repeticiones"], info["criterio"], spec["accion"])
    ctx.tlog.add("quality.duplicates", f"duplicados_{spec['accion']}",
                 params={"criterio": info["criterio"], "conservar": spec["conservar"], "repeticiones": info["n_repeticiones"]},
                 rows_affected=info["n_tratadas"], detail=info["nota"])
    add_section(ctx, "categorico_duplicados", "Filas duplicadas", pd.DataFrame([info]),
                "Una fila es duplicada si repite a otra (la original no se marca). 'n_filas_involucradas' cuenta también la original. "
                "Los nulos se consideran iguales entre sí.")
    ctx.df = df

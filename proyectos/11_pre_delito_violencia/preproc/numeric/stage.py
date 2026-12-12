"""Pasos del módulo numérico (Fase 4). Los orquesta ``preproc.core.data_stages``.

``numeric_cleaning_step``       -> conversión de texto, infinitos, atípicos, imputación (en ese orden).

(Desde la versión 2.0.0 esta plantilla SOLO limpia: el escalado, el logaritmo y la codificación los hace la plantilla de modelos.)

Principios:
- La configuración se valida COMPLETA antes de cambiar nada.
- Nunca se modifica ``ctx.df_raw``; cada paso trabaja sobre copias.
- Las columnas nuevas (indicadores…) se anotan como rol "derivada".
- Solo se registran cantidades y parámetros agregados (nada de valores de filas individuales).
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from preproc.core.context import PipelineContext
from preproc.detection import roles as R
from preproc.numeric.common import NumericConfigError, is_numeric_dtype, require_columns
from preproc.numeric.convert import convert_columns
from preproc.numeric.impute import impute_columns
from preproc.numeric.infinities import handle_infinities
from preproc.numeric.outliers import apply_outliers
from preproc.core.report_sections import add_section as _add_section
from preproc.numeric.report import before_after_table

logger = logging.getLogger(__name__)

# Desde estas filas la imputación KNN (cuadrática) se vuelve lenta: se avisa antes de empezar.
KNN_SLOW_ROWS = 100_000


def add_section(ctx, key, title, table, note="", md_rows=30):
    _add_section(ctx, "numerico", key, title, table, note, md_rows)

NUMERIC_CLEANING_STEPS = ("conversion_numerica", "infinitos", "outliers", "nulos_numericos")


def _warn(ctx: PipelineContext, message: str) -> None:
    logger.warning(message)
    ctx.warnings.append(message)


def _step_on(ctx: PipelineContext, master: str, step: str) -> bool:
    return bool(ctx.settings.get(f"{master}.{step}.activar", False))


def _per_column(ctx: PipelineContext, master: str, step: str) -> dict[str, Any]:
    return dict(ctx.settings.get(f"{master}.{step}.por_columna", {}) or {})


def _register_new_columns(ctx: PipelineContext, before: pd.DataFrame, after: pd.DataFrame, how: str) -> list[str]:
    new = [c for c in after.columns if c not in before.columns]
    for col in new:
        ctx.derived_columns[col] = how
        ctx.column_roles[col] = R.DERIVED
    return new


def _collect(problems: list[str], fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
    except NumericConfigError as exc:
        problems.append(str(exc))


def validate_cleaning(ctx: PipelineContext, df: pd.DataFrame) -> None:
    roles, problems = ctx.column_roles, []
    conv = _per_column(ctx, "limpieza", "conversion_numerica") if _step_on(ctx, "limpieza", "conversion_numerica") else {}
    will = frozenset(conv)
    _collect(problems, require_columns, df, roles, list(conv), "limpieza.conversion_numerica", allow_text=True)
    if _step_on(ctx, "limpieza", "infinitos"):
        cols = list(ctx.settings.get("limpieza.infinitos.columnas", []) or [])
        _collect(problems, require_columns, df, roles, cols, "limpieza.infinitos", will_be_numeric=will)
    if _step_on(ctx, "limpieza", "outliers"):
        _collect(problems, require_columns, df, roles, list(_per_column(ctx, "limpieza", "outliers")),
                 "limpieza.outliers", will_be_numeric=will)
    if _step_on(ctx, "limpieza", "nulos_numericos"):
        plan = _per_column(ctx, "limpieza", "nulos_numericos")
        _collect(problems, require_columns, df, roles, list(plan), "limpieza.nulos_numericos", will_be_numeric=will)
        for col, spec in plan.items():
            for g in spec.get("agrupar_por", []) or []:
                if g not in df.columns:
                    problems.append(f"limpieza.nulos_numericos: '{col}' se agrupa por '{g}', que no existe en el dataset.")
            _collect(problems, require_columns, df, roles, list(spec.get("columnas_auxiliares", []) or []),
                     f"limpieza.nulos_numericos (auxiliares de '{col}')", will_be_numeric=will)
    if problems:
        raise NumericConfigError("\n".join(problems))


def numeric_cleaning_step(ctx: PipelineContext) -> None:
    assert ctx.df is not None
    s = ctx.settings
    start = ctx.df
    validate_cleaning(ctx, start)
    df = start.copy()
    touched: list[str] = []
    rows_start = len(df)

    # 1) Texto -> número
    if _step_on(ctx, "limpieza", "conversion_numerica"):
        plan = _per_column(ctx, "limpieza", "conversion_numerica")
        before = df
        df, rows = convert_columns(df, {c: dict(spec or {}) for c, spec in plan.items()})
        _register_new_columns(ctx, before, df, "indicador de texto no convertible")
        for r in rows:
            if r["n_con_texto"] or r["n_no_convertibles"]:
                ctx.column_roles[r["columna"]] = R.NUMERIC
            ctx.tlog.add("numeric.conversion", "convertir_texto_a_numero", column=r["columna"],
                         params={"decimal": r["decimal"], "separador_miles": r["separador_miles"],
                                 "no_convertibles": r["n_no_convertibles"]},
                         rows_affected=r["n_convertidos"], detail=r["nota"])
            if r["n_no_convertibles"]:
                _warn(ctx, f"'{r['columna']}': {r['n_no_convertibles']} texto(s) no son números y quedaron como nulos "
                           "(revisa el indicador y decide cómo tratarlos).")
        touched += list(plan)
        add_section(ctx, "numerico_conversion", "Conversión de texto a número", pd.DataFrame(rows),
                    "Solo se convierten textos que son números completos. Lo demás queda nulo y se cuenta como no convertible.")

    # 2) Infinitos
    if _step_on(ctx, "limpieza", "infinitos"):
        cols = list(s.get("limpieza.infinitos.columnas", []) or [])
        if not cols:
            cols = [c for c in df.columns if is_numeric_dtype(df[c]) and ctx.column_roles.get(c) in (R.NUMERIC, R.UNCLASSIFIED)]
        action = s.get("limpieza.infinitos.accion", "a_nulo")
        df, rows = handle_infinities(df, cols, action)
        for r in rows:
            ctx.tlog.add("numeric.infinities", "tratar_infinitos", column=r["columna"], params={"accion": action},
                         rows_affected=r["n_mas_infinito"] + r["n_menos_infinito"],
                         detail="infinitos convertidos en nulos" if action == "a_nulo" else "solo contados")
        touched += [r["columna"] for r in rows]
        add_section(ctx, "numerico_infinitos", "Valores infinitos", pd.DataFrame(rows),
                    "Los infinitos suelen venir de dividir entre cero. 'a_nulo' los vuelve nulos para poder imputarlos después.")

    # 3) Atípicos (detectar y tratar)
    if _step_on(ctx, "limpieza", "outliers"):
        plan = _per_column(ctx, "limpieza", "outliers")
        before = df
        df, summary, detail, deleted, warns = apply_outliers(
            df, {c: dict(spec) for c, spec in plan.items()},
            add_flags=bool(s.get("limpieza.outliers.agregar_indicador", True)),
            authorized_delete=bool(s.get("limpieza.outliers.autorizar_eliminacion", False)),
        )
        _register_new_columns(ctx, before, df, "indicador de atípicos")
        for w in warns:
            _warn(ctx, w)
        for r in summary:
            ctx.tlog.add("numeric.outliers", f"atipicos_{r['accion']}", column=r["columna"],
                         params={"metodo": r["metodo"], "limite_inferior": r["limite_inferior"],
                                 "limite_superior": r["limite_superior"], "detectados": r["n_atipicos"]},
                         rows_affected=r["n_tratados"], detail=r["nota"] or "detección sin cambios en los datos")
        touched += [r["columna"] for r in summary]
        add_section(ctx, "numerico_atipicos_resumen", "Atípicos: resumen por columna", pd.DataFrame(summary),
                    "Detectar no es tratar: 'n_atipicos' es lo detectado y 'n_tratados' lo que realmente se cambió según la acción elegida.")
        add_section(ctx, "numerico_atipicos_detectados", "Atípicos detectados (valor por valor)", detail,
                    "Fila 1 = primera fila de datos (sin contar el encabezado).", md_rows=15)
        if len(deleted):
            ctx.deleted_rows.append(deleted)
            ctx.tlog.add("numeric.outliers", "eliminar_filas", params={"filas": int(len(deleted))},
                         rows_affected=int(len(deleted)), detail="autorizado con autorizar_eliminacion: true")

    # 4) Imputación de nulos
    if _step_on(ctx, "limpieza", "nulos_numericos"):
        plan = {c: dict(spec) for c, spec in _per_column(ctx, "limpieza", "nulos_numericos").items()}
        knn_cols = [c for c, spec in plan.items() if spec.get("estrategia") == "knn" and df[c].isna().any()]
        if knn_cols and len(df) >= KNN_SLOW_ROWS:
            _warn(ctx, f"KNN en {len(df):,} filas ({', '.join(knn_cols)}) compara cada fila vacía con todas las demás: puede tardar varios "
                       "minutos y mucha memoria. Si tarda demasiado, usa 'mediana' o 'por_grupo' (instantáneas) para esas columnas.".replace(",", " "))
        before = df
        df, rows = impute_columns(df, plan, bool(s.get("limpieza.nulos_numericos.agregar_indicador", True)))
        _register_new_columns(ctx, before, df, "indicador de valor imputado")
        for r in rows:
            ctx.tlog.add("numeric.imputation", f"imputar_{r['estrategia']}", column=r["columna"],
                         params={"parametro": r["parametro"], "sin_imputar": r["n_sin_imputar"]},
                         rows_affected=r["n_imputados"], detail=r["indicador"] and f"indicador: {r['indicador']}")
            if r["n_sin_imputar"]:
                _warn(ctx, f"'{r['columna']}': {r['n_sin_imputar']} nulo(s) no se pudieron imputar y siguen nulos.")
        touched += list(plan)
        add_section(ctx, "numerico_imputacion", "Imputación de nulos", pd.DataFrame(rows),
                    "Se muestran solo parámetros agregados (por ejemplo la mediana usada). 'indicador' es la columna 0/1 que "
                    "recuerda qué filas estaban vacías.")

    if len(df) != rows_start:
        ctx.tlog.add("numeric.cleaning", "filas_resultantes", params={"antes": rows_start, "despues": int(len(df))},
                     rows_affected=rows_start - len(df), detail="filas eliminadas por atípicos (autorizado)")

    unique_touched = list(dict.fromkeys(touched))
    if unique_touched:
        add_section(ctx, "numerico_antes_despues_limpieza", "Antes y después de la limpieza",
                    before_after_table(start, df, unique_touched),
                    "Estadísticas simples de las columnas tocadas.")
    ctx.df = df
    logger.info("Limpieza numérica terminada: %d fila(s), %d columna(s) nuevas.", len(df), len(df.columns) - len(start.columns))

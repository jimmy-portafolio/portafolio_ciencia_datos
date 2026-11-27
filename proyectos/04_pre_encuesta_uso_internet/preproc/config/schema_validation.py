"""Validación del YAML para el bloque ``validacion`` (Fase 7).

Cada regla lleva una **severidad**:

    ERROR    detiene el proceso (con un mensaje claro y un informe de lo encontrado)
    WARNING  sigue, pero deja una advertencia
    REVIEW   sigue, pero separa las filas dudosas para que una persona las revise (solo reglas que señalan FILAS)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd

from preproc.config.schema_common import is_number, unknown_keys

if TYPE_CHECKING:
    from preproc.config.schema import _Checker

SEVERITIES = ("ERROR", "WARNING", "REVIEW")
AGGREGATE_SEVERITIES = ("ERROR", "WARNING")          # reglas que no señalan filas concretas: REVIEW no tiene sentido
DATASETS = ("original", "limpio")
TYPES = ("numerica", "categorica", "temporal")
OPERATORS = (">", "<", ">=", "<=", "==", "!=")

VALIDATION_KEYS = (
    "activar", "aplicar_a", "exportar_si_hay_error", "marcar_filas_en_dataset", "incluir_valores_en_reporte",
    "columnas_obligatorias", "minimo_filas", "max_proporcion_nulos", "rangos", "valores_aceptados", "identificadores_unicos",
    "tipos_esperados", "sin_infinitos", "comparaciones", "great_expectations",
)
GX_KEYS = ("activar",)


def _severity(c: _Checker, node: dict, path: str, *, row_level: bool) -> None:
    if "severidad" not in node:
        return
    c.string(node, "severidad", path, choices=SEVERITIES if row_level else AGGREGATE_SEVERITIES)
    if not row_level and node.get("severidad") == "REVIEW":
        c.add(f"{path}.severidad", "REVIEW separa FILAS, pero esta regla no señala filas concretas (mira toda la columna o todo el dataset). "
                                   "Usa ERROR o WARNING.")


def _block(c: _Checker, parent: dict, key: str, allowed: tuple[str, ...]) -> tuple[dict | None, str]:
    path = f"validacion.{key}"
    if key not in parent:
        return None, path
    return c.block(parent, key, path, allowed), path


def _bound(c: _Checker, spec: dict, key: str, path: str) -> Any:
    """Límite de un rango: número, o texto con una fecha. Devuelve el valor ya interpretado (o None)."""
    value = spec.get(key)
    if value is None:
        return None
    if isinstance(value, bool):
        c.add(f"{path}.{key}", f"debe ser un número o una fecha entre comillas (ahora es {value!r}).")
        return None
    if isinstance(value, (int, float)):
        if not is_number(value):
            c.add(f"{path}.{key}", "debe ser un número finito.")
            return None
        return value
    if isinstance(value, str):
        try:
            return pd.Timestamp(value)
        except (ValueError, TypeError):
            c.add(f"{path}.{key}", f"'{value}' no es una fecha válida. Usa un texto como \"2025-01-31\" (o un número para columnas numéricas).")
            return None
    c.add(f"{path}.{key}", f"debe ser un número o una fecha entre comillas (ahora es {value!r}).")
    return None


def _check_ranges(c: _Checker, node: dict) -> None:
    rng, path = _block(c, node, "rangos", None)
    if rng is None:
        return
    for col, spec in rng.items():
        p = f"{path}.{col}"
        if not isinstance(col, str) or not col.strip():
            c.add(path, f"el nombre de columna {col!r} debe ser un texto no vacío.")
            continue
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { minimo: 0, maximo: 100, severidad: \"REVIEW\" }.")
            continue
        unknown_keys(c, spec, ("minimo", "maximo", "severidad"), p)
        _severity(c, spec, p, row_level=True)
        lo, hi = _bound(c, spec, "minimo", p), _bound(c, spec, "maximo", p)
        if spec.get("minimo") is None and spec.get("maximo") is None:
            c.add(p, "falta 'minimo' o 'maximo' (no hay nada que comprobar).")
        elif lo is not None and hi is not None:
            if isinstance(lo, pd.Timestamp) != isinstance(hi, pd.Timestamp):
                c.add(p, "'minimo' y 'maximo' deben ser del mismo tipo: los dos números o las dos fechas.")
            elif lo > hi:
                c.add(p, "'minimo' es mayor que 'maximo'.")


def _check_accepted(c: _Checker, node: dict) -> None:
    acc, path = _block(c, node, "valores_aceptados", None)
    if acc is None:
        return
    for col, spec in acc.items():
        p = f"{path}.{col}"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { valores: [\"A\", \"B\"], severidad: \"WARNING\" }.")
            continue
        unknown_keys(c, spec, ("valores", "severidad"), p)
        _severity(c, spec, p, row_level=True)
        values = spec.get("valores")
        if not isinstance(values, list) or not values:
            c.add(f"{p}.valores", "debe ser una lista no vacía, por ejemplo [\"Completada\", \"Pendiente\"].")
            continue
        for item in values:
            if isinstance(item, bool):
                c.add(f"{p}.valores", f"el valor {item!r} se leyó como verdadero/falso. Si quieres el texto, escríbelo entre comillas "
                                      "(en YAML, Si/No/Yes sin comillas cambian de significado).")
            elif not (isinstance(item, str) or is_number(item)):
                c.add(f"{p}.valores", f"el valor {item!r} debe ser un texto entre comillas o un número.")
        if all(isinstance(i, str) for i in values) is False and any(isinstance(i, str) for i in values):
            c.add(f"{p}.valores", "mezcla textos y números; usa un solo tipo (todos entre comillas o todos números).")


def _check_nulls(c: _Checker, node: dict) -> None:
    nul, path = _block(c, node, "max_proporcion_nulos", ("por_defecto", "por_columna", "severidad"))
    if nul is None:
        return
    _severity(c, nul, path, row_level=False)
    if nul.get("por_defecto") is not None:
        c.number(nul, "por_defecto", path, minimum=0, maximum=1)
    cols = nul.get("por_columna", {})
    if not isinstance(cols, dict):
        c.add(f"{path}.por_columna", "debe ser un bloque { columna: proporción }, por ejemplo { monto_total: 0.05 } (0.05 = 5 %).")
        return
    for col in cols:
        if not isinstance(col, str) or not col.strip():
            c.add(f"{path}.por_columna", f"el nombre de columna {col!r} debe ser un texto no vacío.")
            continue
        c.number(cols, col, f"{path}.por_columna", minimum=0, maximum=1)


def _check_types(c: _Checker, node: dict) -> None:
    tip, path = _block(c, node, "tipos_esperados", ("por_columna", "severidad"))
    if tip is None:
        return
    _severity(c, tip, path, row_level=False)
    cols = tip.get("por_columna", {})
    if not isinstance(cols, dict):
        c.add(f"{path}.por_columna", "debe ser un bloque { columna: tipo }, por ejemplo { edad: \"numerica\" }.")
        return
    for col in cols:
        if isinstance(col, str) and col.strip():
            c.string(cols, col, f"{path}.por_columna", choices=TYPES)
        else:
            c.add(f"{path}.por_columna", f"el nombre de columna {col!r} debe ser un texto no vacío.")


def _check_comparisons(c: _Checker, node: dict) -> None:
    if "comparaciones" not in node:
        return
    items = node["comparaciones"]
    if not isinstance(items, list):
        c.add("validacion.comparaciones", "debe ser una lista; cada elemento es un bloque { izquierda, operador, derecha }.")
        return
    for i, spec in enumerate(items, start=1):
        p = f"validacion.comparaciones[{i}]"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { izquierda: \"fecha_fin\", operador: \">=\", derecha: \"fecha_inicio\" }.")
            continue
        unknown_keys(c, spec, ("izquierda", "operador", "derecha", "severidad"), p)
        left = c.string(spec, "izquierda", p, non_empty=True)
        right = c.string(spec, "derecha", p, non_empty=True)
        c.string(spec, "operador", p, choices=OPERATORS)
        _severity(c, spec, p, row_level=True)
        if left is not None and left == right:
            c.add(p, "'izquierda' y 'derecha' son la misma columna.")


def check_validacion(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "validacion", "validacion", VALIDATION_KEYS)
    if node is None:
        return
    path = "validacion"
    for key in ("activar", "exportar_si_hay_error", "marcar_filas_en_dataset", "incluir_valores_en_reporte"):
        if key in node:
            c.boolean(node, key, path)

    target = node.get("aplicar_a")
    if target is not None:
        if isinstance(target, str):
            c.string(node, "aplicar_a", path, choices=DATASETS)
        elif isinstance(target, list):
            if not target:
                c.add("validacion.aplicar_a", "la lista está vacía. Escribe al menos uno de: " + ", ".join(DATASETS) + " (o null).")
            else:
                c.str_list(node, "aplicar_a", path, choices=DATASETS)
        else:
            c.add("validacion.aplicar_a", "debe ser null, un texto (\"limpio\") o una lista ([\"original\", \"limpio\"]).")

    req, rp = _block(c, node, "columnas_obligatorias", ("columnas", "severidad"))
    if req is not None:
        c.str_list(req, "columnas", rp)
        _severity(c, req, rp, row_level=False)

    mn, mp = _block(c, node, "minimo_filas", ("valor", "severidad"))
    if mn is not None:
        c.integer(mn, "valor", mp, minimum=0, nullable=True)
        _severity(c, mn, mp, row_level=False)

    _check_nulls(c, node)
    _check_ranges(c, node)
    _check_accepted(c, node)

    ids, ip = _block(c, node, "identificadores_unicos", ("columnas", "severidad"))
    if ids is not None:
        c.str_list(ids, "columnas", ip)
        _severity(c, ids, ip, row_level=True)

    _check_types(c, node)

    inf, nfp = _block(c, node, "sin_infinitos", ("activar", "columnas", "severidad"))
    if inf is not None:
        if "activar" in inf:
            c.boolean(inf, "activar", nfp)
        c.str_list(inf, "columnas", nfp)
        _severity(c, inf, nfp, row_level=True)

    _check_comparisons(c, node)

    gx, gp = _block(c, node, "great_expectations", GX_KEYS)
    if gx is not None and "activar" in gx:
        c.boolean(gx, "activar", gp)


def selected_datasets(target: Any, has_clean: bool) -> list[str]:
    """Qué datasets se validan. ``None`` = el limpio si hay limpieza; si no, el original."""
    if target is None:
        return ["limpio" if has_clean else "original"]
    if isinstance(target, str):
        return [target]
    return list(target)


def check_cross_validation(c: _Checker, cfg: dict) -> None:
    node = cfg.get("validacion")
    if not isinstance(node, dict) or node.get("activar") is not True:
        return
    lim = (cfg.get("limpieza") or {}).get("activar") is True
    target = node.get("aplicar_a")
    if target is not None and not isinstance(target, (str, list)):
        return
    wanted = selected_datasets(target, lim)
    if "limpio" in wanted and not lim:
        c.add("validacion.aplicar_a", "pide validar el dataset 'limpio', pero limpieza.activar está en false. "
                                      "Pon limpieza.activar: true o valida el 'original'.")

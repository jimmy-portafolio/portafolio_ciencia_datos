"""Validación del YAML para el módulo temporal (Fase 6).

Bloques que valida de forma estricta:

    limpieza.fechas                   texto -> fecha (formato EXPLÍCITO), rango esperado, zona horaria, claves repetidas
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

import pandas as pd

from preproc.config.schema_common import block_if_present, columns_mapping, unknown_keys

if TYPE_CHECKING:
    from preproc.config.schema import _Checker

FECHAS_KEYS = ("activar", "por_columna", "clave_temporal", "duplicados_clave", "agrupar_por")
FECHA_COL_KEYS = ("formato", "zona_horaria", "rango_esperado", "accion_fuera_de_rango", "marcar_invalidas", "frecuencia")
RANGE_ACTIONS = ("conservar", "marcar", "a_nulo")
KEY_ACTIONS = ("reportar", "marcar")
FREQUENCIES = ("diaria", "semanal", "mensual", "trimestral", "anual", "horaria")


def _valid_format(fmt: str) -> str | None:
    """None si el formato es válido; si no, el motivo."""
    if "%" not in fmt:
        return "no parece un formato de fecha: debe tener símbolos como %Y (año), %m (mes), %d (día). Ejemplo: \"%Y-%m-%d\"."
    try:
        datetime.strptime("", fmt)
    except ValueError as exc:
        if "bad directive" in str(exc) or "stray %" in str(exc):
            return f"formato no válido ({exc}). Ejemplos: \"%Y-%m-%d\", \"%d/%m/%Y\", \"%Y-%m-%d %H:%M:%S\"."
    return None


def _valid_zone(name: str) -> bool:
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo(name)
        return True
    except Exception:  # noqa: BLE001 — cualquier fallo de zona se informa igual
        return False


def _check_range(c: _Checker, spec: dict, path: str) -> None:
    rng = spec.get("rango_esperado")
    if rng is None:
        return
    if not isinstance(rng, list) or len(rng) != 2:
        c.add(f"{path}.rango_esperado", "debe ser una lista de 2 elementos [mínimo, máximo], por ejemplo [\"2025-01-01\", \"2026-12-31\"] "
                                         "(usa null para dejar un lado sin límite).")
        return
    stamps: list[pd.Timestamp | None] = []
    for i, item in enumerate(rng):
        if item is None:
            stamps.append(None)
            continue
        if not isinstance(item, str):
            c.add(f"{path}.rango_esperado", f"el elemento {i + 1} debe ser un texto entre comillas como \"2025-01-31\" (ahora es {item!r}).")
            return
        try:
            stamps.append(pd.Timestamp(item))
        except (ValueError, TypeError):
            c.add(f"{path}.rango_esperado", f"'{item}' no es una fecha válida. Usa el formato \"2025-01-31\" o \"2025-01-31 08:30:00\".")
            return
    if stamps[0] is None and stamps[1] is None:
        c.add(f"{path}.rango_esperado", "los dos límites son null: no hay nada que comprobar. Quita 'rango_esperado' o escribe al menos un límite.")
    elif stamps[0] is not None and stamps[1] is not None and stamps[0] > stamps[1]:
        c.add(f"{path}.rango_esperado", "el mínimo es posterior al máximo.")


def check_fechas(c: _Checker, limpieza: dict) -> None:
    node = block_if_present(c, limpieza, "fechas", "limpieza.fechas", FECHAS_KEYS)
    if node is None:
        return
    path = "limpieza.fechas"
    c.boolean(node, "activar", path)
    c.str_list(node, "clave_temporal", path)
    c.str_list(node, "agrupar_por", path)
    if "duplicados_clave" in node:
        c.string(node, "duplicados_clave", path, choices=KEY_ACTIONS)
    if "por_columna" not in node:
        return
    for col, spec in columns_mapping(c, node, path).items():
        p = f"{path}.por_columna.{col}"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { formato: \"%Y-%m-%d\" }.")
            continue
        unknown_keys(c, spec, FECHA_COL_KEYS, p)
        if "formato" in spec:
            fmt = c.string(spec, "formato", p, non_empty=True)
            reason = _valid_format(fmt) if fmt else None
            if reason:
                c.add(f"{p}.formato", reason)
        if spec.get("zona_horaria") is not None:
            zone = c.string(spec, "zona_horaria", p, non_empty=True)
            if zone and not _valid_zone(zone):
                c.add(f"{p}.zona_horaria", f"'{zone}' no es una zona horaria conocida. Ejemplos: \"America/La_Paz\", \"UTC\", \"America/Lima\".")
        _check_range(c, spec, p)
        if "accion_fuera_de_rango" in spec:
            c.string(spec, "accion_fuera_de_rango", p, choices=RANGE_ACTIONS)
        if "marcar_invalidas" in spec:
            c.boolean(spec, "marcar_invalidas", p)
        if "frecuencia" in spec:
            c.string(spec, "frecuencia", p, choices=FREQUENCIES)
        if "accion_fuera_de_rango" in spec and "rango_esperado" not in spec:
            c.add(f"{p}.accion_fuera_de_rango", "se escribió una acción pero falta 'rango_esperado' (no hay nada que comprobar).")


def temporal_columns_referenced(cfg: dict) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """(columnas numéricas pedidas, columnas de fecha pedidas) con el lugar donde se piden."""
    numeric: dict[str, list[str]] = {}
    dates: dict[str, list[str]] = {}

    def add(target: dict, col: Any, where: str) -> None:
        if isinstance(col, str):
            target.setdefault(col, []).append(where)

    lim = cfg.get("limpieza", {})
    if isinstance(lim, dict) and isinstance(lim.get("fechas"), dict):
        cols = lim["fechas"].get("por_columna")
        if isinstance(cols, dict):
            for col in cols:
                add(dates, col, "limpieza.fechas")
    return numeric, dates


def check_cross_temporal(c: _Checker, cfg: dict) -> None:
    """Columnas declaradas a mano con otro tipo no reciben tratamientos temporales; y una columna no se convierte dos veces."""
    variables, dataset = cfg.get("variables"), cfg.get("dataset")
    if not isinstance(variables, dict) or not isinstance(dataset, dict):
        return
    declared: dict[str, tuple[str, str]] = {}  # columna -> (rol, lugar)
    for role in ("numericas", "categoricas", "temporales", "identificadoras"):
        for col in variables.get(role) or []:
            if isinstance(col, str):
                declared[col] = (role, f"variables.{role}")
    for col in dataset.get("identificadores") or []:
        if isinstance(col, str):
            declared[col] = ("identificadoras", "dataset.identificadores")
    numeric, dates = temporal_columns_referenced(cfg)
    for col, wheres in numeric.items():
        if col in declared and declared[col][0] != "numericas":
            c.add(wheres[0], f"la columna '{col}' está en {declared[col][1]}, pero se le pide un tratamiento numérico (rezagos, ventanas o "
                             "agregación). Quítala de ahí y ponla en variables.numericas si de verdad es una cantidad.")
    for col, wheres in dates.items():
        if col in declared and declared[col][0] != "temporales":
            c.add(wheres[0], f"la columna '{col}' está en {declared[col][1]}, pero se le pide un tratamiento de fecha. "
                             "Quítala de ahí y ponla en variables.temporales si de verdad es una fecha.")
    lim = cfg.get("limpieza")
    if isinstance(lim, dict):
        conv = (lim.get("conversion_numerica") or {}).get("por_columna") if isinstance(lim.get("conversion_numerica"), dict) else None
        fechas = (lim.get("fechas") or {}).get("por_columna") if isinstance(lim.get("fechas"), dict) else None
        if isinstance(conv, dict) and isinstance(fechas, dict):
            for col in conv:
                if col in fechas:
                    c.add("limpieza.fechas.por_columna", f"la columna '{col}' también está en limpieza.conversion_numerica: "
                                                          "no puede convertirse a número y a fecha a la vez.")

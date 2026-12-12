"""Ayudas compartidas por los esquemas de los módulos numérico y categórico."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from preproc.utils.helpers import suggest

if TYPE_CHECKING:  # solo para anotaciones: evita un import circular con schema.py
    from preproc.config.schema import _Checker


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value \
        and value not in (float("inf"), float("-inf"))


def block_if_present(c: _Checker, parent: dict, key: str, path: str, allowed: tuple[str, ...]) -> dict | None:
    if key not in parent:
        return None
    return c.block(parent, key, path, allowed)


def check_future_block(c: _Checker, parent: dict, key: str, path: str) -> None:
    node = parent.get(key)
    if node is None:
        return
    if not isinstance(node, dict):
        c.add(path, "debe ser un bloque (con claves y valores).")
        return
    if "activar" in node:
        c.boolean(node, "activar", path)


def unknown_keys(c: _Checker, spec: dict, allowed: tuple[str, ...], path: str) -> None:
    for key in spec:
        if key not in allowed:
            hint = suggest(key, allowed)
            extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
            c.add(f"{path}.{key}", f"clave desconocida o que no se usa con esta opción.{extra} "
                                   f"Claves permitidas aquí: {', '.join(allowed)}.")


def columns_mapping(c: _Checker, node: dict, path: str) -> dict[str, Any]:
    cols = node.get("por_columna")
    if not isinstance(cols, dict):
        c.add(f"{path}.por_columna", "debe ser un bloque con una entrada por columna (o {} si no hay ninguna).")
        return {}
    for name in cols:
        if not isinstance(name, str) or not name.strip():
            c.add(f"{path}.por_columna", f"el nombre de columna {name!r} debe ser un texto no vacío.")
    return {k: v for k, v in cols.items() if isinstance(k, str)}

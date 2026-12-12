"""Genera la tabla "referencia de configuración" a partir de los valores por defecto y de los comentarios de ``settings.yaml``.

Así la documentación **no se puede desactualizar en silencio**: una prueba compara el archivo
``docs/14_referencia_de_configuracion.md`` con lo que produce este módulo.

Uso (desde la carpeta del proyecto)::

    python -m preproc.config.reference            # reescribe docs/14_referencia_de_configuracion.md
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from preproc.config.defaults import DEFAULTS

ROOT = Path(__file__).resolve().parents[2]
SETTINGS_PATH = ROOT / "configs" / "settings.yaml"
DOC_PATH = ROOT / "docs" / "14_referencia_de_configuracion.md"

_KEY = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*):(.*)$")
SECTION_TITLES = {
    "proyecto": "1. proyecto", "dataset": "2. dataset", "variables": "3. variables", "deteccion": "4. deteccion",
    "limpieza": "5. limpieza", "validacion": "6. validacion",
    "exportacion": "7. exportacion", "reportes": "8. reportes", "logging": "9. logging", "pruebas": "10. pruebas", "dashboard": "11. dashboard",
}


def _split_comment(text: str) -> tuple[str, str]:
    """Separa ``valor  # comentario`` respetando las comillas."""
    quote = ""
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].rstrip(), text[i + 1:].strip()
    return text.rstrip(), ""


def _is_separator(line: str) -> bool:
    body = line.strip().lstrip("#").strip()
    return bool(body) and set(body) <= set("-=")


def read_comments(path: Path = SETTINGS_PATH) -> dict[str, str]:
    """``{"dataset.csv.separador": "texto del comentario", ...}`` leído de ``settings.yaml``."""
    lines = path.read_text(encoding="utf-8").splitlines()
    stack: list[tuple[int, str]] = []
    found: dict[str, str] = {}
    above: list[str] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            above = []
            continue
        if stripped.startswith("#"):
            if _is_separator(line):
                above = []
            else:
                above.append(stripped.lstrip("#").strip())
            continue
        m = _KEY.match(line)
        if not m:
            continue
        indent, key, rest = len(m.group(1)), m.group(2), m.group(3)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, key))
        _, comment = _split_comment(rest)
        # Continuación: líneas "# ..." más indentadas justo debajo, o texto que sigue a un comentario en línea.
        below: list[str] = []
        j = idx + 1
        while j < len(lines) and lines[j].strip().startswith("#") and not _is_separator(lines[j]) \
                and len(lines[j]) - len(lines[j].lstrip()) > indent:
            below.append(lines[j].strip().lstrip("#").strip())
            j += 1
        # Si lo que sigue es una clave MÁS indentada (un hijo), esos comentarios explican al hijo, no a esta clave.
        nxt = _KEY.match(lines[j]) if j < len(lines) else None
        if nxt and len(nxt.group(1)) > indent:
            below = []
        if comment:
            parts = [comment, *below]
        else:
            parts = below or list(above)
        found[".".join(k for _, k in stack)] = " ".join(p for p in parts if p).strip()
        above = []
    return found


def leaf_paths(node: dict[str, Any], prefix: str = "") -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []
    for key, value in node.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict) and value:
            out.extend(leaf_paths(value, path + "."))
        else:
            out.append((path, value))
    return out


NO_DEFAULT = object()


def extra_paths(path: Path = SETTINGS_PATH) -> list[str]:
    """Claves que ``settings.yaml`` usa pero que no tienen valor por defecto (se escriben solo si activas ese paso)."""
    import yaml

    found: list[str] = []

    def walk(data: Any, node: Any, trail: tuple[str, ...]) -> None:
        if not isinstance(data, dict) or not isinstance(node, dict) or not node:
            return
        for key, value in data.items():
            if key not in node:
                found.append(".".join(trail + (key,)))
            else:
                walk(value, node[key], trail + (key,))

    walk(yaml.safe_load(path.read_text(encoding="utf-8")), DEFAULTS, ())
    return found


def _show(value: Any) -> str:
    if value is NO_DEFAULT:
        return "*(sin valor: lo escribes tú)*"
    if value is None:
        return "`null`"
    if isinstance(value, bool):
        return "`true`" if value else "`false`"
    if isinstance(value, str):
        return f'`"{value}"`' if value else '`""`'
    if isinstance(value, (list, dict)):
        if not value:
            return "`[]`" if isinstance(value, list) else "`{}`"
        text = str(value).replace("'", '"').replace("True", "true").replace("False", "false").replace("None", "null")
        return "`" + (text if len(text) <= 60 else text[:57] + "…") + "`"
    return f"`{value}`"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def build_reference() -> str:
    comments = read_comments()
    out = [
        "# Referencia de configuración (todas las claves de `settings.yaml`)",
        "",
        "> **Este archivo se genera solo** (`python -m preproc.config.reference`). No lo edites a mano: "
        "cambia el comentario en `configs\\settings.yaml` y vuelve a generarlo. Una prueba automática avisa si quedan distintos.",
        "",
        "**Cómo leerlo:** cada fila es una clave. Se escribe en el YAML con su ruta, por ejemplo `dataset.csv.separador` "
        "significa `dataset:` → `csv:` → `separador:`. **Por defecto** es el valor que se usa si no escribes la clave. "
        "Regla general: **todo lo que modifica datos viene apagado**. Las listas y diccionarios vacíos (`[]`, `{}`) se llenan con tus columnas.",
        "",
    ]
    items_all = leaf_paths(DEFAULTS)
    for extra in extra_paths():
        parent = extra.rsplit(".", 1)[0] + "."
        last = max((i for i, (p, _) in enumerate(items_all) if p.startswith(parent)), default=len(items_all) - 1)
        items_all.insert(last + 1, (extra, NO_DEFAULT))
    by_section: dict[str, list[tuple[str, Any]]] = {}
    for path, value in items_all:
        by_section.setdefault(path.split(".")[0], []).append((path, value))
    for section, items in by_section.items():
        out += [f"## {SECTION_TITLES.get(section, section)}", "", "| Clave | Por defecto | Qué hace |", "|---|---|---|"]
        for path, value in items:
            out.append(f"| `{path}` | {_cell(_show(value))} | {_cell(comments.get(path, ''))} |")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    DOC_PATH.write_text(build_reference(), encoding="utf-8", newline="\n")
    print(f"Escrito: {DOC_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

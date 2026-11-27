"""Funciones pequeñas de uso general."""

from __future__ import annotations

import difflib
import hashlib
from pathlib import Path
from typing import Iterable


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Huella (hash) SHA-256 de un archivo.

    Sirve para demostrar, en cada ejecución, con qué archivo exacto se trabajó
    y para comprobar que el original no fue modificado.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as handle:  # modo lectura binaria: nunca escribe
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize_path_text(text: str) -> str:
    """Convierte ``\\`` en ``/`` para que las rutas escritas en YAML funcionen igual."""
    return text.strip().replace("\\", "/")


def suggest(name: str, options: Iterable[str]) -> str | None:
    """Devuelve la opción más parecida a ``name`` (para mensajes "¿quisiste decir…?")."""
    matches = difflib.get_close_matches(str(name), [str(o) for o in options], n=1, cutoff=0.6)
    return matches[0] if matches else None


def find_duplicates(items: Iterable[str]) -> list[str]:
    """Elementos repetidos de una lista, en el orden en que aparecen."""
    seen: set[str] = set()
    repeated: list[str] = []
    for item in items:
        if item in seen and item not in repeated:
            repeated.append(item)
        seen.add(item)
    return repeated

"""Línea de comandos.

Ejemplos (desde la carpeta del proyecto, con el entorno activado):

    python -m preproc                                  # usa configs/settings.yaml
    python -m preproc --config configs/ejemplos/temporal.yaml
    python -m preproc --check-config                   # solo valida el YAML, no procesa
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from preproc import TEMPLATE_VERSION
from preproc.config.loader import PROJECT_ROOT, load_settings
from preproc.core.pipeline import run_pipeline
from preproc.utils.errors import PreprocError


def _resolve_config_arg(text: str) -> Path:
    """Busca el YAML primero desde donde estás parado y luego desde la raíz del proyecto."""
    candidate = Path(text)
    if candidate.is_absolute() or candidate.exists():
        return candidate
    alt = PROJECT_ROOT / candidate
    return alt if alt.exists() else candidate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m preproc",
        description="Plantilla de preprocesamiento de datos estructurados (numéricos, categóricos y temporales).",
    )
    parser.add_argument("-c", "--config", default="configs/settings.yaml", help="Ruta del archivo YAML (por defecto: configs/settings.yaml).")
    parser.add_argument("--check-config", action="store_true", help="Solo valida el YAML y muestra un resumen; no procesa datos.")
    parser.add_argument("--version", action="version", version=f"preproc {TEMPLATE_VERSION}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config_path = _resolve_config_arg(args.config)

    if args.check_config:
        try:
            settings = load_settings(config_path)
        except PreprocError as exc:
            print(f"ERROR de configuración:\n{exc}")
            return 1
        print("Configuración válida.")
        print(f"  Proyecto : {settings.get('proyecto.nombre')}")
        print(f"  Dataset  : {settings.get('dataset.ruta')} ({settings.get('dataset.formato')})")
        print(f"  Salida   : {settings.get('proyecto.directorio_salida')}")
        print(f"  Formatos : {', '.join(settings.get('exportacion.formatos'))}")
        return 0

    result = run_pipeline(config_path)
    if result.status == "OK":
        print(f"\nListo. Resultados en: {result.run_dir}")
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())

"""Abre el dashboard:  ``python -m preproc.dashboard``  (ver ``--help``)."""

from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

from preproc import TEMPLATE_VERSION
from preproc.config.loader import PROJECT_ROOT, load_settings
from preproc.dashboard.data import discover_runs, load_run
from preproc.utils.errors import PreprocError

REQUIRED = (("streamlit", "streamlit"), ("plotly", "plotly"))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m preproc.dashboard", description="Dashboard interactivo para explorar las ejecuciones de la plantilla de preprocesamiento.")
    p.add_argument("-c", "--config", default="configs/settings.yaml", help="settings.yaml del que se toma la carpeta de salidas y el puerto (por defecto: configs/settings.yaml).")
    p.add_argument("--salidas", help="Carpeta que contiene las ejecuciones (si no, se usa proyecto.directorio_salida).")
    p.add_argument("--ejecucion", help="Nombre de la ejecución a abrir primero (por defecto, la más reciente).")
    p.add_argument("--puerto", type=int, help="Puerto local (por defecto: dashboard.puerto, normalmente 8501).")
    p.add_argument("--sin-navegador", action="store_true", help="No abrir el navegador automáticamente.")
    p.add_argument("--check", action="store_true", help="Solo comprueba que todo está listo (paquetes, carpeta y lectura de la última ejecución); no abre nada.")
    p.add_argument("--version", action="version", version=f"preproc.dashboard {TEMPLATE_VERSION}")
    return p


def _config_path(text: str) -> Path:
    candidate = Path(text)
    if candidate.is_absolute() or candidate.exists():
        return candidate
    alt = PROJECT_ROOT / candidate
    return alt if alt.exists() else candidate


def resolve(args: argparse.Namespace) -> tuple[Path, int]:
    """(carpeta de salidas, puerto) a partir de los argumentos y del settings.yaml (si existe y es válido)."""
    root: Path | None = Path(args.salidas).resolve() if args.salidas else None
    port = args.puerto
    cfg = _config_path(args.config)
    if cfg.exists():
        try:
            settings = load_settings(cfg)
            if root is None:
                root = settings.resolve_path(settings.get("proyecto.directorio_salida"))
            if port is None:
                port = int(settings.get("dashboard.puerto", 8501))
        except PreprocError as exc:
            print(f"AVISO: no se pudo leer {cfg} ({str(exc).splitlines()[0]}). Se usan los valores por defecto.")
    return (root or (PROJECT_ROOT / "salidas")).resolve(), int(port or 8501)


def missing_packages() -> list[str]:
    return [pkg for mod, pkg in REQUIRED if importlib.util.find_spec(mod) is None]


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    missing = missing_packages()
    if missing:
        print("Faltan paquetes para el dashboard: " + ", ".join(missing))
        print("Instálalos con el entorno activado:\n    python -m pip install -r requirements-dashboard.txt")
        return 1
    root, port = resolve(args)
    runs = discover_runs(root)
    if args.check:
        print(f"Carpeta de salidas : {root}")
        print(f"Ejecuciones        : {len(runs)}")
        if not runs:
            print("No hay ejecuciones todavía. Ejecuta primero:  python -m preproc")
            return 1
        run = load_run(runs[0])
        print(f"Última ejecución   : {run.name} ({run.project}, estado {run.status})")
        print(f"Datasets leídos    : " + ", ".join(w for w in ("antes", "despues", "marcas") if run.has_frame(w)) or "ninguno")
        print(f"Puntaje de calidad : {run.quality()['antes']['total']} → {run.quality()['despues']['total']}")
        print("Todo listo. Abre el dashboard con:  python -m preproc.dashboard")
        return 0
    if args.ejecucion and not (root / args.ejecucion).is_dir():
        print(f"No existe la ejecución '{args.ejecucion}' en {root}.")
        return 1
    env = {**os.environ, "PREPROC_DASH_SALIDAS": str(root), "PREPROC_DASH_EJECUCION": args.ejecucion or ""}
    app = Path(__file__).with_name("app.py")
    cmd = [sys.executable, "-m", "streamlit", "run", str(app), "--server.port", str(port), "--server.address", "localhost", "--browser.gatherUsageStats", "false",
           "--server.headless", "true" if args.sin_navegador else "false", "--theme.light.primaryColor", "#2a78d6", "--theme.dark.primaryColor", "#3987e5"]
    print(f"Abriendo el dashboard en http://localhost:{port}  (para cerrarlo: Ctrl+C en esta ventana)")
    try:
        return subprocess.call(cmd, env=env)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

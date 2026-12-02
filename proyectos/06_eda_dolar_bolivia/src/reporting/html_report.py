"""Generación del reporte HTML autocontenido (un solo archivo, con figuras incrustadas)."""

from __future__ import annotations

import html
import logging
import re
from pathlib import Path
from typing import Any, Mapping

from src.reporting.markdown_report import ReportSection, format_table
from src.utils.file_utils import ensure_directory
from src.visualization.report_plots import image_to_data_uri

logger = logging.getLogger(__name__)

_CSS = """
:root {
  color-scheme: light;
  --bg: #e9edf2; --card: #f8f9fb; --text: #222b36; --muted: #5d6877; --heading: #1f3a5f;
  --accent: #4C72B0; --border: #cfd6df; --th-bg: #4C72B0; --th-text: #ffffff;
  --row-alt: #eef1f5; --code-bg: #e3e8ef; --shadow: rgba(20, 30, 50, .10);
  --sev-high: #b91c1c; --sev-medium: #b45309; --sev-low: #1d4ed8; --sev-info: #4b5563;
  --fig-filter: none;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #14171c; --card: #1c2128; --text: #d5dbe4; --muted: #98a3b1; --heading: #9ec1f0;
  --accent: #6f9ddc; --border: #323a46; --th-bg: #2b3a52; --th-text: #e4ebf5;
  --row-alt: #232932; --code-bg: #2a313b; --shadow: rgba(0, 0, 0, .35);
  --sev-high: #ff9a8f; --sev-medium: #f3bd7a; --sev-low: #92b8f5; --sev-info: #aab4c0;
  /* Invierte el blanco de las figuras a gris oscuro y recupera los tonos con hue-rotate. */
  --fig-filter: invert(.9) hue-rotate(180deg);
}
* { box-sizing: border-box; }
body { font-family: -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: var(--text);
       max-width: 1100px; margin: 0 auto; padding: 24px; line-height: 1.55; background: var(--bg); }
h1 { border-bottom: 3px solid var(--accent); padding-bottom: 8px; color: var(--heading); }
h2 { margin-top: 32px; color: var(--heading); border-bottom: 1px solid var(--border); padding-bottom: 4px; }
h3 { margin: 28px 0 4px; color: var(--heading); font-size: 17px; }
section { background: var(--card); padding: 8px 24px 20px; margin-top: 24px; border-radius: 8px;
          box-shadow: 0 1px 3px var(--shadow); }
.meta { background: var(--card); padding: 12px 24px; border-radius: 8px; box-shadow: 0 1px 3px var(--shadow); }
nav ol { columns: 2; }
a { color: var(--accent); }
.table-wrap { overflow-x: auto; margin: 8px 0 16px; }
table.data { border-collapse: collapse; font-size: 13px; width: auto; }
table.data th { background: var(--th-bg); color: var(--th-text); padding: 6px 10px; text-align: left; white-space: nowrap; }
table.data td { padding: 5px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }
table.data tr:nth-child(even) td { background: var(--row-alt); }
figure { margin: 16px 0; text-align: center; }
figure img { max-width: 100%; height: auto; border: 1px solid var(--border); border-radius: 6px;
             filter: var(--fig-filter); }
figcaption { font-size: 13px; color: var(--muted); margin-top: 4px; }
code { background: var(--code-bg); padding: 1px 5px; border-radius: 3px; }
.sev-high { color: var(--sev-high); } .sev-medium { color: var(--sev-medium); }
.sev-low { color: var(--sev-low); } .sev-info { color: var(--sev-info); }
.note { color: var(--muted); font-size: 13px; }
#theme-toggle { position: fixed; top: 14px; right: 14px; z-index: 10; cursor: pointer; font-size: 13px;
                padding: 7px 12px; border-radius: 20px; border: 1px solid var(--border);
                background: var(--card); color: var(--text); box-shadow: 0 1px 4px var(--shadow); }
#theme-toggle:hover { border-color: var(--accent); }
@media print { #theme-toggle { display: none; } }
"""

#: Script del selector de tema: automático (según el sistema), claro u oscuro. Recuerda la elección.
_THEME_SCRIPT = """
(function () {
  var root = document.documentElement;
  var modes = ['auto', 'light', 'dark'];
  var labels = {auto: '\u25D0 Tema: autom\u00E1tico', light: '\u2600 Tema: claro', dark: '\u263E Tema: oscuro'};
  var mode = '__DEFAULT_THEME__';
  try { var saved = localStorage.getItem('eda-theme'); if (saved && modes.indexOf(saved) > -1) mode = saved; } catch (e) {}
  var media = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var button = document.getElementById('theme-toggle');
  function apply() {
    var effective = mode === 'auto' ? (media && media.matches ? 'dark' : 'light') : mode;
    root.setAttribute('data-theme', effective);
    button.textContent = labels[mode];
  }
  button.addEventListener('click', function () {
    mode = modes[(modes.indexOf(mode) + 1) % modes.length];
    try { localStorage.setItem('eda-theme', mode); } catch (e) {}
    apply();
  });
  if (media && media.addEventListener) media.addEventListener('change', apply);
  apply();
})();
"""


def _inline(text: str) -> str:
    """Escapa HTML y convierte ``**negrita**``, ``_cursiva_`` (párrafo completo) y `` `código` ``."""
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)
    if escaped.startswith("_") and escaped.endswith("_") and len(escaped) > 2:
        escaped = f"<em>{escaped[1:-1]}</em>"
    return escaped


def _severity_class(item: str) -> str:
    for label, css in (("[ALTA]", "high"), ("[MEDIA]", "medium"), ("[BAJA]", "low"), ("[INFO]", "info")):
        if label in item[:14]:
            return f"sev-{css}"
    return ""


def _table_html(block_table: Any, max_rows: int | None) -> str:
    table, omitted = format_table(block_table, max_rows)
    markup = table.to_html(index=False, classes="data", border=0, escape=True, na_rep="NaN")
    note = f'<p class="note">Se omitieron {omitted} fila(s); consulta la tabla CSV para ver todas.</p>' if omitted else ""
    return f'<div class="table-wrap">{markup}</div>{note}'


VALID_THEMES: tuple[str, ...] = ("auto", "light", "dark")


def build_html_report(
    sections: list[ReportSection],
    meta: Mapping[str, Any],
    max_table_rows: int | None = 50,
    theme: str = "auto",
) -> str:
    """Renderiza el reporte como un documento HTML autocontenido.

    Args:
        sections: Secciones del reporte (``build_report_sections``).
        meta: Metadatos (título, fecha, ruta del dataset...).
        max_table_rows: Filas máximas por tabla.
        theme: Tema inicial: ``auto`` (sigue al sistema), ``light`` u ``dark``. El botón de la
            esquina superior derecha permite cambiarlo y el navegador recuerda la elección.
    """
    if theme not in VALID_THEMES:
        raise ValueError(f"Tema '{theme}' no válido. Temas disponibles: {list(VALID_THEMES)}.")
    title = html.escape(str(meta.get("title", "Reporte EDA")))
    parts: list[str] = [
        "<!DOCTYPE html>", '<html lang="es">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="color-scheme" content="light dark">',
        f"<title>{title}</title>", f"<style>{_CSS}</style>", "</head>", "<body>",
        '<button id="theme-toggle" type="button" title="Cambiar entre tema claro, oscuro y automático"></button>',
        f"<h1>{title}</h1>",
        '<div class="meta"><ul>',
        f"<li><strong>Fecha y hora de ejecución:</strong> {html.escape(str(meta.get('generated_at', '')))}</li>",
        f"<li><strong>Dataset analizado:</strong> <code>{html.escape(str(meta.get('dataset_path', '')))}</code></li>",
        f"<li><strong>Formato del archivo:</strong> {html.escape(str(meta.get('file_format', '')))}</li>",
        f"<li><strong>Filas × columnas:</strong> {meta.get('n_rows', 0):,} × {meta.get('n_cols', 0)}</li>",
        f"<li><strong>Configuración:</strong> <code>{html.escape(str(meta.get('config_path', '')))}</code></li>",
    ]
    if meta.get("profiling_path"):
        parts.append(
            f"<li><strong>Reporte ydata-profiling:</strong> <code>{html.escape(str(meta['profiling_path']))}</code></li>"
        )
    parts += ["</ul></div>", "<nav><h2>Contenido</h2><ol>"]
    parts += [f'<li><a href="#sec-{i}">{html.escape(s.title)}</a></li>' for i, s in enumerate(sections, start=1)]
    parts.append("</ol></nav>")

    for number, section in enumerate(sections, start=1):
        parts.append(f'<section id="sec-{number}"><h2>{number}. {html.escape(section.title)}</h2>')
        for block in section.blocks:
            if block.kind == "paragraph":
                parts.append(f"<p>{_inline(block.text)}</p>")
            elif block.kind == "subheading":
                parts.append(f"<h3>{html.escape(block.text)}</h3>")
            elif block.kind == "bullets":
                items = "".join(
                    f'<li class="{_severity_class(item)}">{_inline(item)}</li>' for item in block.items
                )
                parts.append(f"<ul>{items}</ul>")
            elif block.kind == "table" and block.table is not None:
                if block.caption:
                    parts.append(f"<p><strong>{html.escape(block.caption)}</strong></p>")
                parts.append(_table_html(block.table, max_table_rows))
            elif block.kind == "figure" and block.path is not None:
                parts.append(
                    f'<figure><img src="{image_to_data_uri(block.path)}" alt="{html.escape(block.caption)}">'
                    f"<figcaption>{html.escape(block.caption)}</figcaption></figure>"
                )
        parts.append("</section>")
    parts += [f"<script>{_THEME_SCRIPT.replace('__DEFAULT_THEME__', theme)}</script>", "</body>", "</html>"]
    return "\n".join(parts)


def write_html_report(
    sections: list[ReportSection],
    meta: Mapping[str, Any],
    output_path: Path,
    max_table_rows: int | None = 50,
    theme: str = "auto",
) -> Path:
    """Genera y guarda el reporte HTML (UTF-8)."""
    output_path = Path(output_path)
    ensure_directory(output_path.parent)
    output_path.write_text(build_html_report(sections, meta, max_table_rows, theme), encoding="utf-8")
    logger.info("Reporte HTML generado: %s", output_path)
    return output_path

"""Un documento sencillo (títulos, párrafos, listas, tablas e imágenes) que se escribe como Markdown o como HTML.

Así el reporte final se arma UNA vez y sale en los dos formatos con el mismo contenido.
El HTML es de un solo archivo: las imágenes van incrustadas, de modo que se abre con doble clic y se puede enviar por correo.
"""

from __future__ import annotations

import base64
import html
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from preproc.profiling.report_io import _cell, df_to_markdown


@dataclass
class Block:
    kind: str                       # "h", "p", "list", "table", "image"
    text: str = ""
    level: int = 2
    items: list[str] = field(default_factory=list)
    table: pd.DataFrame | None = None
    max_rows: int | None = None
    src: str = ""                   # imagen: ruta relativa al documento


@dataclass
class Document:
    title: str
    blocks: list[Block] = field(default_factory=list)

    def heading(self, text: str, level: int = 2) -> None:
        self.blocks.append(Block("h", text, level=level))

    def para(self, text: str) -> None:
        self.blocks.append(Block("p", text))

    def bullets(self, items: list[str]) -> None:
        if items:
            self.blocks.append(Block("list", items=list(items)))

    def table(self, df: pd.DataFrame, max_rows: int | None = None) -> None:
        self.blocks.append(Block("table", table=df, max_rows=max_rows))

    def image(self, src: str, alt: str) -> None:
        self.blocks.append(Block("image", text=alt, src=src))


def to_markdown(doc: Document) -> str:
    out = [f"# {doc.title}", ""]
    for b in doc.blocks:
        if b.kind == "h":
            out += [f"{'#' * b.level} {b.text}", ""]
        elif b.kind == "p":
            out += [b.text, ""]
        elif b.kind == "list":
            out += [f"- {item}" for item in b.items] + [""]
        elif b.kind == "table":
            out += [df_to_markdown(b.table, b.max_rows), ""]
        elif b.kind == "image":
            out += [f"![{b.text}]({b.src})", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------------------------------------------------
_CSS = """
body{font-family:Segoe UI,Arial,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#0b0b0b;background:#fcfcfb;line-height:1.5}
h1{font-size:1.6rem}h2{font-size:1.25rem;margin-top:2rem;border-bottom:1px solid #e4e3df;padding-bottom:.2rem}h3{font-size:1.05rem}
table{border-collapse:collapse;margin:.6rem 0;font-size:.85rem}th,td{border:1px solid #e4e3df;padding:.25rem .55rem;text-align:left}
th{background:#f0efeb}tr:nth-child(even) td{background:#f7f7f5}
.wrap{overflow-x:auto}img{max-width:100%;height:auto;margin:.4rem 0;border:1px solid #e4e3df}code{background:#f0efeb;padding:0 .25rem;border-radius:3px}
"""


def _inline(text: str) -> str:
    """Escapa el texto y convierte **negrita** y `código` (lo único de Markdown que usan los textos)."""
    safe = html.escape(text, quote=False)
    safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", safe)


def _html_table(df: pd.DataFrame, max_rows: int | None) -> str:
    if df is None or df.empty:
        return "<p><em>(sin datos)</em></p>"
    shown = df if max_rows is None else df.head(max_rows)
    head = "".join(f"<th>{html.escape(_cell(c), quote=False)}</th>" for c in shown.columns)
    rows = "".join("<tr>" + "".join(f"<td>{html.escape(_cell(v).replace(chr(92) + '|', '|'), quote=False)}</td>" for v in row) + "</tr>"
                   for row in shown.itertuples(index=False))
    note = ""
    if max_rows is not None and len(df) > max_rows:
        note = f"<p><em>(se muestran {max_rows} de {len(df)} filas; el resto está en el CSV)</em></p>"
    return f'<div class="wrap"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>{note}'


def _embed(path: Path) -> str | None:
    try:
        return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError:
        return None


def to_html(doc: Document, base_dir: Path) -> str:
    """HTML autocontenido. ``base_dir`` es la carpeta a la que son relativas las rutas de las imágenes."""
    out = [f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(doc.title)}</title>'
           f"<style>{_CSS}</style></head><body>", f"<h1>{_inline(doc.title)}</h1>"]
    for b in doc.blocks:
        if b.kind == "h":
            out.append(f"<h{b.level}>{_inline(b.text)}</h{b.level}>")
        elif b.kind == "p":
            out.append(f"<p>{_inline(b.text)}</p>")
        elif b.kind == "list":
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in b.items) + "</ul>")
        elif b.kind == "table":
            out.append(_html_table(b.table, b.max_rows))
        elif b.kind == "image":
            data = _embed(base_dir / b.src)
            out.append(f'<img alt="{html.escape(b.text)}" src="{data}">' if data else f"<p><em>(imagen no disponible: {html.escape(b.src)})</em></p>")
    out.append("</body></html>")
    return "\n".join(out)

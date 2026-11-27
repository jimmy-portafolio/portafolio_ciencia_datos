"""Informes por módulo: tablas en CSV y un resumen en Markdown.

Cada módulo (numérico, categórico) va agregando "secciones" (una tabla con título y nota) y al final
del pipeline se escribe un informe por módulo:

- ``<grupo>_*.csv``: una tabla por paso.
- ``informe_<grupo>.md``: todas las tablas en un solo documento legible.

Privacidad: los registros (logs) nunca llevan valores de filas. Los reportes sí pueden mostrar valores
(``numerico_atipicos_detectados.csv``) o nombres de categorías (``categorico_*``), porque hace falta
para revisarlos. Si tu dataset es sensible, apaga ``exportacion.generar.reporte_numerico`` /
``reporte_categorico`` o no compartas esos archivos.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

from preproc import TEMPLATE_VERSION
from preproc.core.context import PipelineContext
from preproc.profiling.report_io import df_to_markdown, write_report_csv, write_text

logger = logging.getLogger(__name__)

MD_MAX_ROWS = 30

LEAKAGE_NOTE = {
    "numerico": (
        "**Aviso sobre fuga de datos (*data leakage*)**: las medias, medianas y límites de atípicos de este informe "
        "se calcularon con **todas** las filas. Si más adelante vas a separar entrenamiento y "
        "prueba, hazlo **antes** de calcular estos valores y calcúlalos solo con entrenamiento; de lo contrario, "
        "información de la prueba se filtra al entrenamiento. Esta plantilla no entrena modelos."
    ),
    "categorico": (
        "**Aviso sobre fuga de datos (*data leakage*)**: la frecuencia de cada categoría (para agrupar raras) "
        "y la moda usada para rellenar nulos se calcularon con **todas** las filas. Si más adelante vas a separar entrenamiento y prueba, hazlo **antes** y "
        "calcula estos valores solo con entrenamiento (una categoría que solo existe en la prueba no debería "
        "influir). Esta plantilla no entrena modelos."
    ),
    "temporal": (
        "**Aviso sobre fuga de datos (*data leakage*)**: los rangos y periodos de este informe se calcularon con **todas** las filas. "
        "Si vas a separar entrenamiento y prueba con series de tiempo, separa **por fecha** (entrenamiento antes, prueba después), "
        "nunca al azar. Esta plantilla no entrena modelos."
    ),
    "validacion": (
        "**Cómo leer este informe**: la validación solo **observa** (no corrige nada). **ERROR** detiene el proceso, **WARNING** deja una "
        "advertencia y **REVIEW** separa filas para que una persona las revise (no se borran). Este informe cuenta filas y reglas; "
        "los valores de tus datos solo aparecen si pusiste `validacion.incluir_valores_en_reporte: true`."
    ),
}
TITLES = {
    "numerico": ("numerico", "Informe del módulo numérico", "las columnas numéricas", "reporte_numerico"),
    "categorico": ("categorico", "Informe del módulo categórico y de calidad", "las columnas categóricas y la calidad de las filas",
                   "reporte_categorico"),
    "temporal": ("temporal", "Informe del módulo temporal", "las columnas de fecha y las variables derivadas del tiempo",
                 "reporte_temporal"),
    "validacion": ("validacion", "Informe de validación de calidad", "las reglas de calidad de los datos (Pandera)",
                   "resultados_validacion"),
}


@dataclass
class Section:
    group: str
    key: str
    title: str
    table: pd.DataFrame
    note: str = ""
    md_rows: int = MD_MAX_ROWS


def add_section(ctx: PipelineContext, group: str, key: str, title: str, table: pd.DataFrame,
                note: str = "", md_rows: int = MD_MAX_ROWS) -> None:
    ctx.report_sections.append(Section(group, key, title, table, note, md_rows))


def write_group_report(ctx: PipelineContext, group: str) -> None:
    """Escribe las tablas y el informe de un grupo si hubo pasos y el reporte está activado."""
    sections = [s for s in ctx.report_sections if s.group == group]
    _, title, about, switch = TITLES[group]
    if not sections or not ctx.settings.get(f"exportacion.generar.{switch}"):
        return
    lines = [
        f"# {title} — {ctx.settings.get('proyecto.nombre')}",
        "",
        f"Ejecución `{ctx.run.run_id}` · plantilla v{TEMPLATE_VERSION}",
        "",
        f"Este informe resume lo que se hizo con {about}. El dataset original **no se modificó**: "
        "el resultado está en `dataset_limpio`.",
        "",
        LEAKAGE_NOTE[group],
        "",
    ]
    for i, sec in enumerate(sections, start=1):
        lines += [f"## {i}. {sec.title}", ""]
        if sec.note:
            lines += [sec.note, ""]
        if sec.table.empty:
            lines += ["_No hubo filas que reportar en este paso._", ""]
            continue
        path = write_report_csv(sec.table, ctx.run.reports_dir / f"{sec.key}.csv", ctx.settings)
        ctx.outputs.append({"tipo": switch, "archivo": path.name})
        lines += [df_to_markdown(sec.table, sec.md_rows), ""]
        if len(sec.table) > sec.md_rows:
            lines += [f"La tabla completa está en `{path.name}`.", ""]
    md = write_text("\n".join(lines), ctx.run.reports_dir / f"informe_{group}.md")
    ctx.outputs.append({"tipo": switch, "archivo": md.name})
    logger.info("Informe %s escrito: %s (%d tabla(s))", group, md.name, len(sections))


def write_all_reports(ctx: PipelineContext) -> None:
    for group in TITLES:
        write_group_report(ctx, group)

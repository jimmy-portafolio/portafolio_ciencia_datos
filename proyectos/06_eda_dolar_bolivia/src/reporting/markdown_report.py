"""Modelo del reporte EDA y generación del reporte Markdown.

Este módulo contiene:

* los hallazgos automáticos y las recomendaciones (``generate_findings`` y
  ``generate_recommendations``),
* un modelo de reporte independiente del formato (``ReportSection`` / ``ReportBlock``) que
  construye ``build_report_sections``,
* el renderizador Markdown. El renderizador HTML (``html_report.py``) reutiliza el mismo modelo.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import pandas as pd

from src.analysis.datetime_analysis import FIGURE_LABELS as DATETIME_FIGURE_LABELS
from src.analysis.numeric_analysis import FIGURE_KINDS
from src.utils.file_utils import ensure_directory
from src.visualization.report_plots import relative_figure_path

logger = logging.getLogger(__name__)

SEVERITY_ORDER: dict[str, int] = {"high": 0, "medium": 1, "low": 2, "info": 3}
SEVERITY_LABELS: dict[str, str] = {"high": "ALTA", "medium": "MEDIA", "low": "BAJA", "info": "INFO"}


# --------------------------------------------------------------------------- modelo
@dataclass
class Finding:
    """Hallazgo automático del EDA."""

    severity: str  # high | medium | low | info
    category: str
    message: str
    column: str | None = None


@dataclass
class ReportBlock:
    """Bloque de contenido: párrafo, lista, tabla o figura."""

    kind: str  # paragraph | bullets | table | figure | subheading
    text: str = ""
    items: list[str] = field(default_factory=list)
    table: pd.DataFrame | None = None
    path: Path | None = None
    caption: str = ""


@dataclass
class ReportSection:
    """Sección numerada del reporte."""

    title: str
    blocks: list[ReportBlock] = field(default_factory=list)


def _paragraph(text: str) -> ReportBlock:
    return ReportBlock("paragraph", text=text)


def _subheading(text: str) -> ReportBlock:
    return ReportBlock("subheading", text=text)


def _bullets(items: list[str]) -> ReportBlock:
    return ReportBlock("bullets", items=items)


def _table(df: pd.DataFrame, caption: str = "") -> ReportBlock:
    return ReportBlock("table", table=df, caption=caption)


def _figure(path: Path, caption: str) -> ReportBlock:
    return ReportBlock("figure", path=path, caption=caption)


# --------------------------------------------------------------------------- formato de tablas
NULL_TEXT = "NaN"  # cómo se muestra un valor nulo en las tablas de los reportes


def format_value(value: Any, decimals: int = 2) -> str:
    """Convierte un valor de celda a texto legible (nulos como ``NaN``, fechas sin hora si es 00:00).

    Los nulos se muestran explícitamente: una celda en blanco confunde (parece un error del reporte).
    """
    if value is None or (not isinstance(value, (list, tuple, dict)) and pd.isna(value)):
        return NULL_TEXT
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d") if value == value.normalize() else value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{decimals}f}"
    return str(value)


def format_table(df: pd.DataFrame, max_rows: int | None = None, decimals: int = 2) -> tuple[pd.DataFrame, int]:
    """Devuelve la tabla como texto (recortada a ``max_rows``) y cuántas filas se omitieron."""
    omitted = max(0, len(df) - max_rows) if max_rows else 0
    shown = df.head(max_rows) if max_rows else df
    formatted = shown.apply(lambda col: col.map(lambda v: format_value(v, decimals)))
    return formatted, omitted


def dataframe_to_markdown(df: pd.DataFrame, max_rows: int | None = None, decimals: int = 2) -> str:
    """Tabla en formato Markdown (sin depender de ``tabulate``)."""
    if df.empty and len(df.columns) == 0:
        return "_Sin datos._"
    table, omitted = format_table(df, max_rows, decimals)

    def clean(text: object) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ")

    header = "| " + " | ".join(clean(c) for c in table.columns) + " |"
    divider = "| " + " | ".join("---" for _ in table.columns) + " |"
    body = ["| " + " | ".join(clean(v) for v in row) + " |" for row in table.itertuples(index=False)]
    lines = [header, divider, *body]
    if omitted:
        lines.append(f"\n_Se omitieron {omitted} fila(s); consulta la tabla CSV para ver todas._")
    return "\n".join(lines)


# --------------------------------------------------------------------------- hallazgos
def _section_failed(results: Mapping[str, Any], key: str) -> bool:
    return results.get(key) is None


def generate_findings(results: Mapping[str, Any], cfg: Mapping[str, Any]) -> list[Finding]:
    """Genera los hallazgos automáticos a partir de los resultados y los umbrales del YAML.

    Los umbrales provienen de ``analysis.findings`` (nulos, duplicados, outliers, asimetría) y
    ``analysis.categorical.high_cardinality_threshold``.
    """
    analysis_cfg = cfg.get("analysis", {})
    thresholds = analysis_cfg.get("findings", {})
    missing_warn = float(thresholds.get("missing_warning_percentage", 5))
    missing_critical = float(thresholds.get("missing_critical_percentage", 30))
    duplicate_warn = float(thresholds.get("duplicate_warning_percentage", 1))
    outlier_warn = float(thresholds.get("outlier_warning_percentage", 0))
    skew_warn = float(thresholds.get("skewness_warning", 1.0))
    high_cardinality = int(analysis_cfg.get("categorical", {}).get("high_cardinality_threshold", 50))

    findings: list[Finding] = []

    for name, message in (results.get("errors") or {}).items():
        findings.append(Finding("high", "execution", f"El análisis '{name}' no pudo completarse: {message}"))

    validation = results.get("validation") or {}
    if validation.get("enabled") is False:
        findings.append(Finding(
            "info", "validation",
            "La validación del dataset está desactivada (validation.enabled = false); "
            "no se comprobaron columnas obligatorias, tipos, rangos ni categorías permitidas.",
        ))

    overview = results.get("overview")
    if overview:
        n_rows = overview["n_rows"]
        for row in overview["unique_counts"].itertuples(index=False):
            if row.unique == 1 and n_rows > 1:
                findings.append(Finding(
                    "medium", "constant",
                    f"La columna {row.column} es constante (un único valor) y no aporta información.",
                    row.column,
                ))
        for column in overview["column_types"].get("text", []):
            unique = int(overview["unique_counts"].set_index("column").loc[column, "unique"])
            findings.append(Finding(
                "info", "cardinality",
                f"La columna {column} tiene {unique} valores únicos en {n_rows} filas: probablemente es "
                "un identificador o texto libre y no sirve directamente como variable categórica.",
                column,
            ))

    missing = results.get("missing")
    if missing:
        for row in missing["summary"].itertuples(index=False):
            if row.missing_pct > missing_warn:
                severity = "high" if row.missing_pct >= missing_critical else "medium"
                findings.append(Finding(
                    severity, "missing",
                    f"La columna {row.column} tiene un {row.missing_pct:.1f}% de valores nulos y "
                    "requiere tratamiento antes del modelado.",
                    row.column,
                ))

    duplicates = results.get("duplicates")
    if duplicates:
        full = duplicates["full_row"]
        if full["duplicate_pct"] > duplicate_warn:
            findings.append(Finding(
                "medium", "duplicates",
                f"El dataset tiene {full['duplicate_rows']} filas duplicadas "
                f"({full['duplicate_pct']:.1f}%) considerando todas las columnas.",
            ))
        for item in duplicates["by_key"]:
            if item["duplicate_pct"] > duplicate_warn:
                findings.append(Finding(
                    "medium", "duplicates",
                    f"El dataset tiene {item['duplicate_pct']:.1f}% de duplicados "
                    f"según la llave {item['label']} ({item['duplicate_rows']} filas).",
                ))

    numeric = results.get("numeric")
    if numeric and not numeric["summary"].empty:
        for row in numeric["summary"].itertuples(index=False):
            if pd.notna(row.skewness) and abs(row.skewness) > skew_warn:
                findings.append(Finding(
                    "low", "skewness",
                    f"La columna {row.column} presenta asimetría alta (skewness = {row.skewness:.2f}); "
                    "considera una transformación antes del modelado.",
                    row.column,
                ))

    outliers = results.get("outliers")
    if outliers and not outliers["summary"].empty:
        for row in outliers["summary"].itertuples(index=False):
            if row.outlier_count > 0 and row.outlier_pct > outlier_warn:
                findings.append(Finding(
                    "low", "outliers",
                    f"La columna {row.column} presenta outliers según el método "
                    f"{outliers['method_label']} ({row.outlier_count} valores, {row.outlier_pct:.1f}%).",
                    row.column,
                ))

    correlation = results.get("correlation")
    if correlation and not correlation["high_pairs"].empty:
        for row in correlation["high_pairs"].itertuples(index=False):
            findings.append(Finding(
                "medium", "correlation",
                f"Las columnas {row.column_a} y {row.column_b} tienen correlación alta de "
                f"{row.correlation:.2f}.",
                row.column_a,
            ))

    categorical = results.get("categorical")
    if categorical and not categorical["stats"].empty:
        for row in categorical["stats"].itertuples(index=False):
            if row.n_unique >= high_cardinality:
                findings.append(Finding(
                    "medium", "cardinality",
                    f"La columna {row.column} tiene {row.n_unique} categorías únicas y puede requerir "
                    "agrupación o codificación especial.",
                    row.column,
                ))
            if row.rare_categories > 0:
                findings.append(Finding(
                    "low", "rare",
                    f"La columna {row.column} tiene {row.rare_categories} categoría(s) rara(s) "
                    f"(frecuencia < {categorical['rare_threshold'] * 100:.1f}%) que suman "
                    f"{row.rare_rows_pct:.1f}% de los registros; considera agruparlas.",
                    row.column,
                ))

    datetime_res = results.get("datetime")
    if datetime_res and not datetime_res["invalid"].empty:
        for row in datetime_res["invalid"].itertuples(index=False):
            if row.invalid_count > 0:
                findings.append(Finding(
                    "medium", "dates",
                    f"La columna {row.column} tiene {row.invalid_count} fechas inválidas o no "
                    f"interpretables ({row.invalid_pct:.1f}% de los valores no nulos).",
                    row.column,
                ))

    conversion = results.get("numeric_conversion")
    if conversion is not None and not conversion.empty:
        for row in conversion.itertuples(index=False):
            if row.invalid_count > 0:
                findings.append(Finding(
                    "medium", "numeric_conversion",
                    f"La columna {row.column} tiene {row.invalid_count} valores no numéricos "
                    f"({row.invalid_pct:.1f}% de los valores no nulos): {row.invalid_examples}.",
                    row.column,
                ))

    findings.sort(key=lambda f: SEVERITY_ORDER[f.severity])
    if not findings:
        findings.append(Finding(
            "info", "none", "No se detectaron problemas relevantes con los umbrales configurados."
        ))
    return findings


def generate_recommendations(findings: list[Finding]) -> list[str]:
    """Recomendaciones preliminares para la fase de Preparación de Datos (CRISP-DM)."""
    categories = {f.category for f in findings}
    recommendations: list[str] = []
    if "missing" in categories:
        recommendations.append(
            "**Valores nulos:** decide por columna entre imputación (media/mediana/moda o modelo), "
            "indicador de nulo o eliminación. Evalúa descartar las columnas con nulos críticos y "
            "ajusta la imputación solo con datos de entrenamiento para evitar fuga de información."
        )
    if "duplicates" in categories:
        recommendations.append(
            "**Duplicados:** confirma con el área de negocio si las filas repetidas son errores de "
            "carga o registros legítimos, y define la llave de negocio antes de deduplicar."
        )
    if "outliers" in categories:
        recommendations.append(
            "**Outliers:** investiga si son errores de captura o casos reales. Según el caso, "
            "corrígelos, límitalos (winsorización), transforma la variable o usa modelos robustos."
        )
    if "skewness" in categories:
        recommendations.append(
            "**Asimetría:** evalúa transformaciones (logaritmo, raíz, Box-Cox/Yeo-Johnson) en las "
            "variables muy sesgadas si el modelo asume distribuciones simétricas."
        )
    if "correlation" in categories:
        recommendations.append(
            "**Correlaciones altas:** hay riesgo de multicolinealidad. Considera eliminar una de las "
            "variables de cada par, combinarlas, aplicar PCA o usar regularización."
        )
    if "cardinality" in categories or "rare" in categories:
        recommendations.append(
            "**Categorías:** agrupa categorías raras en 'Otros' y usa codificación adecuada para "
            "alta cardinalidad (frecuencia, target encoding con validación cruzada o hashing)."
        )
    if "constant" in categories:
        recommendations.append(
            "**Columnas constantes:** elimínalas del conjunto de modelado, no aportan información."
        )
    if "dates" in categories:
        recommendations.append(
            "**Fechas:** corrige o estandariza los formatos inválidos en origen y deriva variables "
            "temporales (año, mes, día de la semana, antigüedad) para el modelado."
        )
    if "validation" in categories:
        recommendations.append(
            "**Validación:** reactiva validation.enabled y define reglas (tipos, rangos, categorías) "
            "para detectar problemas de calidad de forma automática."
        )
    if "execution" in categories:
        recommendations.append(
            "**Errores de ejecución:** revisa el log de ejecución y corrige la causa para completar "
            "los análisis que fallaron."
        )
    recommendations.append(
        "**Preparación general:** codifica las variables categóricas (one-hot u ordinal) y escala las "
        "numéricas según el algoritmo elegido; define la variable objetivo y revisa su distribución."
    )
    recommendations.append(
        "**Trazabilidad:** documenta cada decisión de limpieza y transformación y automatízala en un "
        "pipeline reproducible. Esta plantilla de EDA no modifica los datos originales."
    )
    return recommendations


# --------------------------------------------------------------------------- construcción
def _skipped(results: Mapping[str, Any], key: str, label: str) -> ReportBlock | None:
    """Bloque explicativo cuando un análisis no se ejecutó (desactivado o con error)."""
    if results.get(key) is not None:
        return None
    error = (results.get("errors") or {}).get(key)
    if error:
        return _paragraph(f"_El análisis de {label} no está disponible por un error: {error}_")
    return _paragraph(f"_El análisis de {label} está desactivado en la configuración._")


def _numeric_columns_subset(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return df[[c for c in columns if c in df.columns]]


def build_report_sections(results: Mapping[str, Any], cfg: Mapping[str, Any]) -> list[ReportSection]:
    """Construye las secciones del reporte (independientes del formato de salida)."""
    sections: list[ReportSection] = []
    findings: list[Finding] = list(results.get("findings", []))
    report_cfg = cfg.get("report", {})
    include_findings = bool(report_cfg.get("include_findings", False))
    include_recommendations = bool(report_cfg.get("include_recommendations", False))

    # 1. Resumen general ------------------------------------------------------------------
    overview = results.get("overview")
    blocks: list[ReportBlock] = []
    if overview:
        counts = overview["type_counts"]
        blocks.append(_bullets([
            f"**Filas:** {overview['n_rows']:,}",
            f"**Columnas:** {overview['n_cols']}",
            f"**Memoria aproximada:** {overview['memory']['megabytes']:.2f} MB",
            "**Columnas por tipo:** " + ", ".join(
                f"{label} {counts.get(key, 0)}"
                for key, label in (("numeric", "numéricas"), ("categorical", "categóricas"),
                                   ("boolean", "booleanas"), ("datetime", "fecha"),
                                   ("text", "texto"), ("other", "otras"))
            ),
        ]))
        if results.get("converted_date_columns"):
            blocks.append(_paragraph(
                "Las columnas de fecha detectadas ("
                + ", ".join(results["converted_date_columns"])
                + ") se convirtieron a datetime solo para el análisis; el archivo original no se modifica."
            ))
        fig = (overview.get("figures") or {}).get("column_types")
        if fig:
            blocks.append(_figure(fig, "Columnas por tipo de dato"))
        blocks.append(_table(overview["dtypes"], "Tipos de datos, nulos y valores únicos por columna"))
        blocks.append(_table(overview["head"], "Primeras filas"))
        blocks.append(_table(overview["tail"], "Últimas filas"))
        if not overview["numeric_summary"].empty:
            blocks.append(_table(overview["numeric_summary"], "Resumen estadístico de variables numéricas"))
        if not overview["categorical_summary"].empty:
            blocks.append(_table(overview["categorical_summary"], "Resumen de variables categóricas y de texto"))
    else:
        blocks.append(_skipped(results, "overview", "resumen general") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Resumen general", blocks))

    # 2. Calidad de datos -----------------------------------------------------------------
    validation = results.get("validation") or {}
    quality_rows: list[tuple[str, str]] = []
    if validation.get("enabled") is False:
        quality_rows.append(("Validación", "Desactivada"))
    elif validation:
        quality_rows.append(("Validación", "Superada"))
        quality_rows.append(("Reglas evaluadas", ", ".join(validation.get("rules_checked", [])) or "—"))
    missing = results.get("missing")
    if missing:
        quality_rows += [
            ("Celdas con valores nulos", f"{missing['total_missing_cells']:,}"),
            ("Filas completas", f"{missing['complete_rows_pct']:.1f}%"),
            ("Columnas con nulos", str(int((missing["summary"]["missing_count"] > 0).sum()))),
        ]
    duplicates = results.get("duplicates")
    if duplicates:
        quality_rows.append((
            "Filas duplicadas (fila completa)",
            f"{duplicates['full_row']['duplicate_rows']:,} ({duplicates['full_row']['duplicate_pct']:.2f}%)",
        ))
    if overview:
        constant = [r.column for r in overview["unique_counts"].itertuples(index=False)
                    if r.unique == 1 and overview["n_rows"] > 1]
        quality_rows.append(("Columnas constantes", ", ".join(constant) if constant else "ninguna"))
    outliers = results.get("outliers")
    if outliers and not outliers["summary"].empty:
        quality_rows.append((
            f"Columnas con outliers ({outliers['method_label']})",
            f"{int((outliers['summary']['outlier_count'] > 0).sum())} de {len(outliers['summary'])}",
        ))
    datetime_res = results.get("datetime")
    if datetime_res and not datetime_res["invalid"].empty:
        quality_rows.append((
            "Fechas inválidas", f"{int(datetime_res['invalid']['invalid_count'].sum()):,}"
        ))
    conversion = results.get("numeric_conversion")
    if conversion is not None and not conversion.empty:
        quality_rows.append(("Valores no numéricos (columnas convertidas)", f"{int(conversion['invalid_count'].sum()):,}"))
    blocks = [_table(pd.DataFrame(quality_rows, columns=["Indicador", "Valor"]), "Indicadores de calidad de datos")]
    if include_findings:
        n_high = sum(1 for f in findings if f.severity == "high")
        n_medium = sum(1 for f in findings if f.severity == "medium")
        blocks.append(_paragraph(
            f"Hallazgos de severidad alta: **{n_high}**; media: **{n_medium}**. "
            "Detalle en la sección de hallazgos automáticos."
        ))
    sections.append(ReportSection("Calidad de datos", blocks))

    # 3. Valores nulos --------------------------------------------------------------------
    blocks = []
    if missing:
        blocks.append(_bullets([
            f"**Filas con al menos un nulo:** {missing['rows_with_missing']:,} ({missing['rows_with_missing_pct']:.1f}%)",
            f"**Filas completas:** {missing['complete_rows']:,} ({missing['complete_rows_pct']:.1f}%)",
            f"**Total de celdas nulas:** {missing['total_missing_cells']:,}",
        ]))
        blocks.append(_table(missing["summary"], "Nulos por columna"))
        for key, caption in (("bar", "Porcentaje de nulos por columna"), ("heatmap", "Mapa de calor de nulos")):
            if key in missing["figures"]:
                blocks.append(_figure(missing["figures"][key], caption))
        empty = results.get("empty_columns") or []
        if empty:
            blocks.append(_paragraph(
                f"**Columnas 100% vacías ({len(empty)}):** se omiten de los análisis numérico, categórico, "
                f"de correlación y de outliers (`analysis.skip_empty_columns`). Son: {', '.join(f'`{c}`' for c in empty)}."
            ))
    else:
        blocks.append(_skipped(results, "missing", "valores nulos") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Valores nulos", blocks))

    # 4. Duplicados -----------------------------------------------------------------------
    blocks = []
    if duplicates:
        blocks.append(_paragraph(
            "Las filas duplicadas se **identifican pero no se eliminan**. Se cuentan las copias "
            "adicionales de cada fila (todas las apariciones salvo la primera)."
        ))
        blocks.append(_table(duplicates["summary_table"], "Resumen de duplicados por alcance"))
        if "summary" in duplicates["figures"]:
            blocks.append(_figure(duplicates["figures"]["summary"], "Porcentaje de duplicados"))
        for label, examples in duplicates["examples"].items():
            if not examples.empty:
                blocks.append(_table(examples, f"Ejemplos de filas duplicadas ({label})"))
    else:
        blocks.append(_skipped(results, "duplicates", "duplicados") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Duplicados", blocks))

    # 5. Variables numéricas --------------------------------------------------------------
    numeric = results.get("numeric")
    blocks = []
    conversion = results.get("numeric_conversion")
    if conversion is not None and not conversion.empty:
        blocks.append(_table(conversion, "Conversión a número de columnas de texto (valores inválidos quedan como nulos)"))
    if numeric and numeric["columns"]:
        summary = numeric["summary"]
        blocks.append(_table(
            _numeric_columns_subset(summary, ["column", "count", "mean", "median", "std", "min", "q1", "q3", "max", "range", "skewness", "kurtosis"]),
            "Estadísticos descriptivos (kurtosis = exceso de curtosis de Fisher)",
        ))
        blocks.append(_table(
            _numeric_columns_subset(summary, ["column", "zeros_count", "zeros_pct", "negatives_count", "negatives_pct",
                                              "iqr_outliers_count", "iqr_outliers_pct", "zscore_outliers_count", "zscore_outliers_pct"]),
            "Ceros, negativos y outliers (los porcentajes se calculan sobre valores no nulos)",
        ))
        if numeric["plots_truncated"]:
            blocks.append(_paragraph("_Solo se graficaron las primeras variables (analysis.numeric.max_plots)._"))
        for column, column_figures in numeric["figures"].items():
            blocks.append(_subheading(f"Distribución de {column}"))
            for kind, path in column_figures.items():
                blocks.append(_figure(path, f"{FIGURE_KINDS[kind]} de {column}"))
    elif numeric:
        blocks.append(_paragraph("_El dataset no tiene variables numéricas para analizar._"))
    else:
        blocks.append(_skipped(results, "numeric", "variables numéricas") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Variables numéricas", blocks))

    # 6. Variables categóricas ------------------------------------------------------------
    categorical = results.get("categorical")
    blocks = []
    if categorical and categorical["columns"]:
        blocks.append(_paragraph(
            f"Se consideran categorías raras las de frecuencia relativa menor a {categorical['rare_threshold'] * 100:.1f}%. "
            "Las tablas de frecuencias completas están en `outputs/tables/categorical_frequencies.csv`."
        ))
        blocks.append(_table(categorical["stats"], "Resumen de variables categóricas"))
        if categorical.get("plots_truncated"):
            blocks.append(_paragraph("_Solo se graficaron las primeras variables (analysis.categorical.max_plots); las tablas incluyen todas._"))
        for column, path in categorical["figures"].items():
            blocks.append(_figure(path, f"Frecuencias de {column}"))
    elif categorical:
        blocks.append(_paragraph("_El dataset no tiene variables categóricas para analizar._"))
    else:
        blocks.append(_skipped(results, "categorical", "variables categóricas") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Variables categóricas", blocks))

    # 7. Variables de fecha ---------------------------------------------------------------
    blocks = []
    if datetime_res and datetime_res["columns"]:
        blocks.append(_table(datetime_res["summary"], "Rango temporal, nulos y fechas inválidas"))
        for column, column_figures in datetime_res["figures"].items():
            blocks.append(_subheading(f"Análisis temporal de {column}"))
            for kind in DATETIME_FIGURE_LABELS:  # orden fijo: evolución, año, mes, día, hora
                if kind in column_figures:
                    blocks.append(_figure(column_figures[kind], f"{DATETIME_FIGURE_LABELS[kind]} ({column})"))
    elif datetime_res:
        blocks.append(_paragraph("_No se detectaron columnas de fecha._"))
    else:
        blocks.append(_skipped(results, "datetime", "variables de fecha") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Variables de fecha", blocks))

    # 8. Correlaciones --------------------------------------------------------------------
    correlation = results.get("correlation")
    blocks = []
    if correlation and correlation.get("skipped_reason"):
        blocks.append(_paragraph(f"_{correlation['skipped_reason']}_"))
    elif correlation:
        blocks.append(_paragraph(
            f"Método: **{correlation['method']}**. Umbral de correlación alta: "
            f"**|r| ≥ {correlation['threshold']}**."
        ))
        if correlation["high_pairs"].empty:
            blocks.append(_paragraph("No hay pares de variables con correlación alta."))
        else:
            blocks.append(_table(correlation["high_pairs"], "Pares con correlación alta"))
        if "heatmap" in correlation["figures"]:
            blocks.append(_figure(correlation["figures"]["heatmap"], "Matriz de correlación"))
    else:
        blocks.append(_skipped(results, "correlation", "correlaciones") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Correlaciones", blocks))

    # 9. Outliers -------------------------------------------------------------------------
    blocks = []
    if outliers:
        blocks.append(_paragraph(
            f"Método: **{outliers['method_label']}** "
            + (f"(factor IQR = {outliers['iqr_factor']})." if outliers["method"] == "iqr"
               else f"(umbral |z| = {outliers['zscore_threshold']}).")
            + " Los outliers se identifican y documentan, **no se eliminan**."
        ))
        if outliers["summary"].empty:
            blocks.append(_paragraph("_No hay variables numéricas para analizar._"))
        else:
            blocks.append(_table(outliers["summary"], "Resumen de outliers por columna"))
        for column, path in outliers["figures"].items():
            blocks.append(_figure(path, f"Boxplot y límites de outliers de {column}"))
    else:
        blocks.append(_skipped(results, "outliers", "outliers") or _paragraph("_Sin datos._"))
    sections.append(ReportSection("Outliers", blocks))

    # Hallazgos y recomendaciones (opcionales: report.include_findings / include_recommendations)
    if include_findings:
        sections.append(ReportSection("Hallazgos automáticos", [_bullets([
            f"**[{SEVERITY_LABELS[f.severity]}]** {f.message}" for f in findings
        ])]))
    if include_recommendations:
        sections.append(ReportSection(
            "Recomendaciones preliminares para la preparación de datos",
            [_bullets(list(results.get("recommendations", [])))],
        ))
    return sections


# --------------------------------------------------------------------------- Markdown
def build_markdown_report(
    sections: list[ReportSection],
    meta: Mapping[str, Any],
    report_dir: Path,
    max_table_rows: int | None = 50,
) -> str:
    """Renderiza el reporte como texto Markdown (las figuras se enlazan con rutas relativas)."""
    lines: list[str] = [f"# {meta.get('title', 'Reporte EDA')}", ""]
    lines += [
        f"- **Fecha y hora de ejecución:** {meta.get('generated_at', '')}",
        f"- **Dataset analizado:** `{meta.get('dataset_path', '')}`",
        f"- **Formato del archivo:** {meta.get('file_format', '')}",
        f"- **Filas × columnas:** {meta.get('n_rows', 0):,} × {meta.get('n_cols', 0)}",
        f"- **Configuración:** `{meta.get('config_path', '')}`",
    ]
    if meta.get("profiling_path"):
        lines.append(f"- **Reporte ydata-profiling:** `{meta['profiling_path']}`")
    lines += ["", "## Contenido", ""]
    lines += [f"{i}. {section.title}" for i, section in enumerate(sections, start=1)]

    for number, section in enumerate(sections, start=1):
        lines += ["", f"## {number}. {section.title}", ""]
        for block in section.blocks:
            if block.kind == "paragraph":
                lines += [block.text, ""]
            elif block.kind == "bullets":
                lines += [f"- {item}" for item in block.items] + [""]
            elif block.kind == "subheading":
                lines += [f"### {block.text}", ""]
            elif block.kind == "table" and block.table is not None:
                if block.caption:
                    lines += [f"**{block.caption}**", ""]
                lines += [dataframe_to_markdown(block.table, max_table_rows), ""]
            elif block.kind == "figure" and block.path is not None:
                lines += [f"![{block.caption}]({relative_figure_path(block.path, report_dir)})", ""]
    return "\n".join(lines).rstrip() + "\n"


def write_markdown_report(
    sections: list[ReportSection],
    meta: Mapping[str, Any],
    output_path: Path,
    max_table_rows: int | None = 50,
) -> Path:
    """Genera y guarda el reporte Markdown (UTF-8)."""
    output_path = Path(output_path)
    ensure_directory(output_path.parent)
    content = build_markdown_report(sections, meta, output_path.parent, max_table_rows)
    output_path.write_text(content, encoding="utf-8")
    logger.info("Reporte Markdown generado: %s", output_path)
    return output_path

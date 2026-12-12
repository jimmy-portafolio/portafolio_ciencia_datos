"""Texto del reporte ``diagnostico_inicial.md`` (Markdown, se abre en cualquier editor)."""

from __future__ import annotations

import pandas as pd

from preproc.detection import roles as R
from preproc.profiling.diagnostics import IQR_FACTOR, RARE_CATEGORY_PROP, Z_LIMIT, Diagnostics
from preproc.profiling.report_io import df_to_markdown

_TOP_ROWS = 60


def build_initial_report(
    *, project: str, run_id: str, version: str, load_info: dict, detection: pd.DataFrame,
    diag: Diagnostics, plots: list[str], plot_dir_rel: str, notices: list[str],
    title: str = "Diagnóstico inicial", intro: str | None = None,
) -> str:
    t = diag.tables
    out: list[str] = []
    w = out.append

    w(f"# {title} — {project}\n")
    w(f"- Ejecución: `{run_id}` · Plantilla v{version}")
    w(f"- Archivo: `{load_info.get('archivo', '')}` ({load_info.get('filas', '?')} filas × {load_info.get('columnas', '?')} columnas)")
    w(intro or "- Este reporte solo **mide y describe**. No se modificó ningún dato.\n")

    w("## 1. Hallazgos principales\n")
    if diag.findings:
        for item in diag.findings:
            w(f"- {item}")
    else:
        w("- No se encontraron problemas con las revisiones básicas.")
    w("")

    w("## 2. Resumen general\n")
    w(df_to_markdown(t["resumen_general"]))

    w("## 3. Tipo de cada variable\n")
    w("`origen = manual` significa que lo indicaste en el `settings.yaml` (siempre manda). "
      "`automatico` es la decisión de la plantilla según el tipo de dato, el nombre y la cantidad de valores distintos.\n")
    cols = ["columna", "rol", "origen", "subtipo", "criterio"]
    w(df_to_markdown(detection[cols], _TOP_ROWS))
    differs = detection[(detection["observacion"].str.strip() != "")]
    if len(differs):
        w("**Observaciones por columna:**\n")
        for row in differs.itertuples(index=False):
            w(f"- `{row.columna}`: {row.observacion}")
        w("")
    rev = t["revision_manual"]
    if len(rev):
        w("### Columnas que necesitan tu decisión\n")
        w("La plantilla no quiso adivinar. Escribe cada una en la lista correcta de `variables` del `settings.yaml` "
          "(`numericas`, `categoricas`, `temporales`, `identificadoras`) o déjala en `revision_manual`.\n")
        w(df_to_markdown(rev[["columna", "subtipo", "criterio"]]))

    w("## 4. Valores ausentes\n")
    tn = t["tipos_y_nulos"].sort_values(["n_nulos", "columna"], ascending=[False, True])
    w(df_to_markdown(tn, _TOP_ROWS))

    w("## 5. Duplicados\n")
    w(df_to_markdown(t["duplicados"]))
    w("`filas_repetidas` cuenta las repeticiones después de la primera aparición; "
      "`filas_involucradas` cuenta todas las filas que forman parte de algún grupo repetido.\n")

    if "numericas" in t:
        num = t["numericas"]
        w("## 6. Variables numéricas\n")
        stats = [c for c in ("columna", "n_validos", "n_nulos", "n_infinitos", "n_texto_no_numerico", "media", "desv_est",
                             "minimo", "q1", "mediana", "q3", "maximo", "asimetria") if c in num.columns]
        w(df_to_markdown(num[stats], _TOP_ROWS))
        w(f"### Posibles atípicos (solo detección)\n\nReglas: IQR (fuera de Q1 − {IQR_FACTOR}·IQR o Q3 + {IQR_FACTOR}·IQR) "
          f"y |z| > {Z_LIMIT:g}. **No se elimina ni se cambia nada**: decidir qué hacer con ellos es parte de la limpieza (Fase 4).\n")
        out_cols = [c for c in ("columna", "n_negativos", "n_ceros", "limite_iqr_inf", "limite_iqr_sup",
                                "n_atipicos_iqr", "pct_atipicos_iqr", "n_atipicos_z") if c in num.columns]
        w(df_to_markdown(num[out_cols], _TOP_ROWS))
        sug = t.get("sugerencias_numericas")
        if sug is not None and len(sug):
            w("### Sugerencias para la limpieza numérica (solo sugerencias)\n\n"
              "La plantilla **no aplica nada por su cuenta**: si estás de acuerdo, escribe la opción en el bloque del "
              "`settings.yaml` indicado.\n")
            w(df_to_markdown(sug, _TOP_ROWS))

    if "categoricas" in t:
        w("## 7. Variables categóricas\n")
        w(df_to_markdown(t["categoricas"], _TOP_ROWS))
        w(f"`inconsistencias_formato` = escrituras distintas que, tras quitar espacios sobrantes y pasar a minúsculas, "
          f"son la misma categoría. Categoría rara = menos del {RARE_CATEGORY_PROP:.0%} de las filas.\n")
        w("### Frecuencias (las etiquetas van entre comillas para ver espacios sobrantes)\n")
        freq = t["frecuencias_categoricas"]
        for col in t["categoricas"]["columna"]:
            w(f"**{col}**\n")
            w(df_to_markdown(freq[freq["columna"] == col][["categoria", "n", "pct"]]))

    sug_cat = t.get("sugerencias_categoricas")
    if sug_cat is not None and len(sug_cat):
        w("### Sugerencias para duplicados y categóricas (solo sugerencias)\n\n"
          "La plantilla **no aplica nada por su cuenta**: si estás de acuerdo, escribe la opción en el bloque del "
          "`settings.yaml` indicado.\n")
        w(df_to_markdown(sug_cat, _TOP_ROWS))

    if "temporales" in t:
        w("## 8. Variables temporales\n")
        w(df_to_markdown(t["temporales"]))
        w("Los periodos faltantes se calculan con la frecuencia inferida (D = diaria, W = semanal, M = mensual, "
          "Q = trimestral, Y = anual, h = horaria). **No se rellenan** automáticamente.\n")
        if "periodos_faltantes_por_grupo" in t:
            w("### Periodos faltantes por grupo\n")
            w(df_to_markdown(t["periodos_faltantes_por_grupo"], _TOP_ROWS))
        sug_tmp = t.get("sugerencias_temporales")
        if sug_tmp is not None and len(sug_tmp):
            w("### Sugerencias temporales (solo sugerencias)\n\n"
              "La plantilla **no aplica nada por su cuenta**: si estás de acuerdo, escribe la opción en el bloque del "
              "`settings.yaml` indicado.\n")
            w(df_to_markdown(sug_tmp, _TOP_ROWS))

    if plots:
        w("## 9. Gráficos\n")
        for name in plots:
            w(f"![{name}]({plot_dir_rel}/{name})\n")
    if notices:
        w("## Avisos\n")
        for n in notices:
            w(f"- {n}")
        w("")
    return "\n".join(out)

"""Sugerencias del diagnóstico categórico y de duplicados.

Reglas simples y explicables. SOLO sugieren: la plantilla no aplica nada por su cuenta.
"""

from __future__ import annotations

import pandas as pd

MANY_NULLS_PCT = 30.0     # muchos nulos: revisar antes de rellenar
MANY_CATEGORIES = 20      # onehot con más categorías es poco práctico (igual que max_categorias_onehot por defecto)
RARE_SHARE = 0.01         # el diagnóstico cuenta como rara una categoría con menos del 1 %


def categorical_suggestions(categorical: pd.DataFrame, types_nulls: pd.DataFrame,
                            duplicates: pd.DataFrame | None = None) -> pd.DataFrame:
    """Tabla (columna, sugerencia, motivo, bloque_yaml)."""
    pct_nulls = types_nulls.set_index("columna")["pct_nulos"].to_dict() if "pct_nulos" in types_nulls else {}
    rows: list[dict[str, str]] = []

    def add(col: str, suggestion: str, reason: str, block: str) -> None:
        rows.append({"columna": col, "sugerencia": suggestion, "motivo": reason, "bloque_yaml": block})

    if duplicates is not None and len(duplicates):
        full = duplicates[duplicates["tipo"] == "fila completa"]
        if len(full) and int(full["filas_repetidas"].iloc[0]) > 0:
            add("(dataset)", "Empezar marcando los duplicados (accion: marcar) y revisar cuáles son",
                f"{int(full['filas_repetidas'].iloc[0])} fila(s) repiten a otra completa; borrar exige autorizarlo",
                "limpieza.duplicados")

    for r in categorical.to_dict("records"):
        col = r["columna"]
        n_unique = int(r.get("n_unicos", 0))
        pct = float(pct_nulls.get(col, 0.0))
        if r.get("inconsistencias_formato", 0) > 0:
            add(col, "Unificar espacios y mayúsculas",
                f"{int(r['inconsistencias_formato'])} escritura(s) distintas son la misma categoría (espacios o mayúsculas)",
                "limpieza.categorias")
        if n_unique <= 1 and r.get("n_validos", 0) > 0:
            add(col, "Columna constante: no aporta información; considera excluirla",
                "solo tiene una categoría", "variables.excluir")
        if r.get("categorias_raras_menos_1pct", 0) >= 2 and n_unique > 3:
            add(col, "Considerar agrupar las categorías raras en 'Otros'",
                f"{int(r['categorias_raras_menos_1pct'])} categorías con menos del {RARE_SHARE:.0%} de las filas",
                "limpieza.categorias.agrupar_raras")
        if pct > 0:
            if pct >= MANY_NULLS_PCT:
                add(col, "Revisar por qué faltan tantos datos antes de rellenar",
                    f"{pct:.1f} % de nulos: rellenar tanto inventa información; considera 'conservar' o excluir la columna",
                    "limpieza.categorias.nulos")
            else:
                add(col, "Rellenar con una constante como 'Desconocido' (o la moda) y agregar indicador",
                    f"{pct:.1f} % de nulos; la constante hace visible que faltaba el dato", "limpieza.categorias.nulos")
        if n_unique > MANY_CATEGORIES:
            add(col, "Al codificar (en la plantilla de modelos) usar 'frecuencia' o 'binary', no 'onehot'",
                f"{n_unique} categorías: onehot crearía {n_unique} columnas", "plantilla de modelos")
        elif n_unique == 2:
            add(col, "Con solo 2 categorías basta una columna 0/1 al codificar (en la plantilla de modelos)",
                "con 2 categorías las dos columnas 0/1 son redundantes (una es lo contrario de la otra)",
                "plantilla de modelos")
    return pd.DataFrame(rows, columns=["columna", "sugerencia", "motivo", "bloque_yaml"])

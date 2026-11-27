"""Sugerencias del diagnóstico numérico.

Reglas simples y explicables. SOLO sugieren: la plantilla no aplica nada por su cuenta.
Cada fila dice qué mirar, por qué y qué escribir en el settings.yaml.
"""

from __future__ import annotations

import pandas as pd

SKEW_LIMIT = 1.0         # asimetría fuerte
MANY_NULLS_PCT = 30.0    # muchos nulos: revisar antes de imputar
FEW_VALID = 30           # pocos datos: los cálculos son frágiles


def numeric_suggestions(numeric: pd.DataFrame, types_nulls: pd.DataFrame) -> pd.DataFrame:
    """Tabla (columna, sugerencia, motivo, bloque_yaml) a partir de las tablas del diagnóstico inicial."""
    pct_nulls = types_nulls.set_index("columna")["pct_nulos"].to_dict() if "pct_nulos" in types_nulls else {}
    rows: list[dict[str, str]] = []

    def add(col: str, suggestion: str, reason: str, block: str) -> None:
        rows.append({"columna": col, "sugerencia": suggestion, "motivo": reason, "bloque_yaml": block})

    for r in numeric.to_dict("records"):
        col = r["columna"]
        n_valid = r.get("n_validos", 0)
        skew = r.get("asimetria")
        skewed = skew is not None and skew == skew and abs(skew) > SKEW_LIMIT
        pct = float(pct_nulls.get(col, 0.0))

        if r.get("n_texto_no_numerico", 0) > 0:
            add(col, "Revisar los textos que no son número y convertir la columna",
                f"{int(r['n_texto_no_numerico'])} valor(es) de texto no se pueden leer como número", "limpieza.conversion_numerica")
        if r.get("n_infinitos", 0) > 0:
            add(col, "Convertir los infinitos en nulos",
                f"{int(r['n_infinitos'])} valor(es) infinitos (¿división entre cero?)", "limpieza.infinitos")
        if r.get("n_nulos", 0) > 0:
            if pct >= MANY_NULLS_PCT:
                add(col, "Revisar por qué faltan tantos datos antes de imputar",
                    f"{pct:.1f} % de nulos: imputar tanto inventa información; considera dejarlos o excluir la columna",
                    "limpieza.nulos_numericos")
            else:
                strategy = "mediana" if skewed or r.get("n_atipicos_iqr", 0) > 0 else "media"
                why = "hay asimetría fuerte o atípicos, y la mediana casi no se afecta por ellos" if strategy == "mediana" \
                    else "la distribución es simétrica y sin atípicos, la media es razonable"
                add(col, f"Imputar con la {strategy} (y agregar indicador de nulo)", f"{pct:.1f} % de nulos; {why}",
                    "limpieza.nulos_numericos")
        if r.get("n_atipicos_iqr", 0) > 0:
            add(col, "Revisar los atípicos y empezar con 'marcar' o 'conservar'",
                f"{int(r['n_atipicos_iqr'])} valor(es) fuera de la regla IQR ({r['pct_atipicos_iqr']} %); "
                "decide si son errores (regla de negocio) o datos reales extremos", "limpieza.outliers")
        if skewed and (r.get("minimo", 0) or 0) >= 0:
            add(col, "Considerar log1p en la plantilla de modelos si usas métodos sensibles a la forma de la distribución",
                f"asimetría {skew:.2f} y sin valores negativos", "plantilla de modelos")
        if r.get("n_atipicos_iqr", 0) > 0 or skewed:
            add(col, "Si luego escalas (en la plantilla de modelos), preferir 'robust'",
                "los atípicos o la asimetría distorsionan la media y la desviación", "plantilla de modelos")
        if n_valid and n_valid < FEW_VALID:
            add(col, "Cuidado: pocos datos válidos", f"solo {int(n_valid)} valores; media, IQR y KNN son poco estables",
                "limpieza.nulos_numericos")
    return pd.DataFrame(rows, columns=["columna", "sugerencia", "motivo", "bloque_yaml"])

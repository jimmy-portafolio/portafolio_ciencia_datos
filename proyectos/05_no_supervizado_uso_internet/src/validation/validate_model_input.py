"""Validación del dataset limpio ANTES de cualquier modelado.

Filosofía
---------
- Esta validación solo OBSERVA e INFORMA. Nunca repara datos en silencio:
  no imputa, no elimina columnas, no convierte tipos.
- Si algo es un problema de calidad de datos, el mensaje indica qué corregir
  en `preproc_template`.
- Ningún mensaje contiene valores de los registros: solo recuentos, nombres de
  columnas y parámetros.

Qué se comprueba
----------------
Tamaño del dataset, identificadores, valores NaN e infinitos, texto en columnas
numéricas, órdenes ordinales, columnas constantes o duplicadas, número de
categorías, tamaño estimado de las matrices (densas y de distancias) y
compatibilidad de cada algoritmo habilitado con los datos recibidos.

Las comprobaciones de existencia/lectura del archivo se hacen al cargarlo
(`src/data_access/load_clean_data.py`) y la de columnas declaradas inexistentes
al asignar roles (`src/preparation/column_roles.py`); ambas se incluyen en el
informe final.
"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

from src.preparation.column_roles import ColumnRoles
from src.validation.algorithm_requirements import (
    ALGORITHMS,
    CAT_NUMERIC_ONLY,
    FAMILIES,
    check_availability,
    valid_parameter_names,
)
from src.validation.report import ERROR, INFO, WARNING, Issue, ValidationReport

BYTES_PER_FLOAT = 8
GB = 1024 ** 3

# Parámetro que indica "número de grupos" según el algoritmo (para comprobar que no supera las filas).
_CLUSTER_COUNT_PARAM = {
    "kmeans": "n_clusters", "kprototypes": "n_clusters", "kmodes": "n_clusters",
    "hierarchical": "n_clusters", "birch": "n_clusters",
    "gaussian_mixture": "n_components",
}


# --------------------------------------------------------------------------
# Punto de entrada
# --------------------------------------------------------------------------
def validate_model_input(
    df: pd.DataFrame,
    roles: ColumnRoles,
    settings: dict,
    extra_issues: Iterable[Issue] = (),
) -> ValidationReport:
    """Valida `df` y devuelve un `ValidationReport`. No modifica `df`."""
    report = ValidationReport()
    report.extend(roles.issues)
    report.extend(extra_issues)

    vcfg = settings["validation"]
    pcfg = settings["preparation"]["defaults"]

    _check_size(df, roles, vcfg, report)
    _check_ids(df, roles, vcfg, report)
    _check_modeling_columns(df, roles, report)
    _check_constant_columns(df, roles, report)
    _check_duplicate_columns(df, roles, report)
    dims = _check_cardinality_and_memory(df, roles, vcfg, pcfg, report)
    _check_algorithms(df, roles, settings, report)

    report.summary = _build_summary(df, roles, dims)
    report.algorithm_status = _build_algorithm_status(settings, report)
    return report


# --------------------------------------------------------------------------
# Comprobaciones globales
# --------------------------------------------------------------------------
def _check_size(df, roles, vcfg, report) -> None:
    n_rows = len(df)
    if n_rows < vcfg["min_rows"]:
        report.add(Issue(
            ERROR, "TOO_FEW_ROWS",
            f"El dataset tiene {n_rows} fila(s); se requieren al menos {vcfg['min_rows']} "
            "(validation.min_rows).",
            "Usa un dataset con más observaciones o baja validation.min_rows si sabes lo que haces."))
    if not roles.modeling_columns:
        report.add(Issue(
            ERROR, "NO_MODELING_COLUMNS",
            "No hay ninguna columna numérica, categórica u ordinal disponible para modelar.",
            "Declara los roles en 'columns' de settings.yaml o revisa las columnas sin resolver."))


def _check_ids(df, roles, vcfg, report) -> None:
    ids = roles.ids
    if not ids:
        report.add(Issue(
            WARNING, "NO_ID_COLUMN",
            "No hay columna identificadora. Se usará un índice interno (__row_id) estable solo "
            "durante esta ejecución: no permite relacionar registros entre archivos o ejecuciones.",
            "Declara 'columns.id_columns' en settings.yaml (admite identificadores compuestos)."))
        return

    n_null = int(df[ids].isna().any(axis=1).sum())
    if n_null:
        report.add(Issue(
            ERROR, "ID_HAS_NULLS",
            f"Los identificadores ({', '.join(ids)}) tienen {n_null} fila(s) con valores nulos.",
            "Corrige los identificadores en preproc_template; sin ellos no se pueden unir los resultados."))

    n_dup = int(df.duplicated(subset=ids).sum())
    if n_dup:
        report.add(Issue(
            ERROR if vcfg["require_unique_id"] else WARNING, "ID_NOT_UNIQUE",
            f"Los identificadores ({', '.join(ids)}) tienen {n_dup} fila(s) repetida(s); "
            "no identifican de forma única a cada observación.",
            "Revisa si son duplicados reales (corrígelo en preproc_template) o declara un identificador "
            "compuesto. Solo si es legítimo, pon validation.require_unique_id: false."))


def _check_modeling_columns(df, roles, report) -> None:
    n_rows = max(len(df), 1)

    for col in roles.numeric:
        s = df[col]
        if not (pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s)):
            coerced = pd.to_numeric(s, errors="coerce")
            n_bad = int((coerced.isna() & s.notna()).sum())
            detail = (f"{n_bad} valor(es) no son números" if n_bad
                      else "todos los valores parecen números pero están guardados como texto")
            report.add(Issue(
                ERROR, "TEXT_IN_NUMERIC",
                f"La columna numérica '{col}' tiene tipo '{s.dtype}': {detail}.",
                "Esta plantilla NO convierte texto a número. Corrígelo en preproc_template "
                "(conversión de tipos) o declara la columna como categórica.", column=col))
        else:
            values = s.to_numpy(dtype="float64", na_value=np.nan)
            n_inf = int(np.isinf(values).sum())
            if n_inf:
                report.add(Issue(
                    ERROR, "INF_IN_COLUMN",
                    f"La columna numérica '{col}' contiene {n_inf} valor(es) infinito(s).",
                    "Trata los infinitos en preproc_template. Esta plantilla no los modifica.", column=col))

    for col in roles.modeling_columns:
        n_nan = int(df[col].isna().sum())
        if n_nan:
            report.add(Issue(
                ERROR, "NAN_IN_COLUMN",
                f"La columna '{col}' tiene {n_nan} valor(es) faltante(s) ({n_nan / n_rows:.1%}).",
                "Esta plantilla no imputa. Trata los faltantes en preproc_template o excluye la columna "
                "en columns.excluded.", column=col))

    for col in roles.ordinal:
        order = roles.ordinal_orders.get(col, [])
        declared = [str(x) for x in order]
        if len(set(declared)) != len(declared):
            report.add(Issue(
                ERROR, "ORDINAL_ORDER_DUPLICATES",
                f"El orden declarado de '{col}' repite categorías.",
                "Cada categoría debe aparecer una sola vez en preparation.ordinal_orders.", column=col))
            continue
        observed = df[col].dropna().astype(str)
        not_declared = ~observed.isin(declared)
        if not_declared.any():
            report.add(Issue(
                ERROR, "ORDINAL_VALUES_NOT_IN_ORDER",
                f"'{col}': {int(not_declared.sum())} fila(s) ({observed[not_declared].nunique()} "
                "categoría(s) distinta(s)) no figuran en el orden declarado.",
                "Completa el orden en preparation.ordinal_orders o corrige las etiquetas en "
                "preproc_template. No se inventa ningún orden.", column=col))
        missing = len(set(declared) - set(observed.unique()))
        if missing:
            report.add(Issue(
                INFO, "ORDINAL_CATEGORIES_NOT_OBSERVED",
                f"'{col}': {missing} categoría(s) del orden declarado no aparecen en los datos.",
                column=col))


def _check_constant_columns(df, roles, report) -> None:
    for col in roles.modeling_columns:
        if df[col].nunique(dropna=True) <= 1:
            report.add(Issue(
                WARNING, "CONSTANT_COLUMN",
                f"La columna '{col}' es constante (un único valor o vacía); no aporta información.",
                "Se recomienda excluirla añadiéndola a columns.excluded. No se elimina automáticamente.",
                column=col))


def _find_duplicate_columns(df: pd.DataFrame, columns: list[str]) -> list[tuple[str, str]]:
    """Pares (columna_conservada, columna_duplicada) con valores exactamente iguales."""
    buckets: dict[bytes, list[str]] = {}
    for col in columns:
        digest = pd.util.hash_pandas_object(df[col], index=False).to_numpy().tobytes()
        buckets.setdefault(digest, []).append(col)
    pairs: list[tuple[str, str]] = []
    for group in buckets.values():
        first = group[0]
        for other in group[1:]:
            if df[first].equals(df[other]):  # confirma: el hash por sí solo no es una prueba
                pairs.append((first, other))
    return pairs


def _check_duplicate_columns(df, roles, report) -> None:
    for kept, dup in _find_duplicate_columns(df, roles.modeling_columns):
        report.add(Issue(
            WARNING, "DUPLICATE_COLUMN",
            f"La columna '{dup}' tiene valores idénticos a '{kept}'.",
            f"Se recomienda excluir '{dup}' (columns.excluded). No se elimina automáticamente.",
            column=dup))


def _check_cardinality_and_memory(df, roles, vcfg, pcfg, report) -> dict:
    """Comprueba número de categorías y estima el tamaño de la matriz preparada."""
    n_rows = len(df)
    max_cat = pcfg["max_onehot_categories"]
    onehot_cols = 0
    for col in roles.categorical:
        n_unique = int(df[col].nunique(dropna=True))
        onehot_cols += n_unique
        if n_unique > max_cat:
            report.add(Issue(
                WARNING, "HIGH_CARDINALITY",
                f"La columna categórica '{col}' tiene {n_unique} categorías (límite configurado: "
                f"{max_cat}). Con One-Hot generaría {n_unique} columnas.",
                "Decide: excluirla (columns.excluded), subir preparation.defaults.max_onehot_categories, "
                "usar otra codificación o agrupar categorías en preproc_template. "
                "Esta plantilla NO agrupa categorías automáticamente.",
                column=col, requires_user_decision=True))
    est_cols = len(roles.numeric) + len(roles.ordinal) + onehot_cols
    dense_gb = n_rows * est_cols * BYTES_PER_FLOAT / GB

    if dense_gb > vcfg["max_dense_matrix_gb"]:
        if pcfg["sparse_output"]:
            report.add(Issue(
                INFO, "DENSE_MATRIX_LARGE",
                f"Una matriz densa preparada ocuparía ≈{dense_gb:.2f} GB (límite "
                f"{vcfg['max_dense_matrix_gb']} GB). Se mantiene sparse_output=true; en la Fase 2 se "
                "comprobará qué algoritmos admiten matrices dispersas."))
        else:
            report.add(Issue(
                WARNING, "DENSE_MATRIX_TOO_LARGE",
                f"La matriz densa preparada ocuparía ≈{dense_gb:.2f} GB y supera el límite de "
                f"{vcfg['max_dense_matrix_gb']} GB (sparse_output=false).",
                "Activa preparation.defaults.sparse_output, reduce columnas/categorías o sube "
                "validation.max_dense_matrix_gb si tienes memoria suficiente.",
                requires_user_decision=True))
    return {"estimated_columns_if_onehot": est_cols, "estimated_dense_gb": round(dense_gb, 4)}


# --------------------------------------------------------------------------
# Compatibilidad algoritmo <-> datos
# --------------------------------------------------------------------------
def _check_algorithms(df, roles, settings, report) -> None:
    n_rows = len(df)
    n_num = len(roles.numeric)
    n_cat = len(roles.categorical) + len(roles.ordinal)
    max_matrix_gb = settings["validation"]["max_distance_matrix_gb"]

    for family in FAMILIES:
        for name, cfg in settings[family].items():
            if not cfg["enabled"]:
                continue
            spec = ALGORITHMS[name]
            params = cfg.get("params", {}) or {}

            available, reason = check_availability(spec)
            if not available:
                report.add(Issue(
                    WARNING, "ALGORITHM_UNAVAILABLE",
                    f"{spec.display_name} está habilitado pero no está disponible: {reason}. "
                    "Se desactiva solo este algoritmo; los demás siguen operativos.",
                    spec.install_hint or "Desactívalo en settings.yaml (enabled: false).",
                    algorithm=name))
                continue

            def add(sev, code, msg, rec="", _name=name):
                report.add(Issue(sev, code, msg, rec, algorithm=_name))

            # Parámetros: solo nombres que existen en la biblioteca realmente instalada.
            valid = valid_parameter_names(spec)
            if valid is not None:
                unknown = sorted(set(params) - valid)
                if unknown:
                    add(ERROR, "UNKNOWN_PARAMETER",
                        f"{spec.display_name}: parámetro(s) inexistente(s) en la versión instalada: "
                        f"{', '.join(unknown)}.",
                        "Revisa la documentación de la biblioteca o elimina esos parámetros del YAML.")

            # Mínimos de columnas.
            if n_num < spec.min_numeric:
                add(ERROR, "INSUFFICIENT_NUMERIC_COLUMNS",
                    f"{spec.display_name} necesita al menos {spec.min_numeric} columna(s) numérica(s) "
                    f"y hay {n_num}.",
                    "Declara columnas numéricas o usa un algoritmo apropiado para variables categóricas "
                    "(K-Modes).")
            if n_cat < spec.min_categorical:
                add(ERROR, "INSUFFICIENT_CATEGORICAL_COLUMNS",
                    f"{spec.display_name} necesita al menos {spec.min_categorical} columna(s) "
                    f"categórica(s) u ordinal(es) y hay {n_cat}.",
                    "Para datos solo numéricos usa K-means u otro método numérico.")

            # Política de variables categóricas.
            if spec.categorical_policy == CAT_NUMERIC_ONLY and n_cat > 0 and n_num >= spec.min_numeric:
                if name == "gaussian_mixture" and n_cat > n_num:
                    add(WARNING, "CATEGORICAL_PREDOMINATE",
                        f"Predominan las variables categóricas ({n_cat} frente a {n_num} numéricas). "
                        "One-Hot dentro de GMM no equivale a modelar una variable categórica de forma "
                        "probabilística.",
                        "Considera K-Prototypes para datos mixtos.")
                else:
                    add(WARNING, "CATEGORICAL_NOT_NATIVE",
                        f"{spec.display_name} está pensado para variables numéricas; hay {n_cat} "
                        "columna(s) categórica(s)/ordinal(es). Su perfil de preparación las EXCLUYE por "
                        "defecto; puedes incluirlas en preparation.algorithms, pero los resultados "
                        "deben interpretarse con cautela.",
                        "Revisa si el algoritmo es adecuado para tu dataset mixto.")
            if name == "kmeans" and n_cat > 0 and n_cat >= n_num:
                add(WARNING, "ONEHOT_MAY_DOMINATE_DISTANCES",
                    f"Hay {n_cat} columna(s) categórica(s)/ordinal(es) frente a {n_num} numérica(s): "
                    "One-Hot puede generar muchas dimensiones y distorsionar las distancias de K-means.",
                    "Considera K-Prototypes para datos mixtos.")
            if name == "kmodes" and n_num > 0:
                add(WARNING, "NUMERIC_COLUMNS_IGNORED",
                    f"K-Modes solo usa variables categóricas: las {n_num} columna(s) numérica(s) no "
                    "participarán (no se discretizan automáticamente).",
                    "Para datos mixtos usa K-Prototypes.")

            # Algoritmos cuyo tiempo crece muy rápido con las filas (límite configurable).
            row_limit = settings["validation"].get("max_rows_by_algorithm", {}).get(name)
            if row_limit is not None and n_rows > row_limit:
                add(ERROR, "TOO_MANY_ROWS_FOR_ALGORITHM",
                    f"{spec.display_name} tardaría demasiado con {n_rows} filas (límite configurado: {row_limit}, "
                    "validation.max_rows_by_algorithm): su tiempo crece mucho más rápido que el número de filas.",
                    "Usa un algoritmo más escalable (K-means, BIRCH), reduce las filas fuera de la plantilla o sube "
                    "el límite si aceptas la espera.")

            # Matrices de distancias cuadráticas.
            if spec.builds_distance_matrix:
                matrix_gb = n_rows ** 2 * BYTES_PER_FLOAT / GB
                if matrix_gb > max_matrix_gb:
                    add(ERROR, "DISTANCE_MATRIX_TOO_LARGE",
                        f"{spec.display_name} construiría una matriz de distancias {n_rows} x {n_rows} "
                        f"≈ {matrix_gb:.2f} GB, por encima del límite de {max_matrix_gb} GB.",
                        "Usa un algoritmo más escalable (K-means, BIRCH, DBSCAN) o sube "
                        "validation.max_distance_matrix_gb si tu equipo tiene memoria suficiente.")

            # NMF exige datos no negativos.
            if name == "nmf":
                neg_cols = [c for c in roles.numeric
                            if pd.api.types.is_numeric_dtype(df[c]) and (df[c] < 0).any()]
                if neg_cols:
                    add(WARNING, "NMF_NEGATIVE_VALUES",
                        f"{len(neg_cols)} columna(s) numérica(s) tienen valores negativos: "
                        f"{', '.join(neg_cols)}. NMF exige datos no negativos y esta plantilla no los "
                        "corrige en silencio.",
                        "Configura MinMaxScaler para NMF de forma explícita (Fase 2) o excluye esas columnas.")

            # Parámetros que dependen del número de filas.
            count_param = _CLUSTER_COUNT_PARAM.get(name)
            if count_param and isinstance(params.get(count_param), int) and not isinstance(params.get(count_param), bool):
                if params[count_param] > n_rows:
                    add(ERROR, "PARAM_EXCEEDS_ROWS",
                        f"{spec.display_name}: {count_param}={params[count_param]} es mayor que el número "
                        f"de filas ({n_rows}).", "Reduce el valor en settings.yaml.")
            if name == "tsne" and isinstance(params.get("perplexity"), (int, float)):
                if params["perplexity"] >= n_rows:
                    add(ERROR, "TSNE_PERPLEXITY_TOO_HIGH",
                        f"t-SNE: perplexity={params['perplexity']} debe ser menor que el número de "
                        f"filas ({n_rows}).", "Reduce perplexity en settings.yaml.")
            if name == "local_outlier_factor" and isinstance(params.get("n_neighbors"), int):
                if params["n_neighbors"] >= n_rows:
                    add(WARNING, "LOF_NEIGHBORS_TOO_HIGH",
                        f"LOF: n_neighbors={params['n_neighbors']} no es menor que el número de filas "
                        f"({n_rows}).", "Reduce n_neighbors en settings.yaml.")


# --------------------------------------------------------------------------
# Resumen y estado
# --------------------------------------------------------------------------
def _build_summary(df: pd.DataFrame, roles: ColumnRoles, dims: dict) -> dict:
    counts = roles.counts()
    return {
        "filas": int(len(df)),
        "columnas": int(df.shape[1]),
        "columnas_identificadoras": counts["id"],
        "columnas_numericas": counts["numeric"],
        "columnas_categoricas": counts["categorical"],
        "columnas_ordinales": counts["ordinal"],
        "columnas_fecha_excluidas": counts["date"],
        "columnas_excluidas": counts["excluded"],
        "columnas_auxiliares": counts["auxiliary"],
        "columnas_sin_resolver": counts["unresolved"],
        "columnas_para_modelar": len(roles.modeling_columns),
        "columnas_estimadas_si_onehot": dims["estimated_columns_if_onehot"],
        "memoria_densa_estimada_gb": dims["estimated_dense_gb"],
    }


def _build_algorithm_status(settings: dict, report: ValidationReport) -> dict:
    """Estado de cada algoritmo habilitado: compatible, bloqueado o desactivado."""
    status: dict[str, dict] = {}
    global_codes = sorted({i.code for i in report.global_errors})
    for family in FAMILIES:
        for name, cfg in settings[family].items():
            if not cfg["enabled"]:
                continue
            own = [i for i in report.issues if i.algorithm == name]
            if any(i.code == "ALGORITHM_UNAVAILABLE" for i in own):
                status[name] = {"status": "desactivado",
                                "reason": "Biblioteca no disponible (ver advertencias)."}
            elif any(i.severity == ERROR for i in own):
                codes = sorted({i.code for i in own if i.severity == ERROR})
                status[name] = {"status": "bloqueado", "reason": ", ".join(codes)}
            elif global_codes:
                status[name] = {"status": "bloqueado",
                                "reason": "Errores de datos: " + ", ".join(global_codes)}
            else:
                status[name] = {"status": "compatible",
                                "reason": "Los datos cumplen los requisitos mínimos."}
    return status

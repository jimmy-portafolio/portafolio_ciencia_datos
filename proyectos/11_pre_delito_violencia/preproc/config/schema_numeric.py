"""Validación del YAML para el módulo numérico (Fase 4).

Bloques que valida de forma estricta:

    limpieza.conversion_numerica   texto -> número
    limpieza.infinitos             valores infinitos
    limpieza.nulos_numericos       imputación por columna
    limpieza.outliers              valores atípicos (detectar ≠ tratar)

Los bloques categóricos y de duplicados se validan en ``schema_categorical`` y los
de fechas en ``schema_temporal``. (Desde la 2.0.0 no existe el bloque ``transformacion``.)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from preproc.config.schema_common import (
    block_if_present, columns_mapping, is_number, unknown_keys,
)
from preproc.config.schema_categorical import check_categorias, check_duplicados
from preproc.config.schema_temporal import check_fechas

if TYPE_CHECKING:  # solo para anotaciones: evita un import circular con schema.py
    from preproc.config.schema import _Checker

LIMPIEZA_KEYS = (
    "activar", "duplicados", "conversion_numerica", "infinitos", "nulos_numericos", "outliers",
    "categorias", "fechas",
)

IMPUTE_STRATEGIES = ("media", "mediana", "moda", "constante", "por_grupo", "knn")
STATISTICS = ("media", "mediana", "moda")
OUTLIER_METHODS = ("iqr", "zscore", "regla_negocio", "winsor")
OUTLIER_ACTIONS = ("conservar", "marcar", "limitar", "a_nulo", "eliminar")

# Claves que cada estrategia / método acepta además de las comunes.
_IMPUTE_EXTRA = {
    "media": (), "mediana": (), "moda": (),
    "constante": ("valor",),
    "por_grupo": ("agrupar_por", "estadistico", "respaldo"),
    "knn": ("columnas_auxiliares", "n_vecinos", "pesos"),
}
_OUTLIER_EXTRA = {
    "iqr": ("factor",),
    "zscore": ("umbral",),
    "regla_negocio": ("minimo", "maximo"),
    "winsor": ("percentil_inferior", "percentil_superior"),
}


# --------------------------------------------------------------------------
# limpieza
# --------------------------------------------------------------------------
def _check_conversion(c: _Checker, node: dict) -> None:
    path = "limpieza.conversion_numerica"
    c.boolean(node, "activar", path)
    for col, spec in columns_mapping(c, node, path).items():
        p = f"{path}.por_columna.{col}"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { decimal: \",\", separador_miles: \".\" } (o {} para los valores por defecto).")
            continue
        unknown_keys(c, spec, ("decimal", "separador_miles", "marcar_no_convertibles"), p)
        if "decimal" in spec:
            c.string(spec, "decimal", p, choices=(".", ","))
        if "separador_miles" in spec and spec["separador_miles"] is not None:
            value = c.string(spec, "separador_miles", p, choices=(".", ",", " ", "_", "'"))
            if value is not None and value == spec.get("decimal", "."):
                c.add(p, "el separador de miles y el decimal no pueden ser el mismo carácter.")
        if "marcar_no_convertibles" in spec:
            c.boolean(spec, "marcar_no_convertibles", p)


def _check_infinitos(c: _Checker, node: dict) -> None:
    path = "limpieza.infinitos"
    c.boolean(node, "activar", path)
    c.str_list(node, "columnas", path)
    c.string(node, "accion", path, choices=("a_nulo", "conservar"))


def _check_nulos(c: _Checker, node: dict) -> None:
    path = "limpieza.nulos_numericos"
    c.boolean(node, "activar", path)
    c.boolean(node, "agregar_indicador", path)
    for col, spec in columns_mapping(c, node, path).items():
        p = f"{path}.por_columna.{col}"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { estrategia: \"mediana\" }.")
            continue
        strategy = c.string(spec, "estrategia", p, choices=IMPUTE_STRATEGIES) if "estrategia" in spec else None
        if "estrategia" not in spec:
            c.add(p, f"falta 'estrategia'. Opciones: {', '.join(IMPUTE_STRATEGIES)}.")
        allowed = ("estrategia", "agregar_indicador") + (_IMPUTE_EXTRA.get(strategy, ()) if strategy else ())
        unknown_keys(c, spec, allowed, p)
        if "agregar_indicador" in spec:
            c.boolean(spec, "agregar_indicador", p)
        if strategy == "constante":
            if "valor" not in spec or not is_number(spec.get("valor")):
                c.add(f"{p}.valor", f"la estrategia 'constante' necesita un número en 'valor' (ahora es {spec.get('valor')!r}).")
        elif strategy == "por_grupo":
            groups = c.str_list(spec, "agrupar_por", p) if "agrupar_por" in spec else None
            if "agrupar_por" not in spec:
                c.add(f"{p}.agrupar_por", "la estrategia 'por_grupo' necesita 'agrupar_por' con al menos una columna.")
            elif groups is not None and not groups:
                c.add(f"{p}.agrupar_por", "debe tener al menos una columna.")
            elif groups is not None and col in groups:
                c.add(f"{p}.agrupar_por", "la columna no puede agruparse por sí misma.")
            if "estadistico" in spec:
                c.string(spec, "estadistico", p, choices=STATISTICS)
            if "respaldo" in spec:
                c.string(spec, "respaldo", p, choices=("global", "ninguno"))
        elif strategy == "knn":
            aux = c.str_list(spec, "columnas_auxiliares", p) if "columnas_auxiliares" in spec else None
            if "columnas_auxiliares" not in spec:
                c.add(f"{p}.columnas_auxiliares", "la estrategia 'knn' necesita 'columnas_auxiliares' (columnas numéricas parecidas).")
            elif aux is not None and not aux:
                c.add(f"{p}.columnas_auxiliares", "debe tener al menos una columna.")
            elif aux is not None and col in aux:
                c.add(f"{p}.columnas_auxiliares", "la columna no puede ser auxiliar de sí misma.")
            if "n_vecinos" in spec:
                c.integer(spec, "n_vecinos", p, minimum=1, maximum=1000)
            if "pesos" in spec:
                c.string(spec, "pesos", p, choices=("uniforme", "distancia"))


def _check_outliers(c: _Checker, node: dict) -> None:
    path = "limpieza.outliers"
    c.boolean(node, "activar", path)
    authorized = c.boolean(node, "autorizar_eliminacion", path)
    c.boolean(node, "agregar_indicador", path)
    for col, spec in columns_mapping(c, node, path).items():
        p = f"{path}.por_columna.{col}"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { metodo: \"iqr\", factor: 1.5, accion: \"marcar\" }.")
            continue
        method = c.string(spec, "metodo", p, choices=OUTLIER_METHODS) if "metodo" in spec else None
        if "metodo" not in spec:
            c.add(p, f"falta 'metodo'. Opciones: {', '.join(OUTLIER_METHODS)}.")
        action = "conservar"
        if "accion" in spec:
            action = c.string(spec, "accion", p, choices=OUTLIER_ACTIONS) or "conservar"
        allowed = ("metodo", "accion", "agregar_indicador") + (_OUTLIER_EXTRA.get(method, ()) if method else ())
        unknown_keys(c, spec, allowed, p)
        if "agregar_indicador" in spec:
            c.boolean(spec, "agregar_indicador", p)
        if action == "eliminar" and authorized is not True:
            c.add(f"{p}.accion", "'eliminar' borra filas completas y no está autorizado. Para permitirlo escribe "
                                 "'autorizar_eliminacion: true' en limpieza.outliers (o usa 'marcar', 'limitar' o 'a_nulo').")
        if method == "iqr" and "factor" in spec:
            c.number(spec, "factor", p, minimum=0, min_exclusive=True, maximum=100)
        elif method == "zscore" and "umbral" in spec:
            c.number(spec, "umbral", p, minimum=0, min_exclusive=True, maximum=100)
        elif method == "regla_negocio":
            lo, hi = spec.get("minimo"), spec.get("maximo")
            if "minimo" not in spec and "maximo" not in spec:
                c.add(p, "la regla de negocio necesita 'minimo', 'maximo' o ambos.")
            for key in ("minimo", "maximo"):
                if key in spec and not is_number(spec[key]):
                    c.add(f"{p}.{key}", f"debe ser un número (ahora es {spec[key]!r}).")
            if is_number(lo) and is_number(hi) and lo > hi:
                c.add(p, "'minimo' no puede ser mayor que 'maximo'.")
        elif method == "winsor":
            if action not in ("limitar", "marcar", "conservar"):
                c.add(f"{p}.accion", "con el método 'winsor' la acción es 'limitar' (recortar a los percentiles); "
                                     "también puedes usar 'marcar' o 'conservar' solo para mirar.")
            lo, hi = spec.get("percentil_inferior", 0.01), spec.get("percentil_superior", 0.99)
            for key in ("percentil_inferior", "percentil_superior"):
                if key in spec:
                    c.number(spec, key, p, minimum=0, maximum=1)
            if is_number(lo) and is_number(hi) and not lo < hi:
                c.add(p, "'percentil_inferior' debe ser menor que 'percentil_superior' (se escriben entre 0 y 1; 0.01 = 1 %).")


def check_limpieza(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "limpieza", "limpieza", LIMPIEZA_KEYS)
    if node is None:
        return
    c.boolean(node, "activar", "limpieza")
    check_fechas(c, node)
    check_duplicados(c, node)
    check_categorias(c, node)
    for key, fn in (("conversion_numerica", _check_conversion), ("infinitos", _check_infinitos),
                    ("nulos_numericos", _check_nulos), ("outliers", _check_outliers)):
        sub = block_if_present(c, node, key, f"limpieza.{key}", _sub_keys(key))
        if sub is not None:
            fn(c, sub)


def _sub_keys(key: str) -> tuple[str, ...]:
    return {
        "conversion_numerica": ("activar", "por_columna"),
        "infinitos": ("activar", "columnas", "accion"),
        "nulos_numericos": ("activar", "agregar_indicador", "por_columna"),
        "outliers": ("activar", "autorizar_eliminacion", "agregar_indicador", "por_columna"),
    }[key]


# --------------------------------------------------------------------------
# Reglas que cruzan bloques
# --------------------------------------------------------------------------
def numeric_columns_referenced(cfg: dict) -> dict[str, list[str]]:
    """Columnas que el usuario pide tratar como numéricas, con el lugar donde se piden."""
    found: dict[str, list[str]] = {}

    def add(col: Any, where: str) -> None:
        if isinstance(col, str):
            found.setdefault(col, []).append(where)

    lim = cfg.get("limpieza", {})
    if not isinstance(lim, dict):
        return found
    for key in ("conversion_numerica", "nulos_numericos", "outliers"):
        sub = lim.get(key)
        if isinstance(sub, dict) and isinstance(sub.get("por_columna"), dict):
            for col, spec in sub["por_columna"].items():
                add(col, f"limpieza.{key}")
                if key == "nulos_numericos" and isinstance(spec, dict):
                    for aux in (spec.get("columnas_auxiliares") or []):
                        add(aux, f"limpieza.{key} (columnas_auxiliares de '{col}')")
    inf = lim.get("infinitos")
    if isinstance(inf, dict):
        for col in inf.get("columnas") or []:
            add(col, "limpieza.infinitos")
    return found


def check_cross(c: _Checker, cfg: dict) -> None:
    """Una columna declarada a mano como NO numérica no puede recibir tratamientos numéricos."""
    variables, dataset = cfg.get("variables"), cfg.get("dataset")
    if not isinstance(variables, dict) or not isinstance(dataset, dict):
        return
    not_numeric: dict[str, str] = {}
    for role in ("categoricas", "temporales", "identificadoras"):
        for col in variables.get(role) or []:
            if isinstance(col, str):
                not_numeric[col] = f"variables.{role}"
    for col in dataset.get("identificadores") or []:
        if isinstance(col, str):
            not_numeric[col] = "dataset.identificadores"
    for col, wheres in numeric_columns_referenced(cfg).items():
        if col in not_numeric:
            c.add(wheres[0], f"la columna '{col}' está en {not_numeric[col]}, pero se le pide un tratamiento numérico. "
                             "Quítala de ahí y ponla en variables.numericas si de verdad es una cantidad.")

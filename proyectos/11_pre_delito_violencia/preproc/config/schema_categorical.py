"""Validación del YAML para el módulo categórico y de calidad (Fase 5).

Bloques que valida de forma estricta:

    limpieza.duplicados
    limpieza.categorias            (espacios, mayúsculas, mapa de equivalencias, nulos, categorías raras)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from preproc.config.schema_common import block_if_present, columns_mapping, unknown_keys

if TYPE_CHECKING:
    from preproc.config.schema import _Checker

CATEGORIAS_KEYS = (
    "activar", "columnas", "espacios", "mayusculas", "mapa_equivalencias", "agrupar_raras", "nulos",
)
DUPLICADOS_KEYS = ("activar", "subset", "conservar", "accion", "autorizar_eliminacion")
RARAS_KEYS = ("activar", "frecuencia_minima", "etiqueta", "columnas")
NULOS_KEYS = ("activar", "agregar_indicador", "autorizar_eliminacion", "por_columna")
CASE_OPTIONS = ("titulo", "mayusculas", "minusculas")
NULL_STRATEGIES = ("conservar", "constante", "moda", "eliminar_controlado")


def _check_duplicados(c: _Checker, node: dict) -> None:
    path = "limpieza.duplicados"
    c.boolean(node, "activar", path)
    c.str_list(node, "subset", path)
    c.string(node, "conservar", path, choices=("first", "last"))
    action = c.string(node, "accion", path, choices=("marcar", "eliminar"))
    authorized = c.boolean(node, "autorizar_eliminacion", path)
    if action == "eliminar" and authorized is not True:
        c.add(f"{path}.accion", "'eliminar' borra filas completas y no está autorizado. Para permitirlo escribe "
                                "'autorizar_eliminacion: true' en limpieza.duplicados (o usa 'marcar').")


def _check_mapa(c: _Checker, node: dict, path: str) -> None:
    mapa = node.get("mapa_equivalencias")
    if not isinstance(mapa, dict):
        c.add(f"{path}.mapa_equivalencias", "debe ser un bloque: una entrada por columna con pares \"origen\": \"destino\" (o {}).")
        return
    for col, pairs in mapa.items():
        p = f"{path}.mapa_equivalencias.{col}"
        if not isinstance(col, str) or not col.strip():
            c.add(f"{path}.mapa_equivalencias", f"el nombre de columna {col!r} debe ser un texto no vacío.")
            continue
        if not isinstance(pairs, dict) or not pairs:
            c.add(p, "debe ser un bloque con pares \"texto original\": \"texto corregido\" (por ejemplo \"la paz\": \"La Paz\").")
            continue
        for src, dst in pairs.items():
            if not isinstance(src, str) or not isinstance(dst, str):
                c.add(p, f"el par {src!r}: {dst!r} debe estar escrito entre comillas en ambos lados "
                         "(sin comillas, YAML convierte Sí/No/1/2 en verdadero/falso o números).")
            elif not dst.strip():
                c.add(p, f"el destino de {src!r} no puede estar vacío (para vaciar un valor usa nulos, no el mapa).")


def _check_nulos(c: _Checker, node: dict, path: str) -> None:
    c.boolean(node, "activar", path)
    c.boolean(node, "agregar_indicador", path)
    authorized = c.boolean(node, "autorizar_eliminacion", path)
    for col, spec in columns_mapping(c, node, path).items():
        p = f"{path}.por_columna.{col}"
        if not isinstance(spec, dict):
            c.add(p, "debe ser un bloque, por ejemplo { estrategia: \"constante\", valor: \"Desconocido\" }.")
            continue
        strategy = c.string(spec, "estrategia", p, choices=NULL_STRATEGIES) if "estrategia" in spec else None
        if "estrategia" not in spec:
            c.add(p, f"falta 'estrategia'. Opciones: {', '.join(NULL_STRATEGIES)}.")
        allowed = ("estrategia", "agregar_indicador") + (("valor",) if strategy == "constante" else ())
        unknown_keys(c, spec, allowed, p)
        if "agregar_indicador" in spec:
            c.boolean(spec, "agregar_indicador", p)
        if strategy == "constante":
            value = spec.get("valor")
            if not isinstance(value, str) or not value.strip():
                c.add(f"{p}.valor", f"la estrategia 'constante' necesita un texto no vacío entre comillas (ahora es {value!r}).")
        if strategy == "eliminar_controlado" and authorized is not True:
            c.add(f"{p}.estrategia", "'eliminar_controlado' borra filas completas y no está autorizado. Para permitirlo escribe "
                                     "'autorizar_eliminacion: true' en limpieza.categorias.nulos (o usa 'constante', 'moda' o 'conservar').")


def check_categorias(c: _Checker, limpieza: dict) -> None:
    node = block_if_present(c, limpieza, "categorias", "limpieza.categorias", CATEGORIAS_KEYS)
    if node is None:
        return
    path = "limpieza.categorias"
    c.boolean(node, "activar", path)
    c.str_list(node, "columnas", path)
    c.boolean(node, "espacios", path)
    if node.get("mayusculas") is not None:
        c.string(node, "mayusculas", path, choices=CASE_OPTIONS)
    _check_mapa(c, node, path)
    raras = block_if_present(c, node, "agrupar_raras", f"{path}.agrupar_raras", RARAS_KEYS)
    if raras is not None:
        p = f"{path}.agrupar_raras"
        c.boolean(raras, "activar", p)
        c.number(raras, "frecuencia_minima", p, minimum=0, min_exclusive=True, maximum=0.5)
        c.string(raras, "etiqueta", p, non_empty=True)
        cols = c.str_list(raras, "columnas", p)
        if raras.get("activar") is True and not cols:
            c.add(f"{p}.columnas", "con activar: true hay que nombrar las columnas (la plantilla no agrupa categorías raras a ciegas), "
                                   "por ejemplo columnas: [\"municipio\"].")
    nulos = block_if_present(c, node, "nulos", f"{path}.nulos", NULOS_KEYS)
    if nulos is not None:
        _check_nulos(c, nulos, f"{path}.nulos")


def check_duplicados(c: _Checker, limpieza: dict) -> None:
    node = block_if_present(c, limpieza, "duplicados", "limpieza.duplicados", DUPLICADOS_KEYS)
    if node is not None:
        _check_duplicados(c, node)


def categorical_columns_referenced(cfg: dict) -> dict[str, list[str]]:
    """Columnas que el usuario pide tratar como categóricas, con el lugar donde se piden."""
    found: dict[str, list[str]] = {}

    def add(col: Any, where: str) -> None:
        if isinstance(col, str):
            found.setdefault(col, []).append(where)

    lim = cfg.get("limpieza", {})
    if not isinstance(lim, dict):
        return found
    cat = lim.get("categorias")
    if isinstance(cat, dict):
        for col in cat.get("columnas") or []:
            add(col, "limpieza.categorias.columnas")
        if isinstance(cat.get("mapa_equivalencias"), dict):
            for col in cat["mapa_equivalencias"]:
                add(col, "limpieza.categorias.mapa_equivalencias")
        raras = cat.get("agrupar_raras")
        if isinstance(raras, dict):
            for col in raras.get("columnas") or []:
                add(col, "limpieza.categorias.agrupar_raras")
        nulos = cat.get("nulos")
        if isinstance(nulos, dict) and isinstance(nulos.get("por_columna"), dict):
            for col in nulos["por_columna"]:
                add(col, "limpieza.categorias.nulos")
    return found


def check_cross_categorical(c: _Checker, cfg: dict) -> None:
    """Una columna declarada a mano como numérica/temporal/identificadora no recibe tratamientos categóricos."""
    variables, dataset = cfg.get("variables"), cfg.get("dataset")
    if not isinstance(variables, dict) or not isinstance(dataset, dict):
        return
    not_cat: dict[str, str] = {}
    for role in ("numericas", "temporales", "identificadoras"):
        for col in variables.get(role) or []:
            if isinstance(col, str):
                not_cat[col] = f"variables.{role}"
    for col in dataset.get("identificadores") or []:
        if isinstance(col, str):
            not_cat[col] = "dataset.identificadores"
    for col, wheres in categorical_columns_referenced(cfg).items():
        if col in not_cat:
            c.add(wheres[0], f"la columna '{col}' está en {not_cat[col]}, pero se le pide un tratamiento categórico. "
                             "Quítala de ahí y ponla en variables.categoricas si de verdad es una categoría.")
    # Una columna no puede recibir a la vez tratamientos numéricos y categóricos.
    from preproc.config.schema_numeric import numeric_columns_referenced
    both = set(categorical_columns_referenced(cfg)) & set(numeric_columns_referenced(cfg))
    for col in sorted(both):
        c.add("limpieza", f"la columna '{col}' recibe tratamientos numéricos Y categóricos a la vez. Una columna es de un solo tipo: "
                          "decide cuál es y quítala de los bloques del otro.")

"""Validación del ``settings.yaml``.

Objetivo: que cualquier error de escritura en el YAML se detecte AL INICIO, con
un mensaje claro en español que diga dónde está el problema y cómo arreglarlo.
Se reportan todos los problemas juntos, no solo el primero.

Alcance en esta versión:
- Bloques ``proyecto``, ``dataset``, ``variables``, ``exportacion``, ``reportes``,
  ``logging``: validación estricta (claves, tipos y valores permitidos).
- ``deteccion`` también es estricto desde la Fase 3.
- ``limpieza`` y ``transformacion``: estrictos para la parte numérica desde la
  Fase 4 (ver ``schema_numeric.py``); los sub-bloques de fases futuras solo
  comprueban ``activar``.
- Bloques ``validacion``, ``pruebas``: solo se comprueba que sean bloques y que
  ``activar`` sea true/false. Su validación detallada llega con cada módulo.
"""

from __future__ import annotations

import codecs
import re
from typing import Any

from preproc.config.schema_categorical import check_cross_categorical
from preproc.config.schema_temporal import check_cross_temporal
from preproc.config.schema_validation import check_cross_validation, check_validacion
from preproc.config.schema_numeric import check_cross, check_limpieza
from preproc.utils.errors import ConfigError
from preproc.utils.helpers import find_duplicates, suggest

TOP_LEVEL_KEYS = (
    "proyecto",
    "dataset",
    "variables",
    "deteccion",
    "limpieza",
    "validacion",
    "exportacion",
    "reportes",
    "logging",
    "pruebas",
    "dashboard",
)
REMOVED_TRANSFORMACION = (
    "este bloque ya no existe desde la versión 2.0.0: la plantilla SOLO limpia. Borra el bloque 'transformacion' del settings.yaml. "
    "La codificación de categóricas y el escalado los hace ahora la plantilla de modelos, según lo que necesite cada algoritmo."
)
FORMATS = ("csv", "excel", "parquet")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
ROLE_KEYS = ("numericas", "categoricas", "temporales", "identificadoras", "revision_manual")
CORR_METHODS = ("pearson", "spearman")
MARKS_MODES = ("archivo_aparte", "dentro_del_dataset", "no_guardar")
GENERATE_KEYS = (
    "dataset_sin_cambios",
    "dataset_limpio",
    "reporte_inicial",
    "reporte_deteccion",
    "reporte_final",
    "registro_transformaciones",
    "log_ejecucion",
    "configuracion_usada",
    "resultados_validacion",
    "reporte_numerico",
    "reporte_categorico",
    "reporte_temporal",
)
DETECCION_KEYS = (
    "activar",
    "max_categorias_absolutas",
    "max_proporcion_unicos_categorica",
    "max_categorias_alta_cardinalidad",
    "max_proporcion_unicos_alta_cardinalidad",
    "min_proporcion_unicos_identificador",
    "max_unicos_entero_ambiguo",
    "min_proporcion_fechas_validas",
    "min_proporcion_texto_numerico",
    "formatos_fecha",
    "patrones_identificador",
    "patrones_codigo",
    "max_filas_muestra",
)
_EXCEL_FORBIDDEN_SHEET_CHARS = set("[]:*?/\\")

_YAML_HINT_BOOL = "debe ser true o false (en minúsculas y sin comillas)"
_YAML_HINT_STR = "debe ser un texto; escríbelo entre comillas, por ejemplo \"valor\""


class _Checker:
    """Acumula los problemas encontrados."""

    def __init__(self) -> None:
        self.problems: list[str] = []

    def add(self, path: str, message: str) -> None:
        self.problems.append(f"{path}: {message}")

    # ---- bloques --------------------------------------------------------
    def block(self, parent: dict, key: str, path: str, allowed: tuple[str, ...] | None) -> dict | None:
        node = parent.get(key)
        if not isinstance(node, dict):
            self.add(path, "debe ser un bloque (con claves y valores), no un valor suelto ni vacío.")
            return None
        if allowed is not None:
            for k in node:
                if k not in allowed:
                    hint = suggest(k, allowed)
                    extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
                    self.add(
                        f"{path}.{k}",
                        f"clave desconocida.{extra} Claves permitidas aquí: {', '.join(allowed)}.",
                    )
        return node

    # ---- valores simples ------------------------------------------------
    def string(self, node: dict, key: str, path: str, *, choices=None, non_empty=False) -> str | None:
        value = node.get(key)
        full = f"{path}.{key}"
        if not isinstance(value, str):
            self.add(full, _YAML_HINT_STR + f" (ahora es {type(value).__name__}).")
            return None
        if non_empty and not value.strip():
            self.add(full, "no puede estar vacío.")
            return None
        if choices is not None and value not in choices:
            hint = suggest(value, choices)
            extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
            self.add(full, f"valor '{value}' no permitido.{extra} Opciones: {', '.join(choices)}.")
            return None
        return value

    def boolean(self, node: dict, key: str, path: str) -> bool | None:
        value = node.get(key)
        if not isinstance(value, bool):
            self.add(f"{path}.{key}", f"{_YAML_HINT_BOOL} (ahora es {value!r}).")
            return None
        return value

    def integer(self, node: dict, key: str, path: str, *, minimum=None, maximum=None, nullable=False):
        value = node.get(key)
        full = f"{path}.{key}"
        if value is None and nullable:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            self.add(full, f"debe ser un número entero (ahora es {value!r}).")
            return None
        if minimum is not None and value < minimum:
            self.add(full, f"debe ser mayor o igual a {minimum}.")
        if maximum is not None and value > maximum:
            self.add(full, f"debe ser menor o igual a {maximum}.")
        return value

    def number(self, node: dict, key: str, path: str, *, minimum=None, maximum=None,
               min_exclusive=False) -> float | None:
        """Número entero o decimal (no acepta true/false ni texto)."""
        value = node.get(key)
        full = f"{path}.{key}"
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            self.add(full, f"debe ser un número (por ejemplo 0.5); ahora es {value!r}.")
            return None
        if value != value or value in (float("inf"), float("-inf")):
            self.add(full, "debe ser un número finito.")
            return None
        if minimum is not None and (value <= minimum if min_exclusive else value < minimum):
            sign = "mayor que" if min_exclusive else "mayor o igual a"
            self.add(full, f"debe ser {sign} {minimum}.")
        if maximum is not None and value > maximum:
            self.add(full, f"debe ser menor o igual a {maximum}.")
        return value

    def regex_list(self, node: dict, key: str, path: str) -> None:
        """Lista de expresiones regulares: cada una debe poder compilarse."""
        items = self.str_list(node, key, path)
        if items is None:
            return
        for pattern in items:
            try:
                re.compile(pattern)
            except re.error as exc:
                self.add(
                    f"{path}.{key}",
                    f"el patrón {pattern!r} no es una expresión regular válida ({exc}). "
                    "Consejo: en YAML usa comillas simples para los patrones, por ejemplo '^id'.",
                )

    def date_formats(self, node: dict, key: str, path: str) -> None:
        items = self.str_list(node, key, path)
        if items is None:
            return
        for fmt in items:
            if "%" not in fmt:
                self.add(f"{path}.{key}", f"'{fmt}' no parece un formato de fecha (debe contener %, por ejemplo \"%Y-%m-%d\").")

    def str_list(self, node: dict, key: str, path: str, *, choices=None, allow_empty_items=False) -> list[str] | None:
        value = node.get(key)
        full = f"{path}.{key}"
        if not isinstance(value, list):
            self.add(full, "debe ser una lista, por ejemplo [\"a\", \"b\"] o [] si no hay elementos.")
            return None
        ok = True
        for i, item in enumerate(value):
            if not isinstance(item, str) or (not allow_empty_items and not item.strip()):
                kind = "un texto entre comillas" if allow_empty_items else "un texto no vacío entre comillas"
                self.add(full, f"el elemento n.º {i + 1} ({item!r}) debe ser {kind}.")
                ok = False
            elif choices is not None and item not in choices:
                hint = suggest(item, choices)
                extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
                self.add(full, f"'{item}' no permitido.{extra} Opciones: {', '.join(choices)}.")
                ok = False
        if not ok:
            return None
        repeated = find_duplicates(value)
        if repeated:
            self.add(full, f"tiene elementos repetidos: {', '.join(repeated)}.")
        return value

    def encoding(self, node: dict, key: str, path: str) -> None:
        value = self.string(node, key, path, non_empty=True)
        if value is not None:
            try:
                codecs.lookup(value)
            except LookupError:
                self.add(f"{path}.{key}", f"codificación '{value}' desconocida. Ejemplos: utf-8, utf-8-sig, cp1252, latin-1.")

    def separator(self, node: dict, key: str, path: str) -> None:
        value = self.string(node, key, path)
        if value is not None and len(value) != 1:
            self.add(f"{path}.{key}", f"debe ser exactamente un carácter (por ejemplo \",\" o \";\"); ahora es {value!r}.")

    def decimal(self, node: dict, key: str, path: str) -> None:
        self.string(node, key, path, choices=(".", ","))


# --------------------------------------------------------------------------
# Secciones
# --------------------------------------------------------------------------
def _check_proyecto(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "proyecto", "proyecto", ("nombre", "descripcion", "version_plantilla", "directorio_entrada", "directorio_salida"))
    if node is None:
        return
    c.string(node, "nombre", "proyecto", non_empty=True)
    c.string(node, "descripcion", "proyecto")
    c.string(node, "version_plantilla", "proyecto", non_empty=True)
    c.string(node, "directorio_entrada", "proyecto", non_empty=True)
    c.string(node, "directorio_salida", "proyecto", non_empty=True)


def _check_dataset(c: _Checker, cfg: dict) -> None:
    allowed = (
        "ruta", "formato", "csv", "excel", "valores_nulos", "muestra_filas",
        "columnas_obligatorias", "columnas_conservar", "columnas_excluir",
        "identificadores", "leer_como_texto", "proteger_codigos",
    )
    node = c.block(cfg, "dataset", "dataset", allowed)
    if node is None:
        return
    c.string(node, "ruta", "dataset", non_empty=True)
    c.string(node, "formato", "dataset", choices=FORMATS)

    csv_node = c.block(node, "csv", "dataset.csv", ("separador", "codificacion", "decimal"))
    if csv_node is not None:
        c.separator(csv_node, "separador", "dataset.csv")
        c.encoding(csv_node, "codificacion", "dataset.csv")
        c.decimal(csv_node, "decimal", "dataset.csv")
        if csv_node.get("separador") == csv_node.get("decimal"):
            c.add("dataset.csv", "el separador de columnas y el decimal no pueden ser el mismo carácter.")

    excel_node = c.block(node, "excel", "dataset.excel", ("hoja",))
    if excel_node is not None:
        sheet = excel_node.get("hoja")
        if isinstance(sheet, bool) or not isinstance(sheet, (int, str)) or (isinstance(sheet, str) and not sheet.strip()):
            c.add("dataset.excel.hoja", "debe ser el nombre de la hoja (texto) o su posición (0 = primera hoja).")
        elif isinstance(sheet, int) and sheet < 0:
            c.add("dataset.excel.hoja", "la posición de la hoja no puede ser negativa.")

    c.str_list(node, "valores_nulos", "dataset", allow_empty_items=True)
    c.integer(node, "muestra_filas", "dataset", minimum=1, nullable=True)
    for key in ("columnas_obligatorias", "columnas_conservar", "columnas_excluir", "identificadores", "leer_como_texto"):
        c.str_list(node, key, "dataset")
    c.boolean(node, "proteger_codigos", "dataset")


def _check_variables(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "variables", "variables", ROLE_KEYS)
    if node is None:
        return
    for key in ROLE_KEYS:
        c.str_list(node, key, "variables")


def _check_deteccion(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "deteccion", "deteccion", DETECCION_KEYS)
    if node is None:
        return
    c.boolean(node, "activar", "deteccion")
    c.integer(node, "max_categorias_absolutas", "deteccion", minimum=1)
    c.integer(node, "max_categorias_alta_cardinalidad", "deteccion", minimum=1)
    c.integer(node, "max_unicos_entero_ambiguo", "deteccion", minimum=0)
    c.integer(node, "max_filas_muestra", "deteccion", minimum=100)
    for key in (
        "max_proporcion_unicos_categorica",
        "max_proporcion_unicos_alta_cardinalidad",
        "min_proporcion_unicos_identificador",
        "min_proporcion_fechas_validas",
        "min_proporcion_texto_numerico",
    ):
        c.number(node, key, "deteccion", minimum=0, maximum=1)
    # Los umbrales de "casi todo" no pueden ser 0 (todo cumpliría la regla).
    for key in ("min_proporcion_fechas_validas", "min_proporcion_texto_numerico", "min_proporcion_unicos_identificador"):
        value = node.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value <= 0.5:
            c.add(f"deteccion.{key}", "debe ser mayor que 0.5 (es la proporción mínima para decidir con seguridad).")
    a, b = node.get("max_categorias_absolutas"), node.get("max_categorias_alta_cardinalidad")
    if isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool) and not isinstance(b, bool) and b < a:
        c.add("deteccion.max_categorias_alta_cardinalidad",
              "no puede ser menor que max_categorias_absolutas.")
    c.date_formats(node, "formatos_fecha", "deteccion")
    c.regex_list(node, "patrones_identificador", "deteccion")
    c.regex_list(node, "patrones_codigo", "deteccion")


def _check_free_block(c: _Checker, cfg: dict, name: str, bool_keys: tuple[str, ...] = ("activar",)) -> None:
    node = c.block(cfg, name, name, None)
    if node is None:
        return
    for key in bool_keys:
        if key in node:
            c.boolean(node, key, name)


def _check_exportacion(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "exportacion", "exportacion", ("formatos", "marcas_de_limpieza", "generar", "csv", "excel", "verificar_relectura"))
    if node is None:
        return
    c.string(node, "marcas_de_limpieza", "exportacion", choices=MARKS_MODES)
    formats = c.str_list(node, "formatos", "exportacion", choices=FORMATS)
    if formats is not None and not formats:
        c.add("exportacion.formatos", "debe incluir al menos un formato: csv, excel o parquet.")
    gen = c.block(node, "generar", "exportacion.generar", GENERATE_KEYS)
    if gen is not None:
        for key in GENERATE_KEYS:
            c.boolean(gen, key, "exportacion.generar")
    csv_node = c.block(node, "csv", "exportacion.csv", ("separador", "codificacion", "decimal"))
    if csv_node is not None:
        c.separator(csv_node, "separador", "exportacion.csv")
        c.encoding(csv_node, "codificacion", "exportacion.csv")
        c.decimal(csv_node, "decimal", "exportacion.csv")
        if csv_node.get("separador") == csv_node.get("decimal"):
            c.add("exportacion.csv", "el separador de columnas y el decimal no pueden ser el mismo carácter.")
    excel_node = c.block(node, "excel", "exportacion.excel", ("hoja_nombre",))
    if excel_node is not None:
        name = c.string(excel_node, "hoja_nombre", "exportacion.excel", non_empty=True)
        if name is not None:
            if len(name) > 31:
                c.add("exportacion.excel.hoja_nombre", "Excel limita el nombre de hoja a 31 caracteres.")
            bad = sorted(ch for ch in set(name) if ch in _EXCEL_FORBIDDEN_SHEET_CHARS)
            if bad:
                c.add("exportacion.excel.hoja_nombre", f"contiene caracteres que Excel no permite: {' '.join(bad)}")
    c.boolean(node, "verificar_relectura", "exportacion")


def _check_reportes(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "reportes", "reportes", ("carpeta", "diagnostico_inicial", "diagnostico_final", "frecuencias_max_categorias", "html", "graficos"))
    if node is None:
        return
    folder = c.string(node, "carpeta", "reportes", non_empty=True)
    if folder is not None and any(ch in folder for ch in '/\\:*?"<>|'):
        c.add("reportes.carpeta", "debe ser solo un nombre de carpeta (sin barras ni caracteres especiales).")
    c.boolean(node, "diagnostico_inicial", "reportes")
    c.boolean(node, "diagnostico_final", "reportes")
    c.integer(node, "frecuencias_max_categorias", "reportes", minimum=1, maximum=200)
    html = c.block(node, "html", "reportes.html", ("activar",))
    if html is not None:
        c.boolean(html, "activar", "reportes.html")
    graf = c.block(node, "graficos", "reportes.graficos", ("activar", "dpi", "max_por_tipo"))
    if graf is not None:
        c.boolean(graf, "activar", "reportes.graficos")
        c.integer(graf, "dpi", "reportes.graficos", minimum=50, maximum=600)
        c.integer(graf, "max_por_tipo", "reportes.graficos", minimum=1, maximum=500)


def _check_cross_reports(c: _Checker, cfg: dict) -> None:
    """El HTML es otra presentación del reporte final: sin reporte final no hay nada que mostrar."""
    rep, exp = cfg.get("reportes"), cfg.get("exportacion")
    if not isinstance(rep, dict) or not isinstance(exp, dict):
        return
    html = rep.get("html")
    gen = exp.get("generar")
    if isinstance(html, dict) and html.get("activar") is True and isinstance(gen, dict) and gen.get("reporte_final") is not True:
        c.add("reportes.html.activar", "el HTML es otra presentación del reporte final, pero exportacion.generar.reporte_final está en false. "
                                       "Pon exportacion.generar.reporte_final: true (o apaga el HTML).")


def _check_logging(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "logging", "logging", ("nivel", "consola"))
    if node is None:
        return
    c.string(node, "nivel", "logging", choices=LOG_LEVELS)
    c.boolean(node, "consola", "logging")


def _check_dashboard(c: _Checker, cfg: dict) -> None:
    node = c.block(cfg, "dashboard", "dashboard", ("titulo", "puerto", "max_filas_graficos", "max_filas_tabla", "top_categorias", "correlacion_metodo"))
    if node is None:
        return
    c.string(node, "titulo", "dashboard")
    c.integer(node, "puerto", "dashboard", minimum=1024, maximum=65535)
    c.integer(node, "max_filas_graficos", "dashboard", minimum=100)
    c.integer(node, "max_filas_tabla", "dashboard", minimum=10)
    c.integer(node, "top_categorias", "dashboard", minimum=3, maximum=100)
    c.string(node, "correlacion_metodo", "dashboard", choices=CORR_METHODS)


def _check_cross_rules(c: _Checker, cfg: dict) -> None:
    """Reglas que cruzan varios bloques (solo si los bloques anteriores son válidos)."""
    dataset = cfg.get("dataset")
    variables = cfg.get("variables")
    if not isinstance(dataset, dict) or not isinstance(variables, dict):
        return

    def as_list(node: dict, key: str) -> list[str]:
        value = node.get(key)
        return list(value) if isinstance(value, list) and all(isinstance(v, str) for v in value) else []

    # 1) Una columna no puede tener dos roles.
    role_of: dict[str, str] = {}
    for role in ROLE_KEYS:
        for col in as_list(variables, role):
            if col in role_of and role_of[col] != role:
                c.add(
                    "variables",
                    f"la columna '{col}' está en dos listas a la vez ('{role_of[col]}' y '{role}'). Déjala en una sola.",
                )
            role_of.setdefault(col, role)

    # 2) Los identificadores del dataset no pueden tener otro rol.
    ids = as_list(dataset, "identificadores")
    for col in ids:
        role = role_of.get(col)
        if role is not None and role != "identificadoras":
            c.add(
                "dataset.identificadores",
                f"'{col}' es identificador pero también está en variables.{role}. Quítala de variables.{role}.",
            )

    # 3) Columnas excluidas no pueden usarse en ningún otro lugar.
    excluded = set(as_list(dataset, "columnas_excluir"))
    if excluded:
        used = (
            set(role_of)
            | set(ids)
            | set(as_list(dataset, "columnas_obligatorias"))
            | set(as_list(dataset, "columnas_conservar"))
            | set(as_list(dataset, "leer_como_texto"))
        )
        for col in sorted(excluded & used):
            c.add(
                "dataset.columnas_excluir",
                f"'{col}' está excluida pero también se usa en otra parte de la configuración (roles, obligatorias, conservar…).",
            )


def validate_settings(cfg: Any) -> None:
    """Valida la configuración ya combinada con los valores por defecto.

    Lanza ``ConfigError`` con todos los problemas encontrados.
    """
    checker = _Checker()
    if not isinstance(cfg, dict):
        raise ConfigError("El settings.yaml debe contener bloques (proyecto:, dataset:, …) en la raíz.")

    for key in cfg:
        if key == "transformacion":
            checker.add("transformacion", REMOVED_TRANSFORMACION)
        elif key not in TOP_LEVEL_KEYS:
            hint = suggest(key, TOP_LEVEL_KEYS)
            extra = f" ¿Quisiste decir '{hint}'?" if hint else ""
            checker.add(str(key), f"bloque desconocido.{extra} Bloques permitidos: {', '.join(TOP_LEVEL_KEYS)}.")

    _check_proyecto(checker, cfg)
    _check_dataset(checker, cfg)
    _check_variables(checker, cfg)
    _check_deteccion(checker, cfg)
    check_limpieza(checker, cfg)
    check_validacion(checker, cfg)
    _check_exportacion(checker, cfg)
    _check_reportes(checker, cfg)
    _check_logging(checker, cfg)
    _check_free_block(checker, cfg, "pruebas", bool_keys=("diagnosticos_adicionales",))
    _check_dashboard(checker, cfg)
    _check_cross_rules(checker, cfg)
    check_cross(checker, cfg)
    check_cross_categorical(checker, cfg)
    check_cross_temporal(checker, cfg)
    check_cross_validation(checker, cfg)
    _check_cross_reports(checker, cfg)

    if checker.problems:
        raise ConfigError(checker.problems)

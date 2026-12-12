"""Valores por defecto SEGUROS.

Si una clave no aparece en tu ``settings.yaml``, se usa el valor de aquí.
Regla general: todo lo que modifica datos viene apagado (``False``).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

# Palabras que, al leer el archivo, se consideran "valor ausente".
# OJO: "NA" puede ser un dato real (por ejemplo, Namibia o "No Aplica").
# Por eso la lista es explícita y editable en settings.yaml.
DEFAULT_NULL_VALUES = ["", "NA", "N/A", "NULL", "null", "NaN", "nan"]

DEFAULTS: dict[str, Any] = {
    "proyecto": {
        "nombre": "Proyecto_sin_nombre",
        "descripcion": "",
        "version_plantilla": "2.1.1",
        "directorio_entrada": "datos/entrada",
        "directorio_salida": "salidas",
    },
    "dataset": {
        "ruta": "",
        "formato": "csv",
        "csv": {"separador": ",", "codificacion": "utf-8", "decimal": "."},
        "excel": {"hoja": 0},
        "valores_nulos": list(DEFAULT_NULL_VALUES),
        "muestra_filas": None,
        "columnas_obligatorias": [],
        "columnas_conservar": [],
        "columnas_excluir": [],
        "identificadores": [],
        "leer_como_texto": [],
        "proteger_codigos": True,
    },
    "variables": {
        "numericas": [],
        "categoricas": [],
        "temporales": [],
        "identificadoras": [],
        "revision_manual": [],
    },
    # Detección de tipos (Fase 3). Solo CLASIFICA columnas: nunca modifica datos.
    "deteccion": {
        "activar": True,
        "max_categorias_absolutas": 30,
        "max_proporcion_unicos_categorica": 0.5,
        "max_categorias_alta_cardinalidad": 100,
        "max_proporcion_unicos_alta_cardinalidad": 0.2,
        "min_proporcion_unicos_identificador": 0.95,
        "max_unicos_entero_ambiguo": 10,
        "min_proporcion_fechas_validas": 0.90,
        "min_proporcion_texto_numerico": 0.90,
        "formatos_fecha": ["%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"],
        "patrones_identificador": [r"(^|_)id($|_)", "identificador", r"(^|_)uuid($|_)", r"(^|_)guid($|_)"],
        "patrones_codigo": [r"(^|_)cod($|_)", "codigo", r"(^|_)code($|_)"],
        "max_filas_muestra": 10000,
    },
    "limpieza": {
        "activar": False,
        "duplicados": {
            "activar": False,
            "subset": [],
            "conservar": "first",
            "accion": "marcar",
            "autorizar_eliminacion": False,
        },
        "conversion_numerica": {"activar": False, "por_columna": {}},
        "infinitos": {"activar": False, "columnas": [], "accion": "a_nulo"},
        "nulos_numericos": {"activar": False, "agregar_indicador": True, "por_columna": {}},
        "outliers": {
            "activar": False,
            "autorizar_eliminacion": False,
            "agregar_indicador": True,
            "por_columna": {},
        },
        "categorias": {
            "activar": False,
            "columnas": [],
            "espacios": True,
            "mayusculas": None,
            "mapa_equivalencias": {},
            "agrupar_raras": {"activar": False, "frecuencia_minima": 0.02, "etiqueta": "Otros", "columnas": []},
            "nulos": {"activar": False, "agregar_indicador": True, "autorizar_eliminacion": False, "por_columna": {}},
        },
        "fechas": {"activar": False, "por_columna": {}, "clave_temporal": [], "duplicados_clave": "reportar", "agrupar_por": []},
    },
    "validacion": {
        "activar": False,
        "aplicar_a": None,
        "exportar_si_hay_error": False,
        "marcar_filas_en_dataset": True,
        "incluir_valores_en_reporte": False,
        "columnas_obligatorias": {"columnas": [], "severidad": "ERROR"},
        "minimo_filas": {"valor": None, "severidad": "ERROR"},
        "max_proporcion_nulos": {"por_defecto": None, "por_columna": {}, "severidad": "WARNING"},
        "rangos": {},
        "valores_aceptados": {},
        "identificadores_unicos": {"columnas": [], "severidad": "ERROR"},
        "tipos_esperados": {"por_columna": {}, "severidad": "ERROR"},
        "sin_infinitos": {"activar": False, "columnas": [], "severidad": "ERROR"},
        "comparaciones": [],
        "great_expectations": {"activar": False},
    },
    "exportacion": {
        "formatos": ["csv"],
        "marcas_de_limpieza": "archivo_aparte",
        "generar": {
            "dataset_sin_cambios": True,
            "dataset_limpio": False,
            "reporte_inicial": True,
            "reporte_deteccion": True,
            "reporte_final": False,
            "registro_transformaciones": True,
            "log_ejecucion": True,
            "configuracion_usada": True,
            "resultados_validacion": True,
            "reporte_numerico": True,
            "reporte_categorico": True,
            "reporte_temporal": True,
        },
        "csv": {"separador": ",", "codificacion": "utf-8-sig", "decimal": "."},
        "excel": {"hoja_nombre": "datos"},
        "verificar_relectura": True,
    },
    "reportes": {
        "carpeta": "reportes",
        "diagnostico_inicial": True,
        "diagnostico_final": False,
        "frecuencias_max_categorias": 15,
        "html": {"activar": False},
        "graficos": {"activar": True, "dpi": 120, "max_por_tipo": 20},
    },
    "logging": {"nivel": "INFO", "consola": True},
    "pruebas": {"diagnosticos_adicionales": False},
    "dashboard": {
        "titulo": "",
        "puerto": 8501,
        "max_filas_graficos": 50000,
        "max_filas_tabla": 2000,
        "top_categorias": 15,
        "correlacion_metodo": "pearson",
    },
}


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Combina dos diccionarios; lo que está en ``override`` (tu YAML) gana.

    - Los bloques (diccionarios) se combinan clave por clave.
    - Las listas y valores simples se reemplazan completos (no se mezclan).
    """
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result

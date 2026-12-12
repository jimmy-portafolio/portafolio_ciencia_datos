"""Roles (tipos de variable) que puede tener una columna.

Los nombres internos de los roles están en español porque son los mismos que
verás en los reportes. En el ``settings.yaml`` las listas se escriben en plural
(``numericas``, ``categoricas``...), y aquí se traducen al nombre del rol.
"""

from __future__ import annotations

from preproc.config.loader import Settings

NUMERIC = "numerica"
CATEGORICAL = "categorica"
TEMPORAL = "temporal"
IDENTIFIER = "identificadora"
MANUAL_REVIEW = "revision_manual"
UNCLASSIFIED = "sin_clasificar"  # la detección está apagada y la columna no está en ninguna lista
DERIVED = "derivada"  # columna nueva creada por la plantilla (indicadores, escalados, logaritmos…)

ALL_ROLES = (NUMERIC, CATEGORICAL, TEMPORAL, IDENTIFIER, MANUAL_REVIEW, UNCLASSIFIED, DERIVED)

# Clave del YAML (bloque "variables") -> rol.
YAML_KEY_TO_ROLE = {
    "numericas": NUMERIC,
    "categoricas": CATEGORICAL,
    "temporales": TEMPORAL,
    "identificadoras": IDENTIFIER,
    "revision_manual": MANUAL_REVIEW,
}

ROLE_EXPLANATION = {
    NUMERIC: "Cantidad con la que tiene sentido sumar, promediar o comparar (edad, salario, temperatura).",
    CATEGORICAL: "Etiqueta o grupo (departamento, género, código de departamento). Los números aquí son nombres, no cantidades.",
    TEMPORAL: "Fecha, hora o componente de fecha (año, mes).",
    IDENTIFIER: "Identifica cada registro (id_cliente). No se promedia, no se codifica y no se usa para predecir.",
    MANUAL_REVIEW: "La plantilla no está segura. Decide tú y escribe la columna en la lista que corresponda de 'variables'.",
    UNCLASSIFIED: "Sin clasificar (la detección automática está apagada).",
    DERIVED: "Columna nueva creada por la plantilla (indicador, escalado, logaritmo). La original sigue en el dataset.",
}


def manual_roles(settings: Settings) -> dict[str, str]:
    """Roles que el usuario fijó a mano (``variables.*`` y ``dataset.identificadores``).

    La configuración manual SIEMPRE manda sobre la detección automática.
    """
    roles: dict[str, str] = {}
    for yaml_key, role in YAML_KEY_TO_ROLE.items():
        for col in settings.get(f"variables.{yaml_key}", []) or []:
            roles[col] = role
    for col in settings.get("dataset.identificadores", []) or []:
        roles[col] = IDENTIFIER
    return roles

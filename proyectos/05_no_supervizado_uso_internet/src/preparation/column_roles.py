"""Identificación del ROL de cada columna del dataset limpio.

¿Qué es un "rol"?
-----------------
Es el papel que juega una columna en el modelado:

| Rol          | Participa en el modelo | Descripción                                   |
|--------------|------------------------|-----------------------------------------------|
| id           | No                     | Identifica la fila (para unir resultados).    |
| numeric      | Sí                     | Número en su escala original.                 |
| categorical  | Sí                     | Etiqueta SIN orden (nominal).                 |
| ordinal      | Sí                     | Etiqueta CON orden declarado por ti.          |
| date         | No (por defecto)       | Fecha. No se transforma ni se usa.            |
| excluded     | No                     | La excluiste a propósito.                     |
| auxiliary    | No                     | Indicador de calidad de la limpieza.          |
| unresolved   | No                     | No se pudo decidir con seguridad.             |

Prioridad para decidir el rol (de mayor a menor)
-------------------------------------------------
1. Lo que declares en `settings.yaml`.
2. El archivo `deteccion_de_tipos.csv` de `preproc_template` (si existe).
3. Inferencia a partir del tipo de dato (solo si es suficientemente fiable).

Si dos fuentes discrepan, gana tu declaración y se genera una advertencia.
Si la inferencia no es fiable, la columna queda como `unresolved` y se te pide
que la declares: esta plantilla nunca "adivina" en silencio.

Regla sobre variables ordinales
-------------------------------
Una variable es ordinal SOLO si declaras su orden en
`preparation.ordinal_orders`. Si la marcas como ordinal sin orden, se trata como
nominal y se te avisa. Jamás se inventa un orden.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field

import pandas as pd

from src.validation.report import ERROR, INFO, WARNING, Issue

ID = "id"
NUMERIC = "numeric"
CATEGORICAL = "categorical"
ORDINAL = "ordinal"
DATE = "date"
EXCLUDED = "excluded"
AUXILIARY = "auxiliary"
UNRESOLVED = "unresolved"

MODELING_ROLES = (NUMERIC, CATEGORICAL, ORDINAL)

# Orden de lectura de las listas declaradas en `columns:` del YAML.
_DECLARATION_KEYS = (
    ("id_columns", ID),
    ("numeric", NUMERIC),
    ("categorical", CATEGORICAL),
    ("ordinal", ORDINAL),
    ("date", DATE),
    ("excluded", EXCLUDED),
    ("auxiliary", AUXILIARY),
)

INTERNAL_ROW_ID = "__row_id"

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
_SLASH_DATE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}")


@dataclass
class ColumnRoles:
    """Resultado de la asignación de roles."""

    table: pd.DataFrame                       # una fila por columna del dataset
    issues: list[Issue] = field(default_factory=list)
    ordinal_orders: dict[str, list] = field(default_factory=dict)

    def _cols(self, role: str) -> list[str]:
        return self.table.loc[self.table["role"] == role, "column"].tolist()

    @property
    def ids(self) -> list[str]:
        return self._cols(ID)

    @property
    def numeric(self) -> list[str]:
        return self._cols(NUMERIC)

    @property
    def categorical(self) -> list[str]:
        return self._cols(CATEGORICAL)

    @property
    def ordinal(self) -> list[str]:
        return self._cols(ORDINAL)

    @property
    def dates(self) -> list[str]:
        return self._cols(DATE)

    @property
    def excluded(self) -> list[str]:
        return self._cols(EXCLUDED)

    @property
    def auxiliary(self) -> list[str]:
        return self._cols(AUXILIARY)

    @property
    def unresolved(self) -> list[str]:
        return self._cols(UNRESOLVED)

    @property
    def modeling_columns(self) -> list[str]:
        """Columnas que pueden entrar al modelado (numéricas, categóricas y ordinales)."""
        return self.table.loc[self.table["role"].isin(MODELING_ROLES), "column"].tolist()

    def counts(self) -> dict[str, int]:
        return {role: int((self.table["role"] == role).sum())
                for role in (ID, NUMERIC, CATEGORICAL, ORDINAL, DATE, EXCLUDED, AUXILIARY, UNRESOLVED)}


# --------------------------------------------------------------------------
# Inferencia (solo cuando no hay declaración ni deteccion_de_tipos.csv)
# --------------------------------------------------------------------------
def _infer_role(series: pd.Series, cfg: dict) -> tuple[str, str]:
    """Infiere el rol de una columna. Devuelve ``(rol, nota)``.

    Devuelve `unresolved` cuando la inferencia no es fiable. Es preferible pedir
    que declares el tipo a equivocarse sin avisar.
    """
    non_null = series.dropna()
    n_non_null = len(non_null)
    if n_non_null == 0:
        return UNRESOLVED, "La columna está completamente vacía."

    n_unique = int(non_null.nunique())

    if pd.api.types.is_bool_dtype(series):
        return CATEGORICAL, "Inferida: valores verdadero/falso."
    if pd.api.types.is_datetime64_any_dtype(series):
        return DATE, "Inferida: tipo fecha (se excluye del modelado por defecto)."
    if isinstance(series.dtype, pd.CategoricalDtype):
        return CATEGORICAL, "Inferida: tipo categoría."

    if pd.api.types.is_numeric_dtype(series):
        if pd.api.types.is_integer_dtype(series):
            if n_unique <= cfg["ambiguous_int_max_unique"]:
                return UNRESOLVED, (
                    f"Entera con solo {n_unique} valores distintos: podría ser una categoría "
                    "codificada, una escala o un conteo."
                )
            if (n_unique >= cfg["id_like_min_unique"]
                    and n_unique / n_non_null >= cfg["id_like_unique_ratio"]):
                return UNRESOLVED, "Entera con casi todos los valores distintos: podría ser un identificador."
        return NUMERIC, "Inferida: tipo numérico."

    if pd.api.types.is_string_dtype(series) or pd.api.types.is_object_dtype(series):
        sample = non_null.astype(str)
        if len(sample) > cfg["sample_size"]:
            sample = sample.sample(cfg["sample_size"], random_state=0)

        numeric_ratio = float(pd.to_numeric(sample, errors="coerce").notna().mean())
        if numeric_ratio >= cfg["numeric_text_ratio"]:
            return UNRESOLVED, (
                "Texto que parece número. Esta plantilla no convierte texto a número: "
                "corrígelo en preproc_template o declara su rol."
            )
        date_ratio = float(sample.map(lambda v: bool(_ISO_DATE.match(v) or _SLASH_DATE.match(v))).mean())
        if date_ratio >= cfg["date_text_ratio"]:
            return DATE, "Inferida: texto con formato de fecha (se excluye del modelado por defecto)."
        if (n_unique >= cfg["id_like_min_unique"]
                and n_unique / n_non_null >= cfg["id_like_unique_ratio"]):
            return UNRESOLVED, "Texto con casi todos los valores distintos: podría ser un identificador o texto libre."
        return CATEGORICAL, "Inferida: texto con repetición de categorías."

    return UNRESOLVED, f"Tipo de dato no soportado para modelado ({series.dtype})."


# --------------------------------------------------------------------------
# Asignación principal
# --------------------------------------------------------------------------
def resolve_column_roles(
    df: pd.DataFrame,
    settings: dict,
    type_hints: dict[str, str] | None = None,
) -> ColumnRoles:
    """Asigna un rol a cada columna siguiendo la prioridad documentada arriba.

    No modifica `df`.
    """
    cols_cfg = settings["columns"]
    infer_cfg = cols_cfg["inference"]
    ordinal_orders: dict[str, list] = settings["preparation"]["ordinal_orders"] or {}
    type_hints = type_hints or {}
    issues: list[Issue] = []

    # 1) Declaraciones del usuario: {columna: {roles declarados}}
    declared: dict[str, set[str]] = {}
    for key, role in _DECLARATION_KEYS:
        for col in cols_cfg[key]:
            declared.setdefault(col, set()).add(role)
    for col in ordinal_orders:                      # declarar un orden equivale a declarar ordinal
        declared.setdefault(col, set()).add(ORDINAL)

    existing = set(df.columns)
    for col, roles in sorted(declared.items()):
        if col not in existing:
            issues.append(Issue(
                ERROR, "MISSING_DECLARED_COLUMN",
                f"La columna declarada '{col}' (rol: {', '.join(sorted(roles))}) no existe en el dataset.",
                "Corrige el nombre en settings.yaml o elimínala de la configuración.",
                column=col,
            ))

    aux_patterns = [p.lower() for p in cols_cfg["auxiliary_patterns"]]
    rows = []
    for col in df.columns:
        series = df[col]
        role, source, note = UNRESOLVED, "inference", ""

        if col in declared:
            roles = declared[col]
            if len(roles) > 1:
                role, source = UNRESOLVED, "settings"
                note = f"Declarada con roles contradictorios: {', '.join(sorted(roles))}."
                issues.append(Issue(
                    ERROR, "ROLE_DECLARED_TWICE", note,
                    "Deja la columna en una sola lista de 'columns' en settings.yaml.", column=col))
            else:
                role, source = next(iter(roles)), "settings"
                declared_role = role
                if role == ORDINAL and col not in ordinal_orders:
                    role = CATEGORICAL
                    note = "Declarada ordinal sin orden: se trata como nominal."
                    issues.append(Issue(
                        WARNING, "ORDINAL_WITHOUT_ORDER",
                        f"'{col}' está marcada como ordinal pero no tiene orden en "
                        "preparation.ordinal_orders. Se trata como nominal (no se inventa un orden).",
                        "Declara el orden de sus categorías en preparation.ordinal_orders.", column=col))
                hint = type_hints.get(col)
                if hint and hint != declared_role:
                    issues.append(Issue(
                        WARNING, "ROLE_SETTINGS_VS_DETECTION",
                        f"'{col}': settings.yaml declara '{declared_role}' pero deteccion_de_tipos.csv indica "
                        f"'{hint}'. Se respeta settings.yaml.",
                        "Verifica cuál es correcto y actualiza el que esté equivocado.", column=col))
                if any(fnmatch.fnmatch(col.lower(), p) for p in aux_patterns) and role in MODELING_ROLES:
                    issues.append(Issue(
                        WARNING, "AUXILIARY_COLUMN_IN_USE",
                        f"'{col}' parece un indicador de calidad de la limpieza pero la declaraste "
                        f"como '{role}', así que participará en el modelado.",
                        "Si no era tu intención, quítala de esa lista.", column=col))

        elif any(fnmatch.fnmatch(col.lower(), p) for p in aux_patterns):
            role, source, note = AUXILIARY, "auxiliary_patterns", "Indicador de calidad de la limpieza."

        elif col in type_hints:
            role, source = type_hints[col], "type_detection"
            if role == ORDINAL:
                role, note = CATEGORICAL, "deteccion_de_tipos indica ordinal, pero no hay orden declarado: se trata como nominal."
                issues.append(Issue(
                    WARNING, "ORDINAL_WITHOUT_ORDER",
                    f"'{col}' figura como ordinal en deteccion_de_tipos.csv pero no tiene orden en "
                    "preparation.ordinal_orders. Se trata como nominal.",
                    "Declara su orden en preparation.ordinal_orders.", column=col))
            else:
                note = "Rol tomado de deteccion_de_tipos.csv."

        else:
            role, note = _infer_role(series, infer_cfg)

        if role == UNRESOLVED and not note:
            note = "Sin información suficiente."
        rows.append({
            "column": col,
            "role": role,
            "source": source,
            "dtype": str(series.dtype),
            "n_unique": int(series.nunique(dropna=True)),
            "n_missing": int(series.isna().sum()),
            "note": note,
        })

    table = pd.DataFrame(rows)

    # Columnas sin resolver: parar (por defecto) o excluir con advertencia.
    policy = cols_cfg["on_unresolved"]
    for col in table.loc[table["role"] == UNRESOLVED, "column"]:
        note = table.loc[table["column"] == col, "note"].iloc[0]
        if "contradictorios" in note:
            continue  # ya tiene su propio ERROR
        issues.append(Issue(
            ERROR if policy == "stop" else WARNING,
            "UNRESOLVED_ROLE",
            f"No se pudo determinar con seguridad el rol de '{col}'. {note}",
            "Declárala en columns.numeric / columns.categorical / columns.id_columns / "
            "columns.excluded de settings.yaml."
            + ("" if policy == "stop" else " Mientras tanto queda excluida del modelado."),
            column=col, requires_user_decision=True))
    if policy == "exclude":
        table.loc[table["role"] == UNRESOLVED, "role"] = EXCLUDED

    # Información: columnas de fecha excluidas.
    for col in table.loc[table["role"] == DATE, "column"]:
        issues.append(Issue(
            INFO, "DATE_COLUMN_EXCLUDED",
            f"'{col}' es una columna de fecha: se excluye del modelado (no se transforma).", column=col))

    return ColumnRoles(table=table, issues=issues, ordinal_orders=dict(ordinal_orders))


def build_id_frame(df: pd.DataFrame, roles: ColumnRoles) -> pd.DataFrame:
    """Devuelve las columnas que identifican cada fila.

    - Si declaraste identificadores (simples o compuestos), devuelve esas columnas.
    - Si no, devuelve un índice interno ``__row_id`` (0, 1, 2...). Este índice solo
      es estable DENTRO de la ejecución: no sirve para relacionar registros
      entre archivos o ejecuciones distintas.

    Se usa para unir resultados con el dataset original sin depender del orden.
    """
    if roles.ids:
        return df[roles.ids].copy().reset_index(drop=True)
    return pd.DataFrame({INTERNAL_ROW_ID: range(len(df))})

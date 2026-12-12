"""Detección automática del tipo de cada columna.

Idea central (para principiantes)
---------------------------------
Que una columna tenga números NO significa que sea numérica:

    codigo_departamento = 1, 2, 3...   -> son NOMBRES de departamentos (categórica)
    id_cliente          = 5001, 5002   -> identifica a una persona (identificadora)
    edad                = 23, 41, 56   -> es una cantidad (numérica)

Por eso la detección no mira solo si hay dígitos: combina el tipo de dato, el
NOMBRE de la columna y cuántos valores distintos tiene. Si las pistas no son
claras, la columna queda como ``revision_manual`` y TÚ decides en el
``settings.yaml``. Es mejor preguntar que adivinar mal.

Esta etapa solo CLASIFICA. No cambia ningún dato.

Orden de las reglas (la primera que se cumple decide):

 1. Lo que escribiste a mano en ``variables`` / ``dataset.identificadores`` manda.
 2. Columna vacía o con un único valor      -> revision_manual
 3. Dato fecha real (datetime)              -> temporal
 4. Dato verdadero/falso                    -> categorica (binaria)
 5. Texto que parece fecha (formato del YAML) -> temporal (o revision_manual si es parcial)
 6. Nombre de identificador y casi sin repetir -> identificadora
 7. Nombre de código                        -> categorica (si tiene pocos valores)
 8. Texto que parece número                 -> numerica / revision_manual / código con ceros
 9. Números con nombre de fecha (mes, año…) -> temporal (componente)
10. Enteros 0/1                             -> categorica (binaria)
11. Enteros con muy pocos valores o todos distintos -> revision_manual
12. Resto de números                        -> numerica
13. Resto de texto: según cuántas categorías distintas hay (ya normalizadas)
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from preproc.config.loader import Settings
from preproc.detection import roles as R

logger = logging.getLogger(__name__)

REPORT_COLUMNS = [
    "columna", "rol", "origen", "subtipo", "criterio", "sugerencia_automatica",
    "formato_fecha", "dtype", "n_filas_no_nulas", "n_unicos", "n_unicos_normalizados",
    "prop_unicos", "prop_nulos", "observacion",
]

# Nombres que indican "componente de fecha" y rango válido de sus valores enteros.
# El orden importa: los nombres más específicos van primero ("dia_semana" antes que "dia").
_DATE_PART_NAMES: list[tuple[str, tuple[int, int]]] = [
    (r"(^|_)(dia_semana|dia_de_la_semana|dow|day_of_week|weekday)($|_)", (0, 7)),
    (r"(^|_)(dia_anio|dia_del_anio|dia_ano|dia_del_ano|day_of_year|doy)($|_)", (1, 366)),
    (r"(^|_)(anio|ano|year|gestion)($|_)", (1900, 2200)),
    (r"(^|_)(mes|month)($|_)", (1, 12)),
    (r"(^|_)(dia|day)($|_)", (1, 31)),
    (r"(^|_)(trimestre|quarter)($|_)", (1, 4)),
    (r"(^|_)(semana|week)($|_)", (0, 53)),
    (r"(^|_)(hora|hour)($|_)", (0, 23)),
]


# --------------------------------------------------------------------------
# Parámetros
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class DetectionParams:
    max_categorias_absolutas: int = 30
    max_proporcion_unicos_categorica: float = 0.5
    max_categorias_alta_cardinalidad: int = 100
    max_proporcion_unicos_alta_cardinalidad: float = 0.2
    min_proporcion_unicos_identificador: float = 0.95
    max_unicos_entero_ambiguo: int = 10
    min_proporcion_fechas_validas: float = 0.90
    min_proporcion_texto_numerico: float = 0.90
    formatos_fecha: tuple[str, ...] = ("%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S")
    patrones_identificador: tuple[str, ...] = (r"(^|_)id($|_)",)
    patrones_codigo: tuple[str, ...] = (r"(^|_)cod($|_)", "codigo")
    max_filas_muestra: int = 10000
    _id_re: tuple[re.Pattern, ...] = field(default=(), repr=False, compare=False)
    _code_re: tuple[re.Pattern, ...] = field(default=(), repr=False, compare=False)

    @classmethod
    def from_settings(cls, settings: Settings) -> "DetectionParams":
        block: dict[str, Any] = settings.get("deteccion", {}) or {}
        names = (
            "max_categorias_absolutas", "max_proporcion_unicos_categorica",
            "max_categorias_alta_cardinalidad", "max_proporcion_unicos_alta_cardinalidad",
            "min_proporcion_unicos_identificador", "max_unicos_entero_ambiguo",
            "min_proporcion_fechas_validas", "min_proporcion_texto_numerico",
            "max_filas_muestra",
        )
        kwargs: dict[str, Any] = {k: block[k] for k in names if k in block}
        for k in ("formatos_fecha", "patrones_identificador", "patrones_codigo"):
            if k in block:
                kwargs[k] = tuple(block[k])
        return cls(**kwargs)

    def __post_init__(self) -> None:
        # Se compilan los patrones una sola vez (la clase es "frozen", por eso object.__setattr__).
        object.__setattr__(self, "_id_re", tuple(re.compile(p, re.IGNORECASE) for p in self.patrones_identificador))
        object.__setattr__(self, "_code_re", tuple(re.compile(p, re.IGNORECASE) for p in self.patrones_codigo))


@dataclass
class Decision:
    role: str
    subtype: str
    criterion: str
    date_format: str = ""
    note: str = ""


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def normalize_name(name: str) -> str:
    """'Código Departamento' -> 'codigo_departamento' (minúsculas, sin tildes, guiones bajos)."""
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def normalize_label(value: Any) -> str:
    """Normalización SOLO para contar categorías: quita espacios sobrantes y pasa a minúsculas."""
    return " ".join(unicodedata.normalize("NFC", str(value)).split()).casefold()


def _matches(patterns: tuple[re.Pattern, ...], name_norm: str) -> bool:
    return any(p.search(name_norm) for p in patterns)


def _as_text(values: pd.Series) -> pd.Series:
    """Texto sin espacios en los extremos (soporta columnas con tipos mezclados)."""
    return values.astype(str).str.strip()


def _is_integer_like(finite: pd.Series) -> bool:
    return bool(len(finite)) and bool(np.all(np.isclose(finite.to_numpy(dtype="float64"), np.round(finite.to_numpy(dtype="float64")))))


def _sample(values: pd.Series, limit: int) -> pd.Series:
    if len(values) <= limit:
        return values
    return values.sample(n=limit, random_state=0)  # semilla fija: mismo resultado en cada ejecución


def _best_date_format(texts: pd.Series, formats: tuple[str, ...]) -> tuple[str, float]:
    best_fmt, best_ratio = "", 0.0
    if texts.empty:
        return best_fmt, best_ratio
    for fmt in formats:
        parsed = pd.to_datetime(texts, format=fmt, errors="coerce")
        ratio = float(parsed.notna().mean())
        if ratio > best_ratio:
            best_fmt, best_ratio = fmt, ratio
    return best_fmt, best_ratio


def _numeric_text_ratio(texts: pd.Series) -> tuple[float, pd.Series]:
    """Proporción de textos convertibles a número FINITO (inf/nan escritos como texto no cuentan)."""
    converted = pd.to_numeric(texts, errors="coerce")
    ok = converted.notna() & np.isfinite(converted.to_numpy(dtype="float64", na_value=np.nan))
    return float(ok.mean()) if len(texts) else 0.0, ok


def _code_like_decision(n_unique: int, prop_unique: float, p: DetectionParams, subtype: str, why: str) -> Decision:
    """Columna que parece un código/clave: identifica, o agrupa, o no queda claro."""
    if prop_unique >= p.min_proporcion_unicos_identificador:
        return Decision(R.IDENTIFIER, "codigo_unico", f"{why}; casi todos sus valores son distintos")
    if n_unique <= p.max_categorias_alta_cardinalidad:
        return Decision(R.CATEGORICAL, subtype, f"{why}; tiene {n_unique} valores distintos (son etiquetas, no cantidades)")
    return Decision(
        R.MANUAL_REVIEW, "codigo_muchos_valores",
        f"{why}, pero tiene {n_unique} valores distintos y se repiten: ¿clave de grupo o identificador? Decídelo tú",
    )


# --------------------------------------------------------------------------
# Detección de UNA columna
# --------------------------------------------------------------------------
def detect_column(series: pd.Series, name: str, params: DetectionParams, *, force_text: bool = False) -> tuple[Decision, dict[str, Any]]:
    """Devuelve (decisión, estadísticas) para una columna. No modifica la serie."""
    p = params
    name_norm = normalize_name(name)
    is_string_like = not (
        pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series)
        or pd.api.types.is_datetime64_any_dtype(series)
    )

    non_null = series.dropna()
    if is_string_like:  # un texto vacío o solo con espacios cuenta como ausente
        non_null = non_null[_as_text(non_null) != ""]
    n = int(len(non_null))
    n_total = int(len(series))
    n_unique = int(non_null.nunique()) if n else 0
    prop_unique = (n_unique / n) if n else 0.0

    n_norm = n_unique
    if is_string_like and n:
        n_norm = len({normalize_label(v) for v in non_null.unique()})  # normaliza solo los valores únicos: rápido
    prop_norm = (n_norm / n) if n else 0.0

    stats = {
        "dtype": str(series.dtype),
        "n_filas_no_nulas": n,
        "n_unicos": n_unique,
        "n_unicos_normalizados": n_norm,
        "prop_unicos": round(prop_unique, 4),
        "prop_nulos": round(1 - n / n_total, 4) if n_total else 0.0,
    }

    def done(decision: Decision) -> tuple[Decision, dict[str, Any]]:
        if is_string_like and n_norm < n_unique:
            decision.note = (
                (decision.note + " " if decision.note else "")
                + f"Hay {n_unique} escrituras distintas pero solo {n_norm} categorías reales "
                "(mayúsculas/espacios inconsistentes); se corregirá en la limpieza si lo activas."
            )
        return decision, stats

    # 2) vacía / constante
    if n == 0:
        return done(Decision(R.MANUAL_REVIEW, "todo_nulo", "la columna no tiene ningún valor"))
    if n_unique == 1:
        return done(Decision(R.MANUAL_REVIEW, "constante", "todas las filas tienen el mismo valor: no aporta información"))

    # 3) fechas reales
    if pd.api.types.is_datetime64_any_dtype(series):
        has_time = bool((non_null.dt.normalize() != non_null).any())
        return done(Decision(R.TEMPORAL, "fecha_hora" if has_time else "fecha", "el tipo de dato es fecha (datetime)"))
    if pd.api.types.is_timedelta64_dtype(series):
        return done(Decision(R.MANUAL_REVIEW, "duracion", "es una duración (timedelta); esta plantilla no la clasifica sola"))

    # 4) verdadero/falso
    if pd.api.types.is_bool_dtype(series):
        return done(Decision(R.CATEGORICAL, "binaria", "valores verdadero/falso"))

    # ---------------- columnas de TEXTO ----------------
    if is_string_like:
        texts = _as_text(non_null)
        sample = _sample(texts, p.max_filas_muestra)

        # 5) ¿parece fecha?
        fmt, ratio = _best_date_format(sample, p.formatos_fecha)
        if ratio >= p.min_proporcion_fechas_validas:
            return done(Decision(
                R.TEMPORAL, "fecha_texto",
                f"{ratio:.0%} de los textos coincide con el formato de fecha {fmt}", date_format=fmt,
            ))
        if ratio >= 0.5:
            return done(Decision(
                R.MANUAL_REVIEW, "fechas_parciales",
                f"solo {ratio:.0%} de los textos coincide con el formato {fmt} (se pide al menos "
                f"{p.min_proporcion_fechas_validas:.0%}): ¿es fecha con valores inválidos?", date_format=fmt,
            ))

        # 6) identificador por nombre
        if _matches(p._id_re, name_norm):
            if prop_unique >= p.min_proporcion_unicos_identificador:
                return done(Decision(R.IDENTIFIER, "identificador", "el nombre indica identificador y casi no se repite"))
            return done(_code_like_decision(n_unique, prop_unique, p, "clave_repetida", "el nombre indica identificador"))

        # 7) código por nombre
        if _matches(p._code_re, name_norm):
            return done(_code_like_decision(n_unique, prop_unique, p, "codigo", "el nombre indica código"))

        # 8) texto que parece número
        if not force_text:
            num_ratio, _ = _numeric_text_ratio(sample)
            if num_ratio >= p.min_proporcion_texto_numerico:
                if num_ratio < 1.0:
                    return done(Decision(
                        R.MANUAL_REVIEW, "texto_casi_numerico",
                        f"{num_ratio:.1%} de los textos son números y el resto no (por ejemplo 'N/D'): "
                        "decide si es numérica y qué hacer con los no numéricos",
                    ))
                if bool(sample.str.match(r"^[+-]?0\d").any()):
                    return done(_code_like_decision(
                        n_unique, prop_unique, p, "codigo_con_ceros",
                        "son dígitos con ceros a la izquierda (se perderían si se tratan como número)",
                    ))
                return done(Decision(R.NUMERIC, "numerica_guardada_como_texto", "100% de los textos son números válidos"))

        # 13) por cantidad de categorías
        if n_unique == n and n > 1:
            return done(Decision(
                R.MANUAL_REVIEW, "todos_distintos",
                "todos los valores son distintos y el nombre no indica identificador: ¿identificador o texto libre?",
            ))
        if n_norm == 2:
            return done(Decision(R.CATEGORICAL, "binaria", "tiene exactamente 2 categorías"))
        if n_norm <= p.max_categorias_absolutas and prop_norm <= p.max_proporcion_unicos_categorica:
            return done(Decision(
                R.CATEGORICAL, "baja_cardinalidad",
                f"{n_norm} categorías distintas ({prop_norm:.1%} de las filas)",
            ))
        if n_norm <= p.max_categorias_alta_cardinalidad and prop_norm <= p.max_proporcion_unicos_alta_cardinalidad:
            return done(Decision(
                R.CATEGORICAL, "alta_cardinalidad",
                f"{n_norm} categorías distintas ({prop_norm:.1%} de las filas): son muchas, revisa si agruparlas",
            ))
        return done(Decision(
            R.MANUAL_REVIEW, "cardinalidad_ambigua",
            f"{n_norm} valores distintos ({prop_norm:.1%} de las filas): ni pocas categorías ni claramente identificador",
        ))

    # ---------------- columnas NUMÉRICAS ----------------
    values = pd.to_numeric(non_null, errors="coerce")
    finite = values[np.isfinite(values.to_numpy(dtype="float64", na_value=np.nan))]
    if finite.empty:
        return done(Decision(R.MANUAL_REVIEW, "sin_valores_finitos", "no tiene valores finitos (solo infinitos)"))
    integer_like = _is_integer_like(finite)

    # 6) identificador por nombre
    if _matches(p._id_re, name_norm):
        if prop_unique >= p.min_proporcion_unicos_identificador:
            return done(Decision(R.IDENTIFIER, "identificador", "el nombre indica identificador y casi no se repite"))
        return done(_code_like_decision(n_unique, prop_unique, p, "clave_repetida", "el nombre indica identificador"))

    # 7) código por nombre
    if _matches(p._code_re, name_norm):
        return done(_code_like_decision(n_unique, prop_unique, p, "codigo", "el nombre indica código"))

    # 9) componente de fecha por nombre
    if integer_like:
        for pattern, (low, high) in _DATE_PART_NAMES:
            if re.search(pattern, name_norm):
                if float(finite.min()) >= low and float(finite.max()) <= high:
                    return done(Decision(
                        R.TEMPORAL, "componente_fecha",
                        f"el nombre indica parte de una fecha y los valores están entre {low} y {high}",
                    ))
                return done(Decision(
                    R.MANUAL_REVIEW, "componente_fecha_fuera_de_rango",
                    f"el nombre parece parte de una fecha pero hay valores fuera de {low}-{high}",
                ))

    # 10) binaria 0/1
    if integer_like and n_unique == 2 and set(finite.unique().tolist()) <= {0, 1}:
        return done(Decision(R.CATEGORICAL, "binaria", "solo contiene 0 y 1 (indicador sí/no)"))

    # 11) enteros ambiguos
    if integer_like and n_unique <= p.max_unicos_entero_ambiguo:
        return done(Decision(
            R.MANUAL_REVIEW, "entero_pocos_valores",
            f"son enteros con solo {n_unique} valores distintos: pueden ser una cantidad o una categoría codificada",
        ))
    if integer_like and prop_unique >= p.min_proporcion_unicos_identificador and n > p.max_unicos_entero_ambiguo:
        return done(Decision(
            R.MANUAL_REVIEW, "entero_todos_distintos",
            "enteros casi todos distintos y sin nombre de identificador: ¿es un identificador o una cantidad?",
        ))

    # 12) numérica
    kind = "entera" if integer_like else "decimal"
    return done(Decision(R.NUMERIC, kind, f"dato numérico {kind} con {n_unique} valores distintos"))


# --------------------------------------------------------------------------
# Detección de TODO el dataset
# --------------------------------------------------------------------------
def detect_types(df: pd.DataFrame, settings: Settings, extra_text: set[str] | frozenset[str] = frozenset()) -> pd.DataFrame:
    """Clasifica todas las columnas y devuelve la tabla de detección (una fila por columna).

    - Lo escrito a mano en el YAML manda (``origen = manual``).
    - Para esas columnas también se calcula la sugerencia automática y se anota si difiere.
    """
    params = DetectionParams.from_settings(settings)
    manual = R.manual_roles(settings)
    # Texto forzado: lo que pediste en dataset.leer_como_texto + lo que la lectura protegió sola (ceros a la izquierda).
    force_text = set(settings.get("dataset.leer_como_texto", []) or []) | set(extra_text)

    rows: list[dict[str, Any]] = []
    for col in df.columns:
        decision, stats = detect_column(df[col], str(col), params, force_text=col in force_text)
        row: dict[str, Any] = {
            "columna": col,
            "sugerencia_automatica": decision.role,
            "subtipo": decision.subtype,
            "criterio": decision.criterion,
            "formato_fecha": decision.date_format,
            **stats,
        }
        note = decision.note
        if col in manual:
            row["rol"] = manual[col]
            row["origen"] = "manual"
            if manual[col] != decision.role:
                extra = (
                    f"Tu configuración dice '{manual[col]}' y la detección automática sugiere "
                    f"'{decision.role}' ({decision.subtype}). Se respeta tu configuración."
                )
                note = (note + " " + extra).strip()
                row["subtipo"] = "definido_por_el_usuario"
                row["criterio"] = "lo indicaste en el settings.yaml"
            else:
                row["criterio"] = "lo indicaste en el settings.yaml (coincide con la detección automática)"
        else:
            row["rol"] = decision.role
            row["origen"] = "automatico"
        row["observacion"] = note
        rows.append(row)

    report = pd.DataFrame(rows)
    return report[REPORT_COLUMNS]

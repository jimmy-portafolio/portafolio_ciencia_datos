"""Perfiles de preparación: qué necesita cada algoritmo ANTES de entrenar.

¿Por qué un perfil por algoritmo?
---------------------------------
No existe una preparación universal. Por ejemplo:

- K-means y DBSCAN miden distancias: necesitan variables en escalas comparables
  y categóricas convertidas a números (One-Hot).
- K-Prototypes necesita las categóricas SIN convertir (usa su propia distancia).
- NMF exige datos no negativos: un escalado "estándar" crearía negativos.
- Isolation Forest (árboles) normalmente no necesita escalado.
- GMM, PCA, t-SNE, UMAP, BIRCH y Elliptic Envelope están pensados para variables
  numéricas.

Cómo se calcula el perfil efectivo de un algoritmo
---------------------------------------------------
Se parte de lo que el algoritmo EXIGE (tabla `_BUILTIN` de este archivo) y se
completa en este orden de prioridad (de menor a mayor):

1. Perfil predeterminado del algoritmo (`_BUILTIN`).
2. `preparation.defaults` de settings.yaml, solo para los campos que el perfil
   del algoritmo deja abiertos (`None`).
3. `preparation.algorithms.<algoritmo>` de settings.yaml (tu decisión explícita).

Cada valor del perfil final recuerda de cuál de las tres fuentes viene
(`sources`), y eso queda registrado en los reportes.

Vocabulario
-----------
Representaciones (forma en que el algoritmo recibe los datos):
- ``matrix``       matriz numérica (NumPy o dispersa). La mayoría de algoritmos.
- ``mixed``        numéricas escaladas + categóricas ORIGINALES (K-Prototypes).
- ``categorical``  solo categóricas originales (K-Modes).
- ``raw_mixed``    numéricas y categóricas sin transformar (distancia de Gower).

Codificación de variables NOMINALES (`categorical_encoding`):
- ``onehot``    una columna 0/1 por categoría.
- ``original``  sin codificar (solo algoritmos que admiten categorías nativas).

Tratamiento de variables ORDINALES (`ordinal_treatment`):
- ``rank``         número de posición en el orden que TÚ declaraste (0, 1, 2...).
                   Supone que los escalones están igualmente espaciados.
- ``onehot``       se trata como nominal (se pierde el orden).
- ``categorical``  sin codificar (solo algoritmos con categorías nativas).

Nota: una variable nominal NUNCA se codifica con números enteros arbitrarios,
porque eso inventaría un orden que no existe.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from src.validation.algorithm_requirements import ALGORITHMS

REPRESENTATIONS = ("matrix", "mixed", "categorical", "raw_mixed")
NOMINAL_ENCODINGS = ("onehot", "original")
ORDINAL_TREATMENTS = ("rank", "onehot", "categorical")
NUMERIC_SCALINGS = ("standard", "minmax", "robust", "none")
HANDLE_UNKNOWN = ("ignore", "error", "infrequent_if_exist")
DISTANCES = ("euclidean", "gower")

# Claves que el usuario puede sobrescribir en `preparation.algorithms.<algoritmo>`.
OVERRIDABLE_KEYS = (
    "categorical_encoding", "ordinal_treatment", "numeric_scaling",
    "include_numeric", "include_categorical", "include_ordinal",
    "handle_unknown", "min_frequency", "max_categories", "max_onehot_categories",
    "sparse_output", "export_prepared_matrix", "weights", "distance",
)

# Algoritmos que admiten elegir la distancia (Gower se calcula en la Fase 3).
ALGORITHMS_WITH_DISTANCE_CHOICE = ("hierarchical",)


class ProfileError(ValueError):
    """El perfil de preparación pedido es incoherente o incompatible con el algoritmo."""


@dataclass(frozen=True)
class PreparationProfile:
    """Perfil EFECTIVO de preparación de un algoritmo (ya combinado)."""

    algorithm: str
    representation: str = "matrix"
    include_numeric: bool = True
    include_categorical: bool = True
    include_ordinal: bool = True
    categorical_encoding: str = "onehot"
    ordinal_treatment: str = "rank"
    numeric_scaling: str = "standard"
    handle_unknown: str = "ignore"
    min_frequency: float | int | None = None
    max_categories: int | None = None
    max_onehot_categories: int = 20
    sparse_output: bool = True
    export_prepared_matrix: bool = False
    weights: dict = field(default_factory=dict)
    distance: str | None = None
    # Hechos del algoritmo (no son configurables):
    supports_sparse: bool = True
    requires_non_negative: bool = False
    notes: tuple[str, ...] = ()
    # De dónde salió cada valor: "builtin", "defaults" u "override".
    sources: dict = field(default_factory=dict)

    @property
    def needs_dense(self) -> bool:
        """¿La matriz final debe ser densa? (por elección del usuario o por el algoritmo)."""
        return (not self.sparse_output) or (not self.supports_sparse)

    def to_dict(self) -> dict:
        data = {k: getattr(self, k) for k in self.__dataclass_fields__ if k != "notes"}
        data["notes"] = list(self.notes)
        return data


# --------------------------------------------------------------------------
# Perfiles predeterminados (lo que cada algoritmo EXIGE)
# --------------------------------------------------------------------------
# Un campo ausente significa "el algoritmo no lo exige": se toma de preparation.defaults.
# `supports_sparse` se verificó ejecutando cada algoritmo con una matriz dispersa en
# scikit-learn 1.9.1 (y kmodes 0.12.2 / umap-learn 0.6.0).
# Las pruebas automáticas lo vuelven a comprobar con las bibliotecas instaladas.
_NUMERIC_ONLY = {"include_categorical": False, "include_ordinal": False}

_BUILTIN: dict[str, dict[str, Any]] = {
    # ---------------------------------------------------------- clustering
    "kmeans": {
        "notes": ("One-Hot puede generar muchas dimensiones y alterar las distancias.",),
    },
    "kprototypes": {
        "representation": "mixed", "categorical_encoding": "original",
        "ordinal_treatment": "rank", "supports_sparse": False,
        "notes": ("Conserva las categóricas originales; requiere índices categóricos y gamma.",),
    },
    "kmodes": {
        "representation": "categorical", "include_numeric": False,
        "categorical_encoding": "original", "ordinal_treatment": "categorical",
        "numeric_scaling": "none", "supports_sparse": False,
        "notes": ("Solo usa variables categóricas; las numéricas no participan.",),
    },
    "hierarchical": {
        "supports_sparse": False,
        "notes": ("Ward exige distancia euclídea. Requiere matriz densa.",),
    },
    "dbscan": {
        "notes": ("Sensible a la escala, la densidad y la dimensionalidad.",),
    },
    "hdbscan": {
        "notes": ("Sensible a la calidad de la representación.",),
    },
    "gaussian_mixture": {
        **_NUMERIC_ONLY, "supports_sparse": False,
        "notes": ("One-Hot no representa una distribución categórica probabilística: "
                  "las categóricas se excluyen por defecto. Requiere matriz densa.",),
    },
    "birch": {
        **_NUMERIC_ONLY,
        "notes": ("Sensible a la escala y al umbral.",),
    },
    # ------------------------------------------------ reducción de dimensionalidad
    "pca": {
        **_NUMERIC_ONLY,
        "notes": ("PCA centra los datos internamente. No es un método especializado para "
                  "datos categóricos mixtos.",),
    },
    "tsne": {
        **_NUMERIC_ONLY,
        "notes": ("Pensado para visualización; no transforma registros nuevos.",),
    },
    "umap": {
        **_NUMERIC_ONLY,
        "notes": ("Justificar su uso con datos mixtos.",),
    },
    "nmf": {
        **_NUMERIC_ONLY, "numeric_scaling": "none", "requires_non_negative": True,
        "notes": ("Exige datos no negativos. Sin escalado por defecto: si tus datos tienen "
                  "negativos, configura numeric_scaling: minmax de forma explícita.",),
    },
    "truncated_svd": {
        "notes": ("No centra los datos. Admite matrices dispersas (One-Hot disperso).",),
    },
    # --------------------------------------------------- detección de anomalías
    "isolation_forest": {
        "numeric_scaling": "none",
        "notes": ("Basado en árboles: el escalado generalmente no es imprescindible.",),
    },
    "local_outlier_factor": {
        "notes": ("Sensible a la escala porque usa distancias entre vecinos.",),
    },
    "one_class_svm": {
        "notes": ("Sensible a la escala y a los hiperparámetros.",),
    },
    "elliptic_envelope": {
        **_NUMERIC_ONLY, "supports_sparse": False,
        "notes": ("Supone datos aproximadamente gaussianos. Requiere matriz densa.",),
    },
}

# Campos que, si el perfil del algoritmo no los fija, se toman de preparation.defaults.
_FROM_DEFAULTS = (
    "categorical_encoding", "ordinal_treatment", "numeric_scaling", "handle_unknown",
    "min_frequency", "max_categories", "max_onehot_categories", "sparse_output",
    "export_prepared_matrix",
)

_CHOICES = {
    "categorical_encoding": NOMINAL_ENCODINGS,
    "ordinal_treatment": ORDINAL_TREATMENTS,
    "numeric_scaling": NUMERIC_SCALINGS,
    "handle_unknown": HANDLE_UNKNOWN,
    "distance": DISTANCES,
}


# --------------------------------------------------------------------------
# Validación de los valores escritos en settings.yaml
# --------------------------------------------------------------------------
def validate_overrides(overrides: dict) -> list[str]:
    """Errores de `preparation.algorithms` (lista vacía si todo está bien).

    Se usa desde `src/utils/settings.py` al leer el YAML.
    """
    errors: list[str] = []
    for name, cfg in (overrides or {}).items():
        where = f"preparation.algorithms.{name}"
        if name not in ALGORITHMS:
            errors.append(f"'{where}': algoritmo desconocido.")
            continue
        if not isinstance(cfg, dict):
            errors.append(f"'{where}' debe ser un diccionario.")
            continue
        for key, value in cfg.items():
            if key not in OVERRIDABLE_KEYS:
                errors.append(f"'{where}.{key}': clave desconocida. Válidas: {', '.join(OVERRIDABLE_KEYS)}.")
                continue
            if key in _CHOICES and value not in _CHOICES[key]:
                errors.append(f"'{where}.{key}' = {value!r} no es válido. Opciones: {', '.join(_CHOICES[key])}.")
            if key in ("include_numeric", "include_categorical", "include_ordinal",
                       "sparse_output", "export_prepared_matrix") and not isinstance(value, bool):
                errors.append(f"'{where}.{key}' debe ser true o false.")
            if key == "distance" and name not in ALGORITHMS_WITH_DISTANCE_CHOICE:
                errors.append(f"'{where}.distance' solo existe para: {', '.join(ALGORITHMS_WITH_DISTANCE_CHOICE)}.")
            if key == "weights" and not _valid_weights(value):
                errors.append(f"'{where}.weights' debe ser un diccionario {{columna: peso > 0}}.")
    return errors


def _valid_weights(weights: Any) -> bool:
    return isinstance(weights, dict) and all(
        isinstance(k, str) and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
        for k, v in weights.items())


# --------------------------------------------------------------------------
# Resolución del perfil efectivo
# --------------------------------------------------------------------------
def resolve_profile(algorithm: str, settings: dict) -> PreparationProfile:
    """Devuelve el perfil efectivo de `algorithm` combinando las tres fuentes.

    Lanza `ProfileError` si el resultado es incoherente (por ejemplo, pedir que
    K-means reciba categóricas sin codificar).
    """
    if algorithm not in ALGORITHMS:
        raise ProfileError(f"Algoritmo desconocido: {algorithm}")

    prep = settings["preparation"]
    defaults = prep["defaults"]
    overrides = (prep.get("algorithms") or {}).get(algorithm, {})
    builtin = _BUILTIN[algorithm]

    values: dict[str, Any] = {}
    sources: dict[str, str] = {}

    # 1) perfil predeterminado del algoritmo
    for key, value in builtin.items():
        if key != "notes":
            values[key] = value
            sources[key] = "builtin"
    # 2) preparation.defaults para lo que el algoritmo deja abierto
    for key in _FROM_DEFAULTS:
        if key not in values:
            values[key] = defaults.get(key)
            sources[key] = "defaults"
    # 3) decisiones explícitas del usuario para este algoritmo
    global_weights = prep.get("weights") or {}
    for key, value in overrides.items():
        values[key] = value
        sources[key] = "override"
    if "weights" not in overrides and global_weights:
        values["weights"] = dict(global_weights)
        sources["weights"] = "defaults"

    # Gower: datos mixtos sin transformar (la distancia normaliza por su cuenta).
    distance = values.get("distance")
    if algorithm in ALGORITHMS_WITH_DISTANCE_CHOICE:
        distance = distance or "euclidean"
        values["distance"] = distance
        sources.setdefault("distance", "builtin")
        if distance == "gower":
            values.update(representation="raw_mixed", categorical_encoding="original",
                          ordinal_treatment="rank", numeric_scaling="none", supports_sparse=False)
            for key in ("representation", "categorical_encoding", "ordinal_treatment",
                        "numeric_scaling", "supports_sparse"):
                sources[key] = "builtin(gower)"

    profile = PreparationProfile(
        algorithm=algorithm, notes=tuple(builtin.get("notes", ())), sources=sources, **values)
    _check_coherence(profile)
    return profile


def _check_coherence(p: PreparationProfile) -> None:
    """Rechaza combinaciones que el algoritmo no puede procesar."""
    name = ALGORITHMS[p.algorithm].display_name
    if p.representation == "matrix":
        if p.categorical_encoding == "original":
            raise ProfileError(
                f"{name}: recibe una matriz numérica y no admite categóricas sin codificar "
                "(categorical_encoding: original). Usa 'onehot' o excluye las categóricas "
                "(include_categorical: false).")
        if p.ordinal_treatment == "categorical":
            raise ProfileError(
                f"{name}: no admite ordinales sin codificar (ordinal_treatment: categorical). "
                "Usa 'rank' u 'onehot'.")
    else:
        if p.categorical_encoding != "original":
            raise ProfileError(
                f"{name}: conserva las categóricas originales; categorical_encoding debe ser 'original'.")
        if p.representation in ("mixed", "raw_mixed") and p.ordinal_treatment == "onehot":
            raise ProfileError(f"{name}: ordinal_treatment 'onehot' no es aplicable a esta representación.")
        if p.handle_unknown == "infrequent_if_exist" or p.min_frequency is not None or p.max_categories is not None:
            raise ProfileError(
                f"{name}: no usa One-Hot, por lo que handle_unknown 'infrequent_if_exist', min_frequency "
                "y max_categories no son aplicables. Quítalos para este algoritmo.")
    if p.numeric_scaling == "minmax" and p.algorithm == "kmodes":
        raise ProfileError("K-Modes no usa variables numéricas; numeric_scaling no es aplicable.")


def with_changes(profile: PreparationProfile, **changes) -> PreparationProfile:
    """Copia del perfil con cambios (útil en pruebas y en la Fase 4)."""
    return replace(profile, **changes)

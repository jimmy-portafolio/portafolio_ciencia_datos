"""Construcción de la preparación interna (Pipeline + ColumnTransformer) por algoritmo.

Idea central
------------
Un "preparador" (`MatrixPreparer`) recibe el dataset LIMPIO (con sus escalas y
categorías originales) y produce, EN MEMORIA, la matriz que un algoritmo necesita.
El DataFrame original nunca se modifica.

Ciclo de vida (igual que scikit-learn)
    preparer = make_preparer("kmeans", roles, settings)
    X_train = preparer.fit_transform(df_train)   # APRENDE (medias, categorías...) y transforma
    X_new   = preparer.transform(df_new)         # aplica lo aprendido; NO vuelve a aprender

Sin fuga de información: `fit` solo debe recibir datos de entrenamiento. Los datos
de prueba o nuevos pasan únicamente por `transform`.

Qué contiene el Pipeline
------------------------
Un ColumnTransformer que procesa cada grupo de columnas con su transformador:

    numéricas   -> escalador (standard / minmax / robust / ninguno)
    ordinales   -> posición en el orden declarado (0, 1, 2...) y luego el mismo escalador
    nominales   -> One-Hot (un codificador por variable)

Las variables con peso en `preparation.weights` se procesan solas y se multiplican por su peso.

Los algoritmos de datos mixtos (K-Prototypes, K-Modes, Gower) usan el adaptador
`adapters/kprototypes_adapter.py` en lugar de este preparador.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

from src.preparation.categorical_encoding import (
    DeclaredOrderEncoder,
    check_onehot_cardinality,
    make_onehot_encoder,
)
from src.preparation.column_roles import ColumnRoles
from src.preparation.errors import PreparationError
from src.preparation.numeric_scaling import ScaleBy, make_scaler
from src.preparation.preparation_profiles import PreparationProfile, resolve_profile
from src.utils.reproducibility import get_library_versions
from src.validation.algorithm_requirements import ALGORITHMS

BYTES_PER_FLOAT = 8
GB = 1024 ** 3

__all__ = ["PreparationError", "ColumnSelection", "BasePreparer", "MatrixPreparer", "make_preparer",
           "select_columns", "check_input_data"]


# --------------------------------------------------------------------------
# Selección de columnas según el perfil
# --------------------------------------------------------------------------
@dataclass
class ColumnSelection:
    """Columnas que el algoritmo usará, agrupadas por rol, y las que el perfil deja fuera."""

    numeric: list[str] = field(default_factory=list)
    nominal: list[str] = field(default_factory=list)
    ordinal: list[str] = field(default_factory=list)
    excluded: list[dict] = field(default_factory=list)   # [{column, role, reason}]

    @property
    def used(self) -> list[str]:
        return self.numeric + self.ordinal + self.nominal


def select_columns(profile: PreparationProfile, roles: ColumnRoles) -> ColumnSelection:
    """Decide qué columnas usa el algoritmo (sin tocar los datos)."""
    name = ALGORITHMS[profile.algorithm].display_name
    sel = ColumnSelection()
    groups = (
        ("numeric", "numérica", roles.numeric, profile.include_numeric, sel.numeric),
        ("ordinal", "ordinal", roles.ordinal, profile.include_ordinal, sel.ordinal),
        ("categorical", "categórica", roles.categorical, profile.include_categorical, sel.nominal),
    )
    for role, label, columns, included, target in groups:
        for col in columns:
            if included:
                target.append(col)
            else:
                sel.excluded.append({
                    "column": col, "role": role,
                    "reason": f"El perfil de {name} no usa variables {label}s "
                              f"(include_{'categorical' if role == 'categorical' else role}: false)."})
    if not sel.used:
        raise PreparationError(
            f"{name}: tras aplicar su perfil de preparación no queda ninguna columna para modelar. "
            "Revisa include_numeric / include_categorical / include_ordinal o los roles de columna.")
    return sel


def check_input_data(df: pd.DataFrame, sel: ColumnSelection) -> None:
    """Comprobaciones mínimas antes de preparar. No repara nada: solo detiene con un mensaje claro."""
    missing = [c for c in sel.used if c not in df.columns]
    if missing:
        raise PreparationError(f"Faltan columnas necesarias: {', '.join(missing)}.")

    for col in sel.numeric:
        s = df[col]
        if not (pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s)):
            raise PreparationError(
                f"La columna numérica '{col}' no es numérica (tipo '{s.dtype}'). Esta plantilla no "
                "convierte texto a número: corrígelo en preproc_template.")
        if np.isinf(s.to_numpy(dtype="float64", na_value=np.nan)).any():
            raise PreparationError(f"La columna '{col}' contiene valores infinitos (trátalos en preproc_template).")
    for col in sel.used:
        n_nan = int(df[col].isna().sum())
        if n_nan:
            raise PreparationError(
                f"La columna '{col}' tiene {n_nan} valor(es) faltante(s). Esta plantilla no imputa: "
                "trátalos en preproc_template o excluye la columna.")


# --------------------------------------------------------------------------
# Comportamiento común de todos los preparadores
# --------------------------------------------------------------------------
class BasePreparer:
    """Métodos comunes: esquema de columnas y comprobación de que ya se ajustó."""

    is_fitted_ = False

    def _require_fitted(self) -> None:
        if not self.is_fitted_:
            raise PreparationError("El preparador aún no se ajustó: llama primero a fit() con los datos de entrenamiento.")

    def check_schema(self, df: pd.DataFrame) -> None:
        """Verifica que `df` tiene las columnas (y tipos numéricos) con las que se entrenó."""
        missing = [c for c in self.schema_ if c not in df.columns]
        if missing:
            raise PreparationError(f"Faltan columnas respecto al entrenamiento: {', '.join(missing)}.")
        for col, info in self.schema_.items():
            if info["role"] == "numeric" and not (pd.api.types.is_numeric_dtype(df[col])
                                                   or pd.api.types.is_bool_dtype(df[col])):
                raise PreparationError(f"La columna '{col}' era numérica al entrenar y ahora no lo es.")

    def fit_transform(self, df: pd.DataFrame):
        return self.fit(df).transform(df)

    def get_feature_names_out(self) -> list[str]:
        """Nombres de las columnas preparadas. ¡Pueden contener etiquetas de categorías!"""
        self._require_fitted()
        return list(self.feature_names_)


# --------------------------------------------------------------------------
# Preparador de matrices numéricas
# --------------------------------------------------------------------------
class MatrixPreparer(BasePreparer):
    """Prepara los datos como matriz numérica (NumPy o dispersa) para un algoritmo."""

    def __init__(self, profile: PreparationProfile, roles: ColumnRoles, max_dense_gb: float = 2.0):
        self.profile = profile
        self.algorithm = profile.algorithm
        self.selection = select_columns(profile, roles)
        self.ordinal_orders = {c: roles.ordinal_orders[c] for c in self.selection.ordinal}
        self.max_dense_gb = max_dense_gb
        self._role_of = {c: r for r, cols in (("numeric", self.selection.numeric),
                                              ("ordinal", self.selection.ordinal),
                                              ("categorical", self.selection.nominal)) for c in cols}
        self.is_fitted_ = False

    # ------------------------------------------------------------ construcción
    def _onehot_columns(self) -> list[str]:
        sel, p = self.selection, self.profile
        return sel.nominal + (sel.ordinal if p.ordinal_treatment == "onehot" else [])

    def _rank_columns(self) -> list[str]:
        return self.selection.ordinal if self.profile.ordinal_treatment == "rank" else []

    def _scaler_steps(self, weight: float | None = None) -> list:
        steps = []
        scaler = make_scaler(self.profile.numeric_scaling)
        if scaler is not None:
            steps.append(("scale", scaler))
        if weight is not None:
            steps.append(("weight", ScaleBy(weight)))
        return steps

    def _build_column_transformer(self) -> tuple[ColumnTransformer, dict[str, list[str]]]:
        """Devuelve el ColumnTransformer y, por cada bloque, las columnas de origen."""
        p = self.profile
        weights = p.weights
        blocks: list[tuple[str, object, list[str]]] = []
        origin: dict[str, list[str]] = {}

        def add(name, transformer, cols):
            blocks.append((name, transformer, cols))
            origin[name] = cols

        # Numéricas: las que no tienen peso van juntas; las ponderadas, una a una.
        plain = [c for c in self.selection.numeric if c not in weights]
        if plain:
            steps = self._scaler_steps()
            add("numeric", Pipeline(steps) if steps else "passthrough", plain)
        for j, col in enumerate(c for c in self.selection.numeric if c in weights):
            add(f"numeric_w{j}", Pipeline(self._scaler_steps(weights[col])), [col])

        # Ordinales como posición (rango) en el orden declarado.
        ranks = self._rank_columns()
        plain_ord = [c for c in ranks if c not in weights]
        if plain_ord:
            add("ordinal", Pipeline([("rank", DeclaredOrderEncoder({c: self.ordinal_orders[c] for c in plain_ord}))]
                                    + self._scaler_steps()), plain_ord)
        for j, col in enumerate(c for c in ranks if c in weights):
            add(f"ordinal_w{j}", Pipeline([("rank", DeclaredOrderEncoder({col: self.ordinal_orders[col]}))]
                                          + self._scaler_steps(weights[col])), [col])

        # Nominales (y ordinales tratados como nominales): un One-Hot por variable.
        for i, col in enumerate(self._onehot_columns()):
            encoder = make_onehot_encoder(p.handle_unknown, p.min_frequency, p.max_categories)
            transformer = Pipeline([("onehot", encoder), ("weight", ScaleBy(weights[col]))]) \
                if col in weights else encoder
            add(f"onehot_{i}", transformer, [col])

        # sparse_threshold=0 -> siempre densa; 1.0 -> dispersa cuando hay One-Hot.
        threshold = 0.0 if p.needs_dense else 1.0
        ct = ColumnTransformer(blocks, remainder="drop", sparse_threshold=threshold,
                               verbose_feature_names_out=True)
        return ct, origin

    # ------------------------------------------------------------------- fit
    def fit(self, df: pd.DataFrame) -> "MatrixPreparer":
        """Aprende la preparación SOLO con `df` (entrenamiento). No modifica `df`."""
        sel, p = self.selection, self.profile
        check_input_data(df, sel)
        unknown_w = [c for c in p.weights if c not in df.columns]
        if unknown_w:
            raise PreparationError(f"preparation.weights menciona columnas inexistentes: {', '.join(unknown_w)}.")
        check_onehot_cardinality(df, self._onehot_columns(), p.max_onehot_categories)

        ct, origin = self._build_column_transformer()
        ct.fit(df)
        names_out = [str(n) for n in ct.get_feature_names_out()]
        n_features = len(names_out)

        if p.needs_dense:
            dense_gb = len(df) * n_features * BYTES_PER_FLOAT / GB
            if dense_gb > self.max_dense_gb:
                raise PreparationError(
                    f"La matriz densa necesaria ocuparía ≈{dense_gb:.2f} GB (límite "
                    f"{self.max_dense_gb} GB, validation.max_dense_matrix_gb). Reduce columnas/categorías "
                    "o sube el límite si tu equipo tiene memoria.")

        self.pipeline_ = Pipeline([("columns", ct)])
        self.feature_names_ = [n.split("__", 1)[1] for n in names_out]   # ¡pueden incluir categorías!
        self.feature_sources_ = self._map_sources(ct, origin)
        self.schema_ = {c: {"role": self._role_of[c], "dtype": str(df[c].dtype)} for c in sel.used}
        self.n_rows_fit_ = len(df)
        self.is_fitted_ = True
        self.trace = self._build_trace(df)
        return self

    @staticmethod
    def _map_sources(ct: ColumnTransformer, origin: dict[str, list[str]]) -> list[str]:
        sources: list[str] = [""] * sum(sl.stop - sl.start for name, sl in ct.output_indices_.items()
                                        if name in origin)
        for name, sl in ct.output_indices_.items():
            if name not in origin:                       # 'remainder' (vacío: remainder='drop')
                continue
            cols = origin[name]
            width = sl.stop - sl.start
            if len(cols) == width:                       # un escalador/codificador por columna
                sources[sl] = cols
            else:                                        # One-Hot: todas las salidas son de la misma variable
                sources[sl] = [cols[0]] * width
        return sources

    # -------------------------------------------------------------- transform
    def transform(self, df: pd.DataFrame):
        """Aplica la preparación aprendida (sin volver a aprender). No modifica `df`."""
        self._require_fitted()
        self.check_schema(df)
        check_input_data(df, self.selection)
        try:
            return self.pipeline_.transform(df)
        except ValueError as exc:
            # Los mensajes de scikit-learn pueden incluir valores de los registros: se descartan
            # (`from None` evita que reaparezcan en el traceback).
            if "unknown categories" in str(exc).lower():
                raise PreparationError(
                    "Hay categorías desconocidas que no existían al entrenar y handle_unknown='error'. "
                    "Usa handle_unknown: ignore o infrequent_if_exist si esperas categorías nuevas.") from None
            raise PreparationError(
                f"La transformación falló ({type(exc).__name__}). Revisa que los datos tengan la misma "
                "estructura que los de entrenamiento.") from None

    # ------------------------------------------------------------------ trace
    def _build_trace(self, df: pd.DataFrame) -> dict:
        p, sel = self.profile, self.selection
        per_column: dict[str, int] = {}
        for src in self.feature_sources_:
            per_column[src] = per_column.get(src, 0) + 1
        warnings: list[str] = []
        if sel.ordinal and p.ordinal_treatment == "rank":
            warnings.append("Las ordinales se codifican como posición (0, 1, 2...) en el orden declarado; "
                            "esto supone escalones igualmente espaciados.")
        if p.handle_unknown == "infrequent_if_exist" and p.min_frequency is None and p.max_categories is None:
            warnings.append("handle_unknown='infrequent_if_exist' sin min_frequency/max_categories: no se "
                            "forma grupo de infrecuentes, las categorías desconocidas quedan en 0.")
        ignored_w = [c for c in p.weights if c not in sel.used]
        if ignored_w:
            warnings.append(f"Pesos ignorados porque el perfil no usa esas columnas: {', '.join(ignored_w)}.")
        if p.requires_non_negative:
            warnings.append("El algoritmo exige datos no negativos: se comprueba sobre la matriz preparada.")
        return {
            "algorithm": self.algorithm,
            "display_name": ALGORITHMS[self.algorithm].display_name,
            "representation": p.representation,
            "profile": p.to_dict(),
            "columns_used": {"numeric": sel.numeric, "ordinal": sel.ordinal, "nominal": sel.nominal},
            "columns_excluded_for_algorithm": sel.excluded,
            "n_original_columns": len(sel.used),
            "n_resulting_columns": len(self.feature_names_),
            "features_per_column": per_column,
            "encoding": {
                "nominal": "onehot" if sel.nominal else None,
                "ordinal": p.ordinal_treatment if sel.ordinal else None,
                "handle_unknown": p.handle_unknown if self._onehot_columns() else None,
            },
            "scaling": p.numeric_scaling if (sel.numeric or self._rank_columns()) else None,
            "weights": {c: w for c, w in p.weights.items() if c in sel.used},
            "output": "sparse" if (not p.needs_dense and self._onehot_columns()) else "dense",
            "n_rows_fit": int(len(df)),
            "warnings": warnings,
            "versions": {k: v for k, v in get_library_versions().items()
                         if k in ("numpy", "pandas", "scipy", "scikit-learn")},
        }

    def check_non_negative(self, X) -> None:
        """Para NMF: detiene si la matriz preparada tiene valores negativos (no los corrige)."""
        data = X.data if hasattr(X, "data") and hasattr(X, "tocsr") else np.asarray(X)
        if (data < 0).any():
            raise PreparationError(
                f"{ALGORITHMS[self.algorithm].display_name} exige datos no negativos y la matriz preparada "
                "tiene valores negativos. No se corrigen en silencio: configura "
                "numeric_scaling: minmax para este algoritmo o excluye las columnas con negativos.")


# --------------------------------------------------------------------------
# Fábrica
# --------------------------------------------------------------------------
def make_preparer(algorithm: str, roles: ColumnRoles, settings: dict):
    """Crea el preparador adecuado para `algorithm` según su perfil efectivo.

    Lanza `ProfileError` si el perfil es incoherente y `PreparationError` si no
    queda ninguna columna utilizable.
    """
    profile = resolve_profile(algorithm, settings)
    max_dense = settings["validation"]["max_dense_matrix_gb"]
    if profile.representation == "matrix":
        return MatrixPreparer(profile, roles, max_dense_gb=max_dense)

    from src.preparation.adapters.kprototypes_adapter import MixedPreparer
    family = ALGORITHMS[algorithm].family
    params = (settings.get(family, {}).get(algorithm, {}) or {}).get("params", {}) or {}
    return MixedPreparer(profile, roles, gamma=params.get("gamma"), max_dense_gb=max_dense)

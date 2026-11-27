"""Adaptador para algoritmos de datos MIXTOS: K-Prototypes, K-Modes y distancia de Gower.

¿Por qué un adaptador y no el ColumnTransformer genérico?
---------------------------------------------------------
K-Prototypes (biblioteca `kmodes`) NO quiere las categóricas convertidas a One-Hot:
usa su propia medida de distancia para cada tipo de variable:

    distancia(a, b) = Σ (diferencia numérica)²  +  gamma × (nº de categorías distintas)
                      └──── parte numérica ────┘   └───────── parte categórica ──────┘

Por eso el adaptador:
1. identifica las columnas numéricas y las categóricas,
2. escala SOLO las numéricas (según el perfil),
3. deja las categóricas con sus etiquetas ORIGINALES (como texto),
4. construye la matriz mixta que exige la biblioteca (numéricas primero, categóricas
   después) e indica la posición (índices) de las categóricas,
5. fija el parámetro gamma,
6. mantiene el orden de las filas: la fila i de la matriz es la fila i de tu dataset.

El parámetro gamma
------------------
gamma controla el equilibrio entre ambas partes:
- gamma GRANDE  -> una categoría distinta "cuesta" mucho: mandan las categóricas.
- gamma PEQUEÑO -> mandan las numéricas.
Si no lo configuras (`clustering.kprototypes.params.gamma: null`), se estima con la
MISMA fórmula que usa `kmodes` internamente (verificada en kmodes 0.12.2):

    gamma = 0.5 × media de las desviaciones estándar de las columnas numéricas

calculada con los datos de entrenamiento y ya escalados. Con escalado "standard" cada
columna tiene desviación ≈ 1, así que gamma ≈ 0.5: una categoría distinta equivale a
medio punto de distancia al cuadrado. Es un punto de partida razonable, no una verdad:
conviene probar otros valores y mirar si los grupos resultantes tienen sentido.

Categorías desconocidas
-----------------------
Con `handle_unknown: ignore`, una categoría nueva se entrega tal cual y `kmodes` la trata
como distinta de cualquier valor aprendido (verificado en su código). Con `error` se detiene.

Este mismo adaptador prepara los datos para K-Modes (solo categóricas) y para la distancia
de Gower del jerárquico (numéricas SIN escalar + categóricas originales; la distancia
de Gower se calcula en la Fase 3).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

from src.preparation.build_pipeline import BasePreparer, check_input_data, select_columns
from src.preparation.categorical_encoding import DeclaredOrderEncoder
from src.preparation.column_roles import ColumnRoles
from src.preparation.errors import PreparationError
from src.preparation.numeric_scaling import make_scaler
from src.preparation.preparation_profiles import PreparationProfile
from src.utils.reproducibility import get_library_versions
from src.validation.algorithm_requirements import ALGORITHMS

GAMMA_FORMULA = "0.5 * media(desviacion_estandar de las numericas escaladas)"


@dataclass
class MixedData:
    """Matriz mixta lista para la biblioteca, con la información de sus columnas."""

    X: np.ndarray                    # object: [numéricas..., categóricas...]
    X_numeric: np.ndarray            # float64, forma (n, n_numéricas)
    X_categorical: np.ndarray        # object (texto), forma (n, n_categóricas)
    numeric_columns: list[str]
    categorical_columns: list[str]
    categorical_indices: list[int]   # posiciones de las categóricas dentro de X

    def __len__(self) -> int:
        return self.X.shape[0]


class MixedPreparer(BasePreparer):
    """Prepara datos mixtos conservando las categorías originales."""

    def __init__(self, profile: PreparationProfile, roles: ColumnRoles, gamma: float | None = None,
                 max_dense_gb: float = 2.0):
        self.profile = profile
        self.algorithm = profile.algorithm
        self.selection = select_columns(profile, roles)
        self.ordinal_orders = {c: roles.ordinal_orders[c] for c in self.selection.ordinal}
        self.max_dense_gb = max_dense_gb
        self.gamma_config = gamma
        sel = self.selection

        # Qué columnas van a la parte numérica y cuáles a la categórica.
        ordinal_as_rank = profile.ordinal_treatment == "rank"
        self.numeric_columns = sel.numeric + (sel.ordinal if ordinal_as_rank else [])
        self.rank_columns = sel.ordinal if ordinal_as_rank else []
        self.categorical_columns = sel.nominal + ([] if ordinal_as_rank else sel.ordinal)

        used_weights = [c for c in profile.weights if c in sel.used]
        if used_weights:
            raise PreparationError(
                f"{ALGORITHMS[self.algorithm].display_name} no admite pesos por variable "
                f"(preparation.weights: {', '.join(used_weights)}). El equilibrio entre numéricas y "
                "categóricas se controla con gamma.")
        if profile.handle_unknown not in ("ignore", "error"):
            raise PreparationError("En datos mixtos handle_unknown solo admite 'ignore' o 'error'.")
        if self.algorithm == "kprototypes":
            if not self.numeric_columns or not self.categorical_columns:
                raise PreparationError(
                    "K-Prototypes necesita al menos una columna numérica y una categórica tras aplicar "
                    "su perfil de preparación.")
            if gamma is not None and not (isinstance(gamma, (int, float)) and not isinstance(gamma, bool)
                                          and gamma > 0):
                raise PreparationError("gamma debe ser un número mayor que 0 (o null para estimarlo).")
        self._role_of = {**{c: "numeric" for c in sel.numeric}, **{c: "ordinal" for c in sel.ordinal},
                         **{c: "categorical" for c in sel.nominal}}
        self.is_fitted_ = False

    # ------------------------------------------------------------------- fit
    def _build_numeric_transformer(self) -> ColumnTransformer | None:
        if not self.numeric_columns:
            return None
        scaler = make_scaler(self.profile.numeric_scaling)
        scale_steps = [("scale", scaler)] if scaler is not None else []
        blocks = []
        plain = self.selection.numeric
        if plain:
            blocks.append(("numeric", Pipeline(scale_steps) if scale_steps else "passthrough", plain))
        if self.rank_columns:
            rank_encoder = DeclaredOrderEncoder({c: self.ordinal_orders[c] for c in self.rank_columns})
            blocks.append(("ordinal", Pipeline([("rank", rank_encoder)] + [
                (n, make_scaler(self.profile.numeric_scaling)) for n, _ in scale_steps]), self.rank_columns))
        return ColumnTransformer(blocks, remainder="drop", sparse_threshold=0.0)

    def fit(self, df: pd.DataFrame) -> "MixedPreparer":
        """Aprende escalado y categorías SOLO con `df` (entrenamiento). No modifica `df`."""
        check_input_data(df, self.selection)
        self.numeric_transformer_ = self._build_numeric_transformer()
        x_num = self._numeric_matrix(df, fit=True)

        self.categories_ = {c: sorted(set(df[c].astype(str))) for c in self.categorical_columns}

        # gamma (solo K-Prototypes)
        self.gamma_ = None
        self.gamma_source_ = None
        if self.algorithm == "kprototypes":
            if self.gamma_config is not None:
                self.gamma_, self.gamma_source_ = float(self.gamma_config), "configured"
            else:
                self.gamma_ = float(0.5 * np.mean(x_num.std(axis=0)))
                self.gamma_source_ = "estimated"
                if not self.gamma_ > 0:
                    raise PreparationError(
                        "No se pudo estimar gamma (las numéricas no varían). Revisa que las columnas "
                        "numéricas no sean constantes o configura gamma manualmente.")

        self.feature_names_ = self.numeric_columns + self.categorical_columns
        self.feature_sources_ = list(self.feature_names_)
        self.schema_ = {c: {"role": self._role_of[c], "dtype": str(df[c].dtype)} for c in self.selection.used}
        self.n_rows_fit_ = len(df)
        self.is_fitted_ = True
        self.trace = self._build_trace(df)
        return self

    # ------------------------------------------------------------- transform
    def _numeric_matrix(self, df: pd.DataFrame, fit: bool = False) -> np.ndarray:
        if self.numeric_transformer_ is None:
            return np.empty((len(df), 0), dtype=np.float64)
        matrix = self.numeric_transformer_.fit_transform(df) if fit else self.numeric_transformer_.transform(df)
        return np.asarray(matrix, dtype=np.float64)

    def transform(self, df: pd.DataFrame) -> MixedData:
        """Construye la matriz mixta con lo aprendido en `fit`. No modifica `df`."""
        self._require_fitted()
        self.check_schema(df)
        check_input_data(df, self.selection)

        x_num = self._numeric_matrix(df)
        x_cat = (df[self.categorical_columns].astype(str).to_numpy(dtype=object)
                 if self.categorical_columns else np.empty((len(df), 0), dtype=object))

        if self.profile.handle_unknown == "error":
            for j, col in enumerate(self.categorical_columns):
                n_unknown = int((~pd.Series(x_cat[:, j]).isin(self.categories_[col])).sum())
                if n_unknown:
                    raise PreparationError(
                        f"La columna '{col}' tiene {n_unknown} fila(s) con categorías que no existían al "
                        "entrenar y handle_unknown='error'. Usa 'ignore' si esperas categorías nuevas.")

        n_num = x_num.shape[1]
        x = np.empty((len(df), n_num + x_cat.shape[1]), dtype=object)
        x[:, :n_num] = x_num
        x[:, n_num:] = x_cat
        return MixedData(
            X=x, X_numeric=x_num, X_categorical=x_cat,
            numeric_columns=list(self.numeric_columns),
            categorical_columns=list(self.categorical_columns),
            categorical_indices=list(range(n_num, n_num + x_cat.shape[1])),
        )

    def count_unknown_categories(self, df: pd.DataFrame) -> dict[str, int]:
        """Recuento (no valores) de filas con categorías no vistas al entrenar, por columna."""
        self._require_fitted()
        return {c: int((~df[c].astype(str).isin(self.categories_[c])).sum()) for c in self.categorical_columns}

    # ------------------------------------------------------------------ trace
    def _build_trace(self, df: pd.DataFrame) -> dict:
        p, sel = self.profile, self.selection
        warnings: list[str] = []
        if self.rank_columns:
            warnings.append("Las ordinales se usan como posición (0, 1, 2...) en la parte numérica; esto "
                            "supone escalones igualmente espaciados.")
        if p.representation == "raw_mixed":
            warnings.append("Datos sin transformar para la distancia de Gower (se calcula en la Fase 3).")
        trace = {
            "algorithm": self.algorithm,
            "display_name": ALGORITHMS[self.algorithm].display_name,
            "representation": p.representation,
            "profile": p.to_dict(),
            "columns_used": {"numeric": self.numeric_columns, "categorical": self.categorical_columns},
            "columns_excluded_for_algorithm": sel.excluded,
            "n_original_columns": len(sel.used),
            "n_resulting_columns": len(self.feature_names_),
            "n_categories_per_column": {c: len(v) for c, v in self.categories_.items()},
            "categorical_indices": list(range(len(self.numeric_columns), len(self.feature_names_))),
            "encoding": {"categorical": "original (sin codificar)",
                         "ordinal": p.ordinal_treatment if sel.ordinal else None,
                         "handle_unknown": p.handle_unknown},
            "scaling": p.numeric_scaling if self.numeric_columns else None,
            "output": "mixed_object_array",
            "n_rows_fit": int(len(df)),
            "warnings": warnings,
            "versions": {k: v for k, v in get_library_versions().items()
                         if k in ("numpy", "pandas", "scikit-learn", "kmodes")},
        }
        if self.algorithm == "kprototypes":
            trace["gamma"] = {"value": self.gamma_, "source": self.gamma_source_,
                              "formula": GAMMA_FORMULA if self.gamma_source_ == "estimated" else None}
        return trace

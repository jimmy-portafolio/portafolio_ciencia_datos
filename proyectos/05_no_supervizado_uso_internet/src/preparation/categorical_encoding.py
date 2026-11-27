"""Codificación de variables categóricas.

Los algoritmos de la mayoría de bibliotecas solo entienden números. Hay dos formas
de convertir una categoría en número, y NO son intercambiables:

One-Hot (variables NOMINALES, sin orden)
    "La Paz", "Oruro", "Potosí"  ->  tres columnas 0/1.
    Cada categoría queda a la misma distancia de las demás. Inconveniente: una
    variable con 300 categorías genera 300 columnas (por eso existe el límite
    `max_onehot_categories` y la plantilla se detiene pidiendo tu decisión).

Rango según orden declarado (variables ORDINALES)
    "Primaria" < "Secundaria" < "Técnico"  ->  0, 1, 2.
    SOLO se usa con el orden que tú declaras en `preparation.ordinal_orders`.
    Supone escalones igualmente espaciados; si no lo crees, usa
    `ordinal_treatment: onehot`.

Nunca se codifica una variable nominal con enteros arbitrarios (0, 1, 2...), porque
eso inventaría un orden que no existe y distorsionaría las distancias.

Categorías desconocidas (`handle_unknown`)
    Una categoría desconocida es la que aparece al aplicar el modelo a datos nuevos
    pero no existía al entrenar.
    - ``ignore``  : todas sus columnas One-Hot valen 0. No falla; la observación
                    queda "sin categoría" en esa variable.
    - ``error``   : se detiene. Más seguro si no esperas categorías nuevas.
    - ``infrequent_if_exist`` : las categorías raras (definidas por `min_frequency`
                    o `max_categories`) se agrupan en una sola columna y las
                    desconocidas caen en ese grupo. SOLO ocurre si TÚ configuras
                    esos umbrales: nunca se agrupa automáticamente.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import OneHotEncoder

from src.preparation.errors import PreparationError


def make_onehot_encoder(handle_unknown: str, min_frequency, max_categories) -> OneHotEncoder:
    """Crea un OneHotEncoder con la política de categorías desconocidas indicada.

    Siempre produce salida dispersa; la conversión a densa (si el algoritmo la
    necesita) se hace después, comprobando antes la memoria.
    """
    return OneHotEncoder(
        handle_unknown=handle_unknown,
        min_frequency=min_frequency,
        max_categories=max_categories,
        sparse_output=True,
        dtype=np.float64,
    )


class DeclaredOrderEncoder(BaseEstimator, TransformerMixin):
    """Codifica ordinales como su posición (0, 1, 2...) en el orden DECLARADO.

    Parámetros
    ----------
    orders:
        ``{columna: [categoría_menor, ..., categoría_mayor]}``. Se compara por texto
        (igual que la validación de la Fase 1).

    Una categoría que no figura en el orden declarado provoca un error (también al
    transformar datos nuevos): no se inventa su posición. Los mensajes de error no
    incluyen valores de los registros.
    """

    def __init__(self, orders: dict | None = None):
        self.orders = orders

    def _ranks(self) -> dict[str, dict[str, int]]:
        return {col: {str(v): i for i, v in enumerate(order)} for col, order in (self.orders or {}).items()}

    def fit(self, X, y=None):
        X = self._as_frame(X)
        self._check_known(X)
        self.columns_ = list(X.columns)
        self.n_features_in_ = len(self.columns_)
        return self

    def transform(self, X):
        X = self._as_frame(X)
        self._check_known(X)
        ranks = self._ranks()
        out = np.empty((len(X), X.shape[1]), dtype=np.float64)
        for j, col in enumerate(X.columns):
            out[:, j] = X[col].astype(str).map(ranks[col]).to_numpy(dtype=np.float64)
        return out

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features if input_features is not None else self.columns_, dtype=object)

    # ------------------------------------------------------------------ interno
    @staticmethod
    def _as_frame(X) -> pd.DataFrame:
        if not isinstance(X, pd.DataFrame):
            raise PreparationError("La codificación ordinal necesita un DataFrame con nombres de columna.")
        return X

    def _check_known(self, X: pd.DataFrame) -> None:
        ranks = self._ranks()
        for col in X.columns:
            if col not in ranks:
                raise PreparationError(f"La columna ordinal '{col}' no tiene orden declarado.")
            if X[col].isna().any():
                raise PreparationError(f"La columna ordinal '{col}' tiene valores faltantes.")
            unknown = ~X[col].astype(str).isin(ranks[col])
            if unknown.any():
                raise PreparationError(
                    f"La columna ordinal '{col}' tiene {int(unknown.sum())} fila(s) con categorías que "
                    "no figuran en el orden declarado en preparation.ordinal_orders. "
                    "No se inventa su posición.")


def check_onehot_cardinality(df: pd.DataFrame, columns: list[str], max_categories: int) -> None:
    """Detiene la preparación si una variable generaría demasiadas columnas One-Hot.

    No agrupa categorías por su cuenta: la decisión es tuya (excluir la columna,
    subir el límite, usar otra codificación o agrupar en `preproc_template`).
    """
    too_many = {c: int(df[c].nunique(dropna=True)) for c in columns
                if df[c].nunique(dropna=True) > max_categories}
    if too_many:
        detail = ", ".join(f"'{c}' ({n} categorías)" for c, n in too_many.items())
        raise PreparationError(
            f"One-Hot generaría demasiadas columnas (límite {max_categories}): {detail}. "
            "Decide qué hacer: excluir la columna (columns.excluded), subir "
            "preparation.defaults.max_onehot_categories, o agrupar categorías en preproc_template. "
            "Esta plantilla no agrupa categorías automáticamente.")

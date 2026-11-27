"""Escalado de variables numéricas.

¿Por qué escalar?
-----------------
Muchos algoritmos comparan observaciones con distancias. Si una variable está en
miles (sueldo en Bs.) y otra en decenas (edad), el sueldo "pesa" muchísimo más
solo por su unidad. Escalar pone las variables en una escala comparable.

| Escalador | Qué hace                                              | Cuándo conviene |
|-----------|-------------------------------------------------------|-----------------|
| standard  | resta la media y divide por la desviación estándar    | caso general (K-means, PCA, DBSCAN...) |
| minmax    | lleva cada variable al rango [0, 1]                   | se necesitan valores no negativos (NMF) |
| robust    | resta la mediana y divide por el rango intercuartílico| hay valores extremos legítimos |
| none      | no escala                                             | algoritmos basados en árboles, o ya comparables |

IMPORTANTE (sin fuga de información): el escalador se AJUSTA (`fit`) solo con
los datos de entrenamiento y luego se APLICA (`transform`) a los datos de prueba
o nuevos. Nunca se ajusta con datos de prueba.
"""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler


def make_scaler(name: str):
    """Crea el escalador de scikit-learn. Devuelve ``None`` si `name` es 'none'.

    `with_mean=True` (centrar) es seguro porque la parte numérica siempre es
    densa: las columnas dispersas (One-Hot) nunca pasan por el escalador.
    """
    if name == "standard":
        return StandardScaler()
    if name == "minmax":
        return MinMaxScaler()
    if name == "robust":
        return RobustScaler()
    if name == "none":
        return None
    raise ValueError(f"Escalador desconocido: {name!r}")


class ScaleBy(BaseEstimator, TransformerMixin):
    """Multiplica todas las columnas por un peso (importancia relativa de una variable).

    Un peso de 2 hace que la variable influya aproximadamente el doble en las
    distancias; 0.5, la mitad. Funciona con matrices densas y dispersas.
    """

    def __init__(self, weight: float = 1.0):
        self.weight = weight

    def fit(self, X, y=None):
        if not (isinstance(self.weight, (int, float)) and self.weight > 0):
            raise ValueError("El peso de una variable debe ser un número mayor que 0.")
        # Un atributo terminado en "_" le indica a scikit-learn que el paso ya está ajustado
        # (sin él, un Pipeline lanzaría NotFittedError aunque este paso no aprenda nada).
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        if hasattr(X, "multiply"):          # matriz dispersa
            return X.multiply(self.weight).tocsr()
        return np.asarray(X, dtype=float) * self.weight

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features, dtype=object)


class ToDense(BaseEstimator, TransformerMixin):
    """Convierte una matriz dispersa en densa (para algoritmos que no admiten dispersas)."""

    def fit(self, X, y=None):
        self.n_features_in_ = X.shape[1]   # marca el paso como ajustado (ver ScaleBy)
        return self

    def transform(self, X):
        return X.toarray() if hasattr(X, "toarray") else np.asarray(X)

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features, dtype=object)

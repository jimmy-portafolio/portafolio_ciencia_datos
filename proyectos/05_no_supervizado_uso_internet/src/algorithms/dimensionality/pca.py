"""PCA — Análisis de Componentes Principales.

Idea en una frase
-----------------
Encuentra nuevas direcciones (componentes) que recogen la mayor variación posible de los datos, ordenadas de
más a menos importante, y representa cada observación con las primeras *k* de ellas.

Matemática
----------
Se centra la matriz (se resta la media de cada columna): ``X_c = X − media``. Su descomposición en valores
singulares es ``X_c = U · S · Vᵀ``. Las filas de ``Vᵀ`` son los **componentes** (direcciones ortogonales entre
sí), la coordenada de cada observación es ``Z = X_c · V`` y la **varianza explicada** por el componente *i* es
``λᵢ = sᵢ² / (n − 1)``. La **proporción** es ``λᵢ / Σ λ`` (suma sobre todos los componentes posibles).

Por qué importa la escala
-------------------------
PCA busca varianza: una variable medida en miles pesa más que una medida en unidades. Por eso el perfil
escala las numéricas (`standard`) antes. PCA centra los datos él mismo.

Reconstrucción
--------------
Con *k* componentes se reconstruye ``X̂ = Z · V_k + media``; el **error de reconstrucción** mide cuánta
información se perdió (se calcula en el espacio de la matriz preparada, no en unidades originales).

Cuándo sirve / cuándo no
------------------------
Sirve para resumir variables numéricas correlacionadas, quitar redundancia y dibujar en 2D/3D. Es **lineal**:
no captura curvas ni estructuras no lineales. No es un método para datos categóricos mixtos: con columnas
One-Hot las "componentes" mezclan indicadores 0/1 y se interpretan peor (por eso el perfil por defecto usa
solo numéricas).

Datos nuevos: sí (`transform` e `inverse_transform`). Matrices dispersas: solo con los solvers `arpack` y
`covariance_eigh` (`auto` elige uno compatible).
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, PreparedData
from src.algorithms.dimensionality.base import DimensionalityAlgorithm


class PCAReduction(DimensionalityAlgorithm):
    name = "pca"
    linear = True
    mixed_data_warning = ("Se incluyeron categóricas One-Hot en PCA: no es un método especializado en datos "
                          "categóricos y las componentes mezclan indicadores 0/1 con variables continuas.")
    reading_notes = (
        "Cada componente es una combinación lineal de las variables preparadas; los pesos (cargas) están en "
        "`loadings.csv`. El signo de un componente es arbitrario: lo que importa es la relación entre variables.",
        "La varianza explicada dice cuánta variación de los datos preparados recoge cada componente; no dice "
        "que esa variación sea la importante para tu objetivo.",
    )
    capabilities = Capabilities(
        has_predict=False, has_transform=True, only_fit_predict=False, needs_refit=False, reusable=True,
        has_inverse_transform=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada (mismas columnas y escalado). "
                     "Los componentes no se actualizan: si cambia la población conviene reajustar. "
                     "inverse_transform reconstruye en el espacio preparado (escalado), no en unidades originales."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.decomposition import PCA
        model = PCA(**params).fit(prepared.X)
        embedding = model.transform(prepared.X)
        extra = {
            "explained_variance_ratio": np.asarray(model.explained_variance_ratio_),
            "explained_variance": np.asarray(model.explained_variance_),
            "singular_values": np.asarray(model.singular_values_),
            "components": np.asarray(model.components_),
            "n_components_effective": int(model.n_components_),
        }
        notes = []
        if params.get("whiten"):
            notes.append("whiten=true: cada componente se reescala a varianza 1; las distancias entre observaciones "
                         "en la representación ya no reflejan la importancia de cada componente.")
        return model, embedding, extra, notes

    @classmethod
    def transform_prepared(cls, model, prepared_new) -> np.ndarray:
        return np.asarray(model.transform(prepared_new))

    @classmethod
    def inverse_prepared(cls, model, embedding):
        return model.inverse_transform(embedding)

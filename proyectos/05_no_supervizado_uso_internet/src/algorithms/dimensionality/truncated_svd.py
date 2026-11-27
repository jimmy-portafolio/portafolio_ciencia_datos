"""TruncatedSVD — descomposición en valores singulares truncada.

Idea en una frase
-----------------
Como PCA, pero **sin centrar** los datos, por lo que funciona directamente con matrices dispersas (por ejemplo
muchas columnas One-Hot) sin volverlas densas.

Matemática
----------
Aproxima ``X ≈ U_k · S_k · V_kᵀ`` con los *k* mayores valores singulares, **sin restar la media**. La
coordenada de cada observación es ``Z = X · V_k``. Cuando los datos ya están centrados (media 0 por columna)
el resultado coincide con PCA; si no lo están, el primer componente suele capturar la "posición media" de los
datos y no su variación.

Varianza explicada
------------------
scikit-learn calcula la proporción de cada componente como ``var(Z_i) / Σ var(columnas de X)``: la varianza de
las coordenadas proyectadas dividida por la suma de las varianzas de las columnas. Como no hay centrado, estas
proporciones **no son idénticas** a las de PCA con los mismos datos.

Cuándo sirve / cuándo no
------------------------
Sirve para matrices grandes y dispersas (One-Hot, conteos, texto) y como alternativa a PCA cuando centrar
destruiría la dispersión. Con datos densos y centrables, PCA es la opción más habitual. Es lineal.

Solvers: ``randomized`` (por defecto; ``n_components`` ≤ nº de columnas) y ``arpack``
(``n_components`` < min(filas, columnas)).

Datos nuevos: sí (`transform` e `inverse_transform`).
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, PreparedData
from src.algorithms.dimensionality.base import DimensionalityAlgorithm


class TruncatedSVDReduction(DimensionalityAlgorithm):
    name = "truncated_svd"
    linear = True
    reading_notes = (
        "No se centran los datos: si las columnas no tienen media 0, el primer componente puede reflejar sobre "
        "todo la posición media. El perfil por defecto escala con `standard` (media 0 en las numéricas).",
        "La proporción de varianza sigue la definición de scikit-learn (ver docstring del módulo); no es igual "
        "que la de PCA.",
    )
    capabilities = Capabilities(
        has_predict=False, has_transform=True, only_fit_predict=False, needs_refit=False, reusable=True,
        has_inverse_transform=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada. Los componentes no se "
                     "actualizan. inverse_transform reconstruye en el espacio preparado, no en unidades originales."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.decomposition import TruncatedSVD
        model = TruncatedSVD(**params)
        embedding = model.fit_transform(prepared.X)
        extra = {
            "explained_variance_ratio": np.asarray(model.explained_variance_ratio_),
            "explained_variance": np.asarray(model.explained_variance_),
            "singular_values": np.asarray(model.singular_values_),
            "components": np.asarray(model.components_),
        }
        return model, embedding, extra, []

    @classmethod
    def transform_prepared(cls, model, prepared_new) -> np.ndarray:
        return np.asarray(model.transform(prepared_new))

    @classmethod
    def inverse_prepared(cls, model, embedding):
        return model.inverse_transform(embedding)

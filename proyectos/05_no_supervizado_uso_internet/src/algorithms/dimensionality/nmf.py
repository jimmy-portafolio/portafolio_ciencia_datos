"""NMF — Factorización de Matrices No Negativas.

Idea en una frase
-----------------
Descompone cada observación como una **suma de partes** (componentes) con pesos no negativos: nada se
"resta", solo se suma, lo que suele dar componentes más fáciles de interpretar.

Matemática
----------
Busca dos matrices ``W`` (n x k) y ``H`` (k x p) con todos sus valores ≥ 0 tales que ``X ≈ W · H``,
minimizando el error de Frobenius ``‖X − W·H‖²`` (por defecto, solver ``cd`` y pérdida ``frobenius``). Las
filas de ``H`` son los componentes ("partes") y cada fila de ``W`` es la representación reducida de una
observación. El problema no es convexo: el resultado depende de la inicialización (`init`) y de la semilla.

Requisito
---------
**La matriz debe ser no negativa.** La plantilla lo comprueba al preparar los datos y, si hay negativos,
detiene SOLO a NMF con un mensaje claro: no los corrige en silencio. Un escalado que genere negativos
(`standard`) no es válido; si el escalado es necesario, `minmax` (0 a 1) debe configurarse de forma explícita
en `preparation.algorithms.nmf.numeric_scaling`.

Cuándo sirve / cuándo no
------------------------
Sirve con datos naturalmente no negativos (conteos, cantidades, intensidades, indicadores 0/1) cuando se
quiere interpretar componentes como "perfiles" aditivos. Sensible a la escala de las columnas. No hay
"varianza explicada" propiamente dicha: la medida de calidad es el error de reconstrucción.

Datos nuevos: sí (`transform` calcula ``W`` con ``H`` fijo; los datos nuevos también deben ser ≥ 0).
Verificado: transformar de nuevo los datos de entrenamiento NO reproduce exactamente la representación obtenida
al ajustar (diferencias del orden de 1e-4 en el ejemplo), porque `transform` vuelve a resolver los pesos con
los componentes fijos y una tolerancia propia. Es una aproximación muy cercana, no una igualdad.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, PreparedData
from src.algorithms.dimensionality.base import DimensionalityAlgorithm


class NMFReduction(DimensionalityAlgorithm):
    name = "nmf"
    linear = True
    reading_notes = (
        "Cada componente es un perfil aditivo de variables (pesos ≥ 0): una observación se aproxima como suma de "
        "componentes ponderados. Los pesos más altos indican qué variables forman ese componente.",
        "NMF no tiene varianza explicada: la calidad se mide con el error de reconstrucción.",
        "El resultado depende de la inicialización y de la semilla (problema no convexo).",
    )
    capabilities = Capabilities(
        has_predict=False, has_transform=True, only_fit_predict=False, needs_refit=False, reusable=True,
        has_inverse_transform=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada y ser NO negativos (si no, "
                     "se detiene con un error; no se corrigen). transform ajusta los pesos con los componentes "
                     "fijos (re-solución numérica: coincide con la representación de entrenamiento solo de forma "
                     "aproximada); los componentes no se actualizan."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.decomposition import NMF
        model = NMF(**params)
        embedding = model.fit_transform(prepared.X)
        extra = {
            "components": np.asarray(model.components_),
            "library_reconstruction_err": float(model.reconstruction_err_),
            "n_iter": int(model.n_iter_),
        }
        # Si no converge, scikit-learn emite un ConvergenceWarning que `fit` registra en los avisos.
        return model, embedding, extra, []

    @classmethod
    def transform_prepared(cls, model, prepared_new) -> np.ndarray:
        return np.asarray(model.transform(prepared_new))

    @classmethod
    def inverse_prepared(cls, model, embedding):
        return model.inverse_transform(embedding)

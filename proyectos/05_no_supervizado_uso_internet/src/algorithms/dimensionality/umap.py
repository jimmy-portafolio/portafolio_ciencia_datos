"""UMAP — Uniform Manifold Approximation and Projection (biblioteca opcional `umap-learn`).

Idea en una frase
-----------------
Construye un grafo de vecinos cercanos y busca una representación de pocas dimensiones que conserve esa
estructura de vecindad. Suele dibujar la estructura local de forma parecida a t-SNE y tiende a conservar algo
mejor la estructura global, aunque no se debe confiar ciegamente en las distancias del dibujo.

Matemática (resumen)
--------------------
Para cada punto toma sus ``n_neighbors`` vecinos más cercanos y les asigna pesos (conjunto simplicial difuso).
Después ajusta la posición de los puntos en pocas dimensiones minimizando la entropía cruzada entre el grafo
original y el del dibujo. ``min_dist`` controla cuán juntos pueden quedar los puntos en el dibujo.

Parámetros clave
----------------
``n_neighbors`` (pocos = estructura más local; muchos = más global; debe ser menor que el número de filas),
``min_dist``, ``n_components`` y ``metric``. La plantilla solo habilita métricas de distancia estándar
(euclidean, manhattan, cosine, chebyshev) para no mezclar espacios sin avisar.

Reproducibilidad
----------------
Con ``random_state`` fijo el resultado se repite (verificado), pero umap-learn desactiva el paralelismo. Sin
semilla, dos ejecuciones dan dibujos distintos. La primera ejecución puede tardar varios segundos extra porque
la biblioteca compila código (numba).

Datos mixtos
------------
La métrica euclídea sobre indicadores One-Hot mezcla escalas: el perfil por defecto usa solo numéricas y, si
incluyes categóricas, la plantilla lo advierte. Hay que justificar su uso con datos mixtos.

Datos nuevos: **sí, de forma aproximada**. UMAP ofrece `transform` e `inverse_transform`, pero ambos son
aproximaciones: transformar de nuevo los datos de entrenamiento NO devuelve exactamente la representación
original. Úsalo con esa cautela y no lo alimentes a otros modelos sin una justificación explícita.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, PreparedData
from src.algorithms.dimensionality.base import DimensionalityAlgorithm
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class


class UMAPReduction(DimensionalityAlgorithm):
    name = "umap"
    linear = False
    mixed_data_warning = ("Se incluyeron categóricas One-Hot en UMAP: la métrica sobre indicadores 0/1 mezcla "
                          "escalas; justifica su uso con datos mixtos.")
    reading_notes = (
        "Como t-SNE, UMAP sirve sobre todo para ver estructura de vecindad. Las distancias entre grupos y el "
        "tamaño de los grupos del dibujo no se interpretan como en el espacio original.",
        "Con `random_state` fijo es reproducible (y no se paraleliza); sin semilla cambia en cada ejecución.",
        "transform() de UMAP es aproximado: no reproduce exactamente la representación de entrenamiento.",
    )
    capabilities = Capabilities(
        has_predict=False, has_transform=True, only_fit_predict=False, needs_refit=False, reusable=True,
        has_inverse_transform=True,
        limitations=("transform() e inverse_transform() son APROXIMADOS (transformar los datos de entrenamiento no "
                     "reproduce exactamente la representación original). Los datos nuevos deben pasar por la MISMA "
                     "preparación. No se usa como entrada de otros modelos sin una decisión explícita."))

    def _fit(self, prepared: PreparedData, params: dict):
        cls = get_algorithm_class(ALGORITHMS["umap"])
        model = cls(**params)
        embedding = model.fit_transform(prepared.X)
        return model, np.asarray(embedding), {}, []

    @classmethod
    def transform_prepared(cls, model, prepared_new) -> np.ndarray:
        return np.asarray(model.transform(prepared_new))

    @classmethod
    def inverse_prepared(cls, model, embedding):
        return model.inverse_transform(embedding)

    @staticmethod
    def components_of(model):
        return None          # UMAP no es lineal: no hay matriz de pesos

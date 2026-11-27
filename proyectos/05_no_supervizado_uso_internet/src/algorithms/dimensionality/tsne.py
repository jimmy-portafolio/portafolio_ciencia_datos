"""t-SNE — t-distributed Stochastic Neighbor Embedding.

Idea en una frase
-----------------
Dibuja los datos en 2D o 3D de modo que las observaciones que son vecinas en el espacio original queden
cerca en el dibujo. Es una herramienta de **visualización de estructura local**.

Matemática
----------
En el espacio original convierte las distancias en probabilidades de ser vecinos ``p_ij`` con una gaussiana
cuyo ancho se ajusta para que cada punto tenga la **perplexity** pedida (una especie de número efectivo de
vecinos). En el dibujo usa probabilidades ``q_ij`` con una distribución t de Student (colas pesadas) y mueve los
puntos para minimizar la divergencia de Kullback-Leibler ``KL(P‖Q)``. Esa divergencia final se informa.

Cómo leerlo (y cómo NO)
-----------------------
- Las **distancias globales no son fiables**: la distancia entre dos grupos lejanos en el dibujo no equivale a
  la distancia en el espacio original.
- El **tamaño** y la **densidad** de un grupo en el dibujo no significan lo mismo que en los datos.
- Es **estocástico** con ``init: random`` (otra semilla da otro dibujo). Con ``init: pca`` (el valor de la
  plantilla) el punto de partida es determinista y en las pruebas la semilla no cambió el resultado; aun así,
  con semilla fija es reproducible.
- No dice cuántos grupos hay: dibuja vecindades, no decide grupos.
La plantilla mide cuánta vecindad se conservó con *trustworthiness* y continuidad.

Parámetros clave
----------------
``perplexity`` debe ser menor que el número de filas (scikit-learn lo exige); ``n_components`` ≤ 3 con el
método por defecto ``barnes_hut`` (para más dimensiones hay que usar ``method: exact``); ``max_iter`` ≥ 250.

Datos nuevos: **no**. scikit-learn solo ofrece `fit_transform`; no hay `transform`. Por eso la plantilla no
guarda un modelo t-SNE reutilizable y no lo usa como entrada de otros modelos.
"""

from __future__ import annotations

from src.algorithms.base import Capabilities, PreparedData
from src.algorithms.dimensionality.base import DimensionalityAlgorithm


class TSNEReduction(DimensionalityAlgorithm):
    name = "tsne"
    linear = False
    mixed_data_warning = ("Se incluyeron categóricas One-Hot en t-SNE: la distancia euclídea sobre indicadores 0/1 "
                          "mezcla escalas y puede dominar la vecindad; justifica su uso.")
    reading_notes = (
        "t-SNE es para VISUALIZAR vecindades locales. No interpretes distancias entre grupos lejanos, ni el tamaño "
        "o la densidad de los grupos del dibujo, como si fueran las del espacio original.",
        "Con `init: random` otra semilla cambia el dibujo; con `init: pca` el arranque es determinista. Con la misma "
        "semilla y los mismos datos es reproducible.",
        "No existe transformación de datos nuevos: la representación no se reutiliza ni se usa como entrada de "
        "otros modelos.",
    )
    capabilities = Capabilities(
        has_predict=False, has_transform=False, only_fit_predict=False, needs_refit=True, reusable=False,
        has_inverse_transform=False, only_fit_transform=True,
        limitations=("scikit-learn solo ofrece fit_transform: no proyecta observaciones nuevas. Con datos nuevos hay "
                     "que volver a ejecutar t-SNE con TODOS los datos y el dibujo cambia. No se guarda como modelo."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.manifold import TSNE
        model = TSNE(**params)
        embedding = model.fit_transform(prepared.X)
        extra = {"kl_divergence": float(model.kl_divergence_), "n_iter": int(model.n_iter_)}
        return model, embedding, extra, []

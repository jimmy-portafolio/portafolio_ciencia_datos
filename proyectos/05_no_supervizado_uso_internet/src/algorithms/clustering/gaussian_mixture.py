"""Mezcla de gaussianas (GMM).

Idea en una frase
-----------------
Supone que los datos salen de la mezcla de *k* distribuciones normales (campanas de Gauss en varias
dimensiones) y estima, para cada observación, la PROBABILIDAD de pertenecer a cada una ("agrupamiento blando").

Matemática
----------
``p(x) = Σ_c π_c · N(x | μ_c, Σ_c)``. Se ajusta con el algoritmo EM (esperanza-maximización), que maximiza la
verosimilitud. La etiqueta "dura" es el componente con mayor probabilidad. Se informan **AIC** y **BIC**
(penalizan el exceso de parámetros; menor es mejor y sirven para comparar distintos *k* sobre los MISMOS datos).

Diferencia con K-means
----------------------
K-means es el caso particular de grupos esféricos del mismo tamaño y asignación dura; GMM admite elipses
(`covariance_type`) y da probabilidades. Exige variables numéricas continuas y matriz densa: las
categóricas One-Hot no son datos gaussianos (el perfil las excluye por defecto).

Datos nuevos: sí (`predict`, `predict_proba`).
"""

from __future__ import annotations

import numpy as np

from src.algorithms.base import Capabilities, ClusteringAlgorithm, PreparedData


class GaussianMixtureClustering(ClusteringAlgorithm):
    name = "gaussian_mixture"
    cost_name = None
    capabilities = Capabilities(
        has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada. Además de la etiqueta se "
                     "pueden obtener probabilidades (predict_proba)."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.mixture import GaussianMixture
        x = prepared.X.toarray() if hasattr(prepared.X, "toarray") else np.asarray(prepared.X)
        model = GaussianMixture(**params).fit(x)
        proba = model.predict_proba(x)
        labels = proba.argmax(axis=1)
        extra = {"aic": float(model.aic(x)), "bic": float(model.bic(x)), "converged": bool(model.converged_),
                 "n_iter": int(model.n_iter_), "probabilities": proba,
                 "max_probability": proba.max(axis=1), "lower_bound": float(model.lower_bound_)}
        warnings = []
        if not model.converged_:
            warnings.append("El algoritmo EM no convergió: sube max_iter o revisa n_components/covariance_type.")
        return model, labels, extra, warnings

    @classmethod
    def predict_prepared(cls, model, prepared_new):
        x = prepared_new.toarray() if hasattr(prepared_new, "toarray") else np.asarray(prepared_new)
        return model.predict(x)

    def evaluation_space(self, prepared, result, max_gb=None):
        return self.matrix_space(prepared, "euclidean")

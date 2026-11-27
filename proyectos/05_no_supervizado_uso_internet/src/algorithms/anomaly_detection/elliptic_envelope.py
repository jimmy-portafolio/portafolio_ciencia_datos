"""Elliptic Envelope — una elipse alrededor de los datos "gaussianos".

Idea en una frase
-----------------
Supone que la parte normal de los datos se parece a una nube elíptica (distribución normal multivariante) y
marca como anómala la observación que queda lejos del centro, medido con la **distancia de Mahalanobis**.

Cómo funciona
-------------
1. Estima el centro y la covarianza de forma **robusta** con el estimador MCD (*Minimum Covariance Determinant*):
   busca el subconjunto de filas (de tamaño `support_fraction`·n) cuya covarianza tiene el determinante mínimo,
   para que las anomalías no contaminen la elipse.
2. Calcula para cada fila la distancia de Mahalanobis al cuadrado (distancia que tiene en cuenta las
   correlaciones y las escalas de cada columna).
3. scikit-learn devuelve ``−distancia²`` (`score_samples`): **más bajo = más anómalo**. El umbral es el
   percentil dado por `contamination`.

Parámetros que importan
-----------------------
- `contamination` en (0, 0,5]: proporción esperada de anomalías; **no admite "auto"**. Mueve el umbral, no la
  elipse. Siempre marca esa proporción de las filas de ajuste.
- `support_fraction`: fracción de filas que usa MCD; `null` = automático ((n + p + 1)/2 filas).
- `assume_centered`: si es true no se resta la media (solo si los datos ya están centrados).
- `random_state`: MCD es aleatorio; con otra semilla puede cambiar el subconjunto.

Requisitos estadísticos (la plantilla los AVISA; no corrige nada)
-----------------------------------------------------------------
- **Más filas que columnas**: con n ≤ p la covarianza es necesariamente singular; la plantilla lo bloquea.
  Conviene tener bastantes más filas que columnas (varias veces, y sobre todo n ≫ p).
- **Colinealidad**: si una columna es combinación lineal de otras (o es constante), la covarianza es singular
  (rango < p) y la distancia de Mahalanobis deja de ser fiable. Se avisa con el rango y el número de condición.
  La plantilla **NO elimina variables**: si quieres quitar variables redundantes, hazlo tú con una decisión explícita
  (en tu preprocesamiento o en la selección de columnas del `settings.yaml`).
- **Aproximadamente gaussiano**: columnas con colas pesadas, muy sesgadas o binarias violan el supuesto.
- **Solo numéricas**: no admite matrices dispersas ni categóricas codificadas de forma sensata (el perfil las excluye).

Casos de uso
------------
Pocas variables numéricas continuas y correlacionadas (por ejemplo, mediciones físicas o financieras agregadas)
donde la forma elíptica es razonable.

Limitaciones
------------
Con datos no gaussianos marca de más; con muchas columnas pierde fiabilidad; MCD no escala a muchos millones de
filas. Una marca no prueba un error ni un fraude.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.anomaly_detection.base import AnomalyAlgorithm, OUTLIER_AND_NOVELTY
from src.algorithms.base import AlgorithmError, Capabilities, PreparedData

RATIO_WARNING = 5          # se avisa con menos de este número de filas por columna
CONDITION_WARNING = 1e8    # número de condición de la covarianza a partir del cual se avisa
MAX_FEATURES_FOR_SPECTRUM = 500


class EllipticEnvelopeDetector(AnomalyAlgorithm):
    name = "elliptic_envelope"
    reading_notes = (
        "La puntuación es −(distancia de Mahalanobis al cuadrado) al centro robusto: 0 = en el centro; cuanto más "
        "negativa, más lejos. Puede interpretarse (bajo normalidad) con la distribución χ² con p grados de libertad, "
        "pero esta plantilla no asume que se cumpla.",
        "Supone datos aproximadamente gaussianos, sin colinealidad y con muchas más filas que columnas; se avisa "
        "cuando no se cumple, pero NO se elimina ninguna variable.",
        "contamination fija cuántas filas se marcan (siempre esa proporción); no la descubre el modelo.",
    )
    capabilities = Capabilities(
        has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
        has_score_samples=True, detection_mode=OUTLIER_AND_NOVELTY,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada. La elipse (centro y covarianza) "
                     "no se actualiza. Solo matrices densas numéricas."))

    @staticmethod
    def diagnose(X: np.ndarray) -> tuple[dict, list[str]]:
        """Revisa los requisitos estadísticos de la matriz. Devuelve ``(medidas, avisos)``; no modifica nada."""
        n, p = X.shape
        notes: list[str] = []
        measures: dict = {"n_features": int(p), "n_rows": int(n), "rows_per_feature": float(n / p) if p else None}
        centered = X - X.mean(axis=0)
        rank = int(np.linalg.matrix_rank(centered)) if min(n, p) else 0
        measures["rank"] = rank
        const = int(np.sum(np.ptp(X, axis=0) == 0))
        measures["constant_columns"] = const
        cond = None
        if p <= MAX_FEATURES_FOR_SPECTRUM and rank == p:
            cond = float(np.linalg.cond(np.atleast_2d(np.cov(X, rowvar=False))))
        measures["condition_number"] = cond
        if n <= p:
            notes.append(f"Hay {n} filas y {p} columnas: con n ≤ p la covarianza es singular y la distancia de "
                         "Mahalanobis no es fiable.")
        elif n < RATIO_WARNING * p:
            notes.append(f"Solo {n / p:.1f} filas por columna (<{RATIO_WARNING}): la covarianza robusta es poco estable. "
                         "Elliptic Envelope funciona mejor con n ≫ p.")
        if rank < p:
            notes.append(f"La matriz tiene rango {rank} < {p} columnas: hay colinealidad exacta (columnas que son "
                         "combinación lineal de otras" + (f" o constantes: {const}" if const else "") +
                         "). La covarianza es singular. La plantilla NO elimina variables: decide tú si quitar alguna.")
        elif cond is not None and cond > CONDITION_WARNING:
            notes.append(f"La covarianza está muy mal condicionada (número de condición {cond:.1e}): hay colinealidad "
                         "casi exacta. La plantilla NO elimina variables: decide tú si quitar alguna.")
        if p > 20:
            notes.append(f"{p} columnas es una dimensionalidad alta para una elipse: la distancia de Mahalanobis "
                         "pierde fiabilidad. Considera reducir las variables por una decisión explícita tuya.")
        return measures, notes

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.covariance import EllipticEnvelope
        X = prepared.X
        if hasattr(X, "toarray"):
            raise AlgorithmError("Elliptic Envelope no admite matrices dispersas.")
        X = np.asarray(X, dtype="float64")
        measures, notes = self.diagnose(X)
        model = EllipticEnvelope(**params).fit(X)
        scores = model.score_samples(X)
        contamination = float(params.get("contamination", 0.1))
        rule = (f"contamination={contamination:g}: el umbral es el percentil {100 * contamination:g} % de las "
                "puntuaciones del ajuste, así que se marca esa proporción de filas por construcción.")
        support = getattr(model, "support_", None)
        measures.update({
            "contamination": contamination,
            "support_size": int(np.sum(support)) if support is not None else None,
        })
        return model, scores, model.offset_, "score_samples", rule, measures, notes

    @classmethod
    def score_prepared(cls, model, prepared_new):
        return np.asarray(model.score_samples(np.asarray(prepared_new, dtype="float64"))), float(model.offset_)

"""Base común de los algoritmos de detección de anomalías (Fase 5).

Un detector de anomalías recibe la matriz preparada (n filas x p columnas) y entrega, para CADA fila:

1. una **puntuación** (`score`): un número que resume cuán "rara" es la observación,
2. una **marca** (`is_anomaly`): 1 si la puntuación cae por debajo del umbral del modelo, 0 si no.

Puntuación ≠ etiqueta
---------------------
La puntuación es la información continua; la etiqueta es solo una decisión tomada con un umbral. Ese umbral
depende de parámetros como `contamination` (o `nu`). Cambiar el parámetro mueve el umbral, no las puntuaciones
(salvo en LOF, donde `contamination` tampoco cambia el cálculo de la puntuación). Por eso la plantilla guarda
SIEMPRE la puntuación original, el umbral y la marca, y nunca elimina observaciones.

Dirección de la puntuación (verificada con scikit-learn instalado)
------------------------------------------------------------------
Los cuatro algoritmos devuelven la puntuación en la convención de scikit-learn: **un valor MÁS BAJO es más
anómalo**, y la observación se marca cuando `score < threshold` (el `offset_` del modelo). Pero las ESCALAS no
tienen nada en común:

- Isolation Forest: aproximadamente entre −1 y 0 (−0,5 es el umbral con `contamination="auto"`).
- LOF: ``-(factor de anomalía local)``; −1 es "igual de denso que sus vecinos"; valores mucho menores que −1, anómalos.
- One-Class SVM: valores positivos sin interpretación probabilística; solo el orden y el umbral importan.
- Elliptic Envelope: ``−(distancia de Mahalanobis al cuadrado)``; sin límite inferior.

Por eso **las puntuaciones de algoritmos distintos NO se pueden comparar entre sí ni promediar**. Lo que sí se
puede comparar es qué observaciones marca cada uno (coincidencias entre conjuntos marcados, por rangos).

Detección de valores atípicos (outlier detection) frente a detección de novedades (novelty detection)
-------------------------------------------------------------------------------------------------------
- **Outlier detection**: el modelo se ajusta con los datos que además se quieren revisar (los datos de
  entrenamiento pueden contener anomalías). Es lo que hace esta plantilla con tu dataset.
- **Novelty detection**: el modelo se ajusta con datos considerados normales y luego puntúa observaciones
  NUEVAS. Exige que el modelo tenga `predict`/`score_samples` utilizables en datos nuevos.

No todos los algoritmos pueden lo segundo: Isolation Forest, One-Class SVM y Elliptic Envelope sí; LOF solo con
`novelty: true`, y en ese caso NO debe usarse con `novelty: false` (cada modo tiene métodos distintos; la
plantilla no los intercambia). La plantilla ajusta con el dataset completo, de modo que si lo que quieres es
novelty detection de verdad debes entrenar con datos que consideres normales y puntuar los nuevos con el
modelo guardado.

Lo que NO hace esta capa: eliminar anomalías, decidir que una anomalía es un fraude o un error, ni usar
identificadores o etiquetas reales para ajustar.
"""

from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field

import numpy as np

from src.algorithms.base import (
    AlgorithmError, Capabilities, NotSupportedError, PreparedData, build_params, library_defaults, measured_call)
from src.preparation.preparation_profiles import PreparationProfile
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class

LOWER_IS_MORE_ANOMALOUS = "lower_is_more_anomalous"
SCORE_DIRECTION_TEXT = "un valor MÁS BAJO indica una observación MÁS anómala"

OUTLIER = "outlier_detection"
NOVELTY = "novelty_detection"
OUTLIER_AND_NOVELTY = "outlier_and_novelty"

MODE_TEXT = {
    OUTLIER: "detección de valores atípicos (outlier detection): solo puntúa las observaciones con que se ajustó",
    NOVELTY: "detección de novedades (novelty detection): puede puntuar observaciones nuevas",
    OUTLIER_AND_NOVELTY: ("detección de valores atípicos sobre los datos de ajuste y, además, puntuación de "
                          "observaciones nuevas (novelty detection)"),
}

_MAX_LIBRARY_NOTES = 6


@dataclass
class AnomalyResult:
    """Resultado de ajustar un detector de anomalías. Todas las matrices siguen el orden de las filas."""

    algorithm: str
    scores: np.ndarray                         # puntuación ORIGINAL de la biblioteca (más bajo = más anómalo)
    threshold: float                           # umbral del modelo: se marca si score < threshold
    is_anomaly: np.ndarray                     # bool: True = marcada como anomalía
    model: object
    params_used: dict
    params_library_defaults: dict
    forced_params: dict
    score_name: str = ""                       # de dónde sale la puntuación (score_samples, negative_outlier_factor_)
    threshold_rule: str = ""                   # cómo se fijó el umbral (texto para personas)
    detection_mode: str = OUTLIER
    extra: dict = field(default_factory=dict)  # detalles propios de cada algoritmo
    capabilities: Capabilities | None = None
    fit_seconds: float = 0.0
    peak_memory_mb: float | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def n_rows(self) -> int:
        return int(len(self.scores))

    @property
    def n_anomalies(self) -> int:
        return int(self.is_anomaly.sum())

    @property
    def anomaly_fraction(self) -> float:
        return float(self.is_anomaly.mean()) if self.n_rows else 0.0

    @property
    def margin(self) -> np.ndarray:
        """``score − threshold``: negativo = marcada; cuanto más negativo, más lejos del umbral."""
        return self.scores - self.threshold

    @property
    def rank(self) -> np.ndarray:
        """Posición de cada fila según su puntuación: 1 = la más anómala. Los empates comparten el mejor puesto."""
        order = self.scores.argsort(kind="mergesort")
        ranks = np.empty(len(self.scores), dtype=int)
        sorted_scores = self.scores[order]
        first = np.concatenate(([True], sorted_scores[1:] != sorted_scores[:-1]))
        position = np.arange(1, len(sorted_scores) + 1)
        ranks[order] = np.maximum.accumulate(np.where(first, position, 0))
        return ranks


def _normalise(text: str) -> str:
    return re.sub(r"[-+]?\d+(\.\d+)?([eE][-+]?\d+)?", "#", " ".join(str(text).split()))


class AnomalyAlgorithm:
    """Clase base. Cada detector implementa `_fit` y `score_prepared`."""

    name: str = ""
    capabilities: Capabilities
    reading_notes: tuple[str, ...] = ()       # cómo leer (y cómo NO leer) las puntuaciones; van al informe
    mixed_data_warning: str | None = None     # aviso si se incluyen categóricas codificadas en este detector

    def __init__(self, yaml_params: dict | None, profile: PreparationProfile, seed: int):
        self.profile = profile
        self.seed = seed
        self.yaml_params = dict(yaml_params or {})

    # ---- validación previa ------------------------------------------------
    @classmethod
    def check_params(cls, params: dict, n_rows: int, profile: PreparationProfile | None = None,
                     n_features: int | None = None, is_sparse: bool | None = None) -> list[str]:
        """Lista de problemas en los parámetros (vacía si todo es válido). No ajusta nada."""
        from src.algorithms.param_checks import check_params
        return check_params(cls.name, params, n_rows, profile, n_features=n_features, is_sparse=is_sparse)

    def params_to_check(self) -> dict:
        """Valores por defecto de la biblioteca sobre los que el usuario escribió en el YAML."""
        cls = get_algorithm_class(ALGORITHMS[self.name])
        return {**library_defaults(cls), **self.yaml_params}

    # ---- ajuste -----------------------------------------------------------
    def forced_params(self, prepared: PreparedData) -> dict:
        """Parámetros que la plantilla fija por coherencia con la preparación: {nombre: (valor, motivo)}."""
        return {}

    def capabilities_for(self, params: dict) -> Capabilities:
        """Capacidades en esta configuración (en LOF dependen de `novelty`)."""
        return self.capabilities

    def fit(self, prepared: PreparedData, measure_memory: bool = False) -> AnomalyResult:
        """Ajusta el detector y devuelve un `AnomalyResult`. Mide tiempo (y, opcionalmente, memoria)."""
        if hasattr(prepared.X, "categorical_indices"):
            raise AlgorithmError(
                f"{ALGORITHMS[self.name].display_name} necesita una matriz numérica; recibió datos mixtos.")
        params, defaults, forced = build_params(
            self.name, self.yaml_params, self.seed, self.forced_params(prepared))

        def run():
            # Las advertencias de la biblioteca (duplicados, rango deficiente...) se registran en el resultado.
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                out = self._fit(prepared, params)
            return out, caught

        try:
            (fitted, caught), elapsed, peak = measured_call(run, measure_memory)
        except AlgorithmError:
            raise
        except Exception as exc:                      # noqa: BLE001 - se re-lanza sin valores de datos
            detail = f" {exc}" if type(exc).__name__ == "InvalidParameterError" else ""
            raise AlgorithmError(
                f"{ALGORITHMS[self.name].display_name} falló al ajustarse ({type(exc).__name__}).{detail} "
                "Revisa los parámetros y que los datos preparados sean adecuados.") from None
        model, scores, threshold, score_name, threshold_rule, extra, notes = fitted
        scores = np.asarray(scores, dtype="float64").ravel()
        if scores.shape[0] != prepared.n_rows:
            raise AlgorithmError("El detector devolvió un número de puntuaciones distinto al de filas.")
        if not np.isfinite(scores).all():
            raise AlgorithmError(
                f"{ALGORITHMS[self.name].display_name} devolvió puntuaciones no finitas (infinito o NaN); "
                "no se pueden ordenar las observaciones. Revisa duplicados exactos y los parámetros.")
        threshold = float(np.asarray(threshold).ravel()[0])
        is_anomaly = scores < threshold
        notes = list(notes)
        seen = set()
        for w in caught:
            text = " ".join(str(w.message).split())
            key = _normalise(text)
            if text and key not in seen and len(seen) < _MAX_LIBRARY_NOTES and not issubclass(
                    w.category, (DeprecationWarning, FutureWarning, PendingDeprecationWarning)):
                seen.add(key)
                notes.append(f"{w.category.__name__}: {text}")
        selection = getattr(prepared.preparer, "selection", None)
        if self.mixed_data_warning and selection is not None and getattr(selection, "nominal", None):
            notes.append(self.mixed_data_warning)
        caps = self.capabilities_for(params)
        if is_anomaly.all() or not is_anomaly.any():
            notes.append("El umbral del modelo dejó TODAS las observaciones como " +
                         ("anómalas" if is_anomaly.all() else "normales") +
                         ": la marca no discrimina. Revisa contamination/nu; las puntuaciones siguen siendo útiles "
                         "para ordenar.")
        return AnomalyResult(
            algorithm=self.name, scores=scores, threshold=threshold, is_anomaly=is_anomaly, model=model,
            params_used=params, params_library_defaults=defaults, forced_params=forced, score_name=score_name,
            threshold_rule=threshold_rule, detection_mode=caps.detection_mode or OUTLIER, extra=extra,
            capabilities=caps, fit_seconds=elapsed, peak_memory_mb=peak, warnings=notes)

    def _fit(self, prepared: PreparedData, params: dict):
        """Devuelve ``(modelo, puntuaciones, umbral, nombre_puntuación, regla_umbral, extra, avisos)``."""
        raise NotImplementedError

    # ---- datos nuevos -----------------------------------------------------
    @classmethod
    def score_prepared(cls, model, prepared_new) -> tuple[np.ndarray, float]:
        """Puntúa datos YA preparados con el modelo ajustado. Devuelve ``(puntuaciones, umbral)``.

        Los modos que no pueden puntuar datos nuevos no lo implementan (LOF con `novelty: false`).
        """
        raise NotSupportedError(
            f"{ALGORITHMS[cls.name].display_name} no puede puntuar observaciones nuevas en esta configuración. "
            "La plantilla no inventa una puntuación artificial.")

"""Isolation Forest — aísla las observaciones raras con árboles aleatorios.

Idea en una frase
-----------------
Una observación **rara** se separa del resto con pocos cortes al azar; una observación **normal**, rodeada de
muchas parecidas, necesita muchos cortes. Cuanto menos cortes hagan falta, más anómala es.

Cómo funciona
-------------
1. Se construyen `n_estimators` árboles. En cada uno se toma una muestra de `max_samples` filas.
2. En cada nodo se elige una columna al azar y un valor de corte al azar entre su mínimo y su máximo.
3. Se repite hasta aislar cada fila. La **longitud del camino** (número de cortes) es la señal.
4. La puntuación promedia la longitud de camino de todos los árboles y la normaliza; scikit-learn la devuelve
   cambiada de signo, de modo que **más bajo = más anómalo** (rango aproximado de −1 a 0).

Parámetros que importan
-----------------------
- `n_estimators`: más árboles estabilizan la puntuación (a costa de tiempo).
- `max_samples`: observaciones por árbol; `"auto"` = min(256, n). Muestras pequeñas suelen funcionar bien.
- `contamination`: **solo mueve el umbral**, no cambia las puntuaciones.
    - `"auto"`: umbral fijo en −0,5 (el del artículo original). El % de filas marcadas depende de los datos y
      puede ser muy alto: con el dataset de ejemplo marcó entre el 20 % (solo numéricas) y el 44 % (con categóricas
      codificadas) de las filas. No está calibrado para tus datos; por eso la configuración de ejemplo usa 0,05.
    - número en (0, 0,5]: se marca exactamente esa proporción de las puntuaciones más bajas del ajuste.
  Es un supuesto tuyo sobre cuántas anomalías hay, no algo que el modelo descubra.
- `random_state`: Isolation Forest es aleatorio; con otra semilla cambian las puntuaciones. La estabilidad
  frente a la semilla se estudia en la Fase 6.

Preparación
-----------
Los cortes son por columna y por rango: no usa distancias, así que el perfil NO escala las numéricas (cambiar
la escala de una columna no cambia sus cortes). Las categóricas codificadas (One-Hot) se admiten pero cada
columna 0/1 solo admite un corte posible.

Casos de uso
------------
Registros de clientes, transacciones o sensores con muchas variables mezcladas, sin supuestos sobre la forma de
los datos y con un coste que crece poco con el número de filas.

Limitaciones
------------
Detecta rarezas "globales" (valores extremos en alguna combinación de columnas); le cuesta con anomalías que
solo lo son respecto a su vecindario. No explica POR QUÉ una fila es anómala: eso lo hace la interpretación
(`anomaly_analysis`) comparando valores originales. Una marca de anomalía no prueba un error ni un fraude.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.anomaly_detection.base import AnomalyAlgorithm, OUTLIER_AND_NOVELTY
from src.algorithms.base import Capabilities, PreparedData


class IsolationForestDetector(AnomalyAlgorithm):
    name = "isolation_forest"
    reading_notes = (
        "La puntuación es la de scikit-learn: más baja = más anómala. Con contamination=\"auto\" el umbral es −0,5.",
        "contamination solo mueve el umbral que decide la marca; las puntuaciones no cambian. Un valor numérico es "
        "un supuesto tuyo sobre la proporción de anomalías, no un hallazgo del modelo.",
        "Isolation Forest es aleatorio: con otra semilla las puntuaciones cambian un poco (ver estabilidad en la Fase 6).",
    )
    capabilities = Capabilities(
        has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
        has_score_samples=True, detection_mode=OUTLIER_AND_NOVELTY,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada. El modelo no se actualiza: "
                     "si cambia la población normal conviene reajustarlo. La puntuación de una fila nueva se "
                     "compara con el umbral del ajuste original."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.ensemble import IsolationForest
        model = IsolationForest(**params).fit(prepared.X)
        scores = model.score_samples(prepared.X)
        contamination = params.get("contamination", "auto")
        if contamination == "auto":
            rule = ("contamination=\"auto\": umbral fijo en −0,5 (offset_ del artículo original); la proporción "
                    "marcada depende de los datos.")
        else:
            rule = (f"contamination={contamination}: el umbral es el percentil {100 * float(contamination):g} % "
                    "de las puntuaciones del ajuste, así que se marca esa proporción de filas por construcción.")
        extra = {
            "n_estimators": int(len(model.estimators_)),
            "max_samples_effective": int(model.max_samples_),
            "contamination": contamination,
        }
        return model, scores, model.offset_, "score_samples", rule, extra, []

    @classmethod
    def score_prepared(cls, model, prepared_new):
        return np.asarray(model.score_samples(prepared_new)), float(model.offset_)

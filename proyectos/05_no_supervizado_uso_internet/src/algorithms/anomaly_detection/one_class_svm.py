"""One-Class SVM — una frontera alrededor de lo "normal".

Idea en una frase
-----------------
Aprende una región del espacio que encierra la mayor parte de los datos; lo que queda fuera de la frontera
se considera anómalo. La puntuación es la distancia con signo a esa frontera.

Cómo funciona
-------------
1. Un *kernel* (por defecto `rbf`) mide la similitud entre filas y permite fronteras curvas.
2. El modelo separa los datos del origen del espacio de características con el margen máximo.
3. `nu` fija el compromiso: en la teoría es una **cota superior de la fracción de filas de ajuste que quedan
   fuera** y una **cota inferior de la fracción de vectores soporte**. NO es `contamination`: no se pide "marca
   el 5 %", se dice cuánto error de entrenamiento se tolera. En las pruebas de esta plantilla la cota inferior
   de vectores soporte se cumplió siempre, pero la fracción marcada real SUPERÓ a `nu` en algún caso (por ejemplo
   ≈5 % con `nu = 0,02` con datos sintéticos), así que la plantilla informa la fracción real y avisa si supera
   claramente a `nu`.
4. scikit-learn devuelve `score_samples` (más alto = más normal) y marca cuando `score_samples < offset_`.
   Su valor absoluto no tiene interpretación probabilística; solo cuentan el orden y el umbral.

Parámetros que importan
-----------------------
- `nu` en (0, 1): con `nu = 0,5` (valor por defecto de scikit-learn) hasta la mitad de los datos puede quedar
  fuera; para anomalías raras usa valores pequeños (0,01–0,1). `nu = 1` hace fallar el ajuste (verificado) y la
  plantilla lo bloquea.
- `gamma` (con `rbf`): alcance de cada fila. Pequeño → frontera suave; grande → se pega a cada punto
  (sobreajuste). `"scale"` = 1 / (n_columnas · varianza de la matriz) depende de la escala; `"auto"` = 1 / n_columnas.
- `kernel`: `rbf` (recomendado), `linear`, `poly`, `sigmoid`. `precomputed` no se admite.

Importancia de la escala
------------------------
El kernel usa distancias: sin escalar, la columna de mayor rango decide casi todo y `gamma="scale"` se calcula
con esa varianza dominante. El perfil escala las numéricas (`standard`).

Casos de uso
------------
Fronteras de "comportamiento normal" con pocas variables y pocos miles de filas; novelty detection (entrenar con
datos normales y puntuar nuevos).

Limitaciones
------------
Sensible a `nu`, `gamma` y la escala; coste entre n² y n³ (lento con muchas filas); sin interpretación directa
de la puntuación. Una marca no prueba un error ni un fraude.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.anomaly_detection.base import AnomalyAlgorithm, OUTLIER_AND_NOVELTY
from src.algorithms.base import Capabilities, PreparedData


class OneClassSVMDetector(AnomalyAlgorithm):
    name = "one_class_svm"
    mixed_data_warning = ("Se incluyeron categóricas codificadas en One-Class SVM: el kernel usa distancias y las "
                          "columnas 0/1 aportan según la codificación; interpreta con cuidado.")
    reading_notes = (
        "La puntuación es score_samples de scikit-learn (más alta = más normal); la marca ocurre bajo el umbral "
        "offset_. Su valor absoluto no es una probabilidad ni una distancia interpretable; solo importan el orden y el umbral.",
        "nu es una cota teórica de la fracción de filas de ajuste marcadas, no una proporción exacta como "
        "contamination: la fracción marcada real puede diferir (y a veces superarla); se informa en el resumen.",
        "El resultado depende mucho de gamma, de nu y de la escala de las variables.",
    )
    capabilities = Capabilities(
        has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
        has_score_samples=True, detection_mode=OUTLIER_AND_NOVELTY,
        limitations=("Los datos nuevos deben pasar por la MISMA preparación guardada (el escalado aprendido). El "
                     "modelo guarda los vectores soporte, que son filas de entrenamiento: trátalo con el mismo "
                     "cuidado que tus datos."))

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.svm import OneClassSVM
        model = OneClassSVM(**params).fit(prepared.X)
        scores = model.score_samples(prepared.X)
        threshold = float(np.asarray(model.offset_).ravel()[0])
        n = int(prepared.n_rows)
        n_support = int(np.sum(model.n_support_))
        nu = float(params.get("nu", 0.5))
        rule = (f"nu={nu:g}: umbral offset_ calculado por el ajuste; nu es (en teoría) una cota de la fracción de filas "
                "de ajuste marcadas; la fracción marcada real se informa aparte.")
        notes = []
        flagged = float(np.mean(scores < threshold))
        if flagged > min(1.0, nu * 1.5 + 1.0 / n):
            notes.append(f"La fracción marcada ({100 * flagged:.1f} %) supera claramente a nu ({100 * nu:.1f} %), que en "
                         "teoría es su cota. Revisa kernel, gamma y la escala de las variables.")
        if self.profile.numeric_scaling in (None, "none"):
            notes.append("One-Class SVM usa distancias y el perfil no escala las numéricas: una columna de escala grande dominará.")
        extra = {
            "nu": nu, "kernel": params.get("kernel", "rbf"),
            "gamma_effective": None if getattr(model, "_gamma", None) is None else float(model._gamma),
            "n_support": n_support, "support_fraction": n_support / n,
            "flagged_fraction": flagged,
        }
        return model, scores, threshold, "score_samples", rule, extra, notes

    @classmethod
    def score_prepared(cls, model, prepared_new):
        return np.asarray(model.score_samples(prepared_new)), float(np.asarray(model.offset_).ravel()[0])

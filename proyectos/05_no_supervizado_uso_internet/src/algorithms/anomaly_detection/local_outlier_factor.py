"""Local Outlier Factor (LOF) — compara la densidad local de cada fila con la de sus vecinas.

Idea en una frase
-----------------
Una observación es anómala si está en una zona **menos densa que la de sus vecinas**, aunque en términos
absolutos no esté lejos de todo. Detecta rarezas *locales*.

Cómo funciona
-------------
1. Para cada fila se buscan sus `n_neighbors` vecinas más cercanas.
2. Se estima la densidad local (inverso de la distancia de alcanzabilidad media).
3. LOF = (densidad media de sus vecinas) / (su propia densidad). Un LOF ≈ 1 significa "igual de densa que su
   vecindario"; un LOF claramente mayor que 1, anómala.
4. scikit-learn devuelve ``−LOF`` (`negative_outlier_factor_`): **más bajo = más anómalo**; ≈ −1 es normal.

Dos modos que NO se deben mezclar (`novelty`)
---------------------------------------------
| | `novelty: false` (por defecto) | `novelty: true` |
|---|---|---|
| Uso | detectar atípicos EN los datos de ajuste (outlier detection) | puntuar observaciones NUEVAS (novelty detection) |
| `fit_predict` | sí | **no existe** |
| `predict`, `score_samples`, `decision_function` | **no existen** | sí, solo para datos NUEVOS |
| Puntuaciones de las filas de ajuste | `negative_outlier_factor_` | `negative_outlier_factor_` |
| Guardar el modelo | no tiene sentido: no sirve con datos nuevos | sí |

Con `novelty: true`, scikit-learn advierte de que `score_samples` aplicado a los DATOS DE AJUSTE no es la
puntuación de outlier detection (la propia fila contaría como su vecina). Por eso la plantilla usa siempre
`negative_outlier_factor_` para las filas de ajuste y `score_samples` solo para filas nuevas.

Parámetros que importan
-----------------------
- `n_neighbors`: tamaño del vecindario. Pocos → ruidoso; muchos → solo detecta rarezas globales. Debe ser
  menor que el número de filas. Regla práctica: más que el tamaño del grupo pequeño que quieres considerar normal.
- `contamination`: solo mueve el umbral (`"auto"` → ``offset_ = −1,5``; número en (0, 0,5] → percentil).
- `metric`/`p`: la distancia manda. Con `algorithm` `kd_tree` o `ball_tree` la métrica `cosine` no existe.

Preparación
-----------
Es un método de distancias: sin escalar, una columna medida en miles domina. El perfil escala las numéricas.
Las columnas 0/1 de One-Hot también aportan distancia; su peso depende de cómo se codificó.

Casos de uso
------------
Clientes que son raros *dentro de su segmento*, aunque no lo sean globalmente; datos con grupos de densidades
distintas.

Limitaciones
------------
Con muchas variables (alta dimensionalidad) las distancias pierden contraste. Los **duplicados exactos**
distorsionan la densidad (scikit-learn lo avisa); la plantilla no los elimina. Coste ~ n² sin índices
espaciales útiles. Una marca no prueba un error ni un fraude.
"""

from __future__ import annotations

import numpy as np

from src.algorithms.anomaly_detection.base import AnomalyAlgorithm, NOVELTY, OUTLIER
from src.algorithms.base import Capabilities, NotSupportedError, PreparedData

_OUTLIER_CAPS = Capabilities(
    has_predict=False, has_transform=False, only_fit_predict=True, needs_refit=True, reusable=False,
    has_score_samples=False, detection_mode=OUTLIER,
    limitations=("Con novelty=false solo existe fit_predict: sirve para detectar atípicos en los datos con que se "
                 "ajusta. No puntúa observaciones nuevas; para eso hay que usar novelty=true o volver a ejecutar "
                 "con todos los datos (las puntuaciones cambian). No se guarda como modelo."))
_NOVELTY_CAPS = Capabilities(
    has_predict=True, has_transform=False, only_fit_predict=False, needs_refit=False, reusable=True,
    has_score_samples=True, detection_mode=NOVELTY,
    limitations=("Con novelty=true predict/score_samples valen para observaciones NUEVAS. Las filas de ajuste se "
                 "puntúan con negative_outlier_factor_ (outlier detection); no se usa score_samples sobre ellas. "
                 "Los datos nuevos deben pasar por la MISMA preparación guardada."))


class LocalOutlierFactorDetector(AnomalyAlgorithm):
    name = "local_outlier_factor"
    capabilities = _OUTLIER_CAPS          # valor por defecto (novelty=false); `capabilities_for` lo ajusta
    mixed_data_warning = ("Se incluyeron categóricas codificadas en LOF: las columnas 0/1 aportan distancia y su "
                          "peso depende de la codificación; interpreta con cuidado.")
    reading_notes = (
        "La puntuación es −LOF: ≈ −1 significa densidad igual a la de sus vecinas; valores mucho más bajos (−2, −3…) "
        "indican zonas menos densas que su vecindario. No es una probabilidad.",
        "LOF compara cada fila con SU vecindario: una fila puede ser anómala aunque no sea el valor más extremo.",
        "novelty=false (outlier detection) y novelty=true (novelty detection) tienen métodos distintos; no se "
        "intercambian. Las filas de ajuste siempre se puntúan con negative_outlier_factor_.",
    )

    def capabilities_for(self, params: dict) -> Capabilities:
        return _NOVELTY_CAPS if params.get("novelty") else _OUTLIER_CAPS

    def _fit(self, prepared: PreparedData, params: dict):
        from sklearn.neighbors import LocalOutlierFactor
        model = LocalOutlierFactor(**params).fit(prepared.X)
        scores = np.asarray(model.negative_outlier_factor_)
        novelty = bool(params.get("novelty", False))
        contamination = params.get("contamination", "auto")
        if contamination == "auto":
            rule = "contamination=\"auto\": umbral fijo offset_ = −1,5 (LOF > 1,5 se marca); la proporción depende de los datos."
        else:
            rule = (f"contamination={contamination}: el umbral es el percentil {100 * float(contamination):g} % de "
                    "las puntuaciones del ajuste, así que se marca esa proporción de filas por construcción.")
        notes = []
        if novelty:
            notes.append("novelty=true: las filas de ajuste se puntúan con negative_outlier_factor_ (outlier detection); "
                         "score_samples/predict se reservan para observaciones NUEVAS.")
        if self.profile.numeric_scaling in (None, "none"):
            notes.append("LOF usa distancias y el perfil no escala las numéricas: una columna de escala grande dominará.")
        extra = {
            "novelty": novelty,
            "n_neighbors_effective": int(model.n_neighbors_),
            "contamination": contamination,
            "lof_min": float((-scores).min()),
            "lof_max": float((-scores).max()),
        }
        return model, scores, model.offset_, "negative_outlier_factor_", rule, extra, notes

    @classmethod
    def score_prepared(cls, model, prepared_new):
        if not getattr(model, "novelty", False):
            raise NotSupportedError(
                "LOF con novelty=false no puede puntuar observaciones nuevas (no tiene score_samples/predict). "
                "Usa novelty=true y un modelo ajustado con datos considerados normales, o vuelve a ejecutar con todos "
                "los datos.")
        return np.asarray(model.score_samples(prepared_new)), float(model.offset_)

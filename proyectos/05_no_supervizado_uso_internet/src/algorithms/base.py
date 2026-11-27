"""Base común de los algoritmos de clustering.

Cada algoritmo es una clase pequeña que sabe:

1. validar sus parámetros (rangos y tipos) ANTES de ejecutar,
2. ajustarse (`fit`) con los datos que le entrega la Fase 2,
3. decir qué puede hacer con observaciones nuevas (`capabilities`),
4. indicar en qué ESPACIO deben calcularse sus métricas (`evaluation_space`).

Lo que NO hace: preparar los datos (eso es la Fase 2) ni interpretar resultados
(eso lo hace `src/interpretation`).

Capacidades con observaciones nuevas (sección 7 de la especificación)
---------------------------------------------------------------------
No todos los algoritmos pueden asignar un grupo a una observación NUEVA:

- con ``predict``: K-means, K-Prototypes, K-Modes, GMM, BIRCH;
- sin ``predict`` (solo ``fit_predict``): jerárquico, DBSCAN, HDBSCAN.

La plantilla NO inventa métodos predictivos artificiales para los segundos: si
quieres agrupar datos nuevos con ellos, hay que volver a ejecutar el algoritmo
(los grupos pueden cambiar).
"""

from __future__ import annotations

import inspect
import time
import tracemalloc
from dataclasses import dataclass, field

import numpy as np

from src.preparation.preparation_profiles import PreparationProfile
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class

NOISE_LABEL = -1


class AlgorithmError(Exception):
    """Error al ajustar un algoritmo. El mensaje no incluye valores de los registros."""


class NotSupportedError(AlgorithmError):
    """La operación pedida no existe en ese algoritmo (por ejemplo, `predict` en DBSCAN)."""


# --------------------------------------------------------------------------
# Estructuras de datos
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Capabilities:
    """Qué se puede hacer con el modelo después de ajustarlo (sección 7 de la especificación)."""

    has_predict: bool          # ¿asigna grupo a observaciones nuevas con predict()?
    has_transform: bool        # ¿tiene transform() (distancias a los centros)?
    only_fit_predict: bool     # ¿solo existe fit_predict()?
    needs_refit: bool          # ¿para datos nuevos hay que volver a ejecutar el algoritmo?
    reusable: bool             # ¿se puede guardar y reutilizar?
    limitations: str           # limitaciones al procesar datos nuevos (texto para personas)
    # Solo para reducción de dimensionalidad (Fase 4); por defecto False para no alterar la Fase 3.
    has_inverse_transform: bool = False   # ¿puede reconstruir datos desde la representación reducida?
    only_fit_transform: bool = False      # ¿solo existe fit_transform() (no transforma datos nuevos)?
    # Solo para detección de anomalías (Fase 5); por defecto vacío para no alterar las fases anteriores.
    has_score_samples: bool = False       # ¿puede puntuar observaciones nuevas (score_samples/decision_function)?
    detection_mode: str = ""              # "outlier_detection", "novelty_detection" o "outlier_and_novelty"

    def to_dict(self) -> dict:
        return {
            "has_predict": self.has_predict, "has_transform": self.has_transform,
            "only_fit_predict": self.only_fit_predict, "needs_refit": self.needs_refit,
            "reusable": self.reusable, "limitations": self.limitations,
            "has_inverse_transform": self.has_inverse_transform, "only_fit_transform": self.only_fit_transform,
            "has_score_samples": self.has_score_samples, "detection_mode": self.detection_mode,
        }


@dataclass
class PreparedData:
    """Lo que la Fase 2 entrega a un algoritmo: el preparador ajustado y la matriz resultante."""

    algorithm: str
    preparer: object
    X: object                  # ndarray, matriz dispersa o MixedData
    profile: PreparationProfile

    @property
    def n_rows(self) -> int:
        return int(self.X.X.shape[0]) if hasattr(self.X, "categorical_indices") else int(self.X.shape[0])


@dataclass
class EvaluationSpace:
    """Espacio y distancia en que se calculan las métricas internas de un algoritmo.

    Las métricas de espacios distintos NO son comparables entre sí, por eso cada
    resultado indica en qué espacio se calculó (`key` y `description`).
    """

    kind: str                  # "matrix" (datos preparados) o "precomputed" (matriz de distancias)
    data: object               # matriz de datos o matriz de distancias n x n
    metric: str                # métrica de scikit-learn ("euclidean"...) o "precomputed"
    key: str                   # identificador corto del espacio
    description: str           # explicación para personas
    euclidean: bool            # ¿es euclídeo? (Davies-Bouldin y Calinski-Harabasz lo suponen)
    squared_distances: bool = False   # True si `data` contiene distancias al cuadrado (K-Prototypes)


@dataclass
class ClusteringResult:
    """Resultado de ajustar un algoritmo de clustering."""

    algorithm: str
    labels: np.ndarray                         # entero; -1 = ruido (solo DBSCAN/HDBSCAN)
    model: object
    params_used: dict                          # parámetros con que se construyó el modelo
    params_library_defaults: dict              # valores por defecto de la biblioteca no indicados
    forced_params: dict                        # {parámetro: motivo} fijados por la plantilla
    extra: dict = field(default_factory=dict)  # coste, inercia, AIC, probabilidades...
    capabilities: Capabilities | None = None
    fit_seconds: float = 0.0
    peak_memory_mb: float | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def n_noise(self) -> int:
        return int((self.labels == NOISE_LABEL).sum())

    @property
    def n_clusters(self) -> int:
        return int(len(set(self.labels.tolist()) - {NOISE_LABEL}))


# --------------------------------------------------------------------------
# Medición de tiempo y memoria (compartida por clustering y reducción)
# --------------------------------------------------------------------------
def measured_call(func, measure_memory: bool):
    """Ejecuta `func()` midiendo el tiempo y, si se pide, el pico de memoria de Python/NumPy.

    Devuelve ``(resultado, segundos, pico_mb_o_None)``. `tracemalloc` solo ve la memoria que
    reserva Python/NumPy, no la de bibliotecas nativas. Si ya estaba activo, no se detiene.
    """
    started_tracing = False
    if measure_memory:
        if not tracemalloc.is_tracing():
            tracemalloc.start()
            started_tracing = True
        tracemalloc.reset_peak()
    t0 = time.perf_counter()
    try:
        value = func()
        elapsed = time.perf_counter() - t0
        peak = tracemalloc.get_traced_memory()[1] / 1024 ** 2 if measure_memory else None
    finally:
        if started_tracing:
            tracemalloc.stop()
    return value, elapsed, peak


# --------------------------------------------------------------------------
# Parámetros efectivos
# --------------------------------------------------------------------------
def _jsonable(value) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def library_defaults(cls) -> dict:
    """Valores por defecto (simples) del constructor de `cls`, para dejarlos registrados."""
    result = {}
    for name, p in inspect.signature(cls.__init__).parameters.items():
        if name == "self" or p.default is inspect.Parameter.empty:
            continue
        result[name] = p.default if _jsonable(p.default) else getattr(p.default, "__name__", str(p.default))
    return result


def build_params(algorithm: str, yaml_params: dict | None, seed: int,
                 forced: dict | None = None) -> tuple[dict, dict, dict]:
    """Construye los parámetros efectivos de un algoritmo.

    Orden de prioridad (de menor a mayor): valor por defecto de la biblioteca <
    `settings.yaml` < valor fijado por la plantilla (siempre con su motivo).

    Devuelve ``(params_usados, defaults_de_la_biblioteca_no_indicados, forzados)``.

    - ``random_state: null`` se sustituye por `run.random_seed` SOLO si la biblioteca
      tiene ese parámetro.
    - Los parámetros forzados (por ejemplo ``metric='precomputed'`` con Gower) se devuelven
      como ``{nombre: (valor, motivo)}`` para que el usuario sepa que no vienen de su YAML.
    """
    cls = get_algorithm_class(ALGORITHMS[algorithm])
    if cls is None:
        raise AlgorithmError(f"La biblioteca de {ALGORITHMS[algorithm].display_name} no está disponible.")
    signature = inspect.signature(cls.__init__).parameters
    params = dict(yaml_params or {})
    if "random_state" in signature and params.get("random_state") is None:
        params["random_state"] = seed
    forced_info: dict[str, dict] = {}
    for name, (value, reason) in (forced or {}).items():
        if name in signature:
            params[name] = value
            forced_info[name] = {"value": value, "reason": reason}
    defaults = {k: v for k, v in library_defaults(cls).items() if k not in params}
    return params, defaults, forced_info


# --------------------------------------------------------------------------
# Clase base
# --------------------------------------------------------------------------
class ClusteringAlgorithm:
    """Clase base. Cada algoritmo implementa `_fit`, `predict_prepared` y `evaluation_space`."""

    name: str = ""
    capabilities: Capabilities
    supports_noise: bool = False          # ¿puede devolver la etiqueta -1 (ruido)?
    cost_name: str | None = None          # nombre de su función objetivo, si tiene
    cost_lower_is_better: bool = True

    def __init__(self, yaml_params: dict | None, profile: PreparationProfile, seed: int):
        self.profile = profile
        self.seed = seed
        self.yaml_params = dict(yaml_params or {})
        self._distance_cache: np.ndarray | None = None   # nunca se guarda en el modelo (n x n)

    # ---- validación previa ------------------------------------------------
    @classmethod
    def check_params(cls, params: dict, n_rows: int, profile: PreparationProfile | None = None) -> list[str]:
        """Lista de problemas en los parámetros (vacía si todo es válido). No ajusta nada."""
        from src.algorithms.param_checks import check_params
        return check_params(cls.name, params, n_rows, profile)

    def params_to_check(self) -> dict:
        """Parámetros que escribió el usuario sobre los valores por defecto de la biblioteca.

        No incluye los que fija la plantilla (por ejemplo ``metric='precomputed'`` con Gower): esos no
        vienen del YAML y se registran aparte como `forced_params`.
        """
        cls = get_algorithm_class(ALGORITHMS[self.name])
        return {**library_defaults(cls), **self.yaml_params}

    # ---- ajuste -----------------------------------------------------------
    def forced_params(self, prepared: PreparedData) -> dict:
        """Parámetros que la plantilla fija por coherencia con la preparación: {nombre: (valor, motivo)}."""
        return {}

    def fit(self, prepared: PreparedData, measure_memory: bool = False) -> ClusteringResult:
        """Ajusta el algoritmo y devuelve un `ClusteringResult`. Mide tiempo (y, opcionalmente, memoria)."""
        params, defaults, forced = build_params(
            self.name, self.yaml_params, self.seed, self.forced_params(prepared))
        try:
            (model, labels, extra, warnings), elapsed, peak = measured_call(
                lambda: self._fit(prepared, params), measure_memory)
        except AlgorithmError:
            raise
        except Exception as exc:                     # noqa: BLE001 - se re-lanza sin valores de datos
            # Los errores de validación de parámetros de scikit-learn describen parámetros (no datos).
            detail = f" {exc}" if type(exc).__name__ == "InvalidParameterError" else ""
            raise AlgorithmError(
                f"{ALGORITHMS[self.name].display_name} falló al ajustarse ({type(exc).__name__}).{detail} "
                "Revisa los parámetros y que los datos preparados sean adecuados.") from None
        labels = np.asarray(labels).astype(int)
        if len(labels) != prepared.n_rows:
            raise AlgorithmError("El algoritmo devolvió un número de etiquetas distinto al de filas.")
        return ClusteringResult(
            algorithm=self.name, labels=labels, model=model, params_used=params,
            params_library_defaults=defaults, forced_params=forced, extra=extra,
            capabilities=self.capabilities_for(prepared), fit_seconds=elapsed,
            peak_memory_mb=peak, warnings=list(warnings))

    def _fit(self, prepared: PreparedData, params: dict):
        """Devuelve ``(modelo, etiquetas, extra, avisos)``."""
        raise NotImplementedError

    # ---- capacidades y datos nuevos --------------------------------------
    def capabilities_for(self, prepared: PreparedData) -> Capabilities:
        """Capacidades en esta configuración (algunas dependen de la distancia elegida)."""
        return self.capabilities

    @classmethod
    def predict_prepared(cls, model, prepared_new) -> np.ndarray:
        """Asigna grupo a datos YA preparados. Los algoritmos sin `predict` no lo implementan."""
        raise NotSupportedError(
            f"{ALGORITHMS[cls.name].display_name} no dispone de predict(): para datos nuevos hay que "
            "volver a ejecutar el algoritmo. La plantilla no inventa asignaciones artificiales.")

    # ---- espacio de evaluación -------------------------------------------
    def evaluation_space(self, prepared: PreparedData, result: ClusteringResult,
                         max_gb: float | None = None) -> EvaluationSpace:
        raise NotImplementedError

    # ---- utilidades -------------------------------------------------------
    @staticmethod
    def matrix_space(prepared: PreparedData, metric: str = "euclidean") -> EvaluationSpace:
        """Espacio estándar: la matriz preparada con la métrica del algoritmo."""
        return EvaluationSpace(
            kind="matrix", data=prepared.X, metric=metric, key=f"matriz_preparada_{metric}",
            description=(f"matriz preparada del algoritmo (escalado {prepared.profile.numeric_scaling}, "
                         f"categóricas {prepared.profile.categorical_encoding}) con distancia {metric}"),
            euclidean=metric == "euclidean")

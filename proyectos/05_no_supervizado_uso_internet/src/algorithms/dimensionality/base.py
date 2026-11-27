"""Base común de los algoritmos de reducción de dimensionalidad (Fase 4).

Un método de reducción convierte la matriz preparada (n filas x p columnas) en una representación
más pequeña (n filas x k dimensiones). Cada algoritmo es una clase pequeña que sabe:

1. validar sus parámetros ANTES de ejecutar (rangos, tipos y compatibilidad con la matriz),
2. ajustarse y devolver la representación reducida de cada fila (`embedding`),
3. decir qué puede hacer con observaciones nuevas (`capabilities`).

Diferencia clave entre métodos (sección 11 de la especificación)
----------------------------------------------------------------
- **Representaciones reutilizables, con `transform` en datos nuevos:** PCA, TruncatedSVD, NMF y UMAP
  (en UMAP la transformación es aproximada).
- **Orientado a visualización, SIN transformación de datos nuevos:** t-SNE de scikit-learn. Solo existe
  `fit_transform`: si llegan datos nuevos hay que volver a ejecutarlo y el dibujo cambia por completo.

La plantilla NO inventa un `transform` artificial para t-SNE, y NO usa ninguna representación reducida
como entrada de otro modelo: eso exige una decisión explícita y justificada del usuario.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np

from src.algorithms.base import (
    AlgorithmError, Capabilities, NotSupportedError, PreparedData, build_params, library_defaults, measured_call)
from src.preparation.preparation_profiles import PreparationProfile
from src.validation.algorithm_requirements import ALGORITHMS, get_algorithm_class


@dataclass
class DimensionalityResult:
    """Resultado de ajustar un método de reducción de dimensionalidad."""

    algorithm: str
    embedding: np.ndarray                      # (n_filas, k): la representación reducida de cada fila
    model: object
    params_used: dict
    params_library_defaults: dict
    forced_params: dict
    extra: dict = field(default_factory=dict)  # varianza explicada, componentes, KL, error de la biblioteca...
    capabilities: Capabilities | None = None
    fit_seconds: float = 0.0
    peak_memory_mb: float | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def n_components(self) -> int:
        return int(self.embedding.shape[1])


class DimensionalityAlgorithm:
    """Clase base. Cada método implementa `_fit` y, si corresponde, `transform_prepared`."""

    name: str = ""
    capabilities: Capabilities
    linear: bool = False                 # ¿cada dimensión es una combinación lineal de las columnas preparadas?
    mixed_data_warning: str | None = None   # aviso si se incluyen categóricas One-Hot en este método
    reading_notes: tuple[str, ...] = ()  # cómo leer (y cómo NO leer) la representación; van al informe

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

    def fit(self, prepared: PreparedData, measure_memory: bool = False) -> DimensionalityResult:
        """Ajusta el método y devuelve un `DimensionalityResult`. Mide tiempo (y, opcionalmente, memoria)."""
        if hasattr(prepared.X, "categorical_indices"):
            raise AlgorithmError(
                f"{ALGORITHMS[self.name].display_name} necesita una matriz numérica; recibió datos mixtos.")
        params, defaults, forced = build_params(
            self.name, self.yaml_params, self.seed, self.forced_params(prepared))

        def run():
            # Las advertencias de la biblioteca (por ejemplo, de convergencia) se registran en el resultado.
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                out = self._fit(prepared, params)
            return out, caught

        try:
            ((model, embedding, extra, notes), caught), elapsed, peak = measured_call(run, measure_memory)
        except AlgorithmError:
            raise
        except Exception as exc:                      # noqa: BLE001 - se re-lanza sin valores de datos
            detail = f" {exc}" if type(exc).__name__ == "InvalidParameterError" else ""
            raise AlgorithmError(
                f"{ALGORITHMS[self.name].display_name} falló al ajustarse ({type(exc).__name__}).{detail} "
                "Revisa los parámetros y que los datos preparados sean adecuados.") from None
        embedding = np.asarray(embedding, dtype="float64")
        if embedding.ndim != 2 or embedding.shape[0] != prepared.n_rows:
            raise AlgorithmError("El método devolvió una representación con un número de filas distinto al de los datos.")
        notes = list(notes)
        for w in caught:
            if issubclass(w.category, (UserWarning,)) or w.category.__name__ == "ConvergenceWarning":
                text = " ".join(str(w.message).split())
                if text and text not in notes:
                    notes.append(f"{w.category.__name__}: {text}")
        n_features = int(prepared.X.shape[1])
        if embedding.shape[1] >= n_features:
            notes.append(f"La representación tiene {embedding.shape[1]} dimensiones y la matriz preparada {n_features} "
                         "columnas: no hay reducción de dimensionalidad.")
        selection = getattr(prepared.preparer, "selection", None)
        if self.mixed_data_warning and selection is not None and getattr(selection, "nominal", None):
            notes.append(self.mixed_data_warning)
        return DimensionalityResult(
            algorithm=self.name, embedding=embedding, model=model, params_used=params,
            params_library_defaults=defaults, forced_params=forced, extra=extra,
            capabilities=self.capabilities, fit_seconds=elapsed, peak_memory_mb=peak, warnings=notes)

    def _fit(self, prepared: PreparedData, params: dict):
        """Devuelve ``(modelo, representación, extra, avisos)``."""
        raise NotImplementedError

    # ---- datos nuevos -----------------------------------------------------
    @classmethod
    def transform_prepared(cls, model, prepared_new) -> np.ndarray:
        """Proyecta datos YA preparados con el modelo ajustado. Los métodos sin `transform` no lo implementan."""
        raise NotSupportedError(
            f"{ALGORITHMS[cls.name].display_name} no dispone de transform() para datos nuevos: hay que volver a "
            "ejecutarlo y la representación cambia. La plantilla no inventa una transformación artificial.")

    @classmethod
    def inverse_prepared(cls, model, embedding) -> np.ndarray:
        """Reconstruye la matriz preparada desde la representación (solo si el método lo permite)."""
        raise NotSupportedError(f"{ALGORITHMS[cls.name].display_name} no dispone de inverse_transform().")

    @staticmethod
    def components_of(model) -> np.ndarray | None:
        """Matriz (k x columnas preparadas) de pesos, si el método es lineal; si no, ``None``."""
        comps = getattr(model, "components_", None)
        return None if comps is None else np.asarray(comps)

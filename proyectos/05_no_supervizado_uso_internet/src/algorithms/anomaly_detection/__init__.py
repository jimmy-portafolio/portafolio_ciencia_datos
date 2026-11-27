"""Registro de los algoritmos de detección de anomalías."""

from __future__ import annotations

from src.algorithms.anomaly_detection.base import (
    LOWER_IS_MORE_ANOMALOUS, AnomalyAlgorithm, AnomalyResult)
from src.algorithms.anomaly_detection.elliptic_envelope import EllipticEnvelopeDetector
from src.algorithms.anomaly_detection.isolation_forest import IsolationForestDetector
from src.algorithms.anomaly_detection.local_outlier_factor import LocalOutlierFactorDetector
from src.algorithms.anomaly_detection.one_class_svm import OneClassSVMDetector

REGISTRY: dict[str, type[AnomalyAlgorithm]] = {
    "isolation_forest": IsolationForestDetector,
    "local_outlier_factor": LocalOutlierFactorDetector,
    "one_class_svm": OneClassSVMDetector,
    "elliptic_envelope": EllipticEnvelopeDetector,
}


def get_anomaly_class(name: str) -> type[AnomalyAlgorithm]:
    return REGISTRY[name]


__all__ = ["REGISTRY", "get_anomaly_class", "AnomalyAlgorithm", "AnomalyResult", "LOWER_IS_MORE_ANOMALOUS"]

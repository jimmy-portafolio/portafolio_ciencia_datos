"""Pruebas de la comparación general entre familias (Fase 6)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from src.comparison.compare_general import compare_general, render_general_report
from src.export.unified_dataset import UnifiedDataset
from src.preparation.preparation_profiles import PreparationProfile

N = 40
COLUMNS = ["edad", "ingreso", "ciudad", "id"]


def make_artifacts(used: dict, scaling: dict | None = None, encoding: dict | None = None):
    scaling, encoding = scaling or {}, encoding or {}
    out = {}
    for alg, cols in used.items():
        profile = PreparationProfile(algorithm=alg, numeric_scaling=scaling.get(alg, "standard"),
                                     categorical_encoding=encoding.get(alg, "onehot"))
        out[alg] = {"preparer": SimpleNamespace(selection=SimpleNamespace(used=list(cols))), "X": None,
                    "profile": profile}
    return out


def make_unified(kmeans_labels, flags: dict, noise_alg: str | None = None):
    frame = pd.DataFrame({"id": [f"{i:03d}" for i in range(N)]})
    rows = []
    frame["cluster_kmeans"] = kmeans_labels
    rows.append({"column": "cluster_kmeans", "origin": "resultado", "kind": "label", "algorithm": "kmeans"})
    if noise_alg:
        labels = np.array(kmeans_labels).copy()
        labels[:5] = -1
        frame[f"cluster_{noise_alg}"] = labels
        rows.append({"column": f"cluster_{noise_alg}", "origin": "resultado", "kind": "label", "algorithm": noise_alg})
    for alg, values in flags.items():
        frame[f"{alg}_is_anomaly"] = values
        rows.append({"column": f"{alg}_is_anomaly", "origin": "resultado", "kind": "flag", "algorithm": alg})
    return UnifiedDataset(frame=frame, dictionary=pd.DataFrame(rows))


def fitted(**extra):
    base = {"status": "ajustado", "fit_seconds": 0.1, "peak_memory_mb": 1.0, "reusable": True, "model_file": "m.joblib",
            "reason": ""}
    return {**base, **extra}


def scenario():
    labels = np.array([0] * 20 + [1] * 15 + [2] * 5)
    flag_a = np.zeros(N, dtype=int)
    flag_a[[1, 2, 36]] = 1
    flag_b = np.zeros(N, dtype=int)
    flag_b[[2, 3, 4, 5, 6, 7]] = 1
    stage = {
        "clustering": {"kmeans": fitted(n_clusters=3, has_predict=True),
                       "dbscan": fitted(n_clusters=2, has_predict=False, reusable=False, model_file="")},
        "dimensionality_reduction": {"pca": fitted(n_components=2, has_transform=True)},
        "anomaly_detection": {"isolation_forest": fitted(n_anomalies=3, has_score_samples=True),
                              "one_class_svm": fitted(n_anomalies=6, has_score_samples=True)},
    }
    arts = make_artifacts({"kmeans": ["edad", "ingreso", "ciudad"], "dbscan": ["edad", "ingreso", "ciudad"],
                           "pca": ["edad", "ingreso"], "isolation_forest": ["edad", "ingreso", "ciudad"],
                           "one_class_svm": ["edad", "ingreso", "ciudad"]},
                          scaling={"isolation_forest": "none"})
    prep = {a: {"n_resulting_columns": 5} for a in arts}
    u = make_unified(labels, {"isolation_forest": flag_a, "one_class_svm": flag_b}, noise_alg="dbscan")
    return stage, prep, arts, u


def test_overview_lists_every_stage_algorithm_with_its_family():
    stage, prep, arts, u = scenario()
    cmp = compare_general(stage, prep, arts, u, COLUMNS)
    assert set(cmp.overview["algorithm"]) == {"kmeans", "dbscan", "pca", "isolation_forest", "one_class_svm"}
    row = cmp.overview.set_index("algorithm")
    assert row.loc["pca", "family"] == "dimensionality_reduction"
    assert row.loc["kmeans", "result"] == "3 grupos" and row.loc["isolation_forest", "result"] == "3 marcadas"
    assert bool(row.loc["dbscan", "processes_new_data"]) is False and bool(row.loc["kmeans", "processes_new_data"])


def test_variables_matrix_marks_used_and_unused_columns():
    stage, prep, arts, u = scenario()
    m = compare_general(stage, prep, arts, u, COLUMNS).variables_used
    assert m.loc["edad", "clustering/kmeans"] == 1 and m.loc["ciudad", "dimensionality_reduction/pca"] == 0
    assert m.loc["id"].sum() == 0


def test_warns_about_different_scalers_variables_and_never_used_columns():
    stage, prep, arts, u = scenario()
    text = " ".join(compare_general(stage, prep, arts, u, COLUMNS).warnings)
    assert "escalados distintos" in text and "isolation_forest=none" in text
    assert "mismas variables originales" in text
    assert "id" in text and "ningún algoritmo" in text


def test_never_picks_a_best_model_and_says_so():
    stage, prep, arts, u = scenario()
    cmp = compare_general(stage, prep, arts, u, COLUMNS)
    report = render_general_report(cmp, "run1").lower()
    assert "no elige un mejor modelo" in report
    for forbidden in ("mejor modelo es", "el mejor algoritmo", "ganador", "se recomienda usar"):
        assert forbidden not in report


def test_cluster_anomaly_counts_are_correct():
    stage, prep, arts, u = scenario()
    t = compare_general(stage, prep, arts, u, COLUMNS).cluster_anomaly
    part = t[(t["clustering_algorithm"] == "kmeans") & (t["detector"] == "isolation_forest")].set_index("cluster")
    assert part.loc[0, "n_rows"] == 20 and part.loc[0, "n_flagged"] == 2     # filas 1 y 2
    assert part.loc[2, "n_rows"] == 5 and part.loc[2, "n_flagged"] == 1      # fila 36
    assert part["n_flagged"].sum() == 3 and part["pct_of_all_flagged"].sum() == 100.0
    assert part.loc[0, "pct_flagged_in_cluster"] == 10.0


def test_noise_versus_flagged_overlap_uses_jaccard():
    stage, prep, arts, u = scenario()
    t = compare_general(stage, prep, arts, u, COLUMNS).noise_anomaly
    row = t[(t["clustering_algorithm"] == "dbscan") & (t["detector"] == "one_class_svm")].iloc[0]
    # ruido = filas 0..4; marcadas = 2..7 -> en ambos {2,3,4}; unión = {0..7}
    assert (row["n_noise"], row["n_flagged"], row["n_both"]) == (5, 6, 3)
    assert row["jaccard"] == round(3 / 8, 4)
    assert not (t["clustering_algorithm"] == "kmeans").any()                  # kmeans no tiene ruido


def test_small_cluster_warning():
    stage, prep, arts, u = scenario()
    labels = np.array([0] * 37 + [1] * 3)
    u = make_unified(labels, {"isolation_forest": np.zeros(N, dtype=int)})
    cmp = compare_general(stage, prep, arts, u, COLUMNS)
    assert any("menos de 5 filas" in w for w in cmp.warnings)


def test_report_has_no_row_ids_or_row_values():
    stage, prep, arts, u = scenario()
    report = render_general_report(compare_general(stage, prep, arts, u, COLUMNS), "run1")
    assert "000" not in report.replace("0.000", "")  # ningún id tipo '000'..'039'
    for csv in (compare_general(stage, prep, arts, u, COLUMNS).cluster_anomaly,):
        assert "id" not in csv.columns


def test_without_clustering_or_detectors_it_explains_why():
    stage, prep, arts, _ = scenario()
    frame = pd.DataFrame({"id": [str(i) for i in range(N)]})
    u = UnifiedDataset(frame=frame, dictionary=pd.DataFrame(columns=["column", "origin", "kind", "algorithm"]))
    cmp = compare_general(stage, prep, arts, u, COLUMNS)
    assert cmp.cluster_anomaly.empty and cmp.notes
    assert "No hay a la vez" in render_general_report(cmp, "r")


def test_nothing_fitted_gives_a_clear_warning():
    stage = {"clustering": {"kmeans": {"status": "omitido", "reason": "desactivado"}},
             "dimensionality_reduction": {}, "anomaly_detection": {}}
    u = UnifiedDataset(frame=pd.DataFrame({"id": ["a"]}), dictionary=pd.DataFrame(columns=["column", "origin", "kind", "algorithm"]))
    cmp = compare_general(stage, {}, {}, u, COLUMNS)
    assert any("ningún algoritmo ajustado" in w for w in cmp.warnings)
    assert "omitido" in render_general_report(cmp, "r")


def test_low_stability_is_surfaced_as_a_warning():
    stage, prep, arts, u = scenario()
    stability = {"anomaly_detection/isolation_forest": SimpleNamespace(
        level="baja", display_name="Isolation Forest", family="anomaly_detection", status="evaluado", primary_mean=0.3)}
    cmp = compare_general(stage, prep, arts, u, COLUMNS, stability=stability)
    assert any("Estabilidad baja" in w and "Isolation Forest" in w for w in cmp.warnings)

"""Pruebas del dataset enriquecido único (Fase 6): unión por identificador, nunca por orden de archivo."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.export.unified_dataset import build_unified_dataset
from tests.conftest import make_settings, roles_for

N = 12


def make_df(with_ids: bool = True) -> pd.DataFrame:
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"edad": rng.integers(20, 60, N).astype(float), "ingreso": rng.normal(1000, 100, N).round(2),
                       "ciudad": rng.choice(["A", "B"], N)})
    if with_ids:
        df.insert(0, "id", [f"{i:05d}" for i in range(N)])     # ceros a la izquierda: deben conservarse
    return df


def make_roles(df, ids=("id",)):
    s = make_settings(columns={"id_columns": list(ids), "numeric": ["edad", "ingreso"], "categorical": ["ciudad"]},
                      validation={"min_rows": 5})
    return roles_for(df, s)


def stage(*pairs):
    """stage_results mínimo: [(familia, algoritmo), ...] ajustados."""
    out: dict = {"clustering": {}, "dimensionality_reduction": {}, "anomaly_detection": {}}
    for family, algorithm in pairs:
        out[family][algorithm] = {"status": "ajustado", "model_file": f"{algorithm}.joblib"}
    return out


def write(run_dir, subdir, algorithm, filename, frame, shuffle_seed=None):
    folder = run_dir / subdir / algorithm
    folder.mkdir(parents=True, exist_ok=True)
    if shuffle_seed is not None:
        frame = frame.sample(frac=1, random_state=shuffle_seed)
    frame.to_csv(folder / filename, index=False, encoding="utf-8-sig")


def labels_for(df, with_ids=True, column="cluster"):
    f = pd.DataFrame({column: np.arange(len(df)) % 3})
    if with_ids:
        f.insert(0, "id", df["id"].values)
    else:
        f.insert(0, "row_index", np.arange(len(df)))
    return f


def test_original_columns_are_preserved_unchanged_and_in_order(tmp_path):
    df = make_df()
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df))
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert list(u.frame.columns[:len(df.columns)]) == list(df.columns)
    pd.testing.assert_frame_equal(u.frame[df.columns], df.reset_index(drop=True))
    assert u.frame["id"].tolist()[0] == "00000"              # el cero a la izquierda sigue ahí


def test_shuffled_result_file_is_joined_by_id_not_by_order(tmp_path):
    df = make_df()
    truth = labels_for(df)
    write(tmp_path, "clustering", "kmeans", "labels.csv", truth, shuffle_seed=1)   # archivo en otro orden
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert u.frame["cluster_kmeans"].tolist() == truth["cluster"].tolist()
    assert "clustering/kmeans" in u.joined and not u.not_joined
    assert u.join_method.startswith("identificadores")


def test_result_with_unknown_ids_is_not_joined_and_is_reported(tmp_path):
    df = make_df()
    bad = labels_for(df)
    bad.loc[0, "id"] = "99999"
    write(tmp_path, "clustering", "kmeans", "labels.csv", bad)
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert "cluster_kmeans" not in u.frame.columns
    assert "clustering/kmeans" in u.not_joined
    assert any("NO se unió" in w for w in u.warnings)


def test_result_that_does_not_cover_all_rows_is_not_joined(tmp_path):
    df = make_df()
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df).iloc[:-2])
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert "clustering/kmeans" in u.not_joined and "cluster_kmeans" not in u.frame.columns


def test_missing_result_file_is_reported_not_crashing(tmp_path):
    df = make_df()
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert "clustering/kmeans" in u.not_joined


def test_duplicated_ids_fall_back_to_row_index_with_warning(tmp_path):
    df = make_df()
    df.loc[1, "id"] = df.loc[0, "id"]
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df, with_ids=False))
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert u.join_method == "row_index"
    assert any("repetidos" in w for w in u.warnings)
    assert u.frame["cluster_kmeans"].tolist() == (np.arange(N) % 3).tolist()


def test_dataset_without_ids_joins_by_row_index_and_warns(tmp_path):
    df = make_df(with_ids=False)
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df, with_ids=False), shuffle_seed=2)
    u = build_unified_dataset(df, make_roles(df, ids=()), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert u.frame["cluster_kmeans"].tolist() == (np.arange(N) % 3).tolist()
    assert any("sin identificadores" in w or "no tiene identificadores" in w for w in u.warnings)


def test_row_index_file_with_wrong_length_is_not_joined(tmp_path):
    df = make_df(with_ids=False)
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df, with_ids=False).iloc[:-1])
    u = build_unified_dataset(df, make_roles(df, ids=()), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert "clustering/kmeans" in u.not_joined


def test_name_collisions_never_overwrite_original_columns(tmp_path):
    df = make_df()
    df["cluster_kmeans"] = "dato_del_usuario"
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df))
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert (u.frame["cluster_kmeans"] == "dato_del_usuario").all()
    assert "cluster_kmeans_resultado" in u.frame.columns


def test_all_families_and_consensus_columns(tmp_path):
    df = make_df()
    ids = df[["id"]]
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df))
    emb = ids.copy()
    emb["dim_1"], emb["dim_2"] = np.arange(N, dtype=float), np.arange(N, dtype=float) * 2
    write(tmp_path, "dimensionality_reduction", "pca", "embedding.csv", emb, shuffle_seed=4)
    for k, alg in enumerate(("isolation_forest", "one_class_svm")):
        sc = ids.copy()
        sc["score"] = np.linspace(0, 1, N)
        sc["rank"] = np.arange(1, N + 1)
        sc["is_anomaly"] = [i < 2 + k for i in range(N)]
        write(tmp_path, "anomaly_detection", alg, "scores.csv", sc, shuffle_seed=5 + k)
    st = stage(("clustering", "kmeans"), ("dimensionality_reduction", "pca"),
               ("anomaly_detection", "isolation_forest"), ("anomaly_detection", "one_class_svm"))
    u = build_unified_dataset(df, make_roles(df), tmp_path, "runX", st)
    f = u.frame
    assert f["pca_dim_2"].tolist() == [2.0 * i for i in range(N)]
    assert f["isolation_forest_is_anomaly"].astype(int).sum() == 2
    assert f["one_class_svm_is_anomaly"].astype(int).sum() == 3
    assert f["n_detectors_flagged"].tolist()[:4] == [2, 2, 1, 0]
    assert "Isolation Forest" in f.loc[0, "flagged_by"] and "One-Class SVM" in f.loc[0, "flagged_by"]
    assert f["run_id"].eq("runX").all() and f["row_index"].tolist() == list(range(N))


def test_dictionary_describes_every_column_exactly_once(tmp_path):
    df = make_df()
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df))
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert sorted(u.dictionary["column"]) == sorted(u.frame.columns)
    d = u.dictionary.set_index("column")
    assert d.loc["edad", "origin"] == "original" and d.loc["id", "role"] == "id"
    assert d.loc["cluster_kmeans", "origin"] == "resultado" and d.loc["cluster_kmeans", "kind"] == "label"
    assert d.loc["cluster_kmeans", "model_file"] == "kmeans.joblib"
    assert d.loc["row_index", "origin"] == "trazabilidad"


def test_only_fitted_algorithms_are_joined(tmp_path):
    df = make_df()
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df))
    st = stage(("clustering", "kmeans"))
    st["clustering"]["dbscan"] = {"status": "omitido"}
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", st)
    assert "cluster_dbscan" not in u.frame.columns


@pytest.mark.parametrize("shuffle", [0, 1, 2])
def test_join_is_independent_of_result_row_order(tmp_path, shuffle):
    df = make_df()
    write(tmp_path, "clustering", "kmeans", "labels.csv", labels_for(df), shuffle_seed=shuffle)
    u = build_unified_dataset(df, make_roles(df), tmp_path, "run1", stage(("clustering", "kmeans")))
    assert u.frame["cluster_kmeans"].tolist() == (np.arange(N) % 3).tolist()

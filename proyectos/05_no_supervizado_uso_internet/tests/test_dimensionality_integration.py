"""Integración de la Fase 4: `main.run` con reducción de dimensionalidad sobre el dataset sintético de ejemplo."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

import main
from src.algorithms.persistence import load_model_bundle, transform_new
from src.utils.reproducibility import sha256_file

EXAMPLE_CSV = Path(__file__).resolve().parents[1] / "data" / "clean" / "ejemplo_sintetico_clientes.csv"
DR = "dimensionality_reduction"


def run_with(workspace: Path, mutate=None) -> tuple[int, Path]:
    path = workspace / "config" / "settings.yaml"
    if mutate:
        cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
        mutate(cfg)
        path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    code = main.run(path, base_dir=workspace)
    runs = sorted((workspace / "reports").iterdir())
    return code, runs[-1]


def summary(run: Path) -> pd.DataFrame:
    return pd.read_csv(run / DR / "dimensionality_reduction_summary.csv", encoding="utf-8-sig").set_index("algorithm")


def models(workspace: Path) -> Path:
    return sorted((workspace / "models").iterdir())[-1]


def only(*enabled):
    """Habilita solo estos métodos de reducción (y desactiva clustering y anomalías para acelerar)."""
    def mutate(cfg):
        for name, section in cfg[DR].items():
            section["enabled"] = name in enabled
        for section in cfg["clustering"].values():
            section["enabled"] = False
    return mutate


# ------------------------------------------------------------------------------------------ éxito
def test_default_run_writes_all_outputs(workspace_full):
    code, run = run_with(workspace_full)
    assert code == main.EXIT_OK
    for rel in (f"{DR}/dimensionality_reduction_summary.csv", f"{DR}/dimensionality_reduction_capabilities.csv",
                f"{DR}/pca/embedding.csv", f"{DR}/pca/informe.md", f"{DR}/pca/params_used.json",
                f"{DR}/pca/explained_variance.csv", f"{DR}/pca/loadings.csv", f"{DR}/pca/variable_share.csv",
                f"{DR}/pca/dimension_associations.csv", f"{DR}/pca/neighborhood_curve.csv",
                f"{DR}/tsne/embedding.csv", f"{DR}/tsne/informe.md", f"{DR}/nmf/loadings.csv",
                f"{DR}/truncated_svd/loadings.csv", "metrics/dimensionality_reduction_metrics.csv",
                "comparison/informe_comparacion_reduccion.md", "comparison/dimensionality_comparison_metrics.csv",
                "comparison/dimensionality_neighborhood_overlap.csv", "enriched_dataset/dimensionality_embeddings.csv",
                f"visualizations/{DR}/pca_varianza.png", f"visualizations/{DR}/pca_dispersion_2d.png",
                f"visualizations/{DR}/pca_pares.png", f"visualizations/{DR}/pca_dispersion_3d.png",
                f"visualizations/{DR}/pca_pesos.png", f"visualizations/{DR}/tsne_dispersion_2d.png",
                "visualizations/comparison/dimensionality_embeddings.png",
                "visualizations/comparison/dimensionality_vecindad.png",
                "visualizations/comparison/dimensionality_solapamiento.png"):
        assert (run / rel).is_file(), rel
    info = json.loads((run / "run_info.json").read_text(encoding="utf-8"))
    assert info["phase"] == 6 and info["template_version"] == "0.6.0-fase6"
    assert info[DR]["pca"]["status"] == "ajustado" and info[DR]["tsne"]["only_fit_transform"] is True
    assert info[DR]["tsne"]["model_file"] is None


def test_summary_has_applicable_measures_only(workspace_full):
    _, run = run_with(workspace_full, only("pca", "tsne", "nmf"))
    s = summary(run)
    assert (s["status"] == "ajustado").all()
    assert not np.isnan(s.loc["pca", "explained_variance_total"]) and np.isnan(s.loc["tsne", "explained_variance_total"])
    assert np.isnan(s.loc["nmf", "explained_variance_total"]) and not np.isnan(s.loc["nmf", "reconstruction_r2"])
    assert np.isnan(s.loc["pca", "kl_divergence"]) and not np.isnan(s.loc["tsne", "kl_divergence"])
    metrics = pd.read_csv(run / "metrics" / "dimensionality_reduction_metrics.csv", encoding="utf-8-sig")
    tsne_rec = metrics[(metrics.algorithm == "tsne") & (metrics.key == "reconstruction_rmse")].iloc[0]
    assert tsne_rec["status"] == "no_aplica" and pd.isna(tsne_rec["value"]) and tsne_rec["reason"]


def test_only_reusable_methods_are_saved_as_models(workspace_full):
    _, run = run_with(workspace_full)
    saved = {p.name for p in models(workspace_full).glob("dimensionality_*.joblib")}
    assert saved == {"dimensionality_pca.joblib", "dimensionality_nmf.joblib", "dimensionality_truncated_svd.joblib"}
    caps = pd.read_csv(run / DR / "dimensionality_reduction_capabilities.csv", encoding="utf-8-sig").set_index("algorithm")
    assert bool(caps.loc["tsne", "only_fit_transform"]) and not bool(caps.loc["tsne", "reusable"])
    assert bool(caps.loc["pca", "has_inverse_transform"])


def test_saved_model_reproduces_the_exported_embedding(workspace_full):
    _, run = run_with(workspace_full, only("pca", "nmf", "truncated_svd"))
    df = pd.read_csv(EXAMPLE_CSV)
    for alg in ("pca", "truncated_svd", "nmf"):
        bundle = load_model_bundle(models(workspace_full) / f"dimensionality_{alg}.joblib")
        exported = pd.read_csv(run / DR / alg / "embedding.csv", encoding="utf-8-sig")
        dims = [c for c in exported.columns if c.startswith("dim_")]
        # PCA y SVD: igualdad numérica. NMF: transform re-resuelve los pesos → coincidencia aproximada (~1e-4).
        tolerance = 1e-3 if alg == "nmf" else 1e-5
        np.testing.assert_allclose(transform_new(bundle, df), exported[dims].to_numpy(), atol=tolerance)


def test_embedding_files_keep_ids_and_row_order(workspace_full):
    _, run = run_with(workspace_full, only("pca"))
    emb = pd.read_csv(run / DR / "pca" / "embedding.csv", encoding="utf-8-sig")
    df = pd.read_csv(EXAMPLE_CSV)
    assert list(emb["cliente_id"]) == list(df["cliente_id"]) and list(emb["row_index"]) == list(range(len(df)))
    enriched = pd.read_csv(run / "enriched_dataset" / "dimensionality_embeddings.csv", encoding="utf-8-sig")
    assert {"pca_dim_1", "pca_dim_2", "pca_dim_3"} <= set(enriched.columns)


def test_auxiliary_columns_and_identifiers_are_never_used(workspace_full):
    _, run = run_with(workspace_full)
    for alg in ("pca", "tsne", "nmf", "truncated_svd"):
        text = (run / DR / alg / "informe.md").read_text(encoding="utf-8")
        used = [line for line in text.splitlines() if line.startswith("- Columnas usadas")][0]
        assert "__atipico" not in used and "cliente_id" not in used and "es_duplicado" not in used


def test_pca_numbers_match_a_direct_sklearn_computation(workspace_full):
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
    _, run = run_with(workspace_full, only("pca"))
    df = pd.read_csv(EXAMPLE_CSV)
    X = StandardScaler().fit_transform(df[["edad", "ingreso_mensual", "antiguedad_meses", "visitas_mes", "satisfaccion"]])
    ref = PCA(n_components=3, random_state=42).fit(X)
    ev = pd.read_csv(run / DR / "pca" / "explained_variance.csv", encoding="utf-8-sig")
    np.testing.assert_allclose(ev["explained_variance_ratio"], ref.explained_variance_ratio_, rtol=1e-6)


def test_same_seed_gives_same_embeddings_across_runs(workspace_full):
    _, first = run_with(workspace_full, only("pca", "tsne", "truncated_svd"))
    _, second = run_with(workspace_full)
    for alg in ("pca", "tsne", "truncated_svd"):
        a = pd.read_csv(first / DR / alg / "embedding.csv", encoding="utf-8-sig").filter(like="dim_")
        b = pd.read_csv(second / DR / alg / "embedding.csv", encoding="utf-8-sig").filter(like="dim_")
        np.testing.assert_allclose(a.to_numpy(), b.to_numpy(), atol=1e-6)


def test_comparison_never_names_a_best_method(workspace_full):
    _, run = run_with(workspace_full)
    text = (run / "comparison" / "informe_comparacion_reduccion.md").read_text(encoding="utf-8").lower()
    assert "no elige un mejor método" in text
    assert "ganador" not in text and "ranking" not in text


def test_input_dataset_is_never_modified(workspace_full):
    data = workspace_full / "data" / "clean" / EXAMPLE_CSV.name
    before = (sha256_file(data), data.stat().st_mtime_ns)
    run_with(workspace_full, only("pca"))
    assert (sha256_file(data), data.stat().st_mtime_ns) == before


# --------------------------------------------------------------------------------------- opciones
def test_color_by_existing_column_and_missing_column(workspace_full):
    code, run = run_with(workspace_full, lambda c: (only("pca")(c), c["visualization"].update(color_embedding_by="departamento")))
    assert code == main.EXIT_OK and (run / "visualizations" / DR / "pca_dispersion_2d.png").is_file()
    code, run = run_with(workspace_full, lambda c: c["visualization"].update(color_embedding_by="no_existe"))
    log = next((workspace_full / "logs").glob(f"{run.name}.log")).read_text(encoding="utf-8")
    assert code == main.EXIT_OK and "no existe" in log


def test_visualization_disabled_writes_no_plots_but_keeps_tables(workspace_full):
    _, run = run_with(workspace_full, lambda c: (only("pca")(c), c["visualization"].update(enabled=False)))
    assert not (run / "visualizations" / DR).exists()
    assert (run / DR / "pca" / "informe.md").is_file()


def test_all_methods_disabled_creates_no_output(workspace_full):
    code, run = run_with(workspace_full, only())
    assert code == main.EXIT_OK and not (run / DR).exists()
    assert json.loads((run / "run_info.json").read_text(encoding="utf-8"))[DR] == {}


# ---------------------------------------------------------------------------------------- fallos
def test_invalid_n_components_blocks_only_that_method(workspace_full):
    def mutate(cfg):
        cfg[DR]["pca"]["params"]["n_components"] = 50
    code, run = run_with(workspace_full, mutate)
    s = summary(run)
    assert code == main.EXIT_VALIDATION_ERRORS
    assert s.loc["pca", "status"] == "bloqueado" and "n_components" in s.loc["pca", "reason"]
    assert s.loc["truncated_svd", "status"] == "ajustado" and s.loc["tsne", "status"] == "ajustado"
    assert not (run / DR / "pca" / "embedding.csv").exists()


def test_tsne_perplexity_not_smaller_than_rows_is_stopped_before_fitting(workspace_full):
    """La validación de la Fase 1 ya bloquea este caso (TSNE_PERPLEXITY_TOO_HIGH): la etapa lo omite con ese motivo."""
    code, run = run_with(workspace_full, lambda c: c[DR]["tsne"]["params"].update(perplexity=5000.0))
    s = summary(run)
    assert code == main.EXIT_VALIDATION_ERRORS and s.loc["tsne", "status"] in ("omitido", "bloqueado")
    assert "PERPLEXITY" in s.loc["tsne", "reason"].upper() and s.loc["pca", "status"] == "ajustado"
    assert not (run / DR / "tsne" / "embedding.csv").exists()


def test_unknown_parameter_name_stops_only_that_method(workspace_full):
    code, run = run_with(workspace_full, lambda c: c[DR]["pca"]["params"].update(parametro_inventado=1))
    s = summary(run)
    assert code == main.EXIT_VALIDATION_ERRORS
    assert s.loc["pca", "status"] != "ajustado" and s.loc["tsne", "status"] == "ajustado"


def test_nmf_with_negative_values_is_stopped_with_clear_reason_and_not_corrected(workspace_full):
    code, run = run_with(workspace_full, lambda c: c["preparation"]["algorithms"].update(nmf={"numeric_scaling": "standard"}))
    prep = pd.read_csv(run / "preparation" / "preparation_summary.csv", encoding="utf-8-sig").set_index("algorithm")
    assert code == main.EXIT_VALIDATION_ERRORS and prep.loc["nmf", "status"] == "bloqueado"
    s = summary(run)
    assert s.loc["nmf", "status"] == "omitido" and "no negativ" in s.loc["nmf", "reason"].lower()
    assert s.loc["pca", "status"] == "ajustado"
    assert not (models(workspace_full) / "dimensionality_nmf.joblib").exists()


def test_a_dr_error_does_not_stop_clustering(workspace_full):
    code, run = run_with(workspace_full, lambda c: c[DR]["pca"]["params"].update(n_components=50))
    clus = pd.read_csv(run / "clustering" / "clustering_summary.csv", encoding="utf-8-sig").set_index("algorithm")
    assert code == main.EXIT_VALIDATION_ERRORS and clus.loc["kmeans", "status"] == "ajustado"


# ------------------------------------------------------------------------------------ UMAP opcional
def test_umap_runs_when_installed_and_is_marked_approximate(workspace_full):
    pytest.importorskip("umap")
    code, run = run_with(workspace_full, lambda c: (only("pca", "umap")(c), c[DR]["umap"]["params"].update(n_neighbors=10)))
    assert code == main.EXIT_OK
    s = summary(run)
    assert s.loc["umap", "status"] == "ajustado" and bool(s.loc["umap", "reusable"])
    metrics = pd.read_csv(run / "metrics" / "dimensionality_reduction_metrics.csv", encoding="utf-8-sig")
    rec = metrics[(metrics.algorithm == "umap") & (metrics.key == "reconstruction_r2")].iloc[0]
    assert rec["status"] == "no_aplica"
    cmp_text = (run / "comparison" / "informe_comparacion_reduccion.md").read_text(encoding="utf-8")
    assert "aproximado" in cmp_text


def test_umap_not_installed_is_disabled_not_fatal(workspace_full):
    import importlib.util
    if importlib.util.find_spec("umap") is not None:
        pytest.skip("umap está instalado en este entorno")
    code, run = run_with(workspace_full, lambda c: c[DR]["umap"].update(enabled=True))
    s = summary(run)
    assert code == main.EXIT_OK and s.loc["umap", "status"] == "omitido" and s.loc["pca", "status"] == "ajustado"

"""Pruebas de los gráficos de reducción de dimensionalidad (se comprueba que se crean archivos válidos)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.algorithms.dimensionality import get_dimensionality_class
from src.evaluation.dimensionality_metrics import evaluate_dimensionality, scree_diagnostic
from src.interpretation.dimensionality_profiles import interpret_dimensionality
from src.utils.settings import deep_merge
from src.visualization import dimensionality_plots as dp
from tests.conftest import fit_reduction

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def dr_settings(blobs_settings):
    return deep_merge(blobs_settings, {"dimensionality_reduction": {
        "pca": {"enabled": True, "params": {"n_components": 3}},
        "tsne": {"enabled": True, "params": {"n_components": 2, "perplexity": 20.0}}}})


def is_png(path) -> bool:
    return path.exists() and path.read_bytes()[:8] == PNG and path.stat().st_size > 2000


def test_make_coloring_variants(blobs_df):
    assert dp.make_coloring(blobs_df, None, ["x1"]).kind == "none"
    assert dp.make_coloring(blobs_df, "x1", ["x1"]).kind == "numeric"
    assert dp.make_coloring(blobs_df, "color", ["x1"]).kind == "categorical"
    missing = dp.make_coloring(blobs_df, "no_existe", ["x1"])
    assert missing.kind == "none" and "no existe" in missing.note


def test_categorical_colours_follow_the_category_not_the_frequency():
    a = np.array(["b", "a", "a", "c"])
    b = np.array(["c", "c", "b", "a", "a", "a"])
    ma, _ = dp._categorical_colors(a)
    mb, _ = dp._categorical_colors(b)
    assert ma == mb                                        # mismas categorías → mismos colores


def test_more_than_eight_categories_are_flagged():
    values = np.array([f"c{i}" for i in range(10)])
    mapping, note = dp._categorical_colors(values)
    assert note and mapping["c9"] == dp.OVERFLOW


def test_all_plots_are_written(blobs_df, dr_settings, tmp_path):
    s = dr_settings
    _, prepared, result = fit_reduction("pca", blobs_df, s)
    cls = get_dimensionality_class("pca")
    ev = evaluate_dimensionality(result, prepared, cls, s, 42)
    interp = interpret_dimensionality(result, prepared, blobs_df, cls)
    diag = scree_diagnostic(prepared.X)
    color = dp.make_coloring(blobs_df, "color", ["x1", "x2", "ingreso"])
    num = dp.make_coloring(blobs_df, "ingreso", ["x1", "x2", "ingreso"])
    paths = [
        dp.plot_variance(ev.component_rows, "Varianza", tmp_path / "v.png", s, diagnostic=diag),
        dp.plot_embedding(result.embedding, color, "Cat", tmp_path / "e1.png", s),
        dp.plot_embedding(result.embedding, num, "Num", tmp_path / "e2.png", s, local_only=True),
        dp.plot_embedding(result.embedding, dp.Coloring(), "Sin color", tmp_path / "e3.png", s),
        dp.plot_embedding_3d(result.embedding, color, "3D", tmp_path / "e4.png", s),
        dp.plot_embedding_pairs(result.embedding, color, "Pares", tmp_path / "e5.png", s),
        dp.plot_loadings(interp.loadings, "Pesos", tmp_path / "l.png", s, top_n=4, nonnegative=False),
        dp.plot_neighborhood_curve(pd.DataFrame(ev.neighborhood_curve), "Vecindad", tmp_path / "n.png", s),
        dp.plot_embeddings_grid({"pca": result.embedding, "pca2": result.embedding[:, ::-1]}, color, "Grid",
                                tmp_path / "g.png", s, local_only={"pca2"}),
        dp.plot_embeddings_grid({"a": result.embedding}, num, "Grid num", tmp_path / "g2.png", s),
    ]
    assert all(is_png(p) for p in paths)


def test_plots_support_other_formats_and_sampling(blobs_df, dr_settings, tmp_path):
    s = deep_merge(dr_settings, {"visualization": {"image_format": "svg", "max_points_scatter": 30}})
    _, _, result = fit_reduction("tsne", blobs_df, s)
    path = dp.plot_embedding(result.embedding, dp.make_coloring(blobs_df, "forma", []), "t-SNE",
                             tmp_path / "t.svg", s, local_only=True)
    text = path.read_text(encoding="utf-8")
    assert "<svg" in text and "muestra de 30" in text

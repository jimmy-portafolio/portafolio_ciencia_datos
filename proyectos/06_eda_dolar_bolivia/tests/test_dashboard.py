"""Tests del dashboard interactivo: payload de datos y HTML generado."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config.config_loader import ConfigError, DEFAULT_CONFIG_PATH, load_config
from src.reporting.dashboard import DASHBOARD_FILE_NAME, render_dashboard_html, write_dashboard
from src.reporting.dashboard_data import build_dashboard_payload, dumps_payload

META = {"title": "T", "generated_at": "2026-01-01T00:00:00", "dataset_path": "x.csv", "file_format": "csv", "config_path": "c.yaml"}


@pytest.fixture(scope="module")
def cfg() -> dict:
    return load_config(DEFAULT_CONFIG_PATH)


def payload_of(df: pd.DataFrame, cfg: dict) -> dict:
    return build_dashboard_payload(df, cfg, {}, META)


def test_payload_is_strict_json_for_mixed_frame(cfg: dict) -> None:
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "n": rng.normal(size=200), "i": rng.integers(0, 5, 200), "c": rng.choice(["a", "b", None], 200),
        "d": pd.date_range("2024-01-01", periods=200, freq="D"), "b": rng.random(200) > 0.5,
    })
    df.loc[0, "n"] = np.inf
    payload = payload_of(df, cfg)
    text = dumps_payload(payload)
    json.loads(text)  # válido
    assert "NaN" not in text and "Infinity" not in text
    kinds = {c["name"]: c["kind"] for c in payload["columns"]}
    assert kinds["n"] == "numeric" and kinds["d"] == "datetime" and kinds["c"] == "categorical"
    assert payload["kpis"]["rows"] == 200 and payload["kpis"]["cols"] == 5
    assert 0 <= payload["quality"]["score"] <= 100


def test_payload_without_numeric_or_dates(cfg: dict) -> None:
    payload = payload_of(pd.DataFrame({"a": list("xyzxyz"), "b": list("ababab")}), cfg)
    assert payload["correlation"] is None and payload["scatter"] is None
    assert all(c["kind"] in ("categorical", "boolean") for c in payload["columns"])


def test_payload_empty_and_tiny_frames(cfg: dict) -> None:
    empty = payload_of(pd.DataFrame({"a": pd.Series([], dtype="float64")}), cfg)
    assert empty["kpis"]["rows"] == 0
    json.loads(dumps_payload(empty))
    tiny = payload_of(pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}), cfg)
    assert tiny["kpis"]["rows"] == 2


def test_all_null_and_constant_columns(cfg: dict) -> None:
    df = pd.DataFrame({"vacia": [None] * 20, "const": [7] * 20, "v": np.arange(20.0)})
    payload = payload_of(df, cfg)
    by_name = {c["name"]: c for c in payload["columns"]}
    assert by_name["vacia"]["null_pct"] == 100 and "numeric" not in by_name["vacia"]
    assert by_name["const"]["constant"] is True
    assert any(a["severity"] != "good" for a in payload["alerts"])


def test_excluded_columns_only_have_basic_fields(cfg: dict) -> None:
    custom = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
    custom["analysis"]["exclude_columns"] = ["id"]
    df = pd.DataFrame({"id": np.arange(30), "v": np.arange(30.0)})
    results = {"analysis_columns": {"numeric": ["v"], "categorical": [], "datetime": [], "excluded": ["id"]}}
    payload = build_dashboard_payload(df, custom, results, META)
    ident = next(c for c in payload["columns"] if c["name"] == "id")
    assert ident["excluded"] is True and "numeric" not in ident


def test_long_daily_series_switches_to_monthly(cfg: dict) -> None:
    df = pd.DataFrame({"d": pd.date_range("2000-01-01", periods=6000, freq="D")})
    column = payload_of(df, cfg)["columns"][0]["datetime"]
    assert column["grain"] == "month" and len(column["series"]) < 300


def test_wide_dataset_respects_limits(cfg: dict) -> None:
    custom = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
    custom["dashboard"].update({"max_columns_profiled": 50, "max_correlation_columns": 10, "preview_max_columns": 20})
    rng = np.random.default_rng(1)
    df = pd.DataFrame(rng.normal(size=(100, 120)), columns=[f"c{i}" for i in range(120)])
    payload = build_dashboard_payload(df, custom, {}, META)
    assert len(payload["columns"]) == 50 and payload["meta"]["total_columns"] == 120
    assert len(payload["correlation"]["columns"]) == 10 and len(payload["preview"]["columns"]) == 20


def test_alerts_can_be_disabled(cfg: dict) -> None:
    custom = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
    custom["dashboard"]["include_alerts"] = False
    assert build_dashboard_payload(pd.DataFrame({"a": [1, 2, 3]}), custom, {}, META)["alerts"] == []


def test_dumps_payload_neutralizes_script_breakers() -> None:
    text = dumps_payload({"x": "</script><!-- &  "})
    assert "</script" not in text and "<" not in text and "&" not in text and " " not in text
    assert json.loads(text)["x"] == "</script><!-- &  "


def test_rendered_html_is_self_contained_and_safe(cfg: dict, tmp_path: Path) -> None:
    df = pd.DataFrame({"t": ["</script><img src=x onerror=alert(1)>"] * 5, "v": [1.0, 2, 3, 4, 5]})
    path = write_dashboard(df, cfg, {}, META, tmp_path / "reports" / DASHBOARD_FILE_NAME)
    html_text = path.read_text(encoding="utf-8")
    assert html_text.count("</script>") == 2  # solo los dos <script> propios (datos y código)
    assert not re.search(r"(src|href)=[\"']https?://", html_text)  # sin recursos externos
    assert "__DATA__" not in html_text and "/*__JS__*/" not in html_text and "/*__CSS__*/" not in html_text
    data = re.search(r'<script type="application/json" id="dashboard-data">(.*?)</script>', html_text, re.S)
    assert data and json.loads(data.group(1))["kpis"]["rows"] == 5


def test_title_is_escaped(cfg: dict) -> None:
    payload = payload_of(pd.DataFrame({"a": [1, 2, 3]}), cfg)
    payload["meta"]["title"] = "<b>Hola</b>"
    assert "<title><b>" not in render_dashboard_html(payload)


@pytest.mark.parametrize(
    "override, message",
    [({"enabled": "si"}, "dashboard.enabled"), ({"default_theme": "rojo"}, "dashboard.default_theme"),
     ({"histogram_bins": 1}, "dashboard.histogram_bins"), ({"preview_rows": 0}, "dashboard.preview_rows"),
     ({"top_categories": True}, "dashboard.top_categories"), ({"title": 5}, "dashboard.title")],
)
def test_config_validation_rejects_bad_dashboard_values(tmp_path: Path, override: dict, message: str) -> None:
    import yaml

    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump({"dashboard": override}), encoding="utf-8")
    with pytest.raises(ConfigError, match=message.replace(".", r"\.")):
        load_config(path)

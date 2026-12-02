"""Tests de la pestaña Series de tiempo (payload)."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
import pytest

from src.config.config_loader import ConfigError, DEFAULT_CONFIG_PATH, load_config
from src.reporting.dashboard_data import build_dashboard_payload, dumps_payload
from src.reporting.dashboard_timeseries import analyze_gaps, build_timeseries

META = {"title": "T", "generated_at": "x", "dataset_path": "x.csv", "file_format": "csv", "config_path": "c.yaml"}


def ts(frame: pd.DataFrame, dates: list[str], numerics: list[str], **cfg: Any) -> dict | None:
    return build_timeseries(frame, dates, numerics, set(), {"time_series": cfg})


@pytest.fixture()
def daily() -> pd.DataFrame:
    d = pd.date_range("2024-01-01", periods=400, freq="D")
    return pd.DataFrame({"f": d, "up": np.arange(400, dtype=float), "flat": np.full(400, 5.0) + np.sin(np.arange(400))})


def test_returns_none_without_dates_or_numbers(daily: pd.DataFrame) -> None:
    assert ts(daily, [], ["up"]) is None
    assert ts(daily, ["f"], []) is None
    assert ts(daily[["f"]], ["f"], []) is None


def test_can_be_disabled(daily: pd.DataFrame) -> None:
    assert ts(daily, ["f"], ["up"], enabled=False) is None


def test_grains_and_default_grain(daily: pd.DataFrame) -> None:
    block = ts(daily, ["f"], ["up", "flat"])
    series = block["date_columns"][0]
    ids = [g["id"] for g in series["grains"]]
    assert ids == ["D", "W", "M", "Y"]            # sin hora: los datos son diarios
    assert series["default_grain"] == "D"          # 400 días <= 400 puntos
    day = series["grains"][0]
    assert len(day["t"]) == 400 and len(day["cols"]["up"]["mean"]) == 400


def test_trend_direction_and_stats(daily: pd.DataFrame) -> None:
    stats = ts(daily, ["f"], ["up", "flat"])["date_columns"][0]["stats"]
    assert stats["up"]["direction"] == "up" and stats["up"]["r2"] > 0.99
    assert stats["flat"]["direction"] == "flat"
    assert stats["up"]["max"]["v"] == 399 and stats["up"]["min"]["v"] == 0


def test_gaps_are_nulls_and_reported() -> None:
    d = pd.date_range("2024-01-01", periods=300, freq="D")
    frame = pd.DataFrame({"f": d, "v": np.arange(300.0)})
    frame = frame[(frame.f < "2024-03-01") | (frame.f > "2024-05-15")]
    block = ts(frame, ["f"], ["v"])["date_columns"][0]
    day = block["grains"][0]
    assert None in day["cols"]["v"]["mean"] and None in day["cols"]["v"]["sum"]   # hueco = nulo, no cero
    assert block["gaps"]["significant"] and block["gaps"]["largest"][0]["days"] > 70


def test_analyze_gaps_regular_series_has_no_significant_gap() -> None:
    gaps = analyze_gaps(pd.Series(pd.date_range("2024-01-01", periods=100, freq="h")))
    assert gaps["significant"] is False and gaps["median_step_seconds"] == 3600


def test_hour_grain_for_short_intraday_series() -> None:
    d = pd.date_range("2024-01-01", periods=96, freq="15min")
    block = ts(pd.DataFrame({"f": d, "v": np.arange(96.0)}), ["f"], ["v"])["date_columns"][0]
    assert [g["id"] for g in block["grains"]][0] == "H"
    assert "hour" in block["seasonal"]


def test_seasonal_blocks_only_when_informative() -> None:
    d = pd.date_range("2024-01-01", periods=5, freq="D")
    block = ts(pd.DataFrame({"f": d, "v": [1.0, 2, 3, 2, 1]}), ["f"], ["v"])["date_columns"][0]
    assert block["seasonal"] == {}   # span corto: ni mes ni día de la semana aportan nada


def test_requested_columns_filter_and_cap(daily: pd.DataFrame) -> None:
    frame = daily.assign(extra=np.arange(400.0) ** 2)
    block = ts(frame, ["f"], ["up", "flat", "extra"], columns=["extra", "inexistente"], max_columns=2)
    assert block["value_columns"] == ["extra"]
    capped = ts(frame, ["f"], ["up", "flat", "extra"], max_columns=2)
    assert capped["value_columns"] == ["up", "flat"] and capped["total_numeric"] == 3


def test_constant_inf_and_all_null_columns_are_skipped_or_clean() -> None:
    d = pd.date_range("2024-01-01", periods=50, freq="D")
    frame = pd.DataFrame({"f": d, "const": 1.0, "vacia": np.nan, "inf": [np.inf] + list(np.arange(49.0)), "ok": np.arange(50.0)})
    block = ts(frame, ["f"], ["const", "vacia", "inf", "ok"])
    assert block["value_columns"] == ["inf", "ok"]
    json.loads(dumps_payload({"x": block}))   # sin NaN/inf


def test_invalid_dates_and_single_day_are_handled() -> None:
    frame = pd.DataFrame({"f": pd.to_datetime(["2024-01-01"] * 10), "v": np.arange(10.0)})
    assert ts(frame, ["f"], ["v"]) is None
    mixed = pd.DataFrame({"f": pd.to_datetime(["2024-01-01", None, "2024-03-01", "2024-06-01", None]), "v": [1.0, 2, 3, 4, 5]})
    assert ts(mixed, ["f"], ["v"]) is not None


def test_timezone_aware_dates_are_supported() -> None:
    d = pd.date_range("2024-01-01", periods=60, freq="D", tz="America/La_Paz")
    block = ts(pd.DataFrame({"f": d, "v": np.arange(60.0)}), ["f"], ["v"])
    assert block is not None


def test_payload_includes_timeseries_and_gap_alert() -> None:
    cfg = load_config(DEFAULT_CONFIG_PATH)
    d = pd.date_range("2024-01-01", periods=400, freq="D")
    frame = pd.DataFrame({"f": d, "v": np.arange(400.0)})
    frame = frame[(frame.f < "2024-03-01") | (frame.f > "2024-08-01")]
    payload = build_dashboard_payload(frame, cfg, {}, META)
    assert payload["timeseries"]["value_columns"] == ["v"]
    assert any(a["kind"] == "time_gap" for a in payload["alerts"])
    json.loads(dumps_payload(payload))


@pytest.mark.parametrize("override", [{"enabled": "si"}, {"max_columns": 20}, {"max_points": 5}, {"columns": "a"}])
def test_config_validation_rejects_bad_time_series_values(tmp_path, override: dict) -> None:  # noqa: ANN001
    import yaml

    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump({"dashboard": {"time_series": override}}), encoding="utf-8")
    with pytest.raises(ConfigError, match=r"dashboard\.time_series"):
        load_config(path)

"""Tests for time-series modelling & forecasting (P1 core)."""

import numpy as np
import pandas as pd

from tests.timeseries import arima_forecast, exponential_smoothing, seasonal_decomposition


def _trend_df(n=80):
    rng = np.random.default_rng(0)
    t = np.arange(n)
    y = 0.5 * t + 10 + rng.normal(0, 1.5, n)
    return pd.DataFrame({"t": t, "y": y})


def _seasonal_df(n=96):
    rng = np.random.default_rng(1)
    t = np.arange(n)
    y = 20 + 0.2 * t + 5 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 1.0, n)
    return pd.DataFrame({"t": t, "y": y})


def test_arima_forecast_runs():
    res = arima_forecast(_trend_df(), "ds", "y", time_col="t", p=1, d=1, q=1, steps=8)
    assert res["steps"]
    assert any(b.get("type") == "figure" for b in res["blocks"])
    # a diagnostics table with AIC present
    assert any(b.get("type") == "table" and "diagnostics" in b["title"] for b in res["blocks"])


def test_arima_auto_selects():
    res = arima_forecast(_trend_df(50), "ds", "y", time_col="t", auto=True, steps=5)
    assert res["blocks"]


def test_exponential_smoothing_runs():
    res = exponential_smoothing(_seasonal_df(), "ds", "y", time_col="t",
                                trend="add", seasonal="add", seasonal_periods=12, steps=12)
    assert any(b.get("type") == "figure" for b in res["blocks"])
    assert res["steps"]


def test_seasonal_decomposition_runs():
    res = seasonal_decomposition(_seasonal_df(), "ds", "y", time_col="t", period=12)
    shares = next(b for b in res["blocks"]
                  if b.get("type") == "table" and "Variance" in b["title"])
    d = {row[0]: float(row[1]) for row in shares["data"]}
    assert d["Seasonal"] > 0.1  # the injected seasonal signal
    assert res["steps"]


def test_timeseries_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("arima_forecast", "exponential_smoothing", "seasonal_decomposition"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Advanced / Specialized"

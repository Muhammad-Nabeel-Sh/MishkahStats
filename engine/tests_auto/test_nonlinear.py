"""Tests for nonlinear curve fitting & dose–response (P1 core)."""

import numpy as np
import pandas as pd

from tests.nonlinear import dose_response, nonlinear_curve_fit


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def test_exponential_decay_recovers_parameters():
    rng = np.random.default_rng(0)
    x = np.linspace(0, 5, 60)
    y = 10.0 * np.exp(-0.8 * x) + 2.0 + rng.normal(0, 0.1, 60)
    df = pd.DataFrame({"x": x, "y": y})
    res = nonlinear_curve_fit(df, "ds", "x", "y", model="exponential_decay")
    assert res["steps"]
    params = _cells(res, "Fitted parameters")
    assert abs(float(params["a"][0]) - 10.0) < 1.0
    assert abs(float(params["b"][0]) - 0.8) < 0.1
    assert abs(float(params["c"][0]) - 2.0) < 0.3


def test_michaelis_menten_runs():
    rng = np.random.default_rng(1)
    x = np.linspace(0.1, 20, 60)
    y = 100.0 * x / (5.0 + x) + rng.normal(0, 1.0, 60)
    df = pd.DataFrame({"x": x, "y": y})
    res = nonlinear_curve_fit(df, "ds", "x", "y", model="michaelis_menten")
    params = _cells(res, "Fitted parameters")
    assert abs(float(params["Vmax"][0]) - 100.0) < 5.0
    assert abs(float(params["Km"][0]) - 5.0) < 1.5


def test_dose_response_4pl_recovers_ec50():
    rng = np.random.default_rng(2)
    x = np.logspace(-2, 2, 40)  # 0.01 .. 100
    ec50 = 1.0
    y = 0.0 + (100.0 - 0.0) / (1 + (ec50 / x) ** 1.2) + rng.normal(0, 1.0, 40)
    df = pd.DataFrame({"conc": x, "resp": y})
    res = dose_response(df, "ds", "conc", "resp", model="4pl")
    assert res["steps"]
    params = _cells(res, "4PL")
    assert abs(float(params["EC50"][0]) - ec50) < 0.15
    assert abs(float(params["Top"][0]) - 100.0) < 5.0


def test_dose_response_5pl_runs():
    rng = np.random.default_rng(3)
    x = np.logspace(-2, 2, 40)
    y = 0.0 + (100.0 - 0.0) / ((1 + (1.0 / x) ** 1.0) ** 1.5) + rng.normal(0, 1.0, 40)
    df = pd.DataFrame({"conc": x, "resp": y})
    res = dose_response(df, "ds", "conc", "resp", model="5pl")
    assert any(b.get("type") == "figure" for b in res["blocks"])


def test_nonlinear_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("nonlinear_curve_fit", "dose_response"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["group"] == "Association & Regression"

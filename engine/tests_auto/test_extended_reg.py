"""Tests for extended regression (P1 core)."""

import numpy as np
import pandas as pd

from tests.extended_reg import (
    beta_regression,
    penalized_regression,
    quantile_regression,
    robust_regression,
    tobit_regression,
    zero_inflated_regression,
)


def _cells(res, title_fragment):
    t = next(b for b in res["blocks"]
             if b.get("type") == "table" and title_fragment in b["title"])
    return {row[0]: row[1:] for row in t["data"]}


def _linear_df(n=250, slope=2.0, intercept=1.0, seed=0, outlier_frac=0.0):
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n)
    y = intercept + slope * x + rng.normal(0, 1.0, n)
    if outlier_frac:
        k = int(n * outlier_frac)
        y[:k] += 25.0
    return pd.DataFrame({"x": x, "y": y})


def test_penalized_recovers_and_selects():
    rng = np.random.default_rng(1)
    n = 250
    x1 = rng.normal(0, 1, n)
    x2 = rng.normal(0, 1, n)
    y = 1 + 2 * x1 + 0 * x2 + rng.normal(0, 1, n)
    df = pd.DataFrame({"x1": x1, "x2": x2, "y": y})
    res = penalized_regression(df, "ds", "y", ["x1", "x2"], model="lasso", alpha=0.05)
    cells = _cells(res, "coefficients")
    assert abs(float(cells["x1"][0]) - 2.0) < 0.4
    assert abs(float(cells["x2"][0])) < 0.3  # shrunken away


def test_quantile_median_recovers_slope():
    res = quantile_regression(_linear_df(), "ds", "y", ["x"], quantile=0.5)
    cells = _cells(res, "Quantile regression")
    assert abs(float(cells["x"][0]) - 2.0) < 0.3


def test_robust_beats_ols_with_outliers():
    df = _linear_df(outlier_frac=0.1)
    res = robust_regression(df, "ds", "y", ["x"], norm="huber")
    cells = _cells(res, "Robust")
    assert abs(float(cells["x"][0]) - 2.0) < 0.4
    # OLS on the same data is pulled up by the outliers
    import statsmodels.api as sm

    X = sm.add_constant(df["x"].to_numpy())
    ols = sm.OLS(df["y"].to_numpy(), X).fit()
    assert abs(ols.params[1] - 2.0) > abs(float(cells["x"][0]) - 2.0)


def test_beta_regression_runs():
    rng = np.random.default_rng(2)
    x = rng.normal(0, 1, 200)
    mu = 1 / (1 + np.exp(-(0.3 + 0.8 * x)))
    y = rng.beta(mu * 5, (1 - mu) * 5)
    y = np.clip(y, 1e-4, 1 - 1e-4)
    df = pd.DataFrame({"x": x, "y": y})
    res = beta_regression(df, "ds", "y", ["x"])
    assert any(b.get("type") == "table" for b in res["blocks"])
    assert res["steps"]


def test_zero_inflated_runs():
    rng = np.random.default_rng(3)
    n = 300
    x = rng.normal(0, 1, n)
    structural = rng.random(n) < 0.4
    counts = rng.poisson(np.exp(1 + 0.5 * x))
    y = np.where(structural, 0, counts)
    df = pd.DataFrame({"x": x, "y": y})
    res = zero_inflated_regression(df, "ds", "y", ["x"])
    assert any(b.get("type") == "table" for b in res["blocks"])


def test_tobit_recovers_slope():
    rng = np.random.default_rng(4)
    n = 400
    x = rng.normal(0, 1, n)
    ystar = 1 + 2 * x + rng.normal(0, 1, n)
    y = np.maximum(0.0, ystar)  # left-censored at 0
    df = pd.DataFrame({"x": x, "y": y})
    res = tobit_regression(df, "ds", "y", ["x"], lower=0.0)
    cells = _cells(res, "Tobit")
    assert abs(float(cells["x"][0]) - 2.0) < 0.4


def test_extended_reg_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("penalized_regression", "quantile_regression", "robust_regression",
                "beta_regression", "zero_inflated_regression", "tobit_regression"):
        assert tid in TEST_REGISTRY, tid

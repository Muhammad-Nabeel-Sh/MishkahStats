"""Curve fitting (tests/curve_fit_pro.py): exact recovery, global fits, constraints,
weights, ROUT, model comparison, interpolation, replicates test and dependency."""

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, stats

from analyzer import TEST_REGISTRY
from tests.curve_fit_pro import EQUATIONS


def _run(df, **p):
    return TEST_REGISTRY["curve_fit_pro"]["run"](df=df, dataset_id="d", **p)


def _best(res):
    t = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Best-Fit Values"))
    return {r[0]: r for r in t["data"]}


def _logistic(x, b, t, l, h):
    return b + (t - b) / (1 + 10 ** ((l - x) * h))


@pytest.mark.parametrize("name, theta", [
    ("logistic4", [5.0, 95.0, -6.5, 1.2]), ("michaelis_menten", [120.0, 3.5]),
    ("one_phase_decay", [100.0, 10.0, 0.3]), ("gaussian", [8.0, 4.0, 1.3]), ("boltzmann", [2.0, 20.0, -30.0, 6.0]),
])
def test_noise_free_data_give_the_true_parameters(name, theta):
    eq = EQUATIONS[name]
    x = {"logistic4": np.linspace(-9, -4, 25), "boltzmann": np.linspace(-80, 20, 30)}.get(name, np.linspace(0.2, 10, 30))
    y = eq["fn"](x, *theta)
    best = _best(_run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation=name))
    np.testing.assert_allclose([best[p][1] for p in eq["params"]], theta, rtol=1e-6)


def test_matches_scipy_on_noisy_data():
    rng = np.random.default_rng(1)
    x = np.repeat(np.linspace(-9, -4, 11), 3)
    y = _logistic(x, 3, 100, -6.4, 0.9) + rng.normal(0, 4, len(x))
    ref, cov = optimize.curve_fit(_logistic, x, y, p0=[0, 100, -6.5, 1], ftol=1e-14, xtol=1e-14)
    best = _best(_run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="logistic4"))
    np.testing.assert_allclose([best[p][1] for p in ["Bottom", "Top", "LogEC50", "HillSlope"]], ref, rtol=1e-6)
    np.testing.assert_allclose([best[p][2] for p in ["Bottom", "Top", "LogEC50", "HillSlope"]],
                               np.sqrt(np.diag(cov)), rtol=1e-4)


def test_global_fit_shares_parameters_and_constraints_fix_them():
    x = np.linspace(-9, -4, 15)
    df = pd.concat([pd.DataFrame({"x": x, "y": _logistic(x, 0, 100, -7.0, 1.1), "g": "control"}),
                    pd.DataFrame({"x": x, "y": _logistic(x, 0, 100, -6.0, 1.1), "g": "drug"})])
    best = _best(_run(df, x_col="x", y_col="y", group="g", equation="logistic4", shared="Top, HillSlope",
                      constraints="Bottom = 0"))
    assert best["LogEC50 (control)"][1] == pytest.approx(-7.0, abs=1e-6)
    assert best["LogEC50 (drug)"][1] == pytest.approx(-6.0, abs=1e-6)
    assert best["HillSlope (shared)"][1] == pytest.approx(1.1, rel=1e-6)
    assert best["Bottom (fixed)"][1] == 0
    assert "Top (control)" not in best


def test_bounds_hold():
    x = np.linspace(-9, -4, 15)
    y = _logistic(x, 0, 100, -7.0, 1.1) + np.random.default_rng(2).normal(0, 2, 15)
    best = _best(_run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="logistic4",
                      constraints="Top < 90"))
    assert best["Top"][1] <= 90 + 1e-9


def test_relative_weights_minimise_the_relative_residuals():
    rng = np.random.default_rng(3)
    x = np.linspace(0.5, 20, 30)
    y = 100 * x / (4 + x) * (1 + rng.normal(0, 0.05, 30))
    best = _best(_run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="michaelis_menten",
                      weighting="1/y2"))
    ref, _ = optimize.curve_fit(lambda xx, v, k: v * xx / (k + xx), x, y, p0=[100, 4], sigma=y, ftol=1e-14, xtol=1e-14)
    np.testing.assert_allclose([best["Vmax"][1], best["Km"][1]], ref, rtol=1e-6)


def test_rout_finds_the_planted_outlier_only():
    rng = np.random.default_rng(4)
    x = np.linspace(0.5, 20, 40)
    y = 100 * x / (4 + x) + rng.normal(0, 1.5, 40)
    y[17] += 40
    res = _run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="michaelis_menten", outliers="rout")
    out = next(b for b in res["blocks"] if b.get("title") == "Outliers (ROUT)")["data"]
    assert len(out) == 1 and out[0][0] == pytest.approx(x[17])


def test_model_comparison_by_hand():
    rng = np.random.default_rng(5)
    x = np.linspace(0, 10, 30)
    y = 2 + 0.5 * x + 0.08 * x ** 2 + rng.normal(0, 0.5, 30)
    res = _run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="linear", compare="quadratic")
    t = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Compare"))["data"]
    ss1 = np.sum((y - np.polyval(np.polyfit(x, y, 1), x)) ** 2)
    ss2 = np.sum((y - np.polyval(np.polyfit(x, y, 2), x)) ** 2)
    F = (ss1 - ss2) / (ss2 / 27)
    assert t[0][1] == pytest.approx(F, rel=1e-6) and t[0][2] == pytest.approx(stats.f.sf(F, 1, 27), rel=1e-5)


def test_interpolation_inverts_the_curve():
    x = np.linspace(-9, -4, 20)
    y = _logistic(x, 0, 100, -6.5, 1.0) + np.random.default_rng(6).normal(0, 1, 20)
    res = _run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="logistic4", unknowns="25, 50")
    best = _best(res)
    th = [best[p][1] for p in ["Bottom", "Top", "LogEC50", "HillSlope"]]
    rows = next(b for b in res["blocks"] if b.get("title") == "Interpolated X for Unknown Y")["data"]
    for r in rows:
        assert _logistic(r[2], *th) == pytest.approx(r[1], abs=1e-8)


def test_replicates_test_by_hand():
    rng = np.random.default_rng(7)
    x = np.repeat(np.linspace(0, 10, 8), 3)
    y = 1 + 0.6 * x + 0.05 * x ** 2 + rng.normal(0, 0.3, len(x))
    res = _run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="linear")
    gof = {r[0]: r[1] for r in next(b for b in res["blocks"] if b.get("title") == "Goodness of Fit")["data"]}
    ss = np.sum((y - np.polyval(np.polyfit(x, y, 1), x)) ** 2)
    pe = sum(((y[x == v] - y[x == v].mean()) ** 2).sum() for v in np.unique(x))
    F = ((ss - pe) / (22 - 16)) / (pe / 16)
    assert gof["Replicates test: F"] == pytest.approx(F, rel=1e-6)


def test_unidentifiable_parameters_are_flagged():
    x = np.linspace(-9, -8.5, 10)  # only the bottom of the curve
    y = _logistic(x, 0, 100, -6.0, 1.0) + np.random.default_rng(8).normal(0, 0.05, 10)
    res = _run(pd.DataFrame({"x": x, "y": y}), x_col="x", y_col="y", equation="logistic4")
    assert any("Ambiguous fit" in str(b.get("content", "")) for b in res["blocks"])

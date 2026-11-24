"""SPC and time-series depth: spectral analysis, cross-correlation and Granger
tests, tolerance intervals, short-run Z-MR charts and acceptance sampling,
checked against published tables, statsmodels and first principles."""

import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

from analyzer import TEST_REGISTRY
from calculators.power import acceptance_pa, acceptance_plan, power_calculate
from tests.spc_ts_extra import (
    ccf, fisher_g, granger_f, k_one_sided, k_two_sided_exact, k_two_sided_howe,
    nonparametric_confidence, periodogram, short_run_z,
)


def _run(test_id, df, **params):
    return TEST_REGISTRY[test_id]["run"](df, "ds", **params)


def _texts(res):
    return " ".join(str(b.get("content", "")) for b in res["blocks"])


# ── tolerance intervals: published factors ───────────────────────────────────
@pytest.mark.parametrize("n,p,g,k", [(10, 0.90, 0.95, 2.355), (20, 0.95, 0.95, 2.396), (30, 0.95, 0.95, 2.220)])
def test_one_sided_k_matches_tables(n, p, g, k):
    # Natrella (1963) / NIST e-Handbook 7.2.6.3
    assert k_one_sided(n, p, g) == pytest.approx(k, abs=1e-3)


def test_two_sided_exact_k_matches_odeh_owen():
    assert k_two_sided_exact(10, 0.90, 0.95) == pytest.approx(2.856, abs=2e-3)


def test_two_sided_exact_k_has_the_stated_confidence_by_simulation():
    n, k = 20, k_two_sided_exact(20, 0.95, 0.95)
    x = np.random.default_rng(0).normal(size=(100_000, n))
    m, s = x.mean(1), x.std(1, ddof=1)
    covered = sps.norm.cdf(m + k * s) - sps.norm.cdf(m - k * s) >= 0.95
    assert covered.mean() == pytest.approx(0.95, abs=0.003)  # SE 0.0007
    assert k > k_two_sided_howe(20, 0.95, 0.95)


def test_howe_is_close_to_exact():
    assert k_two_sided_howe(10, 0.90, 0.95) == pytest.approx(2.839, abs=1e-3)


def test_wilks_sample_sizes():
    # 95% coverage with 95% confidence: n = 59 one-sided, 93 two-sided (Wilks 1941)
    assert nonparametric_confidence(59, 1, 0.95, "lower") >= 0.95 > nonparametric_confidence(58, 1, 0.95, "lower")
    assert nonparametric_confidence(93, 1, 0.95, "two") >= 0.95 > nonparametric_confidence(92, 1, 0.95, "two")


def test_tolerance_interval_runs_both_methods():
    x = np.random.default_rng(3).normal(50, 4, 120)
    df = pd.DataFrame({"x": x})
    r = _run("tolerance_interval", df, measure="x", coverage=0.9, confidence=0.95, sides="two", method="normal")
    k = k_two_sided_exact(120, 0.9, 0.95)
    assert f"{x.mean() - k * x.std(ddof=1):.4f}" in _texts(r)
    r2 = _run("tolerance_interval", df, measure="x", coverage=0.9, confidence=0.95, sides="upper",
              method="nonparametric")
    assert "below" in _texts(r2)


# ── spectral analysis ────────────────────────────────────────────────────────
def test_periodogram_matches_direct_dft():
    y = np.random.default_rng(1).normal(size=40)
    f, I = periodogram(y, "mean")
    x = y - y.mean()
    t = np.arange(40)
    for k in (1, 7, 20):
        direct = abs(np.sum(x * np.exp(-2j * np.pi * k / 40 * t))) ** 2 / 40
        assert I[k - 1] == pytest.approx(direct)
        assert f[k - 1] == pytest.approx(k / 40)


def test_fisher_g_finds_a_hidden_cycle_and_is_calibrated():
    rng = np.random.default_rng(5)
    t = np.arange(96)
    y = 1.2 * np.sin(2 * np.pi * t / 12) + rng.normal(size=96)
    f, I = periodogram(y)
    g, p, fpk, m = fisher_g(f, I, 96)
    assert p < 1e-6 and fpk == pytest.approx(1 / 12)
    # Under white noise the p-value is uniform: about 5% below 0.05.
    ps = []
    for s in range(400):
        w = np.random.default_rng(100 + s).normal(size=63)
        ps.append(fisher_g(*periodogram(w, "mean"), 63)[1])
    assert 0.025 < np.mean(np.array(ps) < 0.05) < 0.08


def test_spectral_analysis_runs():
    t = np.arange(120)
    df = pd.DataFrame({"y": np.sin(2 * np.pi * t / 10) + np.random.default_rng(2).normal(0, .5, 120)})
    r = _run("spectral_analysis", df, value="y", smooth=2)
    assert "period ≈ 10.00" in _texts(r)


# ── cross-correlation and Granger ────────────────────────────────────────────
def test_ccf_matches_statsmodels_and_finds_the_lead():
    from statsmodels.tsa.stattools import ccf as sm_ccf
    rng = np.random.default_rng(8)
    x = rng.normal(size=200)
    y = np.r_[np.zeros(3), x[:-3]] + rng.normal(0, .5, 200)
    r = ccf(x, y, 8)
    # statsmodels ccf(y, x)[k] = corr(y_{t+k}, x_t)
    sm = sm_ccf(y, x, adjusted=False)
    for k in range(0, 8):
        assert r[k] == pytest.approx(sm[k], abs=1e-10)
    assert max(r, key=lambda k: abs(r[k])) == 3


def test_granger_matches_statsmodels():
    from statsmodels.tsa.stattools import grangercausalitytests
    rng = np.random.default_rng(9)
    x = rng.normal(size=150)
    y = np.zeros(150)
    for t in range(2, 150):
        y[t] = 0.4 * y[t - 1] + 0.5 * x[t - 1] + rng.normal()
    F, d1, d2, p = granger_f(x, y, 2)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = grangercausalitytests(np.column_stack([y, x]), maxlag=[2])[2][0]["ssr_ftest"]
    assert F == pytest.approx(ref[0], rel=1e-8)
    assert p == pytest.approx(ref[1], rel=1e-6)
    assert (d1, d2) == (ref[3], ref[2])


def test_cross_correlation_runs():
    rng = np.random.default_rng(4)
    x = rng.normal(size=80)
    df = pd.DataFrame({"x": x, "y": np.r_[0, x[:-1]] + rng.normal(0, .3, 80)})
    r = _run("cross_correlation", df, x="x", y="y")
    assert "x leads y by 1" in _texts(r)


# ── short-run Z-MR ───────────────────────────────────────────────────────────
def test_short_run_standardisation():
    vals = np.array([10.0, 10.4, 9.8, 10.1, 50.0, 51.0, 49.5, 50.5])
    parts = np.array(["A"] * 4 + ["B"] * 4, object)
    z, means, sig = short_run_z(vals, parts)
    mr_a = np.abs(np.diff(vals[:4])).mean()
    assert sig["A"] == pytest.approx(mr_a / 1.128, rel=1e-3)
    assert z[0] == pytest.approx((10.0 - vals[:4].mean()) / sig["A"])
    zp, _, sp = short_run_z(vals, parts, "pooled")
    pooled = np.r_[np.abs(np.diff(vals[:4])), np.abs(np.diff(vals[4:]))].mean() / 1.128
    assert sp["A"] == sp["B"] == pytest.approx(pooled, rel=1e-3)


def test_short_run_chart_flags_a_shift():
    rng = np.random.default_rng(6)
    v = np.r_[rng.normal(10, 1, 15), rng.normal(30, 2, 15)]
    v[20] += 15
    df = pd.DataFrame({"m": v, "part": ["A"] * 15 + ["B"] * 15})
    r = _run("quality_short_run", df, measure="m", part="part", sigma="by_part", rules="1")
    assert "violation" in _texts(r)


# ── acceptance sampling ──────────────────────────────────────────────────────
def test_acceptance_plan_meets_both_risks_and_is_minimal():
    n, c = acceptance_plan(0.01, 0.06, 0.05, 0.10)
    assert acceptance_pa(n, c, 0.01) >= 0.95 and acceptance_pa(n, c, 0.06) <= 0.10
    assert acceptance_pa(n - 1, c, 0.06) > 0.10
    # Montgomery's nomograph plan (n = 89, c = 2) misses the 5% producer's risk by a little.
    assert acceptance_pa(89, 2, 0.01) == pytest.approx(sps.binom.cdf(2, 89, 0.01))
    assert acceptance_pa(89, 2, 0.01) < 0.95


def test_acceptance_round_trip_in_the_calculator():
    base = {"type": "acceptance", "aql": 0.01, "ltpd": 0.06, "alpha": 0.05, "power": 0.9, "c": -1, "n_total": 50}
    ap = power_calculate({**base, "mode": "A Priori"})
    assert ap["meta"]["sample"]["n_total"] == 110
    ph = power_calculate({**base, "mode": "Post Hoc", "n_total": 110})
    summ = {r[0]: r[1] for b in ph["blocks"] if b.get("title") == "Summary" for r in b["data"]}
    assert summ["Acceptance number (c)"] == "3"
    assert float(summ["Power"]) >= 0.9

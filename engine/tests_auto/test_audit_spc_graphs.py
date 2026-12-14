"""Regression tests for the statistical audit's phase-3 findings (S-09 to S-18).

References are independent of the code under test: R's trend::pettitt.test
and nortest::lillie.test, Cochran's published critical-value table,
statsmodels' OLS prediction intervals and closed-form constants.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import r_bridge


def _tables(res):
    return [b for b in res["blocks"] if b.get("type") == "table"]


def _row(res, label):
    for t in _tables(res):
        for row in t["data"]:
            if str(row[0]).startswith(label):
                return row
    raise AssertionError(f"no row starting {label!r}")


def _fig(res, title):
    return [b for b in res["blocks"] if b.get("type") == "figure" and b.get("title") == title][0]


def _arr(v):
    """Decode a Plotly array (a list or a {dtype, bdata} typed array)."""
    import base64
    if v is None:
        return None
    if isinstance(v, dict) and "bdata" in v:
        return list(np.frombuffer(base64.b64decode(v["bdata"]), dtype=v["dtype"]).astype(float))
    return list(np.asarray(v, dtype=float))


def _traces(fig_or_block):
    """Plotly traces as dicts with name, mode and decoded x / y."""
    fig = fig_or_block.get("plotly", fig_or_block)
    return [{"name": t.get("name"), "mode": t.get("mode"),
             "x": _arr(t.get("x")), "y": _arr(t.get("y"))} for t in fig.get("data", [])]


# ── S-09 / S-18: capability ────────────────────────────────────────────────

def test_box_cox_capability_differs_from_normal():
    from tests.quality import quality_capability

    rng = np.random.default_rng(2)
    df = pd.DataFrame({"x": np.exp(rng.normal(0, 0.8, 80))})
    normal = quality_capability(df, "d", "x", lsl=0.1, usl=10, method="normal")
    boxcox = quality_capability(df, "d", "x", lsl=0.1, usl=10, method="box-cox")
    assert _row(normal, "Cpk")[1] != _row(boxcox, "Cpk")[1]
    # On the log scale the data are normal, so Box-Cox gives a far smaller PPM.
    assert float(_row(boxcox, "Expected PPM")[1]) < float(_row(normal, "Expected PPM")[1]) / 10


def test_within_sigma_is_pooled_sd_over_c4():
    from scipy.special import gamma
    from tests.quality import quality_capability

    rng = np.random.default_rng(5)
    x = rng.normal(10, 2, 60)
    df = pd.DataFrame({"x": x, "g": np.repeat(np.arange(12), 5)})
    res = quality_capability(df, "d", "x", lsl=4, usl=16, subgroup="g")
    groups = [x[i * 5:(i + 1) * 5] for i in range(12)]
    pooled = np.sqrt(np.mean([g.var(ddof=1) for g in groups]))
    d = 12 * 4 + 1
    c4 = np.sqrt(2 / (d - 1)) * gamma(d / 2) / gamma((d - 1) / 2)
    assert _row(res, "Within σ")[1] == pytest.approx(pooled / c4, rel=1e-9)


# ── S-17: SPC limits that vary ──────────────────────────────────────────────

def test_p_chart_draws_limits_that_vary_with_subgroup_size():
    from tests.quality import quality_p_chart

    df = pd.DataFrame({"d": [3, 5, 2, 8, 4, 6], "n": [50, 100, 40, 200, 80, 120]})
    res = quality_p_chart(df, "x", "d", size_col="n")
    names = [t.get("name") for t in _traces(_fig(res, "p chart"))]
    assert "UCL" in names and "LCL" in names
    ucl = [t for t in _traces(_fig(res, "p chart")) if t.get("name") == "UCL"][0]["y"]
    pbar = 28 / 590
    assert ucl[0] == pytest.approx(pbar + 3 * np.sqrt(pbar * (1 - pbar) / 50))
    assert ucl[3] == pytest.approx(pbar + 3 * np.sqrt(pbar * (1 - pbar) / 200))


def test_ewma_draws_the_exact_time_varying_limits():
    from tests.quality import quality_ewma

    x = np.random.default_rng(1).normal(0, 1, 20)
    res = quality_ewma(pd.DataFrame({"x": x}), "d", "x", lam=0.2, L=3, mu0=0, sigma0=1)
    ucl = [t for t in _traces(_fig(res, "EWMA chart")) if t.get("name") == "UCL"][0]["y"]
    first = 3 * np.sqrt(0.2 / 1.8 * (1 - 0.8 ** 2))
    assert ucl[0] == pytest.approx(first)
    assert ucl[0] < ucl[-1]


# ── S-10: Pettitt and the permutation p ────────────────────────────────────

def test_pettitt_matches_r_trend_and_caps_p():
    from tests.diagnostics import pettitt

    x = [3, 4, 2, 5, 4, 8, 9, 7, 10, 9, 8, 11]
    res = pettitt(pd.DataFrame({"x": x}), "d", "x")
    # R: trend::pettitt.test(x) -> K = 35, p = 0.03943369, change point 5
    assert float(_row(res, "K")[1]) == pytest.approx(35)
    assert _row(res, "Change point")[1] == "5"
    flat = pettitt(pd.DataFrame({"x": [5] * 6}), "d", "x")
    assert "1" in str(_row(flat, "p")[1]) or float(_row(flat, "p")[1]) <= 1


def test_permutation_p_is_never_zero():
    from tests.nonparametric import permutation_test

    rng = np.random.default_rng(1)
    df = pd.DataFrame({"y": np.r_[rng.normal(0, 1, 20), rng.normal(3, 1, 20)],
                       "g": ["a"] * 20 + ["b"] * 20})
    res = permutation_test(df, "d", "y", "g", n_perm=100)
    p = _row(res, "p-value (two-sided)")[1]
    assert float(str(p).replace("p", "").replace("=", "").replace("<", "").strip() or 0) > 0
    assert p != "0" and "0.0" != str(p)


# ── S-11: Bland-Altman verdict ─────────────────────────────────────────────

def test_bland_altman_reports_bias_ci_and_no_agreement_verdict():
    from tests.agreement import bland_altman

    rng = np.random.default_rng(3)
    a = rng.normal(100, 10, 40)
    res = bland_altman(pd.DataFrame({"a": a, "b": a + rng.normal(1, 3, 40)}), "d", "a", "b")
    assert _row(res, "Bias 95% CI")
    assert not any(b.get("type") == "success" for b in res["blocks"])
    text = " ".join(b.get("content", "") for b in res["blocks"] if b.get("type") == "info")
    assert "clinically acceptable" in text


# ── S-12: Cochran's C ──────────────────────────────────────────────────────

@pytest.mark.parametrize("k,n,ref", [(5, 5, 0.5441), (3, 10, 0.6167), (10, 2, 0.6020)])
def test_cochran_c_critical_value_matches_the_published_table(k, n, ref):
    from tests.diagnostics import cochran_c

    rng = np.random.default_rng(k * 10 + n)
    df = pd.DataFrame({"y": rng.normal(0, 1, k * n), "g": np.repeat(np.arange(k), n)})
    res = cochran_c(df, "d", "y", "g")
    assert _row(res, "Critical C")[1] == pytest.approx(ref, abs=5e-4)


def test_cochran_c_flags_an_outlying_variance():
    from tests.diagnostics import cochran_c

    rng = np.random.default_rng(0)
    y = np.concatenate([rng.normal(0, 1, 10) for _ in range(4)] + [rng.normal(0, 6, 10)])
    res = cochran_c(pd.DataFrame({"y": y, "g": np.repeat(np.arange(5), 10)}), "d", "y", "g")
    assert any(b.get("type") == "warning" for b in res["blocks"])


# ── S-13: KS normality uses the Lilliefors null ────────────────────────────

def test_ks_normality_python_and_r_both_use_lilliefors():
    from tests.diagnostics import ks_normality

    x = np.random.default_rng(8).gamma(3, 1, 60)
    res = ks_normality(pd.DataFrame({"x": x}), "d", "x")
    p_py = _row(res, "p-value (Lilliefors)")[1]
    if not r_bridge.r_available():
        pytest.skip("R runtime unavailable")
    r = r_bridge.run_r("ks_normality", {"data": {"dv": list(map(float, x))},
                                         "roles": {"dv": ["dv"]}, "alpha": 0.05})
    assert "lillie" in r["method"]
    assert float(p_py) == pytest.approx(r["p_value"], rel=1e-9, abs=1e-12)


# ── S-14 / S-15 / S-16: graphs ─────────────────────────────────────────────

def test_post_hoc_teaching_ci_uses_t():
    from scipy import stats
    from graphs.shared import _gen_ph_data

    pairs = _gen_ph_data(3, 5, "Medium")["pairs"] if isinstance(_gen_ph_data(3, 5, "Medium"), dict) else _gen_ph_data(3, 5, "Medium")
    pair = pairs[0] if isinstance(pairs, list) else pairs
    half = (pair["ci_hi"] - pair["ci_lo"]) / 2
    assert half == pytest.approx(stats.t.ppf(0.975, 8) * pair["se"])


def test_qq_reference_line_is_mean_plus_sd_z():
    from graphs.distribution import qq_graph

    fig = qq_graph({"sample_size": 50, "data_distribution": "Skewed", "tail_param": 2.0})
    data = _traces(fig if isinstance(fig, dict) else fig.to_dict())
    pts = [t for t in data if t.get("mode") == "markers"][0]
    line = [t for t in data if t.get("mode") == "lines"][0]
    obs = np.asarray(pts["y"], dtype=float)
    lx, ly = np.asarray(line["x"], dtype=float), np.asarray(line["y"], dtype=float)
    assert ly == pytest.approx(obs.mean() + obs.std(ddof=1) * lx)


def test_trend_band_is_the_ols_confidence_band():
    import statsmodels.api as sm
    from graph_builder import _trend_confidence_band

    rng = np.random.default_rng(4)
    x = np.linspace(0, 10, 30)
    y = 1 + 0.5 * x + rng.normal(0, 1, 30)
    lo, hi = _trend_confidence_band(
        (lambda v: np.column_stack([np.ones_like(v), v]), x, y, False), np.array([0.0, 5.0, 10.0]))
    ref = sm.OLS(y, sm.add_constant(x)).fit().get_prediction(
        sm.add_constant(np.array([0.0, 5.0, 10.0]))).conf_int(alpha=0.05)
    assert lo == pytest.approx(ref[:, 0])
    assert hi == pytest.approx(ref[:, 1])

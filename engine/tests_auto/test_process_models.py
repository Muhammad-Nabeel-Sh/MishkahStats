"""PROCESS-style models (tests/process_models.py): OLS identities and Johnson-Neyman by hand."""

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf

from analyzer import TEST_REGISTRY
from tests.process_models import johnson_neyman


def _run(df, **p):
    return TEST_REGISTRY["process"]["run"](df=df, dataset_id="d", n_boot=500, **p)


def _data(seed=1, n=300):
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n)
    w = rng.normal(0, 1, n)
    m1 = 0.5 * x + 0.3 * x * w + rng.normal(0, 1, n)
    m2 = 0.4 * m1 + 0.2 * x + rng.normal(0, 1, n)
    y = 0.3 * x + 0.6 * m1 + 0.4 * m2 + 0.2 * w + rng.normal(0, 1, n)
    return pd.DataFrame({"x": x, "w": w, "m1": m1, "m2": m2, "y": y, "c": rng.normal(0, 1, n)})


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def test_parallel_mediation_total_equals_direct_plus_indirect():
    df = _data()
    res = _run(df, x="x", y="y", mediators=["m1", "m2"], covariates=["c"], model="4")
    ind = {r[0]: r[1] for r in _table(res, "Indirect Effects")["data"]}
    a1 = smf.ols("m1 ~ x + c", df).fit().params["x"]
    b = smf.ols("y ~ x + m1 + m2 + c", df).fit().params
    assert ind["X → M1 → Y"] == pytest.approx(a1 * b["m1"], rel=1e-10)
    tot = {r[0]: r[1] for r in _table(res, "Total and Direct Effects")["data"]}
    assert tot["Total effect c"] == pytest.approx(tot["Direct effect c'"] + ind["Total indirect"], rel=1e-10)


def test_serial_mediation_paths():
    df = _data()
    res = _run(df, x="x", y="y", mediators=["m1", "m2"], model="6")
    ind = {r[0]: r[1] for r in _table(res, "Indirect Effects")["data"]}
    a1 = smf.ols("m1 ~ x", df).fit().params["x"]
    p2 = smf.ols("m2 ~ x + m1", df).fit().params
    b = smf.ols("y ~ x + m1 + m2", df).fit().params
    assert ind["X → M1 → M2 → Y"] == pytest.approx(a1 * p2["m1"] * b["m2"], rel=1e-10)
    tot = {r[0]: r[1] for r in _table(res, "Total and Direct Effects")["data"]}
    assert tot["Total effect c"] == pytest.approx(tot["Direct effect c'"] + ind["Total indirect"], rel=1e-10)


def test_moderated_mediation_index():
    df = _data()
    res = _run(df, x="x", y="y", mediators=["m1"], moderator="w", model="7")
    ind = {r[0]: r[1] for r in _table(res, "Indirect Effects")["data"]}
    a3 = smf.ols("m1 ~ x * w", df).fit().params["x:w"]
    b = smf.ols("y ~ x + m1", df).fit().params["m1"]
    assert ind["Index of moderated mediation"] == pytest.approx(a3 * b, rel=1e-10)


def test_moderation_and_johnson_neyman():
    df = _data()
    df["y2"] = 0.2 * df.x + 0.5 * df.x * df.w + np.random.default_rng(2).normal(0, 1, len(df))
    res = _run(df, x="x", y="y2", moderator="w", model="1")
    fit = smf.ols("y2 ~ x * w", df).fit()
    cond = _table(res, "Conditional Effects")["data"]
    wm = df.w.mean()
    mid = next(r for r in cond if r[0] == pytest.approx(wm))
    assert mid[1] == pytest.approx(fit.params["x"] + fit.params["x:w"] * wm, rel=1e-10)
    cv = fit.cov_params()
    jn = johnson_neyman(fit.params["x"], fit.params["x:w"], cv.loc["x", "x"], cv.loc["x", "x:w"], cv.loc["x:w", "x:w"],
                        int(fit.df_resid))
    from scipy import stats
    t2 = stats.t.ppf(0.975, fit.df_resid) ** 2
    for v in jn:
        eff = fit.params["x"] + fit.params["x:w"] * v
        var = cv.loc["x", "x"] + 2 * v * cv.loc["x", "x:w"] + v * v * cv.loc["x:w", "x:w"]
        assert eff ** 2 == pytest.approx(t2 * var, rel=1e-9)


def test_bad_specifications():
    df = _data()
    assert "two mediators" in _run(df, x="x", y="y", mediators=["m1"], model="6")["blocks"][0]["content"]
    assert "moderator" in _run(df, x="x", y="y", mediators=["m1"], model="7")["blocks"][0]["content"]

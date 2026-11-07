"""Generalized Estimating Equations: r_scripts/gee_model.R + gee_model_methods.py.

Estimates and robust (sandwich) standard errors are compared with statsmodels'
GEE, a separate implementation. Row order must not matter: geeglm reads
clusters as runs of consecutive rows, so the dialog sorts them first.
"""

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
import statsmodels.formula.api as smf

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_gee_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")) == title)


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _longitudinal(family="gaussian", seed=1, n=60, k=5):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"id": np.repeat(np.arange(n), k), "t": np.tile(np.arange(k), n).astype(float)})
    df["arm"] = np.where(df.id % 2, "trt", "ctl")
    u = rng.normal(0, 1, n)[df.id]
    df["id"] = [f"p{i:03d}" for i in df.id]  # text ids, as real data usually have
    eta = 0.2 + 0.5 * (df.arm == "trt") + 0.3 * df.t + 0.6 * u
    if family == "gaussian":
        df["y"] = eta + rng.normal(size=len(df))
    elif family == "binomial":
        df["y"] = rng.binomial(1, 1 / (1 + np.exp(-(eta - 1))))
    else:
        df["y"] = rng.poisson(np.exp(eta - 0.5))
    return df


SM_FAMILY = {"gaussian": sm.families.Gaussian(), "binomial": sm.families.Binomial(), "poisson": sm.families.Poisson()}


@pytest.mark.parametrize("family", ["gaussian", "binomial", "poisson"])
def test_independence_matches_statsmodels(family):
    df = _longitudinal(family)
    res = _run(df, dv="y", factors=["arm"], covariates=["t"], cluster="id", family=family, corstr="independence")
    fit = smf.gee("y ~ arm + t", "id", df, family=SM_FAMILY[family], cov_struct=sm.cov_struct.Independence()).fit(
        params_niter=200)
    rows = _rows(_table(res, "Coefficients"))
    for term, name in [("Intercept", "Intercept"), ("arm [trt]", "arm[T.trt]"), ("t", "t")]:
        assert rows[term][1] == pytest.approx(fit.params[name], abs=1e-7)
        assert rows[term][2] == pytest.approx(fit.bse[name], rel=1e-5)


@pytest.mark.parametrize("family", ["gaussian", "poisson"])
def test_exchangeable_matches_statsmodels(family):
    df = _longitudinal(family)
    res = _run(df, dv="y", factors=["arm"], covariates=["t"], cluster="id", family=family, corstr="exchangeable")
    fit = smf.gee("y ~ arm + t", "id", df, family=SM_FAMILY[family], cov_struct=sm.cov_struct.Exchangeable()).fit(
        params_niter=200)
    rows = _rows(_table(res, "Coefficients"))
    # The packages' moment estimates of alpha use slightly different df corrections
    # (0.1220 vs 0.1214 here), which moves Poisson estimates by ~3e-4 of an SE.
    for term, name in [("Intercept", "Intercept"), ("arm [trt]", "arm[T.trt]"), ("t", "t")]:
        assert rows[term][1] == pytest.approx(fit.params[name], abs=1e-3 * fit.bse[name])
        assert rows[term][2] == pytest.approx(fit.bse[name], rel=1e-3)
    alpha = _rows(_table(res, "Model Fit"))["Working correlation: alpha"][1]
    assert alpha == pytest.approx(fit.cov_struct.dep_params, rel=0.01)


def test_row_order_does_not_matter():
    df = _longitudinal()
    kw = dict(dv="y", factors=["arm"], covariates=["t"], cluster="id", order="t", corstr="ar1")
    a = _table(_run(df, **kw), "Coefficients")["data"]
    b = _table(_run(df.sample(frac=1, random_state=7).reset_index(drop=True), **kw), "Coefficients")["data"]
    np.testing.assert_allclose([r[1] for r in a], [r[1] for r in b], rtol=1e-10)
    np.testing.assert_allclose([r[2] for r in a], [r[2] for r in b], rtol=1e-8)


def test_saved_values_go_back_to_their_rows():
    df = _longitudinal().sample(frac=1, random_state=2).reset_index(drop=True)
    res = _run(df, dv="y", factors=["arm"], covariates=["t"], cluster="id", corstr="independence", save_fitted=True)
    fitted = np.array(res["save_columns"][0]["values"], float)
    ols = smf.ols("y ~ arm + t", df).fit()
    np.testing.assert_allclose(fitted, ols.fittedvalues.to_numpy(), rtol=1e-8)


def test_wald_tests_use_the_robust_covariance():
    df = _longitudinal()
    res = _run(df, dv="y", factors=["arm"], covariates=["t"], cluster="id")
    tests, coef = _rows(_table(res, "Tests of Model Effects")), _rows(_table(res, "Coefficients"))
    assert tests["t"][1] == pytest.approx(coef["t"][3] ** 2, rel=1e-8)
    assert tests["arm"][1] == pytest.approx(coef["arm [trt]"][3] ** 2, rel=1e-6)


def test_few_clusters_are_flagged():
    res = _run(_longitudinal(n=12), dv="y", covariates=["t"], cluster="id")
    assert any("Few clusters" in str(b.get("content", "")) for b in res["blocks"])


@pytest.mark.parametrize("params, expected", [
    ({"corstr": "ar1"}, "Order role"),
    ({"order": "dup"}, "repeats a value"),
    ({"family": "poisson", "trials": "n"}, "only applies to the binomial"),
    ({"family": "binomial", "link": "log"}, "not available"),
])
def test_bad_requests_explain_themselves(params, expected):
    df = _longitudinal("binomial").assign(n=3, dup=0.0)
    base = dict(dv="y", covariates=["t"], cluster="id", family="binomial")
    base.update(params)
    assert expected in _run(df, **base)["blocks"][0]["content"]

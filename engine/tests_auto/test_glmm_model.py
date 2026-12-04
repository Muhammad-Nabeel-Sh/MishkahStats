"""Generalized Mixed Models: r_scripts/glmm_model.R + glmm_model_methods.py.

The marginal likelihood of a random-intercept model is integrated here by
Gauss-Hermite quadrature and maximised with scipy, independently of lme4 and
glmmTMB; the dialog's adaptive-quadrature (or, for the negative binomial,
Laplace) fit must agree. lme4's cbpp example is the published check.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, special, stats

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_generalized_mixed_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")) == title)


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _cbpp():
    df = pd.read_csv(Path(__file__).parent / "data" / "cbpp.csv")
    return df.assign(period=df.period.astype(str), herd=df.herd.astype(str))


def _clustered(family, seed=5, groups=40, size=8):
    rng = np.random.default_rng(seed)
    g = np.repeat(np.arange(groups), size)
    x = rng.normal(size=g.size)
    u = rng.normal(0, 0.8, groups)[g]
    eta = -0.3 + 0.7 * x + u
    if family == "binomial":
        y = rng.binomial(1, special.expit(eta))
    elif family == "poisson":
        y = rng.poisson(np.exp(eta))
    else:
        mu = np.exp(eta)
        y = rng.negative_binomial(2.0, 2.0 / (2.0 + mu))
    return pd.DataFrame({"g": [f"c{i:02d}" for i in g], "x": x, "y": y})


def _gh_fit(df, family, nodes=60):
    """Maximum likelihood of y ~ x + (1 | g) by Gauss-Hermite quadrature."""
    z, w = np.polynomial.hermite.hermgauss(nodes)
    z, w = np.sqrt(2) * z, w / np.sqrt(np.pi)
    codes, _ = pd.factorize(df["g"])
    x, y = df["x"].to_numpy(), df["y"].to_numpy()

    def negll(th):
        b0, b1, log_s = th[:3]
        eta = (b0 + b1 * x)[:, None] + np.exp(log_s) * z[None, :]
        if family == "binomial":
            ll = y[:, None] * eta - np.logaddexp(0, eta)
        elif family == "poisson":
            ll = y[:, None] * eta - np.exp(eta) - special.gammaln(y + 1)[:, None]
        else:
            t = np.exp(th[3])
            mu = np.exp(eta)
            ll = (special.gammaln(y + t) - special.gammaln(t) - special.gammaln(y + 1))[:, None] \
                + t * np.log(t / (t + mu)) + y[:, None] * np.log(mu / (t + mu))
        per_group = np.zeros((codes.max() + 1, nodes))
        np.add.at(per_group, codes, ll)
        m = per_group.max(axis=1, keepdims=True)
        return -np.sum(m[:, 0] + np.log(np.exp(per_group - m) @ w))

    start = [0.0, 0.0, np.log(0.5)] + ([0.0] if family == "negbin" else [])
    fit = optimize.minimize(negll, start, method="BFGS", options={"gtol": 1e-10})
    fit = optimize.minimize(negll, fit.x, method="Nelder-Mead", options={"xatol": 1e-10, "fatol": 1e-12,
                                                                          "maxiter": 20000})
    return fit.x, -fit.fun


def test_cbpp_reproduces_the_published_fit():
    """Bates et al. (lme4 documentation): incidence of CBPP in 15 herds over 4 periods."""
    res = _run(_cbpp(), dv="incidence", trials="size", factors=["period"], groups=["herd"])
    rows = _rows(_table(res, "Fixed Effects"))
    for term, published in [("Intercept", -1.3985), ("period [2]", -0.9923), ("period [3]", -1.1287),
                            ("period [4]", -1.5803)]:
        assert rows[term][1] == pytest.approx(published, abs=2e-4)
    assert _table(res, "Random Effects")["data"][0][2] == pytest.approx(0.4125, abs=2e-4)
    assert rows["period [2]"][6] == pytest.approx(np.exp(rows["period [2]"][1]))
    assert "events out of size trials" in res["blocks"][0]["content"]


@pytest.mark.parametrize("family", ["binomial", "poisson"])
def test_quadrature_fit_matches_an_independent_integration(family):
    df = _clustered(family)
    (b0, b1, log_s), ll = _gh_fit(df, family)
    res = _run(df, dv="y", covariates=["x"], groups=["g"], family=family, estimation="agq", nagq=25)
    rows = _rows(_table(res, "Fixed Effects"))
    fit = _rows(_table(res, "Model Fit"))
    if family == "binomial":
        assert rows["Intercept"][1] == pytest.approx(b0, abs=2e-5)
        assert rows["x"][1] == pytest.approx(b1, abs=2e-5)
        assert _table(res, "Random Effects")["data"][0][3] == pytest.approx(np.exp(log_s), abs=5e-5)
        assert fit["Log-likelihood"][1] == pytest.approx(ll, abs=1e-5)
    else:
        # lme4's quadrature objective for Poisson differs from the exact integral by
        # about 0.003 here, which moves the optimum by ~0.2% of a standard error.
        for term, truth in (("Intercept", b0), ("x", b1)):
            assert rows[term][1] == pytest.approx(truth, abs=0.005 * rows[term][2])
        assert _table(res, "Random Effects")["data"][0][3] == pytest.approx(np.exp(log_s), rel=2e-3)
        assert fit["Log-likelihood"][1] == pytest.approx(ll, abs=0.01)


def test_negative_binomial_matches_an_independent_integration():
    """glmmTMB's Laplace approximation is close to, not equal to, the exact likelihood."""
    df = _clustered("negbin")
    (b0, b1, log_s, log_t), ll = _gh_fit(df, "negbin")
    res = _run(df, dv="y", covariates=["x"], groups=["g"], family="negbin")
    rows = _rows(_table(res, "Fixed Effects"))
    assert rows["Intercept"][1] == pytest.approx(b0, abs=0.01)
    assert rows["x"][1] == pytest.approx(b1, abs=0.01)
    fit = _rows(_table(res, "Model Fit"))
    assert fit["Negative binomial θ"][1] == pytest.approx(np.exp(log_t), rel=0.05)
    # The Laplace log-likelihood sits a little below the exact one (0.18 here).
    assert fit["Log-likelihood"][1] == pytest.approx(ll, abs=0.5)


def test_wald_tests_and_icc_follow_from_the_fit():
    df = _clustered("binomial").assign(arm=lambda d: np.where(d.x > 0, "b", "a"))
    res = _run(df, dv="y", factors=["arm"], groups=["g"], family="binomial", ss_type="3")
    coef = _rows(_table(res, "Fixed Effects"))
    test = _rows(_table(res, "Tests of Fixed Effects"))
    # One coefficient: the Wald chi-square is z squared, whatever the coding (the
    # test comes from a separate sum-coded fit, so it agrees to the optimiser's accuracy).
    assert test["arm"][1] == pytest.approx(coef["arm [b]"][3] ** 2, rel=1e-5)
    var = _table(res, "Random Effects")["data"][0][2]
    icc = _rows(_table(res, "Model Fit"))["ICC (latent scale): g"][1]
    assert icc == pytest.approx(var / (var + np.pi ** 2 / 3), rel=1e-10)


def test_random_term_lr_test_compares_with_a_glm():
    import statsmodels.api as sm
    df = _clustered("poisson")
    res = _run(df, dv="y", covariates=["x"], groups=["g"], family="poisson")
    ll_mixed = _rows(_table(res, "Model Fit"))["Log-likelihood"][1]
    glm = sm.GLM(df.y, sm.add_constant(df.x), family=sm.families.Poisson()).fit()
    lr = _table(res, "Tests of Random Effects")["data"][0]
    assert lr[2] == pytest.approx(2 * (ll_mixed - glm.llf), rel=1e-6)


def test_gamma_family_runs():
    rng = np.random.default_rng(3)
    df = _clustered("poisson").assign(y=lambda d: rng.gamma(2.0, np.exp(0.2 * d.x) / 2.0))
    res = _run(df, dv="y", covariates=["x"], groups=["g"], family="gamma")
    assert res["title"] != "Error", res["blocks"][0].get("content")
    assert "Dispersion (σ²)" in _rows(_table(res, "Model Fit"))


@pytest.mark.parametrize("params, expected", [
    ({"estimation": "agq", "random_slopes": ["x"]}, "exactly one random intercept"),
    ({"family": "negbin", "estimation": "agq"}, "use Laplace"),
    ({"family": "poisson", "trials": "n"}, "only applies to the binomial"),
    ({"groups": []}, "grouping variable"),
    ({"family": "binomial", "link": "log"}, "not available"),
])
def test_bad_requests_explain_themselves(params, expected):
    df = _clustered("binomial").assign(n=5)
    base = dict(dv="y", covariates=["x"], groups=["g"], family="binomial")
    base.update(params)
    res = _run(df, **base)
    assert expected in res["blocks"][0]["content"]

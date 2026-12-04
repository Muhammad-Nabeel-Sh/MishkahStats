"""R model fits must report the estimate that solves their estimating equations.

Each test measures a Newton correction at the reported estimates, in digits
relative to max(|estimate|, SE). The defaults of R's fitters stop on a small
change in the objective, which leaves 4-8 correct digits on ordinary data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.special import digamma, expit, polygamma

import r_bridge

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")

SEEDS = range(20)


def _run(action, params):
    return r_bridge.run_r(action, params)


def _params(x, y):
    return {"data": {"x": list(map(float, x)), "y": [v if isinstance(v, str) else float(v) for v in y]},
            "roles": {"dv": "y", "predictor": "x"}}


def _digits(beta, step, info):
    se = np.sqrt(np.diag(np.linalg.inv(info)))
    return float(-np.log10(max(np.max(np.abs(step) / np.maximum(np.abs(beta), se)), 1e-16)))


def _newton_digits(score, th):
    """Digits at ``th`` for a score function, with a numeric Jacobian of that score."""
    th = np.asarray(th, float)
    h = 1e-5 * np.maximum(np.abs(th), 1e-3)
    J = np.column_stack([(score(th + e) - score(th - e)) / (2 * e[i])
                         for i, e in enumerate(np.diag(h))])
    return _digits(th, np.linalg.solve(-J, score(th)), -J)


@pytest.mark.parametrize("family", ["binomial", "poisson"])
def test_canonical_glm_solves_the_score(family):
    worst = 99.0
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        x = rng.normal(size=150)
        if family == "binomial":
            y = rng.binomial(1, expit(x - 1))
            r = _run("logistic_regression", _params(x, y))
        else:
            y = rng.poisson(np.exp(0.5 + 0.6 * x))
            r = _run("poisson_regression", _params(x, y))
        b = np.array(r["estimate"])
        X = np.column_stack([np.ones_like(x), x])
        mu = expit(X @ b) if family == "binomial" else np.exp(X @ b)
        w = mu * (1 - mu) if family == "binomial" else mu
        info = (X.T * w) @ X
        worst = min(worst, _digits(b, np.linalg.solve(info, X.T @ (y - mu)), info))
    assert worst >= 11


def test_negative_binomial_solves_the_score():
    worst = theta_digits = 99.0
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        x = rng.normal(size=300)
        mu0 = np.exp(0.5 + 0.5 * x)
        y = rng.negative_binomial(0.3, 0.3 / (0.3 + mu0))
        r = _run("negative_binomial_regression", _params(x, y))
        b, t = np.array(r["estimate"]), float(r["theta"])
        X = np.column_stack([np.ones_like(x), x])
        mu = np.exp(X @ b)
        w = mu / (1 + mu / t)
        info = (X.T * w) @ X
        worst = min(worst, _digits(b, np.linalg.solve(info, X.T @ ((y - mu) / (1 + mu / t))), info))
        u = np.sum(digamma(y + t) - digamma(t) + np.log(t) + 1 - np.log(mu + t) - (y + t) / (mu + t))
        h = np.sum(polygamma(1, y + t) - polygamma(1, t) + 1 / t - 2 / (mu + t) + (y + t) / (mu + t) ** 2)
        theta_digits = min(theta_digits, -np.log10(max(abs(u / h) / t, 1e-16)))
    assert worst >= 8.5
    # MASS::theta.ml has its own fixed tolerance, which glm.control does not reach.
    assert theta_digits >= 5


def test_multinomial_solves_the_score():
    rng = np.random.default_rng(7)
    x = rng.normal(size=500)
    eta = np.column_stack([k * 0.6 * x - 0.3 * k for k in range(4)])
    p = np.exp(eta) / np.exp(eta).sum(axis=1, keepdims=True)
    yi = np.array([rng.choice(4, p=q) for q in p])
    r = _run("multinomial_logistic", _params(x, ["abcd"[i] for i in yi]))
    th = np.concatenate([row["estimate"] for row in r["rows"]])
    X = np.column_stack([np.ones_like(x), x])

    def score(t):
        e = np.column_stack([np.zeros(len(x)), X @ t.reshape(3, 2).T])
        P = np.exp(e) / np.exp(e).sum(axis=1, keepdims=True)
        return (X.T @ ((yi[:, None] == np.arange(4)) - P)[:, 1:]).T.ravel()

    assert _newton_digits(score, th) >= 11


def test_ordinal_solves_the_score():
    rng = np.random.default_rng(8)
    x = rng.normal(size=500)
    lat = x + rng.logistic(size=500)
    yi = np.searchsorted(np.quantile(lat, [1 / 6, 2 / 6, 3 / 6, 4 / 6, 5 / 6]), lat)
    r = _run("ordinal_logistic", _params(x, [str(i) for i in yi]))
    assert r["method"] == "R MASS::polr"

    def score(t):
        z = np.r_[-np.inf, t[1:], np.inf]
        a, l = z[yi + 1] - t[0] * x, z[yi] - t[0] * x
        Fa, Fl = expit(a), expit(l)
        fa, fl = Fa * (1 - Fa), Fl * (1 - Fl)
        p = Fa - Fl
        return np.r_[-np.sum(x * (fa - fl) / p),
                     [np.sum((fa / p)[yi == k]) - np.sum((fl / p)[yi == k + 1]) for k in range(5)]]

    assert _newton_digits(score, np.r_[r["estimate"], r["thresholds"]]) >= 11
    # The standard errors come from the Hessian at the solved estimates.
    assert np.all(np.atleast_1d(r["se"]) > 0)


@pytest.fixture()
def zip_data():
    rng = np.random.default_rng(9)
    x, z = rng.normal(size=400), rng.normal(size=400)
    y = rng.poisson(np.exp(1 + 0.5 * x)).astype(float)
    y[rng.random(400) < expit(-0.8 + 0.7 * z)] = 0
    return x, z, y


def test_zero_inflated_poisson_solves_the_score(zip_data):
    x, z, y = zip_data
    r = _run("zero_inflated_regression", {
        "data": {"x": x.tolist(), "z": z.tolist(), "y": y.tolist()},
        "roles": {"dv": "y", "predictors": ["x"], "inflate": ["z"]}, "model": "poisson"})
    X = np.column_stack([np.ones_like(x), x])
    Z = np.column_stack([np.ones_like(z), z])

    def score(t):
        mu, pi = np.exp(X @ t[:2]), expit(Z @ t[2:])
        p0 = pi + (1 - pi) * np.exp(-mu)
        ub = np.where(y == 0, -(1 - pi) * np.exp(-mu) * mu / p0, y - mu)
        ug = np.where(y == 0, pi * (1 - pi) * (1 - np.exp(-mu)) / p0, -pi)
        return np.r_[X.T @ ub, Z.T @ ug]

    assert _newton_digits(score, r["coefs"]) >= 11


def test_robust_regression_reaches_its_fixed_point():
    rng = np.random.default_rng(10)
    x = rng.normal(size=200)
    y = 1 + x + rng.normal(size=200)
    y[:40] += rng.normal(15, 3, size=40)
    r = _run("robust_regression", {"data": {"x": x.tolist(), "y": y.tolist()},
                                   "roles": {"dv": "y", "predictors": ["x"]}, "norm": "huber"})
    X = np.column_stack([np.ones_like(x), x])
    b = np.atleast_1d(r["coefs"])
    # One more iteration of rlm: rescale, reweight (Huber, k = 1.345), weighted LS.
    resid = y - X @ b
    u = resid / (np.median(np.abs(resid)) / 0.6745)
    w = np.minimum(1, 1.345 / np.maximum(np.abs(u), 1e-12))
    next_b = np.linalg.solve((X.T * w) @ X, (X.T * w) @ y)
    assert np.max(np.abs(next_b - b) / np.atleast_1d(r["se"])) < 1e-9


def test_ridge_matches_the_closed_form():
    rng = np.random.default_rng(11)
    n = 200
    X = rng.normal(size=(n, 3))
    X[:, 1] = X[:, 0] + rng.normal(scale=0.1, size=n)
    y = X @ np.array([1.0, 1.0, -0.5]) + rng.normal(size=n)
    r = _run("penalized_regression", {
        "data": {"a": X[:, 0].tolist(), "b": X[:, 1].tolist(), "c": X[:, 2].tolist(), "y": y.tolist()},
        "roles": {"dv": "y", "predictors": ["a", "b", "c"]}, "model": "ridge", "alpha": 0.1,
        "standardize": False})
    # glmnet minimises RSS/(2n) + lam/2 |b|^2 on y scaled to unit SD; lam here is 0.1 * 2/n.
    Xc, yc = X - X.mean(axis=0), y - y.mean()
    lam = 0.1 * 2 / n / np.sqrt(np.mean(yc ** 2))
    exact = np.linalg.solve(Xc.T @ Xc / n + lam * np.eye(3), Xc.T @ yc / n)
    assert np.max(np.abs(np.array(r["coefs"]) - exact) / np.abs(exact)) < 1e-7


def _clustered():
    rng = np.random.default_rng(12)
    m, k = 60, 5
    u = np.repeat(rng.normal(scale=0.8, size=m), k)
    x = rng.normal(size=m * k)
    return {"id": np.repeat(np.arange(m), k).astype(float).tolist(), "x": x.tolist(),
            "yb": rng.binomial(1, expit(-0.2 + 0.6 * x + u)).astype(float).tolist(),
            "yp": rng.poisson(np.exp(0.4 + 0.3 * x + u)).astype(float).tolist()}


def test_gee_matches_a_fully_converged_reference():
    # geese.control(epsilon = 1e-15, maxit = 1000) on these data.
    r = _run("gee", {"data": _clustered(), "roles": {"y": "yb", "fixed": ["x"], "group": ["id"]},
                     "family": "binomial", "corstr": "ar1"})
    got = [c["estimate"] for c in r["coefficients"]]
    assert got == pytest.approx(GEE_REFERENCE, rel=1e-9)


GEE_REFERENCE = [-0.0148529149158673, 0.5588887249322485]


# ── Python fallbacks (used only when R is unavailable) ──────────────────────
def test_newton_finish_solves_a_statsmodels_fit():
    from statsmodels.miscmodels.ordinal_model import OrderedModel

    from tests.regression import newton_finish

    rng = np.random.default_rng(13)
    x = rng.normal(size=500)
    lat = x + rng.logistic(size=500)
    y = pd.Series(pd.Categorical(pd.qcut(lat, 4, labels=False), ordered=True))
    model = OrderedModel(y, pd.DataFrame({"x": x}), distr="logit")
    bfgs = model.fit(method="bfgs", disp=False)
    done = newton_finish(model, bfgs)

    assert np.max(np.abs(model.score(np.asarray(done.params)))) < 1e-6
    assert np.max(np.abs(model.score(np.asarray(done.params)))) < np.max(np.abs(model.score(np.asarray(bfgs.params))))


def test_python_fallbacks_still_produce_results():
    from tests.extended_reg import beta_regression, tobit_regression, zero_inflated_regression
    from tests.regression import negative_binomial_regression, ordinal_logistic

    rng = np.random.default_rng(14)
    x = rng.normal(size=300)
    df = pd.DataFrame({
        "x": x,
        "count": rng.poisson(np.exp(0.5 + 0.5 * x)) * (rng.random(300) > 0.3),
        "share": np.clip(rng.beta(2 * expit(x) * 4 + 0.5, 3, size=300), 1e-4, 1 - 1e-4),
        "cens": np.maximum(0.5 + x + rng.normal(size=300), 0),
        "ord": pd.qcut(x + rng.logistic(size=300), 4, labels=False),
    })
    results = [
        tobit_regression(df, None, "cens", ["x"], lower=0),
        beta_regression(df, None, "share", ["x"]),
        zero_inflated_regression(df, None, "count", ["x"]),
        ordinal_logistic(df, None, "ord", "x"),
        negative_binomial_regression(df, None, "count", "x"),
    ]
    for res in results:
        assert res.get("blocks"), res

"""Cross-checks, batch 6: the Bayes factors (by numerical integration of the
published likelihoods and priors), SEM/CFA/growth (by direct maximum likelihood),
mixed and repeated-measures models (statsmodels, nlme), causal estimators (by their
formulas), clinical prediction summaries, the remaining two-sample tests and the
Explore summaries."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy import integrate, optimize, special, stats

from tests_auto.test_cross_checks_common import _metric, _num, _r, _run, _table, needs_r


@pytest.fixture(scope="module")
def w6():
    rng = np.random.default_rng(41)
    n = 150
    f1, f2 = rng.normal(size=n), rng.normal(size=n)
    d = pd.DataFrame({f"x{i}": 0.75 * f1 + rng.normal(0, 0.6, n) for i in (1, 2, 3)}
                     | {f"x{i}": 0.75 * f2 + rng.normal(0, 0.6, n) for i in (4, 5, 6)})
    d["g2"] = np.repeat(["c", "t"], n // 2)
    d["g3"] = np.tile(["a", "b", "c"], n // 3)
    d["y"] = 1 + 0.5 * d.x1 + 0.3 * (d.g2 == "t") + rng.normal(0, 1, n)
    d["z"] = rng.normal(0, 1, n)
    d["trt"] = (rng.random(n) < 1 / (1 + np.exp(-d.z))).astype(int)
    d["med"] = 0.6 * d.trt + 0.3 * d.z + rng.normal(0, 1, n)
    d["yo"] = 1 + 0.5 * d.trt + 0.7 * d.med + 0.4 * d.z + rng.normal(0, 1, n)
    d["yb"] = (rng.random(n) < 1 / (1 + np.exp(-(d.x1 + 0.5 * d.z)))).astype(int)
    for i in range(1, 6):
        d[f"b{i}"] = (f1 + rng.logistic(0, 1, n) > -0.5 + 0.25 * i).astype(int)
    d["w1"] = rng.normal(5, 1, n)
    d["w2"] = d.w1 + rng.normal(0.3, 1.4, n)
    d["v1"] = rng.normal(0, 1, n)
    d["v2"] = 0.5 * d.v1 + rng.normal(0, 1, n)
    d["ts"] = 10 + np.sin(np.arange(n) * 2 * np.pi / 12) * 3 + np.arange(n) * 0.03 + rng.normal(0, 0.8, n)
    d["meas"] = rng.normal(50, 2, n)
    d["pos"] = rng.lognormal(1, 0.6, n)
    d["m1"], d["m2"], d["m3"] = d.w1, d.w1 + rng.normal(0.3, 0.8, n), d.w1 + rng.normal(0.6, 0.8, n)
    return d


@pytest.fixture(scope="module")
def long6():
    rng = np.random.default_rng(43)
    ns, nt = 40, 4
    sid = np.repeat(np.arange(ns), nt)
    tm = np.tile(np.arange(nt), ns)
    grp = np.where(sid < ns // 2, "c", "t")
    u = rng.normal(0, 1, ns)[sid]
    y = 10 + 0.5 * tm + 0.8 * (grp == "t") * tm / 3 + u + rng.normal(0, 1, ns * nt)
    return pd.DataFrame({"sid": sid.astype(str), "tm": tm, "tmf": tm.astype(str), "grp": grp, "y": y})


# ── Bayes factors ────────────────────────────────────────────────────────────
@needs_r
def test_bayes_proportion_matches_the_logistic_prior_integral():
    res = _run("r_bayes_proportion", pd.DataFrame({"z": [0]}), successes=14, n=20, p=0.5)
    r = 0.5  # BayesFactor's "medium" scale on the log-odds

    def integrand(lam):
        pr = special.expit(special.logit(0.5) + lam)
        return stats.binom.pmf(14, 20, pr) * stats.logistic.pdf(lam, 0, r)

    bf = integrate.quad(integrand, -np.inf, np.inf)[0] / stats.binom.pmf(14, 20, 0.5)
    assert _metric(res, "Bayes factor", "BF₁₀") == pytest.approx(bf, rel=1e-4)


@needs_r
def test_bayes_correlation_matches_the_exact_likelihood_integral(w6):
    res = _run("r_bayes_correlation", w6, x="w1", y="w2")
    n = len(w6)
    r = float(np.corrcoef(w6.w1, w6.w2)[0, 1])
    a = 3.0  # stretched beta(1/rscale, 1/rscale), rscale "medium" = 1/3

    def loglik(rho):  # Jeffreys' exact density of r, up to a constant
        return ((n - 1) / 2 * np.log1p(-rho * rho) - (n - 1.5) * np.log1p(-rho * r)
                + np.log(special.hyp2f1(0.5, 0.5, n - 0.5, (1 + rho * r) / 2)))

    l0 = loglik(0.0)

    def integrand(rho):
        prior = ((1 + rho) / 2) ** (a - 1) * ((1 - rho) / 2) ** (a - 1) / (2 * special.beta(a, a))
        return math.exp(loglik(rho) - l0 - 30) * prior

    bf = integrate.quad(integrand, -1, 1, points=[r], limit=200)[0] * math.exp(30)
    assert _metric(res, "Bayes factor", "BF₁₀") == pytest.approx(bf, rel=2e-3)


def _jzs_interval(tval, ns, r, lo, hi):
    """BF(δ in (lo, hi) vs δ = 0) for one or more one-sample t statistics, Cauchy(0, r) prior."""
    tval, ns = np.atleast_1d(tval), np.atleast_1d(ns)
    l0 = sum(stats.t.logpdf(t, n - 1) for t, n in zip(tval, ns))
    mass = stats.cauchy.cdf(hi, 0, r) - stats.cauchy.cdf(lo, 0, r)

    def f(dl):
        ll = sum(stats.nct.logpdf(t, n - 1, dl * math.sqrt(n)) for t, n in zip(tval, ns))
        return math.exp(ll - l0) * stats.cauchy.pdf(dl, 0, r) / mass

    return integrate.quad(f, lo, hi, limit=200)[0]


@needs_r
def test_directional_bayes_t_test_matches_the_jzs_integral(w6):
    res = _run("r_bayes_ttest_directional", w6, x="w2", y="w1", paired=True)
    dd = (w6.w2 - w6.w1).to_numpy()
    n = len(dd)
    t = dd.mean() / (dd.std(ddof=1) / math.sqrt(n))
    plus = _jzs_interval(t, n, 0.707, 0, np.inf)
    minus = _jzs_interval(t, n, 0.707, -np.inf, 0)
    assert _metric(res, "Bayes factor", "BF₁₀") == pytest.approx(plus, rel=1e-4)
    assert _metric(res, "Bayes factor", "BF (interval vs its complement)") == pytest.approx(plus / minus, rel=1e-4)


@needs_r
def test_bayes_meta_t_matches_the_product_likelihood_integral():
    res = _run("r_bayes_meta_ttest", pd.DataFrame({"z": [0]}), t="2.1, 1.4, 2.8", n="20, 30, 25",
               direction="greater", rscale=0.707)
    bf = _jzs_interval([2.1, 1.4, 2.8], [20, 30, 25], 0.707, 0, np.inf)
    assert _metric(res, "Bayes factor", "BF₁₀") == pytest.approx(bf, rel=1e-4)


def _zs_bf(r2, n, p, rscale=math.sqrt(2) / 4):
    """Zellner–Siow BF of a p-predictor linear model against the intercept-only model."""
    def f(g):
        return math.exp((n - p - 1) / 2 * math.log1p(g) - (n - 1) / 2 * math.log1p(g * (1 - r2))
                        + stats.invgamma.logpdf(g, 0.5, scale=rscale ** 2 * n / 2))

    return integrate.quad(f, 0, np.inf, limit=400)[0]


@needs_r
def test_bayes_regression_and_subsets_match_the_zellner_siow_integral(w6):
    import statsmodels.formula.api as smf

    n = len(w6)
    r2 = {m: smf.ols(f"y ~ {m}", w6).fit().rsquared for m in ("x1", "z", "x1 + z")}
    res = _run("r_bayes_regression", w6, dv="y", predictors=["x1", "z"])
    assert _metric(res, "Bayes factor", "BF₁₀") == pytest.approx(_zs_bf(r2["x1 + z"], n, 2), rel=1e-3)
    res = _run("r_bayes_regression_subsets", w6, dv="y", predictors=["x1", "z"])
    got = {r[0]: _num(r[1]) for r in _table(res, "Predictor subsets")["data"]}
    for m, p in (("x1", 1), ("z", 1), ("x1 + z", 2)):
        assert got[m] == pytest.approx(_zs_bf(r2[m], n, p), rel=1e-3)


@needs_r
def test_bayes_contingency_matches_gunel_dickey(w6):
    res = _run("r_bayes_contingency", w6, row="g2", col="g3", sampling="jointMulti")
    y = pd.crosstab(w6.g2, w6.g3).to_numpy().astype(float)

    def logD(a):
        a = np.asarray(a, float).ravel()
        return special.gammaln(a).sum() - special.gammaln(a.sum())

    a = np.ones_like(y)
    xi_r = a.sum(1) - (y.shape[1] - 1)
    xi_c = a.sum(0) - (y.shape[0] - 1)
    log_bf10 = (logD(y + a) - logD(a)) - (logD(y.sum(1) + xi_r) - logD(xi_r) + logD(y.sum(0) + xi_c) - logD(xi_c))
    assert _metric(res, "Bayes factor", "BF₁₀") == pytest.approx(math.exp(log_bf10), rel=1e-6)


# ── SEM ──────────────────────────────────────────────────────────────────────
def _ml_fit(S, n, implied, x0):
    """Minimise the ML discrepancy log|Σ| + tr(SΣ⁻¹) − log|S| − p (covariances only)."""
    p = S.shape[0]
    ld_s = np.linalg.slogdet(S)[1]

    def F(th):
        sig = implied(th)
        sgn, ld = np.linalg.slogdet(sig)
        if sgn <= 0:
            return 1e10
        return ld + np.trace(S @ np.linalg.inv(sig)) - ld_s - p

    r = optimize.minimize(F, x0, method="BFGS", options={"gtol": 1e-10, "maxiter": 20000})
    r = optimize.minimize(F, r.x, method="Nelder-Mead", options={"xatol": 1e-10, "fatol": 1e-14, "maxiter": 40000})
    return r.x, n * r.fun


@needs_r
def test_cfa_matches_direct_maximum_likelihood(w6):
    cols = ["x1", "x2", "x3", "x4", "x5", "x6"]
    res = _run("r_cfa", w6, variables=cols, model="F1 =~ x1 + x2 + x3; F2 =~ x4 + x5 + x6")
    X = w6[cols].to_numpy()
    S = np.cov(X.T, ddof=0)  # lavaan's default (likelihood = "normal")

    def implied(th):
        lam = np.zeros((6, 2))
        lam[0, 0], lam[1, 0], lam[2, 0] = 1, th[0], th[1]
        lam[3, 1], lam[4, 1], lam[5, 1] = 1, th[2], th[3]
        phi = np.array([[th[4], th[6]], [th[6], th[5]]])
        return lam @ phi @ lam.T + np.diag(th[7:13])

    th, chi2 = _ml_fit(S, len(X), implied, np.r_[1, 1, 1, 1, 0.5, 0.5, 0.0, np.full(6, 0.4)])
    assert _metric(res, "Model fit", "chisq") == pytest.approx(chi2, abs=6e-3)
    got = {r[0]: _num(r[1]) for r in _table(res, "Parameters")["data"]}
    assert got["F1 =~ x2"] == pytest.approx(th[0], abs=6e-4)
    assert got["F2 =~ x5"] == pytest.approx(th[2], abs=6e-4)


@needs_r
def test_observed_path_model_equals_ols(w6):
    import statsmodels.formula.api as smf

    res = _run("r_sem", w6, variables=["y", "x1", "z"], model="y ~ x1 + z")
    fit = smf.ols("y ~ x1 + z", w6).fit()
    got = {r[0]: _num(r[1]) for r in _table(res, "Parameters")["data"]}
    assert got["y ~ x1"] == pytest.approx(fit.params["x1"], abs=6e-5)
    assert got["y ~ z"] == pytest.approx(fit.params["z"], abs=6e-5)
    assert got["y ~~ y"] == pytest.approx(fit.ssr / len(w6), abs=6e-5)


@needs_r
def test_linear_growth_model_matches_direct_maximum_likelihood(w6):
    cols = ["m1", "m2", "m3"]
    res = _run("r_growth", w6, variables=cols, model="i =~ 1*m1 + 1*m2 + 1*m3; s =~ 0*m1 + 1*m2 + 2*m3")
    X = w6[cols].to_numpy()
    n = len(X)
    S = np.cov(X.T, ddof=0)
    mbar = X.mean(0)
    L = np.array([[1, 0], [1, 1], [1, 2.0]])
    ld_s = np.linalg.slogdet(S)[1]

    def F(th):
        a = th[:2]
        psi = np.array([[th[2], th[4]], [th[4], th[3]]])
        sig = L @ psi @ L.T + np.diag(th[5:8])
        sgn, ld = np.linalg.slogdet(sig)
        if sgn <= 0:
            return 1e10
        inv = np.linalg.inv(sig)
        dm = mbar - L @ a
        return ld + np.trace(S @ inv) - ld_s - 3 + dm @ inv @ dm

    x0 = np.r_[mbar[0], 0.3, 1, 0.1, 0, 0.5, 0.5, 0.5]
    r = optimize.minimize(F, x0, method="Nelder-Mead", options={"xatol": 1e-10, "fatol": 1e-14, "maxiter": 60000})
    assert _metric(res, "Model fit", "chisq") == pytest.approx(n * r.fun, abs=6e-3)


# ── mixed and repeated-measures models ───────────────────────────────────────
def _mixedlm(long6, formula):
    import statsmodels.formula.api as smf

    return smf.mixedlm(formula, long6, groups=long6["sid"]).fit(reml=True)


@needs_r
def test_emmeans_match_the_cell_means_of_the_mixed_model(long6):
    res = _run("r_emmeans_compare", long6, y="y", fixed=["grp", "tmf"], random=[], group=["sid"], spec="grp")
    fit = _mixedlm(long6, "y ~ grp + tmf")
    grid = pd.DataFrame([(g, t) for g in ("c", "t") for t in "0123"], columns=["grp", "tmf"])
    pred = fit.predict(grid)
    emm = pred.groupby(grid.grp).mean()
    rows = {r[0]: _num(r[1]) for r in _table(res, "Estimated marginal means")["data"]}
    assert rows["c"] == pytest.approx(emm["c"], abs=2e-3)
    assert rows["t"] == pytest.approx(emm["t"], abs=2e-3)
    ctr = _table(res, "Contrasts")["data"][0]
    assert _num(ctr[1]) == pytest.approx(emm["c"] - emm["t"], abs=2e-3)


@needs_r
def test_mixed_diagnostics_icc_and_r2_match_the_variance_components(long6):
    res = _run("r_mixed_diagnostics", long6, y="y", fixed=["tm"], random=[], group=["sid"])
    fit = _mixedlm(long6, "y ~ tm")
    su, se = float(fit.cov_re.iloc[0, 0]), float(fit.scale)
    vf = np.var(fit.fe_params["tm"] * long6.tm, ddof=1)
    perf = {r[0]: _num(r[1]) for r in _table(res, "Model performance")["data"]}
    assert perf["ICC"] == pytest.approx(su / (su + se), abs=2e-3)
    assert perf["R2_marginal"] == pytest.approx(vf / (vf + su + se), abs=2e-3)
    assert perf["R2_conditional"] == pytest.approx((vf + su) / (vf + su + se), abs=2e-3)


@needs_r
def test_cluster_cooks_distance_matches_refits(long6):
    res = _run("r_mixed_influence", long6, y="y", fixed=["tm"], random=[], group=["sid"])
    full = _mixedlm(long6, "y ~ tm")
    beta = full.fe_params.to_numpy()
    V = full.cov_params().iloc[:2, :2].to_numpy()
    rows = _table(res, "Most influential clusters")["data"][:3]
    for cl, d in rows:
        sub = long6[long6.sid != cl]
        b = _mixedlm(sub, "y ~ tm").fe_params.to_numpy()
        cd = (b - beta) @ np.linalg.solve(V, b - beta) / 2
        assert _num(d) == pytest.approx(cd, rel=2e-2, abs=1e-4)


@needs_r
def test_mmrm_unstructured_matches_nlme_gls(long6, tmp_path):
    res = _run("r_mmrm", long6, outcome="y", time="tmf", subject="sid", group=["grp"])
    ref = _r(tmp_path, long6, """
library(nlme)
d$tmf <- factor(d$tmf); d$grp <- factor(d$grp); d$sid <- factor(d$sid)
d$tix <- as.integer(d$tmf)
f <- gls(y ~ grp + grp:tmf, data = d, correlation = corSymm(form = ~ tix | sid),
         weights = varIdent(form = ~ 1 | tmf), method = "REML")
out <- list(b = unname(coef(f)), se = unname(sqrt(diag(vcov(f)))), nm = names(coef(f)))
""")
    got = {r[0]: (_num(r[1]), _num(r[2])) for r in _table(res, "MMRM fixed effects")["data"]}
    for nm, b, se in zip(ref["nm"], ref["b"], ref["se"]):
        assert got[nm][0] == pytest.approx(b, abs=2e-3)
        assert got[nm][1] == pytest.approx(se, abs=2e-3)


@needs_r
def test_repeated_measures_manova_matches_statsmodels_on_differences(w6):
    from statsmodels.multivariate.manova import MANOVA

    res = _run("r_rm_manova", w6, measures=["m1", "m2", "m3"], group="g2")
    d = pd.DataFrame({"d1": w6.m2 - w6.m1, "d2": w6.m3 - w6.m1, "g2": w6.g2})
    mv = MANOVA.from_formula("d1 + d2 ~ g2", d).mv_test()
    rows = {r[0]: r for r in _table(res, "Within-subject multivariate tests")["data"]}
    assert _num(rows["time"][2]) == pytest.approx(mv.results["Intercept"]["stat"].loc["Pillai's trace", "Value"],
                                                  rel=1e-8)
    assert _num(rows["g2:time"][2]) == pytest.approx(mv.results["g2"]["stat"].loc["Pillai's trace", "Value"],
                                                     rel=1e-8)


# ── survival and clinical prediction ─────────────────────────────────────────
@needs_r
def test_time_varying_cox_matches_statsmodels_counting_process():
    from statsmodels.duration.hazard_regression import PHReg

    rng = np.random.default_rng(45)
    rows = []
    for i in range(80):
        x = rng.normal()
        t0 = 0.0
        for k in range(3):
            t1 = t0 + rng.exponential(4)
            ev = int(rng.random() < 0.3 * np.exp(0.5 * x))
            rows.append((i, t0, t1, ev, x + 0.2 * k))
            t0 = t1
            if ev:
                break
    d = pd.DataFrame(rows, columns=["id", "start", "stop", "ev", "xv"])
    res = _run("r_cox_time_varying", d, start="start", stop="stop", status="ev", predictors=["xv"])
    fit = PHReg(d.stop, d[["xv"]], status=d.ev, entry=d.start, ties="efron").fit()
    row = _table(res, "Coefficient estimates")["data"][0]
    assert _num(row[1]) == pytest.approx(fit.params[0], abs=6e-5)
    assert _num(row[2]) == pytest.approx(fit.bse[0], abs=6e-5)


@needs_r
def test_decision_curve_net_benefit_matches_the_formula(w6):
    import statsmodels.api as sm

    res = _run("r_decision_curve", w6, outcome="yb", predictors=["x1", "z"])
    risk = sm.Logit(w6.yb, sm.add_constant(w6[["x1", "z"]])).fit(disp=0).predict()
    y = w6.yb.to_numpy()
    n = len(y)
    rows = {r[0]: r for r in _table(res, "Net benefit")["data"]}
    cols = [c["name"] for c in _table(res, "Net benefit")["columns"]]
    for pt in (0.1, 0.2, 0.3, 0.4):
        pos = risk >= pt
        nb = (pos & (y == 1)).sum() / n - (pos & (y == 0)).sum() / n * pt / (1 - pt)
        nb_all = y.mean() - (1 - y.mean()) * pt / (1 - pt)
        row = rows[f"{pt:.2f}"]
        assert _num(row[cols.index("Prediction model")]) == pytest.approx(nb, abs=6e-5)
        assert _num(row[cols.index("Treat All")]) == pytest.approx(nb_all, abs=6e-5)


@needs_r
def test_prediction_validation_apparent_indices(w6):
    import statsmodels.api as sm
    from sklearn.metrics import roc_auc_score

    res = _run("r_prediction_validate", w6, outcome="yb", predictors=["x1", "z"], B=50)
    fit = sm.Logit(w6.yb, sm.add_constant(w6[["x1", "z"]])).fit(disp=0)
    p = fit.predict()
    rows = {r[0]: _num(r[1]) for r in _table(res, "Validation indices")["data"]}
    assert rows["Dxy"] == pytest.approx(2 * (roc_auc_score(w6.yb, p) - 0.5), abs=6e-5)
    n = len(w6)
    lr = 2 * (fit.llf - fit.llnull)
    r2n = (1 - math.exp(-lr / n)) / (1 - math.exp(2 * fit.llnull / n))
    assert rows["R2"] == pytest.approx(r2n, abs=6e-5)


@needs_r
def test_univariate_screening_regression_matches_logistic_fits(w6):
    import statsmodels.api as sm

    res = _run("r_univariate_regression", w6, outcome="yb", predictors=["x1", "z"], model_type="logistic")
    for r in _table(res, "Univariate Regression")["data"]:
        fit = sm.Logit(w6.yb, sm.add_constant(w6[[r[0]]])).fit(disp=0)
        assert _num(r[2]) == pytest.approx(math.exp(fit.params[r[0]]), abs=0.006)
        assert _num(r[4]) == pytest.approx(fit.pvalues[r[0]], rel=5e-3)  # R's glm stops at epsilon 1e-8


# ── causal ───────────────────────────────────────────────────────────────────
@needs_r
def test_aipw_matches_the_influence_function_formula(w6):
    import statsmodels.api as sm

    res = _run("r_aipw", w6, treatment="trt", outcome="yo", covariates=["z"])
    X = sm.add_constant(w6[["z"]])
    g = np.clip(sm.Logit(w6.trt, X).fit(disp=0).predict(), 0.01, 0.99)
    t, y = w6.trt.to_numpy(), w6.yo.to_numpy()
    m1 = sm.OLS(y[t == 1], X[t == 1]).fit().predict(X)
    m0 = sm.OLS(y[t == 0], X[t == 0]).fit().predict(X)
    psi = (m1 - m0) + t * (y - m1) / g - (1 - t) * (y - m0) / (1 - g)
    assert _metric(res, "Doubly-robust ATE", "ATE") == pytest.approx(psi.mean(), abs=6e-5)
    assert _metric(res, "Doubly-robust ATE", "SE") == pytest.approx(psi.std(ddof=1) / math.sqrt(len(psi)), abs=6e-5)


@needs_r
def test_mediation_point_estimates_are_products_of_coefficients(w6):
    import statsmodels.formula.api as smf

    res = _run("r_mediation", w6, treatment="trt", mediator="med", outcome="yo", covariates=["z"], boot=100)
    a = smf.ols("med ~ trt + z", w6).fit().params["trt"]
    fit = smf.ols("yo ~ trt + med + z", w6).fit()
    rows = {r[0]: _num(r[1]) for r in _table(res, "Causal mediation effects")["data"]}
    assert rows["ACME"] == pytest.approx(a * fit.params["med"], abs=6e-5)
    assert rows["ADE"] == pytest.approx(fit.params["trt"], abs=6e-5)
    assert rows["Total effect"] == pytest.approx(a * fit.params["med"] + fit.params["trt"], abs=6e-5)


@needs_r
def test_dag_adjustment_set_is_the_backdoor_set():
    res = _run("r_dag", pd.DataFrame({"z": [0]}), dag="dag { X -> Y; Z -> X; Z -> Y; W -> Y; X -> M -> Y }",
               exposure="X", outcome="Y")
    sets = [b["content"] for b in res["blocks"] if "Minimal adjustment set" in str(b.get("content"))]
    assert float(len(sets)) == pytest.approx(1.0)
    assert sets[0].endswith(": Z")


# ── item DIF ─────────────────────────────────────────────────────────────────
@needs_r
def test_mantel_haenszel_dif_matches_the_formula(w6):
    res = _run("r_dif", w6, variables=["b1", "b2", "b3", "b4", "b5"], group="g2", method="MH")
    items = ["b1", "b2", "b3", "b4", "b5"]
    score = w6[items].sum(1)
    foc = (w6.g2 == "t").to_numpy()
    for r in _table(res, "DIF tests")["data"]:
        it = w6[r[0]].to_numpy()
        a_sum = e_sum = v_sum = num = den = 0.0
        for s in np.unique(score):
            k = (score == s).to_numpy()
            ref, fo = k & ~foc, k & foc
            A, B = (it[ref] == 1).sum(), (it[ref] == 0).sum()
            C, D = (it[fo] == 1).sum(), (it[fo] == 0).sum()
            T = A + B + C + D
            if T < 2:
                continue
            nr, nf, m1, m0 = A + B, C + D, A + C, B + D
            a_sum += A
            e_sum += nr * m1 / T
            v_sum += nr * nf * m1 * m0 / (T * T * (T - 1))
            num += A * D / T
            den += B * C / T
        mh = (abs(a_sum - e_sum) - 0.5) ** 2 / v_sum
        assert _num(r[1]) == pytest.approx(mh, abs=6e-4)
        assert _num(r[2]) == pytest.approx(num / den, abs=6e-4)


# ── two-sample and unit-root tests ───────────────────────────────────────────
@needs_r
def test_epps_singleton_matches_scipy(w6):
    res = _run("r_epps_singleton", w6, x="w1", y="w2")
    ref = stats.epps_singleton_2samp(w6.w1, w6.w2)
    assert _metric(res, "Non-parametric test", "W statistic") == pytest.approx(ref.statistic, rel=1e-8)
    assert _metric(res, "Non-parametric test", "p-value (χ² approx.)") == pytest.approx(ref.pvalue, rel=1e-6)


@needs_r
def test_moses_extreme_reactions_matches_the_formula(w6):
    res = _run("r_moses_test", w6, x="w1", y="w2")
    x, y = w6.w1.to_numpy(), w6.w2.to_numpy()
    nk, ne = len(x), len(y)
    h = max(int(0.05 * nk), 1)
    r1 = np.sort(stats.rankdata(-np.r_[x, y])[:nk])[h:nk - h]
    s = math.ceil(r1.max() - r1.min() + 1)
    tmp = sum(math.comb(i + nk - 2 * h - 2, i) * math.comb(ne + 2 * h + 1 - i, ne - i) for i in range(s - nk + 2 * h + 1))
    assert _metric(res, "Non-parametric test", "S statistic") == pytest.approx(float(s))
    assert _metric(res, "Non-parametric test", "p-value") == pytest.approx(tmp / math.comb(nk + ne, nk), rel=1e-8)


@needs_r
def test_omnibus_ecdf_statistics_match_their_definitions(w6):
    res = _run("r_zhang_two_sample", w6, x="w1", y="w2", nboot=200)
    x, y = w6.w1.to_numpy(), w6.w2.to_numpy()
    z = np.r_[x, y]
    m, n, N = len(x), len(y), len(z)

    def ecdf(s, at):
        return np.searchsorted(np.sort(s), at, side="right") / len(s)

    H, Fa, Fb = ecdf(z, z), ecdf(x, z), ecdf(y, z)
    dd = (Fa - Fb) ** 2
    zc = m * n / N ** 2 * dd.sum()
    za = m * n / N ** 2 * (dd / np.maximum(H * (1 - H), 1e-12)).sum()

    def kl(f):
        ok = (f > 0) & (H > 0)
        out = np.zeros_like(f)
        out[ok] = f[ok] * np.log(f[ok] / H[ok])
        return out

    zk = m * n / N * (kl(Fa) + kl(Fb)).sum()
    t = "Non-parametric test"
    assert _metric(res, t, "CvM distance") == pytest.approx(zc, rel=1e-8)
    assert _metric(res, t, "AD-weighted") == pytest.approx(za, rel=1e-8)
    assert _metric(res, t, "Kullback–Leibler") == pytest.approx(zk, rel=1e-8)


@needs_r
def test_phillips_perron_statistic_matches_the_formula(w6):
    res = _run("r_phillips_perron", w6, x="ts")
    x = w6.ts.to_numpy()
    yt, yt1 = x[1:], x[:-1]
    n = len(yt)
    tt = np.arange(1, n + 1) - n / 2
    Xm = np.column_stack([np.ones(n), tt, yt1])
    beta, *_ = np.linalg.lstsq(Xm, yt, rcond=None)
    u = yt - Xm @ beta
    ssqru = (u ** 2).sum() / n
    lag = int(4 * (n / 100) ** 0.25)
    ssqrtl = ssqru + 2 / n * sum((1 - s / (lag + 1)) * (u[s:] * u[:-s]).sum() for s in range(1, lag + 1))
    i = np.arange(1, n + 1)
    Dx = (n * n * (n * n - 1) * (yt1 ** 2).sum() / 12 - n * (yt1 * i).sum() ** 2
          + n * (n + 1) * (yt1 * i).sum() * yt1.sum() - n * (n + 1) * (2 * n + 1) * yt1.sum() ** 2 / 6)
    stat = n * (beta[2] - 1) - n ** 6 / (24 * Dx) * (ssqrtl - ssqru)
    assert _metric(res, "Phillips-Perron", "PP statistic") == pytest.approx(stat, rel=1e-8)


# ── control charts, transformations, Explore ─────────────────────────────────
def test_mewma_statistic_and_signals_match_the_recursion(w6):
    res = _run("quality_mewma", w6, variables=["v1", "v2"], lam=0.1)
    X = w6[["v1", "v2"]].to_numpy()
    mu, S = X.mean(0), np.cov(X.T)
    zv = np.zeros(2)
    mev = []
    for i, x in enumerate(X, start=1):
        zv = 0.1 * (x - mu) + 0.9 * zv
        sz = 0.1 / 1.9 * (1 - 0.9 ** (2 * i)) * S
        mev.append(zv @ np.linalg.solve(sz, zv))
    ucl = _metric(res, "MEWMA chart", "UCL")
    assert _metric(res, "MEWMA chart", "Out of control") == pytest.approx(float((np.array(mev) > ucl).sum()))
    assert 9 < ucl < 16  # simulated in-control limit for p = 2, λ = 0.1 (Lowry et al. h ≈ 10.8 for ARL 200)


def test_precontrol_zone_counts(w6):
    res = _run("quality_precontrol", w6, measure="meas", lsl=44, usl=56)
    x = w6.meas.to_numpy()
    green = ((x >= 47) & (x <= 53)).sum()
    red = ((x < 44) | (x > 56)).sum()
    text = next(b["content"] for b in res["blocks"] if "green" in str(b.get("content")))
    import re
    got = [float(re.search(r"(\d+) green", text).group(1)), float(re.search(r"(\d+) red", text).group(1))]
    assert got == pytest.approx([float(green), float(red)])


@needs_r
def test_box_cox_lambda_matches_the_profile_likelihood(w6, tmp_path):
    res = _run("transformation_explorer", w6, dv="pos")
    ref = _r(tmp_path, w6[["pos"]], """
ll <- function(l) { y <- if (abs(l) < 1e-12) log(d$pos) else (d$pos^l - 1) / l
  n <- length(y); -n / 2 * log(mean((y - mean(y))^2)) + (l - 1) * sum(log(d$pos)) }
out <- list(l = optimize(ll, c(-3, 3), maximum = TRUE, tol = 1e-10)$maximum)
""")
    assert _metric(res, "Transformation Explorer", "Optimal λ") == pytest.approx(ref["l"], abs=1e-4)


def test_explore_boxplot_scatter_and_qq_summaries(w6):
    res = _run("explore_boxplot", w6, variable="w1")
    text = res["blocks"][0]["content"] if res["blocks"][0].get("type") == "info" else \
        next(b["content"] for b in res["blocks"] if "Median" in str(b.get("content")))
    q1, med, q3 = np.percentile(w6.w1, [25, 50, 75])
    assert float(text.split("Median = ")[1].split(",")[0]) == pytest.approx(med, abs=0.006)
    lo, hi = [float(v) for v in text.split("IQR = [")[1].split("]")[0].split(",")]
    assert [lo, hi] == pytest.approx([q1, q3], abs=6e-4)
    res = _run("explore_scatter", w6, variables=["w1", "w2"])
    text = next(b["content"] for b in res["blocks"] if "Pearson r" in str(b.get("content")))
    assert float(text.split("r = ")[1].split()[0]) == pytest.approx(np.corrcoef(w6.w1, w6.w2)[0, 1], abs=6e-5)
    res = _run("explore_qq", w6, variable="w1")
    text = next(b["content"] for b in res["blocks"] if "correlation" in str(b.get("content")))
    nq = len(w6)
    theo = stats.norm.ppf((np.arange(1, nq + 1) - 0.5) / nq)  # R's ppoints for n > 10
    r = np.corrcoef(theo, np.sort(w6.w1))[0, 1]
    assert float(text.split("correlation = ")[1].split(")")[0]) == pytest.approx(r, abs=6e-5)


def test_explore_variable_overview_counts(w6):
    d = w6[["w1", "g2"]].copy()
    d.loc[[1, 2], "w1"] = np.nan
    res = _run("explore_variable_overview", d)
    rows = {r[0]: r for r in _table(res, "Variable Overview")["data"]}
    assert _num(rows["w1"][3]) == pytest.approx(float(d.w1.notna().sum()))
    assert _num(rows["w1"][4]) == pytest.approx(2.0)
    assert _num(rows["g2"][5]) == pytest.approx(2.0)


@needs_r
def test_explore_qq_reference_line_is_rs_qqline_on_any_scale(tmp_path):
    """The line goes through the quartiles, as R's qqline(), so data far from mean 0 and SD 1 still lie on it."""
    rng = np.random.default_rng(3)
    d = pd.DataFrame({"v": 120 + 15 * rng.normal(size=60)})
    res = _run("explore_qq", d, variable="v")
    fig = next(b["plotly"] for b in res["blocks"] if b.get("type") == "figure")
    line = next(t for t in fig["data"] if str(t.get("name", "")).startswith("Reference"))
    (x0, x1), (y0, y1) = line["x"], line["y"]
    slope = (y1 - y0) / (x1 - x0)
    ref = _r(tmp_path, d, """
y <- quantile(d$v, c(0.25, 0.75), names = FALSE); x <- qnorm(c(0.25, 0.75))
slope <- diff(y) / diff(x)   # the body of stats::qqline (type 7 quantiles)
out <- list(slope = slope, int = y[1] - slope * x[1], qx = range(qqnorm(d$v, plot.it = FALSE)$x))
""")
    assert slope == pytest.approx(ref["slope"], rel=1e-9)
    assert y0 - slope * x0 == pytest.approx(ref["int"], rel=1e-9)
    assert [x0, x1] == pytest.approx(ref["qx"], rel=1e-9)


def test_explore_scatter_matrix_needs_no_webgl(w6):
    """The matrix uses plain scatter plots with histograms on the diagonal, so it draws
    without WebGL (Plotly's Splom is WebGL-only) and its note is true."""
    d = w6[["w1", "w2"]].copy()
    d["w3"] = d.w1 * 2 + 1
    res = _run("explore_scatter", d, variables=["w1", "w2", "w3"])
    fig = next(b for b in res["blocks"] if b.get("type") == "figure")
    traces = fig["plotly"]["data"] if "plotly" in fig else fig["figure"]["data"]
    assert sorted({t["type"] for t in traces}) == ["histogram", "scatter"]
    assert [t["type"] for t in traces].count("histogram") == 3
    assert "Diagonal shows distributions" in str(res["blocks"])

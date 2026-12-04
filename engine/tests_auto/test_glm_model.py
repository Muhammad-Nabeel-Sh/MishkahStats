"""Generalized Linear Models: r_scripts/glm_model.R + glm_model_methods.py.

Estimates, SEs and likelihoods are compared with statsmodels, a separate GLM
implementation, and the effect tests are rebuilt here as explicit model
comparisons. One published example (Dobson 1990) checks the Poisson fit.
"""

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import optimize, stats

import r_bridge
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(df, **params):
    return TEST_REGISTRY["r_generalized_linear_model"]["run"](df=df, dataset_id="d", **params)


def _table(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")).startswith(title))


def _rows(block):
    return {r[0]: r for r in block["data"]}


def _sum_columns(values, levels):
    k = len(levels)
    m = np.zeros((len(values), k - 1))
    for i, v in enumerate(values):
        j = levels.index(v)
        m[i] = -1 if j == k - 1 else np.eye(k - 1)[j]
    return m


def _binary_data():
    rng = np.random.default_rng(21)
    n = 400
    a = rng.choice(["a1", "a2"], n, p=[0.35, 0.65])
    b = rng.choice(["b1", "b2", "b3"], n, p=[0.5, 0.3, 0.2])
    x = rng.normal(0, 1, n)
    eta = -0.3 + 0.8 * (a == "a2") + 0.6 * (b == "b2") - 0.5 * (b == "b3") + 0.7 * x + 0.9 * ((a == "a2") & (b == "b3"))
    y = rng.binomial(1, 1 / (1 + np.exp(-eta)))
    return pd.DataFrame({"A": a, "B": b, "x": x, "y": np.where(y == 1, "Yes", "No")})


def _count_data(overdispersed=False):
    rng = np.random.default_rng(8)
    n = 300
    g = rng.choice(["c1", "c2", "c3"], n)
    x = rng.normal(0, 1, n)
    time = rng.uniform(0.5, 4, n)
    mu = time * np.exp(0.4 + 0.5 * (g == "c2") - 0.4 * (g == "c3") + 0.3 * x)
    y = rng.negative_binomial(2, 2 / (2 + mu)) if overdispersed else rng.poisson(mu)
    return pd.DataFrame({"g": g, "x": x, "time": time, "count": y.astype(float)})


def _gamma_data():
    rng = np.random.default_rng(3)
    n = 250
    g = rng.choice(["k1", "k2"], n)
    x = rng.normal(0, 1, n)
    mu = np.exp(1.0 + 0.5 * (g == "k2") + 0.3 * x)
    return pd.DataFrame({"g": g, "x": x, "cost": rng.gamma(2.0, mu / 2.0)})


def _design(df, treatment_col, levels, x_col="x"):
    return np.column_stack([np.ones(len(df))] + [(df[treatment_col] == lv).to_numpy(float) for lv in levels[1:]]
                           + [df[x_col].to_numpy(float)])


def test_logistic_regression_matches_statsmodels_and_derived_statistics():
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    X = _design(df, "B", ["b1", "b2", "b3"])
    ref = sm.GLM(y, X, family=sm.families.Binomial()).fit(tol=1e-12)
    res = _run(df, dv="y", factors=["B"], covariates=["x"], family="binomial")
    rows = _rows(_table(res, "Coefficients"))
    names = ["Intercept", "B [b2]", "B [b3]", "x"]
    for i, name in enumerate(names):
        row = rows[name]
        assert row[1] == pytest.approx(ref.params[i], rel=1e-7)
        assert row[2] == pytest.approx(ref.bse[i], rel=1e-6)
        assert row[3] == pytest.approx(ref.tvalues[i], rel=1e-6)
        assert row[4] == pytest.approx(ref.pvalues[i], rel=1e-5)
        assert row[5] == pytest.approx([ref.params[i] - 1.959963985 * ref.bse[i],
                                        ref.params[i] + 1.959963985 * ref.bse[i]], rel=1e-6)
        assert row[6] == pytest.approx(np.exp(ref.params[i]), rel=1e-7)
    assert "Odds ratio" in [c["name"] for c in _table(res, "Coefficients")["columns"]]

    fit = _rows(_table(res, "Model Fit"))
    p = ref.fittedvalues
    n = len(y)
    dev, null_dev = ref.deviance, ref.null_deviance
    assert fit["Null deviance"][1] == pytest.approx(null_dev, rel=1e-8)
    assert next(v for k, v in fit.items() if k.startswith("Residual deviance"))[1] == pytest.approx(dev, rel=1e-8)
    assert fit["Log-likelihood"][1] == pytest.approx(ref.llf, rel=1e-8)
    assert fit["AIC"][1] == pytest.approx(ref.aic, rel=1e-8)
    cs = 1 - np.exp((dev - null_dev) / n)
    assert fit["R² McFadden"][1] == pytest.approx(1 - dev / null_dev, rel=1e-8)
    assert fit["R² Cox & Snell"][1] == pytest.approx(cs, rel=1e-8)
    assert fit["R² Nagelkerke"][1] == pytest.approx(cs / (1 - np.exp(-null_dev / n)), rel=1e-8)
    assert fit["R² Tjur"][1] == pytest.approx(p[y == 1].mean() - p[y == 0].mean(), rel=1e-7)
    ranks = stats.rankdata(p)
    n1, n0 = int(y.sum()), int(n - y.sum())
    assert fit["AUC (c statistic)"][1] == pytest.approx((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0), rel=1e-9)

    head = res["blocks"][0]["content"]
    assert "probability that y = Yes (against No)" in head and "logit link" in head


def test_event_category_can_be_chosen_and_flips_the_coefficients():
    df = _binary_data()
    yes = _rows(_table(_run(df, dv="y", covariates=["x"]), "Coefficients"))["x"][1]
    no = _rows(_table(_run(df, dv="y", covariates=["x"], event="No"), "Coefficients"))["x"][1]
    assert no == pytest.approx(-yes, rel=1e-8)
    assert "not a category" in _run(df, dv="y", covariates=["x"], event="Maybe")["blocks"][0]["content"]


@pytest.mark.parametrize("link, sm_link", [("probit", sm.families.links.Probit()),
                                           ("cloglog", sm.families.links.CLogLog())])
def test_other_binomial_links_match_statsmodels(link, sm_link):
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    X = np.column_stack([np.ones(len(df)), df["x"]])
    ref = sm.GLM(y, X, family=sm.families.Binomial(link=sm_link)).fit(tol=1e-12)
    block = _table(_run(df, dv="y", covariates=["x"], link=link), "Coefficients")
    row = _rows(block)["x"]
    assert row[1] == pytest.approx(ref.params[1], rel=1e-6)
    assert row[2] == pytest.approx(ref.bse[1], rel=1e-5)
    assert "Odds ratio" not in [c["name"] for c in block["columns"]]


def _lr_expected(df, ss_type):
    """LR tests rebuilt from statsmodels fits of the models each type compares."""
    y = (df["y"] == "Yes").to_numpy(float)
    a = _sum_columns(list(df["A"]), ["a1", "a2"])
    b = _sum_columns(list(df["B"]), ["b1", "b2", "b3"])
    ab = np.einsum("ij,ik->ijk", a, b).reshape(len(df), -1)
    one = np.ones((len(df), 1))

    def dev(*parts):
        return sm.GLM(y, np.column_stack([one, *parts]), family=sm.families.Binomial()).fit(tol=1e-12).deviance

    if ss_type == "3":
        return {"A": dev(b, ab) - dev(a, b, ab), "B": dev(a, ab) - dev(a, b, ab), "A × B": dev(a, b) - dev(a, b, ab)}
    if ss_type == "2":
        return {"A": dev(b) - dev(a, b), "B": dev(a) - dev(a, b), "A × B": dev(a, b) - dev(a, b, ab)}
    return {"A": dev() - dev(a), "B": dev(a) - dev(a, b), "A × B": dev(a, b) - dev(a, b, ab)}


@pytest.mark.parametrize("ss_type", ["1", "2", "3"])
def test_each_test_type_compares_the_right_models(ss_type):
    df = _binary_data()
    rows = _rows(_table(_run(df, dv="y", factors=["A", "B"], ss_type=ss_type), "Tests of Model Effects"))
    dfs = {"A": 1, "B": 2, "A × B": 2}
    for term, chi2 in _lr_expected(df, ss_type).items():
        assert rows[term][1] == pytest.approx(chi2, rel=1e-6)
        assert rows[term][2] == dfs[term]
        assert rows[term][3] == pytest.approx(stats.chi2.sf(chi2, dfs[term]), rel=1e-5)


def test_the_test_types_disagree_on_this_unbalanced_design():
    df = _binary_data()
    values = {t: _table(_run(df, dv="y", factors=["A", "B"], ss_type=t), "Tests of Model Effects")["data"][0][1]
              for t in "123"}
    assert len({round(v, 5) for v in values.values()}) == 3


def test_wald_tests_use_the_sum_coded_covariance():
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    a = _sum_columns(list(df["A"]), ["a1", "a2"])
    b = _sum_columns(list(df["B"]), ["b1", "b2", "b3"])
    ab = np.einsum("ij,ik->ijk", a, b).reshape(len(df), -1)
    X = np.column_stack([np.ones(len(df)), a, b, ab])
    ref = sm.GLM(y, X, family=sm.families.Binomial()).fit(tol=1e-12)
    idx = [2, 3]  # B
    beta, cov = ref.params[idx], ref.cov_params()[np.ix_(idx, idx)]
    expected = beta @ np.linalg.solve(cov, beta)
    block = _table(_run(df, dv="y", factors=["A", "B"], test="Wald"), "Tests of Model Effects")
    assert _rows(block)["B"][1] == pytest.approx(expected, rel=1e-5)
    assert block["columns"][1]["name"] == "Wald χ²"
    assert "Intercept" not in _rows(block)


def test_published_poisson_example():
    """Dobson (1990) p. 93: counts by outcome and treatment, as printed in R's ?glm."""
    df = pd.DataFrame({
        "counts": [18.0, 17, 15, 20, 10, 20, 25, 13, 12],
        "outcome": ["o1", "o2", "o3"] * 3,
        "treatment": ["t1"] * 3 + ["t2"] * 3 + ["t3"] * 3,
    })
    res = _run(df, dv="counts", factors=["outcome", "treatment"], terms="outcome + treatment", family="poisson")
    rows = _rows(_table(res, "Coefficients"))
    assert f"{rows['Intercept'][1]:.3f}" == "3.045" and f"{rows['Intercept'][2]:.4f}" == "0.1709"
    assert f"{rows['outcome [o2]'][1]:.4f}" == "-0.4543" and f"{rows['outcome [o2]'][2]:.4f}" == "0.2022"
    assert f"{rows['outcome [o3]'][1]:.3f}" == "-0.293" and f"{rows['outcome [o3]'][2]:.4f}" == "0.1927"
    fit = _rows(_table(res, "Model Fit"))
    assert f"{fit['Null deviance'][1]:.4f}" == "10.5814"
    assert f"{next(v for k, v in fit.items() if k.startswith('Residual deviance'))[1]:.4f}" == "5.1291"
    assert f"{fit['AIC'][1]:.2f}" == "56.76"


def test_poisson_with_exposure_matches_statsmodels():
    df = _count_data()
    X = _design(df, "g", ["c1", "c2", "c3"])
    ref = sm.GLM(df["count"], X, family=sm.families.Poisson(), offset=np.log(df["time"])).fit(tol=1e-12)
    res = _run(df, dv="count", factors=["g"], covariates=["x"], exposure="time", family="poisson", emm="g")
    block = _table(res, "Coefficients")
    assert _rows(block)["x"][1] == pytest.approx(ref.params.iloc[3], rel=1e-7)
    assert _rows(block)["x"][2] == pytest.approx(ref.bse.iloc[3], rel=1e-6)
    assert "Rate ratio" in [c["name"] for c in block["columns"]]
    assert "Offset: log(time)" in res["blocks"][0]["content"]
    # Marginal rate of c1 at mean x and mean exposure.
    b = ref.params.to_numpy()
    emm = _rows(_table(res, "Estimated Marginal Means"))
    expected = df["time"].mean() * np.exp(b[0] + b[3] * df["x"].mean())
    assert emm["c1"][1] == pytest.approx(expected, rel=1e-6)
    assert "At the mean of time" in _table(res, "Estimated Marginal Means")["footnote"]


def test_overdispersion_is_flagged_for_poisson_and_quasi_poisson_scales_it():
    df = _count_data(overdispersed=True)
    X = _design(df, "g", ["c1", "c2", "c3"])
    pois = _run(df, dv="count", factors=["g"], covariates=["x"], exposure="time", family="poisson")
    assert any("Overdispersion" in b.get("content", "") for b in pois["blocks"])
    ref = sm.GLM(df["count"], X, family=sm.families.Poisson(), offset=np.log(df["time"])).fit(tol=1e-12, scale="X2")
    quasi = _run(df, dv="count", factors=["g"], covariates=["x"], exposure="time", family="quasipoisson")
    block = _table(quasi, "Coefficients")
    assert _rows(block)["x"][2] == pytest.approx(ref.bse.iloc[3], rel=1e-6)
    assert block["columns"][3]["name"] == "t"
    assert _table(quasi, "Tests of Model Effects")["columns"][1]["name"] == "F"
    fit = _rows(_table(quasi, "Model Fit"))
    assert "AIC" not in fit and "Log-likelihood" not in fit


def test_negative_binomial_matches_statsmodels_maximum_likelihood():
    df = _count_data(overdispersed=True)
    X = _design(df, "g", ["c1", "c2", "c3"])
    ref = sm.NegativeBinomial(df["count"], X, offset=np.log(df["time"])).fit(method="bfgs", maxiter=5000, gtol=1e-8, disp=0)
    res = _run(df, dv="count", factors=["g"], covariates=["x"], exposure="time", family="negbin", emm="g")
    rows = _rows(_table(res, "Coefficients"))
    assert rows["x"][1] == pytest.approx(ref.params.iloc[3], rel=1e-3)
    fit = _rows(_table(res, "Model Fit"))
    assert fit["θ (negative binomial size)"][1] == pytest.approx(1 / ref.params.iloc[4], rel=1e-3)
    assert fit["Log-likelihood"][1] == pytest.approx(ref.llf, rel=1e-6)
    assert "c1" in _rows(_table(res, "Estimated Marginal Means"))
    assert "θ is held" in _table(res, "Tests of Model Effects")["footnote"]


@pytest.mark.parametrize("family, sm_family, link_cls", [
    ("gamma", sm.families.Gamma, sm.families.links.Log),
    ("inverse_gaussian", sm.families.InverseGaussian, sm.families.links.Log),
])
def test_dispersion_families_match_statsmodels(family, sm_family, link_cls):
    df = _gamma_data()
    X = _design(df, "g", ["k1", "k2"])
    y = df["cost"].to_numpy()
    ref = sm.GLM(y, X, family=sm_family(link=link_cls())).fit(tol=1e-12, scale="X2")
    res = _run(df, dv="cost", factors=["g"], covariates=["x"], family=family)
    row = _rows(_table(res, "Coefficients"))["x"]
    assert row[1] == pytest.approx(ref.params[2], rel=1e-6)
    assert row[2] == pytest.approx(ref.bse[2], rel=1e-5)
    # F for x: change in deviance / dispersion, with the x-less model refitted.
    without = sm.GLM(y, X[:, :2], family=sm_family(link=link_cls())).fit(tol=1e-12)
    phi = ref.pearson_chi2 / ref.df_resid
    tests = _rows(_table(res, "Tests of Model Effects"))
    assert tests["x"][1] == pytest.approx((without.deviance - ref.deviance) / phi, rel=1e-5)
    assert tests["x"][3] == ref.df_resid


def _score(df, name, family, link, b):
    """The likelihood gradient, up to the dispersion: zero at the true estimate."""
    X = _design(df, "g", sorted(df["g"].unique()))
    y = df[name].to_numpy(float)
    offset = np.log(df["time"].to_numpy()) if family in ("poisson", "negbin") else 0.0
    eta = X @ b + offset
    mu = np.exp(eta)
    if family == "poisson":
        weight = (y - mu)
    elif family == "gamma":
        weight = (y - mu) / mu
    else:  # inverse_gaussian
        weight = (y - mu) / mu ** 2
    return X.T @ weight


@pytest.mark.parametrize("family, name, data, extra", [
    ("poisson", "count", _count_data, {"exposure": "time"}),
    ("gamma", "cost", _gamma_data, {}),
    ("inverse_gaussian", "cost", _gamma_data, {}),
])
def test_fits_reach_the_true_optimum_not_just_a_small_deviance_change(family, name, data, extra):
    """R's default stopping rule leaves inverse Gaussian about 5 digits short."""
    df = data()
    rows = _rows(_table(_run(df, dv=name, factors=["g"], covariates=["x"], family=family, **extra), "Coefficients"))
    levels = sorted(df["g"].unique())
    b = np.array([rows["Intercept"][1], *[rows[f"g [{lv}]"][1] for lv in levels[1:]], rows["x"][1]])
    assert np.abs(_score(df, name, family, "log", b)).max() < 1e-6


def test_tight_convergence_does_not_cause_false_warnings():
    cases = [(_binary_data(), {"dv": "y", "factors": ["A", "B"], "covariates": ["x"], "family": "binomial"}),
             (_count_data(), {"dv": "count", "factors": ["g"], "covariates": ["x"], "family": "poisson"}),
             (_count_data(overdispersed=True), {"dv": "count", "factors": ["g"], "covariates": ["x"], "family": "negbin"}),
             (_gamma_data(), {"dv": "cost", "factors": ["g"], "covariates": ["x"], "family": "gamma"}),
             (_gamma_data(), {"dv": "cost", "factors": ["g"], "covariates": ["x"], "family": "inverse_gaussian"})]
    for df, params in cases:
        res = _run(df, **params)
        text = " ".join(b.get("content", "") for b in res["blocks"] if b.get("type") in ("warning", "info", "callout"))
        assert "did not converge" not in text and "R reported" not in text, params["family"]


def test_profile_intervals_invert_the_likelihood_ratio():
    df = _binary_data().iloc[:80]
    y = (df["y"] == "Yes").to_numpy(float)
    x = df["x"].to_numpy(float)
    full = sm.GLM(y, sm.add_constant(x), family=sm.families.Binomial()).fit(tol=1e-12)
    cut = stats.chi2.ppf(0.95, 1)

    def excess(beta):
        fixed = sm.GLM(y, np.ones((len(y), 1)), family=sm.families.Binomial(), offset=beta * x).fit(tol=1e-12)
        return fixed.deviance - full.deviance - cut

    lo = optimize.brentq(excess, full.params[1] - 5 * full.bse[1], full.params[1])
    hi = optimize.brentq(excess, full.params[1], full.params[1] + 5 * full.bse[1])
    block = _table(_run(df, dv="y", covariates=["x"], ci_method="profile"), "Coefficients")
    # R finds the limits from a spline through the profile, so agreement is to ~3 digits.
    assert _rows(block)["x"][5] == pytest.approx([lo, hi], rel=2e-3)
    assert "profile-likelihood" in block["footnote"]


def test_robust_standard_errors_match_the_sandwich():
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    X = sm.add_constant(df["x"].to_numpy(float))
    ref = sm.GLM(y, X, family=sm.families.Binomial()).fit(tol=1e-12, cov_type="HC0")
    block = _table(_run(df, dv="y", covariates=["x"], robust="HC0"), "Coefficients")
    assert _rows(block)["x"][2] == pytest.approx(ref.bse[1], rel=1e-5)
    assert "HC0" in block["footnote"]


def test_marginal_probabilities_and_odds_ratios():
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    X = sm.add_constant((df["B"] == "b2").to_numpy(float) * 1.0)
    X = np.column_stack([np.ones(len(df)), df["B"] == "b2", df["B"] == "b3"]).astype(float)
    ref = sm.GLM(y, X, family=sm.families.Binomial()).fit(tol=1e-12)
    res = _run(df, dv="y", factors=["B"], emm="B", adjust="none")
    emm = _rows(_table(res, "Estimated Marginal Means"))
    expect = lambda eta: 1 / (1 + np.exp(-eta))
    assert emm["b1"][1] == pytest.approx(expect(ref.params[0]), rel=1e-7)
    assert emm["b2"][1] == pytest.approx(expect(ref.params[0] + ref.params[1]), rel=1e-7)
    block = _table(res, "Pairwise Comparisons")
    assert [c["name"] for c in block["columns"]][1] == "Odds ratio"
    assert _rows(block)["b1 / b2"][1] == pytest.approx(np.exp(-ref.params[1]), rel=1e-6)


def test_simple_effects_are_chi_square_on_known_dispersion():
    df = _binary_data()
    block = _table(_run(df, dv="y", factors=["A", "B"], emm="A | B"), "Simple Effects")
    assert block["columns"][2]["name"] == "Wald χ²"
    y = (df["y"] == "Yes").to_numpy(float)
    sub = df[df["B"] == "b3"]
    ref = sm.GLM(y[df["B"] == "b3"], sm.add_constant((sub["A"] == "a2").to_numpy(float)),
                 family=sm.families.Binomial()).fit(tol=1e-12)
    # Saturated model in A x B, so within b3 this is the same Wald test as a fit on b3 alone.
    assert _rows(block)["b3"][2] == pytest.approx(ref.tvalues[1] ** 2, rel=1e-5)


def test_blocks_report_likelihood_ratio_change():
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    X0 = sm.add_constant(df["x"].to_numpy(float))
    X1 = np.column_stack([X0, df["B"] == "b2", df["B"] == "b3"]).astype(float)
    f0 = sm.GLM(y, X0, family=sm.families.Binomial()).fit(tol=1e-12)
    f1 = sm.GLM(y, X1, family=sm.families.Binomial()).fit(tol=1e-12)
    rows = _table(_run(df, dv="y", factors=["B"], covariates=["x"], blocks="x\nB"), "Hierarchical Blocks")["data"]
    assert rows[0][3] == pytest.approx(f0.null_deviance - f0.deviance, rel=1e-6)
    assert rows[1][3] == pytest.approx(f0.deviance - f1.deviance, rel=1e-6)
    assert rows[1][4] == 2
    assert rows[1][2] == pytest.approx(f1.deviance, rel=1e-7)


def test_classification_table_and_hosmer_lemeshow():
    df = _binary_data()
    y = (df["y"] == "Yes").to_numpy(float)
    ref = sm.GLM(y, sm.add_constant(df["x"].to_numpy(float)), family=sm.families.Binomial()).fit(tol=1e-12)
    p = ref.fittedvalues
    res = _run(df, dv="y", covariates=["x"], cutoff=0.4)
    rows = _rows(_table(res, "Classification"))
    pred = p >= 0.4
    assert rows["Yes"][2] == int(np.sum(pred & (y == 1))) and rows["Yes"][1] == int(np.sum(~pred & (y == 1)))
    assert rows["No"][1] == int(np.sum(~pred & (y == 0))) and rows["No"][2] == int(np.sum(pred & (y == 0)))
    edges = np.quantile(p, np.linspace(0, 1, 11))
    idx = np.clip(np.searchsorted(edges, p, side="left") - 1, 0, 9)
    chi2 = 0.0
    for g in range(10):
        m = idx == g
        obs, exp, size = y[m].sum(), p[m].sum(), m.sum()
        chi2 += (obs - exp) ** 2 / (exp * (1 - exp / size))
    text = next(b["content"] for b in res["blocks"] if "Hosmer" in b.get("content", ""))
    assert f"χ²(8) = {chi2:.3f}" in text


def test_separation_is_warned_about():
    df = pd.DataFrame({"x": np.arange(30.0), "y": ["No"] * 15 + ["Yes"] * 15})
    res = _run(df, dv="y", covariates=["x"])
    assert any("Separation" in b.get("content", "") for b in res["blocks"])


def test_nested_factors_are_explained():
    rows = [(f"S{i}", "F" if i < 5 else "M", t, float((i + t) % 3 == 0)) for i in range(12) for t in range(5)]
    df = pd.DataFrame(rows, columns=["Subject", "Sex", "t", "y"])
    msg = _run(df, dv="y", factors=["Sex", "Subject"])["blocks"][0]["content"]
    assert "Type III tests are not defined" in msg and "'Subject' occurs in only one level of 'Sex'" in msg


@pytest.mark.parametrize("params, expected", [
    ({"family": "binomial", "dv": "n3"}, "exactly two categories"),
    ({"family": "poisson", "dv": "frac"}, "whole numbers"),
    ({"family": "poisson", "dv": "neg"}, "whole numbers"),
    ({"family": "gamma", "dv": "neg"}, "positive values"),
    ({"family": "poisson", "dv": "cnt", "link": "logit"}, "not available"),
    ({"family": "negbin", "dv": "cnt", "link": "identity"}, "not available"),
    ({"family": "poisson", "dv": "cnt", "exposure": "neg"}, "must be positive"),
    ({"family": "poisson", "dv": "cnt", "exposure": "pos", "link": "identity"}, "needs the log link"),
    ({"family": "nope", "dv": "cnt"}, "unknown family"),
])
def test_bad_specifications_explain_themselves(params, expected):
    n = 30
    df = pd.DataFrame({"x": np.linspace(0, 1, n), "n3": ["a", "b", "c"] * 10, "frac": np.linspace(0.5, 3, n),
                       "neg": np.linspace(-3, 3, n), "cnt": (np.arange(n) % 5).astype(float), "pos": np.ones(n)})
    assert expected in _run(df, covariates=["x"], **params)["blocks"][0]["content"]


def test_terms_are_held_to_the_allow_list(tmp_path):
    flag = tmp_path / "flag.txt"
    df = _binary_data()
    res = _run(df, dv="y", covariates=["x"], terms=f'x + system("echo pwned > {flag.as_posix()}")')
    assert res["title"] == "Error" and not flag.exists()


def test_missing_values_and_saving_line_up_through_the_engine(tmp_path):
    df = _binary_data().iloc[:60].copy()
    df.loc[df.index[[2, 7]], "x"] = np.nan
    csv = tmp_path / "glm.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    dataset_id = manager.import_file(csv.read_bytes(), "glm.csv")["id"]
    res = analyze("r_generalized_linear_model", dataset_id,
                  {"dv": "y", "covariates": ["x"], "family": "binomial", "save_fitted": True, "save_linear": True,
                   "save_deviance": True, "save_pearson": True, "save_standardized": True, "save_leverage": True,
                   "save_cooks": True}, manager)
    assert res["dataset_changed"] is True
    assert "N used = 58 of 60; excluded = 2" in res["blocks"][0]["content"]
    after = manager.get_df(dataset_id)
    ok = df["x"].notna().to_numpy()
    y = (df.loc[ok, "y"] == "Yes").to_numpy(float)
    ref = sm.GLM(y, sm.add_constant(df.loc[ok, "x"].to_numpy(float)), family=sm.families.Binomial()).fit(tol=1e-12)
    assert after["PRE_1"].isna().tolist() == (~ok).tolist()
    assert after.loc[ok, "PRE_1"].to_numpy() == pytest.approx(ref.fittedvalues, rel=1e-6)
    assert after.loc[ok, "DEV_1"].to_numpy() == pytest.approx(ref.resid_deviance, rel=1e-5)
    assert after.loc[ok, "PEA_1"].to_numpy() == pytest.approx(ref.resid_pearson, rel=1e-5)
    assert after.loc[ok, "LP_1"].to_numpy() == pytest.approx(ref.predict(which="linear"), rel=1e-5)
    infl = ref.get_influence()
    assert after.loc[ok, "HAT_1"].to_numpy() == pytest.approx(infl.hat_matrix_diag, rel=1e-5)
    assert after.loc[ok, "COO_1"].to_numpy() == pytest.approx(infl.cooks_distance[0], rel=1e-4)
    assert after.loc[ok, "SDV_1"].to_numpy() == pytest.approx(ref.resid_deviance / np.sqrt(1 - infl.hat_matrix_diag), rel=1e-5)


def test_large_dataset_uses_the_binary_path_and_thins_the_plot():
    rng = np.random.default_rng(4)
    x = rng.normal(size=8000)
    df = pd.DataFrame({"x": x, "y": rng.binomial(1, 1 / (1 + np.exp(-x))).astype(float)})
    res = _run(df, dv="y", covariates=["x"], save_fitted=True)
    assert len(res["save_columns"][0]["values"]) == 8000
    fig = next(b for b in res["blocks"] if b.get("title") == "Residuals vs linear predictor")
    assert len(fig["plotly"]["data"][0]["y"]) == 5000


# ── aggregated binomial: events out of trials ───────────────────────────────

def _cbpp():
    from pathlib import Path
    df = pd.read_csv(Path(__file__).parent / "data" / "cbpp.csv")
    df["period"] = df["period"].astype(str)
    return df


def test_events_out_of_trials_match_a_two_column_binomial_fit():
    df = _cbpp()
    res = _run(df, dv="incidence", trials="size", factors=["period"], family="binomial")
    X = pd.get_dummies(df["period"], drop_first=True, dtype=float)
    X.insert(0, "const", 1.0)
    fit = sm.GLM(np.column_stack([df.incidence, df["size"] - df.incidence]), X, family=sm.families.Binomial()).fit(
        tol=1e-14)
    rows = _rows(_table(res, "Coefficients"))
    for term, name in [("Intercept", "const"), ("period [2]", "2"), ("period [4]", "4")]:
        assert rows[term][1] == pytest.approx(fit.params[name], abs=1e-7)
        assert rows[term][2] == pytest.approx(fit.bse[name], rel=1e-6)
    assert "events out of size trials" in res["blocks"][0]["content"]
    fit_tab = {r[0]: r for r in _table(res, "Model Fit")["data"]}
    assert fit_tab["Residual deviance (df 52)"][1] == pytest.approx(fit.deviance, rel=1e-8)
    assert fit_tab["Log-likelihood"][1] == pytest.approx(fit.llf, rel=1e-8)


@pytest.mark.parametrize("change, expected", [
    ({"family": "poisson"}, "only applies to the binomial"),
    ({"weight": "size"}, "remove the weight variable"),
    ({"dv": "size", "trials": "fewer"}, "more events"),
])
def test_trials_are_checked(change, expected):
    params = dict(dv="incidence", trials="size", factors=["period"], family="binomial")
    params.update(change)
    df = _cbpp().assign(fewer=lambda d: np.maximum(d["size"] - 1, 1))
    assert expected in _run(df, **params)["blocks"][0]["content"]

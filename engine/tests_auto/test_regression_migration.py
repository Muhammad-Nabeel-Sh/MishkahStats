"""Cross-validation for the regression Python->R migrations.

For each migrated test we run BOTH the original Python implementation (or an
independent statsmodels/numpy/sklearn recomputation of it) and the R action on
the same data and assert the key statistics agree.  This is the safety net that
lets a migration be trusted: the UI contract stays, and the numbers are verified
against the implementation being replaced.

The R handlers for this tier use only base R (``stats::lm`` / ``stats::glm`` /
``stats::cancor``), so no optional R package gating is required beyond the R
runtime itself.
"""

import numpy as np
import pytest

import r_bridge
import recipes
from datasets import DatasetManager


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("migrate_reg")))


def test_regression_entries_are_flagged():
    from analyzer import TEST_REGISTRY

    for tid in ("simple_linear_regression", "multiple_linear_regression",
                "polynomial_regression", "canonical_correlation",
                "hosmer_lemeshow", "calibration"):
        assert TEST_REGISTRY[tid].get("r_migrated") is True, tid
        assert callable(TEST_REGISTRY[tid]["run"])


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_simple_regression_r_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(0)
    x = rng.normal(0, 1, 60)
    y = 2.0 + 1.5 * x + rng.normal(0, 1, 60)

    model = sm.OLS(y, sm.add_constant(x)).fit()
    r = r_bridge.run_r("regression_simple", {
        "data": {"dv": list(y), "predictor": list(x)},
        "roles": {"dv": ["dv"], "predictor": ["predictor"]}, "alpha": 0.05})

    assert r["n"] == len(x)
    assert r["intercept"] == pytest.approx(model.params[0], rel=1e-9, abs=1e-12)
    assert r["slope"] == pytest.approx(model.params[1], rel=1e-9, abs=1e-12)
    assert r["se_intercept"] == pytest.approx(model.bse[0], rel=1e-9)
    assert r["se_slope"] == pytest.approx(model.bse[1], rel=1e-9)
    assert r["t_slope"] == pytest.approx(model.tvalues[1], rel=1e-9)
    assert r["p_value"] == pytest.approx(model.pvalues[1], rel=1e-9, abs=1e-14)
    assert r["r"] == pytest.approx(np.corrcoef(x, y)[0, 1], rel=1e-9)
    assert r["r2"] == pytest.approx(model.rsquared, rel=1e-9)
    assert r["adj_r2"] == pytest.approx(model.rsquared_adj, rel=1e-9)
    assert r["rmse"] == pytest.approx(np.sqrt(np.mean(model.resid ** 2)), rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_multiple_regression_r_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(1)
    n = 80
    x1 = rng.normal(0, 1, n); x2 = rng.normal(0, 1, n); x3 = rng.normal(0, 1, n)
    y = 1.0 + 0.8 * x1 - 0.5 * x2 + 0.3 * x3 + rng.normal(0, 1, n)

    model = sm.OLS(y, sm.add_constant(np.column_stack([x1, x2, x3]))).fit()
    r = r_bridge.run_r("regression_multiple", {
        "data": {"dv": list(y), "x1": list(x1), "x2": list(x2), "x3": list(x3)},
        "roles": {"dv": ["dv"], "predictors": ["x1", "x2", "x3"]}, "alpha": 0.05})

    assert r["n"] == n
    assert r["terms"][0] == "(Intercept)"
    assert np.max(np.abs(np.array(r["estimates"]) - model.params)) == pytest.approx(0, abs=1e-9)
    assert np.max(np.abs(np.array(r["ses"]) - model.bse)) == pytest.approx(0, abs=1e-9)
    assert np.max(np.abs(np.array(r["ts"]) - model.tvalues)) == pytest.approx(0, abs=1e-9)
    assert r["r2"] == pytest.approx(model.rsquared, rel=1e-9)
    assert r["adj_r2"] == pytest.approx(model.rsquared_adj, rel=1e-9)
    assert r["f"] == pytest.approx(model.fvalue, rel=1e-9)
    assert r["f_p"] == pytest.approx(model.f_pvalue, rel=1e-9, abs=1e-14)
    assert r["rmse"] == pytest.approx(np.sqrt(model.mse_resid), rel=1e-9)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_regression_through_origin_r_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(6)
    n = 40
    x1 = rng.uniform(1, 10, n); x2 = rng.uniform(0, 5, n)
    y = 1.7 * x1 - 0.6 * x2 + rng.normal(0, 1, n)

    model = sm.OLS(y, np.column_stack([x1, x2])).fit()  # no constant: uncentered R²
    r = r_bridge.run_r("regression_multiple", {
        "data": {"dv": list(y), "x1": list(x1), "x2": list(x2)},
        "roles": {"dv": ["dv"], "predictors": ["x1", "x2"]}, "alpha": 0.05,
        "intercept": False})

    assert r["intercept"] is False and list(r["terms"]) == ["x1", "x2"]
    assert np.max(np.abs(np.array(r["estimates"]) - model.params)) == pytest.approx(0, abs=1e-9)
    assert np.max(np.abs(np.array(r["ses"]) - model.bse)) == pytest.approx(0, abs=1e-9)
    assert r["r2"] == pytest.approx(model.rsquared, rel=1e-9)
    assert r["adj_r2"] == pytest.approx(model.rsquared_adj, rel=1e-9)
    assert r["f"] == pytest.approx(model.fvalue, rel=1e-9)
    assert r["f_p"] == pytest.approx(model.f_pvalue, rel=1e-9, abs=1e-14)


def _mlr(df, **params):
    from analyzer import TEST_REGISTRY

    return TEST_REGISTRY["multiple_linear_regression"]["run"](df=df, dataset_id="d", **params)


def _tables(res):
    return {b["title"]: b for b in res["blocks"] if b.get("type") == "table"}


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_single_coefficient_through_origin_matches_python_fallback():
    # One coefficient comes back from R as a scalar, not a list (jsonlite
    # auto_unbox); the builder must still produce the full table.
    import pandas as pd

    from tests.regression import multiple_linear_regression as python_mlr

    rng = np.random.default_rng(7)
    dose = rng.uniform(1, 10, 30)
    df = pd.DataFrame({"response": 2.5 * dose + rng.normal(0, 1, 30), "dose": dose})
    params = {"dv": "response", "predictors": ["dose"], "intercept": False}
    via_r, via_py = _mlr(df, **params), python_mlr(df, "d", **params)
    assert via_r["_engine"] == "R"

    r_t, py_t = _tables(via_r), _tables(via_py)
    coef_r, coef_py = r_t["Regression Coefficients"]["data"], py_t["Regression Coefficients"]["data"]
    assert [row[0] for row in coef_r] == ["dose"]
    assert coef_r[0][1:4] == pytest.approx(coef_py[0][1:4], rel=1e-9)
    assert coef_r[0][4] == pytest.approx(coef_py[0][4], rel=1e-8)
    for row_r, row_py in zip(r_t["Model Fit"]["data"], py_t["Model Fit"]["data"]):
        assert row_r[0] == row_py[0]
        assert row_r[1] == (row_py[1] if row_r[0] == "n" else pytest.approx(row_py[1], rel=1e-8))
    assert "uncentered" in r_t["Model Fit"]["footnote"]
    equation = next(s["subresult"] for s in via_r["steps"] if s["title"] == "Estimated regression equation")
    assert equation.startswith("ŷ = (") and equation.endswith(")dose")


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_aliased_predictor_is_named_whole_without_intercept():
    import pandas as pd

    rng = np.random.default_rng(8)
    dose = rng.uniform(1, 10, 30)
    df = pd.DataFrame({"response": 2.5 * dose + rng.normal(0, 1, 30), "dose": dose,
                       "double_dose": 2 * dose})
    res = _mlr(df, dv="response", predictors=["dose", "double_dose"], intercept=False)
    assert res["_engine"] == "R"
    assert any(b.get("type") == "warning" and "double_dose could not be estimated" in b["content"]
               for b in res["blocks"])
    coef = _tables(res)["Regression Coefficients"]["data"]
    assert [row[0] for row in coef] == ["dose", "double_dose"]
    assert coef[1] == ["double_dose", None, None, None, "not estimable"]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_tiny_samples_fit_with_a_caution_until_no_residual_df_is_left():
    import pandas as pd

    df = pd.DataFrame({"y": [3.0, 4.0, 4.0], "x": [4.0, 5.0, 6.0]})  # NIST NoInt2
    res = _mlr(df, dv="y", predictors=["x"], intercept=False)
    assert res["_engine"] == "R"
    assert any(b.get("type") == "warning" and "Small sample" in b["content"] for b in res["blocks"])
    slope = _tables(res)["Regression Coefficients"]["data"][0][1]
    assert slope == pytest.approx(56 / 77, rel=1e-14)  # Σxy / Σx², NIST certified 0.727272727272727

    with pytest.raises(ValueError, match="more complete observations"):
        _mlr(df.iloc[:2], dv="y", predictors=["x"])  # 2 points, 2 coefficients


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_polynomial_regression_r_matches_numpy():
    import statsmodels.api as sm

    rng = np.random.default_rng(2)
    x = rng.normal(0, 1, 70)
    y = 1.0 + 0.5 * x - 0.7 * x ** 2 + 0.2 * x ** 3 + rng.normal(0, 0.5, 70)
    degree = 3

    r = r_bridge.run_r("regression_polynomial", {
        "data": {"dv": list(y), "predictor": list(x)},
        "roles": {"dv": ["dv"], "predictor": ["predictor"]},
        "degree": str(degree), "alpha": 0.05})

    coeffs = np.polyfit(x, y, degree)  # highest power first
    assert r["degree"] == degree
    assert np.max(np.abs(np.array(r["coefs"]) - coeffs)) == pytest.approx(0, abs=1e-9)

    X = np.column_stack([x ** d for d in range(degree, 0, -1)] + [np.ones(len(x))])
    model = sm.OLS(y, X).fit()
    assert r["r2"] == pytest.approx(model.rsquared, rel=1e-9)
    assert r["adj_r2"] == pytest.approx(model.rsquared_adj, rel=1e-9)
    assert r["f"] == pytest.approx(float(model.fvalue), rel=1e-9)
    assert r["f_p"] == pytest.approx(model.f_pvalue, rel=1e-9, abs=1e-14)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_canonical_correlation_r_matches_numpy():
    import pandas as pd
    from scipy import stats as sps

    rng = np.random.default_rng(3)
    n = 200
    f = rng.normal(0, 1, n)
    s1 = [f + rng.normal(0, 0.5, n) for _ in range(3)]
    s2 = [0.8 * f + rng.normal(0, 0.6, n) for _ in range(3)]
    names1 = [f"a{i}" for i in range(3)]
    names2 = [f"b{i}" for i in range(3)]
    df = pd.DataFrame({**{n1: s1[i] for i, n1 in enumerate(names1)},
                       **{n2: s2[i] for i, n2 in enumerate(names2)}})

    X = sps.zscore(df[names1].to_numpy(float), ddof=1)
    Y = sps.zscore(df[names2].to_numpy(float), ddof=1)
    p, q = X.shape[1], Y.shape[1]
    Sxx = (X.T @ X) / (n - 1); Syy = (Y.T @ Y) / (n - 1); Sxy = (X.T @ Y) / (n - 1)
    M = np.linalg.solve(Sxx, Sxy) @ np.linalg.solve(Syy, Sxy.T)
    expected_r = np.sqrt(np.sort(np.real(np.linalg.eigvals(M)))[::-1].clip(0, 1))

    r = r_bridge.run_r("canonical_correlation", {
        "data": {c: list(df[c]) for c in df.columns},
        "roles": {"set1": names1, "set2": names2}, "alpha": 0.05})

    assert r["n"] == n and r["p"] == p and r["q"] == q
    assert np.max(np.abs(np.array(r["r"]) - expected_r)) == pytest.approx(0, abs=1e-9)

    for i, row in enumerate(r["rows"]):
        remaining = expected_r[i:]
        lam = float(np.prod(1 - remaining ** 2))
        chi2 = -(n - 1 - (p + q + 1) / 2) * np.log(lam)
        dfree = (p - i) * (q - i)
        assert row["chi2"] == pytest.approx(chi2, rel=1e-6, abs=1e-6)
        assert row["df"] == dfree
        assert row["p"] == pytest.approx(sps.chi2.sf(chi2, dfree), rel=1e-6, abs=1e-8)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_hosmer_lemeshow_r_matches_python_formula():
    from scipy import stats as sps
    from scipy.special import expit
    from sklearn.linear_model import LogisticRegression as LR

    rng = np.random.default_rng(4)
    n = 120
    x1 = rng.normal(0, 1, n); x2 = rng.normal(0, 1, n)
    prob = expit(0.7 * x1 - 0.5 * x2)
    y = (rng.random(n) < prob).astype(int)

    model = LR(C=1e10, solver="lbfgs", max_iter=1000).fit(np.column_stack([x1, x2]), y)
    pred = model.predict_proba(np.column_stack([x1, x2]))[:, 1]

    G = 10
    order = np.argsort(pred)
    ps_, ys_ = pred[order], y[order]
    n_per = n // G
    chi2 = 0.0
    obs, exp = [], []
    for g in range(G):
        start = g * n_per
        end = start + n_per if g < G - 1 else n
        y_g, p_g = ys_[start:end], ps_[start:end]
        og, eg, ng = y_g.sum(), p_g.sum(), len(y_g)
        obs.append(int(og)); exp.append(float(eg))
        if ng > 0 and 0 < eg < ng:
            chi2 += (og - eg) ** 2 / (eg * (1 - eg / ng) * ng)
    p_hl = 1 - sps.chi2.cdf(chi2, G - 2)

    r = r_bridge.run_r("hosmer_lemeshow", {
        "data": {"dv": [int(v) for v in y], "x1": list(x1), "x2": list(x2)},
        "roles": {"dv": ["dv"], "predictors": ["x1", "x2"]}, "alpha": 0.05})

    assert r["n"] == n and r["df"] == G - 2
    assert list(r["obs_counts"]) == obs
    assert r["chi2"] == pytest.approx(chi2, rel=1e-3, abs=1e-4)
    assert r["p_value"] == pytest.approx(p_hl, rel=1e-3, abs=1e-5)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
def test_calibration_r_matches_python_formula():
    import statsmodels.api as sm
    from scipy import stats as sps
    from scipy.special import expit, logit
    from sklearn.linear_model import LogisticRegression as LR

    rng = np.random.default_rng(5)
    n = 150
    x = rng.normal(0, 1, n)
    prob = expit(0.9 * x)
    y = (rng.random(n) < prob).astype(int)

    model = LR(C=1e6, solver="lbfgs", max_iter=1000).fit(x.reshape(-1, 1), y)
    yp = model.predict_proba(x.reshape(-1, 1))[:, 1]

    n_bins = min(10, max(3, n // 10))
    edges = np.linspace(0, 1, n_bins + 1)
    centers, props, counts = [], [], []
    for i in range(n_bins):
        mask = (yp >= edges[i]) & (yp < edges[i + 1])
        if i == n_bins - 1:
            mask = (yp >= edges[i]) & (yp <= edges[i + 1])
        if mask.sum() > 0:
            centers.append(float(yp[mask].mean()))
            props.append(float(y[mask].mean()))
            counts.append(int(mask.sum()))
    centers = np.array(centers); props = np.array(props); counts = np.array(counts)
    expected = centers * counts; observed = props * counts
    chi2 = float(np.sum((observed - expected) ** 2 / np.clip(expected, 1, None)
                        + (counts - observed - (counts - expected)) ** 2
                        / np.clip(counts - expected, 1, None)))
    p_hl = 1 - sps.chi2.cdf(chi2, len(centers) - 2)

    logit_probs = logit(np.clip(yp, 1e-12, 1 - 1e-12))
    cal = sm.OLS(y, np.column_stack([logit_probs, np.ones(len(y))])).fit()

    r = r_bridge.run_r("calibration", {
        "data": {"dv": [int(v) for v in y], "predictor": list(x)},
        "roles": {"dv": ["dv"], "predictor": ["predictor"]}, "alpha": 0.05})

    assert r["n_bins"] == n_bins
    assert r["cal_slope"] == pytest.approx(cal.params[0], abs=1e-3)
    assert r["cal_intercept"] == pytest.approx(cal.params[1], abs=1e-3)
    assert r["chi2"] == pytest.approx(chi2, rel=1e-2, abs=1e-3)
    assert r["p_value"] == pytest.approx(p_hl, rel=1e-2, abs=1e-3)


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable")
@pytest.mark.parametrize("test_id,dataset_id,params", [
    ("simple_linear_regression", "mtcars", {"dv": "mpg", "predictor": "wt"}),
    ("multiple_linear_regression", "mtcars",
     {"dv": "mpg", "predictors": ["wt", "hp", "disp"]}),
    ("polynomial_regression", "mtcars", {"dv": "mpg", "predictor": "hp", "degree": "2"}),
    ("canonical_correlation", "iris",
     {"set1": ["Sepal.Length", "Sepal.Width"],
      "set2": ["Petal.Length", "Petal.Width"]}),
    ("hosmer_lemeshow", "mtcars", {"dv": "am", "predictors": ["wt", "hp"]}),
    ("calibration", "mtcars", {"dv": "am", "predictor": "wt"}),
])
def test_regression_migrated_runs(manager, test_id, dataset_id, params):
    env = recipes.run_recipe(
        {"kind": "analysis", "test_id": test_id, "dataset_id": dataset_id, "params": params},
        manager, record=False,
    )
    assert env["ok"], env.get("error")
    assert env["steps"]
    assert any(b.get("type") == "table" for b in env["blocks"])

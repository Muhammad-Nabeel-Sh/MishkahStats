"""Missing data in the model builder: model_spec.R, model_mi.R and model_missing.py.

Pooled results are recomputed here from each imputation's estimates and
covariances (Rubin 1987; Barnard & Rubin 1999; Li, Raghunathan & Rubin 1991),
independently of mice and mitml. A simulation checks that imputation recovers
the coefficients when predictors are missing completely at random.
"""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _run(test_id, df, **params):
    return TEST_REGISTRY[test_id]["run"](df=df, dataset_id="d", **params)


def _block(res, title):
    return next(b for b in res["blocks"] if str(b.get("title", "")) == title)


ROLES = ("dv", "status", "factors", "covariates", "strata", "cluster", "weight", "groups")


def _raw(test_id, df, **params):
    """The R payload with each imputation's estimates, and the rendered result."""
    import glm_model_methods
    import linear_model_methods
    import survival_model_methods
    module = {"r_linear_model": linear_model_methods, "r_generalized_linear_model": glm_model_methods,
              "r_survival_model": survival_model_methods}[test_id]
    action = module.SPECS[0]["action"]
    data, roles = {}, {}
    for role in ROLES:
        if role in params:
            names = params.pop(role)
            names = [names] if isinstance(names, str) else names
            roles[role] = names
            for name in names:
                data[name] = [None if pd.isna(v) else v for v in df[name].tolist()]
    payload = {"data": data, "roles": roles, "mi_return_draws": True, **params}
    r = r_bridge.run_r(action, payload)
    return r, module.assemble(action, r, params)


def _text(res):
    return " ".join(str(b.get("content", "")) for b in res["blocks"])


def _data(seed=4, n=300, missing=True):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"g": rng.choice(["a", "b", "c"], n), "x": rng.normal(size=n), "z": rng.normal(size=n)})
    df["y"] = 1 + df.x - 0.5 * df.z + (df.g == "b") + rng.normal(size=n)
    df["e"] = (rng.random(n) < 1 / (1 + np.exp(-df.x))).astype(int)
    df["t"] = rng.exponential(1 / np.exp(0.5 * df.x))
    df["s"] = (rng.random(n) < 0.7).astype(int)
    if missing:
        df.loc[rng.choice(n, 60, replace=False), "x"] = np.nan
        df.loc[rng.choice(n, 30, replace=False), "g"] = None
        df.loc[rng.choice(n, 10, replace=False), "y"] = np.nan
    return df


def _lst(v):
    return v if isinstance(v, list) else [v]


def _rubin(q, u, dfcom):
    q = np.asarray(q, float)
    m = q.shape[0]
    qbar = q.mean(axis=0)
    ubar = np.mean([np.diag(np.asarray(x, float)) for x in u], axis=0)
    b = q.var(axis=0, ddof=1)
    t = ubar + (1 + 1 / m) * b
    lam = np.maximum((1 + 1 / m) * b / t, 1e-4)
    dfold = (m - 1) / lam ** 2
    if np.isfinite(dfcom):
        dfobs = (dfcom + 1) / (dfcom + 3) * dfcom * (1 - lam)
        df = dfold * dfobs / (dfold + dfobs)
    else:
        df = dfold
    return qbar, np.sqrt(t), df


def _d1(q, u, cols):
    """Li, Raghunathan & Rubin's D1 statistic and RIV for the coefficients `cols`."""
    q = np.asarray(q, float)[:, cols]
    m, k = q.shape
    ubar = np.mean([np.asarray(x, float)[np.ix_(cols, cols)] for x in u], axis=0)
    b = np.cov(q, rowvar=False, ddof=1)
    qbar = q.mean(axis=0)
    r = (1 + 1 / m) * np.trace(b @ np.linalg.inv(ubar)) / k
    return qbar @ np.linalg.solve(ubar, qbar) / (k * (1 + r)), r


# ── listwise: the missing-values table ──────────────────────────────────────

def test_listwise_reports_missing_by_variable():
    df = _data()
    res = _run("r_linear_model", df, dv="y", factors=["g"], covariates=["x"])
    rows = {r[0]: r for r in _block(res, "Missing Values")["data"]}
    assert rows["y"][1:3] == ["response", 10]
    assert rows["x"][1:3] == ["covariate", 60]
    assert rows["g"][1:3] == ["factor", 30]
    assert all(r[4] == "Case excluded" for r in rows.values())
    complete = df.dropna(subset=["y", "x", "g"])
    assert f"{len(complete)} of 300 cases used" in _block(res, "Missing Values")["footnote"]


def test_no_table_when_nothing_is_missing():
    res = _run("r_linear_model", _data(missing=False), dv="y", factors=["g"], covariates=["x"])
    assert not any(b.get("title") == "Missing Values" for b in res["blocks"])


def test_every_dialog_shows_the_table():
    df = _data()
    df["id"] = np.repeat(np.arange(60), 5)
    for test_id, kw in [("r_generalized_linear_model", dict(dv="e", covariates=["x"], family="binomial")),
                        ("r_survival_model", dict(dv="t", status="s", covariates=["x"])),
                        ("r_mixed_model", dict(dv="y", covariates=["x"], groups=["id"]))]:
        res = _run(test_id, df, **kw)
        rows = {r[0]: r for r in _block(res, "Missing Values")["data"]}
        assert rows["x"][2] == 60, test_id


# ── multiple imputation ─────────────────────────────────────────────────────

def test_linear_pooling_matches_rubins_rules():
    df = _data()
    r, res = _raw("r_linear_model", df, dv="y", factors=["g"], covariates=["x", "z"], missing="mi", imputations=8)
    mi = r["mi"]
    q, u = mi["draws"]["q"], mi["draws"]["u"]
    dfcom = mi["dfcom"]
    # Complete-data df: n used minus the 5 coefficients.
    assert dfcom == 290 - 5
    qbar, se, dfs = _rubin(q, u, dfcom)
    c = mi["coefficients"]
    np.testing.assert_allclose(c["b"], qbar, rtol=1e-10)
    np.testing.assert_allclose(c["se"], se, rtol=1e-10)
    np.testing.assert_allclose(c["df"], dfs, rtol=1e-8)
    p = 2 * stats.t.sf(np.abs(qbar / se), dfs)
    np.testing.assert_allclose(c["p"], p, rtol=1e-8)

    # The factor's 2-df test: invariant to its coding, so the treatment-coded draws give it.
    tests = {t["term"]: t for t in mi["tests"]}
    f, riv = _d1(q, u, [1, 2])
    assert tests["g"]["f"] == pytest.approx(f, rel=1e-8)
    assert tests["g"]["riv"] == pytest.approx(riv, rel=1e-8)
    assert tests["g"]["df1"] == 2
    # A 1-df term is the pooled t test squared.
    assert tests["x"]["f"] == pytest.approx((qbar[3] / se[3]) ** 2, rel=1e-8)
    assert tests["x"]["df2"] == pytest.approx(dfs[3], rel=1e-8)

    shown = _block(res, "Pooled Coefficients")["data"]
    assert [row[0] for row in shown] == ["Intercept", "g [b]", "g [c]", "x", "z"]
    fit = _block(res, "Pooled Model Fit")["data"]
    assert 0 < fit[0][1] < 1


def test_logistic_pooling_uses_large_sample_df():
    df = _data()
    r, res = _raw("r_generalized_linear_model", df, dv="e", factors=["g"], covariates=["x"], family="binomial",
                  missing="mi", imputations=10)
    mi = r["mi"]
    assert mi.get("dfcom") is None
    q, u = mi["draws"]["q"], mi["draws"]["u"]
    qbar, se, dfs = _rubin(q, u, np.inf)
    np.testing.assert_allclose(mi["coefficients"]["b"], qbar, rtol=1e-10)
    np.testing.assert_allclose(mi["coefficients"]["df"], dfs, rtol=1e-8)
    tests = {t["term"]: t for t in mi["tests"]}
    f, rr = _d1(q, u, [1, 2])
    k, m = 2, 10
    t = k * (m - 1)
    v = 4 + (t - 4) * (1 + (1 - 2 / t) / rr) ** 2
    assert tests["g"]["f"] == pytest.approx(f, rel=1e-8)
    assert tests["g"]["df2"] == pytest.approx(v, rel=1e-8)
    rows = {row[0]: row for row in _block(res, "Pooled Coefficients")["data"]}
    assert rows["x"][7] == pytest.approx(np.exp(qbar[3]), rel=1e-10)
    assert _block(res, "Pooled Coefficients")["columns"][7]["name"] == "Odds ratio"


def test_cox_pooling():
    df = _data()
    r, res = _raw("r_survival_model", df, dv="t", status="s", factors=["g"], covariates=["x"], missing="mi",
                  imputations=6)
    mi = r["mi"]
    q, u = mi["draws"]["q"], mi["draws"]["u"]
    qbar, se, _ = _rubin(q, u, np.inf)
    np.testing.assert_allclose(mi["coefficients"]["b"], qbar, rtol=1e-10)
    np.testing.assert_allclose(mi["coefficients"]["se"], se, rtol=1e-10)
    assert [t["term"] for t in mi["tests"]] == ["g", "x", "All terms together"]
    rows = {row[0]: row for row in _block(res, "Pooled Coefficients")["data"]}
    assert set(rows) == {"g [b]", "g [c]", "x"}
    assert rows["x"][7] == pytest.approx(np.exp(qbar[2]), rel=1e-10)


def test_cox_with_strata_lines_up_terms():
    df = _data()
    df["site"] = np.tile(["s1", "s2"], 150)
    res = _run("r_survival_model", df, dv="t", status="s", factors=["g"], covariates=["x"], strata="site",
               missing="mi", imputations=5)
    terms = [row[0] for row in _block(res, "Pooled Tests of Model Effects")["data"]]
    assert terms == ["g", "x", "All terms together"]


def test_seed_makes_it_reproducible():
    df = _data()
    kw = dict(dv="y", factors=["g"], covariates=["x"], missing="mi", imputations=5)
    a = _block(_run("r_linear_model", df, mi_seed=7, **kw), "Pooled Coefficients")["data"]
    b = _block(_run("r_linear_model", df, mi_seed=7, **kw), "Pooled Coefficients")["data"]
    c = _block(_run("r_linear_model", df, mi_seed=8, **kw), "Pooled Coefficients")["data"]
    assert a == b
    assert a != c


def test_imputation_recovers_coefficients_under_mcar():
    """With 30% of x missing completely at random, the pooled slope sits near the truth
    and is more precise than the complete-case one, which discards the z information."""
    rng = np.random.default_rng(11)
    n = 600
    z = rng.normal(size=n)
    x = 0.7 * z + rng.normal(scale=0.7, size=n)
    y = 2 + 1.5 * x - 1.0 * z + rng.normal(size=n)
    df = pd.DataFrame({"x": x, "z": z, "y": y})
    full = _block(_run("r_linear_model", df, dv="y", covariates=["x", "z"]), "Coefficients")["data"]
    df.loc[rng.random(n) < 0.3, "x"] = np.nan
    df.loc[rng.random(n) < 0.15, "z"] = np.nan
    cc = {row[0]: row for row in _block(_run("r_linear_model", df, dv="y", covariates=["x", "z"]), "Coefficients")["data"]}
    mi = {row[0]: row for row in _block(_run("r_linear_model", df, dv="y", covariates=["x", "z"], missing="mi"),
                                        "Pooled Coefficients")["data"]}
    full = {row[0]: row for row in full}
    for term, truth in (("x", 1.5), ("z", -1.0)):
        assert abs(mi[term][1] - truth) < 3 * mi[term][2]
        assert abs(mi[term][1] - full[term][1]) < 2 * mi[term][2]
        assert mi[term][2] < cc[term][2]


def test_no_missing_predictors_falls_back_to_ordinary_fit():
    df = _data(missing=False)
    df.loc[:9, "y"] = np.nan
    res = _run("r_linear_model", df, dv="y", factors=["g"], covariates=["x"], missing="mi")
    assert "no predictor value is missing" in _text(res)
    assert any(b.get("title") == "Tests of Model Effects" for b in res["blocks"])


def test_interactions_and_unpooled_options_are_flagged():
    df = _data()
    res = _run("r_linear_model", df, dv="y", factors=["g"], covariates=["x"], terms="g*x", emm="g",
               save_residuals=True, missing="mi", imputations=5)
    text = _text(res)
    assert "Interactions" in text
    assert "saved columns" in text
    assert any(b.get("title") == "Pooled Estimated Marginal Means: g" for b in res["blocks"])
    assert "save_columns" not in res


def _clustered(seed=51):
    rng = np.random.default_rng(seed)
    k, per = 40, 6
    cl = np.repeat(np.arange(k), per)
    xc = rng.normal(0, 1, k)[cl]
    x = xc + rng.normal(0, 0.6, k * per)
    y = 3 + 0.8 * x + rng.normal(0, 1, k)[cl] + rng.normal(0, 1, k * per)
    full = pd.DataFrame({"id": cl, "x": x, "y": y, "arm": np.where(cl % 2, "t", "c")})
    df = full.copy()
    df.loc[rng.random(len(df)) < 0.25, "x"] = np.nan
    return full, df


def test_mixed_models_impute_within_clusters_and_pool_by_rubin():
    full, df = _clustered()
    res = _run("r_mixed_model", df, dv="y", covariates=["x"], factors=["arm"], groups=["id"], missing="mi",
               imputations=10, mi_return_draws=True)
    assert res["title"] != "Error", res["blocks"][0].get("content")
    text = _text(res)
    assert "Two-level imputation within id" in text
    method = next(b for b in res["blocks"] if b.get("title") == "Imputation Model")["data"][0][2]
    assert "2l.pan" in str(method) or "Two-level" in str(method)
    coefs = {r[0]: r for r in next(b for b in res["blocks"] if b.get("title") == "Pooled Coefficients")["data"]}
    complete = _run("r_mixed_model", full, dv="y", covariates=["x"], factors=["arm"], groups=["id"])
    b_full = {r[0]: r[1] for r in next(b for b in complete["blocks"] if b.get("title") == "Fixed Effects")["data"]}
    assert abs(coefs["x"][1] - b_full["x"]) < 3 * coefs["x"][2]
    assert any(b.get("title") == "Variance Components (averaged over imputations)" for b in res["blocks"])


def test_mixed_imputation_refuses_what_it_cannot_do():
    _, df = _clustered()
    df["grade"] = np.where(np.arange(len(df)) % 3 == 0, "a", np.where(np.arange(len(df)) % 3 == 1, "b", "c"))
    df.loc[::7, "grade"] = None
    res = _run("r_mixed_model", df, dv="y", factors=["grade"], groups=["id"], missing="mi", imputations=3)
    assert "more than two categories" in res["blocks"][0]["content"]
    df["visit"] = np.tile(np.arange(6), 40)
    res = _run("r_mixed_model", df, dv="y", covariates=["x"], factors=["visit"], groups=["id"], repeated="visit",
               covariance="ar1", missing="mi", imputations=3)
    assert "residual covariance structure" in res["blocks"][0]["content"]


@pytest.mark.parametrize("bad", [{"imputations": 1}, {"imputations": 500}, {"mi_iterations": 0}])
def test_settings_are_checked(bad):
    res = _run("r_linear_model", _data(), dv="y", covariates=["x"], missing="mi", **bad)
    assert "must be between" in res["blocks"][0]["content"]


def test_pooled_contrasts_and_pairwise_equal_the_pooled_coefficient():
    # In an additive model a contrast of one factor's means is a fixed function of its coefficients,
    # so under imputation it must pool exactly like the coefficient it equals.
    rng = np.random.default_rng(31)
    n = 150
    g = rng.choice(["a", "b", "c"], n)
    x = rng.normal(0, 1, n)
    y = 1 + 0.7 * (g == "b") + 1.2 * (g == "c") + 0.5 * x + rng.normal(0, 1, n)
    x[rng.random(n) < 0.25] = np.nan
    df = pd.DataFrame({"g": g, "x": x, "y": y})
    res = TEST_REGISTRY["r_linear_model"]["run"](df=df, dataset_id="d", dv="y", factors=["g"], covariates=["x"],
                                                 terms="g + x", missing="mi", imputations=10, emm="g",
                                                 adjust="none", planned="g: -1 0 1")
    tables = {b.get("title"): b for b in res["blocks"] if b.get("type") == "table"}
    coef = {r[0]: r for r in tables["Pooled Coefficients"]["data"]}["g [c]"]
    planned = tables["Pooled Planned Contrasts: g"]["data"][0]
    assert planned[2] == pytest.approx(coef[1], rel=1e-10)
    assert planned[3] == pytest.approx(coef[2], rel=1e-10)
    assert planned[4] == pytest.approx(coef[3], rel=1e-8)  # Barnard-Rubin df
    pair = next(r for r in tables["Pooled Pairwise Comparisons: g"]["data"] if r[0] == "a - c")
    assert pair[1] == pytest.approx(-coef[1], rel=1e-10)
    means = tables["Pooled Estimated Marginal Means: g"]["data"]
    assert [r[0] for r in means] == ["a", "b", "c"]


def test_mnar_delta_shifts_the_imputed_response_exactly():
    # Only the response is missing, so every delta uses the same draws (same seed) shifted by delta:
    # the pooled coefficients move by exactly delta * (X'X)^-1 X'm, m marking the imputed rows.
    rng = np.random.default_rng(41)
    n = 120
    x = rng.normal(0, 1, n)
    y = 2 + 0.8 * x + rng.normal(0, 1, n)
    miss = rng.random(n) < 0.3
    y[miss] = np.nan
    df = pd.DataFrame({"x": x, "y": y})
    res = TEST_REGISTRY["r_linear_model"]["run"](df=df, dataset_id="d", dv="y", covariates=["x"], missing="mi",
                                                 imputations=5, mnar_variable="y", mnar_deltas="1, -2")
    assert res["title"] != "Error", res["blocks"][0].get("content")
    t = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("MNAR Sensitivity"))
    b = {(r[0], r[1]): r[2] for r in t["data"]}
    X = np.column_stack([np.ones(n), x])
    move = np.linalg.solve(X.T @ X, X.T @ miss.astype(float))
    for delta in (1.0, -2.0):
        assert b[(delta, "Intercept")] - b[(0.0, "Intercept")] == pytest.approx(delta * move[0], abs=1e-9)
        assert b[(delta, "x")] - b[(0.0, "x")] == pytest.approx(delta * move[1], abs=1e-9)
    assert "N used = 120" in res["blocks"][0]["content"]  # rows missing the response are kept
    assert any("Tipping points" in str(blk.get("content", "")) for blk in res["blocks"])


def test_mnar_needs_a_numeric_variable_with_missing_values():
    df = _data()
    res = _run("r_linear_model", df, dv="y", factors=["g"], covariates=["x"], missing="mi", imputations=3,
               mnar_variable="g")
    assert "must be numeric" in res["blocks"][0]["content"]


def _interaction_data(seed=21, n=800):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"x": rng.normal(size=n), "z": rng.normal(size=n), "g": rng.choice(["a", "b"], n)})
    df["y"] = df.x + df.z + 1.0 * df.x * df.z + 1.2 * df.x * (df.g == "b") + rng.normal(0, 1, n)
    df.loc[rng.choice(n, int(0.35 * n), replace=False), "x"] = np.nan
    return df


def _coef(r, pattern):
    c = r["mi"]["coefficients"]
    names = [str(t) for t in _lst(c.get("term") or c.get("name"))]
    i = next(k for k, t in enumerate(names) if all(p in t for p in pattern))
    return _lst(c["b"])[i]


def test_numeric_interaction_is_imputed_compatibly_with_the_model():
    rng = np.random.default_rng(21)
    n = 800
    df = pd.DataFrame({"x": rng.normal(size=n), "z": rng.normal(size=n)})
    df["y"] = df.x + df.z + 1.0 * df.x * df.z + rng.normal(0, 1, n)
    df.loc[rng.choice(n, n // 2, replace=False), "x"] = np.nan
    kw = dict(dv="y", covariates=["x", "z"], terms="x*z", missing="mi", imputations=10)
    main, _ = _raw("r_linear_model", df, mi_interactions="main", **kw)
    auto, res = _raw("r_linear_model", df, **kw)
    b_main, b_auto = _coef(main, ("x", "z")), _coef(auto, ("x", "z"))
    # Main effects only attenuates the x:z coefficient (true value 1); SMC imputation does not.
    assert b_main < 0.8
    assert abs(b_auto - 1.0) < 0.1
    assert auto["mi"]["interaction_handling"] == "smc"
    assert "compatibly with this model" in _text(res)


def test_interaction_with_a_complete_factor_imputes_within_groups():
    df = _interaction_data(seed=22)
    kw = dict(dv="y", factors=["g"], covariates=["x"], terms="g*x", missing="mi", imputations=10)
    main, _ = _raw("r_linear_model", df, mi_interactions="main", **kw)
    auto, res = _raw("r_linear_model", df, **kw)
    b_main, b_auto = _coef(main, ("g", "x")), _coef(auto, ("g", "x"))
    assert auto["mi"]["interaction_handling"] == "groups"
    assert abs(b_auto - 1.2) < 0.15 < abs(b_main - 1.2)
    assert "within each group of g" in _text(res)


def test_logistic_interaction_is_imputed_compatibly_with_the_model():
    # Averaged over three samples (one is too noisy): SMC is near the truth, main effects are biased low.
    smc, main = [], []
    for seed in (31, 32, 33):
        rng = np.random.default_rng(seed)
        n = 1500
        df = pd.DataFrame({"x": rng.normal(size=n), "z": rng.normal(size=n)})
        eta = -0.3 + 0.8 * df.x + 0.5 * df.z + 0.8 * df.x * df.z
        df["y"] = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(int)
        df.loc[rng.choice(n, n // 2, replace=False), "x"] = np.nan
        kw = dict(dv="y", covariates=["x", "z"], terms="x*z", family="binomial", missing="mi", imputations=10)
        a, _ = _raw("r_generalized_linear_model", df, **kw)
        m, _ = _raw("r_generalized_linear_model", df, mi_interactions="main", **kw)
        assert a["mi"]["interaction_handling"] == "smc"
        smc.append(_coef(a, ("x", "z")))
        main.append(_coef(m, ("x", "z")))
    assert abs(np.mean(smc) - 0.8) < 0.12
    assert np.mean(main) < np.mean(smc)


def test_hierarchical_blocks_are_pooled():
    df = _data()
    r, res = _raw("r_linear_model", df, dv="y", factors=["g"], covariates=["x", "z"], blocks="x\nz + g",
                  missing="mi", imputations=6)
    mi = r["mi"]
    rows = mi["blocks"]
    assert [b["block"] for b in rows] == [1, 2]
    # The last block's model is the full model: same pooled R², and its test of the
    # added terms is the D1 test of z and g together in that model.
    assert rows[1]["r2"] == pytest.approx(mi["r2"]["est"], rel=1e-10)
    assert rows[1]["delta_r2"] == pytest.approx(rows[1]["r2"] - rows[0]["r2"], rel=1e-10)
    q, u = mi["draws"]["q"], mi["draws"]["u"]
    names = [str(t) for t in _lst(mi["coefficients"]["term"])]
    cols = [i for i, t in enumerate(names) if t.startswith("z") or t.startswith("g")]
    f, _ = _d1(q, u, cols)
    assert rows[1]["f"] == pytest.approx(f, rel=1e-6)
    assert rows[1]["df1"] == 3
    assert "hierarchical blocks" not in str(mi.get("ignored"))
    assert any(b.get("title") == "Pooled Hierarchical Blocks" for b in res["blocks"])


def test_assumption_checks_are_run_on_every_imputation():
    df = _data()
    r, res = _raw("r_linear_model", df, dv="y", factors=["g"], covariates=["x", "z"], missing="mi", imputations=5)
    dg = r["mi"]["diagnostics"]
    assert dg["m"] == 5
    assert 0 <= dg["shapiro_p"]["min"] <= dg["shapiro_p"]["median"] <= dg["shapiro_p"]["max"] <= 1
    assert any(b.get("title") == "Assumption Checks Across Imputations" for b in res["blocks"])

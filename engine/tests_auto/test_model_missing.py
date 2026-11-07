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
    assert "marginal means" in text and "saved columns" in text
    assert "save_columns" not in res


def test_mixed_models_refuse_imputation():
    df = _data()
    df["id"] = np.repeat(np.arange(60), 5)
    import mixed_model_methods
    assert "missing" not in {o["name"] for o in mixed_model_methods.SPECS[0]["options"]}
    payload = {"data": {"y": df.y.fillna(0).tolist(), "x": df.x.fillna(0).tolist(), "id": df.id.tolist()},
               "roles": {"dv": ["y"], "covariates": ["x"], "groups": ["id"]}, "missing": "mi"}
    with pytest.raises(r_bridge.RComputationError, match="multilevel"):
        r_bridge.run_r("mixed_model", payload)


@pytest.mark.parametrize("bad", [{"imputations": 1}, {"imputations": 500}, {"mi_iterations": 0}])
def test_settings_are_checked(bad):
    res = _run("r_linear_model", _data(), dv="y", covariates=["x"], missing="mi", **bad)
    assert "must be between" in res["blocks"][0]["content"]

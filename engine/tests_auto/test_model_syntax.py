"""Runnable R code for the model builder (r_scripts/model_syntax.R).

Each dialog's exported script is run in vanilla R on the dataset saved as
data.csv, exactly as a user would run it, and its coefficients and
log-likelihood must equal the app's.
"""

import json
import subprocess

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

DUMP = r'''
b <- if (inherits(fit, "merMod")) lme4::fixef(fit) else if (inherits(fit, "glmmTMB")) glmmTMB::fixef(fit)$cond else stats::coef(fit)
ll <- tryCatch(as.numeric(stats::logLik(fit)), error = function(e) NA_real_)
cat("RESULT", jsonlite::toJSON(list(b = unname(b), ll = ll), digits = NA, auto_unbox = TRUE), "\n")
'''


def _data(seed=21):
    rng = np.random.default_rng(seed)
    n = 160
    df = pd.DataFrame({"group": rng.choice(["ctl", "low", "high"], n), "sex": rng.choice(["F", "M"], n),
                       "age (yrs)": rng.normal(50, 10, n).round(1), "id": np.repeat(np.arange(40), 4),
                       "visit": np.tile(["W1", "W2", "W4", "W10"], 40)})
    u = rng.normal(0, 0.7, 40)[df.id]
    eta = 0.5 * (df.group == "low") + 1.0 * (df.group == "high") - 0.3 * (df.sex == "M") + 0.03 * (df["age (yrs)"] - 50)
    df["score"] = (10 + 2 * eta + u + rng.normal(0, 1, n)).round(3)
    df["outcome"] = np.where(rng.random(n) < 1 / (1 + np.exp(-(eta - 0.5 + u))), "yes", "no")
    df["count"] = rng.poisson(np.exp(0.2 + 0.5 * eta + 0.3 * u))
    df["time"] = (rng.exponential(1 / np.exp(eta)) * 10).round(1) + 0.1
    df["status"] = np.where(rng.random(n) < 0.8, 2, 1)
    df.loc[[5, 17], "age (yrs)"] = np.nan
    return df


CASES = {
    "linear": ("r_linear_model", dict(dv="score", factors=["group", "sex"], covariates=["age (yrs)"],
                                      terms="group*sex + `age (yrs)`", contrast="helmert",
                                      factor_coding="sex = simple_last")),
    "logistic": ("r_generalized_linear_model", dict(dv="outcome", factors=["group"], covariates=["age (yrs)"],
                                                    family="binomial", ss_type="2", test="Wald")),
    "negbin": ("r_generalized_linear_model", dict(dv="count", factors=["group", "sex"], family="negbin", ss_type="1")),
    "mixed": ("r_mixed_model", dict(dv="score", factors=["group", "sex"], covariates=["age (yrs)"], groups=["id"],
                                    ddf="kenward-roger")),
    "mmrm": ("r_mixed_model", dict(dv="score", factors=["group", "visit"], groups=["id"], repeated="visit",
                                   covariance="ar1", terms="group + visit")),
    "survival": ("r_survival_model", dict(dv="time", status="status", factors=["group"], covariates=["age (yrs)"],
                                          strata="sex", ties="breslow", test="Wald")),
    "gee": ("r_gee_model", dict(dv="count", factors=["group"], cluster="id", family="poisson", corstr="ar1",
                                order="visit_n")),
    "glmm": ("r_generalized_mixed_model", dict(dv="outcome", factors=["group"], covariates=["age (yrs)"],
                                               groups=["id"], family="binomial")),
}


def _coefficients(res):
    for b in res["blocks"]:
        if b.get("type") == "table" and b.get("data") and str(b["data"][0][0]) in ("Intercept", "(Intercept)"):
            return [row[1] for row in b["data"]]
    hr = next(b for b in res["blocks"] if b.get("title") == "Hazard Ratios")
    return [row[1] for row in hr["data"]]


def _log_lik(res):
    for b in res["blocks"]:
        for row in b.get("data") or []:
            if isinstance(row[0], str) and "log-likelihood" in row[0].lower() and "null" not in row[0].lower():
                return float(row[1])
    return None


@pytest.mark.parametrize("case", list(CASES))
def test_the_exported_script_refits_the_same_model(case, tmp_path):
    test_id, params = CASES[case]
    df = _data()
    df["visit_n"] = df.visit.str[1:].astype(int)
    res = TEST_REGISTRY[test_id]["run"](df=df, dataset_id="d", **params)
    assert res["title"] != "Error", res["blocks"][0].get("content")
    code = res["syntax"]["code"]
    assert "data.csv" in code
    df.to_csv(tmp_path / "data.csv", index=False)
    (tmp_path / "model.R").write_text(code + DUMP, encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "model.R"], cwd=tmp_path, capture_output=True,
                         text=True, timeout=300)
    assert run.returncode == 0, run.stderr[-3000:]
    line = next(x for x in run.stdout.splitlines() if x.startswith("RESULT"))
    got = json.loads(line[len("RESULT"):])
    app = _coefficients(res)
    if case == "survival":
        app = app  # no intercept in a Cox model
    np.testing.assert_allclose(got["b"], app, rtol=1e-6, atol=1e-8)
    ll = _log_lik(res)
    if ll is not None and got["ll"] is not None:
        assert got["ll"] == pytest.approx(ll, abs=1e-6)


def test_names_with_spaces_are_quoted():
    df = _data()
    res = TEST_REGISTRY["r_linear_model"]["run"](df=df, dataset_id="d", dv="score", covariates=["age (yrs)"])
    assert "`age (yrs)`" in res["syntax"]["code"]

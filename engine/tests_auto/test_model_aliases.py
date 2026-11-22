"""The narrow regression and ANOVA analyses and their model-builder presets (model_aliases.py).

Each narrow analysis's result offers the same model in the builder; the builder,
run with those parameters, must reproduce the narrow analysis's numbers.
"""

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _data():
    rng = np.random.default_rng(1)
    n = 90
    df = pd.DataFrame({"g": rng.choice(["a", "b", "c"], n), "h": rng.choice(["u", "v"], n), "x": rng.normal(0, 1, n)})
    df["y"] = 1 + (df.g == "b") * 0.8 + df.x * 0.5 + rng.normal(0, 1, n)
    df["bin"] = (df.y > 1.3).astype(int)
    df["cnt"] = rng.poisson(np.exp(0.3 + 0.4 * df.x))
    df["t"] = rng.exponential(1, n).round(2) + 0.01
    df["e"] = (rng.random(n) < 0.8).astype(int)
    df["id"] = np.repeat(np.arange(30), 3)
    return df


def _tables(res):
    return {b.get("title"): b for b in res["blocks"] if b.get("type") == "table"}


def _metric(res, title, name):
    return float(next(r[1] for r in _tables(res)[title]["data"] if str(r[0]).startswith(name)))


def _effect_f(res, source):
    return next(r[4] for r in _tables(res)["Tests of Model Effects"]["data"] if r[0] == source)


def _coef(res, title, term):
    return next(r[1] for r in _tables(res)[title]["data"] if r[0] == term)


# narrow id, its params, then (narrow value, builder value) extractors that must agree
CASES = {
    "one_way_anova": (dict(dv="y", group="g"),
                      lambda r: next(x[4] for x in _tables(r)["ANOVA"]["data"] if x[0] == "Between groups"),
                      lambda b: _effect_f(b, "g")),
    "two_way_anova": (dict(dv="y", factor_a="g", factor_b="h"),
                      lambda r: _tables(r)["Two-way ANOVA"]["data"][0][1], lambda b: _effect_f(b, "g")),
    "ancova": (dict(dv="y", group="g", covariate="x"), lambda r: _metric(r, "ANCOVA", "F (group)"),
               lambda b: _effect_f(b, "g")),
    "simple_linear_regression": (dict(dv="y", predictor="x"),
                                 lambda r: _tables(r)["Regression Coefficients"]["data"][1][1],
                                 lambda b: _coef(b, "Coefficients", "x")),
    "multiple_linear_regression": (dict(dv="y", predictors=["x", "cnt"]),
                                   lambda r: _metric(r, "Model Fit", "R²"),
                                   lambda b: _tables(b)["Model Fit"]["data"][0][1]),
    "polynomial_regression": (dict(dv="y", predictor="x", degree="2"),
                              lambda r: _tables(r)["Polynomial Regression (degree 2)"]["data"][0][1],
                              lambda b: _coef(b, "Coefficients", "I(x^2)")),
    "logistic_regression": (dict(dv="bin", predictor="x"), lambda r: _metric(r, "Logistic Regression", "Coefficient β₁"),
                            lambda b: next(x[1] for x in b["blocks"] if False) if False else _glm_coef(b)),
    "poisson_regression": (dict(dv="cnt", predictor="x"), lambda r: _metric(r, "Poisson Regression", "β₁"),
                           lambda b: _glm_coef(b)),
    "negative_binomial_regression": (dict(dv="cnt", predictor="x"),
                                     lambda r: _metric(r, "Negative Binomial Regression", "β₁"), lambda b: _glm_coef(b)),
    "cox_regression": (dict(time_col="t", event_col="e", predictor="x"),
                       lambda r: _metric(r, "Cox Proportional Hazards Regression", "β (x)"),
                       lambda b: _coef(b, "Hazard Ratios", "x")),
    "r_gee": (dict(y="y", fixed=["x"], group="id"), lambda r: float(_tables(r)["GEE coefficients"]["data"][1][1]),
              lambda b: _coef(b, "Coefficients", "x")),
}


def _glm_coef(res):
    table = next(t for title, t in _tables(res).items() if title in ("Coefficients", "Odds Ratios", "Rate Ratios", "Ratios"))
    return next(r[1] for r in table["data"] if r[0] == "x")


@pytest.mark.parametrize("narrow", list(CASES))
def test_the_builder_preset_reproduces_the_narrow_analysis(narrow, tmp_path):
    params, narrow_value, builder_value = CASES[narrow]
    df = _data()
    csv = tmp_path / "d.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    ds = manager.import_file(csv.read_bytes(), "d.csv")["id"]
    res = analyze(narrow, ds, params, manager)
    link = res["open_in"]
    assert any("Open in model builder" in str(b.get("content", "")) for b in res["blocks"])
    built = analyze(link["test_id"], ds, link["params"], manager)
    assert built["title"] != "Error", built["blocks"][0].get("content")
    # GEE's older output is rounded to 4 decimals.
    tol = 5e-5 if narrow == "r_gee" else 1e-6
    assert builder_value(built) == pytest.approx(narrow_value(res), rel=tol, abs=tol)


def test_a_narrow_error_offers_nothing():
    import model_aliases
    from results import error_result

    res = error_result("one_way_anova", "no such column")
    model_aliases.attach("one_way_anova", res, _data(), {"dv": "y", "group": "g"}, TEST_REGISTRY)
    assert "open_in" not in res


def test_narrow_cox_handles_tied_times_whatever_their_order():
    df = _data()
    shuffled = df.sample(frac=1, random_state=3).reset_index(drop=True)
    run = TEST_REGISTRY["cox_regression"]["run"]
    beta = lambda d: next(r[1] for r in _tables(run(df=d, dataset_id="d", time_col="t", event_col="e", predictor="x"))
                          ["Cox Proportional Hazards Regression"]["data"] if str(r[0]).startswith("β"))
    assert float(beta(df)) == pytest.approx(float(beta(shuffled)), rel=1e-10)

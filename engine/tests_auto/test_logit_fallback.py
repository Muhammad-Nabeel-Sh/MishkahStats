"""Python fallbacks for the logit family are true MLE and agree with R.

They used to be scikit-learn fits (penalised; the multinomial one used the
symmetric softmax parameterisation, so its "odds ratios" were not versus a
reference category).
"""

import numpy as np
import pandas as pd
import pytest

import r_bridge
from tests.regression import (
    calibration,
    hosmer_lemeshow,
    logistic_regression,
    multinomial_logistic,
)

R_OK = r_bridge.r_available()

rng = np.random.default_rng(5)
X = rng.normal(size=400)
_eta = np.column_stack([np.zeros(400), 0.3 + 0.9 * X, -0.2 - 0.7 * X])
_p = np.exp(_eta) / np.exp(_eta).sum(1, keepdims=True)
MULTI = pd.DataFrame({"x": X, "y": [rng.choice(["a", "b", "c"], p=pi) for pi in _p]})
BINARY = pd.DataFrame({"x": X, "y": (rng.random(400) < 1 / (1 + np.exp(-(0.4 + 1.1 * X)))).astype(int)})
SEPARATED = pd.DataFrame({"x": np.arange(20.0), "y": [0] * 10 + [1] * 10})


def _metric(res, name):
    return dict((r[0], r[1]) for r in res["blocks"][0]["data"])[name]


@pytest.mark.skipif(not R_OK, reason="R runtime not available")
def test_binary_logit_matches_r_glm():
    py = logistic_regression(BINARY, "d", "y", "x")
    x, y = BINARY["x"].tolist(), BINARY["y"].tolist()
    r = r_bridge.run_r("logistic_regression", {
        "data": {"dv": y, "predictor": x, "y": y, "x": x}, "roles": {"dv": ["y"], "predictor": ["x"]}, "alpha": 0.05,
    })
    assert float(_metric(py, "Coefficient β₁ (x)")) == pytest.approx(r["estimate"][1], abs=1e-4)
    assert float(_metric(py, "Intercept β₀")) == pytest.approx(r["estimate"][0], abs=1e-4)
    assert float(_metric(py, "SE (β₁)")) == pytest.approx(r["se"][1], abs=1e-4)


@pytest.mark.skipif(not R_OK, reason="R runtime not available")
def test_multinomial_matches_nnet_multinom():
    from analyzer import TEST_REGISTRY

    py = multinomial_logistic(MULTI, "d", "y", "x")["blocks"][0]
    r_res = TEST_REGISTRY["multinomial_logistic"]["run"](df=MULTI, dataset_id="d", dv="y", predictor="x")
    assert r_res.get("_engine") == "R"
    r = r_res["blocks"][0]
    assert [c["name"] for c in py["columns"]] == [c["name"] for c in r["columns"]]
    for py_row, r_row in zip(py["data"], r["data"]):
        assert py_row[0] == r_row[0]
        assert abs(py_row[1] - r_row[1]) < 1e-4  # slope
        assert abs(py_row[2] - r_row[2]) < 1e-4  # intercept


def test_multinomial_is_baseline_category():
    rows = multinomial_logistic(MULTI, "d", "y", "x")["blocks"][0]["data"]
    assert [r[0] for r in rows] == ["b", "c"]  # one equation per non-reference level


def test_separation_gives_clear_error():
    for fn, args in ((logistic_regression, ("x",)), (calibration, ("x",))):
        with pytest.raises(ValueError, match="separated"):
            fn(pd.concat([SEPARATED] * 2, ignore_index=True), "d", "y", *args)


def test_hosmer_lemeshow_and_calibration_run():
    assert hosmer_lemeshow(BINARY, "d", "y", ["x"])["blocks"][0]["type"] == "table"
    assert calibration(BINARY, "d", "y", "x")["blocks"][0]["type"] == "table"

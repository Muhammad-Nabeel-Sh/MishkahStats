"""Prediction profiler (r_scripts/model_profile.R): traces equal the model's predictions."""

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf
from fastapi.testclient import TestClient

import r_bridge
from main import create_app

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _data():
    rng = np.random.default_rng(2)
    n = 150
    df = pd.DataFrame({"x": rng.normal(10, 2, n), "g": rng.choice(["a", "b", "c"], n)})
    df["y"] = 3 + 0.8 * df.x + (df.g == "b") * 1.5 + rng.normal(0, 1, n)
    df["hit"] = (rng.random(n) < 1 / (1 + np.exp(-(df.x - 10)))).astype(int)
    return df


def test_linear_profile_matches_statsmodels_predictions(tmp_path):
    df = _data()
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        ds = c.app.state.datasets.register_dataframe(df, "p", {})
        r = c.post("/api/analyze/profile", json={"test_id": "r_linear_model", "dataset_id": ds, "params": {
            "dv": "y", "factors": ["g"], "covariates": ["x"], "terms": "g + x", "settings": {"x": 11, "g": "b"}}})
        assert r.status_code == 200, r.text
        out = r.json()
    fit = smf.ols("y ~ g + x", df).fit()
    trace = next(t for t in out["traces"] if t["name"] == "x")
    pred = fit.get_prediction(pd.DataFrame({"x": trace["x"], "g": "b"})).summary_frame(alpha=0.05)
    np.testing.assert_allclose(trace["fit"], pred["mean"], rtol=1e-9)
    np.testing.assert_allclose(trace["low"], pred["mean_ci_lower"], rtol=1e-9)
    gtrace = next(t for t in out["traces"] if t["name"] == "g")
    np.testing.assert_allclose(gtrace["fit"], fit.predict(pd.DataFrame({"x": 11, "g": ["a", "b", "c"]})), rtol=1e-9)


def test_logistic_profile_stays_between_0_and_1(tmp_path):
    df = _data()
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        ds = c.app.state.datasets.register_dataframe(df, "p", {})
        out = c.post("/api/analyze/profile", json={"test_id": "r_generalized_linear_model", "dataset_id": ds,
                                                    "params": {"dv": "hit", "covariates": ["x"], "family": "binomial"}}).json()
    t = out["traces"][0]
    assert out["scale"] == "probability" and min(t["low"]) >= 0 and max(t["high"]) <= 1
    fit = smf.logit("hit ~ x", df).fit(disp=0)
    np.testing.assert_allclose(t["fit"], fit.predict(pd.DataFrame({"x": t["x"]})), rtol=1e-6)

"""Bootstrap and posterior-sampling analyses give the same numbers every run.

The Bayesian posteriors (BayesFactor::posterior), the Calibration Curve and
Prediction Model Validation bootstraps (rms) and Penalized Cox's
cross-validation folds drew random numbers without a seed, so their values
changed between runs. They now use a Random seed option (default 20261009)
that the output reports. The values themselves are cross-checked elsewhere
(test_bayes.py); here the check is that a fixed seed reproduces them and a
different seed changes the draws.
"""

import pandas as pd
import pytest

import analyzer
import r_bridge
from analyzer import analyze
from datasets import DatasetManager

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture(scope="module")
def dm(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("seed") / "data"))


def _run(dm, test, ds, params):
    analyzer._RESULT_CACHE.clear()
    return analyze(test, ds, params, dm)


def _tables(res):
    return {b["title"]: b for b in res["blocks"] if b.get("type") == "table"}


def test_bayesian_posterior_is_reproducible(dm):
    p = {"x": "mpg", "predictors": ["wt"], "dv": "mpg", "iterations": 2000}
    p = {"dv": "mpg", "predictors": ["wt", "hp"], "iterations": 2000}
    a = _tables(_run(dm, "r_bayes_regression", "mtcars", p))
    b = _tables(_run(dm, "r_bayes_regression", "mtcars", p))
    post = "Posterior summary (95% credible interval)"
    assert a[post]["data"] == b[post]["data"]
    rows = {r[0]: r[1] for r in a["Bayes factor"]["data"]}
    assert rows["Random seed"] == "20261009"
    c = _tables(_run(dm, "r_bayes_regression", "mtcars", {**p, "seed": 7}))
    assert c[post]["data"] != a[post]["data"]
    assert {r[0]: r[1] for r in c["Bayes factor"]["data"]}["Random seed"] == "7"


def test_bayesian_ttest_toggle_is_reproducible(dm):
    p = {"dv": "mpg", "group": "am", "bayesian": True}
    a = _run(dm, "independent_ttest", "mtcars", p)
    b = _run(dm, "independent_ttest", "mtcars", p)
    ta = [t["data"] for t in a["blocks"] if t.get("type") == "table" and "Posterior" in t.get("title", "")]
    tb = [t["data"] for t in b["blocks"] if t.get("type") == "table" and "Posterior" in t.get("title", "")]
    assert ta and ta == tb


def _cal_df():
    d = pd.read_csv(analyzer.__file__.replace("analyzer.py", "data/datasets/pima_diabetes.csv"))
    return d


def test_calibration_bootstrap_is_reproducible(dm):
    p = {"outcome": "outcome", "predictors": ["glucose", "bmi"], "B": 50}
    a = _run(dm, "r_prediction_calibration", "pima_diabetes", p)
    b = _run(dm, "r_prediction_calibration", "pima_diabetes", p)
    ta, tb = _tables(a), _tables(b)
    key = "Calibration (predicted vs observed)"
    assert ta[key]["data"] == tb[key]["data"]
    assert "seed 20261009" in ta[key]["footnote"]
    c = _tables(_run(dm, "r_prediction_calibration", "pima_diabetes", {**p, "seed": 99}))
    assert c[key]["data"] != ta[key]["data"]


def test_validation_bootstrap_is_reproducible(dm):
    p = {"outcome": "outcome", "predictors": ["glucose", "bmi"], "B": 40}
    a = _run(dm, "r_prediction_validate", "pima_diabetes", p)
    b = _run(dm, "r_prediction_validate", "pima_diabetes", p)
    assert [t["data"] for t in a["blocks"] if t.get("type") == "table"] == \
           [t["data"] for t in b["blocks"] if t.get("type") == "table"]
    assert any("seed 20261009" in str(blk.get("content", "")) for blk in a["blocks"])

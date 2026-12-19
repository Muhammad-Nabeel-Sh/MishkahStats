"""Bootstrap and posterior-sampling analyses give the same numbers every run.

The Bayesian posteriors (BayesFactor::posterior), the Calibration Curve and
Prediction Model Validation bootstraps (rms) and Penalized Cox's
cross-validation folds drew random numbers without a seed, so their values
changed between runs. They now use a Random seed option (default 20261009)
that the output reports. The values themselves are cross-checked elsewhere
(test_bayes.py); here the check is that a fixed seed reproduces them and a
different seed changes the draws.
"""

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


def test_two_sample_bayes_table_shows_both_group_sizes(dm):
    # mtcars: am = 0 has 19 cars, am = 1 has 13.
    res = _run(dm, "independent_ttest", "mtcars", {"dv": "mpg", "group": "am", "bayesian": True})
    bf = next(b for b in res["blocks"] if b.get("type") == "table" and b.get("title") == "Bayes factor")
    assert {r[0]: r[1] for r in bf["data"]}["n"] in ("13 + 19", "19 + 13")


def test_bayesian_difference_has_the_classical_sign(dm):
    # Classical: Group 1 = '1' (mean 24.39) minus Group 2 = '0' (17.15) = +7.24.
    res = _run(dm, "independent_ttest", "mtcars", {"dv": "mpg", "group": "am", "bayesian": True})
    post = next(b for b in res["blocks"] if b.get("type") == "table" and "Posterior" in b.get("title", ""))
    beta = {r[0]: r[1] for r in post["data"]}["beta (x - y)"]
    assert beta > 0
    bf = next(b for b in res["blocks"] if b.get("type") == "table" and b.get("title") == "Bayes factor")
    assert {r[0]: r[1] for r in bf["data"]}["n"] == "13 + 19"

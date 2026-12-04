"""Life-data analysis (tests/life_data.py) against R's survreg, and its pieces by hand."""

import json
import subprocess

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY
from tests.life_data import fit_dist, median_ranks, quantile, reliability

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _data(seed=3, n=60):
    rng = np.random.default_rng(seed)
    t = 1000 * rng.weibull(1.8, n)
    c = rng.uniform(300, 2500, n)
    return np.minimum(t, c), (t <= c).astype(int)


@pytest.mark.parametrize("dist, rdist", [("weibull", "weibull"), ("lognormal", "lognormal"),
                                         ("exponential", "exponential"), ("loglogistic", "loglogistic")])
def test_fits_match_survreg(dist, rdist, tmp_path):
    t, e = _data()
    pd.DataFrame({"t": t, "e": e}).to_csv(tmp_path / "d.csv", index=False)
    code = (f"d <- read.csv('{(tmp_path / 'd.csv').as_posix()}'); "
            f"f <- survival::survreg(survival::Surv(t, e) ~ 1, data = d, dist = '{rdist}'); "
            "cat(jsonlite::toJSON(list(mu = unname(coef(f)), logsigma = log(f$scale), ll = as.numeric(logLik(f))), digits = NA))")
    out = subprocess.run([r_bridge.find_rscript(), "--vanilla", "-e", code], capture_output=True, text=True, timeout=120)
    ref = json.loads(out.stdout)
    fit = fit_dist(t, e, dist)
    assert fit["par"][0] == pytest.approx(ref["mu"][0], abs=1e-5)
    if dist != "exponential":
        assert fit["par"][1] == pytest.approx(ref["logsigma"][0], abs=1e-5)
    assert fit["loglik"] == pytest.approx(ref["ll"][0], abs=1e-6)


def test_weibull_percentile_and_reliability_are_consistent():
    t, e = _data()
    fit = fit_dist(t, e, "weibull")
    q, lo, hi = quantile(fit, 0.10)
    assert reliability(fit, np.array([q]))[0] == pytest.approx(0.90, abs=1e-10)
    assert lo < q < hi


def test_median_ranks_without_censoring_are_benards():
    t = np.array([5.0, 1.0, 3.0, 2.0])
    x, p = median_ranks(t, np.ones(4, int))
    assert list(x) == [1, 2, 3, 5]
    np.testing.assert_allclose(p, (np.arange(1, 5) - 0.3) / 4.4)


def test_life_data_report_with_modes_and_warranty():
    t, e = _data()
    modes = np.where(np.arange(len(t)) % 2, "wear", "crack")
    res = TEST_REGISTRY["life_data"]["run"](df=pd.DataFrame({"t": t, "e": e, "m": modes}), dataset_id="d",
                                           time="t", event="e", mode="m", warranty=200, fleet=1000)
    titles = [b.get("title") for b in res["blocks"]]
    assert "Competing Failure Modes" in titles and "Warranty Prediction" in titles


def test_degradation_pseudo_failure_times():
    rows = [(u, x, 10 + (0.5 + 0.1 * u) * x) for u in range(6) for x in (0, 10, 20, 30)]
    df = pd.DataFrame(rows, columns=["unit", "hours", "wear"])
    res = TEST_REGISTRY["degradation"]["run"](df=df, dataset_id="d", unit="unit", time="hours", value="wear", threshold=50)
    pseudo = next(b for b in res["blocks"] if b.get("title") == "Pseudo Failure Times")["data"]
    for r in pseudo:
        assert r[3] == pytest.approx(40 / (0.5 + 0.1 * int(r[0])), rel=1e-9)

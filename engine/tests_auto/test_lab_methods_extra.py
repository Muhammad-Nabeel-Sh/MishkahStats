"""Phase 3b additions: Passing-Bablok (as published), method comparison report,
ROC criteria, robust and age-related reference limits, AUC comparison sample size."""

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf
from statsmodels.stats.proportion import proportion_confint

from analyzer import TEST_REGISTRY
from calculators import power_core
from tests.method_compare import pb_cusum, pb_fit
from tests.method_compare_extra import ba_repeated, deming
from tests.reference_intervals import age_centiles, biweight, _intervals
from tests.roc_extra import clopper_pearson, criteria


def _pairs(seed=1, n=60, curve=0.0):
    rng = np.random.default_rng(seed)
    t = rng.uniform(5, 50, n)
    x = t + rng.normal(0, 1.5, n)
    y = 1.0 + 1.05 * t + curve * (t - 27) ** 2 + rng.normal(0, 1.5, n)
    return x, y


def test_passing_bablok_is_symmetric_in_the_two_methods():
    # The K-shifted median makes b(y on x) * b(x on y) = 1 (exactly for an odd number of slopes; to the
    # averaging of the two middle ones for an even number); a plain median of slopes (Theil-Sen) does not.
    from tests.method_compare import _pb_slopes

    for seed in range(5):
        x, y = _pairs(seed)
        assert pb_fit(x, y)["slope"] * pb_fit(y, x)["slope"] == pytest.approx(1.0, abs=1e-6)
    x, y = _pairs(0)
    theil_sen = np.median(_pb_slopes(x, y)) * np.median(_pb_slopes(y, x))
    assert abs(theil_sen - 1) > 1e-4


def test_passing_bablok_interval_covers_and_linearity_test_detects_curvature():
    x, y = _pairs(3, n=80)
    fit = pb_fit(x, y)
    lo, hi = fit["slope_ci"]
    assert lo < 1.05 < hi
    assert pb_cusum(x, y, fit["slope"], fit["intercept"])["p"] > 0.05
    xc, yc = _pairs(3, n=80, curve=0.08)
    fc = pb_fit(xc, yc)
    assert pb_cusum(xc, yc, fc["slope"], fc["intercept"])["p"] < 0.01


def test_repeated_pairs_variance_components_match_reml_when_balanced():
    rng = np.random.default_rng(5)
    subj = np.repeat(np.arange(30), 3)
    d = 0.5 + rng.normal(0, 1.0, 30)[subj] + rng.normal(0, 0.6, 90)
    rep = ba_repeated(d, subj)
    fit = smf.mixedlm("d ~ 1", pd.DataFrame({"d": d, "s": subj}), groups="s").fit(reml=True)
    assert rep["s2_within"] == pytest.approx(fit.scale, rel=1e-4)  # statsmodels' optimiser tolerance
    assert rep["s2_between"] == pytest.approx(float(fit.cov_re.iloc[0, 0]), rel=1e-4)


def test_deming_unweighted_matches_the_existing_estimator_and_weighted_tracks_cv_data():
    from tests.method_compare import deming_regression

    x, y = _pairs(7)
    res = deming_regression(pd.DataFrame({"a": x, "b": y}), "d", "a", "b", lambda_ratio=2.0)
    slope = {r[0]: r[1] for r in res["blocks"][0]["data"]}["Slope"]
    assert deming(x, y, 2.0)[0] == pytest.approx(slope, rel=1e-12)
    rng = np.random.default_rng(9)
    t = rng.uniform(1, 100, 400)
    xw, yw = t * (1 + rng.normal(0, 0.05, 400)), 1.1 * t * (1 + rng.normal(0, 0.05, 400))
    assert deming(xw, yw, 1.21, weighted=True)[0] == pytest.approx(1.1, abs=0.02)


@pytest.mark.parametrize("scale", ["absolute", "percent", "ratio"])
def test_method_comparison_report_runs_on_each_scale(scale):
    x, y = _pairs(2)
    res = TEST_REGISTRY["method_comparison"]["run"](df=pd.DataFrame({"ref": x, "new": y}), dataset_id="d",
                                                    col1="ref", col2="new", scale=scale)
    bias = res["blocks"][0]["data"][0][1]
    expect = {"absolute": np.mean(y - x), "percent": np.mean(200 * (y - x) / (x + y)),
              "ratio": np.exp(np.mean(np.log(y / x)))}[scale]
    assert bias == pytest.approx(expect, rel=1e-12)
    assert any(b.get("title") == "Mountain plot" for b in res["blocks"])


def test_roc_criteria_by_hand():
    rng = np.random.default_rng(4)
    truth = np.r_[np.ones(60, bool), np.zeros(90, bool)]
    score = np.r_[rng.normal(2, 1, 60), rng.normal(0, 1, 90)].round(1)
    tab = criteria(score, truth)
    row = tab.iloc[len(tab) // 2]
    assert row.tp == (score[truth] >= row.cut).sum() and row.tn == (score[~truth] < row.cut).sum()
    assert clopper_pearson(17, 40) == pytest.approx(proportion_confint(17, 40, method="beta"), rel=1e-10)
    res = TEST_REGISTRY["roc_criteria"]["run"](
        df=pd.DataFrame({"d": np.where(truth, "yes", "no"), "s": score}), dataset_id="d", dv="d", score="s",
        prevalence=0.1, intervals="-5, 0\n0, 2\n2, 9", n_boot=200)
    best = next(b for b in res["blocks"] if b.get("title") == "Optimal Criterion")["data"][0][1]
    j = (tab.tp / tab.npos + tab.tn / tab.nneg - 1).to_numpy()
    assert best == pytest.approx(tab.cut.iloc[int(np.argmax(j))])
    crit = next(b for b in res["blocks"] if str(b.get("title", "")).startswith("Criterion Values"))["data"]
    r0 = crit[len(crit) // 2]
    se, sp = r0[1] / 100, r0[3] / 100
    assert r0[7] == pytest.approx(100 * se * 0.1 / (se * 0.1 + (1 - sp) * 0.9), rel=1e-9)
    lrs = next(b for b in res["blocks"] if b.get("title") == "Interval Likelihood Ratios")["data"]
    band = (score >= 0) & (score < 2)
    assert lrs[1][3] == pytest.approx((band[truth].sum() / 60) / (band[~truth].sum() / 90), rel=1e-12)


def test_robust_limits_agree_with_normal_theory_on_normal_data():
    x = np.random.default_rng(11).normal(100, 10, 2000)
    t, s_ = biweight(x)
    assert t == pytest.approx(100, abs=0.6) and s_ == pytest.approx(10, rel=0.05)
    rob = _intervals(x, "robust", 0.95)
    par = _intervals(x, "parametric", 0.95)
    assert rob["lower"] == pytest.approx(par["lower"], rel=0.02) and rob["upper"] == pytest.approx(par["upper"], rel=0.02)


def test_age_centiles_follow_a_known_trend():
    rng = np.random.default_rng(12)
    age = rng.uniform(20, 80, 3000)
    v = 10 + 0.1 * age + rng.normal(0, 1, 3000)
    cen = age_centiles(v, age, 0.95)
    mid = np.argmin(np.abs(cen["age"] - 50))
    assert cen["lower"][mid] == pytest.approx(15 - 1.96, abs=0.25)
    assert cen["upper"][mid] == pytest.approx(15 + 1.96, abs=0.25)
    assert not cen["crossing"]


def test_two_auc_sample_size_round_trips_and_reduces_with_correlation():
    n = power_core.roc_compare_n(0.75, 0.85, 0.5, 1.0, 0.05, 0.8)
    assert power_core.roc_compare_power(0.75, 0.85, 0.5, 1.0, n, 0.05) == pytest.approx(0.8, abs=1e-9)
    assert power_core.roc_compare_n(0.75, 0.85, 0.0, 1.0, 0.05, 0.8) > n  # paired designs need fewer patients
    v0, v1 = power_core.roc_compare_variances(0.75, 0.85, 0.0, 1.0)
    assert v1 == pytest.approx(power_core.roc_variance(0.75, 1.0) + power_core.roc_variance(0.85, 1.0))

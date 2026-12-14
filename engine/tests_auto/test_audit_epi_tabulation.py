"""Regression tests for the statistical audit's phase-2 findings (S-04 to S-08).

Every reference here is independent of the code under test: statsmodels'
OLS confidence intervals, R DescTools::CohenKappa values, hand-worked 2x2
indices, and the published E-value formula (VanderWeele & Ding 2017).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from epidemiology import cumulative_incidence, e_value, nnh, rate_difference, two_by_two_measures
from number_needed import number_needed


def _tables(res):
    return [b for b in res["blocks"] if b.get("type") == "table"]


def _row(res, label):
    for t in _tables(res):
        for row in t["data"]:
            if str(row[0]).startswith(label):
                return row
    raise AssertionError(f"no row starting {label!r}")


# ── S-04: cumulative incidence without follow-up time ──────────────────────

def test_cumulative_incidence_without_follow_up_time():
    res = cumulative_incidence(30, 1000)
    assert _row(res, "Cumulative Incidence")[1] == pytest.approx(0.03)
    assert len(res["steps"]) == 3


def test_cumulative_incidence_with_follow_up_time_reports_the_rate():
    res = cumulative_incidence(30, 1000, follow_up_time=2)
    assert len(res["steps"]) == 4
    assert "0.015" in res["steps"][3]["subresult"]


# ── S-07: NNT / NNH direction ──────────────────────────────────────────────

def test_number_needed_direction():
    harm, benefit = number_needed(0.10), number_needed(-0.10)
    assert harm["label"] == "NNH" and harm["value"] == pytest.approx(10)
    assert benefit["label"] == "NNT" and benefit["value"] == pytest.approx(10)
    assert number_needed(0)["value"] == math.inf


@pytest.mark.parametrize("cells,label", [((20, 80, 10, 90), "NNH"), ((10, 90, 20, 80), "NNT")])
def test_two_by_two_labels_harm_and_benefit(cells, label):
    res = two_by_two_measures(*cells)
    assert _row(res, label)[1] in ("10.0", 10.0, "10.0000") or float(_row(res, label)[1]) == pytest.approx(10)
    text = " ".join(b.get("content", "") for b in res["blocks"] if b.get("type") == "info")
    assert ("one more has the outcome" if label == "NNH" else "one fewer has the outcome") in text


@pytest.mark.parametrize("re_,ru,label", [(0.2, 0.1, "NNH"), (0.1, 0.2, "NNT")])
def test_nnh_calculator_labels_both_directions(re_, ru, label):
    res = nnh(re_, ru)
    assert _row(res, label)[1] == "10.0"


def test_rate_difference_names_person_time_not_nnh():
    res = rate_difference(10, 1000, 20, 1000)
    labels = [str(r[0]) for t in _tables(res) for r in t["data"]]
    assert "Person-time per event prevented" in labels
    assert "NNH" not in labels


def test_tabulation_and_study_design_and_explorer_use_the_same_direction():
    from explorers import explore_odds_risk
    from study_designs import _compute_binary_2x2
    from tests.tabulation import _nn_row

    assert _nn_row(20, 80, 10, 90)[0] == "NNH"
    assert _nn_row(10, 90, 20, 80)[0] == "NNT"
    sd = _compute_binary_2x2({"a": 20, "b": 80, "c": 10, "d": 90})["measures"]
    assert sd[-1]["label"] == "NNH" and sd[-1]["value"] == 10.0
    rows = _tables(explore_odds_risk({"a": 20, "b": 80, "c": 10, "d": 90}))[-1]["data"]
    assert any("(NNH)" in str(r[0]) for r in rows)


# ── S-08: E-value ──────────────────────────────────────────────────────────

def _e(rr):
    rr = rr if rr >= 1 else 1 / rr
    return rr + math.sqrt(rr * (rr - 1))


def test_e_value_for_a_risk_ratio_and_its_confidence_limit():
    res = e_value(2.0, ci_lower=1.5, ci_upper=2.7)
    assert _row(res, "E-value (point")[1] == pytest.approx(_e(2.0))       # 3.41
    assert _row(res, "E-value (confidence")[1] == pytest.approx(_e(1.5))  # 2.37


def test_e_value_interval_including_one_is_one():
    res = e_value(0.5, ci_lower=0.3, ci_upper=1.1)
    assert _row(res, "E-value (confidence")[1] == pytest.approx(1.0)


def test_e_value_odds_ratio_is_converted():
    common = _row(e_value(2.0, is_rr=False), "E-value (point")[1]
    rare = _row(e_value(2.0, is_rr=False, rare_outcome=True), "E-value (point")[1]
    exact = _row(e_value(2.0, is_rr=False, baseline_risk=0.3), "Risk ratio used")[1]
    assert common == pytest.approx(_e(math.sqrt(2.0)))
    assert rare == pytest.approx(_e(2.0))
    assert exact == pytest.approx(2.0 / (1 - 0.3 + 0.3 * 2.0))
    assert common < rare


# ── S-05: tabulation regression CI uses t ──────────────────────────────────

def test_tabulation_regression_ci_matches_statsmodels():
    import statsmodels.api as sm
    from tests.tabulation import tab_regression_coefficients

    df = pd.DataFrame({"y": [1.0, 2.1, 2.9, 4.2, 5.1, 6.0], "x": [1, 2, 3, 4, 5, 6]})
    res = tab_regression_coefficients(df, "d", dependent="y", predictors=["x"])
    rows = [b for b in res["blocks"] if b.get("title") == "Regression Coefficients"][0]["data"]
    ref = sm.OLS(df["y"], sm.add_constant(df["x"])).fit().conf_int().to_numpy()
    x_row = [r for r in rows if r[0] == "x"][0]
    assert x_row[-2] == pytest.approx(ref[1][0], abs=1e-4)
    assert x_row[-1] == pytest.approx(ref[1][1], abs=1e-4)


# ── S-06: tabulation agreement indices and kappa CI ────────────────────────

def _agreement(cells):
    from tests.tabulation import tab_agreement

    r1, r2 = [], []
    for (i, j), count in cells.items():
        r1 += [i] * count
        r2 += [j] * count
    return tab_agreement(pd.DataFrame({"r1": r1, "r2": r2}), "d", rater1="r1", rater2="r2")


def test_tabulation_agreement_2x2_indices_and_kappa_ci():
    # a = 40, b = 20, c = 5, d = 35 (rater 1 rows, rater 2 columns)
    res = _agreement({("y", "y"): 40, ("y", "n"): 20, ("n", "y"): 5, ("n", "n"): 35})
    # Categories sort as n, y: the table is [[35, 5], [20, 40]], so with the
    # first category first, prevalence index = (35 - 40)/100 and bias = (5 - 20)/100.
    assert abs(_row(res, "Prevalence Index")[1]) == pytest.approx(0.05)
    assert abs(_row(res, "Bias Index")[1]) == pytest.approx(0.15)
    assert _row(res, "Cohen's Kappa")[1] == pytest.approx(0.5098039, abs=1e-6)
    # R: DescTools::CohenKappa(matrix(c(40,5,20,35),2), conf.level = 0.95)
    lo, hi = [float(v) for v in str(_row(res, "95% CI for κ")[1]).strip("[]").split(",")]
    assert lo == pytest.approx(0.3503981, abs=1e-4)
    assert hi == pytest.approx(0.6692098, abs=1e-4)


def test_tabulation_agreement_3x3_kappa_ci_matches_desctools():
    cells = {}
    m = [[20, 4, 1], [3, 15, 2], [2, 5, 18]]
    for i in range(3):
        for j in range(3):
            cells[(f"c{i}", f"c{j}")] = m[i][j]
    res = _agreement(cells)
    lo, hi = [float(v) for v in str(_row(res, "95% CI for κ")[1]).strip("[]").split(",")]
    # R: DescTools::CohenKappa(matrix(c(20,3,2,4,15,5,1,2,18),3), conf.level = 0.95)
    assert lo == pytest.approx(0.4866758, abs=1e-4)
    assert hi == pytest.approx(0.7854955, abs=1e-4)
    assert "2×2 only" in str(_row(res, "Prevalence Index")[1])

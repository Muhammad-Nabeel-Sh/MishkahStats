"""Epidemiology calculator: the numbers against hand formulas, and every
calculation shows its derivation."""

import math

import numpy as np
import pytest
from scipy import stats

import epidemiology as e


def _info(res):
    return " ".join(str(b.get("content", "")) for b in res["blocks"])


def _measures(res):
    t = next(b for b in res["blocks"] if b.get("type") == "table" and b["data"] and b["data"][0][0] == "Risk (exposed)")
    return {r[0]: r for r in t["data"]}


def test_two_by_two_matches_hand_formulas_and_uses_pearson_chi_square():
    a, b, c, d = 20, 80, 10, 90
    res = e.two_by_two_measures(a, b, c, d)
    m = _measures(res)
    assert float(m["Relative Risk (RR)"][1]) == pytest.approx((a / 100) / (c / 100), rel=1e-4)
    assert float(m["Odds Ratio (OR)"][1]) == pytest.approx(a * d / (b * c), rel=1e-4)
    pearson = stats.chi2_contingency(np.array([[a, b], [c, d]]), correction=False)[0]
    assert float(m["χ² (Pearson)"][1]) == pytest.approx(pearson, rel=1e-3)
    assert len(res["steps"]) >= 5


def test_prevalence_ratio_ci_uses_z_not_alpha():
    res = e.prevalence_ratio(30, 100, 15, 100)
    se = math.sqrt(1 / 30 - 1 / 100 + 1 / 15 - 1 / 100)
    lo, hi = 2.0 * math.exp(-1.96 * se), 2.0 * math.exp(1.96 * se)
    assert f"{lo:.4f}" in _info(res) and f"{hi:.4f}" in _info(res)


def test_directly_standardized_rate_and_fay_feuer_interval():
    O, N, P = [10, 25, 40], [20000, 15000, 10000], [10000, 8000, 6000]
    res = e.directly_standardized_rate(O, N, P)
    w = np.array(P) / sum(P)
    r = np.array(O) / np.array(N)
    dsr = float(w @ r)
    assert f"{dsr * 1e5:.2f}" in _info(res)
    v = float(((w / np.array(N)) ** 2 * np.array(O)).sum())
    lo = v / (2 * dsr) * stats.chi2.ppf(0.025, 2 * dsr ** 2 / v)
    assert f"{lo * 1e5:.2f}" in _info(res)
    assert len(res["steps"]) == 5
    # Reference rates without study populations are refused with an explanation.
    bad = e.directly_standardized_rate(O, None, P, standard_rates=[0.001, 0.002, 0.003])
    assert "study population" in _info(bad)


def test_smr_exact_interval():
    res = e.smr_sir(30, 20.5)
    lo = stats.chi2.ppf(0.025, 60) / 41
    assert f"{lo:.4f}" in str(res["steps"])


@pytest.mark.parametrize("fn,kw", [
    ("diagnostic_accuracy", dict(tp=80, fp=10, fn=20, tn=90, prevalence=0.1)),
    ("cumulative_incidence", dict(cases=12, population_at_risk=400, follow_up_time=2)),
    ("incidence_rate", dict(cases=15, person_time=3000, multiplier=1000)),
    ("rate_ratio", dict(cases_e=30, pt_e=1000, cases_u=15, pt_u=1200)),
    ("sample_size_cohort", dict(rr=2, risk_unexposed=0.1)),
    ("sample_size_case_control", dict(or_val=2, prob_exposed_control=0.2)),
    ("sample_size_prevalence", dict(prevalence=0.2, margin=0.05)),
    ("e_value", dict(estimate=0.6)),
    ("attributable_fractions", dict(a=30, b=70, c=15, d=85)),
])
def test_every_calculation_shows_its_steps(fn, kw):
    res = getattr(e, fn)(**kw)
    assert res.get("steps"), fn


def test_sample_size_prevalence_formula():
    res = e.sample_size_prevalence(0.2, 0.05)
    n = 1.959963984540054 ** 2 * 0.2 * 0.8 / 0.05 ** 2
    assert str(math.ceil(n)) in _info(res) + str(res["steps"])


def _breslow_day(tables, or_mh):
    from scipy.optimize import brentq

    stat = 0.0
    for a, b, c, d in tables:
        n1, m1, n = a + b, a + c, a + b + c + d
        lo, hi = max(0, m1 - (n - n1)), min(n1, m1)

        def f(x):
            return x * (n - n1 - m1 + x) - or_mh * (n1 - x) * (m1 - x)

        at = brentq(f, lo + 1e-9, hi - 1e-9)
        var = 1 / (1 / at + 1 / (n1 - at) + 1 / (m1 - at) + 1 / (n - n1 - m1 + at))
        stat += (a - at) ** 2 / var
    return stat


def test_stratified_breslow_day_tests_homogeneity_not_association():
    tables = [(30, 20, 10, 40), (10, 40, 12, 38)]  # OR 6.0 and 0.79: clearly heterogeneous
    res = e.stratified_analysis([dict(a=a, b=b, c=c, d=d) for a, b, c, d in tables])
    summ = {r[0]: r[1] for b in res["blocks"] if b.get("title") == "Summary" for r in b["data"]}
    mh = sum(a * d / (a + b + c + d) for a, b, c, d in tables) / sum(b * c / (a + b + c + d) for a, b, c, d in tables)
    assert float(summ["MH Pooled OR (adjusted)"]) == pytest.approx(mh, rel=1e-3)
    assert float(summ["Breslow-Day χ²"]) == pytest.approx(_breslow_day(tables, mh), rel=1e-3)
    assert "differ" in summ["Homogeneity"]
    assert len(res["steps"]) == 6

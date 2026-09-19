"""Summary-input runs execute the ordinary engine test functions on a synthesized
dataset whose sample moments match the requested summary statistics exactly."""

import numpy as np
import pytest

from summary_input import _moments, build, SUPPORTED, compute_summary

CASES = {
    "one_sample_ttest": {"xbar": 10, "s": 2, "n": 25, "mu0": 9},
    "one_sample_z_test": {"xbar": 10, "s": 2, "n": 25, "mu0": 9, "sigma": 2},
    "independent_ttest": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8},
    "welch_ttest": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8},
    "paired_ttest": {"mean_diff": 1, "sd_diff": 2, "n": 25},
    "f_test_variances": {"n1": 20, "s1": 1.5, "n2": 22, "s2": 1.8},
    "tost_equivalence": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8, "delta": 1.0},
    "non_inferiority": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8, "margin": 1.0},
    "one_way_anova": {"groups": "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2"},
    "welch_anova": {"groups": "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2"},
    "pearson_correlation": {"r": 0.5, "n": 40},
    "one_sample_proportion": {"n": 40, "k": 12, "p0": 0.5},
    "binomial_test": {"n": 40, "k": 12, "p0": 0.5},
    "two_sample_proportion": {"n1": 40, "k1": 12, "n2": 40, "k2": 20},
    "chi_square_gof": {"counts": "10, 12, 8"},
    "multinomial_test": {"counts": "10, 12, 8"},
    "sign_test_one_sample": {"n_pos": 20, "n_neg": 12},
    "sign_test_paired": {"n_pos": 20, "n_neg": 12},
    "chi2_variance": {"n": 25, "s": 2, "sigma0": 1},
    "chi_square_2x2": {"table": "20, 10; 15, 25"},
    "chi_square_independence": {"table": "20, 10; 15, 25"},
    "fisher_exact_test": {"table": "20, 10; 15, 25"},
    "barnard_exact_test": {"table": "20, 10; 15, 25"},
    "boschloo_exact_test": {"table": "20, 10; 15, 25"},
    "likelihood_ratio": {"table": "20, 10; 15, 25"},
    "mcnemar_test": {"table": "20, 10; 15, 25"},
    "cohens_kappa": {"table": "20, 10; 15, 25"},
    "weighted_kappa": {"table": "20, 10; 15, 25"},
    "gwets_ac1": {"table": "20, 10; 15, 25"},
    "sensitivity_specificity": {"table": "20, 10; 15, 25"},
    "tab_crosstab_2x2": {"table": "20, 10; 15, 25"},
    "tab_crosstab_rxc": {"table": "20, 10; 15, 25"},
    "tab_odds_ratio": {"table": "20, 10; 15, 25"},
    "tab_agreement": {"table": "20, 10; 15, 25"},
    "bartlett_test": {"groups": "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2"},
    "cochran_c": {"groups": "20, 5, 1; 20, 6, 1.8; 20, 5.5, 1.2"},
    "point_biserial": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8},
    "bland_altman": {"mean_diff": 1, "sd_diff": 2, "n": 25},
    "g_test_gof": {"counts": "10, 12, 8"},
    "stuart_maxwell": {"table": "20, 5, 3; 6, 18, 4; 2, 7, 21"},
    "tab_diagnostic_accuracy": {"table": "20, 10; 15, 25"},
    "cmh_test": {"strata": "20, 10; 15, 25 | 18, 12; 10, 20"},
    "cochrans_q": {"matrix": "0, 1, 0; 1, 1, 1; 0, 0, 1; 1, 1, 0; 1, 0, 1"},
    "poisson_gof": {"counts": "12, 20, 15, 8, 3"},
    "tab_anova": {"groups": "20, 5, 1; 22, 6, 1.8; 21, 5.5, 1.2"},
    "tab_effect_sizes": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8},
    "simple_linear_regression": {"mx": 10, "sx": 2, "my": 5, "sy": 1.5, "r": 0.6, "n": 40},
    "two_way_anova": {"cells": "a1, b1, 15, 10, 1.0; a1, b2, 15, 12, 1.2; a2, b1, 15, 11, 1.1; a2, b2, 15, 15, 1.3"},
}


def test_supported_set():
    assert SUPPORTED == set(CASES)


def test_list_tests_exposes_summary_capability():
    from analyzer import list_tests

    flagged = {t["id"] for t in list_tests() if t.get("summary")}
    assert flagged == SUPPORTED


@pytest.mark.parametrize("mean,sd,n", [(10, 2, 25), (0, 1, 2), (3.5, 0.7, 7), (-2, 3, 40)])
def test_synthesized_moments_are_exact(mean, sd, n):
    x = _moments(mean, sd, n)
    assert x.size == n
    assert np.isclose(x.mean(), mean)
    assert np.isclose(np.std(x, ddof=1), sd)


@pytest.mark.parametrize("test_id", sorted(CASES))
def test_compute_summary_returns_a_step_carrying_result(test_id):
    r = compute_summary(test_id, CASES[test_id])
    assert r["dataset_id"] is None
    assert r["blocks"]
    assert r["steps"]
    for i, s in enumerate(r["steps"], start=1):
        assert s["num"] == i
        assert s["title"]


def test_one_sample_t_statistic_matches_closed_form():
    xbar, s, n, mu0 = 10, 2, 25, 9
    r = compute_summary("one_sample_ttest", {"xbar": xbar, "s": s, "n": n, "mu0": mu0})
    rows = next(b["data"] for b in r["blocks"] if b.get("title") == "One-Sample t-Test")
    t_val = float(next(v for k, v in rows if k == "t"))
    assert np.isclose(t_val, (xbar - mu0) / (s / np.sqrt(n)), atol=1e-4)


def test_pearson_synthesis_reproduces_requested_r():
    df, _ = build("pearson_correlation", {"r": 0.5, "n": 40})
    assert np.isclose(np.corrcoef(df["x"], df["y"])[0, 1], 0.5)


def test_slr_synthesis_reproduces_requested_slope():
    mx, sx, my, sy, r, n = 10.0, 2.0, 5.0, 1.5, 0.6, 40
    df, _ = build("simple_linear_regression", {"mx": mx, "sx": sx, "my": my, "sy": sy, "r": r, "n": n})
    slope = np.polyfit(df["x"], df["y"], 1)[0]
    assert np.isclose(slope, r * sy / sx)
    assert np.isclose(df["x"].mean(), mx)
    assert np.isclose(df["x"].std(ddof=1), sx)
    assert np.isclose(df["y"].std(ddof=1), sy)

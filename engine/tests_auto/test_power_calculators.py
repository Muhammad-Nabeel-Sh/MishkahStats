"""Phase 0–2 regression tests for the Power & Sample Size calculators.

The tests encode reference values from WebPower/TOSTER/exact2x2 and explicit
round-trip/consistency requirements. They are intentionally independent of the
Selenium/frontend layer: the calculator contract is exercised through
``calculators.power.power_calculate``.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import math

import numpy as np
import pytest
from scipy.stats import norm

from calculators import power_core as core
from calculators.power import (
    SPEC,
    _MODE_SUPPORT,
    _DEFAULT_MODES,
    _compute_ncp,
    _compute_power_for_n,
    _logistic_n_for_power,
    _solve_sensitivity_n,
    _solve_tost_n,
    _TYPES,
    power_calculate,
)


COMMON = {p["name"]: p.get("default") for p in SPEC["common"] if "default" in p}


def params_for(tid: str, mode: str = "A Priori", **overrides):
    p = dict(COMMON)
    for pd in _TYPES[tid]["params"]:
        if "default" in pd:
            p[pd["name"]] = pd["default"]
    p["type"] = tid
    p["mode"] = mode
    p.setdefault("alpha", 0.05)
    p.setdefault("power", 0.8)
    p.setdefault("alternative", "two-sided")
    p.setdefault("n_total", 50)
    p.update(overrides)
    return p


def summary(res) -> dict:
    for b in res.get("blocks", []):
        if b.get("type") == "table" and b.get("title") == "Summary":
            return {str(row[0]): row[1] for row in b.get("data", [])}
    return {}


def n_value(res):
    d = summary(res)
    for key in ("N", "n", "Pairs (n)", "Pairs (N)", "Per group (n)",
                "Per cell (n)", "n per group", "Per group", "Sample size per group"):
        if key in d:
            try:
                return float(d[key])
            except (TypeError, ValueError):
                return None
    return None


def power_value(res):
    d = summary(res)
    for key in ("Power", "Power (1−β)"):
        if key in d:
            try:
                return float(d[key])
            except (TypeError, ValueError):
                return None
    return None


def warnings_text(res) -> str:
    return "\n".join(
        str(b.get("content", ""))
        for b in res.get("blocks", [])
        if b.get("type") in ("warning", "error")
    )


# ── spec / mode support ───────────────────────────────────────────────────

def test_spec_has_all_calculators_and_modes():
    assert len(_TYPES) == 46
    assert len(SPEC["types"]) == 46
    for tid, tdef in SPEC["types"].items():
        assert tdef["modes"]
        assert "A Priori" in tdef["modes"]
        for mode in tdef["modes"]:
            assert mode in tdef["solve_for"]


def test_compromise_is_available_except_for_non_power_tools():
    assert "Compromise" in _DEFAULT_MODES
    for tid, tdef in SPEC["types"].items():
        # Assurance averages power over a prior: there is no single β to trade against α.
        if tid in ("precision", "pilot", "simulation", "assurance", "survey"):
            assert "Compromise" not in tdef["modes"], tid
        else:
            assert "Compromise" in tdef["modes"], tid


def test_every_type_has_a_sample_size_input_unless_it_is_a_precision_or_simulation_tool():
    for tid, tdef in _TYPES.items():
        names = {p["name"] for p in tdef["params"]}
        if tid in ("simulation", "pilot", "survey"):  # survey is A Priori only
            continue
        assert "n_total" in names, tid


def test_unsupported_modes_are_rejected_with_a_clear_message():
    res = power_calculate(params_for("precision", "Criterion"))
    text = "\n".join(str(b.get("content", "")) for b in res.get("blocks", []))
    assert "not available" in text
    assert "A Priori, Post Hoc, Sensitivity" in text


def test_every_calculator_exposes_structured_meta():
    for tid in _TYPES:
        kwargs = {"n_sim": 100, "n_per": 20} if tid == "simulation" else {}
        res = power_calculate(params_for(tid, "A Priori", **kwargs))
        assert "meta" in res, tid
        assert res["meta"]["test_id"] == tid
        if tid not in ("precision", "pilot", "simulation", "survey"):
            assert res["meta"]["effect"] is not None, tid
            assert res["meta"]["sample"]["n_total"] is not None, tid


def test_every_supported_mode_runs_without_a_computation_failure():
    for tid in _TYPES:
        modes = _MODE_SUPPORT.get(tid, _DEFAULT_MODES)
        for mode in modes:
            kwargs = {}
            if tid == "simulation":
                kwargs = {"n_sim": 100, "n_per": 20}
            res = power_calculate(params_for(tid, mode, **kwargs))
            text = warnings_text(res)
            assert "Computation failed" not in text, (tid, mode, text)
            assert "Traceback" not in text, (tid, mode, text)


# ── golden A Priori values ────────────────────────────────────────────────

def test_reference_apriori_values():
    # Values are total N unless the table explicitly labels per-group output.
    cases = {
        "one_mean": 34,
        "paired": 34,
        "two_means": 128,
        "one_prop": 85,          # WebPower wp.prop(type="1p") = 84.54
        "two_prop": 340,
        "anova": 159,            # WebPower wp.anova = 157.19; balanced 53*3
        "correlation": 85,
        "regression": 103,       # WebPower wp.regression(f2=.1/.9,p1=3) = 102.12
        "chisq": 108,
        "mannwhitney": 136,      # 68/group
        "logrank": 382,
        "cox": 120,
        "equiv": 140,
        "twoway_anova": 162,     # main effect A, balanced 27/cell
        "roc_auc": 38,
        "kappa": 6,
        "cluster_rct": 280,
        "precision": 18,
        "wilcoxon_sr": 61,
        "kruskal": 165,
        "mcnemar": 157,
        "fisher": 224,
        "manova": 393,
        "binomial": 74,          # exact enumeration, not 3
        "non_inferiority": 100,
        "mixed_anova": 156,
        "polynomial_regression": 128,
        "parametric_survival": 494,
        "permutation_test": 126,
        "friedman": 81,
    }
    for tid, expected in cases.items():
        res = power_calculate(params_for(tid))
        got = n_value(res)
        assert got is not None, tid
        assert abs(got - expected) <= 2, (tid, got, expected)


def test_one_proportion_uses_the_one_sample_kernel():
    res = power_calculate(params_for("one_prop"))
    assert n_value(res) == 85
    ph = power_calculate(params_for("one_prop", "Post Hoc", n_total=85))
    assert power_value(ph) == pytest.approx(0.80, abs=0.02)


def test_two_sample_post_hoc_splits_total_n():
    ph = power_calculate(params_for("two_means", "Post Hoc", n_total=128))
    d = summary(ph)
    assert d["n\u2081"] == "64"
    assert d["n\u2082"] == "64"
    assert power_value(ph) == pytest.approx(0.80, abs=0.02)
    ph2 = power_calculate(params_for("two_prop", "Post Hoc", n_total=340))
    assert power_value(ph2) == pytest.approx(0.80, abs=0.02)


def test_one_proportion_exact_option_uses_binomial_enumeration():
    res = power_calculate(params_for("one_prop", method="Exact binomial"))
    assert n_value(res) == 74
    ph = power_calculate(params_for("one_prop", "Post Hoc", n_total=74,
                                    method="Exact binomial"))
    assert 0.78 <= power_value(ph) <= 0.86


def test_two_proportion_exact_option_uses_fisher_enumeration():
    res = power_calculate(params_for(
        "two_prop", method="Exact (Fisher)", prop1=0.5, prop2=0.3))
    assert n_value(res) == 204
    ph = power_calculate(params_for(
        "two_prop", "Post Hoc", n_total=204, method="Exact (Fisher)",
        prop1=0.5, prop2=0.3))
    assert power_value(ph) == pytest.approx(0.8061, abs=0.01)


def test_binomial_exact_power_is_not_inverted():
    res = power_calculate(params_for("binomial"))
    assert n_value(res) == 74
    ph = power_calculate(params_for("binomial", "Post Hoc", n_total=74))
    assert 0.78 <= power_value(ph) <= 0.86


def test_regression_uses_f2_everywhere():
    res = power_calculate(params_for("regression"))
    assert n_value(res) == 103
    ph = power_calculate(params_for("regression", "Post Hoc", n_total=103))
    assert power_value(ph) == pytest.approx(0.80, abs=0.02)
    curve = _compute_power_for_n("regression", params_for("regression"), 103, 0.05)
    assert curve == pytest.approx(0.80, abs=0.02)


def test_survival_and_mann_whitney_round_trip():
    lr = power_calculate(params_for("logrank"))
    assert n_value(lr) == 382
    assert 190 <= float(summary(lr)["Events"]) <= 192
    mw = power_calculate(params_for("mannwhitney"))
    assert n_value(mw) == 136
    assert _compute_power_for_n("mannwhitney", params_for("mannwhitney"), 136, 0.05) == pytest.approx(0.80, abs=0.03)
    # The sensitivity table must agree with the A Priori result.
    assert _solve_sensitivity_n("mannwhitney", params_for("mannwhitney"), 0.05, 0.8, "two-sided") == 136


# ── curves / sensitivity / auxiliary consistency ──────────────────────────

def test_power_curves_are_not_flat_zero():
    for tid, n in (("one_mean", 34), ("paired", 34), ("friedman", 243)):
        p = params_for(tid)
        if tid == "friedman":
            p["n_total"] = n
        v = _compute_power_for_n(tid, p, n, 0.05)
        assert v is not None
        assert v > 0.1, (tid, v)


def test_apriori_to_posthoc_roundtrip_for_all_power_calculators():
    for tid in _TYPES:
        if tid in ("precision", "pilot", "simulation", "assurance", "survey"):  # assurance: test_power_extra; survey: test_survey_sample_size
            continue
        ap = power_calculate(params_for(tid, "A Priori"))
        n = n_value(ap)
        assert n is not None, tid
        ph = power_calculate(params_for(tid, "Post Hoc", n_total=n))
        pwr = power_value(ph)
        assert pwr is not None, tid
        assert 0.78 <= pwr <= 0.95, (tid, n, pwr)


def test_curve_matches_apriori_at_reported_n():
    cases = {
        "one_mean": 34,
        "paired": 34,
        "two_means": 128,
        "one_prop": 85,
        "two_prop": 340,
        "anova": 159,
        "regression": 103,
        "binomial": 74,
        "mannwhitney": 136,
        "logrank": 382,
        "cox": 120,
        "non_inferiority": 100,
        "mixed_anova": 156,
        "polynomial_regression": 128,
        "parametric_survival": 494,
        "permutation_test": 126,
        "twoway_anova": 162,
        "kruskal": 165,
    }
    for tid, n in cases.items():
        p = params_for(tid)
        v = _compute_power_for_n(tid, p, n, 0.05)
        assert v == pytest.approx(0.80, abs=0.06), (tid, v)


def test_precision_curve_is_not_rendered_as_a_power_curve():
    res = power_calculate(params_for("precision"))
    titles = [b.get("title") for b in res.get("blocks", []) if b.get("type") == "figure"]
    assert "Power Curve" not in titles
    assert "CI Half-Width Curve" in titles
    assert "Distribution Plot (Null & Alternative)" not in titles


def test_precision_supports_design_effect_and_finite_population():
    res = power_calculate(params_for(
        "precision", design_effect=2.0, population_size=500))
    expected = core.precision_n_mean(1.0, 0.5, 95.0, 2.0, 500)
    assert n_value(res) == expected
    assert summary(res)["DEFF"] == "2.0"
    assert summary(res)["Population N"] == "500"


def test_distribution_plot_is_omitted_when_no_sampling_distribution_exists():
    assert _compute_ncp("anova", params_for("anova"), 159, "two-sided") is None
    res = power_calculate(params_for("precision"))
    titles = [b.get("title") for b in res.get("blocks", []) if b.get("type") == "figure"]
    assert "Distribution Plot (Null & Alternative)" not in titles
    assert "Distribution Plot (TOST, Two One-Sided Tests)" not in titles


def test_tost_distribution_plot_has_two_one_sided_panels():
    res = power_calculate(params_for("equiv"))
    fig = next(b for b in res["blocks"]
               if b.get("type") == "figure"
               and b.get("title") == "Distribution Plot (TOST, Two One-Sided Tests)")
    layout = fig["plotly"]["layout"]
    assert "xaxis2" in layout
    assert len(fig["plotly"]["data"]) >= 4
    assert "TOST" in layout["title"]["text"]


def test_interpretation_uses_achieved_power_for_post_hoc():
    res = power_calculate(params_for("mixed_anova", "Post Hoc", n_total=50))
    assert power_value(res) < 0.5
    interp = "\n".join(
        str(b.get("content", "")) for b in res.get("blocks", [])
        if b.get("type") == "text" and "Interpretation Guide" in str(b.get("content", ""))
    )
    assert "underpowered" in interp.lower() or "power is low" in interp.lower()
    assert "adequate" not in interp.lower()


def test_precision_interpretation_does_not_claim_power():
    res = power_calculate(params_for("precision", "Post Hoc", n_total=40))
    interp = "\n".join(
        str(b.get("content", "")) for b in res.get("blocks", [])
        if b.get("type") == "text" and "Interpretation Guide" in str(b.get("content", ""))
    )
    assert "half-width" in interp.lower()
    assert "power is adequate" not in interp.lower()


# ── specific Phase 0 fixes ────────────────────────────────────────────────

def test_tost_sensitivity_and_criterion_no_longer_crash():
    p = params_for("equiv", "Sensitivity", n_total=200, margin=0.2,
                   expected_diff=0.05, sd=1.0)
    res = power_calculate(p)
    assert "Computation failed" not in warnings_text(res)
    d = summary(res)
    assert d.get("Margin (min)") not in (None, "\u2014")

    c = params_for("equiv", "Criterion", n_total=200, margin=0.2,
                   expected_diff=0.05, sd=1.0)
    res = power_calculate(c)
    d = summary(res)
    assert "Computation failed" not in warnings_text(res)
    alpha = float(d["\u03b1 (required)"])
    assert alpha != pytest.approx(0.05, abs=1e-6)


def test_non_inferiority_reports_the_solved_sample_size_and_power():
    ap = power_calculate(params_for("non_inferiority"))
    d = summary(ap)
    assert d["N"] == "100"
    assert d["Per group"] == "50"
    assert d["Power"] == "0.8"
    ph = power_calculate(params_for("non_inferiority", "Post Hoc", n_total=50))
    assert power_value(ph) == pytest.approx(0.55, abs=0.03)


def test_mixed_and_polynomial_report_the_solved_n():
    mixed = power_calculate(params_for("mixed_anova"))
    assert n_value(mixed) == 156
    assert power_value(mixed) == pytest.approx(0.80, abs=0.02)
    poly = power_calculate(params_for("polynomial_regression"))
    assert n_value(poly) == 128
    assert power_value(poly) == pytest.approx(0.80, abs=0.02)


def test_parametric_and_permutation_side_sections_use_the_solved_n():
    param = power_calculate(params_for("parametric_survival"))
    assert n_value(param) == 494
    interp = "\n".join(
        str(b.get("content", "")) for b in param.get("blocks", [])
        if b.get("type") == "text" and "Interpretation Guide" in str(b.get("content", ""))
    )
    assert "494" in interp

    perm = power_calculate(params_for("permutation_test"))
    assert n_value(perm) == 126
    assert _compute_power_for_n("permutation_test", params_for("permutation_test"), 126, 0.05) == pytest.approx(0.80, abs=0.03)


def test_fisher_exact_option_matches_exact2x2():
    assert core.fisher_exact_power(0.5, 0.3, 102, 102, 0.05) == pytest.approx(0.8061, abs=0.01)
    assert core.fisher_exact_n_for_power(0.5, 0.3, 0.05, 0.8) == 102
    ph = power_calculate(params_for("fisher", "Post Hoc", n_total=204,
                                    method="Exact (two-sided)"))
    assert power_value(ph) == pytest.approx(0.806, abs=0.01)


def test_fisher_exact_sensitivity_uses_exact_power_at_reported_n():
    res = power_calculate(params_for("fisher", method="Exact (two-sided)"))
    sens = next(b for b in res["blocks"]
                if b.get("type") == "table"
                and b.get("title") == "Sensitivity Analysis (Exact Fisher)")
    assert sens["columns"][2]["name"] == "Exact Power at N"
    current = next(row for row in sens["data"] if "(current)" in row[0])
    assert float(current[2]) == pytest.approx(0.8061, abs=0.002)
    assert "prohibitively expensive" in sens.get("footnote", "").lower()


def test_fisher_exact_mde_uses_exact_power_bisection():
    res = power_calculate(params_for("fisher", method="Exact (two-sided)"))
    text = _mde_text(res)
    value = float(text.split(":**")[1].split("(")[0].strip())
    assert value == pytest.approx(0.1985, abs=0.001)
    assert "risk difference" in text


def test_fisher_exact_sensitivity_mode_uses_bisection():
    res = power_calculate(params_for(
        "fisher", "Sensitivity", n_total=204, method="Exact (two-sided)"))
    p2 = float(summary(res)["p\u2082 (min detectable)"])
    assert p2 == pytest.approx(0.3015, abs=0.001)
    assert "Computation failed" not in warnings_text(res)


def test_kappa_default_is_no_longer_degenerate():
    res = power_calculate(params_for("kappa"))
    assert n_value(res) == 6
    ph = power_calculate(params_for("kappa", "Post Hoc", n_total=6))
    assert power_value(ph) > 0.7


# ── Phase 1 shared kernels / structured results ───────────────────────────

def test_core_kernels_match_reference_values():
    assert core.t_n_for_power(0.5, 0.05, 0.8) == pytest.approx(33.3671, abs=0.01)
    assert core.t_n_for_power(0.5, 0.05, 0.8, two_sample=True) == pytest.approx(63.7656, abs=0.01)
    assert core.prop_one_n(0.5, 0.65, 0.05, 0.8) == 85
    assert core.anova_n_for_power(0.25, 3, 0.05, 0.8) == pytest.approx(157.1898, abs=0.01)
    assert core.regression_n_for_power(0.1, 3, 0.05, 0.8) == pytest.approx(102.1161, abs=0.01)
    assert core.correlation_n_for_power(0.3, 0.05, 0.8) == pytest.approx(84.9278, abs=0.01)
    assert core.logrank_events_for_power(0.405465, 0.05, 0.8, 1) == pytest.approx(190.968, abs=0.01)
    assert core.cox_events_for_power(0.405465, 1.0, 0.2, 0.05, 0.8) == pytest.approx(59.6775, abs=0.01)
    assert core.tost_power("Mean", 0.0, 0.5, 0.0, 0.0, 1.0, 68, 68, 0.05) == pytest.approx(0.7908, abs=0.001)
    assert core.tost_n_for_power("Mean", 0.0, 0.5, 0.0, 0.0, 1.0, 0.05, 0.8) == pytest.approx(69.1978, abs=0.01)
    assert core.roc_n_for_power(0.75, 0.5, 1.0, 0.05, 0.8) == pytest.approx(37.9531, abs=0.01)


def test_core_sample_and_result_model_are_stable():
    s = core.Sample(n_total=128, n_per_group=(64, 64))
    assert s.as_dict()["n_per_group"] == [64, 64]
    r = core.PowerResult(
        test_id="two_means", mode="A Priori", solved_for="n_total",
        sample=s, effect=0.5, effect_scale="d", alpha=0.05,
        target_power=0.8, achieved_power=0.8015)
    d = r.as_dict()
    assert d["sample"]["n_total"] == 128
    assert d["status"] == "ok"
    json.dumps(d)  # must be JSON-serialisable


def test_reference_fixture_values():
    fixture = Path(__file__).with_name("power_reference_values.json")
    data = json.loads(fixture.read_text(encoding="utf-8"))
    for case in data["cases"]:
        res = power_calculate(params_for(case["id"], case["mode"], **case["params"]))
        got = n_value(res)
        assert got is not None, case["id"]
        tolerance = case.get("tolerance", 3)
        assert abs(got - case["n_total"]) <= tolerance, (
            case["id"], got, case["n_total"], case["source"])
        assert case.get("reference") is not None, case["id"]


def test_primary_meta_matches_the_summary_for_core_calculators():
    cases = {
        "one_mean": {"effect_size": 0.5},
        "paired": {"effect_size": 0.5},
        "two_means": {"effect_size": 0.5},
        "one_prop": {"prop_null": 0.5, "prop_alt": 0.65},
        "two_prop": {"prop1": 0.5, "prop2": 0.65},
        "anova": {"effect_size": 0.25, "k_groups": 3},
        "correlation": {"effect_size": 0.3},
        "regression": {"effect_size": 0.1, "k_predictors": 3},
        "logrank": {"hr": 1.5, "event_fraction": 0.5, "ratio": 1},
        "cox": {"hr": 1.5, "k": 3, "sd_x": 1, "r2_x": 0.2, "event_rate": 0.5},
    }
    for tid, extra in cases.items():
        res = power_calculate(params_for(tid, **extra))
        meta = res.get("meta")
        assert meta and meta["test_id"] == tid
        assert meta["sample"]["n_total"] == n_value(res)
        assert meta["achieved_power"] == pytest.approx(power_value(res), abs=0.02)
        assert meta["effect"] is not None


def test_core_curve_and_sensitivity_use_the_same_kernel():
    cases = {
        "one_mean": ({"effect_size": 0.5}, 34),
        "paired": ({"effect_size": 0.5}, 34),
        "two_means": ({"effect_size": 0.5}, 128),
        "one_prop": ({"prop_null": 0.5, "prop_alt": 0.65}, 85),
        "two_prop": ({"prop1": 0.5, "prop2": 0.65}, 340),
        "anova": ({"effect_size": 0.25, "k_groups": 3}, 159),
        "correlation": ({"effect_size": 0.3}, 85),
        "regression": ({"effect_size": 0.1, "k_predictors": 3}, 103),
        "logrank": ({"hr": 1.5, "event_fraction": 0.5, "ratio": 1}, 382),
        "cox": ({"hr": 1.5, "k": 3, "sd_x": 1, "r2_x": 0.2, "event_rate": 0.5}, 120),
    }
    for tid, (extra, n) in cases.items():
        p = params_for(tid, **extra)
        curve = _compute_power_for_n(tid, p, n, 0.05)
        assert curve == pytest.approx(0.80, abs=0.03), (tid, curve)
        sens_n = _solve_sensitivity_n(tid, p, 0.05, 0.8, "two-sided")
        assert sens_n is not None
        assert abs(sens_n - n) <= 2, (tid, sens_n, n)


def test_core_kernels_are_monotone_in_n_and_effect():
    for d in (0.2, 0.5, 0.8):
        assert core.t_power(d, 100, 0.05) < core.t_power(d, 200, 0.05)
    for n in (50, 100, 200):
        assert core.anova_power(0.2, n, 3) < core.anova_power(0.3, n, 3)
    assert core.regression_power(0.05, 200, 3) < core.regression_power(0.15, 200, 3)
    assert core.prop_one_power(0.5, 0.6, 100) < core.prop_one_power(0.5, 0.7, 100)


# ── Phase 2 auxiliary engine ──────────────────────────────────────────────

def _mde_text(res):
    return "\n".join(
        str(b.get("content", "")) for b in res.get("blocks", [])
        if b.get("type") == "info" and "Minimum detectable" in str(b.get("content", ""))
    )


def test_mde_is_the_exact_inverse_on_the_correct_scale():
    cases = {
        "one_mean": ("Cohen", 0.45, 0.55),
        "two_means": ("Cohen", 0.45, 0.55),
        "paired": ("Cohen", 0.45, 0.55),
        "one_prop": ("risk difference", 0.12, 0.18),
        "two_prop": ("risk difference", 0.12, 0.18),
        "anova": ("Cohen", 0.20, 0.30),
        "correlation": ("Pearson r", 0.25, 0.35),
        "regression": ("R²", 0.07, 0.13),
        "mannwhitney": ("Pr(X>Y)", 0.60, 0.70),
        "logrank": ("hazard ratio", 1.35, 1.65),
        "cox": ("hazard ratio", 1.35, 1.65),
        "roc_auc": ("AUC", 0.70, 0.80),
        "kappa": ("κ", 0.60, 0.75),
        "mcnemar": ("discordance", 0.08, 0.12),
        "binomial": ("risk difference", 0.13, 0.19),
        "non_inferiority": ("margin", 0.45, 0.55),
    }
    for tid, (label, lo, hi) in cases.items():
        res = power_calculate(params_for(tid))
        text = _mde_text(res)
        assert label in text, (tid, text)
        value = float(text.split(":**")[1].split("(")[0].strip())
        assert lo <= value <= hi, (tid, value, text)


def test_mde_omitted_for_non_power_calculators():
    for tid in ("precision", "pilot", "simulation", "survey"):
        kwargs = {"n_sim": 100, "n_per": 20} if tid == "simulation" else {}
        res = power_calculate(params_for(tid, **kwargs))
        assert "Minimum detectable" not in _mde_text(res), tid


def test_sensitivity_and_curve_cover_all_applicable_calculators():
    skip = {"precision", "pilot", "simulation", "survey"}
    for tid in _TYPES:
        if tid in skip:
            continue
        res = power_calculate(params_for(tid))
        n = n_value(res)
        assert n is not None, tid
        curve = _compute_power_for_n(tid, params_for(tid), n, 0.05)
        assert curve is not None and curve > 0, (tid, curve)
        sens = _solve_sensitivity_n(tid, params_for(tid), 0.05, 0.8, "two-sided")
        assert sens is not None, tid


def test_sensitivity_current_row_matches_apriori_n():
    cases = {
        "anova": {"effect_size": 0.25, "k_groups": 3},
        "regression": {"effect_size": 0.1, "k_predictors": 3},
        "mannwhitney": {"effect_size": 0.65, "are": 0.86},
        "logrank": {"hr": 1.5, "event_fraction": 0.5, "ratio": 1},
        "non_inferiority": {"effect_size": 0.5, "sd": 1},
        "mixed_anova": {"effect_size": 0.25, "n_groups": 2, "n_time": 3},
        "polynomial_regression": {"effect_size": 0.25, "degree": 2},
        "parametric_survival": {"hazard_ratio": 0.7, "event_rate": 0.5},
        "permutation_test": {"effect_size": 0.5},
    }
    for tid, extra in cases.items():
        res = power_calculate(params_for(tid, **extra))
        n = n_value(res)
        sens_n = _solve_sensitivity_n(tid, params_for(tid, **extra), 0.05, 0.8, "two-sided")
        assert sens_n is not None
        assert abs(sens_n - n) <= 2, (tid, sens_n, n)


def test_dropout_rounds_to_design_multiples():
    for tid, extra, step in (
        ("anova", {"effect_size": 0.25, "k_groups": 3}, 3),
        ("twoway_anova", {"f_a": 0.25, "f_b": 0.25, "f_ab": 0.1,
                          "rows": 3, "cols": 2, "focus": "A"}, 6),
        ("cluster_rct", {"effect_size": 0.5, "icc": 0.05, "cluster_size": 20}, 40),
    ):
        res = power_calculate(params_for(tid, dropout_rate=0.2, **extra))
        d = summary(res)
        adjusted = int(d["Adjusted N"])
        assert adjusted % step == 0, (tid, adjusted, step)
    cluster = power_calculate(params_for("cluster_rct", dropout_rate=0.2))
    assert summary(cluster)["Clusters"] == "9+9"


def test_compromise_solves_alpha_from_the_power_kernel():
    res = power_calculate(params_for(
        "one_mean", "Compromise", n_total=34, cost_ratio=1.0))
    d = summary(res)
    alpha = float(d["\u03b1"])
    achieved = float(d["Power"])
    assert 0 < alpha < 0.5
    assert (1 - achieved) / alpha == pytest.approx(1.0, rel=0.05)
    assert res["meta"]["mode"] == "Compromise"
    assert res["meta"]["solved_for"] == "alpha"


def test_sidak_and_multiple_testing_labels():
    res = power_calculate(params_for("one_mean", num_tests=4, mc_method="Sidak"))
    expected = 1 - (1 - 0.05) ** (1 / 4)
    assert float(summary(res)["\u03b1"]) == pytest.approx(expected, abs=1e-5)
    holm = power_calculate(params_for("one_mean", num_tests=4, mc_method="Holm-Bonferroni"))
    text = "\n".join(str(b.get("content", "")) for b in holm.get("blocks", []))
    assert "worst-case" in text.lower()


def test_exact_fisher_auxiliary_sections_use_exact_enumeration():
    res = power_calculate(params_for("fisher", method="Exact (two-sided)"))
    titles = [b.get("title") for b in res["blocks"] if b.get("type") == "figure"]
    assert "Power Curve" in titles
    assert "What-If Scenario Explorer" in titles
    curve = next(b for b in res["blocks"]
                 if b.get("type") == "figure" and b.get("title") == "Power Curve")
    assert "Exact enumeration" in curve["plotly"]["layout"]["title"]["text"]


def test_sensitivity_hides_the_test_specific_solved_parameter():
    cases = {
        "one_mean": "effect_size",
        "one_prop": "prop_alt",
        "two_prop": "prop2",
        "logrank": "hr",
        "cox": "hr",
        "equiv": "margin",
        "roc_auc": "auc",
        "kappa": "kappa",
        "friedman": "w",
        "fisher": "p2",
        "manova": "f2",
        "binomial": "p1",
        "parametric_survival": "hazard_ratio",
        "precision": "half_width",
    }
    for tid, solved in cases.items():
        assert SPEC["types"][tid]["solve_for"]["Sensitivity"] == solved, tid


def test_validation_status_is_explicit_per_calculator():
    assert SPEC["types"]["one_mean"]["validation"] == "validated"
    assert SPEC["types"]["roc_auc"]["validation"] == "validated"
    assert SPEC["types"]["rm_anova"]["validation"] == "approximate"
    assert SPEC["types"]["fisher"]["validation"] == "mixed"
    assert SPEC["types"]["precision"]["validation"] == "heuristic"
    assert power_calculate(params_for("one_mean"))["meta"]["status"] == "ok"
    assert power_calculate(params_for("rm_anova"))["meta"]["status"] == "approximate"
    assert power_calculate(params_for(
        "fisher", method="Exact (two-sided)"))["meta"]["status"] == "ok"


def test_effect_size_converter_supports_base_rate_measures():
    from routers.calculators import effect_size_convert
    from schemas import EffectSizeConvertRequest

    def convert(name, params):
        return effect_size_convert(
            EffectSizeConvertRequest(conversion=name, params=params))

    assert convert("or_to_rr", {"or": 2, "p0": 0.2})["label"] == "RR"
    assert convert("rd_to_d", {"rd": 0.1, "p0": 0.2}) == {
        "result": 0.25, "label": "d"}
    assert convert("d_to_rd", {"d": 0.5, "p0": 0.2})["result"] == 0.2
    assert convert("or_to_rd", {"or": 2, "p0": 0.2})["result"] == pytest.approx(0.1333)
    assert convert("rr_to_or", {"rr": 1.8, "p0": 0.2})["result"] == pytest.approx(2.25)


def test_observed_effect_endpoint_returns_typed_effect_and_ci():
    import pandas as pd
    from routers.calculators import observed_effect
    from schemas import ObservedEffectRequest

    class FakeDatasets:
        def get_df(self, dataset_id, columns):
            return pd.DataFrame({
                "outcome": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
                "arm": ["A", "A", "A", "B", "B", "B"],
            })

    result = observed_effect(
        ObservedEffectRequest(
            dataset_id="demo", dv="outcome", group="arm", alpha=0.05),
        FakeDatasets(),
    )
    assert result["scale"] == "d"
    assert result["n1"] == 3 and result["n2"] == 3
    assert result["value"] == pytest.approx(-3.0, abs=0.01)
    assert result["ci_low"] < result["value"] < result["ci_high"]
    assert result["hedges_g"] == pytest.approx(result["value"] * 0.8, abs=0.01)


def test_simulation_seed_is_reproducible_and_reported():
    sim_params = {p["name"]: p for p in _TYPES["simulation"]["params"]}
    assert "Welch's t-test" in sim_params["dist_type"]["when"]["sim_test"]
    assert sim_params["seed"]["default"] == 42
    p = params_for("simulation", "Post Hoc", n_sim=200, n_per=30, seed=123)
    a = power_calculate(p)
    b = power_calculate(p)
    assert summary(a)["Empirical Power"] == summary(b)["Empirical Power"]
    assert summary(a)["Seed"] == "123"


def test_f_and_chi_distribution_plots_are_real():
    for tid, axis_text in (("anova", "F"), ("chisq", "\u03c7\u00b2")):
        res = power_calculate(params_for(tid))
        fig = next(b for b in res["blocks"]
                   if b.get("type") == "figure"
                   and b.get("title") == "Distribution Plot (Null & Alternative)")
        axis = fig["plotly"]["layout"]["xaxis"]["title"]["text"]
        assert axis_text in axis


# ── performance guards ────────────────────────────────────────────────────

def test_logistic_solver_is_fast_for_small_effects():
    t = time.perf_counter()
    n = _logistic_n_for_power(10, 0.1, 1.1, 0.05, 0.9)
    elapsed = time.perf_counter() - t
    assert n == 275083
    assert elapsed < 2.0, elapsed


def test_tost_solver_is_fast_for_small_margins():
    t = time.perf_counter()
    n = _solve_tost_n("Mean", 0.0, 0.02, 0.0, 0.0, 1.0, 0.05, 0.8, 1.0)
    elapsed = time.perf_counter() - t
    assert n == 42820
    assert elapsed < 2.0, elapsed


def test_logistic_full_calculation_is_interactive():
    t = time.perf_counter()
    power_calculate(params_for("logistic"))
    assert time.perf_counter() - t < 6.0



# ── RMST and GEE power (ADDITIONS_BACKLOG P-02, P-05) ─────────────────────

def _km_rmst(time, event, tau):
    order = np.argsort(time, kind="stable")
    time, event = time[order], event[order]
    at_risk, surv, prev, area = len(time), 1.0, 0.0, 0.0
    for t, e in zip(time, event):
        if t > tau:
            break
        area += surv * (t - prev)
        prev = t
        if e:
            surv *= 1 - 1 / at_risk
        at_risk -= 1
    return area + surv * (tau - prev)


def test_rmst_variance_and_mean_match_simulated_kaplan_meier():
    lam, tau, accrual, follow, n = math.log(2) / 12, 24.0, 12.0, 18.0, 250
    rng = np.random.default_rng(11)
    est = []
    for _ in range(1500):
        t = rng.exponential(1 / lam, n)
        c = accrual + follow - rng.uniform(0, accrual, n)
        est.append(_km_rmst(np.minimum(t, c), (t <= c).astype(int), tau))
    assert np.mean(est) == pytest.approx(core.rmst_exponential(lam, tau), rel=0.005)
    # Monte Carlo SE of a variance from 1500 draws is about 3.7%.
    assert np.var(est, ddof=1) * n == pytest.approx(core.rmst_unit_variance(lam, tau, accrual, follow), rel=0.12)


def test_rmst_closed_forms_without_censoring():
    lam, tau = 0.1, 10.0
    assert core.rmst_exponential(lam, tau) == pytest.approx((1 - math.exp(-1)) / 0.1)
    # No censoring before tau: σ² = ∫ A(t)² λ / S(t) dt has a closed form.
    e = math.exp(-lam * tau)
    closed = (1 / lam**2) * ((1 - e**2) - 2 * lam * tau * e) / 1.0
    from scipy.integrate import quad
    direct = quad(lambda t: ((math.exp(-lam * t) - e) / lam) ** 2 * lam / math.exp(-lam * t), 0, tau)[0]
    assert core.rmst_unit_variance(lam, tau, 0.0, 100.0) == pytest.approx(direct, rel=1e-8)
    assert direct == pytest.approx(closed, rel=1e-8)


def test_rmst_calculator_round_trip():
    res = power_calculate(params_for("rmst"))
    n = n_value(res)
    assert n % 2 == 0
    ph = power_calculate(params_for("rmst", "Post Hoc", n_total=n))
    assert power_value(ph) >= 0.80 and power_value(ph) < 0.81
    sens = power_calculate(params_for("rmst", "Sensitivity", n_total=n))
    assert float(summary(sens)["HR (min detectable)"]) == pytest.approx(0.7, abs=0.01)
    assert _solve_sensitivity_n("rmst", params_for("rmst"), 0.05, 0.8, "two-sided") == n
    assert _compute_power_for_n("rmst", params_for("rmst"), n, 0.05) >= 0.8


def test_gee_matches_the_diggle_closed_forms():
    z = norm.ppf(0.975) + norm.ppf(0.8)
    # Time-averaged mean: n/group = 2 z² (1 + (m-1)ρ) / (m d²)
    per_group = 2 * z**2 * (1 + 2 * 0.5) / (3 * 0.5**2)
    assert core.gee_n_for_power(0.5, 3, 0.5, "mean", 1.0, 0.05, 0.8) == 2 * math.ceil(per_group)
    # Slope over times 0..m-1: n/group = 2 z² (1 - ρ) / (Σ(t - t̄)² d²)
    per_group = 2 * z**2 * (1 - 0.3) / (5.0 * 0.2**2)
    assert core.gee_n_for_power(0.2, 3 + 1, 0.3, "slope", 1.0, 0.05, 0.8) == 2 * math.ceil(per_group)
    # m = 1 reduces to the two-sample z-test.
    assert core.gee_power(0.5, 1, 0.0, "mean", 128, 1.0, 0.05) == pytest.approx(
        norm.cdf(0.5 * math.sqrt(32) - norm.ppf(0.975)) + norm.cdf(-0.5 * math.sqrt(32) - norm.ppf(0.975)))


def test_gee_power_matches_simulated_gee_fits():
    import pandas as pd
    import statsmodels.api as sm

    n_per, m, rho, d = 30, 4, 0.5, 0.5
    expected = core.gee_power(d, m, rho, "mean", 2 * n_per, 1.0, 0.05)
    rng = np.random.default_rng(5)
    cov = rho * np.ones((m, m)) + (1 - rho) * np.eye(m)
    hits = 0
    reps = 300
    for _ in range(reps):
        y = rng.multivariate_normal(np.zeros(m), cov, 2 * n_per)
        y[n_per:] += d
        df = pd.DataFrame({"y": y.ravel(), "g": np.repeat([0] * n_per + [1] * n_per, m),
                           "id": np.repeat(np.arange(2 * n_per), m)})
        fit = sm.GEE(df.y, sm.add_constant(df[["g"]]), groups=df.id,
                     cov_struct=sm.cov_struct.Exchangeable()).fit()
        hits += fit.pvalues["g"] < 0.05
    # Binomial SE at 300 reps ≈ 0.027; robust SEs are slightly liberal at n = 60.
    assert hits / reps == pytest.approx(expected, abs=0.08)


def test_gee_calculator_modes_are_consistent():
    p = params_for("gee", contrast="mean", effect_size=0.4, n_time=5, rho=0.3)
    n = n_value(power_calculate(p))
    sens = power_calculate(params_for("gee", "Sensitivity", contrast="mean", n_time=5, rho=0.3, n_total=n))
    assert float(summary(sens)["Effect (min detectable)"]) <= 0.4
    assert float(summary(sens)["Effect (min detectable)"]) == pytest.approx(0.4, abs=0.01)

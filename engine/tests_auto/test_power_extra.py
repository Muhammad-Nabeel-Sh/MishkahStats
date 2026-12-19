"""Reference checks for the calculators in calculators/power_extra.py
(ADDITIONS_BACKLOG P-01, P-03, P-04, P-07, P-08, P-09).

R values come from power_extra_reference.json (scripts/generate_power_extra_reference.R:
rpact, gsDesign, Hmisc, netmeta, lme4). Where no package exists the kernels are
checked against simulation of the analysis the calculator plans for.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from calculators import power_core as core
from calculators.power import SPEC, _TYPES, power_calculate

REF = {c["id"]: c for c in json.loads(
    Path(__file__).with_name("power_extra_reference.json").read_text(encoding="utf-8"))["cases"]}
NEW = ["surv_margin", "ordinal", "icc", "pauc", "longitudinal", "assurance", "nma"]


def params(tid, mode="A Priori", **kw):
    p = {d["name"]: d["default"] for d in _TYPES[tid]["params"] if "default" in d}
    p.update(type=tid, mode=mode, dropout_rate=0.0)
    p.update(kw)
    return p


def message(res):
    return " ".join(str(b.get("content", "")) for b in res["blocks"])


def table(res):
    return {r[0]: r[1] for r in next(b for b in res["blocks"] if b.get("type") == "table")["data"]}


# ── P-01 survival non-inferiority / equivalence ───────────────────────────

@pytest.mark.parametrize("case", ["ni_equal", "ni_ratio2"])
def test_noninferiority_events_and_n_match_rpact(case):
    c = REF[case]
    events = core.hr_margin_events_for_power(c["hr"], c["margin"], c["ratio"], 0.025, 0.8)
    prob = core.hr_margin_pooled_event_probability(c["hr"], c["median0"], c["accrual"], c["follow_up"], c["ratio"])
    assert events == pytest.approx(c["events"], rel=1e-9)
    assert events / prob == pytest.approx(c["n"], rel=1e-9)
    res = power_calculate(params("surv_margin", hr=c["hr"], margin=c["margin"], median0=c["median0"],
                                 accrual=c["accrual"], follow_up=c["follow_up"], ratio=c["ratio"]))
    n = int(table(res)["N"])
    assert c["n"] <= n <= c["n"] + 1 + c["ratio"]  # whole groups n1 + r·n1


def test_noninferiority_power_matches_rpact_and_gsdesign_is_close():
    c = REF["ni_power_400_events"]
    assert core.hr_margin_power_events(1.0, 1.3, 400, 1.0, 0.025) == pytest.approx(c["power"], rel=1e-9)
    g = REF["ni_gsdesign_lachin_foulkes"]  # different variance: within 1%
    assert core.hr_margin_events_for_power(1.0, 1.3, 1.0, 0.025, 0.8) == pytest.approx(g["events"], rel=0.01)


def test_margin_below_one_is_mirrored_and_wrong_side_is_unreachable():
    a = power_calculate(params("surv_margin", hr=1.0, margin=1.3))
    b = power_calculate(params("surv_margin", hr=1.0, margin=1 / 1.3))
    assert table(a)["N"] == table(b)["N"]
    bad = power_calculate(params("surv_margin", hr=1.4, margin=1.3))
    assert table(bad)["N"] == "not achievable"
    assert "cannot be shown" in message(bad)
    eq_bad = power_calculate(params("surv_margin", design="equivalence", hr=1.35, margin=1.3))
    assert table(eq_bad)["N"] == "not achievable"


def _cox_reject(rng, n, ratio, hr, median0, accrual, follow, margin, design, alpha=0.025):
    from statsmodels.duration.hazard_regression import PHReg

    n1 = int(round(n / (1 + ratio)))
    g = np.r_[np.zeros(n1), np.ones(n - n1)]
    lam = math.log(2) / median0 * np.where(g == 1, hr, 1.0)
    t = rng.exponential(1 / lam)
    c = accrual + follow - rng.uniform(0, accrual, n)
    fit = PHReg(np.minimum(t, c), g[:, None], status=(t <= c).astype(float), ties="efron").fit()
    est, se, z = fit.params[0], fit.bse[0], stats.norm.ppf(1 - alpha)
    if design == "equivalence":
        return (est - math.log(margin)) / se < -z and (est + math.log(margin)) / se > z
    return (est - math.log(margin)) / se < -z


@pytest.mark.parametrize("design,hr,margin", [("noninferiority", 1.0, 1.3), ("equivalence", 1.0, 1.4)])
def test_margin_power_matches_simulated_cox_trials(design, hr, margin):
    p = params("surv_margin", design=design, hr=hr, margin=margin)
    n = int(table(power_calculate(p))["N"])
    rng = np.random.default_rng(31)
    reps = 200
    hits = sum(_cox_reject(rng, n, 1.0, hr, 12, 12, 18, margin, design) for _ in range(reps))
    assert hits / reps == pytest.approx(0.80, abs=0.085)  # binomial SE ≈ 0.028


# ── P-03 ordinal ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("case", ["ord_4cat", "ord_5cat_unequal"])
def test_ordinal_power_matches_hmisc_popower(case):
    c = REF[case]
    assert core.ordinal_power_marginal(c["p"], c["or"], c["n1"], c["n2"]) == pytest.approx(c["power"], rel=1e-9)


def test_ordinal_sample_size_agrees_with_hmisc_posamsize():
    c = REF["ord_posamsize"]
    # posamsize drops Whitehead's (N/(N+1))² factor, so the exact N is a little larger.
    f = lambda n: core.ordinal_power_marginal(c["p"], c["or"], n / 2, n / 2)
    exact = core.solve_n(f, 0.8, lo=4.0)
    assert exact == pytest.approx(c["n"], rel=0.01) and exact > c["n"]


def test_treatment_probabilities_have_the_stated_cumulative_odds_ratio():
    pc = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
    pt = core.po_treatment_probs(pc, 2.5)
    assert pt.sum() == pytest.approx(1.0)
    cc, ct = np.cumsum(pc)[:-1], np.cumsum(pt)[:-1]
    # odds of being at or below each cut are 2.5 times lower under treatment
    assert (cc / (1 - cc)) / (ct / (1 - ct)) == pytest.approx(np.full(4, 2.5))


def test_ordinal_power_matches_simulated_proportional_odds_fits():
    from statsmodels.miscmodels.ordinal_model import OrderedModel

    pc, odds_ratio = [0.2, 0.3, 0.3, 0.2], 1.8
    n = int(table(power_calculate(params("ordinal")))["N"])
    pt = core.po_treatment_probs(pc, odds_ratio)
    rng = np.random.default_rng(7)
    hits, reps = 0, 200
    for _ in range(reps):
        y = np.r_[rng.choice(4, n // 2, p=pc), rng.choice(4, n // 2, p=pt)]
        g = np.r_[np.zeros(n // 2), np.ones(n // 2)]
        fit = OrderedModel(y, g[:, None], distr="logit").fit(method="bfgs", disp=0)
        hits += fit.pvalues[0] < 0.05
    assert hits / reps == pytest.approx(0.80, abs=0.085)  # binomial SE ≈ 0.028


def test_ordinal_rejects_probabilities_that_do_not_sum_to_one():
    blocks = power_calculate(params("ordinal", cat1=0.5))["blocks"]
    assert blocks[0]["type"] == "warning" and "probabilities add up to 1.300" in blocks[0]["content"]


# ── P-08 ICC and partial AUC ───────────────────────────────────────────────

def test_icc_power_matches_simulated_one_way_anova():
    n, k, r1, r0 = 30, 3, 0.75, 0.5
    rng = np.random.default_rng(1)
    reps = 6000
    s = rng.normal(0, math.sqrt(r1), (reps, n, 1)) + rng.normal(0, math.sqrt(1 - r1), (reps, n, k))
    msb = k * s.mean(2).var(1, ddof=1)
    msw = ((s - s.mean(2, keepdims=True)) ** 2).sum((1, 2)) / (n * (k - 1))
    f0 = msb / msw / (1 + k * r0 / (1 - r0))
    empirical = np.mean(f0 > stats.f.ppf(0.95, n - 1, n * (k - 1)))
    assert core.icc_power(r1, r0, n, k) == pytest.approx(empirical, abs=0.015)
    # Under H0 the size is exactly alpha.
    assert core.icc_power(0.5, 0.5, n, k) == pytest.approx(0.05, abs=1e-12)


def _pauc_step(x, y, e):
    """Area under the empirical ROC over FPR ∈ [0, e] — pROC's partial.auc."""
    y = np.sort(y)[::-1]
    nh = len(y)
    heights = (x[:, None] > y[None, :]).mean(0)
    width = np.clip(e - np.arange(nh) / nh, 0, 1 / nh)
    return float(np.sum(heights * width))


def test_partial_auc_step_estimator_reproduces_proc():
    # pROC 1.19: auc(roc(...), partial.auc = c(1, 0.7), partial.auc.focus = "specificity")
    # on these 60 + 60 values (set.seed(4); rnorm(60, 1.5/1.3, 1/1.3); rnorm(60)) = 0.1963888889.
    rng_values = Path(__file__).with_name("pauc_proc_reference.json")
    d = json.loads(rng_values.read_text(encoding="utf-8"))
    assert _pauc_step(np.array(d["x"]), np.array(d["y"]), 0.3) == pytest.approx(d["pauc"], abs=1e-10)


@pytest.mark.parametrize("a,b,e,nd,nh", [(1.2, 0.9, 0.2, 100, 150), (1.5, 1.3, 0.3, 60, 60)])
def test_partial_auc_variance_matches_simulation(a, b, e, nd, nh):
    rng = np.random.default_rng(2)
    est = [_pauc_step(rng.normal(a / b, 1 / b, nd), rng.normal(0, 1, nh), e) for _ in range(2000)]
    vd, vh = core.pauc_unit_variances(a, b, e)
    assert vd / nd + vh / nh == pytest.approx(np.var(est, ddof=1), rel=0.08)
    assert np.mean(est) == pytest.approx(core.pauc_binormal(a, b, e), rel=0.03)


def test_partial_auc_over_the_whole_range_is_the_auc():
    a, b = 1.1, 0.8
    assert core.pauc_binormal(a, b, 1.0) == pytest.approx(stats.norm.cdf(a / math.sqrt(1 + b * b)), abs=1e-8)
    res = power_calculate(params("pauc", auc=0.55, fpr_max=0.1, pauc0=0.02))
    assert table(res)["N"] == "not achievable"


# ── P-04 longitudinal multilevel ───────────────────────────────────────────

def test_mixed_model_slope_equals_mean_of_subject_slopes():
    c = REF["lmer_slope_equals_ols"]
    assert c["lmer"] == pytest.approx(c["ols"], abs=1e-10)


@pytest.mark.parametrize("design", ["subjects", "clusters"])
def test_slope_power_matches_simulation(design):
    p = params("longitudinal", design=design, delta=0.25, n_time=5, duration=4.0, sd_resid=1.0,
               sd_slope=0.3, cluster_size=6, sd_slope_cluster=0.15)
    n = int(table(power_calculate(p))["N"])
    m = 6 if design == "clusters" else 1
    k = n // (2 * m)
    t = np.linspace(0, 4, 5)
    tc = t - t.mean()
    rng = np.random.default_rng(9)
    reps = 4000
    hits = 0
    for _ in range(reps):
        arms = []
        for arm in (0, 1):
            v1 = rng.normal(0, 0.15, (k, 1)) if design == "clusters" else np.zeros((k, 1))
            u1 = rng.normal(0, 0.3, (k, m))
            y = (arm * 0.25 + v1 + u1)[..., None] * t + rng.normal(0, 1.0, (k, m, 5))
            arms.append((((y * tc).sum(-1) / (tc ** 2).sum()).mean(1)))
        hits += stats.ttest_ind(arms[1], arms[0]).pvalue < 0.05
    assert hits / reps == pytest.approx(core.slope_diff_power(
        0.25, k, core.slope_diff_variance(5, 4.0, 1.0, 0.09, 0.0225 if m > 1 else 0.0, m)), abs=0.025)
    assert n % (2 * m) == 0


# ── P-09 assurance ─────────────────────────────────────────────────────────

def test_assurance_matches_monte_carlo_over_the_prior():
    mu, tau, n = 0.4, 0.2, 60
    rng = np.random.default_rng(5)
    reps = 20000
    d = rng.normal(mu, tau, reps)
    est = rng.normal(d, math.sqrt(2 / n))
    empirical = np.mean(est / math.sqrt(2 / n) > stats.norm.ppf(0.975))
    assert core.assurance_normal(mu, tau, math.sqrt(2 / n)) == pytest.approx(empirical, abs=0.01)
    # With a point prior assurance is ordinary (directional) power.
    se = math.sqrt(2 / n)
    assert core.assurance_normal(mu, 0.0, se) == pytest.approx(stats.norm.cdf(mu / se - stats.norm.ppf(0.975)))


def test_assurance_ceiling_is_reported_as_not_achievable():
    res = power_calculate(params("assurance", prior_mean=0.2, prior_sd=0.2, power=0.9))
    assert table(res)["N"] == "not achievable"
    assert "84.1%" in message(res)  # Φ(1) = 0.841
    ok = power_calculate(params("assurance", prior_mean=0.2, prior_sd=0.2, power=0.6))
    assert float(table(ok)["Assurance"]) >= 0.6


def test_survival_assurance_uses_the_schoenfeld_variance():
    p = params("assurance", "Post Hoc", outcome="survival", prior_hr=0.75, prior_sd_loghr=0.15,
               event_prob=0.6, n_total=500)
    got = float(table(power_calculate(p))["Assurance"])
    se = 2 / math.sqrt(300)
    expected = stats.norm.cdf((-math.log(0.75) - 1.959964 * se) / math.sqrt(se ** 2 + 0.15 ** 2))
    assert got == pytest.approx(expected, abs=1e-4)


# ── P-07 network meta-analysis ─────────────────────────────────────────────

@pytest.mark.parametrize("case", ["nma_tau_0", "nma_tau_0.1"])
def test_network_variance_matches_netmeta(case):
    c = REF[case]
    se, k = c["se_trial"], c["k"]
    v = core.nma_ab_variance(se["ac"] ** 2, k["ac"], se["bc"] ** 2, k["bc"], se["ab"] ** 2, k["ab"], c["tau"] ** 2)
    assert math.sqrt(v) == pytest.approx(c["se_ab"], rel=1e-9)


def test_network_power_plateaus_with_heterogeneity():
    res = power_calculate(params("nma", effect_size=0.2, k_ac=2, k_bc=2, tau=0.3))
    assert table(res)["N"] == "not achievable"
    assert "Add trials" in message(res)


def test_direct_only_network_is_an_ordinary_two_sample_test():
    p = params("nma", "Post Hoc", effect_size=0.3, k_ac=0, k_bc=0, k_ab=1, tau=0.0, n_total=200)
    se = math.sqrt(2 / 100)
    z = 0.3 / se
    expected = stats.norm.cdf(z - 1.959964) + stats.norm.cdf(-z - 1.959964)
    assert float(table(power_calculate(p))["Power"]) == pytest.approx(expected, abs=1e-4)


# ── all six: modes agree with each other ───────────────────────────────────

@pytest.mark.parametrize("tid", NEW)
def test_modes_round_trip(tid):
    p = params(tid)
    n = int(table(power_calculate(p))["N"])
    metric = "Assurance" if tid == "assurance" else "Power"
    ph = table(power_calculate(params(tid, "Post Hoc", n_total=n)))
    assert float(ph[metric]) >= float(p["power"]) - 1e-9
    if "Sensitivity" in SPEC["types"][tid]["modes"]:
        sens = table(power_calculate(params(tid, "Sensitivity", n_total=n)))
        key = next(k for k in sens if "min detectable" in k)
        name = SPEC["types"][tid]["solve_for"]["Sensitivity"]
        target = float(p[name])
        # At the A Priori N the detectable effect is at least as small as the planned one
        # (N is rounded up), and close to it.
        val = float(sens[key])
        assert abs(val - target) <= 0.08 * abs(target) + 1e-3


@pytest.mark.parametrize("tid", NEW)
def test_dropout_rounds_to_the_design_unit(tid):
    res = power_calculate(params(tid, dropout_rate=0.15))
    t = table(res)
    adj = int(t["Adjusted N"])
    assert adj >= int(t["N"]) / 0.85 - 1e-9
    if tid == "longitudinal":
        assert adj % 2 == 0


def test_new_specs_are_consistent_for_the_form():
    for tid in NEW:
        spec = SPEC["types"][tid]
        by_name = {p["name"]: p for p in spec["params"]}
        for p in spec["params"]:
            for dep, want in (p.get("when") or {}).items():
                options = [o["value"] for o in by_name[dep]["options"]]
                assert set(want if isinstance(want, list) else [want]) <= set(options), (tid, p["name"])
            if p["kind"] == "number":
                assert p["min"] <= p["default"] <= p["max"], (tid, p["name"])
            else:
                assert p["default"] in [o["value"] for o in p["options"]], (tid, p["name"])


def test_calculator_count():
    assert len(_TYPES) == 46 and len(SPEC["types"]) == 46

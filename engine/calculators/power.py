"""Power Calculator — ported from legacy features/power_calculator.py.

Pure-function compute.  Statsmodels solvers, no Streamlit / HTML.
Returns a Result dict of typed blocks (text, table, figure, info/success/warning/error).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.stats import norm

from results import figure, info, result, table, text, warning


# ── helpers ────────────────────────────────────────────────────────────────

def _solve_with_mode(solver, mode, *, effect_size=None, nobs=None,
                     alpha=None, power=None, nobs_name="nobs", **extra):
    kw: dict[str, Any] = {}
    for k, v in [("effect_size", effect_size), ("alpha", alpha), ("power", power)]:
        if v is not None:
            kw[k] = v
    kw[nobs_name] = nobs
    kw.update(extra)
    if mode == "Post Hoc":
        kw["power"] = None
    elif mode == "Sensitivity":
        kw["effect_size"] = None
    elif mode == "Criterion":
        kw["alpha"] = None
    else:
        kw[nobs_name] = None
    return solver.solve_power(**kw)


def _solve_compromise(solver, effect_size, nobs, cost_ratio, *,
                      alternative="two-sided", nobs_name="nobs", **extra):
    from scipy.optimize import brentq

    def f(alpha_c):
        kw = {nobs_name: nobs, "effect_size": effect_size,
              "alpha": alpha_c, "power": None}
        kw.update(extra)
        try:
            achieved = solver.solve_power(**kw)
        except Exception:
            return 1e6
        beta = max(1e-10, 1 - achieved)
        return beta / alpha_c - cost_ratio

    lo, hi = 1e-8, 0.5
    if f(lo) * f(hi) > 0:
        return None
    alpha_solved = brentq(f, lo, hi)
    kw = {nobs_name: nobs, "effect_size": effect_size,
          "alpha": alpha_solved, "power": None}
    kw.update(extra)
    return {"alpha": alpha_solved, "power": solver.solve_power(**kw)}


def _z(label):
    return f"z_{{{label}}}"


# ── test-type definitions ──────────────────────────────────────────────────

_TYPES: dict[str, dict[str, Any]] = {}


def _t(tid, *, label, params, modes=None, compute):
    _TYPES[tid] = {
        "label": label,
        "params": params,
        "modes": modes or ["A Priori", "Post Hoc", "Sensitivity", "Criterion", "Compromise"],
        "compute": compute,
    }


# ── Common params shared by most types ────────────────────────────────────

_ALPHA = {"name": "alpha", "label": "Significance level (\u03b1)", "kind": "number",
          "default": 0.05, "min": 0.0001, "max": 0.5, "step": 0.005}
_ALT = {"name": "alternative", "label": "Alternative hypothesis", "kind": "select",
        "default": "two-sided", "options": [
            {"value": "two-sided", "label": "Two-sided"},
            {"value": "larger", "label": "Larger (one-sided)"},
            {"value": "smaller", "label": "Smaller (one-sided)"},
        ]}
_POWER = {"name": "power", "label": "Statistical power (1\u2212\u03b2)", "kind": "number",
           "default": 0.80, "min": 0.01, "max": 0.999, "step": 0.01}
_N = {"name": "n_total", "label": "Total sample size (N)", "kind": "number",
      "default": 50, "min": 2, "max": 1000000, "step": 1}
_EFFECT_D = {"name": "effect_size", "label": "Cohen's d", "kind": "number",
             "default": 0.5, "min": 0.001, "max": 5, "step": 0.01}
_EFFECT_F = {"name": "effect_size", "label": "Cohen's f", "kind": "number",
             "default": 0.25, "min": 0.001, "max": 5, "step": 0.01}
_DROPOUT = {"name": "dropout_rate", "label": "Expected dropout / attrition rate",
            "kind": "number", "default": 0.0, "min": 0.0, "max": 0.5, "step": 0.01}


def _solve_for(mode):
    """Map mode -> which param name is the solved output."""
    return {
        "A Priori": "n_total", "Post Hoc": "power",
        "Sensitivity": "effect_size", "Criterion": "alpha",
    }.get(mode)


# ── 1. One-sample t-test ──────────────────────────────────────────────────

def _one_mean(mode, p):
    from statsmodels.stats.power import TTestPower
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    solver = TTestPower()
    raw = _solve_with_mode(solver, mode, effect_size=d, nobs=p.get("n_total"),
                           alpha=alpha, power=power, alternative=p["alternative"])
    tails_l = p["alternative"]
    if mode == "A Priori":
        n = int(np.ceil(raw))
        expl = (f"Required n for a one-sample {tails_l} t-test to detect "
                f"Cohen\u2019s d = {d:.3f} with \u03b1 = {alpha}, power = {power}.")
        formula = rf"n = \left(\frac{{{_z_sub(mode)} + z_{{1-\beta}}}}{{d}}\right)^2"
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        expl = (f"Post-hoc power for a one-sample {tails_l} t-test "
                f"with n = {n}, d = {d:.3f}, \u03b1 = {alpha}.")
        formula = None
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        expl = (f"Min detectable d for a one-sample {tails_l} t-test "
                f"with n = {n}, \u03b1 = {alpha}, power = {power}.")
        formula = None
    else:
        n = p.get("n_total", 0)
        expl = (f"Required \u03b1 for a one-sample {tails_l} t-test "
                f"with n = {n}, d = {d:.3f}, power = {power}.")
        formula = None
    return _pack(mode, expl, formula, {
        "Test": "One-sample t-test", "n": n,
        "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
        "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


def _z_sub(mode):
    if mode == "Criterion":
        return r"1-\alpha"
    return r"1-\alpha/2" if True else r"1-\alpha"


_t("one_mean", label="One-Sample t-Test",
   params=[_EFFECT_D, _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_one_mean)


# ── 2. Independent two-sample t-test ──────────────────────────────────────

def _two_means(mode, p):
    from statsmodels.stats.power import TTestIndPower
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    ratio = p.get("ratio", 1.0)
    solver = TTestIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=d, nobs=p.get("n_total"),
                           alpha=alpha, power=power, nobs_name="nobs1",
                           ratio=ratio, alternative=p["alternative"])
    tails_l = p["alternative"]
    if mode == "A Priori":
        n1 = int(np.ceil(raw))
        n2 = int(np.ceil(n1 * ratio))
        n_total = n1 + n2
        expl = (f"Required n\u2081 = {n1}, n\u2082 = {n2} (N = {n_total}) for an "
                f"independent {tails_l} t-test to detect d = {d:.3f} "
                f"with \u03b1 = {alpha}, power = {power}, ratio = {ratio:.2f}.")
    else:
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else 0
        n2 = n_total - n1
        expl = (f"Power analysis for independent {tails_l} t-test "
                f"with N = {n_total}, d = {d:.3f}, \u03b1 = {alpha}, ratio = {ratio:.2f}.")
    return _pack(mode, expl, None, {
        "Test": "Independent t-test", "n\u2081": n1, "n\u2082": n2,
        "N": n_total, "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
        "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("two_means", label="Independent Two-Sample t-Test",
   params=[_EFFECT_D, _N, _ALPHA, _POWER, _ALT,
           {"name": "ratio", "label": "Allocation ratio n\u2082/n\u2081",
            "kind": "number", "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _DROPOUT], compute=_two_means)


# ── 3. Paired t-test ──────────────────────────────────────────────────────

def _paired(mode, p):
    from statsmodels.stats.power import TTestPower
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    solver = TTestPower()
    raw = _solve_with_mode(solver, mode, effect_size=d, nobs=p.get("n_total"),
                           alpha=alpha, power=power, alternative=p["alternative"])
    tails_l = p["alternative"]
    if mode == "A Priori":
        n = int(np.ceil(raw))
        expl = (f"Required pairs for a paired {tails_l} t-test "
                f"to detect d\u209c = {d:.3f} with \u03b1 = {alpha}, power = {power}.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for paired {tails_l} t-test "
                f"with {n} pairs, d\u209c = {d:.3f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, rf"n = \left(\frac{{{_z_sub(mode)} + z_{{1-\beta}}}}{{d_z}}\right)^2",
                 {"Test": "Paired t-test", "Pairs (n)": n,
                  "Cohen\u2019s d\u209c": round(d, 4), "\u03b1": alpha,
                  "Power": round(raw if mode == "Post Hoc" else power, 4)})


_t("paired", label="Paired-Samples t-Test",
   params=[_EFFECT_D, _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_paired)


# ── 4. One-sample proportion ──────────────────────────────────────────────

def _one_prop(mode, p):
    from statsmodels.stats.proportion import proportion_effectsize
    from statsmodels.stats.power import NormalIndPower
    p0, p1 = p["prop_null"], p["prop_alt"]
    d = abs(proportion_effectsize(p1, p0))
    solver = NormalIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=d, nobs=p.get("n_total"),
                           alpha=p["alpha"], power=p["power"],
                           nobs_name="nobs1", alternative=p["alternative"])
    if mode == "A Priori":
        n = int(np.ceil(raw))
        expl = (f"Required n for a one-sample proportion test to detect "
                f"p = {p0:.3f} \u2192 {p1:.3f} with \u03b1 = {p['alpha']}, power = {p['power']}.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for one-sample proportion test "
                f"with n = {n}, p\u2080 = {p0:.3f}, p\u2081 = {p1:.3f}, \u03b1 = {p['alpha']}.")
    return _pack(mode, expl, None, {
        "Test": "One-sample proportion", "n": n,
        "p\u2080": p0, "p\u2081": p1, "\u03b1": p["alpha"],
        "Power": round(raw if mode == "Post Hoc" else p["power"], 4),
    })


_t("one_prop", label="One-Sample Proportion Test",
   params=[{"name": "prop_null", "label": "Null proportion (p\u2080)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "prop_alt", "label": "Alternative proportion (p\u2081)", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_one_prop)


# ── 5. Two-sample proportion ──────────────────────────────────────────────

def _two_prop(mode, p):
    from statsmodels.stats.proportion import proportion_effectsize
    from statsmodels.stats.power import NormalIndPower
    p1, p2 = p["prop1"], p["prop2"]
    d = abs(proportion_effectsize(p2, p1))
    ratio = p.get("ratio", 1.0)
    solver = NormalIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=d, nobs=p.get("n_total"),
                           alpha=p["alpha"], power=p["power"], nobs_name="nobs1",
                           ratio=ratio, alternative=p["alternative"])
    if mode == "A Priori":
        n1 = int(np.ceil(raw))
        n2 = int(np.ceil(n1 * ratio))
        n_total = n1 + n2
        expl = (f"Required n\u2081 = {n1}, n\u2082 = {n2} (N = {n_total}) for a "
                f"two-sample proportion test to detect p\u2081 = {p1:.3f} vs "
                f"p\u2082 = {p2:.3f} with \u03b1 = {p['alpha']}, power = {p['power']}.")
    else:
        n_total = p.get("n_total", 0)
        expl = (f"Power analysis for two-sample proportion test "
                f"with N = {n_total}, p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, \u03b1 = {p['alpha']}.")
    return _pack(mode, expl, None, {
        "Test": "Two-sample proportion", "N": n_total,
        "p\u2081": p1, "p\u2082": p2, "\u03b1": p["alpha"],
        "Power": round(raw if mode == "Post Hoc" else p["power"], 4),
    })


_t("two_prop", label="Two-Sample Proportion Test",
   params=[{"name": "prop1", "label": "Proportion group 1", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "prop2", "label": "Proportion group 2", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT,
           {"name": "ratio", "label": "Allocation ratio n\u2082/n\u2081",
            "kind": "number", "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _DROPOUT], compute=_two_prop)


# ── 6. One-way ANOVA ──────────────────────────────────────────────────────

def _anova(mode, p):
    from statsmodels.stats.power import FTestAnovaPower
    f_eff, alpha, power = p["effect_size"], p["alpha"], p["power"]
    k = p["k_groups"]
    solver = FTestAnovaPower()
    raw = _solve_with_mode(solver, mode, effect_size=f_eff, nobs=p.get("n_total"),
                           alpha=alpha, power=power, k_groups=k)
    if mode == "A Priori":
        n = int(np.ceil(raw))
        n_total = n * k
        expl = (f"Required n = {n} per group ({k} groups, N = {n_total}) for one-way ANOVA "
                f"to detect Cohen\u2019s f = {f_eff:.3f} with \u03b1 = {alpha}, power = {power}.")
    else:
        n = p.get("n_total", 0)
        n_total = n
        expl = (f"Power analysis for one-way ANOVA with {k} groups, "
                f"f = {f_eff:.3f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, None, {
        "Test": "One-way ANOVA", "Groups (k)": k,
        "Per group (n)": n, "N": n_total,
        "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
        "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("anova", label="One-Way ANOVA",
   params=[_EFFECT_F, {"name": "k_groups", "label": "Number of groups (k)",
                        "kind": "number", "default": 3, "min": 2, "max": 50, "step": 1},
           _N, _ALPHA, _POWER, _DROPOUT], compute=_anova)


# ── 7. Correlation ────────────────────────────────────────────────────────

def _correlation(mode, p):
    from statsmodels.stats.power import NormalIndPower
    r = p["effect_size"]
    alpha, power = p["alpha"], p["power"]
    d = r * 2 / np.sqrt(1 - r**2) if abs(r) < 1 else 0
    solver = NormalIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=d, nobs=p.get("n_total"),
                           alpha=alpha, power=power, nobs_name="nobs1",
                           alternative=p["alternative"])
    if mode == "A Priori":
        n = int(np.ceil(raw))
        expl = (f"Required n for a correlation test to detect r = {r:.3f} "
                f"with \u03b1 = {alpha}, power = {power}.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for correlation test with n = {n}, "
                f"r = {r:.3f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, None, {
        "Test": "Correlation (Pearson r)", "n": n, "r": round(r, 4),
        "\u03b1": alpha, "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("correlation", label="Correlation (Pearson r)",
   params=[{"name": "effect_size", "label": "Expected |r|", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_correlation)


# ── 8. Regression R\u00b2 ──────────────────────────────────────────────────

def _regression(mode, p):
    from statsmodels.stats.power import NormalIndPower
    r2 = p["effect_size"]
    k = p["k_predictors"]
    f2 = r2 / (1 - r2) if r2 < 1 else 0
    alpha, power = p["alpha"], p["power"]
    solver = NormalIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=np.sqrt(f2),
                           nobs=p.get("n_total"), alpha=alpha, power=power,
                           nobs_name="nobs1", alternative=p["alternative"])
    if mode == "A Priori":
        n = int(np.ceil(raw))
        n = max(n, k + 2)
        expl = (f"Required n for multiple regression with {k} predictor(s) "
                f"to detect R\u00b2 = {r2:.3f} (f\u00b2 = {f2:.3f}) "
                f"with \u03b1 = {alpha}, power = {power}.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for multiple regression with {k} predictor(s), "
                f"R\u00b2 = {r2:.3f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, None, {
        "Test": "Multiple Regression", "n": n, "Predictors (k)": k,
        "R\u00b2": round(r2, 4), "f\u00b2": round(f2, 4),
        "\u03b1": alpha, "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("regression", label="Multiple Regression (R\u00b2)",
   params=[{"name": "effect_size", "label": "Expected R\u00b2", "kind": "number",
            "default": 0.10, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "k_predictors", "label": "Number of predictors (k)", "kind": "number",
            "default": 3, "min": 1, "max": 100, "step": 1},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_regression)


# ── 9. Logistic regression ────────────────────────────────────────────────

def _logistic(mode, p):
    from statsmodels.stats.power import NormalIndPower
    k, ev_rate, or_val = p["k"], p["event_rate"], p["or"]
    p1_log = (or_val * ev_rate) / (1 - ev_rate + or_val * ev_rate)
    d_log = abs(p1_log - ev_rate)
    p_bar = (ev_rate + p1_log) / 2
    se = np.sqrt(2 * p_bar * (1 - p_bar))
    d_eff = d_log / se if se > 0 else 0
    alpha, power = p["alpha"], p["power"]
    solver = NormalIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=d_eff, nobs=p.get("n_total"),
                           alpha=alpha, power=power, nobs_name="nobs1",
                           alternative=p["alternative"])
    if mode == "A Priori":
        n_base = int(np.ceil(raw))
        n = max(n_base, 10 * k)
        expl = (f"Required N = {n} for logistic regression with {k} predictor(s) "
                f"to detect OR = {or_val:.2f} (event rate {ev_rate:.2f}) "
                f"with \u03b1 = {alpha}, power = {power}. "
                f"Min 10\u00d7k = {10*k} events per predictor applied.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for logistic regression with {k} predictor(s), "
                f"N = {n}, OR = {or_val:.2f}, event rate = {ev_rate:.2f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, None, {
        "Test": "Logistic Regression", "N": n, "Predictors (k)": k,
        "Event rate": round(ev_rate, 4), "OR": round(or_val, 3),
        "\u03b1": alpha, "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("logistic", label="Logistic Regression (OR)",
   params=[{"name": "k", "label": "Number of predictors (k)", "kind": "number",
            "default": 3, "min": 1, "max": 50, "step": 1},
           {"name": "event_rate", "label": "Baseline event rate", "kind": "number",
            "default": 0.20, "min": 0.01, "max": 0.99, "step": 0.01},
           {"name": "or", "label": "Odds ratio to detect", "kind": "number",
            "default": 2.0, "min": 1.01, "max": 100, "step": 0.1},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_logistic)


# ── 10. Chi-square goodness-of-fit ────────────────────────────────────────

def _chisq(mode, p):
    from statsmodels.stats.power import GofChisquarePower
    w, alpha, power = p["effect_size"], p["alpha"], p["power"]
    df = p["df"]
    solver = GofChisquarePower()
    raw = _solve_with_mode(solver, mode, effect_size=w, nobs=p.get("n_total"),
                           alpha=alpha, power=power, n_bins=df + 1)
    if mode == "A Priori":
        n = int(np.ceil(raw))
        expl = (f"Required N = {n} for chi-square GOF (df = {df}) "
                f"to detect w = {w:.3f} with \u03b1 = {alpha}, power = {power}.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for chi-square GOF with N = {n}, df = {df}, "
                f"w = {w:.3f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, None, {
        "Test": "Chi-square GOF", "N": n, "df": df,
        "Effect size (w)": round(w, 4), "\u03b1": alpha,
        "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("chisq", label="Chi-Square Goodness-of-Fit",
   params=[{"name": "effect_size", "label": "Effect size (w)", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 2.0, "step": 0.01},
           {"name": "df", "label": "Degrees of freedom", "kind": "number",
            "default": 2, "min": 1, "max": 100, "step": 1},
           _N, _ALPHA, _POWER, _DROPOUT], compute=_chisq)


# ── 11. Mann-Whitney U ───────────────────────────────────────────────────

def _mannwhitney(mode, p):
    from statsmodels.stats.power import NormalIndPower
    p_prob = p["effect_size"]
    are = p.get("are", 0.86)
    d_mw = np.sqrt(12) * (p_prob - 0.5)
    alpha, power = p["alpha"], p["power"]
    solver = NormalIndPower()
    raw = _solve_with_mode(solver, mode, effect_size=abs(d_mw),
                           nobs=p.get("n_total"), alpha=alpha, power=power,
                           nobs_name="nobs1", alternative=p["alternative"])
    if mode == "A Priori":
        n = max(int(np.ceil(raw / are)), 2)
        expl = (f"Required n per group for Mann-Whitney U (Pr(x>y) = {p_prob:.3f}) "
                f"with \u03b1 = {alpha}, power = {power}, ARE = {are:.3f}.")
    else:
        n = p.get("n_total", 0)
        expl = (f"Power analysis for Mann-Whitney U with n = {n}, "
                f"Pr(x>y) = {p_prob:.3f}, \u03b1 = {alpha}.")
    return _pack(mode, expl, None, {
        "Test": "Mann-Whitney U", "n per group": n,
        "Pr(x>y)": round(p_prob, 4), "\u03b1": alpha,
        "Power": round(raw if mode == "Post Hoc" else power, 4),
    })


_t("mannwhitney", label="Mann-Whitney U Test",
   params=[{"name": "effect_size", "label": "Pr(X > Y)", "kind": "number",
            "default": 0.65, "min": 0.501, "max": 0.999, "step": 0.01},
           {"name": "are", "label": "ARE (asymptotic relative efficiency)", "kind": "number",
            "default": 0.86, "min": 0.1, "max": 1.0, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_mannwhitney)


# ── 12. Log-rank test ─────────────────────────────────────────────────────

def _logrank(mode, p):
    hr, alpha, power = p["hr"], p["alpha"], p["power"]
    ev_frac = p.get("event_fraction", 0.5)
    ratio = p.get("ratio", 1.0)
    log_hr = np.log(hr)
    if abs(log_hr) > 0:
        n_events = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 / log_hr ** 2
        n_total = int(np.ceil(n_events / ev_frac))
    else:
        n_total = 0
    n1 = int(np.ceil(n_total / (1 + ratio)))
    n2 = n_total - n1
    expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for log-rank test "
            f"to detect HR = {hr:.2f} with event fraction = {ev_frac:.2f}, "
            f"\u03b1 = {alpha}, power = {power}. Events needed: {int(np.ceil(n_events))}.")
    return _pack(mode, expl, None, {
        "Test": "Log-rank test", "N": n_total, "Events": int(np.ceil(n_events)),
        "HR": round(hr, 3), "Event fraction": round(ev_frac, 3),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("logrank", label="Log-Rank Test (Survival)",
   params=[{"name": "hr", "label": "Hazard ratio to detect", "kind": "number",
            "default": 1.5, "min": 1.01, "max": 10, "step": 0.05},
           {"name": "event_fraction", "label": "Expected event fraction", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 1.0, "step": 0.01},
           {"name": "ratio", "label": "Allocation ratio n\u2082/n\u2081", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _ALPHA, _POWER], compute=_logrank)


# ── 13. Cox regression ────────────────────────────────────────────────────

def _cox(mode, p):
    hr, k, sd_x = p["hr"], p["k"], p["sd_x"]
    r2_x, ev_rate = p["r2_x"], p["event_rate"]
    alpha, power = p["alpha"], p["power"]
    log_hr = np.log(hr)
    var_denom = (sd_x ** 2) * (log_hr ** 2) * (1 - r2_x)
    if var_denom > 0:
        n_events = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 / var_denom
        n_events = max(n_events, 10 * k)
        n_total = int(np.ceil(n_events / ev_rate))
    else:
        n_total = 0
        n_events = 0
    expl = (f"Required N = {n_total} for Cox regression with {k} predictor(s) "
            f"to detect HR = {hr:.2f} (SD = {sd_x:.1f}, R\u00b2 = {r2_x:.2f}) "
            f"with \u03b1 = {alpha}, power = {power}, event rate = {ev_rate:.2f}. "
            f"Events needed: {int(np.ceil(n_events))}.")
    return _pack(mode, expl, None, {
        "Test": "Cox Regression", "N": n_total, "Events": int(np.ceil(n_events)),
        "HR": round(hr, 3), "Predictors": k, "Event rate": round(ev_rate, 3),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("cox", label="Cox Proportional Hazards",
   params=[{"name": "hr", "label": "Hazard ratio", "kind": "number",
            "default": 1.5, "min": 1.01, "max": 10, "step": 0.05},
           {"name": "k", "label": "Number of predictors", "kind": "number",
            "default": 3, "min": 1, "max": 50, "step": 1},
           {"name": "sd_x", "label": "SD of predictor X", "kind": "number",
            "default": 1.0, "min": 0.01, "max": 10, "step": 0.1},
           {"name": "r2_x", "label": "R\u00b2 of X with other predictors", "kind": "number",
            "default": 0.2, "min": 0.0, "max": 0.99, "step": 0.01},
           {"name": "event_rate", "label": "Event rate", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 1.0, "step": 0.01},
           _ALPHA, _POWER], compute=_cox)


# ── 14. Equivalence / TOST ────────────────────────────────────────────────

def _equiv(mode, p):
    from statsmodels.stats.power import NormalIndPower
    margin = p["margin"]
    exp_diff = p.get("expected_diff", 0)
    sd = p.get("sd", 1.0)
    ratio = p.get("ratio", 1.0)
    alpha, power = p["alpha"], p["power"]
    d_e = margin - abs(exp_diff)
    if d_e > 0:
        es_e = d_e / sd
        n1 = int(np.ceil(NormalIndPower().solve_power(
            effect_size=es_e, alpha=alpha, power=power,
            ratio=ratio, alternative="larger")))
        n2 = int(np.ceil(n1 * ratio))
        n_total = n1 + n2
    else:
        n_total, n1, n2 = 0, 0, 0
    expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for TOST "
            f"with margin = {margin:.2f}, expected diff = {exp_diff:.2f}, "
            f"SD = {sd:.1f}, \u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Equivalence (TOST)", "N": n_total,
        "n\u2081": n1, "n\u2082": n2, "Margin": margin,
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("equiv", label="Equivalence / TOST",
   params=[{"name": "margin", "label": "Equivalence margin (\u03b4)", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 5, "step": 0.01},
           {"name": "expected_diff", "label": "Expected true difference", "kind": "number",
            "default": 0.0, "min": 0.0, "max": 5, "step": 0.01},
           {"name": "sd", "label": "Common SD", "kind": "number",
            "default": 1.0, "min": 0.01, "max": 100, "step": 0.1},
           _ALPHA, _POWER,
           {"name": "ratio", "label": "Allocation ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1}], compute=_equiv)


# ── 15. Repeated-measures ANOVA ───────────────────────────────────────────

def _rm_anova(mode, p):
    from statsmodels.stats.power import FTestAnovaPower
    f_eff, alpha, power = p["effect_size"], p["alpha"], p["power"]
    k, m, rho, eps = p["k"], p["m"], p["rho"], p["epsilon"]
    solver = FTestAnovaPower()
    n_base = solver.solve_power(effect_size=f_eff, alpha=alpha, power=power, k_groups=k)
    deff = (1 + (m - 1) * rho) / m
    n_adj = int(np.ceil(n_base * deff * k / (k * eps * (m - 1) / (m * (k - 1)))))
    n_adj = max(n_adj, int(np.ceil(n_base)))
    n_total = n_adj * k
    expl = (f"Required n = {n_adj} per group ({k} groups, N = {n_total}) for RM-ANOVA "
            f"with {m} measurements, \u03c1 = {rho:.2f}, \u03b5 = {eps:.2f}, "
            f"Cohen\u2019s f = {f_eff:.3f}, \u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Repeated-Measures ANOVA", "Groups": k, "Measurements": m,
        "Per group (n)": n_adj, "N": n_total,
        "\u03c1": round(rho, 3), "\u03b5": round(eps, 3),
        "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
        "Power": round(power, 4),
    })


_t("rm_anova", label="Repeated-Measures ANOVA",
   params=[_EFFECT_F,
           {"name": "k", "label": "Number of groups", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "m", "label": "Number of measurements", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "rho", "label": "ICC (\u03c1)", "kind": "number",
            "default": 0.5, "min": 0.0, "max": 0.99, "step": 0.01},
           {"name": "epsilon", "label": "Greenhouse-Geisser \u03b5", "kind": "number",
            "default": 0.75, "min": 0.1, "max": 1.0, "step": 0.01},
           _ALPHA, _POWER, _DROPOUT], compute=_rm_anova)


# ── 16. Two-way ANOVA ─────────────────────────────────────────────────────

def _twoway_anova(mode, p):
    from statsmodels.stats.power import FTestAnovaPower
    alpha, power = p["alpha"], p["power"]
    rows, cols = p["rows"], p["cols"]
    focus = p["focus"]
    if focus == "A":
        f_use, k_use = p["f_a"], rows
    elif focus == "B":
        f_use, k_use = p["f_b"], cols
    else:
        f_use, k_use = p["f_ab"], rows * cols
    solver = FTestAnovaPower()
    n_cell = int(np.ceil(solver.solve_power(effect_size=f_use, alpha=alpha,
                                            power=power, k_groups=k_use)))
    n_total = n_cell * rows * cols
    expl = (f"Required n = {n_cell} per cell ({rows}\u00d7{cols} design, "
            f"N = {n_total}) for two-way ANOVA focus on {focus}, "
            f"Cohen\u2019s f = {f_use:.3f}, \u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
        "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
        "Cohen\u2019s f": round(f_use, 4), "\u03b1": alpha,
        "Power": round(power, 4),
    })


_t("twoway_anova", label="Two-Way ANOVA",
   params=[{"name": "f_a", "label": "Cohen\u2019s f (Effect A)", "kind": "number",
            "default": 0.25, "min": 0.001, "max": 5, "step": 0.01},
           {"name": "f_b", "label": "Cohen\u2019s f (Effect B)", "kind": "number",
            "default": 0.25, "min": 0.001, "max": 5, "step": 0.01},
           {"name": "f_ab", "label": "Cohen\u2019s f (A\u00d7B interaction)", "kind": "number",
            "default": 0.10, "min": 0.001, "max": 5, "step": 0.01},
           {"name": "rows", "label": "Levels of Factor A (rows)", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "cols", "label": "Levels of Factor B (cols)", "kind": "number",
            "default": 2, "min": 2, "max": 50, "step": 1},
           {"name": "focus", "label": "Focus effect", "kind": "select",
            "default": "A", "options": [
                {"value": "A", "label": "Main Effect A"},
                {"value": "B", "label": "Main Effect B"},
                {"value": "AB", "label": "Interaction A\u00d7B"},
            ]},
           _ALPHA, _POWER, _DROPOUT], compute=_twoway_anova)


# ── 17. ROC / AUC ────────────────────────────────────────────────────────

def _roc_auc(mode, p):
    auc, null_auc = p["auc"], p["null_auc"]
    ratio = p.get("ratio", 1.0)
    alpha, power = p["alpha"], p["power"]
    v_auc = auc * (1 - auc) + (ratio - 1) * (auc / (2 - auc) - auc ** 2) / (1 + ratio)
    delta = auc - null_auc
    if delta > 0:
        n_cases = int(np.ceil((norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 * v_auc / delta ** 2))
        n_controls = int(np.ceil(n_cases * ratio))
    else:
        n_cases, n_controls = 0, 0
    n_total = n_cases + n_controls
    expl = (f"Required N = {n_total} (cases = {n_cases}, controls = {n_controls}) for "
            f"ROC/AUC to detect AUC = {auc:.3f} (null = {null_auc:.1f}) "
            f"with case:control ratio = {ratio:.2f}, \u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "ROC / AUC", "Cases": n_cases, "Controls": n_controls,
        "N": n_total, "AUC": round(auc, 4), "Null AUC": null_auc,
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("roc_auc", label="ROC / AUC Analysis",
   params=[{"name": "auc", "label": "Expected AUC", "kind": "number",
            "default": 0.75, "min": 0.501, "max": 0.999, "step": 0.01},
           {"name": "null_auc", "label": "Null AUC", "kind": "number",
            "default": 0.5, "min": 0.5, "max": 0.9, "step": 0.01},
           {"name": "ratio", "label": "Controls / Cases ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _ALPHA, _POWER], compute=_roc_auc)


# ── 18. Kappa ─────────────────────────────────────────────────────────────

def _kappa(mode, p):
    kappa, null_kappa = p["kappa"], p["null_kappa"]
    raters, cats = p["raters"], p["categories"]
    alpha, power = p["alpha"], p["power"]
    dk = kappa - null_kappa
    if dk > 0:
        n = int(np.ceil((norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 *
                        null_kappa * (1 - null_kappa) / dk ** 2))
        n = max(n, raters * cats * 5)
    else:
        n = 0
    expl = (f"Required N = {n} for Cohen\u2019s \u03ba with {raters} rater(s), "
            f"{cats} categories, expected \u03ba = {kappa:.3f}, null \u03ba = {null_kappa:.2f}, "
            f"\u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Cohen\u2019s Kappa", "N": n, "Raters": raters, "Categories": cats,
        "\u03ba": round(kappa, 4), "Null \u03ba": round(null_kappa, 4),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("kappa", label="Cohen\u2019s Kappa (Agreement)",
   params=[{"name": "kappa", "label": "Expected \u03ba", "kind": "number",
            "default": 0.7, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "null_kappa", "label": "Null \u03ba\u2080", "kind": "number",
            "default": 0.0, "min": 0.0, "max": 0.5, "step": 0.01},
           {"name": "raters", "label": "Number of raters", "kind": "number",
            "default": 2, "min": 2, "max": 20, "step": 1},
           {"name": "categories", "label": "Number of categories", "kind": "number",
            "default": 3, "min": 2, "max": 20, "step": 1},
           _ALPHA, _POWER], compute=_kappa)


# ── 19. Cluster RCT ───────────────────────────────────────────────────────

def _cluster_rct(mode, p):
    from statsmodels.stats.power import TTestIndPower
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    icc, cm = p["icc"], p["cluster_size"]
    ratio = p.get("ratio", 1.0)
    deff = 1 + (cm - 1) * icc
    solver = TTestIndPower()
    n1_ind = int(np.ceil(solver.solve_power(effect_size=d, alpha=alpha, power=power,
                                            ratio=ratio, alternative=p["alternative"])))
    n1 = int(np.ceil(n1_ind * deff))
    n1 = int(np.ceil(n1 / cm)) * cm
    n2 = int(np.ceil(n1 * ratio))
    n_total = n1 + n2
    c1 = int(np.ceil(n1 / cm))
    c2 = int(np.ceil(n2 / cm))
    expl = (f"Required N = {n_total} ({c1}+{c2} clusters, m = {cm}, ICC = {icc:.3f}, "
            f"DEFF = {deff:.2f}) for cluster RCT to detect d = {d:.3f}, "
            f"\u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Cluster RCT", "N": n_total, "Clusters": f"{c1}+{c2}",
        "Cluster size": cm, "ICC": round(icc, 4), "DEFF": round(deff, 3),
        "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
        "Power": round(power, 4),
    })


_t("cluster_rct", label="Cluster Randomised Trial",
   params=[_EFFECT_D,
           {"name": "icc", "label": "Intraclass correlation (ICC)", "kind": "number",
            "default": 0.05, "min": 0.0, "max": 0.99, "step": 0.005},
           {"name": "cluster_size", "label": "Cluster size (m)", "kind": "number",
            "default": 20, "min": 2, "max": 500, "step": 1},
           _ALPHA, _POWER, _ALT,
           {"name": "ratio", "label": "Allocation ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1}], compute=_cluster_rct)


# ── 20. Precision (CI width) ──────────────────────────────────────────────

def _precision(mode, p):
    hw, cl = p["half_width"], p["conf_level"]
    ca = 1 - cl / 100
    ptype = p["param_type"]
    if ptype == "Mean":
        sd = p["sd"]
        n_total = int(np.ceil((norm.ppf(1 - ca / 2) * sd / hw) ** 2))
        n_total = max(n_total, 3)
        for _ in range(20):
            from scipy.stats import t as t_dist
            tv = t_dist.ppf(1 - ca / 2, df=n_total - 1)
            nn = int(np.ceil((tv * sd / hw) ** 2))
            nn = max(nn, 3)
            if nn == n_total:
                break
            n_total = nn
        expl = (f"Required N = {n_total} for estimating a mean with "
                f"{cl:.0f}% CI half-width = {hw:.2f}, \u03c3 = {sd:.2f}.")
    else:
        prop = p["prop"]
        n_total = int(np.ceil(norm.ppf(1 - ca / 2) ** 2 * prop * (1 - prop) / hw ** 2))
        n_total = max(n_total, 3)
        expl = (f"Required N = {n_total} for estimating a proportion with "
                f"{cl:.0f}% CI half-width = {hw:.2f}, p = {prop:.3f}.")
    return _pack(mode, expl, None, {
        "Test": "Precision / CI Width", "N": n_total,
        "Parameter": ptype, "Half-width": hw,
        "Confidence level": f"{cl:.0f}%", "\u03b1": round(ca, 4),
    })


_t("precision", label="Sample Size for Precision (CI Width)",
   params=[{"name": "half_width", "label": "CI half-width (w)", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 10, "step": 0.01},
           {"name": "conf_level", "label": "Confidence level (%)", "kind": "number",
            "default": 95, "min": 50, "max": 99.9, "step": 0.5},
           {"name": "param_type", "label": "Parameter type", "kind": "select",
            "default": "Mean", "options": [
                {"value": "Mean", "label": "Mean"},
                {"value": "Proportion", "label": "Proportion"},
            ]},
           {"name": "sd", "label": "SD (\u03c3)", "kind": "number",
            "default": 1.0, "min": 0.01, "max": 100, "step": 0.1},
           {"name": "prop", "label": "Proportion (p)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01}],
   compute=_precision)


# ── 21. Pilot study ───────────────────────────────────────────────────────

def _pilot(mode, p):
    method = p["method"]
    if method == "Rule of thumb":
        n = p.get("n_per_group", 12)
    elif method == "Precision-based":
        hw, cl = p["half_width"], p["conf_level"]
        ca = 1 - cl / 100
        if p["param_type"] == "Mean":
            sd = p["sd"]
            n = int(np.ceil((norm.ppf(1 - ca / 2) * sd / hw) ** 2))
        else:
            prop = p["prop"]
            n = int(np.ceil(norm.ppf(1 - ca / 2) ** 2 * prop * (1 - prop) / hw ** 2))
        n = max(n, 5)
    else:
        main_n = p["main_n"]
        fraction = p["fraction"]
        n = max(int(np.ceil(main_n * fraction)), 5)
    expl = (f"Pilot study: N = {n} per group using '{method}' method. "
            f"For estimating parameters for a future definitive trial.")
    return _pack(mode, expl, None, {
        "Test": "Pilot Study", "N per group": n, "Method": method,
    })


_t("pilot", label="Pilot / Feasibility Study",
   params=[{"name": "method", "label": "Method", "kind": "select",
            "default": "Rule of thumb", "options": [
                {"value": "Rule of thumb", "label": "Rule of thumb"},
                {"value": "Precision-based", "label": "Precision-based"},
                {"value": "Fraction of main", "label": "Fraction of main trial"},
            ]},
           {"name": "n_per_group", "label": "N per group (rule of thumb)", "kind": "number",
            "default": 12, "min": 1, "max": 200, "step": 1},
           {"name": "half_width", "label": "CI half-width", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 10, "step": 0.01},
           {"name": "conf_level", "label": "Confidence level (%)", "kind": "number",
            "default": 95, "min": 50, "max": 99.9, "step": 0.5},
           {"name": "param_type", "label": "Parameter type", "kind": "select",
            "default": "Mean", "options": [
                {"value": "Mean", "label": "Mean"},
                {"value": "Proportion", "label": "Proportion"},
            ]},
           {"name": "sd", "label": "SD", "kind": "number",
            "default": 1.0, "min": 0.01, "max": 100, "step": 0.1},
           {"name": "prop", "label": "Proportion", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "main_n", "label": "Main trial N per group", "kind": "number",
            "default": 200, "min": 10, "max": 100000, "step": 10},
           {"name": "fraction", "label": "Fraction of main trial", "kind": "number",
            "default": 0.1, "min": 0.01, "max": 1.0, "step": 0.01}],
   compute=_pilot)


# ── 22. Wilcoxon signed-rank ──────────────────────────────────────────────

def _wilcoxon_sr(mode, p):
    from statsmodels.stats.power import NormalIndPower
    p_prob, are = p["effect_size"], p["are"]
    d_wsr = np.sqrt(3) * (p_prob - 0.5) * 2
    alpha, power = p["alpha"], p["power"]
    n_raw = NormalIndPower().solve_power(effect_size=abs(d_wsr), alpha=alpha,
                                         power=power, alternative=p["alternative"])
    n = int(np.ceil(n_raw / are))
    expl = (f"Required n = {n} for Wilcoxon signed-rank test "
            f"to detect Pr(pos) = {p_prob:.3f} with \u03b1 = {alpha}, "
            f"power = {power}, ARE = {are:.3f}.")
    return _pack(mode, expl, None, {
        "Test": "Wilcoxon Signed-Rank", "n": n,
        "Pr(pos)": round(p_prob, 4), "ARE": round(are, 4),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("wilcoxon_sr", label="Wilcoxon Signed-Rank Test",
   params=[{"name": "effect_size", "label": "Pr(positive difference)", "kind": "number",
            "default": 0.65, "min": 0.501, "max": 0.999, "step": 0.01},
           {"name": "are", "label": "ARE (asymptotic relative efficiency)", "kind": "number",
            "default": 0.955, "min": 0.1, "max": 1.0, "step": 0.005},
           _ALPHA, _POWER, _ALT], compute=_wilcoxon_sr)


# ── 23. Kruskal-Wallis ────────────────────────────────────────────────────

def _kruskal(mode, p):
    from statsmodels.stats.power import FTestAnovaPower
    f_eff, k = p["effect_size"], p["k_groups"]
    are = p.get("are", 0.955)
    alpha, power = p["alpha"], p["power"]
    n_base = FTestAnovaPower().solve_power(effect_size=f_eff, alpha=alpha,
                                           power=power, k_groups=k)
    n = int(np.ceil(n_base / are))
    n_total = n * k
    expl = (f"Required n = {n} per group ({k} groups, N = {n_total}) for "
            f"Kruskal-Wallis to detect f = {f_eff:.3f} with \u03b1 = {alpha}, "
            f"power = {power}. ARE = {are:.3f} (inflated by {1/are:.2f}\u00d7 vs ANOVA).")
    return _pack(mode, expl, None, {
        "Test": "Kruskal-Wallis", "Groups": k, "Per group": n, "N": n_total,
        "Cohen\u2019s f": round(f_eff, 4), "ARE": round(are, 4),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("kruskal", label="Kruskal-Wallis Test",
   params=[_EFFECT_F,
           {"name": "k_groups", "label": "Number of groups", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "are", "label": "ARE", "kind": "number",
            "default": 0.955, "min": 0.1, "max": 1.0, "step": 0.005},
           _ALPHA, _POWER, _DROPOUT], compute=_kruskal)


# ── 24. Friedman ──────────────────────────────────────────────────────────

def _friedman(mode, p):
    from statsmodels.stats.power import FTestAnovaPower
    k, m, w, are = p["k"], p["m"], p["w"], p["are"]
    alpha, power = p["alpha"], p["power"]
    f_fr = np.sqrt(w / (1 - w)) if w < 1 else 0
    n_base = FTestAnovaPower().solve_power(effect_size=f_fr, alpha=alpha,
                                           power=power, k_groups=k)
    n = int(np.ceil(n_base * m / are))
    n_total = n * k
    expl = (f"Required n = {n} per group ({k} groups, N = {n_total}) for "
            f"Friedman test with {m} measurements, Kendall\u2019s W = {w:.3f}, "
            f"\u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Friedman Test", "Groups": k, "Measurements": m,
        "Per group": n, "N": n_total, "Kendall\u2019s W": round(w, 4),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("friedman", label="Friedman Test",
   params=[{"name": "k", "label": "Number of groups", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "m", "label": "Number of measurements", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "w", "label": "Expected Kendall\u2019s W", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "are", "label": "ARE", "kind": "number",
            "default": 0.955, "min": 0.1, "max": 1.0, "step": 0.005},
           _ALPHA, _POWER], compute=_friedman)


# ── 25. McNemar ───────────────────────────────────────────────────────────

def _mcnemar(mode, p):
    p_b, p_c = p["p_b"], p["p_c"]
    alpha, power = p["alpha"], p["power"]
    dm = abs(p_b - p_c)
    pdisc = p_b + p_c
    if dm > 0 and pdisc > 0:
        n = int(np.ceil((norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 * pdisc / dm ** 2))
    else:
        n = 0
    expl = (f"Required pairs N = {n} for McNemar\u2019s test "
            f"to detect discordant proportions p\u2099 = {p_b:.3f}, p\u2099 = {p_c:.3f} "
            f"with \u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "McNemar\u2019s Test", "Pairs (N)": n,
        "p\u2099": round(p_b, 4), "p\u2099": round(p_c, 4),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("mcnemar", label="McNemar\u2019s Test",
   params=[{"name": "p_b", "label": "Discordant prop. (B\u2192C)", "kind": "number",
            "default": 0.15, "min": 0.001, "max": 0.99, "step": 0.01},
           {"name": "p_c", "label": "Discordant prop. (C\u2192B)", "kind": "number",
            "default": 0.05, "min": 0.001, "max": 0.99, "step": 0.01},
           _ALPHA, _POWER, _ALT], compute=_mcnemar)


# ── 26. Fisher exact ──────────────────────────────────────────────────────

def _fisher(mode, p):
    from statsmodels.stats.proportion import proportion_effectsize
    from statsmodels.stats.power import NormalIndPower
    p1, p2, ratio = p["p1"], p["p2"], p.get("ratio", 1.0)
    are = p.get("are", 0.833)
    alpha, power = p["alpha"], p["power"]
    d = abs(proportion_effectsize(p2, p1))
    n1 = int(np.ceil(NormalIndPower().solve_power(
        effect_size=d, alpha=alpha, power=power,
        ratio=ratio, alternative=p["alternative"]) / are))
    n2 = int(np.ceil(n1 * ratio))
    n_total = n1 + n2
    expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for Fisher\u2019s exact test "
            f"to detect difference between {p1:.3f} and {p2:.3f} "
            f"with \u03b1 = {alpha}, power = {power}, ratio = {ratio:.2f}, ARE = {are:.3f}.")
    return _pack(mode, expl, None, {
        "Test": "Fisher\u2019s Exact", "N": n_total,
        "n\u2081": n1, "n\u2082": n2, "p\u2081": p1, "p\u2082": p2,
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("fisher", label="Fisher\u2019s Exact Test",
   params=[{"name": "p1", "label": "Proportion group 1", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "p2", "label": "Proportion group 2", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "ratio", "label": "Allocation ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           {"name": "are", "label": "ARE", "kind": "number",
            "default": 0.833, "min": 0.1, "max": 1.0, "step": 0.005},
           _ALPHA, _POWER, _ALT], compute=_fisher)


# ── 27. MANOVA ────────────────────────────────────────────────────────────

def _manova(mode, p):
    k, dv, f2, rho = p["k_groups"], p["dv"], p["f2"], p["rho"]
    alpha, power = p["alpha"], p["power"]
    u = dv
    v_num = k - 1
    n_total = None
    for n_try in range(k * dv + 2, 5000):
        v_den = n_try - k - dv
        if v_den <= 0:
            continue
        s_val = min(u, v_num)
        df1 = u * v_num
        df2 = s_val * (v_den - dv + 1) + 4
        ncp = f2 * n_try * (1 - rho)
        from scipy.stats import ncf as ncf, f as f_dist
        f_crit = f_dist.ppf(1 - alpha, df1, df2)
        p_cur = 1 - ncf.cdf(f_crit, df1, df2, ncp)
        if p_cur >= power:
            n_total = n_try
            break
    n_total = n_total or 0
    n_per_g = int(np.ceil(n_total / k))
    n_total = n_per_g * k
    expl = (f"Required N = {n_total} ({k} groups, {dv} DVs) for MANOVA "
            f"with f\u00b2 = {f2:.4f}, \u03c1 = {rho:.2f}, "
            f"\u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
        "f\u00b2": round(f2, 4), "\u03c1": round(rho, 3),
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("manova", label="MANOVA",
   params=[{"name": "k_groups", "label": "Number of groups", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "dv", "label": "Number of DVs", "kind": "number",
            "default": 3, "min": 2, "max": 20, "step": 1},
           {"name": "f2", "label": "Effect size f\u00b2 (V)", "kind": "number",
            "default": 0.05, "min": 0.001, "max": 1.0, "step": 0.005},
           {"name": "rho", "label": "Avg correlation among DVs", "kind": "number",
            "default": 0.3, "min": 0.0, "max": 0.99, "step": 0.01},
           _ALPHA, _POWER], compute=_manova)


# ── 28. Binomial exact ────────────────────────────────────────────────────

def _binomial(mode, p):
    from scipy.stats import binom
    p0, p1 = p["p0"], p["p1"]
    alpha, power = p["alpha"], p["power"]
    n = None
    if p0 != p1:
        for n_try in range(3, 10000):
            if p["alternative"] == "two-sided":
                clo = binom.ppf(alpha / 2, n_try, p0)
                chi = binom.ppf(1 - alpha / 2, n_try, p0)
                pp = binom.cdf(chi, n_try, p1) - binom.cdf(clo - 1, n_try, p1)
            elif p1 > p0:
                crit = binom.ppf(1 - alpha, n_try, p0)
                pp = 1 - binom.cdf(crit - 1, n_try, p1)
            else:
                crit = binom.ppf(alpha, n_try, p0)
                pp = binom.cdf(crit, n_try, p1)
            if pp >= power:
                n = n_try
                break
    n = n or 0
    expl = (f"Required N = {n} for binomial exact test "
            f"to detect \u03c0\u2081 = {p1:.3f} vs \u03c0\u2080 = {p0:.3f} "
            f"with \u03b1 = {alpha}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Binomial Exact", "N": n, "\u03c0\u2080": p0, "\u03c0\u2081": p1,
        "\u03b1": alpha, "Power": round(power, 4),
    })


_t("binomial", label="Binomial Exact Test",
   params=[{"name": "p0", "label": "Null proportion (\u03c0\u2080)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "p1", "label": "Alternative proportion (\u03c0\u2081)", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           _ALPHA, _POWER, _ALT], compute=_binomial)


# ── Spec ──────────────────────────────────────────────────────────────────

def _build_spec():
    types = {}
    for tid, tdef in _TYPES.items():
        types[tid] = {
            "label": tdef["label"],
            "params": tdef["params"],
            "modes": tdef["modes"],
            "solve_for": {m: _solve_for(m) for m in tdef["modes"]},
        }
    return {
        "meta": {
            "label": "Power & Sample Size Calculator",
            "description": "A priori, post-hoc, sensitivity, criterion, and compromise power analysis for 28 statistical tests.",
        },
        "types": types,
        "modes": {
            "A Priori": "A Priori (Find Sample Size)",
            "Post Hoc": "Post Hoc (Find Power)",
            "Sensitivity": "Sensitivity (Find Effect Size)",
            "Criterion": "Criterion (Find Alpha)",
            "Compromise": "Compromise (Find Optimal \u03b1 given \u03b2/\u03b1 cost ratio)",
        },
        "common": [_ALPHA, _POWER, _ALT, _DROPOUT],
    }


SPEC = _build_spec()


# ── Result packer ──────────────────────────────────────────────────────────

def _pack(mode, explanation, formula, summary_dict):
    blocks = []
    blocks.append(text(f"**{explanation}**"))
    cols = [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}]
    data = [[k, str(v)] for k, v in summary_dict.items()]
    blocks.append(table("Summary", cols, data))
    if formula:
        blocks.append(text(f"**Formula:** {formula}"))
    if mode == "A Priori":
        n_val = summary_dict.get("N") or summary_dict.get("n") or summary_dict.get("Pairs (N)")
        if n_val:
            blocks.append(info(f"Recommended total sample size: **{n_val}**"))
    return result("power", "Power Analysis", blocks, syntax="")


# ── Calculator entry point ────────────────────────────────────────────────

def power_calculate(params: dict) -> dict:
    type_id = params.get("type")
    mode = params.get("mode", "A Priori")
    if type_id not in _TYPES:
        return result("power", "Power Analysis",
                      [warning(f"Unknown test type: {type_id!r}")], syntax="")
    try:
        return _TYPES[type_id]["compute"](mode, params)
    except Exception as exc:
        return result("power", "Power Analysis",
                      [warning(f"Computation failed: {exc}")], syntax="")


# ── Self-register ─────────────────────────────────────────────────────────

from calculators import register  # noqa: E402
register("power", SPEC, power_calculate)

"""Power and sample size: calculators added from the additions backlog (now docs/ROADMAP.md)
(P-01, P-03, P-04, P-07, P-08, P-09).

Each calculator is described once in ``GENERIC`` (its power at N, its sample
size, the effect solved in Sensitivity mode and its assumptions); ``_run`` turns
that description into the A Priori / Post Hoc / Sensitivity / Criterion results,
and ``calculators.power`` routes its power curve, sensitivity table, MDE and
rounding helpers here.  Kernels live in ``power_core``; the references each one
is checked against are in ``tests_auto/test_power_extra.py``.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np
from scipy.stats import norm

from calculators import power_core as core

# ── shared parameter definitions ─────────────────────────────────────────

_N = {"name": "n_total", "label": "Total sample size (N)", "kind": "number",
      "default": 100, "min": 2, "max": 1000000, "step": 1}
_ALPHA = {"name": "alpha", "label": "Significance level (α)", "kind": "number",
          "default": 0.05, "min": 0.0001, "max": 0.5, "step": 0.005}
_ALPHA_ONE = {"name": "alpha", "label": "One-sided significance level (α)", "kind": "number",
              "default": 0.025, "min": 0.0001, "max": 0.5, "step": 0.005,
              "help": "Non-inferiority and equivalence tests are one-sided; 0.025 matches a two-sided 0.05."}
_POWER = {"name": "power", "label": "Statistical power (1−β)", "kind": "number",
          "default": 0.80, "min": 0.01, "max": 0.999, "step": 0.01}
_RATIO = {"name": "ratio", "label": "Allocation ratio (group 2 : group 1)", "kind": "number",
          "default": 1.0, "min": 0.1, "max": 10, "step": 0.1}
_DROPOUT = {"name": "dropout_rate", "label": "Expected dropout / attrition rate",
            "kind": "number", "default": 0.0, "min": 0.0, "max": 0.5, "step": 0.01,
            "help": "The required sample size is inflated by 1/(1−rate)."}


def _select(name, label, default, options, **kw):
    return {"name": name, "label": label, "kind": "select", "default": default,
            "options": [{"value": v, "label": lab} for v, lab in options], **kw}


def _num(name, label, default, lo, hi, step, **kw):
    return {"name": name, "label": label, "kind": "number", "default": default,
            "min": lo, "max": hi, "step": step, **kw}


def _f(p, key, default):
    v = p.get(key, default)
    return float(default if v is None else v)


# ── P-01: survival non-inferiority / equivalence (HR margin) ─────────────

def _sm_norm(p):
    """(hr, margin) oriented so the margin is above 1 (mirrored when below)."""
    hr, m = _f(p, "hr", 1.0), _f(p, "margin", 1.3)
    if hr <= 0 or m <= 0 or m == 1:
        raise ValueError("The hazard ratio and the margin must be positive, and the margin different from 1.")
    return (1 / hr, 1 / m) if m < 1 else (hr, m)


def _sm_design(p):
    return "equivalence" if str(p.get("design", "noninferiority")).startswith("equiv") else "noninferiority"


def _sm_prob(p):
    hr, _ = _sm_norm(p)
    hr_orig = _f(p, "hr", 1.0)
    med, acc, fu = _f(p, "median0", 12.0), _f(p, "accrual", 12.0), _f(p, "follow_up", 18.0)
    if med <= 0 or acc < 0 or fu <= 0:
        raise ValueError("Median survival and follow-up must be positive; accrual must not be negative.")
    return core.hr_margin_pooled_event_probability(hr_orig, med, acc, fu, _f(p, "ratio", 1.0))


def _sm_power(p, n, alpha):
    hr, m = _sm_norm(p)
    return core.hr_margin_power_events(hr, m, n * _sm_prob(p), _f(p, "ratio", 1.0), alpha, _sm_design(p))


def _sm_n(p, alpha, power):
    hr, m = _sm_norm(p)
    r = _f(p, "ratio", 1.0)
    e = core.hr_margin_events_for_power(hr, m, r, alpha, power, _sm_design(p))
    if e is None:
        return None
    return core._two_group_total(lambda n: _sm_power(p, n, alpha), e / _sm_prob(p), r, power)


def _sm_summary(p, n):
    hr, m = _sm_norm(p)
    r = _f(p, "ratio", 1.0)
    prob = _sm_prob(p)
    design = _sm_design(p)
    out = {"Test": "Survival " + ("equivalence (TOST)" if design == "equivalence" else "non-inferiority"),
           "True HR": _f(p, "hr", 1.0), "Margin": _f(p, "margin", 1.3)}
    if design == "equivalence":
        out["Equivalence range"] = f"{1 / m:.3f} to {m:.3f}"
    out["P(event)"] = round(prob, 4)
    if n:
        out["Expected events"] = round(n * prob, 1)
    return out


def _sm_range(p):
    hr, _ = _sm_norm(p)
    lo = max(hr, 1 / hr) if _sm_design(p) == "equivalence" else max(hr, 1.0)
    return lo * (1 + 1e-6), 50.0


def _sm_unreachable(p):
    hr, m = _sm_norm(p)
    if _sm_design(p) == "equivalence":
        return f"The true HR {_f(p, 'hr', 1.0):g} lies outside the equivalence range: equivalence cannot be shown."
    return (f"The true HR {_f(p, 'hr', 1.0):g} is not better than the margin {_f(p, 'margin', 1.3):g}: "
            "non-inferiority cannot be shown at any sample size.")


# ── P-03: ordinal outcome (proportional odds; Whitehead) ─────────────────

_MAX_CAT = 7
_CAT_DEFAULTS = {3: [0.3, 0.4, 0.3], 4: [0.2, 0.3, 0.3, 0.2], 5: [0.1, 0.2, 0.4, 0.2, 0.1],
                 6: [0.1, 0.15, 0.25, 0.25, 0.15, 0.1], 7: [0.05, 0.1, 0.2, 0.3, 0.2, 0.1, 0.05]}


def _ord_probs(p):
    k = int(float(p.get("n_cat", 4)))
    if not 3 <= k <= _MAX_CAT:
        raise ValueError("Choose between 3 and 7 categories.")
    probs = [_f(p, f"cat{i}", _CAT_DEFAULTS[k][i - 1]) for i in range(1, k + 1)]
    if any(q <= 0 for q in probs):
        raise ValueError("Every category probability must be above 0.")
    if abs(sum(probs) - 1.0) > 0.005:
        raise ValueError(f"The {k} control-group category probabilities add up to {sum(probs):.3f}; "
                         "they must add up to 1.")
    return np.asarray(probs) / sum(probs)


def _ord_or(p):
    o = _f(p, "odds_ratio", 1.8)
    if o <= 0 or o == 1:
        raise ValueError("The odds ratio must be positive and different from 1.")
    return o


def _ord_power(p, n, alpha):
    return core.ordinal_power(_ord_probs(p), _ord_or(p), n, _f(p, "ratio", 1.0), alpha)


def _ord_n(p, alpha, power):
    return core.ordinal_n_for_power(_ord_probs(p), _ord_or(p), _f(p, "ratio", 1.0), alpha, power)


def _ord_summary(p, n):
    pc = _ord_probs(p)
    pt = core.po_treatment_probs(pc, _ord_or(p))
    return {"Test": "Ordinal outcome (proportional odds)", "Odds ratio": _ord_or(p),
            "Control probabilities": ", ".join(f"{q:.3f}" for q in pc),
            "Treatment probabilities": ", ".join(f"{q:.3f}" for q in pt)}


def _ord_range(p):
    return (1 + 1e-6, 100.0) if _ord_or(p) > 1 else (0.01, 1 - 1e-6)


# ── P-08a: intraclass correlation ────────────────────────────────────────

def _icc_check(p):
    r1, r0, k = _f(p, "rho1", 0.75), _f(p, "rho0", 0.5), int(_f(p, "k_raters", 3))
    if not (0 <= r0 < 1 and 0 < r1 < 1) or k < 2:
        raise ValueError("ICCs must lie in [0, 1) and there must be at least 2 raters.")
    return r1, r0, k


def _icc_power(p, n, alpha):
    r1, r0, k = _icc_check(p)
    return core.icc_power(r1, r0, n, k, alpha)


def _icc_n(p, alpha, power):
    r1, r0, k = _icc_check(p)
    return core.icc_n_for_power(r1, r0, k, alpha, power)


def _icc_summary(p, n):
    r1, r0, k = _icc_check(p)
    out = {"Test": "ICC(1) one-way F test (one-sided)", "ICC under H1 (ρ₁)": r1,
           "ICC under H0 (ρ₀)": r0, "Raters per subject (k)": k}
    if n:
        out["Total ratings"] = int(n) * k
    return out


# ── P-08b: partial AUC ───────────────────────────────────────────────────

def _pauc_ab(p):
    auc, b = _f(p, "auc", 0.8), _f(p, "b", 1.0)
    if not 0.5 < auc < 1 or b <= 0:
        raise ValueError("The AUC must lie between 0.5 and 1 and the binormal slope b must be positive.")
    return math.sqrt(1 + b * b) * norm.ppf(auc), b


def _pauc_e(p):
    e = _f(p, "fpr_max", 0.2)
    if not 0 < e <= 1:
        raise ValueError("The false-positive range must lie in (0, 1].")
    return e


def _pauc_null(p):
    v = _f(p, "pauc0", 0.0)
    return _pauc_e(p) ** 2 / 2 if v <= 0 else v


def _pauc_power(p, n, alpha):
    a, b = _pauc_ab(p)
    return core.pauc_power(a, b, _pauc_e(p), _pauc_null(p), n, _f(p, "ratio", 1.0), alpha,
                           "two-sided" if p.get("alternative") == "two-sided" else "larger")


def _pauc_n(p, alpha, power):
    a, b = _pauc_ab(p)
    return core.pauc_n_for_power(a, b, _pauc_e(p), _pauc_null(p), _f(p, "ratio", 1.0), alpha, power,
                                 "two-sided" if p.get("alternative") == "two-sided" else "larger")


def _pauc_summary(p, n):
    a, b = _pauc_ab(p)
    e = _pauc_e(p)
    theta = core.pauc_binormal(a, b, e)
    return {"Test": "Partial AUC (single test, z test)", "FPR range": f"0 to {e:g}",
            "Expected pAUC": round(theta, 5), "Null pAUC": round(_pauc_null(p), 5),
            "Standardised pAUC (McClish)": round(0.5 * (1 + (theta - e * e / 2) / (e - e * e / 2)), 4),
            "Binormal a, b": f"{a:.3f}, {b:.3f}"}


def _pauc_unreachable(p):
    return ("The expected partial AUC is not above the null value; no sample size can show it. "
            "Raise the AUC or lower the null partial AUC.")


# ── P-04: longitudinal multilevel (difference in slopes) ─────────────────

def _lg_clustered(p):
    return str(p.get("design", "subjects")).startswith("cluster")


def _lg_m(p):
    return max(int(_f(p, "cluster_size", 6)), 1) if _lg_clustered(p) else 1


def _lg_var(p):
    m_t = int(_f(p, "n_time", 5))
    dur = _f(p, "duration", 4.0)
    se, su = _f(p, "sd_resid", 1.0), _f(p, "sd_slope", 0.3)
    if m_t < 2 or dur <= 0 or se <= 0 or su < 0:
        raise ValueError("Need at least 2 time points, a positive duration and residual SD.")
    if _lg_clustered(p):
        return core.slope_diff_variance(m_t, dur, se * se, su * su, _f(p, "sd_slope_cluster", 0.15) ** 2,
                                        _lg_m(p))
    return core.slope_diff_variance(m_t, dur, se * se, su * su)


def _lg_power(p, n, alpha):
    units = n / (2.0 * _lg_m(p))
    return core.slope_diff_power(_f(p, "delta", 0.25), units, _lg_var(p), alpha,
                                 "two-sided" if p.get("alternative", "two-sided") == "two-sided" else "larger")


def _lg_n(p, alpha, power):
    k = core.slope_units_for_power(_f(p, "delta", 0.25), _lg_var(p), alpha, power,
                                   "two-sided" if p.get("alternative", "two-sided") == "two-sided" else "larger")
    return None if k is None else 2 * k * _lg_m(p)


def _lg_summary(p, n):
    m = _lg_m(p)
    out = {"Test": "Mixed model: group × time (difference in slopes)",
           "Slope difference (Δ)": _f(p, "delta", 0.25),
           "Variance of a unit's mean slope": round(_lg_var(p), 5)}
    if n:
        if _lg_clustered(p):
            out["Clusters per arm"] = int(round(n / (2 * m)))
            out["Subjects per cluster"] = m
        else:
            out["Subjects per arm"] = int(round(n / 2))
    return out


# ── P-09: Bayesian assurance ─────────────────────────────────────────────

def _as_surv(p):
    return str(p.get("outcome", "means")).startswith("surv")


def _as_prior(p):
    """(μ, τ) of the prior on the benefit scale: d for means, −log HR for survival."""
    if _as_surv(p):
        hr = _f(p, "prior_hr", 0.75)
        if hr <= 0:
            raise ValueError("The prior hazard ratio must be positive.")
        return -math.log(hr), _f(p, "prior_sd_loghr", 0.15)
    return _f(p, "prior_mean", 0.4), _f(p, "prior_sd", 0.2)


def _as_se(p, n):
    r = _f(p, "ratio", 1.0)
    n1 = n / (1 + r)
    n2 = n - n1
    if n1 <= 0 or n2 <= 0:
        return float("inf")
    if _as_surv(p):
        events = n * _f(p, "event_prob", 0.6)
        return (1 + r) / math.sqrt(r * events) if events > 0 else float("inf")
    return math.sqrt(1 / n1 + 1 / n2)


def _as_alt(p):
    return "two-sided" if p.get("alternative", "two-sided") == "two-sided" else "larger"


def _as_power(p, n, alpha):
    mu, tau = _as_prior(p)
    if tau < 0:
        raise ValueError("The prior SD must not be negative.")
    return core.assurance_normal(mu, tau, _as_se(p, n), alpha, _as_alt(p))


def _as_n(p, alpha, power):
    mu, tau = _as_prior(p)
    raw = core.assurance_n(mu, tau, lambda n: _as_se(p, n), alpha, power, _as_alt(p), lo=4.0)
    r = _f(p, "ratio", 1.0)
    return core._two_group_total(lambda n: _as_power(p, n, alpha), raw, r, power) if raw else None


def _as_summary(p, n):
    mu, tau = _as_prior(p)
    out = {"Test": "Assurance: " + ("survival (log HR)" if _as_surv(p) else "two means (d)"),
           "Prior": (f"HR median {math.exp(-mu):.3f}, SD(log HR) {tau:g}" if _as_surv(p)
                     else f"d ~ N({mu:g}, {tau:g}²)"),
           "Prior P(benefit) = maximum assurance": round(core.assurance_limit(mu, tau), 4)}
    if n:
        alpha = _f(p, "alpha", 0.05)
        out["Conventional power at the prior mean"] = round(
            core.assurance_normal(mu, 0.0, _as_se(p, n), alpha, _as_alt(p)), 4)
    return out


def _as_unreachable(p):
    mu, tau = _as_prior(p)
    return (f"No sample size reaches this assurance: it can never exceed the prior probability of "
            f"benefit, {core.assurance_limit(mu, tau):.1%}. Lower the target or revisit the prior.")


# ── P-07: network meta-analysis (A vs B through a common comparator) ─────

def _nma_k(p):
    ks = [int(_f(p, "k_ac", 3)), int(_f(p, "k_bc", 3)), int(_f(p, "k_ab", 0))]
    if min(ks) < 0 or (ks[2] == 0 and (ks[0] == 0 or ks[1] == 0)):
        raise ValueError("A vs B needs direct A–B trials or trials of both A–C and B–C.")
    return ks


def _nma_var(p, n):
    k_ac, k_bc, k_ab = _nma_k(p)
    trials = k_ac + k_bc + k_ab
    n_arm = n / (2.0 * trials)
    if n_arm <= 1:
        return float("inf")
    v = 2.0 / n_arm  # SMD with unit SD: variance of a trial's mean difference
    tau = _f(p, "tau", 0.1)
    return core.nma_ab_variance(v, k_ac, v, k_bc, v, k_ab, tau * tau)


def _nma_power(p, n, alpha):
    v = _nma_var(p, n)
    if not np.isfinite(v):
        return 0.0
    return core._z_power(_f(p, "effect_size", 0.3) / math.sqrt(v), alpha, "two-sided")


def _nma_n(p, alpha, power):
    trials = sum(_nma_k(p))
    f = lambda n_arm: _nma_power(p, n_arm * 2.0 * trials, alpha)
    raw = core.solve_n(f, power, lo=2.0, max_n=1e7)
    if raw is None:
        return None
    n_arm = max(int(math.ceil(raw)) - 1, 2)
    while f(n_arm) < power:
        n_arm += 1
    return 2 * n_arm * trials


def _nma_summary(p, n):
    k_ac, k_bc, k_ab = _nma_k(p)
    trials = k_ac + k_bc + k_ab
    out = {"Test": "Network meta-analysis: A vs B (z test)", "Effect (d, A vs B)": _f(p, "effect_size", 0.3),
           "Trials A–C / B–C / A–B": f"{k_ac} / {k_bc} / {k_ab}", "τ": _f(p, "tau", 0.1)}
    if n:
        n_arm = n / (2.0 * trials)
        tau2 = _f(p, "tau", 0.1) ** 2
        v = 2.0 / n_arm
        ind = ((v + tau2) / k_ac + (v + tau2) / k_bc) if k_ac and k_bc else float("inf")
        dirv = (v + tau2) / k_ab if k_ab else float("inf")
        net = _nma_var(p, n)
        out["Participants per arm per trial"] = int(round(n_arm))
        out["SE direct / indirect / network"] = " / ".join(
            "—" if not np.isfinite(x) else f"{math.sqrt(x):.4f}" for x in (dirv, ind, net))
        if np.isfinite(ind):
            out["Share of indirect evidence"] = f"{net / ind:.0%}"
    return out


def _nma_unreachable(p):
    k_ac, k_bc, k_ab = _nma_k(p)
    tau2 = _f(p, "tau", 0.1) ** 2
    lim = core.nma_ab_variance(0.0, k_ac, 0.0, k_bc, 0.0, k_ab, tau2)
    best = core._z_power(_f(p, "effect_size", 0.3) / math.sqrt(lim), _f(p, "alpha", 0.05), "two-sided") \
        if lim > 0 else 1.0
    return (f"With τ = {_f(p, 'tau', 0.1):g} and this many trials, power cannot exceed {best:.1%} however "
            "large the trials are: between-trial heterogeneity dominates. Add trials instead.")


# ── formulas and primary references ──────────────────────────────────────

FORMULAS = {
    "surv_margin": r"E_{\text{NI}} = \frac{(1+r)^2\,(z_{1-\alpha}+z_{1-\beta})^2}{r\,(\ln M-\ln \mathrm{HR})^2},\quad N = E/P(\text{event})",
    "ordinal": r"\mathrm{Var}(\ln\widehat{\mathrm{OR}}) = \frac{3(N+1)^2}{n_1 n_2 N\,(1-\sum_i \bar p_i^{\,3})},\quad 1-\beta = \Phi\!\left(\frac{|\ln \mathrm{OR}|}{\mathrm{SE}} - z_{1-\alpha/2}\right)",
    "icc": r"1-\beta = P\!\left(F_{n-1,\,n(k-1)} > F_{1-\alpha}\,\frac{1+k\theta_0}{1+k\theta_1}\right),\quad \theta=\frac{\rho}{1-\rho}",
    "pauc": r"1-\beta = \Phi\!\left(\frac{\theta_1-\theta_0}{\sqrt{V_D/n_D+V_H/n_H}} - z_{1-\alpha}\right)",
    "longitudinal": r"V = \frac{\sigma_e^2}{m\sum_j (t_j-\bar t)^2} + \frac{\sigma_{u1}^2}{m} + \sigma_{v1}^2,\quad \lambda = \frac{\Delta}{\sqrt{2V/K}},\ \nu = 2K-2",
    "assurance": r"A = \Phi\!\left(\frac{\mu - z\,\mathrm{SE}}{\sqrt{\mathrm{SE}^2+\tau^2}}\right) \le \Phi(\mu/\tau)",
    "nma": r"V_{AB} = \left(\frac{1}{V_{\mathrm{dir}}} + \frac{1}{V_{AC}+V_{BC}}\right)^{-1},\quad V_{XY} = \frac{v+\tau^2}{k_{XY}}",
}

REFERENCES = {
    "surv_margin": [
        "Schoenfeld, D. (1981). The asymptotic properties of nonparametric tests for comparing survival distributions. *Biometrika*, 68(1), 316\u2013319.",
        "Chow, S.-C., Shao, J., & Wang, H. (2008). *Sample Size Calculations in Clinical Research* (2nd ed.). Chapman & Hall/CRC.",
    ],
    "ordinal": [
        "Whitehead, J. (1993). Sample size calculations for ordered categorical data. *Statistics in Medicine*, 12(24), 2257\u20132271.",
    ],
    "icc": [
        "Walter, S. D., Eliasziw, M., & Donner, A. (1998). Sample size and optimal designs for reliability studies. *Statistics in Medicine*, 17(1), 101\u2013110.",
    ],
    "pauc": [
        "McClish, D. K. (1989). Analyzing a portion of the ROC curve. *Medical Decision Making*, 9(3), 190\u2013195.",
        "Dodd, L. E., & Pepe, M. S. (2003). Partial AUC estimation and regression. *Biometrics*, 59(3), 614\u2013623.",
        "Obuchowski, N. A., & McClish, D. K. (1997). Sample size determination for diagnostic accuracy studies involving binormal ROC curve indices. *Statistics in Medicine*, 16(13), 1529\u20131542.",
    ],
    "longitudinal": [
        "Hedeker, D., Gibbons, R. D., & Waternaux, C. (1999). Sample size estimation for longitudinal designs with attrition. *Journal of Educational and Behavioral Statistics*, 24(1), 70\u201393.",
    ],
    "assurance": [
        "O\u2019Hagan, A., Stevens, J. W., & Campbell, M. J. (2005). Assurance in clinical trial design. *Pharmaceutical Statistics*, 4(3), 187\u2013201.",
    ],
    "nma": [
        "R\u00fccker, G. (2012). Network meta-analysis, electrical networks and graph theory. *Research Synthesis Methods*, 3(4), 312\u2013324.",
        "Nikolakopoulou, A., Mavridis, D., & Salanti, G. (2014). Using conditional power of network meta-analysis (NMA) to inform the design of future clinical trials. *Biometrical Journal*, 56(6), 973\u2013990.",
    ],
}


# ── registry ──────────────────────────────────────────────────────────────

GENERIC: dict[str, dict[str, Any]] = {
    "surv_margin": {
        "label": "Survival Non-Inferiority / Equivalence (HR margin)",
        "power": _sm_power, "n_for": _sm_n, "summary": _sm_summary,
        "effect": ("margin", "HR margin"), "range": _sm_range, "unreachable": _sm_unreachable,
        "events": lambda p, n: n * _sm_prob(p), "two_group": True,
        "assumptions": ["proportional hazards", "Schoenfeld variance (1+r)²/(r·events)",
                        "exponential survival, uniform accrual, administrative censoring"],
        "params": [
            _select("design", "Design", "noninferiority",
                    [("noninferiority", "Non-inferiority"), ("equivalence", "Equivalence (margins 1/M and M)")]),
            _num("hr", "True hazard ratio (treatment / control)", 1.0, 0.05, 20, 0.01,
                 help="The hazard ratio you expect; 1 means no difference."),
            _num("margin", "Margin (HR)", 1.3, 0.05, 20, 0.01,
                 help="For an outcome where higher hazard is worse, a margin above 1 (e.g. 1.3) is the largest "
                      "acceptable increase. A margin below 1 is mirrored."),
            _num("median0", "Median survival, control", 12.0, 0.01, 10000, 0.5),
            _num("accrual", "Accrual period", 12.0, 0.0, 10000, 1),
            _num("follow_up", "Follow-up after accrual ends", 18.0, 0.01, 10000, 1),
            _N, _ALPHA_ONE, _POWER, _RATIO, _DROPOUT],
    },
    "ordinal": {
        "label": "Ordinal Outcome (Proportional Odds)",
        "power": _ord_power, "n_for": _ord_n, "summary": _ord_summary,
        "effect": ("odds_ratio", "OR"), "range": _ord_range, "two_group": True,
        "assumptions": ["proportional odds", "Whitehead (1993) variance of the log odds ratio",
                        "two-sided Wald test"],
        "params": [
            _num("odds_ratio", "Odds ratio (treatment vs control)", 1.8, 0.01, 100, 0.01,
                 help="Odds of a higher category in the treatment group relative to control."),
            _select("n_cat", "Number of categories", "4", [(str(k), str(k)) for k in range(3, _MAX_CAT + 1)]),
            *[_num(f"cat{i}", f"Control probability, category {i}", _CAT_DEFAULTS[4][i - 1]
                   if i <= 4 else 0.1, 0.0001, 0.9999, 0.01,
                   **({"when": {"n_cat": [str(k) for k in range(i, _MAX_CAT + 1)]}} if i > 3 else {}))
              for i in range(1, _MAX_CAT + 1)],
            _N, _ALPHA, _POWER, _RATIO, _DROPOUT],
    },
    "icc": {
        "label": "Intraclass Correlation (ICC)",
        "power": _icc_power, "n_for": _icc_n, "summary": _icc_summary,
        "effect": ("rho1", "ICC"), "range": lambda p: (_icc_check(p)[1] + 1e-6, 0.9999),
        "two_group": False, "n_label": "subjects",
        "assumptions": ["one-way random-effects model, normal ratings",
                        "exact F distribution (Walter, Eliasziw & Donner 1998)"],
        "params": [
            _num("rho1", "Expected ICC (ρ₁)", 0.75, 0.01, 0.99, 0.01),
            _num("rho0", "Null ICC (ρ₀)", 0.5, 0.0, 0.98, 0.01,
                 help="The smallest acceptable reliability; the test shows ICC > ρ₀."),
            _num("k_raters", "Raters (or repeated measurements) per subject", 3, 2, 50, 1),
            {**_N, "label": "Number of subjects (N)"}, _ALPHA, _POWER, _DROPOUT],
    },
    "pauc": {
        "label": "Partial AUC (ROC)",
        "power": _pauc_power, "n_for": _pauc_n, "summary": _pauc_summary,
        "effect": ("auc", "AUC"), "range": lambda p: (0.5 + 1e-4, 0.9999), "unreachable": _pauc_unreachable,
        "two_group": True,
        "assumptions": ["binormal ROC model", "empirical (nonparametric) partial AUC over FPR ∈ [0, e]",
                        "asymptotic U-statistic variance with the estimated cut-off (delta method)"],
        "params": [
            _num("auc", "Expected full AUC", 0.8, 0.51, 0.999, 0.01),
            _num("b", "Binormal slope b (SD healthy / SD diseased)", 1.0, 0.1, 5, 0.05,
                 help="1 means equal spread in both groups (a symmetric ROC curve)."),
            _num("fpr_max", "Upper false-positive rate (e)", 0.2, 0.01, 1.0, 0.01,
                 help="The partial AUC covers false-positive rates from 0 to e."),
            _num("pauc0", "Null partial AUC (0 = chance, e²/2)", 0.0, 0.0, 1.0, 0.001),
            _select("alternative", "Alternative hypothesis", "larger",
                    [("larger", "Larger (one-sided)"), ("two-sided", "Two-sided")]),
            _N, _ALPHA, _POWER,
            {**_RATIO, "label": "Healthy : diseased ratio"}, _DROPOUT],
    },
    "longitudinal": {
        "label": "Longitudinal Mixed Model (Slopes, 2- or 3-Level)",
        "power": _lg_power, "n_for": _lg_n, "summary": _lg_summary,
        "effect": ("delta", "slope difference"), "range": lambda p: (1e-6, 100.0), "two_group": True,
        "step": lambda p: 2 * _lg_m(p),
        "assumptions": ["balanced design, equally spaced times, no missing visits",
                        "random intercepts and slopes (and cluster slopes when clustered)",
                        "t test with 2K − 2 df on randomised units (exact for balanced data)"],
        "params": [
            _select("design", "Randomised unit", "subjects",
                    [("subjects", "Subjects (2-level)"), ("clusters", "Clusters (3-level)")]),
            _num("delta", "Difference in slopes (per time unit)", 0.25, 0.0001, 100, 0.01),
            _num("n_time", "Measurements per subject", 5, 2, 100, 1),
            _num("duration", "Duration from first to last measurement", 4.0, 0.01, 1000, 0.5),
            _num("sd_resid", "Residual SD (σₑ)", 1.0, 0.0001, 1000, 0.05),
            _num("sd_slope", "SD of subject slopes (σᵤ₁)", 0.3, 0.0, 1000, 0.01),
            _num("cluster_size", "Subjects per cluster", 6, 2, 1000, 1, when={"design": "clusters"}),
            _num("sd_slope_cluster", "SD of cluster slopes", 0.15, 0.0, 1000, 0.01, when={"design": "clusters"}),
            {**_N, "label": "Total subjects (N)"}, _ALPHA, _POWER,
            _select("alternative", "Alternative hypothesis", "two-sided",
                    [("two-sided", "Two-sided"), ("larger", "One-sided")]),
            _DROPOUT],
    },
    "assurance": {
        "label": "Bayesian Assurance",
        "power": _as_power, "n_for": _as_n, "summary": _as_summary,
        "effect": ("prior_mean", "prior mean"), "range": lambda p: (1e-6, 10.0), "unreachable": _as_unreachable,
        "two_group": True, "modes": ["A Priori", "Post Hoc", "Criterion"], "metric": "Assurance",
        "assumptions": ["normal design prior on the effect", "z test (O'Hagan, Stevens & Campbell 2005)",
                        "success = significant in the direction of benefit"],
        "params": [
            _select("outcome", "Outcome", "means", [("means", "Two means (standardised d)"),
                                                     ("survival", "Survival (hazard ratio)")]),
            _num("prior_mean", "Prior mean of d", 0.4, -5, 5, 0.01, when={"outcome": "means"}),
            _num("prior_sd", "Prior SD of d", 0.2, 0.0, 5, 0.01, when={"outcome": "means"}),
            _num("prior_hr", "Prior median hazard ratio", 0.75, 0.05, 5, 0.01, when={"outcome": "survival"}),
            _num("prior_sd_loghr", "Prior SD of log HR", 0.15, 0.0, 3, 0.01, when={"outcome": "survival"}),
            _num("event_prob", "Proportion of patients with an event", 0.6, 0.01, 1.0, 0.01,
                 when={"outcome": "survival"}),
            _N, _ALPHA,
            {**_POWER, "label": "Target assurance", "default": 0.7,
             "help": "Assurance is the probability the trial succeeds, averaging power over the prior."},
            _select("alternative", "Test", "two-sided", [("two-sided", "Two-sided"), ("larger", "One-sided")]),
            _RATIO, _DROPOUT],
    },
    "nma": {
        "label": "Network Meta-Analysis (A vs B)",
        "power": _nma_power, "n_for": _nma_n, "summary": _nma_summary,
        "effect": ("effect_size", "d"), "range": lambda p: (1e-6, 10.0), "unreachable": _nma_unreachable,
        "two_group": False, "step": lambda p: 2 * sum(_nma_k(p)),
        "assumptions": ["two-arm trials of equal size, standardised outcome (SD 1)",
                        "consistency between direct and indirect evidence",
                        "common, known heterogeneity τ (as netmeta with tau.preset)"],
        "params": [
            _num("effect_size", "True difference A vs B (d)", 0.3, 0.001, 5, 0.01),
            _num("k_ac", "Trials of A vs C", 3, 0, 500, 1),
            _num("k_bc", "Trials of B vs C", 3, 0, 500, 1),
            _num("k_ab", "Trials of A vs B (direct)", 0, 0, 500, 1),
            _num("tau", "Between-trial SD τ (d units)", 0.1, 0.0, 5, 0.01),
            {**_N, "label": "Total participants in all trials (N)", "default": 600},
            _ALPHA, _POWER, _DROPOUT],
    },
}


def _fmt(v):
    return f"{v:.4g}" if isinstance(v, float) else v


def run(tid: str, mode: str, p: dict) -> dict:
    """A Priori / Post Hoc / Sensitivity / Criterion result for a GENERIC calculator."""
    from calculators.power import _attach_meta, _pack

    g = GENERIC[tid]
    alpha, target = float(p["alpha"]), float(p["power"])
    metric = g.get("metric", "Power")
    eff_name, eff_label = g["effect"]
    unit = g.get("n_label", "participants")
    warnings: list[str] = []
    if mode == "A Priori":
        n = g["n_for"](p, alpha, target)
        if n is None:
            msg = g["unreachable"](p) if "unreachable" in g else "The target cannot be reached."
            res = _pack(mode, msg, None, {**{k: _fmt(v) for k, v in g["summary"](p, 0).items()},
                                          "N": "not achievable"})
            return _attach_meta(res, tid, mode, n_total=0, effect=p.get(eff_name), effect_scale=eff_label,
                                alpha=alpha, target_power=target, achieved_power=0.0, status="error",
                                warnings=[msg], assumptions=g["assumptions"])
        n_total, achieved = n, g["power"](p, n, alpha)
        expl = f"Required N = {n} {unit} for {metric.lower()} ≥ {target:g} at α = {alpha:g}."
        summary = {**g["summary"](p, n), "N": n, "α": alpha, metric: round(achieved, 4)}
    elif mode == "Post Hoc":
        n_total = int(p.get("n_total", 0) or 0)
        achieved = g["power"](p, n_total, alpha) if n_total > 0 else 0.0
        expl = f"Post-hoc {metric.lower()} with N = {n_total} {unit}, α = {alpha:g}."
        summary = {**g["summary"](p, n_total), "N": n_total, "α": alpha, metric: round(float(achieved), 4)}
    elif mode == "Sensitivity":
        n_total = int(p.get("n_total", 0) or 0)
        lo, hi = g["range"](p)
        val = core.solve_effect(lambda x: g["power"]({**p, eff_name: x}, n_total, alpha), target, lo, hi) \
            if n_total > 0 else None
        achieved = target
        expl = f"Smallest {eff_label} detectable with N = {n_total} {unit}, α = {alpha:g}, {metric.lower()} = {target:g}."
        summary = {**g["summary"](p, n_total), "N": n_total,
                   f"{eff_label} (min detectable)": round(val, 4) if val is not None else "—",
                   "α": alpha, metric: round(target, 4)}
    else:  # Criterion
        n_total = int(p.get("n_total", 0) or 0)
        a_req = core.solve_alpha(lambda a: g["power"](p, n_total, a), target) if n_total > 0 else None
        achieved = target
        expl = f"Required α for {metric.lower()} = {target:g} with N = {n_total} {unit}."
        summary = {**g["summary"](p, n_total), "N": n_total,
                   "α (required)": f"{a_req:.3g}" if a_req is not None else "not achievable",
                   metric: round(target, 4)}
    res = _pack(mode, expl, None, {k: _fmt(v) for k, v in summary.items()})
    events = g["events"](p, n_total) if "events" in g and n_total else None
    return _attach_meta(res, tid, mode, n_total=n_total, n_events=int(round(events)) if events else None,
                        effect=p.get(eff_name), effect_scale=eff_label, alpha=alpha, target_power=target,
                        achieved_power=float(achieved), warnings=warnings, assumptions=g["assumptions"])


def power_at(tid: str, params: dict, n: float, alpha: float) -> float:
    return float(GENERIC[tid]["power"](params, n, alpha))


def n_for(tid: str, params: dict, alpha: float, power: float):
    return GENERIC[tid]["n_for"](params, alpha, power)


def mde(tid: str, params: dict, alpha: float, power: float, n: float):
    g = GENERIC[tid]
    name, label = g["effect"]
    lo, hi = g["range"](params)
    val = core.solve_effect(lambda x: g["power"]({**params, name: x}, n, alpha), power, lo, hi)
    return val, label


def round_step(tid: str, params: dict) -> int:
    g = GENERIC[tid]
    if "step" in g:
        return max(int(g["step"](params)), 1)
    if g.get("two_group") and float(params.get("ratio", 1.0)) == 1.0:
        return 2
    return 1


def register(_t: Callable) -> None:
    for tid, g in GENERIC.items():
        _t(tid, label=g["label"], params=g["params"], modes=g.get("modes"),
           compute=(lambda mode, p, _tid=tid: run(_tid, mode, p)))

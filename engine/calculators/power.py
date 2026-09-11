"""Power Calculator — ported from legacy features/power_calculator.py.

Pure-function compute.  Statsmodels solvers, no Streamlit / HTML.
Returns a Result dict of typed blocks (text, table, figure, info/success/warning/error).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.stats import norm, nct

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

def _f_power(df1, df2, ncp, alpha):
    """Power of an F-test with (possibly fractional) df: 1 - CDF_ncf(Fcrit)."""
    from scipy.stats import f, ncf
    if df1 <= 0 or df2 <= 0 or ncp <= 0:
        return 0.0
    crit = f.isf(alpha, df1, df2)
    return float(ncf.sf(crit, df1, df2, ncp))


def _logistic_d_eff(ev_rate, or_val):
    """Cohen's d for the Wald 'enter-the-event' term in logistic/OR power."""
    p1 = (or_val * ev_rate) / (1 - ev_rate + or_val * ev_rate)
    d_log = abs(p1 - ev_rate)
    p_bar = (ev_rate + p1) / 2
    se = np.sqrt(2 * p_bar * (1 - p_bar))
    return d_log / se if se > 0 else 0.0


def _logistic_power(k, ev_rate, or_val, n, alpha, alternative="two-sided"):
    """Wald (non-central F) power for logistic regression with k predictors.

    Single source of truth used by A Priori / Post Hoc / power curve /
    sensitivity, so entering the A Priori N into Post Hoc reproduces the
    requested power (audit 2.5).
    """
    d_eff = _logistic_d_eff(ev_rate, or_val)
    n_eff = n * ev_rate * (1 - ev_rate)
    df2 = n - k - 1
    if n_eff <= 0 or d_eff <= 0 or df2 <= 0:
        return 0.0
    ncp = d_eff ** 2 * n_eff
    if alternative in ("larger", "smaller"):
        return float(norm.sf(norm.ppf(1 - alpha) - np.sqrt(ncp)))
    return _f_power(1, df2, ncp, alpha)


def _logistic_n_for_power(k, ev_rate, or_val, alpha, power,
                          alternative="two-sided", min_per_predictor=10):
    """Smallest N with power >= target under the shared Wald model."""
    if power <= 0:
        return max(2, min_per_predictor * k)
    base = max(k + 2, min_per_predictor * k)
    if _logistic_power(k, ev_rate, or_val, base, alpha, alternative) >= power:
        return base
    for n in range(base + 1, 300000):
        if _logistic_power(k, ev_rate, or_val, n, alpha, alternative) >= power:
            return n
    return 300000


def _solve_logistic_or(k, ev_rate, n, alpha, power, alternative="two-sided", hi=100.0):
    from scipy.optimize import brentq
    def g(o):
        return _logistic_power(k, ev_rate, o, n, alpha, alternative) - power
    lo = 1.0001
    if g(lo) > 0 or g(hi) < 0:
        return None
    try:
        return brentq(g, lo, hi)
    except Exception:
        return None


def _solve_logistic_alpha(k, ev_rate, or_val, n, power, alternative="two-sided"):
    from scipy.optimize import brentq
    def g(a):
        return _logistic_power(k, ev_rate, or_val, n, a, alternative) - power
    lo, hi = 1e-6, 0.5
    if g(lo) * g(hi) > 0:
        return 0.05
    try:
        return brentq(g, lo, hi)
    except Exception:
        return 0.05


def _tost_se(param_type, p1, p2, sd, n1, n2):
    """Standard error of the difference for TOST (means or proportions)."""
    if param_type == "Proportion":
        p_bar = (p1 + p2) / 2
        if not (0 < p_bar < 1):
            return 0.0
        return float(np.sqrt(p_bar * (1 - p_bar) * (1 / n1 + 1 / n2)))
    return sd * float(np.sqrt(1 / n1 + 1 / n2))


def _tost_power(param_type, delta, margin, p1, p2, sd, n1, n2, alpha):
    """Schuirmann TOST power: joint probability of two non-central t tests
    (one for each one-sided bound). Replaces the one-sided normal
    approximation, which overestimates power by 10-20% near the margin
    (audit 2.6).
    """
    if margin <= abs(delta):
        return 0.0
    df = n1 + n2 - 2
    se = _tost_se(param_type, p1, p2, sd, n1, n2)
    if se <= 0 or df <= 0:
        return 0.0
    tcrit = nct.ppf(1 - alpha, df, 0.0)
    nc_lo = (delta + margin) / se
    nc_hi = (margin - delta) / se
    return float(max(min(nct.sf(tcrit, df, nc_lo) * nct.sf(tcrit, df, nc_hi), 1.0), 0.0))


def _solve_tost_n(param_type, delta, margin, p1, p2, sd, alpha, power,
                  ratio=1.0, max_iter=50000):
    if margin <= abs(delta):
        return 0
    n1 = 2
    while n1 < max_iter:
        n2 = n1 * ratio
        if _tost_power(param_type, delta, margin, p1, p2, sd, n1, n2, alpha) >= power:
            return n1
        n1 += 1
    return 0


def _solve_tost_margin(param_type, delta, p1, p2, sd, n1, n2, alpha, power, hi=50.0):
    from scipy.optimize import brentq
    def f(m):
        return _tost_power(param_type, delta, m, p1, p2, sd, n1, n2, alpha) - power
    lo = abs(delta) + 1e-9
    while f(hi) < 0 and hi < 1e6:
        hi *= 2
    if f(lo) * f(hi) > 0:
        return None
    try:
        return brentq(f, lo, hi)
    except Exception:
        return None


def _rm_power(f, k, m, rho, eps, n_adj, alpha):
    """RM-ANOVA power on the corrected, *non-integer* Greenhouse-Geisser df
    instead of ceil(k*eps) groups (audit 2.7)."""
    if f <= 0 or n_adj < 2:
        return 0.0
    deff = (1 + (m - 1) * rho) / m
    if deff <= 0:
        return 0.0
    df1 = (k - 1) * eps
    n_indep = n_adj * eps * m / deff
    n_indep = max(n_indep, df1 + 1)
    df2 = max(n_indep - df1, 1.0)
    return _f_power(df1, df2, f ** 2 * n_indep, alpha)


def _solve_rm_n(f, k, m, rho, eps, alpha, power, max_loop=2000):
    if power <= 0:
        return 2
    n_adj = 2
    while n_adj <= max_loop:
        if _rm_power(f, k, m, rho, eps, n_adj, alpha) >= power:
            return n_adj
        n_adj += 1
    return 0


def _solve_rm_f(k, m, rho, eps, n_adj, alpha, power, hi=5.0):
    from scipy.optimize import brentq
    def g(fc):
        return _rm_power(fc, k, m, rho, eps, n_adj, alpha) - power
    lo = 1e-6
    if g(lo) > 0 or g(hi) < 0:
        return None
    try:
        return brentq(g, lo, hi)
    except Exception:
        return None


def _solve_rm_alpha(f, k, m, rho, eps, n_adj, power):
    from scipy.optimize import brentq
    def g(a):
        return _rm_power(f, k, m, rho, eps, n_adj, a) - power
    lo, hi = 1e-6, 0.5
    if g(lo) * g(hi) > 0:
        return 0.05
    try:
        return brentq(g, lo, hi)
    except Exception:
        return 0.05

def _z(label):
    return f"z_{{{label}}}"


# All test types now support all 5 modes (A Priori, Post Hoc, Sensitivity, Criterion, Compromise).
_A_PRIORI_ONLY: set[str] = set()


def _unsupported_mode_warning(type_id, mode):
    # No longer needed — all modes supported for all tests
    return None


def _posthoc_power(type_id, params, alpha, alternative):
    """Generic Post Hoc: compute achieved power from user-provided N."""
    n = params.get("n_total", 0)
    if n < 2:
        return 0.0, 0
    power_val = _compute_power_for_n(type_id, params, n, alpha)
    return power_val, n


def _sensitivity_effect(type_id, params, alpha, power_val, alternative,
                        lo=0.001, hi=5.0, steps=200):
    """Generic Sensitivity: binary-search for min detectable effect size."""
    n = params.get("n_total", 0)
    if n < 2:
        return None, 0

    # Determine which parameter is the effect size
    es_name = None
    for pname in ("effect_size", "f_a", "f_b", "f_ab", "auc", "kappa",
                  "hr", "or", "margin"):
        if pname in params:
            es_name = pname
            break
    if es_name is None:
        return None, n

    # For proportion-based tests, search on a different scale
    if type_id in ("two_prop", "fisher"):
        orig_p2 = params.get("p2", 0.5)
        orig_p1 = params.get("p1", 0.5)
        best = None
        for frac in np.linspace(0, 1, steps + 1):
            p2_try = orig_p1 + frac * (orig_p2 - orig_p1)
            p2_try = max(0.01, min(0.99, p2_try))
            adj = dict(params)
            adj["p2"] = p2_try
            pwr = _compute_power_for_n(type_id, adj, n, alpha)
            if pwr >= power_val:
                best = abs(p2_try - orig_p1)
                break
        return best, n

    if type_id in ("mannwhitney", "wilcoxon_sr"):
        orig_p = params.get("effect_size", 0.65)
        best = None
        for p_try in np.linspace(max(0.501, orig_p - 0.4), min(0.999, orig_p + 0.4), steps):
            adj = dict(params)
            adj["effect_size"] = p_try
            pwr = _compute_power_for_n(type_id, adj, n, alpha)
            if pwr >= power_val:
                best = abs(p_try - 0.5)
                break
        return best, n

    if type_id in ("logistic",):
        orig_or = params.get("or", 2.0)
        best = None
        for or_try in np.linspace(1.01, max(1.02, orig_or * 3), steps):
            adj = dict(params)
            adj["or"] = or_try
            pwr = _compute_power_for_n(type_id, adj, n, alpha)
            if pwr >= power_val:
                best = or_try
                break
        return best, n

    if type_id in ("logrank", "cox"):
        orig_hr = params.get("hr", 1.5)
        best = None
        for hr_try in np.linspace(1.001, max(1.002, orig_hr * 3), steps):
            adj = dict(params)
            adj["hr"] = hr_try
            pwr = _compute_power_for_n(type_id, adj, n, alpha)
            if pwr >= power_val:
                best = hr_try
                break
        return best, n

    if type_id == "roc_auc":
        orig_auc = params.get("auc", 0.75)
        best = None
        for auc_try in np.linspace(0.501, min(0.999, orig_auc + 0.4), steps):
            adj = dict(params)
            adj["auc"] = auc_try
            pwr = _compute_power_for_n(type_id, adj, n, alpha)
            if pwr >= power_val:
                best = auc_try
                break
        return best, n

    if type_id == "kappa":
        orig_k = params.get("kappa", 0.7)
        best = None
        for k_try in np.linspace(params.get("null_kappa", 0) + 0.001, min(0.999, orig_k + 0.3), steps):
            adj = dict(params)
            adj["kappa"] = k_try
            pwr = _compute_power_for_n(type_id, adj, n, alpha)
            if pwr >= power_val:
                best = k_try - params.get("null_kappa", 0)
                break
        return best, n

    # Generic: scale effect_size
    orig_es = params.get(es_name, 0.25)
    best = None
    for es_try in np.linspace(max(0.001, orig_es * 0.1), orig_es * 5, steps):
        adj = dict(params)
        adj[es_name] = es_try
        pwr = _compute_power_for_n(type_id, adj, n, alpha)
        if pwr >= power_val:
            best = es_try
            break
    return best, n


# Per-test-formula LaTeX snippets — keyed by (type_id, mode).
# _FORMULAS[type_id][mode] → LaTeX string.
_FORMULAS: dict[str, dict[str, str]] = {
    "one_mean": {
        "A Priori": r"n = \left(\frac{z_{1-\alpha/2} + z_{1-\beta}}{d}\right)^2",
        "Post Hoc": r"1-\beta = \Phi\!\left(d\sqrt{n} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{z_{1-\alpha/2} + z_{1-\beta}}{\sqrt{n}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-d\sqrt{n} + z_{1-\beta}\right)",
    },
    "two_means": {
        "A Priori": r"n_1 = \left(\frac{z_{1-\alpha/2} + z_{1-\beta}}{d}\right)^2 (1+1/r), \quad n_2 = r\,n_1",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{d\sqrt{n_1}}{\sqrt{1+1/r}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{z_{1-\alpha/2} + z_{1-\beta}}{\sqrt{n_1}} \sqrt{1+1/r}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{d\sqrt{n_1}}{\sqrt{1+1/r}} + z_{1-\beta}\right)",
    },
    "paired": {
        "A Priori": r"n = \left(\frac{z_{1-\alpha/2} + z_{1-\beta}}{d_z}\right)^2",
        "Post Hoc": r"1-\beta = \Phi\!\left(d_z\sqrt{n} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d_z = \frac{z_{1-\alpha/2} + z_{1-\beta}}{\sqrt{n}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-d_z\sqrt{n} + z_{1-\beta}\right)",
    },
    "one_prop": {
        "A Priori": r"n = \left(\frac{z_{1-\alpha/2}\sqrt{2\bar{p}(1-\bar{p})} + z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)}}{p_1-p_0}\right)^2",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{|p_1-p_0|\sqrt{n}}{\sqrt{2\bar{p}(1-\bar{p})}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{z_{1-\alpha/2}\sqrt{2\bar{p}(1-\bar{p})} + z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)}}{\sqrt{n}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{|p_1-p_0|\sqrt{n}}{\sqrt{2\bar{p}(1-\bar{p})}} + z_{1-\beta}\right)",
    },
    "two_prop": {
        "A Priori": r"n_1 = \left(\frac{z_{1-\alpha/2}\sqrt{2\bar{p}(1-\bar{p})} + z_{1-\beta}\sqrt{p_1(1-p_1)+p_2(1-p_2)}}{p_1-p_2}\right)^2",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{|p_1-p_2|\sqrt{n_1}}{\sqrt{2\bar{p}(1-\bar{p})}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{z_{1-\alpha/2}\sqrt{2\bar{p}(1-\bar{p})} + z_{1-\beta}\sqrt{p_1(1-p_1)+p_2(1-p_2)}}{\sqrt{n_1}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{|p_1-p_2|\sqrt{n_1}}{\sqrt{2\bar{p}(1-\bar{p})}} + z_{1-\beta}\right)",
    },
    "anova": {
        "A Priori": r"n = \frac{n_{\text{NC-F}}}{k}, \quad \lambda = f^2 \cdot N",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}}; k,\, N-k,\, \lambda)",
        "Sensitivity": r"f = \sqrt{\lambda / N}",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1}; k,\, N-k)",
    },
    "correlation": {
        "A Priori": r"n = 3 + \left(\frac{z_{1-\alpha/2} + z_{1-\beta}}{\text{atanh}(r)}\right)^2",
        "Post Hoc": r"1-\beta = \Phi\!\left(\text{atanh}(r)\sqrt{n-3} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"r = \tanh\!\left(\frac{z_{1-\alpha/2} + z_{1-\beta}}{\sqrt{n-3}}\right)",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\text{atanh}(r)\sqrt{n-3} + z_{1-\beta}\right)",
    },
    "regression": {
        "A Priori": r"n = \text{(from NC-}F\text{)}, \quad f^2 = \frac{R^2}{1-R^2}, \quad \lambda = f^2 \cdot n",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}}; k,\, n-k-1,\, f^2 n)",
        "Sensitivity": r"f^2 = \frac{R^2}{1-R^2}, \quad R^2 = \frac{f^2}{1+f^2}",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1}; k,\, n-k-1)",
    },
    "logistic": {
        "A Priori": r"n = \max\!\left(\frac{(z_{\alpha/2}+z_{1-\beta})^2}{d_{\text{eff}}^2 \,\bar{p}(1-\bar{p})},\; 10k\right)",
        "Post Hoc": r"1-\beta = \Phi\!\left(d_{\text{eff}}\sqrt{n\,\bar{p}(1-\bar{p})} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d_{\text{eff}} = \frac{|p_1-p_0|}{\sqrt{2\bar{p}(1-\bar{p})}}, \quad \text{OR} = \frac{p_1/(1-p_1)}{p_0/(1-p_0)}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-d_{\text{eff}}\sqrt{n\,\bar{p}(1-\bar{p})} + z_{1-\beta}\right)",
    },
    "chisq": {
        "A Priori": r"n = \text{(from NC-}\chi^2\text{)}, \quad w = \sqrt{\sum_i (p_{0i}-p_{1i})^2 / p_{0i}}",
        "Post Hoc": r"1-\beta = 1 - \chi^2_{\text{NC}}(\chi^2_{\text{crit}};\, df,\, nw^2)",
        "Sensitivity": r"w = \sqrt{\lambda / n}",
        "Criterion": r"\alpha = 1 - \chi^2(\chi^2_{\text{crit}};\, df)",
    },
    "mannwhitney": {
        "A Priori": r"n = \frac{n_{\text{param}}}{\text{ARE}}, \quad d = \sqrt{12}\,(P(X>Y)-0.5)",
        "Post Hoc": r"1-\beta = \Phi\!\left(d\sqrt{n \cdot \text{ARE}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"P(X>Y) = 0.5 + \frac{d_{\text{min}}}{\sqrt{12}}, \quad d_{\text{min}} = \frac{z_{1-\alpha/2}+z_{1-\beta}}{\sqrt{n \cdot \text{ARE}}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-d\sqrt{n \cdot \text{ARE}} + z_{1-\beta}\right)",
    },
    "logrank": {
        "A Priori": r"E = \frac{(z_{1-\alpha/2}+z_{1-\beta})^2(r+1)^2}{r\,(\log HR)^2}, \quad N = \lceil E / P(\text{event})\rceil",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{|\log HR|\sqrt{E}}{2} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"HR = \exp\!\left(\frac{2(z_{1-\alpha/2}+z_{1-\beta})}{\sqrt{E}}\right)",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{|\log HR|\sqrt{E}}{2} + z_{1-\beta}\right)",
    },
    "cox": {
        "A Priori": r"E = \frac{(z_{1-\alpha/2}+z_{1-\beta})^2}{\sigma_x^2 (\log HR)^2 (1-R_x^2)}, \quad N = \lceil E / P(\text{event})\rceil",
        "Post Hoc": r"1-\beta = \Phi\!\left(|\log HR|\,\sigma_x\sqrt{E(1-R_x^2)} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"\log HR = \frac{z_{1-\alpha/2}+z_{1-\beta}}{\sigma_x\sqrt{E(1-R_x^2)}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-|\log HR|\,\sigma_x\sqrt{E(1-R_x^2)} + z_{1-\beta}\right)",
    },
    "equiv": {
        "A Priori": r"n_1 = \frac{(z_{1-\alpha}+z_{1-\beta})^2 \sigma^2 (1+1/r)}{(\delta - |d|)^2}",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{(\delta-|d|)\sqrt{n_1}}{\sigma\sqrt{1+1/r}} - z_{1-\alpha}\right)",
        "Sensitivity": r"\delta = |d| + \frac{(z_{1-\alpha}+z_{1-\beta})\sigma\sqrt{1+1/r}}{\sqrt{n_1}}",
        "Criterion": r"\alpha = \Phi\!\left(-\frac{(\delta-|d|)\sqrt{n_1}}{\sigma\sqrt{1+1/r}} + z_{1-\beta}\right)",
    },
    "rm_anova": {
        "A Priori": r"n = \lceil n_{\text{cell}} \times \text{DEFF}\rceil, \quad \text{DEFF} = \frac{1+(m-1)\rho}{m}, \quad k' = \lceil k\varepsilon\rceil",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}};\, k',\, n_{\text{eff}}-k',\, f^2 n_{\text{eff}})",
        "Sensitivity": r"f = \sqrt{\lambda / n_{\text{eff}}}, \quad n_{\text{eff}} = n \cdot \varepsilon \cdot m / \text{DEFF}",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1};\, k',\, n_{\text{eff}}-k')",
    },
    "twoway_anova": {
        "A Priori": r"n_{\text{cell}} = \text{(from NC-}F\text{)}, \quad N = n_{\text{cell}} \times a \times b",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}};\, df_1,\, df_2,\, f^2 N)",
        "Sensitivity": r"f = \sqrt{\lambda / N}",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1};\, df_1,\, df_2)",
    },
    "roc_auc": {
        "A Priori": r"n_{\text{cases}} = \frac{(z_{1-\alpha/2}+z_{1-\beta})^2 V(AUC)}{(AUC - AUC_0)^2}",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{(AUC-AUC_0)\sqrt{n_{\text{cases}}}}{\sqrt{V(AUC)}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"AUC = AUC_0 + \frac{(z_{1-\alpha/2}+z_{1-\beta})\sqrt{V(AUC)}}{\sqrt{n_{\text{cases}}}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{(AUC-AUC_0)\sqrt{n_{\text{cases}}}}{\sqrt{V(AUC)}} + z_{1-\beta}\right)",
    },
    "kappa": {
        "A Priori": r"n = \frac{(z_{1-\alpha/2}+z_{1-\beta})^2 \kappa_0(1-\kappa_0)}{(\kappa-\kappa_0)^2}",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{(\kappa-\kappa_0)\sqrt{n}}{\sqrt{\kappa_0(1-\kappa_0)}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"\kappa = \kappa_0 + \frac{(z_{1-\alpha/2}+z_{1-\beta})\sqrt{\kappa_0(1-\kappa_0)}}{\sqrt{n}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{(\kappa-\kappa_0)\sqrt{n}}{\sqrt{\kappa_0(1-\kappa_0)}} + z_{1-\beta}\right)",
    },
    "cluster_rct": {
        "A Priori": r"N_{\text{clust}} = N_{\text{ind}} \times [1+(m-1)\rho], \quad \text{DEFF} = 1+(m-1)\rho",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{d\sqrt{N}}{\text{DEFF}\sqrt{1+1/r}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{(z_{1-\alpha/2}+z_{1-\beta})\sqrt{\text{DEFF}(1+1/r)}}{\sqrt{N}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{d\sqrt{N}}{\text{DEFF}\sqrt{1+1/r}} + z_{1-\beta}\right)",
    },
    "precision": {
        "A Priori": r"n = \left(\frac{z_{1-\alpha/2}\,\sigma}{w}\right)^2 \quad \text{(Mean)} \quad \text{or} \quad n = \frac{z_{1-\alpha/2}^2\,p(1-p)}{w^2} \quad \text{(Proportion)}",
        "Post Hoc": r"w = \frac{z_{1-\alpha/2}\,\sigma}{\sqrt{n}} \quad \text{or} \quad w = \frac{z_{1-\alpha/2}\sqrt{p(1-p)}}{\sqrt{n}}",
        "Sensitivity": r"\sigma = \frac{w\sqrt{n}}{z_{1-\alpha/2}} \quad \text{or} \quad p(1-p) = \frac{w^2 n}{z_{1-\alpha/2}^2}",
    },
    "pilot": {
        "A Priori": r"n_{\text{pilot}} \approx \frac{n_{\text{main}}}{10} \quad \text{or} \quad n \approx 12 \text{ per group}",
        "Post Hoc": r"\text{Fraction of main} = n_{\text{pilot}} / n_{\text{main}}",
    },
    "wilcoxon_sr": {
        "A Priori": r"n = \frac{1}{\text{ARE}}\left(\frac{z_{1-\alpha/2}+z_{1-\beta}}{\sqrt{12}(P-0.5)}\right)^2",
        "Post Hoc": r"1-\beta = \Phi\!\left(\sqrt{12}(P-0.5)\sqrt{n \cdot \text{ARE}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"P = 0.5 + \frac{z_{1-\alpha/2}+z_{1-\beta}}{\sqrt{12\,n\,\text{ARE}}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\sqrt{12}(P-0.5)\sqrt{n \cdot \text{ARE}} + z_{1-\beta}\right)",
    },
    "kruskal": {
        "A Priori": r"n_{\text{KW}} = \frac{n_{\text{ANOVA}}}{\text{ARE}}, \quad f = \sqrt{\frac{\sum(\bar{R}_i-\bar{R})^2}{N(N+1)/12}}",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}};\, k-1,\, N-k,\, f^2 N_{\text{eff}})",
        "Sensitivity": r"f = \sqrt{\lambda / N_{\text{eff}}}, \quad N_{\text{eff}} = N \cdot \text{ARE}",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1};\, k-1,\, N-k)",
    },
    "friedman": {
        "A Priori": r"n = \frac{m}{\text{ARE}} \cdot n_{\text{ANOVA}}, \quad f = \sqrt{\frac{W}{1-W}}",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}};\, k-1,\, N-k,\, f^2 N_{\text{eff}})",
        "Sensitivity": r"W = \frac{f^2}{1+f^2}, \quad N_{\text{eff}} = N \cdot \text{ARE} / m",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1};\, k-1,\, N-k)",
    },
    "mcnemar": {
        "A Priori": r"n = \frac{(z_{1-\alpha/2}+z_{1-\beta})^2(p_b+p_c)}{(p_b-p_c)^2}",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{|p_b-p_c|\sqrt{n}}{\sqrt{p_b+p_c}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"|p_b-p_c| = \frac{(z_{1-\alpha/2}+z_{1-\beta})\sqrt{p_b+p_c}}{\sqrt{n}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{|p_b-p_c|\sqrt{n}}{\sqrt{p_b+p_c}} + z_{1-\beta}\right)",
    },
    "fisher": {
        "A Priori": r"n \approx \frac{n_{\text{two-prop}}}{\text{ARE}} \quad \text{(exact conditional inference)}",
        "Post Hoc": r"1-\beta = \Phi\!\left(d\sqrt{n \cdot \text{ARE}} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{z_{1-\alpha/2}+z_{1-\beta}}{\sqrt{n \cdot \text{ARE}}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-d\sqrt{n \cdot \text{ARE}} + z_{1-\beta}\right)",
    },
    "manova": {
        "A Priori": r"n \text{ from NC-}F, \quad df_1 = u \cdot v, \quad f^2(V) = V/(s-V)",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}(F_{\text{crit}};\, df_1,\, df_2,\, \text{ncp})",
        "Sensitivity": r"f^2 = \text{ncp} / (n(1-\rho))",
        "Criterion": r"\alpha = 1 - F(F_{\text{crit}}^{-1};\, df_1,\, df_2)",
    },
    "binomial": {
        "A Priori": r"n = \min\{n : P(\text{reject } H_0 \mid \pi_1) \ge 1-\beta\}",
        "Post Hoc": r"1-\beta = P(\text{reject } H_0 \mid \pi_1, n)",
        "Sensitivity": r"\pi_1 = \text{root of } P(\text{reject} \mid \pi_1) = 1-\beta",
    },
    "simulation": {
        "A Priori": r"\hat{\text{Power}} = \frac{1}{N_{\text{sim}}} \sum_{i=1}^{N_{\text{sim}}} \mathbf{1}(p_i < \alpha)",
        "Post Hoc": r"\hat{\text{Power}} = \frac{\text{rejects}}{N_{\text{sim}}}, \quad 95\%\,\text{CI}: \hat{p} \pm 1.96\sqrt{\hat{p}(1-\hat{p})/N_{\text{sim}}}",
    },
    "non_inferiority": {
        "A Priori": r"n = \frac{2\left(z_{1-\alpha} + z_{1-\beta}\right)^2 \sigma^2}{\delta^2}",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{\delta}{\sigma\sqrt{2/n}} - z_{1-\alpha}\right)",
        "Sensitivity": r"\delta = \left(z_{1-\alpha} + z_{1-\beta}\right)\sigma\sqrt{\frac{2}{n}}",
        "Criterion": r"\alpha = 1 - \Phi\!\left(\frac{\delta\sqrt{n}}{\sigma\sqrt{2}} - z_{1-\beta}\right)",
    },
    "mixed_anova": {
        "A Priori": r"N = \min\{N : 1 - F_{\text{NC}}(F_{\text{crit}};\, df_1,\, df_2,\, f^2 N) \ge 1-\beta\}, \quad df_1 = (G-1)(T-1), \quad df_2 = G(n-1)(T-1)",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}\left(F_{\text{crit}};\, (G-1)(T-1),\, G(n-1)(T-1),\, f^2 N\right)",
        "Sensitivity": r"f = \sqrt{\frac{\lambda}{N}}, \quad \lambda = F^{-1}_{NC}(1-\beta;\, df_1,\, df_2)",
    },
    "polynomial_regression": {
        "A Priori": r"N = \min\left\{N : 1 - F_{\text{NC}}\left(F_{\text{crit}};\, 1,\, N-k-1,\, f^2 N\right) \ge 1-\beta\right\}",
        "Post Hoc": r"1-\beta = 1 - F_{\text{NC}}\left(F_{\text{crit}};\, 1,\, N-k-1,\, f^2 N\right)",
        "Sensitivity": r"f = \sqrt{\frac{\lambda}{N}}, \quad \lambda = F^{-1}_{NC}(1-\beta;\, 1,\, N-k-1)",
    },
    "parametric_survival": {
        "A Priori": r"n_{\text{events}} = \frac{4\left(z_{1-\alpha/2} + z_{1-\beta}\right)^2}{\left(\ln HR\right)^2}, \quad N = \frac{n_{\text{events}}}{p_{\text{event}}}",
        "Post Hoc": r"1-\beta = \Phi\!\left(\frac{|\ln HR|\sqrt{n_{\text{events}}}}{2} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"HR = \exp\!\left(\frac{2\left(z_{1-\alpha/2} + z_{1-\beta}\right)}{\sqrt{n_{\text{events}}}}\right)",
    },
    "permutation_test": {
        "A Priori": r"n = \frac{2\left(z_{1-\alpha/2} + z_{1-\beta}\right)^2}{d^2}",
        "Post Hoc": r"1-\beta = \Phi\!\left(d\sqrt{n/2} - z_{1-\alpha/2}\right)",
        "Sensitivity": r"d = \frac{\sqrt{2}\left(z_{1-\alpha/2} + z_{1-\beta}\right)}{\sqrt{n}}",
        "Criterion": r"\alpha = 2\,\Phi\!\left(-\frac{d\sqrt{n}}{\sqrt{2}} + z_{1-\beta}\right)",
    },
}

# Compromise mode formula is generic across all tests
_COMPROMISE_FORMULA = (r"\beta/\alpha = c, \quad "
    r"\alpha^* = \text{brentq}\!\left(\frac{\beta(\alpha)}{\alpha} - c,\; 10^{-8},\; 0.5\right), \quad "
    r"z_{\alpha^*} + z_{\beta^*} = d\sqrt{n}")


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
          "default": 0.05, "min": 0.0001, "max": 0.5, "step": 0.005,
          "help": "A smaller \u03b1 reduces the chance of a false positive but raises the required sample size."}
_ALT = {"name": "alternative", "label": "Alternative hypothesis", "kind": "select",
        "default": "two-sided", "options": [
            {"value": "two-sided", "label": "Two-sided"},
            {"value": "larger", "label": "Larger (one-sided)"},
            {"value": "smaller", "label": "Smaller (one-sided)"},
        ],
        "help": "Two-sided tests the possibility of an effect in either direction; one-sided tests only one direction."}
_POWER = {"name": "power", "label": "Statistical power (1\u2212\u03b2)", "kind": "number",
          "default": 0.80, "min": 0.01, "max": 0.999, "step": 0.01,
          "help": "The desired probability of detecting a true effect. Common convention: 0.80."}
_N = {"name": "n_total", "label": "Total sample size (N)", "kind": "number",
      "default": 50, "min": 2, "max": 1000000, "step": 1,
      "help": "The total number of participants (all groups combined) available for the study."}
_EFFECT_D = {"name": "effect_size", "label": "Cohen's d", "kind": "number",
             "default": 0.5, "min": 0.001, "max": 5, "step": 0.01,
             "help": "Cohen's d = |mean\u2081 \u2212 mean\u2082| / SD. Benchmarks: "
                     "small = 0.2, medium = 0.5, large = 0.8 (Cohen, 1992)."}
_EFFECT_F = {"name": "effect_size", "label": "Cohen's f", "kind": "number",
             "default": 0.25, "min": 0.001, "max": 5, "step": 0.01,
             "help": "Cohen's f for ANOVA/MANOVA. Benchmarks: "
                     "small = 0.10, medium = 0.25, large = 0.40 (Cohen, 1992)."}
_DROPOUT = {"name": "dropout_rate", "label": "Expected dropout / attrition rate",
            "kind": "number", "default": 0.0, "min": 0.0, "max": 0.5, "step": 0.01,
            "help": "Fraction of participants expected to drop out. The required "
                    "sample size is inflated by 1/(1\u2212rate) to compensate."}

_ALPHA_HELP = "A smaller \u03b1 reduces the chance of a false positive but raises the required sample size."
_POWER_HELP = "The desired probability of detecting a true effect. Common convention: 0.80."
_N_HELP = "The total number of participants (all groups combined) available for the study."
_ALT_HELP = "Two-sided tests the possibility of an effect in either direction; one-sided tests only one direction."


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
    import math as _math
    r = p["effect_size"]
    alpha, power = p["alpha"], p["power"]
    alt = p["alternative"]
    za = norm.ppf(1 - alpha / 2) if alt == "two-sided" else norm.ppf(1 - alpha)
    zb = norm.ppf(power)
    fisher_z = _math.atanh(r) if abs(r) < 1 else 1.0
    if mode == "A Priori":
        n = int(np.ceil(3 + ((za + zb) / fisher_z) ** 2))
        expl = (f"Required n for a correlation test to detect r = {r:.3f} "
                f"with \u03b1 = {alpha}, power = {power} (Fisher's z transformation).")
        power_out = power
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        z_beta = np.sqrt(n - 3) * fisher_z - za if n > 3 else 0
        power_out = float(norm.cdf(z_beta))
        expl = (f"Post-hoc power for correlation test with n = {n}, "
                f"r = {r:.3f}, \u03b1 = {alpha} (Fisher's z).")
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        r_min = _math.tanh((za + zb) / np.sqrt(n - 3)) if n > 3 else 0
        power_out = power
        expl = (f"Min detectable r for correlation test with n = {n}, "
                f"\u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Correlation (Pearson r)", "n": n, "r (min detectable)": round(r_min, 4),
            "\u03b1": alpha, "Power": round(power, 4),
        })
    elif mode == "Criterion":
        n = p.get("n_total", 0)
        z_a_crit = np.sqrt(n - 3) * fisher_z - zb if n > 3 else 0
        alpha_c = (norm.cdf(-z_a_crit) * 2 if alt == "two-sided" else norm.cdf(-z_a_crit))
        alpha_c = max(min(alpha_c, 0.5), 1e-6)
        power_out = power
        expl = (f"Required \u03b1 for correlation test with n = {n}, "
                f"r = {r:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Correlation (Pearson r)", "n": n, "r": round(r, 4),
            "\u03b1 (required)": round(alpha_c, 4), "Power": round(power, 4),
        })
    else:  # Compromise handled upstream
        n = p.get("n_total", 0)
        power_out = power
        expl = f"Compromise analysis for correlation with n = {n}, r = {r:.3f}."
    return _pack(mode, expl, None, {
        "Test": "Correlation (Pearson r)", "n": n, "r": round(r, 4),
        "\u03b1": alpha, "Power": round(power_out, 4),
    })


_t("correlation", label="Correlation (Pearson r)",
   params=[{"name": "effect_size", "label": "Expected |r|", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_correlation)


# ── 8. Regression R\u00b2 ──────────────────────────────────────────────────

def _regression(mode, p):
    from scipy.stats import ncf as ncf_dist, f as f_dist
    r2 = p["effect_size"]
    k = p["k_predictors"]
    alpha, power = p["alpha"], p["power"]
    if mode == "A Priori":
        n = None
        for nc in range(k + 2, 10000):
            dfd = nc - k - 1
            if dfd <= 0:
                continue
            ncp = r2 * nc
            f_crit = f_dist.ppf(1 - alpha, k, dfd)
            if 1 - ncf_dist.cdf(f_crit, k, dfd, ncp) >= power:
                n = nc
                break
        n = n or 0
        n = max(n, k + 2)
        expl = (f"Required n for multiple regression with {k} predictor(s) "
                f"to detect R\u00b2 = {r2:.3f} with \u03b1 = {alpha}, "
                f"power = {power} (non-central F).")
        power_out = power
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        dfd = n - k - 1
        if dfd > 0:
            ncp = r2 * n
            f_crit = f_dist.ppf(1 - alpha, k, dfd)
            power_out = float(1 - ncf_dist.cdf(f_crit, k, dfd, ncp))
        else:
            power_out = 0
        expl = (f"Post-hoc power for multiple regression with {k} predictor(s), "
                f"n = {n}, R\u00b2 = {r2:.3f}, \u03b1 = {alpha}.")
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        f2_out = None
        for f2t in np.arange(0.001, 2.0, 0.001):
            dfd = n - k - 1
            if dfd <= 0:
                break
            ncp = f2t * n
            f_crit = f_dist.ppf(1 - alpha, k, dfd)
            if 1 - ncf_dist.cdf(f_crit, k, dfd, ncp) >= power:
                f2_out = f2t
                break
        r2_out = f2_out / (1 + f2_out) if f2_out else 0
        power_out = power
        expl = (f"Min detectable R\u00b2 for multiple regression with {k} predictor(s), "
                f"n = {n}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Multiple Regression", "n": n, "Predictors (k)": k,
            "R\u00b2 (min detectable)": round(r2_out, 4), "f\u00b2": round(f2_out or 0, 4),
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:
        n = p.get("n_total", 0)
        power_out = power
        expl = f"Power analysis for multiple regression with {k} predictor(s), n = {n}."
    return _pack(mode, expl, None, {
        "Test": "Multiple Regression", "n": n, "Predictors (k)": k,
        "R\u00b2": round(r2, 4), "f\u00b2": round(r2 / (1 - r2) if r2 < 1 else 0, 4),
        "\u03b1": alpha, "Power": round(power_out, 4),
    })


_t("regression", label="Multiple Regression (R\u00b2)",
   params=[{"name": "effect_size", "label": "Expected R\u00b2", "kind": "number",
            "default": 0.10, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "k_predictors", "label": "Number of predictors (k)", "kind": "number",
            "default": 3, "min": 1, "max": 100, "step": 1},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_regression)


# ── 9. Logistic regression ────────────────────────────────────────────────

def _logistic(mode, p):
    k, ev_rate, or_val = p["k"], p["event_rate"], p["or"]
    alpha, power = p["alpha"], p["power"]
    alternative = p.get("alternative", "two-sided")
    if mode == "A Priori":
        n = _logistic_n_for_power(k, ev_rate, or_val, alpha, power, alternative)
        expl = (f"Required N = {n} for logistic regression with {k} predictor(s) "
                f"to detect OR = {or_val:.2f} (event rate {ev_rate:.2f}) "
                f"with \u03b1 = {alpha}, power = {power}. "
                f"Min 10\u00d7k = {10*k} events per predictor applied.")
        return _pack(mode, expl, None, {
            "Test": "Logistic Regression", "N": n, "Predictors (k)": k,
            "Event rate": round(ev_rate, 4), "OR": round(or_val, 3),
            "\u03b1": alpha, "Power": round(power, 4),
        })
    n = p.get("n_total", 0)
    if mode == "Post Hoc":
        power_out = _logistic_power(k, ev_rate, or_val, n, alpha, alternative)
        expl = (f"Power analysis for logistic regression with {k} predictor(s), "
                f"N = {n}, OR = {or_val:.2f}, event rate = {ev_rate:.2f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Logistic Regression", "N": n, "Predictors (k)": k,
            "Event rate": round(ev_rate, 4), "OR": round(or_val, 3),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    if mode == "Sensitivity":
        or_min = _solve_logistic_or(k, ev_rate, n, alpha, power, alternative)
        expl = (f"Min detectable OR for logistic regression with {k} predictor(s), "
                f"N = {n}, event rate = {ev_rate:.2f}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Logistic Regression", "N": n, "Predictors (k)": k,
            "Event rate": round(ev_rate, 4),
            "OR (min detectable)": round(or_min, 3) if or_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    alpha_req = _solve_logistic_alpha(k, ev_rate, or_val, n, power, alternative)
    expl = (f"Required \u03b1 for logistic regression with {k} predictor(s), "
            f"N = {n}, OR = {or_val:.2f}, event rate = {ev_rate:.2f}, power = {power}.")
    return _pack(mode, expl, None, {
        "Test": "Logistic Regression", "N": n, "Predictors (k)": k,
        "Event rate": round(ev_rate, 4), "OR": round(or_val, 3),
        "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    # Pr(X>Y) = 0.5 means stochastic equality → no effect exists, so no finite
    # sample size can be computed (statsmodels would raise a cryptic error).
    if not (0.5 < p_prob < 1):
        raise ValueError(
            "Pr(X \u00bb Y) must be STRICTLY greater than 0.5 and less than 1. "
            "Pr(X \u00bb Y) = 0.5 means the two groups are stochastically equal "
            "(no effect to detect). Enter a value such as 0.6\u20130.9."
        )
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
    ratio = p.get("ratio", 1.0)
    log_hr = np.log(hr)
    method = p.get("survival_method", "Event fraction")
    if mode == "A Priori":
        if abs(log_hr) < 1e-12:
            n_total, num_events = 0, 0
        else:
            num_events = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 \
                         * (ratio + 1) ** 2 / (ratio * log_hr ** 2)
            if method == "Median survival + duration":
                med_ctrl = p.get("median_survival", 12.0)
                study_dur = p.get("study_duration", 24.0)
                lambda_ctrl = np.log(2) / med_ctrl if med_ctrl > 0 else 0
                p_event_ctrl = 1 - np.exp(-lambda_ctrl * study_dur)
                p_event_trt = 1 - np.exp(-(lambda_ctrl / hr) * study_dur)
                p_event = (p_event_ctrl + ratio * p_event_trt) / (1 + ratio)
                ev_frac = p_event
                n_total = int(np.ceil(num_events / ev_frac)) if ev_frac > 0 else 0
            else:
                ev_frac = p.get("event_fraction", 0.5)
                n_total = int(np.ceil(num_events / ev_frac)) if ev_frac > 0 else 0
            n_total = int(n_total)
        n1 = int(np.ceil(n_total / (1 + ratio)))
        n2 = n_total - n1
        if method == "Median survival + duration":
            expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for log-rank test "
                    f"to detect HR = {hr:.2f} with median survival {p.get('median_survival', 12):.0f} "
                    f"months, study duration {p.get('study_duration', 24):.0f} months, "
                    f"\u03b1 = {alpha}, power = {power}. Events needed: {int(np.ceil(num_events))}.")
        else:
            expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for log-rank test "
                    f"to detect HR = {hr:.2f} with event fraction = {ev_frac:.2f}, "
                    f"\u03b1 = {alpha}, power = {power}. Events needed: {int(np.ceil(num_events))}.")
        return _pack(mode, expl, None, {
            "Test": "Log-rank test", "N": n_total, "Events": int(np.ceil(num_events)),
            "HR": round(hr, 3), "Method": method,
            "\u03b1": alpha, "Power": round(power, 4),
        })
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        ev_frac = p.get("event_fraction", 0.5)
        n_events = n_total * ev_frac
        if abs(log_hr) > 1e-12 and n_events > 0:
            ncp = abs(log_hr) * np.sqrt(n_events) / 2
            z_val = ncp - norm.ppf(1 - alpha / 2)
            power_out = float(norm.cdf(z_val))
        else:
            power_out = 0
        expl = (f"Post-hoc power for log-rank test with N = {n_total}, "
                f"HR = {hr:.2f}, events = {int(n_events)}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Log-rank test", "N": n_total, "Events": int(n_events),
            "HR": round(hr, 3), "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        ev_frac = p.get("event_fraction", 0.5)
        n_events = n_total * ev_frac
        if n_events > 0:
            hr_min = np.exp(2 * (norm.ppf(1 - alpha / 2) + norm.ppf(power)) / np.sqrt(n_events))
        else:
            hr_min = None
        expl = (f"Min detectable HR for log-rank test with N = {n_total}, "
                f"events = {int(n_events)}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Log-rank test", "N": n_total, "Events": int(n_events),
            "HR (min detectable)": round(hr_min, 4) if hr_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_total = p.get("n_total", 0)
        ev_frac = p.get("event_fraction", 0.5)
        n_events = n_total * ev_frac
        if abs(log_hr) > 1e-12 and n_events > 0:
            ncp = abs(log_hr) * np.sqrt(n_events) / 2
            z_a = ncp - norm.ppf(power)
            alpha_req = 2 * norm.cdf(-z_a)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for log-rank test with N = {n_total}, "
                f"HR = {hr:.2f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Log-rank test", "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
        })


_t("logrank", label="Log-Rank Test (Survival)",
   params=[{"name": "hr", "label": "Hazard ratio to detect", "kind": "number",
            "default": 1.5, "min": 1.01, "max": 10, "step": 0.05},
           {"name": "survival_method", "label": "Input method", "kind": "select",
            "default": "Event fraction", "options": [
                {"value": "Event fraction", "label": "Event fraction"},
                {"value": "Median survival + duration", "label": "Median survival + duration"},
            ]},
           {"name": "event_fraction", "label": "Expected event fraction", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 1.0, "step": 0.01,
            "when": {"survival_method": "Event fraction"}},
           {"name": "median_survival", "label": "Median survival, control (days/months)",
            "kind": "number", "default": 12.0, "min": 0.1, "max": 1000, "step": 0.5,
            "when": {"survival_method": "Median survival + duration"}},
           {"name": "study_duration", "label": "Study duration (accrual + follow-up)",
            "kind": "number", "default": 24.0, "min": 1, "max": 1000, "step": 0.5,
            "when": {"survival_method": "Median survival + duration"}},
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_rate
        if var_denom > 0 and n_events > 0:
            ncp = np.sqrt(var_denom * n_events)
            z_val = ncp - norm.ppf(1 - alpha / 2)
            power_out = float(norm.cdf(z_val))
        else:
            power_out = 0
        expl = (f"Post-hoc power for Cox regression with N = {n_total}, "
                f"HR = {hr:.2f}, events = {int(n_events)}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Cox Regression", "N": n_total, "Events": int(n_events),
            "HR": round(hr, 3), "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_rate
        if n_events > 0 and sd_x > 0:
            z_req = norm.ppf(1 - alpha / 2) + norm.ppf(power)
            hr_min = np.exp(z_req / (sd_x * np.sqrt(n_events * (1 - r2_x))))
        else:
            hr_min = None
        expl = (f"Min detectable HR for Cox regression with N = {n_total}, "
                f"events = {int(n_events)}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Cox Regression", "N": n_total, "Events": int(n_events),
            "HR (min detectable)": round(hr_min, 4) if hr_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_rate
        if var_denom > 0 and n_events > 0:
            ncp = np.sqrt(var_denom * n_events)
            z_a = ncp - norm.ppf(power)
            alpha_req = 2 * norm.cdf(-z_a)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for Cox regression with N = {n_total}, "
                f"HR = {hr:.2f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Cox Regression", "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    ratio = p.get("ratio", 1.0)
    alpha, power = p["alpha"], p["power"]
    etype = p.get("param_type", "Mean")
    if etype == "Proportion":
        p1_eq, p2_eq = p.get("p1_eq", 0.5), p.get("p2_eq", 0.5)
        d_prop = abs(p1_eq - p2_eq)
        d_e = margin - d_prop
        if d_e > 0:
            p_bar = (p1_eq + p2_eq) / 2
            se = np.sqrt(2 * p_bar * (1 - p_bar)) if 0 < p_bar < 1 else 1
            es_e = d_e / se if se > 0 else 0
            if mode == "A Priori":
                n1 = _solve_tost_n("Proportion", p1_eq - p2_eq, margin,
                                   p1_eq, p2_eq, 1.0, alpha, power, ratio)
                n2 = int(np.ceil(n1 * ratio)) if n1 else 0
                n_total = n1 + n2
                expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for TOST "
                        f"with margin = {margin:.2f}, expected proportions "
                        f"p\u2081 = {p1_eq:.3f}, p\u2082 = {p2_eq:.3f}, "
                        f"\u03b1 = {alpha}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST, Proportion)", "N": n_total,
                    "n\u2081": n1, "n\u2082": n2, "Margin": margin,
                    "p\u2081": p1_eq, "p\u2082": p2_eq,
                    "\u03b1": alpha, "Power": round(power, 4),
                })
            elif mode == "Post Hoc":
                n_total = p.get("n_total", 0)
                n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
                n2 = n_total - n1
                if n1 > 0:
                    power_out = _tost_power("Proportion", p1_eq - p2_eq, margin,
                                            p1_eq, p2_eq, 1.0, n1, n2, alpha)
                else:
                    power_out = 0
                expl = (f"Post-hoc power for TOST with N = {n_total}, "
                        f"margin = {margin:.2f}, p\u2081 = {p1_eq:.3f}, p\u2082 = {p2_eq:.3f}, "
                        f"\u03b1 = {alpha}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST, Proportion)", "N": n_total,
                    "Margin": margin, "\u03b1": alpha, "Power": round(power_out, 4),
                })
            elif mode == "Sensitivity":
                n_total = p.get("n_total", 0)
                n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
                n2 = n_total - n1
                if n1 > 0:
                    margin_min = _solve_tost_margin(
                        "Proportion", p1_eq - p2_eq, p1_eq, p2_eq, 1.0,
                        n1, n2, alpha, power)
                else:
                    margin_min = None
                expl = (f"Min detectable equivalence margin for TOST with N = {n_total}, "
                        f"\u03b1 = {alpha}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST, Proportion)", "N": n_total,
                    "Margin (min)": round(margin_min, 4) if margin_min else "\u2014",
                    "\u03b1": alpha, "Power": round(power, 4),
                })
            else:  # Criterion
                n_total = p.get("n_total", 0)
                n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
                if n1 > 0:
                    from scipy.optimize import brentq
                    def _f(a):
                        return _tost_power("Proportion", p1_eq - p2_eq, margin,
                                           p1_eq, p2_eq, 1.0, n1, n2, a) - power
                    try:
                        if _f(1e-6) * _f(0.5) < 0:
                            alpha_req = brentq(_f, 1e-6, 0.5)
                        else:
                            alpha_req = 0.05
                    except Exception:
                        alpha_req = 0.05
                else:
                    alpha_req = 0.5
                expl = (f"Required \u03b1 for TOST with N = {n_total}, "
                        f"margin = {margin:.2f}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST, Proportion)", "N": n_total,
                    "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
                })
        return _pack(mode, "Margin too small for proportion equivalence.", None, {
            "Test": "Equivalence (TOST, Proportion)", "N": 0,
            "Margin": margin, "\u03b1": alpha, "Power": round(power, 4),
        })
    else:
        exp_diff = p.get("expected_diff", 0)
        sd = p.get("sd", 1.0)
        d_e = margin - abs(exp_diff)
        if d_e > 0:
            es_e = d_e / sd
            if mode == "A Priori":
                n1 = _solve_tost_n("Mean", exp_diff, margin, 0.0, 0.0, sd,
                                   alpha, power, ratio)
                n2 = int(np.ceil(n1 * ratio)) if n1 else 0
                n_total = n1 + n2
            elif mode == "Post Hoc":
                n_total = p.get("n_total", 0)
                n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
                n2 = n_total - n1
                if n1 > 0:
                    power_out = _tost_power("Mean", exp_diff, margin,
                                            0.0, 0.0, sd, n1, n2, alpha)
                else:
                    power_out = 0
                expl = (f"Post-hoc power for TOST with N = {n_total}, "
                        f"margin = {margin:.2f}, diff = {exp_diff:.2f}, SD = {sd:.1f}, "
                        f"\u03b1 = {alpha}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST)", "N": n_total,
                    "Margin": margin, "\u03b1": alpha, "Power": round(power_out, 4),
                })
            elif mode == "Sensitivity":
                n_total = p.get("n_total", 0)
                n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
                if n1 > 0:
                    margin_min = _solve_tost_margin(
                        "Mean", exp_diff, 0.0, 0.0, sd, n1, n2, alpha, power)
                else:
                    margin_min = None
                expl = (f"Min detectable equivalence margin for TOST with N = {n_total}, "
                        f"\u03b1 = {alpha}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST)", "N": n_total,
                    "Margin (min)": round(margin_min, 4) if margin_min else "\u2014",
                    "\u03b1": alpha, "Power": round(power, 4),
                })
            else:  # Criterion
                n_total = p.get("n_total", 0)
                n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
                if n1 > 0:
                    from scipy.optimize import brentq
                    def _f(a):
                        return _tost_power("Mean", exp_diff, margin,
                                           0.0, 0.0, sd, n1, n2, a) - power
                    try:
                        if _f(1e-6) * _f(0.5) < 0:
                            alpha_req = brentq(_f, 1e-6, 0.5)
                        else:
                            alpha_req = 0.05
                    except Exception:
                        alpha_req = 0.05
                else:
                    alpha_req = 0.5
                expl = (f"Required \u03b1 for TOST with N = {n_total}, "
                        f"margin = {margin:.2f}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST)", "N": n_total,
                    "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
                })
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
   params=[{"name": "param_type", "label": "Parameter type", "kind": "select",
            "default": "Mean", "options": [
                {"value": "Mean", "label": "Mean"},
                {"value": "Proportion", "label": "Proportion"},
            ]},
           {"name": "margin", "label": "Equivalence margin (\u03b4)", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 5, "step": 0.01},
           {"name": "expected_diff", "label": "Expected true difference (Mean)", "kind": "number",
            "default": 0.0, "min": 0.0, "max": 5, "step": 0.01,
            "when": {"param_type": "Mean"}},
           {"name": "sd", "label": "Common SD (Mean)", "kind": "number",
            "default": 1.0, "min": 0.01, "max": 100, "step": 0.1,
            "when": {"param_type": "Mean"}},
           {"name": "p1_eq", "label": "Proportion group 1 (Prop)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01,
            "when": {"param_type": "Proportion"}},
           {"name": "p2_eq", "label": "Proportion group 2 (Prop)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01,
            "when": {"param_type": "Proportion"}},
           _ALPHA, _POWER,
           {"name": "ratio", "label": "Allocation ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1}], compute=_equiv)


# ── 15. Repeated-measures ANOVA ───────────────────────────────────────────

def _rm_anova(mode, p):
    f_eff, alpha, power = p["effect_size"], p["alpha"], p["power"]
    k, m, rho, eps = p["k"], p["m"], p["rho"], p["epsilon"]
    deff = (1 + (m - 1) * rho) / m
    if mode == "A Priori":
        n_adj = max(_solve_rm_n(f_eff, k, m, rho, eps, alpha, power), 2)
        n_total = n_adj * k
        expl = (f"Required n = {n_adj} per group ({k} groups, N = {n_total}) for RM-ANOVA "
                f"with {m} measurements, \u03c1 = {rho:.2f}, \u03b5 = {eps:.2f}, "
                f"DEFF = {deff:.3f}, Cohen\u2019s f = {f_eff:.3f}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Repeated-Measures ANOVA", "Groups": k, "Measurements": m,
            "Per group (n)": n_adj, "N": n_total,
            "\u03c1": round(rho, 3), "\u03b5": round(eps, 3),
            "DEFF": round(deff, 3),
            "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
            "Power": round(power, 4),
        })
    elif mode == "Post Hoc":
        n_adj = p.get("n_total", 0)
        n_total = n_adj * k
        if f_eff > 0 and n_adj > 0:
            power_out = _rm_power(f_eff, k, m, rho, eps, n_adj, alpha)
        else:
            power_out = 0
        expl = (f"Post-hoc power for RM-ANOVA with {k} groups, "
                f"n = {n_adj}/group (N = {n_total}), f = {f_eff:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Repeated-Measures ANOVA", "Groups": k, "Measurements": m,
            "Per group (n)": n_adj, "N": n_total,
            "\u03c1": round(rho, 3), "\u03b5": round(eps, 3),
            "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
            "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_adj = p.get("n_total", 0)
        n_total = n_adj * k
        if n_adj > 0:
            f_min = _solve_rm_f(k, m, rho, eps, n_adj, alpha, power)
        else:
            f_min = None
        expl = (f"Min detectable Cohen\u2019s f for RM-ANOVA with {k} groups, "
                f"n = {n_adj}/group, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Repeated-Measures ANOVA", "Groups": k, "Measurements": m,
            "Per group (n)": n_adj, "N": n_total,
            "f (min detectable)": round(f_min, 4) if f_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_adj = p.get("n_total", 0)
        n_total = n_adj * k
        if f_eff > 0 and n_adj > 0:
            alpha_req = _solve_rm_alpha(f_eff, k, m, rho, eps, n_adj, power)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for RM-ANOVA with {k} groups, "
                f"n = {n_adj}/group, f = {f_eff:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Repeated-Measures ANOVA", "Groups": k,
            "Per group (n)": n_adj, "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n_cell = p.get("n_total", 0)
        n_total = n_cell * rows * cols
        if f_use > 0 and n_cell > 0:
            power_out = solver.solve_power(
                effect_size=f_use, nobs=n_cell, alpha=alpha, k_groups=k_use)
        else:
            power_out = 0
        expl = (f"Post-hoc power for two-way ANOVA ({rows}\u00d7{cols}), "
                f"n = {n_cell}/cell, focus = {focus}, f = {f_use:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
            "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
            "Cohen\u2019s f": round(f_use, 4), "\u03b1": alpha,
            "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_cell = p.get("n_total", 0)
        n_total = n_cell * rows * cols
        if n_cell > 0 and k_use > 0:
            f_min = solver.solve_power(
                nobs=n_cell, alpha=alpha, power=power, k_groups=k_use)
        else:
            f_min = None
        expl = (f"Min detectable Cohen\u2019s f for two-way ANOVA ({rows}\u00d7{cols}), "
                f"n = {n_cell}/cell, focus = {focus}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
            "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
            "f (min detectable)": round(f_min, 4) if f_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_cell = p.get("n_total", 0)
        n_total = n_cell * rows * cols
        if f_use > 0 and n_cell > 0:
            from scipy.optimize import brentq
            def _f(a):
                return solver.solve_power(
                    effect_size=f_use, nobs=n_cell, alpha=a, k_groups=k_use) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_req = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_req = 0.05
            except Exception:
                alpha_req = 0.05
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for two-way ANOVA ({rows}\u00d7{cols}), "
                f"n = {n_cell}/cell, focus = {focus}, f = {f_use:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
            "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_cases = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        if delta > 0 and v_auc > 0 and n_cases > 0:
            z_val = delta * np.sqrt(n_cases / v_auc) - norm.ppf(1 - alpha / 2)
            power_out = float(norm.cdf(z_val))
        else:
            power_out = 0
        expl = (f"Post-hoc power for ROC/AUC with N = {n_total}, "
                f"AUC = {auc:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "ROC / AUC", "N": n_total, "AUC": round(auc, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_cases = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        if n_cases > 0 and v_auc > 0:
            delta_min = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) * np.sqrt(v_auc / n_cases)
            auc_min = null_auc + delta_min
        else:
            auc_min = None
        expl = (f"Min detectable AUC for ROC analysis with N = {n_total}, "
                f"\u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "ROC / AUC", "N": n_total,
            "AUC (min detectable)": round(auc_min, 4) if auc_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_cases = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        if delta > 0 and v_auc > 0 and n_cases > 0:
            z_a = delta * np.sqrt(n_cases / v_auc) - norm.ppf(power)
            alpha_req = 2 * norm.cdf(-z_a)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for ROC/AUC with N = {n_total}, "
                f"AUC = {auc:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "ROC / AUC", "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        nk = null_kappa * (1 - null_kappa)
        if dk > 0 and nk > 0 and n > 0:
            z_val = dk * np.sqrt(n / nk) - norm.ppf(1 - alpha / 2)
            power_out = float(norm.cdf(z_val))
        else:
            power_out = 0
        expl = (f"Post-hoc power for Cohen\u2019s \u03ba with N = {n}, "
                f"\u03ba = {kappa:.3f}, null \u03ba = {null_kappa:.2f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Cohen\u2019s Kappa", "N": n, "Raters": raters, "Categories": cats,
            "\u03ba": round(kappa, 4), "Null \u03ba": round(null_kappa, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        nk = null_kappa * (1 - null_kappa)
        if nk > 0 and n > 0:
            dk_min = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) * np.sqrt(nk / n)
            kappa_min = null_kappa + dk_min
        else:
            kappa_min = None
        expl = (f"Min detectable \u03ba for Cohen\u2019s \u03ba with N = {n}, "
                f"\u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Cohen\u2019s Kappa", "N": n, "Raters": raters, "Categories": cats,
            "\u03ba (min detectable)": round(kappa_min, 4) if kappa_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n = p.get("n_total", 0)
        nk = null_kappa * (1 - null_kappa)
        if dk > 0 and nk > 0 and n > 0:
            z_a = dk * np.sqrt(n / nk) - norm.ppf(power)
            alpha_req = 2 * norm.cdf(-z_a)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for Cohen\u2019s \u03ba with N = {n}, "
                f"\u03ba = {kappa:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Cohen\u2019s Kappa", "N": n,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n_ind = n1 / deff
        if d > 0 and n_ind > 1:
            power_out = solver.solve_power(
                effect_size=d, nobs1=n_ind, alpha=alpha,
                ratio=ratio, alternative=p["alternative"])
        else:
            power_out = 0
        expl = (f"Post-hoc power for cluster RCT with N = {n_total}, "
                f"DEFF = {deff:.2f}, d = {d:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Cluster RCT", "N": n_total, "DEFF": round(deff, 3),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n_ind = n1 / deff
        if n_ind > 1:
            d_min = solver.solve_power(
                nobs1=n_ind, alpha=alpha, power=power,
                ratio=ratio, alternative=p["alternative"])
        else:
            d_min = None
        expl = (f"Min detectable Cohen\u2019s d for cluster RCT with N = {n_total}, "
                f"DEFF = {deff:.2f}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Cluster RCT", "N": n_total, "DEFF": round(deff, 3),
            "d (min detectable)": round(d_min, 4) if d_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n_ind = n1 / deff
        if d > 0 and n_ind > 1:
            from scipy.optimize import brentq
            def _f(a):
                return solver.solve_power(
                    effect_size=d, nobs1=n_ind, alpha=a,
                    ratio=ratio, alternative=p["alternative"]) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_req = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_req = 0.05
            except Exception:
                alpha_req = 0.05
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for cluster RCT with N = {n_total}, "
                f"DEFF = {deff:.2f}, d = {d:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Cluster RCT", "N": n_total, "DEFF": round(deff, 3),
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        if ptype == "Mean":
            sd = p["sd"]
            hw_actual = norm.ppf(1 - ca / 2) * sd / np.sqrt(n) if n > 0 else float("inf")
        else:
            prop = p["prop"]
            hw_actual = norm.ppf(1 - ca / 2) * np.sqrt(prop * (1 - prop) / n) if n > 0 else float("inf")
        expl = (f"Achieved CI half-width = {hw_actual:.4f} for N = {n}, "
                f"{cl:.0f}% confidence, {ptype.lower()}.")
        return _pack(mode, expl, None, {
            "Test": "Precision / CI Width", "N": n, "Parameter": ptype,
            "Achieved half-width": round(hw_actual, 4),
            "Confidence level": f"{cl:.0f}%", "\u03b1": round(ca, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        if ptype == "Mean":
            sd = p["sd"]
            hw_min = norm.ppf(1 - ca / 2) * sd / np.sqrt(n) if n > 0 else float("inf")
        else:
            prop = p["prop"]
            hw_min = norm.ppf(1 - ca / 2) * np.sqrt(prop * (1 - prop) / n) if n > 0 else float("inf")
        expl = (f"Min achievable CI half-width = {hw_min:.4f} for N = {n}, "
                f"{cl:.0f}% confidence, {ptype.lower()}.")
        return _pack(mode, expl, None, {
            "Test": "Precision / CI Width", "N": n, "Parameter": ptype,
            "Min half-width": round(hw_min, 4),
            "Confidence level": f"{cl:.0f}%", "\u03b1": round(ca, 4),
        })
    else:  # Criterion — not applicable for precision
        return _pack(mode, "Criterion mode is not applicable for precision analysis.", None, {
            "Test": "Precision / CI Width", "N": 0,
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
            "default": 1.0, "min": 0.01, "max": 100, "step": 0.1,
            "when": {"param_type": "Mean"}},
           {"name": "prop", "label": "Proportion (p)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01,
            "when": {"param_type": "Proportion"}}],
   compute=_precision)


# ── 21. Pilot study ───────────────────────────────────────────────────────

def _pilot(mode, p):
    method = p["method"]
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        expl = (f"Pilot study with N = {n} per group. "
                f"This provides preliminary estimates for a future definitive trial.")
        return _pack(mode, expl, None, {
            "Test": "Pilot Study", "N per group": n, "Method": method,
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        if p.get("param_type", "Mean") == "Mean" and method == "Precision-based":
            hw = p.get("half_width", 0.5)
            cl = p.get("conf_level", 95)
            ca = 1 - cl / 100
            sd = p.get("sd", 1.0)
            hw_min = norm.ppf(1 - ca / 2) * sd / np.sqrt(n) if n > 0 else float("inf")
            expl = (f"Min achievable half-width = {hw_min:.4f} for pilot N = {n}.")
        else:
            expl = (f"Pilot study sensitivity for N = {n} per group.")
        return _pack(mode, expl, None, {
            "Test": "Pilot Study", "N per group": n, "Method": method,
        })
    else:  # Criterion — not applicable for pilot
        return _pack(mode, "Criterion mode is not applicable for pilot study planning.", None, {
            "Test": "Pilot Study", "N per group": 0,
        })


_t("pilot", label="Pilot / Feasibility Study",
   params=[{"name": "method", "label": "Method", "kind": "select",
            "default": "Rule of thumb", "options": [
                {"value": "Rule of thumb", "label": "Rule of thumb"},
                {"value": "Precision-based", "label": "Precision-based"},
                {"value": "Fraction of main", "label": "Fraction of main trial"},
            ]},
           {"name": "n_per_group", "label": "N per group (rule of thumb)", "kind": "number",
            "default": 12, "min": 1, "max": 200, "step": 1,
            "when": {"method": "Rule of thumb"}},
           {"name": "half_width", "label": "CI half-width", "kind": "number",
            "default": 0.5, "min": 0.01, "max": 10, "step": 0.01,
            "when": {"method": "Precision-based"}},
           {"name": "conf_level", "label": "Confidence level (%)", "kind": "number",
            "default": 95, "min": 50, "max": 99.9, "step": 0.5,
            "when": {"method": "Precision-based"}},
           {"name": "param_type", "label": "Parameter type", "kind": "select",
            "default": "Mean", "options": [
                {"value": "Mean", "label": "Mean"},
                {"value": "Proportion", "label": "Proportion"},
            ], "when": {"method": "Precision-based"}},
           {"name": "sd", "label": "SD", "kind": "number",
            "default": 1.0, "min": 0.01, "max": 100, "step": 0.1,
            "when": {"method": "Precision-based", "param_type": "Mean"}},
           {"name": "prop", "label": "Proportion", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01,
            "when": {"method": "Precision-based", "param_type": "Proportion"}},
           {"name": "main_n", "label": "Main trial N per group", "kind": "number",
            "default": 200, "min": 10, "max": 100000, "step": 10,
            "when": {"method": "Fraction of main"}},
           {"name": "fraction", "label": "Fraction of main trial", "kind": "number",
            "default": 0.1, "min": 0.01, "max": 1.0, "step": 0.01,
            "when": {"method": "Fraction of main"}}],
   compute=_pilot)


# ── 22. Wilcoxon signed-rank ──────────────────────────────────────────────

def _wilcoxon_sr(mode, p):
    from statsmodels.stats.power import NormalIndPower
    p_prob, are = p["effect_size"], p["are"]
    if not (0.5 < p_prob < 1):
        raise ValueError(
            "Pr(positive difference) must be STRICTLY greater than 0.5 and less than 1. "
            "Pr(pos) = 0.5 means no systematic effect exists to detect."
        )
    d_wsr = np.sqrt(3) * (p_prob - 0.5) * 2
    alpha, power = p["alpha"], p["power"]
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        if d_wsr > 0 and n > 0:
            power_out = NormalIndPower().solve_power(
                effect_size=abs(d_wsr), nobs1=n * are, alpha=alpha,
                alternative=p["alternative"])
        else:
            power_out = 0
        expl = (f"Post-hoc power for Wilcoxon signed-rank with n = {n}, "
                f"Pr(pos) = {p_prob:.3f}, \u03b1 = {alpha}, ARE = {are:.3f}.")
        return _pack(mode, expl, None, {
            "Test": "Wilcoxon Signed-Rank", "n": n,
            "Pr(pos)": round(p_prob, 4), "ARE": round(are, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        if n > 0 and are > 0:
            d_min = NormalIndPower().solve_power(
                nobs1=n * are, alpha=alpha, power=power,
                alternative=p["alternative"])
            p_min = 0.5 + d_min / (np.sqrt(12) * 2)
        else:
            p_min = None
        expl = (f"Min detectable Pr(pos) for Wilcoxon signed-rank with n = {n}, "
                f"\u03b1 = {alpha}, power = {power}, ARE = {are:.3f}.")
        return _pack(mode, expl, None, {
            "Test": "Wilcoxon Signed-Rank", "n": n,
            "Pr(pos) (min)": round(p_min, 4) if p_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n = p.get("n_total", 0)
        if d_wsr > 0 and n > 0:
            from scipy.stats import norm as _norm
            z_a = _norm.ppf(power) + abs(d_wsr) * np.sqrt(n * are)
            alpha_req = 2 * _norm.cdf(-z_a) if p["alternative"] == "two-sided" else _norm.cdf(-z_a)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for Wilcoxon signed-rank with n = {n}, "
                f"Pr(pos) = {p_prob:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Wilcoxon Signed-Rank", "n": n,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        n_total = n * k
        if f_eff > 0 and n > 0:
            n_indep = n * are
            power_out = FTestAnovaPower().solve_power(
                effect_size=f_eff, nobs=n_indep * k, alpha=alpha, k_groups=k)
        else:
            power_out = 0
        expl = (f"Post-hoc power for Kruskal-Wallis with {k} groups, "
                f"n = {n}/group (N = {n_total}), f = {f_eff:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Kruskal-Wallis", "Groups": k, "Per group": n, "N": n_total,
            "Cohen\u2019s f": round(f_eff, 4), "ARE": round(are, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        n_total = n * k
        if n > 0 and k > 0:
            n_indep = n * are
            f_min = FTestAnovaPower().solve_power(
                nobs=n_indep * k, alpha=alpha, power=power, k_groups=k)
        else:
            f_min = None
        expl = (f"Min detectable Cohen\u2019s f for Kruskal-Wallis with {k} groups, "
                f"n = {n}/group, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Kruskal-Wallis", "Groups": k, "Per group": n, "N": n_total,
            "f (min detectable)": round(f_min, 4) if f_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n = p.get("n_total", 0)
        n_total = n * k
        if f_eff > 0 and n > 0:
            n_indep = n * are
            # Search for alpha
            from scipy.optimize import brentq
            def _f(a):
                return FTestAnovaPower().solve_power(
                    effect_size=f_eff, nobs=n_indep * k, alpha=a, k_groups=k) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_req = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_req = 0.05
            except Exception:
                alpha_req = 0.05
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for Kruskal-Wallis with {k} groups, "
                f"n = {n}/group, f = {f_eff:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Kruskal-Wallis", "Groups": k, "Per group": n, "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        n_total = n * k
        if f_fr > 0 and n > 0:
            n_indep = n * are / m
            power_out = FTestAnovaPower().solve_power(
                effect_size=f_fr, nobs=n_indep * k, alpha=alpha, k_groups=k)
        else:
            power_out = 0
        expl = (f"Post-hoc power for Friedman test with {k} groups, "
                f"n = {n}/group, W = {w:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Friedman Test", "Groups": k, "Measurements": m,
            "Per group": n, "N": n_total, "Kendall\u2019s W": round(w, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        n_total = n * k
        if n > 0 and k > 0:
            n_indep = n * are / m
            f_min = FTestAnovaPower().solve_power(
                nobs=n_indep * k, alpha=alpha, power=power, k_groups=k)
            w_min = f_min ** 2 / (1 + f_min ** 2) if f_min else None
        else:
            w_min = None
        expl = (f"Min detectable Kendall\u2019s W for Friedman test with {k} groups, "
                f"n = {n}/group, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Friedman Test", "Groups": k, "Measurements": m,
            "Per group": n, "N": n_total,
            "W (min detectable)": round(w_min, 4) if w_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n = p.get("n_total", 0)
        n_total = n * k
        if f_fr > 0 and n > 0:
            n_indep = n * are / m
            from scipy.optimize import brentq
            def _f(a):
                return FTestAnovaPower().solve_power(
                    effect_size=f_fr, nobs=n_indep * k, alpha=a, k_groups=k) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_req = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_req = 0.05
            except Exception:
                alpha_req = 0.05
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for Friedman test with {k} groups, "
                f"n = {n}/group, W = {w:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Friedman Test", "Groups": k, "Measurements": m,
            "Per group": n, "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        if dm > 0 and pdisc > 0 and n > 0:
            z_val = dm * np.sqrt(n / pdisc) - norm.ppf(1 - alpha / 2)
            power_out = float(norm.cdf(z_val))
        else:
            power_out = 0
        expl = (f"Post-hoc power for McNemar\u2019s test with N = {n} pairs, "
                f"p\u2099 = {p_b:.3f}, p\u2099 = {p_c:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "McNemar\u2019s Test", "Pairs (N)": n,
            "p\u2099": round(p_b, 4), "p\u2099": round(p_c, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        if pdisc > 0 and n > 0:
            dm_min = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) * np.sqrt(pdisc / n)
        else:
            dm_min = None
        expl = (f"Min detectable discordant-proportion difference for McNemar\u2019s "
                f"with N = {n} pairs, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "McNemar\u2019s Test", "Pairs (N)": n,
            "|p\u2099\u2093-p\u2099\u2092| (min)": round(dm_min, 4) if dm_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n = p.get("n_total", 0)
        if dm > 0 and pdisc > 0 and n > 0:
            z_req = dm * np.sqrt(n / pdisc) - norm.ppf(power)
            alpha_req = 2 * norm.cdf(-z_req) if p["alternative"] == "two-sided" else norm.cdf(-z_req)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for McNemar\u2019s test with N = {n} pairs, "
                f"p\u2099 = {p_b:.3f}, p\u2099 = {p_c:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "McNemar\u2019s Test", "Pairs (N)": n,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    if mode == "A Priori":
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
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        if abs(d) > 0 and n1 > 0:
            power_out = NormalIndPower().solve_power(
                effect_size=d, nobs1=n1 * are, alpha=alpha,
                ratio=ratio, alternative=p["alternative"])
        else:
            power_out = 0
        expl = (f"Post-hoc power for Fisher\u2019s exact test with N = {n_total}, "
                f"p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Fisher\u2019s Exact", "N": n_total,
            "p\u2081": p1, "p\u2082": p2,
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        if n1 > 0 and are > 0:
            d_min = NormalIndPower().solve_power(
                nobs1=n1 * are, alpha=alpha, power=power,
                ratio=ratio, alternative=p["alternative"])
        else:
            d_min = None
        expl = (f"Min detectable Cohen\u2019s h for Fisher\u2019s exact test with "
                f"N = {n_total}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Fisher\u2019s Exact", "N": n_total,
            "h (min detectable)": round(d_min, 4) if d_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        if abs(d) > 0 and n1 > 0:
            from scipy.optimize import brentq
            def _f(a):
                return NormalIndPower().solve_power(
                    effect_size=d, nobs1=n1 * are, alpha=a,
                    ratio=ratio, alternative=p["alternative"]) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_req = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_req = 0.05
            except Exception:
                alpha_req = 0.05
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for Fisher\u2019s exact test with N = {n_total}, "
                f"p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Fisher\u2019s Exact", "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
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
    from scipy.stats import ncf as ncf, f as f_dist
    k, dv, f2, rho = p["k_groups"], p["dv"], p["f2"], p["rho"]
    alpha, power = p["alpha"], p["power"]
    mtest = p.get("manova_test", "Pillai's Trace")
    u = dv
    v_num = k - 1
    if mode == "A Priori":
        n_total = None
        for n_try in range(k * dv + 2, 5000):
            v_den = n_try - k - dv
            if v_den <= 0:
                continue
            s_val = min(u, v_num)
            df1 = u * v_num
            if mtest == "Pillai's Trace":
                df2 = s_val * (v_den - dv + 1) + 4
            elif mtest == "Wilks' Lambda":
                t_val = max(np.sqrt((u**2 * v_num**2 - 4) / max(u**2 + v_num**2 - 5, 1)), 1)
                df2 = (v_den - (u - v_num + 1) / 2) * t_val - (u * v_num - 2) / 2
            elif mtest == "Hotelling-Lawley Trace":
                df2 = s_val * (v_den - dv - 1) + 4
            else:  # Roy's Largest Root
                df2 = v_den - u + s_val + 2
            ncp = f2 * n_try * (1 - rho)
            f_crit = f_dist.ppf(1 - alpha, df1, df2)
            p_cur = 1 - ncf.cdf(f_crit, df1, df2, ncp)
            if p_cur >= power:
                n_total = n_try
                break
        n_total = n_total or 0
        n_per_g = int(np.ceil(n_total / k))
        n_total = n_per_g * k
        expl = (f"Required N = {n_total} ({k} groups, {dv} DVs) for MANOVA "
                f"({mtest}) with f\u00b2 = {f2:.4f}, \u03c1 = {rho:.2f}, "
                f"\u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
            "Test statistic": mtest, "f\u00b2": round(f2, 4), "\u03c1": round(rho, 3),
            "\u03b1": alpha, "Power": round(power, 4),
        })
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        v_den = n_total - k - dv
        if v_den > 0 and f2 > 0:
            s_val = min(u, v_num)
            df1 = u * v_num
            if mtest == "Pillai's Trace":
                df2 = s_val * (v_den - dv + 1) + 4
            elif mtest == "Wilks' Lambda":
                t_val = max(np.sqrt((u**2 * v_num**2 - 4) / max(u**2 + v_num**2 - 5, 1)), 1)
                df2 = (v_den - (u - v_num + 1) / 2) * t_val - (u * v_num - 2) / 2
            elif mtest == "Hotelling-Lawley Trace":
                df2 = s_val * (v_den - dv - 1) + 4
            else:
                df2 = v_den - u + s_val + 2
            ncp = f2 * n_total * (1 - rho)
            f_crit = f_dist.ppf(1 - alpha, df1, df2)
            power_out = float(1 - ncf.cdf(f_crit, df1, df2, ncp))
        else:
            power_out = 0
        expl = (f"Post-hoc power for MANOVA ({mtest}) with N = {n_total}, "
                f"f\u00b2 = {f2:.4f}, \u03c1 = {rho:.2f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
            "Test statistic": mtest, "f\u00b2": round(f2, 4),
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        v_den = n_total - k - dv
        if v_den > 0:
            # Search for f2
            s_val = min(u, v_num)
            df1 = u * v_num
            f2_min = None
            for f2_try in np.arange(0.001, 2.0, 0.005):
                if mtest == "Pillai's Trace":
                    df2 = s_val * (v_den - dv + 1) + 4
                elif mtest == "Wilks' Lambda":
                    t_val = max(np.sqrt((u**2 * v_num**2 - 4) / max(u**2 + v_num**2 - 5, 1)), 1)
                    df2 = (v_den - (u - v_num + 1) / 2) * t_val - (u * v_num - 2) / 2
                elif mtest == "Hotelling-Lawley Trace":
                    df2 = s_val * (v_den - dv - 1) + 4
                else:
                    df2 = v_den - u + s_val + 2
                ncp = f2_try * n_total * (1 - rho)
                f_crit = f_dist.ppf(1 - alpha, df1, df2)
                p_cur = 1 - ncf.cdf(f_crit, df1, df2, ncp)
                if p_cur >= power:
                    f2_min = f2_try
                    break
        else:
            f2_min = None
        expl = (f"Min detectable f\u00b2 for MANOVA ({mtest}) with N = {n_total}, "
                f"\u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
            "Test statistic": mtest,
            "f\u00b2 (min detectable)": round(f2_min, 4) if f2_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n_total = p.get("n_total", 0)
        v_den = n_total - k - dv
        if v_den > 0 and f2 > 0:
            from scipy.optimize import brentq
            s_val = min(u, v_num)
            df1 = u * v_num
            if mtest == "Pillai's Trace":
                df2 = s_val * (v_den - dv + 1) + 4
            else:
                df2 = v_den - u + s_val + 2
            ncp = f2 * n_total * (1 - rho)
            def _f(a):
                f_crit = f_dist.ppf(1 - a, df1, df2)
                return float(1 - ncf.cdf(f_crit, df1, df2, ncp)) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_req = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_req = 0.05
            except Exception:
                alpha_req = 0.05
        else:
            alpha_req = 0.5
        expl = (f"Required \u03b1 for MANOVA ({mtest}) with N = {n_total}, "
                f"f\u00b2 = {f2:.4f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "MANOVA", "N": n_total, "Groups": k,
            "Test statistic": mtest,
            "\u03b1 (required)": round(alpha_req, 4), "Power": round(power, 4),
        })


_t("manova", label="MANOVA",
   params=[{"name": "manova_test", "label": "Test statistic", "kind": "select",
            "default": "Pillai's Trace", "options": [
                {"value": "Pillai's Trace", "label": "Pillai's Trace"},
                {"value": "Wilks' Lambda", "label": "Wilks' Lambda"},
                {"value": "Hotelling-Lawley Trace", "label": "Hotelling-Lawley Trace"},
                {"value": "Roy's Largest Root", "label": "Roy's Largest Root"},
            ]},
           {"name": "k_groups", "label": "Number of groups", "kind": "number",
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
    alternative = p.get("alternative", "two-sided")
    if mode == "A Priori":
        n = None
        if p0 != p1:
            for n_try in range(3, 10000):
                if alternative == "two-sided":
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
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        if p0 != p1 and n > 0:
            if alternative == "two-sided":
                clo = binom.ppf(alpha / 2, n, p0)
                chi = binom.ppf(1 - alpha / 2, n, p0)
                power_out = binom.cdf(chi, n, p1) - binom.cdf(clo - 1, n, p1)
            elif p1 > p0:
                crit = binom.ppf(1 - alpha, n, p0)
                power_out = 1 - binom.cdf(crit - 1, n, p1)
            else:
                crit = binom.ppf(alpha, n, p0)
                power_out = binom.cdf(crit, n, p1)
        else:
            power_out = 0
        expl = (f"Post-hoc power for binomial exact test with N = {n}, "
                f"\u03c0\u2080 = {p0:.3f}, \u03c0\u2081 = {p1:.3f}, \u03b1 = {alpha}.")
        return _pack(mode, expl, None, {
            "Test": "Binomial Exact", "N": n, "\u03c0\u2080": p0, "\u03c0\u2081": p1,
            "\u03b1": alpha, "Power": round(power_out, 4),
        })
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        # Find min p1 that achieves power
        p1_min = None
        if n > 0:
            for p1_try in np.linspace(p0 + 0.001, min(0.999, p0 + 0.5), 200):
                if alternative == "two-sided":
                    clo = binom.ppf(alpha / 2, n, p0)
                    chi = binom.ppf(1 - alpha / 2, n, p0)
                    pp = binom.cdf(chi, n, p1_try) - binom.cdf(clo - 1, n, p1_try)
                elif p1_try > p0:
                    crit = binom.ppf(1 - alpha, n, p0)
                    pp = 1 - binom.cdf(crit - 1, n, p1_try)
                else:
                    crit = binom.ppf(alpha, n, p0)
                    pp = binom.cdf(crit, n, p1_try)
                if pp >= power:
                    p1_min = p1_try
                    break
        expl = (f"Min detectable \u03c0\u2081 for binomial exact test with N = {n}, "
                f"\u03c0\u2080 = {p0:.3f}, \u03b1 = {alpha}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Binomial Exact", "N": n, "\u03c0\u2080": p0,
            "\u03c0\u2081 (min detectable)": round(p1_min, 4) if p1_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        })
    else:  # Criterion
        n = p.get("n_total", 0)
        # Find max alpha that achieves power
        alpha_max = None
        if p0 != p1 and n > 0:
            from scipy.optimize import brentq
            def _f(a):
                if alternative == "two-sided":
                    clo = binom.ppf(a / 2, n, p0)
                    chi = binom.ppf(1 - a / 2, n, p0)
                    return (binom.cdf(chi, n, p1) - binom.cdf(clo - 1, n, p1)) - power
                elif p1 > p0:
                    crit = binom.ppf(1 - a, n, p0)
                    return (1 - binom.cdf(crit - 1, n, p1)) - power
                else:
                    crit = binom.ppf(a, n, p0)
                    return (binom.cdf(crit, n, p1)) - power
            try:
                if _f(1e-6) * _f(0.5) < 0:
                    alpha_max = brentq(_f, 1e-6, 0.5)
                else:
                    alpha_max = 0.05
            except Exception:
                alpha_max = 0.05
        else:
            alpha_max = 0.5
        expl = (f"Required \u03b1 for binomial exact test with N = {n}, "
                f"\u03c0\u2080 = {p0:.3f}, \u03c0\u2081 = {p1:.3f}, power = {power}.")
        return _pack(mode, expl, None, {
            "Test": "Binomial Exact", "N": n,
            "\u03b1 (required)": round(alpha_max, 4), "Power": round(power, 4),
        })


_t("binomial", label="Binomial Exact Test",
   params=[{"name": "p0", "label": "Null proportion (\u03c0\u2080)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "p1", "label": "Alternative proportion (\u03c0\u2081)", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           _ALPHA, _POWER, _ALT], compute=_binomial)


# ── Simulation-based Power (Monte Carlo) ─────────────────────────────────

def _simulate(mode, p):
    import numpy as np
    from scipy.stats import ttest_ind, mannwhitneyu

    sim_test = p.get("sim_test", "Independent t-test (pooled)")
    alpha = float(p.get("alpha", 0.05))
    n_sim = max(10, min(int(p.get("n_sim", 1000)), 10000))
    n_per = max(2, int(p.get("n_per", 50)))
    dist_type = p.get("dist_type", "Normal")
    mu1 = float(p.get("mu1", 0))
    mu2 = float(p.get("mu2", 0.5))
    sd = float(p.get("sd", 1))

    def run_power(n_per, n_sim, rng):
        rejects = 0
        if sim_test == "Two-proportion z-test":
            p1 = float(p.get("p1_s", 0.3))
            p2 = float(p.get("p2_s", 0.5))
            from scipy.stats import chi2_contingency
            for _ in range(n_sim):
                x1 = rng.binomial(n_per, p1)
                x2 = rng.binomial(n_per, p2)
                obs = np.array([[x1, n_per - x1], [x2, n_per - x2]])
                try:
                    _, pval, _, _ = chi2_contingency(obs, correction=False)
                except Exception:
                    pval = 1.0
                if pval < alpha:
                    rejects += 1
        else:
            if dist_type == "Skewed (Exponential)":
                def rvs(mu, sd, size):
                    return rng.exponential(sd, size=size) + mu
            elif dist_type == "Heavy-tailed (Uniform)":
                def rvs(mu, sd, size):
                    a = mu - 1.73205 * sd
                    b = mu + 1.73205 * sd
                    return rng.uniform(a, b, size=size)
            else:
                def rvs(mu, sd, size):
                    return rng.normal(mu, sd, size=size)
            for _ in range(n_sim):
                if sim_test == "Mann-Whitney U test":
                    g1 = rvs(mu1, sd, n_per)
                    g2 = rvs(mu2, sd, n_per)
                    pval = mannwhitneyu(g1, g2, alternative="two-sided").pvalue
                elif sim_test == "Welch's t-test":
                    g1 = rvs(mu1, sd, n_per)
                    g2 = rvs(mu2, sd, n_per)
                    pval = ttest_ind(g1, g2, equal_var=False).pvalue
                else:
                    g1 = rvs(mu1, sd, n_per)
                    g2 = rvs(mu2, sd, n_per)
                    pval = ttest_ind(g1, g2, equal_var=True).pvalue
                if pval < alpha:
                    rejects += 1
        return rejects / n_sim

    if sim_test == "Two-proportion z-test":
        p1 = float(p.get("p1_s", 0.3))
        p2 = float(p.get("p2_s", 0.5))
        dist_desc = f"P(X)=y successes in {n_per} per group (p\u2081={p1}, p\u2082={p2})"
        es_desc = f"Proportions p\u2081 = {p1:.2f} vs p\u2082 = {p2:.2f}"
    else:
        dist_desc = f"{dist_type} per group"
        es_desc = f"Cohen's d = {abs(mu1 - mu2) / sd:.3f} (means {mu1:.2f} vs {mu2:.2f}, SD {sd:.2f})"

    def ci(power_est, n_sim):
        se = math.sqrt(power_est * (1 - power_est) / n_sim) if n_sim > 0 else 0
        return (max(0.0, power_est - 1.96 * se), min(1.0, power_est + 1.96 * se))

    if mode == "A Priori":
        # Solve for the smallest N per group whose empirical power >= target.
        rng = np.random.default_rng(42)
        target = float(p.get("power", 0.80))
        n_sim_search = max(50, min(n_sim, 400))  # fast coarse sweep
        lo, hi = 2, max(2, n_per)
        p_hi = run_power(hi, n_sim_search, rng)
        guard = 0
        while p_hi < target and hi < 200000 and guard < 60:
            lo, hi = hi, hi * 2
            p_hi = run_power(hi, n_sim_search, rng)
            guard += 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            p_mid = run_power(mid, n_sim_search, rng)
            if p_mid >= target:
                hi = mid
            else:
                lo = mid
            guard += 1
            if guard > 60:
                break
        found = hi
        # Confirm the found N with the full simulation count.
        empirical = run_power(found, n_sim, rng)
        ci_lo, ci_hi = ci(empirical, n_sim)
        expl = (f"A priori Monte Carlo solved the smallest **N per group** whose empirical "
                f"power reaches the target **{target:.1%}** at \u03b1 = {alpha}.\n\n"
                f"Required N per group = **{found}** (total N \u2248 {found * 2}) "
                f"with simulated power = **{empirical:.1%}** "
                f"(95% CI {ci_lo:.1%}\u2013{ci_hi:.1%}).\n\n"
                f"Config: {sim_test}, {dist_desc}, {es_desc}.")
        return _pack(mode, expl, None, {
            "Test": sim_test, "Target Power": f"{target:.0%}",
            "Required N per group": found,
            "Simulated Power": f"{empirical:.1%}",
            "95% CI": f"{ci_lo:.1%} \u2013 {ci_hi:.1%}",
            "Simulations (n_sim)": n_sim, "\u03b1": alpha,
        })

    rng = np.random.default_rng(42)
    empirical = run_power(n_per, n_sim, rng)
    ci_lo, ci_hi = ci(empirical, n_sim)
    expl = (f"Monte Carlo simulation complete \u2014 **empirical power = {empirical:.1%}** "
            f"(95% CI {ci_lo:.1%}\u2013{ci_hi:.1%}) at n = {n_per}/group, \u03b1 = {alpha}.\n\n"
            f"Config: {sim_test}, {dist_desc}, {es_desc}.")
    return _pack(mode, expl, None, {
        "Test": sim_test, "N per group": n_per,
        "Empirical Power": f"{empirical:.1%}",
        "95% CI": f"{ci_lo:.1%} \u2013 {ci_hi:.1%}",
        "Simulations (n_sim)": n_sim, "\u03b1": alpha,
    })


_t("simulation", label="Simulation-based Power (Monte Carlo)",
   modes=["A Priori", "Post Hoc"],
   params=[
       {"name": "sim_test", "label": "Statistical test (simulation)", "kind": "select",
        "default": "Independent t-test (pooled)", "options": [
            {"value": "Independent t-test (pooled)", "label": "Independent t-test (pooled)"},
            {"value": "Welch's t-test", "label": "Welch's t-test"},
            {"value": "Mann-Whitney U test", "label": "Mann-Whitney U test"},
            {"value": "Two-proportion z-test", "label": "Two-proportion z-test"},
        ]},
       {"name": "n_sim", "label": "Number of simulations", "kind": "number",
        "default": 1000, "min": 100, "max": 10000, "step": 100,
        "help": "Higher = more precise but slower."},
       {"name": "n_per", "label": "N per group", "kind": "number",
        "default": 50, "min": 5, "max": 5000, "step": 5},
       {"name": "dist_type", "label": "Distribution shape", "kind": "select",
        "default": "Normal", "options": [
            {"value": "Normal", "label": "Normal"},
            {"value": "Skewed (Exponential)", "label": "Skewed (Exponential)"},
            {"value": "Heavy-tailed (Uniform)", "label": "Heavy-tailed (Uniform)"},
        ],
        "when": {"sim_test": ["Mann-Whitney U test"]},
        "help": "Normal = standard normal. Exponential = skewed right. Uniform = light tails."},
       {"name": "mu1", "label": "Mean of Group 1", "kind": "number",
        "default": 0, "min": -100, "max": 100, "step": 0.1,
        "when": {"sim_test": ["Independent t-test (pooled)", "Welch's t-test", "Mann-Whitney U test"]}},
       {"name": "mu2", "label": "Mean of Group 2", "kind": "number",
        "default": 0.5, "min": -100, "max": 100, "step": 0.1,
        "when": {"sim_test": ["Independent t-test (pooled)", "Welch's t-test", "Mann-Whitney U test"]}},
       {"name": "sd", "label": "Standard deviation (both groups)", "kind": "number",
        "default": 1, "min": 0.1, "max": 100, "step": 0.1,
        "when": {"sim_test": ["Independent t-test (pooled)", "Welch's t-test", "Mann-Whitney U test"]},
        "help": "Assumed equal SD in both groups."},
       {"name": "p1_s", "label": "Proportion in Group 1", "kind": "number",
        "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01,
        "when": {"sim_test": ["Two-proportion z-test"]}},
       {"name": "p2_s", "label": "Proportion in Group 2", "kind": "number",
        "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01,
        "when": {"sim_test": ["Two-proportion z-test"]}},
       _POWER, _ALPHA,
   ], compute=_simulate)


# ── 31. Non-Inferiority Test ──────────────────────────────────────────────

def _non_inferiority(mode, p):
    from scipy.stats import norm as _norm
    d = p["effect_size"]  # non-inferiority margin δ
    alpha, power = p["alpha"], p["power"]
    n_per = p.get("n_total", 0) // 2 if p.get("n_total") else None
    se = p.get("sd", 1) * np.sqrt(2 / (n_per or 1)) if n_per else None

    if mode == "A Priori":
        z_alpha = _norm.ppf(1 - alpha)
        z_beta = _norm.ppf(power)
        sd = p.get("sd", 1)
        n = int(np.ceil(2 * ((z_alpha + z_beta) * sd / d) ** 2))
        expl = (f"Required n per group for non-inferiority with margin δ = {d:.3f}, "
                f"SD = {sd:.3f}, α = {alpha}, power = {power}.")
        formula = rf"n = \frac{{2(z_{{1-\alpha}} + z_{{1-\beta}})^2 \sigma^2}}{{\delta^2}}"
    elif mode == "Post Hoc":
        n = p.get("n_total", 0) // 2
        sd = p.get("sd", 1)
        se = sd * np.sqrt(2 / n) if n > 0 else 1
        z_alpha = _norm.ppf(1 - alpha)
        power_val = float(_norm.cdf((d / se) - z_alpha))
        expl = (f"Post-hoc power for non-inferiority with n = {n} per group, "
                f"δ = {d:.3f}, SD = {sd:.3f}, α = {alpha}.")
        formula = None
    elif mode == "Sensitivity":
        n = p.get("n_total", 0) // 2
        sd = p.get("sd", 1)
        z_alpha = _norm.ppf(1 - alpha)
        z_beta = _norm.ppf(power)
        d_min = (z_alpha + z_beta) * sd * np.sqrt(2 / n) if n > 0 else 0
        expl = (f"Min detectable margin for non-inferiority with n = {n} per group, "
                f"SD = {sd:.3f}, α = {alpha}, power = {power}.")
        formula = None
    else:
        n = p.get("n_total", 0) // 2
        expl = f"Criterion mode for non-inferiority (n = {n} per group)."
        formula = None

    blocks = [
        text(expl),
        table("Parameters", [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Non-inferiority margin (δ)", f"{d:.4f}"],
               ["Sample size per group", f"{n_per if n_per else 'solving'}"],
               ["Significance level (α)", f"{alpha}"],
               ["Power (1−β)", f"{power}"]]),
    ]
    return result("non_inferiority", "Non-Inferiority Power", blocks)


_t("non_inferiority", label="Non-Inferiority Test",
   params=[
       {"name": "effect_size", "label": "Non-inferiority margin (δ)", "kind": "number",
        "default": 0.5, "min": 0.001, "max": 5, "step": 0.01,
        "help": "The largest acceptable degradation of the new treatment vs. the reference."},
       {"name": "sd", "label": "Standard deviation", "kind": "number",
        "default": 1, "min": 0.1, "max": 100, "step": 0.1},
       _ALPHA, _POWER, _N, _DROPOUT,
   ], compute=_non_inferiority)


# ── 32. Mixed ANOVA (Between × Within) ────────────────────────────────────

def _mixed_anova(mode, p):
    from scipy.stats import f as _f_dist
    f2 = p["effect_size"]  # Cohen's f for interaction
    alpha, power = p["alpha"], p["power"]
    n_total = p.get("n_total", 50)
    n_groups = p.get("n_groups", 2)
    n_time = p.get("n_time", 3)
    n_per = n_total // n_groups

    if mode == "A Priori":
        df1 = (n_groups - 1) * (n_time - 1)
        df2 = (n_groups * (n_per - 1)) * (n_time - 1)
        ncp = f2**2 * n_total
        crit = _f_dist.isf(alpha, df1, df2) if df1 > 0 and df2 > 0 else 0
        from scipy.stats import ncf
        power_val = float(ncf.sf(crit, df1, df2, ncp)) if ncp > 0 else 0
        # Iterative solve
        target_n = n_total
        while power_val < power and target_n < 100000:
            target_n += n_groups
            n_per_t = target_n // n_groups
            df2_t = (n_groups * (n_per_t - 1)) * (n_time - 1)
            ncp_t = f2**2 * target_n
            crit_t = _f_dist.isf(alpha, df1, df2_t)
            power_val = float(ncf.sf(crit_t, df1, df2_t, ncp_t))
        expl = (f"Required N for mixed ANOVA interaction with f = {f2:.3f}, "
                f"{n_groups} groups × {n_time} time points, α = {alpha}, power = {power}.")
        formula = None
    elif mode == "Post Hoc":
        df1 = (n_groups - 1) * (n_time - 1)
        df2 = (n_groups * (n_per - 1)) * (n_time - 1)
        ncp = f2**2 * n_total
        from scipy.stats import ncf
        crit = _f_dist.isf(alpha, df1, df2) if df1 > 0 and df2 > 0 else 0
        power_val = float(ncf.sf(crit, df1, df2, ncp)) if ncp > 0 else 0
        expl = (f"Post-hoc power for mixed ANOVA interaction with N = {n_total}, "
                f"{n_groups} groups × {n_time} time points, f = {f2:.3f}, α = {alpha}.")
        formula = None
    else:
        power_val = power
        expl = f"Mixed ANOVA power analysis (mode: {mode})."
        formula = None

    blocks = [
        text(expl),
        table("Parameters", [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Effect size (Cohen's f)", f"{f2:.4f}"],
               ["Total N", f"{n_total}"],
               ["Number of groups", f"{n_groups}"],
               ["Number of time points", f"{n_time}"],
               ["Significance level (α)", f"{alpha}"],
               ["Power (1−β)", f"{power_val:.4f}"]]),
    ]
    return result("mixed_anova", "Mixed ANOVA Power", blocks)


_t("mixed_anova", label="Mixed ANOVA (Between × Within)",
   params=[
       {"name": "effect_size", "label": "Cohen's f (interaction)", "kind": "number",
        "default": 0.25, "min": 0.001, "max": 2, "step": 0.01,
        "help": "Cohen's f for the Group × Time interaction. Benchmarks: 0.10 = small, 0.25 = medium, 0.40 = large."},
       {"name": "n_groups", "label": "Number of groups", "kind": "number",
        "default": 2, "min": 2, "max": 10, "step": 1},
       {"name": "n_time", "label": "Number of time points", "kind": "number",
        "default": 3, "min": 2, "max": 20, "step": 1},
       _ALPHA, _POWER, _N, _DROPOUT,
   ], compute=_mixed_anova)


# ── 33. Polynomial Regression ─────────────────────────────────────────────

def _polynomial_regression(mode, p):
    from scipy.stats import f as _f_dist, ncf
    f2 = p["effect_size"]  # Cohen's f
    alpha, power = p["alpha"], p["power"]
    n_total = p.get("n_total", 50)
    degree = p.get("degree", 2)

    # Power for detecting the highest-order term
    df1 = 1  # one additional parameter for the highest degree
    df2 = n_total - degree - 1

    if mode == "A Priori":
        ncp = f2**2 * n_total
        crit = _f_dist.isf(alpha, df1, df2) if df2 > 0 else 0
        power_val = float(ncf.sf(crit, df1, df2, ncp)) if ncp > 0 and df2 > 0 else 0
        target_n = n_total
        while power_val < power and target_n < 100000:
            target_n += 1
            df2_t = target_n - degree - 1
            ncp_t = f2**2 * target_n
            crit_t = _f_dist.isf(alpha, df1, df2_t)
            power_val = float(ncf.sf(crit_t, df1, df2_t, ncp_t))
        expl = (f"Required N for detecting the degree-{degree} polynomial term with "
                f"f = {f2:.3f}, α = {alpha}, power = {power}.")
    elif mode == "Post Hoc":
        ncp = f2**2 * n_total
        crit = _f_dist.isf(alpha, df1, df2) if df2 > 0 else 0
        power_val = float(ncf.sf(crit, df1, df2, ncp)) if ncp > 0 and df2 > 0 else 0
        expl = (f"Post-hoc power for degree-{degree} polynomial with N = {n_total}, "
                f"f = {f2:.3f}, α = {alpha}.")
    else:
        power_val = power
        expl = f"Polynomial regression power analysis (mode: {mode})."

    blocks = [
        text(expl),
        table("Parameters", [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Effect size (Cohen's f)", f"{f2:.4f}"],
               ["Polynomial degree", f"{degree}"],
               ["Total N", f"{n_total}"],
               ["Significance level (α)", f"{alpha}"],
               ["Power (1−β)", f"{power_val:.4f}"]]),
    ]
    return result("polynomial_regression", "Polynomial Regression Power", blocks)


_t("polynomial_regression", label="Polynomial Regression",
   params=[
       {"name": "effect_size", "label": "Cohen's f", "kind": "number",
        "default": 0.25, "min": 0.001, "max": 2, "step": 0.01},
       {"name": "degree", "label": "Polynomial degree", "kind": "number",
        "default": 2, "min": 2, "max": 5, "step": 1},
       _ALPHA, _POWER, _N, _DROPOUT,
   ], compute=_polynomial_regression)


# ── 34. Parametric Survival ───────────────────────────────────────────────

def _parametric_survival(mode, p):
    hr = p.get("hazard_ratio", 0.7)
    alpha, power = p["alpha"], p["power"]
    n_total = p.get("n_total", 100)
    event_rate = p.get("event_rate", 0.5)
    n_events = int(n_total * event_rate)

    if mode == "A Priori":
        # Schoenfeld formula: n_events = (z_alpha + z_beta)^2 / (ln(HR))^2 * 4
        from scipy.stats import norm as _norm
        z_alpha = _norm.ppf(1 - alpha / 2)
        z_beta = _norm.ppf(power)
        ln_hr = np.log(hr) if hr > 0 else 0.001
        n_events_req = int(np.ceil(4 * (z_alpha + z_beta)**2 / ln_hr**2))
        n_req = int(np.ceil(n_events_req / event_rate))
        n_total = n_req
        n_events = n_events_req
        power_val = power
        expl = (f"Required N for survival analysis with HR = {hr:.3f}, "
                f"event rate = {event_rate:.2f}, α = {alpha}, power = {power}. "
                f"Need ~{n_events_req} events, so ~{n_req} total subjects.")
    elif mode == "Post Hoc":
        from scipy.stats import norm as _norm
        z_alpha = _norm.ppf(1 - alpha / 2)
        ln_hr = np.log(hr) if hr > 0 else 0.001
        se = 2 / np.sqrt(n_events) if n_events > 0 else 1
        z_score = abs(ln_hr) / se
        power_val = float(_norm.cdf(z_score - z_alpha))
        expl = (f"Post-hoc power for survival with N = {n_total}, "
                f"events = {n_events}, HR = {hr:.3f}, α = {alpha}.")
        formula = None
    else:
        power_val = power
        expl = f"Parametric survival power analysis (mode: {mode})."
        formula = None

    blocks = [
        text(expl),
        table("Parameters", [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Hazard ratio (HR)", f"{hr:.4f}"],
               ["Total N", f"{n_total}"],
               ["Event rate", f"{event_rate:.2f}"],
               ["Expected events", f"{n_events}"],
               ["Significance level (α)", f"{alpha}"],
               ["Power (1−β)", f"{power_val:.4f}"]]),
    ]
    return result("parametric_survival", "Parametric Survival Power", blocks)


_t("parametric_survival", label="Parametric Survival Model",
   params=[
       {"name": "hazard_ratio", "label": "Hazard ratio (HR)", "kind": "number",
        "default": 0.7, "min": 0.01, "max": 10, "step": 0.01,
        "help": "HR < 1 means treatment reduces hazard. HR = 0.7 means 30% reduction."},
       {"name": "event_rate", "label": "Expected event rate", "kind": "number",
        "default": 0.5, "min": 0.01, "max": 0.99, "step": 0.01,
        "help": "Fraction of subjects expected to have the event."},
       _ALPHA, _POWER, _N, _DROPOUT,
   ], compute=_parametric_survival)


# ── 35. Permutation Test ──────────────────────────────────────────────────

def _permutation_test_power(mode, p):
    from scipy.stats import norm as _norm
    d = p["effect_size"]  # Cohen's d
    alpha, power = p["alpha"], p["power"]
    n_per = p.get("n_total", 0) // 2 if p.get("n_total") else None

    if mode == "A Priori":
        # Permutation test has similar power to t-test for location shifts
        z_alpha = _norm.ppf(1 - alpha / 2)
        z_beta = _norm.ppf(power)
        n = int(np.ceil(2 * ((z_alpha + z_beta) / d) ** 2))
        n_per = n
        power_val = power
        expl = (f"Required N per group for permutation test with d = {d:.3f}, "
                f"α = {alpha}, power = {power} (approximated by t-test formula).")
    elif mode == "Post Hoc":
        n = p.get("n_total", 0) // 2
        se = np.sqrt(2 / n) if n > 0 else 1
        z_alpha = _norm.ppf(1 - alpha / 2)
        power_val = float(_norm.cdf(d / se - z_alpha))
        expl = (f"Post-hoc power for permutation test with n = {n} per group, "
                f"d = {d:.3f}, α = {alpha}.")
        formula = None
    else:
        power_val = power
        expl = f"Permutation test power analysis (mode: {mode})."
        formula = None

    blocks = [
        text(expl),
        table("Parameters", [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Effect size (Cohen's d)", f"{d:.4f}"],
               ["Sample size per group", f"{n_per if n_per else 'solving'}"],
               ["Significance level (α)", f"{alpha}"],
               ["Power (1−β)", f"{power_val:.4f}"]]),
    ]
    return result("permutation_test", "Permutation Test Power", blocks)


_t("permutation_test", label="General Permutation Test",
   params=[
       {"name": "effect_size", "label": "Cohen's d", "kind": "number",
        "default": 0.5, "min": 0.001, "max": 5, "step": 0.01},
       _ALPHA, _POWER, _N, _DROPOUT,
   ], compute=_permutation_test_power)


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
            "description": "A priori, post-hoc, sensitivity, criterion, and compromise power analysis for 34 statistical tests.",
        },
        "types": types,
        "modes": {
            "A Priori": "A Priori (Find Sample Size)",
            "Post Hoc": "Post Hoc (Find Power)",
            "Sensitivity": "Sensitivity (Find Effect Size)",
            "Criterion": "Criterion (Find Alpha)",
            "Compromise": "Compromise (Find Optimal \u03b1 given \u03b2/\u03b1 cost ratio)",
        },
        "common": [_ALPHA, _POWER, _ALT, _DROPOUT,
                   {"name": "mc_method", "label": "Multiple testing correction", "kind": "select",
                    "default": "None", "options": [
                        {"value": "None", "label": "None"},
                        {"value": "Bonferroni", "label": "Bonferroni"},
                        {"value": "Holm-Bonferroni", "label": "Holm-Bonferroni"},
                        {"value": "Benjamini-Hochberg (FDR)", "label": "Benjamini-Hochberg (FDR)"},
                    ]},
                   {"name": "num_tests", "label": "Number of tests (for correction)",
                    "kind": "number", "default": 1, "min": 1, "max": 1000, "step": 1},
                   {"name": "cost_ratio", "label": "Cost ratio \u03b2/\u03b1 (Compromise mode)",
                    "kind": "number", "default": 1.0, "min": 0.01, "max": 100, "step": 0.1},
                   {"name": "cost_per_participant", "label": "Cost per participant (\u00a3)",
                    "kind": "number", "default": 0, "min": 0, "max": 100000, "step": 10},
                   {"name": "recruitment_rate", "label": "Recruitment rate (per week)",
                    "kind": "number", "default": 0, "min": 0, "max": 10000, "step": 1},
                   ],
    }


SPEC = _build_spec()


# ── Result packer ──────────────────────────────────────────────────────────

def _pack(mode, explanation, formula, summary_dict, *,
          alpha_raw=None, compromise_result=None):
    blocks = []
    blocks.append(text(f"**{explanation}**"))
    cols = [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "str"}]
    data = [[k, str(v)] for k, v in summary_dict.items()]
    blocks.append(table("Summary", cols, data))
    if formula:
        blocks.append(text(f"**Formula:** $${formula}$$"))
    if mode == "Compromise" and compromise_result:
        cr = compromise_result
        blocks.append(info(
            f"Adjusted \u03b1 = **{cr['alpha']:.4f}**, achieved power = **{cr['power']:.1%}** "
            f"(cost ratio \u03b2/\u03b1 = {cr.get('cost_ratio', 1.0):.2f})"))
    if alpha_raw is not None and alpha_raw != summary_dict.get("\u03b1"):
        blocks.append(info(
            f"Multiple-testing adjusted \u03b1: {alpha_raw:.4f} \u2192 **{summary_dict.get('\u03b1', '?')}**"))
    return result("power", "Power Analysis", blocks, syntax="")


# ── Power at arbitrary N ─────────────────────────────────────────────────

def _compute_power_for_n(type_id, params, n, alpha):
    """Return power for *type_id* at sample size *n* and *alpha*.

    Returns NaN on unexpected exceptions so the power curve visibly shows
    an undefined region (and surfaces a warning) instead of silently
    plotting power = 0 (audit 2.4).
    """
    import math as _math
    from statsmodels.stats.power import (
        TTestPower, TTestIndPower, NormalIndPower,
        FTestAnovaPower, GofChisquarePower,
    )

    try:
        alternative = params.get("alternative", "two-sided")
        if type_id in ("one_mean", "paired"):
            solver = TTestPower()
            raw = solver.solve_power(
                effect_size=params["effect_size"], nobs=n,
                alpha=alpha, alternative=alternative)
        elif type_id == "two_means":
            solver = TTestIndPower()
            return solver.solve_power(
                effect_size=params["effect_size"], nobs1=n,
                alpha=alpha, ratio=params.get("ratio", 1),
                alternative=alternative)
        elif type_id == "one_prop":
            from statsmodels.stats.proportion import proportion_effectsize
            d = abs(proportion_effectsize(params["prop_alt"], params["prop_null"]))
            return NormalIndPower().solve_power(
                effect_size=d, nobs1=n, alpha=alpha, alternative=alternative)
        elif type_id == "two_prop":
            from statsmodels.stats.proportion import proportion_effectsize
            d = abs(proportion_effectsize(params["prop2"], params["prop1"]))
            return NormalIndPower().solve_power(
                effect_size=d, nobs1=n, alpha=alpha,
                ratio=params.get("ratio", 1), alternative=alternative)
        elif type_id == "anova":
            return FTestAnovaPower().solve_power(
                effect_size=params["effect_size"], nobs=n,
                alpha=alpha, k_groups=params["k_groups"])
        elif type_id == "correlation":
            r = params["effect_size"]
            fisher_z = math.atanh(r)
            z_alpha_c = norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)
            z_beta_c = (np.sqrt(n - 3) * fisher_z) - z_alpha_c
            return float(norm.cdf(z_beta_c))
        elif type_id == "regression":
            from scipy.stats import ncf as ncf_dist, f as f_dist
            k_r = params["k_predictors"]
            r2 = params["effect_size"]
            f2 = r2 / (1 - r2) if r2 < 1 else 0
            dfd = n - k_r - 1
            if dfd > 0:
                ncp = f2 * n
                f_crit = f_dist.ppf(1 - alpha, k_r, dfd)
                return 1 - ncf_dist.cdf(f_crit, k_r, dfd, ncp)
            return 0
        elif type_id == "logistic":
            k = params["k"]
            ev_rate, or_val = params["event_rate"], params["or"]
            return _logistic_power(k, ev_rate, or_val, n, alpha, alternative)
        elif type_id == "chisq":
            return GofChisquarePower().solve_power(
                effect_size=params["effect_size"], nobs=n,
                alpha=alpha, n_bins=params["df"] + 1)
        elif type_id == "mannwhitney":
            p_val = params["effect_size"]
            d_mw = np.sqrt(3) * (p_val - 0.5)
            are = params.get("are", 0.86)
            return NormalIndPower().solve_power(
                effect_size=abs(d_mw), nobs1=n, alpha=alpha,
                ratio=params.get("ratio", 1), alternative=alternative)
        elif type_id == "logrank":
            hr = params["hr"]
            ev_rate = params.get("event_fraction", 0.5)
            log_hr = np.log(hr)
            ncp = abs(log_hr) * np.sqrt(n * ev_rate) / 2
            z_val = ncp - norm.ppf(1 - alpha / 2)
            return float(norm.cdf(z_val))
        elif type_id == "cox":
            hr, sd_x, r2_x = params["hr"], params["sd_x"], params["r2_x"]
            ev_rate = params["event_rate"]
            log_hr = np.log(hr)
            ncp = abs(log_hr) * sd_x * np.sqrt(ev_rate * (1 - r2_x)) * np.sqrt(n)
            z_val = ncp - norm.ppf(1 - alpha / 2)
            return float(norm.cdf(z_val))
        elif type_id == "equiv":
            margin = params["margin"]
            exp_diff = params.get("expected_diff", 0)
            sd = params.get("sd", 1.0)
            ratio = params.get("ratio", 1.0)
            n1 = max(n / (1 + ratio), 2) if ratio > 0 else n / 2
            n2 = n - n1
            if params.get("param_type") == "Proportion":
                p1_eq = params.get("p1_eq", 0.5)
                p2_eq = params.get("p2_eq", 0.5)
                return _tost_power("Proportion", p1_eq - p2_eq, margin,
                                   p1_eq, p2_eq, 1.0, n1, n2, alpha)
            return _tost_power("Mean", exp_diff, margin, 0.0, 0.0, sd, n1, n2, alpha)
        elif type_id == "rm_anova":
            f_eff = params["effect_size"]
            k, m = params["k"], params["m"]
            rho, eps = params["rho"], params["epsilon"]
            n_adj = n / k
            if n_adj >= 2:
                return _rm_power(f_eff, k, m, rho, eps, n_adj, alpha)
            return 0
        elif type_id == "twoway_anova":
            from statsmodels.stats.power import FTestAnovaPower as FAP
            focus = params["focus"]
            if focus == "A":
                f_use, k_use = params["f_a"], params["rows"]
            elif focus == "B":
                f_use, k_use = params["f_b"], params["cols"]
            else:
                f_use, k_use = params["f_ab"], params["rows"] * params["cols"]
            return FAP().solve_power(
                effect_size=f_use, nobs=n, alpha=alpha, k_groups=k_use)
        elif type_id == "roc_auc":
            auc, null_auc = params["auc"], params["null_auc"]
            ratio = params.get("ratio", 1.0)
            v_auc = auc * (1 - auc) + (ratio - 1) * (auc / (2 - auc) - auc ** 2) / (1 + ratio)
            delta = auc - null_auc
            if delta > 0:
                n_cases_eff = n / (1 + ratio)
                z_val = delta * np.sqrt(n_cases_eff / v_auc) - norm.ppf(1 - alpha / 2)
                return float(norm.cdf(z_val))
            return 0
        elif type_id == "kappa":
            dk = params["kappa"] - params["null_kappa"]
            nk = params["null_kappa"] * (1 - params["null_kappa"])
            if dk > 0 and nk > 0:
                z_val = dk * np.sqrt(n / nk) - norm.ppf(1 - alpha / 2)
                return float(norm.cdf(z_val))
            return 0
        elif type_id == "cluster_rct":
            from statsmodels.stats.power import TTestIndPower as TIP
            d, icc = params["effect_size"], params["icc"]
            cm = params["cluster_size"]
            ratio = params.get("ratio", 1.0)
            deff = 1 + (cm - 1) * icc
            n1_equiv = (n / (1 + ratio)) / deff
            if n1_equiv > 1:
                return TIP().solve_power(
                    effect_size=d, nobs1=n1_equiv, alpha=alpha,
                    ratio=ratio, alternative=params.get("alternative", "two-sided"))
            return 0
        elif type_id == "wilcoxon_sr":
            p_val, are = params["effect_size"], params["are"]
            d_wsr = np.sqrt(3) * (p_val - 0.5) * 2
            if d_wsr > 0:
                return NormalIndPower().solve_power(
                    effect_size=d_wsr, nobs1=n * are, alpha=alpha,
                    alternative=params.get("alternative", "two-sided"))
            return 0
        elif type_id == "kruskal":
            f_eff = params["effect_size"]
            are_kw = params.get("are", 0.955)
            if f_eff > 0:
                return FTestAnovaPower().solve_power(
                    effect_size=f_eff, nobs=n * are_kw, alpha=alpha,
                    k_groups=params["k_groups"])
            return 0
        elif type_id == "friedman":
            w, k, m, are = params["w"], params["k"], params["m"], params["are"]
            f_fr = np.sqrt(w / (1 - w)) if w < 1 else 0
            if f_fr > 0:
                n_eff = max(n * are / m, k + 1)
                raw = FTestAnovaPower().solve_power(
                    effect_size=f_fr, nobs=n_eff, alpha=alpha, k_groups=k)
            else:
                raw = 0
        elif type_id == "mcnemar":
            d_mc = abs(params["p_b"] - params["p_c"])
            p_disc = params["p_b"] + params["p_c"]
            if d_mc > 0 and p_disc > 0:
                z_val = d_mc * np.sqrt(n / p_disc) - norm.ppf(1 - alpha / 2)
                return float(norm.cdf(z_val))
            return 0
        elif type_id == "fisher":
            from statsmodels.stats.proportion import proportion_effectsize
            d = abs(proportion_effectsize(params["p2"], params["p1"]))
            are_f = params.get("are", 0.833)
            ratio = params.get("ratio", 1.0)
            if abs(d) > 0:
                return NormalIndPower().solve_power(
                    effect_size=d, nobs1=n / (1 + ratio) * are_f, alpha=alpha,
                    ratio=ratio, alternative=params.get("alternative", "two-sided"))
            return 0
        elif type_id == "manova":
            k, dv, f2, rho = params["k_groups"], params["dv"], params["f2"], params["rho"]
            if f2 > 0:
                u = dv
                v_num = k - 1
                v_den = n - k - dv
                if v_den > 0:
                    s_val = min(u, v_num)
                    df1 = u * v_num
                    df2 = s_val * (v_den - dv + 1) + 4
                    ncp = f2 * n * (1 - rho)
                    from scipy.stats import ncf as ncf_dist, f as f_dist
                    f_crit = f_dist.ppf(1 - alpha, df1, df2)
                    return 1 - ncf_dist.cdf(f_crit, df1, df2, ncp)
            return 0
        elif type_id == "binomial":
            from scipy.stats import binom
            p0, p1 = params["p0"], params["p1"]
            alternative = params.get("alternative", "two-sided")
            if p0 != p1:
                if alternative == "two-sided":
                    clo = binom.ppf(alpha / 2, n, p0)
                    chi = binom.ppf(1 - alpha / 2, n, p0)
                    return binom.cdf(chi, n, p1) - binom.cdf(clo - 1, n, p1)
                elif p1 > p0:
                    crit = binom.ppf(1 - alpha, n, p0)
                    return 1 - binom.cdf(crit - 1, n, p1)
                else:
                    crit = binom.ppf(alpha, n, p0)
                    return binom.cdf(crit, n, p1)
            return 0
        elif type_id == "precision":
            hw, cl = params["half_width"], params["conf_level"]
            ca = 1 - cl / 100
            param_type = params["param_type"]
            if param_type == "Mean":
                sd = params["sd"]
                if sd > 0 and hw > 0:
                    n_req = max((norm.ppf(1 - ca / 2) * sd / hw) ** 2, 3)
                    return min(n / n_req, 1.0) if n_req > 0 else 0
            else:
                prop = params["prop"]
                z_hw = norm.ppf(1 - ca / 2)
                if prop > 0 and hw > 0:
                    n_req = (z_hw ** 2 * prop * (1 - prop)) / (hw ** 2)
                    return min(n / n_req, 1.0) if n_req > 0 else 0
            return 0
        elif type_id == "pilot":
            method = params["method"]
            if method == "Rule of thumb":
                n_req = params["n_per_group"]
            elif method == "Precision-based":
                cl = params["conf_level"]
                ca = 1 - cl / 100
                param_type = params["param_type"]
                hw = params["half_width"]
                if param_type == "Mean":
                    sd = params["sd"]
                    n_req = max((norm.ppf(1 - ca / 2) * sd / hw) ** 2, 3)
                else:
                    prop = params["prop"]
                    z_hw = norm.ppf(1 - ca / 2)
                    n_req = (z_hw ** 2 * prop * (1 - prop)) / (hw ** 2) if prop > 0 and hw > 0 else 0
            else:
                n_req = max(int(np.ceil(params["main_n"] * params["fraction"])), 5)
            return min(n / n_req, 1.0) if n_req > 0 else 0
        return 0
    except Exception:
        return float("nan")


# ── Power curve figure ───────────────────────────────────────────────────

def _power_curve_fig(type_id, params, n_total, alpha, power, alternative):
    """Return a Plotly figure: power vs N for multiple alpha levels."""
    import plotly.graph_objects as go

    max_n = max(n_total * 3, 30)
    n_range = np.arange(5, max_n + 1, 2)

    alpha_levels = sorted(set([0.01, 0.05, 0.10, alpha]))
    colors = {0.01: "#FF6B6B", 0.05: "#00BFFF", 0.10: "#51CF66"}
    if alpha not in colors:
        colors[alpha] = "#FFD43B"

    fig = go.Figure()
    for a in alpha_levels:
        pv = [_compute_power_for_n(type_id, params, n, a) for n in n_range]
        if all(v is None or (isinstance(v, float) and math.isnan(v)) for v in pv):
            raise ValueError(
                f"power is undefined across all sample sizes ({type_id!r}): check that "
                "N satisfies the degrees-of-freedom requirements and variance estimates "
                "are positive")
        is_sel = abs(a - alpha) < 1e-10
        fig.add_trace(go.Scatter(
            x=n_range.tolist(), y=pv, mode="lines",
            name=f"\u03b1 = {a:.3f}",
            line=dict(color=colors.get(a, "#FFD43B"),
                      width=4 if is_sel else 2,
                      dash="solid" if is_sel else "dash")))

    fig.add_hline(y=power, line_dash="dash", line_color="orange",
                  annotation_text=f"Target Power ({power:.0%})")
    fig.add_vline(x=n_total, line_dash="dot", line_color="green",
                  annotation_text=f"N = {n_total}")
    fig.update_layout(template="plotly_dark", height=450,
                      xaxis_title="Sample Size (N)",
                      yaxis_title="Power (1 \u2212 \u03b2)")
    return fig


# ── Distribution plot ────────────────────────────────────────────────────

def _compute_ncp(type_id, params, n_total, alternative):
    """Non-centrality parameter for the z-approximation distribution plot."""
    sqrt_n = np.sqrt(n_total)
    if type_id in ("one_mean", "paired"):
        d = params.get("effect_size", 0.5)
        return d * sqrt_n
    elif type_id == "two_means":
        d = params.get("effect_size", 0.5)
        return d * sqrt_n / np.sqrt(1 + 1 / params.get("ratio", 1))
    elif type_id in ("one_prop", "binomial"):
        p0 = params.get("prop_null", params.get("p0", 0.5))
        p1 = params.get("prop_alt", params.get("p1", 0.7))
        d = abs(p1 - p0) / np.sqrt(p0 * (1 - p0)) if 0 < p0 < 1 else 0
        return d * sqrt_n
    elif type_id in ("two_prop", "fisher"):
        p1 = params.get("p1", 0.5)
        p2 = params.get("p2", 0.65)
        ratio = params.get("ratio", 1)
        d = abs(p1 - p2) / np.sqrt(p1 * (1 - p1)) if 0 < p1 < 1 else 0
        return d * sqrt_n / np.sqrt(1 + ratio)
    elif type_id == "mcnemar":
        p_b, p_c = params.get("p_b", 0.2), params.get("p_c", 0.4)
        d = abs(p_b - p_c)
        p_disc = p_b + p_c
        return d * sqrt_n / np.sqrt(p_disc) if p_disc > 0 else 0
    elif type_id == "correlation":
        r = params.get("effect_size", 0.3)
        return math.atanh(r) * sqrt_n
    elif type_id == "mannwhitney":
        p = params.get("effect_size", 0.65)
        d_mw = np.sqrt(3) * (p - 0.5)
        return d_mw * sqrt_n * np.sqrt(params.get("are", 1))
    elif type_id == "logistic":
        or_val = params.get("or", 2)
        ev_rate = params.get("event_rate", 0.3)
        p1_log = (or_val * ev_rate) / (1 - ev_rate + or_val * ev_rate)
        d_log = abs(p1_log - ev_rate)
        p_bar = (ev_rate + p1_log) / 2
        se = np.sqrt(2 * p_bar * (1 - p_bar))
        d_eff = d_log / se if se > 0 else 0
        return d_eff * sqrt_n
    elif type_id == "logrank":
        return abs(np.log(params.get("hr", 2))) * sqrt_n / 2
    elif type_id == "cox":
        hr = params.get("hr", 2)
        sd_x = params.get("sd_x", 1)
        r2_x = params.get("r2_x", 0)
        ev_rate = params.get("event_rate", 0.5)
        return abs(np.log(hr)) * sd_x * np.sqrt(ev_rate * (1 - r2_x)) * sqrt_n
    return 2.5  # fallback


def _distribution_fig(type_id, params, n_total, alpha, power, alternative):
    """Return a Plotly figure: null vs alternative distributions with shaded regions."""
    import plotly.graph_objects as go

    ncp = _compute_ncp(type_id, params, n_total, alternative)
    if ncp <= 0:
        return None

    x_range = np.linspace(max(-4.5, ncp - 4), max(4.5, ncp + 4), 400).tolist()
    null_pdf = norm.pdf(x_range, 0, 1).tolist()
    alt_pdf = norm.pdf(x_range, ncp, 1).tolist()

    z_crit = norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)
    fig = go.Figure()

    fig.add_trace(go.Scatter(x=x_range, y=null_pdf, mode="lines",
                             name="H0 (null)", line=dict(color="#00BFFF", width=2)))
    fig.add_trace(go.Scatter(x=x_range, y=alt_pdf, mode="lines",
                             name="H1 (alternative)", line=dict(color="#FF6B6B", width=2)))

    if alternative == "two-sided":
        x_left = [x for x in x_range if x <= -z_crit]
        x_right = [x for x in x_range if x >= z_crit]
        y_left = null_pdf[:len(x_left)]
        y_right = null_pdf[-len(x_right):] if x_right else []
        if x_left:
            fig.add_trace(go.Scatter(x=x_left, y=y_left, mode="lines", fill="tozeroy",
                                     name=f"\u03b1/2 ({alpha/2:.4f})",
                                     line=dict(color="rgba(255,0,0,0.3)"),
                                     fillcolor="rgba(255,0,0,0.2)"))
        if x_right:
            fig.add_trace(go.Scatter(x=x_right, y=y_right, mode="lines", fill="tozeroy",
                                     name=f"\u03b1/2 ({alpha/2:.4f})",
                                     line=dict(color="rgba(255,0,0,0.3)"),
                                     fillcolor="rgba(255,0,0,0.2)"))
        x_beta = [x for x in x_range if x <= z_crit]
        if x_beta:
            beta_pdf = alt_pdf[:len(x_beta)]
            fig.add_trace(go.Scatter(x=x_beta, y=beta_pdf, mode="lines", fill="tozeroy",
                                     name=f"\u03b2 ({1-power:.2f})",
                                     line=dict(color="rgba(255,165,0,0.3)"),
                                     fillcolor="rgba(255,165,0,0.2)"))
    else:
        ncp_pos = ncp > 0
        if ncp_pos:
            x_shade = [x for x in x_range if x >= z_crit]
            x_beta = [x for x in x_range if x <= z_crit]
            null_shade = null_pdf[-len(x_shade):] if x_shade else []
            alt_shade = alt_pdf[:len(x_beta)] if x_beta else []
        else:
            x_shade = [x for x in x_range if x <= -z_crit]
            x_beta = [x for x in x_range if x >= -z_crit]
            null_shade = null_pdf[:len(x_shade)] if x_shade else []
            alt_shade = alt_pdf[-len(x_beta):] if x_beta else []
        if x_shade:
            fig.add_trace(go.Scatter(x=x_shade, y=null_shade, mode="lines", fill="tozeroy",
                                     name=f"\u03b1 ({alpha:.4f})",
                                     line=dict(color="rgba(255,0,0,0.3)"),
                                     fillcolor="rgba(255,0,0,0.2)"))
        if x_beta:
            fig.add_trace(go.Scatter(x=x_beta, y=alt_shade, mode="lines", fill="tozeroy",
                                     name=f"\u03b2 ({1-power:.2f})",
                                     line=dict(color="rgba(255,165,0,0.3)"),
                                     fillcolor="rgba(255,165,0,0.2)"))

    fig.add_vline(x=0, line_dash="dot", line_color="#00BFFF", annotation_text="H0 center")
    fig.add_vline(x=ncp, line_dash="dot", line_color="#FF6B6B", annotation_text="H1 center")
    fig.update_layout(template="plotly_dark", height=350,
                      xaxis_title="Test Statistic (z)", yaxis_title="Density",
                      legend=dict(orientation="h", y=1.1))
    return fig


# ── Sensitivity table ───────────────────────────────────────────────────

def _sensitivity_table(type_id, params, alpha, power, alternative):
    """Return a table block showing how required N changes with effect size multipliers."""
    multipliers = [0.5, 0.67, 0.8, 1.0, 1.25, 1.5, 2.0]
    rows = []
    for mult in multipliers:
        try:
            adj = dict(params)
            # Scale the primary effect-size param
            es_name = None
            for pname in ("effect_size", "f_a", "f_b", "f_ab", "auc", "kappa"):
                if pname in adj:
                    es_name = pname
                    break
            if es_name and es_name in ("effect_size", "f_a", "f_b", "f_ab"):
                adj[es_name] = params[es_name] * mult
            elif es_name == "auc":
                adj[es_name] = 0.5 + (params[es_name] - 0.5) * mult
            elif es_name == "kappa":
                adj[es_name] = 0.5 + (params[es_name] - 0.5) * mult
            else:
                # Proportion / probability based types: scale the primary param
                if type_id in ("two_prop", "fisher") and "p2" in adj and "p1" in adj:
                    adj["p2"] = params["p1"] + (params["p2"] - params["p1"]) * mult
                    adj["p2"] = max(min(adj["p2"], 0.99), 0.01)
                elif type_id in ("mannwhitney", "wilcoxon_sr") and "effect_size" in adj:
                    adj["effect_size"] = 0.5 + (params["effect_size"] - 0.5) * mult
                    adj["effect_size"] = max(min(adj["effect_size"], 0.99), 0.01)
                elif type_id == "logistic" and "or" in adj:
                    adj["or"] = max(params["or"] ** mult, 1.01)
                elif type_id in ("logrank", "cox") and "hr" in adj:
                    adj["hr"] = max(params["hr"] ** mult, 1.001)
                elif type_id == "mcnemar":
                    # Scale the discordance gap |pb - pc| (the effect size)
                    # while keeping the total discordant rate pb + pc (the
                    # variance driver) constant.
                    S_disc = params["p_b"] + params["p_c"]
                    gap = (params["p_b"] - params["p_c"]) * mult
                    adj["p_b"] = max(min((S_disc + gap) / 2, 0.99), 0.01)
                    adj["p_c"] = max(min((S_disc - gap) / 2, 0.99), 0.01)
                elif type_id == "friedman" and "w" in adj:
                    adj["w"] = max(min(params["w"] * mult, 0.99), 0.01)

            # Solve for N
            n_val = _solve_sensitivity_n(type_id, adj, alpha, power, alternative)
            label = f"{mult:.2f}\u00d7"
            if mult == 1.0:
                label += " (current)"
            rows.append([label, str(n_val) if n_val else "\u2014"])
        except Exception:
            rows.append([f"{mult:.2f}\u00d7", "\u2014"])

    cols = [{"name": "Effect Size Multiplier", "type": "str"},
            {"name": "Required N", "type": "str"}]
    return table("Sensitivity Analysis", cols, rows,
                 footnote="Shows how the required total sample size changes with different effect sizes.")


def _solve_sensitivity_n(type_id, params, alpha, power, alternative):
    """Solve for N in A Priori mode with the given (possibly scaled) params."""
    from statsmodels.stats.power import (
        TTestPower, TTestIndPower, NormalIndPower,
        FTestAnovaPower, GofChisquarePower,
    )
    try:
        if type_id in ("one_mean", "paired"):
            return int(np.ceil(TTestPower().solve_power(
                effect_size=params["effect_size"], alpha=alpha,
                power=power, alternative=alternative)))
        elif type_id == "two_means":
            n1 = int(np.ceil(TTestIndPower().solve_power(
                effect_size=params["effect_size"], alpha=alpha,
                power=power, ratio=params.get("ratio", 1),
                alternative=alternative)))
            return n1 + int(np.ceil(n1 * params.get("ratio", 1)))
        elif type_id == "correlation":
            r = max(min(params["effect_size"], 0.99), 0.01)
            fz = math.atanh(r)
            za = norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)
            zb = norm.ppf(power)
            return int(np.ceil(3 + ((za + zb) / fz) ** 2))
        elif type_id == "regression":
            from scipy.stats import ncf as ncf_dist, f as f_dist
            k_r = params["k_predictors"]
            for nc in range(k_r + 2, 10000):
                dfd = nc - k_r - 1
                ncp = params["effect_size"] * nc
                f_crit = f_dist.ppf(1 - alpha, k_r, dfd)
                if 1 - ncf_dist.cdf(f_crit, k_r, dfd, ncp) >= power:
                    return nc
        elif type_id == "logistic":
            k = params["k"]
            ev_rate, or_val = params["event_rate"], params["or"]
            return _logistic_n_for_power(k, ev_rate, or_val, alpha, power, alternative)
        elif type_id == "chisq":
            return int(np.ceil(GofChisquarePower().solve_power(
                effect_size=params["effect_size"], alpha=alpha,
                power=power, n_bins=params["df"] + 1)))
        elif type_id == "anova":
            n_per = int(np.ceil(FTestAnovaPower().solve_power(
                effect_size=params["effect_size"], alpha=alpha,
                power=power, k_groups=params["k_groups"])))
            return n_per * params["k_groups"]
        elif type_id == "mannwhitney":
            p_val = params["effect_size"]
            d_mw = np.sqrt(3) * (p_val - 0.5)
            are = params.get("are", 0.86)
            n1 = int(np.ceil(NormalIndPower().solve_power(
                effect_size=abs(d_mw), alpha=alpha, power=power,
                ratio=params.get("ratio", 1), alternative=alternative) / are))
            return n1 + int(np.ceil(n1 * params.get("ratio", 1)))
        elif type_id == "equiv":
            margin = params["margin"]
            exp_diff = params.get("expected_diff", 0)
            sd = params.get("sd", 1.0)
            d_e = margin - abs(exp_diff)
            if d_e > 0:
                n1 = _solve_tost_n("Mean", exp_diff, margin, 0.0, 0.0, sd,
                                   alpha, power, params.get("ratio", 1))
                if n1:
                    return n1 + int(np.ceil(n1 * params.get("ratio", 1)))
        elif type_id == "rm_anova":
            f_eff = params["effect_size"]
            k, m = params["k"], params["m"]
            rho, eps = params["rho"], params["epsilon"]
            n_adj = _solve_rm_n(f_eff, k, m, rho, eps, alpha, power)
            return max(n_adj, 2) * k
        elif type_id == "twoway_anova":
            focus = params["focus"]
            if focus == "A":
                f_use, k_use = params["f_a"], params["rows"]
            elif focus == "B":
                f_use, k_use = params["f_b"], params["cols"]
            else:
                f_use, k_use = params["f_ab"], params["rows"] * params["cols"]
            n_cell = int(np.ceil(FTestAnovaPower().solve_power(
                effect_size=f_use, alpha=alpha, power=power, k_groups=k_use)))
            return n_cell * params["rows"] * params["cols"]
        elif type_id == "logrank":
            hr = max(params["hr"], 1.001)
            ratio = params.get("ratio", 1)
            log_hr = np.log(hr)
            n_events = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 / log_hr ** 2
            # approximate event fraction
            ev_frac = params.get("event_fraction", 0.5)
            return int(np.ceil(n_events / ev_frac))
        elif type_id == "cox":
            hr = max(params["hr"], 1.001)
            k = params.get("k", 3)
            sd_x = params.get("sd_x", 1.0)
            r2_x = params.get("r2_x", 0.2)
            ev_rate = params.get("event_rate", 0.5)
            log_hr = np.log(hr)
            var_denom = (sd_x ** 2) * (log_hr ** 2) * (1 - r2_x)
            if var_denom > 0:
                n_events = (norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 / var_denom
                n_events = max(n_events, 10 * k)
                return int(np.ceil(n_events / ev_rate))
            return None
        elif type_id == "roc_auc":
            auc = params["auc"]
            null_auc = params["null_auc"]
            ratio = params.get("ratio", 1.0)
            v_auc = auc * (1 - auc) + (ratio - 1) * (auc / (2 - auc) - auc ** 2) / (1 + ratio)
            delta = auc - null_auc
            if delta > 0:
                n_cases = int(np.ceil((norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 * v_auc / delta ** 2))
                return n_cases + int(np.ceil(n_cases * ratio))
        elif type_id == "kappa":
            dk = params["kappa"] - params["null_kappa"]
            if dk > 0:
                n = int(np.ceil((norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 *
                                params["null_kappa"] * (1 - params["null_kappa"]) / dk ** 2))
                return max(n, params["raters"] * params["categories"] * 5)
        elif type_id == "cluster_rct":
            from statsmodels.stats.power import TTestIndPower as TIP
            d, icc = params["effect_size"], params["icc"]
            cm = params["cluster_size"]
            ratio = params.get("ratio", 1.0)
            deff = 1 + (cm - 1) * icc
            n1_ind = int(np.ceil(TIP().solve_power(
                effect_size=d, alpha=alpha, power=power,
                ratio=ratio, alternative=alternative)))
            n1 = int(np.ceil(n1_ind * deff))
            n1 = int(np.ceil(n1 / cm)) * cm
            return n1 + int(np.ceil(n1 * ratio))
        elif type_id == "wilcoxon_sr":
            p_val, are = params["effect_size"], params["are"]
            d_wsr = np.sqrt(3) * (p_val - 0.5) * 2
            if d_wsr > 0:
                return int(np.ceil(NormalIndPower().solve_power(
                    effect_size=d_wsr, alpha=alpha, power=power,
                    alternative=alternative) / are))
        elif type_id == "kruskal":
            f_eff = params["effect_size"]
            are_kw = params.get("are", 0.955)
            if f_eff > 0:
                n_per = int(np.ceil(FTestAnovaPower().solve_power(
                    effect_size=f_eff, alpha=alpha, power=power,
                    k_groups=params["k_groups"]) / are_kw))
                return n_per * params["k_groups"]
        elif type_id == "friedman":
            w, k, m, are = params["w"], params["k"], params["m"], params["are"]
            f_fr = np.sqrt(w / (1 - w)) if w < 1 else 0
            if f_fr > 0:
                n_per = int(np.ceil(FTestAnovaPower().solve_power(
                    effect_size=f_fr, alpha=alpha, power=power, k_groups=k) * m / are))
                return n_per * k
        elif type_id == "mcnemar":
            d_mc = abs(params["p_b"] - params["p_c"])
            p_disc = params["p_b"] + params["p_c"]
            if d_mc > 0 and p_disc > 0:
                return max(int(np.ceil((norm.ppf(1 - alpha / 2) + norm.ppf(power)) ** 2 * p_disc / d_mc ** 2)), 5)
        elif type_id == "fisher":
            from statsmodels.stats.proportion import proportion_effectsize
            d = abs(proportion_effectsize(params["p2"], params["p1"]))
            are_f = params.get("are", 0.833)
            ratio = params.get("ratio", 1.0)
            if abs(d) > 0:
                n1 = int(np.ceil(NormalIndPower().solve_power(
                    effect_size=d, alpha=alpha, power=power,
                    ratio=ratio, alternative=alternative) / are_f))
                return n1 + int(np.ceil(n1 * ratio))
        elif type_id == "manova":
            k, dv, f2, rho = params["k_groups"], params["dv"], params["f2"], params["rho"]
            if f2 > 0:
                u = dv
                v_num = k - 1
                for n_try in range(k * dv + 2, 5000):
                    v_den = n_try - k - dv
                    if v_den <= 0:
                        continue
                    s_val = min(u, v_num)
                    df1 = u * v_num
                    df2 = s_val * (v_den - dv + 1) + 4
                    ncp = f2 * n_try * (1 - rho)
                    from scipy.stats import ncf as ncf_dist, f as f_dist
                    f_crit = f_dist.ppf(1 - alpha, df1, df2)
                    if 1 - ncf_dist.cdf(f_crit, df1, df2, ncp) >= power:
                        return n_try
        elif type_id == "binomial":
            from scipy.stats import binom
            p0, p1 = params["p0"], params["p1"]
            if p0 != p1:
                for n_try in range(3, 10000):
                    if alternative == "two-sided":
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
                        return n_try
        elif type_id == "precision":
            hw, cl = params["half_width"], params["conf_level"]
            ca = 1 - cl / 100
            if params["param_type"] == "Mean":
                sd = params["sd"]
                if sd > 0 and hw > 0:
                    n_req = max((norm.ppf(1 - ca / 2) * sd / hw) ** 2, 3)
                    return int(np.ceil(n_req))
            else:
                prop = params["prop"]
                z_hw = norm.ppf(1 - ca / 2)
                if prop > 0 and hw > 0:
                    return int(np.ceil((z_hw ** 2 * prop * (1 - prop)) / (hw ** 2)))
        elif type_id == "pilot":
            method = params["method"]
            if method == "Rule of thumb":
                return params["n_per_group"]
            elif method == "Precision-based":
                return _solve_sensitivity_n("precision", params, alpha, power, alternative)
            else:
                return max(int(np.ceil(params["main_n"] * params["fraction"])), 5)
    except Exception:
        pass
    return None


# ── Calculator entry point ────────────────────────────────────────────────

def power_calculate(params: dict) -> dict:
    import plotly.graph_objects as go

    type_id = params.get("type")
    mode = params.get("mode", "A Priori")
    if type_id not in _TYPES:
        return result("power", "Power Analysis",
                      [warning(f"Unknown test type: {type_id!r}")], syntax="")

    # ── Global adjustments ──────────────────────────────────────────────
    alpha = params.get("alpha", 0.05)
    power_val = params.get("power", 0.80)
    alternative = params.get("alternative", "two-sided")
    dropout_rate = params.get("dropout_rate", 0)
    num_tests = params.get("num_tests", 1)
    mc_method = params.get("mc_method", "None")
    cost_ratio = params.get("cost_ratio", 1.0)

    alpha_raw = alpha

    # Multiple testing correction
    if num_tests > 1 and mc_method != "None":
        if mc_method in ("Bonferroni", "Holm-Bonferroni"):
            alpha = alpha / num_tests
        elif mc_method == "Benjamini-Hochberg (FDR)":
            # BH step-up: for a single test at unknown rank, use the
            # mid-rank approximation α(m+1)/(2m), which is the expected
            # threshold when the test's rank is uniformly distributed.
            alpha = alpha * (num_tests + 1) / (2 * num_tests)
        params = dict(params)
        params["alpha"] = alpha

    # ── Compromise mode (generic z-approximation) ───────────────────────
    if mode == "Compromise":
        from scipy.optimize import brentq as _brentq

        n_total = params.get("n_total", 0)
        if n_total > 0:
            es_val = None
            n_eff = n_total
            if type_id in ("one_mean", "paired"):
                es_val = params.get("effect_size", 0.5)
            elif type_id == "two_means":
                es_val = params.get("effect_size", 0.5)
                ratio = params.get("ratio", 1.0)
                n_eff = int(n_total / (1 + ratio)) if ratio > 0 else int(n_total / 2)
            elif type_id == "one_prop":
                from statsmodels.stats.proportion import proportion_effectsize
                es_val = abs(proportion_effectsize(params["prop_alt"], params["prop_null"]))
            elif type_id == "two_prop":
                from statsmodels.stats.proportion import proportion_effectsize
                es_val = abs(proportion_effectsize(params["prop2"], params["prop1"]))
                ratio = params.get("ratio", 1.0)
                n_eff = int(n_total / (1 + ratio)) if ratio > 0 else int(n_total / 2)
            elif type_id == "anova":
                es_val = params.get("effect_size", 0.25)
                k = params.get("k_groups", 3)
                n_eff = n_total // k if k > 0 else n_total
            elif type_id == "correlation":
                r = params.get("effect_size", 0.3)
                es_val = r * 2 / np.sqrt(1 - r**2) if abs(r) < 1 else 0
            elif type_id == "regression":
                es_val = np.sqrt(params.get("effect_size", 0.1))
            elif type_id == "logistic":
                ev_cr = params.get("event_rate", 0.3)
                or_cr = params.get("or", 2.0)
                p1_cr = (or_cr * ev_cr) / (1 - ev_cr + or_cr * ev_cr)
                d_cr = abs(p1_cr - ev_cr)
                p_bar_cr = (ev_cr + p1_cr) / 2
                se_cr = np.sqrt(2 * p_bar_cr * (1 - p_bar_cr))
                es_val = d_cr / se_cr if se_cr > 0 else 0
            elif type_id == "chisq":
                es_val = params.get("effect_size", 0.3)
            elif type_id == "mannwhitney":
                es_val = np.sqrt(3) * (params.get("effect_size", 0.65) - 0.5)
                ratio = params.get("ratio", 1.0)
                n_eff = int(n_total / (1 + ratio)) if ratio > 0 else int(n_total / 2)
            elif type_id in ("logrank", "cox"):
                es_val = abs(np.log(params.get("hr", 1.5)))
            elif type_id == "equiv":
                margin = params.get("margin", 0.5)
                exp_diff = params.get("expected_diff", 0)
                sd = params.get("sd", 1.0)
                d_e = margin - abs(exp_diff)
                es_val = d_e / sd if d_e > 0 else 0
            elif type_id == "rm_anova":
                es_val = params.get("effect_size", 0.25)
            elif type_id == "twoway_anova":
                focus = params.get("focus", "A")
                if focus == "A":
                    es_val = params.get("f_a", 0.25)
                elif focus == "B":
                    es_val = params.get("f_b", 0.25)
                else:
                    es_val = params.get("f_ab", 0.1)
            elif type_id == "roc_auc":
                auc = params.get("auc", 0.75)
                null_auc = params.get("null_auc", 0.5)
                ratio = params.get("ratio", 1.0)
                v_auc = auc * (1 - auc) + (ratio - 1) * (auc / (2 - auc) - auc ** 2) / (1 + ratio)
                delta = auc - null_auc
                if delta > 0 and v_auc > 0:
                    es_val = delta / np.sqrt(v_auc)
                    n_eff = n_total / (1 + ratio)
            elif type_id == "kappa":
                es_val = params.get("kappa", 0.7) - params.get("null_kappa", 0.0)
            elif type_id == "cluster_rct":
                es_val = params.get("effect_size", 0.5)
                icc = params.get("icc", 0.05)
                cm = params.get("cluster_size", 20)
                deff = 1 + (cm - 1) * icc
                ratio = params.get("ratio", 1.0)
                n_eff = (n_total / (1 + ratio)) / deff
            elif type_id == "wilcoxon_sr":
                es_val = np.sqrt(3) * (params.get("effect_size", 0.65) - 0.5) * 2
            elif type_id == "kruskal":
                es_val = params.get("effect_size", 0.25)
                are_kw = params.get("are", 0.955)
                n_eff = n_total * are_kw / params.get("k_groups", 3)
            elif type_id == "friedman":
                w = params.get("w", 0.3)
                es_val = np.sqrt(w / (1 - w)) if w < 1 else 0
                n_eff = n_total * params.get("are", 0.955) / params.get("m", 3)
            elif type_id == "mcnemar":
                d_mc = abs(params.get("p_b", 0.15) - params.get("p_c", 0.05))
                p_disc = params.get("p_b", 0.15) + params.get("p_c", 0.05)
                es_val = d_mc / np.sqrt(p_disc) if p_disc > 0 else 0
            elif type_id == "fisher":
                from statsmodels.stats.proportion import proportion_effectsize
                es_val = abs(proportion_effectsize(params["p2"], params["p1"]))
                ratio = params.get("ratio", 1.0)
                n_eff = n_total / (1 + ratio)
            elif type_id == "manova":
                es_val = np.sqrt(params.get("f2", 0.05))
            elif type_id == "binomial":
                from statsmodels.stats.proportion import proportion_effectsize
                es_val = abs(proportion_effectsize(params["p1"], params["p0"]))
            elif type_id == "precision":
                es_val = 1.0  # placeholder
            elif type_id == "pilot":
                es_val = 1.0  # placeholder

            compromise_result = None
            if es_val is not None and es_val > 0 and n_eff > 0:
                def _f(alpha_c):
                    z_a = norm.ppf(1 - alpha_c / 2) if alternative == "two-sided" else norm.ppf(1 - alpha_c)
                    z_b = es_val * np.sqrt(n_eff) - z_a
                    achieved = norm.cdf(z_b)
                    beta = max(1e-10, 1 - achieved)
                    return beta / alpha_c - cost_ratio

                try:
                    if _f(1e-8) * _f(0.5) < 0:
                        alpha_solved = _brentq(_f, 1e-8, 0.5)
                        z_a_s = norm.ppf(1 - alpha_solved / 2) if alternative == "two-sided" else norm.ppf(1 - alpha_solved)
                        z_b_s = es_val * np.sqrt(n_eff) - z_a_s
                        power_solved = float(norm.cdf(z_b_s))
                        compromise_result = {"alpha": alpha_solved, "power": power_solved, "cost_ratio": cost_ratio}
                except Exception:
                    pass

            if compromise_result:
                params_c = dict(params)
                params_c["alpha"] = compromise_result["alpha"]
                params_c["power"] = compromise_result["power"]
                try:
                    res = _TYPES[type_id]["compute"](mode, params_c)
                    # Override pack with compromise info
                    blocks = []
                    blocks.append(text(
                        f"**Compromise power analysis** with N = {n_total}, "
                        f"cost ratio \u03b2/\u03b1 = {cost_ratio:.2f}."))
                    blocks.append(info(
                        f"Adjusted \u03b1 = **{compromise_result['alpha']:.4f}**, "
                        f"achieved power = **{compromise_result['power']:.1%}**"))
                    res["blocks"] = blocks + res["blocks"][1:]  # keep subsequent blocks
                    return _post_process(res, type_id, params, alpha, power_val, alternative)
                except Exception:
                    pass

            return result("power", "Power Analysis",
                          [warning("Compromise analysis could not converge. Try adjusting N or cost ratio.")],
                          syntax="")

    # ── Normal computation ──────────────────────────────────────────────
    try:
        res = _TYPES[type_id]["compute"](mode, params)
    except Exception as exc:
        import traceback as _tb
        _tb.print_exc()
        return result("power", "Power Analysis",
                      [warning(f"Computation failed: {exc}")], syntax="")

    # Simulation type: skip the analytic power-curve/distribution/sensitivity
    # sections (they rely on parametric solvers not applicable to Monte Carlo).
    if type_id == "simulation":
        _inject_formula(res, type_id, mode)
        res["blocks"].append(warning(
            "Power curve, distribution, and sensitivity sections are not shown for "
            "simulation-based power. The empirical power above is the Monte Carlo estimate."))
        return res

    _inject_formula(res, type_id, mode)

    mode_warn = _unsupported_mode_warning(type_id, mode)
    if mode_warn:
        res["blocks"].append(warning(mode_warn))

    return _post_process(res, type_id, params, alpha, power_val, alternative,
                         alpha_raw=alpha_raw, dropout_rate=dropout_rate)


def _inject_formula(res, type_id, mode):
    """Prepend a per-test formula block if the compute didn't already add one."""
    formulas = _FORMULAS.get(type_id)
    if not formulas:
        return
    # Use Compromise formula for Compromise mode, else per-mode, else fallback to A Priori
    if mode == "Compromise":
        f_tex = _COMPROMISE_FORMULA
    else:
        f_tex = formulas.get(mode) or formulas.get("A Priori")
    if not f_tex:
        return
    for b in res.get("blocks", []):
        if b.get("type") == "text" and "Formula:" in str(b.get("content", "")):
            return
    res.setdefault("blocks", []).insert(
        0, text(f"**Formula:** $${f_tex}$$"))


def _post_process(res, type_id, params, alpha, power_val, alternative,
                  alpha_raw=None, dropout_rate=0):
    """Append power curve, distribution plot, sensitivity table, and additional sections."""
    import plotly.graph_objects as go
    mode = params.get("mode", "A Priori")

    # Determine current N and achieved power from the result
    n_total = None
    achieved_power = power_val
    for b in res.get("blocks", []):
        if b.get("type") == "table":
            for row in b.get("data", []):
                if row[0] in ("N", "n", "Pairs (N)", "Per group (n)", "Per cell (n)"):
                    try:
                        n_total = int(float(row[1]))
                    except (ValueError, IndexError):
                        pass
                if row[0] == "Power" and mode == "Post Hoc":
                    try:
                        achieved_power = float(row[1])
                    except (ValueError, IndexError):
                        pass
    if n_total is None or n_total < 2:
        n_total = params.get("n_total", 50)

    n_total_raw = n_total

    # ── Dropout / Attrition adjustment ──────────────────────────────────
    n_total_adj = None
    if mode == "A Priori" and dropout_rate > 0 and n_total > 0:
        n_total_adj = int(np.ceil(n_total / (1 - dropout_rate)))
        # Add adjusted N row to the summary table (don't overwrite raw N)
        for b in res.get("blocks", []):
            if b.get("type") == "table" and b.get("title") == "Summary":
                # Insert "Adjusted N" row after the existing N row
                n_key = None
                n_idx = None
                for i, row in enumerate(b["data"]):
                    if row[0] in ("N", "n", "Pairs (N)", "Per group (n)", "Per cell (n)"):
                        n_key = row[0]
                        n_idx = i
                        break
                if n_key and n_idx is not None:
                    b["data"].insert(n_idx + 1,
                                     [f"Adjusted {n_key}", str(n_total_adj)])
                break
        res["blocks"].append(info(
            f"Statistical minimum: **N = {n_total}**. "
            f"After {dropout_rate:.0%} attrition adjustment: recruit **N = {n_total_adj}**."))
        # Keep n_total as the raw/statistical N for power curve, sensitivity, etc.
        # n_total_adj is the recruitment target.

    # ── Multiple-testing adjusted-α caption ────────────────────────────
    if alpha_raw is not None and alpha_raw != alpha:
        mc = params.get("mc_method", "N/A")
        nt = params.get("num_tests", 1)
        res["blocks"].append(info(
            f"{mc} \u03b1 = **{alpha:.4f}** (original: {alpha_raw}) "
            f"for {nt} comparisons"))

    # ── Power curve ─────────────────────────────────────────────────────
    try:
        fig = _power_curve_fig(type_id, params, n_total, alpha, power_val, alternative)
        res["blocks"].append(figure("Power Curve", fig))
    except Exception as exc:
        res["blocks"].append(warning(f"Power curve could not be rendered: {exc}"))

    # ── Distribution plot ───────────────────────────────────────────────
    try:
        fig = _distribution_fig(type_id, params, n_total, alpha, power_val, alternative)
        if fig:
            res["blocks"].append(figure("Distribution Plot (Null & Alternative)", fig))
    except Exception:
        pass

    # ── Sensitivity table ───────────────────────────────────────────────
    try:
        res["blocks"].append(_sensitivity_table(type_id, params, alpha, power_val, alternative))
    except Exception:
        pass

    # ── What-If heatmap (power x effect size) ───────────────────────────
    try:
        fig = _whatif_heatmap(type_id, params, n_total, alpha, alternative)
        if fig:
            res["blocks"].append(figure("What-If Scenario Explorer", fig))
    except Exception:
        pass

    # ── Pie chart (group allocation) ────────────────────────────────────
    try:
        fig = _allocation_pie(type_id, params, n_total)
        if fig:
            res["blocks"].append(figure("Sample Allocation", fig))
    except Exception:
        pass

    # ── Inverse power analysis / MDE ────────────────────────────────────
    try:
        mde_block = _mde_analysis(type_id, params, alpha, power_val, alternative)
        if mde_block:
            res["blocks"].append(mde_block)
    except Exception:
        pass

    # ── Budget & Feasibility ────────────────────────────────────────────
    try:
        budget = _budget_block(params, n_total, dropout_rate)
        if budget:
            res["blocks"].append(budget)
    except Exception:
        pass

    # ── Interpretation guide ────────────────────────────────────────────
    try:
        interp_power = achieved_power if mode == "Post Hoc" else power_val
        interp = _interpretation_guide(type_id, params, mode, alpha, interp_power, n_total,
                                       dropout_rate=dropout_rate, n_total_adj=n_total_adj)
        if interp:
            res["blocks"].append(interp)
    except Exception:
        pass

    # ── Sample size justification / protocol ────────────────────────────
    try:
        proto = _protocol_text(type_id, params, mode, n_total, alpha, power_val,
                               alternative, dropout_rate, alpha_raw)
        if proto:
            res["blocks"].append(proto)
    except Exception:
        pass

    # ── References ──────────────────────────────────────────────────────
    try:
        ref = _references_block(type_id)
        if ref:
            res["blocks"].append(ref)
    except Exception:
        pass

    return res


# ── What-If heatmap ──────────────────────────────────────────────────────

def _whatif_heatmap(type_id, params, n_total, alpha, alternative):
    """Power x Effect-Size heatmap: 3 power levels x 5 effect multipliers."""
    import plotly.graph_objects as go

    power_levels = [0.70, 0.80, 0.90]
    effect_mults = [0.5, 0.75, 1.0, 1.25, 1.5]
    z_data = []

    for pwr in power_levels:
        row = []
        for mult in effect_mults:
            adj = dict(params)
            adj["power"] = pwr
            # Scale effect size
            es_name = None
            for pname in ("effect_size", "f_a", "f_b", "f_ab", "auc", "kappa"):
                if pname in adj:
                    es_name = pname
                    break
            if es_name and es_name in ("effect_size", "f_a", "f_b", "f_ab"):
                adj[es_name] = params[es_name] * mult
            elif es_name == "auc":
                adj[es_name] = 0.5 + (params[es_name] - 0.5) * mult
            elif es_name == "kappa":
                adj[es_name] = 0.5 + (params[es_name] - 0.5) * mult
            elif type_id in ("two_prop", "fisher") and "p2" in adj:
                adj["p2"] = params["p1"] + (params["p2"] - params["p1"]) * mult
            elif type_id in ("mannwhitney", "wilcoxon_sr") and "effect_size" in adj:
                adj["effect_size"] = 0.5 + (params["effect_size"] - 0.5) * mult
            elif type_id == "logistic" and "or" in adj:
                adj["or"] = max(params["or"] ** mult, 1.01)
            elif type_id in ("logrank", "cox") and "hr" in adj:
                adj["hr"] = max(params["hr"] ** mult, 1.001)

            n_val = _solve_sensitivity_n(type_id, adj, alpha, pwr, alternative)
            row.append(n_val if n_val else None)
        z_data.append(row)

    # Check if all values are the same (boring heatmap)
    flat = [v for row in z_data for v in row if v is not None]
    if not flat or len(set(flat)) <= 1:
        return None

    fig = go.Figure(data=go.Heatmap(
        z=z_data,
        x=[f"{m}\u00d7" for m in effect_mults],
        y=[f"{int(p*100)}%" for p in power_levels],
        colorscale="Viridis",
        text=[[str(v) if v else "" for v in row] for row in z_data],
        texttemplate="%{text}",
        hovertemplate="Effect: %{x}<br>Power: %{y}<br>N = %{z}<extra></extra>"))
    fig.update_layout(
        template="plotly_dark", height=280,
        xaxis_title="Effect Size Multiplier",
        yaxis_title="Target Power",
        title="Required N across scenarios")
    return fig


# ── Allocation pie chart ─────────────────────────────────────────────────

def _allocation_pie(type_id, params, n_total):
    """Pie chart showing group allocation for two-group designs."""
    import plotly.graph_objects as go

    ratio = params.get("ratio", 1.0)
    two_group = type_id in ("two_means", "two_prop", "fisher", "mannwhitney",
                             "cluster_rct", "equiv", "logrank", "cox")
    if not two_group or n_total <= 0:
        return None

    n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
    n2 = n_total - n1
    if n1 <= 0 or n2 <= 0:
        return None

    fig = go.Figure(data=[go.Pie(
        labels=[f"Group 1 (n={n1})", f"Group 2 (n={n2})"],
        values=[n1, n2],
        hole=0.4,
        marker=dict(colors=["#00BFFF", "#FF6B6B"]),
        textinfo="label+percent")])
    fig.update_layout(
        template="plotly_dark", height=280,
        showlegend=False,
        title=f"Allocation (ratio {ratio:.2f}:1)")
    return fig


# ── Minimum Detectable Effect ────────────────────────────────────────────

def _mde_analysis(type_id, params, alpha, power_val, alternative):
    """Compute MDE for the current sample size."""
    import plotly.graph_objects as go

    n_total = params.get("n_total", 50)
    if n_total < 3:
        return None

    try:
        # Use z-approximation to compute MDE from target power
        za = norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)
        zb = norm.ppf(power_val)
        sqrt_n = np.sqrt(n_total)

        # Determine the MDE label and compute MDE
        if type_id in ("one_mean", "paired"):
            mde = (za + zb) / sqrt_n
            label = "Cohen\u2019s d"
        elif type_id == "two_means":
            ratio = params.get("ratio", 1.0)
            mde = (za + zb) / sqrt_n * np.sqrt(1 + 1 / ratio)
            label = "Cohen\u2019s d"
        elif type_id in ("anova",):
            k = params.get("k_groups", 3)
            # Approximate via f = sqrt(chi2/k / (N/k - 1))
            mde = (za + zb) / sqrt_n * np.sqrt(k / (k - 1))
            label = "Cohen\u2019s f"
        elif type_id == "correlation":
            mde_raw = (za + zb) / sqrt_n
            # Convert from d to r: r = d / sqrt(d^2 + 4)
            mde = mde_raw / np.sqrt(mde_raw ** 2 + 4) if mde_raw < 10 else 0.99
            label = "Pearson r"
        elif type_id == "regression":
            k = params.get("k_predictors", 3)
            mde = (za + zb) ** 2 / n_total
            label = "R\u00b2"
        elif type_id in ("one_prop", "binomial"):
            mde = (za + zb) / sqrt_n
            label = "Proportion difference"
        elif type_id in ("two_prop", "fisher"):
            ratio = params.get("ratio", 1.0)
            mde = (za + zb) / sqrt_n * np.sqrt(1 + 1 / ratio)
            label = "Proportion difference"
        elif type_id == "logistic":
            mde = (za + zb) / sqrt_n
            label = "Log-odds"
        elif type_id == "chisq":
            mde = (za + zb) / sqrt_n
            label = "Effect size w"
        elif type_id in ("mannwhitney", "wilcoxon_sr"):
            mde = (za + zb) / sqrt_n
            label = "Pr(X>Y)"
        elif type_id in ("logrank", "cox"):
            mde = (za + zb) / sqrt_n
            label = "log(HR)"
        elif type_id == "rm_anova":
            k = params.get("k_groups", 3)
            mde = (za + zb) / sqrt_n * np.sqrt(k / (k - 1))
            label = "Cohen\u2019s f"
        elif type_id == "twoway_anova":
            focus = params.get("focus", "A")
            if focus == "A":
                k = params.get("rows", 3)
            elif focus == "B":
                k = params.get("cols", 2)
            else:
                k = params.get("rows", 3) * params.get("cols", 2)
            mde = (za + zb) / sqrt_n * np.sqrt(k / (k - 1))
            label = "Cohen\u2019s f"
        elif type_id == "roc_auc":
            mde = (za + zb) / sqrt_n
            label = "AUC"
        elif type_id == "kappa":
            nk = params.get("null_kappa", 0.0) * (1 - params.get("null_kappa", 0.0))
            mde = (za + zb) * np.sqrt(nk / n_total) if nk > 0 else 0
            label = "\u03ba"
        elif type_id == "cluster_rct":
            icc = params.get("icc", 0.05)
            cm = params.get("cluster_size", 20)
            ratio = params.get("ratio", 1.0)
            deff = 1 + (cm - 1) * icc
            mde = (za + zb) / sqrt_n * np.sqrt((1 + 1 / ratio) * deff)
            label = "Cohen\u2019s d"
        elif type_id == "equiv":
            mde = (za + zb) / sqrt_n
            label = "Equivalence margin"
        elif type_id == "mcnemar":
            mde = (za + zb) / sqrt_n
            label = "Discordant proportion"
        elif type_id == "kruskal":
            k = params.get("k_groups", 3)
            are = params.get("are", 0.955)
            mde = (za + zb) / sqrt_n * np.sqrt(k / (are * (k - 1)))
            label = "Cohen\u2019s f"
        elif type_id == "friedman":
            k = params.get("k_groups", 3)
            m = params.get("m", 3)
            are = params.get("are", 0.955)
            mde = (za + zb) / sqrt_n * np.sqrt(k * m / (are * (k - 1)))
            label = "Kendall\u2019s W"
        elif type_id == "manova":
            mde = (za + zb) / sqrt_n
            label = "f\u00b2"
        elif type_id == "precision":
            mde = None  # N/A
            label = "Half-width"
        elif type_id == "pilot":
            mde = None  # N/A
            label = "N per group"
        else:
            mde = (za + zb) / sqrt_n
            label = "Effect size"

        if mde is None:
            return None

        return info(
            f"**Minimum detectable {label}:** {mde:.4f} "
            f"(with N = {n_total}, \u03b1 = {alpha}, power = {power_val:.0%})")
    except Exception:
        return None


# ── Budget & Feasibility ─────────────────────────────────────────────────

def _budget_block(params, n_total, dropout_rate):
    """Cost and recruitment feasibility estimates."""
    cost_per = params.get("cost_per_participant")
    recruitment_rate = params.get("recruitment_rate")
    if (cost_per is None or cost_per == 0) and (recruitment_rate is None or recruitment_rate == 0):
        return None

    lines = ["**Budget & Feasibility**\n"]
    if cost_per is not None and cost_per > 0:
        base_cost = n_total * cost_per
        lines.append(f"- Base cost: N \u00d7 \u00a3{cost_per:.0f} = **\u00a3{base_cost:,.0f}**")
        if dropout_rate > 0:
            extra = int(np.ceil(n_total * dropout_rate / (1 - dropout_rate))) * cost_per
            lines.append(f"- Dropout buffer cost: **\u00a3{extra:,.0f}**")
            lines.append(f"- Total with buffer: **\u00a3{base_cost + extra:,.0f}**")
    if recruitment_rate is not None and recruitment_rate > 0:
        weeks = n_total / recruitment_rate
        months = weeks / 4.33
        lines.append(f"- Recruitment rate: {recruitment_rate:.0f}/week")
        lines.append(f"- Estimated duration: **{weeks:.0f} weeks** ({months:.1f} months)")
    return text("\n".join(lines))


# ── Interpretation guide ─────────────────────────────────────────────────

def _interpretation_guide(type_id, params, mode, alpha, power_val, n_total,
                          dropout_rate=0, n_total_adj=None):
    """Context-sensitive interpretation of results."""
    tips = []
    if mode == "A Priori":
        if n_total_adj:
            tips.append(f"The statistical minimum is **N = {n_total}** participants "
                         f"to detect the specified effect with {power_val:.0%} power at \u03b1 = {alpha}.")
            tips.append(f"After accounting for {dropout_rate:.0%} expected attrition, "
                         f"recruit **N = {n_total_adj}** participants.")
        else:
            tips.append(f"You need at least **N = {n_total}** participants "
                         f"to detect the specified effect with {power_val:.0%} power at \u03b1 = {alpha}.")
            tips.append("This assumes no attrition.")
    elif mode == "Post Hoc":
        tips.append(f"With your current N = {n_total}, the achieved power is shown above.")
        if power_val < 0.5:
            tips.append("\u26a0\ufe0f Power is low \u2014 the study may be underpowered.")
        elif power_val >= 0.8:
            tips.append("\u2705 Power is adequate (\u2265 80%).")
    elif mode == "Sensitivity":
        tips.append("The minimum detectable effect size shown is the smallest effect "
                     "your study can detect with the given power and \u03b1.")
    elif mode == "Criterion":
        tips.append("The required \u03b1 is shown. Consider whether this is "
                     "acceptable for your field.")
    elif mode == "Compromise":
        tips.append("The compromise analysis balances Type I and Type II error "
                     "costs to find the optimal \u03b1.")

    if type_id in ("one_mean", "two_means", "paired"):
        tips.append("Effect size is Cohen\u2019s d: small = 0.20, medium = 0.50, large = 0.80.")
    elif type_id in ("anova", "rm_anova", "twoway_anova"):
        tips.append("Effect size is Cohen\u2019s f: small = 0.10, medium = 0.25, large = 0.40.")
    elif type_id == "correlation":
        tips.append("Effect size is Pearson r: small = 0.10, medium = 0.30, large = 0.50.")
    elif type_id == "regression":
        tips.append("Effect size is R\u00b2: small = 0.02, medium = 0.13, large = 0.26.")
    elif type_id in ("logistic",):
        tips.append("Consider using OR = 1.5 (small), 2.0 (medium), 3.0 (large) as benchmarks.")

    return text("**Interpretation Guide**\n\n" + "\n".join(f"- {t}" for t in tips))


# ── Protocol / Justification text ────────────────────────────────────────

def _protocol_text(type_id, params, mode, n_total, alpha, power_val,
                   alternative, dropout_rate, alpha_raw):
    """Auto-generated sample-size justification for grant/IRB protocols."""
    test_label = _TYPES.get(type_id, {}).get("label", type_id)
    lines = [
        f"**Sample Size Justification**\n",
        f"A {test_label.lower()} was used to determine the required sample size.",
        f"The significance level was set at \u03b1 = {alpha}" +
        (f" (adjusted from {alpha_raw} for multiple comparisons)" if alpha_raw and alpha_raw != alpha else "") + ".",
        f"Statistical power was set at {power_val:.0%} (1 \u2212 \u03b2).",
        f"The alternative hypothesis was {alternative}.",
    ]
    if mode == "A Priori":
        lines.append(f"The power analysis indicated a minimum of **N = {n_total}** participants "
                     f"are required for the statistical test.")
        if dropout_rate > 0:
            n_adj = int(np.ceil(n_total / (1 - dropout_rate)))
            lines.append(f"Adjusting for an anticipated {dropout_rate:.0%} attrition rate, "
                         f"we will recruit **N = {n_adj}** participants.")
    lines.append("This sample size ensures adequate statistical power to detect a meaningful effect "
                 "if one exists, while controlling the false positive rate.")
    return text("\n".join(lines))


# ── References ───────────────────────────────────────────────────────────

def _references_block(type_id):
    """Key references by topic area."""
    refs = {
        "general": [
            "Cohen, J. (1992). A power primer. *Psychological Bulletin*, 112(1), 155\u2013159.",
            "Faul, F., Erdfelder, E., Lang, A.-G., & Buchner, A. (2007). G*Power 3. *Behavior Research Methods*, 39(2), 175\u2013191.",
        ],
        "t_test": [
            "Lachin, J. M. (1981). Introduction to sample size determination and power analysis for clinical trials. *Controlled Clinical Trials*, 2(2), 93\u2013113.",
        ],
        "anova": [
            "Cohen, J. (1988). *Statistical Power Analysis for the Behavioral Sciences* (2nd ed.). Lawrence Erlbaum.",
        ],
        "regression": [
            "Green, S. B. (1991). How many subjects does it take to do a regression analysis? *Multivariate Behavioral Research*, 26(3), 499\u2013510.",
        ],
        "survival": [
            "Schoenfeld, D. A. (1983). Sample-size formula for the proportional-hazards regression model. *Biometrics*, 39(2), 499\u2013503.",
        ],
        "nonparametric": [
            "Noether, G. E. (1987). Sample size determination for some common nonparametric tests. *Journal of the American Statistical Association*, 82(397), 645\u2013647.",
        ],
        "equivalence": [
            "Schuirmann, D. J. (1987). A comparison of the two one-sided tests procedure and the power approach for assessing the equivalence of average bioavailability. *Journal of Pharmacokinetics and Biopharmaceutics*, 15(6), 657\u2013680.",
        ],
        "cluster": [
            "Donner, A., & Klar, N. (2000). *Design and Analysis of Cluster Randomization Trials in Health Research*. Arnold.",
        ],
        "meta": [
            "Hedges, L. V. (1981). Distribution theory for Glass's estimator of effect size and related estimators. *Journal of Educational Statistics*, 6(2), 107\u2013128.",
        ],
    }

    # Pick relevant refs
    topic_map = {
        "one_mean": "t_test", "two_means": "t_test", "paired": "t_test",
        "anova": "anova", "rm_anova": "anova", "twoway_anova": "anova",
        "regression": "regression", "logistic": "regression",
        "logrank": "survival", "cox": "survival",
        "mannwhitney": "nonparametric", "wilcoxon_sr": "nonparametric",
        "kruskal": "nonparametric", "friedman": "nonparametric",
        "equiv": "equivalence",
        "cluster_rct": "cluster",
    }
    topic = topic_map.get(type_id, "general")
    selected = refs.get("general", []) + refs.get(topic, [])

    lines = ["**Key References**\n"]
    for i, r in enumerate(selected, 1):
        lines.append(f"{i}. {r}")
    return text("\n".join(lines))


# ── Self-register ─────────────────────────────────────────────────────────

from calculators import register  # noqa: E402
register("power", SPEC, power_calculate)

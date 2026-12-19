"""Power Calculator — ported from legacy features/power_calculator.py.

Pure-function compute.  Shared numerical kernels, no Streamlit / HTML.
Returns a Result dict of typed blocks (text, table, figure, info/success/warning/error).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.stats import norm, nct

from calculators import power_core as core
from results import figure, info, insert_row, result, table, text, warning, num


# ── helpers ────────────────────────────────────────────────────────────────

def _f_power(df1, df2, ncp, alpha):
    """Power of an F-test with (possibly fractional) df: 1 - CDF_ncf(Fcrit)."""
    from scipy.stats import f, ncf
    if df1 <= 0 or df2 <= 0 or ncp <= 0:
        return 0.0
    crit = f.isf(alpha, df1, df2)
    return float(ncf.sf(crit, df1, df2, ncp))


def _logistic_d_eff(ev_rate, or_val):
    return core.logistic_d_eff(ev_rate, or_val)


def _logistic_power(k, ev_rate, or_val, n, alpha, alternative="two-sided"):
    return core.logistic_power(k, ev_rate, or_val, n, alpha, alternative)


def _logistic_n_for_power(k, ev_rate, or_val, alpha, power,
                          alternative="two-sided", min_per_predictor=10,
                          max_n=300000):
    n = core.logistic_n_for_power(
        k, ev_rate, or_val, alpha, power, alternative,
        min_per_predictor=min_per_predictor, max_n=max_n)
    return int(np.ceil(n)) if n is not None else None


def _solve_logistic_or(k, ev_rate, n, alpha, power, alternative="two-sided", hi=100.0):
    return core.logistic_or_for_power(
        k, ev_rate, n, alpha, power, alternative, hi=hi)


def _solve_logistic_alpha(k, ev_rate, or_val, n, power, alternative="two-sided"):
    return core.logistic_alpha(k, ev_rate, or_val, n, power, alternative)


def _tost_se(param_type, p1, p2, sd, n1, n2):
    """Standard error of the difference for TOST (means or proportions)."""
    if param_type == "Proportion":
        p_bar = (p1 + p2) / 2
        if not (0 < p_bar < 1):
            return 0.0
        return float(np.sqrt(p_bar * (1 - p_bar) * (1 / n1 + 1 / n2)))
    return sd * float(np.sqrt(1 / n1 + 1 / n2))


def _tost_power(param_type, delta, margin, p1, p2, sd, n1, n2, alpha):
    """Exact TOST power (see power_core.tost_power)."""
    return core.tost_power(param_type, delta, margin, p1, p2, sd,
                           n1, n2, alpha)


def _solve_tost_n(param_type, delta, margin, p1, p2, sd, alpha, power,
                  ratio=1.0, max_iter=50000):
    """Smallest integer n1 achieving target TOST power."""
    raw = core.tost_n_for_power(param_type, delta, margin, p1, p2, sd,
                                alpha, power, ratio)
    if raw is None:
        return 0
    return int(np.ceil(raw))


def _solve_tost_margin(param_type, delta, p1, p2, sd, n1, n2, alpha, power, hi=50.0):
    return core.tost_margin_for_power(param_type, delta, p1, p2, sd,
                                      n1, n2, alpha, power, hi)


# ── shared kernels used by the main calculators and their auxiliary sections ──

def _alt_crit(alpha: float, alternative: str) -> float:
    """One- or two-sided normal critical value."""
    return norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)


def _one_prop_power(p0, p1, n, alpha, alternative="two-sided"):
    """Normal-approximation power for a *one-sample* proportion test.

    The previous implementation used NormalIndPower (the two-sample z-test)
    with nobs1=n, which effectively doubled the required sample size.
    """
    if n <= 0 or not (0 < p0 < 1) or not (0 < p1 < 1) or p0 == p1:
        return 0.0
    diff = abs(p1 - p0)
    se0 = math.sqrt(p0 * (1 - p0))
    se1 = math.sqrt(p1 * (1 - p1))
    if se0 <= 0 or se1 <= 0:
        return 0.0
    if alternative == "larger" and p1 <= p0:
        return 0.0
    if alternative == "smaller" and p1 >= p0:
        return 0.0
    zc = _alt_crit(alpha, alternative)
    z = diff * math.sqrt(n)
    pwr = norm.cdf((z - zc * se0) / se1)
    if alternative == "two-sided":
        pwr += norm.cdf((-z - zc * se0) / se1)
    return float(max(0.0, min(1.0, pwr)))


def _one_prop_n(p0, p1, alpha, power, alternative="two-sided"):
    diff = abs(p1 - p0)
    if diff <= 0:
        return 0
    za = _alt_crit(alpha, alternative)
    zb = norm.ppf(power)
    n = ((za * math.sqrt(p0 * (1 - p0)) + zb * math.sqrt(p1 * (1 - p1))) / diff) ** 2
    return max(int(np.ceil(n)), 2)


def _mw_d(p):
    """Noether/Cohen d for a Mann-Whitney P(X>Y)."""
    return math.sqrt(12.0) * abs(p - 0.5)


def _mw_power(p, n_total, alpha, are=0.86, alternative="two-sided"):
    """Power for a two-sample Mann-Whitney test at *total* N."""
    if n_total <= 0 or are <= 0 or not (0.5 < p < 1):
        return 0.0
    n_per = n_total / 2.0
    n_eff = n_per * are
    if n_eff <= 0:
        return 0.0
    z_ncp = _mw_d(p) * math.sqrt(n_eff / 2.0)
    zc = _alt_crit(alpha, alternative)
    pwr = norm.cdf(z_ncp - zc)
    if alternative == "two-sided":
        pwr += norm.cdf(-z_ncp - zc)
    return float(max(0.0, min(1.0, pwr)))


def _logrank_ncp(log_hr, n_events, ratio):
    """Noncentrality for the log-rank test with allocation ratio r."""
    if n_events <= 0 or ratio <= 0:
        return 0.0
    return abs(log_hr) * math.sqrt(n_events * ratio) / (1.0 + ratio)


def _logrank_event_fraction(params):
    """Expected event fraction under the selected log-rank input method."""
    method = params.get("survival_method", "Event fraction")
    if method == "Median survival + duration":
        med = float(params.get("median_survival", 12.0))
        dur = float(params.get("study_duration", 24.0))
        hr = float(params.get("hr", 1.5))
        ratio = float(params.get("ratio", 1.0))
        if med > 0 and dur > 0 and hr > 0 and ratio > 0:
            lam = math.log(2.0) / med
            p_c = 1.0 - math.exp(-lam * dur)
            p_t = 1.0 - math.exp(-(lam / hr) * dur)
            return max(0.0, min(1.0, (p_c + ratio * p_t) / (1.0 + ratio)))
        return 0.0
    return float(params.get("event_fraction", 0.5))


def _binomial_power(p0, p1, n, alpha, alternative="two-sided"):
    """Exact binomial power: probability of falling in the rejection region.

    The old two-sided branch computed the *acceptance* region, so it returned
    N=3 for p0=.5, p1=.65 instead of the exact N=74.
    """
    if n <= 0 or p0 == p1 or not (0 < p0 < 1) or not (0 < p1 < 1):
        return 0.0
    from scipy.stats import binom as _binom
    if alternative == "two-sided":
        a2 = alpha / 2.0
        k_lo = int(_binom.ppf(a2, n, p0)) - 1
        k_hi = int(_binom.ppf(1 - a2, n, p0))
        if k_hi <= k_lo:
            return 0.0
        pwr = _binom.cdf(k_lo, n, p1) + (1.0 - _binom.cdf(k_hi - 1, n, p1))
        return float(max(0.0, min(1.0, pwr)))
    if alternative == "larger":
        if p1 <= p0:
            return 0.0
        k = int(_binom.ppf(1 - alpha, n, p0))
        return float(max(0.0, min(1.0, 1.0 - _binom.cdf(k - 1, n, p1))))
    if p1 >= p0:
        return 0.0
    k = int(_binom.ppf(alpha, n, p0)) - 1
    return float(max(0.0, min(1.0, _binom.cdf(k, n, p1))))


def _solve_alpha_power(power_fn, target, lo=1e-6, hi=0.5):
    """Brent solve for alpha, robust to NaNs and endpoint issues."""
    from scipy.optimize import brentq
    try:
        flo = float(power_fn(lo)) - target
        fhi = float(power_fn(hi)) - target
        if flo == 0:
            return lo
        if fhi == 0:
            return hi
        if flo * fhi < 0:
            return float(brentq(lambda a: float(power_fn(a)) - target, lo, hi))
    except Exception:
        pass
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
    raw = core.solve_n(
        lambda n_adj: _rm_power(f, k, m, rho, eps, n_adj, alpha),
        power, lo=2.0, max_n=float(max_loop))
    return int(np.ceil(raw)) if raw is not None else 0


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
    result = core.solve_alpha(
        lambda a: _rm_power(f, k, m, rho, eps, n_adj, a), power)
    return 0.05 if result is None else result

def _z(label):
    return f"z_{{{label}}}"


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


_SENSITIVITY_SOLVED = {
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
    "rmst": "hr",
    "precision": "half_width",
    # Two-way ANOVA solves the f for the selected focus; the UI refines this
    # from the focus selector.  A is the spec default.
    "twoway_anova": "f_a",
}


def _solve_for(type_id, mode):
    """Map test/mode -> the parameter hidden because it is solved."""
    if mode == "A Priori":
        return "n_total"
    if mode == "Post Hoc":
        return "power"
    if mode == "Sensitivity":
        return _SENSITIVITY_SOLVED.get(type_id, "effect_size")
    if mode in ("Criterion", "Compromise"):
        return "alpha"
    return None


# ── 1. One-sample t-test ──────────────────────────────────────────────────

def _one_mean(mode, p):
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    if mode == "A Priori":
        raw = core.t_n_for_power(d, alpha, power, alt)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.t_power(d, n, alpha, alt) if n else 0.0
        expl = (f"Required n for a one-sample {alt} t-test to detect "
                f"Cohen\u2019s d = {d:.3f} with \u03b1 = {alpha}, power = {power}.")
        formula = rf"n = \left(\frac{{{_z_sub(mode)} + z_{{1-\beta}}}}{{d}}\right)^2"
        summary = {"Test": "One-sample t-test", "n": n,
                   "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
        n_total = n
        effect, scale = d, "d"
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.t_power(d, n, alpha, alt) if n > 1 else 0.0
        expl = (f"Post-hoc power for a one-sample {alt} t-test "
                f"with n = {n}, d = {d:.3f}, \u03b1 = {alpha}.")
        formula = None
        summary = {"Test": "One-sample t-test", "n": n,
                   "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
        n_total, effect, scale = n, d, "d"
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        d_min = core.t_effect_for_power(n, alpha, power, alt) if n > 1 else None
        expl = (f"Min detectable d for a one-sample {alt} t-test "
                f"with n = {n}, \u03b1 = {alpha}, power = {power}.")
        formula = None
        pwr = power
        summary = {"Test": "One-sample t-test", "n": n,
                   "Cohen\u2019s d (min detectable)": round(float(d_min), 4) if d_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        n_total, effect, scale = n, d_min, "d"
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.t_alpha_for_power(d, n, power, alt) if n > 1 else None
        expl = (f"Required \u03b1 for a one-sample {alt} t-test "
                f"with n = {n}, d = {d:.3f}, power = {power}.")
        formula = None
        pwr = power
        summary = {"Test": "One-sample t-test", "n": n,
                   "Cohen\u2019s d": round(d, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        n_total, effect, scale = n, d, "d"
    res = _pack(mode, expl, formula, summary)
    return _attach_meta(res, "one_mean", mode, n_total=n_total,
                        effect=effect, effect_scale=scale, alpha=alpha,
                        target_power=power, achieved_power=pwr,
                        assumptions=["independent observations", "approximately normal data"])


def _z_sub(mode):
    if mode == "Criterion":
        return r"1-\alpha"
    return r"1-\alpha/2" if True else r"1-\alpha"


_t("one_mean", label="One-Sample t-Test",
   params=[_EFFECT_D, _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_one_mean)


# ── 2. Independent two-sample t-test ──────────────────────────────────────

def _two_means(mode, p):
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    ratio = p.get("ratio", 1.0)
    alt = p.get("alternative", "two-sided")
    if mode == "A Priori":
        raw = core.t_n_for_power(d, alpha, power, alt, ratio, two_sample=True)
        n1 = int(np.ceil(raw)) if raw is not None else 0
        n2 = int(np.ceil(n1 * ratio))
        n_total = n1 + n2
        pwr = core.t_power(d, n1, alpha, alt, n2) if n1 and n2 else 0.0
        expl = (f"Required n\u2081 = {n1}, n\u2082 = {n2} (N = {n_total}) for an "
                f"independent {alt} t-test to detect d = {d:.3f} "
                f"with \u03b1 = {alpha}, power = {power}, ratio = {ratio:.2f}.")
        summary = {"Test": "Independent t-test", "n\u2081": n1, "n\u2082": n2,
                   "N": n_total, "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
        effect = d
    else:
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n2 = n_total - n1
        n_eff = n_total / (1.0 + ratio) if ratio > 0 else n_total / 2.0
        if mode == "Post Hoc":
            pwr = core.t_power(d, n_eff, alpha, alt, n_eff * ratio) if n_eff > 1 else 0.0
            expl = (f"Post-hoc power for an independent {alt} t-test "
                    f"with N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}), "
                    f"d = {d:.3f}, \u03b1 = {alpha}, ratio = {ratio:.2f}.")
            summary = {"Test": "Independent t-test", "n\u2081": n1, "n\u2082": n2,
                       "N": n_total, "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
                       "Power": round(float(pwr), 4)}
            effect = d
        elif mode == "Sensitivity":
            d_min = core.t_effect_for_power(n_eff, alpha, power, alt, n_eff * ratio) if n_eff > 1 else None
            pwr = power
            expl = (f"Min detectable d for an independent {alt} t-test "
                    f"with N = {n_total}, \u03b1 = {alpha}, power = {power}, "
                    f"ratio = {ratio:.2f}.")
            summary = {"Test": "Independent t-test", "n\u2081": n1, "n\u2082": n2,
                       "N": n_total, "Cohen\u2019s d (min detectable)": round(float(d_min), 4) if d_min is not None else "\u2014",
                       "\u03b1": alpha, "Power": round(power, 4)}
            effect = d_min
        else:
            alpha_req = core.t_alpha_for_power(d, n_eff, power, alt, n_eff * ratio) if n_eff > 1 else None
            pwr = power
            expl = (f"Required \u03b1 for an independent {alt} t-test "
                    f"with N = {n_total}, d = {d:.3f}, power = {power}, "
                    f"ratio = {ratio:.2f}.")
            summary = {"Test": "Independent t-test", "n\u2081": n1, "n\u2082": n2,
                       "N": n_total, "Cohen\u2019s d": round(d, 4),
                       "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                       "Power": round(power, 4)}
            effect = d
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "two_means", mode, n_total=n_total,
                        n_per_group=(n1, n2), effect=effect, effect_scale="d",
                        alpha=alpha, target_power=power, achieved_power=pwr,
                        assumptions=["independent groups", "approximately normal data",
                                     "equal variances (Welch is available in Analyse)"])


_t("two_means", label="Independent Two-Sample t-Test",
   params=[_EFFECT_D, _N, _ALPHA, _POWER, _ALT,
           {"name": "ratio", "label": "Allocation ratio n\u2082/n\u2081",
            "kind": "number", "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _DROPOUT], compute=_two_means)


# ── 3. Paired t-test ──────────────────────────────────────────────────────

def _paired(mode, p):
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    if mode == "A Priori":
        raw = core.t_n_for_power(d, alpha, power, alt)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.t_power(d, n, alpha, alt) if n else 0.0
        expl = (f"Required pairs for a paired {alt} t-test "
                f"to detect d\u209c = {d:.3f} with \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Paired t-test", "Pairs (n)": n, "N": n,
                   "Cohen\u2019s d\u209c": round(d, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
        effect = d
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.t_power(d, n, alpha, alt) if n > 1 else 0.0
        expl = (f"Post-hoc power for paired {alt} t-test "
                f"with {n} pairs, d\u209c = {d:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Paired t-test", "Pairs (n)": n, "N": n,
                   "Cohen\u2019s d\u209c": round(d, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
        effect = d
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        d_min = core.t_effect_for_power(n, alpha, power, alt) if n > 1 else None
        pwr = power
        expl = (f"Min detectable d\u209c for paired {alt} t-test "
                f"with {n} pairs, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Paired t-test", "Pairs (n)": n, "N": n,
                   "Cohen\u2019s d\u209c (min detectable)": round(float(d_min), 4) if d_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = d_min
    else:
        n = p.get("n_total", 0)
        alpha_req = core.t_alpha_for_power(d, n, power, alt) if n > 1 else None
        pwr = power
        expl = (f"Required \u03b1 for paired {alt} t-test "
                f"with {n} pairs, d\u209c = {d:.3f}, power = {power}.")
        summary = {"Test": "Paired t-test", "Pairs (n)": n, "N": n,
                   "Cohen\u2019s d\u209c": round(d, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = d
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "paired", mode, n_total=n, n_pairs=n,
                        effect=effect, effect_scale="d_z", alpha=alpha,
                        target_power=power, achieved_power=pwr,
                        assumptions=["paired observations", "approximately normal differences"])


_t("paired", label="Paired-Samples t-Test",
   params=[_EFFECT_D, _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_paired)


# ── 4. One-sample proportion ──────────────────────────────────────────────

def _one_prop(mode, p):
    p0, p1 = p["prop_null"], p["prop_alt"]
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    method = p.get("method", "Normal approximation")
    exact = method == "Exact binomial"

    def power_at(n):
        if exact:
            return _binomial_power(p0, p1, n, alpha, alt)
        return core.prop_one_power(p0, p1, n, alpha, alt)

    if mode == "A Priori":
        if exact:
            n = 0
            for n_try in range(3, 10000):
                if power_at(n_try) >= power:
                    n = n_try
                    break
        else:
            n = core.prop_one_n(p0, p1, alpha, power, alt)
        pwr = power_at(n) if n else 0.0
        expl = (f"Required n for a one-sample proportion test ({method.lower()}) to detect "
                f"p = {p0:.3f} \u2192 {p1:.3f} with \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "One-sample proportion", "n": n, "Method": method,
                   "p\u2080": p0, "p\u2081": p1, "\u03b1": alpha,
                   "Power": round(power, 4)}
        effect, scale = abs(p1 - p0), "risk difference"
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = power_at(n) if n > 0 else 0.0
        expl = (f"Post-hoc power for a one-sample proportion test ({method.lower()}) "
                f"with n = {n}, p\u2080 = {p0:.3f}, p\u2081 = {p1:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "One-sample proportion", "n": n, "Method": method,
                   "p\u2080": p0, "p\u2081": p1, "\u03b1": alpha,
                   "Power": round(pwr, 4)}
        effect, scale = abs(p1 - p0), "risk difference"
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        if exact and n > 0:
            if alt == "smaller" or (alt == "two-sided" and p1 < p0):
                grid = np.linspace(max(0.001, p0 - 0.5), p0 - 0.001, 300)[::-1]
            else:
                grid = np.linspace(p0 + 0.001, min(0.999, p0 + 0.5), 300)
            p1_min = None
            for p_try in grid:
                if _binomial_power(p0, float(p_try), n, alpha, alt) >= power:
                    p1_min = float(p_try)
                    break
        else:
            p1_min = core.prop_one_effect(n, p0, alpha, power, alt) if n > 0 else None
        pwr = power
        expl = (f"Min detectable p\u2081 for a one-sample proportion test ({method.lower()}) "
                f"with n = {n}, p\u2080 = {p0:.3f}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "One-sample proportion", "n": n, "Method": method,
                   "p\u2080": p0,
                   "p\u2081 (min detectable)": round(p1_min, 4) if p1_min is not None else "\u2014",
                   "Difference (min)": round(abs(p1_min - p0), 4) if p1_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = (abs(p1_min - p0) if p1_min is not None else None), "risk difference"
    else:  # Criterion
        n = p.get("n_total", 0)
        if exact and n > 0:
            alpha_req = None
            for a in np.linspace(1e-6, 0.5, 1000):
                if _binomial_power(p0, p1, n, float(a), alt) >= power:
                    alpha_req = float(a)
                    break
        else:
            alpha_req = core.prop_one_alpha(p0, p1, n, power, alt) if n > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for a one-sample proportion test ({method.lower()}) "
                f"with n = {n}, p\u2080 = {p0:.3f}, p\u2081 = {p1:.3f}, power = {power}.")
        summary = {"Test": "One-sample proportion", "n": n, "Method": method,
                   "p\u2080": p0, "p\u2081": p1,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect, scale = abs(p1 - p0), "risk difference"
    res = _pack(mode, expl, None, summary)
    assumptions = ["independent observations"]
    assumptions.append("exact binomial enumeration" if exact else "normal approximation")
    return _attach_meta(res, "one_prop", mode, n_total=n, effect=effect,
                        effect_scale=scale, alpha=alpha, target_power=power,
                        achieved_power=pwr, assumptions=assumptions)


_t("one_prop", label="One-Sample Proportion Test",
   params=[{"name": "prop_null", "label": "Null proportion (p\u2080)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "prop_alt", "label": "Alternative proportion (p\u2081)", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "method", "label": "Method", "kind": "select",
            "default": "Normal approximation", "options": [
                {"value": "Normal approximation", "label": "Normal approximation"},
                {"value": "Exact binomial", "label": "Exact binomial"},
            ], "help": "Exact binomial enumerates the rejection region; it is slower but recommended for small n or extreme p."},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_one_prop)


# ── 5. Two-sample proportion ──────────────────────────────────────────────

def _two_prop(mode, p):
    p1, p2 = p["prop1"], p["prop2"]
    ratio = p.get("ratio", 1.0)
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    method = p.get("method", "Normal approximation")
    exact = method == "Exact (Fisher)"
    if exact and alt != "two-sided":
        raise ValueError("The exact Fisher two-proportion method is two-sided; "
                         "choose the two-sided alternative or use the normal approximation.")
    if mode == "A Priori":
        if exact:
            n1 = core.fisher_exact_n_for_power(p1, p2, alpha, power, ratio) or 0
            n2 = int(np.ceil(n1 * ratio)) if n1 else 0
            n_total = n1 + n2
            pwr = core.fisher_exact_power(p1, p2, n1, n2, alpha) if n1 and n2 else 0.0
        else:
            raw = core.prop_two_n(p1, p2, alpha, power, alt, ratio)
            n1 = int(np.ceil(raw)) if raw is not None else 0
            n2 = int(np.ceil(n1 * ratio))
            n_total = n1 + n2
            pwr = core.prop_two_power(p1, p2, n1, alpha, alt, ratio) if n1 else 0.0
        expl = (f"Required n\u2081 = {n1}, n\u2082 = {n2} (N = {n_total}) for a "
                f"two-sample proportion test to detect p\u2081 = {p1:.3f} vs "
                f"p\u2082 = {p2:.3f} with \u03b1 = {alpha}, power = {power}, "
                f"method = {method}.")
        summary = {"Test": "Two-sample proportion", "n\u2081": n1, "n\u2082": n2,
                   "N": n_total, "p\u2081": p1, "p\u2082": p2, "Method": method,
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = abs(p2 - p1), "risk difference"
    else:
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1.0 + ratio))) if ratio > 0 else n_total // 2
        n2 = n_total - n1
        n_eff = n1
        if mode == "Post Hoc":
            if exact:
                pwr = core.fisher_exact_power(p1, p2, n1, n2, alpha) if n1 and n2 else 0.0
            else:
                pwr = core.prop_two_power(p1, p2, n_eff, alpha, alt, ratio) if n_eff > 0 else 0.0
            expl = (f"Post-hoc power for a two-sample proportion test "
                    f"with N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}), "
                    f"p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, \u03b1 = {alpha}, "
                    f"method = {method}.")
            summary = {"Test": "Two-sample proportion", "n\u2081": n1, "n\u2082": n2,
                       "N": n_total, "p\u2081": p1, "p\u2082": p2, "Method": method,
                       "\u03b1": alpha, "Power": round(float(pwr), 4)}
            effect, scale = abs(p2 - p1), "risk difference"
        elif mode == "Sensitivity":
            if exact:
                p2_min = _fisher_exact_p2(p1, p2, n1, n2, alpha, power) if n1 and n2 else None
            else:
                p2_min = core.prop_two_effect(n_eff, p1, alpha, power, alt, ratio) if n_eff > 0 else None
            pwr = power
            expl = (f"Min detectable difference for a two-sample proportion test "
                    f"with N = {n_total}, \u03b1 = {alpha}, power = {power}, "
                    f"ratio = {ratio:.2f}, method = {method}.")
            summary = {"Test": "Two-sample proportion", "n\u2081": n1, "n\u2082": n2,
                       "N": n_total, "p\u2081": p1,
                       "p\u2082 (min detectable)": round(p2_min, 4) if p2_min is not None else "\u2014",
                       "Method": method, "\u03b1": alpha, "Power": round(power, 4)}
            effect, scale = (abs(p2_min - p1) if p2_min is not None else None), "risk difference"
        else:  # Criterion
            if exact:
                alpha_req = _fisher_exact_alpha(p1, p2, n1, n2, power) if n1 and n2 else None
            else:
                alpha_req = core.prop_two_alpha(p1, p2, n_eff, power, alt, ratio) if n_eff > 0 else None
            pwr = power
            expl = (f"Required \u03b1 for a two-sample proportion test "
                    f"with N = {n_total}, p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, "
                    f"power = {power}, method = {method}.")
            summary = {"Test": "Two-sample proportion", "n\u2081": n1, "n\u2082": n2,
                       "N": n_total, "p\u2081": p1, "p\u2082": p2, "Method": method,
                       "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                       "Power": round(power, 4)}
            effect, scale = abs(p2 - p1), "risk difference"
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "two_prop", mode, n_total=n_total,
                        n_per_group=(n1, n2), effect=effect,
                        effect_scale=scale, alpha=alpha, target_power=power,
                        achieved_power=pwr,
                        assumptions=["independent groups",
                                     "exact conditional inference" if exact else "normal approximation"])


_t("two_prop", label="Two-Sample Proportion Test",
   params=[{"name": "prop1", "label": "Proportion group 1", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "prop2", "label": "Proportion group 2", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT,
           {"name": "ratio", "label": "Allocation ratio n\u2082/n\u2081",
            "kind": "number", "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           {"name": "method", "label": "Method", "kind": "select",
            "default": "Normal approximation", "options": [
                {"value": "Normal approximation", "label": "Normal approximation"},
                {"value": "Exact (Fisher)", "label": "Exact (Fisher, two-sided)"},
            ], "help": "Exact enumerates every 2x2 table for the two-sided Fisher test; it can take several seconds at large n."},
           _DROPOUT], compute=_two_prop)


# ── 6. One-way ANOVA ──────────────────────────────────────────────────────

def _anova(mode, p):
    f_eff, alpha, power = p["effect_size"], p["alpha"], p["power"]
    k = p["k_groups"]
    if mode == "A Priori":
        raw_total = core.anova_n_for_power(f_eff, k, alpha, power)
        n_per = int(np.ceil(raw_total / k)) if raw_total is not None else 0
        n_total = n_per * k
        pwr = core.anova_power(f_eff, n_total, k, alpha) if n_total > k else 0.0
        expl = (f"Required n = {n_per} per group ({k} groups, N = {n_total}) for one-way ANOVA "
                f"to detect Cohen\u2019s f = {f_eff:.3f} with \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "One-way ANOVA", "Groups (k)": k,
                   "Per group (n)": n_per, "N": n_total,
                   "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
        effect = f_eff
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.anova_power(f_eff, n_total, k, alpha) if n_total > k else 0.0
        expl = (f"Post-hoc power for one-way ANOVA with {k} groups, "
                f"N = {n_total}, f = {f_eff:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "One-way ANOVA", "Groups (k)": k,
                   "Per group (n)": round(n_total / k, 1), "N": n_total,
                   "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
        effect = f_eff
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        f_min = core.anova_effect(n_total, k, alpha, power) if n_total > k else None
        pwr = power
        expl = (f"Min detectable Cohen\u2019s f for one-way ANOVA with {k} groups, "
                f"N = {n_total}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "One-way ANOVA", "Groups (k)": k,
                   "Per group (n)": round(n_total / k, 1), "N": n_total,
                   "f (min detectable)": round(float(f_min), 4) if f_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = f_min
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.anova_alpha(f_eff, n_total, k, power) if n_total > k else None
        pwr = power
        expl = (f"Required \u03b1 for one-way ANOVA with {k} groups, "
                f"N = {n_total}, f = {f_eff:.3f}, power = {power}.")
        summary = {"Test": "One-way ANOVA", "Groups (k)": k,
                   "Per group (n)": round(n_total / k, 1), "N": n_total,
                   "Cohen\u2019s f": round(f_eff, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = f_eff
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "anova", mode, n_total=n_total,
                        n_per_group=(n_total / k,), effect=effect,
                        effect_scale="f", alpha=alpha, target_power=power,
                        achieved_power=pwr,
                        assumptions=["independent groups", "approximately normal data",
                                     "equal variances"])


_t("anova", label="One-Way ANOVA",
   params=[_EFFECT_F, {"name": "k_groups", "label": "Number of groups (k)",
                        "kind": "number", "default": 3, "min": 2, "max": 50, "step": 1},
           _N, _ALPHA, _POWER, _DROPOUT], compute=_anova)


# ── 7. Correlation ────────────────────────────────────────────────────────

def _correlation(mode, p):
    r = p["effect_size"]
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    if mode == "A Priori":
        raw = core.correlation_n_for_power(r, alpha, power, alt)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.correlation_power(r, n, alpha, alt) if n > 3 else 0.0
        expl = (f"Required n for a correlation test to detect r = {r:.3f} "
                f"with \u03b1 = {alpha}, power = {power} (Fisher's z transformation).")
        summary = {"Test": "Correlation (Pearson r)", "n": n, "r": round(r, 4),
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = r
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.correlation_power(r, n, alpha, alt) if n > 3 else 0.0
        expl = (f"Post-hoc power for correlation test with n = {n}, "
                f"r = {r:.3f}, \u03b1 = {alpha} (Fisher's z).")
        summary = {"Test": "Correlation (Pearson r)", "n": n, "r": round(r, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
        effect = r
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        r_min = core.correlation_effect(n, alpha, power, alt) if n > 3 else None
        pwr = power
        expl = (f"Min detectable r for correlation test with n = {n}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Correlation (Pearson r)", "n": n,
                   "r (min detectable)": round(r_min, 4) if r_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = r_min
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.correlation_alpha(r, n, power, alt) if n > 3 else None
        pwr = power
        expl = (f"Required \u03b1 for correlation test with n = {n}, "
                f"r = {r:.3f}, power = {power}.")
        summary = {"Test": "Correlation (Pearson r)", "n": n, "r": round(r, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = r
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "correlation", mode, n_total=n, effect=effect,
                        effect_scale="r", alpha=alpha, target_power=power,
                        achieved_power=pwr,
                        assumptions=["independent observations", "bivariate normality",
                                     "Fisher z approximation"])


_t("correlation", label="Correlation (Pearson r)",
   params=[{"name": "effect_size", "label": "Expected |r|", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT, _DROPOUT], compute=_correlation)


# ── 8. Regression R\u00b2 ──────────────────────────────────────────────────

def _regression(mode, p):
    r2 = p["effect_size"]
    k = p["k_predictors"]
    alpha, power = p["alpha"], p["power"]
    f2 = r2 / (1 - r2) if r2 < 1 else 0
    if mode == "A Priori":
        raw = core.regression_n_for_power(r2, k, alpha, power)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.regression_power(r2, n, k, alpha) if n > k + 1 else 0.0
        expl = (f"Required n for multiple regression with {k} predictor(s) "
                f"to detect R\u00b2 = {r2:.3f} (f\u00b2 = {f2:.4f}) with \u03b1 = {alpha}, "
                f"power = {power} (non-central F).")
        summary = {"Test": "Multiple Regression", "n": n, "Predictors (k)": k,
                   "R\u00b2": round(r2, 4), "f\u00b2": round(f2, 4),
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = r2
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.regression_power(r2, n, k, alpha)
        expl = (f"Post-hoc power for multiple regression with {k} predictor(s), "
                f"n = {n}, R\u00b2 = {r2:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Multiple Regression", "n": n, "Predictors (k)": k,
                   "R\u00b2": round(r2, 4), "f\u00b2": round(f2, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
        effect = r2
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        r2_min = core.regression_effect(n, k, alpha, power) if n > k + 1 else None
        f2_min = r2_min / (1 - r2_min) if r2_min is not None else None
        pwr = power
        expl = (f"Min detectable R\u00b2 for multiple regression with {k} predictor(s), "
                f"n = {n}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Multiple Regression", "n": n, "Predictors (k)": k,
                   "R\u00b2 (min detectable)": round(r2_min, 4) if r2_min is not None else "\u2014",
                   "f\u00b2 (min detectable)": round(f2_min, 4) if f2_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = r2_min
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.regression_alpha(r2, n, k, power) if n > k + 1 else None
        pwr = power
        expl = (f"Required \u03b1 for multiple regression with {k} predictor(s), "
                f"n = {n}, R\u00b2 = {r2:.3f}, power = {power}.")
        summary = {"Test": "Multiple Regression", "n": n, "Predictors (k)": k,
                   "R\u00b2": round(r2, 4), "f\u00b2": round(f2, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = r2
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "regression", mode, n_total=n, effect=effect,
                        effect_scale="R2", alpha=alpha, target_power=power,
                        achieved_power=pwr,
                        assumptions=["independent observations", "linear model",
                                     "fixed predictors"])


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
        "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
        "Power": round(power, 4),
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
    w, alpha, power = p["effect_size"], p["alpha"], p["power"]
    df = p["df"]
    if mode == "A Priori":
        raw = core.chi2_n_for_power(w, df, alpha, power)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.chi2_power(w, df, n, alpha) if n else 0.0
        expl = (f"Required N = {n} for chi-square GOF (df = {df}) "
                f"to detect w = {w:.3f} with \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Chi-square GOF", "N": n, "df": df,
                   "Effect size (w)": round(w, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
        effect = w
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.chi2_power(w, df, n, alpha)
        expl = (f"Post-hoc power for chi-square GOF with N = {n}, df = {df}, "
                f"w = {w:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Chi-square GOF", "N": n, "df": df,
                   "Effect size (w)": round(w, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
        effect = w
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        w_min = core.chi2_effect(n, df, alpha, power) if n > df else None
        pwr = power
        expl = (f"Min detectable w for chi-square GOF with N = {n}, df = {df}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Chi-square GOF", "N": n, "df": df,
                   "w (min detectable)": round(float(w_min), 4) if w_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = w_min
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.chi2_alpha(w, df, n, power) if n > df else None
        pwr = power
        expl = (f"Required \u03b1 for chi-square GOF with N = {n}, df = {df}, "
                f"w = {w:.3f}, power = {power}.")
        summary = {"Test": "Chi-square GOF", "N": n, "df": df,
                   "Effect size (w)": round(w, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = w
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "chisq", mode, n_total=n, effect=effect,
                        effect_scale="w", alpha=alpha, target_power=power,
                        achieved_power=pwr,
                        assumptions=["independent observations", "multinomial sampling"])


_t("chisq", label="Chi-Square Goodness-of-Fit",
   params=[{"name": "effect_size", "label": "Effect size (w)", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 2.0, "step": 0.01},
           {"name": "df", "label": "Degrees of freedom", "kind": "number",
            "default": 2, "min": 1, "max": 100, "step": 1},
           _N, _ALPHA, _POWER, _DROPOUT], compute=_chisq)


# ── 11. Mann-Whitney U ───────────────────────────────────────────────────

def _mannwhitney(mode, p):
    p_prob = p["effect_size"]
    if not (0.5 < p_prob < 1):
        raise ValueError(
            "Pr(X \u00bb Y) must be STRICTLY greater than 0.5 and less than 1. "
            "Pr(X \u00bb Y) = 0.5 means the two groups are stochastically equal "
            "(no effect to detect). Enter a value such as 0.6\u20130.9."
        )
    are = p.get("are", 0.86)
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    if mode == "A Priori":
        raw = core.mw_n_total(p_prob, alpha, power, are, alt)
        n_per = max(int(np.ceil((raw or 0) / 2)), 2)
        n_total = 2 * n_per
        pwr = core.mw_power(p_prob, n_total, alpha, are, alt)
        expl = (f"Required n per group for Mann-Whitney U (Pr(x>y) = {p_prob:.3f}) "
                f"with \u03b1 = {alpha}, power = {power}, ARE = {are:.3f}.")
        summary = {"Test": "Mann-Whitney U", "n per group": n_per, "N": n_total,
                   "Pr(x>y)": round(p_prob, 4), "ARE": round(are, 4),
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = p_prob
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.mw_power(p_prob, n_total, alpha, are, alt)
        expl = (f"Post-hoc power for Mann-Whitney U with N = {n_total}, "
                f"Pr(x>y) = {p_prob:.3f}, \u03b1 = {alpha}, ARE = {are:.3f}.")
        summary = {"Test": "Mann-Whitney U", "n per group": round(n_total / 2, 1),
                   "N": n_total, "Pr(x>y)": round(p_prob, 4),
                   "ARE": round(are, 4), "\u03b1": alpha,
                   "Power": round(pwr, 4)}
        effect = p_prob
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        p_min = core.mw_effect(n_total, alpha, power, are, alt) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Pr(x>y) for Mann-Whitney U with N = {n_total}, "
                f"\u03b1 = {alpha}, power = {power}, ARE = {are:.3f}.")
        summary = {"Test": "Mann-Whitney U", "n per group": round(n_total / 2, 1),
                   "N": n_total,
                   "Pr(x>y) (min detectable)": round(p_min, 4) if p_min is not None else "\u2014",
                   "ARE": round(are, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
        effect = p_min
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.mw_alpha(p_prob, n_total, power, are, alt) if n_total > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for Mann-Whitney U with N = {n_total}, "
                f"Pr(x>y) = {p_prob:.3f}, power = {power}.")
        summary = {"Test": "Mann-Whitney U", "n per group": round(n_total / 2, 1),
                   "N": n_total, "Pr(x>y)": round(p_prob, 4),
                   "ARE": round(are, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = p_prob
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "mannwhitney", mode, n_total=n_total,
                        n_per_group=(n_total / 2.0,), effect=effect,
                        effect_scale="Pr(X>Y)", alpha=alpha,
                        target_power=power, achieved_power=pwr,
                        assumptions=["independent groups", "continuous outcome",
                                     f"ARE = {are:.3f}"])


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
    ev_frac = _logrank_event_fraction(p)
    if mode == "A Priori":
        num_events = core.logrank_events_for_power(log_hr, alpha, power, ratio) if abs(log_hr) > 1e-12 else 0.0
        n_total = int(np.ceil(num_events / ev_frac)) if ev_frac > 0 else 0
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n2 = n_total - n1
        pwr = core.logrank_power(log_hr, num_events, alpha, ratio)
        expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for log-rank test "
                f"to detect HR = {hr:.2f}; events needed: {int(np.ceil(num_events))}, "
                f"event fraction = {ev_frac:.2f}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Log-rank test", "N": n_total,
                   "n\u2081": n1, "n\u2082": n2,
                   "Events": int(np.ceil(num_events)), "HR": round(hr, 3),
                   "Event fraction": round(ev_frac, 4), "Method": method,
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = hr, "HR"
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_frac
        pwr = core.logrank_power(log_hr, n_events, alpha, ratio)
        expl = (f"Post-hoc power for log-rank test with N = {n_total}, "
                f"HR = {hr:.2f}, events = {int(n_events)}, \u03b1 = {alpha}.")
        summary = {"Test": "Log-rank test", "N": n_total, "Events": int(n_events),
                   "HR": round(hr, 3), "Event fraction": round(ev_frac, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
        effect, scale = hr, "HR"
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_frac
        hr_min = None
        if n_events > 0 and ratio > 0:
            zsum = norm.ppf(1 - alpha / 2) + norm.ppf(power)
            log_hr_min = zsum * (1 + ratio) / np.sqrt(n_events * ratio)
            hr_min = float(np.exp(log_hr_min))
        pwr = power
        expl = (f"Min detectable HR for log-rank test with N = {n_total}, "
                f"events = {int(n_events)}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Log-rank test", "N": n_total, "Events": int(n_events),
                   "HR (min detectable)": round(hr_min, 4) if hr_min else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = hr_min, "HR"
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_frac
        ncp = _logrank_ncp(log_hr, n_events, ratio)
        alpha_req = None
        if ncp > 0:
            alpha_req = 2 * norm.cdf(-(ncp - norm.ppf(power)))
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        pwr = power
        expl = (f"Required \u03b1 for log-rank test with N = {n_total}, "
                f"HR = {hr:.2f}, power = {power}.")
        summary = {"Test": "Log-rank test", "N": n_total,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect, scale = hr, "HR"
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "logrank", mode, n_total=n_total,
                        n_events=summary.get("Events"),
                        effect=effect, effect_scale=scale, alpha=alpha,
                        target_power=power, achieved_power=pwr,
                        assumptions=["proportional hazards", "non-informative censoring"])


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
           _N, _ALPHA, _POWER], compute=_logrank)


# ── 13. Cox regression ────────────────────────────────────────────────────

def _cox(mode, p):
    hr, k, sd_x = p["hr"], p["k"], p["sd_x"]
    r2_x, ev_rate = p["r2_x"], p["event_rate"]
    alpha, power = p["alpha"], p["power"]
    log_hr = np.log(hr)
    if mode == "A Priori":
        n_events = core.cox_events_for_power(log_hr, sd_x, r2_x, alpha, power)
        n_events = max(n_events, 10 * k)
        n_total = int(np.ceil(n_events / ev_rate)) if ev_rate > 0 else 0
        pwr = core.cox_power(log_hr, n_events, sd_x, r2_x, alpha)
        expl = (f"Required N = {n_total} for Cox regression with {k} predictor(s) "
                f"to detect HR = {hr:.2f} (SD = {sd_x:.1f}, R\u00b2 = {r2_x:.2f}) "
                f"with \u03b1 = {alpha}, power = {power}, event rate = {ev_rate:.2f}. "
                f"Events needed: {int(np.ceil(n_events))}.")
        summary = {"Test": "Cox Regression", "N": n_total, "Events": int(np.ceil(n_events)),
                   "HR": round(hr, 3), "Predictors": k, "Event rate": round(ev_rate, 3),
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = hr, "HR"
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_rate
        pwr = core.cox_power(log_hr, n_events, sd_x, r2_x, alpha)
        expl = (f"Post-hoc power for Cox regression with N = {n_total}, "
                f"HR = {hr:.2f}, events = {int(n_events)}, \u03b1 = {alpha}.")
        summary = {"Test": "Cox Regression", "N": n_total, "Events": int(n_events),
                   "HR": round(hr, 3), "\u03b1": alpha, "Power": round(float(pwr), 4)}
        effect, scale = hr, "HR"
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_rate
        hr_min = None
        if n_events > 0 and sd_x > 0:
            z_req = norm.ppf(1 - alpha / 2) + norm.ppf(power)
            hr_min = np.exp(z_req / (sd_x * np.sqrt(n_events * (1 - r2_x))))
        pwr = power
        expl = (f"Min detectable HR for Cox regression with N = {n_total}, "
                f"events = {int(n_events)}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Cox Regression", "N": n_total, "Events": int(n_events),
                   "HR (min detectable)": round(hr_min, 4) if hr_min else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = hr_min, "HR"
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_events = n_total * ev_rate
        ncp = core.cox_power(log_hr, n_events, sd_x, r2_x, alpha)
        # invert power = Phi(ncp - z_{1-alpha/2}) for alpha
        alpha_req = None
        denom = sd_x * abs(log_hr) * np.sqrt(max(n_events * (1 - r2_x), 1e-12))
        if denom > 0:
            z_a = denom - norm.ppf(power)
            alpha_req = 2 * norm.cdf(-z_a)
            alpha_req = max(min(alpha_req, 0.5), 1e-6)
        pwr = power
        expl = (f"Required \u03b1 for Cox regression with N = {n_total}, "
                f"HR = {hr:.2f}, power = {power}.")
        summary = {"Test": "Cox Regression", "N": n_total,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect, scale = hr, "HR"
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "cox", mode, n_total=n_total,
                        n_events=summary.get("Events"),
                        effect=effect, effect_scale=scale, alpha=alpha,
                        target_power=power, achieved_power=pwr,
                        assumptions=["proportional hazards", "independent censoring"])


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
           _N, _ALPHA, _POWER], compute=_cox)


# ── 14. Equivalence / TOST ────────────────────────────────────────────────

def _equiv(mode, p):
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
                n2 = n_total - n1
                alpha_req = None
                if n1 > 0:
                    alpha_req = _solve_alpha_power(
                        lambda a: _tost_power("Proportion", p1_eq - p2_eq, margin,
                                              p1_eq, p2_eq, 1.0, n1, n2, a),
                        power)
                expl = (f"Required \u03b1 for TOST with N = {n_total}, "
                        f"margin = {margin:.2f}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST, Proportion)", "N": n_total,
                    "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                    "Power": round(power, 4),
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
                n2 = n_total - n1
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
                n2 = n_total - n1
                alpha_req = None
                if n1 > 0:
                    alpha_req = _solve_alpha_power(
                        lambda a: _tost_power("Mean", exp_diff, margin,
                                              0.0, 0.0, sd, n1, n2, a),
                        power)
                expl = (f"Required \u03b1 for TOST with N = {n_total}, "
                        f"margin = {margin:.2f}, power = {power}.")
                return _pack(mode, expl, None, {
                    "Test": "Equivalence (TOST)", "N": n_total,
                    "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                    "Power": round(power, 4),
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
           _N, _ALPHA, _POWER,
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
        n_total = p.get("n_total", 0)
        n_adj = max(int(np.ceil(n_total / k)), 2) if n_total > 0 else 0
        power_out = _rm_power(f_eff, k, m, rho, eps, n_adj, alpha) if n_adj else 0.0
        expl = (f"Post-hoc power for RM-ANOVA with {k} groups, "
                f"n = {n_adj}/group (N = {n_total}), f = {f_eff:.3f}, \u03b1 = {alpha}.")
        summary = {
            "Test": "Repeated-Measures ANOVA", "Groups": k, "Measurements": m,
            "Per group (n)": n_adj, "N": n_total,
            "\u03c1": round(rho, 3), "\u03b5": round(eps, 3),
            "Cohen\u2019s f": round(f_eff, 4), "\u03b1": alpha,
            "Power": round(power_out, 4),
        }
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_adj = max(int(np.ceil(n_total / k)), 2) if n_total > 0 else 0
        f_min = _solve_rm_f(k, m, rho, eps, n_adj, alpha, power) if n_adj else None
        power_out = power
        expl = (f"Min detectable Cohen\u2019s f for RM-ANOVA with {k} groups, "
                f"n = {n_adj}/group, \u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "Repeated-Measures ANOVA", "Groups": k, "Measurements": m,
            "Per group (n)": n_adj, "N": n_total,
            "f (min detectable)": round(f_min, 4) if f_min else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        }
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_adj = max(int(np.ceil(n_total / k)), 2) if n_total > 0 else 0
        alpha_req = _solve_rm_alpha(f_eff, k, m, rho, eps, n_adj, power) if n_adj else None
        power_out = power
        expl = (f"Required \u03b1 for RM-ANOVA with {k} groups, "
                f"n = {n_adj}/group, f = {f_eff:.3f}, power = {power}.")
        summary = {
            "Test": "Repeated-Measures ANOVA", "Groups": k,
            "Per group (n)": n_adj, "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
            "Power": round(power, 4),
        }
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "rm_anova", mode, n_total=n_total,
        n_per_group=(n_total / k,) if n_total else None,
        effect=f_eff, effect_scale="f", alpha=alpha,
        target_power=power, achieved_power=power_out,
        assumptions=["repeated measures", f"rho = {rho:.2f}",
                     f"epsilon = {eps:.2f}"])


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
           _N, _ALPHA, _POWER, _DROPOUT], compute=_rm_anova)


# ── 16. Two-way ANOVA ─────────────────────────────────────────────────────

def _twoway_anova(mode, p):
    alpha, power = p["alpha"], p["power"]
    rows, cols = p["rows"], p["cols"]
    cells = rows * cols
    focus = p["focus"]
    if focus == "A":
        f_use, df1 = p["f_a"], rows - 1
    elif focus == "B":
        f_use, df1 = p["f_b"], cols - 1
    else:
        f_use, df1 = p["f_ab"], (rows - 1) * (cols - 1)
    if mode == "A Priori":
        from scipy.optimize import brentq
        try:
            n_raw = brentq(
                lambda total: (_f_power(df1, total - cells, f_use ** 2 * total, alpha)
                               if total > cells else -1.0) - power,
                cells + 2, 1_000_000)
            n_cell = int(np.ceil(n_raw / cells))
        except Exception:
            n_cell = 0
        n_total = n_cell * cells
        expl = (f"Required n = {n_cell} per cell ({rows}\u00d7{cols} design, "
                f"N = {n_total}) for two-way ANOVA focus on {focus}, "
                f"Cohen\u2019s f = {f_use:.3f}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
                   "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
                   "Cohen\u2019s f": round(f_use, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_cell = round(n_total / cells, 1) if n_total else 0
        pwr = _f_power(df1, n_total - cells, f_use ** 2 * n_total, alpha) if n_total > cells else 0.0
        expl = (f"Post-hoc power for two-way ANOVA ({rows}\u00d7{cols}), "
                f"N = {n_total}, focus = {focus}, f = {f_use:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
                   "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
                   "Cohen\u2019s f": round(f_use, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_cell = round(n_total / cells, 1) if n_total else 0
        f_min = None
        if n_total > cells:
            from scipy.optimize import brentq
            try:
                f_min = brentq(
                    lambda f: _f_power(df1, n_total - cells, f ** 2 * n_total, alpha) - power,
                    0.0001, 5.0)
            except Exception:
                f_min = None
        expl = (f"Min detectable Cohen\u2019s f for two-way ANOVA ({rows}\u00d7{cols}), "
                f"N = {n_total}, focus = {focus}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
                   "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
                   "f (min detectable)": round(float(f_min), 4) if f_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_cell = round(n_total / cells, 1) if n_total else 0
        alpha_req = None
        if n_total > cells:
            alpha_req = _solve_alpha_power(
                lambda a: _f_power(df1, n_total - cells, f_use ** 2 * n_total, a),
                power)
        expl = (f"Required \u03b1 for two-way ANOVA ({rows}\u00d7{cols}), "
                f"N = {n_total}, focus = {focus}, f = {f_use:.3f}, power = {power}.")
        summary = {"Test": "Two-Way ANOVA", "Design": f"{rows}\u00d7{cols}",
                   "Focus": focus, "Per cell (n)": n_cell, "N": n_total,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    return _pack(mode, expl, None, summary)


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
           _N, _ALPHA, _POWER, _DROPOUT], compute=_twoway_anova)


# ── 17. ROC / AUC ────────────────────────────────────────────────────────

def _roc_auc(mode, p):
    auc, null_auc = p["auc"], p["null_auc"]
    ratio = p.get("ratio", 1.0)
    alpha, power = p["alpha"], p["power"]
    if mode == "A Priori":
        raw = core.roc_n_for_power(auc, null_auc, ratio, alpha, power)
        n_total = int(np.ceil(raw)) if raw is not None else 0
        n_cases = int(np.ceil(n_total / (1.0 + ratio))) if n_total else 0
        n_controls = max(n_total - n_cases, 0)
        pwr = core.roc_power(auc, null_auc, ratio, n_total, alpha) if n_total else 0.0
        expl = (f"Required N = {n_total} (cases = {n_cases}, controls = {n_controls}) for "
                f"ROC/AUC to detect AUC = {auc:.3f} (null = {null_auc:.1f}) "
                f"with case:control ratio = {ratio:.2f}, \u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "ROC / AUC", "Cases": n_cases, "Controls": n_controls,
            "N": n_total, "AUC": round(auc, 4), "Null AUC": null_auc,
            "\u03b1": alpha, "Power": round(power, 4),
        }
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.roc_power(auc, null_auc, ratio, n_total, alpha) if n_total else 0.0
        n_cases = int(np.ceil(n_total / (1.0 + ratio))) if n_total else 0
        expl = (f"Post-hoc power for ROC/AUC with N = {n_total}, "
                f"AUC = {auc:.3f}, \u03b1 = {alpha}.")
        summary = {
            "Test": "ROC / AUC", "N": n_total, "AUC": round(auc, 4),
            "Cases": n_cases, "Controls": max(n_total - n_cases, 0),
            "\u03b1": alpha, "Power": round(float(pwr), 4),
        }
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        auc_min = core.roc_effect(
            n_total, null_auc, ratio, alpha, power) if n_total else None
        pwr = power
        expl = (f"Min detectable AUC for ROC analysis with N = {n_total}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "ROC / AUC", "N": n_total,
            "AUC (min detectable)": round(auc_min, 4) if auc_min is not None else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        }
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.roc_alpha(
            auc, null_auc, ratio, n_total, power) if n_total else None
        pwr = power
        expl = (f"Required \u03b1 for ROC/AUC with N = {n_total}, "
                f"AUC = {auc:.3f}, power = {power}.")
        summary = {
            "Test": "ROC / AUC", "N": n_total,
            "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
            "Power": round(power, 4),
        }
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "roc_auc", mode, n_total=n_total,
        effect=auc, effect_scale="AUC", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["binormal ROC model", f"case:control ratio = {ratio:.2f}"])


_t("roc_auc", label="ROC / AUC Analysis",
   params=[{"name": "auc", "label": "Expected AUC", "kind": "number",
            "default": 0.75, "min": 0.501, "max": 0.999, "step": 0.01},
           {"name": "null_auc", "label": "Null AUC", "kind": "number",
            "default": 0.5, "min": 0.5, "max": 0.9, "step": 0.01},
           {"name": "ratio", "label": "Controls / Cases ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _N, _ALPHA, _POWER], compute=_roc_auc)


def _roc_compare(mode, p):
    a1, a2, r = p["auc"], p["auc2"], p.get("r", 0.0)
    ratio, alpha, power = p.get("ratio", 1.0), p["alpha"], p["power"]
    if mode == "A Priori":
        raw = core.roc_compare_n(a1, a2, r, ratio, alpha, power)
        n_cases = int(np.ceil(raw)) if raw is not None else 0
        n_total = int(np.ceil(n_cases * (1 + ratio)))
        pwr = core.roc_compare_power(a1, a2, r, ratio, n_cases, alpha) if n_cases else 0.0
        expl = (f"Required N = {n_total} ({n_cases} cases, {n_total - n_cases} controls) to detect AUC "
                f"{a1:.3f} vs {a2:.3f} (correlation r = {r:.2f}), α = {alpha}, power = {power}.")
    else:
        n_total = p.get("n_total", 0) or 0
        n_cases = n_total / (1 + ratio)
        pwr = core.roc_compare_power(a1, a2, r, ratio, n_cases, alpha)
        expl = (f"Power to detect AUC {a1:.3f} vs {a2:.3f} with N = {n_total} (r = {r:.2f}), α = {alpha}: "
                f"{pwr:.1%}." + ("" if mode == "Post Hoc" else " Only a priori and post hoc are available for this "
                                 "comparison; this is the post hoc power."))
    summary = {"Test": "Two ROC curves (AUC difference)", "AUC 1": a1, "AUC 2": a2, "r": r, "N": n_total,
               "α": alpha, "Power": round(float(pwr), 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "roc_compare", mode, n_total=n_total, effect=abs(a1 - a2), effect_scale="ΔAUC",
                        alpha=alpha, target_power=power, achieved_power=pwr,
                        assumptions=["binormal ROC model (Obuchowski & McClish 1997)",
                                     f"correlation between the AUCs r = {r:.2f}"])


_t("roc_compare", label="ROC: Compare Two AUCs",
   params=[{"name": "auc", "label": "AUC of test 1", "kind": "number", "default": 0.75, "min": 0.501,
            "max": 0.999, "step": 0.01},
           {"name": "auc2", "label": "AUC of test 2", "kind": "number", "default": 0.85, "min": 0.501,
            "max": 0.999, "step": 0.01},
           {"name": "r", "label": "Correlation between the AUCs (0 = different patients)", "kind": "number",
            "default": 0.5, "min": 0.0, "max": 0.95, "step": 0.05},
           {"name": "ratio", "label": "Controls / Cases ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           _N, _ALPHA, _POWER], compute=_roc_compare)


def acceptance_pa(n, c, p):
    """Probability of accepting a lot with defect rate p under a single sampling plan
    (inspect n, accept when at most c are defective); binomial (large-lot) model."""
    from scipy import stats as _st
    return float(_st.binom.cdf(c, int(n), p))


def acceptance_plan(aql, ltpd, alpha, beta, c_max=200):
    """Smallest single sampling plan (n, c) with P(accept | AQL) >= 1 - α and
    P(accept | LTPD) <= β. For each c, n is the smallest meeting the consumer's
    risk; the first c whose n also meets the producer's risk is returned."""
    for c in range(c_max + 1):
        lo, hi = c + 1, c + 1
        while acceptance_pa(hi, c, ltpd) > beta:
            hi *= 2
            if hi > 10_000_000:
                return None
        while lo < hi:
            mid = (lo + hi) // 2
            if acceptance_pa(mid, c, ltpd) <= beta:
                hi = mid
            else:
                lo = mid + 1
        if acceptance_pa(lo, c, aql) >= 1 - alpha:
            return lo, c
    return None


def _acceptance(mode, p):
    aql, ltpd = p["aql"], p["ltpd"]
    alpha, power = p["alpha"], p["power"]
    beta = 1 - power
    warn = []
    if not 0 < aql < ltpd < 1:
        res = _pack(mode, "The acceptable quality level must be below the lot tolerance percent defective.",
                    None, {"AQL": aql, "LTPD": ltpd})
        return _attach_meta(res, "acceptance", mode, n_total=0, effect=ltpd - aql, effect_scale="LTPD − AQL",
                            alpha=alpha, target_power=power, achieved_power=0.0, status="error")
    if mode == "A Priori":
        plan = acceptance_plan(aql, ltpd, alpha, beta)
        if plan is None:
            n, c = 0, 0
            warn.append("No plan with an acceptance number up to 200 meets both risks.")
        else:
            n, c = plan
        expl = (f"Inspect n = {n} items per lot and accept the lot when at most c = {c} are defective. "
                f"A lot at the AQL ({aql:.2%}) is accepted with probability {acceptance_pa(n, c, aql):.1%} "
                f"(producer's risk ≤ {alpha:.0%}); a lot at the LTPD ({ltpd:.2%}) with probability "
                f"{acceptance_pa(n, c, ltpd):.1%} (consumer's risk ≤ {beta:.0%}).")
    else:
        n = int(p.get("n_total", 0) or 0)
        c = int(p.get("c", -1))
        if c < 0:
            c = next((cc for cc in range(n + 1) if acceptance_pa(n, cc, aql) >= 1 - alpha), n)
        expl = (f"With n = {n} and c = {c}: P(accept) = {acceptance_pa(n, c, aql):.1%} at the AQL and "
                f"{acceptance_pa(n, c, ltpd):.1%} at the LTPD, so the plan rejects a lot at the LTPD with "
                f"probability {1 - acceptance_pa(n, c, ltpd):.1%}."
                + ("" if mode == "Post Hoc" else " Only a priori and post hoc apply to a sampling plan; "
                                                 "this is the post hoc evaluation."))
    pwr = 1 - acceptance_pa(n, c, ltpd) if n else 0.0
    pa_aql = acceptance_pa(n, c, aql) if n else 0.0
    summary = {"Test": "Single sampling plan (binomial)", "AQL": aql, "LTPD": ltpd, "n": n,
               "Acceptance number (c)": c, "P(accept | AQL)": round(pa_aql, 4),
               "Producer's risk (α)": round(1 - pa_aql, 4), "Consumer's risk (β)": round(1 - pwr, 4),
               "Power": round(float(pwr), 4)}
    res = _pack(mode, expl, r"P_a(p) = \sum_{d=0}^{c} \binom{n}{d} p^d (1-p)^{n-d}", summary)
    if n:
        import plotly.graph_objects as _go
        grid = np.linspace(0, min(1.0, ltpd * 2.5), 101)
        fig = _go.Figure(_go.Scatter(x=grid, y=[acceptance_pa(n, c, q) for q in grid], mode="lines",
                                     name="P(accept)", line=dict(color="#4da3ff")))
        for q, nm in ((aql, "AQL"), (ltpd, "LTPD")):
            fig.add_vline(x=q, line_dash="dot", annotation_text=nm)
        fig.update_layout(template="plotly_dark", height=340, xaxis_title="Lot fraction defective",
                          yaxis_title="Probability of acceptance", xaxis_tickformat=".1%",
                          title=f"Operating characteristic curve (n = {n}, c = {c})")
        res["blocks"].append(figure("OC curve", fig))
    for w in warn:
        res["blocks"].append(warning(w))
    return _attach_meta(res, "acceptance", mode, n_total=n, effect=ltpd - aql, effect_scale="LTPD − AQL",
                        alpha=alpha, target_power=power, achieved_power=pwr,
                        assumptions=["binomial model: lots much larger than the sample (n ≤ 10% of the lot)",
                                     "α = producer's risk at the AQL; power = 1 − consumer's risk at the LTPD"])


_t("acceptance", label="Acceptance Sampling Plan (AQL / LTPD)",
   params=[{"name": "aql", "label": "Acceptable quality level (fraction defective)", "kind": "number",
            "default": 0.01, "min": 0.0001, "max": 0.5, "step": 0.001},
           {"name": "ltpd", "label": "Lot tolerance percent defective (fraction)", "kind": "number",
            "default": 0.06, "min": 0.0002, "max": 0.9, "step": 0.005},
           {"name": "c", "label": "Acceptance number for post hoc (−1 = smallest that meets α)", "kind": "number",
            "default": -1, "min": -1, "max": 1000, "step": 1},
           _N, _ALPHA, _POWER], compute=_acceptance)


# ── 18. Kappa ─────────────────────────────────────────────────────────────

def _kappa(mode, p):
    kappa, null_kappa = p["kappa"], p["null_kappa"]
    raters, cats = p["raters"], p["categories"]
    alpha, power = p["alpha"], p["power"]
    if null_kappa <= 0:
        raise ValueError(
            "Null kappa must be greater than 0 for the current variance "
            "approximation. Enter a positive chance-corrected value (e.g. 0.2)."
        )
    if mode == "A Priori":
        raw = core.kappa_n_for_power(kappa, null_kappa, alpha, power)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.kappa_power(kappa, null_kappa, n, alpha) if n else 0.0
        expl = (f"Required N = {n} for Cohen\u2019s \u03ba with {raters} rater(s), "
                f"{cats} categories, expected \u03ba = {kappa:.3f}, null \u03ba = {null_kappa:.2f}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "Cohen\u2019s Kappa", "N": n, "Raters": raters, "Categories": cats,
            "\u03ba": round(kappa, 4), "Null \u03ba": round(null_kappa, 4),
            "\u03b1": alpha, "Power": round(power, 4),
        }
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.kappa_power(kappa, null_kappa, n, alpha) if n else 0.0
        expl = (f"Post-hoc power for Cohen\u2019s \u03ba with N = {n}, "
                f"\u03ba = {kappa:.3f}, null \u03ba = {null_kappa:.2f}, \u03b1 = {alpha}.")
        summary = {
            "Test": "Cohen\u2019s Kappa", "N": n, "Raters": raters, "Categories": cats,
            "\u03ba": round(kappa, 4), "Null \u03ba": round(null_kappa, 4),
            "\u03b1": alpha, "Power": round(float(pwr), 4),
        }
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        kappa_min = core.kappa_effect(n, null_kappa, alpha, power) if n else None
        pwr = power
        expl = (f"Min detectable \u03ba for Cohen\u2019s \u03ba with N = {n}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "Cohen\u2019s Kappa", "N": n, "Raters": raters, "Categories": cats,
            "\u03ba (min detectable)": round(kappa_min, 4) if kappa_min is not None else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        }
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.kappa_alpha(kappa, null_kappa, n, power) if n else None
        pwr = power
        expl = (f"Required \u03b1 for Cohen\u2019s \u03ba with N = {n}, "
                f"\u03ba = {kappa:.3f}, power = {power}.")
        summary = {
            "Test": "Cohen\u2019s Kappa", "N": n,
            "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
            "Power": round(power, 4),
        }
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "kappa", mode, n_total=n,
        effect=kappa, effect_scale="\u03ba", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["simplified variance approximation",
                     f"null kappa = {null_kappa:.2f}"])


_t("kappa", label="Cohen\u2019s Kappa (Agreement)",
   params=[{"name": "kappa", "label": "Expected \u03ba", "kind": "number",
            "default": 0.7, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "null_kappa", "label": "Null \u03ba\u2080", "kind": "number",
            "default": 0.2, "min": 0.01, "max": 0.5, "step": 0.01,
            "help": "Chance-corrected agreement under H\u2080. Must be > 0 for this approximation."},
           {"name": "raters", "label": "Number of raters", "kind": "number",
            "default": 2, "min": 2, "max": 20, "step": 1},
           {"name": "categories", "label": "Number of categories", "kind": "number",
            "default": 3, "min": 2, "max": 20, "step": 1},
           _N, _ALPHA, _POWER], compute=_kappa)


# ── 19. Cluster RCT ───────────────────────────────────────────────────────

def _cluster_rct(mode, p):
    d, alpha, power = p["effect_size"], p["alpha"], p["power"]
    icc, cm = p["icc"], p["cluster_size"]
    ratio = p.get("ratio", 1.0)
    alt = p.get("alternative", "two-sided")
    deff = 1 + (cm - 1) * icc
    c1 = c2 = 0
    if mode == "A Priori":
        clusters = core.cluster_n_for_power(d, icc, cm, ratio, alpha, power, alt)
        c1, c2 = clusters if clusters is not None else (0, 0)
        n_total = (c1 + c2) * cm
        pwr = core.cluster_power(d, n_total, icc, cm, ratio, alpha, alt) if n_total else 0.0
        expl = (f"Required N = {n_total} ({c1}+{c2} clusters, m = {cm}, ICC = {icc:.3f}, "
                f"DEFF = {deff:.2f}) for cluster RCT to detect d = {d:.3f}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "Cluster RCT", "N": n_total, "Clusters": f"{c1}+{c2}",
            "Cluster size": cm, "ICC": round(icc, 4), "DEFF": round(deff, 3),
            "Cohen\u2019s d": round(d, 4), "\u03b1": alpha,
            "Power": round(power, 4),
        }
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.cluster_power(d, n_total, icc, cm, ratio, alpha, alt) if n_total > 0 else 0.0
        c1 = int(np.ceil((n_total / (1 + ratio)) / cm)) if ratio > 0 else 0
        c2 = max(int(np.ceil(n_total / cm)) - c1, 0)
        expl = (f"Post-hoc power for cluster RCT with N = {n_total}, "
                f"DEFF = {deff:.2f}, d = {d:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Cluster RCT", "N": n_total, "Clusters": f"{c1}+{c2}",
                   "DEFF": round(deff, 3), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        d_min = core.cluster_effect(
            n_total, icc, cm, ratio, alpha, power, alt) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Cohen\u2019s d for cluster RCT with N = {n_total}, "
                f"DEFF = {deff:.2f}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Cluster RCT", "N": n_total, "DEFF": round(deff, 3),
                   "d (min detectable)": round(d_min, 4) if d_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.cluster_alpha(
            d, n_total, icc, cm, ratio, power, alt) if n_total > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for cluster RCT with N = {n_total}, "
                f"DEFF = {deff:.2f}, d = {d:.3f}, power = {power}.")
        summary = {"Test": "Cluster RCT", "N": n_total, "DEFF": round(deff, 3),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "cluster_rct", mode, n_total=n_total,
        n_clusters=(c1, c2) if n_total else None,
        effect=d, effect_scale="d", alpha=alpha, target_power=power,
        achieved_power=pwr,
        assumptions=["cluster randomised", f"ICC = {icc:.3f}",
                     f"cluster size = {cm}"])


_t("cluster_rct", label="Cluster Randomised Trial",
   params=[_EFFECT_D,
           {"name": "icc", "label": "Intraclass correlation (ICC)", "kind": "number",
            "default": 0.05, "min": 0.0, "max": 0.99, "step": 0.005},
           {"name": "cluster_size", "label": "Cluster size (m)", "kind": "number",
            "default": 20, "min": 2, "max": 500, "step": 1},
           _N, _ALPHA, _POWER, _ALT,
           {"name": "ratio", "label": "Allocation ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1}], compute=_cluster_rct)


# ── RMST difference (ADDITIONS_BACKLOG P-02) ──────────────────────────────

def _rmst_args(p):
    return (float(p.get("median0", 12.0)), float(p.get("hr", 0.7)), float(p.get("tau", 24.0)),
            float(p.get("accrual", 12.0)), float(p.get("follow_up", 18.0)))


def _rmst(mode, p):
    med0, hr, tau, acc, fu = _rmst_args(p)
    alpha, power = p["alpha"], p["power"]
    ratio = p.get("ratio", 1.0)
    alt = p.get("alternative", "two-sided")
    if med0 <= 0 or hr <= 0 or hr == 1 or tau <= 0:
        raise ValueError("Median and τ must be positive and the hazard ratio different from 1.")
    if tau > acc + fu:
        raise ValueError("The RMST horizon τ must not be later than accrual + follow-up.")
    lam0 = math.log(2) / med0
    r0, r1 = core.rmst_exponential(lam0, tau), core.rmst_exponential(lam0 * hr, tau)
    base = {"Test": "RMST difference", "RMST control": round(r0, 3), "RMST treatment": round(r1, 3),
            "Difference": round(r1 - r0, 3), "Ratio": round(r1 / r0, 4), "τ": tau}
    if mode == "A Priori":
        n_total = core.rmst_n_for_power(med0, hr, tau, acc, fu, ratio, alpha, power, alt) or 0
        pwr = core.rmst_power(med0, hr, tau, acc, fu, n_total, ratio, alpha, alt) if n_total else 0.0
        expl = (f"Required N = {n_total} to detect an RMST difference of {r1 - r0:.3f} "
                f"(τ = {tau:g}; control median {med0:g}, HR {hr:g}), α = {alpha}, power = {power}.")
        summary = {**base, "N": n_total, "α": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.rmst_power(med0, hr, tau, acc, fu, n_total, ratio, alpha, alt)
        expl = f"Power for an RMST difference of {r1 - r0:.3f} (τ = {tau:g}) with N = {n_total}, α = {alpha}."
        summary = {**base, "N": n_total, "α": alpha, "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        lo, hi = (1e-3, 0.999999) if hr < 1 else (1.000001, 50.0)
        target = power
        hr_min = core.solve_effect(
            lambda h: core.rmst_power(med0, h, tau, acc, fu, n_total, ratio, alpha, alt),
            target, lo, hi) if n_total > 0 else None
        pwr = power
        expl = (f"Hazard ratio (on the {'benefit' if hr < 1 else 'harm'} side) whose RMST difference "
                f"is detectable with N = {n_total}, α = {alpha}, power = {power}.")
        summary = {"Test": "RMST difference", "N": n_total,
                   "HR (min detectable)": round(hr_min, 4) if hr_min is not None else "—",
                   "τ": tau, "α": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.solve_alpha(
            lambda a: core.rmst_power(med0, hr, tau, acc, fu, n_total, ratio, a, alt), power) if n_total > 0 else None
        pwr = power
        expl = f"Required α for the RMST difference with N = {n_total}, power = {power}."
        summary = {**base, "N": n_total,
                   "α (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "rmst", mode, n_total=n_total, effect=hr, effect_scale="HR", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["exponential survival in both arms", "uniform accrual, administrative censoring",
                     "Kaplan-Meier RMST, Wald test of the difference"])


_t("rmst", label="RMST Difference (Survival)",
   params=[
       {"name": "median0", "label": "Median survival, control", "kind": "number",
        "default": 12.0, "min": 0.01, "max": 10000, "step": 0.5,
        "help": "In the same time unit as τ, accrual and follow-up."},
       {"name": "hr", "label": "Hazard ratio (treatment / control)", "kind": "number",
        "default": 0.7, "min": 0.01, "max": 10, "step": 0.01,
        "help": "Used to derive the treatment arm's survival curve (exponential)."},
       {"name": "tau", "label": "RMST horizon (τ)", "kind": "number",
        "default": 24.0, "min": 0.01, "max": 10000, "step": 1,
        "help": "Restricted mean survival time is the area under the survival curve up to τ."},
       {"name": "accrual", "label": "Accrual period", "kind": "number",
        "default": 12.0, "min": 0.0, "max": 10000, "step": 1},
       {"name": "follow_up", "label": "Follow-up after accrual ends", "kind": "number",
        "default": 18.0, "min": 0.0, "max": 10000, "step": 1},
       _N, _ALPHA, _POWER, _ALT,
       {"name": "ratio", "label": "Allocation ratio (treatment : control)", "kind": "number",
        "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
       _DROPOUT,
   ], compute=_rmst)


# ── GEE / longitudinal two-group comparison (ADDITIONS_BACKLOG P-05) ──────

def _gee(mode, p):
    d = float(p["effect_size"])
    m = int(p.get("n_time", 4))
    rho = float(p.get("rho", 0.5))
    contrast = "slope" if str(p.get("contrast", "mean")).startswith("slope") else "mean"
    alpha, power = p["alpha"], p["power"]
    ratio = p.get("ratio", 1.0)
    alt = p.get("alternative", "two-sided")
    v = core.gee_unit_variance(contrast, m, rho)
    what = "time-averaged mean" if contrast == "mean" else "slope (change per time step)"
    base = {"Test": f"GEE: {what}", "Time points": m, "ρ (exchangeable)": rho,
            "Variance factor": round(v, 4)}
    if mode == "A Priori":
        n_total = core.gee_n_for_power(d, m, rho, contrast, ratio, alpha, power, alt) or 0
        pwr = core.gee_power(d, m, rho, contrast, n_total, ratio, alpha, alt) if n_total else 0.0
        expl = (f"Required N = {n_total} subjects ({m} measurements each, ρ = {rho}) to detect a "
                f"standardised difference in the {what} of {d:g}, α = {alpha}, power = {power}.")
        summary = {**base, "N": n_total, "Effect (Δ/σ)": d, "α": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.gee_power(d, m, rho, contrast, n_total, ratio, alpha, alt)
        expl = f"Power for a standardised difference of {d:g} in the {what} with N = {n_total}, α = {alpha}."
        summary = {**base, "N": n_total, "Effect (Δ/σ)": d, "α": alpha, "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        d_min = core.solve_effect(
            lambda x: core.gee_power(x, m, rho, contrast, n_total, ratio, alpha, alt),
            power, 1e-6, 20.0) if n_total > 0 else None
        pwr = power
        expl = f"Smallest standardised difference in the {what} detectable with N = {n_total}, power = {power}."
        summary = {**base, "N": n_total,
                   "Effect (min detectable)": round(d_min, 4) if d_min is not None else "—",
                   "α": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.solve_alpha(
            lambda a: core.gee_power(d, m, rho, contrast, n_total, ratio, a, alt), power) if n_total > 0 else None
        pwr = power
        expl = f"Required α for the GEE comparison with N = {n_total}, power = {power}."
        summary = {**base, "N": n_total,
                   "α (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "gee", mode, n_total=n_total, effect=d, effect_scale="Δ/σ", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["continuous outcome, common SD", "exchangeable correlation, equal cluster sizes",
                     "equally spaced times (slope)", "large-sample Wald test (Diggle et al. 2002)"])


_t("gee", label="GEE / Longitudinal (Two Groups)",
   params=[
       {"name": "contrast", "label": "Compare", "kind": "select", "default": "mean",
        "options": [{"value": "mean", "label": "Time-averaged mean"},
                    {"value": "slope", "label": "Rate of change (slope)"}],
        "help": "Mean: difference between groups averaged over visits. Slope: difference in change per visit."},
       {"name": "effect_size", "label": "Standardised difference (Δ/σ)", "kind": "number",
        "default": 0.5, "min": 0.001, "max": 5, "step": 0.01,
        "help": "Group difference in the mean (or in the slope per time step) divided by the outcome SD."},
       {"name": "n_time", "label": "Measurements per subject (m)", "kind": "number",
        "default": 4, "min": 1, "max": 100, "step": 1},
       {"name": "rho", "label": "Within-subject correlation (ρ)", "kind": "number",
        "default": 0.5, "min": 0.0, "max": 0.99, "step": 0.01},
       _N, _ALPHA, _POWER, _ALT,
       {"name": "ratio", "label": "Allocation ratio", "kind": "number",
        "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
       _DROPOUT,
   ], compute=_gee)


# ── 20. Precision (CI width) ──────────────────────────────────────────────

def _precision(mode, p):
    hw, cl = p["half_width"], p["conf_level"]
    ca = 1 - cl / 100
    ptype = p["param_type"]
    deff = max(float(p.get("design_effect", 1.0)), 1.0)
    pop = max(float(p.get("population_size", 0.0)), 0.0)
    if mode == "A Priori":
        if ptype == "Mean":
            sd = p["sd"]
            n_total = core.precision_n_mean(sd, hw, cl, deff, pop)
            expl = (f"Required N = {n_total} for estimating a mean with "
                    f"{cl:.0f}% CI half-width = {hw:.2f}, \u03c3 = {sd:.2f}, "
                    f"DEFF = {deff:.2f}"
                    + (f", finite population N = {int(pop)}" if pop else "") + ".")
        else:
            prop = p["prop"]
            n_total = core.precision_n_prop(prop, hw, cl, deff, pop)
            expl = (f"Required N = {n_total} for estimating a proportion with "
                    f"{cl:.0f}% CI half-width = {hw:.2f}, p = {prop:.3f}, "
                    f"DEFF = {deff:.2f}"
                    + (f", finite population N = {int(pop)}" if pop else "") + ".")
        summary = {
            "Test": "Precision / CI Width", "N": n_total,
            "Parameter": ptype, "Half-width": hw,
            "DEFF": round(deff, 3),
            "Population N": int(pop) if pop else "\u2014",
            "Confidence level": f"{cl:.0f}%", "\u03b1": round(ca, 4),
        }
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        n_total = n
        if ptype == "Mean":
            sd = p["sd"]
            hw_actual = core.precision_halfwidth_mean(n, sd, cl, deff, pop)
        else:
            prop = p["prop"]
            hw_actual = core.precision_halfwidth_prop(n, prop, cl, deff, pop)
        expl = (f"Achieved CI half-width = {hw_actual:.4f} for N = {n}, "
                f"{cl:.0f}% confidence, {ptype.lower()}, DEFF = {deff:.2f}.")
        summary = {
            "Test": "Precision / CI Width", "N": n, "Parameter": ptype,
            "Achieved half-width": round(hw_actual, 4), "DEFF": round(deff, 3),
            "Confidence level": f"{cl:.0f}%", "\u03b1": round(ca, 4),
        }
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        n_total = n
        if ptype == "Mean":
            sd = p["sd"]
            hw_min = core.precision_halfwidth_mean(n, sd, cl, deff, pop)
        else:
            prop = p["prop"]
            hw_min = core.precision_halfwidth_prop(n, prop, cl, deff, pop)
        expl = (f"Min achievable CI half-width = {hw_min:.4f} for N = {n}, "
                f"{cl:.0f}% confidence, {ptype.lower()}, DEFF = {deff:.2f}.")
        summary = {
            "Test": "Precision / CI Width", "N": n, "Parameter": ptype,
            "Min half-width": round(hw_min, 4), "DEFF": round(deff, 3),
            "Confidence level": f"{cl:.0f}%", "\u03b1": round(ca, 4),
        }
    else:  # Criterion — not applicable for precision
        return _pack(mode, "Criterion mode is not applicable for precision analysis.", None, {
            "Test": "Precision / CI Width", "N": 0,
        })
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "precision", mode, n_total=n_total,
        effect=hw, effect_scale="half-width", alpha=ca,
        target_power=0.0, achieved_power=0.0, has_power=False, confidence=cl,
        assumptions=["confidence-interval precision; no power target",
                     f"DEFF = {deff:.2f}"])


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
            "when": {"param_type": "Proportion"}},
           {"name": "design_effect", "label": "Design effect (DEFF)", "kind": "number",
            "default": 1.0, "min": 1.0, "max": 10.0, "step": 0.05,
            "help": "1.0 for a simple random sample; larger for clustering or weighting."},
           {"name": "population_size", "label": "Finite population N (0 = infinite)", "kind": "number",
            "default": 0, "min": 0, "max": 1000000000, "step": 1,
            "help": "Apply a finite-population correction when sampling a large fraction of a known population."},
           _N],
   compute=_precision)


# ── 20b. Survey sample size ───────────────────────────────────────────────

_SURVEY_FORMULA_PROP = (
    r"n_0 = \frac{z_{1-\alpha/2}^2\,p(1-p)}{e^2}, \quad "
    r"n = \left\lceil \frac{n_0\,\text{DEFF}}{1 + (n_0\,\text{DEFF} - 1)/N} \right\rceil, \quad "
    r"n_{\text{contact}} = \left\lceil \frac{n}{\text{response rate}} \right\rceil")
_SURVEY_FORMULA_MEAN = (
    r"n_0 = \left(\frac{t_{1-\alpha/2,\,n_0-1}\,\sigma}{e}\right)^2 "
    r"\text{ (solved iteratively, as in the Precision calculator)}, \quad "
    r"n = \left\lceil \frac{n_0\,\text{DEFF}}{1 + (n_0\,\text{DEFF} - 1)/N} \right\rceil, \quad "
    r"n_{\text{contact}} = \left\lceil \frac{n}{\text{response rate}} \right\rceil")


def _fmt_size(x) -> str:
    """A population or stratum size in full: whole numbers without exponent or
    lost digits, fractions trimmed."""
    x = float(x)
    if x == int(x):
        return str(int(x))
    return f"{x:.6f}".rstrip("0").rstrip(".")


def _survey(mode, p):
    ptype = p.get("param_type", "Proportion")
    hw, cl = float(p["half_width"]), float(p["conf_level"])
    deff = max(float(p.get("design_effect", 1.0)), 1.0)
    pop = max(float(p.get("population_size", 0.0) or 0.0), 0.0)
    rate = float(p.get("response_rate", 100.0))
    alloc = p.get("allocation", "none") or "none"
    notes = []
    strata = None
    if alloc != "none":
        try:
            strata = core.parse_strata(p.get("strata", ""), allow_sd=(alloc == "neyman"))
            if alloc == "neyman" and any(s is None for _, _, s in strata):
                raise ValueError(
                    "Neyman allocation needs S_h on every line: 'name, N_h, S_h'.")
        except ValueError as exc:
            return result("power", "Power Analysis", [warning(str(exc))])
        pop = sum(nh for _, nh, _ in strata)
        notes.append(
            f"With strata the population is the sum of the stratum sizes, N = {_fmt_size(pop)}; "
            "the finite-population correction uses it.")
    try:
        r = core.survey_n(param_type=ptype, half_width=hw, conf_level=cl,
                          prop=float(p.get("prop", 0.5)), sd=float(p.get("sd", 1.0)),
                          design_effect=deff, population_size=pop, response_rate=rate)
    except ValueError as exc:
        return result("power", "Power Analysis", [warning(str(exc))])
    n = r["n"]
    n_contact = r["n_contact"]
    alloc_table, over, empty = None, [], []
    if strata:
        parts = core.allocate(n, strata, alloc)
        with_sd = alloc == "neyman"
        rows, tot_n, n_contact = [], 0, 0
        for (name, nh, sh), (_, k) in zip(strata, parts):
            contact = int(math.ceil(round(k / (rate / 100.0), 9)))
            tot_n += k
            n_contact += contact
            if k > nh:
                over.append(name)
            if k == 0:
                empty.append(name)
            rows.append([name, _fmt_size(nh)] + ([f"{sh:g}"] if with_sd else [])
                        + [str(k), str(contact)])
        rows.append(["Total", _fmt_size(pop)] + ([""] if with_sd else [])
                    + [str(tot_n), str(n_contact)])
        cols = ([{"name": "Stratum", "type": "str"}, {"name": "Stratum size", "type": "str"}]
                + ([{"name": "SD", "type": "str"}] if with_sd else [])
                + [{"name": "Sample size", "type": "str"}, {"name": "To contact", "type": "str"}])
        alloc_table = table(
            "Allocation", cols, rows,
            footnote=("Proportional allocation: n_h = n N_h / N. " if alloc == "proportional"
                      else "Neyman allocation: n_h = n N_h S_h / \u03a3 N_h S_h (optimal before rounding to whole units). ")
            + "Rounded by largest remainder so the n_h sum to n; the response rate "
              "is applied and rounded up in each stratum, and the total to contact "
              "is their sum.")
    what = "a mean" if ptype == "Mean" else "a proportion"
    expl = (f"Required sample size n = {n} to estimate {what} within \u00b1{hw:g} at "
            f"{cl:g}% confidence; contact {n_contact} to allow for a "
            f"{rate:g}% response rate.")
    summary = {
        "Parameter": ptype,
        "Initial n (n\u2080)": f"{r['n0']:.2f}",
        "After design effect (DEFF = " + f"{deff:g})": f"{r['n_deff']:.2f}",
        "Population N": _fmt_size(pop) if pop else "\u2014 (infinite)",
        "Sample size (n)": n,
        "Response rate": f"{rate:g}%",
        "To contact": n_contact,
    }
    formula = _SURVEY_FORMULA_MEAN if ptype == "Mean" else _SURVEY_FORMULA_PROP
    if strata:
        head = formula.rsplit(r", \quad n_{\text{contact}}", 1)[0]
        formula = (head + r", \quad n_{\text{contact}} = \sum_h \left\lceil "
                   r"\frac{n_h}{\text{response rate}} \right\rceil")
    res = _pack(mode, expl, formula, summary)
    if alloc_table:
        res["blocks"].append(alloc_table)
    if over:
        res["blocks"].append(warning(
            "The allocated sample is larger than the stratum itself for: "
            + ", ".join(over) + ". Sample all of it, or reduce n."))
    if empty:
        res["blocks"].append(warning(
            "The allocation gives no cases to: " + ", ".join(empty) + ". A stratum with no "
            "cases has no estimate; give it at least one or two, or increase n."))
    for note in notes:
        res["blocks"].append(info(note))
    return _attach_meta(
        res, "survey", mode, n_total=n, effect=hw, effect_scale="half-width",
        alpha=1 - cl / 100, target_power=0.0, achieved_power=0.0,
        has_power=False, confidence=cl,
        assumptions=["margin-of-error precision for a survey estimate",
                     f"DEFF = {deff:g}", f"response rate = {rate:g}%"])


_t("survey", label="Survey Sample Size (Margin of Error)",
   params=[{"name": "param_type", "label": "Estimate a", "kind": "select",
            "default": "Proportion", "options": [
                {"value": "Proportion", "label": "Proportion"},
                {"value": "Mean", "label": "Mean"},
            ]},
           {"name": "half_width", "label": "Margin of error (e)", "kind": "number",
            "default": 0.05, "min": 0.0001, "max": 1000, "step": 0.005,
            "help": "Half-width of the confidence interval, in the units of the estimate (0.05 = 5 points for a proportion)."},
           {"name": "conf_level", "label": "Confidence level (%)", "kind": "number",
            "default": 95, "min": 50, "max": 99.9, "step": 0.5},
           {"name": "prop", "label": "Expected proportion (p)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01,
            "when": {"param_type": "Proportion"},
            "help": "0.5 is the most cautious value and gives the largest n."},
           {"name": "sd", "label": "SD (\u03c3)", "kind": "number",
            "default": 1.0, "min": 0.0001, "max": 1000000, "step": 0.1,
            "when": {"param_type": "Mean"}},
           {"name": "design_effect", "label": "Design effect (DEFF)", "kind": "number",
            "default": 1.0, "min": 1.0, "max": 20.0, "step": 0.05,
            "help": "1.0 for a simple random sample; larger for clustering or weighting."},
           {"name": "population_size", "label": "Population size N (0 = infinite)", "kind": "number",
            "default": 0, "min": 0, "max": 1000000000, "step": 1,
            "when": {"allocation": "none"},
            "help": "Applies the finite-population correction n = n\u2080/(1 + (n\u2080 \u2212 1)/N)."},
           {"name": "response_rate", "label": "Expected response rate (%)", "kind": "number",
            "default": 100, "min": 1, "max": 100, "step": 1,
            "help": "The number to contact is n divided by the response rate, rounded up."},
           {"name": "allocation", "label": "Allocate across strata", "kind": "select",
            "default": "none", "options": [
                {"value": "none", "label": "No strata"},
                {"value": "proportional", "label": "Proportional"},
                {"value": "neyman", "label": "Neyman (optimal before rounding)"},
            ]},
           {"name": "strata", "label": "Strata", "kind": "text",
            "default": "", "when": {"allocation": ["proportional", "neyman"]},
            "placeholder": "North, 1200, 4.5\nSouth, 800, 6.0",
            "help": "One stratum per line: name, N_h (and S_h, for Neyman only). Neyman allocation is optimal before rounding to whole units. Write numbers without thousands separators (1200, not 1,200). N is the sum of the N_h."}],
   compute=_survey)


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
    p_prob, are = p["effect_size"], p["are"]
    if not (0.5 < p_prob < 1):
        raise ValueError(
            "Pr(positive difference) must be STRICTLY greater than 0.5 and less than 1. "
            "Pr(pos) = 0.5 means no systematic effect exists to detect."
        )
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    if mode == "A Priori":
        raw = core.wsr_n_for_power(p_prob, alpha, power, are, alt)
        n = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.wsr_power(p_prob, n, alpha, are, alt) if n else 0.0
        expl = (f"Required n = {n} for Wilcoxon signed-rank test "
                f"to detect Pr(pos) = {p_prob:.3f} with \u03b1 = {alpha}, "
                f"power = {power}, ARE = {are:.3f}.")
        summary = {"Test": "Wilcoxon Signed-Rank", "N": n,
                   "Pr(pos)": round(p_prob, 4), "ARE": round(are, 4),
                   "\u03b1": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.wsr_power(p_prob, n, alpha, are, alt) if n > 0 else 0.0
        expl = (f"Post-hoc power for Wilcoxon signed-rank with n = {n}, "
                f"Pr(pos) = {p_prob:.3f}, \u03b1 = {alpha}, ARE = {are:.3f}.")
        summary = {"Test": "Wilcoxon Signed-Rank", "N": n,
                   "Pr(pos)": round(p_prob, 4), "ARE": round(are, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        p_min = core.wsr_effect(n, alpha, power, are, alt) if n > 0 else None
        pwr = power
        expl = (f"Min detectable Pr(pos) for Wilcoxon signed-rank with n = {n}, "
                f"\u03b1 = {alpha}, power = {power}, ARE = {are:.3f}.")
        summary = {"Test": "Wilcoxon Signed-Rank", "N": n,
                   "Pr(pos) (min)": round(p_min, 4) if p_min is not None else "\u2014",
                   "ARE": round(are, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.wsr_alpha(p_prob, n, power, are, alt) if n > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for Wilcoxon signed-rank with n = {n}, "
                f"Pr(pos) = {p_prob:.3f}, power = {power}.")
        summary = {"Test": "Wilcoxon Signed-Rank", "N": n,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "wilcoxon_sr", mode, n_total=n, n_pairs=n,
        effect=p_prob, effect_scale="Pr(positive difference)",
        alpha=alpha, target_power=power, achieved_power=pwr,
        assumptions=["paired observations", f"ARE = {are:.3f}"])


_t("wilcoxon_sr", label="Wilcoxon Signed-Rank Test",
   params=[{"name": "effect_size", "label": "Pr(positive difference)", "kind": "number",
            "default": 0.65, "min": 0.501, "max": 0.999, "step": 0.01},
           {"name": "are", "label": "ARE (asymptotic relative efficiency)", "kind": "number",
            "default": 0.955, "min": 0.1, "max": 1.0, "step": 0.005},
           _N, _ALPHA, _POWER, _ALT], compute=_wilcoxon_sr)


# ── 23. Kruskal-Wallis ────────────────────────────────────────────────────

def _kruskal(mode, p):
    f_eff, k = p["effect_size"], p["k_groups"]
    are = p.get("are", 0.955)
    alpha, power = p["alpha"], p["power"]
    if mode == "A Priori":
        n_total = int(core.kruskal_n_for_power(f_eff, k, alpha, power, are) or 0)
        n_per = int(np.ceil(n_total / k)) if n_total else 0
        pwr = core.kruskal_power(f_eff, n_total, k, alpha, are) if n_total else 0.0
        expl = (f"Required n = {n_per} per group ({k} groups, N = {n_total}) for "
                f"Kruskal-Wallis to detect f = {f_eff:.3f} with \u03b1 = {alpha}, "
                f"power = {power}. ARE = {are:.3f} (inflated by {1/are:.2f}\u00d7 vs ANOVA).")
        summary = {"Test": "Kruskal-Wallis", "Groups": k, "Per group": n_per,
                   "N": n_total, "Cohen\u2019s f": round(f_eff, 4),
                   "ARE": round(are, 4), "\u03b1": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.kruskal_power(f_eff, n_total, k, alpha, are) if n_total > 0 else 0.0
        expl = (f"Post-hoc power for Kruskal-Wallis with {k} groups, "
                f"N = {n_total}, f = {f_eff:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Kruskal-Wallis", "Groups": k,
                   "Per group": round(n_total / k, 1) if n_total else 0,
                   "N": n_total, "Cohen\u2019s f": round(f_eff, 4),
                   "ARE": round(are, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        f_min = core.kruskal_effect(n_total, k, alpha, power, are) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Cohen\u2019s f for Kruskal-Wallis with {k} groups, "
                f"N = {n_total}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Kruskal-Wallis", "Groups": k,
                   "Per group": round(n_total / k, 1) if n_total else 0,
                   "N": n_total,
                   "f (min detectable)": round(float(f_min), 4) if f_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.kruskal_alpha(f_eff, n_total, k, power, are) if n_total > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for Kruskal-Wallis with {k} groups, "
                f"N = {n_total}, f = {f_eff:.3f}, power = {power}.")
        summary = {"Test": "Kruskal-Wallis", "Groups": k,
                   "Per group": round(n_total / k, 1) if n_total else 0,
                   "N": n_total,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "kruskal", mode, n_total=n_total,
        n_per_group=(n_total / k,) if n_total else None,
        effect=f_eff, effect_scale="f", alpha=alpha, target_power=power,
        achieved_power=pwr, assumptions=["independent groups",
                                         f"ARE = {are:.3f}"])


_t("kruskal", label="Kruskal-Wallis Test",
   params=[_EFFECT_F,
           {"name": "k_groups", "label": "Number of groups", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "are", "label": "ARE", "kind": "number",
            "default": 0.955, "min": 0.1, "max": 1.0, "step": 0.005},
           _N, _ALPHA, _POWER, _DROPOUT], compute=_kruskal)


# ── 24. Friedman ──────────────────────────────────────────────────────────

def _friedman(mode, p):
    k, m, w, are = p["k"], p["m"], p["w"], p["are"]
    alpha, power = p["alpha"], p["power"]
    if mode == "A Priori":
        n_total = int(core.friedman_n_for_power(w, k, m, alpha, power, are) or 0)
        n_per = int(np.ceil(n_total / k)) if n_total else 0
        pwr = core.friedman_power(w, k, m, n_total, alpha, are) if n_total else 0.0
        expl = (f"Required N = {n_total} for Friedman test with {k} related groups, "
                f"{m} measurements, Kendall\u2019s W = {w:.3f}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Friedman Test", "Groups": k, "Measurements": m,
                   "Per group": n_per, "N": n_total, "Kendall\u2019s W": round(w, 4),
                   "\u03b1": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.friedman_power(w, k, m, n_total, alpha, are) if n_total > 0 else 0.0
        expl = (f"Post-hoc power for Friedman test with {k} related groups, "
                f"N = {n_total}, W = {w:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Friedman Test", "Groups": k, "Measurements": m,
                   "Per group": round(n_total / k, 1) if n_total else 0,
                   "N": n_total, "Kendall\u2019s W": round(w, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        w_min = core.friedman_effect(n_total, k, m, alpha, power, are) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Kendall\u2019s W for Friedman test with {k} related groups, "
                f"N = {n_total}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Friedman Test", "Groups": k, "Measurements": m,
                   "Per group": round(n_total / k, 1) if n_total else 0,
                   "N": n_total,
                   "W (min detectable)": round(w_min, 4) if w_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.friedman_alpha(w, k, m, n_total, power, are) if n_total > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for Friedman test with {k} related groups, "
                f"N = {n_total}, W = {w:.3f}, power = {power}.")
        summary = {"Test": "Friedman Test", "Groups": k, "Measurements": m,
                   "Per group": round(n_total / k, 1) if n_total else 0,
                   "N": n_total,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "friedman", mode, n_total=n_total,
        n_per_group=(n_total / k,) if n_total else None,
        effect=w, effect_scale="Kendall's W", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["related groups", "noncentral-F approximation",
                     f"ARE = {are:.3f}"])


_t("friedman", label="Friedman Test",
   params=[{"name": "k", "label": "Number of groups", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "m", "label": "Number of measurements", "kind": "number",
            "default": 3, "min": 2, "max": 50, "step": 1},
           {"name": "w", "label": "Expected Kendall\u2019s W", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "are", "label": "ARE", "kind": "number",
            "default": 0.955, "min": 0.1, "max": 1.0, "step": 0.005},
           _N, _ALPHA, _POWER], compute=_friedman)


# ── 25. McNemar ───────────────────────────────────────────────────────────

def _mcnemar(mode, p):
    p_b, p_c = p["p_b"], p["p_c"]
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    za = _alt_crit(alpha, alt)
    dm = abs(p_b - p_c)
    pdisc = p_b + p_c
    if mode == "A Priori":
        raw = core.mcnemar_n(p_b, p_c, alpha, power, alt)
        n = max(int(np.ceil(raw)), 5) if raw is not None else 0
        pwr = core.mcnemar_power(p_b, p_c, n, alpha, alt) if n else 0.0
        expl = (f"Required pairs N = {n} for McNemar\u2019s test "
                f"to detect discordant proportions p_b = {p_b:.3f}, p_c = {p_c:.3f} "
                f"with \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "McNemar\u2019s Test", "Pairs (N)": n, "N": n,
                   "p_b": round(p_b, 4), "p_c": round(p_c, 4),
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = dm
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = core.mcnemar_power(p_b, p_c, n, alpha, alt)
        expl = (f"Post-hoc power for McNemar\u2019s test with N = {n} pairs, "
                f"p_b = {p_b:.3f}, p_c = {p_c:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "McNemar\u2019s Test", "Pairs (N)": n, "N": n,
                   "p_b": round(p_b, 4), "p_c": round(p_c, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
        effect = dm
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        dm_min = core.mcnemar_effect(n, p_b, alpha, power, alt) if n > 0 else None
        pwr = power
        expl = (f"Min detectable discordant-proportion difference for McNemar\u2019s "
                f"with N = {n} pairs, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "McNemar\u2019s Test", "Pairs (N)": n, "N": n,
                   "|p_b-p_c| (min)": round(dm_min, 4) if dm_min else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
        effect = dm_min
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_req = core.mcnemar_alpha(p_b, p_c, n, power, alt) if n > 0 else None
        pwr = power
        expl = (f"Required \u03b1 for McNemar\u2019s test with N = {n} pairs, "
                f"p_b = {p_b:.3f}, p_c = {p_c:.3f}, power = {power}.")
        summary = {"Test": "McNemar\u2019s Test", "Pairs (N)": n, "N": n,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
        effect = dm
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "mcnemar", mode, n_total=n, n_pairs=n,
                        effect=effect, effect_scale="risk difference",
                        alpha=alpha, target_power=power, achieved_power=pwr,
                        assumptions=["paired binary observations", "normal approximation"])


_t("mcnemar", label="McNemar\u2019s Test",
   params=[{"name": "p_b", "label": "Discordant prop. (B\u2192C)", "kind": "number",
            "default": 0.15, "min": 0.001, "max": 0.99, "step": 0.01},
           {"name": "p_c", "label": "Discordant prop. (C\u2192B)", "kind": "number",
            "default": 0.05, "min": 0.001, "max": 0.99, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT], compute=_mcnemar)


# ── 26. Fisher exact ──────────────────────────────────────────────────────

def _fisher(mode, p):
    p1, p2, ratio = p["p1"], p["p2"], p.get("ratio", 1.0)
    are = p.get("are", 0.833)
    alpha, power = p["alpha"], p["power"]
    alt = p.get("alternative", "two-sided")
    method = p.get("method", "Asymptotic (ARE)")
    exact = method == "Exact (two-sided)"
    if exact and alt != "two-sided":
        raise ValueError("The exact Fisher method is two-sided; choose the two-sided alternative or use the asymptotic method.")
    if mode == "A Priori":
        if exact:
            n1 = core.fisher_exact_n_for_power(p1, p2, alpha, power, ratio)
            n1 = n1 or 0
            n2 = int(np.ceil(n1 * ratio)) if n1 else 0
            n_total = n1 + n2
            pwr = core.fisher_exact_power(p1, p2, n1, n2, alpha) if n1 and n2 else 0.0
        else:
            raw = core.prop_two_n(p1, p2, alpha, power, alt, ratio)
            n1 = int(np.ceil(raw / are)) if raw is not None else 0
            n2 = int(np.ceil(n1 * ratio))
            n_total = n1 + n2
            pwr = core.prop_two_power(p1, p2, n1 * are, alpha, alt, ratio) if n1 else 0.0
        expl = (f"Required N = {n_total} (n\u2081 = {n1}, n\u2082 = {n2}) for Fisher\u2019s exact test "
                f"to detect difference between {p1:.3f} and {p2:.3f} "
                f"with \u03b1 = {alpha}, power = {power}, ratio = {ratio:.2f}, method = {method}.")
        summary = {"Test": "Fisher\u2019s Exact", "N": n_total,
                   "n\u2081": n1, "n\u2082": n2, "p\u2081": p1, "p\u2082": p2,
                   "Method": method, "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = abs(p2 - p1), "risk difference"
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n2 = n_total - n1
        if exact:
            pwr = core.fisher_exact_power(p1, p2, n1, n2, alpha) if n1 and n2 else 0.0
        else:
            pwr = core.prop_two_power(p1, p2, n1 * are, alpha, alt, ratio) if n1 else 0.0
        expl = (f"Post-hoc power for Fisher\u2019s exact test with N = {n_total}, "
                f"p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, \u03b1 = {alpha}, method = {method}.")
        summary = {"Test": "Fisher\u2019s Exact", "N": n_total,
                   "p\u2081": p1, "p\u2082": p2, "Method": method,
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
        effect, scale = abs(p2 - p1), "risk difference"
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n2 = n_total - n1
        if exact:
            p2_min = _fisher_exact_p2(
                p1, p2, n1, n2, alpha, power
            ) if n1 and n2 else None
        else:
            p2_min = core.prop_two_effect(n1 * are, p1, alpha, power, alt, ratio) if n1 else None
        pwr = power
        expl = (f"Min detectable p\u2082 for Fisher\u2019s exact test with "
                f"N = {n_total}, \u03b1 = {alpha}, power = {power}, method = {method}.")
        summary = {"Test": "Fisher\u2019s Exact", "N": n_total,
                   "p\u2082 (min detectable)": round(p2_min, 4) if p2_min is not None else "\u2014",
                   "Method": method, "\u03b1": alpha, "Power": round(power, 4)}
        effect, scale = (abs(p2_min - p1) if p2_min is not None else None), "risk difference"
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n1 = int(np.ceil(n_total / (1 + ratio))) if ratio > 0 else n_total // 2
        n2 = n_total - n1
        if exact:
            alpha_req = _fisher_exact_alpha(
                p1, p2, n1, n2, power
            ) if n1 and n2 else None
        else:
            alpha_req = core.prop_two_alpha(p1, p2, n1 * are, power, alt, ratio) if n1 else None
        pwr = power
        expl = (f"Required \u03b1 for Fisher\u2019s exact test with N = {n_total}, "
                f"p\u2081 = {p1:.3f}, p\u2082 = {p2:.3f}, power = {power}, method = {method}.")
        summary = {"Test": "Fisher\u2019s Exact", "N": n_total,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Method": method, "Power": round(power, 4)}
        effect, scale = abs(p2 - p1), "risk difference"
    res = _pack(mode, expl, None, summary)
    return _attach_meta(res, "fisher", mode, n_total=n_total,
                        n_per_group=(n1, n2), effect=effect,
                        effect_scale=scale, alpha=alpha, target_power=power,
                        achieved_power=pwr, status="ok" if exact else "approximate",
                        assumptions=["independent groups",
                                     "exact conditional inference" if exact else "asymptotic ARE approximation"])


_t("fisher", label="Fisher\u2019s Exact Test",
   params=[{"name": "p1", "label": "Proportion group 1", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "p2", "label": "Proportion group 2", "kind": "number",
            "default": 0.3, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "ratio", "label": "Allocation ratio", "kind": "number",
            "default": 1.0, "min": 0.1, "max": 10, "step": 0.1},
           {"name": "are", "label": "ARE", "kind": "number",
            "default": 0.833, "min": 0.1, "max": 1.0, "step": 0.005,
            "when": {"method": "Asymptotic (ARE)"}},
           {"name": "method", "label": "Method", "kind": "select",
            "default": "Asymptotic (ARE)", "options": [
                {"value": "Asymptotic (ARE)", "label": "Asymptotic (ARE)"},
                {"value": "Exact (two-sided)", "label": "Exact (two-sided)"},
            ], "help": "Exact enumerates every 2x2 table and can take several seconds for large n."},
           _N, _ALPHA, _POWER, _ALT], compute=_fisher)


# ── 27. MANOVA ────────────────────────────────────────────────────────────

def _manova(mode, p):
    k, dv, f2, rho = p["k_groups"], p["dv"], p["f2"], p["rho"]
    alpha, power = p["alpha"], p["power"]
    mtest = p.get("manova_test", "Pillai's Trace")
    if mode == "A Priori":
        raw = core.manova_n_for_power(k, dv, f2, rho, alpha, power, mtest)
        n_total = int(np.ceil(raw)) if raw is not None else 0
        n_per_g = int(np.ceil(n_total / k)) if n_total else 0
        n_total = n_per_g * k
        pwr = core.manova_power(k, dv, f2, rho, n_total, alpha, mtest) if n_total else 0.0
        expl = (f"Required N = {n_total} ({k} groups, {dv} DVs) for MANOVA "
                f"({mtest}) with f\u00b2 = {f2:.4f}, \u03c1 = {rho:.2f}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
            "Test statistic": mtest, "f\u00b2": round(f2, 4), "\u03c1": round(rho, 3),
            "\u03b1": alpha, "Power": round(power, 4),
        }
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.manova_power(k, dv, f2, rho, n_total, alpha, mtest) if n_total else 0.0
        expl = (f"Post-hoc power for MANOVA ({mtest}) with N = {n_total}, "
                f"f\u00b2 = {f2:.4f}, \u03c1 = {rho:.2f}, \u03b1 = {alpha}.")
        summary = {
            "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
            "Test statistic": mtest, "f\u00b2": round(f2, 4),
            "\u03b1": alpha, "Power": round(float(pwr), 4),
        }
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        f2_min = core.manova_effect(
            k, dv, rho, n_total, alpha, power, mtest) if n_total else None
        pwr = power
        expl = (f"Min detectable f\u00b2 for MANOVA ({mtest}) with N = {n_total}, "
                f"\u03b1 = {alpha}, power = {power}.")
        summary = {
            "Test": "MANOVA", "N": n_total, "Groups": k, "DVs": dv,
            "Test statistic": mtest,
            "f\u00b2 (min detectable)": round(f2_min, 4) if f2_min is not None else "\u2014",
            "\u03b1": alpha, "Power": round(power, 4),
        }
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.manova_alpha(
            k, dv, f2, rho, n_total, power, mtest) if n_total else None
        pwr = power
        expl = (f"Required \u03b1 for MANOVA ({mtest}) with N = {n_total}, "
                f"f\u00b2 = {f2:.4f}, power = {power}.")
        summary = {
            "Test": "MANOVA", "N": n_total, "Groups": k,
            "Test statistic": mtest,
            "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
            "Power": round(power, 4),
        }
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "manova", mode, n_total=n_total,
        n_per_group=(n_total / k,) if n_total else None,
        effect=f2, effect_scale="f\u00b2", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=[mtest, "approximate multivariate df/NCP"])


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
           _N, _ALPHA, _POWER], compute=_manova)


# ── 28. Binomial exact ────────────────────────────────────────────────────

def _binomial(mode, p):
    p0, p1 = p["p0"], p["p1"]
    alpha, power = p["alpha"], p["power"]
    alternative = p.get("alternative", "two-sided")
    if mode == "A Priori":
        n = 0
        if p0 != p1:
            for n_try in range(3, 10000):
                if _binomial_power(p0, p1, n_try, alpha, alternative) >= power:
                    n = n_try
                    break
        expl = (f"Required N = {n} for binomial exact test "
                f"to detect \u03c0\u2081 = {p1:.3f} vs \u03c0\u2080 = {p0:.3f} "
                f"with \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Binomial Exact", "N": n, "\u03c0\u2080": p0, "\u03c0\u2081": p1,
                   "\u03b1": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n = p.get("n_total", 0)
        pwr = _binomial_power(p0, p1, n, alpha, alternative)
        expl = (f"Post-hoc power for binomial exact test with N = {n}, "
                f"\u03c0\u2080 = {p0:.3f}, \u03c0\u2081 = {p1:.3f}, \u03b1 = {alpha}.")
        summary = {"Test": "Binomial Exact", "N": n, "\u03c0\u2080": p0, "\u03c0\u2081": p1,
                   "\u03b1": alpha, "Power": round(pwr, 4)}
    elif mode == "Sensitivity":
        n = p.get("n_total", 0)
        p1_min = None
        if n > 0 and p0 != p1:
            if alternative == "smaller" or (alternative == "two-sided" and p1 < p0):
                grid = np.linspace(max(0.001, p0 - 0.5), p0 - 0.001, 300)
                grid = grid[::-1]  # start far from p0, move toward p0
            else:
                grid = np.linspace(p0 + 0.001, min(0.999, p0 + 0.5), 300)
            for p_try in grid:
                if _binomial_power(p0, p_try, n, alpha, alternative) >= power:
                    p1_min = float(p_try)
                    break
        expl = (f"Min detectable \u03c0\u2081 for binomial exact test with N = {n}, "
                f"\u03c0\u2080 = {p0:.3f}, \u03b1 = {alpha}, power = {power}.")
        summary = {"Test": "Binomial Exact", "N": n, "\u03c0\u2080": p0,
                   "\u03c0\u2081 (min detectable)": round(p1_min, 4) if p1_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n = p.get("n_total", 0)
        alpha_max = None
        if p0 != p1 and n > 0:
            # Power is a step function of alpha; choose the smallest alpha on
            # a fine grid that reaches the target.
            for a in np.linspace(1e-6, 0.5, 1000):
                if _binomial_power(p0, p1, n, float(a), alternative) >= power:
                    alpha_max = float(a)
                    break
        expl = (f"Required \u03b1 for binomial exact test with N = {n}, "
                f"\u03c0\u2080 = {p0:.3f}, \u03c0\u2081 = {p1:.3f}, power = {power}.")
        summary = {"Test": "Binomial Exact", "N": n,
                   "\u03b1 (required)": round(alpha_max, 4) if alpha_max is not None else "not achievable",
                   "Power": round(power, 4)}
    return _pack(mode, expl, None, summary)


_t("binomial", label="Binomial Exact Test",
   params=[{"name": "p0", "label": "Null proportion (\u03c0\u2080)", "kind": "number",
            "default": 0.5, "min": 0.001, "max": 0.999, "step": 0.01},
           {"name": "p1", "label": "Alternative proportion (\u03c0\u2081)", "kind": "number",
            "default": 0.65, "min": 0.001, "max": 0.999, "step": 0.01},
           _N, _ALPHA, _POWER, _ALT], compute=_binomial)


# ── Simulation-based Power (Monte Carlo) ─────────────────────────────────

def _simulate(mode, p):
    import numpy as np
    from scipy.stats import ttest_ind, mannwhitneyu

    sim_test = p.get("sim_test", "Independent t-test (pooled)")
    alpha = float(p.get("alpha", 0.05))
    n_sim = max(10, min(int(p.get("n_sim", 1000)), 10000))
    n_per = max(2, int(p.get("n_per", 50)))
    dist_type = p.get("dist_type", "Normal")
    seed = int(p.get("seed", 42))
    mu1 = float(p.get("mu1", 0))
    mu2 = float(p.get("mu2", 0.5))
    sd = float(p.get("sd", 1))

    def run_power(n_per, n_sim, rng):
        rejects = 0
        if sim_test == "Two-proportion z-test":
            p1 = float(p.get("p1_s", 0.3))
            p2 = float(p.get("p2_s", 0.5))
            for _ in range(n_sim):
                x1 = rng.binomial(n_per, p1)
                x2 = rng.binomial(n_per, p2)
                p_hat = (x1 + x2) / (2.0 * n_per)
                se = math.sqrt(max(p_hat * (1.0 - p_hat) * (2.0 / n_per), 1e-15))
                z = (x1 / n_per - x2 / n_per) / se
                pval = 2.0 * norm.sf(abs(z))
                if pval < alpha:
                    rejects += 1
        else:
            if dist_type == "Skewed (Exponential)":
                def rvs(mu, sd, size):
                    return rng.exponential(sd, size=size) + mu
            elif dist_type in ("Light-tailed (Uniform)", "Heavy-tailed (Uniform)"):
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
        rng = np.random.default_rng(seed)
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
                f"Config: {sim_test}, {dist_desc}, {es_desc}, seed = {seed}.")
        res = _pack(mode, expl, None, {
            "Test": sim_test, "Target Power": f"{target:.0%}",
            "Required N per group": found,
            "Simulated Power": f"{empirical:.1%}",
            "95% CI": f"{ci_lo:.1%} \u2013 {ci_hi:.1%}",
            "Simulations (n_sim)": n_sim, "Seed": seed, "\u03b1": alpha,
        })
        if empirical < target:
            res["blocks"].append(warning(
                f"The confirmation run reached {empirical:.1%}, below the "
                f"{target:.1%} target because of Monte Carlo noise. Increase "
                "the number of simulations or treat the reported N as provisional."))
        return res

    rng = np.random.default_rng(seed)
    empirical = run_power(n_per, n_sim, rng)
    ci_lo, ci_hi = ci(empirical, n_sim)
    expl = (f"Monte Carlo simulation complete \u2014 **empirical power = {empirical:.1%}** "
            f"(95% CI {ci_lo:.1%}\u2013{ci_hi:.1%}) at n = {n_per}/group, \u03b1 = {alpha}.\n\n"
            f"Config: {sim_test}, {dist_desc}, {es_desc}, seed = {seed}.")
    return _pack(mode, expl, None, {
        "Test": sim_test, "N per group": n_per,
        "Empirical Power": f"{empirical:.1%}",
        "95% CI": f"{ci_lo:.1%} \u2013 {ci_hi:.1%}",
        "Simulations (n_sim)": n_sim, "Seed": seed, "\u03b1": alpha,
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
            {"value": "Light-tailed (Uniform)", "label": "Light-tailed (Uniform)"},
        ],
        "when": {"sim_test": ["Independent t-test (pooled)", "Welch's t-test",
                              "Mann-Whitney U test"]},
        "help": "Normal = standard normal. Exponential = right-skewed with the same SD. Uniform = light tails."},
       {"name": "seed", "label": "Random seed", "kind": "number",
        "default": 42, "min": 0, "max": 2147483647, "step": 1,
        "help": "Same seed and inputs reproduce the same Monte Carlo estimate."},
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
    d = p["effect_size"]  # non-inferiority margin δ
    alpha, power = p["alpha"], p["power"]
    sd = p.get("sd", 1.0)
    if mode == "A Priori":
        n_total = core.noninferiority_n(d, sd, alpha, power)
        n_per = n_total // 2
        pwr = core.noninferiority_power(d, sd, n_total, alpha) if n_total else 0.0
        expl = (f"Required n = {n_per} per group (N = {n_total}) for non-inferiority "
                f"with margin δ = {d:.3f}, SD = {sd:.3f}, α = {alpha}, power = {power}.")
        summary = {"Test": "Non-inferiority", "N": n_total, "Per group": n_per,
                   "Margin (δ)": round(d, 4), "\u03b1": alpha, "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_per = int(np.ceil(n_total / 2)) if n_total else 0
        pwr = core.noninferiority_power(d, sd, n_total, alpha) if n_total else 0.0
        expl = (f"Post-hoc power for non-inferiority with n = {n_per} per group, "
                f"δ = {d:.3f}, SD = {sd:.3f}, α = {alpha}.")
        summary = {"Test": "Non-inferiority", "N": n_total, "Per group": n_per,
                   "Margin (δ)": round(d, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_per = int(np.ceil(n_total / 2)) if n_total else 0
        d_min = core.noninferiority_effect(n_total, sd, alpha, power) if n_total else None
        pwr = power
        expl = (f"Min detectable margin for non-inferiority with n = {n_per} per group, "
                f"SD = {sd:.3f}, α = {alpha}, power = {power}.")
        summary = {"Test": "Non-inferiority", "N": n_total, "Per group": n_per,
                   "\u03b4 (min detectable)": round(d_min, 4) if d_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_per = int(np.ceil(n_total / 2)) if n_total else 0
        alpha_req = core.noninferiority_alpha(d, sd, n_total, power) if n_total else None
        pwr = power
        expl = (f"Required \u03b1 for non-inferiority with n = {n_per} per group, "
                f"δ = {d:.3f}, SD = {sd:.3f}, power = {power}.")
        summary = {"Test": "Non-inferiority", "N": n_total, "Per group": n_per,
                   "Margin (δ)": round(d, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "non_inferiority", mode, n_total=n_total,
        n_per_group=(n_total / 2,) if n_total else None,
        effect=d, effect_scale="margin", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["one-sided non-inferiority", f"SD = {sd:.2f}"])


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
    f_eff = p["effect_size"]
    alpha, power = p["alpha"], p["power"]
    n_groups = p.get("n_groups", 2)
    n_time = p.get("n_time", 3)
    if mode == "A Priori":
        raw = core.mixed_anova_n_for_power(
            f_eff, n_groups, n_time, alpha, power)
        n_total = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.mixed_anova_power(
            f_eff, n_groups, n_time, n_total, alpha) if n_total else 0.0
        expl = (f"Required N = {n_total} for mixed ANOVA interaction with f = {f_eff:.3f}, "
                f"{n_groups} groups × {n_time} time points, α = {alpha}, power = {power}.")
        summary = {"Test": "Mixed ANOVA", "N": n_total,
                   "Per group": round(n_total / n_groups, 1) if n_total else 0,
                   "Groups": n_groups, "Time points": n_time,
                   "Cohen's f": round(f_eff, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.mixed_anova_power(
            f_eff, n_groups, n_time, n_total, alpha) if n_total else 0.0
        expl = (f"Post-hoc power for mixed ANOVA interaction with N = {n_total}, "
                f"{n_groups} groups × {n_time} time points, f = {f_eff:.3f}, α = {alpha}.")
        summary = {"Test": "Mixed ANOVA", "N": n_total,
                   "Per group": round(n_total / n_groups, 1) if n_total else 0,
                   "Groups": n_groups, "Time points": n_time,
                   "Cohen's f": round(f_eff, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        f_min = core.mixed_anova_effect(
            n_total, n_groups, n_time, alpha, power) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Cohen's f for mixed ANOVA interaction with N = {n_total}, "
                f"{n_groups} groups × {n_time} time points, α = {alpha}, power = {power}.")
        summary = {"Test": "Mixed ANOVA", "N": n_total,
                   "Per group": round(n_total / n_groups, 1) if n_total else 0,
                   "Groups": n_groups, "Time points": n_time,
                   "f (min detectable)": round(f_min, 4) if f_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.mixed_anova_alpha(
            f_eff, n_groups, n_time, n_total, power) if n_total > 0 else None
        pwr = power
        expl = (f"Required α for mixed ANOVA interaction with N = {n_total}, "
                f"{n_groups} groups × {n_time} time points, f = {f_eff:.3f}, power = {power}.")
        summary = {"Test": "Mixed ANOVA", "N": n_total,
                   "Per group": round(n_total / n_groups, 1) if n_total else 0,
                   "Groups": n_groups, "Time points": n_time,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "mixed_anova", mode, n_total=n_total,
        n_per_group=(n_total / n_groups,) if n_total else None,
        effect=f_eff, effect_scale="f", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["between x within interaction", "noncentral F"])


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
    f_eff = p["effect_size"]
    alpha, power = p["alpha"], p["power"]
    degree = p.get("degree", 2)

    if mode == "A Priori":
        raw = core.polynomial_n_for_power(f_eff, degree, alpha, power)
        n_total = int(np.ceil(raw)) if raw is not None else 0
        pwr = core.polynomial_power(f_eff, degree, n_total, alpha) if n_total else 0.0
        expl = (f"Required N = {n_total} for detecting the degree-{degree} polynomial term "
                f"with f = {f_eff:.3f}, α = {alpha}, power = {power}.")
        summary = {"Test": "Polynomial Regression", "N": n_total,
                   "Degree": degree, "Cohen's f": round(f_eff, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        pwr = core.polynomial_power(f_eff, degree, n_total, alpha) if n_total else 0.0
        expl = (f"Post-hoc power for degree-{degree} polynomial with N = {n_total}, "
                f"f = {f_eff:.3f}, α = {alpha}.")
        summary = {"Test": "Polynomial Regression", "N": n_total,
                   "Degree": degree, "Cohen's f": round(f_eff, 4),
                   "\u03b1": alpha, "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        f_min = core.polynomial_effect(
            n_total, degree, alpha, power) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Cohen's f for degree-{degree} polynomial with N = {n_total}, "
                f"α = {alpha}, power = {power}.")
        summary = {"Test": "Polynomial Regression", "N": n_total,
                   "Degree": degree,
                   "f (min detectable)": round(f_min, 4) if f_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.polynomial_alpha(
            f_eff, degree, n_total, power) if n_total > 0 else None
        pwr = power
        expl = (f"Required α for degree-{degree} polynomial with N = {n_total}, "
                f"f = {f_eff:.3f}, power = {power}.")
        summary = {"Test": "Polynomial Regression", "N": n_total,
                   "Degree": degree,
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "polynomial_regression", mode, n_total=n_total,
        effect=f_eff, effect_scale="f", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["one polynomial term", "noncentral F"])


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
    event_rate = p.get("event_rate", 0.5)
    if hr <= 0 or hr == 1 or event_rate <= 0:
        raise ValueError("HR must be positive and different from 1; event rate must be positive.")
    ln_hr = abs(np.log(hr))
    if mode == "A Priori":
        n_total = core.parametric_survival_n(hr, event_rate, alpha, power)
        n_events = int(round(n_total * event_rate))
        pwr = core.parametric_survival_power(hr, event_rate, n_total, alpha) if n_total else 0.0
        expl = (f"Required N = {n_total} for survival analysis with HR = {hr:.3f}, "
                f"event rate = {event_rate:.2f}, α = {alpha}, power = {power}. "
                f"Need ~{n_events} events.")
        summary = {"Test": "Survival (Schoenfeld)", "N": n_total,
                   "Events": n_events, "HR": round(hr, 4),
                   "Event rate": round(event_rate, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_events = int(n_total * event_rate)
        pwr = core.parametric_survival_power(hr, event_rate, n_total, alpha)
        expl = (f"Post-hoc power for survival with N = {n_total}, "
                f"events = {n_events}, HR = {hr:.3f}, α = {alpha}.")
        summary = {"Test": "Survival (Schoenfeld)", "N": n_total,
                   "Events": n_events, "HR": round(hr, 4),
                   "Event rate": round(event_rate, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        n_events = int(n_total * event_rate)
        hr_min = core.parametric_survival_effect(
            n_total, event_rate, alpha, power,
            direction=1.0 if hr > 1 else -1.0) if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable hazard ratio for survival with N = {n_total}, "
                f"events = {n_events}, event rate = {event_rate:.2f}, "
                f"α = {alpha}, power = {power}.")
        summary = {"Test": "Survival (Schoenfeld)", "N": n_total,
                   "Events": n_events,
                   "HR (min detectable)": round(hr_min, 4) if hr_min is not None else "\u2014",
                   "Event rate": round(event_rate, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        n_events = int(n_total * event_rate)
        alpha_req = core.parametric_survival_alpha(
            hr, event_rate, n_total, power) if n_total > 0 else None
        pwr = power
        expl = (f"Required α for survival with N = {n_total}, events = {n_events}, "
                f"HR = {hr:.3f}, power = {power}.")
        summary = {"Test": "Survival (Schoenfeld)", "N": n_total,
                   "Events": n_events, "HR": round(hr, 4),
                   "Event rate": round(event_rate, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "parametric_survival", mode, n_total=n_total,
        n_events=n_events, effect=hr, effect_scale="HR", alpha=alpha,
        target_power=power, achieved_power=pwr,
        assumptions=["proportional hazards", "Schoenfeld formula"])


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
    d = p["effect_size"]
    alpha, power = p["alpha"], p["power"]
    if mode == "A Priori":
        n_per = core.permutation_n(d, alpha, power, "two-sided")
        n_total = 2 * n_per
        pwr = core.permutation_power(d, n_total, alpha, "two-sided")
        expl = (f"Required n = {n_per} per group (N = {n_total}) for a permutation test "
                f"with d = {d:.3f}, α = {alpha}, power = {power} (t-test approximation).")
        summary = {"Test": "Permutation Test", "n per group": n_per, "N": n_total,
                   "Cohen's d": round(d, 4), "\u03b1": alpha,
                   "Power": round(power, 4)}
    elif mode == "Post Hoc":
        n_total = p.get("n_total", 0)
        n_per = n_total // 2
        pwr = core.permutation_power(d, n_total, alpha, "two-sided") if n_total > 0 else 0.0
        expl = (f"Post-hoc power for a permutation test with n = {n_per} per group, "
                f"d = {d:.3f}, α = {alpha}.")
        summary = {"Test": "Permutation Test", "n per group": n_per, "N": n_total,
                   "Cohen's d": round(d, 4), "\u03b1": alpha,
                   "Power": round(float(pwr), 4)}
    elif mode == "Sensitivity":
        n_total = p.get("n_total", 0)
        d_min = core.permutation_effect(n_total, alpha, power, "two-sided") if n_total > 0 else None
        pwr = power
        expl = (f"Min detectable Cohen's d for a permutation test with N = {n_total}, "
                f"α = {alpha}, power = {power} (t-test approximation).")
        summary = {"Test": "Permutation Test", "n per group": n_total // 2, "N": n_total,
                   "d (min detectable)": round(d_min, 4) if d_min is not None else "\u2014",
                   "\u03b1": alpha, "Power": round(power, 4)}
    else:  # Criterion
        n_total = p.get("n_total", 0)
        alpha_req = core.permutation_alpha(d, n_total, power, "two-sided") if n_total > 0 else None
        pwr = power
        expl = (f"Required α for a permutation test with N = {n_total}, "
                f"d = {d:.3f}, power = {power}.")
        summary = {"Test": "Permutation Test", "n per group": n_total // 2, "N": n_total,
                   "Cohen's d": round(d, 4),
                   "\u03b1 (required)": round(alpha_req, 4) if alpha_req is not None else "not achievable",
                   "Power": round(power, 4)}
    res = _pack(mode, expl, None, summary)
    return _attach_meta(
        res, "permutation_test", mode, n_total=n_total,
        n_per_group=(n_total / 2,) if n_total else None,
        effect=d, effect_scale="d", alpha=alpha, target_power=power,
        achieved_power=pwr, assumptions=["two-sample t approximation"])


_t("permutation_test", label="General Permutation Test",
   params=[
       {"name": "effect_size", "label": "Cohen's d", "kind": "number",
        "default": 0.5, "min": 0.001, "max": 5, "step": 0.01},
       _ALPHA, _POWER, _N, _DROPOUT,
   ], compute=_permutation_test_power)


# ── Spec ──────────────────────────────────────────────────────────────────

# Phase 0: only advertise modes that are implemented well enough to return a
# meaningful primary result. Compromise is disabled until it uses each test's
# own kernel and the UI exposes N/cost-ratio.
_DEFAULT_MODES = ["A Priori", "Post Hoc", "Sensitivity", "Criterion", "Compromise"]
_MODE_SUPPORT: dict[str, list[str]] = {
    "simulation": ["A Priori", "Post Hoc"],
    "precision": ["A Priori", "Post Hoc", "Sensitivity"],
    "pilot": ["A Priori"],
    "survey": ["A Priori"],
    "assurance": ["A Priori", "Post Hoc", "Criterion"],
}

# Calculations that use a documented approximation rather than an exact
# reference kernel. They remain available, carry an Approximate badge, and
# say so in the result.
_CAUTION_NOTES: dict[str, str] = {
    "rm_anova": "Repeated-measures ANOVA uses an approximate design definition; "
                "the required N is under validation. Prefer the Trial Design module "
                "for a confirmatory RM-ANOVA sample size.",
    "friedman": "Friedman power uses an approximate noncentral-F adaptation and "
                "is under validation. Cross-check with simulation before use.",
    "kappa": "Kappa power uses a simplified variance approximation. The result "
             "depends on marginal agreement; validate with a dedicated method.",
    "manova": "MANOVA power uses approximate df/NCP formulas and currently assumes "
              "a Pillai-type approximation unless noted. Validate against simulation.",
    "logistic": "Logistic power uses a Wald approximation and does not distinguish "
                "binary from continuous predictors. Validate with pmsampsize/WebPower.",
    "fisher": "Fisher exact power uses an asymptotic ARE approximation, not exact "
              "enumeration. It is conservative; use exact software for critical work.",
    "cluster_rct": "Cluster RCT power approximates the cluster-level degrees of "
                   "freedom. Use the Trial Design module's WebPower path for a "
                   "confirmatory design.",
    "pauc": "Partial-AUC power uses the binormal model and an asymptotic variance "
            "(checked by simulation to within about 2%); the estimate is slightly biased "
            "in small samples. Prefer at least 50 subjects per group.",
    "nma": "Network meta-analysis power assumes equal-sized two-arm trials, consistency "
           "and a known heterogeneity \u03c4; with \u03c4 estimated from few trials, power "
           "will be lower. Treat the result as a planning guide.",
}


def _build_spec():
    types = {}
    for tid, tdef in _TYPES.items():
        modes = _MODE_SUPPORT.get(tid, _DEFAULT_MODES)
        if tid == "survey":
            validation = "validated"
        elif tid in ("precision", "pilot", "simulation"):
            validation = "heuristic"
        elif tid == "fisher":
            validation = "mixed"
        elif tid in _CAUTION_NOTES:
            validation = "approximate"
        else:
            validation = "validated"
        types[tid] = {
            "label": tdef["label"],
            "params": tdef["params"],
            "modes": modes,
            "solve_for": {m: _solve_for(tid, m) for m in modes},
            "validation": validation,
        }
    return {
        "meta": {
            "label": "Power & Sample Size Calculator",
            "description": "A priori, post-hoc, sensitivity, criterion, and compromise power analysis for 43 statistical tests, plus precision and pilot-study planners.",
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
                        {"value": "Sidak", "label": "Šidák"},
                        {"value": "Holm-Bonferroni", "label": "Holm-Bonferroni (worst-case)"},
                        {"value": "Benjamini-Hochberg (FDR)", "label": "Benjamini-Hochberg (approximate)"},
                    ],
                    "help": "Bonferroni and Šidák control the family-wise error rate. Holm is shown at its conservative worst-case threshold. BH uses a mid-rank approximation because the planned test's rank is unknown."},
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


from calculators import power_extra as _extra  # noqa: E402  (ADDITIONS_BACKLOG calculators)

_extra.register(_t)
_SENSITIVITY_SOLVED.update({tid: g["effect"][0] for tid, g in _extra.GENERIC.items()})
_FORMULAS.update({tid: {m: f for m in _DEFAULT_MODES} for tid, f in _extra.FORMULAS.items()})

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
    return result("power", "Power Analysis", blocks)


_EFFECT_META = {
    "logistic": ("or", "OR"),
    "equiv": ("margin", "equivalence margin"),
    "rm_anova": ("effect_size", "f"),
    "twoway_anova": ("f_a", "f"),
    "roc_auc": ("auc", "AUC"),
    "kappa": ("kappa", "\u03ba"),
    "cluster_rct": ("effect_size", "d"),
    "manova": ("f2", "f\u00b2"),
    "non_inferiority": ("effect_size", "margin"),
    "mixed_anova": ("effect_size", "f"),
    "polynomial_regression": ("effect_size", "f"),
    "parametric_survival": ("hazard_ratio", "HR"),
    "rmst": ("hr", "HR"),
    "gee": ("effect_size", "\u0394/\u03c3"),
    "permutation_test": ("effect_size", "d"),
    "binomial": ("p1", "risk difference"),
    "fisher": ("p1", "risk difference"),
    "two_prop": ("prop1", "risk difference"),
    "one_prop": ("prop_alt", "risk difference"),
}


def _attach_meta_from_summary(res, test_id, mode, params, alpha, target_power):
    """Attach structured meta for any calculator, using params when possible."""
    if "meta" in res:
        return res
    summary = {}
    warnings = []
    for b in res.get("blocks", []):
        if b.get("type") == "table" and b.get("title") == "Summary":
            summary = {str(row[0]): row[1] for row in b.get("data", [])}
        elif b.get("type") in ("warning", "error"):
            warnings.append(str(b.get("content", "")))
    n_total = None
    n_pairs = None
    n_events = None
    n_per_group = None
    for key in ("N", "n", "Pairs (N)", "Pairs (n)", "Total N",
                "Sample size per group", "Per group (n)", "Per cell (n)",
                "n per group", "N per group"):
        if key in summary:
            try:
                value = float(summary[key])
            except (TypeError, ValueError):
                continue
            if key == "Pairs (n)":
                n_pairs = value
            n_total = value
            break
    if test_id == "simulation" and "Required N per group" in summary:
        try:
            n_per = float(summary["Required N per group"])
            n_per_group = (n_per,)
            n_total = n_per * 2
        except (TypeError, ValueError):
            pass
    for key in ("Per group (n)", "Per group", "n per group",
                "N per group", "Per cell (n)"):
        if key in summary:
            try:
                n_per_group = (float(summary[key]),)
            except (TypeError, ValueError):
                pass
            break
    if "Events" in summary:
        try:
            n_events = float(summary["Events"])
        except (TypeError, ValueError):
            pass
    achieved = target_power
    for key in ("Power", "Power (1\u2212\u03b2)", "Empirical Power", "Simulated Power"):
        if key in summary:
            try:
                achieved = float(summary[key])
            except (TypeError, ValueError):
                pass
            break
    effect = None
    effect_scale = ""
    spec = _EFFECT_META.get(test_id)
    if spec:
        key, effect_scale = spec
        if test_id == "twoway_anova":
            key = {"A": "f_a", "B": "f_b", "AB": "f_ab"}.get(
                params.get("focus", "A"), "f_a")
        try:
            effect = float(params.get(key))
        except (TypeError, ValueError):
            effect = None
        if test_id in ("fisher", "two_prop") and effect is not None:
            other = params.get("p2", params.get("prop2"))
            try:
                effect = abs(float(other) - effect)
            except (TypeError, ValueError):
                pass
        elif test_id == "binomial" and effect is not None:
            try:
                effect = abs(float(params.get("p1")) - effect)
            except (TypeError, ValueError):
                pass
        elif test_id == "one_prop" and effect is not None:
            try:
                effect = abs(effect - float(params.get("prop_null")))
            except (TypeError, ValueError):
                pass
    if effect is None:
        for key, scale in (
            ("Cohen\u2019s d", "d"), ("Cohen\u2019s d\u209c", "d_z"),
            ("Cohen\u2019s f", "f"), ("f (min detectable)", "f"),
            ("R\u00b2", "R2"), ("R\u00b2 (min detectable)", "R2"),
            ("r", "r"), ("r (min detectable)", "r"),
            ("HR", "HR"), ("HR (min detectable)", "HR"),
            ("OR", "OR"), ("OR (min detectable)", "OR"),
            ("AUC", "AUC"), ("AUC (min detectable)", "AUC"),
        ):
            if key in summary:
                try:
                    effect = float(summary[key])
                except (TypeError, ValueError):
                    effect = None
                effect_scale = scale
                break
    status = "approximate" if test_id in _CAUTION_NOTES else "ok"
    if test_id == "fisher" and params.get("method") == "Exact (two-sided)":
        status = "ok"
    if test_id == "two_prop" and params.get("method") == "Exact (Fisher)":
        status = "ok"
    meta = core.PowerResult(
        test_id=test_id, mode=mode, solved_for=_solve_for(test_id, mode) or "",
        sample=core.Sample(n_total=n_total, n_pairs=n_pairs, n_events=n_events,
                           n_per_group=n_per_group),
        effect=effect, effect_scale=effect_scale, alpha=float(alpha),
        target_power=float(target_power), achieved_power=float(achieved),
        status=status,
        warnings=warnings,
    ).as_dict()
    res["meta"] = meta
    return res


def _attach_meta(res, test_id, mode, *, n_total=None, n_per_group=None,
                 n_pairs=None, n_events=None, n_clusters=None,
                 effect=None, effect_scale="", alpha=0.05,
                 target_power=0.8, achieved_power=0.0, status=None,
                 warnings=None, assumptions=None, has_power=True, confidence=None):
    """Attach the structured primary result used by plots/reports/tests."""
    if status is None:
        status = "approximate" if test_id in _CAUTION_NOTES else "ok"
    sample = core.Sample(
        n_total=n_total,
        n_per_group=tuple(n_per_group) if n_per_group else None,
        n_pairs=n_pairs,
        n_events=n_events,
        n_clusters=tuple(n_clusters) if n_clusters else None,
    )
    meta = core.PowerResult(
        test_id=test_id,
        mode=mode,
        solved_for=_solve_for(test_id, mode) or "",
        sample=sample,
        effect=effect,
        effect_scale=effect_scale,
        alpha=float(alpha),
        target_power=float(target_power),
        achieved_power=float(achieved_power),
        status=status,
        has_power=bool(has_power),
        confidence=None if confidence is None else float(confidence),
        warnings=list(warnings or []),
        assumptions=list(assumptions or []),
    ).as_dict()
    res["meta"] = meta
    return res


# ── Power at arbitrary N ─────────────────────────────────────────────────

def _compute_power_for_n(type_id, params, n, alpha):
    """Return power for *type_id* at sample size *n* and *alpha*.

    Returns NaN on unexpected exceptions so the power curve visibly shows
    an undefined region (and surfaces a warning) instead of silently
    plotting power = 0 (audit 2.4).
    """
    import math as _math

    try:
        alternative = params.get("alternative", "two-sided")
        if type_id in _extra.GENERIC:
            return _extra.power_at(type_id, params, n, alpha)
        if type_id in ("one_mean", "paired"):
            return core.t_power(params["effect_size"], n, alpha, alternative)
        elif type_id == "two_means":
            ratio = params.get("ratio", 1)
            n1 = n / (1.0 + ratio) if ratio > 0 else n / 2.0
            return core.t_power(params["effect_size"], n1, alpha,
                                alternative, n1 * ratio)
        elif type_id == "one_prop":
            if params.get("method") == "Exact binomial":
                return _binomial_power(
                    params["prop_null"], params["prop_alt"], n, alpha, alternative)
            return core.prop_one_power(
                params["prop_null"], params["prop_alt"], n, alpha, alternative)
        elif type_id == "two_prop":
            ratio = params.get("ratio", 1)
            n1 = n / (1.0 + ratio) if ratio > 0 else n / 2.0
            if params.get("method") == "Exact (Fisher)":
                return core.fisher_exact_power(
                    params["prop1"], params["prop2"], n1, n - n1, alpha)
            return core.prop_two_power(
                params["prop1"], params["prop2"], n1, alpha, alternative, ratio)
        elif type_id == "anova":
            return core.anova_power(
                params["effect_size"], n, params["k_groups"], alpha)
        elif type_id == "correlation":
            return core.correlation_power(
                params["effect_size"], n, alpha, alternative)
        elif type_id == "regression":
            return core.regression_power(
                params["effect_size"], n, params["k_predictors"], alpha)
        elif type_id == "logistic":
            k = params["k"]
            ev_rate, or_val = params["event_rate"], params["or"]
            return _logistic_power(k, ev_rate, or_val, n, alpha, alternative)
        elif type_id == "chisq":
            return core.chi2_power(params["effect_size"], params["df"], n, alpha)
        elif type_id == "mannwhitney":
            return core.mw_power(
                params["effect_size"], n, alpha,
                params.get("are", 0.86), alternative)
        elif type_id == "logrank":
            ev_frac = _logrank_event_fraction(params)
            return core.logrank_power(
                np.log(params["hr"]), n * ev_frac, alpha,
                params.get("ratio", 1.0))
        elif type_id == "cox":
            return core.cox_power(
                np.log(params["hr"]), n * params["event_rate"],
                params["sd_x"], params["r2_x"], alpha)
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
            rows, cols = params["rows"], params["cols"]
            focus = params["focus"]
            if focus == "A":
                f_use, df1 = params["f_a"], rows - 1
            elif focus == "B":
                f_use, df1 = params["f_b"], cols - 1
            else:
                f_use, df1 = params["f_ab"], (rows - 1) * (cols - 1)
            df2 = n - rows * cols
            if df2 <= 0 or df1 <= 0:
                return 0.0
            return _f_power(df1, df2, f_use ** 2 * n, alpha)
        elif type_id == "roc_auc":
            return core.roc_power(
                params["auc"], params["null_auc"], params.get("ratio", 1.0), n, alpha)
        elif type_id == "roc_compare":
            ratio = params.get("ratio", 1.0)
            return core.roc_compare_power(params["auc"], params["auc2"], params.get("r", 0.0), ratio,
                                          n / (1.0 + ratio), alpha)
        elif type_id == "acceptance":
            nn = int(round(n))
            c = next((cc for cc in range(nn + 1)
                      if acceptance_pa(nn, cc, params["aql"]) >= 1 - alpha), nn)
            return 1 - acceptance_pa(nn, c, params["ltpd"])
        elif type_id == "kappa":
            return core.kappa_power(
                params["kappa"], params["null_kappa"], n, alpha)
        elif type_id == "cluster_rct":
            return core.cluster_power(
                params["effect_size"], n, params["icc"], params["cluster_size"],
                params.get("ratio", 1.0), alpha,
                params.get("alternative", "two-sided"))
        elif type_id == "wilcoxon_sr":
            return core.wsr_power(
                params["effect_size"], n, alpha, params.get("are", 0.955),
                params.get("alternative", "two-sided"))
        elif type_id == "kruskal":
            return core.kruskal_power(
                params["effect_size"], n, params["k_groups"], alpha,
                params.get("are", 0.955))
        elif type_id == "friedman":
            return core.friedman_power(
                params["w"], params["k"], params["m"], n, alpha,
                params.get("are", 0.955))
        elif type_id == "mcnemar":
            return core.mcnemar_power(
                params["p_b"], params["p_c"], n, alpha, alternative)
        elif type_id == "fisher":
            ratio = params.get("ratio", 1.0)
            n1 = n / (1.0 + ratio) if ratio > 0 else n / 2.0
            n2 = n - n1
            if params.get("method") == "Exact (two-sided)":
                return core.fisher_exact_power(params["p1"], params["p2"], n1, n2, alpha)
            return core.prop_two_power(
                params["p1"], params["p2"], n1 * params.get("are", 0.833),
                alpha, params.get("alternative", "two-sided"), ratio)
        elif type_id == "manova":
            return core.manova_power(
                params["k_groups"], params["dv"], params["f2"], params["rho"],
                n, alpha, params.get("manova_test", "Pillai's Trace"))
        elif type_id == "binomial":
            return _binomial_power(
                params["p0"], params["p1"], n, alpha,
                params.get("alternative", "two-sided"))
        elif type_id == "non_inferiority":
            return core.noninferiority_power(
                params["effect_size"], params.get("sd", 1.0), n, alpha)
        elif type_id == "mixed_anova":
            return core.mixed_anova_power(
                params["effect_size"], params.get("n_groups", 2),
                params.get("n_time", 3), n, alpha)
        elif type_id == "polynomial_regression":
            return core.polynomial_power(
                params["effect_size"], params.get("degree", 2), n, alpha)
        elif type_id == "rmst":
            return core.rmst_power(*_rmst_args(params), n, params.get("ratio", 1.0), alpha,
                                   params.get("alternative", "two-sided"))
        elif type_id == "gee":
            return core.gee_power(params["effect_size"], int(params.get("n_time", 4)),
                                  float(params.get("rho", 0.5)),
                                  "slope" if str(params.get("contrast", "mean")).startswith("slope") else "mean",
                                  n, params.get("ratio", 1.0), alpha, params.get("alternative", "two-sided"))
        elif type_id == "parametric_survival":
            return core.parametric_survival_power(
                params.get("hazard_ratio", 0.7), params.get("event_rate", 0.5), n, alpha)
        elif type_id == "permutation_test":
            return core.permutation_power(
                params["effect_size"], n, alpha,
                params.get("alternative", "two-sided"))
        elif type_id in ("precision", "pilot", "survey"):
            # These are precision/pilot calculators, not hypothesis tests;
            # no power curve is rendered for them.
            return 0.0
        return 0
    except Exception:
        return float("nan")


# ── Power curve figure ───────────────────────────────────────────────────

def _power_curve_fig(type_id, params, n_total, alpha, power, alternative):
    """Return a Plotly figure: power vs N for multiple alpha levels."""
    import plotly.graph_objects as go

    max_n = max(n_total * 3, 30)
    min_n = max(2, int(max(n_total / 4, 5)))
    grid = np.unique(np.round(np.geomspace(min_n, max_n, 80)).astype(int))
    n_range = np.unique(np.sort(np.append(grid, [max(2, int(n_total))])))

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


def _precision_curve_fig(params, n_total):
    """CI half-width versus N for the precision calculator."""
    import plotly.graph_objects as go

    ptype = params.get("param_type", "Mean")
    cl = float(params.get("conf_level", 95))
    deff = float(params.get("design_effect", 1.0))
    pop = float(params.get("population_size", 0.0))
    n_min = max(3, int(n_total * 0.4))
    n_max = max(n_min + 4, int(n_total * 2.0))
    n_range = np.unique(np.round(np.linspace(n_min, n_max, 60)).astype(int))
    if ptype == "Mean":
        sd = float(params.get("sd", 1.0))
        hw = [core.precision_halfwidth_mean(n, sd, cl, deff, pop) for n in n_range]
        target = float(params.get("half_width", 0.5))
        label = f"Mean CI half-width (SD = {sd:g})"
    else:
        prop = float(params.get("prop", 0.5))
        hw = [core.precision_halfwidth_prop(n, prop, cl, deff, pop) for n in n_range]
        target = float(params.get("half_width", 0.5))
        label = f"Proportion CI half-width (p = {prop:g})"
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=n_range.tolist(), y=hw, mode="lines",
        name=label, line=dict(color="#00BFFF", width=3)))
    fig.add_hline(y=target, line_dash="dash", line_color="orange",
                  annotation_text=f"Target half-width ({target:g})")
    fig.add_vline(x=int(n_total), line_dash="dot", line_color="green",
                  annotation_text=f"N = {int(n_total)}")
    fig.update_layout(
        template="plotly_dark", height=420,
        xaxis_title="Sample Size (N)",
        yaxis_title=f"{cl:.0f}% CI Half-Width")
    return fig


def _exact_fisher_curve_fig(params, n_total, alpha, power):
    """Reduced-grid exact Fisher power curve (enumeration is expensive)."""
    import plotly.graph_objects as go

    ratio = float(params.get("ratio", 1.0))
    n_min = max(4, int(round(n_total * 0.6)))
    n_max = max(n_min + 4, int(round(n_total * 1.4)))
    n_range = np.unique(np.round(np.linspace(n_min, n_max, 8)).astype(int))
    n_range = np.unique(np.append(n_range, max(2, int(n_total))))
    pv = []
    for n in n_range:
        n1 = int(np.ceil(n / (1.0 + ratio))) if ratio > 0 else n // 2
        n2 = int(n - n1)
        pv.append(core.fisher_exact_power(
            params["p1"], params["p2"], n1, n2, alpha))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=n_range.tolist(), y=pv, mode="lines+markers",
        name=f"Exact Fisher (\u03b1 = {alpha:.3f})",
        line=dict(color="#00BFFF", width=3)))
    fig.add_hline(y=power, line_dash="dash", line_color="orange",
                  annotation_text=f"Target Power ({power:.0%})")
    fig.add_vline(x=int(n_total), line_dash="dot", line_color="green",
                  annotation_text=f"N = {int(n_total)}")
    fig.update_layout(
        template="plotly_dark", height=450,
        title="Exact enumeration; reduced N grid for performance",
        xaxis_title="Sample Size (N)", yaxis_title="Power (1 \u2212 \u03b2)")
    return fig


# ── Distribution plot ────────────────────────────────────────────────────

def _distribution_spec(type_id, params, n_total, alpha, alternative):
    """Describe the actual null/alternative sampling distribution, if known."""
    if n_total is None or n_total <= 0:
        return None
    if type_id == "fisher" and params.get("method") == "Exact (two-sided)":
        return None
    if type_id == "two_prop" and params.get("method") == "Exact (Fisher)":
        return None
    if type_id == "one_prop" and params.get("method") == "Exact binomial":
        return None
    try:
        if type_id in ("one_mean", "paired"):
            return {"family": "t", "df": n_total - 1,
                    "ncp": params["effect_size"] * np.sqrt(n_total),
                    "label": "t", "two_sided": alternative == "two-sided"}
        if type_id == "two_means":
            ratio = params.get("ratio", 1.0)
            n1 = n_total / (1.0 + ratio)
            n2 = n_total - n1
            ncp = params["effect_size"] / np.sqrt(1.0 / n1 + 1.0 / n2)
            return {"family": "t", "df": n1 + n2 - 2, "ncp": ncp,
                    "label": "t", "two_sided": alternative == "two-sided"}
        if type_id == "cluster_rct":
            ratio = params.get("ratio", 1.0)
            deff = 1 + (params["cluster_size"] - 1) * params["icc"]
            n_eff = (n_total / (1.0 + ratio)) / deff
            return {"family": "t", "df": max(2.0 * n_eff - 2, 1),
                    "ncp": params["effect_size"] * np.sqrt(n_eff / 2.0),
                    "label": "t", "two_sided": alternative == "two-sided"}
        if type_id == "anova":
            k = params["k_groups"]
            return {"family": "f", "df1": k - 1, "df2": n_total - k,
                    "ncp": params["effect_size"] ** 2 * n_total, "label": "F"}
        if type_id == "regression":
            k = params["k_predictors"]
            r2 = params["effect_size"]
            f2 = r2 / (1 - r2) if r2 < 1 else 0
            return {"family": "f", "df1": k, "df2": n_total - k - 1,
                    "ncp": f2 * n_total, "label": "F"}
        if type_id == "twoway_anova":
            rows, cols = params["rows"], params["cols"]
            focus = params["focus"]
            if focus == "A":
                f_use, df1 = params["f_a"], rows - 1
            elif focus == "B":
                f_use, df1 = params["f_b"], cols - 1
            else:
                f_use, df1 = params["f_ab"], (rows - 1) * (cols - 1)
            return {"family": "f", "df1": df1, "df2": n_total - rows * cols,
                    "ncp": f_use ** 2 * n_total, "label": "F"}
        if type_id == "mixed_anova":
            g, t = params.get("n_groups", 2), params.get("n_time", 3)
            n_per = n_total / g
            return {"family": "f", "df1": (g - 1) * (t - 1),
                    "df2": g * (n_per - 1) * (t - 1),
                    "ncp": params["effect_size"] ** 2 * n_total, "label": "F"}
        if type_id == "rm_anova":
            k, m = params["k"], params["m"]
            rho, eps = params["rho"], params["epsilon"]
            deff = (1 + (m - 1) * rho) / m
            n_indep = n_total * eps * m / deff
            df1 = (k - 1) * eps
            return {"family": "f", "df1": df1,
                    "df2": max(n_indep - df1, 1.0),
                    "ncp": params["effect_size"] ** 2 * n_indep, "label": "F"}
        if type_id == "polynomial_regression":
            degree = params.get("degree", 2)
            return {"family": "f", "df1": 1, "df2": n_total - degree - 1,
                    "ncp": params["effect_size"] ** 2 * n_total, "label": "F"}
        if type_id == "kruskal":
            k, are = params["k_groups"], params.get("are", 0.955)
            n_eff = n_total * are
            return {"family": "f", "df1": k - 1, "df2": n_eff - k,
                    "ncp": params["effect_size"] ** 2 * n_eff, "label": "F"}
        if type_id == "friedman":
            k, m, are = params["k"], params["m"], params.get("are", 0.955)
            f_fr = np.sqrt(params["w"] / (1 - params["w"])) if params["w"] < 1 else 0
            n_eff = n_total * are / m
            return {"family": "f", "df1": k - 1, "df2": n_eff - k,
                    "ncp": f_fr ** 2 * n_eff, "label": "F"}
        if type_id == "manova":
            k, dv = params["k_groups"], params["dv"]
            dfs = core.manova_df(params.get("manova_test", "Pillai's Trace"),
                                 k, dv, n_total)
            if dfs is None:
                return None
            return {"family": "f", "df1": dfs[0], "df2": dfs[1],
                    "ncp": params["f2"] * n_total * (1 - params["rho"]),
                    "label": "F"}
        if type_id == "chisq":
            return {"family": "chi2", "df": params["df"],
                    "ncp": n_total * params["effect_size"] ** 2, "label": "\u03c7\u00b2"}
        if type_id == "non_inferiority":
            n_per = n_total / 2.0
            if n_per <= 0:
                return None
            return {"family": "z",
                    "ncp": params["effect_size"] / (params["sd"] * np.sqrt(2.0 / n_per)),
                    "label": "z", "two_sided": False}
        if type_id == "parametric_survival":
            events = n_total * params.get("event_rate", 0.5)
            return {"family": "z",
                    "ncp": abs(np.log(params["hazard_ratio"])) * np.sqrt(events) / 2.0,
                    "label": "z", "two_sided": True}
        if type_id == "permutation_test":
            return {"family": "z",
                    "ncp": params["effect_size"] * np.sqrt(n_total / 4.0),
                    "label": "z", "two_sided": alternative == "two-sided"}
        if type_id == "kappa":
            nk = params["null_kappa"] * (1 - params["null_kappa"])
            if nk <= 0:
                return None
            return {"family": "z",
                    "ncp": (params["kappa"] - params["null_kappa"]) * np.sqrt(n_total / nk),
                    "label": "z", "two_sided": True}
        if type_id == "roc_auc":
            v = core.roc_variance(params["auc"], params.get("ratio", 1.0))
            if v <= 0:
                return None
            n_cases = n_total / (1.0 + params.get("ratio", 1.0))
            return {"family": "z",
                    "ncp": (params["auc"] - params["null_auc"]) * np.sqrt(n_cases / v),
                    "label": "z", "two_sided": True}
        # Everything else that has a valid z-approximation NCP.
        if type_id in ("one_prop", "two_prop", "binomial", "mannwhitney",
                       "logistic", "logrank", "cox", "mcnemar", "fisher",
                       "correlation", "wilcoxon_sr"):
            ncp = _compute_ncp(type_id, params, n_total, alternative)
            if ncp is None or ncp <= 0:
                return None
            return {"family": "z", "ncp": ncp, "label": "z",
                    "two_sided": alternative == "two-sided"}
        return None
    except Exception:
        return None


def _compute_ncp(type_id, params, n_total, alternative):
    """Non-centrality parameter for a z-approximation distribution plot.

    Returns None when the test's sampling distribution is not z-based; the
    caller then omits the plot instead of drawing the old fabricated 2.5 shift.
    """
    sqrt_n = np.sqrt(n_total)
    if type_id in ("one_mean", "paired"):
        d = params.get("effect_size", 0.5)
        return d * sqrt_n
    elif type_id == "two_means":
        d = params.get("effect_size", 0.5)
        ratio = params.get("ratio", 1.0)
        n1 = n_total / (1.0 + ratio) if ratio > 0 else n_total / 2.0
        return d * np.sqrt(n1 * ratio / (1.0 + ratio)) if ratio > 0 else 0.0
    elif type_id == "one_prop":
        p0 = params.get("prop_null", 0.5)
        p1 = params.get("prop_alt", 0.7)
        d = abs(p1 - p0) / np.sqrt(p0 * (1 - p0)) if 0 < p0 < 1 else 0
        return d * sqrt_n
    elif type_id == "binomial":
        p0 = params.get("p0", 0.5)
        p1 = params.get("p1", 0.7)
        d = abs(p1 - p0) / np.sqrt(p0 * (1 - p0)) if 0 < p0 < 1 else 0
        return d * sqrt_n
    elif type_id in ("two_prop", "fisher"):
        from statsmodels.stats.proportion import proportion_effectsize
        p1 = params.get("p1", params.get("prop1", 0.5))
        p2 = params.get("p2", params.get("prop2", 0.65))
        ratio = params.get("ratio", 1)
        try:
            h = abs(proportion_effectsize(p2, p1))
        except Exception:
            h = 0.0
        n1 = n_total / (1.0 + ratio) if ratio > 0 else n_total / 2.0
        return h * np.sqrt(n1 * ratio / (1.0 + ratio)) if ratio > 0 else 0.0
    elif type_id == "mcnemar":
        p_b, p_c = params.get("p_b", 0.2), params.get("p_c", 0.4)
        d = abs(p_b - p_c)
        p_disc = p_b + p_c
        return d * sqrt_n / np.sqrt(p_disc) if p_disc > 0 else 0
    elif type_id == "correlation":
        r = params.get("effect_size", 0.3)
        return math.atanh(r) * np.sqrt(max(n_total - 3, 0))
    elif type_id == "mannwhitney":
        p = params.get("effect_size", 0.65)
        if not (0.5 < p < 1):
            return 0.0
        n_per = n_total / 2.0
        return _mw_d(p) * np.sqrt(n_per * params.get("are", 0.86) / 2.0)
    elif type_id == "wilcoxon_sr":
        p = params.get("effect_size", 0.65)
        if not (0.5 < p < 1):
            return 0.0
        return core.wsr_d(p) * np.sqrt(n_total * params.get("are", 0.955) / 2.0)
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
        ev_frac = _logrank_event_fraction(params)
        return _logrank_ncp(
            np.log(params.get("hr", 2)), n_total * ev_frac,
            params.get("ratio", 1.0))
    elif type_id == "cox":
        hr = params.get("hr", 2)
        sd_x = params.get("sd_x", 1)
        r2_x = params.get("r2_x", 0)
        ev_rate = params.get("event_rate", 0.5)
        return abs(np.log(hr)) * sd_x * np.sqrt(ev_rate * (1 - r2_x)) * sqrt_n
    return None


def _fisher_exact_p2(p1, p2_ref, n1, n2, alpha, target_power):
    """Solve the exact-Fisher p\u2082 boundary by bounded bisection.

    Brent-style solvers make exact Fisher expensive because every evaluation
    enumerates all tables.  A bisection in the observed effect direction needs
    only ~18 exact evaluations and is used by both the MDE and Sensitivity
    paths.
    """
    if not (0 < p1 < 1) or not (0 < p2_ref < 1) or n1 < 2 or n2 < 2:
        return None
    if p2_ref == p1:
        return None
    if p2_ref < p1:
        # Power rises as p2 moves away from p1.  lo is the high-power side,
        # hi the low-power side; the returned lo is the smallest effect that
        # reaches the target.
        hi = p1 - 1e-6
        lo = max(0.001, p1 - 0.8)
        if core.fisher_exact_power(p1, lo, n1, n2, alpha) < target_power:
            return None
        for _ in range(18):
            mid = (lo + hi) / 2.0
            if core.fisher_exact_power(p1, mid, n1, n2, alpha) >= target_power:
                lo = mid
            else:
                hi = mid
        return float(lo)
    lo = p1 + 1e-6
    hi = min(0.999, p1 + 0.8)
    if core.fisher_exact_power(p1, hi, n1, n2, alpha) < target_power:
        return None
    for _ in range(18):
        mid = (lo + hi) / 2.0
        if core.fisher_exact_power(p1, mid, n1, n2, alpha) >= target_power:
            hi = mid
        else:
            lo = mid
    return float(hi)


def _fisher_exact_mde(p1, p2, n1, n2, alpha, target_power):
    """Minimum detectable absolute risk difference by exact enumeration."""
    p2_min = _fisher_exact_p2(p1, p2, n1, n2, alpha, target_power)
    return abs(p2_min - p1) if p2_min is not None else None


def _fisher_exact_alpha(p1, p2, n1, n2, target_power):
    """Solve the exact-Fisher alpha boundary without repeated Brent calls."""
    if not (0 < p1 < 1) or not (0 < p2 < 1) or n1 < 2 or n2 < 2:
        return None
    lo, hi = 1e-6, 0.999
    if core.fisher_exact_power(p1, p2, n1, n2, hi) < target_power:
        return None
    for _ in range(18):
        mid = (lo + hi) / 2.0
        if core.fisher_exact_power(p1, p2, n1, n2, mid) >= target_power:
            hi = mid
        else:
            lo = mid
    return float(hi)


def _tost_distribution_fig(params, n_total, alpha, power):
    """Two-panel distribution view of the two one-sided TOST tests.

    The lower-bound and upper-bound tests are shown separately because TOST
    power is the joint probability that both one-sided tests reject.  Drawing
    a single null/alternative curve would hide one of the two tests.
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    from scipy.stats import nct, t as t_dist

    ratio = float(params.get("ratio", 1.0))
    n1 = int(np.ceil(n_total / (1.0 + ratio))) if ratio > 0 else n_total // 2
    n2 = int(n_total - n1)
    if n1 < 2 or n2 < 2:
        return None
    margin = float(params.get("margin", 0.5))
    if params.get("param_type") == "Proportion":
        p1 = float(params.get("p1_eq", 0.5))
        p2 = float(params.get("p2_eq", 0.5))
        delta = p1 - p2
        se = _tost_se("Proportion", p1, p2, 1.0, n1, n2)
        test_label = "proportion"
    else:
        delta = float(params.get("expected_diff", 0.0))
        se = _tost_se("Mean", 0.0, 0.0, float(params.get("sd", 1.0)), n1, n2)
        test_label = "mean"
    if se <= 0 or margin <= abs(delta):
        return None
    df = n1 + n2 - 2
    if df <= 0:
        return None
    tcrit = float(t_dist.isf(alpha, df))
    nc_lo = (delta + margin) / se
    nc_hi = (margin - delta) / se
    if nc_lo <= 0 or nc_hi <= 0:
        return None

    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=("Lower bound: H\u2080 \u03b4 = \u2212margin",
                        "Upper bound: H\u2080 \u03b4 = +margin"))
    for col, nc, bound in ((1, nc_lo, "lower"), (2, nc_hi, "upper")):
        lo = float(t_dist.ppf(0.0001, df))
        hi = float(max(t_dist.ppf(0.9999, df), nct.ppf(0.9999, df, nc)))
        xs = np.linspace(lo, hi, 400)
        null = t_dist.pdf(xs, df)
        alt = nct.pdf(xs, df, nc)
        fig.add_trace(go.Scatter(
            x=xs, y=null, mode="lines", name="H0 at bound",
            legendgroup="h0", showlegend=(col == 1),
            line=dict(color="#00BFFF", width=2)), row=1, col=col)
        fig.add_trace(go.Scatter(
            x=xs, y=alt, mode="lines", name="H1 at observed effect",
            legendgroup="h1", showlegend=(col == 1),
            line=dict(color="#FF6B6B", width=2)), row=1, col=col)
        rej = xs >= tcrit
        if rej.any():
            fig.add_trace(go.Scatter(
                x=xs[rej], y=null[rej], mode="lines", fill="tozeroy",
                name="\u03b1 (one-sided)", legendgroup="alpha",
                showlegend=(col == 1),
                line=dict(color="rgba(255,0,0,0.3)", width=1),
                fillcolor="rgba(255,0,0,0.15)"), row=1, col=col)
        keep = ~rej
        if keep.any():
            fig.add_trace(go.Scatter(
                x=xs[keep], y=alt[keep], mode="lines", fill="tozeroy",
                name="Non-rejection region", legendgroup="beta",
                showlegend=(col == 1),
                line=dict(color="rgba(255,165,0,0.3)", width=1),
                fillcolor="rgba(255,165,0,0.15)"), row=1, col=col)
        fig.add_vline(x=tcrit, line_dash="dot", line_color="orange",
                      row=1, col=col)

    achieved = _tost_power(
        "Proportion" if params.get("param_type") == "Proportion" else "Mean",
        delta, margin,
        float(params.get("p1_eq", 0.5)) if params.get("param_type") == "Proportion" else 0.0,
        float(params.get("p2_eq", 0.5)) if params.get("param_type") == "Proportion" else 0.0,
        float(params.get("sd", 1.0)), n1, n2, alpha)
    fig.update_layout(
        template="plotly_dark", height=390,
        title_text=(f"TOST ({test_label}) at n\u2081 = {n1}, n\u2082 = {n2}; "
                    f"model power = {achieved:.3f}; critical t = {tcrit:.2f}"),
        legend=dict(orientation="h", y=1.12),
        margin=dict(t=90))
    fig.update_xaxes(title_text="t statistic", row=1, col=1)
    fig.update_xaxes(title_text="t statistic", row=1, col=2)
    fig.update_yaxes(title_text="Density", row=1, col=1)
    return fig


def _distribution_fig(type_id, params, n_total, alpha, power, alternative):
    """Null vs alternative sampling distribution with rejection/beta shading."""
    import plotly.graph_objects as go
    from scipy.stats import chi2 as chi2_dist, f as f_dist, ncf, ncx2, t as t_dist

    if type_id == "equiv":
        return _tost_distribution_fig(params, n_total, alpha, power)
    spec = _distribution_spec(type_id, params, n_total, alpha, alternative)
    if not spec:
        return None
    family = spec["family"]
    fig = go.Figure()

    def add_curve(xs, ys, name, color):
        fig.add_trace(go.Scatter(x=xs.tolist(), y=ys.tolist(), mode="lines",
                                 name=name, line=dict(color=color, width=2)))

    def add_shade(xs, ys, mask, name, color):
        if not np.any(mask):
            return
        fig.add_trace(go.Scatter(
            x=xs[mask].tolist(), y=ys[mask].tolist(), mode="lines",
            fill="tozeroy", name=name,
            line=dict(color=color, width=1),
            fillcolor=color.replace("0.3", "0.15")))

    if family in ("z", "t"):
        mu = spec["ncp"]
        two_sided = spec.get("two_sided", True)
        if family == "z":
            lo = min(-4.5, mu - 4.5)
            hi = max(4.5, mu + 4.5)
            xs = np.linspace(lo, hi, 400)
            null = norm.pdf(xs, 0, 1)
            alt = norm.pdf(xs, mu, 1)
            crit = norm.ppf(1 - alpha / 2) if two_sided else norm.ppf(1 - alpha)
            label = "z"
        else:
            df = max(float(spec["df"]), 1.0)
            lo = float(t_dist.ppf(1e-4, df))
            hi = float(max(t_dist.ppf(0.9999, df), mu + 4.0))
            xs = np.linspace(lo, hi, 400)
            null = t_dist.pdf(xs, df)
            alt = nct.pdf(xs, df, mu)
            crit = t_dist.isf(alpha / 2, df) if two_sided else t_dist.isf(alpha, df)
            label = f"t (df = {df:.1f})"
        add_curve(xs, null, "H0 (null)", "#00BFFF")
        add_curve(xs, alt, "H1 (alternative)", "#FF6B6B")
        if two_sided:
            add_shade(xs, null, xs <= -crit, f"\u03b1/2 ({alpha/2:.4f})", "rgba(255,0,0,0.3)")
            add_shade(xs, null, xs >= crit, f"\u03b1/2 ({alpha/2:.4f})", "rgba(255,0,0,0.3)")
            add_shade(xs, alt, (xs > -crit) & (xs < crit), f"\u03b2 ({1-power:.2f})", "rgba(255,165,0,0.3)")
        else:
            right = alternative != "smaller"
            add_shade(xs, null, xs >= crit if right else xs <= -crit,
                      f"\u03b1 ({alpha:.4f})", "rgba(255,0,0,0.3)")
            add_shade(xs, alt, xs < crit if right else xs > -crit,
                      f"\u03b2 ({1-power:.2f})", "rgba(255,165,0,0.3)")
        fig.add_vline(x=0, line_dash="dot", line_color="#00BFFF",
                      annotation_text="H0 center")
        fig.add_vline(x=mu, line_dash="dot", line_color="#FF6B6B",
                      annotation_text="H1 center")
        fig.update_layout(xaxis_title=f"Test Statistic ({label})")
    elif family == "f":
        df1, df2, ncp = spec["df1"], spec["df2"], spec["ncp"]
        if df1 <= 0 or df2 <= 0 or ncp <= 0:
            return None
        crit = float(f_dist.isf(alpha, df1, df2))
        hi = float(max(ncf.ppf(0.9999, df1, df2, ncp), crit * 2.0))
        xs = np.linspace(0, hi, 500)
        null = f_dist.pdf(xs, df1, df2)
        alt = ncf.pdf(xs, df1, df2, ncp)
        add_curve(xs, null, "H0 (central F)", "#00BFFF")
        add_curve(xs, alt, "H1 (noncentral F)", "#FF6B6B")
        add_shade(xs, null, xs >= crit, f"\u03b1 ({alpha:.4f})", "rgba(255,0,0,0.3)")
        add_shade(xs, alt, xs < crit, f"\u03b2 ({1-power:.2f})", "rgba(255,165,0,0.3)")
        fig.add_vline(x=crit, line_dash="dot", line_color="orange",
                      annotation_text=f"F critical = {crit:.2f}")
        fig.update_layout(xaxis_title=f"F statistic (df = {df1:g}, {df2:g})")
    elif family == "chi2":
        df, ncp = spec["df"], spec["ncp"]
        if df <= 0 or ncp <= 0:
            return None
        crit = float(chi2_dist.isf(alpha, df))
        hi = float(max(ncx2.ppf(0.9999, df, nc=ncp), crit * 2.0))
        xs = np.linspace(0, hi, 500)
        null = chi2_dist.pdf(xs, df)
        alt = ncx2.pdf(xs, df, nc=ncp)
        add_curve(xs, null, "H0 (central \u03c7\u00b2)", "#00BFFF")
        add_curve(xs, alt, "H1 (noncentral \u03c7\u00b2)", "#FF6B6B")
        add_shade(xs, null, xs >= crit, f"\u03b1 ({alpha:.4f})", "rgba(255,0,0,0.3)")
        add_shade(xs, alt, xs < crit, f"\u03b2 ({1-power:.2f})", "rgba(255,165,0,0.3)")
        fig.add_vline(x=crit, line_dash="dot", line_color="orange",
                      annotation_text=f"\u03c7\u00b2 critical = {crit:.2f}")
        fig.update_layout(xaxis_title=f"\u03c7\u00b2 statistic (df = {df:g})")
    else:
        return None

    fig.update_layout(template="plotly_dark", height=350, yaxis_title="Density",
                      legend=dict(orientation="h", y=1.1))
    return fig


# ── Sensitivity table ───────────────────────────────────────────────────

def _fisher_exact_sensitivity_table(params, n_total, alpha):
    """Sensitivity view for exact Fisher at the reported N.

    Solving the exact integer N for every effect multiplier is prohibitively
    expensive (the smallest-effect rows can require a search above N=600).
    Exact enumeration at the reported N is cheap and answers the practical
    sensitivity question without freezing the UI.
    """
    p1, p2 = params["p1"], params["p2"]
    if p1 == p2 or n_total < 4:
        return None
    ratio = float(params.get("ratio", 1.0))
    n1 = int(np.ceil(n_total / (1.0 + ratio))) if ratio > 0 else n_total // 2
    n2 = int(n_total - n1)
    if n1 < 2 or n2 < 2:
        return None
    rows = []
    for mult in [0.5, 0.67, 0.8, 1.0, 1.25, 1.5, 2.0]:
        p2_adj = float(np.clip(p1 + (p2 - p1) * mult, 0.001, 0.999))
        pwr = core.fisher_exact_power(p1, p2_adj, n1, n2, alpha)
        label = f"{mult:.2f}\u00d7" + (" (current)" if mult == 1.0 else "")
        rows.append([label, f"{p2_adj:.3f}", f"{pwr:.4f}"])
    cols = [{"name": "Effect Size Multiplier", "type": "str"},
            {"name": "p\u2082", "type": "str"},
            {"name": "Exact Power at N", "type": "str"}]
    return table(
        "Sensitivity Analysis (Exact Fisher)", cols, rows,
        footnote=("Exact enumeration at the reported N. Solving the exact N "
                  "for every multiplier is prohibitively expensive, so this "
                  "table holds N fixed and varies p\u2082."))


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
            if (es_name and es_name in ("effect_size", "f_a", "f_b", "f_ab")
                    and type_id not in ("mannwhitney", "wilcoxon_sr")):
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
                elif type_id == "one_prop" and "prop_alt" in adj:
                    adj["prop_alt"] = params["prop_null"] + (params["prop_alt"] - params["prop_null"]) * mult
                    adj["prop_alt"] = max(min(adj["prop_alt"], 0.99), 0.01)
                elif type_id == "binomial" and "p1" in adj:
                    adj["p1"] = params["p0"] + (params["p1"] - params["p0"]) * mult
                    adj["p1"] = max(min(adj["p1"], 0.99), 0.01)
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
                elif type_id == "equiv" and "margin" in adj:
                    adj["margin"] = max(params["margin"] * mult, 0.001)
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

    if not any(row[1] != "\u2014" for row in rows):
        return None
    cols = [{"name": "Effect Size Multiplier", "type": "str"},
            {"name": "Required N", "type": "str"}]
    return table("Sensitivity Analysis", cols, rows,
                 footnote="Shows how the required total sample size changes with different effect sizes.")


def _solve_sensitivity_n(type_id, params, alpha, power, alternative):
    """Solve for N in A Priori mode with the given (possibly scaled) params."""
    try:
        if type_id in _extra.GENERIC:
            return _extra.n_for(type_id, params, alpha, power)
        if type_id in ("one_mean", "paired"):
            raw = core.t_n_for_power(params["effect_size"], alpha, power, alternative)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "two_means":
            ratio = params.get("ratio", 1.0)
            raw = core.t_n_for_power(params["effect_size"], alpha, power,
                                     alternative, ratio, two_sample=True)
            if raw is None:
                return None
            n1 = int(np.ceil(raw))
            return n1 + int(np.ceil(n1 * ratio))
        elif type_id == "correlation":
            raw = core.correlation_n_for_power(params["effect_size"], alpha, power, alternative)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "one_prop":
            if params.get("method") == "Exact binomial":
                for n_try in range(3, 10000):
                    if _binomial_power(params["prop_null"], params["prop_alt"],
                                       n_try, alpha, alternative) >= power:
                        return n_try
                return None
            return core.prop_one_n(
                params["prop_null"], params["prop_alt"], alpha, power, alternative)
        elif type_id == "two_prop":
            ratio = params.get("ratio", 1.0)
            if params.get("method") == "Exact (Fisher)":
                n1 = core.fisher_exact_n_for_power(
                    params["prop1"], params["prop2"], alpha, power, ratio)
                if n1 is None:
                    return None
                return n1 + int(np.ceil(n1 * ratio))
            raw = core.prop_two_n(params["prop1"], params["prop2"], alpha,
                                  power, alternative, ratio)
            if raw is None:
                return None
            n1 = int(np.ceil(raw))
            return n1 + int(np.ceil(n1 * ratio))
        elif type_id == "regression":
            raw = core.regression_n_for_power(params["effect_size"],
                                              params["k_predictors"], alpha, power)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "logistic":
            k = params["k"]
            ev_rate, or_val = params["event_rate"], params["or"]
            return _logistic_n_for_power(k, ev_rate, or_val, alpha, power, alternative)
        elif type_id == "chisq":
            raw = core.chi2_n_for_power(params["effect_size"], params["df"], alpha, power)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "anova":
            raw = core.anova_n_for_power(params["effect_size"],
                                         params["k_groups"], alpha, power)
            if raw is None:
                return None
            n_per = int(np.ceil(raw / params["k_groups"]))
            return n_per * params["k_groups"]
        elif type_id == "mannwhitney":
            raw = core.mw_n_total(params["effect_size"], alpha, power,
                                  params.get("are", 0.86), alternative)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "equiv":
            margin = params["margin"]
            exp_diff = params.get("expected_diff", 0)
            sd = params.get("sd", 1.0)
            d_e = margin - abs(exp_diff)
            if d_e > 0:
                if params.get("param_type") == "Proportion":
                    p1_eq = params.get("p1_eq", 0.5)
                    p2_eq = params.get("p2_eq", 0.5)
                    n1 = _solve_tost_n("Proportion", p1_eq - p2_eq, margin,
                                       p1_eq, p2_eq, 1.0, alpha, power,
                                       params.get("ratio", 1))
                else:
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
            rows, cols = params["rows"], params["cols"]
            focus = params["focus"]
            if focus == "A":
                f_use, df1 = params["f_a"], rows - 1
            elif focus == "B":
                f_use, df1 = params["f_b"], cols - 1
            else:
                f_use, df1 = params["f_ab"], (rows - 1) * (cols - 1)
            cells = rows * cols
            # Solve on the continuous scale, then round to a balanced design.
            try:
                from scipy.optimize import brentq
                def g(total):
                    df2 = total - cells
                    if df2 <= 0:
                        return -1.0
                    return _f_power(df1, df2, f_use ** 2 * total, alpha) - power
                n_raw = brentq(g, cells + 2, 1_000_000)
                n_cell = int(np.ceil(n_raw / cells))
                return n_cell * cells
            except Exception:
                return None
        elif type_id == "logrank":
            hr = max(params["hr"], 1.001)
            ratio = params.get("ratio", 1)
            ev_frac = _logrank_event_fraction(params)
            n_events = core.logrank_events_for_power(np.log(hr), alpha, power, ratio)
            if ev_frac > 0:
                return int(np.ceil(n_events / ev_frac))
            return None
        elif type_id == "cox":
            hr = max(params["hr"], 1.001)
            k = params.get("k", 3)
            sd_x = params.get("sd_x", 1.0)
            r2_x = params.get("r2_x", 0.2)
            ev_rate = params.get("event_rate", 0.5)
            n_events = core.cox_events_for_power(np.log(hr), sd_x, r2_x, alpha, power)
            n_events = max(n_events, 10 * k)
            return int(np.ceil(n_events / ev_rate)) if ev_rate > 0 else None
        elif type_id == "roc_auc":
            raw = core.roc_n_for_power(
                params["auc"], params["null_auc"], params.get("ratio", 1.0),
                alpha, power)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "roc_compare":
            ratio = params.get("ratio", 1.0)
            raw = core.roc_compare_n(params["auc"], params["auc2"], params.get("r", 0.0), ratio, alpha, power)
            return int(np.ceil(np.ceil(raw) * (1 + ratio))) if raw is not None else None
        elif type_id == "acceptance":
            plan = acceptance_plan(params["aql"], params["ltpd"], alpha, 1 - power)
            return plan[0] if plan else None
        elif type_id == "kappa":
            raw = core.kappa_n_for_power(
                params["kappa"], params["null_kappa"], alpha, power)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "cluster_rct":
            clusters = core.cluster_n_for_power(
                params["effect_size"], params["icc"], params["cluster_size"],
                params.get("ratio", 1.0), alpha, power, alternative)
            if clusters is None:
                return None
            c1, c2 = clusters
            return (c1 + c2) * params["cluster_size"]
        elif type_id == "wilcoxon_sr":
            raw = core.wsr_n_for_power(
                params["effect_size"], alpha, power,
                params.get("are", 0.955), alternative)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "kruskal":
            raw = core.kruskal_n_for_power(
                params["effect_size"], params["k_groups"], alpha, power,
                params.get("are", 0.955))
            return int(raw) if raw is not None else None
        elif type_id == "friedman":
            raw = core.friedman_n_for_power(
                params["w"], params["k"], params["m"], alpha, power,
                params.get("are", 0.955))
            return int(raw) if raw is not None else None
        elif type_id == "mcnemar":
            raw = core.mcnemar_n(params["p_b"], params["p_c"], alpha, power, alternative)
            return max(int(np.ceil(raw)), 5) if raw is not None else None
        elif type_id == "fisher":
            ratio = params.get("ratio", 1.0)
            if params.get("method") == "Exact (two-sided)":
                n1 = core.fisher_exact_n_for_power(
                    params["p1"], params["p2"], alpha, power, ratio)
                if n1 is None:
                    return None
                return n1 + int(np.ceil(n1 * ratio))
            raw = core.prop_two_n(params["p1"], params["p2"], alpha, power,
                                  alternative, ratio)
            if raw is None:
                return None
            n1 = int(np.ceil(raw / params.get("are", 0.833)))
            return n1 + int(np.ceil(n1 * ratio))
        elif type_id == "manova":
            raw = core.manova_n_for_power(
                params["k_groups"], params["dv"], params["f2"], params["rho"],
                alpha, power, params.get("manova_test", "Pillai's Trace"))
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "binomial":
            p0, p1 = params["p0"], params["p1"]
            if p0 != p1:
                for n_try in range(3, 10000):
                    if _binomial_power(p0, p1, n_try, alpha, alternative) >= power:
                        return n_try
            return None
        elif type_id == "non_inferiority":
            margin = params["effect_size"]
            sd = params.get("sd", 1.0)
            if margin > 0 and sd > 0:
                return core.noninferiority_n(margin, sd, alpha, power)
            return None
        elif type_id == "mixed_anova":
            raw = core.mixed_anova_n_for_power(
                params["effect_size"], params.get("n_groups", 2),
                params.get("n_time", 3), alpha, power)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "polynomial_regression":
            raw = core.polynomial_n_for_power(
                params["effect_size"], params.get("degree", 2), alpha, power)
            return int(np.ceil(raw)) if raw is not None else None
        elif type_id == "rmst":
            return core.rmst_n_for_power(*_rmst_args(params), params.get("ratio", 1.0), alpha, power,
                                         alternative)
        elif type_id == "gee":
            return core.gee_n_for_power(params["effect_size"], int(params.get("n_time", 4)),
                                        float(params.get("rho", 0.5)),
                                        "slope" if str(params.get("contrast", "mean")).startswith("slope") else "mean",
                                        params.get("ratio", 1.0), alpha, power, alternative)
        elif type_id == "parametric_survival":
            return core.parametric_survival_n(
                params.get("hazard_ratio", 0.7), params.get("event_rate", 0.5),
                alpha, power)
        elif type_id == "permutation_test":
            return 2 * core.permutation_n(
                params["effect_size"], alpha, power,
                params.get("alternative", "two-sided"))
        elif type_id == "precision":
            hw, cl = params["half_width"], params["conf_level"]
            deff = params.get("design_effect", 1.0)
            pop = params.get("population_size", 0.0)
            if params["param_type"] == "Mean":
                sd = params["sd"]
                if sd > 0 and hw > 0:
                    return core.precision_n_mean(sd, hw, cl, deff, pop)
            else:
                prop = params["prop"]
                if prop > 0 and hw > 0:
                    return core.precision_n_prop(prop, hw, cl, deff, pop)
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
                      [warning(f"Unknown test type: {type_id!r}")])

    supported_modes = _MODE_SUPPORT.get(type_id, _DEFAULT_MODES)
    if mode not in supported_modes:
        return result(
            "power", "Power Analysis",
            [warning(
                f"Mode {mode!r} is not available for {_TYPES[type_id]['label']} "
                f"in this release. Supported modes: {', '.join(supported_modes)}.")])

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
            # Holm's smallest threshold is alpha/m; without the realised
            # p-value ranks this is the conservative worst-case value.
            alpha = alpha / num_tests
        elif mc_method == "Sidak":
            alpha = 1.0 - (1.0 - alpha) ** (1.0 / num_tests)
        elif mc_method == "Benjamini-Hochberg (FDR)":
            # BH step-up: for a single test at unknown rank, use the
            # mid-rank approximation α(m+1)/(2m), which is the expected
            # threshold when the test's rank is uniformly distributed.
            alpha = alpha * (num_tests + 1) / (2 * num_tests)
        params = dict(params)
        params["alpha"] = alpha

    # ── Compromise mode: solve alpha from the test's own power kernel ───
    if mode == "Compromise":
        from scipy.optimize import brentq as _brentq

        n_total = int(params.get("n_total", 0) or 0)
        if n_total < 2:
            return result("power", "Power Analysis", [warning(
                "Compromise mode needs a total sample size N of at least 2.")])

        def power_at(alpha_c):
            return _compute_power_for_n(type_id, params, n_total, alpha_c)

        def objective(alpha_c):
            pwr = power_at(alpha_c)
            if not np.isfinite(pwr):
                return float("nan")
            beta = max(1e-12, 1.0 - pwr)
            return beta / max(alpha_c, 1e-12) - cost_ratio

        alpha_solved = None
        try:
            f_lo, f_hi = objective(1e-8), objective(0.5)
            if np.isfinite(f_lo) and np.isfinite(f_hi) and f_lo * f_hi <= 0:
                alpha_solved = float(_brentq(objective, 1e-8, 0.5))
        except Exception:
            alpha_solved = None
        if alpha_solved is None:
            return result("power", "Power Analysis", [warning(
                "Compromise analysis could not converge. Check N, the effect "
                "size, and the \u03b2/\u03b1 cost ratio.")])

        power_solved = float(power_at(alpha_solved))
        params_c = dict(params)
        params_c["alpha"] = alpha_solved
        params_c["power"] = power_solved
        try:
            res = _TYPES[type_id]["compute"]("Post Hoc", params_c)
        except Exception as exc:
            return result("power", "Power Analysis", [warning(
                f"Compromise analysis failed: {exc}")])
        for block in res["blocks"]:
            if (block.get("type") == "text"
                    and str(block.get("content", "")).startswith("**Post-hoc power")):
                block["content"] = (
                    f"**Compromise power at N = {n_total}:** achieved power = "
                    f"**{power_solved:.1%}** at the compromise-optimal "
                    f"\u03b1 = **{alpha_solved:.4f}**.")
                break
        res["blocks"].insert(0, text(
            f"**Compromise power analysis** with N = {n_total}, "
            f"cost ratio \u03b2/\u03b1 = {cost_ratio:.2f}."))
        res["blocks"].insert(1, info(
            f"Adjusted \u03b1 = **{alpha_solved:.4f}**, achieved power = "
            f"**{power_solved:.1%}** (\u03b2/\u03b1 = {cost_ratio:.2f})."))
        _attach_meta_from_summary(
            res, type_id, "Compromise", params_c, alpha_solved, power_solved)
        _inject_formula(res, type_id, "Compromise")
        res = _post_process(
            res, type_id, params_c, alpha_solved, power_solved, alternative,
            alpha_raw=alpha_raw, dropout_rate=dropout_rate)
        if "meta" in res:
            res["meta"]["mode"] = "Compromise"
            res["meta"]["solved_for"] = "alpha"
        return res

    # ── Normal computation ──────────────────────────────────────────────
    try:
        res = _TYPES[type_id]["compute"](mode, params)
    except Exception as exc:
        import traceback as _tb
        _tb.print_exc()
        return result("power", "Power Analysis",
                      [warning(f"Computation failed: {exc}")])

    # Simulation type: skip the analytic power-curve/distribution/sensitivity
    # sections (they rely on parametric solvers not applicable to Monte Carlo).
    if type_id == "simulation":
        _inject_formula(res, type_id, mode)
        _attach_meta_from_summary(res, type_id, mode, params, alpha, power_val)
        res["blocks"].append(warning(
            "Power curve, distribution, and sensitivity sections are not shown for "
            "simulation-based power. The empirical power above is the Monte Carlo estimate."))
        return res

    if type_id == "survey":
        # A survey sample size is a margin-of-error calculation: no power curve,
        # sensitivity table, MDE or attrition adjustment applies.
        _inject_formula(res, type_id, mode)
        return res

    if type_id == "pilot":
        # Pilot studies are heuristic; adding a power curve or an MDE for a
        # future trial would be misleading.
        _inject_formula(res, type_id, mode)
        _attach_meta_from_summary(res, type_id, mode, params, alpha, power_val)
        return res

    _inject_formula(res, type_id, mode)
    _attach_meta_from_summary(res, type_id, mode, params, alpha, power_val)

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


def _round_adjusted_n(type_id, params, n_adj):
    """Round an attrition-inflated N to a feasible group/cluster multiple."""
    try:
        if type_id in _extra.GENERIC:
            step = _extra.round_step(type_id, params)
            return int(np.ceil(n_adj / step) * step)
        if type_id in ("anova", "kruskal"):
            step = int(params.get("k_groups", 2))
        elif type_id == "twoway_anova":
            step = int(params.get("rows", 2)) * int(params.get("cols", 2))
        elif type_id in ("rm_anova", "friedman"):
            step = int(params.get("k", 2))
        elif type_id == "manova":
            step = int(params.get("k_groups", 2))
        elif type_id == "mixed_anova":
            step = int(params.get("n_groups", 2))
        elif type_id == "cluster_rct":
            ratio = float(params.get("ratio", 1.0))
            step = max(1, int(round(float(params.get("cluster_size", 20)) * (1.0 + ratio))))
        elif type_id in ("two_means", "two_prop", "non_inferiority", "permutation_test", "rmst", "gee"):
            step = 2 if float(params.get("ratio", 1.0)) == 1.0 else 1
        else:
            step = 1
        return int(np.ceil(n_adj / step) * step)
    except Exception:
        return int(np.ceil(n_adj))


def _post_process(res, type_id, params, alpha, power_val, alternative,
                  alpha_raw=None, dropout_rate=0):
    """Append power curve, distribution plot, sensitivity table, and additional sections."""
    import plotly.graph_objects as go
    mode = params.get("mode", "A Priori")

    # Determine current N and achieved power from the structured result first;
    # the table scan remains as a fallback for calculators not yet migrated.
    n_total = None
    achieved_power = power_val
    meta = res.get("meta") or {}
    primary = meta.get("sample") or {}
    if primary.get("n_total") is not None:
        try:
            n_total = int(float(primary["n_total"]))
        except (TypeError, ValueError):
            n_total = None
    if meta.get("achieved_power") is not None:
        try:
            achieved_power = float(meta["achieved_power"])
        except (TypeError, ValueError):
            pass
    for b in res.get("blocks", []):
        if b.get("type") == "table":
            for row in b.get("data", []):
                if row[0] in ("N", "n", "Pairs (N)", "Pairs (n)", "Per group (n)",
                              "Per cell (n)", "Total N", "Sample size per group"):
                    try:
                        n_total = int(float(row[1]))
                    except (ValueError, IndexError):
                        pass
                if row[0] in ("Power", "Power (1\u2212\u03b2)"):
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
        n_total_adj = _round_adjusted_n(
            type_id, params, int(np.ceil(n_total / (1 - dropout_rate))))
        # Add adjusted N row to the summary table (don't overwrite raw N)
        for b in res.get("blocks", []):
            if b.get("type") == "table" and b.get("title") == "Summary":
                # Insert "Adjusted N" row after the existing N row
                n_key = None
                n_idx = None
                for preferred in ("N", "n", "Pairs (N)", "Pairs (n)",
                                  "Per group (n)", "Per cell (n)", "Total N"):
                    for i, row in enumerate(b["data"]):
                        if row[0] == preferred:
                            n_key = row[0]
                            n_idx = i
                            break
                    if n_key:
                        break
                if n_key and n_idx is not None:
                    insert_row(b, n_idx + 1, [f"Adjusted {n_key}", str(n_total_adj)])
                if type_id == "cluster_rct":
                    cm = max(int(params.get("cluster_size", 20)), 1)
                    ratio = float(params.get("ratio", 1.0))
                    total_clusters = int(np.ceil(n_total_adj / cm))
                    c1 = int(np.ceil(total_clusters / (1.0 + ratio)))
                    c2 = total_clusters - c1
                    for row in b["data"]:
                        if row[0] == "Clusters":
                            row[1] = f"{c1}+{c2}"
                            break
                break
        res["blocks"].append(info(
            f"Statistical minimum: **N = {n_total}**. "
            f"After {dropout_rate:.0%} attrition adjustment: recruit **N = {n_total_adj}**."))
        res["blocks"].append(info(
            "Power curves and sensitivity tables use the statistical N; "
            "the MDE and what-if heatmap use the recruitment N after dropout."))

    # ── Multiple-testing adjusted-α caption ────────────────────────────
    if (alpha_raw is not None and alpha_raw != alpha
            and params.get("mc_method", "None") != "None"):
        mc = params.get("mc_method", "N/A")
        nt = params.get("num_tests", 1)
        suffix = ""
        if mc == "Holm-Bonferroni":
            suffix = " — conservative worst-case threshold; the realised rank may be less strict."
        elif mc == "Benjamini-Hochberg (FDR)":
            suffix = " — mid-rank approximation (exact BH depends on the realised p-value rank)."
        res["blocks"].append(info(
            f"{mc} \u03b1 = **{alpha:.4f}** (original: {alpha_raw}) "
            f"for {nt} comparisons{suffix}"))

    exact_fisher = (type_id == "fisher"
                    and params.get("method") == "Exact (two-sided)")
    exact_two_prop = (type_id == "two_prop"
                      and params.get("method") == "Exact (Fisher)")
    exact_enumeration = exact_fisher or exact_two_prop

    # ── Power curve ─────────────────────────────────────────────────────
    if type_id not in ("precision", "pilot", "survey") and n_total >= 2:
        try:
            if exact_fisher:
                fig = _exact_fisher_curve_fig(params, n_total, alpha, power_val)
            elif exact_two_prop:
                fig = None
            else:
                fig = _power_curve_fig(type_id, params, n_total, alpha, power_val, alternative)
            if fig:
                res["blocks"].append(figure("Power Curve", fig))
        except Exception as exc:
            res["blocks"].append(warning(f"Power curve could not be rendered: {exc}"))

    if type_id == "precision" and n_total >= 3:
        try:
            fig = _precision_curve_fig(params, n_total)
            if fig:
                res["blocks"].append(figure("CI Half-Width Curve", fig))
        except Exception as exc:
            res["blocks"].append(warning(
                f"CI half-width curve could not be rendered: {exc}"))

    # ── Distribution plot (actual sampling family where available) ───────
    try:
        fig = _distribution_fig(type_id, params, n_total, alpha, power_val, alternative)
        if fig:
            dist_title = ("Distribution Plot (TOST, Two One-Sided Tests)"
                          if type_id == "equiv"
                          else "Distribution Plot (Null & Alternative)")
            res["blocks"].append(figure(dist_title, fig))
    except Exception as exc:
        res["blocks"].append(warning(
            f"Distribution plot could not be rendered: {exc}"))

    # ── Sensitivity table ───────────────────────────────────────────────
    if type_id not in ("precision", "pilot", "survey"):
        try:
            if exact_fisher:
                sens = _fisher_exact_sensitivity_table(params, n_total, alpha)
            elif exact_two_prop:
                exact_params = dict(params)
                exact_params["p1"] = params["prop1"]
                exact_params["p2"] = params["prop2"]
                sens = _fisher_exact_sensitivity_table(exact_params, n_total, alpha)
            else:
                sens = _sensitivity_table(type_id, params, alpha, power_val, alternative)
            if sens is not None:
                res["blocks"].append(sens)
        except Exception as exc:
            res["blocks"].append(warning(
                f"Sensitivity table could not be rendered: {exc}"))

    # ── What-If heatmap (power x effect size) ───────────────────────────
    aux_n = n_total_adj if n_total_adj else n_total
    try:
        if exact_fisher:
            fig = _exact_fisher_whatif(params, aux_n, alpha)
        elif exact_two_prop:
            fig = None
        else:
            fig = _whatif_heatmap(type_id, params, aux_n, alpha, alternative)
        if fig:
            res["blocks"].append(figure("What-If Scenario Explorer", fig))
    except Exception as exc:
        res["blocks"].append(warning(f"What-if heatmap could not be rendered: {exc}"))
    if exact_two_prop:
        res["blocks"].append(info(
            "Exact two-proportion enumeration is expensive, so the power "
            "curve and what-if heatmap are omitted. The sensitivity table "
            "below reports exact power at the reported N."))

    # ── Pie chart (group allocation) ────────────────────────────────────
    try:
        fig = _allocation_pie(type_id, params, n_total)
        if fig:
            res["blocks"].append(figure("Sample Allocation", fig))
    except Exception as exc:
        res["blocks"].append(warning(
            f"Sample allocation could not be rendered: {exc}"))

    # ── Inverse power analysis / MDE ────────────────────────────────────
    try:
        mde_block = _mde_analysis(type_id, params, alpha, power_val, alternative, aux_n)
        if mde_block:
            res["blocks"].append(mde_block)
    except Exception as exc:
        res["blocks"].append(warning(
            f"Minimum detectable effect could not be computed: {exc}"))

    # ── Budget & Feasibility ────────────────────────────────────────────
    try:
        budget = _budget_block(params, n_total, dropout_rate, n_total_adj)
        if budget:
            res["blocks"].append(budget)
    except Exception as exc:
        res["blocks"].append(warning(
            f"Budget block could not be rendered: {exc}"))

    # ── Interpretation guide ────────────────────────────────────────────
    try:
        interp_power = achieved_power if mode == "Post Hoc" else power_val
        interp = _interpretation_guide(type_id, params, mode, alpha, interp_power, n_total,
                                       dropout_rate=dropout_rate, n_total_adj=n_total_adj)
        if interp:
            res["blocks"].append(interp)
    except Exception as exc:
        res["blocks"].append(warning(
            f"Interpretation guide could not be rendered: {exc}"))

    # ── Sample size justification / protocol ────────────────────────────
    try:
        proto = _protocol_text(type_id, params, mode, n_total, alpha, power_val,
                               alternative, dropout_rate, alpha_raw,
                               achieved_power=achieved_power)
        if proto:
            res["blocks"].append(proto)
    except Exception as exc:
        res["blocks"].append(warning(
            f"Protocol text could not be rendered: {exc}"))

    # ── References ──────────────────────────────────────────────────────
    try:
        ref = _references_block(type_id)
        if ref:
            res["blocks"].append(ref)
    except Exception as exc:
        res["blocks"].append(warning(
            f"References could not be rendered: {exc}"))

    note = _CAUTION_NOTES.get(type_id)
    if type_id == "fisher" and params.get("method") == "Exact (two-sided)":
        note = None
    if note:
        res["blocks"].append(warning(note))

    return res


# ── What-If heatmap ──────────────────────────────────────────────────────

def _exact_fisher_whatif(params, n_total, alpha):
    """Exact Fisher power across N and effect multipliers (reduced grid)."""
    import plotly.graph_objects as go

    p1, p2 = params["p1"], params["p2"]
    ratio = float(params.get("ratio", 1.0))
    n_mults = [0.75, 1.0, 1.25, 1.5]
    effect_mults = [0.5, 0.75, 1.0, 1.25]
    z_data = []
    for nm in n_mults:
        n = max(4, int(round(n_total * nm)))
        n1 = int(np.ceil(n / (1.0 + ratio))) if ratio > 0 else n // 2
        n2 = int(n - n1)
        row = []
        for em in effect_mults:
            p2_adj = float(np.clip(p1 + (p2 - p1) * em, 0.001, 0.999))
            row.append(core.fisher_exact_power(p1, p2_adj, n1, n2, alpha))
        z_data.append(row)
    fig = go.Figure(data=go.Heatmap(
        z=z_data,
        x=[f"{m}\u00d7" for m in effect_mults],
        y=[f"{m:.2f}\u00d7 N" for m in n_mults],
        colorscale="Viridis",
        zmin=0, zmax=1,
        text=[[f"{v:.2f}" for v in row] for row in z_data],
        texttemplate="%{text}",
        hovertemplate=("Effect: %{x}<br>Sample size: %{y}<br>"
                       "Exact power = %{z:.3f}<extra></extra>")))
    fig.update_layout(
        template="plotly_dark", height=300,
        title="Exact Fisher power at the reported N",
        xaxis_title="Effect Size Multiplier",
        yaxis_title="Sample Size Multiplier")
    return fig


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
            if (es_name and es_name in ("effect_size", "f_a", "f_b", "f_ab")
                    and type_id not in ("mannwhitney", "wilcoxon_sr")):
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
            elif type_id == "equiv" and "margin" in adj:
                adj["margin"] = max(params["margin"] * mult, 0.001)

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
                             "cluster_rct", "equiv", "logrank", "cox", "rmst", "gee") or (
        type_id in _extra.GENERIC and _extra.GENERIC[type_id].get("two_group"))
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

def _mde_analysis(type_id, params, alpha, power_val, alternative, n_total):
    """Exact inverse of the power kernel at the current N."""
    if type_id in ("precision", "pilot", "simulation", "survey"):
        return None
    if n_total is None or n_total < 3:
        return None

    def effect_from_compute(lo, hi, **extra):
        def p(x):
            adj = dict(params)
            adj.update(extra)
            adj["effect_size"] = x
            return _compute_power_for_n(type_id, adj, n_total, alpha)
        return core.solve_effect(p, power_val, lo, hi)

    try:
        if type_id in _extra.GENERIC:
            if type_id == "assurance":
                return None
            mde, label = _extra.mde(type_id, params, alpha, power_val, n_total)
        elif type_id in ("one_mean", "paired"):
            mde, label = core.t_effect_for_power(n_total, alpha, power_val, alternative), "Cohen\u2019s d"
        elif type_id == "two_means":
            ratio = params.get("ratio", 1.0)
            n1 = n_total / (1.0 + ratio) if ratio > 0 else n_total / 2.0
            mde = core.t_effect_for_power(n1, alpha, power_val, alternative, n1 * ratio)
            label = "Cohen\u2019s d"
        elif type_id == "one_prop":
            p0 = params["prop_null"]
            p1 = core.prop_one_effect(n_total, p0, alpha, power_val, alternative)
            mde = abs(p1 - p0) if p1 is not None else None
            label = "risk difference"
        elif type_id == "two_prop":
            ratio = params.get("ratio", 1.0)
            n1 = int(np.ceil(n_total / (1.0 + ratio))) if ratio > 0 else n_total // 2
            n2 = int(n_total - n1)
            p1 = params["prop1"]
            p2_ref = params["prop2"]
            if params.get("method") == "Exact (Fisher)":
                mde = _fisher_exact_mde(p1, p2_ref, n1, n2, alpha, power_val)
            else:
                p2 = core.prop_two_effect(n1, p1, alpha, power_val, alternative, ratio)
                mde = abs(p2 - p1) if p2 is not None else None
            label = "risk difference"
        elif type_id == "anova":
            mde, label = core.anova_effect(n_total, params["k_groups"], alpha, power_val), "Cohen\u2019s f"
        elif type_id == "correlation":
            mde, label = core.correlation_effect(n_total, alpha, power_val, alternative), "Pearson r"
        elif type_id == "regression":
            mde, label = core.regression_effect(n_total, params["k_predictors"], alpha, power_val), "R\u00b2"
        elif type_id == "logistic":
            mde = core.logistic_or_for_power(
                params["k"], params["event_rate"], n_total, alpha, power_val, alternative)
            label = "odds ratio"
        elif type_id == "chisq":
            mde, label = core.chi2_effect(n_total, params["df"], alpha, power_val), "effect size w"
        elif type_id == "mannwhitney":
            mde, label = core.mw_effect(n_total, alpha, power_val, params.get("are", 0.86), alternative), "Pr(X>Y)"
        elif type_id == "logrank":
            events = n_total * _logrank_event_fraction(params)
            ratio = params.get("ratio", 1.0)
            mde = core.solve_effect(
                lambda hr: core.logrank_power(np.log(hr), events, alpha, ratio),
                power_val, 1.001, 100.0)
            label = "hazard ratio"
        elif type_id == "cox":
            events = n_total * params["event_rate"]
            mde = core.solve_effect(
                lambda hr: core.cox_power(np.log(hr), events, params["sd_x"],
                                          params["r2_x"], alpha),
                power_val, 1.001, 100.0)
            label = "hazard ratio"
        elif type_id == "equiv":
            ratio = params.get("ratio", 1.0)
            n1 = int(np.ceil(n_total / (1 + ratio)))
            n2 = n_total - n1
            if params.get("param_type") == "Proportion":
                p1, p2 = params.get("p1_eq", 0.5), params.get("p2_eq", 0.5)
                mde = _solve_tost_margin("Proportion", p1 - p2, p1, p2, 1.0,
                                         n1, n2, alpha, power_val)
            else:
                mde = _solve_tost_margin("Mean", params.get("expected_diff", 0.0),
                                         0.0, 0.0, params.get("sd", 1.0),
                                         n1, n2, alpha, power_val)
            label = "equivalence margin"
        elif type_id == "rm_anova":
            mde = _solve_rm_f(params["k"], params["m"], params["rho"],
                              params["epsilon"], n_total / params["k"], alpha, power_val)
            label = "Cohen\u2019s f"
        elif type_id == "twoway_anova":
            rows, cols = params["rows"], params["cols"]
            focus = params["focus"]
            if focus == "A":
                df1 = rows - 1
            elif focus == "B":
                df1 = cols - 1
            else:
                df1 = (rows - 1) * (cols - 1)
            df2 = n_total - rows * cols
            mde = core.solve_effect(
                lambda f: _f_power(df1, df2, f * f * n_total, alpha),
                power_val, 1e-6, 10.0) if df2 > 0 else None
            label = "Cohen\u2019s f"
        elif type_id == "roc_auc":
            mde, label = core.roc_effect(n_total, params["null_auc"],
                                         params.get("ratio", 1.0), alpha, power_val), "AUC"
        elif type_id == "kappa":
            mde, label = core.kappa_effect(n_total, params["null_kappa"], alpha, power_val), "\u03ba"
        elif type_id == "cluster_rct":
            mde = core.solve_effect(
                lambda d: core.cluster_power(d, n_total, params["icc"],
                                             params["cluster_size"],
                                             params.get("ratio", 1.0), alpha, alternative),
                power_val, 1e-6, 10.0)
            label = "Cohen\u2019s d"
        elif type_id == "wilcoxon_sr":
            mde = effect_from_compute(0.500001, 0.999)
            label = "Pr(positive difference)"
        elif type_id == "kruskal":
            mde = effect_from_compute(1e-6, 10.0)
            label = "Cohen\u2019s f"
        elif type_id == "friedman":
            adj = dict(params)
            adj["effect_size"] = None
            def p_w(w):
                a = dict(params); a["w"] = w
                return _compute_power_for_n("friedman", a, n_total, alpha)
            mde = core.solve_effect(p_w, power_val, 0.001, 0.999)
            label = "Kendall\u2019s W"
        elif type_id == "mcnemar":
            mde, label = core.mcnemar_effect(n_total, params["p_b"], alpha, power_val, alternative), "discordance difference"
        elif type_id == "fisher":
            ratio = params.get("ratio", 1.0)
            n1 = int(np.ceil(n_total / (1 + ratio)))
            n2 = n_total - n1
            if params.get("method") == "Exact (two-sided)":
                mde = _fisher_exact_mde(
                    params["p1"], params["p2"], n1, n2, alpha, power_val
                ) if n1 and n2 else None
            else:
                p1 = params["p1"]
                p2 = core.prop_two_effect(n1 * params.get("are", 0.833), p1,
                                          alpha, power_val, alternative, ratio)
                mde = abs(p2 - p1) if p2 is not None else None
            label = "risk difference"
        elif type_id == "manova":
            mde = core.solve_effect(
                lambda f2: core.manova_power(
                    params["k_groups"], params["dv"], f2, params["rho"],
                    n_total, alpha, params.get("manova_test", "Pillai's Trace")),
                power_val, 1e-6, 1.0)
            label = "f\u00b2"
        elif type_id == "binomial":
            p0 = params["p0"]
            p1 = core.solve_effect(
                lambda x: _binomial_power(p0, x, n_total, alpha, alternative),
                power_val, 0.001, 0.999)
            mde = abs(p1 - p0) if p1 is not None else None
            label = "risk difference"
        elif type_id == "non_inferiority":
            mde, label = core.noninferiority_effect(n_total, params["sd"], alpha, power_val), "margin"
        elif type_id == "mixed_anova":
            mde = core.solve_effect(
                lambda f: core.mixed_anova_power(f, params["n_groups"],
                                                 params["n_time"], n_total, alpha),
                power_val, 1e-6, 10.0)
            label = "Cohen\u2019s f"
        elif type_id == "polynomial_regression":
            mde = core.solve_effect(
                lambda f: core.polynomial_power(f, params["degree"], n_total, alpha),
                power_val, 1e-6, 10.0)
            label = "Cohen\u2019s f"
        elif type_id == "parametric_survival":
            mde = core.solve_effect(
                lambda hr: core.parametric_survival_power(
                    hr, params["event_rate"], n_total, alpha),
                power_val, 1.001, 100.0)
            label = "hazard ratio"
        elif type_id == "permutation_test":
            mde = core.solve_effect(
                lambda d: core.permutation_power(d, n_total, alpha, alternative),
                power_val, 1e-6, 10.0)
            label = "Cohen\u2019s d"
        else:
            return None

        if mde is None:
            return None
        return info(
            f"**Minimum detectable {label}:** {mde:.4f} "
            f"(with N = {n_total}, \u03b1 = {alpha}, power = {power_val:.0%})")
    except Exception as exc:
        raise RuntimeError(f"MDE calculation failed: {exc}") from exc


# ── Budget & Feasibility ─────────────────────────────────────────────────

def _budget_block(params, n_total, dropout_rate, n_total_adj=None):
    """Cost and recruitment feasibility estimates."""
    cost_per = params.get("cost_per_participant")
    recruitment_rate = params.get("recruitment_rate")
    if (cost_per is None or cost_per == 0) and (recruitment_rate is None or recruitment_rate == 0):
        return None

    recruit_n = int(n_total_adj) if n_total_adj else int(n_total)
    lines = ["**Budget & Feasibility**\n"]
    if cost_per is not None and cost_per > 0:
        total_cost = recruit_n * cost_per
        lines.append(f"- Recruited N: **{recruit_n}**")
        lines.append(f"- Total cost: N \u00d7 \u00a3{cost_per:.0f} = **\u00a3{total_cost:,.0f}**")
        if dropout_rate > 0 and n_total_adj:
            lines.append(f"- Statistical N before attrition: {int(n_total)}")
    if recruitment_rate is not None and recruitment_rate > 0:
        weeks = recruit_n / recruitment_rate
        months = weeks / 4.33
        lines.append(f"- Recruitment rate: {recruitment_rate:.0f}/week")
        lines.append(f"- Estimated duration: **{weeks:.0f} weeks** ({months:.1f} months)")
    return text("\n".join(lines))


# ── Interpretation guide ─────────────────────────────────────────────────

def _interpretation_guide(type_id, params, mode, alpha, power_val, n_total,
                          dropout_rate=0, n_total_adj=None):
    """Context-sensitive interpretation of results."""
    tips = []
    if type_id == "precision":
        ptype = params.get("param_type", "Mean")
        conf = params.get("conf_level", 95)
        if mode == "A Priori":
            tips.append(f"You need **N = {n_total}** to estimate the {ptype.lower()} "
                        f"with the requested {conf:.0f}% CI half-width.")
        else:
            tips.append(f"With N = {n_total}, the achieved {conf:.0f}% CI half-width "
                        f"is shown above.")
        tips.append("This is a precision calculation, not a hypothesis test; "
                    "there is no power or Type II error rate.")
        return text("**Interpretation Guide**\n\n" + "\n".join(f"- {t}" for t in tips))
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
                   alternative, dropout_rate, alpha_raw, achieved_power=None):
    """Auto-generated sample-size justification for grant/IRB protocols."""
    if type_id == "precision":
        ptype = params.get("param_type", "Mean")
        conf = params.get("conf_level", 95)
        return text(
            "**Sample Size Justification**\n\n"
            f"A precision-based sample size calculation was used to estimate the "
            f"{ptype.lower()} with a {conf:.0f}% confidence interval. A total of "
            f"**N = {n_total}** participants are required for the requested "
            "half-width. This is a precision calculation; no hypothesis test or "
            "power target is implied.")
    test_label = _TYPES.get(type_id, {}).get("label", type_id)
    mode_label = {
        "A Priori": "An a priori sample-size analysis",
        "Post Hoc": "A post-hoc power analysis",
        "Sensitivity": "A sensitivity analysis",
        "Criterion": "A criterion analysis",
        "Compromise": "A compromise power analysis",
    }.get(mode, f"A {mode.lower()} analysis")
    if mode == "Compromise":
        alpha_line = (
            f"The compromise-optimal significance level was \u03b1 = {alpha} "
            f"(cost ratio \u03b2/\u03b1 = {params.get('cost_ratio', 1.0):.2f}).")
        power_line = f"The achieved power was {power_val:.0%} (1 \u2212 \u03b2)."
    else:
        alpha_line = (
            f"The significance level was set at \u03b1 = {alpha}" +
            (f" (adjusted from {alpha_raw} for multiple comparisons)"
             if alpha_raw and alpha_raw != alpha else "") + ".")
        power_line = f"The target power was {power_val:.0%} (1 \u2212 \u03b2)."
    lines = [
        f"**Sample Size Justification**\n",
        f"{mode_label} based on the {test_label.lower()} was used.",
        alpha_line,
        power_line,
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
    elif mode == "Post Hoc":
        lines.append(f"With **N = {n_total}**, the achieved power was "
                     f"**{achieved_power if achieved_power is not None else power_val:.1%}**.")
    elif mode == "Sensitivity":
        lines.append("The result reports the smallest effect detectable at the "
                     "specified N, alpha, and target power.")
    elif mode == "Criterion":
        lines.append("The result reports the alpha required to reach the target power "
                     "at the specified N and effect size.")
    elif mode == "Compromise":
        lines.append(
            f"With **N = {n_total}**, the compromise-optimal alpha was "
            f"**{alpha:.4f}** and the achieved power was "
            f"**{achieved_power if achieved_power is not None else power_val:.1%}**.")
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
        "rmst": "survival", "gee": "cluster",
        "surv_margin": "survival",
    }
    topic = topic_map.get(type_id)
    selected = list(dict.fromkeys(
        refs.get("general", []) + refs.get(topic, []) + _extra.REFERENCES.get(type_id, [])))

    lines = ["**Key References**\n"]
    for i, r in enumerate(selected, 1):
        lines.append(f"{i}. {r}")
    return text("\n".join(lines))


# ── Self-register ─────────────────────────────────────────────────────────

from calculators import register  # noqa: E402
register("power", SPEC, power_calculate)


# ── Step-by-step derivation for every calculator ─────────────────────────────
_power_calculate_core = power_calculate

_SOLVES = {
    "A Priori": "the sample size that reaches the target power",
    "Post Hoc": "the power at the given sample size",
    "Sensitivity": "the smallest effect detectable with the given sample size and power",
    "Criterion": "the significance level implied by the given sample size, effect and power",
    "Compromise": "the α and power that balance the two error rates at the chosen cost ratio",
}


def power_calculate(params: dict) -> dict:  # noqa: F811 - wraps the core calculator
    """The calculator's result with its derivation: what is solved, the inputs,
    the formula, and the answer with the errors it implies."""
    from results import step

    res = _power_calculate_core(params)
    if not isinstance(res, dict) or res.get("steps") or not res.get("blocks"):
        return res
    type_id, mode = params.get("type"), params.get("mode", "A Priori")
    label = _TYPES.get(type_id, {}).get("label", type_id)
    summary = {}
    for b in res["blocks"]:
        if b.get("type") == "table" and b.get("title") == "Summary":
            summary = {str(r[0]): r[1] for r in b.get("data", [])}
    formula = (_FORMULAS.get(type_id) or {}).get(mode)
    if not formula:
        for b in res["blocks"]:
            c = str(b.get("content", ""))
            if b.get("type") == "text" and "**Formula:**" in c:
                formula = c.split("$$")[1] if c.count("$$") >= 2 else None
    inputs = ", ".join(f"{k} = {v}" for k, v in summary.items() if k not in ("Test", "Power", "N", "n"))
    meta = res.get("meta") or {}
    sample = (meta.get("sample") or {}) if isinstance(meta.get("sample"), dict) else {}
    achieved = meta.get("achieved_power")
    alpha = params.get("alpha", 0.05)
    solves = _SOLVES.get(mode, mode)
    if type_id == "survey":
        # a margin-of-error calculation: no power, no error rates
        solves = "the sample size that estimates the quantity within the requested margin of error"
        achieved = None
    steps = [
        step(1, f"What is solved ({mode})", subresult=f"{label}: {solves}."),
        step(2, "Inputs", subresult=inputs or "as entered"),
    ]
    if formula:
        steps.append(step(3, "Model", formula))
    answer = []
    if sample.get("n_total") is not None:
        answer.append(f"N = {sample['n_total']}")
    if achieved is not None:
        try:
            answer.append(f"power = {float(achieved):.4f}")
        except (TypeError, ValueError):
            pass
    if type_id == "survey" and "To contact" in summary:
        answer.append(f"to contact = {summary['To contact']}")
    if "Power" in summary and not achieved:
        answer.append(f"power = {summary['Power']}")
    steps.append(step(len(steps) + 1, "Answer", subresult="; ".join(answer) or "see the summary table"))
    if achieved is not None:
        try:
            steps.append(step(len(steps) + 1, "What the errors mean",
                              r"\alpha = P(\text{reject } H_0 \mid H_0),\quad \beta = 1 - \text{power}",
                              subresult=f"α = {alpha}; β = {1 - float(achieved):.4f}: the chance of missing an effect "
                                        "of the size assumed"))
        except (TypeError, ValueError):
            pass
    res["steps"] = steps
    return res

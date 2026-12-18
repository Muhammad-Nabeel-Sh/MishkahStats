"""Shared model, solvers and kernels for the Power & Sample Size calculator.

Phase 1 introduces one implementation per statistical family.  The calculator
module (``calculators.power``) owns the UI specs and presentation; this module
owns the numerical definitions and the structured result/sample model.

Every kernel has the same shape:

    power(params..., n, alpha, alternative) -> float
    n_for_power(params..., alpha, power, alternative) -> float
    effect_for_power(params..., n, alpha, power, alternative) -> float
    alpha_for_power(params..., n, power, alternative) -> float

The solvers are bracketing + Brent; no kernel performs a linear scan.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from math import atanh, ceil, exp, isfinite, log, sqrt
from typing import Callable

import numpy as np
from scipy.optimize import brentq
from scipy.stats import binom, chi2, f as f_dist, hypergeom, ncx2
from scipy.stats import ncf, nct, norm, t as t_dist


# ── structured results ────────────────────────────────────────────────────

@dataclass(frozen=True)
class Sample:
    """Canonical sample-size representation.

    ``n_total`` is always all participants/arms/observations combined.
    ``n_per_group`` is derived only at the presentation layer.
    """

    n_total: float | None = None
    n_per_group: tuple[float, ...] | None = None
    n_pairs: float | None = None
    n_events: float | None = None
    n_clusters: tuple[float, ...] | None = None
    allocation: tuple[float, ...] | None = None

    def as_dict(self) -> dict:
        return {
            "n_total": self.n_total,
            "n_per_group": list(self.n_per_group) if self.n_per_group else None,
            "n_pairs": self.n_pairs,
            "n_events": self.n_events,
            "n_clusters": list(self.n_clusters) if self.n_clusters else None,
            "allocation": list(self.allocation) if self.allocation else None,
        }


@dataclass
class PowerResult:
    """Structured primary result attached to the display blocks."""

    test_id: str
    mode: str
    solved_for: str
    sample: Sample
    effect: float | None = None
    effect_scale: str = ""
    alpha: float = 0.05
    target_power: float = 0.8
    achieved_power: float = 0.0
    status: str = "ok"           # ok | approximate | not_achievable | unsupported
    # False for margin-of-error calculators (Precision, Survey): there is no power
    # to show, and ``confidence`` (percent) is the level that applies instead.
    has_power: bool = True
    confidence: float | None = None
    warnings: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "test_id": self.test_id,
            "mode": self.mode,
            "solved_for": self.solved_for,
            "sample": self.sample.as_dict(),
            "effect": self.effect,
            "effect_scale": self.effect_scale,
            "alpha": self.alpha,
            "target_power": self.target_power,
            "achieved_power": self.achieved_power,
            "status": self.status,
            "has_power": self.has_power,
            "confidence": self.confidence,
            "warnings": list(self.warnings),
            "assumptions": list(self.assumptions),
        }


# ── generic solvers ───────────────────────────────────────────────────────

def solve_n(power_at: Callable[[float], float], target: float,
            lo: float = 2.0, hi: float | None = None,
            max_n: float = 1e8) -> float | None:
    """Smallest n with power_at(n) >= target (monotone non-decreasing)."""
    if power_at(lo) >= target:
        return lo
    if hi is None:
        hi = max(lo + 1.0, lo * 2.0)
    while power_at(hi) < target and hi < max_n:
        lo = hi
        hi = min(max_n, hi * 2.0)
    if power_at(hi) < target:
        return None
    return float(brentq(lambda x: power_at(x) - target, lo, hi, maxiter=200))


def solve_effect(power_at: Callable[[float], float], target: float,
                 lo: float, hi: float) -> float | None:
    """Solve a monotone effect on [lo, hi], tolerant of NaNs at extremes."""
    try:
        flo = power_at(lo) - target
        fhi = power_at(hi) - target
        if flo == 0:
            return lo
        if fhi == 0:
            return hi
        if isfinite(flo) and isfinite(fhi) and flo * fhi < 0:
            return float(brentq(lambda x: power_at(x) - target, lo, hi, maxiter=200))
    except (ValueError, FloatingPointError):
        pass
    # Fallback: scan for a finite sign change. Some noncentral distributions
    # return NaN for extreme noncentrality values.
    xs = np.linspace(lo, hi, 256)
    vals = []
    for x in xs:
        try:
            v = float(power_at(float(x))) - target
        except Exception:
            v = float("nan")
        vals.append(v if isfinite(v) else float("nan"))
    for i in range(1, len(xs)):
        a, b = vals[i - 1], vals[i]
        if isfinite(a) and isfinite(b) and a * b <= 0:
            try:
                return float(brentq(lambda x: float(power_at(x)) - target,
                                    float(xs[i - 1]), float(xs[i]), maxiter=200))
            except Exception:
                return float(xs[i])
    return None


def solve_alpha(power_at: Callable[[float], float], target: float,
                lo: float = 1e-6, hi: float = 0.5) -> float | None:
    """Solve alpha; power is monotone non-decreasing in alpha."""
    try:
        flo = power_at(lo) - target
        fhi = power_at(hi) - target
        if flo == 0:
            return lo
        if fhi == 0:
            return hi
        if flo * fhi > 0:
            return None
        return float(brentq(lambda a: power_at(a) - target, lo, hi, maxiter=200))
    except (ValueError, FloatingPointError):
        return None


# ── t-test kernels (exact noncentral t) ───────────────────────────────────

def t_power(d: float, n1: float, alpha: float = 0.05,
            alternative: str = "two-sided", n2: float | None = None) -> float:
    """One-sample/paired (n2=None) or two-sample noncentral-t power."""
    if d <= 0 or n1 <= 1:
        return 0.0
    if n2 is None:
        df = n1 - 1.0
        ncp = d * sqrt(n1)
    else:
        if n2 <= 1:
            return 0.0
        df = n1 + n2 - 2.0
        ncp = d / sqrt(1.0 / n1 + 1.0 / n2)
    if df <= 0:
        return 0.0
    if alternative == "two-sided":
        crit = t_dist.isf(alpha / 2.0, df)
        return float(nct.sf(crit, df, ncp) + nct.cdf(-crit, df, ncp))
    crit = t_dist.isf(alpha, df)
    return float(nct.sf(crit, df, ncp))


def t_n_for_power(d: float, alpha: float, power: float,
                  alternative: str = "two-sided", ratio: float = 1.0,
                  two_sample: bool = False) -> float | None:
    if two_sample:
        def p(n1):
            return t_power(d, n1, alpha, alternative, n1 * ratio)
    else:
        def p(n):
            return t_power(d, n, alpha, alternative)
    return solve_n(p, power, lo=2.0)


def t_effect_for_power(n1: float, alpha: float, power: float,
                       alternative: str = "two-sided",
                       n2: float | None = None) -> float | None:
    return solve_effect(
        lambda d: t_power(d, n1, alpha, alternative, n2), power,
        lo=1e-6, hi=10.0)


def t_alpha_for_power(d: float, n1: float, power: float,
                      alternative: str = "two-sided",
                      n2: float | None = None) -> float | None:
    return solve_alpha(
        lambda a: t_power(d, n1, a, alternative, n2), power)


# ── TOST (two one-sided tests) ────────────────────────────────────────────

# The exact TOST power is the joint probability that both one-sided tests
# reject.  For df <= 500 we integrate the conditional normal rejection
# probability over the scaled chi distribution of the estimated SE with
# Gauss-Legendre quadrature; above 500 the normal limit is accurate to far
# beyond the precision displayed by the UI.
_TOST_NODES = 64
_TOST_QUAD_X, _TOST_QUAD_W = np.polynomial.legendre.leggauss(_TOST_NODES)


def tost_power_from_se(delta: float, margin: float, se: float, df: float,
                       alpha: float = 0.05) -> float:
    """Exact TOST power given the SE of the difference and its df."""
    if se <= 0 or df <= 0 or margin <= abs(delta):
        return 0.0
    tcrit = float(t_dist.isf(alpha, df))
    if tcrit == 0:
        # At alpha = 0.5 the critical value is zero; the acceptance region is
        # simply |delta + Z*se| < margin.
        pwr = norm.cdf(margin / se - delta / se) - norm.cdf(-margin / se - delta / se)
        return float(max(0.0, min(1.0, pwr)))
    if tcrit < 0:
        return 0.0
    m = margin / se
    d = delta / se
    if df > 500:
        z = float(norm.ppf(1.0 - alpha))
        pwr = norm.cdf(m - z - d) - norm.cdf(-m + z - d)
        return float(max(0.0, min(1.0, pwr)))
    umax = m / tcrit
    if umax <= 0:
        return 0.0
    intervals = [(0.0, min(1.0, umax))]
    if umax > 1.0:
        intervals.append((1.0, umax))
    total = 0.0
    for a, b in intervals:
        if b <= a:
            continue
        u = 0.5 * (b - a) * _TOST_QUAD_X + 0.5 * (b + a)
        w = 0.5 * (b - a) * _TOST_QUAD_W
        lo = -m + tcrit * u - d
        hi = m - tcrit * u - d
        density = 2.0 * df * u * chi2.pdf(df * u * u, df)
        total += float(np.sum(w * (norm.cdf(hi) - norm.cdf(lo)) * density))
    return float(max(0.0, min(1.0, total)))


def tost_power(param_type: str, delta: float, margin: float,
               p1: float, p2: float, sd: float,
               n1: float, n2: float, alpha: float = 0.05) -> float:
    """TOST power for means or proportions."""
    if n1 <= 1 or n2 <= 1:
        return 0.0
    df = n1 + n2 - 2.0
    if param_type == "Proportion":
        p_bar = (p1 + p2) / 2.0
        if not (0 < p_bar < 1):
            return 0.0
        se = sqrt(p_bar * (1.0 - p_bar) * (1.0 / n1 + 1.0 / n2))
    else:
        se = sd * sqrt(1.0 / n1 + 1.0 / n2)
    return tost_power_from_se(delta, margin, se, df, alpha)


def tost_n_for_power(param_type: str, delta: float, margin: float,
                     p1: float, p2: float, sd: float, alpha: float,
                     power: float, ratio: float = 1.0) -> float | None:
    """Continuous group-1 n for a target TOST power."""
    if margin <= abs(delta) or ratio <= 0:
        return None
    return solve_n(
        lambda n1: tost_power(param_type, delta, margin, p1, p2, sd,
                              n1, n1 * ratio, alpha),
        power, lo=2.0, max_n=1e8)


def tost_margin_for_power(param_type: str, delta: float, p1: float, p2: float,
                          sd: float, n1: float, n2: float, alpha: float,
                          power: float, hi: float = 50.0) -> float | None:
    """Smallest equivalence margin reaching the target power."""
    if n1 <= 1 or n2 <= 1:
        return None
    lo = abs(delta) + 1e-9
    if lo >= hi:
        return None
    return solve_effect(
        lambda m: tost_power(param_type, delta, m, p1, p2, sd, n1, n2, alpha),
        power, lo, hi)


def tost_alpha_for_power(param_type: str, delta: float, margin: float,
                         p1: float, p2: float, sd: float, n1: float,
                         n2: float, power: float) -> float | None:
    return solve_alpha(
        lambda a: tost_power(param_type, delta, margin, p1, p2, sd, n1, n2, a),
        power)


# ── one-sample proportion ────────────────────────────────────────────────

def prop_one_power(p0: float, p1: float, n: float, alpha: float = 0.05,
                   alternative: str = "two-sided") -> float:
    if n <= 0 or not (0 < p0 < 1) or not (0 < p1 < 1) or p0 == p1:
        return 0.0
    diff = abs(p1 - p0)
    se0 = sqrt(p0 * (1.0 - p0))
    se1 = sqrt(p1 * (1.0 - p1))
    if se0 <= 0 or se1 <= 0:
        return 0.0
    if alternative == "larger" and p1 <= p0:
        return 0.0
    if alternative == "smaller" and p1 >= p0:
        return 0.0
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    z = diff * sqrt(n)
    pwr = norm.cdf((z - zc * se0) / se1)
    if alternative == "two-sided":
        pwr += norm.cdf((-z - zc * se0) / se1)
    return float(max(0.0, min(1.0, pwr)))


def prop_one_n(p0: float, p1: float, alpha: float, power: float,
               alternative: str = "two-sided") -> int:
    diff = abs(p1 - p0)
    if diff <= 0:
        return 0
    za = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    zb = norm.ppf(power)
    n = ((za * sqrt(p0 * (1 - p0)) + zb * sqrt(p1 * (1 - p1))) / diff) ** 2
    return max(int(ceil(n)), 2)


def prop_one_effect(n: float, p0: float, alpha: float, power: float,
                    alternative: str = "two-sided") -> float | None:
    return solve_effect(
        lambda p1: prop_one_power(p0, p1, n, alpha, alternative), power,
        lo=max(1e-6, p0 - 0.6), hi=min(1 - 1e-6, p0 + 0.6))


def prop_one_alpha(p0: float, p1: float, n: float, power: float,
                   alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: prop_one_power(p0, p1, n, a, alternative), power)


# ── two-sample proportion (Cohen's h) ────────────────────────────────────

def prop_two_power(p1: float, p2: float, n1: float, alpha: float = 0.05,
                   alternative: str = "two-sided", ratio: float = 1.0) -> float:
    from statsmodels.stats.proportion import proportion_effectsize
    if n1 <= 0 or not (0 < p1 < 1) or not (0 < p2 < 1) or p1 == p2:
        return 0.0
    if alternative == "larger" and p2 <= p1:
        return 0.0
    if alternative == "smaller" and p2 >= p1:
        return 0.0
    try:
        h = abs(proportion_effectsize(p2, p1))
    except Exception:
        return 0.0
    n2 = n1 * ratio
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    ncp = h / sqrt(1.0 / n1 + 1.0 / n2)
    pwr = norm.cdf(ncp - zc)
    if alternative == "two-sided":
        pwr += norm.cdf(-ncp - zc)
    return float(max(0.0, min(1.0, pwr)))


def prop_two_n(p1: float, p2: float, alpha: float, power: float,
               alternative: str = "two-sided", ratio: float = 1.0) -> float | None:
    return solve_n(
        lambda n1: prop_two_power(p1, p2, n1, alpha, alternative, ratio),
        power, lo=2.0)


def prop_two_effect(n1: float, p1: float, alpha: float, power: float,
                    alternative: str = "two-sided",
                    ratio: float = 1.0) -> float | None:
    return solve_effect(
        lambda p2: prop_two_power(p1, p2, n1, alpha, alternative, ratio),
        power, lo=max(1e-6, p1 - 0.6), hi=min(1 - 1e-6, p1 + 0.6))


def prop_two_alpha(p1: float, p2: float, n1: float, power: float,
                   alternative: str = "two-sided",
                   ratio: float = 1.0) -> float | None:
    return solve_alpha(
        lambda a: prop_two_power(p1, p2, n1, a, alternative, ratio), power)


# ── Fisher exact test ────────────────────────────────────────────────────

@lru_cache(maxsize=4096)
def fisher_exact_power(p1: float, p2: float, n1: int, n2: int,
                       alpha: float = 0.05) -> float:
    """Unconditional power of the two-sided Fisher exact test.

    Conditions on the total number of successes, then sums the probability of
    every table whose conditional two-sided p-value is <= alpha.  This is the
    exact analogue of ``exact2x2::ss2x2`` for a 2x2 table.
    """
    n1, n2 = int(n1), int(n2)
    if n1 < 2 or n2 < 2 or not (0 < p1 < 1) or not (0 < p2 < 1):
        return 0.0
    N = n1 + n2
    wx = binom.pmf(np.arange(n1 + 1), n1, p1)
    wy = binom.pmf(np.arange(n2 + 1), n2, p2)
    total = 0.0
    # For each total success count, evaluate the conditional two-sided
    # p-value for every compatible table and sum the unconditional weights
    # of tables in the rejection region.  Vectorising the inner table loop
    # keeps the exact sensitivity path interactive at N ~ 200.
    for s in range(0, N + 1):
        lo = max(0, s - n2)
        hi = min(n1, s)
        if hi < lo:
            continue
        xs = np.arange(lo, hi + 1)
        pmf = hypergeom.pmf(xs, N, s, n1)
        order = np.argsort(pmf)
        sorted_pmf = pmf[order]
        cumulative = np.cumsum(sorted_pmf)
        # For each observed table, sum all null probabilities no larger.
        idx = np.searchsorted(sorted_pmf, pmf + 1e-12, side="right") - 1
        p_cond = cumulative[idx]
        weights = wx[xs] * wy[s - xs]
        total += float(weights[p_cond <= alpha + 1e-12].sum())
    return float(max(0.0, min(1.0, total)))


def fisher_exact_n_for_power(p1: float, p2: float, alpha: float, power: float,
                             ratio: float = 1.0, max_n: int = 600) -> int | None:
    """Smallest group-1 n with exact Fisher power >= target.

    Power is monotone enough for bracketed search, but the conditional
    enumeration is discrete and can wobble.  A binary bracket is followed by
    a downward verification window of 64 n-values so the returned value is
    still the smallest observed n that reaches the target.
    """
    def at(n1: int) -> float:
        n2 = max(2, int(np.ceil(n1 * ratio)))
        return fisher_exact_power(p1, p2, n1, n2, alpha)

    lo = 2
    if at(lo) >= power:
        return lo
    hi = lo * 2
    while hi < max_n and at(hi) < power:
        lo = hi
        hi = min(max_n, hi * 2)
    if at(hi) < power:
        return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if at(mid) >= power:
            hi = mid
        else:
            lo = mid
    candidate = hi
    while candidate > 2:
        found = None
        start = max(2, candidate - 64)
        for n in range(start, candidate):
            if at(n) >= power:
                found = n
                break
        if found is None:
            break
        candidate = found
    return candidate


# ── F tests (ANOVA / regression) ─────────────────────────────────────────

def f_power(df1: float, df2: float, ncp: float, alpha: float = 0.05) -> float:
    if df1 <= 0 or df2 <= 0 or ncp <= 0:
        return 0.0
    crit = f_dist.isf(alpha, df1, df2)
    return float(ncf.sf(crit, df1, df2, ncp))


def anova_power(f: float, n_total: float, k: int, alpha: float = 0.05) -> float:
    return f_power(k - 1, n_total - k, f * f * n_total, alpha)


def anova_n_for_power(f: float, k: int, alpha: float, power: float) -> float | None:
    return solve_n(lambda n: anova_power(f, n, k, alpha), power,
                   lo=k + 1.0)


def anova_effect(n_total: float, k: int, alpha: float, power: float) -> float | None:
    return solve_effect(
        lambda f: anova_power(f, n_total, k, alpha), power,
        lo=1e-6, hi=10.0)


def anova_alpha(f: float, n_total: float, k: int, power: float) -> float | None:
    return solve_alpha(
        lambda a: anova_power(f, n_total, k, a), power)


def regression_power(r2: float, n: float, k: int, alpha: float = 0.05) -> float:
    if not (0 < r2 < 1) or n <= k + 1:
        return 0.0
    f2 = r2 / (1.0 - r2)
    return f_power(k, n - k - 1, f2 * n, alpha)


def regression_n_for_power(r2: float, k: int, alpha: float, power: float) -> float | None:
    return solve_n(lambda n: regression_power(r2, n, k, alpha), power,
                   lo=k + 2.0)


def regression_effect(n: float, k: int, alpha: float, power: float) -> float | None:
    def p(r2):
        return regression_power(r2, n, k, alpha)
    return solve_effect(p, power, lo=1e-6, hi=0.999999)


def regression_alpha(r2: float, n: float, k: int, power: float) -> float | None:
    return solve_alpha(lambda a: regression_power(r2, n, k, a), power)


# ── correlation (Fisher z) ───────────────────────────────────────────────

def correlation_power(r: float, n: float, alpha: float = 0.05,
                      alternative: str = "two-sided") -> float:
    if n <= 3 or not (0 < abs(r) < 1):
        return 0.0
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    z = atanh(abs(r)) * sqrt(n - 3.0) - zc
    return float(norm.cdf(z))


def correlation_n_for_power(r: float, alpha: float, power: float,
                            alternative: str = "two-sided") -> float | None:
    if not (0 < abs(r) < 1):
        return None
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    z = atanh(abs(r))
    return float(3.0 + ((zc + norm.ppf(power)) / z) ** 2)


def correlation_effect(n: float, alpha: float, power: float,
                       alternative: str = "two-sided") -> float | None:
    return solve_effect(
        lambda r: correlation_power(r, n, alpha, alternative), power,
        lo=1e-6, hi=0.999999)


def correlation_alpha(r: float, n: float, power: float,
                      alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: correlation_power(r, n, a, alternative), power)


# ── survival ─────────────────────────────────────────────────────────────

def logrank_power(log_hr: float, n_events: float, alpha: float = 0.05,
                  ratio: float = 1.0) -> float:
    if n_events <= 0 or ratio <= 0 or abs(log_hr) <= 0:
        return 0.0
    ncp = abs(log_hr) * sqrt(n_events * ratio) / (1.0 + ratio)
    return float(norm.cdf(ncp - norm.ppf(1 - alpha / 2.0)))


def logrank_events_for_power(log_hr: float, alpha: float, power: float,
                             ratio: float = 1.0) -> float:
    if abs(log_hr) <= 0 or ratio <= 0:
        return 0.0
    z = norm.ppf(1 - alpha / 2.0) + norm.ppf(power)
    return (z * (1.0 + ratio) / (sqrt(ratio) * abs(log_hr))) ** 2


def cox_power(log_hr: float, n_events: float, sd_x: float, r2_x: float,
              alpha: float = 0.05) -> float:
    if n_events <= 0 or sd_x <= 0 or not (0 <= r2_x < 1) or abs(log_hr) <= 0:
        return 0.0
    ncp = abs(log_hr) * sd_x * sqrt(n_events * (1.0 - r2_x))
    return float(norm.cdf(ncp - norm.ppf(1 - alpha / 2.0)))


def cox_events_for_power(log_hr: float, sd_x: float, r2_x: float,
                         alpha: float, power: float) -> float:
    denom = sd_x * abs(log_hr) * sqrt(max(1e-12, 1.0 - r2_x))
    if denom <= 0:
        return 0.0
    return ((norm.ppf(1 - alpha / 2.0) + norm.ppf(power)) / denom) ** 2


# ── chi-square goodness of fit ───────────────────────────────────────────

def chi2_power(w: float, df: int, n: float, alpha: float = 0.05) -> float:
    if df <= 0 or n <= 0 or w <= 0:
        return 0.0
    crit = chi2.isf(alpha, df)
    return float(ncx2.sf(crit, df, nc=n * w * w))


def chi2_n_for_power(w: float, df: int, alpha: float, power: float) -> float | None:
    return solve_n(lambda n: chi2_power(w, df, n, alpha), power, lo=df + 1.0)


def chi2_effect(n: float, df: int, alpha: float, power: float) -> float | None:
    return solve_effect(lambda w: chi2_power(w, df, n, alpha), power,
                        lo=1e-6, hi=10.0)


def chi2_alpha(w: float, df: int, n: float, power: float) -> float | None:
    return solve_alpha(lambda a: chi2_power(w, df, n, a), power)


# ── Mann-Whitney ─────────────────────────────────────────────────────────

def mw_d(p: float) -> float:
    return sqrt(12.0) * abs(p - 0.5)


def mw_power(p: float, n_total: float, alpha: float = 0.05,
             are: float = 0.86, alternative: str = "two-sided") -> float:
    if n_total <= 0 or are <= 0 or not (0.5 < p < 1):
        return 0.0
    n_eff = (n_total / 2.0) * are
    if n_eff <= 0:
        return 0.0
    z = mw_d(p) * sqrt(n_eff / 2.0)
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    pwr = norm.cdf(z - zc)
    if alternative == "two-sided":
        pwr += norm.cdf(-z - zc)
    return float(max(0.0, min(1.0, pwr)))


def mw_n_total(p: float, alpha: float, power: float, are: float = 0.86,
               alternative: str = "two-sided") -> float | None:
    return solve_n(lambda n: mw_power(p, n, alpha, are, alternative),
                   power, lo=4.0)


def mw_effect(n_total: float, alpha: float, power: float, are: float = 0.86,
              alternative: str = "two-sided") -> float | None:
    return solve_effect(
        lambda p: mw_power(p, n_total, alpha, are, alternative),
        power, 0.5 + 1e-9, 0.999999)


def mw_alpha(p: float, n_total: float, power: float, are: float = 0.86,
             alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: mw_power(p, n_total, a, are, alternative), power)


# ── Wilcoxon signed-rank ──────────────────────────────────────────────────

def wsr_d(p: float) -> float:
    """Standardized signed-rank effect used by the calculator."""
    return 2.0 * sqrt(3.0) * (p - 0.5)


def wsr_power(p: float, n_total: float, alpha: float = 0.05,
              are: float = 0.955, alternative: str = "two-sided") -> float:
    if n_total <= 0 or are <= 0 or not (0.5 < p < 1):
        return 0.0
    n_eff = (n_total * are) / 2.0
    if n_eff <= 0:
        return 0.0
    z = wsr_d(p) * sqrt(n_eff)
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    pwr = norm.cdf(z - zc)
    if alternative == "two-sided":
        pwr += norm.cdf(-z - zc)
    return float(max(0.0, min(1.0, pwr)))


def wsr_n_for_power(p: float, alpha: float, power: float,
                    are: float = 0.955,
                    alternative: str = "two-sided") -> float | None:
    return solve_n(lambda n: wsr_power(p, n, alpha, are, alternative),
                   power, lo=4.0)


def wsr_effect(n_total: float, alpha: float, power: float,
               are: float = 0.955,
               alternative: str = "two-sided") -> float | None:
    return solve_effect(
        lambda p: wsr_power(p, n_total, alpha, are, alternative),
        power, 0.5 + 1e-9, 0.999999)


def wsr_alpha(p: float, n_total: float, power: float,
              are: float = 0.955,
              alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: wsr_power(p, n_total, a, are, alternative), power)


# ── Kruskal-Wallis (ANOVA/ARE approximation) ─────────────────────────────

def kruskal_power(f: float, n_total: float, k: int, alpha: float = 0.05,
                  are: float = 0.955) -> float:
    if f <= 0 or n_total <= 0 or k < 2 or are <= 0:
        return 0.0
    n_eff = n_total * are
    return f_power(k - 1, n_eff - k, f * f * n_eff, alpha)


def kruskal_n_for_power(f: float, k: int, alpha: float, power: float,
                        are: float = 0.955) -> float | None:
    raw = solve_n(lambda n: kruskal_power(f, n, k, alpha, are), power,
                  lo=k + 1.0)
    if raw is None:
        return None
    n_per = int(ceil(raw / k))
    return float(n_per * k)


def kruskal_effect(n_total: float, k: int, alpha: float, power: float,
                   are: float = 0.955) -> float | None:
    return solve_effect(
        lambda f: kruskal_power(f, n_total, k, alpha, are), power,
        1e-6, 10.0)


def kruskal_alpha(f: float, n_total: float, k: int, power: float,
                  are: float = 0.955) -> float | None:
    return solve_alpha(
        lambda a: kruskal_power(f, n_total, k, a, are), power)


# ── Friedman (noncentral-F adaptation) ───────────────────────────────────

def friedman_f(w: float) -> float:
    if not (0 < w < 1):
        return 0.0
    return sqrt(w / (1.0 - w))


def friedman_power(w: float, k: int, m: int, n_total: float,
                   alpha: float = 0.05, are: float = 0.955) -> float:
    if n_total <= 0 or k < 2 or m < 2 or are <= 0 or not (0 < w < 1):
        return 0.0
    n_eff = max(n_total * are / m, k + 1.0)
    f = friedman_f(w)
    return f_power(k - 1, n_eff - k, f * f * n_eff, alpha)


def friedman_n_for_power(w: float, k: int, m: int, alpha: float,
                         power: float, are: float = 0.955) -> float | None:
    raw = solve_n(lambda n: friedman_power(w, k, m, n, alpha, are),
                  power, lo=k * 2.0)
    if raw is None:
        return None
    n_per = int(ceil(raw / k))
    return float(n_per * k)


def friedman_effect(n_total: float, k: int, m: int, alpha: float,
                    power: float, are: float = 0.955) -> float | None:
    return solve_effect(
        lambda w: friedman_power(w, k, m, n_total, alpha, are), power,
        1e-6, 0.999999)


def friedman_alpha(w: float, k: int, m: int, n_total: float,
                   power: float, are: float = 0.955) -> float | None:
    return solve_alpha(
        lambda a: friedman_power(w, k, m, n_total, a, are), power)


# ── McNemar ──────────────────────────────────────────────────────────────

def mcnemar_power(p_b: float, p_c: float, n: float, alpha: float = 0.05,
                  alternative: str = "two-sided") -> float:
    diff = abs(p_b - p_c)
    disc = p_b + p_c
    if n <= 0 or diff <= 0 or disc <= 0:
        return 0.0
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    return float(norm.cdf(diff * sqrt(n / disc) - zc))


def mcnemar_n(p_b: float, p_c: float, alpha: float, power: float,
              alternative: str = "two-sided") -> float | None:
    return solve_n(lambda n: mcnemar_power(p_b, p_c, n, alpha, alternative),
                   power, lo=4.0)


def mcnemar_effect(n: float, p_b: float, alpha: float, power: float,
                   alternative: str = "two-sided") -> float | None:
    # Solve the absolute discordance gap while keeping p_b + p_c fixed.
    disc = p_b * 2.0
    return solve_effect(
        lambda gap: mcnemar_power(p_b, max(0.0, p_b - gap), n, alpha, alternative),
        power, 1e-6, max(1e-6, p_b - 1e-6))


def mcnemar_alpha(p_b: float, p_c: float, n: float, power: float,
                  alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: mcnemar_power(p_b, p_c, n, a, alternative), power)


# ── logistic regression (Wald) ───────────────────────────────────────────

def logistic_d_eff(ev_rate: float, or_val: float) -> float:
    if not (0 < ev_rate < 1) or or_val <= 0:
        return 0.0
    p1 = (or_val * ev_rate) / (1.0 - ev_rate + or_val * ev_rate)
    d_log = abs(p1 - ev_rate)
    p_bar = (ev_rate + p1) / 2.0
    se = sqrt(2.0 * p_bar * (1.0 - p_bar))
    return d_log / se if se > 0 else 0.0


def logistic_power(k: int, ev_rate: float, or_val: float, n: float,
                   alpha: float = 0.05,
                   alternative: str = "two-sided") -> float:
    d_eff = logistic_d_eff(ev_rate, or_val)
    n_eff = n * ev_rate * (1.0 - ev_rate)
    df2 = n - k - 1.0
    if n_eff <= 0 or d_eff <= 0 or df2 <= 0:
        return 0.0
    ncp = d_eff * d_eff * n_eff
    if alternative in ("larger", "smaller"):
        return float(norm.sf(norm.ppf(1 - alpha) - sqrt(ncp)))
    return f_power(1, df2, ncp, alpha)


def logistic_n_for_power(k: int, ev_rate: float, or_val: float, alpha: float,
                         power: float, alternative: str = "two-sided",
                         min_per_predictor: int = 10,
                         max_n: float = 300000) -> float | None:
    base = max(k + 2, min_per_predictor * k)
    if logistic_power(k, ev_rate, or_val, base, alpha, alternative) >= power:
        return float(base)
    return solve_n(
        lambda n: logistic_power(k, ev_rate, or_val, n, alpha, alternative),
        power, lo=base + 1.0, max_n=max_n)


def logistic_or_for_power(k: int, ev_rate: float, n: float, alpha: float,
                          power: float, alternative: str = "two-sided",
                          hi: float = 100.0) -> float | None:
    return solve_effect(
        lambda o: logistic_power(k, ev_rate, o, n, alpha, alternative),
        power, 1.0001, hi)


def logistic_alpha(k: int, ev_rate: float, or_val: float, n: float,
                   power: float, alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: logistic_power(k, ev_rate, or_val, n, a, alternative), power)


# ── kappa ────────────────────────────────────────────────────────────────

def kappa_power(kappa: float, null_kappa: float, n: float,
                alpha: float = 0.05) -> float:
    dk = kappa - null_kappa
    nk = null_kappa * (1.0 - null_kappa)
    if dk <= 0 or nk <= 0 or n <= 0:
        return 0.0
    return float(norm.cdf(dk * sqrt(n / nk) - norm.ppf(1 - alpha / 2.0)))


def kappa_n_for_power(kappa: float, null_kappa: float, alpha: float,
                      power: float) -> float | None:
    dk = kappa - null_kappa
    nk = null_kappa * (1.0 - null_kappa)
    if dk <= 0 or nk <= 0:
        return None
    return solve_n(lambda n: kappa_power(kappa, null_kappa, n, alpha),
                   power, lo=4.0)


def kappa_effect(n: float, null_kappa: float, alpha: float,
                 power: float) -> float | None:
    return solve_effect(
        lambda k: kappa_power(k, null_kappa, n, alpha),
        power, null_kappa + 1e-9, 0.999999)


def kappa_alpha(kappa: float, null_kappa: float, n: float,
                power: float) -> float | None:
    return solve_alpha(
        lambda a: kappa_power(kappa, null_kappa, n, a), power)


# ── ROC / AUC ────────────────────────────────────────────────────────────

def roc_variance(auc: float, ratio: float) -> float:
    """Obuchowski variance of the AUC (pROC's var_theta_obuchowski)."""
    if ratio <= 0 or not (0.5 <= auc < 1):
        return 0.0
    a = norm.ppf(auc) * sqrt(2.0)
    return float(0.0099 * exp(-a * a / 2.0)
                 * ((5.0 * a * a + 8.0) + (a * a + 8.0) / ratio))


def roc_power(auc: float, null_auc: float, ratio: float, n_total: float,
              alpha: float = 0.05) -> float:
    v = roc_variance(auc, ratio)
    delta = auc - null_auc
    n_cases = n_total / (1.0 + ratio)
    if v <= 0 or delta <= 0 or n_cases <= 0:
        return 0.0
    z_alpha = norm.ppf(1.0 - alpha / 2.0)
    v0 = 0.0792 * (1.0 + 1.0 / ratio)
    z_beta = (delta * sqrt(n_cases) - z_alpha * sqrt(v0)) / sqrt(v)
    return float(norm.cdf(z_beta))


def roc_n_for_power(auc: float, null_auc: float, ratio: float, alpha: float,
                    power: float) -> float | None:
    v = roc_variance(auc, ratio)
    delta = auc - null_auc
    if v <= 0 or delta <= 0 or ratio <= 0:
        return None
    z_alpha = norm.ppf(1.0 - alpha / 2.0)
    z_beta = norm.ppf(power)
    v0 = 0.0792 * (1.0 + 1.0 / ratio)
    n_cases = ((z_alpha * sqrt(v0) + z_beta * sqrt(v)) ** 2) / (delta ** 2)
    return n_cases * (1.0 + ratio)


def roc_compare_variances(auc1: float, auc2: float, r: float, ratio: float) -> tuple[float, float]:
    """Per-case variances of AUC1 - AUC2 under H0 (both equal their mean) and H1
    (Obuchowski & McClish 1997): V1 + V2 - 2 r sqrt(V1 V2); r is the correlation
    between the two AUCs (0 for different patients, about 0.3 to 0.6 for two tests
    on the same patients; Hanley & McNeil 1983)."""
    v1, v2 = roc_variance(auc1, ratio), roc_variance(auc2, ratio)
    v_h1 = v1 + v2 - 2.0 * r * sqrt(v1 * v2)
    vbar = roc_variance((auc1 + auc2) / 2.0, ratio)
    v_h0 = 2.0 * vbar * (1.0 - r)
    return v_h0, v_h1


def roc_compare_n(auc1: float, auc2: float, r: float, ratio: float, alpha: float, power: float) -> float | None:
    """Cases needed to detect AUC1 != AUC2 (two-sided); total N = cases (1 + ratio)."""
    delta = abs(auc1 - auc2)
    if delta <= 0 or not (-1 < r < 1):
        return None
    v0, v1 = roc_compare_variances(auc1, auc2, r, ratio)
    if v0 <= 0 or v1 <= 0:
        return None
    z_a, z_b = norm.ppf(1 - alpha / 2), norm.ppf(power)
    return (z_a * sqrt(v0) + z_b * sqrt(v1)) ** 2 / delta ** 2


def roc_compare_power(auc1: float, auc2: float, r: float, ratio: float, n_cases: float, alpha: float) -> float:
    v0, v1 = roc_compare_variances(auc1, auc2, r, ratio)
    delta = abs(auc1 - auc2)
    if n_cases <= 0 or v1 <= 0 or delta <= 0:
        return 0.0
    z_a = norm.ppf(1 - alpha / 2)
    return float(norm.cdf((delta * sqrt(n_cases) - z_a * sqrt(v0)) / sqrt(v1)))


def roc_effect(n_total: float, null_auc: float, ratio: float, alpha: float,
               power: float) -> float | None:
    return solve_effect(
        lambda a: roc_power(a, null_auc, ratio, n_total, alpha),
        power, null_auc + 1e-6, 0.999999)


def roc_alpha(auc: float, null_auc: float, ratio: float, n_total: float,
              power: float) -> float | None:
    return solve_alpha(
        lambda a: roc_power(auc, null_auc, ratio, n_total, a), power)


# ── MANOVA ───────────────────────────────────────────────────────────────

def manova_df(manova_test: str, k: int, dv: int, n: float):
    v_den = n - k - dv
    if v_den <= 0:
        return None
    u = dv
    v_num = k - 1
    s_val = min(u, v_num)
    df1 = u * v_num
    if manova_test == "Pillai's Trace":
        df2 = s_val * (v_den - dv + 1) + 4
    elif manova_test == "Wilks' Lambda":
        t_val = max(np.sqrt((u ** 2 * v_num ** 2 - 4) / max(u ** 2 + v_num ** 2 - 5, 1)), 1)
        df2 = (v_den - (u - v_num + 1) / 2) * t_val - (u * v_num - 2) / 2
    elif manova_test == "Hotelling-Lawley Trace":
        df2 = s_val * (v_den - dv - 1) + 4
    else:  # Roy's Largest Root
        df2 = v_den - u + s_val + 2
    return df1, df2


def manova_power(k: int, dv: int, f2: float, rho: float, n: float,
                 alpha: float = 0.05,
                 manova_test: str = "Pillai's Trace") -> float:
    dfs = manova_df(manova_test, k, dv, n)
    if dfs is None or f2 <= 0:
        return 0.0
    df1, df2 = dfs
    ncp = f2 * n * (1.0 - rho)
    return f_power(df1, df2, ncp, alpha)


def manova_n_for_power(k: int, dv: int, f2: float, rho: float, alpha: float,
                       power: float, manova_test: str = "Pillai's Trace") -> float | None:
    return solve_n(
        lambda n: manova_power(k, dv, f2, rho, n, alpha, manova_test),
        power, lo=k + dv + 2.0)


def manova_effect(k: int, dv: int, rho: float, n: float, alpha: float,
                  power: float, manova_test: str = "Pillai's Trace") -> float | None:
    return solve_effect(
        lambda f2: manova_power(k, dv, f2, rho, n, alpha, manova_test),
        power, 1e-6, 10.0)


def manova_alpha(k: int, dv: int, f2: float, rho: float, n: float,
                 power: float, manova_test: str = "Pillai's Trace") -> float | None:
    return solve_alpha(
        lambda a: manova_power(k, dv, f2, rho, n, a, manova_test), power)


# ── cluster RCT ──────────────────────────────────────────────────────────

def cluster_power(d: float, n_total: float, icc: float, cluster_size: int,
                  ratio: float = 1.0, alpha: float = 0.05,
                  alternative: str = "two-sided") -> float:
    deff = 1.0 + (cluster_size - 1.0) * icc
    n1 = n_total / (1.0 + ratio) if ratio > 0 else n_total / 2.0
    n_ind = n1 / deff
    if n_ind <= 1:
        return 0.0
    return t_power(d, n_ind, alpha, alternative, n_ind * ratio)


def cluster_n_for_power(d: float, icc: float, cluster_size: int,
                        ratio: float, alpha: float, power: float,
                        alternative: str = "two-sided") -> tuple[int, int] | None:
    n1_ind = t_n_for_power(d, alpha, power, alternative, ratio, two_sample=True)
    if n1_ind is None:
        return None
    deff = 1.0 + (cluster_size - 1.0) * icc
    n1 = int(np.ceil(np.ceil(n1_ind * deff) / cluster_size) * cluster_size)
    c1 = int(np.ceil(n1 / cluster_size))
    c2 = int(np.ceil(np.ceil(n1 * ratio) / cluster_size))
    return c1, c2


def cluster_effect(n_total: float, icc: float, cluster_size: int,
                   ratio: float, alpha: float, power: float,
                   alternative: str = "two-sided") -> float | None:
    return solve_effect(
        lambda d: cluster_power(d, n_total, icc, cluster_size, ratio,
                                alpha, alternative),
        power, 1e-6, 10.0)


def cluster_alpha(d: float, n_total: float, icc: float, cluster_size: int,
                  ratio: float, power: float,
                  alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: cluster_power(d, n_total, icc, cluster_size, ratio,
                                a, alternative), power)


# ── non-inferiority ──────────────────────────────────────────────────────

def noninferiority_power(margin: float, sd: float, n_total: float,
                         alpha: float = 0.05) -> float:
    n_per = n_total / 2.0
    if n_per <= 0 or sd <= 0 or margin <= 0:
        return 0.0
    se = sd * sqrt(2.0 / n_per)
    return float(norm.cdf(margin / se - norm.ppf(1 - alpha)))


def noninferiority_n(margin: float, sd: float, alpha: float,
                     power: float) -> int:
    n_per = 2.0 * ((norm.ppf(1 - alpha) + norm.ppf(power)) * sd / margin) ** 2
    return max(int(ceil(n_per)), 2) * 2


def noninferiority_effect(n_total: float, sd: float, alpha: float,
                          power: float) -> float | None:
    n_per = n_total / 2.0
    if n_per <= 0:
        return None
    return (norm.ppf(1 - alpha) + norm.ppf(power)) * sd * sqrt(2.0 / n_per)


def noninferiority_alpha(margin: float, sd: float, n_total: float,
                         power: float) -> float | None:
    n_per = n_total / 2.0
    if n_per <= 0 or sd <= 0:
        return None
    se = sd * sqrt(2.0 / n_per)
    return float(1.0 - norm.cdf(margin / se - norm.ppf(power)))


# ── mixed / polynomial / survival / permutation ──────────────────────────

def mixed_anova_power(f: float, n_groups: int, n_time: int, n_total: float,
                      alpha: float = 0.05) -> float:
    n_per = n_total / n_groups
    df1 = (n_groups - 1) * (n_time - 1)
    df2 = n_groups * (n_per - 1) * (n_time - 1)
    if df1 <= 0 or df2 <= 0 or f <= 0:
        return 0.0
    return f_power(df1, df2, f * f * n_total, alpha)


def mixed_anova_n_for_power(f: float, n_groups: int, n_time: int, alpha: float,
                            power: float) -> float | None:
    return solve_n(
        lambda n: mixed_anova_power(f, n_groups, n_time, n, alpha),
        power, lo=max(n_groups * 2, 4))


def mixed_anova_effect(n_total: float, n_groups: int, n_time: int,
                       alpha: float, power: float) -> float | None:
    return solve_effect(
        lambda f: mixed_anova_power(f, n_groups, n_time, n_total, alpha),
        power, 1e-6, 10.0)


def mixed_anova_alpha(f: float, n_groups: int, n_time: int, n_total: float,
                      power: float) -> float | None:
    return solve_alpha(
        lambda a: mixed_anova_power(f, n_groups, n_time, n_total, a), power)


def polynomial_power(f: float, degree: int, n: float,
                     alpha: float = 0.05) -> float:
    df2 = n - degree - 1
    if df2 <= 0 or f <= 0:
        return 0.0
    return f_power(1, df2, f * f * n, alpha)


def polynomial_n_for_power(f: float, degree: int, alpha: float,
                           power: float) -> float | None:
    return solve_n(lambda n: polynomial_power(f, degree, n, alpha),
                   power, lo=degree + 2)


def polynomial_effect(n: float, degree: int, alpha: float,
                      power: float) -> float | None:
    return solve_effect(
        lambda f: polynomial_power(f, degree, n, alpha), power, 1e-6, 10.0)


def polynomial_alpha(f: float, degree: int, n: float,
                     power: float) -> float | None:
    return solve_alpha(
        lambda a: polynomial_power(f, degree, n, a), power)


def parametric_survival_power(hr: float, event_rate: float, n: float,
                              alpha: float = 0.05) -> float:
    if hr <= 0 or hr == 1 or event_rate <= 0 or n <= 0:
        return 0.0
    events = n * event_rate
    ncp = abs(log(hr)) * sqrt(events) / 2.0
    return float(norm.cdf(ncp - norm.ppf(1 - alpha / 2.0)))


def parametric_survival_n(hr: float, event_rate: float, alpha: float,
                          power: float) -> int:
    if hr <= 0 or hr == 1 or event_rate <= 0:
        return 0
    events = 4.0 * (norm.ppf(1 - alpha / 2.0) + norm.ppf(power)) ** 2 / log(hr) ** 2
    return int(ceil(events / event_rate))


def parametric_survival_effect(n: float, event_rate: float, alpha: float,
                               power: float,
                               direction: float = 1.0) -> float | None:
    """Hazard ratio at the target power, on the observed side of 1."""
    if n <= 0 or event_rate <= 0 or direction == 0:
        return None
    lo, hi = (1.000001, 100.0) if direction > 0 else (0.000001, 0.999999)
    return solve_effect(
        lambda hr: parametric_survival_power(hr, event_rate, n, alpha),
        power, lo, hi)


def parametric_survival_alpha(hr: float, event_rate: float, n: float,
                              power: float) -> float | None:
    return solve_alpha(
        lambda a: parametric_survival_power(hr, event_rate, n, a), power)


def permutation_power(d: float, n_total: float, alpha: float = 0.05,
                      alternative: str = "two-sided") -> float:
    n_per = n_total / 2.0
    if n_per <= 0 or d <= 0:
        return 0.0
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    return float(norm.cdf(d * sqrt(n_per / 2.0) - zc))


def permutation_n(d: float, alpha: float, power: float,
                  alternative: str = "two-sided") -> int:
    zc = norm.ppf(1 - alpha / 2.0) if alternative == "two-sided" else norm.ppf(1 - alpha)
    n_per = 2.0 * ((zc + norm.ppf(power)) / d) ** 2 if d > 0 else 0
    return max(int(ceil(n_per)), 2)


def permutation_effect(n_total: float, alpha: float, power: float,
                       alternative: str = "two-sided") -> float | None:
    return solve_effect(
        lambda d: permutation_power(d, n_total, alpha, alternative),
        power, 1e-6, 10.0)


def permutation_alpha(d: float, n_total: float, power: float,
                      alternative: str = "two-sided") -> float | None:
    return solve_alpha(
        lambda a: permutation_power(d, n_total, a, alternative), power)


# ── precision ────────────────────────────────────────────────────────────

def _precision_adjust(n: float, design_effect: float = 1.0,
                      population_size: float = 0.0) -> int:
    n_eff = max(float(n) * max(design_effect, 1.0), 3.0)
    if population_size and population_size > 1:
        n_eff = n_eff / (1.0 + (n_eff - 1.0) / population_size)
    return max(int(ceil(n_eff)), 3)


def precision_n_mean(sd: float, half_width: float, conf_level: float = 95.0,
                     design_effect: float = 1.0,
                     population_size: float = 0.0) -> int:
    ca = 1.0 - conf_level / 100.0
    n = max(int(ceil((norm.ppf(1 - ca / 2.0) * sd / half_width) ** 2)), 3)
    for _ in range(50):
        tv = t_dist.ppf(1 - ca / 2.0, n - 1)
        nn = max(int(ceil((tv * sd / half_width) ** 2)), 3)
        if nn == n:
            break
        n = nn
    return _precision_adjust(n, design_effect, population_size)


def precision_n_prop(p: float, half_width: float, conf_level: float = 95.0,
                     design_effect: float = 1.0,
                     population_size: float = 0.0) -> int:
    ca = 1.0 - conf_level / 100.0
    z = norm.ppf(1 - ca / 2.0)
    n = max(int(ceil(z * z * p * (1.0 - p) / (half_width ** 2))), 3)
    return _precision_adjust(n, design_effect, population_size)


def precision_halfwidth_mean(n: float, sd: float, conf_level: float = 95.0,
                             design_effect: float = 1.0,
                             population_size: float = 0.0) -> float:
    ca = 1.0 - conf_level / 100.0
    if n <= 0:
        return float("inf")
    fpc = max(0.0, 1.0 - (n / population_size if population_size else 0.0))
    return norm.ppf(1 - ca / 2.0) * sd * sqrt(max(design_effect, 1.0) * fpc / n)


def precision_halfwidth_prop(n: float, p: float, conf_level: float = 95.0,
                             design_effect: float = 1.0,
                             population_size: float = 0.0) -> float:
    ca = 1.0 - conf_level / 100.0
    if n <= 0:
        return float("inf")
    fpc = max(0.0, 1.0 - (n / population_size if population_size else 0.0))
    return norm.ppf(1 - ca / 2.0) * sqrt(
        max(design_effect, 1.0) * fpc * p * (1.0 - p) / n)


# ── survey sample size ───────────────────────────────────────────────────

def _ceil_int(x: float) -> int:
    """ceil() that ignores floating-point noise just above an integer."""
    return int(ceil(round(float(x), 9)))


def survey_n(*, param_type: str, half_width: float, conf_level: float,
             prop: float = 0.5, sd: float = 1.0, design_effect: float = 1.0,
             population_size: float = 0.0, response_rate: float = 100.0) -> dict:
    """Sample size to estimate a proportion or mean to a margin of error.

    n0 = z^2 p(1-p)/e^2 (proportion) or z^2 sd^2/e^2 (mean; t-based, as in the
    Precision calculator), times DEFF, then the finite-population correction
    n = n0/(1 + (n0 - 1)/N), rounded up; contacts = ceil(n / response rate).
    """
    require(half_width > 0, "Margin of error must be positive.")
    require(0 < conf_level < 100, "Confidence level must be between 0 and 100.")
    require(0 < response_rate <= 100, "Response rate must be between 0 and 100.")
    ca = 1.0 - conf_level / 100.0
    if param_type == "Mean":
        require(sd > 0, "SD must be positive.")
        n0 = float(precision_n_mean(sd, half_width, conf_level))
    else:
        require(0 < prop < 1, "Expected proportion must be between 0 and 1.")
        z = norm.ppf(1 - ca / 2.0)
        n0 = z * z * prop * (1.0 - prop) / (half_width ** 2)
    n_deff = n0 * max(float(design_effect), 1.0)
    if population_size and population_size > 1:
        n_fpc = n_deff / (1.0 + (n_deff - 1.0) / population_size)
    else:
        n_fpc = n_deff
    n = max(_ceil_int(n_fpc), 3)
    if population_size and population_size > 1:
        n = min(n, int(population_size))  # never more than the whole population
    n_contact = _ceil_int(n / (response_rate / 100.0))
    return {"n0": n0, "n_deff": n_deff, "n": n, "n_contact": n_contact}


def allocate(n: int, strata: list, method: str) -> list:
    """Split n across strata (name, N_h, S_h) by largest remainder.

    "proportional": n_h = n N_h / N.  "neyman": n_h = n N_h S_h / sum(N_h S_h).
    """
    if method not in ("proportional", "neyman"):
        raise ValueError(f"Unknown allocation method {method!r}.")
    if not strata:
        raise ValueError("At least one stratum is needed.")
    if method == "neyman":
        for name, _, s_h in strata:
            if s_h is None:
                raise ValueError(
                    f"Stratum {name!r} has no S_h; Neyman allocation needs a "
                    "standard deviation for every stratum.")
        weights = [nh * s for _, nh, s in strata]
    else:
        weights = [nh for _, nh, _ in strata]
    total = sum(weights)
    if total <= 0:
        raise ValueError("Stratum sizes must be positive.")
    exact = [n * w / total for w in weights]
    base = [int(x // 1) for x in exact]
    # largest remainder; ties go to the earlier stratum
    order = sorted(range(len(exact)), key=lambda i: (-(exact[i] - base[i]), i))
    for i in order[: int(n) - sum(base)]:
        base[i] += 1
    return [(strata[i][0], base[i]) for i in range(len(strata))]


def parse_strata(text: str, *, allow_sd: bool = True) -> list:
    """Read one ``name, N_h[, S_h]`` per line; blank lines are skipped."""
    out: list = []
    seen: set = set()
    for lineno, raw in enumerate(str(text or "").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]
        where = f"Strata line {lineno} ({line!r})"
        if len(parts) not in (2, 3) or not parts[0]:
            raise ValueError(f"{where}: expected 'name, N_h' or 'name, N_h, S_h'.")
        try:
            nh = float(parts[1])
            sh = float(parts[2]) if len(parts) == 3 else None
        except ValueError:
            raise ValueError(f"{where}: N_h and S_h must be numbers.") from None
        if len(parts) == 3 and not allow_sd:
            raise ValueError(
                f"{where}: only Neyman allocation uses S_h; write 'name, N_h' for "
                "proportional allocation. Write numbers without thousands "
                "separators (1200, not 1,200).")
        if not isfinite(nh) or nh <= 0:
            raise ValueError(f"{where}: N_h must be a positive number.")
        if sh is not None and (not isfinite(sh) or sh <= 0):
            raise ValueError(f"{where}: S_h must be a positive number.")
        if parts[0] in seen:
            raise ValueError(f"{where}: stratum name {parts[0]!r} is repeated.")
        seen.add(parts[0])
        out.append((parts[0], nh, sh))
    if not out:
        raise ValueError("Enter at least one stratum, one 'name, N_h[, S_h]' per line.")
    return out


# ── validation helpers ───────────────────────────────────────────────────

class ValidationError(ValueError):
    """A user-facing input error for a power calculator."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def finite(value: float | None) -> bool:
    return value is not None and isfinite(float(value))


def _two_group_total(power_at_total: Callable[[float], float], raw_total: float | None,
                     ratio: float, target: float) -> int | None:
    """Round a solved total N up to whole groups n1 + ceil(n1·ratio) with power >= target."""
    if raw_total is None:
        return None
    n1 = max(int(ceil(raw_total / (1.0 + ratio))) - 1, 2)
    for _ in range(10000):
        total = n1 + int(ceil(n1 * ratio))
        if power_at_total(total) >= target:
            return total
        n1 += 1
    return None


# ── RMST difference (ADDITIONS_BACKLOG P-02) ─────────────────────────────

def _z_power(delta_over_se: float, alpha: float, alternative: str = "two-sided") -> float:
    """Normal (Wald) power for a standardised difference."""
    z = abs(delta_over_se)
    if alternative == "two-sided":
        zc = norm.ppf(1 - alpha / 2)
        return float(norm.cdf(z - zc) + norm.cdf(-z - zc))
    return float(norm.cdf(z - norm.ppf(1 - alpha)))


def rmst_exponential(hazard: float, tau: float) -> float:
    """Restricted mean survival time to tau under an exponential model."""
    return (1.0 - exp(-hazard * tau)) / hazard


def rmst_unit_variance(hazard: float, tau: float, accrual: float, follow_up: float) -> float:
    """n × Var(Kaplan-Meier RMST) for exponential survival, uniform accrual over
    [0, accrual] and administrative censoring at accrual + follow_up:

        σ² = ∫₀^τ A(t)² λ / (S(t) G(t)) dt,  A(t) = ∫_t^τ S(u) du,

    where G is the probability of still being under observation at t.
    """
    from scipy.integrate import quad

    total = accrual + follow_up
    if tau > total + 1e-12:
        raise ValueError("The RMST horizon τ must not exceed accrual + follow-up.")

    def g(t):
        if accrual <= 0 or t <= follow_up:
            return 1.0
        return max((total - t) / accrual, 1e-300)

    def integrand(t):
        s = exp(-hazard * t)
        a = (s - exp(-hazard * tau)) / hazard
        return a * a * hazard / (s * g(t))

    pts = [follow_up] if 0 < follow_up < tau else None
    val, _ = quad(integrand, 0.0, tau, points=pts, limit=200)
    return float(val)


def rmst_power(median0: float, hr: float, tau: float, accrual: float, follow_up: float,
               n_total: float, ratio: float = 1.0, alpha: float = 0.05,
               alternative: str = "two-sided") -> float:
    if n_total <= 2 or median0 <= 0 or hr <= 0 or tau <= 0:
        return 0.0
    lam0 = log(2.0) / median0
    lam1 = lam0 * hr
    n0 = n_total / (1.0 + ratio)
    n1 = n_total - n0
    diff = rmst_exponential(lam1, tau) - rmst_exponential(lam0, tau)
    se = sqrt(rmst_unit_variance(lam0, tau, accrual, follow_up) / n0
              + rmst_unit_variance(lam1, tau, accrual, follow_up) / n1)
    return _z_power(diff / se, alpha, alternative) if se > 0 else 0.0


def rmst_n_for_power(median0, hr, tau, accrual, follow_up, ratio, alpha, power,
                     alternative="two-sided") -> int | None:
    if hr == 1:
        return None
    f = lambda n: rmst_power(median0, hr, tau, accrual, follow_up, n, ratio, alpha, alternative)
    return _two_group_total(f, solve_n(f, power, lo=4.0), ratio, power)


# ── GEE / longitudinal two-group comparison (ADDITIONS_BACKLOG P-05) ─────

def gee_unit_variance(contrast: str, m: int, rho: float) -> float:
    """Variance (per subject, σ = 1) of the summary compared between groups with
    an exchangeable working correlation (Diggle, Heagerty, Liang & Zeger 2002, §2.4):
    the time-averaged mean, (1 + (m−1)ρ)/m, or the slope over equally spaced
    times 0, 1, …, m−1, (1 − ρ)/Σ(t − t̄)².
    """
    m = int(m)
    if m < 1 or not (-1.0 / max(m - 1, 1) < rho < 1.0):
        raise ValueError("Need m ≥ 1 and −1/(m−1) < ρ < 1.")
    if contrast == "slope":
        if m < 2:
            raise ValueError("A slope needs at least 2 time points.")
        t = np.arange(m, dtype=float)
        return (1.0 - rho) / float(np.sum((t - t.mean()) ** 2))
    return (1.0 + (m - 1) * rho) / m


def gee_power(d: float, m: int, rho: float, contrast: str, n_total: float,
              ratio: float = 1.0, alpha: float = 0.05, alternative: str = "two-sided") -> float:
    if n_total <= 2 or d == 0:
        return 0.0
    n1 = n_total / (1.0 + ratio)
    n2 = n_total - n1
    v = gee_unit_variance(contrast, m, rho)
    return _z_power(d / sqrt(v * (1.0 / n1 + 1.0 / n2)), alpha, alternative)


def gee_n_for_power(d, m, rho, contrast, ratio, alpha, power, alternative="two-sided") -> int | None:
    if d == 0:
        return None
    f = lambda n: gee_power(d, m, rho, contrast, n, ratio, alpha, alternative)
    return _two_group_total(f, solve_n(f, power, lo=4.0), ratio, power)


# ── Survival non-inferiority / equivalence on the HR scale (P-01) ────────

def surv_event_probability(hazard: float, accrual: float, follow_up: float) -> float:
    """P(event observed) for exponential survival, uniform accrual over [0, R]
    and administrative censoring at R + f (Lachin & Foulkes 1986)."""
    if hazard <= 0:
        return 0.0
    if accrual <= 0:
        return 1.0 - exp(-hazard * follow_up)
    return 1.0 - (exp(-hazard * follow_up) - exp(-hazard * (accrual + follow_up))) / (hazard * accrual)


def hr_margin_power_events(hr: float, margin: float, events: float, ratio: float = 1.0,
                           alpha: float = 0.025, design: str = "noninferiority") -> float:
    """Power of a Wald/log-rank test on log HR with Schoenfeld's variance
    (1+r)²/(r·E).  Non-inferiority: H0 ln HR ≥ ln M (M > 1; mirrored when
    M < 1) at one-sided α.  Equivalence: two one-sided tests against M and 1/M."""
    if events <= 0 or hr <= 0 or margin <= 0 or margin == 1:
        return 0.0
    se = (1.0 + ratio) / sqrt(ratio * events)
    z = norm.ppf(1 - alpha)
    lhr, lm = log(hr), log(margin)
    if design == "equivalence":
        m = abs(lm)
        p = norm.cdf((m - lhr) / se - z) + norm.cdf((m + lhr) / se - z) - 1.0
        return float(max(0.0, p))
    sign = 1.0 if lm > 0 else -1.0
    return float(norm.cdf(sign * (lm - lhr) / se - z))


def hr_margin_events_for_power(hr, margin, ratio, alpha, power, design="noninferiority") -> float | None:
    if design != "equivalence":
        lm, lhr = log(margin), log(hr)
        gap = (lm - lhr) * (1.0 if lm > 0 else -1.0)
        if gap <= 0:
            return None
        return (1.0 + ratio) ** 2 / ratio * ((norm.ppf(1 - alpha) + norm.ppf(power)) / gap) ** 2
    if abs(log(hr)) >= abs(log(margin)):
        return None
    return solve_n(lambda e: hr_margin_power_events(hr, margin, e, ratio, alpha, design), power, lo=2.0)


def hr_margin_pooled_event_probability(hr, median0, accrual, follow_up, ratio) -> float:
    lam0 = log(2.0) / median0
    p0 = surv_event_probability(lam0, accrual, follow_up)
    p1 = surv_event_probability(lam0 * hr, accrual, follow_up)
    return (p0 + ratio * p1) / (1.0 + ratio)


# ── Ordinal outcome, proportional odds (P-03; Whitehead 1993) ─────────────

def po_treatment_probs(p_control, odds_ratio: float) -> np.ndarray:
    """Category probabilities in the treatment group under proportional odds,
    with OR > 1 shifting the treatment group towards the higher categories."""
    p = np.asarray(p_control, dtype=float)
    cum = np.cumsum(p)[:-1]
    cum = np.clip(cum, 1e-12, 1 - 1e-12)
    odds = cum / (1 - cum) / odds_ratio
    cum_t = odds / (1 + odds)
    return np.diff(np.concatenate([[0.0], cum_t, [1.0]]))


def ordinal_power_marginal(p_bar, odds_ratio: float, n1: float, n2: float, alpha: float = 0.05) -> float:
    """Whitehead's power for the proportional-odds log OR (as Hmisc::popower):
    V = n1·n2·N / (3(N+1)²) · (1 − Σ p̄³)."""
    n = n1 + n2
    if n1 <= 0 or n2 <= 0 or odds_ratio <= 0:
        return 0.0
    v = n1 * n2 * n / 3.0 / (n + 1.0) ** 2 * (1.0 - float(np.sum(np.asarray(p_bar, dtype=float) ** 3)))
    return float(norm.cdf(abs(log(odds_ratio)) * sqrt(v) - norm.ppf(1 - alpha / 2)))


def ordinal_power(p_control, odds_ratio, n_total, ratio=1.0, alpha=0.05) -> float:
    n1 = n_total / (1.0 + ratio)
    n2 = n_total - n1
    p_bar = (n1 * np.asarray(p_control, dtype=float) + n2 * po_treatment_probs(p_control, odds_ratio)) / n_total
    return ordinal_power_marginal(p_bar, odds_ratio, n1, n2, alpha)


def ordinal_n_for_power(p_control, odds_ratio, ratio, alpha, power) -> int | None:
    if odds_ratio == 1:
        return None
    f = lambda n: ordinal_power(p_control, odds_ratio, n, ratio, alpha)
    return _two_group_total(f, solve_n(f, power, lo=4.0), ratio, power)


# ── ICC (P-08; Walter, Eliasziw & Donner 1998) ────────────────────────────

def icc_power(rho1: float, rho0: float, n: float, k: int, alpha: float = 0.05) -> float:
    """Exact power of the one-way ANOVA F test of H0: ρ ≤ ρ0 against ρ = ρ1 > ρ0
    with n subjects each rated by k raters (normal random-effects model):
    MSB/MSW ~ (1 + kθ)/(1) · F(n−1, n(k−1)) with θ = ρ/(1−ρ)."""
    if n < 2 or k < 2 or not (0 <= rho0 < 1) or not (0 <= rho1 < 1):
        return 0.0
    df1, df2 = n - 1.0, n * (k - 1.0)
    t0, t1 = rho0 / (1 - rho0), rho1 / (1 - rho1)
    crit = f_dist.ppf(1 - alpha, df1, df2)
    return float(f_dist.sf(crit * (1 + k * t0) / (1 + k * t1), df1, df2))


def icc_n_for_power(rho1, rho0, k, alpha, power) -> int | None:
    if rho1 <= rho0:
        return None
    raw = solve_n(lambda n: icc_power(rho1, rho0, n, k, alpha), power, lo=3.0)
    if raw is None:
        return None
    n = max(int(ceil(raw)) - 1, 3)
    while icc_power(rho1, rho0, n, k, alpha) < power:
        n += 1
    return n


# ── Partial AUC (P-08; binormal model, fixed false-positive range) ────────

@lru_cache(maxsize=4096)
def pauc_binormal(a: float, b: float, fpr_max: float) -> float:
    """Population partial AUC over FPR ∈ [0, e] for the binormal ROC
    TPR = Φ(a + bΦ⁻¹(FPR)), i.e. diseased ~ N(a/b, 1/b²) and healthy ~ N(0, 1)."""
    from scipy.integrate import quad

    return float(quad(lambda u: norm.cdf(a + b * norm.ppf(u)), 0.0, fpr_max, limit=200)[0])


@lru_cache(maxsize=4096)
def pauc_unit_variances(a: float, b: float, fpr_max: float) -> tuple[float, float]:
    """Variances of the two influence components of the empirical partial AUC
    over FPR ∈ [0, e] (the area under the empirical ROC step function, as pROC
    computes it), so that Var(θ̂) ≈ v_D / n_D + v_H / n_H.

    θ = P(X > Y, Y > c) with c = Φ⁻¹(1 − e) the healthy-group quantile.  Because
    the cut-off is estimated from the healthy sample, its influence enters the
    healthy component (delta method):
        ψ_D(x) = P(c < Y < x),   ψ_H(y) = 1{y > c} · (S_D(y) − S_D(c)).
    Treating c as known instead overstates the variance (by about 2.5× at e = 0.2)."""
    from scipy.integrate import quad

    c = norm.ppf(1 - fpr_max)
    mu, sd = a / b, 1.0 / b
    # Diseased x: ψ_D(x) = P(c < Y < x) = max(Φ(x) − Φ(c), 0)
    psi_d = lambda x: max(norm.cdf(x) - norm.cdf(c), 0.0)
    lo, hi = mu - 12 * sd, mu + 12 * sd
    m1 = quad(lambda x: psi_d(x) * norm.pdf(x, mu, sd), lo, hi, points=[c], limit=400)[0]
    m2 = quad(lambda x: psi_d(x) ** 2 * norm.pdf(x, mu, sd), lo, hi, points=[c], limit=400)[0]
    # Healthy y: ψ_H(y) = 1{y > c} · (S_D(y) − S_D(c)); zero below c.
    sdc = norm.sf(c, mu, sd)
    psi_h = lambda y: norm.sf(y, mu, sd) - sdc
    h1 = quad(lambda y: psi_h(y) * norm.pdf(y), c, 12, limit=400)[0]
    h2 = quad(lambda y: psi_h(y) ** 2 * norm.pdf(y), c, 12, limit=400)[0]
    return m2 - m1 ** 2, h2 - h1 ** 2


def pauc_power(a, b, fpr_max, pauc0, n_total, ratio=1.0, alpha=0.05, alternative="larger") -> float:
    """Power of a z test of H0: pAUC = pAUC0 for a single test (n_D = N/(1+r),
    n_H = r·N/(1+r))."""
    if n_total <= 4:
        return 0.0
    n_d = n_total / (1.0 + ratio)
    n_h = n_total - n_d
    theta = pauc_binormal(a, b, fpr_max)
    v_d, v_h = pauc_unit_variances(a, b, fpr_max)
    se = sqrt(v_d / n_d + v_h / n_h)
    if alternative == "two-sided":
        return _z_power((theta - pauc0) / se, alpha, "two-sided")
    return float(norm.cdf((theta - pauc0) / se - norm.ppf(1 - alpha)))


def pauc_n_for_power(a, b, fpr_max, pauc0, ratio, alpha, power, alternative="larger") -> int | None:
    if pauc_binormal(a, b, fpr_max) <= pauc0:
        return None
    f = lambda n: pauc_power(a, b, fpr_max, pauc0, n, ratio, alpha, alternative)
    return _two_group_total(f, solve_n(f, power, lo=6.0), ratio, power)


# ── Longitudinal multilevel: group difference in slopes (P-04) ───────────

def slope_diff_variance(n_time: int, duration: float, var_e: float, var_u1: float,
                        var_v1: float = 0.0, n_per_cluster: int = 1) -> float:
    """Variance of one arm's mean slope per randomised unit, balanced design with
    equally spaced times over [0, duration]: subject slope variance
    σ²_u1 + σ²_e / Σ(t − t̄)²; with clusters of n subjects and cluster random
    slopes, σ²_v1 + (σ²_u1 + σ²_e/Σ(t − t̄)²) / n.  For balanced data the mixed-model
    (GLS) slope equals the mean of per-subject OLS slopes, so this is exact."""
    t = np.linspace(0.0, duration, int(n_time))
    sst = float(np.sum((t - t.mean()) ** 2))
    subj = var_u1 + var_e / sst
    return var_v1 + subj / n_per_cluster if n_per_cluster > 1 or var_v1 > 0 else subj


def slope_diff_power(delta: float, units_per_arm: float, unit_var: float, alpha: float = 0.05,
                     alternative: str = "two-sided") -> float:
    """t test on the difference in mean slopes between two arms of
    `units_per_arm` randomised units (subjects or clusters), df = 2K − 2."""
    k = units_per_arm
    if k < 2 or unit_var <= 0:
        return 0.0
    ncp = abs(delta) / sqrt(2.0 * unit_var / k)
    df = 2.0 * k - 2.0
    if alternative == "two-sided":
        c = t_dist.ppf(1 - alpha / 2, df)
        return float(nct.sf(c, df, ncp) + nct.cdf(-c, df, ncp))
    return float(nct.sf(t_dist.ppf(1 - alpha, df), df, ncp))


def slope_units_for_power(delta, unit_var, alpha, power, alternative="two-sided") -> int | None:
    if delta == 0:
        return None
    raw = solve_n(lambda k: slope_diff_power(delta, k, unit_var, alpha, alternative), power, lo=2.0)
    if raw is None:
        return None
    k = max(int(ceil(raw)) - 1, 2)
    while slope_diff_power(delta, k, unit_var, alpha, alternative) < power:
        k += 1
    return k


# ── Bayesian assurance (P-09; O'Hagan, Stevens & Campbell 2005) ─────────

def assurance_normal(prior_mean: float, prior_sd: float, se: float, alpha: float = 0.05,
                     alternative: str = "two-sided") -> float:
    """Probability of a significant result in the direction of benefit (δ > 0),
    averaged over a normal design prior δ ~ N(μ, τ²), for an estimate
    δ̂ ~ N(δ, se²) tested with a z test (O'Hagan, Stevens & Campbell 2005):

        assurance = Φ((μ − z·se) / √(se² + τ²)),

    with z = z₁₋α/₂ for a two-sided test and z₁₋α for a one-sided one.  A
    significant result in the harmful direction is not counted as success."""
    if se <= 0:
        return 0.0
    z = norm.ppf(1 - alpha / 2) if alternative == "two-sided" else norm.ppf(1 - alpha)
    return float(norm.cdf((prior_mean - z * se) / sqrt(se * se + prior_sd * prior_sd)))


def assurance_limit(prior_mean: float, prior_sd: float) -> float:
    """Assurance as n → ∞: the prior probability of benefit, Φ(μ/τ).  No sample
    size can reach a target above it."""
    if prior_sd <= 0:
        return 1.0 if prior_mean > 0 else 0.0
    return float(norm.cdf(prior_mean / prior_sd))


def assurance_n(prior_mean, prior_sd, se_at_n, alpha, target, alternative="two-sided",
                lo=2.0) -> float | None:
    """Smallest n (continuous) with assurance ≥ target; None when the target is
    at or above the n → ∞ limit."""
    if target >= assurance_limit(prior_mean, prior_sd) - 1e-9:
        return None
    return solve_n(lambda n: assurance_normal(prior_mean, prior_sd, se_at_n(n), alpha, alternative),
                   target, lo=lo, max_n=1e9)


# ── Network meta-analysis (P-07; inverse-variance, consistency) ──────────

def nma_ab_variance(var_trial_ac: float, k_ac: int, var_trial_bc: float, k_bc: int,
                    var_trial_ab: float, k_ab: int, tau2: float = 0.0) -> float:
    """Variance of the network estimate of A vs B from a star network through a
    common comparator C plus optional direct A–B trials, two-arm trials only,
    common heterogeneity τ² (as netmeta with tau.preset): the indirect variance
    V_AC + V_BC combined with the direct V_AB by inverse variance."""
    def pooled(v, k):
        return (v + tau2) / k if k > 0 else float("inf")
    indirect = pooled(var_trial_ac, k_ac) + pooled(var_trial_bc, k_bc)
    direct = pooled(var_trial_ab, k_ab)
    prec = (1.0 / indirect if np.isfinite(indirect) else 0.0) + (1.0 / direct if np.isfinite(direct) else 0.0)
    return 1.0 / prec if prec > 0 else float("inf")

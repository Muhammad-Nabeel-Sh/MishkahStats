"""Reference intervals (CLSI EP28-A3c): the central 95% of a healthy population.

* **Nonparametric** (CLSI's preferred method, n >= 120): the 2.5th and 97.5th
  percentiles by rank, r = p (n + 1), interpolating between neighbouring order
  statistics, with each limit's 90% confidence interval from the binomial
  distribution of order statistics (the ranks of CLSI's table).
* **Parametric**: mean +/- z SD, on the original scale or after a Box-Cox
  transformation (lambda by maximum likelihood), with each limit's 90% CI from
  the normal theory variance of a percentile, s^2 (1/n + z^2 / (2 (n - 1))).
* **Outliers**: Dixon's D/R rule with Reed's 1/3 criterion (CLSI) on each tail,
  or Tukey's fences; flagged values are reported, and left out if asked.
* **Partitioning** by a grouping variable (Harris & Boyd 1990): separate
  intervals when z > 3 sqrt(n / 120) (n the mean subgroup size) or the larger SD
  is more than 1.5 times the smaller.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

from results import error_result, figure, info, result, step, table, warning


def percentile_rank(sorted_x: np.ndarray, p: float) -> float:
    """CLSI's rank-based percentile: rank p (n + 1), linear between order statistics."""
    n = len(sorted_x)
    r = p * (n + 1)
    if r <= 1:
        return float(sorted_x[0])
    if r >= n:
        return float(sorted_x[-1])
    lo = int(math.floor(r))
    return float(sorted_x[lo - 1] + (r - lo) * (sorted_x[lo] - sorted_x[lo - 1]))


def order_ci_ranks(n: int, p: float, conf: float = 0.90) -> tuple[int, int] | None:
    """Ranks (1-based) j < k with P(X_(j) <= q_p <= X_(k)) >= conf: the narrowest, then the most central.

    P(X_(j) <= q_p <= X_(k)) = F(k - 1) - F(j - 1), F the Binomial(n, p) CDF.
    """
    cdf = stats.binom.cdf(np.arange(n + 1), n, p)  # cdf[i] = P(B <= i)
    centre = p * (n + 1)
    best = None
    for j in range(1, n):
        base = cdf[j - 1] if j >= 1 else 0.0
        # smallest k with cdf[k - 1] >= base + conf
        idx = int(np.searchsorted(cdf, base + conf - 1e-15, side="left"))
        k = idx + 1
        if k > n:
            break
        key = (k - j, abs((j + k) / 2 - centre))
        if best is None or key < best[:2]:
            best = (*key, j, k)
    return None if best is None else (best[2], best[3])


def dixon_reed(x: np.ndarray) -> list[int]:
    """Indices flagged by Dixon's D/R > 1/3 on either tail, applied repeatedly (CLSI EP28)."""
    order = list(np.argsort(x))
    flagged = []
    while len(order) >= 3:
        vals = x[order]
        r = vals[-1] - vals[0]
        if r <= 0:
            break
        if (vals[1] - vals[0]) / r > 1 / 3:
            flagged.append(order.pop(0))
        elif (vals[-1] - vals[-2]) / r > 1 / 3:
            flagged.append(order.pop())
        else:
            break
    return flagged


def tukey_fences(x: np.ndarray) -> list[int]:
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    return list(np.flatnonzero((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)))


def _intervals(x: np.ndarray, method: str, coverage: float) -> dict[str, Any]:
    n = len(x)
    pl, pu = (1 - coverage) / 2, 1 - (1 - coverage) / 2
    xs = np.sort(x)
    out: dict[str, Any] = {"n": n}
    if method == "nonparametric":
        out["lower"], out["upper"] = percentile_rank(xs, pl), percentile_rank(xs, pu)
        rl, ru = order_ci_ranks(n, pl), order_ci_ranks(n, pu)
        out["lower_ci"] = (float(xs[rl[0] - 1]), float(xs[rl[1] - 1])) if rl else (None, None)
        out["upper_ci"] = (float(xs[ru[0] - 1]), float(xs[ru[1] - 1])) if ru else (None, None)
        out["ranks"] = (rl, ru)
        return out
    lam = None
    y = x
    if method == "boxcox":
        if np.any(x <= 0):
            raise ValueError("the Box-Cox method needs positive values")
        y, lam = stats.boxcox(x)
    m, s = float(np.mean(y)), float(np.std(y, ddof=1))
    z = stats.norm.ppf(pu)
    se = s * math.sqrt(1 / n + z ** 2 / (2 * (n - 1)))
    zc = stats.norm.ppf(0.95)  # 90% CI
    back = (lambda v: v) if lam is None else (lambda v: _inv_boxcox(v, lam))
    lo, hi = m - z * s, m + z * s
    out.update(lower=back(lo), upper=back(hi), lower_ci=(back(lo - zc * se), back(lo + zc * se)),
               upper_ci=(back(hi - zc * se), back(hi + zc * se)), mean=m, sd=s, lam=lam)
    return out


def _inv_boxcox(v: float, lam: float) -> float:
    return math.exp(v) if abs(lam) < 1e-12 else (lam * v + 1) ** (1 / lam)


def harris_boyd(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    n1, n2 = len(a), len(b)
    s1, s2 = np.std(a, ddof=1), np.std(b, ddof=1)
    z = abs(a.mean() - b.mean()) / math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
    zstar = 3 * math.sqrt(((n1 + n2) / 2) / 120)
    ratio = max(s1, s2) / min(s1, s2)
    return {"z": z, "z_crit": zstar, "sd_ratio": ratio, "partition": bool(z > zstar or ratio > 1.5)}


def reference_intervals(df, dataset_id, value=None, group=None, method="nonparametric", coverage=0.95,
                        outliers="dixon", exclude_outliers=False, **_) -> dict:
    if not value or value not in df.columns:
        return error_result("reference_intervals", "Choose the measurements from the reference sample.")
    x_all = pd.to_numeric(df[value], errors="coerce")
    keep = x_all.notna()
    coverage = float(coverage)
    if not 0.5 < coverage < 1:
        return error_result("reference_intervals", "Coverage must be between 0.5 and 1 (usually 0.95).")
    subsets = [("All", keep)]
    if group:
        subsets += [(f"{group} = {g}", keep & (df[group] == g)) for g in sorted(df[group].dropna().unique(), key=str)]
    blocks: list[dict] = []
    rows, out_rows, notes = [], [], []
    fig = go.Figure()
    for label, mask in subsets:
        x = x_all[mask].to_numpy(dtype=float)
        if len(x) < 20:
            notes.append(f"{label}: only {len(x)} values; at least 120 are recommended (CLSI EP28).")
            continue
        flagged = (dixon_reed(x) if outliers == "dixon" else tukey_fences(x) if outliers == "tukey" else [])
        for i in flagged:
            out_rows.append([label, float(x[i])])
        use = np.delete(x, flagged) if (exclude_outliers and flagged) else x
        try:
            ri = _intervals(use, method, coverage)
        except ValueError as exc:
            return error_result("reference_intervals", str(exc))
        if method == "nonparametric" and len(use) < 120:
            notes.append(f"{label}: n = {len(use)}; the nonparametric limits need 120 values for their 90% CIs "
                         "(CLSI EP28)." + ("" if ri["lower_ci"][0] is not None else " The CIs could not be formed."))
        rows.append([label, ri["n"], ri["lower"], ri["lower_ci"], ri["upper"], ri["upper_ci"]])
        fig.add_trace(go.Histogram(x=use, name=label, opacity=0.6))
    method_text = {"nonparametric": "Nonparametric (rank-based percentiles, CLSI)",
                   "parametric": "Parametric (normal)", "boxcox": "Parametric after a Box–Cox transformation"}[method]
    blocks.append(table(
        f"Reference Interval ({100 * coverage:g}%)",
        [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
         {"name": "Lower limit", "type": "float", "format": ".5g"}, {"name": "90% CI (lower)", "type": "str"},
         {"name": "Upper limit", "type": "float", "format": ".5g"}, {"name": "90% CI (upper)", "type": "str"}],
        [[r[0], r[1], r[2], _ci_text(r[3]), r[4], _ci_text(r[5])] for r in rows],
        footnote=f"{method_text}. 90% confidence intervals for each limit, as CLSI EP28-A3c recommends."
        + (" Outliers were left out." if exclude_outliers else " Outliers are listed below but kept.")))
    if out_rows:
        blocks.append(table("Possible Outliers", [{"name": "Group", "type": "str"},
                                                  {"name": "Value", "type": "float", "format": ".5g"}], out_rows,
                            footnote=("Dixon's rule: a gap to the next value larger than a third of the range (Reed et "
                                      "al. 1971)." if outliers == "dixon" else "Tukey's fences: beyond 1.5 IQR.")))
    if group:
        groups = sorted(df[group].dropna().unique(), key=str)
        if len(groups) == 2:
            a = x_all[keep & (df[group] == groups[0])].to_numpy(dtype=float)
            b = x_all[keep & (df[group] == groups[1])].to_numpy(dtype=float)
            hb = harris_boyd(a, b)
            blocks.append(table(
                "Partitioning (Harris–Boyd)",
                [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "float", "format": ".3f"}],
                [["z", hb["z"]], ["Critical z = 3·√(n̄/120)", hb["z_crit"]], ["SD ratio (larger / smaller)", hb["sd_ratio"]]],
                footnote=("Separate intervals are justified" if hb["partition"] else "One interval for both groups is "
                          "adequate") + ": z above its critical value, or an SD ratio above 1.5, calls for partitioning."))
        elif len(groups) > 2:
            notes.append("Harris–Boyd partitioning compares two groups; with more, compare them pairwise.")
    if notes:
        blocks.append(warning(" ".join(notes)))
    fig.update_layout(template="plotly_dark", barmode="overlay", height=380, title="Reference sample",
                      xaxis_title=str(value), yaxis_title="Count")
    blocks.append(figure("Reference sample", fig))
    blocks.append(info("A reference interval needs a sample of healthy, representative individuals (CLSI EP28-A3c); "
                       "at least 120 per partition for the nonparametric method."))
    steps = [step(1, "Nonparametric limits by rank", r"r = p\,(n + 1), \quad p = 0.025, 0.975"),
             step(2, "90% CI of a limit from the binomial", r"P(X_{(j)} \le q_p \le X_{(k)}) = \sum_{i=j}^{k-1}"
                  r"inom{n}{i} p^i (1-p)^{n-i} \ge 0.90"),
             step(3, "Parametric limits", r"ar x \pm z_{0.975}\, s, \quad SE = s\sqrt{1/n + z^2/(2(n-1))}"),
             step(4, "Partitioning (Harris–Boyd)", r"z = rac{|ar x_1 - ar x_2|}{\sqrt{s_1^2/n_1 + s_2^2/n_2}} "
                  r"> 3\sqrt{ar n / 120}")]
    return result("reference_intervals", "Reference Intervals (CLSI EP28-A3c)", blocks, dataset_id=dataset_id,
                  steps=steps)


def _ci_text(ci: tuple) -> str:
    lo, hi = ci
    if lo is None or hi is None:
        return "—"
    return f"[{lo:.5g}, {hi:.5g}]"

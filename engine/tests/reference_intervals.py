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


def biweight(x: np.ndarray, c_loc: float = 6.0, c_scale: float = 9.0, tol: float = 1e-10) -> tuple[float, float]:
    """Tukey's biweight location (iterated from the median, tuning c_loc MADs) and
    biweight midvariance scale (c_scale MADs) (Mosteller & Tukey 1977)."""
    t = float(np.median(x))
    mad = float(np.median(np.abs(x - t)))
    if mad == 0:
        return t, float(np.std(x, ddof=1))
    for _ in range(100):
        u = (x - t) / (c_loc * mad)
        w = np.where(np.abs(u) < 1, (1 - u ** 2) ** 2, 0.0)
        t_new = float(np.sum(w * x) / np.sum(w))
        if abs(t_new - t) < tol * max(1.0, abs(t)):
            t = t_new
            break
        t = t_new
    u = (x - np.median(x)) / (c_scale * mad)
    inside = np.abs(u) < 1
    num = len(x) * np.sum(((x - np.median(x)) ** 2 * (1 - u ** 2) ** 4)[inside])
    den = np.sum(((1 - u ** 2) * (1 - 5 * u ** 2))[inside]) ** 2
    return t, float(math.sqrt(num / den))


def _robust_limits(x: np.ndarray, coverage: float) -> tuple[float, float]:
    t, s_ = biweight(x)
    q = stats.t.ppf(1 - (1 - coverage) / 2, len(x) - 1)
    half = q * s_ * math.sqrt(1 + 1 / len(x))
    return t - half, t + half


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
    if method == "robust":
        lo, hi = _robust_limits(x, coverage)
        rng = np.random.default_rng(20261124)
        boot = np.array([_robust_limits(rng.choice(x, n), coverage) for _ in range(500)])
        out.update(lower=lo, upper=hi,
                   lower_ci=tuple(float(v) for v in np.percentile(boot[:, 0], [5, 95])),
                   upper_ci=tuple(float(v) for v in np.percentile(boot[:, 1], [5, 95])))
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


def age_centiles(x: np.ndarray, age: np.ndarray, coverage: float, knots: int = 4) -> dict[str, Any]:
    """Continuous reference centiles by age: quantile regression on a natural cubic spline of age."""
    import patsy
    import statsmodels.api as sm

    basis = patsy.dmatrix(f"cr(age, df={knots})", {"age": age}, return_type="dataframe")
    grid = np.linspace(np.percentile(age, 2), np.percentile(age, 98), 25)
    gbasis = patsy.build_design_matrices([basis.design_info], {"age": grid}, return_type="dataframe")[0]
    lo_p, hi_p = (1 - coverage) / 2, 1 - (1 - coverage) / 2
    out = {"age": grid}
    for name, q in (("lower", lo_p), ("median", 0.5), ("upper", hi_p)):
        fit = sm.QuantReg(x, basis).fit(q=q, max_iter=5000)
        out[name] = np.asarray(gbasis @ fit.params)
    # Centiles must not cross; when sparse data make them, say so.
    out["crossing"] = bool(np.any(out["lower"] > out["median"]) or np.any(out["median"] > out["upper"]))
    return out


def reference_intervals(df, dataset_id, value=None, group=None, age=None, method="nonparametric", coverage=0.95,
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
                   "robust": ("Robust: Tukey biweight location and scale (c = 6 and 9 MADs; after Horn & Pesce), "
                              "limits T ± t·S·√(1 + 1/n), 90% CIs by bootstrap"),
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
    if age:
        a_all = pd.to_numeric(df[age], errors="coerce")
        ok = x_all.notna() & a_all.notna()
        if ok.sum() < 60:
            notes_age = "Age-related intervals need at least 60 cases with an age."
            blocks.append(warning(notes_age))
        else:
            cen = age_centiles(x_all[ok].to_numpy(float), a_all[ok].to_numpy(float), coverage)
            blocks.append(table(
                f"Age-Related Reference Limits ({100 * coverage:g}%)",
                [{"name": str(age), "type": "float", "format": ".3g"},
                 {"name": "Lower", "type": "float", "format": ".5g"}, {"name": "Median", "type": "float", "format": ".5g"},
                 {"name": "Upper", "type": "float", "format": ".5g"}],
                [[float(a_), float(l_), float(m_), float(u_)] for a_, l_, m_, u_ in
                 zip(cen["age"][::3], cen["lower"][::3], cen["median"][::3], cen["upper"][::3])],
                footnote="Quantile regression of each centile on a natural cubic spline of age (4 df), so the limits "
                         "change smoothly with age instead of jumping between age bands."
                         + (" The centiles cross somewhere: collect more data at that age." if cen["crossing"] else "")))
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(x=a_all[ok], y=x_all[ok], mode="markers", name="Reference sample",
                                      marker=dict(size=5, opacity=0.5)))
            for k, dash in (("lower", "dash"), ("median", "solid"), ("upper", "dash")):
                fig2.add_trace(go.Scatter(x=cen["age"], y=cen[k], mode="lines", name=k.capitalize(),
                                          line=dict(dash=dash)))
            fig2.update_layout(template="plotly_dark", height=400, title="Reference limits by age",
                               xaxis_title=str(age), yaxis_title=str(value))
            blocks.append(figure("Reference limits by age", fig2))
    blocks.append(info("A reference interval needs a sample of healthy, representative individuals (CLSI EP28-A3c); "
                       "at least 120 per partition for the nonparametric method."))
    steps = [step(1, "Nonparametric limits by rank", r"r = p\,(n + 1), \quad p = 0.025, 0.975"),
             step(2, "90% CI of a limit from the binomial", r"P(X_{(j)} \le q_p \le X_{(k)}) = \sum_{i=j}^{k-1}"
                  r"\binom{n}{i} p^i (1-p)^{n-i} \ge 0.90"),
             step(3, "Parametric limits", r"\bar x \pm z_{0.975}\, s, \quad SE = s\sqrt{1/n + z^2/(2(n-1))}"),
             step(4, "Partitioning (Harris–Boyd)", r"z = \frac{|\bar x_1 - \bar x_2|}{\sqrt{s_1^2/n_1 + s_2^2/n_2}} "
                  r"> 3\sqrt{\bar n / 120}")]
    return result("reference_intervals", "Reference Intervals (CLSI EP28-A3c)", blocks, dataset_id=dataset_id,
                  steps=steps)


def _ci_text(ci: tuple) -> str:
    lo, hi = ci
    if lo is None or hi is None:
        return "—"
    return f"[{lo:.5g}, {hi:.5g}]"

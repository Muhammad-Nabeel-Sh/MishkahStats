"""Result builders for the normality / homogeneity diagnostics migrated to R.

Each builder receives the raw R payload (``engine/r_scripts/diag_norm.R``) and
reproduces the *original* Python test's block layout (``tests/diagnostics.py``)
so the UI is unchanged — only the numbers now come from R's canonical
implementation.  Registered through ``r_migration`` (which keeps a Python
fallback when R is unavailable).
"""

from __future__ import annotations

from statistics import NormalDist
from typing import Any

import numpy as np
import plotly.graph_objects as go

from results import (
    figure,
    format_p_value,
    info,
    result,
    step,
    success,
    table,
    warning,
)

_NORM = NormalDist()


def _f(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if np.isnan(v):
        return "—"
    if np.isinf(v):
        return "∞" if v > 0 else "−∞"
    return f"{v:.{nd}f}"


def _p6(p: Any) -> str:
    try:
        return f"{float(p):.6f}"
    except (TypeError, ValueError):
        return "—"


def _conclusion(p: Any, alpha: float, yes: str, no: str) -> dict:
    if p is not None and p < alpha:
        return success(yes)
    return info(no)


def _decision(p: Any, alpha: float) -> str:
    if p is not None and p < alpha:
        return rf"p = {float(p):.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."
    return rf"p = {float(p):.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."


# ── figures (mirror tests/diagnostics.py helpers without a scipy dependency) ─

def _hist_with_normal(values, title: str = "Histogram with normal curve") -> go.Figure:
    data = np.asarray([v for v in values if np.isfinite(v)], dtype=float)
    mu, sigma = float(np.mean(data)), float(np.std(data, ddof=1))
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=data, nbinsx=min(30, max(1, len(data) // 5)),
                               marker_color="#4C78A8", opacity=0.7,
                               histnorm="probability density", name="Observed"))
    xr = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
    yv = [_NORM.pdf((t - mu) / sigma) / sigma for t in xr]
    fig.add_trace(go.Scatter(x=list(xr), y=yv, mode="lines",
                             line=dict(color="#E45756", width=2.5), name="Normal fit"))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Value",
                      yaxis_title="Density", title=title)
    return fig


def _qq_plot(values) -> go.Figure:
    data = np.sort(np.asarray([v for v in values if np.isfinite(v)], dtype=float))
    n = len(data)
    theoretical = np.array([_NORM.inv_cdf((i - 0.5) / n) for i in range(1, n + 1)])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=theoretical, y=data, mode="markers",
                             marker=dict(color="#4C78A8", size=5), name="Observed"))
    m = min(theoretical.min(), data.min())
    M = max(theoretical.max(), data.max())
    fig.add_trace(go.Scatter(x=[m, M], y=[m, M], mode="lines",
                             line=dict(color="#E45756", dash="dash"), name="Reference"))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Theoretical quantiles", yaxis_title="Sample quantiles",
                      title="Q-Q Plot")
    return fig


def _group_boxplots(levels, values, dv) -> go.Figure:
    fig = go.Figure()
    for i, (l, g) in enumerate(zip(levels, values)):
        fig.add_trace(go.Box(y=g, name=str(l), boxmean=True))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=str(dv),
                      title="Group boxplots")
    return fig


# ── normality ───────────────────────────────────────────────────────────────

def _assemble_shapiro(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    w, p, n = r.get("w"), r.get("p_value"), r.get("n")
    blocks = [
        table("Shapiro-Wilk Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["W", _f(w, 5)], ["p-value", format_p_value(p)], ["n", str(n)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — data are not normally distributed (p < {alpha}).",
        f"Fail to reject H₀ — no evidence against normality (α = {alpha})."))
    values = list(r.get("values") or [])
    blocks.append(figure("Histogram", _hist_with_normal(values)))
    blocks.append(figure("Q-Q plot", _qq_plot(values)))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data are normally distributed} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, "Order the sample and compute the expected normal scores",
             r"m_i = \Phi^{-1}\left(\frac{i - 0.375}{n + 0.25}\right), \quad i = 1, \dots, \lfloor n/2 \rfloor",
             subresult=f"n = {n} observations."),
        step(3, "Compute the Shapiro-Wilk statistic",
             rf"W = \frac{{(\sum_{{i=1}}^{{n}} a_i x_{{(i)}})^2}}{{\sum_{{i=1}}^{{n}} (x_i - \bar{{x}})^2}} = {_f(w, 5)}"),
        step(4, "Find the p-value", rf"p = {_p6(p)}"),
        step(5, "Decision", _decision(p, alpha)),
    ]
    return result("shapiro_wilk", "Shapiro-Wilk Test", blocks, steps=steps)


def _assemble_ks_normality(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    d, p, n = r.get("d"), r.get("p_value"), r.get("n")
    mu, sigma = r.get("mu"), r.get("sigma")
    blocks = [
        table("Kolmogorov-Smirnov Test (normality)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["D", _f(d, 5)], ["p-value", format_p_value(p)],
               ["n", str(n)], ["μ̂", _f(mu, 4)], ["σ̂", _f(sigma, 4)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — data deviate from normality (p < {alpha}).",
        f"Fail to reject H₀ — no evidence against normality (α = {alpha})."))
    blocks.append(info(
        "Parameters are estimated from the data, so the test is conservative; "
        "prefer Shapiro-Wilk or Anderson-Darling for normality screening."))

    values = np.sort(np.asarray([v for v in (r.get("values") or []) if np.isfinite(v)],
                                dtype=float))
    if len(values):
        ecdf = np.arange(1, len(values) + 1) / len(values)
        theo = np.array([_NORM.cdf((v - mu) / sigma) for v in values])
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(values), y=list(ecdf), mode="lines+markers",
                                 line=dict(shape="hv", color="#4C78A8"),
                                 marker=dict(size=4), name="ECDF"))
        fig.add_trace(go.Scatter(x=list(values), y=list(theo), mode="lines",
                                 line=dict(color="#E45756", dash="dash"), name="Normal CDF"))
        fig.update_layout(template="plotly_dark", height=400,
                          xaxis_title="Value", yaxis_title="Cumulative probability",
                          title="ECDF vs normal CDF")
        blocks.append(figure("ECDF comparison", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data follow a normal distribution} \quad \text{vs} \quad H_1: \text{they do not}"),
        step(2, "Estimate the normal parameters",
             rf"\hat{{\mu}} = {_f(mu, 4)}, \qquad \hat{{\sigma}} = {_f(sigma, 4)}, \qquad n = {n}"),
        step(3, "Compute the empirical and theoretical CDFs",
             r"D = \max_i \left| F_n(x_{(i)}) - \Phi\left(\frac{x_{(i)} - \hat{\mu}}{\hat{\sigma}}\right) \right|",
             subresult=f"Largest gap D = {_f(d, 5)}."),
        step(4, "Approximate the p-value",
             rf"p = 2\sum_{{i=1}}^{{\infty}} (-1)^{{i-1}} e^{{-2 i^2 n D^2}} = {_p6(p)}",
             subresult="Parameters are estimated from the data, so the test is conservative."),
        step(5, "Decision", _decision(p, alpha)),
    ]
    return result("ks_normality", "Kolmogorov-Smirnov Normality Test", blocks, steps=steps)


def _assemble_anderson(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    a2, n = r.get("a2"), r.get("n")
    sig = list(r.get("significance") or [])
    crit = list(r.get("critical") or [])
    crit_rows = [[f"{float(s)}%", float(c),
                  "Yes" if (a2 is not None and a2 > c) else "No"]
                 for s, c in zip(sig, crit)]
    blocks = [
        table("Anderson-Darling Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["A²", _f(a2, 5)], ["n", str(n)]]),
        table("Critical Values",
              [{"name": "Significance", "type": "str"},
               {"name": "Critical value", "type": "float", "format": ".4f"},
               {"name": "Significant", "type": "str"}],
              crit_rows),
    ]
    first_sig = next((s for s, c in zip(sig, crit)
                      if a2 is not None and a2 > c), None)
    if first_sig is not None:
        blocks.append(warning(
            f"Reject normality at α = {float(first_sig)}% (A² exceeds the critical value)."))
    else:
        blocks.append(success(
            f"A² = {_f(a2, 4)} — no departure from normality detected (α = 1%)."))
    values = list(r.get("values") or [])
    blocks.append(figure("Histogram", _hist_with_normal(values)))
    blocks.append(figure("Q-Q plot", _qq_plot(values)))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data are normally distributed} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, "Compute the Anderson-Darling statistic",
             r"A^2 = -n - \frac{1}{n}\sum_{i=1}^{n}(2i-1)\left[\ln F(y_i) + \ln(1 - F(y_{n+1-i}))\right]",
             subresult=f"A² = {_f(a2, 5)} with n = {n}."),
        step(3, "Compare against the size-adjusted critical values",
             table={"columns": ["Significance", "Critical value", "Significant"],
                    "data": crit_rows}),
        step(4, "Decision",
             (rf"A^2 = {_f(a2, 5)} \text{{ exceeds the critical value at }} \alpha = {float(first_sig)}\% \rightarrow \text{{reject }} H_0."
              if first_sig is not None else
              rf"A^2 = {_f(a2, 5)} \text{{ lies within all critical values }} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("anderson_darling", "Anderson-Darling Normality Test", blocks, steps=steps)


def _assemble_jarque_bera(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    jb, p, n = r.get("jb"), r.get("p_value"), r.get("n")
    skew, kurt = r.get("skew"), r.get("kurt")
    blocks = [
        table("Jarque-Bera Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Skewness", _f(skew, 4)], ["Excess kurtosis", _f(kurt, 4)],
               ["JB", _f(jb, 4)], ["p-value", format_p_value(p)], ["n", str(n)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — skewness/kurtosis depart from normal (p < {alpha}).",
        f"Fail to reject H₀ — skewness and kurtosis match a normal distribution (α = {alpha})."))
    blocks.append(figure("Histogram", _hist_with_normal(r.get("values") or [])))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: g_1 = 0 \text{ and } g_2 = 0 \quad \text{vs} \quad H_1: \text{the distribution is not normal}"),
        step(2, "Compute sample skewness and excess kurtosis",
             r"g_1 = \frac{m_3}{m_2^{3/2}}, \qquad g_2 = \frac{m_4}{m_2^2} - 3",
             subresult=f"Skewness = {_f(skew, 4)}, excess kurtosis = {_f(kurt, 4)}, n = {n}."),
        step(3, "Combine into the Jarque-Bera statistic",
             rf"JB = \frac{{n}}{{6}}\left(g_1^2 + \frac{{g_2^2}}{{4}}\right) = {_f(jb, 4)}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_2 > {_f(jb, 4)}) = {_p6(p)}"),
        step(5, "Decision", _decision(p, alpha)),
    ]
    return result("jarque_bera", "Jarque-Bera Normality Test", blocks, steps=steps)


def _assemble_dagostino(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p, n = r.get("k2"), r.get("p_value"), r.get("n")
    blocks = [
        table("D'Agostino-Pearson Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["K²", _f(stat, 4)], ["p-value", format_p_value(p)], ["n", str(n)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — data are not normal (p < {alpha}).",
        f"Fail to reject H₀ — no evidence against normality (α = {alpha})."))
    blocks.append(figure("Histogram", _hist_with_normal(r.get("values") or [])))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{skewness} = 0 \text{ and kurtosis} = 3 \quad \text{vs} \quad H_1: \text{the distribution is not normal}"),
        step(2, "Standardize skewness and kurtosis",
             r"z_1 = \delta \ln\left(\frac{y}{\alpha} + \sqrt{\left(\frac{y}{\alpha}\right)^2 + 1}\right)",
             subresult="z_2 uses the Anscombe-Glynn transform of the kurtosis."),
        step(3, "Combine into the omnibus statistic",
             rf"K^2 = z_1^2 + z_2^2 = {_f(stat, 4)} \sim \chi^2_2"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_2 > {_f(stat, 4)}) = {_p6(p)}"),
        step(5, "Decision", _decision(p, alpha)),
    ]
    return result("dagostino", "D'Agostino-Pearson Normality Test", blocks, steps=steps)


def _assemble_mardia(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    b1p, p_skew = r.get("b1p"), r.get("p_skew")
    b2p, z_kurt, p_kurt = r.get("b2p"), r.get("z_kurt"), r.get("p_kurt")
    n, p_vars = r.get("n"), r.get("p_vars")
    blocks = [
        table("Mardia's Multivariate Normality Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Skewness (b1,p)", _f(b1p, 4)],
               ["Skewness p-value", format_p_value(p_skew)],
               ["Kurtosis (b2,p)", _f(b2p, 4)],
               ["Kurtosis z", _f(z_kurt, 4)],
               ["Kurtosis p-value", format_p_value(p_kurt)],
               ["n", str(n)], ["Variables", str(p_vars)]]),
    ]
    if (p_skew is not None and p_skew < alpha) or (p_kurt is not None and p_kurt < alpha):
        blocks.append(warning("Evidence against multivariate normality."))
    else:
        blocks.append(success("No departure from multivariate normality detected."))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data follow a multivariate normal distribution} \quad \text{vs} \quad H_1: \text{they do not}"),
        step(2, "Compute the covariance and squared Mahalanobis distances",
             r"g_{ij} = (x_i - \bar{x})^{T} S^{-1} (x_j - \bar{x})",
             subresult=f"n = {n} observations, p = {p_vars} variables."),
        step(3, "Multivariate skewness",
             rf"b_{{1,p}} = \frac{{1}}{{n^2}}\sum_{{i,j}} g_{{ij}}^3 = {_f(b1p, 4)}"),
        step(4, "Multivariate kurtosis",
             rf"b_{{2,p}} = \frac{{1}}{{n}}\sum_i g_{{ii}}^2 = {_f(b2p, 4)}, \qquad z = {_f(z_kurt, 4)}, \quad p = {_p6(p_kurt)}"),
        step(5, "Decision",
             (r"\text{At least one component rejects normality} \rightarrow \text{evidence against multivariate normality.}"
              if ((p_skew is not None and p_skew < alpha) or (p_kurt is not None and p_kurt < alpha)) else
              r"\text{Neither component rejects normality} \rightarrow \text{no departure from multivariate normality.}")),
    ]
    return result("mardia", "Mardia's Test (Multivariate Normality)", blocks, steps=steps)


# ── homogeneity of variance ─────────────────────────────────────────────────

def _assemble_levene(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p = r.get("f"), r.get("p_value")
    levels = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    variances = list(r.get("variances") or [])
    values = list(r.get("values") or [])
    blocks = [
        table("Group Variances",
              [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
               {"name": "Variance", "type": "float", "format": ".4f"}],
              [[str(levels[i]), ns[i], variances[i]] for i in range(len(levels))]),
        table("Levene's Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", _f(stat, 4)], ["p-value", format_p_value(p)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — variances differ across groups (p < {alpha}).",
        f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    if values:
        blocks.append(figure("Boxplots", _group_boxplots(levels, values, r.get("dv"))))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Compute the group variances",
             r"s_i^2 = \frac{\sum_{j=1}^{n_i}(x_{ij} - \bar{x}_i)^2}{n_i - 1}",
             table={"columns": ["Group", "n", "Variance"],
                    "data": [[str(levels[i]), str(ns[i]), f"{variances[i]:.4f}"]
                             for i in range(len(levels))]}),
        step(3, "Compute absolute deviations from group means",
             r"z_{ij} = |x_{ij} - \bar{x}_i|"),
        step(4, "Form the Levene F statistic",
             rf"W = \frac{{N-k}}{{k-1}} \cdot \frac{{\sum_{{i=1}}^{{k}} n_i (\bar{{z}}_i - \bar{{z}})^2}}{{\sum_{{i=1}}^{{k}}\sum_{{j=1}}^{{n_i}} (z_{{ij}} - \bar{{z}}_i)^2}} = {_f(stat, 4)}"),
        step(5, "Degrees of freedom and p-value",
             rf"df_1 = k - 1 = {len(levels) - 1}, \quad df_2 = N - k = {sum(ns) - len(levels)}, \quad p = {_p6(p)}"),
        step(6, "Decision", _decision(p, alpha)),
    ]
    return result("levene_test", "Levene's Test (Homogeneity of Variance)", blocks, steps=steps)


def _assemble_bartlett(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p = r.get("chi2"), r.get("p_value")
    levels = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    variances = list(r.get("variances") or [])
    k = int(r.get("groups") or len(levels))
    pooled = (sum((ns[i] - 1) * variances[i] for i in range(len(levels)))
              / (sum(ns) - len(levels))) if levels else float("nan")
    blocks = [
        table("Bartlett's Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["χ²", _f(stat, 4)], ["p-value", format_p_value(p)],
               ["Groups", str(k)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — variances differ (p < {alpha}).",
        f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    blocks.append(info("Bartlett's test is sensitive to non-normality; prefer Levene's."))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Compute the group variances",
             r"s_i^2 = \frac{\sum_{j=1}^{n_i}(x_{ij} - \bar{x}_i)^2}{n_i - 1}",
             table={"columns": ["Group", "n", "Variance"],
                    "data": [[str(levels[i]), str(ns[i]), f"{variances[i]:.4f}"]
                             for i in range(len(levels))]}),
        step(3, "Compute the pooled variance",
             r"s_p^2 = \frac{\sum_{i=1}^{k}(n_i - 1)s_i^2}{N - k}",
             subresult=rf"s_p^2 = {_f(pooled, 4)}."),
        step(4, "Form the Bartlett statistic",
             rf"T = \frac{{(N-k)\ln s_p^2 - \sum_{{i=1}}^{{k}}(n_i-1)\ln s_i^2}}{{1 + \frac{{1}}{{3(k-1)}}\left(\sum_{{i=1}}^{{k}}\frac{{1}}{{n_i-1}} - \frac{{1}}{{N-k}}\right)}} = {_f(stat, 4)}"),
        step(5, "Degrees of freedom and p-value",
             rf"df = k - 1 = {len(levels) - 1}, \quad p = {_p6(p)}"),
        step(6, "Decision", _decision(p, alpha),
             subresult="Bartlett's test is sensitive to non-normality; prefer Levene's."),
    ]
    return result("bartlett_test", "Bartlett's Test (Homogeneity of Variance)", blocks, steps=steps)


def _assemble_fligner(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p = r.get("chi2"), r.get("p_value")
    levels = list(r.get("levels") or [])
    blocks = [
        table("Fligner-Killeen Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["χ²", _f(stat, 4)], ["p-value", format_p_value(p)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — variances differ (p < {alpha}).",
        f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    blocks.append(info("Rank-based test; robust to non-normal distributions."))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Rank absolute deviations from group medians",
             r"z_{ij} = |x_{ij} - \tilde{x}_i|, \qquad a_{ij} = \Phi^{-1}\left(\frac{0.5 + r_{ij}}{2(N+1)}\right)"),
        step(3, "Form the chi-square statistic",
             rf"X^2 = \frac{{\sum_{{i=1}}^{{k}} n_i (\bar{{a}}_i - \bar{{a}})^2}}{{\frac{{1}}{{N-1}}\sum_{{i,j}}(a_{{ij}} - \bar{{a}})^2}} = {_f(stat, 4)}"),
        step(4, "Degrees of freedom and p-value",
             rf"df = k - 1 = {len(levels) - 1}, \quad p = {_p6(p)}"),
        step(5, "Decision", _decision(p, alpha),
             subresult="Rank-based test; robust to non-normal distributions."),
    ]
    return result("fligner_killeen", "Fligner-Killeen Test (Homogeneity of Variance)",
                  blocks, steps=steps)


def _assemble_brown_forsythe(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p = r.get("f"), r.get("p_value")
    levels = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    values = list(r.get("values") or [])
    blocks = [
        table("Brown-Forsythe Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", _f(stat, 4)], ["p-value", format_p_value(p)]]),
    ]
    blocks.append(_conclusion(
        p, alpha,
        f"Reject H₀ — variances differ (p < {alpha}).",
        f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    blocks.append(info("Levene's test using the median — robust to skew and outliers."))
    if values:
        blocks.append(figure("Boxplots", _group_boxplots(levels, values, r.get("dv"))))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Compute absolute deviations from group medians",
             r"z_{ij} = |x_{ij} - \tilde{x}_i|",
             subresult="Brown-Forsythe is Levene's test centered on medians."),
        step(3, "Form the Brown-Forsythe F statistic",
             rf"W = \frac{{N-k}}{{k-1}} \cdot \frac{{\sum_{{i=1}}^{{k}} n_i (\bar{{z}}_i - \bar{{z}})^2}}{{\sum_{{i=1}}^{{k}}\sum_{{j=1}}^{{n_i}} (z_{{ij}} - \bar{{z}}_i)^2}} = {_f(stat, 4)}"),
        step(4, "Degrees of freedom and p-value",
             rf"df_1 = k - 1 = {len(levels) - 1}, \quad df_2 = N - k = {sum(ns) - len(levels)}, \quad p = {_p6(p)}"),
        step(5, "Decision", _decision(p, alpha),
             subresult="Robust to skew and outliers."),
    ]
    return result("brown_forsythe", "Brown-Forsythe Test (Homogeneity of Variance)",
                  blocks, steps=steps)


def _assemble_cochran(r: dict[str, Any], params: dict[str, Any]) -> dict:
    c_stat = r.get("c_stat")
    max_var = r.get("max_var")
    n_per = r.get("n_per_group")
    levels = list(r.get("levels") or [])
    variances = list(r.get("variances") or [])
    values = list(r.get("values") or [])
    blocks = [
        table("Group Variances",
              [{"name": "Group", "type": "str"},
               {"name": "Variance", "type": "float", "format": ".4f"}],
              [[str(levels[i]), variances[i]] for i in range(len(levels))]),
        table("Cochran's C Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["C", _f(c_stat, 5)], ["Max variance", _f(max_var, 4)],
               ["n per group", str(n_per)]]),
    ]
    blocks.append(info(
        "C is the ratio of the largest group variance to the sum of variances. "
        "A large C (> 1/k) indicates one group dominates the variance structure."))
    if values:
        blocks.append(figure("Boxplots", _group_boxplots(levels, values, r.get("dv"))))
    k = len(levels) if levels else 0
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{one variance is larger than the rest}"),
        step(2, "Compute the group variances",
             r"s_i^2 = \frac{\sum_{j=1}^{n_i}(x_{ij} - \bar{x}_i)^2}{n_i - 1}",
             table={"columns": ["Group", "Variance"],
                    "data": [[str(levels[i]), f"{variances[i]:.4f}"]
                             for i in range(len(levels))]}),
        step(3, "Form the Cochran C statistic",
             rf"C = \frac{{\max_i s_i^2}}{{\sum_{{i=1}}^{{k}} s_i^2}} = \frac{{{_f(max_var, 4)}}}{{{_f(sum(variances), 4)}}} = {_f(c_stat, 5)}"),
        step(4, "Compare with the threshold",
             rf"C = {_f(c_stat, 5)} \quad \text{{vs}} \quad 1/k = {_f(1.0 / k, 4)}" if k else
             rf"C = {_f(c_stat, 5)}"),
        step(5, "Conclusion",
             rf"C = {_f(c_stat, 5)}. \text{{ Values above }} 1/k = {_f(1.0 / k, 4)} \text{{ indicate one group dominates the variance structure.}}"
             if k else rf"C = {_f(c_stat, 5)}."),
    ]
    return result("cochran_c", "Cochran's C Test (Outlier Variance)", blocks, steps=steps)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "shapiro_wilk": {
        "action": "shapiro_wilk",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_shapiro(r, params),
    },
    "ks_normality": {
        "action": "ks_normality",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_ks_normality(r, params),
    },
    "anderson_darling": {
        "action": "anderson_darling",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_anderson(r, params),
    },
    "jarque_bera": {
        "action": "jarque_bera",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_jarque_bera(r, params),
    },
    "dagostino": {
        "action": "dagostino",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_dagostino(r, params),
    },
    "mardia": {
        "action": "mardia",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_mardia(r, params),
    },
    "levene_test": {
        "action": "levene_test",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_levene(r, params),
    },
    "bartlett_test": {
        "action": "bartlett_test",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_bartlett(r, params),
    },
    "fligner_killeen": {
        "action": "fligner_killeen",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_fligner(r, params),
    },
    "brown_forsythe": {
        "action": "brown_forsythe",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_brown_forsythe(r, params),
    },
    "cochran_c": {
        "action": "cochran_c",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_cochran(r, params),
    },
}

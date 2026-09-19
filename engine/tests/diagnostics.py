"""Ported diagnostics (legacy features/diagnostics.py) + new additions.

Pure functions `df, spec -> Result` for assumption checking:
normality, variance homogeneity, residual diagnostics, outliers,
multicollinearity, influence, regression/time-series checks, multivariate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import figure, format_p_value, info, result, step, success, table, warning

_TAILS = {"two": "two-sided", "greater": "greater", "less": "less"}


def _num(df, dv):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = pd.to_numeric(df[dv], errors="coerce").dropna().to_numpy(dtype=float)
    if len(x) < 4:
        raise ValueError("Need at least 4 observations.")
    return x


def _groups(df, dv, group):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    if len(levels) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 levels.")
    return [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels], [str(l) for l in levels]


def _qq_plot(data):
    data = data[np.isfinite(data)]
    n = len(data)
    theoretical = np.sort(sps.norm.ppf((np.arange(1, n + 1) - 0.5) / n))
    sample = np.sort(data)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=theoretical, y=sample, mode="markers",
                             marker=dict(color="#4C78A8", size=5), name="Observed"))
    m = min(theoretical.min(), sample.min())
    M = max(theoretical.max(), sample.max())
    fig.add_trace(go.Scatter(x=[m, M], y=[m, M], mode="lines",
                             line=dict(color="#E45756", dash="dash"), name="Reference"))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Theoretical quantiles", yaxis_title="Sample quantiles",
                      title="Q-Q Plot")
    return fig


def _hist_with_normal(data, title="Histogram with normal curve"):
    data = data[np.isfinite(data)]
    mu, sigma = np.mean(data), np.std(data, ddof=1)
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=data, nbinsx=min(30, len(data) // 5),
                               marker_color="#4C78A8", opacity=0.7,
                               histnorm="probability density", name="Observed"))
    xr = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
    fig.add_trace(go.Scatter(x=xr, y=sps.norm.pdf(xr, mu, sigma), mode="lines",
                             line=dict(color="#E45756", width=2.5), name="Normal fit"))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Value",
                      yaxis_title="Density", title=title)
    return fig


def _resid_plot(fitted, residuals, title="Residuals vs fitted"):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fitted, y=residuals, mode="markers",
                             marker=dict(color="#4C78A8", size=6), name="Residuals"))
    fig.add_hline(y=0, line_dash="dash", line_color="#E45756")
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Fitted values", yaxis_title="Residuals", title=title)
    return fig


def _conclusion(p, alpha, yes, no):
    if p < alpha:
        return success(yes)
    return info(no)


# =========================
# NORMALITY
# =========================

def shapiro_wilk(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    if len(x) < 8:
        raise ValueError("Shapiro-Wilk needs at least 8 observations.")
    if len(x) > 5000:
        raise ValueError("Shapiro-Wilk is limited to 5000 observations; use Anderson-Darling.")
    stat, p = sps.shapiro(x)

    blocks = [
        table("Shapiro-Wilk Test", [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["W", f"{stat:.5f}"], ["p-value", format_p_value(p)], ["n", f"{len(x)}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — data are not normally distributed (p < {alpha}).",
                    f"Fail to reject H₀ — no evidence against normality (α = {alpha})."))
    blocks.append(figure("Histogram", _hist_with_normal(x)))
    blocks.append(figure("Q-Q plot", _qq_plot(x)))
    syntax = f"EXAMINE VARIABLES={dv} /PLOT NPPLOT /STATISTICS NORMALITY."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data are normally distributed} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, "Order the sample and compute the expected normal scores",
             r"m_i = \Phi^{-1}\left(\frac{i - 0.375}{n + 0.25}\right), \quad i = 1, \dots, \lfloor n/2 \rfloor",
             subresult=f"n = {len(x)} observations."),
        step(3, "Compute the Shapiro-Wilk statistic",
             rf"W = \frac{{(\sum_{{i=1}}^{{n}} a_i x_{{(i)}})^2}}{{\sum_{{i=1}}^{{n}} (x_i - \bar{{x}})^2}} = {stat:.5f}"),
        step(4, "Find the p-value", rf"p = {p:.6f}"),
        step(5, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("shapiro_wilk", "Shapiro-Wilk Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def ks_normality(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    mu, sigma = np.mean(x), np.std(x, ddof=1)
    stat, p = sps.kstest(x, lambda v: sps.norm.cdf(v, mu, sigma))
    sorted_x = np.sort(x)
    ecdf = np.arange(1, len(x) + 1) / len(x)
    theo = sps.norm.cdf(sorted_x, mu, sigma)

    blocks = [
        table("Kolmogorov-Smirnov Test (normality)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["D", f"{stat:.5f}"], ["p-value", format_p_value(p)],
               ["n", f"{len(x)}"], ["μ̂", f"{mu:.4f}"], ["σ̂", f"{sigma:.4f}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — data deviate from normality (p < {alpha}).",
                    f"Fail to reject H₀ — no evidence against normality (α = {alpha})."))
    blocks.append(info(
        "Parameters are estimated from the data, so the test is conservative; "
        "prefer Shapiro-Wilk or Anderson-Darling for normality screening."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sorted_x, y=ecdf, mode="lines+markers",
                             line=dict(shape="hv", color="#4C78A8"),
                             marker=dict(size=4), name="ECDF"))
    fig.add_trace(go.Scatter(x=sorted_x, y=theo, mode="lines",
                             line=dict(color="#E45756", dash="dash"), name="Normal CDF"))
    fig.update_layout(template="plotly_dark", height=400,
                      xaxis_title="Value", yaxis_title="Cumulative probability",
                      title="ECDF vs normal CDF")
    blocks.append(figure("ECDF comparison", fig))
    syntax = f"EXAMINE VARIABLES={dv} /PLOT NPPLOT /STATISTICS KS."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data follow a normal distribution} \quad \text{vs} \quad H_1: \text{they do not}"),
        step(2, "Estimate the normal parameters",
             rf"\hat{{\mu}} = {mu:.4f}, \qquad \hat{{\sigma}} = {sigma:.4f}, \qquad n = {len(x)}"),
        step(3, "Compute the empirical and theoretical CDFs",
             r"D = \max_i \left| F_n(x_{(i)}) - \Phi\left(\frac{x_{(i)} - \hat{\mu}}{\hat{\sigma}}\right) \right|",
             subresult=f"Largest gap D = {stat:.5f}."),
        step(4, "Approximate the p-value",
             rf"p = 2\sum_{{i=1}}^{{\infty}} (-1)^{{i-1}} e^{{-2 i^2 n D^2}} = {p:.6f}",
             subresult="Parameters are estimated from the data, so the test is conservative."),
        step(5, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("ks_normality", "Kolmogorov-Smirnov Normality Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def anderson_darling(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    res = sps.anderson(x, dist="norm")
    crit_rows = [[f"{s}%", f"{c:.4f}", "Yes" if res.statistic > c else "No"]
                 for s, c in zip(res.significance_level, res.critical_values)]

    blocks = [
        table("Anderson-Darling Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["A²", f"{res.statistic:.5f}"], ["n", f"{len(x)}"]]),
        table("Critical Values",
              [{"name": "Significance", "type": "str"}, {"name": "Critical value", "type": "float", "format": ".4f"},
               {"name": "Significant", "type": "str"}],
              crit_rows),
    ]
    first_sig = next((s for s, c in zip(res.significance_level, res.critical_values)
                      if res.statistic > c), None)
    if first_sig is not None:
        blocks.append(warning(
            f"Reject normality at α = {first_sig}% (A² exceeds the critical value)."))
    else:
        blocks.append(success(
            f"A² = {res.statistic:.4f} — no departure from normality detected (α = 1%)."))
    blocks.append(figure("Histogram", _hist_with_normal(x)))
    blocks.append(figure("Q-Q plot", _qq_plot(x)))
    syntax = f"EXAMINE VARIABLES={dv} /PLOT NPPLOT /STATISTICS AD."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data are normally distributed} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, "Compute the Anderson-Darling statistic",
             r"A^2 = -n - \frac{1}{n}\sum_{i=1}^{n}(2i-1)\left[\ln F(y_i) + \ln(1 - F(y_{n+1-i}))\right]",
             subresult=f"A^2 = {res.statistic:.5f} with n = {len(x)}."),
        step(3, "Compare against the size-adjusted critical values",
             table={"columns": ["Significance", "Critical value", "Significant"],
                    "data": [[f"{s}%", f"{c:.4f}", "Yes" if res.statistic > c else "No"]
                             for s, c in zip(res.significance_level, res.critical_values)]}),
        step(4, "Decision",
             (rf"A^2 = {res.statistic:.5f} \text{{ exceeds the critical value at }} \alpha = {first_sig}\% \rightarrow \text{{reject }} H_0."
              if first_sig is not None else
              rf"A^2 = {res.statistic:.5f} \text{{ lies within all critical values }} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("anderson_darling", "Anderson-Darling Normality Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def jarque_bera(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    jb, p = sps.jarque_bera(x)
    skew = float(sps.skew(x))
    kurt = float(sps.kurtosis(x, fisher=True))

    blocks = [
        table("Jarque-Bera Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Skewness", f"{skew:.4f}"], ["Excess kurtosis", f"{kurt:.4f}"],
               ["JB", f"{jb:.4f}"], ["p-value", format_p_value(p)], ["n", f"{len(x)}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — skewness/kurtosis depart from normal (p < {alpha}).",
                    f"Fail to reject H₀ — skewness and kurtosis match a normal distribution (α = {alpha})."))
    blocks.append(figure("Histogram", _hist_with_normal(x)))
    syntax = f"EXAMINE VARIABLES={dv} /STATISTICS JB."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: g_1 = 0 \text{ and } g_2 = 0 \quad \text{vs} \quad H_1: \text{the distribution is not normal}"),
        step(2, "Compute sample skewness and excess kurtosis",
             r"g_1 = \frac{m_3}{m_2^{3/2}}, \qquad g_2 = \frac{m_4}{m_2^2} - 3",
             subresult=f"Skewness = {skew:.4f}, excess kurtosis = {kurt:.4f}, n = {len(x)}."),
        step(3, "Combine into the Jarque-Bera statistic",
             rf"JB = \frac{{n}}{{6}}\left(g_1^2 + \frac{{g_2^2}}{{4}}\right) = {jb:.4f}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_2 > {jb:.4f}) = {p:.6f}"),
        step(5, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("jarque_bera", "Jarque-Bera Normality Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def dagostino(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    stat, p = sps.normaltest(x)
    blocks = [
        table("D'Agostino-Pearson Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["K²", f"{stat:.4f}"], ["p-value", format_p_value(p)], ["n", f"{len(x)}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — data are not normal (p < {alpha}).",
                    f"Fail to reject H₀ — no evidence against normality (α = {alpha})."))
    blocks.append(figure("Histogram", _hist_with_normal(x)))
    syntax = f"EXAMINE VARIABLES={dv} /STATISTICS DAGOSTINO."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{skewness} = 0 \text{ and kurtosis} = 3 \quad \text{vs} \quad H_1: \text{the distribution is not normal}"),
        step(2, "Standardize skewness and kurtosis",
             r"z_1 = \delta \ln\left(\frac{y}{\alpha} + \sqrt{\left(\frac{y}{\alpha}\right)^2 + 1}\right)",
             subresult="z_2 uses the Anscombe-Glynn transform of the kurtosis."),
        step(3, "Combine into the omnibus statistic",
             rf"K^2 = z_1^2 + z_2^2 = {stat:.4f} \sim \chi^2_2"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_2 > {stat:.4f}) = {p:.6f}"),
        step(5, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("dagostino", "D'Agostino-Pearson Normality Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# HOMOGENEITY OF VARIANCE
# =========================

def levene_test(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    groups, labels = _groups(df, dv, group)
    stat, p = sps.levene(*groups, center="mean")
    blocks = [
        table("Group Variances",
              [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
               {"name": "Variance", "type": "float", "format": ".4f"}],
              [[labels[i], len(g), np.var(g, ddof=1)] for i, g in enumerate(groups)]),
        table("Levene's Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", f"{stat:.4f}"], ["p-value", format_p_value(p)]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — variances differ across groups (p < {alpha}).",
                    f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    fig = go.Figure()
    for i, (g, l) in enumerate(zip(groups, labels)):
        fig.add_trace(go.Box(y=g, name=l, boxmean=True))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title="Group boxplots")
    blocks.append(figure("Boxplots", fig))
    syntax = f"EXAMINE VARIABLES={dv} BY {group} /STATISTICS LEVENE."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Compute the group variances",
             r"s_i^2 = \frac{\sum_{j=1}^{n_i}(x_{ij} - \bar{x}_i)^2}{n_i - 1}",
             table={"columns": ["Group", "n", "Variance"],
                    "data": [[labels[i], str(len(g)), f"{np.var(g, ddof=1):.4f}"]
                             for i, g in enumerate(groups)]}),
        step(3, "Compute absolute deviations from group means",
             r"z_{ij} = |x_{ij} - \bar{x}_i|"),
        step(4, "Form the Levene F statistic",
             rf"W = \frac{{N-k}}{{k-1}} \cdot \frac{{\sum_{{i=1}}^{{k}} n_i (\bar{{z}}_i - \bar{{z}})^2}}{{\sum_{{i=1}}^{{k}}\sum_{{j=1}}^{{n_i}} (z_{{ij}} - \bar{{z}}_i)^2}} = {stat:.4f}"),
        step(5, "Degrees of freedom and p-value",
             rf"df_1 = k - 1 = {len(groups) - 1}, \quad df_2 = N - k = {sum(len(g) for g in groups) - len(groups)}, \quad p = {p:.6f}"),
        step(6, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("levene_test", "Levene's Test (Homogeneity of Variance)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def bartlett_test(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    groups, labels = _groups(df, dv, group)
    stat, p = sps.bartlett(*groups)
    blocks = [
        table("Bartlett's Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["χ²", f"{stat:.4f}"], ["p-value", format_p_value(p)],
               ["Groups", f"{len(groups)}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — variances differ (p < {alpha}).",
                    f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    blocks.append(info("Bartlett's test is sensitive to non-normality; prefer Levene's."))
    syntax = f"EXAMINE VARIABLES={dv} BY {group} /STATISTICS BARTLETT."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Compute the group variances",
             r"s_i^2 = \frac{\sum_{j=1}^{n_i}(x_{ij} - \bar{x}_i)^2}{n_i - 1}",
             table={"columns": ["Group", "n", "Variance"],
                    "data": [[labels[i], str(len(g)), f"{np.var(g, ddof=1):.4f}"]
                             for i, g in enumerate(groups)]}),
        step(3, "Compute the pooled variance",
             r"s_p^2 = \frac{\sum_{i=1}^{k}(n_i - 1)s_i^2}{N - k}",
             subresult=rf"s_p^2 = {sum((len(g) - 1) * np.var(g, ddof=1) for g in groups) / (sum(len(g) for g in groups) - len(groups)):.4f}."),
        step(4, "Form the Bartlett statistic",
             rf"T = \frac{{(N-k)\ln s_p^2 - \sum_{{i=1}}^{{k}}(n_i-1)\ln s_i^2}}{{1 + \frac{{1}}{{3(k-1)}}\left(\sum_{{i=1}}^{{k}}\frac{{1}}{{n_i-1}} - \frac{{1}}{{N-k}}\right)}} = {stat:.4f}"),
        step(5, "Degrees of freedom and p-value",
             rf"df = k - 1 = {len(groups) - 1}, \quad p = {p:.6f}"),
        step(6, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."),
             subresult="Bartlett's test is sensitive to non-normality; prefer Levene's."),
    ]
    return result("bartlett_test", "Bartlett's Test (Homogeneity of Variance)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def fligner_killeen(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    groups, labels = _groups(df, dv, group)
    stat, p = sps.fligner(*groups)
    blocks = [
        table("Fligner-Killeen Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["χ²", f"{stat:.4f}"], ["p-value", format_p_value(p)]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — variances differ (p < {alpha}).",
                    f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    blocks.append(info("Rank-based test; robust to non-normal distributions."))
    syntax = f"EXAMINE VARIABLES={dv} BY {group} /STATISTICS FLIGNER."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Rank absolute deviations from group medians",
             r"z_{ij} = |x_{ij} - \tilde{x}_i|, \qquad a_{ij} = \Phi^{-1}\left(\frac{0.5 + r_{ij}}{2(N+1)}\right)"),
        step(3, "Form the chi-square statistic",
             rf"X^2 = \frac{{\sum_{{i=1}}^{{k}} n_i (\bar{{a}}_i - \bar{{a}})^2}}{{\frac{{1}}{{N-1}}\sum_{{i,j}}(a_{{ij}} - \bar{{a}})^2}} = {stat:.4f}"),
        step(4, "Degrees of freedom and p-value",
             rf"df = k - 1 = {len(groups) - 1}, \quad p = {p:.6f}"),
        step(5, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."),
             subresult="Rank-based test; robust to non-normal distributions."),
    ]
    return result("fligner_killeen", "Fligner-Killeen Test (Homogeneity of Variance)",
                  blocks, dataset_id=dataset_id, syntax=syntax, steps=steps)


def brown_forsythe(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    groups, labels = _groups(df, dv, group)
    stat, p = sps.levene(*groups, center="median")
    blocks = [
        table("Brown-Forsythe Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", f"{stat:.4f}"], ["p-value", format_p_value(p)]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — variances differ (p < {alpha}).",
                    f"Fail to reject H₀ — variances are homogeneous (α = {alpha})."))
    blocks.append(info("Levene's test using the median — robust to skew and outliers."))
    syntax = f"EXAMINE VARIABLES={dv} BY {group} /STATISTICS BF."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{not all variances are equal}"),
        step(2, "Compute absolute deviations from group medians",
             r"z_{ij} = |x_{ij} - \tilde{x}_i|",
             subresult="Brown-Forsythe is Levene's test centered on medians."),
        step(3, "Form the Brown-Forsythe F statistic",
             rf"W = \frac{{N-k}}{{k-1}} \cdot \frac{{\sum_{{i=1}}^{{k}} n_i (\bar{{z}}_i - \bar{{z}})^2}}{{\sum_{{i=1}}^{{k}}\sum_{{j=1}}^{{n_i}} (z_{{ij}} - \bar{{z}}_i)^2}} = {stat:.4f}"),
        step(4, "Degrees of freedom and p-value",
             rf"df_1 = k - 1 = {len(groups) - 1}, \quad df_2 = N - k = {sum(len(g) for g in groups) - len(groups)}, \quad p = {p:.6f}"),
        step(5, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."),
             subresult="Robust to skew and outliers."),
    ]
    return result("brown_forsythe", "Brown-Forsythe Test (Homogeneity of Variance)",
                  blocks, dataset_id=dataset_id, syntax=syntax, steps=steps)


def cochran_c(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    groups, labels = _groups(df, dv, group)
    if len(set(len(g) for g in groups)) != 1:
        raise ValueError("Cochran's C requires equal group sizes.")
    variances = [np.var(g, ddof=1) for g in groups]
    c_stat = max(variances) / sum(variances)
    blocks = [
        table("Group Variances",
              [{"name": "Group", "type": "str"}, {"name": "Variance", "type": "float", "format": ".4f"}],
              [[labels[i], v] for i, v in enumerate(variances)]),
        table("Cochran's C Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["C", f"{c_stat:.5f}"], ["Max variance", f"{max(variances):.4f}"],
               ["n per group", f"{len(groups[0])}"]]),
    ]
    blocks.append(info(
        "C is the ratio of the largest group variance to the sum of variances. "
        "A large C (> 1/k) indicates one group dominates the variance structure."))
    fig = go.Figure()
    for i, (g, l) in enumerate(zip(groups, labels)):
        fig.add_trace(go.Box(y=g, name=l, boxmean=True))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title="Group boxplots")
    blocks.append(figure("Boxplots", fig))
    syntax = f"EXAMINE VARIABLES={dv} BY {group} /STATISTICS COCHRAN."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 = \dots = \sigma_k^2 \quad \text{vs} \quad H_1: \text{one variance is larger than the rest}"),
        step(2, "Compute the group variances",
             r"s_i^2 = \frac{\sum_{j=1}^{n_i}(x_{ij} - \bar{x}_i)^2}{n_i - 1}",
             table={"columns": ["Group", "Variance"],
                    "data": [[labels[i], f"{v:.4f}"] for i, v in enumerate(variances)]}),
        step(3, "Form the Cochran C statistic",
             rf"C = \frac{{\max_i s_i^2}}{{\sum_{{i=1}}^{{k}} s_i^2}} = \frac{{{max(variances):.4f}}}{{{sum(variances):.4f}}} = {c_stat:.5f}"),
        step(4, "Compare with the threshold",
             rf"C = {c_stat:.5f} \quad \text{{vs}} \quad 1/k = {1.0 / len(groups):.4f}"),
        step(5, "Conclusion",
             rf"C = {c_stat:.5f}. \text{{ Values above }} 1/k = {1.0 / len(groups):.4f} \text{{ indicate one group dominates the variance structure.}}"),
    ]
    return result("cochran_c", "Cochran's C Test (Outlier Variance)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# REGRESSION DIAGNOSTICS
# =========================

def _ols(df, dv, predictors):
    import statsmodels.api as sm

    cols = [dv, *predictors]
    sub = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(predictors) + 5:
        raise ValueError("Need at least (predictors + 5) complete observations.")
    y = sub[dv].to_numpy(dtype=float)
    X = sm.add_constant(sub[predictors].to_numpy(dtype=float))
    return sm.OLS(y, X).fit(), sub


def rainbow_test(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    model, sub = _ols(df, dv, [predictor])
    x = sub[predictor].to_numpy(dtype=float)
    y = sub[dv].to_numpy(dtype=float)
    n = len(sub)
    x_order = np.argsort(x)
    n_center = max(n // 3, model.df_model + 2)
    center_idx = x_order[n_center:-n_center] if n_center * 2 < n else x_order
    X_c = model.model.exog[center_idx]
    y_c = y[center_idx]
    import statsmodels.api as sm

    model_center = sm.OLS(y_c, X_c).fit()
    rss_full, rss_center = model.ssr, model_center.ssr
    df1 = n - len(center_idx)
    df2 = len(center_idx) - 2 * X_c.shape[1]
    if df2 > 0 and rss_center > 0:
        f_stat = ((rss_full - rss_center) / df1) / (rss_center / df2)
        p = 1 - sps.f.cdf(f_stat, df1, df2)
    else:
        f_stat, p = np.nan, np.nan

    blocks = [
        table("Rainbow Test (linearity)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", f"{f_stat:.4f}" if np.isfinite(f_stat) else "N/A"],
               ["p-value", format_p_value(p) if np.isfinite(p) else "N/A"],
               ["RSS full", f"{rss_full:.2f}"], ["RSS center", f"{rss_center:.2f}"]]),
    ]
    if np.isfinite(p):
        blocks.append(
            _conclusion(p, alpha,
                        f"Reject H₀ — relationship may be non-linear (p < {alpha}).",
                        f"Fail to reject H₀ — linear model is adequate (α = {alpha})."))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observed",
                             marker=dict(color="#4C78A8", size=5, opacity=0.7)))
    x_sorted = np.sort(x)
    fig.add_trace(go.Scatter(x=x_sorted, y=model.predict(sm.add_constant(x_sorted)),
                             mode="lines", name="Linear fit",
                             line=dict(color="#E45756", width=3)))
    fig.add_trace(go.Scatter(x=x[center_idx], y=y[center_idx], mode="markers",
                             name="Central observations",
                             marker=dict(color="#F58518", size=8, symbol="circle-open")))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title=predictor,
                      yaxis_title=dv, title="Rainbow test — linear fit")
    blocks.append(figure("Rainbow plot", fig))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={predictor} /DIAG=RAINBOW."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the relationship is linear} \quad \text{vs} \quad H_1: \text{the relationship is non-linear}"),
        step(2, "Fit the model on the full sample",
             r"RSS_{full} = \sum_{i=1}^{n} (y_i - \hat{y}_i)^2",
             subresult=f"RSS_full = {rss_full:.2f} over n = {n} observations."),
        step(3, "Fit the model on the central observations only",
             r"\text{Sort by } x \text{ and drop } n_c = \max(n/3, k+1) \text{ from each end}",
             subresult=f"Central subset: {len(center_idx)} observations, RSS_center = {rss_center:.2f}."),
        step(4, "Compare the two fits with an F test",
             rf"F = \frac{{(RSS_{{full}} - RSS_{{center}})/df_1}}{{RSS_{{center}}/df_2}} = {f_stat:.4f}",
             subresult=(f"df1 = {df1}, df2 = {df2}." if np.isfinite(f_stat)
                        else "Not enough central observations to compute the F statistic.")),
        step(5, "Find the p-value",
             (rf"p = P(F_{{{df1}, {df2}}} > {f_stat:.4f}) = {p:.6f}" if np.isfinite(p)
              else r"p = \text{N/A}")),
        step(6, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if (np.isfinite(p) and p < alpha)
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0." if np.isfinite(p)
              else r"\text{Insufficient central observations to reach a conclusion.}")),
    ]
    return result("rainbow_test", "Rainbow Test (Linearity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def durbin_watson(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    from statsmodels.stats.stattools import durbin_watson as dw_fn

    model, sub = _ols(df, dv, [predictor])
    resid = model.resid
    dw = dw_fn(resid)
    autocorr = "Positive" if dw < 1.5 else "Negative" if dw > 2.5 else "No significant"
    blocks = [
        table("Durbin-Watson Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["d", f"{dw:.4f}"], ["Interpretation", autocorr],
               ["n", f"{len(resid)}"], ["Predictors", f"{model.df_model}"]]),
    ]
    if dw < 1.5:
        blocks.append(warning(f"d = {dw:.3f} suggests positive autocorrelation."))
    elif dw > 2.5:
        blocks.append(warning(f"d = {dw:.3f} suggests negative autocorrelation."))
    else:
        blocks.append(success(f"d = {dw:.3f} — residuals appear independent."))
    blocks.append(figure("Residuals over order",
                         go.Figure(go.Scatter(x=np.arange(len(resid)), y=resid,
                                              mode="lines+markers",
                                              marker=dict(color="#E45756", size=4),
                                              line=dict(color="#E45756")))
                         .update_layout(template="plotly_dark", height=380,
                                        xaxis_title="Order", yaxis_title="Residual")))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={predictor} /DIAG=DW."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the residuals are uncorrelated} \quad \text{vs} \quad H_1: \text{they are autocorrelated}"),
        step(2, "Fit the linear model and extract the residuals",
             r"e_t = y_t - \hat{y}_t, \qquad \hat{y} = \hat{\beta}_0 + \hat{\beta}_1 x",
             subresult=f"n = {len(resid)} residuals."),
        step(3, "Compute the Durbin-Watson statistic",
             rf"d = \frac{{\sum_{{t=2}}^{{n}} (e_t - e_{{t-1}})^2}}{{\sum_{{t=1}}^{{n}} e_t^2}} = {dw:.4f}"),
        step(4, "Interpret the statistic",
             rf"d = {dw:.4f} \rightarrow \text{{{autocorr.lower()} autocorrelation}} \quad (d \approx 2 \text{{ means no autocorrelation}})",
             subresult="d < 1.5 suggests positive autocorrelation; d > 2.5 suggests negative autocorrelation."),
    ]
    return result("durbin_watson", "Durbin-Watson Test (Autocorrelation)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def breusch_pagan(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    from statsmodels.stats.diagnostic import het_breuschpagan

    model, sub = _ols(df, dv, predictors)
    lm, lm_p, fv, fv_p = het_breuschpagan(model.resid, model.model.exog)
    blocks = [
        table("Breusch-Pagan Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["LM", f"{lm:.4f}"], ["LM p-value", format_p_value(lm_p)],
               ["F", f"{fv:.4f}"], ["F p-value", format_p_value(fv_p)]]),
    ]
    blocks.append(
        _conclusion(lm_p, alpha,
                    f"Reject H₀ — heteroscedasticity present (p < {alpha}).",
                    f"Fail to reject H₀ — residuals are homoscedastic (α = {alpha})."))
    blocks.append(figure("Residuals vs fitted",
                         _resid_plot(model.fittedvalues, model.resid)))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=BP."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the residuals are homoscedastic} \quad \text{vs} \quad H_1: \text{heteroscedasticity is present}"),
        step(2, "Regress the squared residuals on the predictors",
             r"e_i^2 = \alpha_0 + \alpha_1 x_{i1} + \dots + u_i",
             subresult=f"Auxiliary R^2 = {lm / len(model.resid):.4f}."),
        step(3, "Form the LM statistic",
             rf"LM = n \cdot R^2_{{aux}} = {lm:.4f} \sim \chi^2_{{{len(predictors)}}}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_{{{len(predictors)}}} > {lm:.4f}) = {lm_p:.6f}"),
        step(5, "F variant",
             rf"F = {fv:.4f}, \qquad p_F = {fv_p:.6f}"),
        step(6, "Decision",
             (rf"p = {lm_p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if lm_p < alpha
              else rf"p = {lm_p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("breusch_pagan", "Breusch-Pagan Test (Heteroscedasticity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def white_test(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    from statsmodels.stats.diagnostic import het_white

    model, sub = _ols(df, dv, predictors)
    lm, lm_p, fv, fv_p = het_white(model.resid, model.model.exog)
    blocks = [
        table("White's Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["LM", f"{lm:.4f}"], ["LM p-value", format_p_value(lm_p)],
               ["F", f"{fv:.4f}"], ["F p-value", format_p_value(fv_p)]]),
    ]
    blocks.append(
        _conclusion(lm_p, alpha,
                    f"Reject H₀ — heteroscedasticity present (p < {alpha}).",
                    f"Fail to reject H₀ — residuals are homoscedastic (α = {alpha})."))
    blocks.append(info(
        "Includes squares and cross-products of predictors — also sensitive to misspecification."))
    blocks.append(figure("Residuals vs fitted",
                         _resid_plot(model.fittedvalues, model.resid)))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=WHITE."
    df_white = (len(predictors) + 1) * (len(predictors) + 2) // 2 - 1
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the residuals are homoscedastic} \quad \text{vs} \quad H_1: \text{heteroscedasticity is present}"),
        step(2, "Regress the squared residuals on predictors, squares and cross-products",
             r"e_i^2 = \alpha_0 + \alpha_1 x_i + \alpha_2 x_i^2 + \dots + u_i",
             subresult="White's auxiliary regression includes interaction terms."),
        step(3, "Form the LM statistic",
             rf"LM = n \cdot R^2_{{aux}} = {lm:.4f} \sim \chi^2_{{{df_white}}}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_{{{df_white}}} > {lm:.4f}) = {lm_p:.6f}"),
        step(5, "F variant",
             rf"F = {fv:.4f}, \qquad p_F = {fv_p:.6f}"),
        step(6, "Decision",
             (rf"p = {lm_p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if lm_p < alpha
              else rf"p = {lm_p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."),
             subresult="Also sensitive to misspecification."),
    ]
    return result("white_test", "White's Test (Heteroscedasticity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# OUTLIERS
# =========================

def grubbs(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    n = len(x)
    xbar = np.mean(x)
    s = np.std(x, ddof=1)
    devs = np.abs(x - xbar)
    idx = int(np.argmax(devs))
    g_stat = float(devs[idx] / s) if s > 0 else 0.0
    nf = float(n)
    t_crit = float(sps.t.ppf(1 - alpha / (2 * nf), nf - 2))
    g_crit = (nf - 1) / np.sqrt(nf) * np.sqrt(t_crit**2 / (nf - 2 + t_crit**2))
    p_val = 2.0 * (1.0 - float(sps.t.cdf(
        np.sqrt((nf - 2) * g_stat**2 / (nf - 1 - g_stat**2)), nf - 2)))
    is_outlier = g_stat > g_crit

    blocks = [
        table("Grubbs' Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["G", f"{g_stat:.5f}"],
               [f"Critical value (α = {alpha})", f"{g_crit:.5f}"],
               ["p-value", format_p_value(p_val)],
               ["Suspect value", f"{x[idx]:.4f} (row {idx + 1})"]]),
    ]
    if is_outlier:
        blocks.append(warning(f"Outlier detected at x = {x[idx]:.4f} (G > critical)."))
    else:
        blocks.append(success("No outlier detected (G ≤ critical)."))
    blocks.append(info(
        "Grubbs' test detects a single outlier; use Rosner's test for multiple outliers."))

    fig = go.Figure()
    colors = ["#E45756" if i == idx else "#4C78A8" for i in range(n)]
    fig.add_trace(go.Scatter(x=np.arange(n), y=x, mode="markers",
                             marker=dict(color=colors, size=[10 if i == idx else 5 for i in range(n)])))
    fig.add_hline(y=xbar, line_dash="dash", line_color="white",
                  annotation_text=f"Mean = {xbar:.3f}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Index",
                      yaxis_title=dv, title="Data with outlier candidate highlighted")
    blocks.append(figure("Outlier plot", fig))
    syntax = f"EXAMINE VARIABLES={dv} /STATISTICS GRUBBS."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{there are no outliers} \quad \text{vs} \quad H_1: \text{there is exactly one outlier}"),
        step(2, "Find the most extreme deviation from the mean",
             r"G = \frac{\max_i |x_i - \bar{x}|}{s}, \qquad s^2 = \frac{\sum (x_i - \bar{x})^2}{n-1}",
             subresult=f"Suspect value x = {x[idx]:.4f} (row {idx + 1}); s = {s:.4f}."),
        step(3, "Compute the Grubbs statistic",
             rf"G = \frac{{|x_{{(out)}} - \bar{{x}}|}}{{s}} = {g_stat:.5f}, \qquad \bar{{x}} = {xbar:.4f}"),
        step(4, "Compute the critical value",
             rf"G_{{crit}} = \frac{{n-1}}{{\sqrt{{n}}}} \sqrt{{\frac{{t^2}}{{n - 2 + t^2}}}} = {g_crit:.5f}, \quad t = {t_crit:.4f}"),
        step(5, "Find the p-value",
             rf"p = 2\left(1 - T_{{n-2}}\left(\sqrt{{\frac{{(n-2)G^2}}{{n - 1 - G^2}}}}\right)\right) = {p_val:.6f}, \quad df = n - 2 = {n - 2}"),
        step(6, "Decision",
             (rf"G = {g_stat:.5f} > G_{{crit}} = {g_crit:.5f} \rightarrow \text{{outlier detected.}}"
              if is_outlier else
              rf"G = {g_stat:.5f} \leq G_{{crit}} = {g_crit:.5f} \rightarrow \text{{no outlier detected.}}")),
    ]
    return result("grubbs", "Grubbs' Test (Outlier Detection)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def rosner(df, dataset_id, dv, max_outliers: int = 3, alpha: float = 0.05, **_):
    x = _num(df, dv)
    n = len(x)
    work = x.copy()
    n_work = n
    rows = []
    n_sig = 0
    for i in range(min(max_outliers, n_work - 1)):
        xbar_i = np.mean(work)
        s_i = np.std(work, ddof=1)
        devs = np.abs(work - xbar_i)
        max_idx = int(np.argmax(devs))
        r_i = float(devs[max_idx] / s_i) if s_i > 0 else 0.0
        n_i = float(n_work)
        t_alpha = float(sps.t.ppf(1 - alpha / (n_i - i), n_i - i - 1))
        lambda_i = (n_i - i - 1) * t_alpha / np.sqrt((n_i - i - 1 + t_alpha**2) * (n_i - i))
        sig = r_i > lambda_i
        n_sig += 1 if sig else 0
        rows.append([i + 1, r_i, lambda_i, work[max_idx], "Yes" if sig else "No"])
        work = np.delete(work, max_idx)
        n_work -= 1

    blocks = [
        table("Rosner's Test (Generalized ESD)",
              [{"name": "Iteration", "type": "int"}, {"name": "Rᵢ", "type": "float", "format": ".4f"},
               {"name": "λᵢ", "type": "float", "format": ".4f"},
               {"name": "Suspect value", "type": "float", "format": ".4f"},
               {"name": "Significant", "type": "str"}],
              rows,
              footnote=f"α = {alpha}; iterative removal of extreme values."),
    ]
    blocks.append(
        warning(f"{n_sig} outlier(s) detected out of {len(rows)} iterations.")
        if n_sig > 0 else
        success(f"No outliers detected in {len(rows)} iterations."))
    syntax = f"EXAMINE VARIABLES={dv} /STATISTICS ROSNER({max_outliers})."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{there are no outliers} \quad \text{vs} \quad H_1: \text{there are up to } k \text{ outliers}"),
        step(2, "Iteratively standardize the most extreme remaining value",
             r"R_i = \frac{\max_j |x_j - \bar{x}^{(i)}|}{s^{(i)}}",
             subresult=f"Up to {len(rows)} iterations (max_outliers = {max_outliers})."),
        step(3, "Compare each R_i against its critical value",
             r"\lambda_i = \frac{(n_i - i - 1)\, t}{\sqrt{(n_i - i - 1 + t^2)(n_i - i)}}, \quad t = t_{1 - \alpha/(n_i - i),\, n_i - i - 1}",
             table={"columns": ["Iteration", "R_i", "lambda_i", "Suspect value", "Significant"],
                    "data": [[str(int(r[0])), f"{r[1]:.4f}", f"{r[2]:.4f}", f"{r[3]:.4f}", str(r[4])]
                             for r in rows]}),
        step(4, "Decision",
             (rf"{n_sig} \text{{ outlier(s) detected out of }} {len(rows)} \text{{ iterations.}}"
              if n_sig > 0 else
              rf"\text{{No outliers detected in }} {len(rows)} \text{{ iterations.}}")),
    ]
    return result("rosner", "Rosner's Test (Multiple Outlier Detection)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def mahalanobis(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 2:
        raise ValueError("Mahalanobis distance needs at least 2 variables.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy(dtype=float)
    n, p = data.shape
    if n < p + 5:
        raise ValueError("Need at least (variables + 5) complete observations.")
    centroid = np.mean(data, axis=0)
    cov = np.cov(data, rowvar=False)
    try:
        inv_cov = np.linalg.inv(cov)
    except np.linalg.LinAlgError:
        inv_cov = np.linalg.pinv(cov)
    centered = data - centroid
    md2 = np.sum(centered @ inv_cov * centered, axis=1)
    p_md = 1.0 - sps.chi2.cdf(md2, p)
    alpha_bonf = alpha / n
    flags = p_md < alpha_bonf
    sig_count = int(np.sum(flags))
    chi2_crit = float(sps.chi2.ppf(1 - alpha_bonf, p))

    top = np.argsort(md2)[::-1][:20]
    blocks = [
        table("Mahalanobis Distance (top 20)",
              [{"name": "Row", "type": "int"}, {"name": "D²", "type": "float", "format": ".3f"},
               {"name": "p-value", "type": "str"}, {"name": "Outlier", "type": "str"}],
              [[int(i) + 1, md2[i], format_p_value(p_md[i]),
                "Yes" if flags[i] else "No"] for i in top]),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Outliers detected", f"{sig_count} / {n}"],
               [f"Threshold α (Bonferroni)", f"{alpha_bonf:.5f}"],
               [f"χ² critical ({p} df)", f"{chi2_crit:.2f}"]]),
    ]
    blocks.append(
        warning(f"{sig_count} multivariate outlier(s) detected.")
        if sig_count > 0 else success("No multivariate outliers detected."))

    fig = go.Figure()
    colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
    fig.add_trace(go.Scatter(x=np.arange(n), y=md2, mode="markers",
                             marker=dict(color=colors, size=7)))
    fig.add_hline(y=chi2_crit, line_dash="dash", line_color="#E45756",
                  annotation_text=f"χ² threshold = {chi2_crit:.2f}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                      yaxis_title="Mahalanobis D²")
    blocks.append(figure("Mahalanobis distances", fig))

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=data[:, 0], y=data[:, 1], mode="markers",
                              marker=dict(color=colors, size=7)))
    fig2.update_layout(template="plotly_dark", height=400,
                       xaxis_title=variables[0], yaxis_title=variables[1],
                       title="First two variables with outliers highlighted")
    blocks.append(figure("Scatter", fig2))
    syntax = f"EXAMINE VARIABLES={' '.join(variables)} /STATISTICS MAHALANOBIS."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the observation is not a multivariate outlier} \quad \text{vs} \quad H_1: \text{it is}",
             subresult=f"{n} observations on {p} variables."),
        step(2, "Compute the centroid and covariance matrix",
             r"\bar{x} = \frac{1}{n}\sum x_i, \qquad S = \frac{1}{n-1}\sum (x_i - \bar{x})(x_i - \bar{x})'",
             subresult=f"Largest squared distance D² = {float(np.max(md2)):.3f}."),
        step(3, "Compute the squared Mahalanobis distance",
             r"D_i^2 = (x_i - \bar{x})' S^{-1} (x_i - \bar{x}) \sim \chi^2_p"),
        step(4, "Apply the Bonferroni threshold",
             rf"p_i = 1 - \chi^2_{{{p}}}(D_i^2) < \alpha/n = {alpha_bonf:.5f}, \qquad \chi^2_{{crit}} = {chi2_crit:.2f}"),
        step(5, "Decision",
             (rf"{sig_count} \text{{ multivariate outlier(s) detected out of }} {n}."
              if sig_count > 0 else
              rf"\text{{No multivariate outliers detected out of }} {n}.")),
    ]
    return result("mahalanobis", "Mahalanobis Distance (Multivariate Outliers)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def iqr_outliers(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    elo, ehi = q1 - 3.0 * iqr, q3 + 3.0 * iqr
    mild = (x < lo) | (x > hi)
    extreme = (x < elo) | (x > ehi)
    n_out = int(np.sum(mild))
    blocks = [
        table("IQR Outlier Detection",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Q1", f"{q1:.4f}"], ["Q3", f"{q3:.4f}"], ["IQR", f"{iqr:.4f}"],
               ["Lower fence (1.5 IQR)", f"{lo:.4f}"],
               ["Upper fence (1.5 IQR)", f"{hi:.4f}"],
               ["Mild outliers", f"{int(np.sum(mild))}"],
               ["Extreme outliers (3 IQR)", f"{int(np.sum(extreme))}"]]),
        table("Flagged Rows",
              [{"name": "Row", "type": "int"}, {"name": "Value", "type": "float", "format": ".4f"},
               {"name": "Severity", "type": "str"}],
              [[int(i) + 1, x[i], "Extreme" if extreme[i] else "Mild"]
               for i in np.where(mild)[0][:20]],
              footnote="Showing first 20 flagged rows." if n_out > 20 else None),
    ]
    if n_out:
        blocks.append(warning(f"{n_out} observation(s) outside the 1.5×IQR fences."))
    else:
        blocks.append(success("No outliers detected by the IQR rule."))

    fig = go.Figure()
    colors = ["#E45756" if extreme[i] else "#F58518" if mild[i] else "#4C78A8"
              for i in range(len(x))]
    fig.add_trace(go.Scatter(x=np.arange(len(x)), y=x, mode="markers",
                             marker=dict(color=colors, size=6)))
    fig.add_hline(y=lo, line_dash="dash", line_color="#F58518",
                  annotation_text=f"Lower fence = {lo:.2f}")
    fig.add_hline(y=hi, line_dash="dash", line_color="#F58518",
                  annotation_text=f"Upper fence = {hi:.2f}")
    fig.update_layout(template="plotly_dark", height=400, xaxis_title="Row",
                      yaxis_title=dv, title="IQR fences")
    blocks.append(figure("Outlier plot", fig))
    syntax = f"EXAMINE VARIABLES={dv} /STATISTICS IQR."
    steps = [
        step(1, "Compute the quartiles and the interquartile range",
             r"Q_1 = P_{25}, \qquad Q_3 = P_{75}, \qquad IQR = Q_3 - Q_1",
             subresult=f"Q1 = {q1:.4f}, Q3 = {q3:.4f}, IQR = {iqr:.4f}."),
        step(2, "Form the fences",
             r"\text{lower} = Q_1 - 1.5\,IQR, \qquad \text{upper} = Q_3 + 1.5\,IQR",
             subresult=f"Mild fences: {lo:.4f} to {hi:.4f}; extreme (3×IQR): {elo:.4f} to {ehi:.4f}."),
        step(3, "Flag observations outside the fences",
             table={"columns": ["Row", "Value", "Severity"],
                    "data": [[str(int(i) + 1), f"{x[i]:.4f}", "Extreme" if extreme[i] else "Mild"]
                             for i in np.where(mild)[0][:20]]},
             subresult=f"{n_out} flagged row(s) shown (max 20)."),
        step(4, "Count observations outside the fences",
             (rf"{n_out} \text{{ observation(s) outside the }} 1.5 \times IQR \text{{ fences.}}"
              if n_out else r"\text{No outliers detected by the IQR rule.}")),
    ]
    return result("iqr_outliers", "IQR Method (Outlier Detection)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# MULTICOLLINEARITY
# =========================

def vif(df, dataset_id, predictors, alpha: float = 0.05, **_):
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    if not predictors or len(predictors) < 2:
        raise ValueError("VIF needs at least 2 predictors.")
    sub = df[predictors].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(predictors) + 5:
        raise ValueError("Need at least (predictors + 5) complete observations.")
    X = sub.to_numpy(dtype=float)
    n_pred = len(predictors)
    rows = []
    n_severe = 0
    for j in range(n_pred):
        v = float(variance_inflation_factor(X, j))
        sev = "Severe" if v > 10 else "Moderate" if v > 5 else "None"
        n_severe += 1 if v > 10 else 0
        rows.append([predictors[j], v, 1.0 / v, sev])
    blocks = [
        table("Variance Inflation Factors",
              [{"name": "Predictor", "type": "str"}, {"name": "VIF", "type": "float", "format": ".3f"},
               {"name": "Tolerance", "type": "float", "format": ".4f"},
               {"name": "Collinearity", "type": "str"}],
              rows,
              footnote="VIF > 5 moderate; VIF > 10 severe."),
    ]
    if n_severe:
        blocks.append(warning(f"{n_severe} predictor(s) show severe multicollinearity (VIF > 10)."))
    elif any(r[3] == "Moderate" for r in rows):
        blocks.append(info("Moderate multicollinearity (VIF > 5) — investigate further."))
    else:
        blocks.append(success("No concerning multicollinearity detected."))

    corr = np.corrcoef(X, rowvar=False)
    fig = go.Figure(data=go.Heatmap(
        z=corr, x=predictors, y=predictors, colorscale="RdBu_r", zmin=-1, zmax=1,
        text=np.round(corr, 2), texttemplate="%{text}"))
    fig.update_layout(template="plotly_dark", height=420,
                      title="Predictor correlation matrix")
    blocks.append(figure("Correlation matrix", fig))
    syntax = f"REGRESSION /DEPENDENT={' '.join(predictors)} /DIAG=VIF."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the predictors are not collinear} \quad \text{vs} \quad H_1: \text{collinearity is present}"),
        step(2, "Regress each predictor on the others and compute R²",
             r"R_j^2 \text{ from } x_j \sim x_k, \qquad VIF_j = \frac{1}{1 - R_j^2}"),
        step(3, "Compute the variance inflation factors and tolerances",
             table={"columns": ["Predictor", "VIF", "Tolerance", "Collinearity"],
                    "data": [[r[0], f"{r[1]:.3f}", f"{r[2]:.4f}", str(r[3])] for r in rows]}),
        step(4, "Decision",
             (rf"{n_severe} \text{{ predictor(s) show severe multicollinearity (VIF > 10).}}"
              if n_severe else
              (r"\text{Moderate multicollinearity (VIF > 5) — investigate further.}"
               if any(r[3] == "Moderate" for r in rows) else
               r"\text{No concerning multicollinearity detected.}"))),
    ]
    return result("vif", "Variance Inflation Factor (Multicollinearity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def condition_index(df, dataset_id, predictors, alpha: float = 0.05, **_):
    if not predictors or len(predictors) < 2:
        raise ValueError("Condition Index needs at least 2 predictors.")
    sub = df[predictors].apply(pd.to_numeric, errors="coerce").dropna()
    X = sub.to_numpy(dtype=float)
    X_design = np.column_stack([np.ones(len(X)), X])
    _, s, _ = np.linalg.svd(X_design, full_matrices=False)
    max_s = s[0]
    indices = max_s / s
    cond_number = float(indices[-1])
    sev = "Severe" if cond_number > 100 else "Moderate" if cond_number > 30 else "None"
    blocks = [
        table("Condition Indices",
              [{"name": "Dimension", "type": "int"},
               {"name": "Condition index", "type": "float", "format": ".3f"}],
              [[i + 1, float(v)] for i, v in enumerate(indices)]),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Condition number", f"{cond_number:.2f}"],
               ["Interpretation", sev]]),
    ]
    if cond_number > 100:
        blocks.append(warning(f"Severe multicollinearity (condition number > 100)."))
    elif cond_number > 30:
        blocks.append(info("Moderate multicollinearity (condition number > 30)."))
    else:
        blocks.append(success("No concerning multicollinearity (condition number ≤ 30)."))
    syntax = f"REGRESSION /DEPENDENT={' '.join(predictors)} /DIAG=CI."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the predictors are not collinear} \quad \text{vs} \quad H_1: \text{collinearity is present}"),
        step(2, "Decompose the design matrix with the SVD",
             r"X = U D V^{T}, \qquad \kappa_j = \frac{s_{\max}}{s_j}",
             subresult=f"Design matrix: {X_design.shape[0]} rows, {X_design.shape[1]} columns."),
        step(3, "Condition indices per dimension",
             table={"columns": ["Dimension", "Condition index"],
                    "data": [[str(i + 1), f"{float(v):.3f}"] for i, v in enumerate(indices)]}),
        step(4, "Condition number and interpretation",
             rf"\kappa = \frac{{s_{{\max}}}}{{s_{{\min}}}} = {cond_number:.2f}",
             subresult=f"Interpretation: {sev}. \\kappa > 30 moderate; \\kappa > 100 severe."),
        step(5, "Decision",
             (r"\kappa > 100 \rightarrow \text{severe multicollinearity; revise the predictor set.}"
              if cond_number > 100 else
              (r"30 < \kappa \leq 100 \rightarrow \text{moderate multicollinearity; investigate further.}"
               if cond_number > 30 else
               r"\kappa \leq 30 \rightarrow \text{no concerning multicollinearity.}"))),
    ]
    return result("condition_index", "Condition Index (Multicollinearity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# INFLUENCE
# =========================

def cooks_distance(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    model, sub = _ols(df, dv, predictors)
    infl = model.get_influence()
    cooks, pvals = infl.cooks_distance
    n = len(sub)
    k = model.df_model + 1
    threshold = 4.0 / n
    flags = cooks > threshold
    top = np.argsort(cooks)[::-1][:10]
    blocks = [
        table("Cook's Distance (top 10)",
              [{"name": "Row", "type": "int"}, {"name": "Cook's D", "type": "float", "format": ".4f"},
               {"name": "Influential", "type": "str"}],
              [[int(i) + 1, cooks[i], "Yes" if flags[i] else "No"] for i in top]),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (4/n)", f"{threshold:.4f}"],
               ["Influential rows", f"{int(np.sum(flags))} / {n}"]]),
    ]
    blocks.append(
        warning(f"{int(np.sum(flags))} influential observation(s) detected.")
        if np.any(flags) else success("No influential observations detected."))
    fig = go.Figure()
    colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
    fig.add_trace(go.Scatter(x=np.arange(n), y=cooks, mode="markers",
                             marker=dict(color=colors, size=6)))
    fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756",
                  annotation_text=f"4/n = {threshold:.3f}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                      yaxis_title="Cook's distance")
    blocks.append(figure("Cook's distance", fig))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=COOK."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation is influential} \quad \text{vs} \quad H_1: \text{at least one is}"),
        step(2, "Compute Cook's distance for every observation",
             r"D_i = \frac{\sum_{j=1}^{n}(\hat{y}_j - \hat{y}_{j(i)})^2}{p \cdot MSE}, \qquad p = k + 1",
             subresult=f"n = {n} observations, p = {k} parameters."),
        step(3, "Inspect the largest distances",
             table={"columns": ["Row", "Cook's D", "Influential"],
                    "data": [[str(int(i) + 1), f"{cooks[i]:.4f}", "Yes" if flags[i] else "No"] for i in top]}),
        step(4, "Apply the threshold",
             rf"D_i > \frac{{4}}{{n}} = \frac{{4}}{{{n}}} = {threshold:.4f}",
             subresult=f"{int(np.sum(flags))} of {n} observations exceed the threshold."),
        step(5, "Decision",
             (rf"{int(np.sum(flags))} influential observation(s) detected \rightarrow \text{{review those rows.}}"
              if np.any(flags) else
              r"\text{No observation exceeds } 4/n \rightarrow \text{no influential points.}")),
    ]
    return result("cooks_distance", "Cook's Distance (Influential Points)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def dffits(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    model, sub = _ols(df, dv, predictors)
    infl = model.get_influence()
    dff = infl.dffits[0]
    n = len(sub)
    k = model.df_model + 1
    threshold = 2 * np.sqrt(k / n)
    flags = np.abs(dff) > threshold
    top = np.argsort(np.abs(dff))[::-1][:10]
    blocks = [
        table("DFFITS (top 10)",
              [{"name": "Row", "type": "int"}, {"name": "DFFITS", "type": "float", "format": ".4f"},
               {"name": "Influential", "type": "str"}],
              [[int(i) + 1, dff[i], "Yes" if flags[i] else "No"] for i in top]),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (2√(p/n))", f"{threshold:.4f}"],
               ["Influential rows", f"{int(np.sum(flags))} / {n}"]]),
    ]
    blocks.append(
        warning(f"{int(np.sum(flags))} influential observation(s) detected.")
        if np.any(flags) else success("No influential observations detected."))
    fig = go.Figure()
    colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
    fig.add_trace(go.Scatter(x=np.arange(n), y=dff, mode="markers",
                             marker=dict(color=colors, size=6)))
    fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756")
    fig.add_hline(y=-threshold, line_dash="dash", line_color="#E45756")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                      yaxis_title="DFFITS")
    blocks.append(figure("DFFITS", fig))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=DFFITS."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation is influential} \quad \text{vs} \quad H_1: \text{at least one is}"),
        step(2, "Compute DFFITS as the standardized change in the fitted value",
             r"DFFITS_i = \frac{\hat{y}_i - \hat{y}_{(i)}}{s_{(i)}\sqrt{h_{ii}}}",
             subresult=f"n = {n} observations, p = {k} parameters."),
        step(3, "Inspect the largest absolute values",
             table={"columns": ["Row", "DFFITS", "Influential"],
                    "data": [[str(int(i) + 1), f"{dff[i]:.4f}", "Yes" if flags[i] else "No"] for i in top]}),
        step(4, "Apply the threshold",
             rf"|DFFITS_i| > 2\sqrt{{\frac{{k}}{{n}}}} = 2\sqrt{{\frac{{{k}}}{{{n}}}}} = {threshold:.4f}",
             subresult=f"{int(np.sum(flags))} of {n} observations exceed the threshold."),
        step(5, "Decision",
             (rf"{int(np.sum(flags))} influential observation(s) detected \rightarrow \text{{review those rows.}}"
              if np.any(flags) else
              r"\text{No observation exceeds the threshold } \rightarrow \text{no influential points.}")),
    ]
    return result("dffits", "DFFITS (Influential Points)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def leverage(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    model, sub = _ols(df, dv, predictors)
    infl = model.get_influence()
    h = infl.hat_matrix_diag
    n = len(sub)
    k = model.df_model + 1
    threshold = 2 * k / n
    flags = h > threshold
    top = np.argsort(h)[::-1][:10]
    blocks = [
        table("Leverage (top 10)",
              [{"name": "Row", "type": "int"}, {"name": "Hat value", "type": "float", "format": ".4f"},
               {"name": "High leverage", "type": "str"}],
              [[int(i) + 1, h[i], "Yes" if flags[i] else "No"] for i in top]),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (2p/n)", f"{threshold:.4f}"],
               ["High-leverage rows", f"{int(np.sum(flags))} / {n}"]]),
    ]
    blocks.append(
        warning(f"{int(np.sum(flags))} high-leverage observation(s) detected.")
        if np.any(flags) else success("No high-leverage observations detected."))
    fig = go.Figure()
    colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
    fig.add_trace(go.Scatter(x=np.arange(n), y=h, mode="markers",
                             marker=dict(color=colors, size=6)))
    fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756",
                  annotation_text=f"2p/n = {threshold:.3f}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                      yaxis_title="Leverage (hat value)")
    blocks.append(figure("Leverage", fig))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=LEVERAGE."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation has high leverage} \quad \text{vs} \quad H_1: \text{at least one does}"),
        step(2, "Extract the diagonal of the hat matrix",
             r"H = X(X^{T}X)^{-1}X^{T}, \qquad 0 \leq h_{ii} \leq 1",
             subresult=f"Average leverage = k/n = {k}/{n} = {k / n:.4f}."),
        step(3, "Inspect the largest leverages",
             table={"columns": ["Row", "Hat value", "High leverage"],
                    "data": [[str(int(i) + 1), f"{h[i]:.4f}", "Yes" if flags[i] else "No"] for i in top]}),
        step(4, "Apply the threshold",
             rf"h_{{ii}} > \frac{{2k}}{{n}} = \frac{{2 \times {k}}}{{{n}}} = {threshold:.4f}",
             subresult=f"{int(np.sum(flags))} of {n} observations exceed the threshold."),
        step(5, "Decision",
             (rf"{int(np.sum(flags))} high-leverage observation(s) detected \rightarrow \text{{check for unusual }} X."
              if np.any(flags) else
              r"\text{No observation exceeds } 2k/n \rightarrow \text{no high-leverage points.}")),
    ]
    return result("leverage", "Leverage (Influential Points)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# NEW ADDITIONS
# =========================

def chi2_variance(df, dataset_id, dv, sigma0: float = 1.0, alpha: float = 0.05, **_):
    x = _num(df, dv)
    n = len(x)
    s2 = np.var(x, ddof=1)
    stat = (n - 1) * s2 / sigma0**2
    p = 2 * min(sps.chi2.cdf(stat, n - 1), 1 - sps.chi2.cdf(stat, n - 1))
    ci_lo = (n - 1) * s2 / sps.chi2.ppf(1 - alpha / 2, n - 1)
    ci_hi = (n - 1) * s2 / sps.chi2.ppf(alpha / 2, n - 1)
    blocks = [
        table("χ² Test for a Population Variance",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Sample variance (s²)", f"{s2:.4f}"],
               ["Hypothesized σ₀²", f"{sigma0**2:.4f}"],
               ["χ²", f"{stat:.4f}"], ["df", f"{n - 1}"],
               ["p-value", format_p_value(p)],
               [f"{int((1 - alpha) * 100)}% CI for σ²", f"[{ci_lo:.4f}, {ci_hi:.4f}]"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — population variance differs from {sigma0**2:.4f} (p < {alpha}).",
                    f"Fail to reject H₀ — variance consistent with {sigma0**2:.4f} (α = {alpha})."))
    blocks.append(figure("Histogram", _hist_with_normal(x)))
    syntax = f"EXAMINE VARIABLES={dv} /STATISTICS CHISQ({sigma0})."
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \sigma^2 = \sigma_0^2 = {sigma0**2:.4f} \quad \text{{vs}} \quad H_1: \sigma^2 \neq \sigma_0^2"),
        step(2, "Compute the sample variance",
             r"s^2 = \frac{1}{n-1}\sum_{i=1}^{n}(x_i - \bar{x})^2",
             subresult=f"s\u00b2 = {s2:.4f} with n = {n}."),
        step(3, "Form the chi-square statistic",
             rf"\chi^2 = \frac{{(n-1)s^2}}{{\sigma_0^2}} = \frac{{({n - 1}) \times {s2:.4f}}}{{{sigma0**2:.4f}}} = {stat:.4f}",
             subresult=f"df = n - 1 = {n - 1}."),
        step(4, "Find the p-value", rf"p = {p:.6f}"),
        step(5, "Compute the confidence interval for σ²",
             rf"\left[\frac{{(n-1)s^2}}{{\chi^2_{{1-\alpha/2}}}}, \frac{{(n-1)s^2}}{{\chi^2_{{\alpha/2}}}}\right] = [{ci_lo:.4f}, {ci_hi:.4f}]"),
        step(6, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("chi2_variance", "χ² Test for a Population Variance", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def reset_test(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    from statsmodels.stats.diagnostic import linear_reset

    model, sub = _ols(df, dv, predictors)
    res = linear_reset(model, power=3, use_f=True)
    blocks = [
        table("Ramsey RESET Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", f"{res.statistic:.4f}"], ["p-value", format_p_value(res.pvalue)],
               ["df", f"{int(res.df_num)}, {int(res.df_denom)}"]]),
    ]
    blocks.append(
        _conclusion(res.pvalue, alpha,
                    f"Reject H₀ — model is misspecified (omitted non-linear terms), p < {alpha}.",
                    f"Fail to reject H₀ — linear specification is adequate (α = {alpha})."))
    blocks.append(figure("Residuals vs fitted",
                         _resid_plot(model.fittedvalues, model.resid)))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=RESET."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the model is correctly specified (linear)} \quad \text{vs} \quad H_1: \text{it is misspecified}"),
        step(2, "Augment the regression with powers of the fitted values",
             r"y_i = \beta_0 + \sum_j \beta_j x_{ij} + \gamma_2 \hat{y}_i^2 + \gamma_3 \hat{y}_i^3 + \varepsilon_i"),
        step(3, "Test the added terms jointly",
             rf"F = {res.statistic:.4f}, \qquad df = ({int(res.df_num)}, {int(res.df_denom)})"),
        step(4, "Find the p-value", rf"p = {res.pvalue:.6f}"),
        step(5, "Decision",
             (rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (add non-linear terms).}}" if res.pvalue < alpha
              else rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (linear model adequate).}}")),
    ]
    return result("reset_test", "Ramsey RESET Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def breusch_godfrey(df, dataset_id, dv, predictors, lags: int = 2,
                    alpha: float = 0.05, **_):
    from statsmodels.stats.diagnostic import acorr_breusch_godfrey

    model, sub = _ols(df, dv, predictors)
    lm, lm_p, fv, fv_p = acorr_breusch_godfrey(model, nlags=int(lags))
    blocks = [
        table("Breusch-Godfrey Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["LM", f"{lm:.4f}"], ["LM p-value", format_p_value(lm_p)],
               ["F", f"{fv:.4f}"], ["F p-value", format_p_value(fv_p)],
               ["Lags", f"{lags}"]]),
    ]
    blocks.append(
        _conclusion(lm_p, alpha,
                    f"Reject H₀ — serial correlation present up to lag {lags} (p < {alpha}).",
                    f"Fail to reject H₀ — no serial correlation up to lag {lags} (α = {alpha})."))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=BG({lags})."
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no serial correlation}} \quad \text{{vs}} \quad H_1: \text{{serial correlation up to lag }} {lags}"),
        step(2, "Regress the residuals on their lagged values",
             r"e_t = \alpha_0 + \sum_{j=1}^{q} \alpha_j e_{t-j} + \sum_k \beta_k x_{tk} + u_t"),
        step(3, "Form the LM statistic",
             rf"LM = n \cdot R^2_{{aux}} = {lm:.4f} \sim \chi^2_{{{lags}}}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_{{{lags}}} > {lm:.4f}) = {lm_p:.6f}"),
        step(5, "F variant", rf"F = {fv:.4f}, \qquad p_F = {fv_p:.6f}"),
        step(6, "Decision",
             (rf"p = {lm_p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if lm_p < alpha
              else rf"p = {lm_p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("breusch_godfrey", "Breusch-Godfrey Test (Serial Correlation)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def chow_test(df, dataset_id, dv, predictor, break_frac: float = 0.5,
              alpha: float = 0.05, **_):
    import statsmodels.api as sm

    if not (0.1 <= break_frac <= 0.9):
        raise ValueError("Break fraction must be between 0.1 and 0.9.")
    sub = df[[dv, predictor]].apply(pd.to_numeric, errors="coerce").dropna()
    n = len(sub)
    y = sub[dv].to_numpy(dtype=float)
    X = sm.add_constant(sub[predictor].to_numpy(dtype=float))
    k = X.shape[1]
    brk = int(n * break_frac)
    if min(brk, n - brk) <= k:
        raise ValueError("Each subsample needs more rows than parameters.")

    pooled = sm.OLS(y, X).fit()
    m1 = sm.OLS(y[:brk], X[:brk]).fit()
    m2 = sm.OLS(y[brk:], X[brk:]).fit()
    rss_p, rss_1, rss_2 = pooled.ssr, m1.ssr, m2.ssr
    f_stat = ((rss_p - (rss_1 + rss_2)) / k) / ((rss_1 + rss_2) / (n - 2 * k))
    p = 1 - sps.f.cdf(f_stat, k, n - 2 * k)

    blocks = [
        table("Chow Test (structural break)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Break row", f"{brk}"], ["F", f"{f_stat:.4f}"],
               ["df", f"{k}, {n - 2 * k}"], ["p-value", format_p_value(p)],
               ["RSS pooled", f"{rss_p:.2f}"],
               ["RSS segment 1 + 2", f"{rss_1 + rss_2:.2f}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — the relationship changes at row {brk} (p < {alpha}).",
                    f"Fail to reject H₀ — no structural break detected (α = {alpha})."))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.arange(n), y=y, mode="markers",
                             marker=dict(color="#4C78A8", size=5), name="Observed"))
    fig.add_vline(x=brk - 0.5, line_dash="dash", line_color="#E45756",
                  annotation_text=f"Break at row {brk}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                      yaxis_title=dv, title="Chow test — break point")
    blocks.append(figure("Break point", fig))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={predictor} /DIAG=CHOW({break_frac})."
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no structural break at row }} {brk} \quad \text{{vs}} \quad H_1: \text{{a break occurs there}}"),
        step(2, "Fit the pooled and the two segment regressions",
             r"\text{Pooled } y = X\beta + \varepsilon, \qquad \text{Segment 1 } y_1 = X_1\beta_1 + \varepsilon_1, \qquad \text{Segment 2 } y_2 = X_2\beta_2 + \varepsilon_2"),
        step(3, "Compare the residual sums of squares",
             table={"columns": ["Model", "RSS"],
                    "data": [["Pooled", f"{rss_p:.2f}"], ["Segment 1", f"{rss_1:.2f}"],
                             ["Segment 2", f"{rss_2:.2f}"]]}),
        step(4, "Compute the Chow F statistic",
             rf"F = \frac{{(RSS_p - (RSS_1 + RSS_2))/k}}{{(RSS_1 + RSS_2)/(n - 2k)}} = {f_stat:.4f}, \qquad df = ({k}, {n - 2 * k})",
             subresult=f"Break fraction {break_frac} places the split at row {brk}."),
        step(5, "Find the p-value", rf"p = P(F_{{{k}, {n - 2 * k}}} > {f_stat:.4f}) = {p:.6f}"),
        step(6, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (structural break).}}" if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (no break).}}")),
    ]
    return result("chow_test", "Chow Test (Structural Break)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def mardia(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 2:
        raise ValueError("Mardia's test needs at least 2 variables.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy(dtype=float)
    n, p = data.shape
    if n < 20:
        raise ValueError("Need at least 20 complete observations.")
    centered = data - data.mean(axis=0)
    S = np.cov(data, rowvar=False)
    try:
        inv = np.linalg.inv(S)
    except np.linalg.LinAlgError:
        inv = np.linalg.pinv(S)
    g = centered @ inv @ centered.T
    b1p = np.sum(g**3) / n**2
    b2p = np.sum(np.diag(g)**2) / n
    df1 = p * (p + 1) * (p + 2) / 6
    p_skew = 1 - sps.chi2.cdf(n * b1p / 6, df1)
    z_kurt = (b2p - p * (p + 2)) / np.sqrt(8 * p * (p + 2) / n)
    p_kurt = 2 * (1 - sps.norm.cdf(abs(z_kurt)))
    blocks = [
        table("Mardia's Multivariate Normality Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Skewness (b1,p)", f"{b1p:.4f}"],
               ["Skewness p-value", format_p_value(p_skew)],
               ["Kurtosis (b2,p)", f"{b2p:.4f}"],
               ["Kurtosis z", f"{z_kurt:.4f}"],
               ["Kurtosis p-value", format_p_value(p_kurt)],
               ["n", f"{n}"], ["Variables", f"{p}"]]),
    ]
    if p_skew < alpha or p_kurt < alpha:
        blocks.append(warning("Evidence against multivariate normality."))
    else:
        blocks.append(success("No departure from multivariate normality detected."))
    syntax = f"EXAMINE VARIABLES={' '.join(variables)} /STATISTICS MARDIA."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data follow a multivariate normal distribution} \quad \text{vs} \quad H_1: \text{they do not}"),
        step(2, "Compute the covariance and squared Mahalanobis distances",
             r"g_{ij} = (x_i - \bar{x})^{T} S^{-1} (x_j - \bar{x})",
             subresult=f"n = {n} observations, p = {p} variables."),
        step(3, "Multivariate skewness",
             rf"b_{{1,p}} = \frac{{1}}{{n^2}}\sum_{{i,j}} g_{{ij}}^3 = {b1p:.4f}, \qquad "
             rf"\chi^2 = \frac{{n\,b_{{1,p}}}}{{6}} = {n * b1p / 6:.4f}, \quad df = {df1:.0f}, \quad p = {p_skew:.6f}"),
        step(4, "Multivariate kurtosis",
             rf"b_{{2,p}} = \frac{{1}}{{n}}\sum_i g_{{ii}}^2 = {b2p:.4f}, \qquad "
             rf"z = \frac{{b_{{2,p}} - p(p+2)}}{{\sqrt{{8p(p+2)/n}}}} = {z_kurt:.4f}, \quad p = {p_kurt:.6f}"),
        step(5, "Decision",
             (r"\text{At least one component rejects normality} \rightarrow \text{evidence against multivariate normality.}"
              if (p_skew < alpha or p_kurt < alpha) else
              r"\text{Neither component rejects normality} \rightarrow \text{no departure from multivariate normality.}")),
    ]
    return result("mardia", "Mardia's Test (Multivariate Normality)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def bartlett_sphericity(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 2:
        raise ValueError("Bartlett's sphericity test needs at least 2 variables.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy(dtype=float)
    n, p = data.shape
    R = np.corrcoef(data, rowvar=False)
    sign, logdet = np.linalg.slogdet(R)
    if sign <= 0:
        raise ValueError("Correlation matrix is singular; remove duplicate variables.")
    stat = -(n - 1 - (2 * p + 5) / 6) * logdet
    df_b = p * (p - 1) / 2
    p_val = 1 - sps.chi2.cdf(stat, df_b)
    blocks = [
        table("Bartlett's Test of Sphericity",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["χ²", f"{stat:.4f}"], ["df", f"{int(df_b)}"],
               ["p-value", format_p_value(p_val)], ["n", f"{n}"]]),
    ]
    blocks.append(
        _conclusion(p_val, alpha,
                    f"Reject H₀ — variables are correlated; factor analysis is appropriate (p < {alpha}).",
                    f"Fail to reject H₀ — correlation matrix is not different from identity (α = {alpha})."))
    fig = go.Figure(data=go.Heatmap(z=R, x=variables, y=variables,
                                    colorscale="RdBu_r", zmin=-1, zmax=1,
                                    text=np.round(R, 2), texttemplate="%{text}"))
    fig.update_layout(template="plotly_dark", height=420, title="Correlation matrix")
    blocks.append(figure("Correlation matrix", fig))
    syntax = f"FACTOR /VARIABLES={' '.join(variables)} /DIAG=SPHERICITY."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: R = I \text{ (the variables are uncorrelated)} \quad \text{vs} \quad H_1: R \neq I"),
        step(2, "Compute the determinant of the correlation matrix",
             r"|R| = \prod_{j=1}^{p} \lambda_j",
             subresult=f"ln|R| = {logdet:.4f} with n = {n}, p = {p}."),
        step(3, "Form the Bartlett statistic",
             rf"\chi^2 = -\left(n - 1 - \frac{{2p + 5}}{{6}}\right)\ln|R| = {stat:.4f}"),
        step(4, "Degrees of freedom", rf"df = \frac{{p(p-1)}}{{2}} = {int(df_b)}"),
        step(5, "Find the p-value", rf"p = P(\chi^2_{{{int(df_b)}}} > {stat:.4f}) = {p_val:.6f}"),
        step(6, "Decision",
             (rf"p = {p_val:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (factor analysis appropriate).}}" if p_val < alpha
              else rf"p = {p_val:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("bartlett_sphericity", "Bartlett's Test of Sphericity", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def ljung_box(df, dataset_id, dv, lags: int = 10, alpha: float = 0.05, **_):
    from statsmodels.stats.diagnostic import acorr_ljungbox

    x = _num(df, dv)
    lb = acorr_ljungbox(x, lags=[int(lags)], return_df=True)
    blocks = [
        table("Ljung-Box Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Q", f"{float(lb['lb_stat'].iloc[0]):.4f}"],
               ["p-value", format_p_value(float(lb['lb_pvalue'].iloc[0]))],
               ["Lags", f"{lags}"], ["n", f"{len(x)}"]]),
    ]
    blocks.append(
        _conclusion(float(lb["lb_pvalue"].iloc[0]), alpha,
                    f"Reject H₀ — autocorrelation present up to lag {lags} (p < {alpha}).",
                    f"Fail to reject H₀ — no autocorrelation up to lag {lags} (α = {alpha})."))
    fig = go.Figure(go.Scatter(x=np.arange(len(x)), y=x, mode="lines+markers",
                               marker=dict(color="#4C78A8", size=4),
                               line=dict(color="#4C78A8")))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                      yaxis_title=dv, title="Series")
    blocks.append(figure("Series plot", fig))
    syntax = f"TIMESERIES /VARIABLES={dv} /DIAG=LJUNGBOX({lags})."
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \rho_1 = \dots = \rho_{{{lags}}} = 0 \quad \text{{vs}} \quad H_1: \text{{some autocorrelation is non-zero}}"),
        step(2, "Estimate the autocorrelations",
             r"r_k = \frac{\sum_{t=k+1}^{n}(x_t - \bar{x})(x_{t-k} - \bar{x})}{\sum_{t=1}^{n}(x_t - \bar{x})^2}",
             subresult=f"n = {len(x)}, tested up to lag {lags}."),
        step(3, "Form the Ljung-Box statistic",
             rf"Q = n(n+2)\sum_{{k=1}}^{{{lags}}} \frac{{r_k^2}}{{n-k}} = {float(lb['lb_stat'].iloc[0]):.4f} \sim \chi^2_{{{lags}}}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_{{{lags}}} > Q) = {float(lb['lb_pvalue'].iloc[0]):.6f}"),
        step(5, "Decision",
             (rf"p = {float(lb['lb_pvalue'].iloc[0]):.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if float(lb["lb_pvalue"].iloc[0]) < alpha
              else rf"p = {float(lb['lb_pvalue'].iloc[0]):.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("ljung_box", "Ljung-Box Test (Autocorrelation)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def von_neumann(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    n = len(x)
    diff_sq = np.sum((x[1:] - x[:-1]) ** 2)
    dev_sq = np.sum((x - np.mean(x)) ** 2)
    v = diff_sq / dev_sq if dev_sq > 0 else np.nan
    var_v = 4 * (n - 2) / (n**2 - 1)
    z = (v - 2) / np.sqrt(var_v)
    p = 2 * (1 - sps.norm.cdf(abs(z)))
    blocks = [
        table("von Neumann Ratio Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["V", f"{v:.4f}"], ["z", f"{z:.4f}"],
               ["p-value", format_p_value(p)], ["n", f"{n}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — sequence is not random (p < {alpha}).",
                    f"Fail to reject H₀ — sequence is consistent with randomness (α = {alpha})."))
    fig = go.Figure(go.Scatter(x=np.arange(n), y=x, mode="lines+markers",
                               marker=dict(color="#4C78A8", size=4),
                               line=dict(color="#4C78A8")))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                      yaxis_title=dv, title="Sequence")
    blocks.append(figure("Sequence plot", fig))
    syntax = f"TIMESERIES /VARIABLES={dv} /DIAG=VONNEUMANN."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the sequence is random} \quad \text{vs} \quad H_1: \text{it is not}"),
        step(2, "Compute the mean square successive difference and the variance",
             r"\delta^2 = \frac{\sum_{i=1}^{n-1}(x_{i+1} - x_i)^2}{n-1}, \qquad s^2 = \frac{\sum_{i=1}^{n}(x_i - \bar{x})^2}{n-1}",
             subresult=f"Sum of squared successive differences = {diff_sq:.2f}; total deviance = {dev_sq:.2f}."),
        step(3, "Form the von Neumann ratio",
             rf"V = \frac{{\delta^2}}{{s^2}} = {v:.4f}",
             subresult=f"n = {n}."),
        step(4, "Standardize the statistic",
             rf"z = \frac{{V - 2}}{{\sqrt{{4(n-2)/(n^2-1)}}}} = \frac{{{v:.4f} - 2}}{{{np.sqrt(var_v):.4f}}} = {z:.4f}"),
        step(5, "Find the p-value", rf"p = 2(1 - \Phi(|z|)) = {p:.6f}"),
        step(6, "Decision",
             (rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0." if p < alpha
              else rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("von_neumann", "von Neumann Ratio Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def kpss(df, dataset_id, dv, alpha: float = 0.05, **_):
    from statsmodels.tsa.stattools import kpss as kpss_fn

    x = _num(df, dv)
    stat, p, lags_used, crit = kpss_fn(x, regression="c", nlags="auto")
    blocks = [
        table("KPSS Test (stationarity)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["KPSS statistic", f"{stat:.4f}"], ["p-value", f"{p:.4f}"],
               ["Lags", f"{lags_used}"],
               ["10% critical", f"{crit['10%']:.4f}"],
               ["5% critical", f"{crit['5%']:.4f}"],
               ["1% critical", f"{crit['1%']:.4f}"]]),
    ]
    blocks.append(
        _conclusion(p, alpha,
                    f"Reject H₀ — series is not stationary (p < {alpha}).",
                    f"Fail to reject H₀ — series is stationary (α = {alpha})."))
    fig = go.Figure(go.Scatter(x=np.arange(len(x)), y=x, mode="lines",
                               line=dict(color="#4C78A8")))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                      yaxis_title=dv, title="Series")
    blocks.append(figure("Series plot", fig))
    syntax = f"TIMESERIES /VARIABLES={dv} /DIAG=KPSS."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the series is stationary (level or trend)} \quad \text{vs} \quad H_1: \text{it has a unit root}"),
        step(2, "Form the partial sums of the demeaned series",
             r"S_t = \sum_{i=1}^{t} (x_i - \bar{x})"),
        step(3, "Compute the KPSS statistic",
             r"KPSS = \frac{1}{n^2}\sum_{t=1}^{n}\frac{S_t^2}{\hat{\sigma}^2}",
             subresult=f"KPSS = {stat:.4f}, using {lags_used} Newey-West lag(s)."),
        step(4, "Compare with the critical values",
             table={"columns": ["Significance", "Critical value"],
                    "data": [["10%", f"{crit['10%']:.4f}"], ["5%", f"{crit['5%']:.4f}"],
                             ["1%", f"{crit['1%']:.4f}"]]}),
        step(5, "Decision",
             (rf"p = {p:.4f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (non-stationary).}}" if p < alpha
              else rf"p = {p:.4f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (stationary).}}")),
    ]
    return result("kpss", "KPSS Test (Stationarity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def adf(df, dataset_id, dv, alpha: float = 0.05, **_):
    from statsmodels.tsa.stattools import adfuller

    x = _num(df, dv)
    res = adfuller(x, autolag="AIC")
    blocks = [
        table("Augmented Dickey-Fuller Test (unit root)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["ADF statistic", f"{res[0]:.4f}"], ["p-value", f"{res[1]:.4f}"],
               ["Lags", f"{res[2]}"], ["n", f"{res[3]}"],
               ["1% critical", f"{res[4]['1%']:.4f}"],
               ["5% critical", f"{res[4]['5%']:.4f}"],
               ["10% critical", f"{res[4]['10%']:.4f}"]]),
    ]
    blocks.append(
        _conclusion(res[1], alpha,
                    f"Reject H₀ — series is stationary (no unit root, p < {alpha}).",
                    f"Fail to reject H₀ — unit root present, series is non-stationary (α = {alpha})."))
    fig = go.Figure(go.Scatter(x=np.arange(len(x)), y=x, mode="lines",
                               line=dict(color="#4C78A8")))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                      yaxis_title=dv, title="Series")
    blocks.append(figure("Series plot", fig))
    syntax = f"TIMESERIES /VARIABLES={dv} /DIAG=ADF."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the series has a unit root (non-stationary)} \quad \text{vs} \quad H_1: \text{it is stationary}"),
        step(2, "Estimate the augmented Dickey-Fuller regression",
             r"\Delta y_t = \alpha + \gamma y_{t-1} + \sum_{i=1}^{k}\delta_i \Delta y_{t-i} + \varepsilon_t"),
        step(3, "Compute the test statistic",
             rf"ADF = \frac{{\hat{{\gamma}}}}{{SE(\hat{{\gamma}})}} = {res[0]:.4f}",
             subresult=f"AIC selected {res[2]} lag(s) with {res[3]} observations."),
        step(4, "Compare with the critical values",
             table={"columns": ["Significance", "Critical value"],
                    "data": [["1%", f"{res[4]['1%']:.4f}"], ["5%", f"{res[4]['5%']:.4f}"],
                             ["10%", f"{res[4]['10%']:.4f}"]]}),
        step(5, "Find the p-value", rf"p = {res[1]:.6f}"),
        step(6, "Decision",
             (rf"p = {res[1]:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (stationary).}}" if res[1] < alpha
              else rf"p = {res[1]:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (unit root).}}")),
    ]
    return result("adf", "Augmented Dickey-Fuller Test (Unit Root)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def pettitt(df, dataset_id, dv, alpha: float = 0.05, **_):
    x = _num(df, dv)
    n = len(x)
    u = np.zeros(n)
    for t in range(1, n):
        u[t] = u[t - 1] + np.sum(np.sign(x[t] - x[:t]))
    k_stat = float(np.max(np.abs(u)))
    k_pos = int(np.argmax(np.abs(u)))
    p_val = 2 * np.exp(-6 * k_stat**2 / (n**3 + n**2))
    blocks = [
        table("Pettitt Test (change point)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["K", f"{k_stat:.1f}"],
               ["Change point (row)", f"{k_pos + 1}"],
               ["p-value", format_p_value(p_val)], ["n", f"{n}"]]),
    ]
    blocks.append(
        _conclusion(p_val, alpha,
                    f"Reject H₀ — a change point is detected around row {k_pos + 1} (p < {alpha}).",
                    f"Fail to reject H₀ — no change point detected (α = {alpha})."))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.arange(n), y=x, mode="lines+markers",
                             marker=dict(color="#4C78A8", size=4),
                             line=dict(color="#4C78A8")))
    fig.add_vline(x=k_pos, line_dash="dash", line_color="#E45756",
                  annotation_text=f"Change point (row {k_pos + 1})")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                      yaxis_title=dv, title="Series with detected change point")
    blocks.append(figure("Change point", fig))
    syntax = f"TIMESERIES /VARIABLES={dv} /DIAG=PETTITT."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the series is homogeneous (no change point)} \quad \text{vs} \quad H_1: \text{a change point exists}"),
        step(2, "Accumulate the sign differences for every candidate change point",
             r"U_t = \sum_{i=1}^{t}\sum_{j=t+1}^{n} \operatorname{sign}(x_i - x_j), \qquad K = \max_t |U_t|"),
        step(3, "Locate the maximum",
             rf"K = {k_stat:.1f} \text{{ at row }} {k_pos + 1} \quad (n = {n})"),
        step(4, "Approximate the p-value",
             rf"p = 2 \exp\left(\frac{{-6K^2}}{{n^3 + n^2}}\right) = {p_val:.6f}"),
        step(5, "Decision",
             (rf"p = {p_val:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (change point detected).}}" if p_val < alpha
              else rf"p = {p_val:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("pettitt", "Pettitt Test (Change Point)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def transformation_explorer(df, dataset_id, dv, alpha: float = 0.05, **_):
    from scipy.stats import boxcox, yeojohnson

    x = _num(df, dv)
    if len(x) < 10:
        raise ValueError("Need at least 10 observations.")
    positive = bool(np.all(x > 0))
    if positive:
        xt, lmbda = boxcox(x)
        method = "Box-Cox"
    else:
        xt, lmbda = yeojohnson(x)
        method = "Yeo-Johnson"
    skew_before = float(sps.skew(x))
    skew_after = float(sps.skew(xt))
    _, p_before = sps.shapiro(x) if len(x) <= 5000 else (np.nan, np.nan)
    _, p_after = sps.shapiro(xt) if len(xt) <= 5000 else (np.nan, np.nan)
    blocks = [
        table("Transformation Explorer",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Method", method], ["Optimal λ", f"{lmbda:.4f}"],
               ["Skewness (original)", f"{skew_before:.4f}"],
               ["Skewness (transformed)", f"{skew_after:.4f}"],
               ["Shapiro p (original)", format_p_value(p_before)],
               ["Shapiro p (transformed)", format_p_value(p_after)]]),
    ]
    if abs(skew_after) < abs(skew_before):
        blocks.append(success(
            f"Transformation reduces |skewness| from {abs(skew_before):.3f} to {abs(skew_after):.3f}."))
    else:
        blocks.append(info("Transformation does not reduce skewness — original scale is fine."))
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=xt, nbinsx=min(30, len(xt) // 5),
                               marker_color="#4C78A8", opacity=0.7,
                               histnorm="probability density", name="Transformed"))
    mu, sigma = np.mean(xt), np.std(xt, ddof=1)
    xr = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
    fig.add_trace(go.Scatter(x=xr, y=sps.norm.pdf(xr, mu, sigma), mode="lines",
                             line=dict(color="#E45756", width=2.5), name="Normal fit"))
    fig.update_layout(template="plotly_dark", height=380,
                      title=f"{method} transform (λ = {lmbda:.3f})")
    blocks.append(figure("Transformed distribution", fig))
    syntax = f"EXAMINE VARIABLES={dv} /TRANSFORM={method}."
    steps = [
        step(1, "Select the transformation family",
             (r"\text{All values positive} \rightarrow \text{Box-Cox}" if positive
              else r"\text{Non-positive values present} \rightarrow \text{Yeo-Johnson}"),
             subresult=f"{method} transform selected for n = {len(x)} observations."),
        step(2, "Define the transformation",
             (r"x^{(\lambda)} = \frac{x^{\lambda} - 1}{\lambda} \ (\lambda \neq 0), \qquad \ln(x) \ (\lambda = 0)"
              if positive else
              r"x^{(\lambda)} = \frac{(x+1)^{\lambda} - 1}{\lambda} \ (x \geq 0), \qquad \frac{-((-x+1)^{2-\lambda} - 1)}{2 - \lambda} \ (x < 0)")),
        step(3, "Estimate the optimal λ by maximum likelihood",
             rf"\hat{{\lambda}} = {lmbda:.4f}"),
        step(4, "Compare skewness and normality before and after",
             table={"columns": ["Stage", "Skewness", "Shapiro p"],
                    "data": [["Original", f"{skew_before:.4f}", format_p_value(p_before)],
                             ["Transformed", f"{skew_after:.4f}", format_p_value(p_after)]]}),
        step(5, "Decision",
             (rf"|\text{{skew}}| \text{{ falls from }} {abs(skew_before):.4f} \text{{ to }} {abs(skew_after):.4f} \rightarrow \text{{prefer the }} {method} \text{{ scale.}}"
              if abs(skew_after) < abs(skew_before) else
              r"|\text{skew}| \text{ does not improve } \rightarrow \text{ keep the original scale.}")),
    ]
    return result("transformation_explorer", "Data Transformation Explorer", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# TOLERANCE (standalone)
# =========================

def tolerance(df, dataset_id, predictors, alpha: float = 0.05, **_):
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    if not predictors or len(predictors) < 2:
        raise ValueError("Tolerance needs at least 2 predictors.")
    sub = df[predictors].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(predictors) + 5:
        raise ValueError("Need at least (predictors + 5) complete observations.")
    X = sub.to_numpy(dtype=float)
    n_pred = len(predictors)
    rows = []
    n_low = 0
    for j in range(n_pred):
        vif_val = float(variance_inflation_factor(X, j))
        tol = 1.0 / vif_val if vif_val > 0 else float("inf")
        status = "Low" if tol < 0.2 else "Acceptable"
        n_low += 1 if tol < 0.2 else 0
        rows.append([predictors[j], tol, vif_val, status])
    blocks = [
        table("Tolerance Values",
              [{"name": "Predictor", "type": "str"},
               {"name": "Tolerance", "type": "float", "format": ".4f"},
               {"name": "VIF", "type": "float", "format": ".3f"},
               {"name": "Status", "type": "str"}],
              rows,
              footnote="Tolerance = 1/VIF. Tolerance < 0.2 indicates potential multicollinearity."),
    ]
    if n_low:
        blocks.append(warning(
            f"{n_low} predictor(s) have tolerance < 0.2 (VIF > 5), indicating multicollinearity."))
    else:
        blocks.append(success("All predictors have acceptable tolerance values (≥ 0.2)."))
    syntax = f"REGRESSION /DEPENDENT={' '.join(predictors)} /DIAG=TOLERANCE."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the predictors are not collinear} \quad \text{vs} \quad H_1: \text{collinearity is present}"),
        step(2, "Regress each predictor on the others and compute its R²",
             r"R_j^2 \text{ from } x_j \sim x_k, \qquad T_j = 1 - R_j^2 = \frac{1}{VIF_j}"),
        step(3, "Compute the tolerance for each predictor",
             table={"columns": ["Predictor", "Tolerance", "VIF", "Status"],
                    "data": [[str(r[0]), f"{r[1]:.4f}", f"{r[2]:.3f}", str(r[3])] for r in rows]}),
        step(4, "Apply the threshold",
             rf"T_j < 0.2 \Leftrightarrow VIF_j > 5, \qquad n = {len(sub)}, p = {n_pred}",
             subresult=f"{n_low} predictor(s) fall below 0.2."),
        step(5, "Decision",
             (rf"{n_low} predictor(s) with T < 0.2 \rightarrow \text{{multicollinearity to address.}}"
              if n_low else
              r"\text{All } T_j \geq 0.2 \rightarrow \text{no concerning multicollinearity.}")),
    ]
    return result("tolerance", "Tolerance (Multicollinearity)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# DFBETAS
# =========================

def dfbetas(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    model, sub = _ols(df, dv, predictors)
    infl = model.get_influence()
    dfb = infl.dfbetas  # shape (n, k+1)
    n = len(sub)
    k = dfb.shape[1]
    predictor_names = ["(Intercept)", *predictors]
    threshold = 2.0 / np.sqrt(n)

    rows = []
    for j in range(k):
        col = dfb[:, j]
        top_idx = int(np.argmax(np.abs(col)))
        rows.append([
            predictor_names[j],
            f"{col[top_idx]:.4f}",
            f"row {top_idx + 1}",
        ])

    n_flagged = int(np.sum(np.abs(dfb) > threshold))
    blocks = [
        table("DFBETAs (most influential per predictor)",
              [{"name": "Predictor", "type": "str"},
               {"name": "Max |DFBETA|", "type": "str"},
               {"name": "At row", "type": "str"}],
              rows),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Threshold (2/√n)", f"{threshold:.4f}"],
               ["Flagged observations", f"{n_flagged} / {n * k}"]],
              footnote="DFBETA measures the standardized change in each coefficient when an observation is removed."),
    ]
    if n_flagged:
        blocks.append(warning(f"{n_flagged} DFBETA value(s) exceed the threshold — check these observations."))
    else:
        blocks.append(success("No influential observations detected by DFBETA."))

    fig = go.Figure()
    for j in range(k):
        fig.add_trace(go.Scatter(
            x=np.arange(n), y=dfb[:, j], mode="markers",
            name=predictor_names[j], marker=dict(size=5, opacity=0.7)))
    fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756")
    fig.add_hline(y=-threshold, line_dash="dash", line_color="#E45756")
    fig.update_layout(template="plotly_dark", height=400, xaxis_title="Row",
                      yaxis_title="DFBETA")
    blocks.append(figure("DFBETAs", fig))
    syntax = f"REGRESSION /VARIABLES={dv} /DEPENDENT={' '.join(predictors)} /DIAG=DFBETAS."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no observation is influential on the coefficients} \quad \text{vs} \quad H_1: \text{at least one is}"),
        step(2, "Compute DFBETAS for each observation and coefficient",
             r"DFBETAS_{ij} = \frac{\hat{\beta}_j - \hat{\beta}_{j(i)}}{SE(\hat{\beta}_{j(i)})}",
             subresult=f"n = {n} observations, p = {k} parameters."),
        step(3, "Inspect the largest absolute DFBETA per coefficient",
             table={"columns": ["Predictor", "Max |DFBETA|", "At row"],
                    "data": [[str(r[0]), str(r[1]), str(r[2])] for r in rows]}),
        step(4, "Apply the threshold",
             rf"|DFBETAS_{{ij}}| > \frac{{2}}{{\sqrt{{n}}}} = \frac{{2}}{{\sqrt{{{n}}}}} = {threshold:.4f}",
             subresult=f"{n_flagged} of {n * k} values exceed the threshold."),
        step(5, "Decision",
             (rf"{n_flagged} DFBETA value(s) exceed the threshold \rightarrow \text{{review those observations.}}"
              if n_flagged else
              r"\text{No value exceeds } 2/\sqrt{n} \rightarrow \text{no influential observations.}")),
    ]
    return result("dfbetas", "DFBETAs (Influential Points)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# MAUCHLY'S TEST OF SPHERICITY
# =========================

def mauchly_sphericity(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 3:
        raise ValueError("Mauchly's test requires at least 3 repeated-measures columns.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy(dtype=float)
    n, p = data.shape
    if n < 2:
        raise ValueError("Need at least 2 subjects.")

    means = data.mean(axis=1, keepdims=True)
    centered = data - means
    S = np.cov(centered, rowvar=False, ddof=1)

    W = np.linalg.det(S) / (np.trace(S) / p) ** p
    chi2 = -(n - 1) * (p * np.log(np.trace(S) / p) - np.log(max(np.linalg.det(S), 1e-300)))
    df_m = p * (p - 1) * (p + 1) / 6 - 1
    p_m = 1 - sps.chi2.cdf(chi2, df_m) if df_m > 0 else 1.0

    eps_lower = 0.5 * (np.sqrt((p - 1) ** 2 + 4) - (p - 1))
    eps_greenhouse = max(eps_lower, (np.trace(S) ** 2) / (p * np.trace(S @ S))) if np.trace(S @ S) > 0 else 1.0
    eps_greenhouse = min(1.0, max(eps_lower, eps_greenhouse))

    blocks = [
        table("Mauchly's Test of Sphericity",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [
                  ["W (sphericity)", f"{W:.6f}"],
                  ["χ²", f"{chi2:.4f}"],
                  ["df", f"{df_m:.0f}"],
                  ["p-value", format_p_value(p_m)],
                  ["Greenhouse-Geisser ε", f"{eps_greenhouse:.4f}"],
              ]),
    ]
    if p_m < alpha:
        blocks.append(warning(
            f"Sphericity violated (p = {format_p_value(p_m)}). "
            "Use Greenhouse-Geisser or Huynh-Feldt corrected degrees of freedom."))
    else:
        blocks.append(success(
            f"Sphericity assumed (p = {format_p_value(p_m)}). No correction needed."))

    syntax = f"GLM {' '.join(variables)} /METHOD=SSTYPE(3) /PRINT=SPHERICITY."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the repeated-measures covariance is spherical} \quad \text{vs} \quad H_1: \text{sphericity is violated}"),
        step(2, "Compute the within-subject covariance and Mauchly's W",
             r"W = \frac{|S|}{(\operatorname{tr}(S)/p)^{p}}",
             subresult=f"n = {n} subjects, p = {p} repeated measures."),
        step(3, "Form the chi-square statistic",
             rf"\chi^2 = -(n-1)\left[p\ln\left(\frac{{\operatorname{{tr}}(S)}}{{p}}\right) - \ln|S|\right] = {chi2:.4f}"),
        step(4, "Degrees of freedom and p-value",
             rf"df = \frac{{p(p-1)(p+1)}}{{6}} - 1 = {df_m:.0f}, \qquad p = {p_m:.6f}"),
        step(5, "Greenhouse-Geisser epsilon",
             rf"\varepsilon = {eps_greenhouse:.4f}, \qquad \varepsilon_{{\min}} = {eps_lower:.4f}"),
        step(6, "Decision",
             (rf"p = {p_m:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (use corrected df).}}" if p_m < alpha
              else rf"p = {p_m:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (sphericity assumed).}}")),
    ]
    return result("mauchly_sphericity", "Mauchly's Test of Sphericity", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# ROBUST OUTLIER DETECTION (MCD)
# =========================

def robust_outliers_mcd(df, dataset_id, variables, alpha: float = 0.05, **_):
    from sklearn.covariance import MinCovDet

    if not variables or len(variables) < 2:
        raise ValueError("MCD outlier detection needs at least 2 numeric variables.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(variables) + 1:
        raise ValueError("Need more observations than variables.")
    data = sub.to_numpy(dtype=float)
    n, p = data.shape

    mcd = MinCovDet(support_fraction=0.75, random_state=42)
    mcd.fit(data)
    mahal_raw = mcd.mahalanobis(data)
    threshold = sps.chi2.ppf(1 - alpha, df=p)
    flags = mahal_raw > threshold
    n_outliers = int(np.sum(flags))

    rows = []
    outlier_idx = np.where(flags)[0]
    if len(outlier_idx) > 0:
        top = outlier_idx[np.argsort(mahal_raw[outlier_idx])[::-1][:15]]
        for i in top:
            rows.append([int(i) + 1, f"{mahal_raw[i]:.3f}", "Yes"])

    blocks = [
        table("Robust Mahalanobis Distances (MCD)",
              [{"name": "Row", "type": "int"},
               {"name": "Robust Mahalanobis", "type": "float", "format": ".3f"},
               {"name": "Outlier", "type": "str"}],
              rows[:15] if rows else [["—", "—", "No outliers detected"]],
              footnote=f"Threshold: χ²({p}, {1-alpha:.0%}) = {threshold:.3f}"),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Variables", f"{p}"],
               ["Observations", f"{n}"],
               ["Outliers detected", f"{n_outliers}"],
               ["Proportion", f"{n_outliers/n:.1%}"]]),
    ]
    if n_outliers:
        blocks.append(warning(f"{n_outliers} multivariate outlier(s) detected (α = {alpha})."))
    else:
        blocks.append(success("No multivariate outliers detected."))

    fig = go.Figure()
    colors = ["#E45756" if flags[i] else "#4C78A8" for i in range(n)]
    fig.add_trace(go.Scatter(x=np.arange(n), y=mahal_raw, mode="markers",
                             marker=dict(color=colors, size=5)))
    fig.add_hline(y=threshold, line_dash="dash", line_color="#E45756",
                  annotation_text=f"χ²({p}) = {threshold:.2f}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                      yaxis_title="Robust Mahalanobis distance")
    blocks.append(figure("Robust Mahalanobis distances", fig))
    syntax = f"ROBUST /VARIABLES={' '.join(variables)} /OUTLIER=MCD."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{there are no multivariate outliers} \quad \text{vs} \quad H_1: \text{at least one exists}"),
        step(2, "Estimate a robust center and covariance with the MCD",
             r"\text{Minimum covariance determinant: the } h = \lfloor 0.75n \rfloor \text{ subset minimising } |\Sigma|",
             subresult=f"n = {n} observations, p = {p} variables."),
        step(3, "Compute the robust squared Mahalanobis distance for each row",
             r"D_i^2 = (x_i - \hat{\mu}_{MCD})^{T}\hat{\Sigma}_{MCD}^{-1}(x_i - \hat{\mu}_{MCD})"),
        step(4, "Apply the chi-square threshold",
             rf"D_i^2 > \chi^2_{{{p},\,{1 - alpha:.2f}}} = {threshold:.3f}",
             subresult=f"{n_outliers} of {n} observations are flagged."),
        step(5, "Flagged observations",
             table={"columns": ["Row", "Robust Mahalanobis", "Outlier"],
                    "data": [[str(r[0]), str(r[1]), str(r[2])] for r in rows[:15]] if rows
                    else [["—", "—", "No outliers detected"]]}),
        step(6, "Decision",
             (rf"{n_outliers} outlier(s) detected \rightarrow \text{{inspect them before modelling.}}"
              if n_outliers else
              r"\text{No observation exceeds the threshold } \rightarrow \text{no multivariate outliers.}")),
    ]
    return result("robust_outliers_mcd", "Robust Outlier Detection (MCD)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)

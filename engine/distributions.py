"""Distribution explorer — desktop port of features/distributions.py.

Pure compute module: every function takes plain parameters and returns
JSON-able dicts (plotly figures keep ``template="plotly_dark"``). No ``st.*``
calls, no I/O. The HTTP layer lives in ``routers/distributions.py``.
"""

from __future__ import annotations

import re

import numpy as np
import plotly.graph_objects as go
from scipy import stats as sp_stats
from scipy.special import gammaln

BLUE = "#4C78A8"
RED = "#E45756"
GREEN = "#54A24B"


def _fig(fig: go.Figure) -> dict:
    """JSON-safe plotly dict (numpy types converted)."""
    return fig.to_plotly_json()


def _mv(value) -> str:
    """Format a moment value for display ('—' when undefined)."""
    if value is None:
        return "—"
    v = float(value)
    if not np.isfinite(v):
        return "—"
    return f"{v:.4f}"


def _metrics(mean=None, variance=None, skewness=None, kurtosis=None) -> list:
    return [
        {"label": "Mean", "value": _mv(mean)},
        {"label": "Variance", "value": _mv(variance)},
        {"label": "Skewness", "value": _mv(skewness)},
        {"label": "Kurtosis", "value": _mv(kurtosis)},
    ]


def _pmf_bars(x, y, x_title="k", y_title="P(X = k)", height=350, dtick=None, width=0.7):
    fig = go.Figure(go.Bar(x=x, y=y, marker_color=BLUE, width=width))
    fig.update_xaxes(tickformat=".0f", dtick=dtick or 1)
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title=x_title,
        yaxis_title=y_title,
    )
    return fig


def _pdf_line(
    x,
    pdf,
    x_title="x",
    y_title="f(x)",
    height=350,
    hovertmpl="x=%{x:.2f}<br>f(x)=%{y:.4f}<extra></extra>",
):
    fig = go.Figure(
        go.Scatter(
            x=x,
            y=pdf,
            mode="lines",
            line=dict(color=BLUE, width=2.5),
            name="PDF",
            hovertemplate=hovertmpl,
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title=x_title,
        yaxis_title=y_title,
    )
    return fig


# =====================================================================
# DISCRETE DISTRIBUTIONS
# =====================================================================


def _bernoulli(params):
    p = float(params.get("p", 0.5))
    x = np.array([0, 1])
    pmf = sp_stats.bernoulli.pmf(x, p)
    fig = go.Figure(go.Bar(x=x, y=pmf, marker_color=BLUE, width=0.4))
    fig.update_xaxes(tickformat=".0f", dtick=1)
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=300,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="x",
        yaxis_title="P(X = x)",
    )
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=p,
            variance=p * (1 - p),
            skewness=(1 - 2 * p) / np.sqrt(p * (1 - p)),
            kurtosis=(1 - 6 * p * (1 - p)) / (p * (1 - p)),
        ),
        "interpretation": (
            f"A single trial with success probability **p = {p:.2f}**. "
            "Models binary outcomes like coin flips, treatment success/failure."
        ),
        "applications": [
            "Coin flips",
            "Treatment success/failure",
            "A/B test outcomes",
            "Binary classification",
        ],
        "associated_tests": [
            "Binomial test",
            "One-sample proportion test",
            "Z-test for proportions",
            "Logistic regression",
        ],
    }


def _binomial(params):
    n = int(params.get("n", 20))
    p = float(params.get("p", 0.3))
    dist = sp_stats.binom(n, p)
    x = np.arange(0, n + 1)
    pmf = dist.pmf(x)
    fig = _pmf_bars(
        x,
        pmf,
        x_title="k (Number of Successes)",
        y_title="P(X = k)",
        height=350,
        dtick=max(1, n // 10),
    )
    mu = n * p
    var = n * p * (1 - p)
    skew = (1 - 2 * p) / np.sqrt(var) if var > 0 else 0
    kurt = (1 - 6 * p * (1 - p)) / var if var > 0 else 0
    if n > 20:
        shape_note = "Approaches normality as n increases."
    elif abs(p - 0.5) > 0.2:
        shape_note = "For small n, the distribution is skewed."
    else:
        shape_note = "Symmetric when p ≈ 0.5."
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=var, skewness=skew, kurtosis=kurt),
        "interpretation": (
            f"Sum of **n = {n}** independent Bernoulli trials with success "
            f"probability **p = {p:.2f}**. Mean = {mu:.2f}, Variance = {var:.2f}. "
            f"{shape_note}"
        ),
        "applications": [
            "Number of heads in coin flips",
            "Number of defective items in batch",
            "Survey yes/no counts",
            "Clinical trial success counts",
        ],
        "associated_tests": [
            "Binomial test",
            "One-sample proportion z-test",
            "Chi-square goodness-of-fit",
            "Logistic regression",
        ],
    }


def _poisson(params):
    lam = float(params.get("lam", 3.0))
    dist = sp_stats.poisson(lam)
    x_max = int(lam + 5 * np.sqrt(lam)) + 5
    x = np.arange(0, x_max + 1)
    pmf = dist.pmf(x)
    fig = _pmf_bars(
        x,
        pmf,
        x_title="k (Count)",
        y_title="P(X = k)",
        height=350,
        dtick=max(1, x_max // 10),
    )
    normal_note = ""
    if lam >= 10:
        normal_note = (
            " The distribution approximates a Normal(λ, λ) due to the "
            "Central Limit Theorem."
        )
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=lam,
            variance=lam,
            skewness=1 / np.sqrt(lam),
            kurtosis=1 / lam if lam > 0 else 0,
        ),
        "interpretation": (
            f"Models the count of rare events over a fixed interval with rate "
            f"**λ = {lam:.1f}**. Mean = Variance = {lam:.1f}.{normal_note}"
        ),
        "applications": [
            "Number of ER arrivals per hour",
            "Defects per unit area",
            "Website visits per minute",
            "Insurance claims per period",
        ],
        "associated_tests": [
            "Chi-square goodness-of-fit",
            "Poisson regression",
            "Rare event hypothesis tests",
            "CUSUM charts",
        ],
    }


def _geometric(params):
    p = float(params.get("p", 0.2))
    x_max = int(np.ceil(5 / p)) + 1
    x = np.arange(1, x_max + 1)
    pmf = sp_stats.geom.pmf(x, p)
    fig = _pmf_bars(
        x,
        pmf,
        x_title="k (Trial of First Success)",
        y_title="P(X = k)",
        height=350,
        dtick=max(1, x_max // 10),
    )
    mu = 1 / p
    var = (1 - p) / (p**2)
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=mu,
            variance=var,
            skewness=(2 - p) / np.sqrt(1 - p),
            kurtosis=6 + (p**2) / (1 - p),
        ),
        "interpretation": (
            f"Models the number of trials needed for the **first success** with "
            f"success probability **p = {p:.2f}**. Mean = {mu:.1f} trials. The "
            "distribution is right-skewed — most successes occur early, but "
            "occasional long waits inflate the mean."
        ),
        "applications": [
            "Number of coin flips to get heads",
            "Number of calls until a sale",
            "Number of attempts until system failure",
            "Waiting times (discrete)",
        ],
        "associated_tests": [
            "Geometric regression",
            "Survival analysis (discrete)",
            "Negative binomial regression",
        ],
    }


def _negbinom(params):
    r = int(params.get("r", 5))
    p = float(params.get("p", 0.3))
    x_max = int(sp_stats.nbinom.ppf(0.995, r, p)) + 5
    x = np.arange(0, x_max + 1)
    pmf = sp_stats.nbinom.pmf(x, r, p)
    fig = _pmf_bars(
        x,
        pmf,
        x_title="k (Failures)",
        y_title="P(X = k)",
        height=350,
        dtick=max(1, x_max // 10),
    )
    mu = r * (1 - p) / p
    var = r * (1 - p) / (p**2)
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=mu,
            variance=var,
            skewness=(2 - p) / np.sqrt(r * (1 - p)),
            kurtosis=6 / r + (p**2) / (r * (1 - p)),
        ),
        "interpretation": (
            f"Models the number of **failures** before **r = {r}** successes "
            f"with success probability **p = {p:.2f}**. Mean = {mu:.1f} "
            f"failures, Variance = {var:.1f}. The variance exceeds the mean, "
            "making this suitable for **overdispersed** count data."
        ),
        "applications": [
            "Overdispersed count data",
            "Epidemiology (disease clusters)",
            "Insurance claim counts",
            "Ecology (species abundance)",
        ],
        "associated_tests": [
            "Negative binomial regression",
            "Quasi-Poisson models",
            "Zero-inflated models",
        ],
    }


def _hypergeom(params):
    N = int(params.get("N", 50))
    K = int(params.get("K", 20))
    n = int(params.get("n", 10))
    K = min(K, N)
    n = min(n, N)
    dist = sp_stats.hypergeom(N, K, n)
    x = np.arange(max(0, n - (N - K)), min(n, K) + 1)
    pmf = dist.pmf(x)
    fig = _pmf_bars(
        x,
        pmf,
        x_title="k (Successes in Sample)",
        y_title="P(X = k)",
        height=350,
        dtick=1,
    )
    mu = n * K / N
    var = n * K / N * (1 - K / N) * (N - n) / (N - 1)
    skew = (
        ((N - 2 * K) * (N - 2 * n) / (N - 2))
        * np.sqrt((N - 1) / (n * K * (N - K) * (N - n)))
        if var > 0
        else 0
    )
    kurt = (
        3
        + (N - 2 * n) * (N - 2 * K) * (2 * N - n - K - 2) / (n * K * (N - K) * (N - n))
        - 6 / (N - 1)
        if var > 0
        else 0
    )
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=var, skewness=skew, kurtosis=kurt),
        "interpretation": (
            f"Sampling **n = {n}** items from a population of **N = {N}** "
            f"containing **K = {K}** successes, **without replacement**. Unlike "
            "the binomial distribution, trials are **dependent** — each draw "
            "changes the composition of the remaining population. The finite "
            f"population correction factor {((N - n) / (N - 1)):.3f} shrinks "
            "the variance."
        ),
        "applications": [
            "Sampling without replacement",
            "Quality control (defect counting)",
            "Lottery odds",
            "Survey sampling from finite populations",
        ],
        "associated_tests": [
            "Fisher's exact test",
            "Hypergeometric test (enrichment analysis)",
            "Gene set enrichment analysis",
        ],
    }


def _discrete_uniform(params):
    a = int(params.get("a", 1))
    b = int(params.get("b", 6))
    if b <= a:
        b = a + 1
    x = np.arange(a, b + 1)
    pmf = np.full_like(x, 1 / len(x), dtype=float)
    fig = go.Figure(go.Bar(x=x, y=pmf, marker_color=BLUE, width=0.7))
    fig.update_xaxes(tickformat=".0f", dtick=1)
    fig.update_yaxes(tickformat=".2f", range=[0, max(pmf) * 1.3])
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="k",
        yaxis_title="P(X = k)",
    )
    n_vals = len(x)
    mu = (a + b) / 2
    var = ((b - a + 1) ** 2 - 1) / 12
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=mu,
            variance=var,
            skewness=0,
            kurtosis=-6 * (n_vals**2 + 1) / (5 * (n_vals**2 - 1)),
        ),
        "interpretation": (
            f"All **{n_vals}** outcomes between {a} and {b} are equally likely. "
            f"Each has probability **{1/n_vals:.3f}**. This is the simplest "
            "discrete distribution, representing pure randomness with no bias."
        ),
        "applications": [
            "Fair dice rolls",
            "Random number generation",
            "Lottery number selection",
            "Baseline comparison distribution",
        ],
        "associated_tests": [
            "Chi-square goodness-of-fit",
            "Runs test for randomness",
        ],
    }


# =====================================================================
# CONTINUOUS DISTRIBUTIONS
# =====================================================================


def _normal(params):
    mu = float(params.get("mu", 0.0))
    sigma = float(params.get("sigma", 1.0))
    x = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 500)
    pdf = sp_stats.norm.pdf(x, mu, sigma)
    fig = _pdf_line(x, pdf)
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=sigma**2, skewness=0, kurtosis=0),
        "interpretation": (
            f"The bell curve with mean **μ = {mu:.2f}** and standard deviation "
            f"**σ = {sigma:.2f}**. Symmetric about μ. ~68% of data within μ±σ, "
            "~95% within μ±2σ, ~99.7% within μ±3σ (Empirical Rule)."
        ),
        "applications": [
            "Biological measurements",
            "Measurement error",
            "Sampling distributions (CLT)",
            "IQ scores, heights, blood pressure",
        ],
        "associated_tests": [
            "Z-test",
            "T-test",
            "ANOVA",
            "Linear regression",
            "Paired tests",
        ],
    }


def _std_normal(params):
    z_val = float(params.get("z", 1.96))
    tail = params.get("tail", "Two-tailed")
    x = np.linspace(-4, 4, 500)
    pdf = sp_stats.norm.pdf(x, 0, 1)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf,
            mode="lines",
            line=dict(color=BLUE, width=2.5),
            name="Standard Normal",
        )
    )
    if tail == "Two-tailed":
        mask = (x >= -abs(z_val)) & (x <= abs(z_val))
        label = f"P(|Z| ≤ {abs(z_val):.2f})"
    elif tail == "Left-tailed":
        mask = x <= z_val
        label = f"P(Z ≤ {z_val:.2f})"
    else:
        mask = x >= z_val
        label = f"P(Z ≥ {z_val:.2f})"
    prob = (
        sp_stats.norm.cdf(z_val)
        if tail == "Left-tailed"
        else (
            (1 - sp_stats.norm.cdf(z_val))
            if tail == "Right-tailed"
            else 2 * (1 - sp_stats.norm.cdf(abs(z_val)))
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x[mask],
            y=pdf[mask],
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(228,87,86,0.3)",
            line=dict(width=0),
            name=label,
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="z",
        yaxis_title="f(z)",
    )
    return {
        "figure": fig,
        "metrics": [
            {
                "label": "Cumulative Probability",
                "value": f"{sp_stats.norm.cdf(z_val):.4f}",
            },
            {"label": "P-value (two-tailed)", "value": f"{prob:.4f}"},
        ],
        "interpretation": (
            f"At **z = {z_val:.2f}**, P(Z ≤ z) = {sp_stats.norm.cdf(z_val):.4f}. "
            f"The shaded area represents the {tail.lower()} probability = "
            f"**{prob:.4f}**. z-scores measure distance from the mean in "
            "standard deviation units."
        ),
        "applications": [
            "Hypothesis testing (z-tests)",
            "Confidence intervals",
            "Standardized scores",
            "Effect size interpretation",
        ],
        "associated_tests": [
            "One-sample z-test",
            "Two-sample z-test",
            "Proportion z-test",
        ],
    }


def _t(params):
    df = int(params.get("df", 5))
    x = np.linspace(-5, 5, 500)
    pdf_t = sp_stats.t.pdf(x, df)
    pdf_norm = sp_stats.norm.pdf(x, 0, 1)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf_t,
            mode="lines",
            line=dict(color=BLUE, width=2.5),
            name=f"t (df={df})",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf_norm,
            mode="lines",
            line=dict(color=RED, width=1.5, dash="dash"),
            name="N(0,1)",
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="t",
        yaxis_title="f(t)",
    )
    mu_t = 0 if df > 1 else None
    var_t = df / (df - 2) if df > 2 else None
    kurt_t = 6 / (df - 4) + 3 if df > 4 else None
    if df >= 30:
        note = " The t-distribution closely approximates the standard normal (shown in red dashed line)."
    elif df >= 10:
        note = " The t-distribution approaches the standard normal as df increases."
    else:
        note = " Heavy tails at low df inflate the variance."
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu_t, variance=var_t, skewness=0, kurtosis=kurt_t),
        "moments_note": (
            "Variance is undefined for df ≤ 2; kurtosis for df ≤ 4."
            if var_t is None or kurt_t is None
            else None
        ),
        "interpretation": (
            f"Heavier tails than normal, especially at low **df = {df}**. "
            f"Variance = {df / (df - 2) if df > 2 else 'undefined (df ≤ 2)'}.{note}"
        ),
        "applications": [
            "Small sample inference",
            "Unknown population variance",
            "Linear regression coefficients",
            "Confidence intervals",
        ],
        "associated_tests": [
            "One-sample t-test",
            "Independent t-test",
            "Paired t-test",
            "Regression t-tests",
        ],
    }


def _chi2(params):
    df = int(params.get("df", 5))
    x = np.linspace(0.001, sp_stats.chi2.ppf(0.999, df), 500)
    pdf = sp_stats.chi2.pdf(x, df)
    crit = sp_stats.chi2.ppf(0.95, df)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf,
            mode="lines",
            line=dict(color=BLUE, width=2.5),
            name=f"χ² (df={df})",
        )
    )
    mask = x >= crit
    fig.add_trace(
        go.Scatter(
            x=x[mask],
            y=pdf[mask],
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(228,87,86,0.3)",
            line=dict(width=0),
            name=f"α=0.05 (χ²={crit:.2f})",
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="x",
        yaxis_title="f(x)",
    )
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=df, variance=2 * df, skewness=np.sqrt(8 / df), kurtosis=12 / df + 3
        ),
        "interpretation": (
            f"Sum of **k = {df}** squared independent standard normals. "
            f"Mean = **{df}**, Variance = **{2 * df}**. Right-skewed "
            f"(skewness = {np.sqrt(8 / df):.2f}). The critical value at "
            f"α = 0.05 is **{crit:.2f}**."
        ),
        "applications": [
            "Variance estimation",
            "Goodness-of-fit tests",
            "Contingency tables",
            "Model comparisons (likelihood ratio)",
        ],
        "associated_tests": [
            "Chi-square goodness-of-fit",
            "Chi-square test of independence",
            "Likelihood ratio test",
            "Wald test",
        ],
    }


def _f_dist(params):
    d1 = int(params.get("d1", 5))
    d2 = int(params.get("d2", 20))
    x = np.linspace(0.001, sp_stats.f.ppf(0.995, d1, d2), 500)
    pdf = sp_stats.f.pdf(x, d1, d2)
    fig = _pdf_line(x, pdf, x_title="F", y_title="f(F)")
    mu_f = d2 / (d2 - 2) if d2 > 2 else None
    var_f = (
        2 * d2**2 * (d1 + d2 - 2) / (d1 * (d2 - 2) ** 2 * (d2 - 4)) if d2 > 4 else None
    )
    skew_f = (
        (2 * d1 + d2 - 2)
        * np.sqrt(8 * (d2 - 4))
        / ((d2 - 6) * np.sqrt(d1 * (d1 + d2 - 2)))
        if d2 > 6
        else None
    )
    kurt_f = (
        12
        * (d1 * (5 * d2 - 22) * (d1 + d2 - 2) + (d2 - 4) * (d2 - 2) ** 2)
        / (d1 * (d2 - 6) * (d2 - 8) * (d1 + d2 - 2))
        if d2 > 8
        else None
    )
    note = ""
    if mu_f is None:
        note = "Mean is undefined for d₂ ≤ 2; variance for d₂ ≤ 4; skewness for d₂ ≤ 6; kurtosis for d₂ ≤ 8."
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=mu_f, variance=var_f, skewness=skew_f, kurtosis=kurt_f
        ),
        "moments_note": note or None,
        "interpretation": (
            "Ratio of two independent chi-square variables divided by their "
            f"dfs. Mean ≈ **{_mv(mu_f)}** (approaches 1 as d₂ → ∞). "
            "Right-skewed. Used to compare variances across groups."
        ),
        "applications": [
            "ANOVA (between/within group variance)",
            "Comparing two variances (F-test)",
            "Regression model comparison",
            "Nested model tests",
        ],
        "associated_tests": [
            "One-way ANOVA",
            "Two-way ANOVA",
            "F-test for variance equality",
            "Regression F-test",
        ],
    }


def _exponential(params):
    lam = float(params.get("lam", 1.0))
    theta = float(params.get("theta", 0.0))
    x = np.linspace(theta, sp_stats.expon.ppf(0.995, loc=theta, scale=1 / lam), 500)
    pdf = sp_stats.expon.pdf(x, loc=theta, scale=1 / lam)
    fig = _pdf_line(x, pdf)
    mu = theta + 1 / lam
    var = 1 / (lam**2)
    shift_note = (
        f" Shifted by threshold **θ = {theta:.2f}** (2-parameter exponential)."
        if theta > 0
        else ""
    )
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=var, skewness=2, kurtosis=6),
        "interpretation": (
            f"Models waiting times between Poisson events with rate "
            f"**λ = {lam:.2f}**. Mean = **{mu:.2f}**, Variance = **{var:.2f}**. "
            "The exponential distribution has the **memoryless property**: "
            "P(X > s+t | X > s) = P(X > t). It is the continuous analogue of "
            f"the geometric distribution.{shift_note}"
        ),
        "applications": [
            "Time between radioactive decays",
            "Equipment failure times",
            "Service/waiting times",
            "Survival analysis (constant hazard)",
        ],
        "associated_tests": [
            "Exponential regression",
            "Survival analysis",
            "Hazard rate models",
            "Poisson process tests",
        ],
    }


def _gamma(params):
    shape = float(params.get("k", 2.0))
    scale = float(params.get("scale", 2.0))
    theta = float(params.get("theta", 0.0))
    x = np.linspace(
        theta + 0.001, sp_stats.gamma.ppf(0.995, a=shape, loc=theta, scale=scale), 500
    )
    pdf = sp_stats.gamma.pdf(x, a=shape, loc=theta, scale=scale)
    fig = _pdf_line(x, pdf)
    mu = theta + shape * scale
    var = shape * (scale**2)
    sk = 2 / np.sqrt(shape)
    kurt = 6 / shape + 3
    special = ""
    if abs(shape - 1) < 0.01:
        special = " When k = 1, this reduces to the **Exponential(λ)** distribution."
    if shape > 5:
        special = (
            " For large k, the Gamma distribution approaches a Normal distribution."
        )
    shift_note = (
        f" The distribution is shifted by threshold **θ = {theta:.2f}**."
        if theta > 0
        else ""
    )
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=var, skewness=sk, kurtosis=kurt),
        "interpretation": (
            f"A flexible two-parameter family with shape **k = {shape:.1f}** "
            f"and scale **θ = {scale:.1f}**. Mean = **{mu:.1f}**, Variance = "
            f"**{var:.1f}**. Skewness = {sk:.2f}. The Gamma generalizes the "
            "Exponential (k=1) and Chi-square (k=ν/2, θ=2) distributions."
            f"{special}{shift_note}"
        ),
        "applications": [
            "Waiting times for k events",
            "Insurance claim sizes",
            "Rainfall amounts",
            "Bayesian conjugate prior for λ",
        ],
        "associated_tests": [
            "Gamma regression",
            "Generalized linear models",
            "Survival analysis",
            "Bayesian analysis",
        ],
    }


def _beta(params):
    alpha = float(params.get("alpha", 2.0))
    beta = float(params.get("beta", 2.0))
    x = np.linspace(0.001, 0.999, 500)
    pdf = sp_stats.beta.pdf(x, alpha, beta)
    fig = _pdf_line(x, pdf, hovertmpl="x=%{x:.3f}<br>f(x)=%{y:.3f}<extra></extra>")
    mu = alpha / (alpha + beta)
    var = alpha * beta / ((alpha + beta) ** 2 * (alpha + beta + 1))
    sk = (
        2
        * (beta - alpha)
        * np.sqrt(alpha + beta + 1)
        / ((alpha + beta + 2) * np.sqrt(alpha * beta))
    )
    kurt = (
        6
        * ((alpha - beta) ** 2 * (alpha + beta + 1) - alpha * beta * (alpha + beta + 2))
        / (alpha * beta * (alpha + beta + 2) * (alpha + beta + 3))
    )
    if alpha < beta:
        shape_desc = "left-skewed (α < β)"
    elif alpha > beta:
        shape_desc = "right-skewed (α > β)"
    else:
        shape_desc = "symmetric (α = β)"
    uniform_note = (
        " At α = β = 1, it is the **Uniform(0,1)** distribution."
        if abs(alpha - 1) < 0.1 and abs(beta - 1) < 0.1
        else ""
    )
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=var, skewness=sk, kurtosis=kurt),
        "interpretation": (
            f"Distribution on **[0, 1]** with shape parameters α = **{alpha:.1f}**, "
            f"β = **{beta:.1f}**. The distribution is {shape_desc}. Mean = "
            f"**{mu:.3f}**.{uniform_note} The Beta is the **conjugate prior** "
            "for the Binomial likelihood in Bayesian statistics."
        ),
        "applications": [
            "Bayesian priors (proportions)",
            "Prevalence estimation",
            "Random probabilities",
            "A/B testing (posterior distribution)",
        ],
        "associated_tests": [
            "Bayesian proportion tests",
            "Beta-binomial model",
            "Bayesian A/B testing",
            "Prevalence estimation",
        ],
    }


def _uniform_cont(params):
    a = float(params.get("a", 0.0))
    b = float(params.get("b", 5.0))
    if b <= a:
        b = a + 0.5
    x = np.linspace(a - (b - a) * 0.2, b + (b - a) * 0.2, 500)
    pdf = sp_stats.uniform.pdf(x, a, b - a)
    fig = _pdf_line(x, pdf)
    fig.update_yaxes(tickformat=".2f", range=[-0.1, 1.5 / (b - a)])
    mu = (a + b) / 2
    var = (b - a) ** 2 / 12
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=var, skewness=0, kurtosis=-6 / 5),
        "interpretation": (
            f"All values between **{a:.1f}** and **{b:.1f}** are equally "
            f"likely. The PDF is constant at **{1/(b-a):.4f}**. This "
            "distribution represents **maximum ignorance** — no value is more "
            "likely than any other within the range."
        ),
        "applications": [
            "Random number generation",
            "Non-informative priors",
            "Rounding error models",
            "Baseline distribution",
        ],
        "associated_tests": [
            "Kolmogorov-Smirnov test",
            "Runs test",
            "Goodness-of-fit tests",
        ],
    }


def _lognormal(params):
    mu_ln = float(params.get("mu", 0.0))
    sigma_ln = float(params.get("sigma", 0.5))
    theta = float(params.get("theta", 0.0))
    x_max = sp_stats.lognorm.ppf(0.995, s=sigma_ln, loc=theta, scale=np.exp(mu_ln))
    x = np.linspace(theta + 0.001, x_max, 500)
    pdf = sp_stats.lognorm.pdf(x, s=sigma_ln, loc=theta, scale=np.exp(mu_ln))
    fig = _pdf_line(x, pdf)
    mu_x = theta + np.exp(mu_ln + sigma_ln**2 / 2)
    var_x = (np.exp(sigma_ln**2) - 1) * np.exp(2 * mu_ln + sigma_ln**2)
    sk_ln = (np.exp(sigma_ln**2) + 2) * np.sqrt(np.exp(sigma_ln**2) - 1)
    kurt_ln = (
        np.exp(4 * sigma_ln**2)
        + 2 * np.exp(3 * sigma_ln**2)
        + 3 * np.exp(2 * sigma_ln**2)
        - 3
    )
    shift_note = (
        f" Shifted by threshold **θ = {theta:.2f}** (3-parameter log-normal)."
        if theta > 0
        else ""
    )
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=mu_x, variance=var_x, skewness=sk_ln, kurtosis=kurt_ln
        ),
        "interpretation": (
            "If **ln(X − θ) ~ N(μ, σ²)**, then **X** is log-normal. Positive-only, "
            f"right-skewed. As **σ = {sigma_ln:.2f}** increases, the "
            "distribution becomes more skewed. Important in biology and "
            f"finance where multiplicative effects dominate.{shift_note}"
        ),
        "applications": [
            "Stock prices (geometric Brownian motion)",
            "Biological measurements (concentrations)",
            "Income distributions",
            "Survival times",
        ],
        "associated_tests": [
            "Log-transformed t-tests",
            "Log-normal regression",
            "Survival analysis",
            "Financial modeling",
        ],
    }


def _weibull(params):
    k_w = float(params.get("k", 1.5))
    lam_w = float(params.get("lam", 1.0))
    theta = float(params.get("theta", 0.0))
    x = np.linspace(
        theta + 0.001,
        sp_stats.weibull_min.ppf(0.995, c=k_w, loc=theta, scale=lam_w),
        500,
    )
    pdf = sp_stats.weibull_min.pdf(x, c=k_w, loc=theta, scale=lam_w)
    fig = _pdf_line(x, pdf)
    base_mean = lam_w * np.exp(gammaln(1 + 1 / k_w))
    mu_w = theta + base_mean
    var_w = lam_w**2 * (
        np.exp(gammaln(1 + 2 / k_w)) - np.exp(gammaln(1 + 1 / k_w)) ** 2
    )
    g3 = np.exp(gammaln(1 + 3 / k_w))
    g4 = np.exp(gammaln(1 + 4 / k_w))
    sd_w = np.sqrt(var_w)
    m3 = lam_w**3 * g3 - 3 * base_mean * var_w - base_mean**3
    skew_w = m3 / sd_w**3
    m4 = (
        lam_w**4 * g4
        - 4 * base_mean * lam_w**3 * g3
        + 6 * base_mean**2 * lam_w**2 * np.exp(gammaln(1 + 2 / k_w))
        - 3 * base_mean**4
    )
    kurt_w = m4 / var_w**2 - 3
    if k_w < 1:
        shape_desc = "**decreasing** hazard (infant mortality / early failures)"
    elif abs(k_w - 1) < 0.05:
        shape_desc = "**constant** hazard (equivalent to Exponential distribution)"
    else:
        shape_desc = "**increasing** hazard (wear-out / aging effects)"
    shift_note = (
        f" Shifted by threshold **θ = {theta:.2f}** (3-parameter Weibull)."
        if theta > 0
        else ""
    )
    return {
        "figure": fig,
        "metrics": _metrics(
            mean=mu_w, variance=var_w, skewness=skew_w, kurtosis=kurt_w
        ),
        "interpretation": (
            f"Shape parameter **k = {k_w:.2f}** produces a {shape_desc}. The "
            "Weibull is the only distribution that can model all three hazard "
            "regimes. Originally developed for material strength testing, now "
            f"widely used in survival analysis and reliability engineering.{shift_note}"
        ),
        "applications": [
            "Survival analysis / time-to-event",
            "Reliability engineering",
            "Wind speed modeling",
            "Failure time analysis",
        ],
        "associated_tests": [
            "Cox proportional hazards",
            "Parametric survival models",
            "Weibull regression",
            "Accelerated failure time models",
        ],
    }


def _cauchy(params):
    x0 = float(params.get("x0", 0.0))
    gamma = float(params.get("gamma", 1.0))
    x = np.linspace(x0 - 10 * gamma, x0 + 10 * gamma, 1000)
    pdf = sp_stats.cauchy.pdf(x, loc=x0, scale=gamma)
    pdf_norm = sp_stats.norm.pdf(x, loc=x0, scale=gamma)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf,
            mode="lines",
            line=dict(color=BLUE, width=2.5),
            name="Cauchy",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf_norm,
            mode="lines",
            line=dict(color=RED, width=1.5, dash="dash"),
            name="Normal (same scale)",
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="x",
        yaxis_title="f(x)",
    )
    return {
        "figure": fig,
        "metrics": [],
        "moments_note": (
            "Mean, Variance, Skewness, and Kurtosis are **undefined** for the "
            "Cauchy distribution."
        ),
        "interpretation": (
            "The Cauchy distribution has **no defined mean or variance** — its "
            "tails are so heavy that the integrals diverge. It is the ratio of "
            "two independent standard normals (Z₁/Z₂). The Normal comparison "
            "(red dashed) shows how much heavier the Cauchy tails are. A "
            "classic pathological example in probability theory."
        ),
        "applications": [
            "Physics (resonance behavior)",
            "Ratio distributions",
            "Robustness demonstrations",
            "Heavy-tail modeling",
        ],
        "associated_tests": [
            "Cauchy regression",
            "Ratio of normals tests",
        ],
    }


def _logistic(params):
    mu_l = float(params.get("mu", 0.0))
    s_l = float(params.get("s", 1.0))
    x = np.linspace(mu_l - 6 * s_l, mu_l + 6 * s_l, 500)
    pdf = sp_stats.logistic.pdf(x, loc=mu_l, scale=s_l)
    fig = _pdf_line(x, pdf)
    var_l = (s_l**2) * (np.pi**2) / 3
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu_l, variance=var_l, skewness=0, kurtosis=6 / 5),
        "interpretation": (
            "Similar to the Normal distribution but with **heavier tails** "
            f"(kurtosis = 1.2 vs 0 for Normal). Mean = **{mu_l:.2f}**, "
            f"Variance ≈ **{var_l:.2f}**. The logistic CDF is the **logit "
            "function**, which forms the basis of logistic regression."
        ),
        "applications": [
            "Logistic regression foundation",
            "Population growth models",
            "Item response theory",
            "Chess rating (Elo) systems",
        ],
        "associated_tests": [
            "Logistic regression",
            "Logit models",
            "Binary classification",
            "Proportional odds models",
        ],
    }


def _laplace(params):
    mu = float(params.get("mu", 0.0))
    b = float(params.get("b", 1.0))
    x = np.linspace(mu - 8 * b, mu + 8 * b, 500)
    pdf = sp_stats.laplace.pdf(x, loc=mu, scale=b)
    fig = _pdf_line(x, pdf)
    m, v, s, k = sp_stats.laplace.stats(loc=mu, scale=b, moments="mvsk")
    return {
        "figure": fig,
        "metrics": _metrics(mean=m, variance=v, skewness=s, kurtosis=k),
        "interpretation": (
            f"Also called the **double exponential** distribution: two "
            f"exponentials back-to-back around the location **μ = {mu:.2f}** "
            f"with scale **b = {b:.2f}**. It has a sharp peak at μ and heavier "
            "tails than the Normal distribution, making it robust for "
            "modeling data with occasional large deviations."
        ),
        "applications": [
            "Robust regression (L1 / least absolute deviations)",
            "Laplace mechanism in differential privacy",
            "Financial return modelling",
            "Speech signal compression",
        ],
        "associated_tests": [
            "Median tests",
            "Robust regression",
            "Sign test",
        ],
    }


def _loglogistic(params):
    c = float(params.get("c", 1.5))
    lam = float(params.get("lam", 1.0))
    x = np.linspace(0.001, sp_stats.fisk.ppf(0.995, c, scale=lam), 500)
    pdf = sp_stats.fisk.pdf(x, c, scale=lam)
    fig = _pdf_line(x, pdf)
    m, v, s, k = sp_stats.fisk.stats(c, scale=lam, moments="mvsk")
    return {
        "figure": fig,
        "metrics": _metrics(mean=m, variance=v, skewness=s, kurtosis=k),
        "interpretation": (
            f"The log-logistic distribution (Fisk) has shape **c = {c:.2f}** "
            f"and scale **λ = {lam:.2f}**. Its hazard can increase and then "
            "decrease, making it a flexible survival model for non-monotone "
            "hazard data. For c > 1 the hazard is unimodal (increasing then "
            "decreasing)."
        ),
        "applications": [
            "Survival analysis (non-monotone hazards)",
            "Economics (income distributions)",
            "Hydrology (stream flows)",
            "Pharmacokinetics",
        ],
        "associated_tests": [
            "Log-logistic regression",
            "Accelerated failure time models",
            "Goodness-of-fit tests",
        ],
    }


def _gumbel_min(params):
    mu = float(params.get("mu", 0.0))
    beta = float(params.get("beta", 1.0))
    lo = float(sp_stats.gumbel_l.ppf(0.001, loc=mu, scale=beta))
    hi = float(sp_stats.gumbel_l.ppf(0.999, loc=mu, scale=beta))
    x = np.linspace(lo, hi, 500)
    pdf = sp_stats.gumbel_l.pdf(x, loc=mu, scale=beta)
    fig = _pdf_line(x, pdf)
    m, v, s, k = sp_stats.gumbel_l.stats(loc=mu, scale=beta, moments="mvsk")
    return {
        "figure": fig,
        "metrics": _metrics(mean=m, variance=v, skewness=s, kurtosis=k),
        "interpretation": (
            f"The **smallest extreme value** (Gumbel minimum) distribution "
            f"models the minimum of many independent, identically distributed "
            f"variables. With location **μ = {mu:.2f}** and scale "
            f"**β = {beta:.2f}**, it is left-skewed and used for minimum "
            "lifetimes, weakest-link failure, and drought/frost extremes."
        ),
        "applications": [
            "Minimum lifetime / weakest-link failures",
            "Drought and frost minima",
            "Extreme value analysis",
            "Reliability of series systems",
        ],
        "associated_tests": [
            "Extreme value regression",
            "Reliability analysis",
            "Goodness-of-fit tests",
        ],
    }


def _gumbel_max(params):
    mu = float(params.get("mu", 0.0))
    beta = float(params.get("beta", 1.0))
    lo = float(sp_stats.gumbel_r.ppf(0.001, loc=mu, scale=beta))
    hi = float(sp_stats.gumbel_r.ppf(0.999, loc=mu, scale=beta))
    x = np.linspace(lo, hi, 500)
    pdf = sp_stats.gumbel_r.pdf(x, loc=mu, scale=beta)
    fig = _pdf_line(x, pdf)
    m, v, s, k = sp_stats.gumbel_r.stats(loc=mu, scale=beta, moments="mvsk")
    return {
        "figure": fig,
        "metrics": _metrics(mean=m, variance=v, skewness=s, kurtosis=k),
        "interpretation": (
            f"The **largest extreme value** (Gumbel maximum) distribution "
            f"models the maximum of many independent, identically distributed "
            f"variables. With location **μ = {mu:.2f}** and scale "
            f"**β = {beta:.2f}**, it is right-skewed and used for flood "
            "maxima, maximum wind speeds, and material strength extremes."
        ),
        "applications": [
            "Flood and rainfall maxima",
            "Maximum wind speeds",
            "Material strength (extreme value theory)",
            "Record values",
        ],
        "associated_tests": [
            "Extreme value regression",
            "Gumbel regression",
            "Goodness-of-fit tests",
        ],
    }


def _pareto(params):
    alpha = float(params.get("alpha", 1.5))
    xm = float(params.get("xm", 1.0))
    hi = float(sp_stats.pareto.ppf(0.995, b=alpha, scale=xm))
    x = np.linspace(xm, hi, 500)
    pdf = sp_stats.pareto.pdf(x, b=alpha, scale=xm)
    fig = _pdf_line(x, pdf)
    m, v, s, k = sp_stats.pareto.stats(b=alpha, scale=xm, moments="mvsk")
    return {
        "figure": fig,
        "metrics": _metrics(mean=m, variance=v, skewness=s, kurtosis=k),
        "interpretation": (
            f"The Pareto distribution with shape **α = {alpha:.2f}** and "
            f"minimum **x\u2098 = {xm:.2f}** follows a power-law tail. It models "
            "the '80/20' principle: heavy right tails where extreme values "
            "are far more likely than under an exponential. Mean exists only "
            "for α > 1, variance only for α > 2."
        ),
        "applications": [
            "Income and wealth distributions",
            "City sizes (Zipf's law)",
            "File sizes and network traffic",
            "Insurance claim severities",
        ],
        "associated_tests": [
            "Pareto regression",
            "Extreme value tests",
            "Goodness-of-fit tests",
        ],
    }


def _triang(params):
    a = float(params.get("a", 0.0))
    b = max(float(params.get("b", 5.0)), a + 0.5)
    m_raw = float(params.get("m", 2.5))
    m = min(max(m_raw, a), b)
    c = (m - a) / (b - a)
    x = np.linspace(a, b, 500)
    pdf = sp_stats.triang.pdf(x, c, loc=a, scale=b - a)
    fig = _pdf_line(x, pdf)
    mu, v, s, k = sp_stats.triang.stats(c, loc=a, scale=b - a, moments="mvsk")
    return {
        "figure": fig,
        "metrics": _metrics(mean=mu, variance=v, skewness=s, kurtosis=k),
        "interpretation": (
            f"The triangular distribution spans **[{a:.2f}, {b:.2f}]** with "
            f"mode **m = {m:.2f}**. Defined by lower, upper and most-likely "
            "values, it is the standard tool for expert judgement in risk "
            "analysis when only minimum, maximum and best-guess estimates "
            "are available."
        ),
        "applications": [
            "Project management (PERT estimates)",
            "Risk analysis with expert judgement",
            "Simulation inputs",
            "Rough cost estimation",
        ],
        "associated_tests": [
            "PERT analysis",
            "Monte Carlo simulation",
            "Goodness-of-fit tests",
        ],
    }


# =====================================================================
# REGISTRY
# =====================================================================

DISTRIBUTIONS: dict[str, dict] = {
    "bernoulli": {
        "name": "Bernoulli Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "p",
                "label": "Success Probability (p)",
                "min": 0.01,
                "max": 0.99,
                "step": 0.01,
                "default": 0.5,
            },
        ],
        "formula": r"\begin{gathered} P(X = x) = p^x (1-p)^{1-x} \\ x \in \{0, 1\} \end{gathered}",
        "plot": _bernoulli,
    },
    "binomial": {
        "name": "Binomial Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "n",
                "label": "Number of Trials (n)",
                "min": 1,
                "max": 100,
                "step": 1,
                "default": 20,
                "int": True,
            },
            {
                "name": "p",
                "label": "Success Probability (p)",
                "min": 0.01,
                "max": 0.99,
                "step": 0.01,
                "default": 0.3,
            },
        ],
        "formula": r"\begin{gathered} P(X = k) = \binom{n}{k} p^k (1-p)^{n-k} \\ k = 0, 1, \ldots, n \end{gathered}",
        "plot": _binomial,
    },
    "poisson": {
        "name": "Poisson Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "lam",
                "label": "Rate (λ)",
                "min": 0.1,
                "max": 20.0,
                "step": 0.1,
                "default": 3.0,
            },
        ],
        "formula": r"\begin{gathered} P(X = k) = \frac{\lambda^k e^{-\lambda}}{k!} \\ k = 0, 1, 2, \ldots \end{gathered}",
        "plot": _poisson,
    },
    "geometric": {
        "name": "Geometric Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "p",
                "label": "Success Probability (p)",
                "min": 0.01,
                "max": 0.99,
                "step": 0.01,
                "default": 0.2,
            },
        ],
        "formula": r"\begin{gathered} P(X = k) = (1-p)^{k-1} p \\ k = 1, 2, 3, \ldots \end{gathered}",
        "plot": _geometric,
    },
    "negbinom": {
        "name": "Negative Binomial Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "r",
                "label": "Number of Successes (r)",
                "min": 1,
                "max": 30,
                "step": 1,
                "default": 5,
                "int": True,
            },
            {
                "name": "p",
                "label": "Success Probability (p)",
                "min": 0.01,
                "max": 0.99,
                "step": 0.01,
                "default": 0.3,
            },
        ],
        "formula": r"\begin{gathered} P(X = k) = \binom{k+r-1}{r-1} p^r (1-p)^k \\ k = 0, 1, 2, \ldots \end{gathered}",
        "plot": _negbinom,
    },
    "hypergeom": {
        "name": "Hypergeometric Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "N",
                "label": "Population Size (N)",
                "min": 10,
                "max": 500,
                "step": 1,
                "default": 50,
                "int": True,
            },
            {
                "name": "K",
                "label": "Successes in Population (K)",
                "min": 1,
                "max": 500,
                "step": 1,
                "default": 20,
                "int": True,
            },
            {
                "name": "n",
                "label": "Sample Size (n)",
                "min": 1,
                "max": 500,
                "step": 1,
                "default": 10,
                "int": True,
            },
        ],
        "formula": r"P(X = k) = \frac{\binom{K}{k}\binom{N-K}{n-k}}{\binom{N}{n}}",
        "plot": _hypergeom,
    },
    "discrete_uniform": {
        "name": "Discrete Uniform Distribution",
        "type": "Discrete",
        "params": [
            {
                "name": "a",
                "label": "Minimum (a)",
                "min": 0,
                "max": 20,
                "step": 1,
                "default": 1,
                "int": True,
            },
            {
                "name": "b",
                "label": "Maximum (b)",
                "min": 1,
                "max": 30,
                "step": 1,
                "default": 6,
                "int": True,
            },
        ],
        "formula": r"\begin{gathered} P(X = k) = \frac{1}{b - a + 1} \\ k = a, a+1, \ldots, b \end{gathered}",
        "plot": _discrete_uniform,
    },
    "normal": {
        "name": "Normal Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "mu",
                "label": "Mean (μ)",
                "min": -10.0,
                "max": 10.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "sigma",
                "label": "Standard Deviation (σ)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
        ],
        "formula": r"f(x) = \frac{1}{\sigma\sqrt{2\pi}} \exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)",
        "plot": _normal,
    },
    "std_normal": {
        "name": "Standard Normal Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "z",
                "label": "z-score",
                "min": -4.0,
                "max": 4.0,
                "step": 0.01,
                "default": 1.96,
            },
            {
                "name": "tail",
                "label": "Tail",
                "kind": "select",
                "options": ["Two-tailed", "Left-tailed", "Right-tailed"],
                "default": "Two-tailed",
            },
        ],
        "formula": r"f(z) = \frac{1}{\sqrt{2\pi}} e^{-z^2/2}",
        "plot": _std_normal,
    },
    "t": {
        "name": "Student's t-Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "df",
                "label": "Degrees of Freedom (ν)",
                "min": 1,
                "max": 100,
                "step": 1,
                "default": 5,
                "int": True,
            },
        ],
        "formula": r"f(t) = \frac{\Gamma(\frac{\nu+1}{2})}{\sqrt{\nu\pi}\,\Gamma(\frac{\nu}{2})} \left(1+\frac{t^2}{\nu}\right)^{-\frac{\nu+1}{2}}",
        "plot": _t,
    },
    "chi2": {
        "name": "Chi-Square Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "df",
                "label": "Degrees of Freedom (k)",
                "min": 1,
                "max": 50,
                "step": 1,
                "default": 5,
                "int": True,
            },
        ],
        "formula": r"\begin{gathered} f(x; k) = \frac{x^{k/2-1} e^{-x/2}}{2^{k/2} \Gamma(k/2)} \\ x > 0 \end{gathered}",
        "plot": _chi2,
    },
    "f": {
        "name": "F-Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "d1",
                "label": "Numerator df (d₁)",
                "min": 1,
                "max": 50,
                "step": 1,
                "default": 5,
                "int": True,
            },
            {
                "name": "d2",
                "label": "Denominator df (d₂)",
                "min": 1,
                "max": 100,
                "step": 1,
                "default": 20,
                "int": True,
            },
        ],
        "formula": r"f(x; d_1, d_2) = \frac{\sqrt{\frac{(d_1 x)^{d_1} d_2^{d_2}}{(d_1 x + d_2)^{d_1+d_2}}}}{x\,B\!\left(\frac{d_1}{2}, \frac{d_2}{2}\right)}",
        "plot": _f_dist,
    },
    "exponential": {
        "name": "Exponential Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "lam",
                "label": "Rate (λ)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
            {
                "name": "theta",
                "label": "Threshold (θ)",
                "min": 0.0,
                "max": 5.0,
                "step": 0.05,
                "default": 0.0,
            },
        ],
        "formula": r"\begin{gathered} f(x) = \lambda e^{-\lambda (x-\theta)} \\ x \geq \theta \end{gathered}",
        "plot": _exponential,
    },
    "gamma": {
        "name": "Gamma Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "k",
                "label": "Shape (k)",
                "min": 0.5,
                "max": 10.0,
                "step": 0.1,
                "default": 2.0,
            },
            {
                "name": "scale",
                "label": "Scale (θ)",
                "min": 0.5,
                "max": 5.0,
                "step": 0.1,
                "default": 2.0,
            },
            {
                "name": "theta",
                "label": "Threshold",
                "min": 0.0,
                "max": 5.0,
                "step": 0.05,
                "default": 0.0,
            },
        ],
        "formula": r"\begin{gathered} f(x; k, \theta) = \frac{(x-\tau)^{k-1} e^{-(x-\tau)/\theta}}{\theta^k \Gamma(k)} \\ x > \tau \end{gathered}",
        "plot": _gamma,
    },
    "beta": {
        "name": "Beta Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "alpha",
                "label": "α (alpha)",
                "min": 0.1,
                "max": 10.0,
                "step": 0.1,
                "default": 2.0,
            },
            {
                "name": "beta",
                "label": "β (beta)",
                "min": 0.1,
                "max": 10.0,
                "step": 0.1,
                "default": 2.0,
            },
        ],
        "formula": r"\begin{gathered} f(x; \alpha, \beta) = \frac{x^{\alpha-1}(1-x)^{\beta-1}}{B(\alpha, \beta)} \\ 0 \leq x \leq 1 \end{gathered}",
        "plot": _beta,
    },
    "uniform_cont": {
        "name": "Continuous Uniform Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "a",
                "label": "Minimum (a)",
                "min": -10.0,
                "max": 10.0,
                "step": 0.5,
                "default": 0.0,
            },
            {
                "name": "b",
                "label": "Maximum (b)",
                "min": -9.5,
                "max": 10.0,
                "step": 0.5,
                "default": 5.0,
            },
        ],
        "formula": r"\begin{gathered} f(x) = \frac{1}{b - a} \\ a \leq x \leq b \end{gathered}",
        "plot": _uniform_cont,
    },
    "lognormal": {
        "name": "Log-Normal Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "mu",
                "label": "μ (log-scale)",
                "min": -2.0,
                "max": 4.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "sigma",
                "label": "σ (log-scale)",
                "min": 0.1,
                "max": 2.0,
                "step": 0.05,
                "default": 0.5,
            },
            {
                "name": "theta",
                "label": "Threshold (θ)",
                "min": 0.0,
                "max": 5.0,
                "step": 0.05,
                "default": 0.0,
            },
        ],
        "formula": r"\begin{gathered} f(x) = \frac{1}{(x-\theta)\sigma\sqrt{2\pi}} \exp\left(-\frac{(\ln (x-\theta) - \mu)^2}{2\sigma^2}\right) \\ x > \theta \end{gathered}",
        "plot": _lognormal,
    },
    "weibull": {
        "name": "Weibull Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "k",
                "label": "Shape (k)",
                "min": 0.3,
                "max": 5.0,
                "step": 0.05,
                "default": 1.5,
            },
            {
                "name": "lam",
                "label": "Scale (λ)",
                "min": 0.5,
                "max": 5.0,
                "step": 0.1,
                "default": 1.0,
            },
            {
                "name": "theta",
                "label": "Threshold (θ)",
                "min": 0.0,
                "max": 5.0,
                "step": 0.05,
                "default": 0.0,
            },
        ],
        "formula": r"\begin{gathered} f(x; k, \lambda) = \frac{k}{\lambda}\left(\frac{x-\theta}{\lambda}\right)^{k-1} e^{-((x-\theta)/\lambda)^k} \\ x \geq \theta \end{gathered}",
        "plot": _weibull,
    },
    "cauchy": {
        "name": "Cauchy Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "x0",
                "label": "Location (x₀)",
                "min": -5.0,
                "max": 5.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "gamma",
                "label": "Scale (γ)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
        ],
        "formula": r"f(x; x_0, \gamma) = \frac{1}{\pi\gamma\left[1 + \left(\frac{x - x_0}{\gamma}\right)^2\right]}",
        "plot": _cauchy,
    },
    "logistic": {
        "name": "Logistic Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "mu",
                "label": "Location (μ)",
                "min": -10.0,
                "max": 10.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "s",
                "label": "Scale (s)",
                "min": 0.2,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
        ],
        "formula": r"f(x; \mu, s) = \frac{e^{-(x-\mu)/s}}{s\left(1 + e^{-(x-\mu)/s}\right)^2}",
        "plot": _logistic,
    },
    "laplace": {
        "name": "Laplace Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "mu",
                "label": "Location (μ)",
                "min": -5.0,
                "max": 5.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "b",
                "label": "Scale (b)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
        ],
        "formula": r"f(x) = \frac{1}{2b}\exp\left(-\frac{|x-\mu|}{b}\right)",
        "plot": _laplace,
    },
    "loglogistic": {
        "name": "Log-Logistic Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "c",
                "label": "Shape (c)",
                "min": 0.2,
                "max": 5.0,
                "step": 0.1,
                "default": 1.5,
            },
            {
                "name": "lam",
                "label": "Scale (λ)",
                "min": 0.5,
                "max": 5.0,
                "step": 0.1,
                "default": 1.0,
            },
        ],
        "formula": r"\begin{gathered} f(x) = \frac{(c/\lambda)(x/\lambda)^{c-1}}{\left(1+(x/\lambda)^c\right)^2} \\ x > 0 \end{gathered}",
        "plot": _loglogistic,
    },
    "gumbel_min": {
        "name": "Smallest Extreme Value Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "mu",
                "label": "Location (μ)",
                "min": -5.0,
                "max": 5.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "beta",
                "label": "Scale (β)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
        ],
        "formula": r"f(x) = \frac{1}{\beta}e^{(x-\mu)/\beta}e^{-e^{(x-\mu)/\beta}}",
        "plot": _gumbel_min,
    },
    "gumbel_max": {
        "name": "Largest Extreme Value Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "mu",
                "label": "Location (μ)",
                "min": -5.0,
                "max": 5.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "beta",
                "label": "Scale (β)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.05,
                "default": 1.0,
            },
        ],
        "formula": r"f(x) = \frac{1}{\beta}e^{-(x-\mu)/\beta}e^{-e^{-(x-\mu)/\beta}}",
        "plot": _gumbel_max,
    },
    "pareto": {
        "name": "Pareto Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "alpha",
                "label": "Shape (α)",
                "min": 0.2,
                "max": 5.0,
                "step": 0.1,
                "default": 1.5,
            },
            {
                "name": "xm",
                "label": "Minimum (x\u2098)",
                "min": 0.1,
                "max": 5.0,
                "step": 0.1,
                "default": 1.0,
            },
        ],
        "formula": r"\begin{gathered} f(x) = \frac{\alpha x_m^\alpha}{x^{\alpha+1}} \\ x \geq x_m \end{gathered}",
        "plot": _pareto,
    },
    "triang": {
        "name": "Triangular Distribution",
        "type": "Continuous",
        "params": [
            {
                "name": "a",
                "label": "Minimum (a)",
                "min": 0.0,
                "max": 5.0,
                "step": 0.1,
                "default": 0.0,
            },
            {
                "name": "b",
                "label": "Maximum (b)",
                "min": 0.5,
                "max": 10.0,
                "step": 0.1,
                "default": 5.0,
            },
            {
                "name": "m",
                "label": "Mode (m)",
                "min": 0.0,
                "max": 10.0,
                "step": 0.1,
                "default": 2.5,
            },
        ],
        "formula": r"\begin{aligned} f(x) = \frac{2(x-a)}{(b-a)(m-a)}\ \text{for } a \le x \le m, \\ \\ f(x) = \frac{2(b-x)}{(b-a)(b-m)}\ \text{for } m < x \le b \end{aligned}",
        "plot": _triang,
    },
}


def catalog() -> dict:
    """Metadata only (no content/compute) for the UI to build itself."""
    out = []
    for d_id, d in DISTRIBUTIONS.items():
        out.append(
            {
                "id": d_id,
                "name": d["name"],
                "type": d["type"],
                "params": d["params"],
                "formula": d["formula"],
            }
        )
    return {
        "distributions": out,
        "clt": {
            "sources": CLT_SOURCES,
            "defaults": {"n": 5, "reps": 1000, "bins": 40},
        },
        "overlay": {
            "dists": OVERLAY_DISTS,
        },
        "sampling": {
            "dists": SAMPLING_DISTS,
            "defaults": {"n": 500, "bins": 40},
        },
        "rdg": {
            "dists": RDG_DISTS,
            "defaults": {"rows": 100, "cols": 1, "seed": 42},
        },
        "fit": {
            "dists": FITTABLE_DISTS,
        },
    }


def _scipy_dist(dist_id: str, params: dict):
    """Frozen scipy distribution for a browser distribution id."""
    p = params or {}
    if dist_id == "bernoulli":
        return sp_stats.bernoulli(float(p.get("p", 0.5)))
    if dist_id == "binomial":
        return sp_stats.binom(int(p.get("n", 20)), float(p.get("p", 0.3)))
    if dist_id == "poisson":
        return sp_stats.poisson(float(p.get("lam", 3.0)))
    if dist_id == "geometric":
        return sp_stats.geom(float(p.get("p", 0.2)))
    if dist_id == "negbinom":
        return sp_stats.nbinom(int(p.get("r", 5)), float(p.get("p", 0.3)))
    if dist_id == "hypergeom":
        N = int(p.get("N", 50))
        K = min(int(p.get("K", 20)), N)
        n = min(int(p.get("n", 10)), N)
        return sp_stats.hypergeom(N, K, n)
    if dist_id == "discrete_uniform":
        a = int(p.get("a", 1))
        b = max(int(p.get("b", 6)), a + 1)
        return sp_stats.randint(a, b + 1)
    if dist_id == "normal":
        return sp_stats.norm(float(p.get("mu", 0.0)), float(p.get("sigma", 1.0)))
    if dist_id == "std_normal":
        return sp_stats.norm(0, 1)
    if dist_id == "t":
        return sp_stats.t(int(p.get("df", 5)))
    if dist_id == "chi2":
        return sp_stats.chi2(int(p.get("df", 5)))
    if dist_id == "f":
        return sp_stats.f(int(p.get("d1", 5)), int(p.get("d2", 20)))
    if dist_id == "exponential":
        return sp_stats.expon(
            loc=float(p.get("theta", 0.0)), scale=1 / float(p.get("lam", 1.0))
        )
    if dist_id == "gamma":
        return sp_stats.gamma(
            a=float(p.get("k", 2.0)),
            loc=float(p.get("theta", 0.0)),
            scale=float(p.get("scale", 2.0)),
        )
    if dist_id == "beta":
        return sp_stats.beta(float(p.get("alpha", 2.0)), float(p.get("beta", 2.0)))
    if dist_id == "uniform_cont":
        a = float(p.get("a", 0.0))
        b = max(float(p.get("b", 5.0)), a + 0.5)
        return sp_stats.uniform(a, b - a)
    if dist_id == "lognormal":
        return sp_stats.lognorm(
            s=float(p.get("sigma", 0.5)),
            loc=float(p.get("theta", 0.0)),
            scale=np.exp(float(p.get("mu", 0.0))),
        )
    if dist_id == "weibull":
        return sp_stats.weibull_min(
            c=float(p.get("k", 1.5)),
            loc=float(p.get("theta", 0.0)),
            scale=float(p.get("lam", 1.0)),
        )
    if dist_id == "cauchy":
        return sp_stats.cauchy(
            loc=float(p.get("x0", 0.0)), scale=float(p.get("gamma", 1.0))
        )
    if dist_id == "logistic":
        return sp_stats.logistic(
            loc=float(p.get("mu", 0.0)), scale=float(p.get("s", 1.0))
        )
    if dist_id == "laplace":
        return sp_stats.laplace(
            loc=float(p.get("mu", 0.0)), scale=float(p.get("b", 1.0))
        )
    if dist_id == "loglogistic":
        return sp_stats.fisk(c=float(p.get("c", 1.5)), scale=float(p.get("lam", 1.0)))
    if dist_id == "gumbel_min":
        return sp_stats.gumbel_l(
            loc=float(p.get("mu", 0.0)), scale=float(p.get("beta", 1.0))
        )
    if dist_id == "gumbel_max":
        return sp_stats.gumbel_r(
            loc=float(p.get("mu", 0.0)), scale=float(p.get("beta", 1.0))
        )
    if dist_id == "pareto":
        return sp_stats.pareto(
            b=float(p.get("alpha", 1.5)), scale=float(p.get("xm", 1.0))
        )
    if dist_id == "triang":
        a = float(p.get("a", 0.0))
        b = max(float(p.get("b", 5.0)), a + 0.5)
        m = min(max(float(p.get("m", 2.5)), a), b)
        c = (m - a) / (b - a)
        return sp_stats.triang(c, loc=a, scale=b - a)
    raise KeyError(dist_id)


def probability(dist_id: str, params: dict, x: float) -> float:
    """P(X ≤ x) for the configured distribution."""
    return float(_scipy_dist(dist_id, params).cdf(x))


def quantile(dist_id: str, params: dict, p: float) -> float:
    """Smallest x with P(X ≤ x) ≥ p."""
    if not 0 < p < 1:
        raise ValueError("p must be between 0 and 1 (exclusive)")
    return float(_scipy_dist(dist_id, params).ppf(p))


def plot_distribution(dist_id: str, params: dict) -> dict:
    entry = DISTRIBUTIONS.get(dist_id)
    if not entry:
        raise KeyError(f"unknown distribution: {dist_id}")
    result = entry["plot"](params)

    # Enrich every plot with a numeric table + CDF curve derived from the
    # primary trace, so all detail pages expose the same sections.
    fig = result["figure"]  # raw go.Figure (serialized at the end)
    trace = next(
        (t for t in fig.data if t.y is not None and t.type in ("scatter", "bar")),
        None,
    )
    if trace is not None:
        xs = np.asarray(trace.x, dtype=float)
        ys = np.asarray(trace.y, dtype=float)
        n_pts = min(12, len(xs))
        idx = np.unique(np.linspace(0, len(xs) - 1, n_pts).round().astype(int))
        col_label = "P(X = x)" if entry["type"] == "Discrete" else "f(x)"
        result["table"] = {
            "columns": ["x", col_label],
            "rows": [[round(float(xs[i]), 4), round(float(ys[i]), 4)] for i in idx],
        }
        try:
            dist = _scipy_dist(dist_id, params)
            cdf = dist.cdf(xs)
            cdf_fig = go.Figure(
                go.Scatter(
                    x=xs,
                    y=cdf,
                    mode="lines",
                    line=(
                        dict(color=RED, width=2.5, shape="hv")
                        if entry["type"] == "Discrete"
                        else dict(color=RED, width=2.5)
                    ),
                    name="CDF",
                )
            )
            cdf_fig.update_xaxes(tickformat=".2f")
            cdf_fig.update_yaxes(tickformat=".2f")
            cdf_fig.update_layout(
                template="plotly_dark",
                height=350,
                margin=dict(l=10, r=10, t=10, b=10),
                xaxis_title="x",
                yaxis_title="F(x)",
            )
            result["figure_cdf"] = _fig(cdf_fig)
        except (KeyError, ValueError):
            pass
    result["figure"] = _fig(fig)
    return result


def _P(name, label, lo, hi, step, default, int_=False):
    out = {
        "name": name,
        "label": label,
        "min": lo,
        "max": hi,
        "step": step,
        "default": default,
    }
    if int_:
        out["int"] = True
    return out


# Single source for tool-context parameter specs: family -> context -> params.
# The browser (DISTRIBUTIONS) specs are bespoke, but overlay/clt/rdg reuse
# these definitions instead of redeclaring them per tool.
_TOOL_PARAMS: dict[str, dict[str, list]] = {
    "Normal": {
        "overlay": [
            _P("mu", "Mean (μ)", -5.0, 5.0, 1.0, 0.0),
            _P("sigma", "SD (σ)", 0.1, 5.0, 0.1, 1.0),
        ],
        "rdg": [
            _P("mu", "Mean (μ)", -10.0, 10.0, 0.5, 0.0),
            _P("sigma", "Std Dev (σ)", 0.1, 10.0, 0.1, 1.0),
        ],
    },
    "Uniform": {
        "overlay": [
            _P("a", "Min", -5.0, 5.0, 1.0, 0.0),
            _P("b", "Max", -4.0, 10.0, 1.0, 5.0),
        ],
        "clt": [
            _P("a", "Min (a)", -10.0, 10.0, 1.0, 0.0),
            _P("b", "Max (b)", -9.0, 20.0, 1.0, 1.0),
        ],
        "rdg": [
            _P("a", "Min (a)", -100.0, 0.0, 1.0, 0.0),
            _P("b", "Max (b)", 0.5, 1000.0, 1.0, 100.0),
        ],
    },
    "Exponential": {
        "overlay": [_P("lam", "Rate (λ)", 0.1, 5.0, 0.1, 1.0)],
        "clt": [_P("lam", "Rate (λ)", 0.1, 10.0, 0.1, 1.0)],
        "rdg": [
            _P("lam", "Rate (λ)", 0.01, 10.0, 0.01, 1.0),
            _P("theta", "Threshold (θ)", 0.0, 5.0, 0.05, 0.0),
        ],
    },
    "Bernoulli": {
        "clt": [_P("p", "p", 0.05, 0.95, 0.05, 0.3)],
        "rdg": [_P("p", "Prob (p)", 0.01, 0.99, 0.01, 0.5)],
    },
    "Chi-Square": {
        "overlay": [_P("df", "DF", 1, 30, 1, 5, True)],
        "clt": [_P("k", "DF (k)", 1, 20, 1, 2, True)],
        "rdg": [_P("df", "DF (k)", 1, 200, 1, 10, True)],
    },
    "Lognormal": {
        "clt": [
            _P("mu", "μ", -3.0, 3.0, 0.1, 0.0),
            _P("sigma", "σ", 0.1, 3.0, 0.1, 1.0),
        ],
        "rdg": [
            _P("mu", "Mean-log (μ)", -5.0, 5.0, 0.1, 0.0),
            _P("sigma", "Sigma-log (σ)", 0.01, 5.0, 0.01, 1.0),
            _P("theta", "Threshold (θ)", 0.0, 5.0, 0.05, 0.0),
        ],
    },
    "t": {
        "overlay": [_P("df", "DF", 1, 50, 1, 5, True)],
    },
    "Student's t": {
        "rdg": [_P("df", "DF (ν)", 1, 200, 1, 10, True)],
    },
    "F": {
        "overlay": [
            _P("d1", "d₁", 1, 30, 1, 5, True),
            _P("d2", "d₂", 1, 50, 1, 20, True),
        ],
        "rdg": [
            _P("d1", "DF1", 1, 100, 1, 10, True),
            _P("d2", "DF2", 1, 200, 1, 20, True),
        ],
    },
    "Gamma": {
        "overlay": [
            _P("k", "Shape (k)", 0.5, 10.0, 0.1, 2.0),
            _P("scale", "Scale (θ)", 0.5, 5.0, 0.1, 2.0),
        ],
        "rdg": [
            _P("k", "Shape (k)", 0.1, 20.0, 0.1, 2.0),
            _P("scale", "Scale (θ)", 0.1, 10.0, 0.1, 2.0),
            _P("theta", "Threshold", 0.0, 5.0, 0.05, 0.0),
        ],
    },
    "Beta": {
        "overlay": [
            _P("alpha", "α", 0.1, 10.0, 0.1, 2.0),
            _P("beta", "β", 0.1, 10.0, 0.1, 2.0),
        ],
        "rdg": [
            _P("alpha", "Alpha (α)", 0.1, 20.0, 0.1, 2.0),
            _P("beta", "Beta (β)", 0.1, 20.0, 0.1, 5.0),
        ],
    },
    "Logistic": {
        "overlay": [
            _P("mu", "μ", -5.0, 5.0, 1.0, 0.0),
            _P("s", "s", 0.2, 5.0, 0.1, 1.0),
        ],
        "rdg": [
            _P("mu", "Location (μ)", -5.0, 5.0, 1.0, 0.0),
            _P("s", "Scale (s)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    "Cauchy": {
        "overlay": [
            _P("x0", "x₀", -5.0, 5.0, 1.0, 0.0),
            _P("gamma", "γ", 0.1, 5.0, 0.1, 1.0),
        ],
        "rdg": [
            _P("x0", "Location (x₀)", -5.0, 5.0, 1.0, 0.0),
            _P("gamma", "Scale (γ)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    "Binomial": {
        "rdg": [
            _P("n", "Trials (n)", 1, 1000, 1, 10, True),
            _P("p", "Prob (p)", 0.01, 0.99, 0.01, 0.5),
        ],
    },
    "Poisson": {
        "rdg": [_P("lam", "Lambda (λ)", 0.1, 100.0, 0.1, 5.0)],
    },
    "Weibull": {
        "rdg": [
            _P("k", "Shape (k)", 0.1, 10.0, 0.1, 1.5),
            _P("lam", "Scale (λ)", 0.1, 100.0, 0.1, 10.0),
            _P("theta", "Threshold (θ)", 0.0, 5.0, 0.05, 0.0),
        ],
    },
    "Geometric": {
        "rdg": [_P("p", "Prob (p)", 0.01, 0.99, 0.01, 0.2)],
    },
    "Hypergeometric": {
        "rdg": [
            _P("N", "Population (N)", 10, 10000, 10, 100, True),
            _P("K", "Successes (K)", 5, 5000, 5, 30, True),
            _P("n", "Sample (n)", 5, 1000, 5, 20, True),
        ],
    },
    "Discrete Uniform": {
        "rdg": [
            _P("a", "Minimum (a)", 0, 20, 1, 0, True),
            _P("b", "Maximum (b)", 1, 30, 1, 10, True),
        ],
    },
    "Laplace": {
        "rdg": [
            _P("mu", "Location (μ)", -5.0, 5.0, 1.0, 0.0),
            _P("b", "Scale (b)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    "Loglogistic": {
        "rdg": [
            _P("c", "Shape (c)", 0.2, 5.0, 0.1, 1.5),
            _P("lam", "Scale (λ)", 0.5, 5.0, 0.1, 1.0),
        ],
    },
    "Smallest Extreme Value": {
        "rdg": [
            _P("mu", "Location (μ)", -5.0, 5.0, 1.0, 0.0),
            _P("beta", "Scale (β)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    "Largest Extreme Value": {
        "rdg": [
            _P("mu", "Location (μ)", -5.0, 5.0, 1.0, 0.0),
            _P("beta", "Scale (β)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    "Pareto": {
        "rdg": [
            _P("alpha", "Shape (α)", 0.2, 5.0, 0.1, 1.5),
            _P("xm", "Minimum (x\u2098)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    "Triangular": {
        "rdg": [
            _P("a", "Minimum (a)", 0.0, 5.0, 1.0, 0.0),
            _P("b", "Maximum (b)", 1.0, 10.0, 1.0, 5.0),
            _P("m", "Mode (m)", 0.0, 10.0, 1.0, 2.5),
        ],
    },
    "Discrete": {
        "rdg": [
            {
                "name": "values",
                "label": "Values (comma-separated)",
                "kind": "text",
                "default": "1, 2, 3",
            },
            {
                "name": "probs",
                "label": "Probabilities (comma-separated, sum to 1)",
                "kind": "text",
                "default": "0.3, 0.4, 0.3",
            },
        ],
    },
}

_RDG_DISCRETE = {
    "Binomial",
    "Poisson",
    "Bernoulli",
    "Geometric",
    "Hypergeometric",
    "Discrete Uniform",
}


# =====================================================================
# CLT SIMULATOR
# =====================================================================

CLT_SOURCES = [
    {"name": name, "params": _TOOL_PARAMS[name]["clt"]}
    for name in ["Uniform", "Exponential", "Bernoulli", "Chi-Square", "Lognormal"]
]

_CLT_DEFAULTS = {
    "Uniform": {"a": 0.0, "b": 1.0},
    "Exponential": {"lam": 1.0},
    "Bernoulli": {"p": 0.3},
    "Chi-Square": {"k": 2},
    "Lognormal": {"mu": 0.0, "sigma": 1.0},
}


def clt_sim(
    source: str,
    params: dict,
    n: int,
    reps: int,
    bins: int,
    show_normal: bool = True,
    show_qq: bool = True,
    seed: int | None = 42,
) -> dict:
    rng = np.random.default_rng(seed)
    merged = {**_CLT_DEFAULTS[source], **params}
    # Vectorized: draw a (reps, n) matrix and reduce, instead of looping.
    if source == "Uniform":
        a, b = merged["a"], merged["b"]
        if b <= a:
            b = a + 1.0
        samples = rng.uniform(a, b, (reps, n))
    elif source == "Exponential":
        lam = merged["lam"]
        samples = rng.exponential(1 / lam, (reps, n))
    elif source == "Bernoulli":
        p = merged["p"]
        samples = rng.binomial(1, p, (reps, n))
    elif source == "Chi-Square":
        k = merged["k"]
        samples = rng.chisquare(k, (reps, n))
    else:
        lmu, ls = merged["mu"], merged["sigma"]
        samples = rng.lognormal(lmu, ls, (reps, n))

    means = samples.mean(axis=1)
    x_fit = np.linspace(means.min(), means.max(), 200)
    mu_sim = float(means.mean())
    sigma_sim = float(means.std(ddof=0))

    if source == "Bernoulli":
        theo_mean, theo_var = p, p * (1 - p)
    elif source == "Uniform":
        theo_mean, theo_var = (a + b) / 2, (b - a) ** 2 / 12
    elif source == "Exponential":
        theo_mean, theo_var = 1 / lam, 1 / lam**2
    elif source == "Chi-Square":
        theo_mean, theo_var = k, 2 * k
    else:
        theo_mean = np.exp(lmu + ls**2 / 2)
        theo_var = (np.exp(ls**2) - 1) * np.exp(2 * lmu + ls**2)
    theo_se = float(np.sqrt(theo_var / n))

    fig1 = go.Figure()
    fig1.add_trace(
        go.Histogram(
            x=means,
            nbinsx=bins,
            marker_color=BLUE,
            opacity=0.7,
            name="Sample Means",
            histnorm="probability density",
        )
    )
    if show_normal:
        fig1.add_trace(
            go.Scatter(
                x=x_fit,
                y=sp_stats.norm.pdf(x_fit, mu_sim, sigma_sim),
                mode="lines",
                line=dict(color=RED, width=2.5),
                name="Normal Fit",
            )
        )
    fig1.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=40, b=10),
        title=f"Histogram of {reps} Sample Means (n={n})",
        xaxis_title="Sample Mean",
        yaxis_title="Density",
        showlegend=False,
    )

    x_src = np.linspace(0.001, 5, 500)
    if source == "Uniform":
        x_src = np.linspace(a - 0.5 * (b - a), b + 0.5 * (b - a), 500)
        pdf_src = sp_stats.uniform.pdf(x_src, a, b - a)
    elif source == "Exponential":
        pdf_src = sp_stats.expon.pdf(x_src, scale=1 / lam)
    elif source == "Bernoulli":
        x_src = np.array([0, 1])
        pdf_src = sp_stats.bernoulli.pmf(x_src, p)
    elif source == "Chi-Square":
        pdf_src = sp_stats.chi2.pdf(x_src, k)
    else:
        pdf_src = sp_stats.lognorm.pdf(x_src, s=ls, scale=np.exp(lmu))
    fig2 = go.Figure(
        go.Scatter(
            x=x_src,
            y=pdf_src,
            mode="lines",
            line=dict(color=GREEN, width=2),
            name=f"{source} PDF",
        )
    )
    if source == "Bernoulli":
        fig2.update_xaxes(tickformat=".0f", dtick=1)
    fig2.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=40, b=10),
        title=f"Source Distribution ({source})",
        xaxis_title="x",
        yaxis_title="Density",
        showlegend=False,
    )

    figures = [
        {"title": "Sample Means", "figure": _fig(fig1)},
        {"title": "Source Distribution", "figure": _fig(fig2)},
    ]

    qq = None
    if show_qq:
        sorted_means = np.sort(means)
        theo_qq = sp_stats.norm.ppf(
            np.linspace(0.001, 0.999, len(sorted_means)), mu_sim, sigma_sim
        )
        fig3 = go.Figure(
            go.Scatter(
                x=theo_qq,
                y=sorted_means,
                mode="markers",
                marker=dict(color=BLUE, size=3, opacity=0.5),
                name="Q-Q",
            )
        )
        qq_min = min(theo_qq.min(), sorted_means.min())
        qq_max = max(theo_qq.max(), sorted_means.max())
        fig3.add_trace(
            go.Scatter(
                x=[qq_min, qq_max],
                y=[qq_min, qq_max],
                mode="lines",
                line=dict(color=RED, dash="dash"),
                showlegend=False,
            )
        )
        fig3.update_layout(
            template="plotly_dark",
            height=350,
            margin=dict(l=10, r=10, t=40, b=10),
            title="Q-Q Plot (Sample Means vs Normal)",
            xaxis_title="Theoretical Quantiles",
            yaxis_title="Sample Quantiles",
            showlegend=False,
        )
        qq = _fig(fig3)

    metrics = [
        {
            "label": "Mean of Means",
            "value": f"{mu_sim:.4f}",
            "delta": f"μ={theo_mean:.4f}" if abs(mu_sim - theo_mean) < 0.01 else None,
        },
        {
            "label": "SD of Means (SE)",
            "value": f"{sigma_sim:.4f}",
            "delta": f"σ/√n={theo_se:.4f}" if abs(sigma_sim - theo_se) < 0.01 else None,
        },
        {"label": "Skewness", "value": f"{sp_stats.skew(means):.3f}"},
        {"label": "Kurtosis", "value": f"{sp_stats.kurtosis(means):.3f}"},
    ]

    normality = ""
    if reps >= 3:
        if reps <= 5000:
            stat_sw, p_sw = sp_stats.shapiro(means)
            text = f"Shapiro-Wilk W = {stat_sw:.4f}, p = {p_sw:.4f}"
            ok = p_sw > 0.05
        else:
            stat_sw, p_sw = sp_stats.normaltest(means)
            text = f"D'Agostino-Pearson K² = {stat_sw:.4f}, p = {p_sw:.4f}"
            ok = p_sw > 0.05
        verdict = (
            "✅ Cannot reject Normality" if ok else "❌ Reject Normality (p < 0.05)"
        )
        normality = f"**Normality Test:** {text}  {verdict}"

    skew = float(sp_stats.skew(means))
    kurt = float(sp_stats.kurtosis(means))
    skew_desc = (
        "(nearly symmetric)"
        if abs(skew) < 0.3
        else "(moderately skewed)" if abs(skew) < 1 else "(highly skewed)"
    )
    kurt_desc = (
        "(mesokurtic, near Normal)"
        if abs(kurt) < 0.3
        else (
            "(leptokurtic, heavy tails)" if kurt > 0.3 else "(platykurtic, light tails)"
        )
    )
    if n >= 30:
        n_note = f"✅ With n = {n} ≥ 30, the sampling distribution is approximately Normal regardless of the source shape."
    elif n >= 10:
        n_note = f"⚠️ With n = {n}, the CLT is working — the distribution is becoming bell-shaped. Try increasing n toward 30."
    else:
        n_note = f"⚠️ With n = {n} < 10, the sampling distribution may still resemble the source. Increase n to see the CLT in action."

    explanation = "\n\n".join(
        [
            f"### Source Distribution\n\n"
            f"- **Distribution:** {source}\n"
            f"- **Population Mean (μ):** {theo_mean:.4f}\n"
            f"- **Population Variance (σ²):** {theo_var:.4f}\n"
            f"- **Population SD (σ):** {np.sqrt(theo_var):.4f}",
            f"### Sampling Distribution of the Mean (n = {n})\n\n"
            f"- **CLT Prediction:** Mean ≈ μ = {theo_mean:.4f}, SE = σ/√n = {theo_se:.4f}\n"
            f"- **Observed:** Mean = {mu_sim:.4f}, SE = {sigma_sim:.4f}\n"
            f"- **Skewness** = {skew:.3f} {skew_desc}\n"
            f"- **Excess Kurtosis** = {kurt:.3f} {kurt_desc}",
            f"### How CLT Works Here\n\n{n_note}",
            "### Try These Experiments\n\n"
            "1. **Increase n** from 5 → 30 → 100 and watch the histogram become Normal\n"
            "2. **Compare sources:** a symmetric source (Uniform) converges faster than a skewed one (Exponential, Lognormal)\n"
            "3. **Bernoulli(p):** the most extreme test — a binary distribution; even n=30 gives a nearly Normal sampling distribution\n"
            "4. **Check convergence** by watching Skewness → 0 and Kurtosis → 0",
        ]
    )

    return {
        "figures": figures,
        "qq": qq,
        "metrics": metrics,
        "normality": normality,
        "explanation": explanation,
    }


# =====================================================================
# DISTRIBUTION OVERLAY
# =====================================================================

OVERLAY_DISTS = [
    {"name": name, "params": _TOOL_PARAMS[name]["overlay"]}
    for name in [
        "Normal",
        "t",
        "Chi-Square",
        "F",
        "Exponential",
        "Gamma",
        "Beta",
        "Uniform",
        "Logistic",
        "Cauchy",
    ]
]

_OVERLAY_DEFAULTS = {
    "Normal": {"mu": 0.0, "sigma": 1.0},
    "t": {"df": 5},
    "Chi-Square": {"df": 5},
    "F": {"d1": 5, "d2": 20},
    "Exponential": {"lam": 1.0},
    "Gamma": {"k": 2.0, "scale": 2.0},
    "Beta": {"alpha": 2.0, "beta": 2.0},
    "Uniform": {"a": 0.0, "b": 5.0},
    "Logistic": {"mu": 0.0, "s": 1.0},
    "Cauchy": {"x0": 0.0, "gamma": 1.0},
}


def _overlay_pdf(name: str, params: dict, x):
    p = {**_OVERLAY_DEFAULTS[name], **params}
    if name == "Normal":
        return sp_stats.norm.pdf(x, p["mu"], p["sigma"])
    if name == "t":
        return sp_stats.t.pdf(x, p["df"])
    if name == "Chi-Square":
        return sp_stats.chi2.pdf(x, p["df"])
    if name == "F":
        return sp_stats.f.pdf(x, p["d1"], p["d2"])
    if name == "Exponential":
        return sp_stats.expon.pdf(x, scale=1 / p["lam"])
    if name == "Gamma":
        return sp_stats.gamma.pdf(x, a=p["k"], scale=p["scale"])
    if name == "Beta":
        return sp_stats.beta.pdf(x, p["alpha"], p["beta"])
    if name == "Uniform":
        a, b = p["a"], p["b"]
        if b <= a:
            b = a + 1.0
        return sp_stats.uniform.pdf(x, a, b - a)
    if name == "Logistic":
        return sp_stats.logistic.pdf(x, loc=p["mu"], scale=p["s"])
    if name == "Cauchy":
        return sp_stats.cauchy.pdf(x, loc=p["x0"], scale=p["gamma"])
    raise KeyError(name)


def _overlay_bounds(name: str, params: dict) -> tuple[float, float]:
    """Adaptive x-range: positive-support dists are not squeezed onto [-8, 8]."""
    p = {**_OVERLAY_DEFAULTS[name], **params}
    if name == "Uniform":
        a, b = p["a"], max(p["b"], p["a"] + 1.0)
        return (a - 0.5 * (b - a), b + 0.5 * (b - a))
    if name == "Chi-Square":
        return (0.001, max(float(sp_stats.chi2.ppf(0.999, p["df"])), 4.0))
    if name == "F":
        return (0.001, max(float(sp_stats.f.ppf(0.999, p["d1"], p["d2"])), 4.0))
    if name == "Exponential":
        return (0.001, max(float(sp_stats.expon.ppf(0.999, scale=1 / p["lam"])), 4.0))
    if name == "Gamma":
        return (
            0.001,
            max(float(sp_stats.gamma.ppf(0.999, a=p["k"], scale=p["scale"])), 4.0),
        )
    if name == "Beta":
        return (0.001, 0.999)
    return (-8.0, 8.0)


def overlay(dist1: str, params1: dict, dist2: str, params2: dict) -> dict:
    lo1, hi1 = _overlay_bounds(dist1, params1)
    lo2, hi2 = _overlay_bounds(dist2, params2)
    lo = min(lo1, lo2)
    hi = max(hi1, hi2)
    x = np.linspace(lo, hi, 1000)
    pdf1 = _overlay_pdf(dist1, params1, x)
    pdf2 = _overlay_pdf(dist2, params2, x)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf1,
            mode="lines",
            line=dict(color=BLUE, width=2.5),
            name=dist1,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=pdf2,
            mode="lines",
            line=dict(color=RED, width=2.5),
            name=dist2,
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="x",
        yaxis_title="f(x)",
    )
    return {
        "figure": _fig(fig),
        "interpretation": (
            f"Comparing **{dist1}** vs **{dist2}**. Different shapes, tail "
            "behaviors, and parameterizations become visible through direct "
            "overlay."
        ),
    }


# =====================================================================
# SAMPLING SIMULATOR
# =====================================================================

SAMPLING_DISTS = [
    {
        "name": "Normal",
        "params": [
            _P("mu", "Mean (μ)", -5.0, 5.0, 0.5, 0.0),
            _P("sigma", "SD (σ)", 0.1, 5.0, 0.1, 1.0),
        ],
    },
    {"name": "Exponential", "params": [_P("lam", "Rate (λ)", 0.1, 5.0, 0.1, 1.0)]},
    {
        "name": "Gamma",
        "params": [
            _P("k", "Shape (k)", 0.5, 10.0, 0.1, 2.0),
            _P("scale", "Scale (θ)", 0.5, 5.0, 0.1, 2.0),
        ],
    },
    {
        "name": "Beta",
        "params": [
            _P("alpha", "α", 0.5, 10.0, 0.1, 2.0),
            _P("beta", "β", 0.5, 10.0, 0.1, 5.0),
        ],
    },
    {
        "name": "Uniform",
        "params": [
            _P("a", "Min (a)", -5.0, 0.0, 0.5, 0.0),
            _P("b", "Max (b)", 0.5, 10.0, 0.5, 1.0),
        ],
    },
    {
        "name": "Lognormal",
        "params": [
            _P("mu", "μ", -2.0, 2.0, 0.1, 0.0),
            _P("sigma", "σ", 0.1, 2.0, 0.1, 0.5),
        ],
    },
]

_SAMPLING_DEFAULTS = {
    d["name"]: {p["name"]: p["default"] for p in d["params"]} for d in SAMPLING_DISTS
}


def _sampling_rvs(name: str, p: dict, n: int, rng):
    if name == "Normal":
        return rng.normal(p["mu"], p["sigma"], n)
    if name == "Exponential":
        return rng.exponential(1 / p["lam"], n)
    if name == "Gamma":
        return rng.gamma(p["k"], p["scale"], n)
    if name == "Beta":
        return rng.beta(p["alpha"], p["beta"], n)
    if name == "Uniform":
        b = max(p["b"], p["a"] + 0.5)
        return rng.uniform(p["a"], b, n)
    if name == "Lognormal":
        return rng.lognormal(p["mu"], p["sigma"], n)
    raise KeyError(name)


def _sampling_pdf(name: str, p: dict, x):
    if name == "Normal":
        return sp_stats.norm.pdf(x, p["mu"], p["sigma"])
    if name == "Exponential":
        return sp_stats.expon.pdf(x, scale=1 / p["lam"])
    if name == "Gamma":
        return sp_stats.gamma.pdf(x, a=p["k"], scale=p["scale"])
    if name == "Beta":
        return sp_stats.beta.pdf(x, p["alpha"], p["beta"])
    if name == "Uniform":
        b = max(p["b"], p["a"] + 0.5)
        return sp_stats.uniform.pdf(x, p["a"], b - p["a"])
    if name == "Lognormal":
        return sp_stats.lognorm.pdf(x, s=p["sigma"], scale=np.exp(p["mu"]))
    raise KeyError(name)


def sampling(
    dist: str, n: int, bins: int, params: dict | None = None, seed: int | None = 42
) -> dict:
    p = {**_SAMPLING_DEFAULTS[dist], **(params or {})}
    rng = np.random.default_rng(seed)
    sample = _sampling_rvs(dist, p, n, rng)
    x = np.linspace(max(0.001, sample.min()), sample.max(), 500)
    fig = go.Figure()
    fig.add_trace(
        go.Histogram(
            x=sample,
            nbinsx=bins,
            histnorm="probability density",
            marker_color=BLUE,
            opacity=0.6,
            name="Sample",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=_sampling_pdf(dist, p, x),
            mode="lines",
            line=dict(color=RED, width=2.5),
            name="Theoretical PDF",
        )
    )
    fig.update_xaxes(tickformat=".2f")
    fig.update_yaxes(tickformat=".2f")
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="x",
        yaxis_title="Density",
    )
    return {
        "figure": _fig(fig),
        "metrics": [
            {"label": "Sample Mean", "value": f"{sample.mean():.4f}"},
            {"label": "Sample Variance", "value": f"{sample.var():.4f}"},
            {"label": "Sample Size", "value": str(n)},
        ],
        "interpretation": (
            "As the number of samples increases, the histogram converges to "
            f"the theoretical PDF. With **n = {n}**, the empirical distribution "
            f"{'closely matches' if n > 1000 else 'approximates'} the true density."
        ),
    }


# =====================================================================
# RANDOM DATA GENERATOR
# =====================================================================

RDG_DISTS = [
    {
        "name": name,
        "discrete": name in _RDG_DISCRETE,
        "params": _TOOL_PARAMS[name]["rdg"],
    }
    for name in [
        "Normal",
        "Uniform",
        "Binomial",
        "Poisson",
        "Exponential",
        "Gamma",
        "Beta",
        "Lognormal",
        "Bernoulli",
        "Student's t",
        "Chi-Square",
        "F",
        "Weibull",
        "Geometric",
        "Hypergeometric",
        "Cauchy",
        "Logistic",
        "Discrete Uniform",
        "Laplace",
        "Loglogistic",
        "Smallest Extreme Value",
        "Largest Extreme Value",
        "Pareto",
        "Triangular",
        "Discrete",
    ]
]


def _rdg_rvs(name: str, p: dict, n: int, rng):
    if name == "Normal":
        return rng.normal(p["mu"], p["sigma"], n)
    if name == "Uniform":
        return rng.uniform(p["a"], p["b"], n)
    if name == "Binomial":
        return rng.binomial(p["n"], p["p"], n)
    if name == "Poisson":
        return rng.poisson(p["lam"], n)
    if name == "Exponential":
        return p["theta"] + rng.exponential(1 / p["lam"], n)
    if name == "Gamma":
        return p["theta"] + rng.gamma(p["k"], p["scale"], n)
    if name == "Beta":
        return rng.beta(p["alpha"], p["beta"], n)
    if name == "Lognormal":
        return p["theta"] + rng.lognormal(p["mu"], p["sigma"], n)
    if name == "Bernoulli":
        return rng.binomial(1, p["p"], n)
    if name == "Student's t":
        return sp_stats.t.rvs(p["df"], size=n, random_state=rng)
    if name == "Chi-Square":
        return rng.chisquare(p["df"], n)
    if name == "F":
        return sp_stats.f.rvs(p["d1"], p["d2"], size=n, random_state=rng)
    if name == "Weibull":
        return p["theta"] + p["lam"] * rng.weibull(p["k"], n)
    if name == "Geometric":
        return rng.geometric(p["p"], n)
    if name == "Hypergeometric":
        N, K, ns = p["N"], min(int(p["K"]), int(p["N"])), min(int(p["n"]), int(p["N"]))
        return rng.hypergeometric(K, N - K, ns, n)
    if name == "Cauchy":
        return sp_stats.cauchy.rvs(p["x0"], p["gamma"], size=n, random_state=rng)
    if name == "Logistic":
        return sp_stats.logistic.rvs(p["mu"], p["s"], size=n, random_state=rng)
    if name == "Discrete Uniform":
        b = max(int(p["b"]), int(p["a"]) + 1)
        return rng.integers(int(p["a"]), b + 1, n)
    if name == "Laplace":
        return rng.laplace(p["mu"], p["b"], n)
    if name == "Loglogistic":
        return sp_stats.fisk.rvs(p["c"], scale=p["lam"], size=n, random_state=rng)
    if name == "Smallest Extreme Value":
        return sp_stats.gumbel_l.rvs(p["mu"], p["beta"], size=n, random_state=rng)
    if name == "Largest Extreme Value":
        return sp_stats.gumbel_r.rvs(p["mu"], p["beta"], size=n, random_state=rng)
    if name == "Pareto":
        return sp_stats.pareto.rvs(p["alpha"], scale=p["xm"], size=n, random_state=rng)
    if name == "Triangular":
        a = float(p["a"])
        b = max(float(p["b"]), a + 0.5)
        m = min(max(float(p["m"]), a), b)
        c = (m - a) / (b - a)
        return sp_stats.triang.rvs(c, loc=a, scale=b - a, size=n, random_state=rng)
    if name == "Discrete":
        values = [float(v) for v in str(p["values"]).split(",") if v.strip()]
        probs = [float(v) for v in str(p["probs"]).split(",") if v.strip()]
        if len(values) != len(probs) or not values:
            raise ValueError("Discrete: values and probabilities must match in length")
        total = sum(probs)
        if total <= 0 or any(pr < 0 for pr in probs):
            raise ValueError(
                "Discrete: probabilities must be non-negative and positive in sum"
            )
        probs = np.asarray(probs, dtype=float) / total
        return rng.choice(values, size=n, p=probs)
    raise KeyError(name)


_RDG_DEFAULTS = {
    d["name"]: {prm["name"]: prm["default"] for prm in d["params"]} for d in RDG_DISTS
}

_RDG_MAX_CELLS = 500_000

_RDG_SYNTAX = {
    "Normal": "RV.NORMAL(mean={mu}, stddev={sigma})",
    "Uniform": "RV.UNIFORM(min={a}, max={b})",
    "Binomial": "RV.BINOM(n={n}, prob={p})",
    "Poisson": "RV.POISSON(mean={lam})",
    "Exponential": "RV.EXP(scale={lam}, threshold={theta})",
    "Gamma": "RV.GAMMA(shape={k}, scale={scale}, threshold={theta})",
    "Beta": "RV.BETA(shape1={alpha}, shape2={beta})",
    "Lognormal": "RV.LNORMAL(meanlog={mu}, sdlog={sigma}, threshold={theta})",
    "Bernoulli": "RV.BERNOULLI(prob={p})",
    "Student's t": "RV.T(df={df})",
    "Chi-Square": "RV.CHISQ(df={df})",
    "F": "RV.F(df1={d1}, df2={d2})",
    "Weibull": "RV.WEIBULL(shape={k}, scale={lam}, threshold={theta})",
    "Geometric": "RV.GEOM(prob={p})",
    "Hypergeometric": "RV.HYPER(pop={N}, success={K}, sample={n})",
    "Cauchy": "RV.CAUCHY(loc={x0}, scale={gamma})",
    "Logistic": "RV.LOGISTIC(loc={mu}, scale={s})",
    "Discrete Uniform": "RV.INTEGER(min={a}, max={b})",
    "Laplace": "RV.LAPLACE(loc={mu}, scale={b})",
    "Loglogistic": "RV.LOGLOGISTIC(shape={c}, scale={lam})",
    "Smallest Extreme Value": "RV.GUMBEL_MIN(loc={mu}, scale={beta})",
    "Largest Extreme Value": "RV.GUMBEL_MAX(loc={mu}, scale={beta})",
    "Pareto": "RV.PARETO(shape={alpha}, scale={xm})",
    "Triangular": "RV.TRIANG(lower={a}, upper={b}, mode={m})",
    "Discrete": "RV.DISCRETE(values={values}, probs={probs})",
}


def _validate_generate(
    dist, params, rows, cols, clamp_min, clamp_max, round_decimals, force_int
):
    if rows < 1 or cols < 1:
        raise ValueError("rows and cols must be ≥ 1")
    if rows * cols > _RDG_MAX_CELLS:
        raise ValueError(
            f"Requested {rows * cols} cells exceeds the {_RDG_MAX_CELLS} cell limit"
        )
    if clamp_min is not None and clamp_max is not None and clamp_min > clamp_max:
        raise ValueError("Min Value must be ≤ Max Value")
    if round_decimals is not None and force_int:
        raise ValueError("Force Integers and Round to Decimals cannot be combined")
    if force_int:
        entry = next((d for d in RDG_DISTS if d["name"] == dist), None)
        if entry and entry["discrete"]:
            raise ValueError(f"{dist} already generates integers")


def _describe_col(name, v, rows):
    qs = np.percentile(v, [25, 50, 75]) if rows > 0 else [None, None, None]
    return {
        "column": name,
        "count": rows,
        "mean": round(float(np.mean(v)), 4),
        "std": round(float(np.std(v, ddof=1)), 4) if rows > 1 else None,
        "min": round(float(np.min(v)), 4),
        "p25": round(float(qs[0]), 4),
        "p50": round(float(qs[1]), 4),
        "p75": round(float(qs[2]), 4),
        "max": round(float(np.max(v)), 4),
    }


def generate(
    dist: str,
    params: dict,
    rows: int,
    cols: int,
    seed: int | None = 42,
    clamp_min=None,
    clamp_max=None,
    round_decimals=None,
    force_int: bool = False,
) -> dict:
    _validate_generate(
        dist, params, rows, cols, clamp_min, clamp_max, round_decimals, force_int
    )
    merged = {**_RDG_DEFAULTS[dist], **params}
    rng = np.random.default_rng(seed)
    columns = {}
    for col_idx in range(cols):
        col_data = _rdg_rvs(dist, merged, rows, rng)
        if clamp_min is not None and clamp_max is not None:
            col_data = np.clip(col_data, clamp_min, clamp_max)
        if round_decimals is not None:
            col_data = np.round(col_data, round_decimals)
        if force_int:
            col_data = np.round(col_data).astype(int)
        columns[f"C{col_idx + 1}"] = col_data

    preview_rows = min(100, rows)
    preview = {
        "columns": list(columns.keys()),
        "rows": [
            [
                float(columns[c][i]) if not force_int else int(columns[c][i])
                for c in columns
            ]
            for i in range(preview_rows)
        ],
    }

    describe = [_describe_col(c, columns[c], rows) for c in columns]

    fig = go.Figure(
        go.Histogram(
            x=columns["C1"],
            marker_color=BLUE,
            opacity=0.7,
            name="C1",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=300,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="C1",
        yaxis_title="Count",
    )

    syntax = _RDG_SYNTAX.get(dist, f"RV.{dist.upper()}()").format(**merged)
    if force_int:
        syntax += " (truncated to integers)"

    return {
        "preview": preview,
        "describe": describe,
        "figure": _fig(fig),
        "summary": {
            "shape": [rows, cols],
            "distribution": dist,
            "parameters": list(merged.values()),
        },
        "syntax": syntax,
    }


def generate_csv(
    dist: str,
    params: dict,
    rows: int,
    cols: int,
    seed: int | None = 42,
    clamp_min=None,
    clamp_max=None,
    round_decimals=None,
    force_int: bool = False,
) -> str:
    """Generate the full CSV text on demand (kept out of the plot payload)."""
    _validate_generate(
        dist, params, rows, cols, clamp_min, clamp_max, round_decimals, force_int
    )
    merged = {**_RDG_DEFAULTS[dist], **params}
    rng = np.random.default_rng(seed)
    columns = {}
    for col_idx in range(cols):
        col_data = _rdg_rvs(dist, merged, rows, rng)
        if clamp_min is not None and clamp_max is not None:
            col_data = np.clip(col_data, clamp_min, clamp_max)
        if round_decimals is not None:
            col_data = np.round(col_data, round_decimals)
        if force_int:
            col_data = np.round(col_data).astype(int)
        columns[f"C{col_idx + 1}"] = col_data

    import csv as _csv
    import io

    buf = io.StringIO()
    writer = _csv.writer(buf)
    writer.writerow(list(columns.keys()))
    for i in range(rows):
        writer.writerow(
            [
                float(columns[c][i]) if not force_int else int(columns[c][i])
                for c in columns
            ]
        )
    return buf.getvalue()


# =====================================================================
# PATTERNED DATA GENERATOR (Minitab Calc → Make Patterned Data)
# =====================================================================

_PATTERN_MAX = 500_000


def _split_tokens(alphabet: str) -> list[str]:
    parts = [p for p in re.split(r"[,;，]\s*|\s+", alphabet.strip()) if p]
    if len(parts) == 1 and len(parts[0]) > 1:
        return list(parts[0])
    return parts


def _parse_probs(probs: str, n_tokens: int) -> np.ndarray | None:
    if not probs or not probs.strip():
        return None
    vals = [float(v) for v in re.split(r"[,;，]\s*|\s+", probs.strip()) if v]
    if len(vals) != n_tokens:
        raise ValueError("probabilities must match the number of tokens")
    p = np.asarray(vals, dtype=float)
    if p.sum() <= 0 or np.any(p < 0):
        raise ValueError("probabilities must be non-negative and positive in sum")
    return p / p.sum()


def _format_sequence(core: str, case: str, separator: int,
                     prefix: str, suffix: str) -> str:
    if separator and separator > 0:
        core = " ".join(core[i:i + separator]
                        for i in range(0, len(core), separator))
    if case == "upper":
        core = core.upper()
    elif case == "lower":
        core = core.lower()
    return prefix + core + suffix


def _draw_tokens(rng, tokens, probs, length, gc_target, no_repeat):
    """Draw `length` tokens honoring weights, optional GC target and the
    no-consecutive-repeats constraint."""
    if gc_target is not None:
        gc_idx = [i for i, t in enumerate(tokens) if t.upper() in ("G", "C")]
        at_idx = [i for i in range(len(tokens)) if i not in gc_idx]
        if not gc_idx or not at_idx:
            raise ValueError("GC target requires an alphabet with G/C and non-G/C tokens")
        gc_p = np.asarray([probs[i] for i in gc_idx])
        at_p = np.asarray([probs[i] for i in at_idx])
        gc_p = gc_p / gc_p.sum()
        at_p = at_p / at_p.sum()
        chars = []
        prev = None
        for _ in range(length):
            use_gc = rng.random() < gc_target
            pool = gc_idx if use_gc else at_idx
            weights = gc_p if use_gc else at_p
            for _ in range(100):
                tok = tokens[int(rng.choice(pool, p=weights))]
                if not (no_repeat and tok == prev):
                    break
            else:
                raise ValueError("no_repeat is impossible with this alphabet/length")
            chars.append(tok)
            prev = tok
        return "".join(chars)
    chars = []
    prev = None
    for _ in range(length):
        for _ in range(100):
            tok = str(rng.choice(tokens, p=probs))
            if not (no_repeat and tok == prev):
                break
        else:
            raise ValueError("no_repeat requires an alphabet with ≥ 2 tokens")
        chars.append(tok)
        prev = tok
    return "".join(chars)


def _random_text_matrix(rng, tokens, probs, lengths, count, cols,
                        gc_target, no_repeat, unique):
    out = np.empty((count, cols), dtype=object)
    for c in range(cols):
        seen = set()
        attempts = 0
        for i in range(count):
            core = _draw_tokens(rng, tokens, probs, int(lengths[i]),
                                gc_target, no_repeat)
            while unique and core in seen:
                core = _draw_tokens(rng, tokens, probs, int(lengths[i]),
                                    gc_target, no_repeat)
                attempts += 1
                if attempts > 200_000:
                    raise ValueError(
                        "cannot generate unique values — increase length or "
                        "the alphabet size")
            if unique:
                attempts = 0
                seen.add(core)
            out[i, c] = core
    return out


def patterned(
    kind: str,
    values: str = "",
    start: float = 1.0,
    end: float = 10.0,
    step: float = 1.0,
    repeat_each: int = 1,
    repeat_sequence: int = 1,
    groups: int = 1,
    shuffle: bool = False,
    seed: int | None = None,
    alphabet: str = "ATCG",
    length_min: int = 10,
    length_max: int = 10,
    count: int = 20,
    cols: int = 1,
    probs: str = "",
    gc_target: float | None = None,
    no_repeat: bool = False,
    unique: bool = False,
    case: str = "as-is",
    separator: int = 0,
    prefix: str = "",
    suffix: str = "",
) -> dict:
    """Generate patterned data: simple numeric sequences, arbitrary numeric
    sets, text values, or random text sequences (e.g. DNA) with token
    weights, GC targeting, variable length, multiple columns, uniqueness and
    formatting — optionally shuffled and repeated per group."""
    if repeat_each < 1 or repeat_sequence < 1:
        raise ValueError("repeat values must be ≥ 1")
    if groups < 1:
        raise ValueError("groups must be ≥ 1")

    composition = None
    composition_figure = None

    if kind == "simple":
        if step == 0:
            raise ValueError("step must be non-zero")
        seq = np.arange(start, end + step / 2, step)
        if len(seq) == 0:
            raise ValueError("empty sequence — check start/end/step")
        seq = np.repeat(seq, repeat_each)
        base = np.tile(seq, repeat_sequence)
        numeric = True
        columns = {"C1": base}
        data_len = len(base)
    elif kind == "random_text":
        if count < 1:
            raise ValueError("count must be ≥ 1")
        if cols < 1 or cols > 10:
            raise ValueError("columns must be between 1 and 10")
        if length_min < 1 or length_max < length_min or length_max > 1000:
            raise ValueError("invalid length range (1 ≤ min ≤ max ≤ 1000)")
        if gc_target is not None and not 0 <= gc_target <= 1:
            raise ValueError("gc_target must be between 0 and 1")
        if separator < 0 or separator > 10:
            raise ValueError("separator must be between 0 and 10")
        if case not in ("as-is", "upper", "lower"):
            raise ValueError("case must be as-is, upper or lower")
        tokens = _split_tokens(alphabet)
        if not tokens:
            raise ValueError("provide at least one token in the alphabet")
        p = _parse_probs(probs, len(tokens))
        weights = p if p is not None else np.full(len(tokens), 1 / len(tokens))
        rng = np.random.default_rng(seed)
        lengths = rng.integers(length_min, length_max + 1, size=count)
        matrix = _random_text_matrix(rng, tokens, weights, lengths, count, cols,
                                     gc_target, no_repeat, unique)
        # composition stats from the raw (pre-tiling) draws; only defined for
        # single-character tokens.
        if all(len(t) == 1 for t in tokens):
            counts: dict[str, int] = {}
            for c in range(cols):
                for i in range(count):
                    for ch in str(matrix[i, c]):
                        counts[ch] = counts.get(ch, 0) + 1
            total_draws = int(lengths.sum()) * cols
            observed = [int(counts.get(t, 0)) for t in tokens]
            expected = [round(float(weights[i]) * total_draws, 2)
                        for i in range(len(tokens))]
            composition = {
                "tokens": list(tokens),
                "observed": observed,
                "expected": expected,
                "draws": total_draws,
            }
            fig = go.Figure()
            fig.add_trace(go.Bar(x=list(tokens), y=observed, name="Observed",
                                 marker_color=BLUE))
            fig.add_trace(go.Bar(x=list(tokens), y=expected, name="Expected",
                                 marker_color=RED, opacity=0.7))
            fig.update_layout(
                template="plotly_dark",
                height=280,
                margin=dict(l=10, r=10, t=10, b=10),
                barmode="group",
                xaxis_title="Token",
                yaxis_title="Count",
            )
            composition_figure = _fig(fig)
        matrix = np.repeat(matrix, repeat_each, axis=0)
        matrix = np.tile(matrix, (repeat_sequence, 1))
        if shuffle:
            rng.shuffle(matrix)
        if groups > 1:
            per_group = matrix.shape[0]
            matrix = np.tile(matrix, (groups, 1))
            group_col = np.repeat(np.arange(1, groups + 1), per_group)
            columns = {f"C{i + 1}": matrix[:, i] for i in range(cols)}
            columns["Group"] = group_col
        else:
            columns = {f"C{i + 1}": matrix[:, i] for i in range(cols)}
        data_len = matrix.shape[0]
        numeric = False
        # formatting per cell
        for key, col in columns.items():
            if key == "Group":
                continue
            columns[key] = np.array(
                [_format_sequence(str(v), case, separator, prefix, suffix)
                 for v in col],
                dtype=object,
            )
    else:
        parts = [v.strip() for v in values.split(",") if v.strip()]
        if not parts:
            raise ValueError("provide at least one value")
        if kind == "arbitrary":
            try:
                arr = np.array([float(v) for v in parts])
                numeric = True
            except ValueError:
                raise ValueError("arbitrary values must be numeric")
        else:  # text
            arr = np.array(parts)
            numeric = False
        arr = np.repeat(arr, repeat_each)
        base = np.tile(arr, repeat_sequence)
        if shuffle:
            rng = np.random.default_rng(seed)
            base = base.copy()
            rng.shuffle(base)
        if groups > 1:
            data = np.tile(base, groups)
            group_col = np.repeat(np.arange(1, groups + 1), len(base))
            columns = {"C1": data, "Group": group_col}
            data_len = len(data)
        else:
            columns = {"C1": base}
            data_len = len(base)

    if data_len > _PATTERN_MAX:
        raise ValueError(f"pattern length {data_len} exceeds {_PATTERN_MAX}")

    preview_rows = min(100, data_len)
    import csv as _csv
    import io

    buf = io.StringIO()
    writer = _csv.writer(buf)
    writer.writerow(list(columns.keys()))
    for i in range(data_len):
        writer.writerow([str(columns[c][i]) for c in columns])
    csv_text = buf.getvalue()

    if kind == "simple":
        syntax = (
            f"SET C1 = {start} : {end} / {step} (each {repeat_each}, "
            f"sequence {repeat_sequence})."
        )
    elif kind == "random_text":
        opts = [f"alphabet='{alphabet}'", f"length={length_min}:{length_max}",
                f"n={count}", f"cols={cols}", f"seed={seed}"]
        if p is not None:
            opts.append(f"probs='{probs}'")
        if gc_target is not None:
            opts.append(f"gc={gc_target}")
        if no_repeat:
            opts.append("no_repeat")
        if unique:
            opts.append("unique")
        syntax = f"SET C1..C{cols} = RANDOM_TEXT({', '.join(opts)})."
    else:
        syntax = (
            f"SET C1 = ({', '.join(parts)})(each {repeat_each}, "
            f"sequence {repeat_sequence})."
        )
    if shuffle:
        syntax += f" SHUFFLED(seed={seed})."
    if groups > 1:
        syntax += f" GROUP(1:{groups})."

    return {
        "preview": {
            "columns": list(columns.keys()),
            "rows": [[str(columns[c][i]) for c in columns]
                     for i in range(preview_rows)],
        },
        "csv": csv_text,
        "summary": {
            "kind": kind,
            "length": data_len,
            "numeric": bool(numeric),
            "groups": groups,
            "shuffled": bool(shuffle),
            "cols": cols if kind == "random_text" else 1,
        },
        "composition": composition,
        "composition_figure": composition_figure,
        "syntax": syntax,
    }


# =====================================================================
# DISTRIBUTION FITTING (Minitab Individual Distribution Identification)
# =====================================================================

FITTABLE_DISTS = [
    {"id": "normal", "name": "Normal"},
    {"id": "lognormal", "name": "Log-Normal (3-param)"},
    {"id": "exponential", "name": "Exponential (2-param)"},
    {"id": "weibull", "name": "Weibull (3-param)"},
    {"id": "gamma", "name": "Gamma (3-param)"},
    {"id": "beta", "name": "Beta"},
    {"id": "uniform_cont", "name": "Uniform"},
    {"id": "logistic", "name": "Logistic"},
    {"id": "loglogistic", "name": "Log-Logistic (3-param)"},
    {"id": "laplace", "name": "Laplace"},
    {"id": "gumbel_min", "name": "Smallest Extreme Value"},
    {"id": "gumbel_max", "name": "Largest Extreme Value"},
    {"id": "pareto", "name": "Pareto"},
    {"id": "cauchy", "name": "Cauchy"},
    {"id": "triang", "name": "Triangular"},
]


def _fit_scipy(dist_id: str, data: np.ndarray):
    """MLE fit + frozen distribution + human-readable parameter labels."""
    x = data[np.isfinite(data)]
    if dist_id == "normal":
        m, s = sp_stats.norm.fit(x)
        return sp_stats.norm(m, s), {"mean": round(m, 4), "sd": round(s, 4)}
    if dist_id == "lognormal":
        s, loc, scale = sp_stats.lognorm.fit(x, floc=0)
        return (
            sp_stats.lognorm(s, loc, scale),
            {
                "σ": round(s, 4),
                "μ": round(float(np.log(scale)), 4),
                "threshold": round(loc, 4),
            },
        )
    if dist_id == "exponential":
        loc, scale = sp_stats.expon.fit(x, floc=0)
        return (
            sp_stats.expon(loc, scale),
            {"rate": round(1 / scale, 4), "threshold": round(loc, 4)},
        )
    if dist_id == "weibull":
        c, loc, scale = sp_stats.weibull_min.fit(x, floc=0)
        return (
            sp_stats.weibull_min(c, loc, scale),
            {
                "shape": round(c, 4),
                "scale": round(scale, 4),
                "threshold": round(loc, 4),
            },
        )
    if dist_id == "gamma":
        a, loc, scale = sp_stats.gamma.fit(x, floc=0)
        return (
            sp_stats.gamma(a, loc, scale),
            {
                "shape": round(a, 4),
                "scale": round(scale, 4),
                "threshold": round(loc, 4),
            },
        )
    if dist_id == "beta":
        a, b, loc, scale = sp_stats.beta.fit(x, floc=0, fscale=1)
        return (sp_stats.beta(a, b, loc, scale), {"α": round(a, 4), "β": round(b, 4)})
    if dist_id == "uniform_cont":
        loc, scale = sp_stats.uniform.fit(x)
        return (
            sp_stats.uniform(loc, scale),
            {"a": round(loc, 4), "b": round(loc + scale, 4)},
        )
    if dist_id == "logistic":
        loc, scale = sp_stats.logistic.fit(x)
        return sp_stats.logistic(loc, scale), {"μ": round(loc, 4), "s": round(scale, 4)}
    if dist_id == "loglogistic":
        c, loc, scale = sp_stats.fisk.fit(x, floc=0)
        return (
            sp_stats.fisk(c, loc, scale),
            {
                "shape": round(c, 4),
                "scale": round(scale, 4),
                "threshold": round(loc, 4),
            },
        )
    if dist_id == "laplace":
        loc, scale = sp_stats.laplace.fit(x)
        return sp_stats.laplace(loc, scale), {"μ": round(loc, 4), "b": round(scale, 4)}
    if dist_id == "gumbel_min":
        loc, scale = sp_stats.gumbel_l.fit(x)
        return sp_stats.gumbel_l(loc, scale), {"μ": round(loc, 4), "β": round(scale, 4)}
    if dist_id == "gumbel_max":
        loc, scale = sp_stats.gumbel_r.fit(x)
        return sp_stats.gumbel_r(loc, scale), {"μ": round(loc, 4), "β": round(scale, 4)}
    if dist_id == "pareto":
        b, loc, scale = sp_stats.pareto.fit(x, floc=0)
        return (
            sp_stats.pareto(b, loc, scale),
            {"α": round(b, 4), "xm": round(loc + scale, 4)},
        )
    if dist_id == "cauchy":
        loc, scale = sp_stats.cauchy.fit(x)
        return sp_stats.cauchy(loc, scale), {"x₀": round(loc, 4), "γ": round(scale, 4)}
    if dist_id == "triang":
        c, loc, scale = sp_stats.triang.fit(x)
        return (
            sp_stats.triang(c, loc, scale),
            {
                "a": round(loc, 4),
                "b": round(loc + scale, 4),
                "m": round(loc + c * scale, 4),
            },
        )
    raise KeyError(dist_id)


def _ad_statistic(data: np.ndarray, dist) -> float:
    """Anderson-Darling A² statistic for a fully specified distribution."""
    x = np.sort(data)
    n = len(x)
    F = np.clip(dist.cdf(x), 1e-12, 1 - 1e-12)
    s = np.sum((2 * np.arange(1, n + 1) - 1) * (np.log(F) + np.log(1 - F[::-1])))
    return float(-n - s / n)


def _prob_plot_figure(data: np.ndarray, dist, name: str) -> dict:
    x = np.sort(data)
    n = len(x)
    p = (np.arange(1, n + 1) - 0.5) / n
    theo = dist.ppf(p)
    theo = np.where(np.isfinite(theo), theo, np.nan)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=theo,
            y=x,
            mode="markers",
            marker=dict(color=BLUE, size=4, opacity=0.5),
            name="Data",
        )
    )
    lo = float(np.nanmin(theo))
    hi = float(np.nanmax(theo))
    fig.add_trace(
        go.Scatter(
            x=[lo, hi],
            y=[lo, hi],
            mode="lines",
            line=dict(color=RED, dash="dash"),
            name="Reference line",
            showlegend=False,
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="Theoretical quantiles",
        yaxis_title="Observed values",
    )
    return _fig(fig)


def fit_distributions(
    data: list[float], candidates: list[str] | None = None, top_figures: int = 3
) -> dict:
    """Fit candidate distributions to a data column; rank by A-D statistic."""
    x = np.asarray([v for v in data if v is not None], dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 10:
        raise ValueError("need at least 10 valid observations")
    ids = [
        c
        for c in (candidates or [d["id"] for d in FITTABLE_DISTS])
        if any(d["id"] == c for d in FITTABLE_DISTS)
    ]
    if not ids:
        ids = [d["id"] for d in FITTABLE_DISTS]
    results = []
    for dist_id in ids:
        try:
            dist, params = _fit_scipy(dist_id, x)
            if not np.all(np.isfinite(dist.cdf(x))):
                continue
            ad = _ad_statistic(x, dist)
            ks_stat, ks_p = sp_stats.kstest(x, dist.cdf)
            results.append(
                {
                    "id": dist_id,
                    "name": next(
                        d["name"] for d in FITTABLE_DISTS if d["id"] == dist_id
                    ),
                    "params": params,
                    "ad": round(ad, 4),
                    "ks": round(float(ks_stat), 4),
                    "ks_p": round(float(ks_p), 4),
                }
            )
        except (ValueError, RuntimeError):
            continue
    results.sort(key=lambda r: r["ad"])
    for r in results[:top_figures]:
        dist, _ = _fit_scipy(r["id"], x)
        r["figure"] = _prob_plot_figure(x, dist, r["name"])
    return {"results": results, "n": len(x)}

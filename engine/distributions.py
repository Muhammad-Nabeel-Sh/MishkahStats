"""Distribution explorer — desktop port of features/distributions.py.

Pure compute module: every function takes plain parameters and returns
JSON-able dicts (plotly figures keep ``template="plotly_dark"``). No ``st.*``
calls, no I/O. The HTTP layer lives in ``routers/distributions.py``.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from scipy import stats as sp_stats
from scipy.special import gammaln

BLUE = "#4C78A8"
RED = "#E45756"
GREEN = "#54A24B"

_LAYOUT = dict(template="plotly_dark", margin=dict(l=10, r=10, t=30, b=10))


def _fig(fig: go.Figure) -> dict:
    """JSON-safe plotly dict (numpy types converted)."""
    return fig.to_plotly_json()


def _fmt(value) -> float | None:
    """Format a moment value for JSON (NaN/inf become None)."""
    if value is None:
        return None
    v = float(value)
    if not np.isfinite(v):
        return None
    return round(v, 4)


def _num(value) -> float:
    return float(value) if np.isfinite(value) else 0.0


def _pmf_bars(x, y, x_title="k", y_title="P(X = k)", height=350, dtick=None):
    fig = go.Figure(go.Bar(x=x, y=y, marker_color=BLUE, width=0.7))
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


def _pdf_line(x, pdf, x_title="x", y_title="f(x)", height=350, hovertmpl="x=%{x:.2f}<br>f(x)=%{y:.4f}<extra></extra>"):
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(p),
            "variance": _fmt(p * (1 - p)),
            "skewness": _fmt((1 - 2 * p) / np.sqrt(p * (1 - p))),
            "kurtosis": _fmt((1 - 6 * p * (1 - p)) / (p * (1 - p))),
        },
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
        x, pmf, x_title="k (Number of Successes)", y_title="P(X = k)",
        height=350, dtick=max(1, n // 10),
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(skew),
            "kurtosis": _fmt(kurt),
        },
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
        x, pmf, x_title="k (Count)", y_title="P(X = k)",
        height=350, dtick=max(1, x_max // 10),
    )
    normal_note = ""
    if lam >= 10:
        normal_note = (
            " The distribution approximates a Normal(λ, λ) due to the "
            "Central Limit Theorem."
        )
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(lam),
            "variance": _fmt(lam),
            "skewness": _fmt(1 / np.sqrt(lam)),
            "kurtosis": _fmt(1 / lam if lam > 0 else 0),
        },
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
        x, pmf, x_title="k (Trial of First Success)", y_title="P(X = k)",
        height=350, dtick=max(1, x_max // 10),
    )
    mu = 1 / p
    var = (1 - p) / (p**2)
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt((2 - p) / np.sqrt(1 - p)),
            "kurtosis": _fmt(6 + (p**2) / (1 - p)),
        },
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
        x, pmf, x_title="k (Failures)", y_title="P(X = k)",
        height=350, dtick=max(1, x_max // 10),
    )
    mu = r * (1 - p) / p
    var = r * (1 - p) / (p**2)
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt((2 - p) / np.sqrt(r * (1 - p))),
            "kurtosis": _fmt(6 / r + (p**2) / (r * (1 - p))),
        },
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
        x, pmf, x_title="k (Successes in Sample)", y_title="P(X = k)",
        height=350, dtick=1,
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
        + (N - 2 * n) * (N - 2 * K) * (2 * N - n - K - 2)
        / (n * K * (N - K) * (N - n))
        - 6 / (N - 1)
        if var > 0
        else 0
    )
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(skew),
            "kurtosis": _fmt(kurt),
        },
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(0),
            "kurtosis": _fmt(-6 * (n_vals**2 + 1) / (5 * (n_vals**2 - 1))),
        },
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(sigma**2),
            "skewness": _fmt(0),
            "kurtosis": _fmt(0),
        },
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
            x=x, y=pdf, mode="lines", line=dict(color=BLUE, width=2.5),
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
            x=x[mask], y=pdf[mask], mode="lines", fill="tozeroy",
            fillcolor="rgba(228,87,86,0.3)", line=dict(width=0), name=label,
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
        "figure": _fig(fig),
        "metrics": [
            {"label": "Cumulative Probability", "value": f"{sp_stats.norm.cdf(z_val):.4f}"},
            {"label": "P-value (two-tailed)", "value": f"{prob:.4f}"},
        ],
        "moments": None,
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
            x=x, y=pdf_t, mode="lines", line=dict(color=BLUE, width=2.5),
            name=f"t (df={df})",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x, y=pdf_norm, mode="lines",
            line=dict(color=RED, width=1.5, dash="dash"), name="N(0,1)",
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu_t if mu_t is not None else 0),
            "variance": _fmt(var_t if var_t is not None else 0),
            "skewness": _fmt(0),
            "kurtosis": _fmt(kurt_t if kurt_t is not None else 0),
        },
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
            x=x, y=pdf, mode="lines", line=dict(color=BLUE, width=2.5),
            name=f"χ² (df={df})",
        )
    )
    mask = x >= crit
    fig.add_trace(
        go.Scatter(
            x=x[mask], y=pdf[mask], mode="lines", fill="tozeroy",
            fillcolor="rgba(228,87,86,0.3)", line=dict(width=0),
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(df),
            "variance": _fmt(2 * df),
            "skewness": _fmt(np.sqrt(8 / df)),
            "kurtosis": _fmt(12 / df + 3),
        },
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
        2 * d2**2 * (d1 + d2 - 2) / (d1 * (d2 - 2) ** 2 * (d2 - 4))
        if d2 > 4
        else None
    )
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu_f if mu_f is not None else 0),
            "variance": _fmt(var_f if var_f is not None else 0),
            "skewness": _fmt(0),
            "kurtosis": _fmt(0),
        },
        "interpretation": (
            "Ratio of two independent chi-square variables divided by their "
            f"dfs. Mean ≈ **{_num(mu_f):.3f}** (approaches 1 as d₂ → ∞). "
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
    x = np.linspace(0, sp_stats.expon.ppf(0.995, scale=1 / lam), 500)
    pdf = sp_stats.expon.pdf(x, scale=1 / lam)
    fig = _pdf_line(x, pdf)
    mu = 1 / lam
    var = 1 / (lam**2)
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(2),
            "kurtosis": _fmt(6),
        },
        "interpretation": (
            f"Models waiting times between Poisson events with rate "
            f"**λ = {lam:.2f}**. Mean = **{mu:.2f}**, Variance = **{var:.2f}**. "
            "The exponential distribution has the **memoryless property**: "
            "P(X > s+t | X > s) = P(X > t). It is the continuous analogue of "
            "the geometric distribution."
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
    scale = float(params.get("theta", 2.0))
    x = np.linspace(0.001, sp_stats.gamma.ppf(0.995, a=shape, scale=scale), 500)
    pdf = sp_stats.gamma.pdf(x, a=shape, scale=scale)
    fig = _pdf_line(x, pdf)
    mu = shape * scale
    var = shape * (scale**2)
    sk = 2 / np.sqrt(shape)
    kurt = 6 / shape + 3
    special = ""
    if abs(shape - 1) < 0.01:
        special = " When k = 1, this reduces to the **Exponential(λ)** distribution."
    if shape > 5:
        special = " For large k, the Gamma distribution approaches a Normal distribution."
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(sk),
            "kurtosis": _fmt(kurt),
        },
        "interpretation": (
            f"A flexible two-parameter family with shape **k = {shape:.1f}** "
            f"and scale **θ = {scale:.1f}**. Mean = **{mu:.1f}**, Variance = "
            f"**{var:.1f}**. Skewness = {sk:.2f}. The Gamma generalizes the "
            "Exponential (k=1) and Chi-square (k=ν/2, θ=2) distributions."
            f"{special}"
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
        2 * (beta - alpha) * np.sqrt(alpha + beta + 1)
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(sk),
            "kurtosis": _fmt(kurt),
        },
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
    x = np.linspace(a - (b - a) * 0.2, b + (b - a) * 0.2, 500)
    pdf = sp_stats.uniform.pdf(x, a, b - a)
    fig = _pdf_line(x, pdf)
    fig.update_yaxes(tickformat=".2f", range=[-0.1, 1.5 / (b - a)])
    mu = (a + b) / 2
    var = (b - a) ** 2 / 12
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu),
            "variance": _fmt(var),
            "skewness": _fmt(0),
            "kurtosis": _fmt(-6 / 5),
        },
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
    x_max = sp_stats.lognorm.ppf(0.995, s=sigma_ln, scale=np.exp(mu_ln))
    x = np.linspace(0.001, x_max, 500)
    pdf = sp_stats.lognorm.pdf(x, s=sigma_ln, scale=np.exp(mu_ln))
    fig = _pdf_line(x, pdf)
    mu_x = np.exp(mu_ln + sigma_ln**2 / 2)
    var_x = (np.exp(sigma_ln**2) - 1) * np.exp(2 * mu_ln + sigma_ln**2)
    sk_ln = (np.exp(sigma_ln**2) + 2) * np.sqrt(np.exp(sigma_ln**2) - 1)
    kurt_ln = (
        np.exp(4 * sigma_ln**2)
        + 2 * np.exp(3 * sigma_ln**2)
        + 3 * np.exp(2 * sigma_ln**2)
        - 3
    )
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu_x),
            "variance": _fmt(var_x),
            "skewness": _fmt(sk_ln),
            "kurtosis": _fmt(kurt_ln),
        },
        "interpretation": (
            "If **ln(X) ~ N(μ, σ²)**, then **X** is log-normal. Positive-only, "
            f"right-skewed. As **σ = {sigma_ln:.2f}** increases, the "
            "distribution becomes more skewed. Important in biology and "
            "finance where multiplicative effects dominate."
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
    x = np.linspace(0.001, sp_stats.weibull_min.ppf(0.995, c=k_w, scale=lam_w), 500)
    pdf = sp_stats.weibull_min.pdf(x, c=k_w, scale=lam_w)
    fig = _pdf_line(x, pdf)
    mu_w = lam_w * np.exp(gammaln(1 + 1 / k_w))
    var_w = lam_w**2 * (
        np.exp(gammaln(1 + 2 / k_w)) - np.exp(gammaln(1 + 1 / k_w)) ** 2
    )
    if k_w < 1:
        shape_desc = "**decreasing** hazard (infant mortality / early failures)"
    elif abs(k_w - 1) < 0.05:
        shape_desc = "**constant** hazard (equivalent to Exponential distribution)"
    else:
        shape_desc = "**increasing** hazard (wear-out / aging effects)"
    return {
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu_w),
            "variance": _fmt(var_w),
            "skewness": _fmt(0),
            "kurtosis": _fmt(0),
        },
        "interpretation": (
            f"Shape parameter **k = {k_w:.2f}** produces a {shape_desc}. The "
            "Weibull is the only distribution that can model all three hazard "
            "regimes. Originally developed for material strength testing, now "
            "widely used in survival analysis and reliability engineering."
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
            x=x, y=pdf, mode="lines", line=dict(color=BLUE, width=2.5),
            name="Cauchy",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x, y=pdf_norm, mode="lines",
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
        "figure": _fig(fig),
        "moments": None,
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
        "figure": _fig(fig),
        "moments": {
            "mean": _fmt(mu_l),
            "variance": _fmt(var_l),
            "skewness": _fmt(0),
            "kurtosis": _fmt(6 / 5),
        },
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


# =====================================================================
# REGISTRY
# =====================================================================

DISTRIBUTIONS: dict[str, dict] = {
    "bernoulli": {
        "name": "Bernoulli Distribution",
        "type": "Discrete",
        "params": [
            {"name": "p", "label": "Success Probability (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.5},
        ],
        "formula": r"P(X = x) = p^x (1-p)^{1-x}, \quad x \in \{0, 1\}",
        "plot": _bernoulli,
    },
    "binomial": {
        "name": "Binomial Distribution",
        "type": "Discrete",
        "params": [
            {"name": "n", "label": "Number of Trials (n)", "min": 1, "max": 100, "step": 1, "default": 20, "int": True},
            {"name": "p", "label": "Success Probability (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.3},
        ],
        "formula": r"P(X = k) = \binom{n}{k} p^k (1-p)^{n-k}, \quad k = 0, 1, \ldots, n",
        "plot": _binomial,
    },
    "poisson": {
        "name": "Poisson Distribution",
        "type": "Discrete",
        "params": [
            {"name": "lam", "label": "Rate (λ)", "min": 0.1, "max": 20.0, "step": 0.1, "default": 3.0},
        ],
        "formula": r"P(X = k) = \frac{\lambda^k e^{-\lambda}}{k!}, \quad k = 0, 1, 2, \ldots",
        "plot": _poisson,
    },
    "geometric": {
        "name": "Geometric Distribution",
        "type": "Discrete",
        "params": [
            {"name": "p", "label": "Success Probability (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.2},
        ],
        "formula": r"P(X = k) = (1-p)^{k-1} p, \quad k = 1, 2, 3, \ldots",
        "plot": _geometric,
    },
    "negbinom": {
        "name": "Negative Binomial Distribution",
        "type": "Discrete",
        "params": [
            {"name": "r", "label": "Number of Successes (r)", "min": 1, "max": 30, "step": 1, "default": 5, "int": True},
            {"name": "p", "label": "Success Probability (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.3},
        ],
        "formula": r"P(X = k) = \binom{k+r-1}{r-1} p^r (1-p)^k, \quad k = 0, 1, 2, \ldots",
        "plot": _negbinom,
    },
    "hypergeom": {
        "name": "Hypergeometric Distribution",
        "type": "Discrete",
        "params": [
            {"name": "N", "label": "Population Size (N)", "min": 10, "max": 500, "step": 1, "default": 50, "int": True},
            {"name": "K", "label": "Successes in Population (K)", "min": 1, "max": 500, "step": 1, "default": 20, "int": True},
            {"name": "n", "label": "Sample Size (n)", "min": 1, "max": 500, "step": 1, "default": 10, "int": True},
        ],
        "formula": r"P(X = k) = \frac{\binom{K}{k}\binom{N-K}{n-k}}{\binom{N}{n}}",
        "plot": _hypergeom,
    },
    "discrete_uniform": {
        "name": "Discrete Uniform Distribution",
        "type": "Discrete",
        "params": [
            {"name": "a", "label": "Minimum (a)", "min": 0, "max": 20, "step": 1, "default": 1, "int": True},
            {"name": "b", "label": "Maximum (b)", "min": 1, "max": 30, "step": 1, "default": 6, "int": True},
        ],
        "formula": r"P(X = k) = \frac{1}{b - a + 1}, \quad k = a, a+1, \ldots, b",
        "plot": _discrete_uniform,
    },
    "normal": {
        "name": "Normal Distribution",
        "type": "Continuous",
        "params": [
            {"name": "mu", "label": "Mean (μ)", "min": -10.0, "max": 10.0, "step": 0.1, "default": 0.0},
            {"name": "sigma", "label": "Standard Deviation (σ)", "min": 0.1, "max": 5.0, "step": 0.05, "default": 1.0},
        ],
        "formula": r"f(x) = \frac{1}{\sigma\sqrt{2\pi}} \exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)",
        "plot": _normal,
    },
    "std_normal": {
        "name": "Standard Normal Distribution",
        "type": "Continuous",
        "params": [
            {"name": "z", "label": "z-score", "min": -4.0, "max": 4.0, "step": 0.01, "default": 1.96},
            {"name": "tail", "label": "Tail", "kind": "select", "options": ["Two-tailed", "Left-tailed", "Right-tailed"], "default": "Two-tailed"},
        ],
        "formula": r"f(z) = \frac{1}{\sqrt{2\pi}} e^{-z^2/2}",
        "plot": _std_normal,
    },
    "t": {
        "name": "Student's t-Distribution",
        "type": "Continuous",
        "params": [
            {"name": "df", "label": "Degrees of Freedom (ν)", "min": 1, "max": 100, "step": 1, "default": 5, "int": True},
        ],
        "formula": r"f(t) = \frac{\Gamma(\frac{\nu+1}{2})}{\sqrt{\nu\pi}\,\Gamma(\frac{\nu}{2})} \left(1+\frac{t^2}{\nu}\right)^{-\frac{\nu+1}{2}}",
        "plot": _t,
    },
    "chi2": {
        "name": "Chi-Square Distribution",
        "type": "Continuous",
        "params": [
            {"name": "df", "label": "Degrees of Freedom (k)", "min": 1, "max": 50, "step": 1, "default": 5, "int": True},
        ],
        "formula": r"f(x; k) = \frac{x^{k/2-1} e^{-x/2}}{2^{k/2} \Gamma(k/2)}, \quad x > 0",
        "plot": _chi2,
    },
    "f": {
        "name": "F-Distribution",
        "type": "Continuous",
        "params": [
            {"name": "d1", "label": "Numerator df (d₁)", "min": 1, "max": 50, "step": 1, "default": 5, "int": True},
            {"name": "d2", "label": "Denominator df (d₂)", "min": 1, "max": 100, "step": 1, "default": 20, "int": True},
        ],
        "formula": r"f(x; d_1, d_2) = \frac{\sqrt{\frac{(d_1 x)^{d_1} d_2^{d_2}}{(d_1 x + d_2)^{d_1+d_2}}}}{x\,B\!\left(\frac{d_1}{2}, \frac{d_2}{2}\right)}",
        "plot": _f_dist,
    },
    "exponential": {
        "name": "Exponential Distribution",
        "type": "Continuous",
        "params": [
            {"name": "lam", "label": "Rate (λ)", "min": 0.1, "max": 5.0, "step": 0.05, "default": 1.0},
        ],
        "formula": r"f(x) = \lambda e^{-\lambda x}, \quad x \geq 0",
        "plot": _exponential,
    },
    "gamma": {
        "name": "Gamma Distribution",
        "type": "Continuous",
        "params": [
            {"name": "k", "label": "Shape (k)", "min": 0.5, "max": 10.0, "step": 0.1, "default": 2.0},
            {"name": "theta", "label": "Scale (θ)", "min": 0.5, "max": 5.0, "step": 0.1, "default": 2.0},
        ],
        "formula": r"f(x; k, \theta) = \frac{x^{k-1} e^{-x/\theta}}{\theta^k \Gamma(k)}, \quad x > 0",
        "plot": _gamma,
    },
    "beta": {
        "name": "Beta Distribution",
        "type": "Continuous",
        "params": [
            {"name": "alpha", "label": "α (alpha)", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
            {"name": "beta", "label": "β (beta)", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
        ],
        "formula": r"f(x; \alpha, \beta) = \frac{x^{\alpha-1}(1-x)^{\beta-1}}{B(\alpha, \beta)}, \quad 0 \leq x \leq 1",
        "plot": _beta,
    },
    "uniform_cont": {
        "name": "Continuous Uniform Distribution",
        "type": "Continuous",
        "params": [
            {"name": "a", "label": "Minimum (a)", "min": -10.0, "max": 10.0, "step": 0.5, "default": 0.0},
            {"name": "b", "label": "Maximum (b)", "min": -9.5, "max": 10.0, "step": 0.5, "default": 5.0},
        ],
        "formula": r"f(x) = \frac{1}{b - a}, \quad a \leq x \leq b",
        "plot": _uniform_cont,
    },
    "lognormal": {
        "name": "Log-Normal Distribution",
        "type": "Continuous",
        "params": [
            {"name": "mu", "label": "μ (log-scale)", "min": -2.0, "max": 4.0, "step": 0.1, "default": 0.0},
            {"name": "sigma", "label": "σ (log-scale)", "min": 0.1, "max": 2.0, "step": 0.05, "default": 0.5},
        ],
        "formula": r"f(x) = \frac{1}{x\sigma\sqrt{2\pi}} \exp\left(-\frac{(\ln x - \mu)^2}{2\sigma^2}\right), \quad x > 0",
        "plot": _lognormal,
    },
    "weibull": {
        "name": "Weibull Distribution",
        "type": "Continuous",
        "params": [
            {"name": "k", "label": "Shape (k)", "min": 0.3, "max": 5.0, "step": 0.05, "default": 1.5},
            {"name": "lam", "label": "Scale (λ)", "min": 0.5, "max": 5.0, "step": 0.1, "default": 1.0},
        ],
        "formula": r"f(x; k, \lambda) = \frac{k}{\lambda}\left(\frac{x}{\lambda}\right)^{k-1} e^{-(x/\lambda)^k}, \quad x \geq 0",
        "plot": _weibull,
    },
    "cauchy": {
        "name": "Cauchy Distribution",
        "type": "Continuous",
        "params": [
            {"name": "x0", "label": "Location (x₀)", "min": -5.0, "max": 5.0, "step": 0.1, "default": 0.0},
            {"name": "gamma", "label": "Scale (γ)", "min": 0.1, "max": 5.0, "step": 0.05, "default": 1.0},
        ],
        "formula": r"f(x; x_0, \gamma) = \frac{1}{\pi\gamma\left[1 + \left(\frac{x - x_0}{\gamma}\right)^2\right]}",
        "plot": _cauchy,
    },
    "logistic": {
        "name": "Logistic Distribution",
        "type": "Continuous",
        "params": [
            {"name": "mu", "label": "Location (μ)", "min": -10.0, "max": 10.0, "step": 0.1, "default": 0.0},
            {"name": "s", "label": "Scale (s)", "min": 0.2, "max": 5.0, "step": 0.05, "default": 1.0},
        ],
        "formula": r"f(x; \mu, s) = \frac{e^{-(x-\mu)/s}}{s\left(1 + e^{-(x-\mu)/s}\right)^2}",
        "plot": _logistic,
    },
}


def catalog() -> dict:
    """Metadata only (no content/compute) for the UI to build itself."""
    out = []
    for d_id, d in DISTRIBUTIONS.items():
        out.append({
            "id": d_id,
            "name": d["name"],
            "type": d["type"],
            "params": d["params"],
            "formula": d["formula"],
        })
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
    }


def plot_distribution(dist_id: str, params: dict) -> dict:
    entry = DISTRIBUTIONS.get(dist_id)
    if not entry:
        raise KeyError(f"unknown distribution: {dist_id}")
    return entry["plot"](params)


# =====================================================================
# CLT SIMULATOR
# =====================================================================

CLT_SOURCES = [
    {
        "name": "Uniform",
        "params": [
            {"name": "a", "label": "Min (a)", "min": -10.0, "max": 10.0, "step": 1.0, "default": 0.0},
            {"name": "b", "label": "Max (b)", "min": -9.0, "max": 20.0, "step": 1.0, "default": 1.0},
        ],
    },
    {
        "name": "Exponential",
        "params": [
            {"name": "lam", "label": "Rate (λ)", "min": 0.1, "max": 10.0, "step": 0.1, "default": 1.0},
        ],
    },
    {
        "name": "Bernoulli",
        "params": [
            {"name": "p", "label": "p", "min": 0.05, "max": 0.95, "step": 0.05, "default": 0.3},
        ],
    },
    {
        "name": "Chi-Square",
        "params": [
            {"name": "k", "label": "DF (k)", "min": 1, "max": 20, "step": 1, "default": 2, "int": True},
        ],
    },
    {
        "name": "Lognormal",
        "params": [
            {"name": "mu", "label": "μ", "min": -3.0, "max": 3.0, "step": 0.1, "default": 0.0},
            {"name": "sigma", "label": "σ", "min": 0.1, "max": 3.0, "step": 0.1, "default": 1.0},
        ],
    },
]

_CLT_DEFAULTS = {
    "Uniform": {"a": 0.0, "b": 1.0},
    "Exponential": {"lam": 1.0},
    "Bernoulli": {"p": 0.3},
    "Chi-Square": {"k": 2},
    "Lognormal": {"mu": 0.0, "sigma": 1.0},
}


def clt_sim(source: str, params: dict, n: int, reps: int, bins: int,
            show_normal: bool = True, show_qq: bool = True,
            seed: int | None = 42) -> dict:
    rng = np.random.default_rng(seed)
    merged = {**_CLT_DEFAULTS[source], **params}
    if source == "Uniform":
        a, b = merged["a"], merged["b"]
        dist_map = lambda s: rng.uniform(a, b, s)  # noqa: E731
    elif source == "Exponential":
        lam = merged["lam"]
        dist_map = lambda s: rng.exponential(1 / lam, s)  # noqa: E731
    elif source == "Bernoulli":
        p = merged["p"]
        dist_map = lambda s: rng.binomial(1, p, s)  # noqa: E731
    elif source == "Chi-Square":
        k = merged["k"]
        dist_map = lambda s: rng.chisquare(k, s)  # noqa: E731
    else:
        lmu, ls = merged["mu"], merged["sigma"]
        dist_map = lambda s: rng.lognormal(lmu, ls, s)  # noqa: E731

    means = np.array([dist_map(n).mean() for _ in range(reps)])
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
            x=means, nbinsx=bins, marker_color=BLUE, opacity=0.7,
            name="Sample Means", histnorm="probability density",
        )
    )
    if show_normal:
        fig1.add_trace(
            go.Scatter(
                x=x_fit, y=sp_stats.norm.pdf(x_fit, mu_sim, sigma_sim),
                mode="lines", line=dict(color=RED, width=2.5), name="Normal Fit",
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
            x=x_src, y=pdf_src, mode="lines", line=dict(color=GREEN, width=2),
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

    figures = [{"title": "Sample Means", "figure": _fig(fig1)},
               {"title": "Source Distribution", "figure": _fig(fig2)}]

    qq = None
    if show_qq:
        sorted_means = np.sort(means)
        theo_qq = sp_stats.norm.ppf(
            np.linspace(0.001, 0.999, len(sorted_means)), mu_sim, sigma_sim
        )
        fig3 = go.Figure(
            go.Scatter(
                x=theo_qq, y=sorted_means, mode="markers",
                marker=dict(color=BLUE, size=3, opacity=0.5), name="Q-Q",
            )
        )
        qq_min = min(theo_qq.min(), sorted_means.min())
        qq_max = max(theo_qq.max(), sorted_means.max())
        fig3.add_trace(
            go.Scatter(
                x=[qq_min, qq_max], y=[qq_min, qq_max], mode="lines",
                line=dict(color=RED, dash="dash"), showlegend=False,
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
        verdict = "✅ Cannot reject Normality" if ok else "❌ Reject Normality (p < 0.05)"
        normality = f"**Normality Test:** {text}  {verdict}"

    skew = float(sp_stats.skew(means))
    kurt = float(sp_stats.kurtosis(means))
    skew_desc = (
        "(nearly symmetric)" if abs(skew) < 0.3
        else "(moderately skewed)" if abs(skew) < 1 else "(highly skewed)"
    )
    kurt_desc = (
        "(mesokurtic, near Normal)" if abs(kurt) < 0.3
        else "(leptokurtic, heavy tails)" if kurt > 0.3
        else "(platykurtic, light tails)"
    )
    if n >= 30:
        n_note = f"✅ With n = {n} ≥ 30, the sampling distribution is approximately Normal regardless of the source shape."
    elif n >= 10:
        n_note = f"⚠️ With n = {n}, the CLT is working — the distribution is becoming bell-shaped. Try increasing n toward 30."
    else:
        n_note = f"⚠️ With n = {n} < 10, the sampling distribution may still resemble the source. Increase n to see the CLT in action."

    explanation = "\n\n".join([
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
    ])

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
    {
        "name": "Normal",
        "params": [
            {"name": "mu", "label": "Mean (μ)", "min": -5.0, "max": 5.0, "step": 1.0, "default": 0.0},
            {"name": "sigma", "label": "SD (σ)", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.0},
        ],
    },
    {
        "name": "t",
        "params": [
            {"name": "df", "label": "DF", "min": 1, "max": 50, "step": 1, "default": 5, "int": True},
        ],
    },
    {
        "name": "Chi-Square",
        "params": [
            {"name": "df", "label": "DF", "min": 1, "max": 30, "step": 1, "default": 5, "int": True},
        ],
    },
    {
        "name": "F",
        "params": [
            {"name": "d1", "label": "d₁", "min": 1, "max": 30, "step": 1, "default": 5, "int": True},
            {"name": "d2", "label": "d₂", "min": 1, "max": 50, "step": 1, "default": 20, "int": True},
        ],
    },
    {
        "name": "Exponential",
        "params": [
            {"name": "lam", "label": "Rate (λ)", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.0},
        ],
    },
    {
        "name": "Gamma",
        "params": [
            {"name": "k", "label": "Shape (k)", "min": 0.5, "max": 10.0, "step": 0.1, "default": 2.0},
            {"name": "theta", "label": "Scale (θ)", "min": 0.5, "max": 5.0, "step": 0.1, "default": 2.0},
        ],
    },
    {
        "name": "Beta",
        "params": [
            {"name": "alpha", "label": "α", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
            {"name": "beta", "label": "β", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
        ],
    },
    {
        "name": "Uniform",
        "params": [
            {"name": "a", "label": "Min", "min": -5.0, "max": 5.0, "step": 1.0, "default": 0.0},
            {"name": "b", "label": "Max", "min": -4.0, "max": 10.0, "step": 1.0, "default": 5.0},
        ],
    },
    {
        "name": "Logistic",
        "params": [
            {"name": "mu", "label": "μ", "min": -5.0, "max": 5.0, "step": 1.0, "default": 0.0},
            {"name": "s", "label": "s", "min": 0.2, "max": 5.0, "step": 0.1, "default": 1.0},
        ],
    },
    {
        "name": "Cauchy",
        "params": [
            {"name": "x0", "label": "x₀", "min": -5.0, "max": 5.0, "step": 1.0, "default": 0.0},
            {"name": "gamma", "label": "γ", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.0},
        ],
    },
]

_OVERLAY_DEFAULTS = {
    "Normal": {"mu": 0.0, "sigma": 1.0},
    "t": {"df": 5},
    "Chi-Square": {"df": 5},
    "F": {"d1": 5, "d2": 20},
    "Exponential": {"lam": 1.0},
    "Gamma": {"k": 2.0, "theta": 2.0},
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
        return sp_stats.gamma.pdf(x, a=p["k"], scale=p["theta"])
    if name == "Beta":
        return sp_stats.beta.pdf(x, p["alpha"], p["beta"])
    if name == "Uniform":
        return sp_stats.uniform.pdf(x, p["a"], p["b"] - p["a"])
    if name == "Logistic":
        return sp_stats.logistic.pdf(x, loc=p["mu"], scale=p["s"])
    if name == "Cauchy":
        return sp_stats.cauchy.pdf(x, loc=p["x0"], scale=p["gamma"])
    raise KeyError(name)


def overlay(dist1: str, params1: dict, dist2: str, params2: dict) -> dict:
    x = np.linspace(-8, 8, 1000)
    pdf1 = _overlay_pdf(dist1, params1, x)
    pdf2 = _overlay_pdf(dist2, params2, x)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x, y=pdf1, mode="lines", line=dict(color=BLUE, width=2.5),
            name=dist1,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x, y=pdf2, mode="lines", line=dict(color=RED, width=2.5),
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

SAMPLING_DISTS = ["Normal", "Exponential", "Gamma", "Beta", "Uniform", "Lognormal"]

_SAMPLING_SPECS = {
    "Normal": {"rvs": lambda rng, n: rng.normal(0, 1, n),
               "pdf": lambda x: sp_stats.norm.pdf(x, 0, 1)},
    "Exponential": {"rvs": lambda rng, n: rng.exponential(1, n),
                    "pdf": lambda x: sp_stats.expon.pdf(x)},
    "Gamma": {"rvs": lambda rng, n: rng.gamma(2, 2, n),
              "pdf": lambda x: sp_stats.gamma.pdf(x, a=2, scale=2)},
    "Beta": {"rvs": lambda rng, n: rng.beta(2, 5, n),
             "pdf": lambda x: sp_stats.beta.pdf(x, 2, 5)},
    "Uniform": {"rvs": lambda rng, n: rng.uniform(0, 1, n),
                "pdf": lambda x: sp_stats.uniform.pdf(x, 0, 1)},
    "Lognormal": {"rvs": lambda rng, n: rng.lognormal(0, 0.5, n),
                  "pdf": lambda x: sp_stats.lognorm.pdf(x, s=0.5)},
}


def sampling(dist: str, n: int, bins: int, seed: int | None = 42) -> dict:
    rng = np.random.default_rng(seed)
    spec = _SAMPLING_SPECS[dist]
    sample = spec["rvs"](rng, n)
    x = np.linspace(max(0.001, sample.min()), sample.max(), 500)
    fig = go.Figure()
    fig.add_trace(
        go.Histogram(
            x=sample, nbinsx=bins, histnorm="probability density",
            marker_color=BLUE, opacity=0.6, name="Sample",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x, y=spec["pdf"](x), mode="lines", line=dict(color=RED, width=2.5),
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
        "name": "Normal",
        "discrete": False,
        "params": [
            {"name": "mu", "label": "Mean (μ)", "min": -10.0, "max": 10.0, "step": 0.5, "default": 0.0},
            {"name": "sigma", "label": "Std Dev (σ)", "min": 0.1, "max": 10.0, "step": 0.1, "default": 1.0},
        ],
    },
    {
        "name": "Uniform",
        "discrete": False,
        "params": [
            {"name": "a", "label": "Min (a)", "min": -100.0, "max": 0.0, "step": 1.0, "default": 0.0},
            {"name": "b", "label": "Max (b)", "min": 0.5, "max": 1000.0, "step": 1.0, "default": 100.0},
        ],
    },
    {
        "name": "Binomial",
        "discrete": True,
        "params": [
            {"name": "n", "label": "Trials (n)", "min": 1, "max": 1000, "step": 1, "default": 10, "int": True},
            {"name": "p", "label": "Prob (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.5},
        ],
    },
    {
        "name": "Poisson",
        "discrete": True,
        "params": [
            {"name": "lam", "label": "Lambda (λ)", "min": 0.1, "max": 100.0, "step": 0.1, "default": 5.0},
        ],
    },
    {
        "name": "Exponential",
        "discrete": False,
        "params": [
            {"name": "lam", "label": "Rate (λ)", "min": 0.01, "max": 10.0, "step": 0.01, "default": 1.0},
        ],
    },
    {
        "name": "Gamma",
        "discrete": False,
        "params": [
            {"name": "k", "label": "Shape (k)", "min": 0.1, "max": 20.0, "step": 0.1, "default": 2.0},
            {"name": "theta", "label": "Scale (θ)", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0},
        ],
    },
    {
        "name": "Beta",
        "discrete": False,
        "params": [
            {"name": "alpha", "label": "Alpha (α)", "min": 0.1, "max": 20.0, "step": 0.1, "default": 2.0},
            {"name": "beta", "label": "Beta (β)", "min": 0.1, "max": 20.0, "step": 0.1, "default": 5.0},
        ],
    },
    {
        "name": "Lognormal",
        "discrete": False,
        "params": [
            {"name": "mu", "label": "Mean-log (μ)", "min": -5.0, "max": 5.0, "step": 0.1, "default": 0.0},
            {"name": "sigma", "label": "Sigma-log (σ)", "min": 0.01, "max": 5.0, "step": 0.01, "default": 1.0},
        ],
    },
    {
        "name": "Bernoulli",
        "discrete": True,
        "params": [
            {"name": "p", "label": "Prob (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.5},
        ],
    },
    {
        "name": "Student's t",
        "discrete": False,
        "params": [
            {"name": "df", "label": "DF (ν)", "min": 1, "max": 200, "step": 1, "default": 10, "int": True},
        ],
    },
    {
        "name": "Chi-Square",
        "discrete": False,
        "params": [
            {"name": "df", "label": "DF (k)", "min": 1, "max": 200, "step": 1, "default": 10, "int": True},
        ],
    },
    {
        "name": "F",
        "discrete": False,
        "params": [
            {"name": "d1", "label": "DF1", "min": 1, "max": 100, "step": 1, "default": 10, "int": True},
            {"name": "d2", "label": "DF2", "min": 1, "max": 200, "step": 1, "default": 20, "int": True},
        ],
    },
    {
        "name": "Weibull",
        "discrete": False,
        "params": [
            {"name": "k", "label": "Shape (k)", "min": 0.1, "max": 10.0, "step": 0.1, "default": 1.5},
            {"name": "lam", "label": "Scale (λ)", "min": 0.1, "max": 100.0, "step": 0.1, "default": 10.0},
        ],
    },
    {
        "name": "Geometric",
        "discrete": True,
        "params": [
            {"name": "p", "label": "Prob (p)", "min": 0.01, "max": 0.99, "step": 0.01, "default": 0.2},
        ],
    },
    {
        "name": "Hypergeometric",
        "discrete": True,
        "params": [
            {"name": "N", "label": "Population (N)", "min": 10, "max": 10000, "step": 10, "default": 100, "int": True},
            {"name": "K", "label": "Successes (K)", "min": 5, "max": 5000, "step": 5, "default": 30, "int": True},
            {"name": "n", "label": "Sample (n)", "min": 5, "max": 1000, "step": 5, "default": 20, "int": True},
        ],
    },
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
        return rng.exponential(1 / p["lam"], n)
    if name == "Gamma":
        return rng.gamma(p["k"], p["theta"], n)
    if name == "Beta":
        return rng.beta(p["alpha"], p["beta"], n)
    if name == "Lognormal":
        return rng.lognormal(p["mu"], p["sigma"], n)
    if name == "Bernoulli":
        return rng.binomial(1, p["p"], n)
    if name == "Student's t":
        return sp_stats.t.rvs(p["df"], size=n, random_state=rng)
    if name == "Chi-Square":
        return rng.chisquare(p["df"], n)
    if name == "F":
        return sp_stats.f.rvs(p["d1"], p["d2"], size=n, random_state=rng)
    if name == "Weibull":
        return p["lam"] * rng.weibull(p["k"], n)
    if name == "Geometric":
        return rng.geometric(p["p"], n)
    if name == "Hypergeometric":
        return rng.hypergeometric(p["K"], p["N"] - p["K"], p["n"], n)
    raise KeyError(name)


_RDG_DEFAULTS = {d["name"]: {prm["name"]: prm["default"] for prm in d["params"]}
                 for d in RDG_DISTS}


def generate(dist: str, params: dict, rows: int, cols: int,
             seed: int | None = 42, clamp_min=None, clamp_max=None,
             round_decimals=None, force_int: bool = False) -> dict:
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
            [float(columns[c][i]) if not force_int else int(columns[c][i])
             for c in columns]
            for i in range(preview_rows)
        ],
    }

    describe = []
    for c in columns:
        v = columns[c]
        describe.append({
            "column": c,
            "count": rows,
            "mean": round(float(np.mean(v)), 4),
            "std": round(float(np.std(v, ddof=1)), 4) if rows > 1 else None,
            "min": round(float(np.min(v)), 4),
            "max": round(float(np.max(v)), 4),
        })

    import io
    import csv as _csv
    buf = io.StringIO()
    writer = _csv.writer(buf)
    writer.writerow(list(columns.keys()))
    for i in range(rows):
        writer.writerow([float(columns[c][i]) if not force_int else int(columns[c][i])
                         for c in columns])
    csv_text = buf.getvalue()

    return {
        "preview": preview,
        "describe": describe,
        "csv": csv_text,
        "summary": {
            "shape": [rows, cols],
            "distribution": dist,
            "parameters": list(merged.values()),
        },
    }

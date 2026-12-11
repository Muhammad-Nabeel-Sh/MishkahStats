"""Distribution Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from scipy import stats

from .shared import finalize_figure


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


def histogram_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    skew = float(_num(controls, "skewness", 0.0))
    bins = int(_num(controls, "bins", 30))
    show_kde = bool(_num(controls, "show_kde", True))
    dist_type = _opt(controls, "distribution", "Normal")

    np.random.seed(42 + int(skew * 10))
    if dist_type == "Normal":
        data = np.random.normal(skew * 0.5, 1, n)
    elif dist_type == "Skewed":
        data = np.random.gamma(2 if skew >= 0 else 3, 1, n) - (2 if skew >= 0 else 3)
        if skew < 0:
            data = -data
    else:
        data = np.random.uniform(-1.5, 1.5, n)

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=data, nbinsx=bins, name="Frequency",
                               marker_color="#4C78A8", opacity=0.75))
    if show_kde:
        kde_x = np.linspace(min(data), max(data), 300)
        kde_y = stats.gaussian_kde(data)(kde_x)
        fig.add_trace(go.Scatter(x=kde_x, y=kde_y * n * (max(data) - min(data)) / bins,
                                 mode="lines", name="KDE", line=dict(color="#E45756", width=2)))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      hovermode="x unified", legend=dict(orientation="h", y=1.1))
    return finalize_figure(fig, height=400)


def kde_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 300))
    bw = float(_num(controls, "bandwidth", 0.5))
    multimodal = bool(_num(controls, "show_multimodal", False))
    dist_type = _opt(controls, "distribution", "Normal")

    np.random.seed(42)
    if dist_type == "Normal":
        data = np.random.normal(0, 1, n)
    elif dist_type == "Skewed":
        data = np.random.gamma(2, 1, n)
    else:
        data = np.concatenate([np.random.normal(-2, 0.7, n // 2), np.random.normal(2, 0.7, n // 2)])
    if multimodal and dist_type != "Bimodal":
        data = np.concatenate([data, np.random.normal(3, 0.5, n // 2)])

    kde_x = np.linspace(min(data) - 1, max(data) + 1, 500)
    try:
        kde = stats.gaussian_kde(data, bw_method=bw)
        kde_y = kde(kde_x)
    except Exception:
        kde_y = np.zeros_like(kde_x)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=kde_x, y=kde_y, fill="tozeroy", mode="lines",
                             name="Density", line=dict(color="#4C78A8", width=3),
                             hovertemplate="x = %{x:.2f}<br>density = %{y:.4f}<extra></extra>"))
    rug_y = np.full_like(data, -0.02)
    fig.add_trace(go.Scatter(x=data, y=rug_y, mode="markers", name="Data",
                             marker=dict(color="#E45756", size=3, symbol="line-ns-open")))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      hovermode="x unified", yaxis_title="Density")
    return finalize_figure(fig, height=400)


def boxplot_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 50))
    n_groups = int(_num(controls, "num_groups", 3))
    show_outliers = bool(_num(controls, "show_outliers", True))
    spread = float(_num(controls, "variance_spread", 1.0))

    np.random.seed(42)
    groups, names = [], []
    for i in range(n_groups):
        d = np.random.normal(i * spread, 0.5 + i * 0.15, n)
        if not show_outliers:
            d = np.clip(d, -3 + i * spread, 3 + i * spread)
        groups.append(d)
        names.append(f"Group {chr(65 + i)}")

    fig = go.Figure()
    for i, (d, name) in enumerate(zip(groups, names)):
        fig.add_trace(go.Box(y=d, name=name, marker_color=px.colors.qualitative.Plotly[i],
                             boxpoints="outliers" if show_outliers else False,
                             hovertemplate=f"{name}<br>y = %{{y:.2f}}<extra></extra>"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      hovermode="x unified", yaxis_title="Value")
    return finalize_figure(fig, height=400)


def violin_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 80))
    n_groups = int(_num(controls, "num_groups", 3))
    show_box = bool(_num(controls, "show_box", True))
    separation = float(_num(controls, "separation", 1.0))

    np.random.seed(42)
    groups, names = [], []
    for i in range(n_groups):
        d = np.random.normal(i * separation, 0.5, n)
        groups.append(d)
        names.append(f"Group {chr(65 + i)}")

    fig = go.Figure()
    for i, (d, name) in enumerate(zip(groups, names)):
        fig.add_trace(go.Violin(y=d, name=name, box_visible=show_box, meanline_visible=True,
                                line_color=px.colors.qualitative.Plotly[i],
                                fillcolor=px.colors.qualitative.Plotly[i], opacity=0.6,
                                hovertemplate=f"{name}<br>y = %{{y:.2f}}<extra></extra>"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      hovermode="x unified", yaxis_title="Value")
    return finalize_figure(fig, height=400)


def qq_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    dist_type = _opt(controls, "data_distribution", "Normal")
    tail_param = float(_num(controls, "tail_param", 2.0))

    np.random.seed(42)
    if dist_type == "Normal":
        data = np.random.normal(0, 1, n)
    elif dist_type == "Heavy-tailed (t)":
        data = np.random.standard_t(tail_param, n)
    elif dist_type == "Skewed":
        data = np.random.gamma(tail_param, 1, n)
    else:
        data = np.random.uniform(-1.5, 1.5, n)

    os = np.sort(data)
    # Hazen plotting positions retain sample tails.
    theoretical = stats.norm.ppf((np.arange(1, n + 1) - 0.5) / n)
    r, _ = stats.pearsonr(theoretical, os)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=theoretical, y=os, mode="markers", name="Observed",
                             marker=dict(color="#4C78A8", size=5),
                             hovertemplate="Theoretical: %{x:.2f}<br>Observed: %{y:.2f}<extra></extra>"))
    # Reference line for raw data: the normal with the sample mean and SD,
    # y = mean + sd * z (the identity only after standardising).
    line_x = np.linspace(min(theoretical), max(theoretical), 10)
    line_y = data.mean() + data.std(ddof=1) * line_x
    fig.add_trace(go.Scatter(x=line_x, y=line_y, mode="lines", name="Normal (mean + SD·z)",
                             line=dict(color="#E45756", dash="dash")))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Theoretical Quantiles", yaxis_title="Observed Quantiles",
                      annotations=[dict(x=0.05, y=0.95, xref="paper", yref="paper",
                                        text=f"r = {r:.3f}", showarrow=False,
                                        font=dict(color="white", size=14))])
    return finalize_figure(fig, height=400)


def pp_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    dist_type = _opt(controls, "distribution", "Normal")

    np.random.seed(42)
    if dist_type == "Normal":
        data = np.random.normal(0, 1, n)
    elif dist_type == "Skewed":
        data = np.random.gamma(2, 1, n)
    elif dist_type == "Heavy-tailed":
        data = np.random.standard_t(3, n)
    else:
        data = np.random.uniform(-2, 2, n)

    data_sorted = np.sort(data)
    emp_p = (np.arange(1, n + 1) - 0.5) / n
    theo_p = stats.norm.cdf((data_sorted - np.mean(data)) / np.std(data))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=theo_p, y=emp_p, mode="markers", marker=dict(color="#4C78A8", size=4),
                             name="Observed", hovertemplate="Theoretical P=%{x:.3f}<br>Empirical P=%{y:.3f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color="red", dash="dash"),
                             name="Ideal (Normal)"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Theoretical Cumulative Probability",
                      yaxis_title="Empirical Cumulative Probability",
                      xaxis=dict(range=[0, 1]), yaxis=dict(range=[0, 1]))
    return finalize_figure(fig, height=400)


def raincloud_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 80))
    n_groups = int(_num(controls, "num_groups", 3))
    effect = float(_num(controls, "separation", 1.0))
    show_box = bool(_num(controls, "show_box", True))

    np.random.seed(42)
    groups = [np.random.normal(i * effect, 0.8, n) for i in range(n_groups)]
    names = [f"Group {chr(65+i)}" for i in range(n_groups)]
    fig = go.Figure()
    for i, (d, name) in enumerate(zip(groups, names)):
        color = px.colors.qualitative.Plotly[i]
        kde_x = np.linspace(d.min() - 0.5, d.max() + 0.5, 200)
        kde_y = stats.gaussian_kde(d)(kde_x)
        kde_y = kde_y / kde_y.max() * 0.35
        fig.add_trace(go.Scatter(x=kde_x + i, y=kde_y, mode="lines", fill="tozeroy",
                                 name=f"{name} density", line=dict(color=color), showlegend=False,
                                 hovertemplate="%{x:.2f}<extra></extra>"))
        jitter = np.random.uniform(-0.1, 0.1, len(d))
        fig.add_trace(go.Scatter(x=np.full_like(d, i) + jitter, y=d, mode="markers",
                                 marker=dict(color=color, size=4, opacity=0.5), showlegend=False,
                                 hovertemplate="%{y:.2f}<extra></extra>"))
        if show_box:
            fig.add_trace(go.Box(y=d, name=name, marker_color=color, boxmean="sd",
                                 width=0.15, showlegend=False))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis=dict(tickmode="array", tickvals=list(range(n_groups)), ticktext=names),
                      yaxis_title="Value")
    return finalize_figure(fig, height=400)


def stem_leaf_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 60))
    dist = _opt(controls, "distribution", "Normal")

    np.random.seed(42)
    if dist == "Normal":
        d = np.random.normal(50, 15, n)
    elif dist == "Skewed":
        d = np.random.gamma(2, 20, n) + 10
    elif dist == "Bimodal":
        d = np.concatenate([np.random.normal(30, 8, n // 2), np.random.normal(70, 8, n // 2)])
    else:
        d = np.random.uniform(10, 90, n)
    d = np.round(d).astype(int)
    d = d[(d >= 0)]
    stems = d // 10
    leaves = d % 10
    us = np.sort(np.unique(stems))
    stem_vals = [str(s) for s in us]
    leaf_vals = [" ".join(str(l) for l in np.sort(leaves[stems == s])) for s in us]
    fig = go.Figure(data=[go.Table(
        header=dict(values=["Stem", "Leaf"], font=dict(size=14), align="left", fill_color="#1E1E1E"),
        cells=dict(values=[stem_vals, leaf_vals], font=dict(family="monospace", size=13),
                   align="left", height=24, fill_color="#2D2D2D"),
    )])
    fig.update_layout(template="plotly_dark", height=max(26 * len(us) + 60, 200), margin=dict(l=10, r=10, t=10, b=10))
    return finalize_figure(fig, height=None)


def frequency_polygon_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    bins = int(_num(controls, "bins", 10))
    dist = _opt(controls, "distribution", "Normal")

    np.random.seed(42)
    if dist == "Normal":
        d = np.random.normal(0, 1, n)
    elif dist == "Skewed":
        d = np.random.gamma(2, 1, n)
    else:
        d = np.concatenate([np.random.normal(-1.5, 0.7, n // 2), np.random.normal(1.5, 0.7, n // 2)])
    counts, edges = np.histogram(d, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    fig = go.Figure()
    fig.add_trace(go.Bar(x=centers, y=counts, width=np.diff(edges),
                         marker=dict(color="#4C78A8", opacity=0.4), name="Histogram"))
    fig.add_trace(go.Scatter(x=centers, y=counts, mode="lines+markers",
                             line=dict(color="#E45756", width=3), marker=dict(size=8),
                             name="Frequency Polygon"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Value", yaxis_title="Frequency")
    return finalize_figure(fig, height=400)


def polar_density_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    modes = _opt(controls, "modes", "1 (Uniform)")
    bw = float(_num(controls, "bandwidth", 0.3))

    np.random.seed(42)
    if modes == "1 (Uniform)":
        theta = np.random.uniform(0, 2 * np.pi, n)
    elif modes == "2 (Bimodal)":
        theta = np.concatenate([np.random.vonmises(0, 2, n // 2), np.random.vonmises(np.pi, 2, n // 2)])
    else:
        theta = np.concatenate([
            np.random.vonmises(0, 3, n // 3),
            np.random.vonmises(2 * np.pi / 3, 3, n // 3),
            np.random.vonmises(4 * np.pi / 3, 3, n // 3),
        ])
    theta = theta % (2 * np.pi)
    kde_x = np.linspace(0, 2 * np.pi, 200)
    kde = stats.gaussian_kde(theta, bw_method=bw)
    kde_y = kde(kde_x)
    kde_y = kde_y / max(kde_y) * 100
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=kde_y, theta=np.degrees(kde_x), mode="lines",
                                  line=dict(color="#4C78A8", width=3), fill="toself", name="Density"))
    fig.add_trace(go.Scatterpolar(r=np.full(n, 5), theta=np.degrees(theta), mode="markers",
                                  marker=dict(color="#E45756", size=2, opacity=0.3), name="Data",
                                  hoverinfo="skip"))
    fig.update_layout(height=450, margin=dict(l=40, r=40, t=30, b=40),
                      polar=dict(angularaxis=dict(tickmode="array", tickvals=[0, 90, 180, 270],
                                                  ticktext=["0°", "90°", "180°", "270°"])))
    return finalize_figure(fig, height=450)


def pdf_plot_graph(controls, dataset=None):
    dist = _opt(controls, "distribution", "Normal")
    n_range = int(_num(controls, "x_range", 4))

    np.random.seed(42)
    x = np.linspace(-n_range, n_range, 500)
    x_pos = np.linspace(0.001, 2 * n_range, 500)
    if dist == "Normal":
        mu = float(_num(controls, "mean", 0.0))
        sigma = float(_num(controls, "std_dev", 1.0))
        y = stats.norm.pdf(x, mu, sigma)
    elif dist == "t (Student)":
        df = int(_num(controls, "t_df", 10))
        y = stats.t.pdf(x, df)
    elif dist == "F":
        df1 = int(_num(controls, "f_df1", 5))
        df2 = int(_num(controls, "f_df2", 20))
        y = stats.f.pdf(x_pos, df1, df2)
        x = x_pos
    elif dist == "Chi-square":
        df = int(_num(controls, "chi_df", 5))
        y = stats.chi2.pdf(x_pos, df)
        x = x_pos
    elif dist == "Exponential":
        rate = float(_num(controls, "rate", 1.0))
        y = stats.expon.pdf(x_pos, scale=1 / rate)
        x = x_pos
    elif dist == "Beta":
        a = float(_num(controls, "alpha", 2.0))
        b = float(_num(controls, "beta", 2.0))
        x = np.linspace(0.001, 0.999, 500)
        y = stats.beta.pdf(x, a, b)
    else:
        shape = float(_num(controls, "shape", 2.0))
        scale = float(_num(controls, "scale", 1.0))
        y = stats.gamma.pdf(x_pos, a=shape, scale=scale)
        x = x_pos
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", fill="tozeroy", line=dict(color="#4C78A8", width=3),
                             name=dist, hovertemplate="x=%{x:.2f}<br>PDF=%{y:.4f}<extra></extra>"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10), xaxis_title="x", yaxis_title="Density")
    return finalize_figure(fig, height=400)


def pareto_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    k = int(_num(controls, "num_categories", 7))

    np.random.seed(42)
    probs = np.random.dirichlet(np.ones(k) * 0.5)
    counts = np.random.multinomial(n, probs)
    cats = [f"Category {i+1}" for i in range(k)]
    order = np.argsort(-counts)
    cats_sorted = [cats[i] for i in order]
    counts_sorted = counts[order]
    cum_pct = np.cumsum(counts_sorted) / n * 100
    fig = go.Figure()
    fig.add_trace(go.Bar(x=cats_sorted, y=counts_sorted, name="Frequency",
                         marker=dict(color="#4C78A8"), hovertemplate="%{y}<extra></extra>"))
    fig.add_trace(go.Scatter(x=cats_sorted, y=cum_pct, mode="lines+markers", name="Cumulative %",
                             yaxis="y2", line=dict(color="#E45756", width=3), marker=dict(size=8),
                             hovertemplate="%{y:.1f}%<extra></extra>"))
    fig.add_hline(y=80, line=dict(color="gray", dash="dash"), opacity=0.5)
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Category", yaxis_title="Frequency",
                      yaxis2=dict(overlaying="y", side="right", range=[0, 110], title="Cumulative %",
                                  tickformat=".0f"),
                      hovermode="x unified")
    return finalize_figure(fig, height=400)


def dot_plot_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 50))
    dist = _opt(controls, "distribution", "Normal")
    jitter = float(_num(controls, "jitter", 0.2))

    np.random.seed(42)
    if dist == "Normal":
        d = np.random.normal(0, 1, n)
    elif dist == "Skewed":
        d = np.random.gamma(2, 1, n)
    else:
        d = np.concatenate([np.random.normal(-1.5, 0.6, n // 2), np.random.normal(1.5, 0.6, n // 2)])
    y_jitter = np.random.uniform(-jitter, jitter, n)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d, y=y_jitter, mode="markers", marker=dict(color="#4C78A8", size=5, opacity=0.6),
                             name="Data", hovertemplate="Value=%{x:.2f}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color="gray", width=1, dash="dot"), opacity=0.5)
    fig.update_layout(height=200, margin=dict(l=10, r=10, t=30, b=10), xaxis_title="Value",
                      yaxis=dict(visible=False), hovermode="x", showlegend=False)
    return finalize_figure(fig, height=200)


def population_pyramid_graph(controls, dataset=None):
    n = int(_num(controls, "population_k", 100))
    skew = float(_num(controls, "age_skew", 0.0))
    dev = float(_num(controls, "sex_deviation", 0.0))

    np.random.seed(42)
    age_groups = ["0-4", "5-9", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39",
                  "40-44", "45-49", "50-54", "55-59", "60-64", "65-69", "70-74", "75-79", "80+"]
    k = len(age_groups)
    ages = np.arange(k)
    base = np.exp(-0.1 * ages + skew * 0.05 * ages)
    base = base / base.sum() * n
    male = base * (0.5 + dev * 0.1) + np.random.uniform(-1, 1, k) * 0.5
    female = base * (0.5 - dev * 0.1) + np.random.uniform(-1, 1, k) * 0.5
    male = np.maximum(male, 0)
    female = np.maximum(female, 0)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=-male, y=age_groups, orientation="h", name="Male", marker_color="#4C78A8",
                         hovertemplate="%{x:.1f}K<extra></extra>"))
    fig.add_trace(go.Bar(x=female, y=age_groups, orientation="h", name="Female", marker_color="#E45756",
                         hovertemplate="%{x:.1f}K<extra></extra>"))
    fig.update_layout(height=450, margin=dict(l=10, r=10, t=30, b=10), xaxis_title="Population (K)",
                      yaxis_title="Age Group", barmode="overlay", hovermode="y unified")
    return finalize_figure(fig, height=450)


def ridgeline_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    n_groups = int(_num(controls, "num_groups", 5))
    separation = float(_num(controls, "separation", 2.0))
    overlap = float(_num(controls, "overlap", 0.5))

    np.random.seed(42)
    groups = [np.random.normal(i * separation * overlap, 1 + i * 0.1, n) for i in range(n_groups)]
    names = [f"Group {chr(65+i)}" for i in range(n_groups)]
    fig = go.Figure()
    x_min = min(g.min() for g in groups) - 1
    x_max = max(g.max() for g in groups) + 1
    x_grid = np.linspace(x_min, x_max, 300)
    for i, (d, name) in enumerate(zip(reversed(groups), reversed(names))):
        kde = stats.gaussian_kde(d)
        y_dens = kde(x_grid)
        y_dens = y_dens / y_dens.max() * 0.8
        idx = n_groups - 1 - i
        base = idx
        fig.add_trace(go.Scatter(x=x_grid, y=y_dens + base, mode="lines", fill="tozeroy", name=name,
                                 line=dict(color=px.colors.qualitative.Plotly[idx % 10], width=1.5),
                                 hovertemplate=f"{name}<br>x = %{{x:.2f}}<br>density = %{{y:.2f}}<extra></extra>"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10), xaxis_title="Value",
                      yaxis=dict(showticklabels=False), hovermode="x unified")
    return finalize_figure(fig, height=400)


# =========================
# CONTROLS SCHEMAS + HELP
# =========================

_HIST_HELP = {
    "interpretation": ["Bell shape = normal distribution", "Tail on right = positive skew",
                       "Tail on left = negative skew", "Gaps = potential outliers/modes", "KDE = smooth density estimate"],
    "when_to_use": ["Explore data distribution shape", "Check for normality or skewness",
                    "Identify outliers and gaps", "Compare to theoretical distributions"],
    "tests": ["Shapiro-Wilk (normality)", "Kolmogorov-Smirnov", "Anderson-Darling", "t-test, ANOVA (assumptions)"],
    "mistake": ["Bin width dramatically changes appearance. Too few bins hide detail, too many create noise. Always try multiple bin widths before interpreting shape."],
}

_KDE_HELP = {
    "interpretation": ["Peak = most common value region", "Spread = variance of data", "Multiple peaks = multimodal", "Bandwidth controls smoothness"],
    "when_to_use": ["Compare distributions smoothly", "Identify modes and shape", "Assess normality visually", "Overlay multiple groups"],
    "tests": ["t-test / ANOVA", "Kruskal-Wallis", "Kolmogorov-Smirnov", "Permutation tests"],
    "mistake": ["KDE can oversmooth bimodal data with large bandwidth, hiding real structure. Conversely, small bandwidth can create spurious peaks from noise."],
}

_BOX_HELP = {
    "interpretation": ["Center line = median", "Box = IQR (middle 50%)", "Whiskers = 1.5xIQR range",
                       "Dots = potential outliers", "Non-overlapping = group diff"],
    "when_to_use": ["Compare groups at a glance", "Identify outliers visually", "Assess symmetry & spread", "Before parametric tests"],
    "tests": ["t-test (2 groups)", "ANOVA (3+ groups)", "Mann-Whitney U", "Kruskal-Wallis"],
    "mistake": ["Overlapping boxes do NOT guarantee non-significance. Median outside the other's box is a rough heuristic, not a formal test. Always verify with proper testing."],
}

_VIOLIN_HELP = {
    "interpretation": ["Width = density of observations", "Narrow sections = sparse data", "Wide sections = dense data",
                       "Symmetry = normal distribution", "Boxplot inside = summary stats"],
    "when_to_use": ["Replace boxplot for distribution shape", "Detect multimodality in groups",
                    "Compare shape + spread + central tendency", "Assess normality assumptions"],
    "tests": ["ANOVA", "Kruskal-Wallis", "Welch's t-test", "Permutation test"],
    "mistake": ["Violin plots can be misleading with very small samples (n < 15) because the KDE over-interprets sparse data. Use boxplots or stripcharts for small samples."],
}

_QQ_HELP = {
    "interpretation": ["Points on diagonal = normal", "S-curve = heavy/light tails", "Curve above line = right skew",
                       "Curve below line = left skew", "r near 1 approx normal"],
    "when_to_use": ["Check normality assumption", "Identify distribution shape", "Detect outliers in tails", "Before t-test, ANOVA, regression"],
    "tests": ["Shapiro-Wilk", "Kolmogorov-Smirnov", "Anderson-Darling", "D'Agostino-Pearson"],
    "mistake": ["Small samples (n < 30) produce noisy Q-Q plots that can look non-normal even when data are normal. Always complement with a formal test for small n."],
}

_PP_HELP = {
    "interpretation": ["Points on diagonal = normal", "S-curve = heavy tails", "Points above = right skew", "Points below = left skew"],
    "when_to_use": ["Assess normality assumption", "Complement to Q-Q plot", "Sensitive to center deviations", "Visual goodness-of-fit check"],
    "tests": ["Shapiro-Wilk test", "Kolmogorov-Smirnov", "Anderson-Darling", "D'Agostino-Pearson"],
    "mistake": ["P-P plots are less sensitive to tail departures than Q-Q plots. Use both for a complete normality assessment."],
}

_RAINCLOUD_HELP = {
    "interpretation": ["Cloud = density shape", "Rain = individual data points", "Box = median & IQR", "Combines all three views"],
    "when_to_use": ["Replace boxplot for richer view", "Show distribution + raw data", "Modern alternative to violin", "Best for medium n (20-200)"],
    "tests": ["Independent t-test", "Mann-Whitney U", "Welch's t-test", "One-way ANOVA"],
    "mistake": ["Rainclouds need sufficient n to show meaningful density. With n < 15, the KDE cloud is unreliable and raw dots alone are preferable."],
}

_STEMLEAF_HELP = {
    "interpretation": ["Stem = leading digit(s)", "Leaf = trailing digit", "Row length = frequency", "Preserves exact values"],
    "when_to_use": ["Small datasets (< 200)", "Quick distribution view", "Paper-and-pencil stats", "Classroom teaching tool"],
    "tests": ["Kolmogorov-Smirnov", "Shapiro-Wilk", "Anderson-Darling", "Visual shape assessment"],
    "mistake": ["Choose stem unit carefully — too few stems loses detail, too many creates sparse rows. Aim for 10-20 stems."],
}

_FREQPOLY_HELP = {
    "interpretation": ["Points at bin midpoints", "Line = distribution shape", "Area under polygon = N", "Smoother than histogram"],
    "when_to_use": ["Overlay multiple distributions", "Compare group shapes", "Cumulative frequency curve", "Smooth frequency display"],
    "tests": ["Chi-square GOF test", "Kolmogorov-Smirnov", "Anderson-Darling", "Distribution fit test"],
    "mistake": ["Bin count changes polygon shape. Fewer bins = smoother but less detail. Always try multiple bin widths."],
}

_POLARD_HELP = {
    "interpretation": ["Angle = direction", "Radius = density", "Peaks = preferred direction", "Troughs = avoided direction"],
    "when_to_use": ["Circular / directional data", "Wind direction analysis", "Seasonal pattern data", "Animal movement bearings"],
    "tests": ["Rayleigh test", "V-test", "Watson-Williams test", "Circular ANOVA"],
    "mistake": ["Circular data wraps at 0°/360° — linear KDE gives wrong density at boundary. Use von Mises-based KDE."],
}

_PDF_HELP = {
    "interpretation": ["Area under curve = 1", "Height = relative likelihood", "Peak = most probable region", "Spread = parameter variance"],
    "when_to_use": ["Understand distribution shapes", "Compare theoretical PDFs", "Learn parameter effects", "Check data-model fit"],
    "tests": ["GOF (KS, AD, CVM tests)", "Q-Q plot assessment", "Parameter estimation", "MLE / Bayesian inference"],
    "mistake": ["PDF > 1 is normal — PDF is a density, not a probability. Only the integral over a range gives probability."],
}

_PARETO_HELP = {
    "interpretation": ["Bars sorted descending", "Line = cumulative percent", "80% line = Pareto principle", "Top few = majority of effect"],
    "when_to_use": ["Quality control analysis", "Identify vital few vs many", "Prioritize improvements", "Resource allocation"],
    "tests": ["Chi-square GOF", "Lorenz curve", "Gini coefficient", "Concentration indices"],
    "mistake": ["80/20 is a guideline not a law. Actual split depends on your data. Always check the actual cumulative curve."],
}

_DOT_HELP = {
    "interpretation": ["Each dot = one observation", "Horizontal spread = distribution", "Stacked dots = multiple values", "Gaps = empty regions"],
    "when_to_use": ["Small datasets (n < 100)", "Show exact distribution", "Identify clusters and gaps", "Complement to boxplot"],
    "tests": ["One-sample t-test", "Wilcoxon signed-rank", "Sign test", "Shapiro-Wilk normality"],
    "mistake": ["Random jitter can mislead. Use fixed seed for reproducibility. Beeswarm is more accurate."],
}

_PYRAMID_HELP = {
    "interpretation": ["Left = male, Right = female", "Wide base = high birth rate", "Narrow top = lower life exp", "Bulges = baby boom cohorts"],
    "when_to_use": ["Demographic analysis", "Population structure", "Age-sex distribution", "Policy and planning"],
    "tests": ["Chi-square independence", "Age standardization", "Dependency ratio", "Life table analysis"],
    "mistake": ["Different scales on left/right axes mislead. Always use the same scale on both sides for fair comparison."],
}

_RIDGELINE_HELP = {
    "interpretation": ["Each ridge = group density", "Peak shift = group difference", "Width = group variance", "Overlap = group similarity"],
    "when_to_use": ["Compare many groups' distributions", "Show distribution change over time", "Replace overlaid KDEs (less cluttered)", "Visualize group-level patterns"],
    "tests": ["Kruskal-Wallis", "One-way ANOVA", "Fligner-Killeen (variance)", "Kolmogorov-Smirnov (pairwise)"],
    "mistake": ["Ridgelines can obscure fine details when many groups are plotted. Limit to 5-7 groups and use consistent bandwidth across groups."],
}


GRAPHS = {
    "Histogram": _spec("histogram", histogram_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 1000, "step": 10, "default": 200},
        {"name": "skewness", "kind": "number", "min": -3, "max": 3, "step": 0.1, "default": 0, "help": "Negative = left skew, Positive = right skew, 0 = symmetric"},
        {"name": "bins", "kind": "number", "min": 5, "max": 100, "step": 1, "default": 30},
        {"name": "show_kde", "kind": "boolean", "default": True},
        {"name": "distribution", "kind": "select", "options": ["Normal", "Skewed", "Uniform"], "default": "Normal"},
    ], _HIST_HELP),
    "Density / KDE Plot": _spec("density-kde-plot", kde_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 1000, "step": 10, "default": 300},
        {"name": "bandwidth", "kind": "select_slider", "options": [0.05, 0.1, 0.2, 0.5, 1.0, 2.0], "default": 0.5, "help": "Smaller = more detail (risk overfitting), Larger = smoother"},
        {"name": "show_multimodal", "kind": "boolean", "default": False},
        {"name": "distribution", "kind": "select", "options": ["Normal", "Skewed", "Bimodal"], "default": "Normal"},
    ], _KDE_HELP),
    "Boxplot": _spec("boxplot", boxplot_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 10, "default": 50},
        {"name": "num_groups", "kind": "select", "options": [1, 2, 3, 4], "default": 3},
        {"name": "show_outliers", "kind": "boolean", "default": True},
        {"name": "variance_spread", "kind": "number", "min": 0.2, "max": 3.0, "step": 0.1, "default": 1.0, "help": "Higher = more variability between groups"},
    ], _BOX_HELP),
    "Violin Plot": _spec("violin-plot", violin_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 10, "default": 80},
        {"name": "num_groups", "kind": "select", "options": [1, 2, 3], "default": 3},
        {"name": "show_box", "kind": "boolean", "default": True},
        {"name": "separation", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 1.0},
    ], _VIOLIN_HELP),
    "Q-Q Plot": _spec("q-q-plot", qq_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 500, "step": 10, "default": 100},
        {"name": "data_distribution", "kind": "select", "options": ["Normal", "Heavy-tailed (t)", "Skewed", "Uniform"], "default": "Normal"},
        {"name": "tail_param", "kind": "number", "min": 0.5, "max": 5.0, "step": 0.1, "default": 2.0, "help": "t dist: lower df = heavier tails. Skew: higher = more skew.",
         "show_if": {"data_distribution": ["Heavy-tailed (t)", "Skewed"]}},
    ], _QQ_HELP),
    "Normal P-P Plot": _spec("normal-p-p-plot", pp_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 100},
        {"name": "distribution", "kind": "select", "options": ["Normal", "Skewed", "Heavy-tailed", "Uniform"], "default": "Normal"},
    ], _PP_HELP),
    "Raincloud Plot": _spec("raincloud-plot", raincloud_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 200, "step": 10, "default": 80},
        {"name": "num_groups", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "separation", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 1.0},
        {"name": "show_box", "kind": "boolean", "default": True},
    ], _RAINCLOUD_HELP),
    "Stem-and-Leaf Plot": _spec("stem-and-leaf-plot", stem_leaf_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 200, "step": 10, "default": 60},
        {"name": "distribution", "kind": "select", "options": ["Normal", "Skewed", "Bimodal", "Uniform"], "default": "Normal"},
    ], _STEMLEAF_HELP),
    "Frequency Polygon": _spec("frequency-polygon", frequency_polygon_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 10, "default": 100},
        {"name": "bins", "kind": "number", "min": 5, "max": 30, "step": 1, "default": 10},
        {"name": "distribution", "kind": "select", "options": ["Normal", "Skewed", "Bimodal"], "default": "Normal"},
    ], _FREQPOLY_HELP),
    "Polar Density Plot": _spec("polar-density-plot", polar_density_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 500, "step": 10, "default": 200},
        {"name": "modes", "kind": "select", "options": ["1 (Uniform)", "2 (Bimodal)", "3 (Trimodal)"], "default": "1 (Uniform)"},
        {"name": "bandwidth", "kind": "number", "min": 0.1, "max": 1.0, "step": 0.05, "default": 0.3},
    ], _POLARD_HELP),
    "Probability Density Function Plot": _spec("pdf-plot", pdf_plot_graph, [
        {"name": "distribution", "kind": "select",
         "options": ["Normal", "t (Student)", "F", "Chi-square", "Exponential", "Beta", "Gamma"], "default": "Normal"},
        {"name": "x_range", "kind": "number", "min": 1, "max": 10, "step": 1, "default": 4},
        {"name": "mean", "kind": "number", "min": -3.0, "max": 3.0, "step": 0.1, "default": 0.0, "show_if": {"distribution": ["Normal"]}},
        {"name": "std_dev", "kind": "number", "min": 0.1, "max": 3.0, "step": 0.1, "default": 1.0, "show_if": {"distribution": ["Normal"]}},
        {"name": "t_df", "kind": "number", "min": 1, "max": 50, "step": 1, "default": 10, "show_if": {"distribution": ["t (Student)"]}},
        {"name": "f_df1", "kind": "number", "min": 1, "max": 30, "step": 1, "default": 5, "show_if": {"distribution": ["F"]}},
        {"name": "f_df2", "kind": "number", "min": 1, "max": 50, "step": 1, "default": 20, "show_if": {"distribution": ["F"]}},
        {"name": "chi_df", "kind": "number", "min": 1, "max": 30, "step": 1, "default": 5, "show_if": {"distribution": ["Chi-square"]}},
        {"name": "rate", "kind": "number", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.0, "show_if": {"distribution": ["Exponential"]}},
        {"name": "alpha", "kind": "number", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0, "show_if": {"distribution": ["Beta"]}},
        {"name": "beta", "kind": "number", "min": 0.1, "max": 10.0, "step": 0.1, "default": 2.0, "show_if": {"distribution": ["Beta"]}},
        {"name": "shape", "kind": "number", "min": 0.1, "max": 5.0, "step": 0.1, "default": 2.0, "show_if": {"distribution": ["Gamma"]}},
        {"name": "scale", "kind": "number", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.0, "show_if": {"distribution": ["Gamma"]}},
    ], _PDF_HELP),
    "Pareto Chart": _spec("pareto-chart", pareto_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 1000, "step": 10, "default": 200},
        {"name": "num_categories", "kind": "select", "options": [5, 6, 7, 8, 10], "default": 7},
    ], _PARETO_HELP),
    "Dot Plot": _spec("dot-plot", dot_plot_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 10, "default": 50},
        {"name": "distribution", "kind": "select", "options": ["Normal", "Skewed", "Bimodal"], "default": "Normal"},
        {"name": "jitter", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.2},
    ], _DOT_HELP),
    "Population Pyramid": _spec("population-pyramid", population_pyramid_graph, [
        {"name": "population_k", "kind": "number", "min": 10, "max": 1000, "step": 10, "default": 100},
        {"name": "age_skew", "kind": "number", "min": -2.0, "max": 2.0, "step": 0.1, "default": 0.0},
        {"name": "sex_deviation", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.1, "default": 0.0},
    ], _PYRAMID_HELP),
    "Ridgeline Plot": _spec("ridgeline-plot", ridgeline_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 300, "step": 10, "default": 100},
        {"name": "num_groups", "kind": "select", "options": [3, 5, 7], "default": 5},
        {"name": "separation", "kind": "number", "min": 0.5, "max": 4.0, "step": 0.1, "default": 2.0},
        {"name": "overlap", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.5, "help": "Lower = more separation between densities"},
    ], _RIDGELINE_HELP),
}

"""Correlation Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from scipy import stats

from .shared import finalize_figure, _gen_corr


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


def scatter_plot_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    r = float(_num(controls, "correlation", 0.5))
    noise = float(_num(controls, "noise", 0.2))
    add_outlier = bool(_num(controls, "add_outlier", False))
    show_line = bool(_num(controls, "show_line", True))

    np.random.seed(42)
    x, y = _gen_corr(n, r, noise, outlier=add_outlier)
    # Measurement noise on y: the underlying relationship keeps the chosen
    # correlation, the observed one is attenuated as noise grows.
    if noise > 0:
        jitter = np.random.normal(0, noise, n)
        if add_outlier:
            jitter[-1] = 0.0
        y = y + jitter
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name="Data",
            marker=dict(color="#4C78A8", size=6, opacity=0.7),
            hovertemplate="x = %{x:.2f}<br>y = %{y:.2f}<extra></extra>",
        )
    )
    if show_line:
        slope, intercept, r_val, p_val, _ = stats.linregress(x, y)
        line_x = np.linspace(min(x), max(x), 100)
        line_y = slope * line_x + intercept
        fig.add_trace(
            go.Scatter(
                x=line_x,
                y=line_y,
                mode="lines",
                name=f"r = {r_val:.3f}",
                line=dict(color="#E45756", width=2),
            )
        )
    fig.update_layout(
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="X",
        yaxis_title="Y",
    )
    return finalize_figure(fig, height=400)


def correlation_heatmap_graph(controls, dataset=None):
    n_vars = int(_opt(controls, "num_variables", 5))
    strength = float(_num(controls, "strength", 0.5))
    show_annot = bool(_num(controls, "show_values", True))
    cluster = bool(_num(controls, "cluster_order", False))

    np.random.seed(42)
    n = n_vars
    cov = np.full((n, n), strength * 0.4)
    np.fill_diagonal(cov, 1.0)
    for i in range(n):
        for j in range(n):
            cov[i, j] += np.random.uniform(-0.2, 0.2)
            cov[j, i] = cov[i, j]
    np.fill_diagonal(cov, 1.0)
    eigvals = np.linalg.eigvalsh(cov)
    if min(eigvals) <= 0:
        cov += np.eye(n) * (abs(min(eigvals)) + 0.01)
    data = np.random.multivariate_normal(np.zeros(n), cov, 200)
    corr = np.corrcoef(data.T)
    labels = [f"V{i + 1}" for i in range(n)]
    if cluster:
        from scipy.cluster.hierarchy import linkage, leaves_list

        try:
            link = linkage(corr, method="average")
            order = leaves_list(link)
            corr = corr[order][:, order]
            labels = [labels[i] for i in order]
        except Exception:
            pass
    fig = go.Figure(
        data=go.Heatmap(
            z=corr,
            x=labels,
            y=labels,
            text=np.round(corr, 2) if show_annot else None,
            texttemplate="%{text}" if show_annot else None,
            colorscale="RdBu_r",
            zmin=-1,
            zmax=1,
            hovertemplate="%{x} vs %{y}: %{z:.3f}<extra></extra>",
        )
    )
    fig.update_layout(
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="",
        yaxis_title="",
    )
    return finalize_figure(fig, height=400)


def bubble_plot_graph(controls, dataset=None):
    n = int(_num(controls, "num_points", 50))
    r = float(_num(controls, "xy_correlation", 0.3))
    size_effect = float(_num(controls, "size_correlation", 0.6))
    show_color = bool(_num(controls, "color_third", True))

    np.random.seed(42)
    n_actual = n
    x, y_base = _gen_corr(n_actual, r, 0.3)
    size = np.random.uniform(5, 40, n_actual) * (
        1 + size_effect * (y_base - np.mean(y_base))
    )
    size = np.clip(size, 5, 80)
    color = np.random.uniform(0, 100, n_actual) if show_color else None
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y_base,
            mode="markers",
            marker=dict(
                size=size,
                color=color,
                colorscale="Viridis",
                showscale=show_color,
                opacity=0.7,
                line=dict(color="white", width=0.5),
            ),
            hovertemplate="x = %{x:.2f}<br>y = %{y:.2f}<br>size = %{marker.size:.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="X",
        yaxis_title="Y",
    )
    return finalize_figure(fig, height=400)


def monotonic_vs_linear_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    rel_type = _opt(controls, "relationship_type", "Linear")
    noise = float(_num(controls, "noise_level", 0.3))
    show_pearson = bool(_num(controls, "show_pearson", True))
    show_spearman = bool(_num(controls, "show_spearman", True))

    np.random.seed(42)
    x = np.random.uniform(-3, 3, n)
    if rel_type == "Linear":
        y = x + np.random.normal(0, noise, n)
    elif rel_type == "Quadratic (U-shape)":
        y = x**2 + np.random.normal(0, noise, n)
    elif rel_type == "Exponential":
        y = np.exp(x / 2) + np.random.normal(0, noise, n)
    else:
        y = np.sin(x * 2) + np.random.normal(0, noise, n)
    r_p, _ = stats.pearsonr(x, y)
    r_s, _ = stats.spearmanr(x, y)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name="Data",
            marker=dict(color="#4C78A8", size=5, opacity=0.7),
            hovertemplate="x = %{x:.2f}<br>y = %{y:.2f}<extra></extra>",
        )
    )
    title = ""
    if show_pearson:
        title += f"Pearson r = {r_p:.3f}"
    if show_spearman:
        if title:
            title += " | "
        title += f"Spearman rho = {r_s:.3f}"
    fig.update_layout(
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="X",
        yaxis_title="Y",
        title=title if title else None,
    )
    return finalize_figure(fig, height=400)


def scatterplot_matrix_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 150))
    n_vars = int(_opt(controls, "num_variables", 4))
    corr = float(_num(controls, "corr_strength", 0.5))

    np.random.seed(42)
    k = n_vars
    cov = np.full((k, k), corr)
    for i in range(k):
        cov[i, i] = 1.0
    data = np.random.multivariate_normal(np.zeros(k), cov, n)
    col_names = [f"Var {i+1}" for i in range(k)]
    df = pd.DataFrame(data, columns=col_names)
    fig = px.scatter_matrix(df, dimensions=col_names, opacity=0.5)
    fig.update_traces(marker=dict(size=3))
    fig.update_layout(margin=dict(l=10, r=10, t=30, b=10))
    return finalize_figure(fig, height=600)


def hexbin_plot_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 1000))
    r = float(_num(controls, "correlation", 0.3))
    gridsize = int(_num(controls, "hex_size", 25))
    colorscale = _opt(controls, "colorscale", "Viridis")

    np.random.seed(42)
    x = np.random.normal(0, 1, n)
    y = r * x + np.sqrt(1 - r**2) * np.random.normal(0, 1, n)
    fig = go.Figure()
    fig.add_trace(
        go.Histogram2d(
            x=x,
            y=y,
            nbinsx=gridsize,
            nbinsy=gridsize,
            colorscale=colorscale,
            hovertemplate="x: %{x:.2f}<br>y: %{y:.2f}<br>count: %{z}<extra></extra>",
        )
    )
    fig.update_layout(
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="X",
        yaxis_title="Y",
    )
    return finalize_figure(fig, height=400)


# =========================
# HELP DICTS
# =========================

_SCATTER_HELP = {
    "interpretation": ["Upward slope = positive r", "Downward slope = negative r",
                       "Tight cluster = strong correlation", "Wide scatter = weak correlation",
                       "Single outlier can change r"],
    "when_to_use": ["Assess relationship direction & strength", "Detect outliers and non-linearity",
                    "Check homoscedasticity", "Explore two continuous variables"],
    "tests": ["Pearson correlation", "Spearman correlation", "Linear regression",
              "Correlation test"],
    "mistake": ["Correlation does NOT imply causation. A strong r could be spurious, confounded, or driven by outliers. Always visualize first."],
}

_HEATMAP_HELP = {
    "interpretation": ["Red = positive correlation", "Blue = negative correlation",
                       "Dark = strong relationship", "White/light = weak relationship",
                       "Diagonal = variable with itself (r=1)"],
    "when_to_use": ["Check multicollinearity", "Explore many variable relationships",
                    "Identify variable clusters", "Before regression / factor analysis"],
    "tests": ["Pearson correlation matrix", "Spearman correlation matrix",
              "Variance Inflation Factor (VIF)", "Factor analysis"],
    "mistake": ["Visual patterns can be misleading when variables have different scales. Always use standardized (rank or z-score) data for correlation heatmaps."],
}

_BUBBLE_HELP = {
    "interpretation": ["Position = X-Y relationship", "Bubble size = third variable",
                       "Color = fourth variable", "Larger bubbles draw attention"],
    "when_to_use": ["Show 3-4 variables at once", "Highlight weighted importance",
                    "Population/economic data", "Risk-benefit visualizations"],
    "tests": ["Weighted correlation", "Multiple regression", "Weighted least squares",
              "Meta-analysis (forest plots)"],
    "mistake": ["Bubble area (not diameter) should encode the third variable. Using diameter exaggerates differences and misleads the viewer."],
}

_MONOTONIC_HELP = {
    "interpretation": ["Pearson = linear relationship", "Spearman = monotonic relationship",
                       "Big diff (r vs rho) = non-linear", "r near 0 but rho large = monotonic"],
    "when_to_use": ["Test if relationship is linear", "Choose Pearson vs Spearman",
                    "Detect non-linear patterns", "Understand correlation choice"],
    "tests": ["Pearson correlation", "Spearman correlation", "Kendall's tau",
              "Distance correlation"],
    "mistake": ["Pearson r near 0 does NOT mean no relationship - it only means no linear relationship. Always visualize: a U-shape can have r approx 0."],
}

_SPLOM_HELP = {
    "interpretation": ["Each panel = bivariate scatter", "Diagonal = each variable vs itself",
                       "Tight ellipse = strong correlation", "Row/col patterns = multivariate structure"],
    "when_to_use": ["Explore many variable pairs at once", "Detect multicollinearity patterns",
                    "Identify multivariate outliers", "EDA for high-dimensional data"],
    "tests": ["Pearson correlation matrix", "Variance Inflation Factor (VIF)",
              "Bartlett's sphericity test", "MANOVA assumptions check"],
    "mistake": ["SPLOMs become unreadable with >10 variables. Use correlation heatmap or PCA for higher dimensions."],
}

_HEXBIN_HELP = {
    "interpretation": ["Hexagon color = point density", "Bright = many overlapping points",
                       "Dark/sparse = few points", "Shape reveals correlation pattern"],
    "when_to_use": ["Large n with overplotting", "Dense scatter data (n > 500)",
                    "Alternative to scatterplots", "Visualize 2D density"],
    "tests": ["Pearson correlation", "Spearman correlation", "Linear regression",
              "2D Kolmogorov-Smirnov"],
    "mistake": ["Hexbin plots hide individual outliers. Always complement with a standard scatterplot if outlier detection is important."],
}


# =========================
# GRAPHS CATALOG
# =========================

GRAPHS = {
    "Scatterplot": _spec("scatterplot", scatter_plot_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 500, "step": 10, "default": 100},
        {"name": "correlation", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.05, "default": 0.5,
         "help": "Strength and direction of relationship"},
        {"name": "noise", "kind": "number", "min": 0.05, "max": 1.0, "step": 0.05, "default": 0.2,
         "help": "Higher = more scatter around the line"},
        {"name": "add_outlier", "kind": "boolean", "default": False},
        {"name": "show_line", "kind": "boolean", "default": True},
    ], _SCATTER_HELP),
    "Correlation Heatmap": _spec("correlation-heatmap", correlation_heatmap_graph, [
        {"name": "num_variables", "kind": "select", "options": [4, 5, 6, 7, 8], "default": 5},
        {"name": "strength", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.5,
         "help": "How strongly variables are correlated on average"},
        {"name": "show_values", "kind": "boolean", "default": True},
        {"name": "cluster_order", "kind": "boolean", "default": False,
         "help": "Group similar correlations together"},
    ], _HEATMAP_HELP),
    "Bubble Plot": _spec("bubble-plot", bubble_plot_graph, [
        {"name": "num_points", "kind": "number", "min": 10, "max": 200, "step": 10, "default": 50},
        {"name": "xy_correlation", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.05, "default": 0.3},
        {"name": "size_correlation", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.6,
         "help": "How strongly bubble size relates to y-value"},
        {"name": "color_third", "kind": "boolean", "default": True},
    ], _BUBBLE_HELP),
    "Monotonic vs Linear Correlation": _spec("monotonic-vs-linear-correlation", monotonic_vs_linear_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 300, "step": 10, "default": 100},
        {"name": "relationship_type", "kind": "select",
         "options": ["Linear", "Quadratic (U-shape)", "Exponential", "Sine (Periodic)"],
         "default": "Linear"},
        {"name": "noise_level", "kind": "number", "min": 0.0, "max": 2.0, "step": 0.05, "default": 0.3},
        {"name": "show_pearson", "kind": "boolean", "default": True},
        {"name": "show_spearman", "kind": "boolean", "default": True},
    ], _MONOTONIC_HELP),
    "Scatterplot Matrix (SPLOM)": _spec("scatterplot-matrix-splom", scatterplot_matrix_graph, [
        {"name": "sample_size", "kind": "number", "min": 30, "max": 500, "step": 10, "default": 150},
        {"name": "num_variables", "kind": "select", "options": [3, 4, 5, 6], "default": 4},
        {"name": "corr_strength", "kind": "number", "min": 0.0, "max": 0.95, "step": 0.05, "default": 0.5},
    ], _SPLOM_HELP),
    "Hexbin Plot": _spec("hexbin-plot", hexbin_plot_graph, [
        {"name": "sample_size", "kind": "number", "min": 100, "max": 5000, "step": 100, "default": 1000},
        {"name": "correlation", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.05, "default": 0.3},
        {"name": "hex_size", "kind": "number", "min": 10, "max": 50, "step": 5, "default": 25,
         "help": "Smaller = more bins, larger = smoother"},
        {"name": "colorscale", "kind": "select",
         "options": ["Viridis", "Plasma", "Inferno", "Magma", "Blues"], "default": "Viridis"},
    ], _HEXBIN_HELP),
}

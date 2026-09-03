"""Meta-Analysis Visualizations — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from .shared import finalize_figure, _gen_meta_data, _gen_meta_bias


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


def forest_plot_graph(controls, dataset=None):
    n_studies = int(_num(controls, "n_studies", 10))
    eff = float(_num(controls, "effect", 0.3))
    hetero = float(_num(controls, "heterogeneity", 0.3))
    np.random.seed(42)
    k = n_studies
    ses = np.random.uniform(0.1, 0.5, k)
    log_ors = np.random.normal(eff, hetero, k)
    lower = log_ors - 1.96 * ses
    upper = log_ors + 1.96 * ses
    ors = np.exp(log_ors)
    or_lower = np.exp(lower)
    or_upper = np.exp(upper)
    studies = [f"Study {i+1}" for i in range(k)]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ors,
            y=studies,
            mode="markers",
            marker=dict(color="#4C78A8", size=10),
            error_x=dict(
                type="data",
                symmetric=False,
                array=or_upper - ors,
                arrayminus=ors - or_lower,
                width=5,
                color="#4C78A8",
            ),
            hovertemplate="%{y}<br>OR=%{x:.2f} "
            "[%{customdata[0]:.2f}, %{customdata[1]:.2f}]<extra></extra>",
            customdata=np.column_stack([or_lower, or_upper]),
        )
    )
    fig.add_vline(x=1, line=dict(color="gray", dash="dash"), opacity=0.5)
    fig.add_vline(
        x=np.exp(eff), line=dict(color="#E45756", width=3, dash="dot"), opacity=0.7
    )
    fig.update_layout(
        template="plotly_dark",
        height=max(30 * k, 200),
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Odds Ratio (log scale)",
        xaxis=dict(type="log"),
        yaxis_title="",
        hovermode="y",
    )
    return finalize_figure(fig, height=None)


def funnel_graph(controls, dataset=None):
    n = int(_num(controls, "n_studies", 25))
    bias = float(_opt(controls, "publication_bias", 0.0))
    het = float(_num(controls, "heterogeneity", 0.1))
    eff, se = _gen_meta_bias(n, 0.3, het, bias)
    pooled = np.sum(eff / se**2) / np.sum(1 / se**2)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=eff,
            y=se,
            mode="markers",
            marker=dict(color="#4C78A8", size=7),
            name="Studies",
            hovertemplate="Effect=%{x:.3f}<br>SE=%{y:.4f}<extra></extra>",
        )
    )
    y_grid = np.linspace(min(se), max(se), 50)
    fig.add_trace(
        go.Scatter(
            x=pooled - 1.96 * y_grid,
            y=y_grid,
            mode="lines",
            line=dict(color="gray", dash="dash"),
            showlegend=False,
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=pooled + 1.96 * y_grid,
            y=y_grid,
            mode="lines",
            line=dict(color="gray", dash="dash"),
            showlegend=False,
            fill="tonexty",
            fillcolor="rgba(128,128,128,0.08)",
            hoverinfo="skip",
        )
    )
    fig.add_vline(x=pooled, line=dict(color="#E45756", width=2), opacity=0.7)
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Effect Size",
        yaxis_title="Standard Error",
        yaxis=dict(autorange="reversed"),
    )
    return finalize_figure(fig, height=400)


def galbraith_graph(controls, dataset=None):
    n = int(_num(controls, "n_studies", 25))
    het = float(_num(controls, "heterogeneity", 0.1))
    eff, se = _gen_meta_data(n, 0.3, het)
    prec = 1 / se
    z = eff / se
    pooled = np.sum(eff / se**2) / np.sum(1 / se**2)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=prec,
            y=z,
            mode="markers",
            marker=dict(color="#4C78A8", size=7),
            name="Studies",
            hovertemplate="Precision=%{x:.2f}<br>z=%{y:.2f}<extra></extra>",
        )
    )
    x_line = np.linspace(0, max(prec) * 1.05, 100)
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=pooled * x_line,
            mode="lines",
            line=dict(color="#E45756", width=2.5),
            name=f"Pooled ({pooled:.3f})",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=pooled * x_line + 2,
            mode="lines",
            line=dict(color="gray", dash="dash"),
            showlegend=False,
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=pooled * x_line - 2,
            mode="lines",
            line=dict(color="gray", dash="dash"),
            showlegend=False,
            fill="tonexty",
            fillcolor="rgba(128,128,128,0.08)",
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Precision (1/SE)",
        yaxis_title="z-score (Effect/SE)",
        hovermode="closest",
    )
    return finalize_figure(fig, height=400)


def baujat_graph(controls, dataset=None):
    n = int(_num(controls, "n_studies", 20))
    het = float(_num(controls, "heterogeneity", 0.3))
    outlier = float(_num(controls, "outlier_effect", 0.0))
    eff, se = _gen_meta_data(n, 0.3, het)
    if outlier > 0:
        eff[-1] += outlier
    w = 1 / se**2
    pooled = np.sum(w * eff) / np.sum(w)
    q_contrib = w * (eff - pooled) ** 2
    loo_effects = np.array(
        [
            np.sum(np.delete(w, i) * np.delete(eff, i)) / np.sum(np.delete(w, i))
            for i in range(len(eff))
        ]
    )
    influence = np.abs(loo_effects - pooled)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=q_contrib,
            y=influence,
            mode="markers+text",
            marker=dict(color="#4C78A8", size=10),
            text=[str(i + 1) for i in range(len(eff))],
            textposition="top center",
            name="Studies",
            hovertemplate="Study %{text}<br>Q contrib=%{x:.2f}<br>Influence=%{y:.4f}<extra></extra>",
        )
    )
    fig.add_hline(
        y=np.median(influence) * 2, line=dict(color="gray", dash="dash"), opacity=0.5
    )
    fig.add_vline(
        x=np.median(q_contrib) * 2, line=dict(color="gray", dash="dash"), opacity=0.5
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Contribution to Heterogeneity (Q)",
        yaxis_title="Influence on Pooled Effect",
        hovermode="closest",
    )
    return finalize_figure(fig, height=400)


def loo_graph(controls, dataset=None):
    n = int(_num(controls, "n_studies", 15))
    het = float(_num(controls, "heterogeneity", 0.1))
    eff, se = _gen_meta_data(n, 0.3, het)
    w = 1 / se**2
    pooled_all = np.sum(w * eff) / np.sum(w)
    loo_pooled = []
    loo_lower = []
    loo_upper = []
    for i in range(len(eff)):
        w_i = np.delete(w, i)
        e_i = np.delete(eff, i)
        p = np.sum(w_i * e_i) / np.sum(w_i)
        se_p = np.sqrt(1 / np.sum(w_i))
        loo_pooled.append(p)
        loo_lower.append(p - 1.96 * se_p)
        loo_upper.append(p + 1.96 * se_p)
    loo_pooled = np.array(loo_pooled)
    loo_lower = np.array(loo_lower)
    loo_upper = np.array(loo_upper)
    study_labels = [f"Omit {i+1}" for i in range(len(eff))]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=loo_pooled,
            y=study_labels,
            mode="markers",
            marker=dict(color="#4C78A8", size=10),
            error_x=dict(
                type="data",
                symmetric=False,
                array=loo_upper - loo_pooled,
                arrayminus=loo_pooled - loo_lower,
                width=5,
                color="#4C78A8",
            ),
            name="Leave-One-Out",
            hovertemplate="%{y}<br>Pooled=%{x:.3f}<extra></extra>",
        )
    )
    fig.add_vline(
        x=pooled_all, line=dict(color="#E45756", width=3, dash="dot"), opacity=0.7
    )
    fig.update_layout(
        template="plotly_dark",
        height=max(30 * len(eff), 200),
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Pooled Effect Size",
        yaxis_title="",
        hovermode="y",
    )
    return finalize_figure(fig, height=None)


_FOREST_HELP = {
    "interpretation": [
        "Each row = one study",
        "Dot = effect size (OR)",
        "Line = 95% confidence interval",
        "Red = pooled estimate (meta)",
    ],
    "when_to_use": [
        "Meta-analysis reporting",
        "Systematic review synthesis",
        "Compare across multiple studies",
        "Identify heterogeneous results",
    ],
    "tests": [
        "Cochran's Q test",
        "Higgins I² statistic",
        "Egger's test (pub bias)",
        "Meta-regression",
    ],
    "mistake": [
        "Pooled estimate (diamond) is the overall effect, NOT the average of individual study ORs."
    ],
}

_FUNNEL_HELP = {
    "interpretation": [
        "Symmetric funnel = no bias",
        "Missing left = suppressed negative",
        "Missing right = suppressed positive",
        "Gap = publication bias",
    ],
    "when_to_use": [
        "Assess publication bias",
        "Meta-analysis quality check",
        "Detect small-study effects",
        "Sensitivity analysis",
    ],
    "tests": [
        "Egger's regression test",
        "Begg's rank test",
        "Trim-and-fill method",
        "Selection models",
    ],
    "mistake": [
        "Funnel asymmetry is NOT always publication bias. It can also indicate heterogeneity or chance, especially with few studies."
    ],
}

_GALBRAITH_HELP = {
    "interpretation": [
        "Slope = pooled effect size",
        "Scatter around line = heterogeneity",
        "Outside gray band = outlier",
        "Intercept ≈ 0 = no bias",
    ],
    "when_to_use": [
        "Identify outlier studies",
        "Assess heterogeneity visually",
        "Complement to funnel plot",
        "Detect effect modification",
    ],
    "tests": [
        "Cochran's Q test",
        "I² heterogeneity statistic",
        "H statistic",
        "Subgroup meta-analysis",
    ],
    "mistake": [
        "Radial plot uses the same data as the funnel — points on both axes are correlated. Use it with the funnel for full picture."
    ],
}

_BAUJAT_HELP = {
    "interpretation": [
        "Upper-right = high influence + heterogeneity",
        "Lower-right = heterogeneous but not influential",
        "Upper-left = influential but not heterogeneous",
        "Lower-left = well-fitting studies",
    ],
    "when_to_use": [
        "Identify influential studies",
        "Detect heterogeneity sources",
        "Sensitivity analysis",
        "Meta-analysis diagnostics",
    ],
    "tests": [
        "Leave-one-out analysis",
        "DFBETAS / Cook's distance",
        "Q-test for heterogeneity",
        "I² statistic per subgroup",
    ],
    "mistake": [
        "Baujat plot is descriptive, not inferential. Cut-off lines are arbitrary — use with caution when k is small (< 10)."
    ],
}

_LOO_HELP = {
    "interpretation": [
        "Dot = pooled effect without that study",
        "Line = 95% CI without that study",
        "Red line = overall pooled effect",
        "Dot far from red = influential study",
    ],
    "when_to_use": [
        "Identify influential studies",
        "Sensitivity analysis",
        "Check result robustness",
        "Meta-analysis diagnostics",
    ],
    "tests": [
        "Baujat plot",
        "DFBETAS statistic",
        "Cook's distance",
        "Cumulative meta-analysis",
    ],
    "mistake": [
        "If removing a study changes the conclusion, that study drives the result. Report both with and without influential studies."
    ],
}

GRAPHS = {
    "Forest Plot": _spec("forest-plot", forest_plot_graph, [
        {"name": "n_studies", "kind": "number", "min": 5, "max": 30, "step": 1, "default": 10},
        {"name": "effect", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.05, "default": 0.3},
        {"name": "heterogeneity", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.3},
    ], _FOREST_HELP),
    "Funnel Plot": _spec("funnel-plot", funnel_graph, [
        {"name": "n_studies", "kind": "number", "min": 10, "max": 60, "step": 1, "default": 25},
        {"name": "publication_bias", "kind": "select_slider", "options": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], "default": 0.0},
        {"name": "heterogeneity", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.1},
    ], _FUNNEL_HELP),
    "Galbraith (Radial) Plot": _spec("galbraith-(radial)-plot", galbraith_graph, [
        {"name": "n_studies", "kind": "number", "min": 10, "max": 60, "step": 1, "default": 25},
        {"name": "heterogeneity", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.1},
    ], _GALBRAITH_HELP),
    "Baujat Plot": _spec("baujat-plot", baujat_graph, [
        {"name": "n_studies", "kind": "number", "min": 10, "max": 50, "step": 1, "default": 20},
        {"name": "heterogeneity", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.3},
        {"name": "outlier_effect", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.5, "default": 0.0},
    ], _BAUJAT_HELP),
    "Leave-One-Out Plot": _spec("leave-one-out-plot", loo_graph, [
        {"name": "n_studies", "kind": "number", "min": 5, "max": 30, "step": 1, "default": 15},
        {"name": "heterogeneity", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.1},
    ], _LOO_HELP),
}

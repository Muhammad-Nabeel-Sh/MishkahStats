"""Agreement Plots — Graph Explorer (desktop port).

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


def bland_altman_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 50))
    bias = float(_num(controls, "systematic_bias", 0.2))
    proportional_bias = float(_num(controls, "proportional_bias", 0.0))
    limits_factor = float(_num(controls, "limits_factor", 1.96))

    np.random.seed(42)
    true_val = np.random.uniform(0, 20, n)
    m1 = true_val + np.random.normal(0, 0.5, n)
    m2 = (
        true_val
        + bias
        + proportional_bias * (true_val - 10)
        + np.random.normal(0, 0.5, n)
    )
    mean = (m1 + m2) / 2
    diff = m1 - m2
    mean_diff = np.mean(diff)
    std_diff = np.std(diff, ddof=1)
    upper_loa = mean_diff + limits_factor * std_diff
    lower_loa = mean_diff - limits_factor * std_diff

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=mean,
            y=diff,
            mode="markers",
            name="Differences",
            marker=dict(color="#4C78A8", size=7, opacity=0.7),
            hovertemplate="Mean = %{x:.2f}<br>Difference = %{y:.3f}<extra></extra>",
        )
    )
    fig.add_hline(
        y=mean_diff,
        line=dict(color="#E45756", width=2),
        annotation_text=f"Mean Diff = {mean_diff:.3f}",
    )
    fig.add_hline(
        y=upper_loa,
        line=dict(color="rgba(200,200,200,0.7)", dash="dash"),
        annotation_text=f"+{limits_factor}SD = {upper_loa:.3f}",
    )
    fig.add_hline(
        y=lower_loa,
        line=dict(color="rgba(200,200,200,0.7)", dash="dash"),
        annotation_text=f"-{limits_factor}SD = {lower_loa:.3f}",
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="Mean of Two Measurements",
        yaxis_title="Difference (Method 1 - Method 2)",
    )
    return finalize_figure(fig, height=400)


def kappa_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    n_cats = int(_opt(controls, "num_categories", 2))
    agreement = float(_num(controls, "agreement_rate", 0.7))
    marginal_bias = float(_num(controls, "marginal_bias", 0.1))

    k = n_cats
    np.random.seed(42)
    true_labels = np.random.choice(k, n)
    rater1 = true_labels.copy()
    rater2 = true_labels.copy()
    disagree_mask = np.random.rand(n) > agreement
    for i in np.where(disagree_mask)[0]:
        other = [c for c in range(k) if c != true_labels[i]]
        rater1[i] = np.random.choice(other)
        rater2[i] = np.random.choice(other)
    if marginal_bias > 0:
        shift = int(marginal_bias * n)
        if shift > 0:
            rater2[:shift] = (rater2[:shift] + 1) % k
    cm = np.zeros((k, k), dtype=int)
    for i in range(n):
        cm[rater1[i], rater2[i]] += 1
    n_total = cm.sum()
    p_o = np.trace(cm) / n_total
    row_marg = cm.sum(axis=1)
    col_marg = cm.sum(axis=0)
    p_e = np.sum(row_marg * col_marg) / n_total**2
    kappa = (p_o - p_e) / (1 - p_e) if p_e < 1 else 0

    labels = [f"Cat {i + 1}" for i in range(k)]
    fig = go.Figure(
        data=go.Heatmap(
            z=cm,
            x=labels,
            y=labels,
            text=cm,
            texttemplate="%{text}",
            textfont=dict(size=14),
            colorscale="Blues",
            showscale=False,
            hovertemplate="Rater1: %{y}<br>Rater2: %{x}<br>Count: %{z}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=350,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Rater 2",
        yaxis_title="Rater 1",
    )
    return finalize_figure(fig, height=350)


def icc_graph(controls, dataset=None):
    n = int(_num(controls, "num_subjects", 20))
    n_raters = int(_opt(controls, "num_raters", 2))
    icc_true = float(_num(controls, "true_icc", 0.6))
    show_subject = bool(_num(controls, "connect_subject_lines", True))

    np.random.seed(42)
    n_s, n_r = n, n_raters
    subject_effects = np.random.normal(0, np.sqrt(icc_true), n_s)
    error_sd = np.sqrt(1 - icc_true)
    data = np.zeros((n_s, n_r))
    for j in range(n_r):
        data[:, j] = subject_effects + np.random.normal(0, error_sd, n_s)
    grand_mean = np.mean(data)
    ss_between = np.sum(n_r * (np.mean(data, axis=1) - grand_mean) ** 2)
    ss_within = np.sum((data - np.mean(data, axis=1, keepdims=True)) ** 2)
    ms_between = ss_between / (n_s - 1)
    ms_within = ss_within / (n_s * (n_r - 1))
    icc_est = (
        (ms_between - ms_within) / (ms_between + (n_r - 1) * ms_within)
        if (ms_between + (n_r - 1) * ms_within) > 0
        else 0
    )

    fig = go.Figure()
    for i in range(n_s):
        ys = data[i]
        xs = [f"Rater {j + 1}" for j in range(n_r)]
        if show_subject:
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=ys,
                    mode="lines+markers",
                    line=dict(color="rgba(200,200,200,0.3)", width=1),
                    marker=dict(size=5, color=px.colors.qualitative.Plotly[i % 10]),
                    showlegend=False,
                    hovertemplate=f"Subject {i+1}<br>Rater=%{{x}}<br>Value=%{{y:.2f}}<extra></extra>",
                )
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=xs,
                    y=ys,
                    mode="markers",
                    marker=dict(size=7, color=px.colors.qualitative.Plotly[i % 10]),
                    name=f"S{i + 1}",
                    hovertemplate=f"Subject {i+1}<br>Rater=%{{x}}<br>Value=%{{y:.2f}}<extra></extra>",
                )
            )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="Rater",
        yaxis_title="Measurement",
    )
    return finalize_figure(fig, height=400)


_BA_HELP = {
    "interpretation": [
        "y = 0 line = perfect agreement",
        "Mean diff = systematic bias",
        "Dashed lines = limits of agreement",
        "Fan-shape = proportional bias",
        "95% of points should be within limits",
    ],
    "when_to_use": [
        "Compare measurement methods",
        "Assess test-retest reliability",
        "Medical device validation",
        "Laboratory method comparison",
    ],
    "tests": [
        "Paired t-test (fixed bias)",
        "Intraclass Correlation (ICC)",
        "Deming regression",
        "Passing-Bablok regression",
    ],
    "mistake": (
        "Bland-Altman assesses agreement, not correlation. "
        "High r does NOT mean good agreement - two methods "
        "can be perfectly correlated but have a large bias. "
        "Always use Bland-Altman for method comparison."
    ),
}

_KAPPA_HELP = {
    "interpretation": [
        "Diagonal = perfect agreement",
        "Off-diagonal = disagreement",
        "kappa < 0 = worse than chance",
        "kappa 0.4-0.6 = moderate",
        "kappa > 0.8 = near perfect",
    ],
    "when_to_use": [
        "Inter-rater reliability",
        "Diagnostic agreement studies",
        "Psychiatric diagnostic assessment",
        "Image/scan rating agreement",
    ],
    "tests": [
        "Weighted Kappa (ordinal)",
        "Fleiss' Kappa (3+ raters)",
        "McNemar's test (2x2 bias)",
        "ICC (continuous)",
    ],
    "mistake": (
        "Kappa is prevalence-dependent - rare categories "
        "produce low kappa even with high agreement. "
        "Also, kappa penalizes raters differently: two "
        "raters can have 80% agreement but kappa = 0.5. "
        "Always report agreement rate alongside kappa."
    ),
}

_ICC_HELP = {
    "interpretation": [
        "Each color = one subject",
        "Lines horizontal = high ICC",
        "Lines crossing = low ICC",
        "Tight clustering within subject",
        "Wide spread within subject = error",
    ],
    "when_to_use": [
        "Test-retest reliability",
        "Inter-rater reliability (continuous)",
        "Intra-rater reliability",
        "Longitudinal measurement stability",
    ],
    "tests": [
        "ICC(1,1) - single rater absolute",
        "ICC(2,1) - consistency",
        "ICC(3,k) - average random raters",
        "Bland-Altman (agreement)",
    ],
    "mistake": (
        "High ICC can mask systematic bias (raters "
        "consistently disagreeing). ICC measures "
        "relative consistency, not absolute agreement. "
        "Combine with Bland-Altman for full assessment."
    ),
}


GRAPHS = {
    "Bland-Altman Plot": _spec("bland-altman-plot", bland_altman_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 50},
        {"name": "systematic_bias", "kind": "number", "min": -2.0, "max": 2.0, "step": 0.1, "default": 0.2,
         "help": "Average difference between methods"},
        {"name": "proportional_bias", "kind": "number", "min": -1.0, "max": 1.0, "step": 0.05, "default": 0.0,
         "help": "Bias that changes with measurement magnitude"},
        {"name": "limits_factor", "kind": "number", "min": 1.0, "max": 3.0, "step": 0.01, "default": 1.96,
         "help": "1.96 approx 95% limits"},
    ], _BA_HELP),
    "Cohen's Kappa Agreement Matrix": _spec("cohens-kappa-agreement-matrix", kappa_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 1, "default": 100},
        {"name": "num_categories", "kind": "select", "options": [2, 3, 4], "default": 2},
        {"name": "agreement_rate", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.7,
         "help": "Proportion of perfect agreement between raters"},
        {"name": "marginal_bias", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.01, "default": 0.1,
         "help": "How much raters prefer different categories"},
    ], _KAPPA_HELP),
    "ICC Visualization": _spec("icc-visualization", icc_graph, [
        {"name": "num_subjects", "kind": "number", "min": 5, "max": 50, "step": 1, "default": 20},
        {"name": "num_raters", "kind": "select", "options": [2, 3, 4], "default": 2},
        {"name": "true_icc", "kind": "number", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.6,
         "help": "Proportion of variance due to between-subject differences"},
        {"name": "connect_subject_lines", "kind": "boolean", "default": True},
    ], _ICC_HELP),
}

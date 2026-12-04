"""Survival Analysis Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from scipy import stats

from .shared import finalize_figure, _gen_surv_data, _km, _km_ci, _na


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


def _hex_to_rgba(hex_color, alpha=0.18):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


# =========================
# WIDGET FUNCTIONS
# =========================


def kaplan_meier_graph(controls, dataset=None):
    n = int(_num(controls, "patients_per_group", 50))
    hr = float(_num(controls, "hazard_ratio", 0.5))
    cens = float(_num(controls, "censoring_rate", 0.2))
    show_ci = bool(_num(controls, "show_95_ci", True))
    t, e, g = _gen_surv_data(n, hr, cens)
    fig = go.Figure()
    for grp, name, color in [(0, "Control", "#4C78A8"), (1, "Treatment", "#E45756")]:
        mask = g == grp
        tt, ss = _km(t[mask], e[mask])
        if show_ci:
            bt, up, lo = _km_ci(t[mask], e[mask])
            x_band = np.concatenate([bt, bt[::-1]])
            y_band = np.concatenate([up, lo[::-1]])
            fig.add_trace(
                go.Scatter(
                    x=x_band,
                    y=y_band,
                    fill="toself",
                    fillcolor=_hex_to_rgba(color),
                    line=dict(width=0),
                    name=f"{name} 95% CI",
                    legendgroup=name,
                    showlegend=False,
                    hoverinfo="skip",
                )
            )
        fig.add_trace(
            go.Scatter(
                x=tt,
                y=ss,
                mode="lines",
                line=dict(color=color, width=2.5),
                name=name,
                hovertemplate="Time=%{x:.1f}<br>Survival=%{y:.3f}<extra></extra>",
            )
        )
        cens_t = t[mask & (e == 0)]
        if len(cens_t) > 0:
            cens_s = []
            for ct in cens_t:
                idx = np.searchsorted(tt, ct, side="right") - 1
                cens_s.append(ss[max(0, idx)])
            fig.add_trace(
                go.Scatter(
                    x=cens_t,
                    y=cens_s,
                    mode="markers",
                    marker=dict(color=color, symbol="line-ns", size=8),
                    showlegend=False,
                    hoverinfo="skip",
                )
            )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Survival Probability",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def nelson_aalen_graph(controls, dataset=None):
    n = int(_num(controls, "patients_per_group", 50))
    hr = float(_num(controls, "hazard_ratio", 0.5))
    cens = float(_num(controls, "censoring_rate", 0.2))
    t, e, g = _gen_surv_data(n, hr, cens)
    fig = go.Figure()
    for grp, name, color in [(0, "Control", "#4C78A8"), (1, "Treatment", "#E45756")]:
        mask = g == grp
        tt, hh = _na(t[mask], e[mask])
        fig.add_trace(
            go.Scatter(
                x=tt,
                y=hh,
                mode="lines",
                line=dict(color=color, width=2.5),
                name=name,
                hovertemplate="Time=%{x:.1f}<br>Cum Hazard=%{y:.3f}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Cumulative Hazard",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def hazard_function_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    base_hazard = _opt(controls, "baseline_shape", "Constant")
    bw = float(_num(controls, "smoothing_bandwidth", 3.0))
    np.random.seed(42)
    t = np.linspace(0, 50, 500)
    if base_hazard == "Constant":
        h_true = np.full_like(t, 0.05)
    elif base_hazard == "Increasing":
        h_true = 0.01 + 0.003 * t
    elif base_hazard == "Decreasing":
        h_true = 0.08 - 0.001 * t
    else:
        h_true = 0.01 + 0.002 * np.abs(t - 25)
    h_true = np.maximum(h_true, 0.001)
    surv_true = np.exp(-np.cumsum(h_true) * (t[1] - t[0]))
    event_times = []
    for i in range(n):
        u = np.random.uniform()
        idx = np.searchsorted(surv_true, u, side="left")
        if idx < len(t):
            event_times.append(t[idx])
        else:
            event_times.append(50)
    event_times = np.array(event_times)
    k = stats.gaussian_kde(event_times, bw_method=bw / 50)
    h_est = k(t) / np.maximum(np.array([(event_times >= ti).mean() for ti in t]), 0.001)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=t,
            y=h_true,
            mode="lines",
            line=dict(color="gray", width=2, dash="dot"),
            name="True Hazard",
            hovertemplate="Time=%{x:.1f}<br>Hazard=%{y:.4f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=t,
            y=h_est,
            mode="lines",
            line=dict(color="#4C78A8", width=2.5),
            name="Estimated Hazard",
            hovertemplate="Time=%{x:.1f}<br>Hazard=%{y:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Hazard Rate",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def cumulative_hazard_graph(controls, dataset=None):
    n = int(_num(controls, "patients_per_group", 50))
    hr = float(_num(controls, "hazard_ratio", 0.5))
    cens = float(_num(controls, "censoring_rate", 0.2))
    log_scale = bool(_num(controls, "log_scale", False))
    t, e, g = _gen_surv_data(n, hr, cens)
    fig = go.Figure()
    for grp, name, color in [(0, "Control", "#4C78A8"), (1, "Treatment", "#E45756")]:
        mask = g == grp
        tt, hh = _na(t[mask], e[mask])
        fig.add_trace(
            go.Scatter(
                x=tt,
                y=hh,
                mode="lines",
                line=dict(color=color, width=2.5),
                name=name,
                hovertemplate="Time=%{x:.1f}<br>Cum H=%{y:.3f}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Cumulative Hazard" + (" (log)" if log_scale else ""),
        yaxis_type="log" if log_scale else "linear",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def cox_ph_graph(controls, dataset=None):
    n_cov = int(_num(controls, "num_covariates", 4))
    n = int(_num(controls, "sample_size", 300))
    hr_range = float(_num(controls, "hr_range", 3.0))
    np.random.seed(42)
    k = int(n_cov)
    cov_names = [
        "Treatment",
        "Age (10yr)",
        "Biomarker",
        "Comorbidity",
        "BMI (>30)",
        "Smoking",
        "Stage III+",
        "Surgery",
    ][:k]
    log_hrs = np.random.uniform(-np.log(hr_range), np.log(hr_range), k)
    # Standard errors shrink with sqrt(n); 300 is the reference sample size.
    ses = np.random.uniform(0.15, 0.4, k) * np.sqrt(300.0 / max(n, 1))
    hr = np.exp(log_hrs)
    lower = np.exp(log_hrs - 1.96 * ses)
    upper = np.exp(log_hrs + 1.96 * ses)
    # Wald p-values from the same estimate/SE as the interval, so the
    # significance colour always agrees with whether the 95% CI crosses 1.
    p_vals = 2 * stats.norm.sf(np.abs(log_hrs / ses))
    sig = p_vals < 0.05
    order = np.argsort(hr)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hr[order],
            y=[cov_names[i] for i in order],
            mode="markers",
            marker=dict(
                color=["#E45756" if s else "#4C78A8" for s in sig[order]], size=12
            ),
            error_x=dict(
                type="data",
                symmetric=False,
                array=upper[order] - hr[order],
                arrayminus=hr[order] - lower[order],
                width=5,
                color="gray",
            ),
            hovertemplate="%{y}<br>HR=%{x:.2f}<extra></extra>",
        )
    )
    fig.add_vline(x=1, line=dict(color="gray", dash="dash"), opacity=0.5)
    fig.update_layout(
        template="plotly_dark",
        height=max(40 * k, 200),
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Hazard Ratio (log scale)",
        xaxis=dict(type="log"),
        yaxis_title="",
        hovermode="y",
    )
    return finalize_figure(fig, height=max(40 * k, 200))


def surv_heatmap_graph(controls, dataset=None):
    n_time = int(_num(controls, "time_points", 20))
    n_cov = int(_num(controls, "covariate_values", 20))
    base_haz = float(_num(controls, "baseline_hazard_rate", 0.05))
    hr_effect = float(_num(controls, "hr_per_covariate_unit", 1.5))
    np.random.seed(42)
    times = np.linspace(0, 50, n_time)
    cov_vals = np.linspace(-2, 2, n_cov)
    S = np.zeros((n_cov, n_time))
    for i, c in enumerate(cov_vals):
        hr = hr_effect ** c
        S[i, :] = np.exp(-base_haz * hr * times)
    fig = go.Figure(
        data=go.Heatmap(
            x=times,
            y=np.round(cov_vals, 1),
            z=S,
            colorscale="Viridis",
            zmin=0,
            zmax=1,
            colorbar=dict(title="Survival"),
            hovertemplate="Time=%{x:.1f}<br>Covariate=%{y}<br>Survival=%{z:.3f}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Covariate Value",
    )
    return finalize_figure(fig, height=400)


# =========================
# HELP TEXTS
# =========================

_KM_HELP = {
    "interpretation": [
        "Step down = event occurred",
        "Tick marks = censored",
        "Lower curve = worse survival",
        "Gap between groups = treatment effect",
    ],
    "when_to_use": [
        "Time-to-event analysis",
        "Clinical trial comparison",
        "Estimate median survival",
        "Treatment efficacy assessment",
    ],
    "tests": [
        "Log-rank test",
        "Wilcoxon-Gehan test",
        "Peto-Peto test",
        "Cox proportional hazards",
    ],
    "mistake": (
        "KM curves beyond last event "
        "are unstable. Always show "
        "number at risk below "
        "the x-axis."
    ),
}

_NA_HELP = {
    "interpretation": [
        "Step up = event increment",
        "Steeper = higher hazard",
        "Slope = instantaneous hazard",
        "Gap = constant HR assumption",
    ],
    "when_to_use": [
        "Non-parametric hazard estimate",
        "Compare hazard between groups",
        "Check proportional hazards",
        "Complement to KM curve",
    ],
    "tests": [
        "Log-rank test",
        "Cox PH model",
        "Schoenfeld residuals",
        "Cumulative hazard comparison",
    ],
    "mistake": (
        "Nelson-Aalen is a cumulative "
        "estimate, not the hazard "
        "rate itself. Slope gives "
        "hazard, not the absolute "
        "value."
    ),
}

_HAZARD_HELP = {
    "interpretation": [
        "Hazard = instantaneous risk",
        "Increasing = wearing out",
        "Decreasing = early failures",
        "Bathtub = both phases",
    ],
    "when_to_use": [
        "Model time-to-failure",
        "Understand risk over time",
        "Compare population hazard shapes",
        "Reliability engineering",
    ],
    "tests": [
        "Weibull distribution fit",
        "Exponential GOF test",
        "Cox-Snell residuals",
        "Hazard shape tests",
    ],
    "mistake": (
        "Hazard is not a probability — "
        "it can exceed 1. It is a "
        "rate (events per time unit)."
        "Do not confuse with risk."
    ),
}

_CUM_HAZARD_HELP = {
    "interpretation": [
        "Log scale → parallel = PH",
        "Upward curve = increasing hazard",
        "Downward curve = decreasing",
        "Straight line = constant hazard",
    ],
    "when_to_use": [
        "Check proportional hazards",
        "Estimate cumulative risk",
        "Model diagnostic tool",
        "Complement to KM curves",
    ],
    "tests": [
        "Cox PH model",
        "Schoenfeld residuals",
        "Log-cumulative hazard plot",
        "PH assumption check",
    ],
    "mistake": (
        "Log-cumulative hazard lines "
        "must be parallel for PH. "
        "Crossing lines = non-PH. "
        "Use stratified Cox or AFT."
    ),
}

_COX_HELP = {
    "interpretation": [
        "Dot = estimated HR",
        "Line = 95% CI",
        "HR > 1 = increased risk",
        "Red = significant (p < .05)",
    ],
    "when_to_use": [
        "Multivariable survival analysis",
        "Adjust for confounders",
        "Identify risk factors",
        "Compare effect sizes",
    ],
    "tests": [
        "Wald test per covariate",
        "Likelihood ratio test",
        "Proportional hazards test",
        "Schoenfeld residual test",
    ],
    "mistake": (
        "HR > 1 = higher hazard (worse). "
        "PH assumption must hold. "
        "HR is not risk ratio — "
        "it is relative hazard rate."
    ),
}

_HEATMAP_HELP = {
    "interpretation": [
        "Yellow = high survival",
        "Purple = low survival",
        "Row = covariate effect on survival",
        "Column = time effect",
    ],
    "when_to_use": [
        "Visualize covariate effect",
        "Model-predicted survival",
        "Identify risk strata",
        "Treatment effect surface",
    ],
    "tests": [
        "Cox PH model predictions",
        "Parametric survival models",
        "Time-dependent covariates",
        "Interaction testing",
    ],
    "mistake": (
        "Assumes proportional hazards "
        "and exponential baseline. "
        "Real survival may have "
        "time-varying effects."
    ),
}


# =========================
# GRAPHS REGISTRY
# =========================

GRAPHS = {
    "Kaplan-Meier Curve": _spec("kaplan-meier-curve", kaplan_meier_graph, [
        {"name": "patients_per_group", "kind": "number", "min": 20, "max": 200, "step": 1, "default": 50},
        {"name": "hazard_ratio", "kind": "number", "min": 0.2, "max": 1.5, "step": 0.05, "default": 0.5},
        {"name": "censoring_rate", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.2},
        {"name": "show_95_ci", "kind": "boolean", "default": True},
    ], _KM_HELP),
    "Nelson-Aalen Plot": _spec("nelson-aalen-plot", nelson_aalen_graph, [
        {"name": "patients_per_group", "kind": "number", "min": 20, "max": 200, "step": 1, "default": 50},
        {"name": "hazard_ratio", "kind": "number", "min": 0.2, "max": 1.5, "step": 0.05, "default": 0.5},
        {"name": "censoring_rate", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.2},
    ], _NA_HELP),
    "Hazard Function Plot": _spec("hazard-function-plot", hazard_function_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 500, "step": 10, "default": 200},
        {"name": "baseline_shape", "kind": "select", "options": ["Constant", "Increasing", "Decreasing", "Bathtub"], "default": "Constant"},
        {"name": "smoothing_bandwidth", "kind": "number", "min": 1.0, "max": 10.0, "step": 0.5, "default": 3.0},
    ], _HAZARD_HELP),
    "Cumulative Hazard Plot": _spec("cumulative-hazard-plot", cumulative_hazard_graph, [
        {"name": "patients_per_group", "kind": "number", "min": 20, "max": 200, "step": 1, "default": 50},
        {"name": "hazard_ratio", "kind": "number", "min": 0.2, "max": 1.5, "step": 0.05, "default": 0.5},
        {"name": "censoring_rate", "kind": "number", "min": 0.0, "max": 0.5, "step": 0.05, "default": 0.2},
        {"name": "log_scale", "kind": "boolean", "default": False},
    ], _CUM_HAZARD_HELP),
    "Cox PH Effect Plot": _spec("cox-ph-effect-plot", cox_ph_graph, [
        {"name": "num_covariates", "kind": "select", "options": [4, 6, 8], "default": 4},
        {"name": "sample_size", "kind": "number", "min": 100, "max": 1000, "step": 10, "default": 300},
        {"name": "hr_range", "kind": "number", "min": 1.0, "max": 5.0, "step": 0.5, "default": 3.0},
    ], _COX_HELP),
    "Survival Probability Heatmap": _spec("survival-probability-heatmap", surv_heatmap_graph, [
        {"name": "time_points", "kind": "number", "min": 10, "max": 50, "step": 1, "default": 20},
        {"name": "covariate_values", "kind": "number", "min": 10, "max": 50, "step": 1, "default": 20},
        {"name": "baseline_hazard_rate", "kind": "number", "min": 0.01, "max": 0.2, "step": 0.01, "default": 0.05},
        {"name": "hr_per_covariate_unit", "kind": "number", "min": 0.5, "max": 3.0, "step": 0.1, "default": 1.5},
    ], _HEATMAP_HELP),
}

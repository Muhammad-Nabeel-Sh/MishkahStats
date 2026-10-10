"""Statistical process control (SPC) + quality helpers.

Shared constants, control-limit maths, a Western Electric / Nelson run-rule
engine, and Plotly figure builders used by ``engine/tests/quality.py``.

Pure Python (numpy/scipy/plotly); no R dependency.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

# ── control-chart constants (Montgomery, Introduction to SQC) ────────────────
A2 = {2: 1.880, 3: 1.023, 4: 0.729, 5: 0.577, 6: 0.483, 7: 0.419, 8: 0.373,
      9: 0.337, 10: 0.308}
D3 = {2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.076, 8: 0.136, 9: 0.184,
      10: 0.223}
D4 = {2: 3.267, 3: 2.574, 4: 2.282, 5: 2.114, 6: 2.004, 7: 1.924, 8: 1.864,
      9: 1.816, 10: 1.777}
B3 = {2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.030, 7: 0.118, 8: 0.185, 9: 0.239,
      10: 0.284}
B4 = {2: 3.267, 3: 2.568, 4: 2.266, 5: 2.089, 6: 1.970, 7: 1.882, 8: 1.815,
      9: 1.761, 10: 1.716}
c4 = {2: 0.7979, 3: 0.8862, 4: 0.9213, 5: 0.9400, 6: 0.9515, 7: 0.9594,
      8: 0.9650, 9: 0.9693, 10: 0.9727}
d2 = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704, 8: 2.847,
      9: 2.970, 10: 3.078}
d3 = {2: 0.853, 3: 0.888, 4: 0.880, 5: 0.864, 6: 0.848, 7: 0.833, 8: 0.820,
      9: 0.808, 10: 0.797}


def clamp_n(n: int) -> int:
    return max(2, min(10, int(n)))


# ── run rules (Western Electric + Nelson) ────────────────────────────────────
RULE_LABELS = {
    1: "1 point beyond 3σ (outside control limits)",
    2: "2 of 3 consecutive points beyond 2σ on the same side",
    3: "4 of 5 consecutive points beyond 1σ on the same side",
    4: "8 consecutive points on one side of the centre line",
    5: "6 consecutive points steadily increasing or decreasing",
    6: "15 consecutive points within 1σ (either side)",
    7: "14 consecutive points alternating up and down",
    8: "8 consecutive points beyond 1σ on both sides (none within 1σ)",
}


def _side(v, center):
    return 1 if v > center else (-1 if v < center else 0)


def detect_runs_std(z, rules=None) -> list[dict]:
    """Run-rule violations from already-standardised values ``z``."""
    x = np.asarray(z, dtype=float)
    n = len(x)
    want = set(RULE_LABELS) if rules is None else set(rules)

    def add(viol, rule, idx):
        viol.append({"rule": rule, "label": RULE_LABELS[rule],
                     "indices": sorted(set(int(i) + 1 for i in idx))})

    viol: list[dict] = []
    if 1 in want:
        idx = [i for i in range(n) if abs(x[i]) > 3]
        if idx:
            add(viol, 1, idx)
    if 2 in want:
        for i in range(n - 2):
            w = x[i:i + 3]
            if sum(1 for v in w if v > 2) >= 2 or sum(1 for v in w if v < -2) >= 2:
                add(viol, 2, range(i, i + 3))
                break
    if 3 in want:
        for i in range(n - 4):
            w = x[i:i + 5]
            if sum(1 for v in w if v > 1) >= 4 or sum(1 for v in w if v < -1) >= 4:
                add(viol, 3, range(i, i + 5))
                break
    if 4 in want:
        for i in range(n - 7):
            w = x[i:i + 8]
            signs = {_side(v, 0) for v in w}
            if len(signs) == 1 and 0 not in signs:
                add(viol, 4, range(i, i + 8))
                break
    if 5 in want:
        for i in range(n - 5):
            d = np.diff(x[i:i + 6])
            if np.all(d > 0) or np.all(d < 0):
                add(viol, 5, range(i, i + 6))
                break
    if 6 in want:
        for i in range(n - 14):
            if np.all(np.abs(x[i:i + 15]) < 1):
                add(viol, 6, range(i, i + 15))
                break
    if 7 in want:
        for i in range(n - 13):
            d = np.diff(x[i:i + 14])
            if np.all(d[1:] * d[:-1] < 0):
                add(viol, 7, range(i, i + 14))
                break
    if 8 in want:
        for i in range(n - 7):
            if np.all(np.abs(x[i:i + 8]) > 1):
                add(viol, 8, range(i, i + 8))
                break
    return viol


def detect_runs(values, sigma, center, rules=None) -> list[dict]:
    """Return run-rule violations for a plotted statistic.

    ``values`` is the plotted series (subgroup means, individuals, ...),
    ``sigma`` the standard error of that statistic (so ±1/2/3σ zones are
    defined), ``center`` the centre line.
    """
    x = np.asarray(values, dtype=float)
    if sigma is None or not np.isfinite(sigma) or sigma <= 0:
        return []
    return detect_runs_std((x - center) / sigma, rules)


# ── figure builders ──────────────────────────────────────────────────────────
def control_chart_figure(x, center, ucl, lcl, *, title, xlabel="Subgroup",
                         ylabel="Value", sigma=None, violations=None,
                         series_name="Statistic", ucl_series=None,
                         lcl_series=None) -> go.Figure:
    x = np.asarray(x, dtype=float)
    idx = np.arange(1, len(x) + 1)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=idx, y=x, mode="lines+markers", name=series_name,
                             line=dict(color="#4C78A8"), marker=dict(size=6)))
    if sigma and np.isfinite(sigma) and sigma > 0:
        for k, dash in ((1, "dot"), (2, "dot")):
            for sign in (1, -1):
                fig.add_hline(y=center + sign * k * sigma, line_dash=dash,
                              line_color="rgba(154,160,181,0.5)")
    fig.add_hline(y=center, line_color="#21c354",
                  annotation_text=f"CL = {center:.4g}")
    if ucl_series is not None or lcl_series is not None:
        if ucl_series is not None:
            fig.add_trace(go.Scatter(x=idx, y=np.asarray(ucl_series, dtype=float),
                                     mode="lines", name="UCL",
                                     line=dict(color="#E45756", dash="dash")))
        if lcl_series is not None:
            fig.add_trace(go.Scatter(x=idx, y=np.asarray(lcl_series, dtype=float),
                                     mode="lines", name="LCL",
                                     line=dict(color="#E45756", dash="dash")))
    else:
        fig.add_hline(y=ucl, line_dash="dash", line_color="#E45756",
                      annotation_text=f"UCL = {ucl:.4g}")
        fig.add_hline(y=lcl, line_dash="dash", line_color="#E45756",
                      annotation_text=f"LCL = {lcl:.4g}")
    for v in (violations or []):
        pts = [i - 1 for i in v["indices"] if 0 <= i - 1 < len(x)]
        if pts:
            fig.add_trace(go.Scatter(
                x=[p + 1 for p in pts], y=[x[p] for p in pts],
                mode="markers", marker=dict(color="#E45756", size=12,
                                            symbol="x"),
                name=f"Rule {v['rule']}", hovertext=v["label"],
                hoverinfo="text"))
    fig.update_layout(template="plotly_dark", height=440, title=title,
                      xaxis_title=xlabel, yaxis_title=ylabel)
    return fig


def capability_figure(data, lsl, usl, target, mu, sigma, *, title,
                      normal=True) -> go.Figure:
    import scipy.stats as sps

    data = np.asarray(data, dtype=float)
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=data, nbinsx=min(40, max(8, len(data) // 5)),
                               histnorm="probability density", name="Observed",
                               marker_color="#4C78A8", opacity=0.65))
    if normal and sigma and sigma > 0:
        lo = min(data.min(), lsl if lsl is not None else data.min())
        hi = max(data.max(), usl if usl is not None else data.max())
        grid = np.linspace(lo - 0.5 * sigma, hi + 0.5 * sigma, 300)
        fig.add_trace(go.Scatter(x=grid, y=sps.norm.pdf(grid, mu, sigma),
                                 mode="lines", name="Normal fit",
                                 line=dict(color="#21c354", width=2.5)))
    for val, label, color in ((lsl, "LSL", "#E45756"),
                              (usl, "USL", "#E45756"),
                              (target, "Target", "#F58518")):
        if val is not None and np.isfinite(val):
            fig.add_vline(x=val, line_dash="dash", line_color=color,
                          annotation_text=f"{label} = {val:.4g}")
    if mu is not None and np.isfinite(mu):
        fig.add_vline(x=mu, line_color="#9aa0b5",
                      annotation_text=f"μ = {mu:.4g}")
    fig.update_layout(template="plotly_dark", height=440, title=title,
                      xaxis_title="Measurement", yaxis_title="Density")
    return fig


def gage_components_figure(components, *, title="Gage R&R components") -> go.Figure:
    labels = list(components.keys())
    pct = [components[k] for k in labels]
    fig = go.Figure(go.Bar(x=labels, y=pct, marker_color="#4C78A8"))
    fig.add_hline(y=10, line_dash="dash", line_color="#F58518",
                  annotation_text="10% (marginal)")
    fig.add_hline(y=30, line_dash="dash", line_color="#E45756",
                  annotation_text="30% (unacceptable)")
    fig.update_layout(template="plotly_dark", height=420, title=title,
                      yaxis_title="% contribution to total variation")
    return fig


def effects_figure(labels, effects, *, title="Effects") -> go.Figure:
    order = np.argsort(np.abs(effects))[::-1]
    labs = [labels[i] for i in order]
    vals = [effects[i] for i in order]
    fig = go.Figure(go.Bar(x=vals, y=labs, orientation="h",
                           marker_color=["#E45756" if v < 0 else "#4C78A8"
                                         for v in vals]))
    fig.update_layout(template="plotly_dark", height=max(280, 34 * len(labs) + 120),
                      title=title, xaxis_title="Effect (coded units)",
                      yaxis=dict(autorange="reversed"))
    return fig


def contour_figure(factors, grid, z, *, title="Response surface") -> go.Figure:
    fig = go.Figure(go.Contour(x=grid, y=grid, z=z, colorscale="Viridis",
                               contours=dict(showlabels=True)))
    fig.update_layout(template="plotly_dark", height=460, title=title,
                      xaxis_title=factors[0], yaxis_title=factors[1])
    return fig


def surface_figure(factors, x, y, z, *, title="Response surface (3D)") -> go.Figure:
    fig = go.Figure(go.Surface(x=x, y=y, z=z, colorscale="Viridis",
                               showscale=False))
    fig.update_layout(template="plotly_dark", height=520, title=title,
                      scene=dict(xaxis_title=factors[0], yaxis_title=factors[1],
                                 zaxis_title="Response"))
    return fig


def pareto_figure(labels, counts, cumulative, *, title="Pareto chart") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=counts, name="Count",
                         marker_color="#4C78A8"))
    fig.add_trace(go.Scatter(x=labels, y=cumulative, name="Cumulative %",
                             yaxis="y2", mode="lines+markers",
                             line=dict(color="#E45756")))
    fig.update_layout(
        template="plotly_dark", height=440, title=title,
        yaxis=dict(title="Count"),
        yaxis2=dict(title="Cumulative %", overlaying="y", side="right",
                    range=[0, 100]),
        xaxis=dict(title="Category"))
    return fig

"""Comparison Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from scipy import stats
import scipy.optimize

from .shared import (
    finalize_figure,
    _swarm_positions,
    _circle_overlap_area,
    _ideal_sep,
    _region_pos,
)


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


# =========================
# WIDGETS
# =========================


def grouped_bar_graph(controls, dataset=None):
    n_groups = int(_num(controls, "n_groups", 3))
    n_cats = int(_num(controls, "n_cats", 4))
    effect = float(_num(controls, "effect", 1.0))
    show_error = bool(_num(controls, "show_error", True))

    np.random.seed(42)
    n_g, n_c = n_groups, n_cats
    means = np.zeros((n_c, n_g))
    for c_i in range(n_c):
        for g_i in range(n_g):
            means[c_i, g_i] = g_i * effect + c_i * 0.3
    data = means + np.random.normal(0, 0.3, (n_c, n_g))
    errors = np.abs(np.random.normal(0.2, 0.1, (n_c, n_g)))
    groups = [f"Group {chr(65 + i)}" for i in range(n_g)]
    categories = [f"Cat {i + 1}" for i in range(n_c)]
    fig = go.Figure()
    for g_i in range(n_g):
        fig.add_trace(
            go.Bar(
                name=groups[g_i],
                x=categories,
                y=data[:, g_i],
                error_y=dict(type="data", array=errors[:, g_i]) if show_error else None,
                marker_color=px.colors.qualitative.Plotly[g_i],
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        barmode="group",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def error_bar_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 30))
    n_groups = int(_num(controls, "n_groups", 3))
    ci_width = float(_num(controls, "ci_width", 0.95))
    effect = float(_num(controls, "effect", 0.5))

    np.random.seed(42)
    n_g = n_groups
    means_arr = [i * effect * 0.5 for i in range(n_g)]
    z = stats.norm.ppf(1 - (1 - ci_width) / 2)
    fig = go.Figure()
    for i in range(n_g):
        d = np.random.normal(means_arr[i], 0.3, n)
        sem = np.std(d, ddof=1) / np.sqrt(n)
        fig.add_trace(
            go.Scatter(
                x=[f"Group {chr(65 + i)}"],
                y=[np.mean(d)],
                error_y=dict(type="data", array=[z * sem], thickness=1.5, width=10),
                mode="markers",
                marker=dict(size=12, color=px.colors.qualitative.Plotly[i]),
                name=f"Group {chr(65 + i)}",
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        yaxis_title="Mean +/- CI",
    )
    return finalize_figure(fig, height=400)


def paired_line_graph(controls, dataset=None):
    n = int(_num(controls, "n_pairs", 20))
    effect = float(_num(controls, "effect", 0.8))
    noise = float(_num(controls, "noise", 0.5))
    show_means = bool(_num(controls, "show_means", True))

    np.random.seed(42)
    pre = np.random.normal(0, 1, n)
    post = pre + effect + np.random.normal(0, noise, n)
    fig = go.Figure()
    for i in range(n):
        fig.add_trace(
            go.Scatter(
                x=["Pre", "Post"],
                y=[pre[i], post[i]],
                mode="lines+markers",
                line=dict(color="rgba(200,200,200,0.3)", width=1),
                marker=dict(size=4, color="rgba(200,200,200,0.5)"),
                showlegend=False,
                hovertemplate=f"Subject {i+1}<br>" + "%{x}: %{y:.2f}<extra></extra>",
            )
        )
    if show_means:
        fig.add_trace(
            go.Scatter(
                x=["Pre", "Post"],
                y=[np.mean(pre), np.mean(post)],
                mode="lines+markers",
                name="Mean Change",
                line=dict(color="#E45756", width=4),
                marker=dict(size=10, color="#E45756", symbol="diamond"),
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        yaxis_title="Value",
        showlegend=True,
    )
    return finalize_figure(fig, height=400)


def boxplot_comp_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 50))
    n_groups = int(_num(controls, "n_groups", 3))
    effect = float(_num(controls, "effect", 0.8))
    var_ratio = float(_num(controls, "var_ratio", 1.0))

    np.random.seed(42)
    n_g = n_groups
    groups, names = [], []
    for i in range(n_g):
        sd = 0.5 * (1 + (var_ratio - 1) * i / max(n_g - 1, 1))
        d = np.random.normal(i * effect, sd, n)
        groups.append(d)
        names.append(f"Group {chr(65 + i)}")
    fig = go.Figure()
    for i, (d, name) in enumerate(zip(groups, names)):
        fig.add_trace(
            go.Box(
                y=d,
                name=name,
                marker_color=px.colors.qualitative.Plotly[i],
                boxpoints="outliers",
                hovertemplate=f"{name}<br>y = %{{y:.2f}}<extra></extra>",
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        yaxis_title="Value",
    )
    return finalize_figure(fig, height=400)


def violin_comp_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 60))
    n_groups = int(_num(controls, "n_groups", 2))
    effect = float(_num(controls, "effect", 1.0))
    shape_diff = bool(_num(controls, "shape_diff", False))
    split = bool(_num(controls, "split", False))

    np.random.seed(42)
    n_g = n_groups
    groups = []
    for i in range(n_g):
        if shape_diff and i == 1:
            d = np.random.gamma(2, 0.5, n) + i * effect
        elif shape_diff and i == 2:
            d = np.concatenate(
                [
                    np.random.normal(i * effect - 1, 0.3, n // 2),
                    np.random.normal(i * effect + 1, 0.3, n // 2),
                ]
            )
        else:
            d = np.random.normal(i * effect, 0.5, n)
        groups.append(d)
    names_a = [f"Group {chr(65 + i)}" for i in range(n_g)]
    fig = go.Figure()
    for i, d in enumerate(groups):
        side = (
            "positive"
            if (split and i == 0)
            else "negative" if (split and i == 1) else "both"
        )
        fig.add_trace(
            go.Violin(
                y=d,
                name=names_a[i],
                box_visible=True,
                meanline_visible=True,
                line_color=px.colors.qualitative.Plotly[i],
                fillcolor=px.colors.qualitative.Plotly[i],
                opacity=0.6,
                side=side,
                hovertemplate=f"{names_a[i]}<br>y = %{{y:.2f}}<extra></extra>",
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        yaxis_title="Value",
    )
    return finalize_figure(fig, height=400)


def beeswarm_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 40))
    k = int(_num(controls, "n_groups", 2))
    sep = float(_num(controls, "separation", 1.0))

    np.random.seed(42)
    kg = k
    colors = px.colors.qualitative.Plotly[:kg]
    means = np.linspace(-sep * (kg - 1) / 2, sep * (kg - 1) / 2, kg)
    fig = go.Figure()
    for i in range(kg):
        d = np.random.normal(means[i], 1, n)
        pos = _swarm_positions(d)
        fig.add_trace(
            go.Scatter(
                x=pos[:, 0] + i,
                y=pos[:, 1],
                mode="markers",
                marker=dict(color=colors[i], size=5, opacity=0.7),
                name=f"Group {i+1}",
                hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<extra></extra>",
            )
        )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis=dict(
            tickmode="array",
            tickvals=list(range(kg)),
            ticktext=[f"Group {i+1}" for i in range(kg)],
        ),
        yaxis_title="Value",
        hovermode="closest",
    )
    return finalize_figure(fig, height=400)


def time_series_graph(controls, dataset=None):
    n = int(_num(controls, "n_points", 100))
    trend = _opt(controls, "trend", "None (stationary)")
    noise = float(_num(controls, "noise", 0.5))

    np.random.seed(42)
    t = np.arange(n)
    y = np.random.normal(0, noise, n)
    if trend == "Linear":
        y += 0.05 * t
    elif trend == "Seasonal":
        y += 2 * np.sin(2 * np.pi * t / 12)
    elif trend == "Trend + Seasonal":
        y += 0.03 * t + 2 * np.sin(2 * np.pi * t / 12)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=t,
            y=y,
            mode="lines+markers",
            line=dict(color="#4C78A8", width=2),
            marker=dict(size=3),
            name="Series",
            hovertemplate="t=%{x}<br>y=%{y:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Value",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def pie_chart_graph(controls, dataset=None):
    k = int(_num(controls, "n_slices", 4))
    pattern = _opt(controls, "pattern", "Dominant")
    explode = bool(_num(controls, "explode", False))

    np.random.seed(42)
    kg = k
    if pattern == "Equal":
        vals = np.ones(kg)
    elif pattern == "Dominant":
        vals = np.array([5] + [1] * (kg - 1))
    else:
        vals = np.arange(kg, 0, -1) + 1
    labels = [f"Category {i+1}" for i in range(kg)]
    colors = px.colors.qualitative.Plotly[:kg]
    pull = [0.1 if explode and i == 0 else 0 for i in range(kg)]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=vals,
                pull=pull,
                marker=dict(colors=colors),
                textinfo="label+percent",
                hovertemplate="%{label}<br>%{value} (%{percent})<extra></extra>",
            )
        ]
    )
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10))
    return finalize_figure(fig, height=400)


def area_graph_graph(controls, dataset=None):
    n = int(_num(controls, "n_points", 40))
    k = int(_num(controls, "n_series", 3))
    style = _opt(controls, "style", "Stacked")

    np.random.seed(42)
    kg = k
    t = np.arange(n)
    colors = px.colors.qualitative.Plotly[:kg]
    fig = go.Figure()
    if style == "Stacked":
        bases = np.zeros(n)
        for i in range(kg):
            y = np.abs(np.random.normal(10 * (i + 1), 2, n) + 0.1 * t * (i + 1))
            fig.add_trace(
                go.Scatter(
                    x=t,
                    y=y + bases,
                    mode="lines",
                    line=dict(width=2),
                    name=f"Series {i+1}",
                    stackgroup="one",
                    fillcolor=colors[i],
                )
            )
            bases += y
    else:
        for i in range(kg):
            y = np.abs(np.random.normal(10 * (i + 1), 2, n) + 0.05 * t * (i + 1))
            fig.add_trace(
                go.Scatter(
                    x=t,
                    y=y,
                    mode="lines",
                    fill="tozeroy",
                    line=dict(width=2),
                    name=f"Series {i+1}",
                    fillcolor=colors[i],
                    opacity=0.3,
                )
            )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Value",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def stacked_bar_graph(controls, dataset=None):
    n_groups = int(_num(controls, "n_groups", 3))
    n_cat = int(_num(controls, "n_cats", 4))
    style = _opt(controls, "style", "Stacked")

    np.random.seed(42)
    ng = n_groups
    nc = n_cat
    data = np.random.randint(5, 30, (ng, nc))
    groups = [f"Group {i+1}" for i in range(ng)]
    cats = [f"Cat {i+1}" for i in range(nc)]
    colors = px.colors.qualitative.Plotly[:nc]
    fig = go.Figure()
    if style == "Stacked":
        for i in range(nc):
            fig.add_trace(
                go.Bar(
                    name=cats[i],
                    x=groups,
                    y=data[:, i],
                    marker_color=colors[i],
                    hovertemplate="%{y}<extra></extra>",
                )
            )
    else:
        totals = data.sum(axis=1)
        pcts = data / totals[:, None] * 100
        for i in range(nc):
            fig.add_trace(
                go.Bar(
                    name=cats[i],
                    x=groups,
                    y=pcts[:, i],
                    marker_color=colors[i],
                    hovertemplate="%{y:.1f}%<extra></extra>",
                )
            )
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Group",
        yaxis_title="Count" if style == "Stacked" else "Percentage",
        barmode="stack",
        hovermode="x unified",
    )
    return finalize_figure(fig, height=400)


def sankey_graph(controls, dataset=None):
    flow_type = _opt(controls, "flow_type", "Treatment Pathway")
    n = int(_num(controls, "sample_size", 200))
    show_labels = bool(_num(controls, "show_labels", True))

    np.random.seed(42)
    if flow_type == "Treatment Pathway":
        labels = [
            "Screened", "Eligible", "Randomized",
            "Treatment", "Control",
            "Responded", "No Response", "Responded", "No Response",
        ]
        source = [0, 1, 2, 2, 3, 3, 4, 4]
        target = [1, 2, 3, 4, 5, 6, 7, 8]
        probs = [0.6, 0.8, 0.5, 0.5, 0.6, 0.4, 0.4, 0.6]
    elif flow_type == "Pre\u2192Post Change":
        labels = [
            "Pre: Yes", "Pre: No",
            "Post: Yes", "Post: No", "Post: Yes", "Post: No",
        ]
        source = [0, 0, 1, 1]
        target = [2, 3, 4, 5]
        probs = [0.7, 0.3, 0.2, 0.8]
    else:
        labels = [
            "Symptom Present", "Test +", "Test -",
            "Disease +", "Disease -", "Disease +", "Disease -",
        ]
        source = [0, 0, 1, 1, 2, 2]
        target = [1, 2, 3, 4, 5, 6]
        probs = [0.8, 0.2, 0.7, 0.3, 0.1, 0.9]
    values = [int(n * p) for p in probs]
    for v in range(1, len(values)):
        values[v] = min(
            values[v],
            values[(v - 1) // 2 if flow_type != "Diagnostic Flow" else v // 2],
        )
    colors_list = px.colors.qualitative.Plotly * 3
    fig = go.Figure(
        data=[
            go.Sankey(
                node=dict(
                    label=labels if show_labels else [""] * len(labels),
                    color=colors_list[: len(labels)],
                    pad=15,
                    thickness=20,
                ),
                link=dict(
                    source=source,
                    target=target,
                    value=values,
                    color=[colors_list[s % len(colors_list)] for s in source],
                ),
            )
        ]
    )
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10))
    return finalize_figure(fig, height=400)


def cleveland_dot_graph(controls, dataset=None):
    n_cats = int(_num(controls, "n_cats", 10))
    sort_by = _opt(controls, "sort_by", "Value")
    show_ci = bool(_num(controls, "show_ci", True))
    error = float(_num(controls, "variability", 0.15))

    np.random.seed(42)
    nc = n_cats
    values = np.random.uniform(10, 90, nc)
    errors = np.random.uniform(error * 5, error * 15, nc)
    cats = [f"Item {chr(65+i)}" for i in range(nc)]
    df = pd.DataFrame({"Category": cats, "Value": values, "Error": errors})
    if sort_by == "Value":
        df = df.sort_values("Value")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["Value"].tolist(),
            y=df["Category"].tolist(),
            mode="markers",
            marker=dict(color="#4C78A8", size=10),
            error_x=dict(type="data", array=(df["Error"] * 1.96).tolist(), visible=show_ci),
            hovertemplate="%{y}: %{x:.1f} \u00b1 %{error_x.array:.1f}<extra></extra>",
        )
    )
    fig.add_vline(x=np.mean(values), line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Value",
        yaxis_title="",
    )
    return finalize_figure(fig, height=400)


def venn_graph(controls, dataset=None):
    n_sets = int(_num(controls, "n_sets", 3))
    size_a = int(_num(controls, "size_a", 100))
    size_b = int(_num(controls, "size_b", 80))
    overlap_ab = int(_num(controls, "overlap_ab", 33))
    size_c = int(_num(controls, "size_c", 60))
    overlap_ac = int(_num(controls, "overlap_ac", 15))
    overlap_bc = int(_num(controls, "overlap_bc", 10))
    overlap_abc = int(_num(controls, "overlap_abc", 3))

    np.random.seed(42)

    a_only = max(0, size_a - overlap_ab)
    b_only = max(0, size_b - overlap_ab)
    if n_sets == 2:
        sets = [a_only, overlap_ab, b_only]
        labels = [f"A only<br>{a_only}", f"A\u2229B<br>{overlap_ab}", f"B only<br>{b_only}"]
        set_labels = ["Set A", "Set B"]
    else:
        ac_only = max(0, overlap_ac - overlap_abc)
        bc_only = max(0, overlap_bc - overlap_abc)
        abc = max(0, overlap_abc)
        a_only = max(0, size_a - overlap_ab - overlap_ac + overlap_abc)
        b_only = max(0, size_b - overlap_ab - overlap_bc + overlap_abc)
        c_only = max(0, size_c - overlap_ac - overlap_bc + overlap_abc)
        ab_only = max(0, overlap_ab - abc)
        labels = [
            f"A<br>{a_only}", f"B<br>{b_only}", f"C<br>{c_only}",
            f"A\u2229B<br>{ab_only}", f"A\u2229C<br>{ac_only}",
            f"B\u2229C<br>{bc_only}", f"A\u2229B\u2229C<br>{abc}",
        ]
        sets = [a_only, b_only, c_only, ab_only, ac_only, bc_only, abc]
        set_labels = ["Set A", "Set B", "Set C"]

    fig = go.Figure()
    if n_sets == 2:
        total = size_a + size_b
        base_r = 2.0
        r_a = math.sqrt(size_a / total) * base_r
        r_b = math.sqrt(size_b / total) * base_r
        max_possible = math.pi * min(r_a, r_b) ** 2
        area_ratio = overlap_ab / min(size_a, size_b) if min(size_a, size_b) > 0 else 0
        target_area = area_ratio * max_possible
        if overlap_ab <= 0:
            d = r_a + r_b + 0.3
        elif area_ratio >= 0.99:
            d = abs(r_a - r_b) * 0.3
        else:
            f = lambda dd: _circle_overlap_area(dd, r_a, r_b) - target_area
            d = scipy.optimize.brentq(
                f, max(0.01, abs(r_a - r_b) * 1.001), (r_a + r_b) * 0.999
            )
        cx_a, cy_a = -d / 2, 0
        cx_b, cy_b = d / 2, 0
        fig.add_shape(
            type="circle",
            x0=cx_a - r_a, y0=cy_a - r_a, x1=cx_a + r_a, y1=cy_a + r_a,
            fillcolor="rgba(76, 120, 168, 0.35)",
            line=dict(color="#4C78A8", width=2),
        )
        fig.add_shape(
            type="circle",
            x0=cx_b - r_b, y0=cy_b - r_b, x1=cx_b + r_b, y1=cy_b + r_b,
            fillcolor="rgba(228, 87, 86, 0.35)",
            line=dict(color="#E45756", width=2),
        )
        a_txt, b_txt, o_txt = str(a_only), str(b_only), str(overlap_ab)
        fig.add_annotation(
            x=cx_a - r_a * 0.6, y=0, text=a_txt,
            showarrow=False, font=dict(size=16, color="white"),
        )
        fig.add_annotation(
            x=0, y=0, text=o_txt,
            showarrow=False, font=dict(size=16, color="white"),
        )
        fig.add_annotation(
            x=cx_b + r_b * 0.6, y=0, text=b_txt,
            showarrow=False, font=dict(size=16, color="white"),
        )
        fig.add_annotation(
            x=cx_a, y=cy_a + r_a + 0.3, text="Set A",
            showarrow=False, font=dict(size=14, color="#4C78A8"),
        )
        fig.add_annotation(
            x=cx_b, y=cy_b + r_b + 0.3, text="Set B",
            showarrow=False, font=dict(size=14, color="#E45756"),
        )
        padding_x = d / 2 + max(r_a, r_b) + 0.4
        padding_y = max(r_a, r_b) + 0.4
        fig.update_xaxes(range=[-padding_x, padding_x], visible=False)
        fig.update_yaxes(range=[-padding_y, padding_y], visible=False)
    else:
        total = size_a + size_b + size_c
        base_r = 2.0
        r_a = math.sqrt(size_a / total) * base_r if size_a > 0 else 0.5
        r_b = math.sqrt(size_b / total) * base_r if size_b > 0 else 0.5
        r_c = math.sqrt(size_c / total) * base_r if size_c > 0 else 0.5

        s_ab = _ideal_sep(r_a, r_b, overlap_ab, size_a, size_b)
        s_ac = _ideal_sep(r_a, r_c, overlap_ac, size_a, size_c)
        s_bc = _ideal_sep(r_b, r_c, overlap_bc, size_b, size_c)
        s = max(0.5, (s_ab + s_ac + s_bc) / 3)
        h = s * math.sqrt(3) / 2
        cx_a, cy_a = 0, h * 2 / 3
        cx_b, cy_b = -s / 2, -h / 3
        cx_c, cy_c = s / 2, -h / 3
        circle_colors = [
            ("rgba(76, 120, 168, 0.30)", "#4C78A8"),
            ("rgba(228, 87, 86, 0.30)", "#E45756"),
            ("rgba(0, 204, 150, 0.30)", "#00CC96"),
        ]
        for cx, cy, r, (fc, lc) in zip(
            [cx_a, cx_b, cx_c], [cy_a, cy_b, cy_c], [r_a, r_b, r_c], circle_colors
        ):
            fig.add_shape(
                type="circle",
                x0=cx - r, y0=cy - r, x1=cx + r, y1=cy + r,
                fillcolor=fc, line=dict(color=lc, width=2),
            )

        centers = {
            "A": (cx_a, cy_a, r_a, "#4C78A8"),
            "B": (cx_b, cy_b, r_b, "#E45756"),
            "C": (cx_c, cy_c, r_c, "#00CC96"),
        }
        only_map = {
            "A only": a_only, "B only": b_only, "C only": c_only,
            "A\u2229B only": ab_only, "A\u2229C only": ac_only,
            "B\u2229C only": bc_only, "A\u2229B\u2229C": abc,
        }
        ann_color = {
            "A only": "#4C78A8", "B only": "#E45756", "C only": "#00CC96",
            "A\u2229B only": "white", "A\u2229C only": "white",
            "B\u2229C only": "white", "A\u2229B\u2229C": "white",
        }
        ann_positions = {
            "A only": (cx_a, cy_a, -1, 0),
            "B only": (cx_b, cy_b, 1, 0),
            "C only": (cx_c, cy_c, 0, -1),
            "A\u2229B only": ((cx_a + cx_b) / 2, (cy_a + cy_b) / 2, 0, 0),
            "A\u2229C only": ((cx_a + cx_c) / 2, (cy_a + cy_c) / 2, 0, 0),
            "B\u2229C only": ((cx_b + cx_c) / 2, (cy_b + cy_c) / 2, 0, 0),
            "A\u2229B\u2229C": ((cx_a + cx_b + cx_c) / 3, (cy_a + cy_b + cy_c) / 3, 0, 0),
        }
        for key, (bx, by, ddx, ddy) in ann_positions.items():
            val = only_map[key]
            if key in ("A only", "B only", "C only"):
                ck = key[0]
                _, _, cr, _ = centers[ck]
                ppx, ppy = _region_pos(bx, by, cr, ddx, ddy)
            else:
                ppx, ppy = bx, by
            fig.add_annotation(
                x=ppx, y=ppy, text=str(val),
                showarrow=False, font=dict(size=15, color=ann_color[key]),
            )
        for ck, (cx, cy, cr, cc) in centers.items():
            fig.add_annotation(
                x=cx, y=cy + cr + 0.3, text=f"Set {ck}",
                showarrow=False, font=dict(size=14, color=cc),
            )
        x_ext = max(cx_a + r_a, abs(cx_b) + r_b, abs(cx_c) + r_c) + 0.4
        y_ext = max(cy_a + r_a, abs(cy_b) + r_b, abs(cy_c) + r_c) + 0.4
        padding_3 = max(x_ext, y_ext)
        fig.update_xaxes(range=[-padding_3, padding_3], visible=False)
        fig.update_yaxes(range=[-padding_3, padding_3], visible=False)
    fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=50, b=10),
        xaxis=dict(showticklabels=False, zeroline=False),
        yaxis=dict(showticklabels=False, zeroline=False),
        title=f"Venn Diagram: {', '.join(set_labels)}",
    )
    return finalize_figure(fig, height=400)


# =========================
# CONTROLS SCHEMAS + HELP
# =========================

_GROUPED_BAR_HELP = {
    "interpretation": [
        "Bar height = group mean",
        "Error bars = variability",
        "Non-overlapping = likely sig.",
        "Pattern consistency across cats",
    ],
    "when_to_use": [
        "Compare groups across categories",
        "Show means with uncertainty",
        "Present descriptive results",
        "Visualize interaction effects",
    ],
    "tests": [
        "Two-way ANOVA",
        "Welch's t-test",
        "Mixed-effects models",
        "Post-hoc comparisons",
    ],
    "mistake": [
        "Bars should always start at zero to avoid misleading visual amplification "
        "of differences. Truncated y-axes exaggerate small effects."
    ],
}

_ERROR_BAR_HELP = {
    "interpretation": [
        "Dot = group mean",
        "Bar = confidence interval",
        "Non-overlapping CIs approx p < .05",
        "Wide CI = imprecise estimate",
    ],
    "when_to_use": [
        "Show precision of estimates",
        "Compare group means visually",
        "Present meta-analysis results",
        "Forest plots",
    ],
    "tests": [
        "t-test",
        "ANOVA",
        "Welch's t-test",
        "Linear regression",
    ],
    "mistake": [
        "Non-overlapping 95% CIs are more conservative than p < 0.05 - they "
        "approximately correspond to p < 0.01. Overlapping CIs do NOT guarantee non-significance."
    ],
}

_PAIRED_LINE_HELP = {
    "interpretation": [
        "Each line = one subject",
        "Upward = increase over time",
        "Downward = decrease over time",
        "Thick line = group average",
        "Consistent direction = effect",
    ],
    "when_to_use": [
        "Pre-post intervention studies",
        "Within-subject designs",
        "Repeated measures (2 time points)",
        "Crossover trials",
    ],
    "tests": [
        "Paired t-test",
        "Wilcoxon Signed-Rank",
        "Repeated measures ANOVA",
        "Linear mixed models",
    ],
    "mistake": [
        "Ignoring the paired nature of the data. Using an independent t-test on "
        "paired data inflates Type II error and ignores within-subject correlation."
    ],
}

_BOXPLOT_COMP_HELP = {
    "interpretation": [
        "Compare medians across groups",
        "Box overlap approx group similarity",
        "Box size = group variability",
        "Whisker length = tail behavior",
    ],
    "when_to_use": [
        "Compare multiple groups robustly",
        "Check equal variance assumption",
        "Identify group-level outliers",
        "Explore pilot data",
    ],
    "tests": [
        "One-way ANOVA",
        "Welch's ANOVA",
        "Kruskal-Wallis",
        "Levene's test (variance)",
    ],
    "mistake": [
        "Boxplots hide distribution shape entirely - different distributions can "
        "produce identical boxplots (Anscombe's quartet). Always check with a violin plot too."
    ],
}

_VIOLIN_COMP_HELP = {
    "interpretation": [
        "Width = density of data",
        "Shift = group difference",
        "Shape difference = distributional diff",
        "Box inside shows median & IQR",
    ],
    "when_to_use": [
        "Replace boxplot for detailed comparison",
        "Detect shape differences between groups",
        "Assess normality & equal variance",
        "Visualize 2-group comparisons",
    ],
    "tests": [
        "Independent t-test",
        "Mann-Whitney U",
        "Welch's t-test",
        "Fligner-Killeen (variance)",
    ],
    "mistake": [
        "Violin width is often misinterpreted as frequency. It represents density - "
        "a wide violin does not mean more data, it means data are more spread out."
    ],
}

_BEESWARM_HELP = {
    "interpretation": [
        "Each dot = one observation",
        "No overlap = exact value",
        "Density = vertical stacking",
        "Curved edge = distribution",
    ],
    "when_to_use": [
        "Small to moderate n",
        "Show every data point",
        "Avoid jitter ambiguity",
        "Publication-ready plots",
    ],
    "tests": [
        "Independent t-test",
        "Mann-Whitney U",
        "Welch's t-test",
        "Permutation test",
    ],
    "mistake": [
        "Cluttered with n > 200. Use violin or boxplot for larger samples."
    ],
}

_TIME_SERIES_HELP = {
    "interpretation": [
        "X-axis = time order",
        "Points connected by line",
        "Trend = long-term direction",
        "Seasonality = repeating pattern",
    ],
    "when_to_use": [
        "Longitudinal / repeated data",
        "Trend analysis / forecasting",
        "Seasonal pattern detection",
        "Intervention effect analysis",
    ],
    "tests": [
        "Augmented Dickey-Fuller",
        "Ljung-Box test",
        "Durbin-Watson test",
        "Granger causality",
    ],
    "mistake": [
        "Don't connect points across missing time gaps. Always check for "
        "autocorrelation before modeling."
    ],
}

_PIE_CHART_HELP = {
    "interpretation": [
        "Each slice = proportion",
        "Area encodes percentage",
        "Full circle = 100%",
        "Best for few categories",
    ],
    "when_to_use": [
        "Simple part-to-whole",
        "Few categories (2-5)",
        "Rough visual comparison",
        "Non-technical audience",
    ],
    "tests": [
        "Chi-square GOF",
        "Binomial test",
        "Proportion tests",
        "Confidence intervals",
    ],
    "mistake": [
        ">5 slices is hard to read. 3D pies distort proportions. Bar charts or "
        "treemaps are often better."
    ],
}

_AREA_GRAPH_HELP = {
    "interpretation": [
        "Filled area = magnitude",
        "Stacked = total + composition",
        "Overlaid = compare shapes",
        "Slope = rate of change",
    ],
    "when_to_use": [
        "Magnitude over time",
        "Compare series contributions",
        "Cumulative trends",
        "Composition changes",
    ],
    "tests": [
        "Time series decomposition",
        "Change point detection",
        "Trend analysis",
        "Intervention analysis",
    ],
    "mistake": [
        ">4 stacked series becomes unreadable. Overlaid areas need transparency."
    ],
}

_STACKED_BAR_HELP = {
    "interpretation": [
        "Total bar = group total",
        "Segment = category contribution",
        "100% = proportions not counts",
        "Compare composition across groups",
    ],
    "when_to_use": [
        "Show group composition",
        "Compare totals and parts",
        "Survey response breakdowns",
        "Budget allocation view",
    ],
    "tests": [
        "Chi-square independence",
        "Fisher's exact test",
        "G-test",
        "Correspondence analysis",
    ],
    "mistake": [
        "Non-100% bars are hard to compare across different totals. Normalize to "
        "100% for composition comparison."
    ],
}

_SANKEY_HELP = {
    "interpretation": [
        "Width = flow volume",
        "Colors = categories",
        "Nodes = decision points",
        "Thin paths = small subgroups",
    ],
    "when_to_use": [
        "Visualize categorical flow",
        "Show attrition in trials",
        "Display diagnostic pathways",
        "Pre-post transition patterns",
    ],
    "tests": [
        "McNemar's test (pre\u2192post)",
        "Chi-square (flow patterns)",
        "Logistic regression",
        "Markov transition models",
    ],
    "mistake": [
        "Too many nodes create unreadable diagrams. Limit to 10-15 nodes and "
        "group small categories into 'Other'."
    ],
}

_CLEVELAND_DOT_HELP = {
    "interpretation": [
        "Dot = point estimate",
        "Bar = 95% confidence interval",
        "Dashed line = overall mean",
        "Dot position = relative ranking",
    ],
    "when_to_use": [
        "Compare many categories",
        "Replace bar charts (avoids zero-baseline issue)",
        "Show rankings with uncertainty",
        "Forest-plot style summaries",
    ],
    "tests": [
        "One-sample t-test vs mean",
        "Confidence interval analysis",
        "Effect size comparison",
        "Meta-analysis",
    ],
    "mistake": [
        "Cleveland dot plots with too many categories (> 25) become cluttered. "
        "Use hierarchical grouping or filtering for large sets."
    ],
}

_VENN_HELP = {
    "interpretation": [
        "Circle size = set size",
        "Overlap = intersection",
        "No overlap = disjoint sets",
        "Jaccard = overlap / union",
    ],
    "when_to_use": [
        "Show gene set overlaps",
        "Display diagnostic test agreement",
        "Visualize survey response overlap",
        "Illustrate inclusion/exclusion criteria",
    ],
    "tests": [
        "Fisher's exact test",
        "Cohen's kappa",
        "Jaccard/Tanimoto coefficient",
        "Overlap coefficient",
    ],
    "mistake": [
        "Venn diagrams assume all intersections exist. With more than 3 sets, "
        "Euler diagrams (area-proportional) are preferred."
    ],
}


GRAPHS = {
    "Grouped Bar Chart": _spec("grouped-bar-chart", grouped_bar_graph, [
        {"name": "n_groups", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "n_cats", "kind": "select", "options": [2, 3, 4], "default": 4},
        {"name": "effect", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 1.0,
         "help": "How much groups differ from each other"},
        {"name": "show_error", "kind": "boolean", "default": True},
    ], _GROUPED_BAR_HELP),
    "Error Bar Plot": _spec("error-bar-plot", error_bar_graph, [
        {"name": "sample_size", "kind": "number", "min": 5, "max": 100, "step": 1, "default": 30},
        {"name": "n_groups", "kind": "select", "options": [2, 3, 4, 5], "default": 3},
        {"name": "ci_width", "kind": "select_slider", "options": [0.80, 0.85, 0.90, 0.95, 0.99], "default": 0.95,
         "help": "Width of confidence interval"},
        {"name": "effect", "kind": "number", "min": 0.0, "max": 2.0, "step": 0.1, "default": 0.5},
    ], _ERROR_BAR_HELP),
    "Paired Line Plot": _spec("paired-line-plot", paired_line_graph, [
        {"name": "n_pairs", "kind": "number", "min": 5, "max": 100, "step": 1, "default": 20},
        {"name": "effect", "kind": "number", "min": -2.0, "max": 2.0, "step": 0.1, "default": 0.8,
         "help": "How much values change from pre to post"},
        {"name": "noise", "kind": "number", "min": 0.1, "max": 2.0, "step": 0.1, "default": 0.5},
        {"name": "show_means", "kind": "boolean", "default": True},
    ], _PAIRED_LINE_HELP),
    "Boxplot Comparison": _spec("boxplot-comparison", boxplot_comp_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 50},
        {"name": "n_groups", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "effect", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 0.8},
        {"name": "var_ratio", "kind": "number", "min": 0.2, "max": 5.0, "step": 0.1, "default": 1.0,
         "help": "Heterogeneity of variance across groups"},
    ], _BOXPLOT_COMP_HELP),
    "Violin Comparison": _spec("violin-comparison", violin_comp_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 60},
        {"name": "n_groups", "kind": "select", "options": [2, 3], "default": 2},
        {"name": "effect", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 1.0},
        {"name": "shape_diff", "kind": "boolean", "default": False,
         "help": "Make groups have different distribution shapes"},
        {"name": "split", "kind": "boolean", "default": False},
    ], _VIOLIN_COMP_HELP),
    "Beeswarm / Swarm Plot": _spec("beeswarm-swarm-plot", beeswarm_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 150, "step": 1, "default": 40},
        {"name": "n_groups", "kind": "select", "options": [2, 3, 4], "default": 2},
        {"name": "separation", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 1.0},
    ], _BEESWARM_HELP),
    "Time Series Plot": _spec("time-series-plot", time_series_graph, [
        {"name": "n_points", "kind": "number", "min": 20, "max": 300, "step": 1, "default": 100},
        {"name": "trend", "kind": "select",
         "options": ["None (stationary)", "Linear", "Seasonal", "Trend + Seasonal"], "default": "None (stationary)"},
        {"name": "noise", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 0.5},
    ], _TIME_SERIES_HELP),
    "Pie Chart": _spec("pie-chart", pie_chart_graph, [
        {"name": "n_slices", "kind": "select", "options": [3, 4, 5, 6], "default": 4},
        {"name": "pattern", "kind": "select", "options": ["Equal", "Dominant", "Gradual"], "default": "Dominant"},
        {"name": "explode", "kind": "boolean", "default": False},
    ], _PIE_CHART_HELP),
    "Area Graph": _spec("area-graph", area_graph_graph, [
        {"name": "n_points", "kind": "number", "min": 10, "max": 100, "step": 1, "default": 40},
        {"name": "n_series", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "style", "kind": "select", "options": ["Stacked", "Overlaid"], "default": "Stacked"},
    ], _AREA_GRAPH_HELP),
    "Stacked Bar Chart": _spec("stacked-bar-chart", stacked_bar_graph, [
        {"name": "n_groups", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "n_cats", "kind": "select", "options": [2, 3, 4], "default": 4},
        {"name": "style", "kind": "select", "options": ["Stacked", "100% Stacked"], "default": "Stacked"},
    ], _STACKED_BAR_HELP),
    "Sankey Diagram": _spec("sankey-diagram", sankey_graph, [
        {"name": "flow_type", "kind": "select",
         "options": ["Treatment Pathway", "Pre\u2192Post Change", "Diagnostic Flow"], "default": "Treatment Pathway"},
        {"name": "sample_size", "kind": "number", "min": 50, "max": 1000, "step": 10, "default": 200},
        {"name": "show_labels", "kind": "boolean", "default": True},
    ], _SANKEY_HELP),
    "Cleveland Dot Plot": _spec("cleveland-dot-plot", cleveland_dot_graph, [
        {"name": "n_cats", "kind": "select", "options": [5, 10, 15, 20], "default": 10},
        {"name": "sort_by", "kind": "select", "options": ["Value", "Alphabetical"], "default": "Value"},
        {"name": "show_ci", "kind": "boolean", "default": True},
        {"name": "variability", "kind": "number", "min": 0.05, "max": 0.5, "step": 0.05, "default": 0.15,
         "help": "How much noise/error around each estimate"},
    ], _CLEVELAND_DOT_HELP),
    "Venn / Euler Diagram": _spec("venn-euler-diagram", venn_graph, [
        {"name": "n_sets", "kind": "select", "options": [2, 3], "default": 3},
        {"name": "size_a", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 100},
        {"name": "size_b", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 80},
        {"name": "overlap_ab", "kind": "number", "min": 0, "max": 200, "step": 1, "default": 33},
        {"name": "size_c", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 60},
        {"name": "overlap_ac", "kind": "number", "min": 0, "max": 200, "step": 1, "default": 15},
        {"name": "overlap_bc", "kind": "number", "min": 0, "max": 200, "step": 1, "default": 10},
        {"name": "overlap_abc", "kind": "number", "min": 0, "max": 200, "step": 1, "default": 3},
    ], _VENN_HELP),
}

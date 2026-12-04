"""Post-Hoc Plots — Graph Explorer (desktop port).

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

from .shared import finalize_figure, _gen_ph_data, _assign_cld


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


# ================================================================
# WIDGETS
# ================================================================


def ci_comparison_graph(controls, dataset=None):
    ng = int(_opt(controls, "num_groups", 4))
    npg = int(_num(controls, "obs_per_group", 30))
    eff = _opt(controls, "effect_size", "Medium")
    alpha = float(_num(controls, "alpha", 0.05))
    data = _gen_ph_data(ng, npg, eff)
    fig = go.Figure()
    pairs_sorted = sorted(data["pairs"], key=lambda p: p["md"])
    for p in pairs_sorted:
        col = "#00CC96" if p["p"] <= alpha else "#E45756"
        fig.add_trace(go.Scatter(
            x=[p["md"]], y=[p["pair"]], mode="markers",
            marker=dict(size=11, color=col, symbol="diamond"),
            showlegend=False,
            error_x=dict(type="data", symmetric=False,
                         array=[[p["ci_hi"] - p["md"]]],
                         arrayminus=[[p["md"] - p["ci_lo"]]],
                         color=col, thickness=2, width=8),
            hovertemplate="%{y}<br>MD = %{x:.3f}<br>95%CI [%{customdata[0]:.3f}, %{customdata[1]:.3f}]<br>p = %{customdata[2]:.4f}<extra></extra>",
            customdata=[[p["ci_lo"], p["ci_hi"], p["p"]]],
        ))
    fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_layout(template="plotly_dark", height=400,
                      title="Pairwise Confidence Intervals",
                      xaxis_title="Mean Difference",
                      margin=dict(l=10, r=10, t=30, b=10))
    return finalize_figure(fig, height=400)


def forest_graph(controls, dataset=None):
    ng = int(_opt(controls, "num_groups", 4))
    npg = int(_num(controls, "obs_per_group", 30))
    eff = _opt(controls, "effect_size", "Medium")
    alpha = float(_num(controls, "alpha", 0.05))
    correction = _opt(controls, "correction", "Unadjusted")
    sort = bool(_opt(controls, "sort", True))
    data = _gen_ph_data(ng, npg, eff)
    pkey = "p" if correction == "Unadjusted" else ({"Bonferroni": "p_bonf", "Holm": "p_holm"})[correction]
    pairs_sorted = sorted(data["pairs"], key=lambda p: abs(p["md"]), reverse=sort)
    fig = go.Figure()
    for p in pairs_sorted:
        col = "#00CC96" if p[pkey] <= alpha else "#E45756"
        ypos = p["pair"] if not sort else p["pair"]
        fig.add_trace(go.Scatter(
            x=[p["md"]], y=[ypos], mode="markers+text",
            marker=dict(size=10, color=col),
            text=[f"{p['md']:.2f}"],
            textposition="middle right",
            showlegend=False,
            error_x=dict(type="data", symmetric=False,
                         array=[[p["ci_hi"] - p["md"]]],
                         arrayminus=[[p["md"] - p["ci_lo"]]],
                         color=col, thickness=2, width=8),
            hovertemplate=f"%{{y}}<br>MD = %{{x:.3f}}<br>CI [%{{customdata[0]:.3f}}, %{{customdata[1]:.3f}}]<br>p({correction}) = %{{customdata[2]:.4f}}<extra></extra>",
            customdata=[[p["ci_lo"], p["ci_hi"], p[pkey]]],
        ))
    fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_layout(template="plotly_dark", height=350,
                      title=f"Forest Plot — {correction} p-values",
                      xaxis_title="Mean Difference",
                      margin=dict(l=10, r=60, t=30, b=10))
    return finalize_figure(fig, height=350)


def cld_graph(controls, dataset=None):
    ng = int(_opt(controls, "num_groups", 4))
    npg = int(_num(controls, "obs_per_group", 30))
    eff = _opt(controls, "effect_size", "Medium")
    alpha = float(_num(controls, "alpha", 0.05))
    use_adjusted = bool(_opt(controls, "use_adjusted", True))
    data = _gen_ph_data(ng, npg, eff)
    pmat = data["pmat"].copy()
    if use_adjusted:
        for p in data["pairs"]:
            pmat[p["i"], p["j"]] = pmat[p["j"], p["i"]] = p["p_holm"]
    letters = _assign_cld(data["gm"], pmat, alpha)
    df_cld = pd.DataFrame({"Group": data["labels"], "Mean": data["gm"], "Letter": letters})
    df_cld = df_cld.sort_values("Mean", ascending=False).reset_index(drop=True)
    colors = px.colors.qualitative.Plotly[:ng]
    fig = go.Figure()
    for idx, row in df_cld.iterrows():
        gi = int(row["Group"].split()[-1]) - 1
        fig.add_trace(go.Bar(
            x=[row["Mean"]], y=[row["Group"]],
            orientation="h",
            marker=dict(color=colors[idx % len(colors)]),
            text=row["Letter"],
            textposition="outside",
            showlegend=False,
            hovertemplate="%{y}<br>Mean = %{x:.3f}<br>Letter = %{text}<extra></extra>",
        ))
    fig.update_layout(template="plotly_dark", height=350,
                      title=f"Compact Letter Display (α = {alpha})",
                      xaxis_title="Mean",
                      margin=dict(l=10, r=50, t=30, b=10))
    return finalize_figure(fig, height=350)


def significance_heatmap_graph(controls, dataset=None):
    ng = int(_opt(controls, "num_groups", 4))
    npg = int(_num(controls, "obs_per_group", 30))
    eff = _opt(controls, "effect_size", "Medium")
    alpha = float(_num(controls, "alpha", 0.05))
    display = _opt(controls, "display", "p-values (adjusted)")
    correction = _opt(controls, "correction", "Unadjusted")
    data = _gen_ph_data(ng, npg, eff)
    pmat = data["pmat"].copy()
    if correction == "Bonferroni":
        for p in data["pairs"]:
            pmat[p["i"], p["j"]] = pmat[p["j"], p["i"]] = p["p_bonf"]
    elif correction == "Holm":
        for p in data["pairs"]:
            pmat[p["i"], p["j"]] = pmat[p["j"], p["i"]] = p["p_holm"]
    np.fill_diagonal(pmat, np.nan)
    np.fill_diagonal(data["dmat"], np.nan)
    if display == "p-values (adjusted)":
        z = pmat
        cs = [[0, "#00CC96"], [alpha, "#FFD700"], [1, "#E45756"]]
        tt = "%{z:.4f}"
        title = f"Post-Hoc p-values ({correction})"
        zmn, zmx = 0, 1
    elif display == "Cohen's d":
        z = data["dmat"]
        vmx = max(np.nanmax(np.abs(z)), 0.01)
        cs = "RdBu_r"
        tt = "%{z:.2f}"
        title = "Pairwise Cohen's d"
        zmn, zmx = -vmx, vmx
    else:
        z = (pmat <= alpha).astype(float)
        np.fill_diagonal(z, np.nan)
        cs = [[0, "#E45756"], [1, "#00CC96"]]
        tt = "%{z}"
        title = f"Significance Binary (α = {alpha})"
        zmn, zmx = 0, 1
    fig = go.Figure(data=go.Heatmap(
        z=z, x=data["labels"], y=data["labels"],
        texttemplate=tt, colorscale=cs,
        zmin=zmn, zmax=zmx,
        hovertemplate="%{x} vs %{y}<br>%{z:.4f}<extra></extra>",
    ))
    fig.update_layout(template="plotly_dark", height=400,
                      title=title, margin=dict(l=10, r=10, t=30, b=10))
    return finalize_figure(fig, height=400)


def network_graph(controls, dataset=None):
    ng = int(_opt(controls, "num_groups", 5))
    npg = int(_num(controls, "obs_per_group", 30))
    eff = _opt(controls, "effect_size", "Medium")
    alpha = float(_num(controls, "alpha", 0.05))
    layout = _opt(controls, "layout", "Circle")
    data = _gen_ph_data(ng, npg, eff)
    angles = np.linspace(0, 2 * np.pi, ng, endpoint=False)
    if layout == "Spring (by mean)":
        gmin, gmax = min(data["gm"]), max(data["gm"])
        rng_s = gmax - gmin if gmax != gmin else 1
        radii = 0.3 + 0.7 * (data["gm"] - gmin) / rng_s
    else:
        radii = np.ones(ng)
    nx = radii * np.cos(angles)
    ny = radii * np.sin(angles)
    edge_x, edge_y = [], []
    for p in data["pairs"]:
        if p["p_holm"] <= alpha:
            edge_x += [nx[p["i"]], nx[p["j"]], None]
            edge_y += [ny[p["i"]], ny[p["j"]], None]
    fig = go.Figure()
    if edge_x:
        fig.add_trace(go.Scatter(
            x=edge_x, y=edge_y, mode="lines",
            line=dict(color="#00CC96", width=2),
            showlegend=False,
            hovertemplate="Significant difference<extra></extra>",
        ))
    fig.add_trace(go.Scatter(
        x=nx, y=ny, mode="markers+text",
        marker=dict(size=30, color=px.colors.qualitative.Plotly[:ng], line=dict(color="white", width=2)),
        text=data["labels"],
        textfont=dict(size=10, color="white"),
        textposition="middle center",
        showlegend=False,
        hovertemplate="%{text}<br>Mean = %{customdata:.3f}<extra></extra>",
        customdata=data["gm"],
    ))
    sig_count = sum(1 for p in data["pairs"] if p["p_holm"] <= alpha)
    fig.update_layout(
        template="plotly_dark", height=450,
        title=f"Pairwise Network — {sig_count} significant edges (Holm, α = {alpha})",
        xaxis=dict(visible=False, range=[-1.5, 1.5]),
        yaxis=dict(visible=False, range=[-1.5, 1.5], scaleanchor="x"),
        margin=dict(l=10, r=10, t=30, b=10),
    )
    return finalize_figure(fig, height=450)


def estimation_graph(controls, dataset=None):
    npg = int(_num(controls, "obs_per_group", 30))
    eff = _opt(controls, "effect_size", "Medium")
    alpha = float(_num(controls, "alpha", 0.05))
    label_a = _opt(controls, "label_a", "Control")
    label_b = _opt(controls, "label_b", "Treatment")
    data = _gen_ph_data(2, npg, eff)
    pair = data["pairs"][0]
    g0, g1 = data["gd"][0], data["gd"][1]
    m0, m1 = data["gm"][0], data["gm"][1]
    se0 = g0.std(ddof=1) / math.sqrt(npg)
    se1 = g1.std(ddof=1) / math.sqrt(npg)
    # alpha sets the confidence level of every interval drawn: 100(1 - alpha)%.
    level = 100 * (1 - alpha)
    t_grp = stats.t.ppf(1 - alpha / 2, npg - 1)
    t_diff = stats.t.ppf(1 - alpha / 2, 2 * npg - 2)
    xs0 = np.random.default_rng(42).uniform(-0.2, 0.2, npg)
    xs1 = np.random.default_rng(43).uniform(-0.2, 0.2, npg)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=xs0, y=g0, mode="markers",
        marker=dict(color="#4C78A8", size=6, opacity=0.7),
        name=label_a, showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=1 + xs1, y=g1, mode="markers",
        marker=dict(color="#E45756", size=6, opacity=0.7),
        name=label_b, showlegend=False,
    ))
    for xc, mc, sec, col in [(0, m0, se0, "#4C78A8"), (1, m1, se1, "#E45756")]:
        fig.add_trace(go.Scatter(
            x=[xc - 0.3, xc + 0.3], y=[mc, mc], mode="lines",
            line=dict(color=col, width=3), showlegend=False,
        ))
        fig.add_trace(go.Scatter(
            x=[xc, xc], y=[mc - t_grp * sec, mc + t_grp * sec], mode="lines",
            line=dict(color=col, width=2), showlegend=False,
        ))
    md = pair["md"]
    md_lo, md_hi = md - t_diff * pair["se"], md + t_diff * pair["se"]
    fig.add_trace(go.Scatter(
        x=[2], y=[md], mode="markers",
        marker=dict(size=14, color="#00CC96", symbol="diamond"),
        showlegend=False,
        error_y=dict(type="data", symmetric=False,
                     array=[[md_hi - md]], arrayminus=[[md - md_lo]],
                     color="#00CC96", thickness=2, width=8),
    ))
    fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_layout(
        template="plotly_dark", height=400,
        title=f"Estimation Plot: MD = {md:.3f}, {level:g}% CI [{md_lo:.3f}, {md_hi:.3f}]",
        xaxis=dict(tickvals=[0, 1, 2], ticktext=[label_a, label_b, "Mean Diff"], range=[-0.5, 2.5]),
        yaxis_title="Value",
        margin=dict(l=10, r=10, t=40, b=10),
    )
    return finalize_figure(fig, height=400)


def raincloud_ph_graph(controls, dataset=None):
    ng = int(_opt(controls, "num_groups", 3))
    npg = int(_num(controls, "obs_per_group", 40))
    eff = _opt(controls, "effect_size", "Medium")
    show_box = bool(_opt(controls, "show_box", True))
    show_violin = bool(_opt(controls, "show_violin", True))
    show_points = bool(_opt(controls, "show_points", True))
    data = _gen_ph_data(ng, npg, eff)
    fig = go.Figure()
    colors = px.colors.qualitative.Plotly[:ng]
    for gi in range(ng):
        vals = data["gd"][gi]
        if show_violin:
            fig.add_trace(go.Violin(
                y=vals, x0=gi, side="positive", line_color=colors[gi],
                fillcolor=colors[gi], opacity=0.4, name=data["labels"][gi],
                points=False, showlegend=False,
                bandwidth=npg ** -0.2,
            ))
        if show_box:
            fig.add_trace(go.Box(
                y=vals, x0=gi, fillcolor=colors[gi], line=dict(color=colors[gi]),
                opacity=0.6, width=0.12, name=data["labels"][gi],
                boxpoints=False, showlegend=False,
            ))
        if show_points:
            x_jit = np.random.default_rng(42 + gi).uniform(-0.2, 0.2, npg)
            fig.add_trace(go.Scatter(
                x=np.full(npg, gi) + x_jit, y=vals,
                mode="markers", marker=dict(color=colors[gi], size=5, opacity=0.7),
                name=data["labels"][gi], showlegend=False,
            ))
    fig.update_layout(
        template="plotly_dark", height=400,
        title="Raincloud Plot",
        xaxis=dict(tickvals=list(range(ng)), ticktext=data["labels"]),
        yaxis_title="Value",
        margin=dict(l=10, r=10, t=30, b=10),
    )
    return finalize_figure(fig, height=400)


# ================================================================
# HELP DICTIONARIES
# ================================================================

_CI_COMP_HELP = {
    "interpretation": ["Diamond = mean difference", "Bar = 95% CI", "Green = p ≤ α"],
    "when_to_use": ["After significant omnibus test", "Visualizing pairwise group differences"],
    "tests": ["Tukey HSD", "Bonferroni t-test", "Dunnett"],
    "mistake": ["CI overlap ≠ non-significant. Use adjusted CIs for post-hoc comparisons."],
}

_FOREST_HELP = {
    "interpretation": ["Points = mean difference", "Lines = 95% CI", "Labels = MD value", "Green = significant"],
    "when_to_use": ["Tukey/Games-Howell results", "Meta-analytic summaries"],
    "tests": ["Tukey HSD", "Games-Howell", "Dunnett"],
    "mistake": ["Comparing across different outcome scales or ignoring multiplicity correction."],
}

_CLD_HELP = {
    "interpretation": ["Same letter = not significantly different", "Different letter = significantly different", "Two letters = intermediate group"],
    "when_to_use": ["Journal publication tables", "Agricultural/biological research"],
    "tests": ["Tukey HSD", "Duncan's MRT", "Fisher LSD"],
    "mistake": ["Letters depend on chosen α. CLD can be ambiguous with many groups."],
}

_HEATMAP_HELP = {
    "interpretation": ["Green = significant (p ≤ α)", "Red = not significant", "Yellow = borderline"],
    "when_to_use": ["Quick visual scan of pairwise results", "Supplementing CLD tables"],
    "tests": ["All post-hoc procedures"],
    "mistake": ["Using unadjusted p-values for inference after multiple tests."],
}

_NETWORK_HELP = {
    "interpretation": ["Nodes = groups", "Green edges = significant difference", "Isolated node = not sig different from any"],
    "when_to_use": ["Complex multi-group comparisons", "Presentation/communication to non-statisticians"],
    "tests": ["Any post-hoc procedure"],
    "mistake": ["Edge thickness ≠ effect size in this simple layout. Network layout can be misleading."],
}

_ESTIMATION_HELP = {
    "interpretation": ["Raw data plotted on left", "Mean ± CI shown as bar + whisker", "Right diamond = mean difference with CI", "Connecting lines show paired change"],
    "when_to_use": ["Two-group comparisons", "Showing both raw data and effect size", "Modern reporting standards"],
    "tests": ["Independent t-test", "Welch's t-test", "Mann-Whitney U"],
    "mistake": ["Not reporting the CI alongside the point estimate. Misinterpreting the Gardner-Altman scale."],
}

_RAINCLOUD_PH_HELP = {
    "interpretation": ["Cloud = density distribution", "Box = median + IQR", "Points = raw data", "Rain = vertical data distribution"],
    "when_to_use": ["Comparing distributions across groups", "Publication-quality visualizations"],
    "tests": ["One-way ANOVA", "Kruskal-Wallis", "All post-hoc methods"],
    "mistake": ["Hiding raw data behind summary statistics. Overcrowding with too many groups."],
}


# ================================================================
# GRAPH REGISTRY
# ================================================================

GRAPHS = {
    "Confidence Interval Comparison Plot": _spec("confidence-interval-comparison-plot", ci_comparison_graph, [
        {"name": "num_groups", "kind": "select", "options": [3, 4, 5, 6], "default": 4},
        {"name": "obs_per_group", "kind": "number", "min": 10, "max": 100, "step": 5, "default": 30},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "alpha", "kind": "number", "min": 0.001, "max": 0.10, "step": 0.001, "default": 0.05},
    ], _CI_COMP_HELP),
    "Mean Difference Forest Plot": _spec("mean-difference-forest-plot", forest_graph, [
        {"name": "num_groups", "kind": "select", "options": [3, 4, 5, 6], "default": 4},
        {"name": "obs_per_group", "kind": "number", "min": 10, "max": 100, "step": 5, "default": 30},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "alpha", "kind": "number", "min": 0.001, "max": 0.10, "step": 0.001, "default": 0.05},
        {"name": "correction", "kind": "select", "options": ["Unadjusted", "Bonferroni", "Holm"], "default": "Unadjusted"},
        {"name": "sort", "kind": "boolean", "default": True},
    ], _FOREST_HELP),
    "Compact Letter Display (CLD)": _spec("compact-letter-display-(cld)", cld_graph, [
        {"name": "num_groups", "kind": "select", "options": [3, 4, 5, 6], "default": 4},
        {"name": "obs_per_group", "kind": "number", "min": 10, "max": 100, "step": 5, "default": 30},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "alpha", "kind": "number", "min": 0.001, "max": 0.10, "step": 0.001, "default": 0.05},
        {"name": "use_adjusted", "kind": "boolean", "default": True},
    ], _CLD_HELP),
    "Significance Heatmap": _spec("significance-heatmap", significance_heatmap_graph, [
        {"name": "num_groups", "kind": "select", "options": [3, 4, 5, 6], "default": 4},
        {"name": "obs_per_group", "kind": "number", "min": 10, "max": 100, "step": 5, "default": 30},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "alpha", "kind": "number", "min": 0.001, "max": 0.10, "step": 0.001, "default": 0.05},
        {"name": "display", "kind": "select", "options": ["p-values (adjusted)", "Cohen's d", "Significance (binary)"], "default": "p-values (adjusted)"},
        {"name": "correction", "kind": "select", "options": ["Unadjusted", "Bonferroni", "Holm"], "default": "Unadjusted"},
    ], _HEATMAP_HELP),
    "Pairwise Network Graph": _spec("pairwise-network-graph", network_graph, [
        {"name": "num_groups", "kind": "select", "options": [3, 4, 5, 6, 7, 8], "default": 5},
        {"name": "obs_per_group", "kind": "number", "min": 10, "max": 100, "step": 5, "default": 30},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "alpha", "kind": "number", "min": 0.001, "max": 0.10, "step": 0.001, "default": 0.05},
        {"name": "layout", "kind": "select", "options": ["Circle", "Spring (by mean)"], "default": "Circle"},
    ], _NETWORK_HELP),
    "Estimation Plot (Gardner-Altman)": _spec("estimation-plot-(gardner-altman)", estimation_graph, [
        {"name": "obs_per_group", "kind": "number", "min": 10, "max": 80, "step": 5, "default": 30},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "alpha", "kind": "number", "min": 0.001, "max": 0.10, "step": 0.001, "default": 0.05},
        {"name": "label_a", "kind": "text", "default": "Control"},
        {"name": "label_b", "kind": "text", "default": "Treatment"},
    ], _ESTIMATION_HELP),
    "Raincloud Post Hoc Plot": _spec("raincloud-post-hoc-plot", raincloud_ph_graph, [
        {"name": "num_groups", "kind": "select", "options": [2, 3, 4], "default": 3},
        {"name": "obs_per_group", "kind": "number", "min": 15, "max": 100, "step": 5, "default": 40},
        {"name": "effect_size", "kind": "select", "options": ["None", "Small", "Medium", "Large"], "default": "Medium"},
        {"name": "show_box", "kind": "boolean", "default": True},
        {"name": "show_violin", "kind": "boolean", "default": True},
        {"name": "show_points", "kind": "boolean", "default": True},
    ], _RAINCLOUD_PH_HELP),
}

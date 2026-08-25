"""Ported nonparametric tests (Phase 3 batch 1).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import figure, format_p_value, info, result, success, table, warning


def _resolve_groups(sub, dv, group, group1, group2):
    levels = sub[group].unique().tolist()
    if group1 in levels:
        g1 = group1
    else:
        g1 = levels[0] if levels else None
    if group2 in levels and group2 != g1:
        g2 = group2
    else:
        g2 = next((l for l in levels if l != g1), None)
    if g1 is None or g2 is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    a = sub[sub[group] == g1][dv].to_numpy(dtype=float)
    b = sub[sub[group] == g2][dv].to_numpy(dtype=float)
    return str(g1), str(g2), a, b, levels


def mann_whitney(df, dataset_id, dv, group, group1=None, group2=None,
                 alpha: float = 0.05, tails: str = "two", **_):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    g1_name, g2_name, a, b, levels = _resolve_groups(sub, dv, group, group1, group2)
    alternative = "greater" if tails == "greater" else "less" if tails == "less" else "two-sided"
    u_stat, p = sps.mannwhitneyu(a, b, alternative=alternative)
    n1, n2 = len(a), len(b)
    rb = 1 - (2 * u_stat) / (n1 * n2)  # rank-biserial correlation
    med1, med2 = np.median(a), np.median(b)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean rank", "type": "float", "format": ".2f"}],
            [
                [g1_name, n1, med1, sps.rankdata(np.concatenate([a, b]))[:n1].mean()],
                [g2_name, n2, med2, sps.rankdata(np.concatenate([a, b]))[n1:].mean()],
            ],
        ),
        table(
            "Mann-Whitney U Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["U", f"{u_stat:.4f}"],
                ["p-value", format_p_value(p)],
                ["Rank-biserial r", f"{rb:.3f}"],
            ],
            footnote="Rank-biserial r: effect size (0 = no effect, ±1 = complete separation).",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Distributions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between distributions (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=a, name=g1_name, boxmean=False))
    fig.add_trace(go.Box(y=b, name=g2_name, boxmean=False))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title=f"Boxplots: {g1_name} vs {g2_name}")
    blocks.append(figure("Boxplots", fig))

    syntax = (f"NPAR TESTS /M-W= {dv} BY {group}({g1_name} {g2_name}) "
              f"/MISSING ANALYSIS.")
    return result("mann_whitney", "Mann-Whitney U Test", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def kruskal_wallis(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    groups = [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels]
    groups = [g for g in groups if len(g) > 0]
    if len(groups) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 groups with data.")

    h_stat, p = sps.kruskal(*groups)
    n = sum(len(g) for g in groups)
    eta2 = (h_stat - len(groups) + 1) / (n - len(groups)) if n > len(groups) else np.nan

    rows = []
    all_vals = np.concatenate(groups)
    ranks = sps.rankdata(all_vals)
    offset = 0
    for l, g in zip(levels, groups):
        if len(g) == 0:
            continue
        rows.append([str(l), len(g), np.median(g),
                     ranks[offset:offset + len(g)].mean()])
        offset += len(g)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean rank", "type": "float", "format": ".2f"}],
            rows,
        ),
        table(
            "Kruskal-Wallis Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["H", f"{h_stat:.4f}"],
                ["df", f"{len(groups) - 1}"],
                ["p-value", format_p_value(p)],
                ["Eta squared (η²)", f"{eta2:.3f}"],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Distributions differ significantly among groups (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among groups (α = {alpha})."))

    # Post-hoc: pairwise Mann-Whitney with Bonferroni correction.
    pairs = []
    for i in range(len(levels)):
        for j in range(i + 1, len(levels)):
            if len(groups[i]) == 0 or len(groups[j]) == 0:
                continue
            u, p2 = sps.mannwhitneyu(groups[i], groups[j])
            pairs.append([f"{levels[i]} vs {levels[j]}", u,
                          format_p_value(min(1.0, p2 * len(pairs) + 1))])
    if pairs:
        blocks.append(table(
            "Post-hoc pairwise comparisons (Bonferroni)",
            [{"name": "Comparison", "type": "str"}, {"name": "U", "type": "str"},
             {"name": "p adj.", "type": "str"}],
            [[r[0], f"{r[1]:.2f}", r[2]] for r in pairs],
            footnote="Pairwise Mann-Whitney U with Bonferroni-adjusted p-values.",
        ))

    fig = go.Figure()
    for l, g in zip(levels, groups):
        if len(g):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean=False))
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title=f"Boxplots by {group}")
    blocks.append(figure("Boxplots", fig))

    syntax = (f"NPAR TESTS /K-W= {dv} BY {group}(1 {len(groups)}) /MISSING ANALYSIS.")
    return result("kruskal_wallis", "Kruskal-Wallis Test", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def one_sample_wilcoxon(df, dataset_id, dv, mu: float = 0.0,
                        alpha: float = 0.05, tails: str = "two", **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 3:
        raise ValueError("Need at least 3 observations.")
    alternative = "greater" if tails == "greater" else "less" if tails == "less" else "two-sided"
    w_stat, p = sps.wilcoxon(x - mu, alternative=alternative)
    med = np.median(x)
    z_approx = (w_stat - n * (n + 1) / 4) / np.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    r_eff = abs(z_approx) / np.sqrt(n)

    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Median", f"{med:.4f}"],
                ["Test value (μ₀)", f"{mu:g}"],
            ],
        ),
        table(
            "Wilcoxon Signed-Rank Test (one-sample)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["W", f"{w_stat:.4f}"],
                ["p-value", format_p_value(p)],
                ["Effect size r", f"{r_eff:.3f}"],
            ],
            footnote="Effect size r = |z| / √n (approximation).",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Median differs significantly from {mu:g} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference from {mu:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=x, nbinsx=20, marker_color="#4C78A8", opacity=0.8))
    fig.add_vline(x=mu, line_dash="dash", line_color="#E45756",
                  annotation_text=f"μ₀ = {mu:g}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title=dv,
                      title=f"Distribution of {dv}")
    blocks.append(figure("Histogram", fig))

    syntax = f"NPAR TESTS /WILCOXON={dv} WITH {mu:g} (PAIRED) /MISSING ANALYSIS."
    return result("one_sample_wilcoxon", "One-sample Wilcoxon Signed-Rank Test",
                  blocks, dataset_id=dataset_id, syntax=syntax)

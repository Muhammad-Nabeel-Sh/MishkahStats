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


def sign_test_one_sample(df, dataset_id, dv, theta: float = 0.0,
                         alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    diffs = x - theta
    signs = np.sign(diffs)
    n_pos = int(np.sum(signs > 0))
    n_neg = int(np.sum(signs < 0))
    n_total = n_pos + n_neg
    if n_total > 0:
        p_sig = 2 * sps.binomtest(max(n_pos, n_neg), n_total, 0.5).pvalue
    else:
        p_sig = 1.0

    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Sample median", f"{np.median(x):.3f}"],
                ["Hypothesized median (θ₀)", f"{theta:g}"],
                ["n (non-zero differences)", f"{n_total}"],
                ["Positive differences", f"{n_pos}"],
                ["Negative differences", f"{n_neg}"],
            ],
        ),
        table(
            "Sign Test (one-sample)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["p-value (exact binomial)", format_p_value(p_sig)],
                ["Proportion positive", f"{n_pos / n_total:.3f}" if n_total else "—"],
            ],
            footnote="Two-sided exact binomial test on the sign counts (ties are dropped).",
        ),
    ]
    if p_sig < alpha:
        blocks.append(success(f"Median differs significantly from {theta:g} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference from {theta:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=x, name="Sample", boxmean="sd", marker_color="#4C78A8"))
    fig.add_hline(y=theta, line_dash="dash", line_color="#E45756",
                  annotation_text=f"θ₀ = {theta:g}")
    fig.update_layout(template="plotly_dark", height=380, yaxis_title=dv,
                      title=f"Distribution of {dv}")
    blocks.append(figure("Boxplot", fig))

    syntax = f"NPAR TESTS /SIGN={dv} WITH {theta:g} /MISSING ANALYSIS."
    return result("sign_test_one_sample", "Sign Test (One-sample)", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def wilcoxon_paired(df, dataset_id, dv1, dv2, alpha: float = 0.05,
                    tails: str = "two", **_):
    for col in (dv1, dv2):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv1, dv2]].dropna()
    a = sub[dv1].to_numpy(dtype=float)
    b = sub[dv2].to_numpy(dtype=float)
    n = len(a)
    if n < 5:
        raise ValueError("Need at least 5 paired observations.")
    alternative = "greater" if tails == "greater" else "less" if tails == "less" else "two-sided"
    stat, p = sps.wilcoxon(a, b, alternative=alternative)
    z_approx = (stat - n * (n + 1) / 4) / np.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    r_ws = abs(z_approx) / np.sqrt(n)

    blocks = [
        table(
            "Paired Samples Statistics",
            [{"name": "Measure", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean", "type": "float", "format": ".3f"}],
            [[dv1, n, np.median(a), np.mean(a)],
             [dv2, n, np.median(b), np.mean(b)],
             ["Difference", n, np.median(b - a), np.mean(b - a)]],
        ),
        table(
            "Wilcoxon Signed-Rank Test (paired)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["W", f"{stat:.4f}"],
                ["z (approx.)", f"{z_approx:.3f}"],
                ["p-value", format_p_value(p)],
                ["Effect size r", f"{r_ws:.3f}"],
            ],
            footnote="Effect size r = |z| / √n (approximation).",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Medians differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between medians (α = {alpha})."))

    fig = go.Figure()
    n_traces = min(n, 120)
    for i in range(n_traces):
        fig.add_trace(go.Scatter(
            x=[dv1, dv2], y=[a[i], b[i]], mode="lines+markers",
            showlegend=False, line=dict(color="rgba(150,150,150,0.3)", width=1),
            marker=dict(size=3),
        ))
    fig.add_trace(go.Scatter(
        x=[dv1, dv2], y=[np.median(a), np.median(b)], mode="lines+markers",
        name="Median change", line=dict(color="#E45756", width=3),
        marker=dict(color="#E45756", size=10),
    ))
    title = f"Individual changes ({n} subjects)" + (f" — first {n_traces} shown" if n > n_traces else "")
    fig.update_layout(template="plotly_dark", height=440, title=title)
    blocks.append(figure("Profile plot", fig))

    syntax = (f"NPAR TESTS /WILCOXON={dv1} WITH {dv2} (PAIRED) /MISSING ANALYSIS.")
    return result("wilcoxon_paired", "Wilcoxon Signed-Rank Test (paired)", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def sign_test_paired(df, dataset_id, dv1, dv2, alpha: float = 0.05, **_):
    for col in (dv1, dv2):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv1, dv2]].dropna()
    a = sub[dv1].to_numpy(dtype=float)
    b = sub[dv2].to_numpy(dtype=float)
    diffs = b - a
    signs = np.sign(diffs)
    n_pos = int(np.sum(signs > 0))
    n_neg = int(np.sum(signs < 0))
    n_total = n_pos + n_neg
    if n_total > 0:
        p_sig = 2 * sps.binomtest(max(n_pos, n_neg), n_total, 0.5).pvalue
    else:
        p_sig = 1.0

    blocks = [
        table(
            "Sign Test (paired)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Median difference", f"{np.median(diffs):.3f}"],
                ["n (non-zero differences)", f"{n_total}"],
                [f"Increases ({dv2} > {dv1})", f"{n_pos}"],
                [f"Decreases ({dv2} < {dv1})", f"{n_neg}"],
                ["p-value (exact binomial)", format_p_value(p_sig)],
            ],
            footnote="Two-sided exact binomial test on paired difference signs (ties are dropped).",
        ),
    ]
    if p_sig < alpha:
        blocks.append(success(f"Paired values differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant paired difference (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=diffs, name="Differences", boxmean="sd",
                         marker_color="#4C78A8"))
    fig.add_hline(y=0, line_dash="dash", line_color="#E45756",
                  annotation_text="No difference")
    fig.update_layout(template="plotly_dark", height=380,
                      title=f"Paired differences ({dv2} − {dv1})")
    blocks.append(figure("Boxplot", fig))

    syntax = f"NPAR TESTS /SIGN={dv1} WITH {dv2} (PAIRED) /MISSING ANALYSIS."
    return result("sign_test_paired", "Sign Test (Paired)", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def friedman(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 3:
        raise ValueError("Friedman test needs at least 3 repeated-measure columns.")
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].dropna()
    n = len(sub)
    if n < 3:
        raise ValueError("Need at least 3 complete subjects.")
    measurements = [sub[c].to_numpy(dtype=float) for c in variables]
    stat, p = sps.friedmanchisquare(*measurements)
    k = len(measurements)
    kendall_w = stat / (n * (k - 1)) if n > 0 and k > 1 else 0.0
    medians = [np.median(m) for m in measurements]

    blocks = [
        table(
            "Condition Statistics",
            [{"name": "Condition", "type": "str"}, {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "IQR", "type": "str"}],
            [[c, medians[i], np.mean(m),
              f"{np.percentile(m, 25):.2f}–{np.percentile(m, 75):.2f}"]
             for i, (c, m) in enumerate(zip(variables, measurements))],
        ),
        table(
            "Friedman Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ² (Friedman)", f"{stat:.4f}"],
                ["df", f"{k - 1}"],
                ["p-value", format_p_value(p)],
                ["Kendall's W (concordance)", f"{kendall_w:.4f}"],
            ],
            footnote=f"n = {n} subjects across {k} conditions.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Conditions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among conditions (α = {alpha})."))
    blocks.append(info(
        "Follow up with 'Post-hoc Tests (Repeated Measures)' in the Analyze "
        "menu to locate which conditions differ."
    ))

    fig = go.Figure()
    n_traces = min(n, 120)
    for i in range(n_traces):
        fig.add_trace(go.Scatter(
            x=variables, y=[measurements[j][i] for j in range(k)],
            mode="lines+markers", showlegend=False,
            line=dict(color="rgba(150,150,150,0.3)", width=1),
            marker=dict(size=3),
        ))
    fig.add_trace(go.Scatter(
        x=variables, y=medians, mode="lines+markers", name="Median trend",
        line=dict(color="#E45756", width=3),
        marker=dict(color="#E45756", size=10),
    ))
    title = f"Subject trajectories (n={n})" + (f" — first {n_traces} shown" if n > n_traces else "")
    fig.update_layout(template="plotly_dark", height=440, title=title)
    blocks.append(figure("Profile plot", fig))

    syntax = ("FRIEDMAN=" + " ".join(variables) + " /MISSING ANALYSIS.")
    return result("friedman", "Friedman Test", blocks,
                  dataset_id=dataset_id, syntax=syntax)

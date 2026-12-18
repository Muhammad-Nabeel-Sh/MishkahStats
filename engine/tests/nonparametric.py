"""Ported nonparametric tests (Phase 3 batch 1).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

import cancellation
from results import figure, format_p_value, info, result, step, success, table, warning, num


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


_RB_NOTE = ("Rank-biserial r = P(group 1 > group 2) − P(group 1 < group 2): positive when group 1 "
            "tends to be higher (0 = no effect, ±1 = complete separation; same as Cliff's δ).")


def _rank_method(method, n, ties):
    """scipy method name and whether it is exact, following R's rule for "auto"."""
    if method == "asymptotic" or ties:
        return "asymptotic", False
    if method == "exact" or n < 50:
        return "exact", True
    return "asymptotic", False


def mann_whitney(df, dataset_id, dv, group, group1=None, group2=None,
                 alpha: float = 0.05, tails: str = "two", method: str = "auto", **_):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    g1_name, g2_name, a, b, levels = _resolve_groups(sub, dv, group, group1, group2)
    alternative = "greater" if tails == "greater" else "less" if tails == "less" else "two-sided"
    pooled = np.concatenate([a, b])
    sm, is_exact = _rank_method(method, len(pooled), len(np.unique(pooled)) < len(pooled))
    u_stat, p = sps.mannwhitneyu(a, b, alternative=alternative, method=sm)
    n1, n2 = len(a), len(b)
    # Rank-biserial r = P(X1 > X2) - P(X1 < X2): positive when group 1 tends to be higher
    # (Kerby 2014; R effectsize::rank_biserial; equal to Cliff's delta). U is group 1's U.
    rb = (2 * u_stat) / (n1 * n2) - 1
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
                ["U", num(u_stat, ".4f")],
                ["p-value", format_p_value(p)],
                ["Method", "exact" if is_exact else "normal approximation (continuity-corrected)"],
                ["Rank-biserial r", num(rb, ".3f")],
            ],
            footnote=_RB_NOTE,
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

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two distributions are identical} \quad \text{vs} \quad H_1: \text{they differ}"),
        step(2, "Rank the pooled observations and average within each group",
             subresult=f"{g1_name}: mean rank {sps.rankdata(np.concatenate([a, b]))[:n1].mean():.2f}; "
                       f"{g2_name}: mean rank {sps.rankdata(np.concatenate([a, b]))[n1:].mean():.2f}"),
        step(3, "Mann-Whitney U statistic",
             rf"U = {u_stat:.4f} \quad (n_1 = {n1}, \; n_2 = {n2})"),
        step(4, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(6, "Effect size (rank-biserial correlation)",
                      rf"r_{{rb}} = \frac{{2U}}{{n_1 n_2}} - 1 = {rb:.4f}"))
    return result("mann_whitney", "Mann-Whitney U Test", blocks,
                  dataset_id=dataset_id, steps=steps)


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
                ["H", num(h_stat, ".4f")],
                ["df", f"{len(groups) - 1}"],
                ["p-value", format_p_value(p)],
                ["Epsilon-squared (ε²)", num(eta2, ".3f")],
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
            pairs.append([f"{levels[i]} vs {levels[j]}", u, p2])
    n_pairs = len(pairs)
    for row in pairs:
        row[2] = format_p_value(min(1.0, row[2] * n_pairs))
    if pairs:
        blocks.append(table(
            "Post-hoc pairwise comparisons (Bonferroni)",
            [{"name": "Comparison", "type": "str"}, {"name": "U", "type": "str"},
             {"name": "p adj.", "type": "str"}],
            [[r[0], num(r[1], ".2f"), r[2]] for r in pairs],
            footnote="Pairwise Mann-Whitney U with Bonferroni-adjusted p-values.",
        ))

    fig = go.Figure()
    for l, g in zip(levels, groups):
        if len(g):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean=False))
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title=f"Boxplots by {group}")
    blocks.append(figure("Boxplots", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the group distributions are identical} \quad \text{vs} \quad H_1: \text{at least one differs}"),
        step(2, "Rank the pooled values and average within group",
             subresult="; ".join(f"{r[0]}: mean rank {r[3]:.2f}" for r in rows)),
        step(3, "Kruskal-Wallis statistic",
             rf"H = \frac{{12}}{{N(N+1)}} \sum n_i \bar{{R}}_i^2 - 3(N+1) = {h_stat:.4f}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {len(groups) - 1}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{len(groups) - 1}}} > {h_stat:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (epsilon squared)",
                      rf"\varepsilon^2 = \frac{{H - k + 1}}{{N - k}} = {eta2:.4f}"))
    return result("kruskal_wallis", "Kruskal-Wallis Test", blocks,
                  dataset_id=dataset_id, steps=steps)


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
                ["Median", num(med, ".4f")],
                ["Test value (μ₀)", f"{mu:g}"],
            ],
        ),
        table(
            "Wilcoxon Signed-Rank Test (one-sample)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["W", num(w_stat, ".4f")],
                ["p-value", format_p_value(p)],
                ["Effect size r", num(r_eff, ".3f")],
            ],
            footnote="Effect size r = |z| / √n (approximation).",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"The location (pseudo-median) differs significantly from {mu:g} (p < {alpha}); it is the median only if the distribution is symmetric."))
    else:
        blocks.append(info(f"No significant difference from {mu:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=x, nbinsx=20, marker_color="#4C78A8", opacity=0.8))
    fig.add_vline(x=mu, line_dash="dash", line_color="#E45756",
                  annotation_text=f"μ₀ = {mu:g}")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title=dv,
                      title=f"Distribution of {dv}")
    blocks.append(figure("Histogram", fig))

    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{median}} = {mu:g} \quad \text{{vs}} \quad H_1: \text{{median}} \neq {mu:g}"),
        step(2, "Compute the differences and rank their absolute values",
             subresult=f"n = {n}; median = {med:.4f}; test value = {mu:g}"),
        step(3, "Wilcoxon signed-rank statistic",
             rf"W = {w_stat:.4f}"),
        step(4, "Normal approximation of the statistic",
             rf"z = \frac{{W - n(n+1)/4}}{{\sqrt{{n(n+1)(2n+1)/24}}}} = {z_approx:.4f}"),
        step(5, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (r)",
                      rf"r = \frac{{|z|}}{{\sqrt{{n}}}} = {r_eff:.4f}"))
    return result("one_sample_wilcoxon", "One-sample Wilcoxon Signed-Rank Test",
                  blocks, dataset_id=dataset_id, steps=steps)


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
        p_sig = sps.binomtest(max(n_pos, n_neg), n_total, 0.5).pvalue
    else:
        p_sig = 1.0

    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Sample median", num(np.median(x), ".3f")],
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

    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{median}} = {theta:g} \quad \text{{vs}} \quad H_1: \text{{median}} \neq {theta:g}"),
        step(2, "Count the signs of the differences",
             subresult=f"n_+ = {n_pos}; n_- = {n_neg}; non-zero n = {n_total}"),
        step(3, "Test statistic (larger sign count)",
             rf"k = \max(n_+, n_-) = {max(n_pos, n_neg)}"),
        step(4, "Find the exact p-value",
             rf"p = 2 \times P(Bin({n_total}, 0.5) \geq k) = {p_sig:.6f}"),
    ]
    if p_sig < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p_sig:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p_sig:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("sign_test_one_sample", "Sign Test (One-sample)", blocks,
                  dataset_id=dataset_id, steps=steps)


def wilcoxon_paired(df, dataset_id, dv1, dv2, alpha: float = 0.05,
                    tails: str = "two", method: str = "auto", **_):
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
    d = a - b
    nz = np.abs(d[d != 0])
    sm, is_exact = _rank_method(method, len(nz), len(np.unique(nz)) < len(nz) or (d == 0).any())
    stat, p = sps.wilcoxon(a, b, alternative=alternative, method=sm)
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
                ["W", num(stat, ".4f")],
                ["z (approx.)", num(z_approx, ".3f")],
                ["p-value", format_p_value(p)],
                ["Method", "exact" if is_exact else "normal approximation"],
                ["Effect size r", num(r_ws, ".3f")],
            ],
            footnote="Effect size r = |z| / √n (approximation).",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"The paired differences are not centred on zero (pseudo-median ≠ 0, p < {alpha})."))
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

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the median pair difference is } 0 \quad \text{vs} \quad H_1: \text{it is not } 0"),
        step(2, "Compute the paired differences and rank their absolute values",
             subresult=f"n = {n}; median difference = {np.median(b - a):.4f}; "
                       f"mean difference = {np.mean(b - a):.4f}"),
        step(3, "Wilcoxon signed-rank statistic",
             rf"W = {stat:.4f}"),
        step(4, "Normal approximation of the statistic",
             rf"z = \frac{{W - n(n+1)/4}}{{\sqrt{{n(n+1)(2n+1)/24}}}} = {z_approx:.4f}"),
        step(5, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (r)",
                      rf"r = \frac{{|z|}}{{\sqrt{{n}}}} = {r_ws:.4f}"))
    return result("wilcoxon_paired", "Wilcoxon Signed-Rank Test (paired)", blocks,
                  dataset_id=dataset_id, steps=steps)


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
        p_sig = sps.binomtest(max(n_pos, n_neg), n_total, 0.5).pvalue
    else:
        p_sig = 1.0

    blocks = [
        table(
            "Sign Test (paired)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Median difference", num(np.median(diffs), ".3f")],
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

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the median pair difference is } 0 \quad \text{vs} \quad H_1: \text{it is not } 0"),
        step(2, "Compute the paired differences and count their signs",
             subresult=f"n_+ = {n_pos}; n_- = {n_neg}; non-zero n = {n_total}; "
                       f"median difference = {np.median(diffs):.4f}"),
        step(3, "Test statistic (larger sign count)",
             rf"k = \max(n_+, n_-) = {max(n_pos, n_neg)}"),
        step(4, "Find the exact p-value",
             rf"p = 2 \times P(Bin({n_total}, 0.5) \geq k) = {p_sig:.6f}"),
    ]
    if p_sig < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p_sig:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p_sig:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("sign_test_paired", "Sign Test (Paired)", blocks,
                  dataset_id=dataset_id, steps=steps)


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
                ["χ² (Friedman)", num(stat, ".4f")],
                ["df", f"{k - 1}"],
                ["p-value", format_p_value(p)],
                ["Kendall's W (concordance)", num(kendall_w, ".4f")],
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

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the condition distributions are identical} \quad \text{vs} \quad H_1: \text{at least one differs}"),
        step(2, "Rank each subject's measurements across conditions",
             subresult=f"{n} subjects × {k} conditions"),
        step(3, "Friedman statistic",
             rf"\chi_F^2 = \frac{{12}}{{nk(k+1)}} \sum R_j^2 - 3n(k+1) = {stat:.4f}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {k - 1}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{k - 1}}} > {stat:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (Kendall's W)",
                      rf"W = \frac{{\chi_F^2}}{{n(k-1)}} = {kendall_w:.4f}"))
    return result("friedman", "Friedman Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def moods_median(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    groups = [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels]
    groups = [g for g in groups if len(g) > 0]
    if len(groups) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 groups with data.")

    all_vals = np.concatenate(groups)
    grand_median = np.median(all_vals)
    above = np.array([np.sum(g > grand_median) for g in groups])
    below = np.array([np.sum(g <= grand_median) for g in groups])
    ct = np.column_stack([above, below])
    chi2, p, dof, expected = sps.chi2_contingency(ct)
    phi = np.sqrt(chi2 / len(all_vals))

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Above GM", "type": "int"}, {"name": "Below/Equal GM", "type": "int"}],
            [[str(l), len(g), np.median(g), int(above[i]), int(below[i])]
             for i, (l, g) in enumerate(zip(levels, groups))],
            footnote=f"Grand median = {grand_median:.3f}.",
        ),
        table(
            "Mood's Median Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", num(chi2, ".4f")],
                ["df", f"{dof}"],
                ["p-value", format_p_value(p)],
                ["φ (effect size)", num(phi, ".4f")],
            ],
            footnote="Chi-square test on the above/below-grand-median contingency table.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Group medians differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among group medians (α = {alpha})."))

    fig = go.Figure()
    for l, g in zip(levels, groups):
        fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
    fig.add_hline(y=grand_median, line_dash="dash", line_color="#E45756",
                  annotation_text=f"Grand median = {grand_median:.2f}")
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title="Boxplots with grand median")
    blocks.append(figure("Boxplots", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the group medians are equal} \quad \text{vs} \quad H_1: \text{at least one median differs}"),
        step(2, "Grand median", rf"\tilde{{x}} = {grand_median:.4f}"),
        step(3, "Above/below grand-median counts", table={
            "columns": ["Group", "Above", "Below/Equal"],
            "data": [[str(l), int(above[i]), int(below[i])] for i, l in enumerate(levels)],
        }),
        step(4, "Chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O - E)^2}}{{E}} = {chi2:.4f}"),
        step(5, "Degrees of freedom", rf"df = (k-1)(2-1) = {dof}"),
        step(6, "Find the p-value",
             rf"p = P(\chi^2_{{{dof}}} > {chi2:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Effect size (phi)",
                      rf"\phi = \sqrt{{\frac{{\chi^2}}{{N}}}} = {phi:.4f}"))
    return result("moods_median", "Mood's Median Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def permutation_manova(df, dataset_id, variables, group, alpha: float = 0.05,
                       n_perms: int = 999, seed: int = 42, **_):
    if not variables or len(variables) < 2:
        raise ValueError("Permutation MANOVA needs at least 2 dependent variables.")
    for col in variables + [group]:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables + [group]].dropna()
    levels = sub[group].unique().tolist()
    if len(levels) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 levels.")
    levels = [l for l in levels if (sub[group] == l).sum() > 1]
    groups = [sub[sub[group] == l][variables].to_numpy(dtype=float) for l in levels]
    if len(groups) < 2:
        raise ValueError("Each group needs at least 2 complete observations.")
    ns = [len(g) for g in groups]
    k = len(groups)
    n_total = sum(ns)

    y_all = np.vstack(groups)
    grand = np.mean(y_all, axis=0)
    ss_t = np.sum((y_all - grand) ** 2)
    ss_b = sum(ns[i] * np.sum((np.mean(g, axis=0) - grand) ** 2)
               for i, g in enumerate(groups))
    ss_w = ss_t - ss_b
    pseudo_f = (ss_b / (k - 1)) / (ss_w / (n_total - k))
    r2 = ss_b / ss_t if ss_t > 0 else 0.0

    rng = np.random.default_rng(seed)
    combined = y_all.copy()
    perm_fs = np.zeros(n_perms)
    idx = np.concatenate([np.full(ns[i], i) for i in range(k)])
    for perm in range(n_perms):
        shuffled_idx = rng.permutation(idx)
        perm_ss_b = 0.0
        perm_grand = np.mean(combined, axis=0)
        for gi in range(k):
            g_perm = combined[shuffled_idx == gi]
            perm_ss_b += ns[gi] * np.sum((np.mean(g_perm, axis=0) - perm_grand) ** 2)
        perm_ss_w = np.sum((combined - perm_grand) ** 2) - perm_ss_b
        perm_fs[perm] = (perm_ss_b / (k - 1)) / (perm_ss_w / (n_total - k))

    p_perm = (np.sum(perm_fs >= pseudo_f) + 1) / (n_perms + 1)

    blocks = [
        table(
            "Permutation MANOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Pseudo-F", num(pseudo_f, ".4f")],
                ["R²", num(r2, ".4f")],
                ["Permutations", f"{n_perms}"],
                ["p-value (permutation)", format_p_value(p_perm)],
                ["Groups", f"{k}"],
                ["Dependent variables", f"{len(variables)}"],
            ],
            footnote=(f"Pseudo-F on Euclidean distances between the raw variables (as PERMANOVA); "
                      f"{n_perms} random shuffles of the group labels (seed {seed}), "
                      f"p = (b + 1)/({n_perms} + 1) with b the shuffles whose F is at least the observed."),
        ),
    ]
    if p_perm < alpha:
        blocks.append(success(f"Group centroids differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among group centroids (α = {alpha})."))

    colors = ["#4C78A8", "#E45756", "#54A24B", "#F58518", "#B279A2", "#72B7B2"]
    fig = go.Figure()
    for i, (g, l) in enumerate(zip(groups, levels)):
        c = colors[i % len(colors)]
        fig.add_trace(go.Scatter(x=g[:, 0], y=g[:, 1], mode="markers",
                                 name=str(l), marker=dict(color=c, size=6, opacity=0.5)))
        mean_pos = np.mean(g[:, :2], axis=0)
        cov_pos = np.cov(g[:, :2], rowvar=False)
        theta = np.linspace(0, 2 * np.pi, 100)
        try:
            eigvals, eigvecs = np.linalg.eigh(cov_pos)
            order = eigvals.argsort()[::-1]
            eigvals, eigvecs = eigvals[order], eigvecs[:, order]
            ellipse = (np.column_stack([np.cos(theta), np.sin(theta)])
                       @ np.diag(np.sqrt(eigvals) * 2) @ eigvecs.T + mean_pos)
            fig.add_trace(go.Scatter(x=ellipse[:, 0], y=ellipse[:, 1],
                                     mode="lines", showlegend=False,
                                     line=dict(color=c, width=2, dash="dash")))
        except np.linalg.LinAlgError:
            pass
    fig.update_layout(template="plotly_dark", height=440,
                      xaxis_title=variables[0], yaxis_title=variables[1],
                      title="Groups with 2-SD ellipses")
    blocks.append(figure("Group scatter", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{group centroids coincide} \quad \text{vs} \quad "
             r"H_1: \text{at least one centroid differs}"),
        step(2, "Partition the sums of squares",
             rf"SS_T = {ss_t:.4f}, \quad SS_B = {ss_b:.4f}, \quad SS_W = {ss_w:.4f}"),
        step(3, "Compute the pseudo-F statistic",
             rf"F^* = \frac{{SS_B/(k-1)}}{{SS_W/(N-k)}} = "
             rf"\frac{{{ss_b:.4f}/{k-1}}}{{{ss_w:.4f}/{n_total-k}}} = {pseudo_f:.4f}"),
        step(4, "Effect size (R squared)",
             rf"R^2 = \frac{{SS_B}}{{SS_T}} = {r2:.4f}"),
        step(5, "Permutation p-value",
             rf"p = \frac{{\#\{{F^*_{{perm}} \geq F^*\}}+1}}{{n_{{perm}}+1}} = "
             rf"\frac{{{int(np.sum(perm_fs >= pseudo_f))}+1}}{{{n_perms}+1}} = {p_perm:.6f}"),
    ]
    if p_perm < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_perm:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_perm:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("permutation_manova", "Permutation MANOVA", blocks,
                  dataset_id=dataset_id, steps=steps)


def brunner_munzel(df, dataset_id, dv, group, group1=None, group2=None,
                   alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    g1_val = group1 if group1 in levels else (levels[0] if levels else None)
    g2_val = group2 if (group2 in levels and group2 != g1_val) else next(
        (l for l in levels if l != g1_val), None)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    x = sub[sub[group] == g1_val][dv].to_numpy(dtype=float)
    y = sub[sub[group] == g2_val][dv].to_numpy(dtype=float)
    g1_name, g2_name = str(g1_val), str(g2_val)
    n1, n2 = len(x), len(y)
    if n1 < 2 or n2 < 2:
        raise ValueError("Each group needs at least 2 observations.")

    combined = np.concatenate([x, y])
    R = sps.rankdata(combined)
    R1, R2 = R[:n1], R[n1:]
    R1_bar, R2_bar = np.mean(R1), np.mean(R2)
    p_hat = (R2_bar - (n2 + 1) / 2) / n1

    S_sq = np.var(R, ddof=1)
    S1_sq = np.var(R1, ddof=1)
    S2_sq = np.var(R2, ddof=1)
    sigma_sq = (n1 * n2) * (S_sq / (n1 + n2)
                            - (S1_sq / n1 * (n1 - 1) + S2_sq / n2 * (n2 - 1))
                            / ((n1 + n2) * (n1 + n2 - 1)))
    sigma_sq = max(sigma_sq, 1e-10)
    W = (p_hat - 0.5) / np.sqrt(sigma_sq) * np.sqrt(n1 * n2)
    numer = (S1_sq / n1 + S2_sq / n2) ** 2
    den = (S1_sq / n1) ** 2 / (n1 - 1) + (S2_sq / n2) ** 2 / (n2 - 1)
    df_bm = numer / den if den > 0 else 1.0
    p_bm = 2 * (1 - sps.t.cdf(abs(W), df_bm))

    mw_stat, mw_p = sps.mannwhitneyu(x, y, alternative="two-sided")

    blocks = [
        table(
            "Brunner-Munzel Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["W", num(W, ".4f")],
                ["df", num(df_bm, ".2f")],
                ["p-value", format_p_value(p_bm)],
                ["Relative effect p̂", num(p_hat, ".4f")],
                [f"P({g2_name} > {g1_name})", num(p_hat, ".4f")],
                ["Mann-Whitney U (reference)", num(mw_stat, ".1f")],
                ["Mann-Whitney p", format_p_value(mw_p)],
            ],
            footnote="Brunner-Munzel does not require equal variances or equal shapes (unlike Mann-Whitney).",
        ),
    ]
    if p_bm < alpha:
        blocks.append(success(f"Distributions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between distributions (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Violin(y=x, name=g1_name, box_visible=True,
                            meanline_visible=True, line_color="#4C78A8"))
    fig.add_trace(go.Violin(y=y, name=g2_name, box_visible=True,
                            meanline_visible=True, line_color="#F58518"))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title="Group distributions (Brunner-Munzel)")
    blocks.append(figure("Violin plots", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two distributions are identical} \quad \text{vs} \quad H_1: \text{they differ}"),
        step(2, "Estimate the relative effect",
             rf"\hat{{p}} = \frac{{\bar{{R}}_2 - (n_2+1)/2}}{{n_1}} = {p_hat:.4f}"),
        step(3, "Estimate the variance of the relative effect",
             rf"\hat{{\sigma}}^2 = {sigma_sq:.6f}"),
        step(4, "Compute the Brunner-Munzel statistic",
             rf"W = \frac{{\hat{{p}} - 0.5}}{{\sqrt{{\hat{{\sigma}}^2}}}} \sqrt{{n_1 n_2}} = {W:.4f}"),
        step(5, "Satterthwaite degrees of freedom",
             rf"df = \frac{{(S_1^2/n_1 + S_2^2/n_2)^2}}{{(S_1^2/n_1)^2/(n_1-1) + (S_2^2/n_2)^2/(n_2-1)}} = {df_bm:.4f}"),
        step(6, "Find the p-value",
             rf"p = 2\,(1 - P(T_{{{df_bm:.4f}}} \leq |{W:.4f}|)) = {p_bm:.6f}"),
    ]
    if p_bm < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_bm:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_bm:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("brunner_munzel", "Brunner-Munzel Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def two_sample_ks(df, dataset_id, dv, group, group1=None, group2=None,
                  alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    g1_val = group1 if group1 in levels else (levels[0] if levels else None)
    g2_val = group2 if (group2 in levels and group2 != g1_val) else next(
        (l for l in levels if l != g1_val), None)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    s1 = sub[sub[group] == g1_val][dv].to_numpy(dtype=float)
    s2 = sub[sub[group] == g2_val][dv].to_numpy(dtype=float)
    g1_name, g2_name = str(g1_val), str(g2_val)
    if len(s1) < 3 or len(s2) < 3:
        raise ValueError("Each group needs at least 3 observations.")

    d_ks, p_ks = sps.ks_2samp(s1, s2)

    blocks = [
        table(
            "Two-Sample Kolmogorov-Smirnov Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["D", num(d_ks, ".4f")],
                ["p-value", format_p_value(p_ks)],
                [f"n ({g1_name})", f"{len(s1)}"],
                [f"n ({g2_name})", f"{len(s2)}"],
            ],
            footnote="H₀: both samples come from the same continuous distribution.",
        ),
    ]
    if p_ks < alpha:
        blocks.append(success(f"Distributions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant distributional difference (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=s1, name=g1_name, opacity=0.6,
                               histnorm="probability density", marker_color="#4C78A8"))
    fig.add_trace(go.Histogram(x=s2, name=g2_name, opacity=0.6,
                               histnorm="probability density", marker_color="#F58518"))
    x_grid = np.linspace(min(s1.min(), s2.min()), max(s1.max(), s2.max()), 200)
    s1s, s2s = np.sort(s1), np.sort(s2)
    fig.add_trace(go.Scatter(x=x_grid, y=np.searchsorted(s1s, x_grid, side="right") / len(s1),
                             mode="lines", name=f"{g1_name} ECDF",
                             line=dict(color="#4C78A8", dash="dot")))
    fig.add_trace(go.Scatter(x=x_grid, y=np.searchsorted(s2s, x_grid, side="right") / len(s2),
                             mode="lines", name=f"{g2_name} ECDF",
                             line=dict(color="#F58518", dash="dot")))
    fig.update_layout(template="plotly_dark", height=440, xaxis_title=dv,
                      title="Histograms with empirical CDF overlay")
    blocks.append(figure("Distribution comparison", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: F_1(x) = F_2(x) \ \text{for all } x \quad \text{vs} \quad H_1: F_1 \neq F_2"),
        step(2, "Compute the empirical CDFs",
             subresult=f"n ({g1_name}) = {len(s1)}; n ({g2_name}) = {len(s2)}"),
        step(3, "Kolmogorov-Smirnov statistic",
             rf"D = \sup_x |F_1(x) - F_2(x)| = {d_ks:.4f}"),
        step(4, "Find the p-value",
             rf"p = {p_ks:.6f}"),
    ]
    if p_ks < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p_ks:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p_ks:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("two_sample_ks", "Two-Sample Kolmogorov-Smirnov Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def jonckheere_terpstra(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    # Groups in their natural (sorted) order, the order the trend is tested in.
    levels = sorted(sub[group].unique().tolist(), key=lambda v: (str(type(v)), v))
    if len(levels) < 3:
        raise ValueError("Jonckheere-Terpstra needs at least 3 ordered groups.")
    groups = [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels]
    groups = [g for g in groups if len(g) > 0]
    if len(groups) < 3:
        raise ValueError("Need at least 3 groups with data.")
    ns = [len(g) for g in groups]
    k = len(groups)
    n_total = sum(ns)

    J = 0.0
    for i in range(k):
        for j in range(i + 1, k):
            # scipy's U counts pairs with groups[i] > groups[j]; J counts the opposite
            # (later group larger), with ties as one half.
            u_stat, _ = sps.mannwhitneyu(groups[i], groups[j])
            J += len(groups[i]) * len(groups[j]) - u_stat

    e_j = (n_total**2 - sum(n_i**2 for n_i in ns)) / 4
    var_j = (n_total**2 * (2 * n_total + 3)
             - sum(n_i**2 * (2 * n_i + 3) for n_i in ns)) / 72
    z_jt = (J - e_j) / np.sqrt(var_j) if var_j > 0 else 0.0
    p_jt = 2 * (1 - sps.norm.cdf(abs(z_jt)))

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"}],
            [[str(l), ns[i], np.median(g)] for i, (l, g) in enumerate(zip(levels, groups))],
        ),
        table(
            "Jonckheere-Terpstra Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["J", num(J, ".1f")],
                ["E[J]", num(e_j, ".1f")],
                ["Var[J]", num(var_j, ".1f")],
                ["z-score", num(z_jt, ".4f")],
                ["p-value", format_p_value(p_jt)],
            ],
            footnote="Ordered-alternative test: medians increase across groups in the level order shown.",
        ),
    ]
    if p_jt < alpha:
        blocks.append(success(f"Significant ordered trend across groups (p < {alpha})."))
    else:
        blocks.append(info(f"No significant ordered trend across groups (α = {alpha})."))

    fig = go.Figure()
    for i, (l, g) in enumerate(zip(levels, groups)):
        fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title="Boxplots by group (ordered)")
    blocks.append(figure("Boxplots", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no ordered trend across groups} \quad \text{vs} \quad H_1: \text{increasing trend}"),
        step(2, "Sum the pairwise Mann-Whitney U statistics",
             rf"J = \sum_{{i<j}} U_{{ij}} = {J:.1f}"),
        step(3, "Expected value and variance under H_0",
             rf"E[J] = {e_j:.1f}, \quad \mathrm{{Var}}[J] = {var_j:.1f}"),
        step(4, "z-statistic",
             rf"z = \frac{{J - E[J]}}{{\sqrt{{\mathrm{{Var}}[J]}}}} = {z_jt:.4f}"),
        step(5, "Find the p-value",
             rf"p = 2\,(1 - \Phi(|{z_jt:.4f}|)) = {p_jt:.6f}"),
    ]
    if p_jt < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_jt:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_jt:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("jonckheere_terpstra", "Jonckheere-Terpstra Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def page_test(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 3:
        raise ValueError("Page Test needs at least 3 repeated-measure columns.")
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].dropna()
    n = len(sub)
    k = len(variables)
    if n < 3:
        raise ValueError("Need at least 3 complete subjects.")
    from scipy.stats import page_trend_test

    data = sub.to_numpy(dtype=float)
    res = page_trend_test(data)
    l_stat = res.statistic
    p_page = res.pvalue
    z_page = (12 * l_stat - 3 * n * k * (k + 1)**2) / np.sqrt(
        n * k * (k + 1) * (k**2 - 1))
    means = data.mean(axis=0)

    blocks = [
        table(
            "Condition Statistics",
            [{"name": "Condition", "type": "str"}, {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "Median", "type": "float", "format": ".3f"}],
            [[c, means[i], np.median(data[:, i])] for i, c in enumerate(variables)],
        ),
        table(
            "Page's L Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["L", num(l_stat, ".1f")],
                ["Z", num(z_page, ".4f")],
                ["p-value", format_p_value(p_page)],
                ["Subjects", f"{n}"],
                ["Conditions", f"{k}"],
            ],
            footnote="Ordered-alternative test for repeated measures: medians increase across conditions.",
        ),
    ]
    if p_page < alpha:
        blocks.append(success(f"Significant monotonic trend across conditions (p < {alpha})."))
    else:
        blocks.append(info(f"No significant monotonic trend across conditions (α = {alpha})."))

    fig = go.Figure()
    n_traces = min(n, 120)
    for i in range(n_traces):
        fig.add_trace(go.Scatter(
            x=variables, y=data[i], mode="lines+markers", showlegend=False,
            line=dict(color="rgba(150,150,150,0.3)", width=1),
            marker=dict(size=3),
        ))
    fig.add_trace(go.Scatter(x=variables, y=means, mode="lines+markers",
                             name="Mean trend", line=dict(color="#E45756", width=3),
                             marker=dict(color="#E45756", size=10)))
    fig.update_layout(template="plotly_dark", height=440,
                      title=f"Subject trajectories (n={n})")
    blocks.append(figure("Profile plot", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no ordered trend across conditions} \quad \text{vs} \quad H_1: \text{increasing trend}"),
        step(2, "Rank within each subject and sum the weighted ranks",
             rf"L = \sum_j j \cdot R_j = {l_stat:.1f}"),
        step(3, "z-statistic",
             rf"z = \frac{{12L - 3nk(k+1)^2}}{{\sqrt{{nk(k+1)(k^2-1)}}}} = {z_page:.4f}"),
        step(4, "Find the p-value",
             rf"p = 1 - \Phi({z_page:.4f}) = {p_page:.6f}"),
    ]
    if p_page < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p_page:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p_page:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("page_test", "Page Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def _count_inversions(a: np.ndarray) -> int:
    """Count pairs i < j with a[i] > a[j] via merge sort — O(n log n)."""
    n = len(a)
    tmp = np.empty_like(a)
    arr = a.copy()
    width = 1
    inv = 0
    while width < n:
        for start in range(0, n, 2 * width):
            mid = min(start + width, n)
            end = min(start + 2 * width, n)
            i, j, k = start, mid, start
            while i < mid and j < end:
                if arr[i] <= arr[j]:
                    tmp[k] = arr[i]
                    i += 1
                else:
                    tmp[k] = arr[j]
                    inv += mid - i
                    j += 1
                k += 1
            while i < mid:
                tmp[k] = arr[i]
                i += 1
                k += 1
            while j < end:
                tmp[k] = arr[j]
                j += 1
                k += 1
        arr, tmp = tmp, arr
        width *= 2
    return inv


def _kendall_s(x: np.ndarray) -> tuple[int, float]:
    """Kendall's S statistic and its tie-corrected variance — O(n log n)."""
    n = len(x)
    downs = _count_inversions(x)
    total = n * (n - 1) // 2
    vals, cnts = np.unique(x, return_counts=True)
    ties = int(np.sum(cnts * (cnts - 1) // 2))
    ups = total - downs - ties
    S = ups - downs
    tie_terms = np.sum(cnts * (cnts - 1) * (2 * cnts + 5))
    var_s = (n * (n - 1) * (2 * n + 5) - float(tie_terms)) / 18.0
    return S, var_s


def mann_kendall(df, dataset_id, dv, alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 8:
        raise ValueError("Need at least 8 time points.")
    t = np.arange(n)

    S, var_s = _kendall_s(x)
    z_mk = (S - np.sign(S)) / np.sqrt(var_s) if var_s > 0 else 0.0
    p_mk = 2 * (1 - sps.norm.cdf(abs(z_mk)))

    # Sen's slope: median of all pairwise slopes. Exact for small n; for large
    # n use a deterministic subsample of 200k pairs (full enumeration is O(n²)).
    total_pairs = n * (n - 1) // 2
    subsampled = False
    if total_pairs <= 200_000:
        i_idx, j_idx = np.triu_indices(n, k=1)
    else:
        subsampled = True
        rng_slope = np.random.default_rng(42)
        pair_ids = rng_slope.choice(total_pairs, size=200_000, replace=False)
        starts = (np.arange(n) * (2 * n - np.arange(n) - 1)) // 2
        i_idx = np.searchsorted(starts, pair_ids, side="right") - 1
        j_idx = i_idx + 1 + (pair_ids - starts[i_idx])
    slopes = x[j_idx] - x[i_idx]
    sens_slope = float(np.median(slopes))

    blocks = [
        table(
            "Mann-Kendall Trend Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["S", num(S, ".0f")],
                ["Var(S)", num(var_s, ".1f")],
                ["z-score", num(z_mk, ".4f")],
                ["p-value", format_p_value(p_mk)],
                ["Sen's slope", num(sens_slope, ".4f")],
                ["Time points", f"{n}"],
            ],
            footnote=("H₀: no monotonic trend. Rows are treated as consecutive time points."
                      + (f" Sen's slope estimated from a random subsample of 200,000 pairs "
                         f"(out of {total_pairs:,})." if subsampled else "")),
        ),
    ]
    if p_mk < alpha:
        direction = "increasing" if sens_slope > 0 else "decreasing"
        blocks.append(success(
            f"Significant {direction} monotonic trend (p < {alpha}, Sen's slope = {sens_slope:.4f})."))
    else:
        blocks.append(info(f"No significant monotonic trend (α = {alpha})."))

    fig = go.Figure()
    step_size = max(1, n // 5000)
    fig.add_trace(go.Scatter(x=t[::step_size], y=x[::step_size], mode="markers+lines",
                             name="Observed", marker=dict(color="#4C78A8", size=5),
                             line=dict(color="#4C78A8", width=1)))
    trend_line = sens_slope * t + (np.median(x) - sens_slope * np.median(t))
    fig.add_trace(go.Scatter(x=t, y=trend_line, mode="lines",
                             name=f"Sen's slope = {sens_slope:.3f}",
                             line=dict(color="#E45756", width=2, dash="dash")))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title="Time",
                      yaxis_title=dv, title="Time series with Sen's slope trend")
    blocks.append(figure("Time series", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no monotonic trend} \quad \text{vs} \quad H_1: \text{a monotonic trend is present}"),
        step(2, "Compute Kendall's S statistic",
             rf"S = {S:.0f}, \quad \mathrm{{Var}}(S) = {var_s:.1f}"),
        step(3, "Standardized test statistic",
             rf"z = \frac{{S - \mathrm{{sgn}}(S)}}{{\sqrt{{\mathrm{{Var}}(S)}}}} = {z_mk:.4f}"),
        step(4, "Find the p-value",
             rf"p = 2\,(1 - \Phi(|{z_mk:.4f}|)) = {p_mk:.6f}"),
    ]
    if p_mk < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p_mk:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p_mk:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(6, "Effect size (Sen's slope)",
                      rf"\beta = {sens_slope:.4f}"))
    return result("mann_kendall", "Mann-Kendall Trend Test", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# GENERAL PERMUTATION TEST
# =========================

def permutation_test(df, dataset_id, dv, group, group1=None, group2=None,
                     stat: str = "mean_diff", n_perm: int = 5000,
                     alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    g1_val = group1 if group1 in levels else (levels[0] if levels else None)
    g2_val = group2 if (group2 in levels and group2 != g1_val) else next(
        (l for l in levels if l != g1_val), None)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    g1 = sub[sub[group] == g1_val][dv].to_numpy(dtype=float)
    g2 = sub[sub[group] == g2_val][dv].to_numpy(dtype=float)
    if len(g1) < 2 or len(g2) < 2:
        raise ValueError("Each group needs at least 2 observations.")

    g1_name, g2_name = str(g1_val), str(g2_val)
    combined = np.concatenate([g1, g2])
    n1, n2 = len(g1), len(g2)

    stat_fns = {
        "mean_diff": lambda a, b: np.mean(a) - np.mean(b),
        "median_diff": lambda a, b: np.median(a) - np.median(b),
        "cohens_d": lambda a, b: (np.mean(a) - np.mean(b)) / np.sqrt(
            ((len(a) - 1) * np.var(a, ddof=1) + (len(b) - 1) * np.var(b, ddof=1)) /
            (len(a) + len(b) - 2)) if len(a) + len(b) > 2 else 0,
        "t_stat": lambda a, b: float(sps.ttest_ind(a, b).statistic),
    }
    if stat not in stat_fns:
        raise ValueError(f"Unknown statistic: {stat}. Choose from {list(stat_fns.keys())}.")
    obs_stat = stat_fns[stat](g1, g2)

    rng = np.random.RandomState(42)
    perm_stats = np.zeros(n_perm)
    for i in cancellation.checked(range(n_perm)):
        perm = rng.permutation(combined)
        perm_stats[i] = stat_fns[stat](perm[:n1], perm[n1:])

    # Add-one correction (Phipson & Smyth 2010): the observed labelling counts as
    # one permutation, so p is never 0.
    p_two = (np.sum(np.abs(perm_stats) >= np.abs(obs_stat)) + 1) / (n_perm + 1)
    p_greater = (np.sum(perm_stats >= obs_stat) + 1) / (n_perm + 1)
    p_less = (np.sum(perm_stats <= obs_stat) + 1) / (n_perm + 1)

    blocks = [
        table("Group Statistics",
              [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
               {"name": "Mean", "type": "float", "format": ".3f"},
               {"name": "SD", "type": "float", "format": ".3f"}],
              [[g1_name, n1, np.mean(g1), np.std(g1, ddof=1)],
               [g2_name, n2, np.mean(g2), np.std(g2, ddof=1)]]),
        table("Permutation Test Results",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Statistic", stat],
               ["Observed value", num(obs_stat, ".4f")],
               ["Permutations", f"{n_perm}"],
               ["p-value (two-sided)", format_p_value(p_two)],
               ["p-value (greater)", format_p_value(p_greater)],
               ["p-value (less)", format_p_value(p_less)]],
              footnote=f"Permutation test with {n_perm} random label shuffles. No distributional assumptions required."),
    ]
    if p_two < alpha:
        blocks.append(success(
            f"Significant difference ({format_p_value(p_two)}). Reject H₀ at α = {alpha}."))
    else:
        blocks.append(info(f"No significant difference ({format_p_value(p_two)})."))

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=perm_stats, nbinsx=min(50, n_perm // 20),
                               marker_color="#4C78A8", opacity=0.6,
                               histnorm="probability density", name="Permutation"))
    fig.add_vline(x=obs_stat, line_dash="dash", line_color="#E45756",
                  annotation_text=f"Observed = {obs_stat:.3f}")
    fig.add_vline(x=-obs_stat, line_dash="dash", line_color="#E45756", opacity=0.5)
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title=stat, yaxis_title="Density",
                      title=f"Permutation distribution ({n_perm} permutations)")
    blocks.append(figure("Permutation distribution", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two groups are exchangeable} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, "Compute the observed test statistic",
             rf"T_{{obs}} = {obs_stat:.4f} \quad (\text{{statistic: }} {stat})"),
        step(3, "Shuffle labels and recompute the statistic",
             subresult=f"{n_perm} random permutations of the pooled sample"),
        step(4, "Find the two-sided permutation p-value",
             rf"p = \frac{{\#\{{|T^{{(i)}}| \geq |T_{{obs}}|\}} + 1}}{{n_{{perm}} + 1}} = {p_two:.6f}"),
    ]
    if p_two < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p_two:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p_two:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("permutation_test", "Permutation Test", blocks,
                  dataset_id=dataset_id, steps=steps)

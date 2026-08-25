"""Ported parametric tests (Phase 0: Independent Samples t-test only).

Reference implementation for all 71 ports: pure function `df, spec -> Result`.
Mirrors the compute in legacy features/widgets/parametric.py
(render_student_s_t_test_independent), verified by scripts/compare_legacy.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import figure, format_p_value, info, result, success, table, warning


def _ttest_stats(g1: np.ndarray, g2: np.ndarray, alpha: float, tails: str) -> dict:
    """Core computations shared with the golden comparison script."""
    n1, n2 = len(g1), len(g2)
    m1, m2 = np.mean(g1), np.mean(g2)
    sd1, sd2 = np.std(g1, ddof=1), np.std(g2, ddof=1)

    t_student, p_student = sps.ttest_ind(g1, g2, equal_var=True)
    t_welch, p_welch = sps.ttest_ind(g1, g2, equal_var=False)

    diff = m1 - m2
    df_student = n1 + n2 - 2
    se_student = np.sqrt(
        ((n1 - 1) * sd1**2 + (n2 - 1) * sd2**2) / (n1 + n2 - 2)
    ) * np.sqrt(1 / n1 + 1 / n2)
    se_welch = np.sqrt(sd1**2 / n1 + sd2**2 / n2)

    welch_df_num = (sd1**2 / n1 + sd2**2 / n2) ** 2
    welch_df_den = (sd1**2 / n1) ** 2 / (n1 - 1) + (sd2**2 / n2) ** 2 / (n2 - 1)
    df_welch = welch_df_num / welch_df_den

    if tails == "greater":
        crit_student = sps.t.ppf(1 - alpha, df_student)
        crit_welch = sps.t.ppf(1 - alpha, df_welch)
        ci_low_student, ci_high_student = diff - crit_student * se_student, np.inf
        ci_low_welch, ci_high_welch = diff - crit_welch * se_welch, np.inf
    elif tails == "less":
        crit_student = sps.t.ppf(1 - alpha, df_student)
        crit_welch = sps.t.ppf(1 - alpha, df_welch)
        ci_low_student, ci_high_student = -np.inf, diff + crit_student * se_student
        ci_low_welch, ci_high_welch = -np.inf, diff + crit_welch * se_welch
    else:
        crit_student = sps.t.ppf(1 - alpha / 2, df_student)
        crit_welch = sps.t.ppf(1 - alpha / 2, df_welch)
        ci_low_student, ci_high_student = diff - crit_student * se_student, diff + crit_student * se_student
        ci_low_welch, ci_high_welch = diff - crit_welch * se_welch, diff + crit_welch * se_welch

    pooled_sd = np.sqrt(((n1 - 1) * sd1**2 + (n2 - 1) * sd2**2) / (n1 + n2 - 2))
    cohens_d = diff / pooled_sd if pooled_sd > 0 else np.nan
    levene = sps.levene(g1, g2, center="mean")

    return {
        "n1": n1, "n2": n2, "m1": m1, "m2": m2,
        "sd1": sd1, "sd2": sd2, "se1": sd1 / np.sqrt(n1), "se2": sd2 / np.sqrt(n2),
        "t_student": t_student, "p_student": p_student, "df_student": df_student,
        "t_welch": t_welch, "p_welch": p_welch, "df_welch": df_welch,
        "se_student": se_student, "se_welch": se_welch,
        "ci_low_student": ci_low_student, "ci_high_student": ci_high_student,
        "ci_low_welch": ci_low_welch, "ci_high_welch": ci_high_welch,
        "cohens_d": cohens_d, "levene_stat": levene.statistic, "levene_p": levene.pvalue,
    }


def _cohens_d_label(d: float) -> str:
    ad = abs(d)
    if ad < 0.2:
        return "negligible"
    if ad < 0.5:
        return "small"
    if ad < 0.8:
        return "medium"
    return "large"


def independent_ttest(
    df: pd.DataFrame,
    dataset_id: str,
    dv: str,
    group: str,
    group1: str | int | float | None = None,
    group2: str | int | float | None = None,
    alpha: float = 0.05,
    tails: str = "two",
    **_,
) -> dict:
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    if group not in df.columns:
        raise ValueError(f"Column not found: {group}")

    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()

    # Level resolution: invalid/stale values (or omitted ones) fall back to
    # the first two distinct levels — the analysis never blocks on UI state.
    auto_picked = False
    if group1 in levels:
        g1_val = group1
    else:
        g1_val = levels[0] if levels else None
        auto_picked = True
    if group2 in levels and group2 != g1_val:
        g2_val = group2
    else:
        g2_val = next((l for l in levels if l != g1_val), None)
        auto_picked = True
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")

    g1 = sub[sub[group] == g1_val][dv].to_numpy(dtype=float)
    g2 = sub[sub[group] == g2_val][dv].to_numpy(dtype=float)
    if len(g1) < 2 or len(g2) < 2:
        raise ValueError("Each group needs at least 2 observations.")

    g1_name, g2_name = str(g1_val), str(g2_val)
    s = _ttest_stats(g1, g2, alpha, tails)
    d_abs = abs(s["cohens_d"])

    blocks = []
    if auto_picked:
        blocks.append(
            info(
                f"Group levels were auto-selected from '{group}': "
                f"comparing '{g1_name}' vs '{g2_name}' "
                f"(available: {', '.join(str(l) for l in levels)})."
            )
        )
    blocks.append(
        info(
            "Both Student's t-test (equal variances assumed) and Welch's t-test "
            "(unequal variances) are shown side-by-side, as in Minitab."
        )
    )
    blocks.extend([
        table(
            "Group Statistics",
            [
                {"name": "Group", "type": "str"},
                {"name": "n", "type": "int"},
                {"name": "Mean", "type": "float", "format": ".3f"},
                {"name": "SD", "type": "float", "format": ".3f"},
                {"name": "SE Mean", "type": "float", "format": ".3f"},
            ],
            [
                [g1_name, s["n1"], s["m1"], s["sd1"], s["se1"]],
                [g2_name, s["n2"], s["m2"], s["sd2"], s["se2"]],
            ],
        ),
        table(
            "Test Results",
            [
                {"name": "Metric", "type": "str"},
                {"name": "Student's (equal var)", "type": "str"},
                {"name": "Welch's (unequal var)", "type": "str"},
            ],
            [
                ["Difference (G1 - G2)", f"{s['m1'] - s['m2']:.4f}", f"{s['m1'] - s['m2']:.4f}"],
                ["SE of Difference", f"{s['se_student']:.4f}", f"{s['se_welch']:.4f}"],
                ["t-statistic", f"{s['t_student']:.4f}", f"{s['t_welch']:.4f}"],
                ["df", f"{s['df_student']:.0f}", f"{s['df_welch']:.2f}"],
                ["p-value", format_p_value(s["p_student"]), format_p_value(s["p_welch"])],
                ["95% CI Lower", f"{s['ci_low_student']:.4f}", f"{s['ci_low_welch']:.4f}"],
                ["95% CI Upper", f"{s['ci_high_student']:.4f}", f"{s['ci_high_welch']:.4f}"],
            ],
        ),
        table(
            "Effect Size & Assumption Check",
            [
                {"name": "Statistic", "type": "str"},
                {"name": "Value", "type": "str"},
            ],
            [
                ["Cohen's d (pooled SD)", f"{s['cohens_d']:.3f}"],
                ["Effect size interpretation", _cohens_d_label(s["cohens_d"])],
                ["Levene's F", f"{s['levene_stat']:.3f}"],
                ["Levene's p", format_p_value(s["levene_p"])],
            ],
            footnote="Levene's test H0: variances are equal. p < α suggests using Welch's t.",
        ),
    ])

    if s["p_student"] < alpha and s["p_welch"] < alpha:
        blocks.append(success(f"Both tests agree: significant difference between groups (p < {alpha})."))
    elif s["p_student"] < alpha or s["p_welch"] < alpha:
        blocks.append(
            warning(
                f"Tests disagree! Check variance assumptions. Student's p: "
                f"{s['p_student']:.4f}, Welch's p: {s['p_welch']:.4f}, "
                f"SD ratio (G2/G1): {s['sd2'] / s['sd1']:.2f}."
            )
        )
    else:
        blocks.append(info(f"No significant difference detected by either test (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=g1, name=g1_name, boxmean="sd", marker_color="#4C78A8"))
    fig.add_trace(go.Box(y=g2, name=g2_name, boxmean="sd", marker_color="#E45756"))
    fig.update_layout(
        template="plotly_dark",
        height=450,
        yaxis_title=dv,
        title=f"Boxplots: {g1_name} vs {g2_name}",
    )
    blocks.append(figure("Boxplots", fig))

    ci_pct = (1 - alpha) * 100
    syntax = (
        f"T-TEST GROUPS={group}({g1_val} {g2_val}) "
        f"/VARIABLES={dv} /CRITERIA=CI({ci_pct:.0f})."
    )

    return result(
        "independent_ttest",
        "Student's t-test (Independent)",
        blocks,
        dataset_id=dataset_id,
        syntax=syntax,
    )


def one_sample_ttest(
    df,
    dataset_id,
    dv,
    mu: float = 0.0,
    alpha: float = 0.05,
    tails: str = "two",
    **_,
) -> dict:
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 2:
        raise ValueError("Need at least 2 observations.")

    t, p = sps.ttest_1samp(x, mu, alternative=("greater" if tails == "greater" else "less" if tails == "less" else "two-sided"))
    m, sd = np.mean(x), np.std(x, ddof=1)
    se = sd / np.sqrt(n)
    if tails == "greater":
        ci = (m - sps.t.ppf(1 - alpha, n - 1) * se, np.inf)
    elif tails == "less":
        ci = (-np.inf, m + sps.t.ppf(1 - alpha, n - 1) * se)
    else:
        crit = sps.t.ppf(1 - alpha / 2, n - 1)
        ci = (m - crit * se, m + crit * se)
    d = (m - mu) / sd if sd > 0 else np.nan

    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Mean", f"{m:.4f}"],
                ["SD", f"{sd:.4f}"],
                ["SE Mean", f"{se:.4f}"],
                ["Test value (μ₀)", f"{mu:g}"],
            ],
        ),
        table(
            "One-Sample t-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["t", f"{t:.4f}"],
                ["df", f"{n - 1}"],
                ["p-value", format_p_value(p)],
                ["Mean difference", f"{m - mu:.4f}"],
                [f"{int((1 - alpha) * 100)}% CI lower", f"{ci[0]:.4f}"],
                [f"{int((1 - alpha) * 100)}% CI upper", f"{ci[1]:.4f}"],
                ["Cohen's d", f"{d:.3f}"],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Mean differs significantly from {mu:g} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference from {mu:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=x, nbinsx=20, marker_color="#4C78A8", opacity=0.8))
    fig.add_vline(x=mu, line_dash="dash", line_color="#E45756",
                  annotation_text=f"μ₀ = {mu:g}")
    fig.add_vline(x=m, line_color="#4C78A8", annotation_text="mean")
    fig.update_layout(template="plotly_dark", height=380, xaxis_title=dv,
                      title=f"Distribution of {dv}")
    blocks.append(figure("Histogram", fig))

    syntax = f"T-TEST /TESTVAL={mu:g} /VARIABLES={dv} /CRITERIA=CI({(1 - alpha) * 100:.0f})."
    return result("one_sample_ttest", "One-sample t-test", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def paired_ttest(df, dataset_id, dv1, dv2, alpha: float = 0.05, tails: str = "two", **_):
    for col in (dv1, dv2):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv1, dv2]].dropna()
    a = sub[dv1].to_numpy(dtype=float)
    b = sub[dv2].to_numpy(dtype=float)
    n = len(a)
    if n < 2:
        raise ValueError("Need at least 2 paired observations.")

    t, p = sps.ttest_rel(a, b, alternative=("greater" if tails == "greater" else "less" if tails == "less" else "two-sided"))
    diff = a - b
    md, sd_d = np.mean(diff), np.std(diff, ddof=1)
    se_d = sd_d / np.sqrt(n)
    if tails == "greater":
        ci = (md - sps.t.ppf(1 - alpha, n - 1) * se_d, np.inf)
    elif tails == "less":
        ci = (-np.inf, md + sps.t.ppf(1 - alpha, n - 1) * se_d)
    else:
        crit = sps.t.ppf(1 - alpha / 2, n - 1)
        ci = (md - crit * se_d, md + crit * se_d)
    r = np.corrcoef(a, b)[0, 1]
    d = md / sd_d if sd_d > 0 else np.nan

    blocks = [
        table(
            "Paired Samples Statistics",
            [{"name": "Variable", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[dv1, n, np.mean(a), np.std(a, ddof=1)],
             [dv2, n, np.mean(b), np.std(b, ddof=1)]],
        ),
        table(
            "Paired Samples Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference", f"{md:.4f}"],
                ["SD of differences", f"{sd_d:.4f}"],
                ["SE of differences", f"{se_d:.4f}"],
                ["t", f"{t:.4f}"],
                ["df", f"{n - 1}"],
                ["p-value", format_p_value(p)],
                [f"{int((1 - alpha) * 100)}% CI lower", f"{ci[0]:.4f}"],
                [f"{int((1 - alpha) * 100)}% CI upper", f"{ci[1]:.4f}"],
                ["Correlation (r)", f"{r:.3f}"],
                ["Cohen's d (paired)", f"{d:.3f}"],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Significant difference between {dv1} and {dv2} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between {dv1} and {dv2} (α = {alpha})."))

    fig = go.Figure()
    for name, vals in ((dv1, a), (dv2, b)):
        fig.add_trace(go.Box(y=vals, name=name, boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=400,
                      title=f"Boxplots: {dv1} vs {dv2}")
    blocks.append(figure("Boxplots", fig))

    syntax = (f"T-TEST PAIRS={dv1} WITH {dv2} (PAIRED) "
              f"/CRITERIA=CI({(1 - alpha) * 100:.0f}).")
    return result("paired_ttest", "Paired t-test", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def one_way_anova(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    groups = [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels]
    groups = [g for g in groups if len(g) > 0]
    if len(groups) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 groups with data.")

    f_stat, p = sps.f_oneway(*groups)
    grand = np.concatenate(groups)
    ss_between = sum(len(g) * (np.mean(g) - grand.mean()) ** 2 for g in groups)
    ss_total = ((grand - grand.mean()) ** 2).sum()
    eta2 = ss_between / ss_total if ss_total > 0 else np.nan
    df_between = len(groups) - 1
    df_within = len(grand) - len(groups)

    rows = []
    for l, g in zip(levels, groups):
        if len(g) == 0:
            continue
        rows.append([str(l), len(g), np.mean(g), np.std(g, ddof=1),
                     np.std(g, ddof=1) / np.sqrt(len(g))])
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"},
             {"name": "SE Mean", "type": "float", "format": ".3f"}],
            rows,
        ),
        table(
            "ANOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["F", f"{f_stat:.4f}"],
                ["df between", f"{df_between}"],
                ["df within", f"{df_within}"],
                ["p-value", format_p_value(p)],
                ["Eta squared (η²)", f"{eta2:.3f}"],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Significant difference among groups (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among groups (α = {alpha})."))

    try:
        from scipy.stats import tukey_hsd
        tuk = tukey_hsd(*groups)
        ci_rows = []
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                pair = f"{levels[i]} vs {levels[j]}"
                ci_rows.append([pair, tuk.confidence_interval[i, j][0],
                                tuk.confidence_interval[i, j][1], tuk.pvalue[i, j]])
        blocks.append(table(
            "Tukey HSD (95% family-wise)",
            [{"name": "Comparison", "type": "str"},
             {"name": "CI lower", "type": "float", "format": ".3f"},
             {"name": "CI upper", "type": "float", "format": ".3f"},
             {"name": "p adj.", "type": "str"}],
            [[r[0], r[1], r[2], format_p_value(r[3])] for r in ci_rows],
            footnote="Tukey's HSD adjusted p-values.",
        ))
    except Exception:
        blocks.append(warning("Tukey HSD could not be computed (needs scipy >= 1.8)."))

    fig = go.Figure()
    for l, g in zip(levels, groups):
        if len(g):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title=f"Boxplots by {group}")
    blocks.append(figure("Boxplots", fig))

    syntax = (f"ONEWAY {dv} BY {group} /STATISTICS DESCRIPTIVES /CRITERIA=ALPHA({alpha}).")
    return result("one_way_anova", "One-way ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def _cohens_d_ci(d: float, n1: int, n2: int, conf_level: float = 0.95):
    """95% CI for Cohen's d via the non-central t approximation."""
    try:
        from scipy.optimize import root_scalar
        from scipy.stats import nct

        df_n = n1 + n2 - 2
        n_tilde = (n1 * n2) / (n1 + n2)
        t_stat = d * np.sqrt(n_tilde)
        alpha = 1 - conf_level
        lo = root_scalar(
            lambda ncp: nct.cdf(t_stat, df_n, ncp) - (1 - alpha / 2),
            bracket=[-20, 20], method="bisect",
        ).root / np.sqrt(n_tilde)
        hi = root_scalar(
            lambda ncp: nct.cdf(t_stat, df_n, ncp) - (alpha / 2),
            bracket=[-20, 20], method="bisect",
        ).root / np.sqrt(n_tilde)
        return lo, hi
    except Exception:
        from scipy.stats import norm

        se = np.sqrt((n1 + n2) / (n1 * n2) + d**2 / (2 * (n1 + n2)))
        z = norm.ppf(1 - alpha / 2)
        return d - z * se, d + z * se


def _hedges_g(d: float, n1: int, n2: int | None = None) -> float:
    df_n = (n1 + n2 - 2) if n2 is not None else (n1 - 1)
    correction = 1 - 3 / (4 * df_n - 1) if df_n > 1 else 1
    return d * correction


def _interpret_cohens_d(d: float) -> str:
    ad = abs(d)
    if ad < 0.2:
        return "Trivial"
    if ad < 0.5:
        return "Small"
    if ad < 0.8:
        return "Medium"
    return "Large"


def welch_ttest(
    df: pd.DataFrame,
    dataset_id: str,
    dv: str,
    group: str,
    group1: str | int | float | None = None,
    group2: str | int | float | None = None,
    alpha: float = 0.05,
    tails: str = "two",
    **_,
) -> dict:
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

    alternative = "greater" if tails == "greater" else "less" if tails == "less" else "two-sided"
    t, p = sps.ttest_ind(g1, g2, equal_var=False, alternative=alternative)
    n1, n2 = len(g1), len(g2)
    m1, m2 = np.mean(g1), np.mean(g2)
    sd1, sd2 = np.std(g1, ddof=1), np.std(g2, ddof=1)
    se_w = np.sqrt(sd1**2 / n1 + sd2**2 / n2)
    df_w = (sd1**2 / n1 + sd2**2 / n2) ** 2 / (
        (sd1**2 / n1) ** 2 / (n1 - 1) + (sd2**2 / n2) ** 2 / (n2 - 1))
    diff = m1 - m2
    if tails == "greater":
        ci = (diff - sps.t.ppf(1 - alpha, df_w) * se_w, np.inf)
    elif tails == "less":
        ci = (-np.inf, diff + sps.t.ppf(1 - alpha, df_w) * se_w)
    else:
        crit = sps.t.ppf(1 - alpha / 2, df_w)
        ci = (diff - crit * se_w, diff + crit * se_w)
    pooled_avg_sd = np.sqrt((sd1**2 + sd2**2) / 2)
    d = diff / pooled_avg_sd if pooled_avg_sd > 0 else np.nan
    d_lo, d_hi = _cohens_d_ci(d, n1, n2, conf_level=1 - alpha)
    g = _hedges_g(d, n1, n2)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[g1_name, n1, m1, sd1], [g2_name, n2, m2, sd2]],
        ),
        table(
            "Welch's t-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference", f"{diff:.4f}"],
                [f"{int((1 - alpha) * 100)}% CI of difference",
                 f"[{ci[0]:.4f}, {ci[1]:.4f}]"],
                ["t-statistic", f"{t:.4f}"],
                ["Welch df", f"{df_w:.2f}"],
                ["p-value", format_p_value(p)],
                ["Cohen's d [CI]",
                 f"{d:.3f} [{d_lo:.3f}, {d_hi:.3f}]"],
                ["Hedges' g (unbiased)", f"{g:.3f}"],
                ["Interpretation", _interpret_cohens_d(d)],
            ],
            footnote="Welch's t-test does not assume equal variances; df uses the Welch-Satterthwaite approximation.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Means differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between means (α = {alpha})."))

    fig = go.Figure()
    for vals, name, color in ((g1, g1_name, "#4C78A8"), (g2, g2_name, "#E45756")):
        fig.add_trace(go.Violin(y=vals, name=name, box_visible=True,
                                meanline_visible=True, points=False,
                                marker_color=color))
    fig.update_layout(template="plotly_dark", height=450, yaxis_title=dv,
                      title=f"Violin plots: {g1_name} vs {g2_name}")
    blocks.append(figure("Violin plots", fig))

    syntax = (f"T-TEST GROUPS={group}({g1_val} {g2_val}) /VARIABLES={dv} "
              f"/CRITERIA=CI({(1 - alpha) * 100:.0f}) /EQUALVAR=NO.")
    return result("welch_ttest", "Welch's t-test (Unequal Variances)", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def f_test_variances(
    df: pd.DataFrame,
    dataset_id: str,
    dv: str,
    group: str,
    group1: str | int | float | None = None,
    group2: str | int | float | None = None,
    alpha: float = 0.05,
    **_,
) -> dict:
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
    if len(g1) < 3 or len(g2) < 3:
        raise ValueError("Each group needs at least 3 observations.")
    g1_name, g2_name = str(g1_val), str(g2_val)

    s1_sq, s2_sq = np.var(g1, ddof=1), np.var(g2, ddof=1)
    n1, n2 = len(g1), len(g2)
    if s1_sq >= s2_sq:
        f_stat = s1_sq / s2_sq if s2_sq > 0 else np.inf
        df1, df2 = n1 - 1, n2 - 1
    else:
        f_stat = s2_sq / s1_sq if s1_sq > 0 else np.inf
        df1, df2 = n2 - 1, n1 - 1
    p_f = 2 * (1 - sps.f.cdf(f_stat, df1, df2)) if np.isfinite(f_stat) else 0.0

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Variance", "type": "float", "format": ".4f"},
             {"name": "SD", "type": "float", "format": ".4f"}],
            [[g1_name, n1, s1_sq, np.sqrt(s1_sq)],
             [g2_name, n2, s2_sq, np.sqrt(s2_sq)]],
        ),
        table(
            "F-Test for Two Variances",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["F-statistic (larger/smaller)", f"{f_stat:.4f}"],
                ["df1", f"{df1}"],
                ["df2", f"{df2}"],
                ["p-value", format_p_value(p_f)],
            ],
            footnote="Two-sided F-test for H₀: σ₁² = σ₂². Highly sensitive to non-normality; Levene's test is the robust alternative.",
        ),
    ]
    if p_f < alpha:
        blocks.append(success(f"Variances differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between variances (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=g1, name=g1_name, boxmean="sd", marker_color="#4C78A8"))
    fig.add_trace(go.Box(y=g2, name=g2_name, boxmean="sd", marker_color="#F58518"))
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title=f"Group comparison (variance): {g1_name} vs {g2_name}")
    blocks.append(figure("Boxplots", fig))

    syntax = (f"T-TEST GROUPS={group}({g1_val} {g2_val}) /VARIABLES={dv} "
              f"/CRITERIA=CI({(1 - alpha) * 100:.0f}) /EQUALVAR=YES.")
    return result("f_test_variances", "F-Test for Two Variances", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def welch_anova(df: pd.DataFrame, dataset_id: str, dv: str, group: str,
                alpha: float = 0.05, **_):
    if dv not in df.columns or group not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    groups = [sub[sub[group] == l][dv].to_numpy(dtype=float) for l in levels]
    groups = [g for g in groups if len(g) > 1]
    if len(groups) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 groups with data.")

    k = len(groups)
    n = np.array([len(g) for g in groups])
    means = np.array([np.mean(g) for g in groups])
    sds = np.array([np.std(g, ddof=1) for g in groups])
    vars_ = np.array([np.var(g, ddof=1) for g in groups])

    weights = n / vars_
    x_tilde = np.sum(weights * means) / np.sum(weights)
    numer = np.sum(weights * (means - x_tilde) ** 2) / (k - 1)
    denom = 1 + (2 * (k - 2) / (k**2 - 1)) * np.sum(
        ((1 - weights / np.sum(weights)) ** 2) / (n - 1))
    f_welch = numer / denom
    df1 = k - 1
    df2 = 1 / ((3 / (k**2 - 1)) * np.sum(
        ((1 - weights / np.sum(weights)) ** 2) / (n - 1)))
    p_w = 1 - sps.f.cdf(f_welch, df1, df2)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"},
             {"name": "Variance", "type": "float", "format": ".3f"}],
            [[str(l), int(ni), mi, si, vi]
             for l, ni, mi, si, vi in zip(levels, n, means, sds, vars_)],
        ),
        table(
            "Welch's ANOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["F (Welch)", f"{f_welch:.4f}"],
                ["df1", f"{df1}"],
                ["df2", f"{df2:.2f}"],
                ["p-value", format_p_value(p_w)],
            ],
            footnote="Welch's ANOVA does not assume equal variances across groups (Welch, 1951).",
        ),
    ]
    if p_w < alpha:
        blocks.append(success(f"Group means differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among group means (α = {alpha})."))
    blocks.append(info(
        "Follow up with 'Post-hoc Tests (Between Groups)' in the Analyze menu "
        "to locate which pairs differ (Games-Howell is appropriate for "
        "unequal variances)."
    ))

    fig = go.Figure()
    for l, g in zip(levels, groups):
        if len(g):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=420, yaxis_title=dv,
                      title=f"Boxplots by {group}")
    blocks.append(figure("Boxplots", fig))

    syntax = f"ONEWAY {dv} BY {group} /STATISTICS WELCH /CRITERIA=ALPHA({alpha})."
    return result("welch_anova", "One-way Welch ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax)


def _eta_sq_label(eta2: float) -> str:
    if eta2 < 0.01:
        return "Small"
    if eta2 < 0.06:
        return "Medium"
    return "Large"


def two_way_anova(df: pd.DataFrame, dataset_id: str, dv: str, factor_a: str,
                  factor_b: str, alpha: float = 0.05, **_):
    for col in (dv, factor_a, factor_b):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    if factor_a == factor_b:
        raise ValueError("The two factors must be different columns.")
    sub = df[[dv, factor_a, factor_b]].dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    for col in (factor_a, factor_b):
        if sub[col].nunique() < 2:
            raise ValueError(f"Factor '{col}' has fewer than 2 levels.")

    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    data = sub.rename(columns={dv: "y", factor_a: "A", factor_b: "B"})
    model = ols("y ~ C(A) * C(B)", data=data).fit()
    anova = sm.stats.anova_lm(model, typ=2)
    resid = anova.loc["Residual"]
    ms_resid = resid["sum_sq"] / resid["df"]
    n_total = len(data)

    def _row(effect, ss):
        df_e = anova.loc[effect, "df"]
        pe = ss / (ss + resid["sum_sq"]) if (ss + resid["sum_sq"]) > 0 else np.nan
        num = ss - df_e * ms_resid
        den = ss + (n_total - df_e) * ms_resid
        po = max(0.0, num / den) if den > 0 else np.nan
        return [anova.loc[effect, "F"], df_e, anova.loc[effect, "PR(>F)"], pe, po]

    ra = _row("C(A)", anova.loc["C(A)", "sum_sq"])
    rb = _row("C(B)", anova.loc["C(B)", "sum_sq"])
    rab = _row("C(A):C(B)", anova.loc["C(A):C(B)", "sum_sq"])

    blocks = [
        table(
            "Cell Statistics",
            [{"name": "Cell", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[f"{a} × {b}", len(g), np.mean(g[dv]), np.std(g[dv], ddof=1)]
             for (a, b), g in sub.groupby([factor_a, factor_b])],
        ),
        table(
            "Two-way ANOVA",
            [{"name": "Effect", "type": "str"}, {"name": "F", "type": "float", "format": ".3f"},
             {"name": "df", "type": "int"}, {"name": "p-value", "type": "str"},
             {"name": "η²ₚ", "type": "float", "format": ".3f"},
             {"name": "ω²ₚ", "type": "float", "format": ".3f"}],
            [
                [factor_a, ra[0], ra[1], format_p_value(ra[2]), ra[3], ra[4]],
                [factor_b, rb[0], rb[1], format_p_value(rb[2]), rb[3], rb[4]],
                [f"{factor_a} × {factor_b}", rab[0], rab[1],
                 format_p_value(rab[2]), rab[3], rab[4]],
            ],
            footnote="Type II sums of squares. η²ₚ = partial eta-squared, ω²ₚ = partial omega-squared (unbiased).",
        ),
    ]
    sig = [name for name, r in ((factor_a, ra), (factor_b, rb),
                                (f"{factor_a} × {factor_b}", rab)) if r[2] < alpha]
    if sig:
        blocks.append(success(f"Significant effects (p < {alpha}): {', '.join(sig)}."))
    else:
        blocks.append(info(f"No significant main effects or interaction (α = {alpha})."))

    fig = go.Figure()
    for (a, b), g in sub.groupby([factor_a, factor_b]):
        fig.add_trace(go.Box(y=g[dv], name=f"{a} × {b}", boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=450, yaxis_title=dv,
                      title=f"{factor_a} × {factor_b}")
    blocks.append(figure("Boxplots by cell", fig))

    syntax = (f"UNIANOVA {dv} BY {factor_a} {factor_b} "
              f"/DESIGN={factor_a} {factor_b} {factor_a}*{factor_b} "
              f"/CRITERIA=ALPHA({alpha}).")
    return result("two_way_anova", "Two-way ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax)

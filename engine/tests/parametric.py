"""Ported parametric tests (Phase 0: Independent Samples t-test only).

Reference implementation for all 71 ports: pure function `df, spec -> Result`.
Mirrors the compute in legacy features/widgets/parametric.py
(render_student_s_t_test_independent), verified by scripts/compare_legacy.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats as sps

from results import figure, format_p_value, info, result, step, success, table, warning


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
    hedges_g = _hedges_g(cohens_d, n1, n2) if np.isfinite(cohens_d) else np.nan
    levene = sps.levene(g1, g2, center="mean")

    return {
        "n1": n1, "n2": n2, "m1": m1, "m2": m2,
        "sd1": sd1, "sd2": sd2, "se1": sd1 / np.sqrt(n1), "se2": sd2 / np.sqrt(n2),
        "t_student": t_student, "p_student": p_student, "df_student": df_student,
        "t_welch": t_welch, "p_welch": p_welch, "df_welch": df_welch,
        "se_student": se_student, "se_welch": se_welch,
        "ci_low_student": ci_low_student, "ci_high_student": ci_high_student,
        "ci_low_welch": ci_low_welch, "ci_high_welch": ci_high_welch,
        "cohens_d": cohens_d, "hedges_g": hedges_g,
        "levene_stat": levene.statistic, "levene_p": levene.pvalue,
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
                ["Cohen's d (pooled SD)", f"{s['cohens_d']:.3f}" if np.isfinite(s["cohens_d"]) else "—"],
                ["Hedges' g (unbiased)", f"{s['hedges_g']:.3f}" if np.isfinite(s["hedges_g"]) else "—"],
                ["Effect size interpretation", _cohens_d_label(s["cohens_d"])],
                ["Levene's F", f"{s['levene_stat']:.3f}"],
                ["Levene's p", format_p_value(s["levene_p"])],
            ],
            footnote="Levene's test H0: variances are equal. p < α suggests using Welch's t.",
        ),
    ])

    d = s["cohens_d"]
    es_label = _cohens_d_label(d)
    diff_1v2 = s["m1"] - s["m2"]
    higher, lower = (g1_name, g2_name) if diff_1v2 > 0 else (g2_name, g1_name)
    how_much = abs(diff_1v2)
    direction_txt = (f"{higher} is on average {how_much:.3f} higher than {lower}"
                     if np.isfinite(how_much) else "A difference is present")
    if s["p_student"] < alpha and s["p_welch"] < alpha:
        blocks.append(success(
            f"Both tests agree: significant difference between groups "
            f"(p < {alpha}). {direction_txt} — d = {d:.2f} ({es_label})."))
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

    sp = np.sqrt(
        ((s["n1"] - 1) * s["sd1"] ** 2 + (s["n2"] - 1) * s["sd2"] ** 2)
        / (s["n1"] + s["n2"] - 2)
    )
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 \quad \text{vs} \quad H_1: \mu_1 \neq \mu_2"),
        step(2, "Compute the pooled standard deviation",
             rf"s_p = \sqrt{{\frac{{(n_1-1)s_1^2 + (n_2-1)s_2^2}}{{n_1+n_2-2}}}}"
             rf" = \sqrt{{\frac{{({s['n1']}-1)({s['sd1']:.4f})^2 + ({s['n2']}-1)({s['sd2']:.4f})^2}}{{{s['n1']}+{s['n2']}-2}}}} = {sp:.4f}"),
        step(3, "Compute the standard error of the difference",
             rf"SE = s_p \sqrt{{\frac{{1}}{{n_1}} + \frac{{1}}{{n_2}}}} = {sp:.4f} \times "
             rf"\sqrt{{\frac{{1}}{{{s['n1']}}} + \frac{{1}}{{{s['n2']}}}}} = {s['se_student']:.4f}"),
        step(4, "Calculate the t-statistic",
             rf"t = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{SE}} = \frac{{{s['m1']:.4f} - {s['m2']:.4f}}}{{{s['se_student']:.4f}}} = {s['t_student']:.4f}"),
        step(5, "Degrees of freedom",
             rf"df = n_1 + n_2 - 2 = {s['n1']} + {s['n2']} - 2 = {s['df_student']}"),
        step(6, "Find the p-value",
             rf"p = 2 \times P(T_{{{s['df_student']}}} > |{s['t_student']:.4f}|) = {s['p_student']:.6f}"),
    ]
    if s["p_student"] < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {s['p_student']:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {s['p_student']:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Effect size (Cohen's d)",
                      rf"d = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{s_p}} = \frac{{{s['m1']:.4f} - {s['m2']:.4f}}}{{{sp:.4f}}} = {s['cohens_d']:.4f}"))
    return result(
        "independent_ttest",
        "Student's t-test (Independent)",
        blocks,
        dataset_id=dataset_id,
        syntax=syntax,
        steps=steps,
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
    one_sided = tails in ("greater", "less")
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \mu = {mu:g} \quad \text{{vs}} \quad H_1: \mu \neq {mu:g}"),
        step(2, "Compute the standard error",
             rf"SE = \frac{{s}}{{\sqrt{{n}}}} = \frac{{{sd:.4f}}}{{\sqrt{{{n}}}}} = {se:.4f}"),
        step(3, "Calculate the t-statistic",
             rf"t = \frac{{\bar{{x}} - \mu_0}}{{SE}} = \frac{{{m:.4f} - ({mu:g})}}{{{se:.4f}}} = {t:.4f}"),
        step(4, "Degrees of freedom", rf"df = n - 1 = {n} - 1 = {n - 1}"),
        step(5, "Find the p-value",
             (rf"p = {p:.6f}" if one_sided
              else rf"p = 2 \times P(T_{{{n - 1}}} > |{t:.4f}|) = {p:.6f}")),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (Cohen's d)",
                      rf"d = \frac{{\bar{{x}} - \mu_0}}{{s}} = \frac{{{m:.4f} - ({mu:g})}}{{{sd:.4f}}} = {d:.4f}"))
    return result("one_sample_ttest", "One-sample t-test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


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
    one_sided = tails in ("greater", "less")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_d = 0 \quad \text{vs} \quad H_1: \mu_d \neq 0",
             subresult=f"Where \u03bc_d is the mean of the paired differences ({dv1} \u2212 {dv2})."),
        step(2, "Mean and SD of the differences",
             rf"\bar{{d}} = {md:.4f}, \quad s_d = {sd_d:.4f}"),
        step(3, "Compute the standard error",
             rf"SE = \frac{{s_d}}{{\sqrt{{n}}}} = \frac{{{sd_d:.4f}}}{{\sqrt{{{n}}}}} = {se_d:.4f}"),
        step(4, "Calculate the t-statistic",
             rf"t = \frac{{\bar{{d}}}}{{SE}} = \frac{{{md:.4f}}}{{{se_d:.4f}}} = {t:.4f}"),
        step(5, "Degrees of freedom", rf"df = n - 1 = {n} - 1 = {n - 1}"),
        step(6, "Find the p-value",
             (rf"p = {p:.6f}" if one_sided
              else rf"p = 2 \times P(T_{{{n - 1}}} > |{t:.4f}|) = {p:.6f}")),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Effect size (Cohen's d_z)",
                      rf"d_z = \frac{{\bar{{d}}}}{{s_d}} = \frac{{{md:.4f}}}{{{sd_d:.4f}}} = {d:.4f}"))
    return result("paired_ttest", "Paired t-test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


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
    ss_within = ss_total - ss_between
    ms_between = ss_between / df_between if df_between > 0 else np.nan
    ms_within = ss_within / df_within if df_within > 0 else np.nan
    pairs = [(str(l), g) for l, g in zip(levels, groups) if len(g) > 0]
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 = \cdots = \mu_k \quad \text{vs} \quad H_1: \text{at least one mean differs}"),
        step(2, "Group means",
             subresult="; ".join(f"{l}: {np.mean(g):.3f}" for l, g in pairs)),
        step(3, "Partition the sums of squares",
             rf"SS_B = {ss_between:.4f}, \quad SS_W = {ss_within:.4f}, \quad SS_T = {ss_total:.4f}"),
        step(4, "Degrees of freedom",
             rf"df_B = k - 1 = {df_between}, \quad df_W = N - k = {df_within}"),
        step(5, "Mean squares and F-statistic",
             rf"MS_B = \frac{{SS_B}}{{df_B}} = {ms_between:.4f}, \quad "
             rf"MS_W = \frac{{SS_W}}{{df_W}} = {ms_within:.4f}, \quad "
             rf"F = \frac{{MS_B}}{{MS_W}} = {f_stat:.4f}"),
        step(6, "Find the p-value",
             rf"p = P(F_{{{df_between},{df_within}}} > {f_stat:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Effect size (eta squared)",
                      rf"\eta^2 = \frac{{SS_B}}{{SS_T}} = {eta2:.4f}"))
    return result("one_way_anova", "One-way ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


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
    pooled_sd = np.sqrt(((n1 - 1) * sd1**2 + (n2 - 1) * sd2**2) / (n1 + n2 - 2))
    d = diff / pooled_sd if pooled_sd > 0 else np.nan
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
        diff_1v2 = m1 - m2
        higher, lower = (g1_name, g2_name) if diff_1v2 > 0 else (g2_name, g1_name)
        es_label = _cohens_d_label(d)
        blocks.append(success(
            f"Means differ significantly (p < {alpha}). {higher} is on average "
            f"{abs(diff_1v2):.3f} higher than {lower} — d = {d:.2f} ({es_label})."))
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
    one_sided = tails in ("greater", "less")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 \quad \text{vs} \quad H_1: \mu_1 \neq \mu_2"),
        step(2, "Compute the standard error (unequal variances)",
             rf"SE = \sqrt{{\frac{{s_1^2}}{{n_1}} + \frac{{s_2^2}}{{n_2}}}}"
             rf" = \sqrt{{\frac{{{sd1:.4f}^2}}{{{n1}}} + \frac{{{sd2:.4f}^2}}{{{n2}}}}} = {se_w:.4f}"),
        step(3, "Calculate the t-statistic",
             rf"t = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{SE}} = \frac{{{m1:.4f} - {m2:.4f}}}{{{se_w:.4f}}} = {t:.4f}"),
        step(4, "Welch-Satterthwaite degrees of freedom",
             rf"\nu = \frac{{\left(\frac{{s_1^2}}{{n_1}} + \frac{{s_2^2}}{{n_2}}\right)^2}}"
             rf"{{\frac{{(s_1^2/n_1)^2}}{{n_1-1}} + \frac{{(s_2^2/n_2)^2}}{{n_2-1}}}} = {df_w:.2f}"),
        step(5, "Find the p-value",
             (rf"p = {p:.6f}" if one_sided
              else rf"p = 2 \times P(T_{{{df_w:.2f}}} > |{t:.4f}|) = {p:.6f}")),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (Cohen's d, pooled SD for reference)",
                      rf"s_p = {pooled_sd:.4f}, \quad d = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{s_p}} = \frac{{{diff:.4f}}}{{{pooled_sd:.4f}}} = {d:.4f}"))
    return result("welch_ttest", "Welch's t-test (Unequal Variances)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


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
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 \quad \text{vs} \quad H_1: \sigma_1^2 \neq \sigma_2^2"),
        step(2, "Sample variances",
             rf"s_1^2 = {s1_sq:.4f}, \quad s_2^2 = {s2_sq:.4f}"),
        step(3, "Compute the F-statistic (larger / smaller variance)",
             rf"F = \frac{{s_{{(1)}}^2}}{{s_{{(2)}}^2}} = {f_stat:.4f}"),
        step(4, "Degrees of freedom",
             rf"df_1 = {df1}, \quad df_2 = {df2}"),
        step(5, "Find the p-value",
             rf"p = 2 \times P(F_{{{df1},{df2}}} > {f_stat:.4f}) = {p_f:.6f}"),
    ]
    if p_f < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_f:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_f:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("f_test_variances", "F-Test for Two Variances", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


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
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \cdots = \mu_k \quad \text{vs} \quad H_1: \text{at least one mean differs}"),
        step(2, "Group statistics",
             subresult="; ".join(
                 f"{str(l)}: n={int(ni)}, mean={mi:.3f}, SD={si:.3f}"
                 for l, ni, mi, si in zip(levels, n, means, sds))),
        step(3, "Weighted grand mean",
             rf"\tilde{{x}} = \frac{{\sum w_i \bar{{x}}_i}}{{\sum w_i}} = {x_tilde:.4f}, \quad w_i = \frac{{n_i}}{{s_i^2}}"),
        step(4, "Welch F-statistic",
             rf"F = \frac{{\sum w_i (\bar{{x}}_i - \tilde{{x}})^2 / (k-1)}}"
             rf"{{1 + \frac{{2(k-2)}}{{k^2-1}} \sum \frac{{(1 - w_i/\sum w)^2}}{{n_i-1}}}} = {f_welch:.4f}"),
        step(5, "Degrees of freedom",
             rf"df_1 = k - 1 = {df1}, \quad df_2 = {df2:.2f}"),
        step(6, "Find the p-value",
             rf"p = P(F_{{{df1},{df2:.2f}}} > {f_welch:.4f}) = {p_w:.6f}"),
    ]
    if p_w < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_w:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_w:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("welch_anova", "One-way Welch ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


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
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no main effect of either factor and no interaction}"),
        step(2, "Fit the Type II ANOVA model",
             r"y_{ijk} = \mu + \alpha_i + \beta_j + (\alpha\beta)_{ij} + \varepsilon_{ijk}"),
        step(3, "Effect tests", table={
            "columns": ["Effect", "F", "df", "p-value"],
            "data": [
                [factor_a, f"{ra[0]:.4f}", f"{ra[1]:.0f}", f"{ra[2]:.6f}"],
                [factor_b, f"{rb[0]:.4f}", f"{rb[1]:.0f}", f"{rb[2]:.6f}"],
                [f"{factor_a} × {factor_b}", f"{rab[0]:.4f}", f"{rab[1]:.0f}", f"{rab[2]:.6f}"],
            ],
        }),
    ]
    if sig:
        steps.append(step(4, "Decision",
                          rf"\text{{Significant effects }} (p < {alpha}): \text{{{', '.join(sig)}}}."))
    else:
        steps.append(step(4, "Decision",
                          rf"\text{{No significant main effects or interaction }} (\alpha = {alpha})."))
    return result("two_way_anova", "Two-way ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def one_sample_z_test(df, dataset_id, dv, mu: float = 0.0, sigma: float = 1.0,
                      alpha: float = 0.05, tails: str = "two", **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 2:
        raise ValueError("Need at least 2 observations.")
    if sigma <= 0:
        raise ValueError("Known σ must be positive.")

    m = np.mean(x)
    sd = np.std(x, ddof=1)
    se = sigma / np.sqrt(n)
    z = (m - mu) / se
    if tails == "greater":
        p = 1 - sps.norm.cdf(z)
        ci = (m - sps.norm.ppf(1 - alpha) * se, np.inf)
    elif tails == "less":
        p = sps.norm.cdf(z)
        ci = (-np.inf, m + sps.norm.ppf(1 - alpha) * se)
    else:
        p = 2 * (1 - sps.norm.cdf(abs(z)))
        crit = sps.norm.ppf(1 - alpha / 2)
        ci = (m - crit * se, m + crit * se)

    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Sample mean", f"{m:.4f}"],
                ["Sample SD", f"{sd:.4f}"],
                ["Known σ", f"{sigma:.4f}"],
                ["Population mean (μ₀)", f"{mu:g}"],
            ],
        ),
        table(
            "One-Sample z-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference", f"{m - mu:.4f}"],
                ["SE (σ/√n)", f"{se:.4f}"],
                ["z-statistic", f"{z:.4f}"],
                ["p-value", format_p_value(p)],
                [f"{int((1 - alpha) * 100)}% CI lower", f"{ci[0]:.4f}"],
                [f"{int((1 - alpha) * 100)}% CI upper", f"{ci[1]:.4f}"],
            ],
            footnote="The z-test assumes the population standard deviation σ is known.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Mean differs significantly from {mu:g} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference from {mu:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Histogram(x=x, nbinsx=25, histnorm="probability density",
                               name="Sample", marker=dict(color="rgba(0,123,255,0.5)")))
    x_dense = np.linspace(x.min(), x.max(), 200)
    fig.add_trace(go.Scatter(x=x_dense, y=sps.norm.pdf(x_dense, m, sd),
                             mode="lines", name="Normal fit",
                             line=dict(color="#E45756", width=2)))
    fig.add_vline(x=mu, line_dash="dash", line_color="#21c354",
                  annotation_text=f"μ₀ = {mu:g}")
    fig.add_vline(x=m, line_dash="dot", line_color="#4C78A8",
                  annotation_text="Sample mean")
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=dv,
                      title=f"Distribution of {dv}")
    blocks.append(figure("Histogram", fig))

    syntax = f"Z-TEST /TESTVAL={mu:g} /SIGMA={sigma:g} /VARIABLES={dv}."
    one_sided = tails in ("greater", "less")
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \mu = {mu:g} \quad \text{{vs}} \quad H_1: \mu \neq {mu:g}"),
        step(2, "Compute the standard error",
             rf"SE = \frac{{\sigma}}{{\sqrt{{n}}}} = \frac{{{sigma:.4f}}}{{\sqrt{{{n}}}}} = {se:.4f}"),
        step(3, "Calculate the z-statistic",
             rf"z = \frac{{\bar{{x}} - \mu_0}}{{SE}} = \frac{{{m:.4f} - ({mu:g})}}{{{se:.4f}}} = {z:.4f}"),
        step(4, "Find the p-value",
             (rf"p = {p:.6f}" if one_sided
              else rf"p = 2 \times P(Z > |{z:.4f}|) = {p:.6f}")),
    ]
    if p < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("one_sample_z_test", "One-sample z-test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def ancova(df, dataset_id, dv, group, covariate, alpha: float = 0.05, **_):
    for col in (dv, group, covariate):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group, covariate]].dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    levels = sub[group].unique().tolist()
    if len(levels) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 levels.")

    import statsmodels.api as sm
    from statsmodels.formula.api import ols

    data = sub.rename(columns={dv: "y", group: "g", covariate: "cov"})
    model = ols("y ~ C(g) + cov", data=data).fit()
    anova = sm.stats.anova_lm(model, typ=2)
    resid = anova.loc["Residual"]
    f_group = anova.loc["C(g)", "F"]
    p_group = anova.loc["C(g)", "PR(>F)"]
    df_group = int(anova.loc["C(g)", "df"])
    ss_group = anova.loc["C(g)", "sum_sq"]
    ss_resid = resid["sum_sq"]
    partial_eta = ss_group / (ss_group + ss_resid) if (ss_group + ss_resid) > 0 else np.nan
    beta_cov = model.params["cov"]
    grand_cov = data["cov"].mean()

    adj_means = []
    for l in levels:
        trt = model.params.get(f"C(g)[T.{l}]", 0.0)
        adj_means.append(model.params["Intercept"] + trt + beta_cov * grand_cov)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "Adjusted mean", "type": "float", "format": ".3f"}],
            [[str(l), int((data["g"] == l).sum()), data.loc[data["g"] == l, "y"].mean(),
              adj]
             for l, adj in zip(levels, adj_means)],
            footnote=f"Adjusted means evaluate each group at the grand-mean covariate ({grand_cov:.2f}).",
        ),
        table(
            "ANCOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["F (group)", f"{f_group:.4f}"],
                ["df group", f"{df_group}"],
                ["df residual", f"{int(resid['df'])}"],
                ["p-value", format_p_value(p_group)],
                [f"Covariate β ({covariate})", f"{beta_cov:.4f}"],
                ["Partial η² (group)", f"{partial_eta:.4f}"],
            ],
            footnote="Type II sums of squares; group effect adjusted for the covariate.",
        ),
    ]
    if p_group < alpha:
        blocks.append(success(
            f"Group effect is significant after adjusting for {covariate} (p < {alpha})."))
    else:
        blocks.append(info(
            f"No significant group effect after adjusting for {covariate} (α = {alpha})."))

    fig = go.Figure()
    colors = ["#4C78A8", "#E45756", "#54A24B", "#F58518", "#B279A2", "#72B7B2"]
    for i, l in enumerate(levels):
        g = data[data["g"] == l]
        c = colors[i % len(colors)]
        fig.add_trace(go.Scatter(x=g["cov"], y=g["y"], mode="markers",
                                 name=str(l), marker=dict(color=c, size=7, opacity=0.7)))
        slope, intercept, *_ = sps.linregress(g["cov"], g["y"])
        x_line = np.linspace(data["cov"].min(), data["cov"].max(), 100)
        fig.add_trace(go.Scatter(x=x_line, y=intercept + slope * x_line,
                                 mode="lines", showlegend=False,
                                 line=dict(color=c, width=2, dash="dash")))
    fig.update_layout(template="plotly_dark", height=440,
                      xaxis_title=covariate, yaxis_title=dv,
                      title=f"{dv} vs {covariate} by {group}")
    blocks.append(figure("Scatter with fitted lines", fig))

    syntax = (f"UNIANOVA {dv} BY {group} WITH {covariate} "
              f"/METHOD=SSTYPE(2) /CRITERIA=ALPHA({alpha}).")
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no }} {group} \text{{ effect after adjustment}} \quad \text{{vs}} \quad "
             rf"H_1: \text{{adjusted }} {group} \text{{ means differ}}"),
        step(2, "Fit the ANCOVA model",
             r"y_{ij} = \mu + \alpha_i + \beta\,(x_{ij} - \bar{x}) + \varepsilon_{ij}"),
        step(3, "Estimated covariate slope and grand mean",
             rf"\hat{{\beta}}_{{{covariate}}} = {beta_cov:.4f}, \quad "
             rf"\bar{{x}}_{{{covariate}}} = {grand_cov:.4f}"),
        step(4, "Sums of squares and F-statistic",
             rf"SS_{{{group}}} = {ss_group:.4f}, \quad SS_{{residual}} = {ss_resid:.4f}, \quad "
             rf"F = {f_group:.4f}"),
        step(5, "Degrees of freedom",
             rf"df_{{{group}}} = {df_group}, \quad df_{{residual}} = {int(resid['df'])}"),
        step(6, "Find the p-value",
             rf"p = P(F_{{{df_group},{int(resid['df'])}}} > {f_group:.4f}) = {p_group:.6f}"),
        step(7, "Effect size (partial eta squared)",
             rf"\eta_p^2 = \frac{{SS_{{{group}}}}}{{SS_{{{group}}}+SS_{{residual}}}} = {partial_eta:.4f}"),
    ]
    if p_group < alpha:
        steps.append(step(8, "Decision",
                          rf"p = {p_group:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(8, "Decision",
                          rf"p = {p_group:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("ancova", "ANCOVA", blocks, dataset_id=dataset_id, syntax=syntax, steps=steps)


def repeated_measures_anova(df, dataset_id, variables, alpha: float = 0.05, **_):
    if not variables or len(variables) < 2:
        raise ValueError("Repeated Measures ANOVA needs at least 2 columns.")
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].dropna()
    n = len(sub)
    k = len(variables)
    if n < 3:
        raise ValueError("Need at least 3 complete subjects.")

    # Classical univariate RM ANOVA (single within factor) — direct sums of
    # squares, equivalent to AnovaRM but O(n·k) instead of O(n²).
    y = sub.to_numpy(dtype=float)
    grand = y.mean()
    ss_total = np.sum((y - grand) ** 2)
    ss_subject = k * np.sum((y.mean(axis=1) - grand) ** 2)
    ss_time = n * np.sum((y.mean(axis=0) - grand) ** 2)
    ss_error = ss_total - ss_subject - ss_time
    df_num = k - 1
    df_den = (n - 1) * (k - 1)
    ms_time = ss_time / df_num
    ms_error = ss_error / df_den if df_den > 0 else np.inf
    f_rm = ms_time / ms_error if ms_error > 0 else np.inf
    p_rm = 1 - sps.f.cdf(f_rm, df_num, df_den) if np.isfinite(f_rm) else 0.0
    partial_eta = ss_time / (ss_time + ss_error) if (ss_time + ss_error) > 0 else np.nan

    means = sub.mean(axis=0).to_numpy()
    blocks = [
        table(
            "Condition Statistics",
            [{"name": "Condition", "type": "str"}, {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[c, means[i], sub[c].std(ddof=1)] for i, c in enumerate(variables)],
        ),
        table(
            "Repeated Measures ANOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["F", f"{f_rm:.4f}"],
                ["df", f"{df_num}, {df_den}"],
                ["p-value", format_p_value(p_rm)],
                ["Partial η²", f"{partial_eta:.4f}"],
            ],
            footnote=f"n = {n} subjects × {k} conditions. Univariate approach; no Greenhouse-Geisser correction is applied.",
        ),
    ]
    if p_rm < alpha:
        blocks.append(success(f"Conditions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among conditions (α = {alpha})."))
    blocks.append(info(
        "Follow up with 'Post-hoc Tests (Repeated Measures)' in the Analyze menu "
        "to locate which conditions differ."
    ))

    fig = go.Figure()
    n_traces = min(n, 120)
    for i in range(n_traces):
        fig.add_trace(go.Scatter(
            x=variables, y=sub.iloc[i].to_numpy(), mode="lines+markers",
            showlegend=False, line=dict(color="rgba(150,150,150,0.3)", width=1),
            marker=dict(size=3),
        ))
    fig.add_trace(go.Scatter(
        x=variables, y=means, mode="lines+markers", name="Mean trend",
        line=dict(color="#E45756", width=3),
        marker=dict(color="#E45756", size=10),
    ))
    title = f"Subject trajectories (n={n})" + (f" — first {n_traces} shown" if n > n_traces else "")
    fig.update_layout(template="plotly_dark", height=440, title=title)
    blocks.append(figure("Profile plot", fig))

    syntax = (f"GLM {' '.join(variables)} /WSFACTOR=time {k} Repeated "
              f"/CRITERIA=ALPHA({alpha}).")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \cdots = \mu_k \quad \text{vs} \quad H_1: \text{at least one condition mean differs}"),
        step(2, "Partition the sums of squares",
             rf"SS_{{time}} = {ss_time:.4f}, \quad SS_{{subject}} = {ss_subject:.4f}, "
             rf"\quad SS_{{error}} = {ss_error:.4f}"),
        step(3, "Degrees of freedom",
             rf"df_{{time}} = k - 1 = {df_num}, \quad df_{{error}} = (n-1)(k-1) = {df_den}"),
        step(4, "Mean squares and F-statistic",
             rf"MS_{{time}} = {ms_time:.4f}, \quad MS_{{error}} = {ms_error:.4f}, "
             rf"\quad F = \frac{{MS_{{time}}}}{{MS_{{error}}}} = {f_rm:.4f}"),
        step(5, "Find the p-value",
             rf"p = P(F_{{{df_num},{df_den}}} > {f_rm:.4f}) = {p_rm:.6f}"),
    ]
    if p_rm < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_rm:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_rm:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (partial eta squared)",
                      rf"\eta_p^2 = \frac{{SS_{{time}}}}{{SS_{{time}} + SS_{{error}}}} = {partial_eta:.4f}"))
    return result("repeated_measures_anova", "Repeated Measures ANOVA", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# MIXED ANOVA (Between × Within)
# =========================

def mixed_anova(df, dataset_id, dv, between, within_vars, alpha: float = 0.05, **_):
    if not within_vars or len(within_vars) < 2:
        raise ValueError("Mixed ANOVA needs at least 2 within-subject columns.")
    for col in [dv, between, *within_vars]:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")

    sub = df[[dv, between, *within_vars]].dropna()
    levels = sub[between].unique().tolist()
    if len(levels) < 2:
        raise ValueError("Between factor needs at least 2 levels.")
    n_groups = len(levels)
    k = len(within_vars)

    # Compute ANOVA table using classical decomposition
    # Between-subjects factor
    group_means = {}
    for lev in levels:
        mask = sub[between] == lev
        group_means[lev] = sub.loc[mask, within_vars].to_numpy(dtype=float)

    grand = sub[dv].mean()
    all_data = sub[within_vars].to_numpy(dtype=float)
    n_total = len(sub)
    n_per_group = {lev: int((sub[between] == lev).sum()) for lev in levels}

    # Within-subjects means
    within_means = all_data.mean(axis=0)
    ss_within_factor = n_total * np.sum((within_means - grand) ** 2)

    # Between-subjects means
    between_means = []
    for lev in levels:
        between_means.append(group_means[lev].mean())
    between_means = np.array(between_means)
    ss_between_factor = sum(n_per_group[lev] * (between_means[i] - grand) ** 2
                           for i, lev in enumerate(levels))

    # Subject nesting within groups
    ss_subjects = sum(
        k * np.sum((group_means[lev].mean(axis=1) - between_means[i]) ** 2)
        for i, lev in enumerate(levels))
    df_subjects = n_total - n_groups

    # Interaction
    ss_total = np.sum((all_data - grand) ** 2)
    ss_error_within = ss_total - ss_between_factor - ss_within_factor - ss_subjects
    df_error_within = (n_total - n_groups) * (k - 1)

    ms_between = ss_between_factor / (n_groups - 1)
    ms_within = ss_within_factor / (k - 1)
    ms_interaction = ss_error_within / df_error_within if df_error_within > 0 else np.inf
    ms_subjects = ss_subjects / df_subjects if df_subjects > 0 else np.inf

    f_between = ms_between / ms_subjects if ms_subjects > 0 else np.inf
    f_within = ms_within / ms_interaction if ms_interaction > 0 else np.inf
    f_interaction = ms_interaction / ms_subjects if ms_subjects > 0 else np.inf

    p_between = 1 - sps.f.cdf(f_between, n_groups - 1, df_subjects) if np.isfinite(f_between) else 0.0
    p_within = 1 - sps.f.cdf(f_within, k - 1, df_error_within) if np.isfinite(f_within) else 0.0
    p_interaction = 1 - sps.f.cdf(f_interaction, (n_groups - 1) * (k - 1), df_subjects) if np.isfinite(f_interaction) else 0.0

    eta2_between = ss_between_factor / (ss_between_factor + ss_subjects) if (ss_between_factor + ss_subjects) > 0 else np.nan
    eta2_within = ss_within_factor / (ss_within_factor + ss_error_within) if (ss_within_factor + ss_error_within) > 0 else np.nan

    # Group × time means for profile plot
    profile_data = {}
    for lev in levels:
        mask = sub[between] == lev
        profile_data[lev] = sub.loc[mask, within_vars].mean(axis=0).to_numpy()

    blocks = [
        table("Mixed ANOVA",
              [{"name": "Source", "type": "str"}, {"name": "SS", "type": "float", "format": ".4f"},
               {"name": "df", "type": "float", "format": ".0f"},
               {"name": "MS", "type": "float", "format": ".4f"},
               {"name": "F", "type": "float", "format": ".3f"},
               {"name": "p-value", "type": "str"},
               {"name": "η²", "type": "float", "format": ".4f"}],
              [
                  [f"{between} (between)", ss_between_factor, n_groups - 1, ms_between, f_between, format_p_value(p_between), eta2_between],
                  [f"{', '.join(within_vars)} (within)", ss_within_factor, k - 1, ms_within, f_within, format_p_value(p_within), eta2_within],
                  [f"Interaction", ss_error_within, (n_groups - 1) * (k - 1), ms_interaction, f_interaction, format_p_value(p_interaction), np.nan],
                  ["Subjects (nested)", ss_subjects, df_subjects, ms_subjects, np.nan, "—", np.nan],
              ],
              footnote=f"n = {n_total} total, {n_groups} groups, {k} within-subjects levels."),
    ]

    if p_between < alpha:
        blocks.append(success(f"Significant between-subjects effect of '{between}' (p = {format_p_value(p_between)})."))
    if p_within < alpha:
        blocks.append(success(f"Significant within-subjects effect (p = {format_p_value(p_within)})."))
    if p_interaction < alpha:
        blocks.append(warning(f"Significant interaction effect (p = {format_p_value(p_interaction)}). "
                              "The effect of the within factor depends on the between factor."))

    fig = go.Figure()
    colors = px.colors.qualitative.Plotly
    for i, lev in enumerate(levels):
        fig.add_trace(go.Scatter(
            x=within_vars, y=profile_data[lev], mode="lines+markers",
            name=str(lev), line=dict(color=colors[i % len(colors)], width=2.5),
            marker=dict(size=8)))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="Within-subjects factor",
                      yaxis_title="Mean",
                      title=f"Interaction Plot ({between} × within)")
    blocks.append(figure("Profile plot", fig))

    syntax = (f"GLM {dv} BY {between} /WSFACTOR=within {k} Repeated "
              f"/METHOD=SSTYPE(3) /CRITERIA=ALPHA({alpha}).")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no between effect, no within effect, and no interaction} "
             r"\quad \text{vs} \quad H_1: \text{at least one effect exists}"),
        step(2, "Group and within-factor means",
             subresult="; ".join(f"{str(lev)}: {between_means[i]:.3f}"
                                 for i, lev in enumerate(levels))
             + " | within: " + ", ".join(f"{v}={within_means[j]:.3f}"
                                         for j, v in enumerate(within_vars))),
        step(3, "Partition the sums of squares",
             rf"SS_B = {ss_between_factor:.4f}, \quad SS_W = {ss_within_factor:.4f}, \quad "
             rf"SS_{{subj}} = {ss_subjects:.4f}, \quad SS_I = {ss_error_within:.4f}"),
        step(4, "Degrees of freedom",
             rf"df_B = {n_groups - 1}, \quad df_W = {k - 1}, \quad "
             rf"df_{{subj}} = {df_subjects}, \quad df_I = {df_error_within}"),
        step(5, "Mean squares and F-statistics",
             rf"MS_B = {ms_between:.4f}, \; MS_W = {ms_within:.4f}, \; "
             rf"MS_{{subj}} = {ms_subjects:.4f}, \; MS_I = {ms_interaction:.4f}"),
        step(6, "Effect tests", table={
            "columns": ["Source", "F", "df", "p-value"],
            "data": [
                [f"{between} (between)", f"{f_between:.4f}", f"{n_groups - 1}",
                 f"{p_between:.6f}"],
                [f"{', '.join(within_vars)} (within)", f"{f_within:.4f}", f"{k - 1}",
                 f"{p_within:.6f}"],
                ["Interaction", f"{f_interaction:.4f}",
                 f"{(n_groups - 1) * (k - 1)}", f"{p_interaction:.6f}"],
            ],
        }),
    ]
    sig = []
    if p_between < alpha:
        sig.append(f"{between} (between)")
    if p_within < alpha:
        sig.append("within factor")
    if p_interaction < alpha:
        sig.append("interaction")
    if sig:
        steps.append(step(7, "Decision",
                          rf"\text{{Significant effects }} (p < {alpha}): "
                          rf"\text{{{', '.join(sig)}}}."))
    else:
        steps.append(step(7, "Decision",
                          rf"\text{{No significant effects }} (\alpha = {alpha})."))
    steps.append(step(8, "Effect sizes (eta squared)",
                      rf"\eta^2_B = {eta2_between:.4f}, \quad \eta^2_W = {eta2_within:.4f}"))
    return result("mixed_anova", "Mixed ANOVA (Between × Within)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def manova(df, dataset_id, variables, group, alpha: float = 0.05, **_):
    if not variables or len(variables) < 2:
        raise ValueError("MANOVA needs at least 2 dependent variables.")
    for col in variables + [group]:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables + [group]].dropna()
    levels = sub[group].unique().tolist()
    if len(levels) < 2:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 levels.")
    groups = [sub[sub[group] == l][variables].to_numpy(dtype=float) for l in levels]
    groups = [g for g in groups if len(g) > 1]
    if len(groups) < 2:
        raise ValueError("Each group needs at least 2 complete observations.")
    ns = [len(g) for g in groups]
    n_total = sum(ns)
    p = len(variables)

    y_all = np.vstack(groups)
    grand = np.mean(y_all, axis=0)
    H = sum(ns[i] * np.outer(np.mean(g, axis=0) - grand, np.mean(g, axis=0) - grand)
            for i, g in enumerate(groups))
    E = sum((ns[i] - 1) * np.cov(g, rowvar=False) for i, g in enumerate(groups))
    try:
        wilks = np.linalg.det(E) / np.linalg.det(E + H)
    except np.linalg.LinAlgError:
        raise ValueError("Covariance matrix is singular; try fewer variables or more rows.")

    df1 = p
    df2 = n_total - p - 1
    f_approx = ((1 - wilks) / wilks) * (df2 / df1) if wilks > 0 else np.inf
    p_val = 1 - sps.f.cdf(f_approx, df1, df2) if np.isfinite(f_approx) else 0.0

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Variable", "type": "str"},
             *[{"name": str(l), "type": "float", "format": ".3f"} for l in levels]],
            [[v] + [np.mean(g[:, i]) for g in groups] for i, v in enumerate(variables)],
        ),
        table(
            "MANOVA (Wilks' Lambda)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Wilks' Λ", f"{wilks:.4f}"],
                ["F-approx", f"{f_approx:.4f}"],
                ["df", f"{df1}, {df2}"],
                ["p-value", format_p_value(p_val)],
                ["Dependent variables", f"{p}"],
                ["Groups", f"{len(groups)}"],
            ],
            footnote="Rao's F approximation from Wilks' Λ.",
        ),
    ]
    if p_val < alpha:
        blocks.append(success(f"Group mean vectors differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among mean vectors (α = {alpha})."))

    colors = ["#4C78A8", "#E45756", "#54A24B", "#F58518", "#B279A2", "#72B7B2"]
    fig = go.Figure()
    for i, (g, l) in enumerate(zip(groups, levels)):
        c = colors[i % len(colors)]
        fig.add_trace(go.Scatter(x=g[:, 0], y=g[:, 1], mode="markers",
                                 name=str(l), marker=dict(color=c, size=6, opacity=0.55)))
        fig.add_trace(go.Scatter(x=[g[:, 0].mean()], y=[g[:, 1].mean()],
                                 mode="markers", showlegend=False,
                                 marker=dict(color=c, size=15, symbol="x")))
    fig.update_layout(template="plotly_dark", height=440,
                      xaxis_title=variables[0], yaxis_title=variables[1],
                      title=f"First two dependent variables by {group}")
    blocks.append(figure("Scatter of first two DVs", fig))

    syntax = (f"GLM {' '.join(variables)} BY {group} "
              f"/METHOD=SSTYPE(3) /CRITERIA=ALPHA({alpha}).")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \boldsymbol{\mu}_1 = \cdots = \boldsymbol{\mu}_k \quad \text{vs} \quad "
             r"H_1: \text{at least one mean vector differs}"),
        step(2, "Between- and within-group matrices",
             rf"\mathbf{{H}} \text{{ (hypothesis)}}, \quad \mathbf{{E}} \text{{ (error)}} "
             rf"\quad p = {p}, \; k = {len(groups)}, \; N = {n_total}"),
        step(3, "Wilks' Lambda",
             rf"\Lambda = \frac{{|\mathbf{{E}}|}}{{|\mathbf{{E}}+\mathbf{{H}}|}} = {wilks:.4f}"),
        step(4, "Rao's F approximation",
             rf"F = \frac{{1-\Lambda}}{{\Lambda}} \cdot \frac{{df_2}}{{df_1}} = {f_approx:.4f}"),
        step(5, "Degrees of freedom",
             rf"df_1 = p = {df1}, \quad df_2 = N-p-1 = {df2}"),
        step(6, "Find the p-value",
             rf"p = P(F_{{{df1},{df2}}} > {f_approx:.4f}) = {p_val:.6f}"),
    ]
    if p_val < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_val:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_val:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("manova", "MANOVA", blocks, dataset_id=dataset_id, syntax=syntax, steps=steps)


def tost_equivalence(df, dataset_id, dv, group, group1=None, group2=None,
                     delta: float = 1.0, alpha: float = 0.05, **_):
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
    if delta <= 0:
        raise ValueError("Equivalence bound Δ must be positive.")
    g1_name, g2_name = str(g1_val), str(g2_val)

    n1, n2 = len(g1), len(g2)
    m1, m2 = np.mean(g1), np.mean(g2)
    s1, s2 = np.std(g1, ddof=1), np.std(g2, ddof=1)
    sp = np.sqrt(((n1 - 1) * s1**2 + (n2 - 1) * s2**2) / (n1 + n2 - 2))
    se = sp * np.sqrt(1 / n1 + 1 / n2)
    diff = m1 - m2
    df_t = n1 + n2 - 2

    t_lower = (diff + delta) / se
    t_upper = (diff - delta) / se
    p_lower = sps.t.cdf(t_lower, df_t)
    p_upper = 1 - sps.t.cdf(t_upper, df_t)
    p_tost = max(p_lower, p_upper)

    t_crit = sps.t.ppf(0.95, df_t)
    ci_low, ci_high = diff - t_crit * se, diff + t_crit * se
    within_bounds = ci_low >= -delta and ci_high <= delta

    t_ref, p_ref = sps.ttest_ind(g1, g2)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[g1_name, n1, m1, s1], [g2_name, n2, m2, s2]],
        ),
        table(
            "TOST Equivalence Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference", f"{diff:.4f}"],
                ["SE of difference", f"{se:.4f}"],
                ["Equivalence bound (±Δ)", f"{delta:g}"],
                ["t lower", f"{t_lower:.4f}"],
                ["p lower", f"{p_lower:.4f}"],
                ["t upper", f"{t_upper:.4f}"],
                ["p upper", f"{p_upper:.4f}"],
                ["TOST p-value", format_p_value(p_tost)],
                ["90% CI", f"[{ci_low:.4f}, {ci_high:.4f}]"],
                ["Reference t-test p", format_p_value(p_ref)],
            ],
            footnote="TOST: equivalence concluded when the 90% CI falls entirely within [−Δ, Δ] (TOST p < 0.05).",
        ),
    ]
    if within_bounds:
        blocks.append(success(
            f"The 90% CI [{ci_low:.3f}, {ci_high:.3f}] falls entirely within "
            f"[−{delta:g}, {delta:g}] → equivalence concluded."))
    else:
        blocks.append(warning(
            f"The 90% CI [{ci_low:.3f}, {ci_high:.3f}] extends outside "
            f"[−{delta:g}, {delta:g}] → cannot conclude equivalence."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[diff], y=[0], mode="markers",
                             marker=dict(size=12, color="#4C78A8"), name="Mean difference"))
    fig.add_vline(x=-delta, line_dash="dash", line_color="#21c354",
                  annotation_text=f"−Δ = {delta:g}")
    fig.add_vline(x=delta, line_dash="dash", line_color="#21c354",
                  annotation_text=f"+Δ = {delta:g}")
    fig.add_vrect(x0=ci_low, x1=ci_high, fillcolor="rgba(0,255,0,0.1)", line_width=0,
                  annotation_text="90% CI")
    fig.add_vline(x=0, line_color="gray", opacity=0.4)
    fig.update_layout(template="plotly_dark", height=320, xaxis_title="Mean difference",
                      title="Equivalence bounds and 90% CI", margin=dict(t=40, b=10))
    blocks.append(figure("Equivalence plot", fig))

    syntax = (f"T-TEST GROUPS={group}({g1_val} {g2_val}) /VARIABLES={dv} "
              f"/CRITERIA=CI(90) /TOST=({-delta:g},{delta:g}).")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: |\mu_1 - \mu_2| \geq \Delta \quad \text{vs} \quad H_1: |\mu_1 - \mu_2| < \Delta"),
        step(2, "Pooled SD and standard error",
             rf"s_p = \sqrt{{\frac{{(n_1-1)s_1^2+(n_2-1)s_2^2}}{{n_1+n_2-2}}}} = {sp:.4f}, \quad "
             rf"SE = s_p\sqrt{{\frac{{1}}{{n_1}}+\frac{{1}}{{n_2}}}} = {se:.4f}"),
        step(3, "Observed difference and bound",
             rf"\bar{{x}}_1 - \bar{{x}}_2 = {diff:.4f}, \quad \Delta = {delta:g}"),
        step(4, "Compute the two one-sided t-statistics",
             rf"t_L = \frac{{(\bar{{x}}_1-\bar{{x}}_2)+\Delta}}{{SE}} = {t_lower:.4f}, \quad "
             rf"t_U = \frac{{(\bar{{x}}_1-\bar{{x}}_2)-\Delta}}{{SE}} = {t_upper:.4f}"),
        step(5, "One-sided p-values and TOST p-value",
             rf"p_L = {p_lower:.6f}, \quad p_U = {p_upper:.6f}, \quad "
             rf"p_{{TOST}} = \max(p_L, p_U) = {p_tost:.6f}"),
        step(6, "90% confidence interval",
             rf"CI_{{90}} = (\bar{{x}}_1-\bar{{x}}_2) \pm t_{{0.95,{df_t}}}\,SE = [{ci_low:.4f}, {ci_high:.4f}]"),
    ]
    if within_bounds:
        steps.append(step(7, "Decision",
                          rf"CI_{{90}} \subset [-\Delta, \Delta] \rightarrow \text{{conclude equivalence}}."))
    else:
        steps.append(step(7, "Decision",
                          rf"CI_{{90}} \not\subset [-\Delta, \Delta] \rightarrow \text{{cannot conclude equivalence}}."))
    return result("tost_equivalence", "Equivalence Test (TOST)", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def yuen_ttest(df, dataset_id, dv, group, group1=None, group2=None,
               trim: float = 0.2, alpha: float = 0.05, **_):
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
    g1_name, g2_name = str(g1_val), str(g2_val)

    n1, n2 = len(g1), len(g2)
    n1t, n2t = int(np.floor(n1 * trim)), int(np.floor(n2 * trim))
    x_sorted, y_sorted = np.sort(g1), np.sort(g2)
    x_trimmed = x_sorted[n1t:-n1t] if n1t > 0 else x_sorted
    y_trimmed = y_sorted[n2t:-n2t] if n2t > 0 else y_sorted
    h1, h2 = len(x_trimmed), len(y_trimmed)
    if h1 < 2 or h2 < 2:
        raise ValueError("Trim proportion too large; each group needs ≥ 2 retained observations.")
    tx, ty = np.mean(x_trimmed), np.mean(y_trimmed)

    x_winsor = x_sorted.copy()
    y_winsor = y_sorted.copy()
    if n1t > 0:
        x_winsor[:n1t] = x_sorted[n1t]
        x_winsor[-n1t:] = x_sorted[-n1t - 1]
    if n2t > 0:
        y_winsor[:n2t] = y_sorted[n2t]
        y_winsor[-n2t:] = y_sorted[-n2t - 1]
    sw1_sq, sw2_sq = np.var(x_winsor, ddof=1), np.var(y_winsor, ddof=1)
    d1 = (n1 - 1) * sw1_sq / (h1 * (h1 - 1))
    d2 = (n2 - 1) * sw2_sq / (h2 * (h2 - 1))
    se = np.sqrt(d1 + d2)
    t_yuen = (tx - ty) / se if se > 0 else 0.0
    num = (d1 + d2) ** 2
    den = d1**2 / (h1 - 1) + d2**2 / (h2 - 1)
    df_y = num / den if den > 0 else 1.0
    p_y = 2 * (1 - sps.t.cdf(abs(t_yuen), df_y)) if df_y > 0 else 1.0

    blocks = [
        table(
            "Trimmed Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Trimmed n", "type": "int"},
             {"name": "Trimmed mean", "type": "float", "format": ".3f"}],
            [[g1_name, n1, h1, tx], [g2_name, n2, h2, ty]],
        ),
        table(
            "Yuen's Trimmed t-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["t (Yuen)", f"{t_yuen:.4f}"],
                ["df", f"{df_y:.2f}"],
                ["p-value", format_p_value(p_y)],
                ["Trim proportion (per tail)", f"{trim:.0%}"],
                ["Difference of trimmed means", f"{tx - ty:.4f}"],
            ],
            footnote="Winsorized variance with Welch-type df. Robust to outliers in the trimmed tails.",
        ),
    ]
    if p_y < alpha:
        blocks.append(success(f"Trimmed means differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between trimmed means (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=g1, name=g1_name, boxmean=True, marker_color="#4C78A8"))
    fig.add_trace(go.Box(y=g2, name=g2_name, boxmean=True, marker_color="#F58518"))
    fig.add_hline(y=tx, line_dash="dash", line_color="#4C78A8",
                  annotation_text=f"Trimmed mean {g1_name} = {tx:.2f}")
    fig.add_hline(y=ty, line_dash="dash", line_color="#F58518",
                  annotation_text=f"Trimmed mean {g2_name} = {ty:.2f}")
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title="Group distributions with trimmed means")
    blocks.append(figure("Boxplots", fig))

    syntax = f"T-TEST GROUPS={group}({g1_val} {g2_val}) /VARIABLES={dv} /TRIM={trim:g}."
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_t = \mu_t' \quad \text{vs} \quad H_1: \mu_t \neq \mu_t'",
             subresult=f"Where \u03bc_t is the population trimmed mean (trim = {trim:.0%} per tail)."),
        step(2, "Trimmed means",
             rf"\bar{{x}}_t = {tx:.4f}, \quad \bar{{y}}_t = {ty:.4f} \quad "
             rf"(\text{{retained }} h_1 = {h1}, \; h_2 = {h2})"),
        step(3, "Winsorized variances",
             rf"s_{{w1}}^2 = {sw1_sq:.4f}, \quad s_{{w2}}^2 = {sw2_sq:.4f}"),
        step(4, "Yuen standard error",
             rf"d_1 = \frac{{(n_1-1)s_{{w1}}^2}}{{h_1(h_1-1)}} = {d1:.4f}, \quad "
             rf"d_2 = \frac{{(n_2-1)s_{{w2}}^2}}{{h_2(h_2-1)}} = {d2:.4f}, \quad "
             rf"SE = \sqrt{{d_1+d_2}} = {se:.4f}"),
        step(5, "Calculate the t-statistic",
             rf"t = \frac{{\bar{{x}}_t - \bar{{y}}_t}}{{SE}} = \frac{{{tx:.4f} - {ty:.4f}}}{{{se:.4f}}} = {t_yuen:.4f}"),
        step(6, "Degrees of freedom",
             rf"df = \frac{{(d_1+d_2)^2}}{{\frac{{d_1^2}}{{h_1-1}} + \frac{{d_2^2}}{{h_2-1}}}} = {df_y:.2f}"),
        step(7, "Find the p-value",
             rf"p = 2 \times P(T_{{{df_y:.2f}}} > |{t_yuen:.4f}|) = {p_y:.6f}"),
    ]
    if p_y < alpha:
        steps.append(step(8, "Decision",
                          rf"p = {p_y:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(8, "Decision",
                          rf"p = {p_y:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("yuen_ttest", "Yuen's Trimmed t-test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


def hotelling_t2(df, dataset_id, variables, group, group1=None, group2=None,
                 alpha: float = 0.05, **_):
    if not variables or len(variables) < 2:
        raise ValueError("Hotelling's T² needs at least 2 dependent variables.")
    for col in variables + [group]:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables + [group]].dropna()
    levels = sub[group].unique().tolist()
    g1_val = group1 if group1 in levels else (levels[0] if levels else None)
    g2_val = group2 if (group2 in levels and group2 != g1_val) else next(
        (l for l in levels if l != g1_val), None)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    g1 = sub[sub[group] == g1_val][variables].to_numpy(dtype=float)
    g2 = sub[sub[group] == g2_val][variables].to_numpy(dtype=float)
    n1, n2 = len(g1), len(g2)
    p = len(variables)
    if n1 < 3 or n2 < 3:
        raise ValueError("Each group needs at least 3 complete observations.")
    g1_name, g2_name = str(g1_val), str(g2_val)

    mean1, mean2 = g1.mean(axis=0), g2.mean(axis=0)
    diff = mean1 - mean2
    S1, S2 = np.cov(g1, rowvar=False), np.cov(g2, rowvar=False)
    Sp = ((n1 - 1) * S1 + (n2 - 1) * S2) / (n1 + n2 - 2)
    try:
        Sp_inv = np.linalg.inv(Sp)
    except np.linalg.LinAlgError:
        raise ValueError("Pooled covariance matrix is singular; try fewer variables or more rows.")
    T2 = (n1 * n2 / (n1 + n2)) * diff @ Sp_inv @ diff
    f_stat = (n1 + n2 - p - 1) / (p * (n1 + n2 - 2)) * T2
    p_val = 1 - sps.f.cdf(f_stat, p, n1 + n2 - p - 1)

    blocks = [
        table(
            "Group Means",
            [{"name": "Variable", "type": "str"},
             {"name": g1_name, "type": "float", "format": ".3f"},
             {"name": g2_name, "type": "float", "format": ".3f"}],
            [[v, mean1[i], mean2[i]] for i, v in enumerate(variables)],
        ),
        table(
            "Hotelling's T-Squared",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["T²", f"{T2:.4f}"],
                ["F-approx", f"{f_stat:.4f}"],
                ["df", f"{p}, {n1 + n2 - p - 1}"],
                ["p-value", format_p_value(p_val)],
            ],
            footnote="Exact transformation of T² to the F-distribution for two groups.",
        ),
    ]
    if p_val < alpha:
        blocks.append(success(f"Mean vectors differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between mean vectors (α = {alpha})."))

    fig = go.Figure()
    for g, name, c in ((g1, g1_name, "#4C78A8"), (g2, g2_name, "#E45756")):
        fig.add_trace(go.Scatter(x=g[:, 0], y=g[:, 1], mode="markers", name=name,
                                 marker=dict(color=c, size=6, opacity=0.6)))
        fig.add_trace(go.Scatter(x=[g[:, 0].mean()], y=[g[:, 1].mean()],
                                 mode="markers", showlegend=False,
                                 marker=dict(color=c, size=14, symbol="x")))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=variables[0], yaxis_title=variables[1],
                      title="First two variables with group means")
    blocks.append(figure("Scatter", fig))

    syntax = (f"GLM {' '.join(variables)} BY {group} "
              f"/METHOD=HOTELLING /CRITERIA=ALPHA({alpha}).")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \boldsymbol{\mu}_1 = \boldsymbol{\mu}_2 \quad \text{vs} \quad "
             r"H_1: \boldsymbol{\mu}_1 \neq \boldsymbol{\mu}_2"),
        step(2, "Mean difference vector",
             subresult="; ".join(f"{v}: {mean1[i] - mean2[i]:.4f}"
                                 for i, v in enumerate(variables))),
        step(3, "Hotelling's T-squared statistic",
             rf"T^2 = \frac{{n_1 n_2}}{{n_1+n_2}}"
             rf"(\bar{{\mathbf{{x}}}}_1-\bar{{\mathbf{{x}}}}_2)^\top S_p^{{-1}}"
             rf"(\bar{{\mathbf{{x}}}}_1-\bar{{\mathbf{{x}}}}_2) = {T2:.4f}"),
        step(4, "Transform to the F-statistic",
             rf"F = \frac{{n_1+n_2-p-1}}{{p\,(n_1+n_2-2)}}\,T^2 = {f_stat:.4f}"),
        step(5, "Degrees of freedom",
             rf"df_1 = p = {p}, \quad df_2 = n_1+n_2-p-1 = {n1+n2-p-1}"),
        step(6, "Find the p-value",
             rf"p = P(F_{{{p},{n1+n2-p-1}}} > {f_stat:.4f}) = {p_val:.6f}"),
    ]
    if p_val < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_val:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_val:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("hotelling_t2", "Hotelling's T-Squared", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# PREDICTION INTERVALS
# =========================

def prediction_interval(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    import statsmodels.api as sm

    for col in (dv, predictor):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, predictor]].dropna()
    if len(sub) < 4:
        raise ValueError("Need at least 4 complete observations.")

    x = sub[predictor].to_numpy(dtype=float)
    y = sub[dv].to_numpy(dtype=float)
    X = sm.add_constant(x)
    model = sm.OLS(y, X).fit()
    n = len(x)
    k = 2
    mse = model.mse_resid
    x_mean = np.mean(x)
    ss_x = np.sum((x - x_mean) ** 2)
    t_crit = sps.t.ppf(1 - alpha / 2, model.df_resid)

    # At observed data points
    y_pred = model.predict(X)
    se_pred = np.sqrt(mse * (1 + 1 / n + (x - x_mean) ** 2 / ss_x)) if ss_x > 0 else np.full(n, np.sqrt(mse * (1 + 1 / n)))
    pi_low = y_pred - t_crit * se_pred
    pi_high = y_pred + t_crit * se_pred

    # Summary table
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0

    blocks = [
        table("Regression Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [
                  ["n", f"{n}"],
                  ["R²", f"{r2:.4f}"],
                  ["RMSE", f"{np.sqrt(mse):.4f}"],
                  ["Mean PI width", f"{np.mean(pi_high - pi_low):.4f}"],
                  ["Confidence level", f"{(1 - alpha):.0%}"],
              ]),
        table("Prediction Intervals (first 20 rows)",
              [{"name": "Row", "type": "int"},
               {"name": predictor, "type": "float", "format": ".3f"},
               {"name": "Predicted", "type": "float", "format": ".3f"},
               {"name": "PI Lower", "type": "float", "format": ".3f"},
               {"name": "PI Upper", "type": "float", "format": ".3f"}],
              [[int(i) + 1, x[i], y_pred[i], pi_low[i], pi_high[i]]
               for i in range(min(20, n))]),
    ]

    fig = go.Figure()
    x_sorted = np.argsort(x)
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observed",
                             marker=dict(color="rgba(100,150,255,0.7)", size=7)))
    fig.add_trace(go.Scatter(x=x[x_sorted], y=y_pred[x_sorted], mode="lines",
                             name="Fitted", line=dict(color="#21c354", width=2)))
    fig.add_trace(go.Scatter(
        x=np.concatenate([x[x_sorted], x[x_sorted][::-1]]),
        y=np.concatenate([pi_high[x_sorted], pi_low[x_sorted][::-1]]),
        fill="toself", fillcolor="rgba(33,195,84,0.12)", line=dict(width=0),
        name=f"{(1-alpha):.0%} Prediction Interval"))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=predictor, yaxis_title=dv,
                      title=f"Prediction Interval ({(1-alpha):.0%})")
    blocks.append(figure("Prediction intervals", fig))
    syntax = (f"REGRESSION /VARIABLES={dv} /DEPENDENT={predictor} "
              f"/PREDICTION /CRITERIA=CI({(1-alpha)*100:.0f}).")
    steps = [
        step(1, "Fit the linear regression model",
             r"y_i = \beta_0 + \beta_1 x_i + \varepsilon_i"),
        step(2, "Estimated regression equation",
             rf"\hat{{y}} = {model.params[0]:.4f} + {model.params[1]:.4f}\,x"),
        step(3, "Residual standard error",
             rf"\hat{{\sigma}} = \sqrt{{MSE}} = \sqrt{{{mse:.4f}}} = {np.sqrt(mse):.4f}"),
        step(4, "Critical t value",
             rf"t_{{1-\alpha/2,\,df={int(model.df_resid)}}} = {t_crit:.4f}"),
        step(5, "Prediction interval formula",
             r"PI = \hat{y} \pm t\,\hat{\sigma}\sqrt{1 + \frac{1}{n} + \frac{(x-\bar{x})^2}{SS_x}}"),
        step(6, "Example (first observation)",
             rf"x_1 = {x[0]:.3f}: \; \hat{{y}} = {y_pred[0]:.3f}, \quad "
             rf"PI = [{pi_low[0]:.3f}, {pi_high[0]:.3f}]"),
        step(7, "Coefficient of determination",
             rf"R^2 = 1 - \frac{{SS_{{res}}}}{{SS_{{tot}}}} = {r2:.4f}"),
    ]
    return result("prediction_interval", "Prediction Interval", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)


# =========================
# NON-INFERIORITY TEST
# =========================

def non_inferiority(df, dataset_id, dv, group, group1=None, group2=None,
                    margin: float = 1.0, alpha: float = 0.05, **_):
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
    if margin <= 0:
        raise ValueError("Non-inferiority margin must be positive.")

    g1_name, g2_name = str(g1_val), str(g2_val)
    n1, n2 = len(g1), len(g2)
    m1, m2 = np.mean(g1), np.mean(g2)
    s1, s2 = np.std(g1, ddof=1), np.std(g2, ddof=1)
    sp = np.sqrt(((n1 - 1) * s1**2 + (n2 - 1) * s2**2) / (n1 + n2 - 2))
    se = sp * np.sqrt(1 / n1 + 1 / n2)
    diff = m1 - m2
    df_t = n1 + n2 - 2

    # Non-inferiority: H0: diff ≤ -margin, Ha: diff > -margin
    t_stat = (diff + margin) / se
    p_ni = 1 - sps.t.cdf(t_stat, df_t)

    ci_low = diff - sps.t.ppf(1 - alpha, df_t) * se
    ci_high = diff + sps.t.ppf(1 - alpha, df_t) * se
    is_ni = ci_low > -margin

    t_ref, p_ref = sps.ttest_ind(g1, g2)

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[g1_name, n1, m1, s1], [g2_name, n2, m2, s2]],
        ),
        table(
            "Non-Inferiority Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference", f"{diff:.4f}"],
                ["SE of difference", f"{se:.4f}"],
                ["Non-inferiority margin (−δ)", f"{-margin:g}"],
                ["t-statistic", f"{t_stat:.4f}"],
                ["p-value", format_p_value(p_ni)],
                ["One-sided (1−α) CI", f"[{ci_low:.4f}, {ci_high:.4f}]"],
                ["Conclude non-inferiority?", "Yes" if is_ni else "No"],
                ["Reference t-test p", format_p_value(p_ref)],
            ],
            footnote=(
                f"Non-inferiority: new treatment is not worse than control by more than {margin:g}. "
                "Concluded when the lower bound of the CI exceeds −δ."
            ),
        ),
    ]
    if is_ni:
        blocks.append(success(
            f"The lower bound of the 90% CI ({ci_low:.3f}) exceeds −δ = {-margin:g}. "
            "Non-inferiority is concluded."))
    else:
        blocks.append(warning(
            f"The lower bound of the 90% CI ({ci_low:.3f}) does not exceed −δ = {-margin:g}. "
            "Cannot conclude non-inferiority."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[diff], y=[0], mode="markers",
                             marker=dict(size=12, color="#4C78A8"), name="Mean difference"))
    fig.add_vline(x=-margin, line_dash="dash", line_color="#E45756",
                  annotation_text=f"−δ = {-margin:g}")
    fig.add_vrect(x0=ci_low, x1=ci_high, fillcolor="rgba(0,100,255,0.1)", line_width=0,
                  annotation_text=f"{(1-alpha):.0%} CI")
    fig.add_vline(x=0, line_color="gray", opacity=0.4)
    fig.update_layout(template="plotly_dark", height=320, xaxis_title="Mean difference",
                      title="Non-inferiority bounds and CI", margin=dict(t=40, b=10))
    blocks.append(figure("Non-inferiority plot", fig))

    syntax = (f"T-TEST GROUPS={group}({g1_val} {g2_val}) /VARIABLES={dv} "
              f"/NONINFERIORITY=MARGIN({margin}).")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 - \mu_2 \leq -\delta \quad \text{vs} \quad H_1: \mu_1 - \mu_2 > -\delta"),
        step(2, "Pooled SD and standard error",
             rf"s_p = \sqrt{{\frac{{(n_1-1)s_1^2+(n_2-1)s_2^2}}{{n_1+n_2-2}}}} = {sp:.4f}, \quad "
             rf"SE = s_p\sqrt{{\frac{{1}}{{n_1}}+\frac{{1}}{{n_2}}}} = {se:.4f}"),
        step(3, "Observed difference and margin",
             rf"\bar{{x}}_1 - \bar{{x}}_2 = {diff:.4f}, \quad \delta = {margin:g}"),
        step(4, "Calculate the t-statistic",
             rf"t = \frac{{(\bar{{x}}_1-\bar{{x}}_2)+\delta}}{{SE}} = "
             rf"\frac{{{diff:.4f}+{margin:g}}}{{{se:.4f}}} = {t_stat:.4f}"),
        step(5, "Degrees of freedom",
             rf"df = n_1+n_2-2 = {n1}+{n2}-2 = {df_t}"),
        step(6, "Find the p-value",
             rf"p = P(T_{{{df_t}}} > {t_stat:.4f}) = {p_ni:.6f}"),
        step(7, "One-sided confidence interval",
             rf"CI = (\bar{{x}}_1-\bar{{x}}_2) \pm t_{{1-\alpha,{df_t}}}\,SE = [{ci_low:.4f}, {ci_high:.4f}]"),
    ]
    if is_ni:
        steps.append(step(8, "Decision",
                          rf"CI_{{lower}} = {ci_low:.4f} > -\delta = {-margin:g} \rightarrow \text{{non-inferiority concluded}}."))
    else:
        steps.append(step(8, "Decision",
                          rf"CI_{{lower}} = {ci_low:.4f} \leq -\delta = {-margin:g} \rightarrow \text{{non-inferiority not concluded}}."))
    return result("non_inferiority", "Non-Inferiority Test", blocks,
                  dataset_id=dataset_id, syntax=syntax, steps=steps)

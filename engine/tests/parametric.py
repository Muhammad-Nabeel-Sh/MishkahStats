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

    if group1 is not None:
        g1_val = levels[levels.index(group1)] if group1 in levels else group1
    if group2 is not None:
        g2_val = levels[levels.index(group2)] if group2 in levels else group2

    if group1 is not None and group1 not in levels:
        raise ValueError(f"Group level not found: {group1}")
    if group2 is not None and group2 not in levels:
        raise ValueError(f"Group level not found: {group2}")
    if group1 is None:
        g1_val = levels[0]
    if group2 is None:
        if len(levels) < 2:
            raise ValueError(f"Grouping variable '{group}' has fewer than 2 levels.")
        g2_val = levels[1]
    if len(levels) > 2 and (group1 is None or group2 is None):
        raise ValueError(
            f"Grouping variable '{group}' has {len(levels)} levels; "
            f"specify two: {levels}"
        )
    if g1_val == g2_val:
        raise ValueError("Group 1 and Group 2 must be different levels.")

    g1 = sub[sub[group] == g1_val][dv].to_numpy(dtype=float)
    g2 = sub[sub[group] == g2_val][dv].to_numpy(dtype=float)
    if len(g1) < 2 or len(g2) < 2:
        raise ValueError("Each group needs at least 2 observations.")

    g1_name, g2_name = str(g1_val), str(g2_val)
    s = _ttest_stats(g1, g2, alpha, tails)
    d_abs = abs(s["cohens_d"])

    blocks = [
        info(
            "Both Student's t-test (equal variances assumed) and Welch's t-test "
            "(unequal variances) are shown side-by-side, as in Minitab."
        ),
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
    ]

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

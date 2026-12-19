"""Result builders for the classical tests migrated from Python to R.

Each builder receives the raw R payload (``engine/r_scripts/classical.R``) and
reproduces the *original* Python test's block layout so the UI is unchanged —
only the numbers now come from R's canonical implementation.  Registered through
``r_migration`` (which keeps a Python fallback).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go

from results import (
    anova_table,
    figure,
    format_p_value,
    group_color,
    group_colors,
    info,
    result,
    step,
    success,
    table,
    warning,
    num,
)


def _f(x: Any, nd: int = 4) -> str:
    return num(x, f".{nd}f")


def _cohens_d_label(d: float) -> str:
    ad = abs(d)
    if ad < 0.2:
        return "negligible"
    if ad < 0.5:
        return "small"
    if ad < 0.8:
        return "medium"
    return "large"


def _assemble_independent_ttest(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1 = str(r.get("group1"))
    g2 = str(r.get("group2"))
    d = r.get("cohens_d")
    es_label = _cohens_d_label(d) if d is not None else "—"

    blocks: list[dict[str, Any]] = []
    if r.get("auto_picked"):
        levels = ", ".join(str(x) for x in (r.get("levels") or []))
        blocks.append(info(
            f"Group levels were auto-selected: comparing '{g1}' vs '{g2}' "
            f"(available: {levels})."
        ))
    blocks.append(info(
        "Both Student's t-test (equal variances assumed) and Welch's t-test "
        "(unequal variances) are shown side-by-side, as in Minitab."
    ))
    blocks.extend([
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"},
             {"name": "SE Mean", "type": "float", "format": ".3f"}],
            [[g1, r.get("n1"), r.get("m1"), r.get("sd1"), r.get("se1")],
             [g2, r.get("n2"), r.get("m2"), r.get("sd2"), r.get("se2")]],
        ),
        table(
            "Test Results",
            [{"name": "Metric", "type": "str"},
             {"name": "Student's (equal var)", "type": "str"},
             {"name": "Welch's (unequal var)", "type": "str"}],
            [
                ["Difference (G1 - G2)", _f((r.get("m1") or 0) - (r.get("m2") or 0)),
                 _f((r.get("m1") or 0) - (r.get("m2") or 0))],
                ["SE of Difference", _f(r.get("se_student")), _f(r.get("se_welch"))],
                ["t-statistic", _f(r.get("t_student")), _f(r.get("t_welch"))],
                ["df", _f(r.get("df_student"), 0), _f(r.get("df_welch"), 2)],
                ["p-value", format_p_value(r.get("p_student")),
                 format_p_value(r.get("p_welch"))],
                ["95% CI Lower", _f(r.get("ci_low_student")), _f(r.get("ci_low_welch"))],
                ["95% CI Upper", _f(r.get("ci_high_student")), _f(r.get("ci_high_welch"))],
            ],
        ),
        table(
            "Effect Size & Assumption Check",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Cohen's d (pooled SD)", _f(d, 3)],
                ["Hedges' g (unbiased)", _f(r.get("hedges_g"), 3)],
                ["Effect size interpretation", es_label],
                ["Levene's F", _f(r.get("levene_stat"), 3)],
                ["Levene's p", format_p_value(r.get("levene_p"))],
            ],
            footnote="Levene's test H0: variances are equal. p < α suggests using Welch's t.",
        ),
    ])

    p_s, p_w = r.get("p_student"), r.get("p_welch")
    diff = (r.get("m1") or 0) - (r.get("m2") or 0)
    higher, lower = (g1, g2) if diff > 0 else (g2, g1)
    direction = f"{higher} is on average {abs(diff):.3f} higher than {lower}"
    if p_s is not None and p_w is not None and p_s < alpha and p_w < alpha:
        blocks.append(success(
            f"Both tests agree: significant difference between groups (p < {alpha}). "
            f"{direction} — d = {_f(d, 2)} ({es_label})."))
    elif (p_s is not None and p_s < alpha) or (p_w is not None and p_w < alpha):
        blocks.append(warning(
            f"Tests disagree! Check variance assumptions. Student's p: "
            f"{_f(p_s)}; Welch's p: {_f(p_w)}."))
    else:
        blocks.append(info(f"No significant difference detected by either test (α = {alpha})."))

    v1 = list(r.get("values1") or [])
    v2 = list(r.get("values2") or [])
    if v1 and v2:
        fig = go.Figure()
        fig.add_trace(go.Box(y=v1, name=g1, boxmean="sd", marker_color=group_color(0)))
        fig.add_trace(go.Box(y=v2, name=g2, boxmean="sd", marker_color=group_color(1)))
        fig.update_layout(template="plotly_dark", height=450,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Boxplots: {g1} vs {g2}")
        blocks.append(figure("Boxplots", fig))

    n1, n2 = r.get("n1"), r.get("n2")
    m1, m2 = r.get("m1"), r.get("m2")
    sd1, sd2 = r.get("sd1"), r.get("sd2")
    sp = float(np.sqrt(((n1 - 1) * sd1 ** 2 + (n2 - 1) * sd2 ** 2) / (n1 + n2 - 2)))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 \quad \text{vs} \quad H_1: \mu_1 \neq \mu_2"),
        step(2, "Compute the pooled standard deviation",
             rf"s_p = \sqrt{{\frac{{(n_1-1)s_1^2 + (n_2-1)s_2^2}}{{n_1+n_2-2}}}} = {_f(sp)}"),
        step(3, "Standard error of the difference",
             rf"SE = s_p \sqrt{{\tfrac{{1}}{{n_1}} + \tfrac{{1}}{{n_2}}}} = {_f(r.get('se_student'))}"),
        step(4, "t-statistic",
             rf"t = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{SE}} = {_f(r.get('t_student'))}"),
        step(5, "Degrees of freedom", rf"df = n_1 + n_2 - 2 = {n1} + {n2} - 2 = {r.get('df_student')}"),
        step(6, "p-value",
             rf"{format_p_value(p_s)}"),
        step(7, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p_s is not None and p_s < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(8, "Effect size (Cohen's d)",
             rf"d = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{s_p}} = {_f(d)}"),
    ]
    return result("independent_ttest", "Student's t-test (Independent)", blocks, steps=steps)


def _interpret_cohens_d(d: float) -> str:
    ad = abs(d)
    if ad < 0.2:
        return "Trivial"
    if ad < 0.5:
        return "Small"
    if ad < 0.8:
        return "Medium"
    return "Large"


def _assemble_welch(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1, g2 = str(r.get("group1")), str(r.get("group2"))
    d = r.get("cohens_d")
    ci_pct = int((1 - alpha) * 100)
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[g1, r.get("n1"), r.get("m1"), r.get("sd1")],
             [g2, r.get("n2"), r.get("m2"), r.get("sd2")]],
        ),
        table(
            "Welch's t-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Mean difference", _f(r.get("diff"))],
                [f"{ci_pct}% CI of difference",
                 f"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"],
                ["t-statistic", _f(r.get("t"))],
                ["Welch df", _f(r.get("df"), 2)],
                ["p-value", format_p_value(r.get("p_value"))],
                ["Cohen's d [CI]",
                 f"{_f(d, 3)} [{_f(r.get('cohens_d_low'), 3)}, {_f(r.get('cohens_d_high'), 3)}]"],
                ["Hedges' g (unbiased)", _f(r.get("hedges_g"), 3)],
                ["Interpretation", _interpret_cohens_d(d) if d is not None else "—"],
            ],
            footnote="Welch's t-test does not assume equal variances; df uses the "
                     "Welch-Satterthwaite approximation.",
        ),
    ]
    p = r.get("p_value")
    if p is not None and p < alpha:
        diff = (r.get("m1") or 0) - (r.get("m2") or 0)
        higher, lower = (g1, g2) if diff > 0 else (g2, g1)
        blocks.append(success(
            f"Means differ significantly (p < {alpha}). {higher} is on average "
            f"{abs(diff):.3f} higher than {lower} — d = {_f(d, 2)} "
            f"({_cohens_d_label(d) if d is not None else '—'})."))
    else:
        blocks.append(info(f"No significant difference between means (α = {alpha})."))

    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        fig = go.Figure()
        for vals, name, color in ((v1, g1, "#4C78A8"), (v2, g2, "#E45756")):
            fig.add_trace(go.Violin(y=vals, name=name, box_visible=True,
                                    meanline_visible=True, points=False, marker_color=color))
        fig.update_layout(template="plotly_dark", height=450,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Violin plots: {g1} vs {g2}")
        blocks.append(figure("Violin plots", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 \quad \text{vs} \quad H_1: \mu_1 \neq \mu_2"),
        step(2, "Standard error (unequal variances)",
             rf"SE = \sqrt{{\tfrac{{s_1^2}}{{n_1}} + \tfrac{{s_2^2}}{{n_2}}}}"),
        step(3, "t-statistic", rf"t = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{SE}} = {_f(r.get('t'))}"),
        step(4, "Welch–Satterthwaite df", rf"\nu = {_f(r.get('df'), 2)}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (Cohen's d)", rf"d = {_f(d)}"),
    ]
    return result("welch_ttest", "Welch's t-test (Unequal Variances)", blocks, steps=steps)


def _assemble_one_sample(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    mu = r.get("mu", 0)
    ci_pct = int((1 - alpha) * 100)
    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [["n", str(r.get("n"))], ["Mean", _f(r.get("mean"))], ["SD", _f(r.get("sd"))],
             ["SE Mean", _f(r.get("se"))], ["Test value (μ₀)", f"{mu:g}"]],
        ),
        table(
            "One-Sample t-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["t", _f(r.get("t"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Mean difference", _f((r.get("mean") or 0) - mu)],
             [f"{ci_pct}% CI lower", _f(r.get("ci_low"))],
             [f"{ci_pct}% CI upper", _f(r.get("ci_high"))],
             ["Cohen's d", _f(r.get("cohens_d"), 3)]],
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Mean differs significantly from {mu:g} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference from {mu:g} (α = {alpha})."))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        fig.add_trace(go.Histogram(x=vals, nbinsx=20, marker_color="#4C78A8", opacity=0.8))
        fig.add_vline(x=mu, line_dash="dash", line_color="#E45756",
                      annotation_text=f"μ₀ = {mu:g}")
        fig.add_vline(x=r.get("mean"), line_color="#4C78A8", annotation_text="mean")
        fig.update_layout(template="plotly_dark", height=380,
                          xaxis_title=str(params.get("dv") or "value"),
                          title=f"Distribution of {params.get('dv') or 'value'}")
        blocks.append(figure("Histogram", fig))
    steps = [
        step(1, "State the hypotheses", rf"H_0: \mu = {mu:g} \quad H_1: \mu \neq {mu:g}"),
        step(2, "Standard error", rf"SE = \frac{{s}}{{\sqrt{{n}}}} = {_f(r.get('se'))}"),
        step(3, "t-statistic", rf"t = \frac{{\bar{{x}} - \mu_0}}{{SE}} = {_f(r.get('t'))}"),
        step(4, "Degrees of freedom", rf"df = n - 1 = {r.get('n')} - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (Cohen's d)", rf"d = {_f(r.get('cohens_d'))}"),
    ]
    return result("one_sample_ttest", "One-sample t-test", blocks, steps=steps)


def _assemble_paired(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    dv1, dv2 = str(params.get("dv1")), str(params.get("dv2"))
    ci_pct = int((1 - alpha) * 100)
    blocks = [
        table(
            "Paired Samples Statistics",
            [{"name": "Variable", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[dv1, r.get("n"), r.get("mean1"), r.get("sd1")],
             [dv2, r.get("n"), r.get("mean2"), r.get("sd2")]],
        ),
        table(
            "Paired Samples Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Mean difference", _f(r.get("mean_diff"))],
             ["SD of differences", _f(r.get("sd_diff"))],
             ["SE of differences", _f(r.get("se_diff"))],
             ["t", _f(r.get("t"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             [f"{ci_pct}% CI lower", _f(r.get("ci_low"))],
             [f"{ci_pct}% CI upper", _f(r.get("ci_high"))],
             ["Correlation (r)", _f(r.get("r"), 3)],
             ["Cohen's d (paired)", _f(r.get("cohens_d"), 3)]],
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Significant difference between {dv1} and {dv2} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference between {dv1} and {dv2} (α = {alpha})."))
    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        fig = go.Figure()
        for name, vals in ((dv1, v1), (dv2, v2)):
            fig.add_trace(go.Box(y=vals, name=name, boxmean="sd"))
        fig.update_layout(template="plotly_dark", height=400, title=f"Boxplots: {dv1} vs {dv2}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses", r"H_0: \mu_d = 0 \quad H_1: \mu_d \neq 0"),
        step(2, "Mean and SD of the differences",
             rf"\bar{{d}} = {_f(r.get('mean_diff'))}, \quad s_d = {_f(r.get('sd_diff'))}"),
        step(3, "Standard error", rf"SE = \frac{{s_d}}{{\sqrt{{n}}}} = {_f(r.get('se_diff'))}"),
        step(4, "t-statistic", rf"t = \frac{{\bar{{d}}}}{{SE}} = {_f(r.get('t'))}"),
        step(5, "Degrees of freedom", rf"df = n - 1 = {r.get('n')} - 1 = {r.get('df')}"),
        step(6, "p-value", format_p_value(p)),
        step(7, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(8, "Effect size (Cohen's d_z)", rf"d_z = {_f(r.get('cohens_d'))}"),
    ]
    return result("paired_ttest", "Paired t-test", blocks, steps=steps)


def _assemble_ftest(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1, g2 = str(r.get("group1")), str(r.get("group2"))
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Variance", "type": "float", "format": ".4f"},
             {"name": "SD", "type": "float", "format": ".4f"}],
            [[g1, r.get("n1"), r.get("var1"), r.get("sd1")],
             [g2, r.get("n2"), r.get("var2"), r.get("sd2")]],
        ),
        table(
            "F-Test for Two Variances",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["F-statistic (larger/smaller)", _f(r.get("f"))],
             ["df1", str(r.get("df1"))], ["df2", str(r.get("df2"))],
             ["p-value", format_p_value(r.get("p_value"))]],
            footnote="Two-sided F-test for H₀: σ₁² = σ₂². Highly sensitive to "
                     "non-normality; Levene's test is the robust alternative.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Variances differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference between variances (α = {alpha})."))
    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        fig = go.Figure()
        fig.add_trace(go.Box(y=v1, name=g1, boxmean="sd", marker_color=group_color(0)))
        fig.add_trace(go.Box(y=v2, name=g2, boxmean="sd", marker_color=group_color(1)))
        fig.update_layout(template="plotly_dark", height=420,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Group comparison (variance): {g1} vs {g2}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \sigma_1^2 = \sigma_2^2 \quad H_1: \sigma_1^2 \neq \sigma_2^2"),
        step(2, "Sample variances", rf"s_1^2 = {_f(r.get('var1'))}, \quad s_2^2 = {_f(r.get('var2'))}"),
        step(3, "F-statistic (larger / smaller)", rf"F = {_f(r.get('f'))}"),
        step(4, "Degrees of freedom", rf"df_1 = {r.get('df1')}, \quad df_2 = {r.get('df2')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("f_test_variances", "F-Test for Two Variances", blocks, steps=steps)


def _assemble_ztest(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    mu = r.get("mu", 0)
    ci_pct = int((1 - alpha) * 100)
    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [["n", str(r.get("n"))], ["Sample mean", _f(r.get("mean"))],
             ["Sample SD", _f(r.get("sd"))], ["Known σ", _f(r.get("sigma"))],
             ["Population mean (μ₀)", f"{mu:g}"]],
        ),
        table(
            "One-Sample z-Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Mean difference", _f((r.get("mean") or 0) - mu)],
             ["SE (σ/√n)", _f(r.get("se"))], ["z-statistic", _f(r.get("z"))],
             ["p-value", format_p_value(r.get("p_value"))],
             [f"{ci_pct}% CI lower", _f(r.get("ci_low"))],
             [f"{ci_pct}% CI upper", _f(r.get("ci_high"))]],
            footnote="The z-test assumes the population standard deviation σ is known.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Mean differs significantly from {mu:g} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference from {mu:g} (α = {alpha})."))
    vals = list(r.get("values") or [])
    if vals:
        import math
        m = r.get("mean") or 0.0
        sd = r.get("sd") or 1.0
        lo, hi = min(vals), max(vals)
        xd = np.linspace(lo, hi, 200)
        yv = [math.exp(-((t - m) ** 2) / (2 * sd * sd)) / (sd * math.sqrt(2 * math.pi)) for t in xd]
        fig = go.Figure()
        fig.add_trace(go.Histogram(x=vals, nbinsx=25, histnorm="probability density",
                                   name="Sample", marker=dict(color="rgba(0,123,255,0.5)")))
        fig.add_trace(go.Scatter(x=list(xd), y=yv, mode="lines", name="Normal fit",
                                 line=dict(color="#E45756", width=2)))
        fig.add_vline(x=mu, line_dash="dash", line_color="#21c354", annotation_text=f"μ₀ = {mu:g}")
        fig.add_vline(x=m, line_dash="dot", line_color="#4C78A8", annotation_text="Sample mean")
        fig.update_layout(template="plotly_dark", height=420,
                          xaxis_title=str(params.get("dv") or "value"),
                          title=f"Distribution of {params.get('dv') or 'value'}")
        blocks.append(figure("Histogram", fig))
    steps = [
        step(1, "State the hypotheses", rf"H_0: \mu = {mu:g} \quad H_1: \mu \neq {mu:g}"),
        step(2, "Standard error", rf"SE = \frac{{\sigma}}{{\sqrt{{n}}}} = {_f(r.get('se'))}"),
        step(3, "z-statistic", rf"z = \frac{{\bar{{x}} - \mu_0}}{{SE}} = {_f(r.get('z'))}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("one_sample_z_test", "One-sample z-test", blocks, steps=steps)


def _assemble_anova_one_way(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    lv = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    means = list(r.get("means") or [])
    sds = list(r.get("sds") or [])
    rows = [[str(lv[i]), ns[i], means[i], sds[i],
             (sds[i] / ns[i] ** 0.5 if ns[i] else None)] for i in range(len(lv))]
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"},
             {"name": "SE Mean", "type": "float", "format": ".3f"}],
            rows,
        ),
        anova_table(
            r.get("ss_b"), r.get("ss_w"), r.get("df_b"), r.get("df_w"),
            r.get("f"), r.get("p_value"), r.get("eta2"),
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Significant difference among groups (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among groups (α = {alpha})."))
    tukey = list(r.get("tukey") or [])
    if tukey:
        blocks.append(table(
            "Tukey HSD (95% family-wise)",
            [{"name": "Comparison", "type": "str"},
             {"name": "CI lower", "type": "float", "format": ".3f"},
             {"name": "CI upper", "type": "float", "format": ".3f"},
             {"name": "p adj.", "type": "str"}],
            [[t.get("pair"), t.get("lo"), t.get("hi"), format_p_value(t.get("p"))] for t in tukey],
            footnote="Tukey's HSD adjusted p-values.",
        ))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        for l, g in zip(lv, vals):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
        fig.update_layout(template="plotly_dark", height=420,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Boxplots by {params.get('group') or 'group'}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 = \cdots = \mu_k \quad H_1: \text{at least one mean differs}"),
        step(2, "Group means",
             subresult="; ".join(f"{lv[i]}: {means[i]:.3f}" for i in range(len(lv)))),
        step(3, "Partition the sums of squares",
             rf"SS_B = {_f(r.get('ss_b'))}, \quad SS_W = {_f(r.get('ss_w'))}, \quad SS_T = {_f(r.get('ss_t'))}"),
        step(4, "Degrees of freedom",
             rf"df_B = k - 1 = {r.get('df_b')}, \quad df_W = N - k = {r.get('df_w')}"),
        step(5, "F-statistic", rf"F = \frac{{MS_B}}{{MS_W}} = {_f(r.get('f'))}"),
        step(6, "p-value", format_p_value(p)),
        step(7, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(8, "Effect size (eta squared)", rf"\eta^2 = \frac{{SS_B}}{{SS_T}} = {_f(r.get('eta2'))}"),
    ]
    return result("one_way_anova", "One-way ANOVA", blocks, steps=steps)


def _assemble_welch_anova(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    lv = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    means = list(r.get("means") or [])
    sds = list(r.get("sds") or [])
    vars_ = list(r.get("variances") or [])
    rows = [[str(lv[i]), ns[i], means[i], sds[i], vars_[i] if i < len(vars_) else None]
            for i in range(len(lv))]
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"},
             {"name": "Variance", "type": "float", "format": ".3f"}],
            rows,
        ),
        table(
            "Welch's ANOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["F (Welch)", _f(r.get("f"))], ["df1", str(r.get("df1"))],
             ["df2", _f(r.get("df2"), 2)], ["p-value", format_p_value(r.get("p_value"))]],
            footnote="Welch's ANOVA does not assume equal variances across groups (Welch, 1951).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Group means differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among group means (α = {alpha})."))
    blocks.append(info(
        "Follow up with 'Post-hoc Tests (Between Groups)' to locate which pairs "
        "differ (Games-Howell is appropriate for unequal variances)."))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        for l, g in zip(lv, vals):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
        fig.update_layout(template="plotly_dark", height=420,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Boxplots by {params.get('group') or 'group'}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \cdots = \mu_k \quad H_1: \text{at least one mean differs}"),
        step(2, "Welch F-statistic", rf"F = {_f(r.get('f'))}"),
        step(3, "Degrees of freedom",
             rf"df_1 = k - 1 = {r.get('df1')}, \quad df_2 = {_f(r.get('df2'), 2)}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("welch_anova", "One-way Welch ANOVA", blocks, steps=steps)


def _assemble_two_way(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    fa, fb = str(params.get("factor_a")), str(params.get("factor_b"))
    cells = list(r.get("cells") or [])
    a, b, ab = r.get("a") or {}, r.get("b") or {}, r.get("ab") or {}
    blocks = [
        table(
            "Cell Statistics",
            [{"name": "Cell", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[c.get("label"), c.get("n"), c.get("mean"), c.get("sd")] for c in cells],
        ),
        table(
            "Two-way ANOVA",
            [{"name": "Effect", "type": "str"}, {"name": "F", "type": "float", "format": ".3f"},
             {"name": "df", "type": "int"}, {"name": "p-value", "type": "str"},
             {"name": "η²ₚ", "type": "float", "format": ".3f"},
             {"name": "ω²ₚ", "type": "float", "format": ".3f"}],
            [[fa, a.get("f"), a.get("df"), format_p_value(a.get("p")), a.get("eta_p"), a.get("omega_p")],
             [fb, b.get("f"), b.get("df"), format_p_value(b.get("p")), b.get("eta_p"), b.get("omega_p")],
             [f"{fa} × {fb}", ab.get("f"), ab.get("df"), format_p_value(ab.get("p")),
              ab.get("eta_p"), ab.get("omega_p")]],
            footnote="Type II sums of squares. η²ₚ = partial eta-squared, "
                     "ω²ₚ = partial omega-squared (unbiased).",
        ),
    ]
    sig = [name for name, rr in ((fa, a), (fb, b), (f"{fa} × {fb}", ab))
           if rr.get("p") is not None and rr["p"] < alpha]
    blocks.append(success(f"Significant effects (p < {alpha}): {', '.join(sig)}.")
                  if sig else info(f"No significant main effects or interaction (α = {alpha})."))
    if cells:
        fig = go.Figure()
        for c in cells:
            fig.add_trace(go.Box(y=c.get("values"), name=str(c.get("label")), boxmean="sd"))
        fig.update_layout(template="plotly_dark", height=450,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"{fa} × {fb}")
        blocks.append(figure("Boxplots by cell", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no main effect of either factor and no interaction}"),
        step(2, "Fit the Type II ANOVA model",
             r"y_{ijk} = \mu + \alpha_i + \beta_j + (\alpha\beta)_{ij} + \varepsilon_{ijk}"),
        step(3, "Effect tests", table={
            "columns": ["Effect", "F", "df", "p-value"],
            "data": [[fa, _f(a.get("f")), str(a.get("df")), _f(a.get("p"), 6)],
                     [fb, _f(b.get("f")), str(b.get("df")), _f(b.get("p"), 6)],
                     [f"{fa} × {fb}", _f(ab.get("f")), str(ab.get("df")), _f(ab.get("p"), 6)]],
        }),
        step(4, "Decision",
             subresult=(f"significant: {', '.join(sig)}" if sig
                        else f"no significant effects (α = {alpha})")),
    ]
    return result("two_way_anova", "Two-way ANOVA", blocks, steps=steps)


def _assemble_ancova(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    cov_name = str(params.get("covariate"))
    lv = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    means = list(r.get("means") or [])
    adj = list(r.get("adj_means") or [])
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "Adjusted mean", "type": "float", "format": ".3f"}],
            [[str(lv[i]), ns[i], means[i], adj[i]] for i in range(len(lv))],
            footnote=f"Adjusted means evaluate each group at the grand-mean covariate "
                     f"({_f(r.get('grand_cov'), 2)}).",
        ),
        table(
            "ANCOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["F (group)", _f(r.get("f_group"))], ["df group", str(r.get("df_group"))],
             ["df residual", str(r.get("df_resid"))],
             ["p-value", format_p_value(r.get("p_value"))],
             [f"Covariate β ({cov_name})", _f(r.get("beta_cov"))],
             ["Partial η² (group)", _f(r.get("partial_eta"))]],
            footnote="Type II sums of squares; group effect adjusted for the covariate.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Group effect is significant after adjusting for {cov_name} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant group effect after adjusting for {cov_name} (α = {alpha})."))
    covs = list(r.get("cov") or [])
    ys = list(r.get("y") or [])
    gs = list(r.get("g") or [])
    if covs and ys and gs:
        colors = ["#4C78A8", "#E45756", "#54A24B", "#F58518", "#B279A2", "#72B7B2"]
        fig = go.Figure()
        for i, l in enumerate(lv):
            xs = [covs[k] for k in range(len(covs)) if gs[k] == str(l)]
            yv = [ys[k] for k in range(len(ys)) if gs[k] == str(l)]
            c = colors[i % len(colors)]
            if xs:
                fig.add_trace(go.Scatter(x=xs, y=yv, mode="markers", name=str(l),
                                         marker=dict(color=c, size=7, opacity=0.7)))
                slope, intercept = np.polyfit(xs, yv, 1)
                x_line = np.linspace(min(covs), max(covs), 100)
                fig.add_trace(go.Scatter(x=list(x_line), y=list(intercept + slope * x_line),
                                         mode="lines", showlegend=False,
                                         line=dict(color=c, width=2, dash="dash")))
        fig.update_layout(template="plotly_dark", height=440, xaxis_title=cov_name,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"{params.get('dv')} vs {cov_name} by {params.get('group')}")
        blocks.append(figure("Scatter with fitted lines", fig))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no group effect after adjustment}} \quad H_1: \text{{adjusted means differ}}"),
        step(2, "Fit the ANCOVA model",
             r"y_{ij} = \mu + \alpha_i + \beta\,(x_{ij} - \bar{x}) + \varepsilon_{ij}"),
        step(3, "Covariate slope and grand mean",
             rf"\hat{{\beta}} = {_f(r.get('beta_cov'))}, \quad \bar{{x}} = {_f(r.get('grand_cov'))}"),
        step(4, "Sums of squares and F",
             rf"SS_{{{params.get('group')}}} = {_f(r.get('ss_group'))}, \quad SS_{{resid}} = {_f(r.get('ss_resid'))}, \quad F = {_f(r.get('f_group'))}"),
        step(5, "Degrees of freedom",
             rf"df_{{group}} = {r.get('df_group')}, \quad df_{{resid}} = {r.get('df_resid')}"),
        step(6, "p-value", format_p_value(p)),
        step(7, "Effect size (partial η²)", rf"\eta_p^2 = {_f(r.get('partial_eta'))}"),
        step(8, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("ancova", "ANCOVA", blocks, steps=steps)


def _assemble_rm_anova(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    vars_ = list(r.get("variables") or [])
    means = list(r.get("means") or [])
    sds = list(r.get("sds") or [])
    blocks = [
        table(
            "Condition Statistics",
            [{"name": "Condition", "type": "str"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[vars_[i], means[i], sds[i]] for i in range(len(vars_))],
        ),
        table(
            "Repeated Measures ANOVA",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["F", _f(r.get("f"))], ["df", f"{r.get('df_num')}, {r.get('df_den')}"],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Partial η²", _f(r.get("partial_eta"))]],
            footnote=f"n = {r.get('n')} subjects × {r.get('k')} conditions. "
                     "Univariate approach; no Greenhouse-Geisser correction is applied.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Conditions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among conditions (α = {alpha})."))
    blocks.append(info(
        "Follow up with 'Post-hoc Tests (Repeated Measures)' to locate which "
        "conditions differ."))
    traj = list(r.get("trajectories") or [])
    if traj:
        fig = go.Figure()
        n_traces = min(len(traj), 120)
        for i in range(n_traces):
            fig.add_trace(go.Scatter(x=vars_, y=traj[i], mode="lines+markers",
                                     showlegend=False,
                                     line=dict(color="rgba(150,150,150,0.3)", width=1),
                                     marker=dict(size=3)))
        fig.add_trace(go.Scatter(x=vars_, y=means, mode="lines+markers", name="Mean trend",
                                 line=dict(color="#E45756", width=3),
                                 marker=dict(color="#E45756", size=10)))
        title = f"Subject trajectories (n={r.get('n')})" + (
            f" — first {n_traces} shown" if len(traj) > n_traces else "")
        fig.update_layout(template="plotly_dark", height=440, title=title)
        blocks.append(figure("Profile plot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \cdots = \mu_k \quad H_1: \text{at least one condition mean differs}"),
        step(2, "Partition the sums of squares",
             rf"SS_{{time}} = {_f(r.get('ss_time'))}, \quad SS_{{subject}} = {_f(r.get('ss_subject'))}, \quad SS_{{error}} = {_f(r.get('ss_error'))}"),
        step(3, "Degrees of freedom",
             rf"df_{{time}} = k - 1 = {r.get('df_num')}, \quad df_{{error}} = (n-1)(k-1) = {r.get('df_den')}"),
        step(4, "Mean squares and F",
             rf"MS_{{time}} = {_f(r.get('ms_time'))}, \quad MS_{{error}} = {_f(r.get('ms_error'))}, \quad F = {_f(r.get('f'))}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (partial η²)", rf"\eta_p^2 = {_f(r.get('partial_eta'))}"),
    ]
    return result("repeated_measures_anova", "Repeated Measures ANOVA", blocks, steps=steps)


def _p_rows(r: dict[str, Any]) -> list[list[str]]:
    """p-value rows for a rank test: the p used, how it was computed, and the other one."""
    rows = [["p-value", format_p_value(r.get("p_value"))]]
    if r.get("exact"):
        rows += [["Method", "exact"], ["p-value (normal approx.)", format_p_value(r.get("p_asymptotic"))]]
    else:
        rows.append(["Method", "normal approximation (continuity-corrected)"])
        pe = r.get("p_exact")
        if isinstance(pe, (int, float)) and pe == pe:
            rows.append(["p-value (exact)", format_p_value(pe)])
    return rows


def _exact_note(r: dict[str, Any]) -> list:
    return ([warning("An exact p-value is not available with tied values or zero differences; "
                     "the normal approximation is shown.")] if r.get("exact_unavailable") else [])


def _assemble_mann_whitney(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1, g2 = str(r.get("group1")), str(r.get("group2"))
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean rank", "type": "float", "format": ".2f"}],
            [[g1, r.get("n1"), r.get("median1"), r.get("mean_rank1")],
             [g2, r.get("n2"), r.get("median2"), r.get("mean_rank2")]],
        ),
        table(
            "Mann-Whitney U Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["U", _f(r.get("u"))], *_p_rows(r),
             ["Rank-biserial r", _f(r.get("rank_biserial"), 3)]],
            footnote=("Rank-biserial r = P(group 1 > group 2) − P(group 1 < group 2): positive when group 1 "
                      "tends to be higher (0 = no effect, ±1 = complete separation; same as Cliff's δ)."),
        ),
        *_exact_note(r),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Distributions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference between distributions (α = {alpha})."))
    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        fig = go.Figure()
        fig.add_trace(go.Box(y=v1, name=g1, boxmean=False))
        fig.add_trace(go.Box(y=v2, name=g2, boxmean=False))
        fig.update_layout(template="plotly_dark", height=400,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Boxplots: {g1} vs {g2}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two distributions are identical} \quad H_1: \text{they differ}"),
        step(2, "Mean ranks",
             subresult=f"{g1}: {_f(r.get('mean_rank1'), 2)}; {g2}: {_f(r.get('mean_rank2'), 2)}"),
        step(3, "Mann-Whitney U statistic",
             rf"U = {_f(r.get('u'))} \quad (n_1 = {r.get('n1')}, n_2 = {r.get('n2')})"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(6, "Effect size (rank-biserial r)",
             rf"r_{{rb}} = \frac{{2U}}{{n_1 n_2}} - 1 = {_f(r.get('rank_biserial'))}"),
    ]
    return result("mann_whitney", "Mann-Whitney U Test", blocks, steps=steps)


def _assemble_kruskal(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    lv = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    meds = list(r.get("medians") or [])
    mr = list(r.get("mean_ranks") or [])
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean rank", "type": "float", "format": ".2f"}],
            [[str(lv[i]), ns[i], meds[i], mr[i]] for i in range(len(lv))],
        ),
        table(
            "Kruskal-Wallis Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["H", _f(r.get("h"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Epsilon-squared (ε²)", _f(r.get("eta2"), 3)]],
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Distributions differ significantly among groups (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among groups (α = {alpha})."))
    pairs = list(r.get("pairs") or [])
    if pairs:
        blocks.append(table(
            "Post-hoc pairwise comparisons (Bonferroni)",
            [{"name": "Comparison", "type": "str"}, {"name": "U", "type": "str"},
             {"name": "p adj.", "type": "str"}],
            [[pr.get("pair"), _f(pr.get("u"), 2), format_p_value(pr.get("p_adj"))] for pr in pairs],
            footnote="Pairwise Mann-Whitney U with Bonferroni-adjusted p-values.",
        ))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        for l, g in zip(lv, vals):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean=False))
        fig.update_layout(template="plotly_dark", height=420,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Boxplots by {params.get('group') or 'group'}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the group distributions are identical} \quad H_1: \text{at least one differs}"),
        step(2, "Mean ranks",
             subresult="; ".join(f"{lv[i]}: {mr[i]:.2f}" for i in range(len(lv)))),
        step(3, "Kruskal-Wallis statistic", rf"H = {_f(r.get('h'))}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (epsilon squared)", rf"\varepsilon^2 = {_f(r.get('eta2'))}"),
    ]
    return result("kruskal_wallis", "Kruskal-Wallis Test", blocks, steps=steps)


def _assemble_wilcoxon_paired(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    dv1, dv2 = str(params.get("dv1")), str(params.get("dv2"))
    blocks = [
        table(
            "Paired Samples Statistics",
            [{"name": "Measure", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean", "type": "float", "format": ".3f"}],
            [[dv1, r.get("n"), r.get("median1"), r.get("mean1")],
             [dv2, r.get("n"), r.get("median2"), r.get("mean2")],
             ["Difference", r.get("n"), r.get("median_diff"), r.get("mean_diff")]],
        ),
        table(
            "Wilcoxon Signed-Rank Test (paired)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["W", _f(r.get("w"))], ["z (approx.)", _f(r.get("z"), 3)],
             *_p_rows(r),
             ["Effect size r", _f(r.get("r"), 3)]],
            footnote="W is the sum of the positive ranks. Effect size r = |z| / √n (approximation).",
        ),
        *_exact_note(r),
    ]
    p = r.get("p_value")
    blocks.append(success(f"The paired differences are not centred on zero (pseudo-median ≠ 0, p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference between medians (α = {alpha})."))
    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        n = len(v1)
        n_traces = min(n, 120)
        fig = go.Figure()
        for i in range(n_traces):
            fig.add_trace(go.Scatter(x=[dv1, dv2], y=[v1[i], v2[i]], mode="lines+markers",
                                     showlegend=False,
                                     line=dict(color="rgba(150,150,150,0.3)", width=1),
                                     marker=dict(size=3)))
        fig.add_trace(go.Scatter(x=[dv1, dv2], y=[r.get("median1"), r.get("median2")],
                                 mode="lines+markers", name="Median change",
                                 line=dict(color="#E45756", width=3),
                                 marker=dict(color="#E45756", size=10)))
        title = f"Individual changes ({n} subjects)" + (
            f" — first {n_traces} shown" if n > n_traces else "")
        fig.update_layout(template="plotly_dark", height=440, title=title)
        blocks.append(figure("Profile plot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the median pair difference is } 0 \quad H_1: \text{it is not } 0"),
        step(2, "Paired differences",
             subresult=f"n = {r.get('n')}; median diff = {_f(r.get('median_diff'))}; "
                       f"mean diff = {_f(r.get('mean_diff'))}"),
        step(3, "Wilcoxon signed-rank statistic", rf"W = {_f(r.get('w'))}"),
        step(4, "Normal approximation", rf"z = {_f(r.get('z'))}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (r)", rf"r = \frac{{|z|}}{{\sqrt{{n}}}} = {_f(r.get('r'))}"),
    ]
    return result("wilcoxon_paired", "Wilcoxon Signed-Rank Test (paired)", blocks, steps=steps)


def _assemble_ks(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1, g2 = str(r.get("group1")), str(r.get("group2"))
    blocks = [
        table(
            "Two-Sample Kolmogorov-Smirnov Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["D", _f(r.get("d"))], ["p-value", format_p_value(r.get("p_value"))],
             [f"n ({g1})", str(r.get("n1"))], [f"n ({g2})", str(r.get("n2"))]],
            footnote="H₀: both samples come from the same continuous distribution.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Distributions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant distributional difference (α = {alpha})."))
    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        lo, hi = min(min(v1), min(v2)), max(max(v1), max(v2))
        x_grid = np.linspace(lo, hi, 200)
        s1 = np.sort(v1); s2 = np.sort(v2)
        fig = go.Figure()
        fig.add_trace(go.Histogram(x=v1, name=g1, opacity=0.6, histnorm="probability density",
                                   marker_color="#4C78A8"))
        fig.add_trace(go.Histogram(x=v2, name=g2, opacity=0.6, histnorm="probability density",
                                   marker_color="#F58518"))
        fig.add_trace(go.Scatter(x=list(x_grid), y=list(np.searchsorted(s1, x_grid, side="right") / len(s1)),
                                 mode="lines", name=f"{g1} ECDF",
                                 line=dict(color="#4C78A8", dash="dot")))
        fig.add_trace(go.Scatter(x=list(x_grid), y=list(np.searchsorted(s2, x_grid, side="right") / len(s2)),
                                 mode="lines", name=f"{g2} ECDF",
                                 line=dict(color="#F58518", dash="dot")))
        fig.update_layout(template="plotly_dark", height=440,
                          xaxis_title=str(params.get("dv") or "value"),
                          title="Histograms with empirical CDF overlay")
        blocks.append(figure("Distribution comparison", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: F_1(x) = F_2(x)\ \forall x \quad H_1: F_1 \neq F_2"),
        step(2, "Empirical CDFs",
             subresult=f"n ({g1}) = {r.get('n1')}; n ({g2}) = {r.get('n2')}"),
        step(3, "Kolmogorov-Smirnov statistic",
             rf"D = \sup_x |F_1(x) - F_2(x)| = {_f(r.get('d'))}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("two_sample_ks", "Two-Sample Kolmogorov-Smirnov Test", blocks, steps=steps)


def _assemble_one_sample_wilcoxon(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    mu = r.get("mu", 0)
    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [["n", str(r.get("n"))], ["Median", _f(r.get("median"))],
             ["Test value (μ₀)", f"{mu:g}"]],
        ),
        table(
            "Wilcoxon Signed-Rank Test (one-sample)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["W", _f(r.get("w"))], *_p_rows(r),
             ["Effect size r", _f(r.get("r"), 3)]],
            footnote="Effect size r = |z| / √n (approximation).",
        ),
        *_exact_note(r),
    ]
    p = r.get("p_value")
    blocks.append(success(f"The location (pseudo-median) differs significantly from {mu:g} (p < {alpha}); it is the median only if the distribution is symmetric.")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference from {mu:g} (α = {alpha})."))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        fig.add_trace(go.Histogram(x=vals, nbinsx=20, marker_color="#4C78A8", opacity=0.8))
        fig.add_vline(x=mu, line_dash="dash", line_color="#E45756", annotation_text=f"μ₀ = {mu:g}")
        fig.update_layout(template="plotly_dark", height=380,
                          xaxis_title=str(params.get("dv") or "value"),
                          title=f"Distribution of {params.get('dv') or 'value'}")
        blocks.append(figure("Histogram", fig))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{median}} = {mu:g} \quad H_1: \text{{median}} \neq {mu:g}"),
        step(2, "Differences from the test value",
             subresult=f"n = {r.get('n')}; median = {_f(r.get('median'))}; test value = {mu:g}"),
        step(3, "Wilcoxon signed-rank statistic", rf"W = {_f(r.get('w'))}"),
        step(4, "Normal approximation", rf"z = {_f(r.get('z'))}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (r)", rf"r = \frac{{|z|}}{{\sqrt{{n}}}} = {_f(r.get('r'))}"),
    ]
    return result("one_sample_wilcoxon", "One-sample Wilcoxon Signed-Rank Test", blocks, steps=steps)


def _assemble_sign_one(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    theta = r.get("theta", 0)
    n_total = r.get("n_total") or 0
    blocks = [
        table(
            "One-Sample Statistics",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Sample median", _f(r.get("median"), 3)],
             ["Hypothesized median (θ₀)", f"{theta:g}"],
             ["n (non-zero differences)", str(n_total)],
             ["Positive differences", str(r.get("n_pos"))],
             ["Negative differences", str(r.get("n_neg"))]],
        ),
        table(
            "Sign Test (one-sample)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["p-value (exact binomial)", format_p_value(r.get("p_value"))],
             ["Proportion positive", _f(r.get("prop_pos"), 3)]],
            footnote="Two-sided exact binomial test on the sign counts (ties are dropped).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Median differs significantly from {theta:g} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference from {theta:g} (α = {alpha})."))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        fig.add_trace(go.Box(y=vals, name="Sample", boxmean="sd", marker_color="#4C78A8"))
        fig.add_hline(y=theta, line_dash="dash", line_color="#E45756", annotation_text=f"θ₀ = {theta:g}")
        fig.update_layout(template="plotly_dark", height=380,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Distribution of {params.get('dv') or 'value'}")
        blocks.append(figure("Boxplot", fig))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{median}} = {theta:g} \quad H_1: \text{{median}} \neq {theta:g}"),
        step(2, "Signs of the differences",
             subresult=f"n_+ = {r.get('n_pos')}; n_- = {r.get('n_neg')}; non-zero n = {n_total}"),
        step(3, "Test statistic",
             rf"k = \max(n_+, n_-) = {max(r.get('n_pos') or 0, r.get('n_neg') or 0)}"),
        step(4, "Exact p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("sign_test_one_sample", "Sign Test (One-sample)", blocks, steps=steps)


def _assemble_sign_paired(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    dv1, dv2 = str(params.get("dv1")), str(params.get("dv2"))
    blocks = [
        table(
            "Sign Test (paired)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Median difference", _f(r.get("median_diff"), 3)],
             ["n (non-zero differences)", str(r.get("n_total"))],
             [f"Increases ({dv2} > {dv1})", str(r.get("n_pos"))],
             [f"Decreases ({dv2} < {dv1})", str(r.get("n_neg"))],
             ["p-value (exact binomial)", format_p_value(r.get("p_value"))]],
            footnote="Two-sided exact binomial test on paired difference signs (ties are dropped).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Paired values differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant paired difference (α = {alpha})."))
    diffs = list(r.get("diffs") or [])
    if diffs:
        fig = go.Figure()
        fig.add_trace(go.Box(y=diffs, name="Differences", boxmean="sd", marker_color="#4C78A8"))
        fig.add_hline(y=0, line_dash="dash", line_color="#E45756", annotation_text="No difference")
        fig.update_layout(template="plotly_dark", height=380,
                          title=f"Paired differences ({dv2} − {dv1})")
        blocks.append(figure("Boxplot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the median pair difference is } 0 \quad H_1: \text{it is not } 0"),
        step(2, "Signs of the paired differences",
             subresult=f"n_+ = {r.get('n_pos')}; n_- = {r.get('n_neg')}; non-zero n = {r.get('n_total')}"),
        step(3, "Test statistic",
             rf"k = \max(n_+, n_-) = {max(r.get('n_pos') or 0, r.get('n_neg') or 0)}"),
        step(4, "Exact p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("sign_test_paired", "Sign Test (Paired)", blocks, steps=steps)


def _assemble_friedman(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    vars_ = list(r.get("variables") or [])
    meds = list(r.get("medians") or [])
    means = list(r.get("means") or [])
    iqr = list(r.get("iqr") or [])
    blocks = [
        table(
            "Condition Statistics",
            [{"name": "Condition", "type": "str"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "IQR", "type": "str"}],
            [[vars_[i], meds[i], means[i], iqr[i] if i < len(iqr) else ""] for i in range(len(vars_))],
        ),
        table(
            "Friedman Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ² (Friedman)", _f(r.get("stat"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Kendall's W (concordance)", _f(r.get("kendall_w"))]],
            footnote=f"n = {r.get('n')} subjects across {r.get('k')} conditions.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Conditions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among conditions (α = {alpha})."))
    blocks.append(info("Follow up with 'Post-hoc Tests (Repeated Measures)' to "
                       "locate which conditions differ."))
    traj = list(r.get("trajectories") or [])
    if traj:
        fig = go.Figure()
        n_traces = min(len(traj), 120)
        for i in range(n_traces):
            fig.add_trace(go.Scatter(x=vars_, y=traj[i], mode="lines+markers",
                                     showlegend=False,
                                     line=dict(color="rgba(150,150,150,0.3)", width=1),
                                     marker=dict(size=3)))
        fig.add_trace(go.Scatter(x=vars_, y=meds, mode="lines+markers", name="Median trend",
                                 line=dict(color="#E45756", width=3),
                                 marker=dict(color="#E45756", size=10)))
        title = f"Subject trajectories (n={r.get('n')})" + (
            f" — first {n_traces} shown" if len(traj) > n_traces else "")
        fig.update_layout(template="plotly_dark", height=440, title=title)
        blocks.append(figure("Profile plot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the condition distributions are identical} \quad H_1: \text{at least one differs}"),
        step(2, "Rank within subjects", subresult=f"{r.get('n')} subjects × {r.get('k')} conditions"),
        step(3, "Friedman statistic", rf"\chi_F^2 = {_f(r.get('stat'))}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (Kendall's W)", rf"W = {_f(r.get('kendall_w'))}"),
    ]
    return result("friedman", "Friedman Test", blocks, steps=steps)


def _assemble_moods_median(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    lv = list(r.get("levels") or [])
    ns = list(r.get("n") or [])
    meds = list(r.get("medians") or [])
    above = list(r.get("above") or [])
    below = list(r.get("below") or [])
    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Median", "type": "float", "format": ".3f"},
             {"name": "Above GM", "type": "int"}, {"name": "Below/Equal GM", "type": "int"}],
            [[str(lv[i]), ns[i], meds[i], above[i], below[i]] for i in range(len(lv))],
            footnote=f"Grand median = {_f(r.get('grand_median'), 3)}.",
        ),
        table(
            "Mood's Median Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ²", _f(r.get("chi2"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["φ (effect size)", _f(r.get("phi"))]],
            footnote="Chi-square test on the above/below-grand-median contingency table.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Group medians differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among group medians (α = {alpha})."))
    vals = list(r.get("values") or [])
    if vals:
        fig = go.Figure()
        for l, g in zip(lv, vals):
            fig.add_trace(go.Box(y=g, name=str(l), boxmean="sd"))
        fig.add_hline(y=r.get("grand_median"), line_dash="dash", line_color="#E45756",
                      annotation_text=f"Grand median = {_f(r.get('grand_median'), 2)}")
        fig.update_layout(template="plotly_dark", height=420,
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Boxplots with grand median")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the group medians are equal} \quad H_1: \text{at least one median differs}"),
        step(2, "Grand median", rf"\tilde{{x}} = {_f(r.get('grand_median'))}"),
        step(3, "Above/below grand-median counts", table={
            "columns": ["Group", "Above", "Below/Equal"],
            "data": [[str(lv[i]), above[i], below[i]] for i in range(len(lv))],
        }),
        step(4, "Chi-square statistic", rf"\chi^2 = {_f(r.get('chi2'))}"),
        step(5, "Degrees of freedom", rf"df = {r.get('df')}"),
        step(6, "p-value", format_p_value(p)),
        step(7, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(8, "Effect size (phi)", rf"\phi = \sqrt{{\chi^2/N}} = {_f(r.get('phi'))}"),
    ]
    return result("moods_median", "Mood's Median Test", blocks, steps=steps)


def _assemble_brunner_munzel(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1, g2 = str(r.get("group1")), str(r.get("group2"))
    p_hat = r.get("p_hat")
    blocks = [
        table(
            "Brunner-Munzel Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["W", _f(r.get("w"))], ["df", _f(r.get("df"), 2)],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Relative effect p̂", _f(p_hat)],
             [f"P({g2} > {g1})", _f(p_hat)],
             ["Mann-Whitney U (reference)", _f(r.get("mw_stat"), 1)],
             ["Mann-Whitney p", format_p_value(r.get("mw_p"))]],
            footnote="Brunner-Munzel does not require equal variances or equal shapes "
                     "(unlike Mann-Whitney).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Distributions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference between distributions (α = {alpha})."))
    v1, v2 = list(r.get("values1") or []), list(r.get("values2") or [])
    if v1 and v2:
        fig = go.Figure()
        fig.add_trace(go.Violin(y=v1, name=g1, box_visible=True, meanline_visible=True,
                                line_color="#4C78A8"))
        fig.add_trace(go.Violin(y=v2, name=g2, box_visible=True, meanline_visible=True,
                                line_color="#F58518"))
        fig.update_layout(template="plotly_dark", height=400,
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Group distributions (Brunner-Munzel)")
        blocks.append(figure("Violin plots", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two distributions are identical} \quad H_1: \text{they differ}"),
        step(2, "Relative effect", rf"\hat{{p}} = {_f(p_hat)}"),
        step(3, "Brunner-Munzel statistic", rf"W = {_f(r.get('w'))}"),
        step(4, "Satterthwaite degrees of freedom", rf"df = {_f(r.get('df'), 4)}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("brunner_munzel", "Brunner-Munzel Test", blocks, steps=steps)


def _assemble_mann_kendall(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    slope = r.get("sens_slope")
    blocks = [
        table(
            "Mann-Kendall Trend Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["S", _f(r.get("s"), 0)], ["Var(S)", _f(r.get("var_s"), 1)],
             ["z-score", _f(r.get("z"))], ["p-value", format_p_value(r.get("p_value"))],
             ["Sen's slope", _f(slope)], ["Time points", str(r.get("n"))]],
            footnote="H₀: no monotonic trend. Rows are treated as consecutive time points.",
        ),
    ]
    p = r.get("p_value")
    if p is not None and p < alpha:
        direction = "increasing" if (slope or 0) > 0 else "decreasing"
        blocks.append(success(f"Significant {direction} monotonic trend (p < {alpha}, "
                              f"Sen's slope = {_f(slope)})."))
    else:
        blocks.append(info(f"No significant monotonic trend (α = {alpha})."))
    vals = list(r.get("values") or [])
    if vals:
        n = len(vals)
        t = list(range(n))
        step_size = max(1, n // 5000)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=t[::step_size], y=vals[::step_size], mode="markers+lines",
                                 name="Observed", marker=dict(color="#4C78A8", size=5),
                                 line=dict(color="#4C78A8", width=1)))
        med_x = float(np.median(vals)); med_t = float(np.median(t))
        trend_line = [slope * tt + (med_x - slope * med_t) for tt in t]
        fig.add_trace(go.Scatter(x=t, y=trend_line, mode="lines",
                                 name=f"Sen's slope = {_f(slope, 3)}",
                                 line=dict(color="#E45756", width=2, dash="dash")))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title="Time",
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Time series with Sen's slope trend")
        blocks.append(figure("Time series", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{no monotonic trend} \quad H_1: \text{a monotonic trend is present}"),
        step(2, "Kendall's S statistic", rf"S = {_f(r.get('s'), 0)}, \quad Var(S) = {_f(r.get('var_s'), 1)}"),
        step(3, "Standardized statistic", rf"z = {_f(r.get('z'))}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(6, "Effect size (Sen's slope)", rf"\beta = {_f(slope)}"),
    ]
    return result("mann_kendall", "Mann-Kendall Trend Test", blocks, steps=steps)


def _cat_heatmap(row_labels, col_labels, table, title="Contingency Table") -> go.Figure:
    fig = go.Figure(go.Heatmap(z=table, x=list(col_labels), y=list(row_labels),
                               colorscale="Blues", showscale=False,
                               text=[[str(int(v)) for v in row] for row in table],
                               texttemplate="%{text}"))
    fig.update_layout(template="plotly_dark", height=360, title=title)
    return fig


def _obs_exp_bars(labels, observed, expected, title) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=list(labels), y=list(observed), name="Observed",
                         marker_color="#4C78A8"))
    fig.add_trace(go.Bar(x=list(labels), y=list(expected), name="Expected",
                         marker_color="#E45756"))
    fig.update_layout(template="plotly_dark", height=380, barmode="group", title=title)
    return fig


def _assemble_chi_gof(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    cats = list(r.get("categories") or [])
    obs = list(r.get("observed") or [])
    exp = list(r.get("expected") or [])
    blocks = [
        table(
            "Chi-Square Goodness-of-Fit",
            [{"name": "Category", "type": "str"}, {"name": "Observed", "type": "int"},
             {"name": "Expected", "type": "float", "format": ".2f"}],
            [[cats[i], int(obs[i]), exp[i]] for i in range(len(cats))],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ²", _f(r.get("chi2"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Cramér's V", _f(r.get("cramer_v"))]],
            footnote=("H₀: observed frequencies match the expected proportions given."
                      if r.get("custom_expected") else "H₀: observed frequencies match a uniform distribution."),
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Observed frequencies differ from expected (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant deviation from expected (α = {alpha})."))
    if cats:
        blocks.append(figure("Observed vs expected",
                             _obs_exp_bars(cats, obs, exp, "Observed vs expected")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{observed frequencies match the expected proportions} \quad H_1: \text{they differ}"),
        step(2, "Expected frequency",
             r"E_i = N p_i" if r.get("custom_expected") else rf"E = N/k = {_f((sum(obs) / len(obs)) if obs else None)}"),
        step(3, "Chi-square statistic", rf"\chi^2 = \sum \frac{{(O-E)^2}}{{E}} = {_f(r.get('chi2'))}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (Cramér's V)", rf"V = {_f(r.get('cramer_v'))}"),
    ]
    return result("chi_square_gof", "Chi-Square Goodness-of-Fit Test", blocks, steps=steps)


def _assemble_chi_2x2(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    rl = list(r.get("row_labels") or [])
    cl = list(r.get("col_labels") or [])
    tbl = list(r.get("table") or [])
    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": str(c), "type": "int"} for c in cl]],
            [[str(rl[i]), *[int(v) for v in tbl[i]]] for i in range(len(rl))],
        ),
        table(
            "Chi-Square Test (2×2)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ²", _f(r.get("chi2"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["φ (effect size)", _f(r.get("effect"))]],
            footnote="Yates' continuity correction applied (2×2 default).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Association is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant association (α = {alpha})."))
    if tbl:
        blocks.append(figure("Contingency heatmap", _cat_heatmap(rl, cl, tbl)))
        cells = [f"{a} × {b}" for a in rl for b in cl]
        blocks.append(figure("Observed vs expected",
                             _obs_exp_bars(cells, [v for row in tbl for v in row],
                                           [v for row in (r.get("expected") or []) for v in row],
                                           "Observed vs expected counts")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two variables are independent} \quad H_1: \text{they are associated}"),
        step(2, "Expected counts", r"E_{ij} = \frac{R_i C_j}{N}"),
        step(3, "Chi-square statistic (Yates)", rf"\chi^2 = {_f(r.get('chi2'))}"),
        step(4, "Degrees of freedom", rf"df = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (phi)", rf"\phi = {_f(r.get('effect'))}"),
    ]
    return result("chi_square_2x2", "Chi-Square Test (2×2)", blocks, steps=steps)


def _assemble_chi_indep(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    rl = list(r.get("row_labels") or [])
    cl = list(r.get("col_labels") or [])
    tbl = list(r.get("table") or [])
    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": str(c), "type": "int"} for c in cl]],
            [[str(rl[i]), *[int(v) for v in tbl[i]]] for i in range(len(rl))],
        ),
        table(
            "Chi-Square Test of Independence",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ²", _f(r.get("chi2"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Cramér's V", _f(r.get("cramer_v"))]],
            footnote="No continuity correction (applies to r×c tables).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Variables are associated (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant association (α = {alpha})."))
    if tbl:
        blocks.append(figure("Contingency heatmap", _cat_heatmap(rl, cl, tbl)))
        cells = [f"{a} × {b}" for a in rl for b in cl]
        blocks.append(figure("Observed vs expected",
                             _obs_exp_bars(cells, [v for row in tbl for v in row],
                                           [v for row in (r.get("expected") or []) for v in row],
                                           "Observed vs expected counts")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two variables are independent} \quad H_1: \text{they are associated}"),
        step(2, "Expected counts", r"E_{ij} = \frac{R_i C_j}{N}"),
        step(3, "Chi-square statistic", rf"\chi^2 = {_f(r.get('chi2'))}"),
        step(4, "Degrees of freedom", rf"df = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "Effect size (Cramér's V)", rf"V = {_f(r.get('cramer_v'))}"),
    ]
    return result("chi_square_independence", "Chi-Square Test of Independence", blocks, steps=steps)


def _assemble_mcnemar(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    rl = list(r.get("row_labels") or ["Row 1", "Row 2"])
    cl = list(r.get("col_labels") or ["Col 1", "Col 2"])
    tbl = list(r.get("table") or [])
    or_ = r.get("odds_ratio")
    or_txt = "∞" if (or_ is None or (isinstance(or_, float) and or_ == float("inf"))) else _f(or_, 3)
    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": str(c), "type": "int"} for c in cl]],
            [[str(rl[i]), *[int(v) for v in tbl[i]]] for i in range(len(rl))],
        ),
        table(
            "McNemar's Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ²", _f(r.get("chi2"))], ["p-value", format_p_value(r.get("p_value"))],
             [f"b ({rl[0]}→{cl[1]})", str(int(r.get("b") or 0))],
             [f"c ({rl[1]}→{cl[0]})", str(int(r.get("cc") or 0))],
             ["Odds ratio (b/c)", or_txt]],
            footnote=("Tests marginal homogeneity of paired binary outcomes; χ² "
                      + ("with Edwards' continuity correction (R, SPSS's chi-square)." if r.get("correct", True)
                         else "without continuity correction (McNemar 1947; Agresti's z² = (b − c)²/(b + c)).")),
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Marginal change is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant marginal change (α = {alpha})."))
    if tbl:
        blocks.append(figure("Contingency heatmap", _cat_heatmap(rl, cl, tbl)))
        fig = go.Figure(go.Bar(
            x=[f"b ({rl[0]}→{cl[1]})", f"c ({rl[1]}→{cl[0]})"],
            y=[r.get("b"), r.get("cc")],
            marker_color=["rgba(255,99,71,0.7)", "rgba(54,162,235,0.7)"]))
        fig.update_layout(template="plotly_dark", height=360,
                          xaxis_title="Discordant pair type", yaxis_title="Count")
        blocks.append(figure("Discordant pairs", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the paired marginal probabilities are equal} \quad H_1: \text{they differ}"),
        step(2, "Discordant pairs",
             subresult=f"b = {int(r.get('b') or 0)}; c = {int(r.get('cc') or 0)}"),
        step(3, "Chi-square statistic (continuity-corrected)",
             rf"\chi^2 = \frac{{(|b-c|-1)^2}}{{b+c}} = {_f(r.get('chi2'))}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(6, "Effect size (odds ratio)", rf"OR = b/c = {or_txt}"),
    ]
    return result("mcnemar_test", "McNemar's Test", blocks, steps=steps)


def _assemble_fisher(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    rl = list(r.get("row_labels") or [])
    cl = list(r.get("col_labels") or [])
    tbl = list(r.get("table") or [])
    or_ = r.get("odds_ratio")
    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": str(c), "type": "int"} for c in cl]],
            [[str(rl[i]), *[int(v) for v in tbl[i]]] for i in range(len(rl))],
        ),
        table(
            "Fisher's Exact Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Odds ratio", _f(or_)],
             ["95% CI (OR)", f"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"],
             ["p-value", format_p_value(r.get("p_value"))]],
            footnote="Exact hypergeometric test.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Association is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant association (α = {alpha})."))
    if tbl:
        fig = _cat_heatmap(rl, cl, tbl)
        fig.add_annotation(x=0.5, y=-0.18, xref="paper", yref="paper",
                           text=f"OR = {_f(or_, 3)}, 95% CI: [{_f(r.get('ci_low'), 3)}, {_f(r.get('ci_high'), 3)}]",
                           showarrow=False, font=dict(size=13))
        blocks.append(figure("Contingency heatmap", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the odds ratio equals } 1 \quad H_1: \text{the odds ratio differs from } 1"),
        step(2, "Observed odds ratio", rf"OR = \frac{{ad}}{{bc}} = {_f(or_)}"),
        step(3, "Exact hypergeometric p-value", format_p_value(p)),
        step(4, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(5, "95% CI for the odds ratio",
             rf"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"),
    ]
    return result("fisher_exact_test", "Fisher's Exact Test", blocks, steps=steps)


def _assemble_cmh(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    strata = list(r.get("strata") or [])
    rows = [[str(s.get("stratum")), int(s.get("a") or 0), int(s.get("b") or 0),
             int(s.get("c") or 0), int(s.get("d") or 0),
             ("∞" if (s.get("or") is None or s.get("or") == float("inf")) else _f(s.get("or"), 3))]
            for s in strata]
    blocks = [
        table(
            "Stratum-level Details",
            [{"name": "Stratum", "type": "str"}, {"name": "a", "type": "int"},
             {"name": "b", "type": "int"}, {"name": "c", "type": "int"},
             {"name": "d", "type": "int"}, {"name": "OR", "type": "str"}],
            rows,
        ),
        table(
            "Cochran-Mantel-Haenszel Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ² (Mantel-Haenszel)", _f(r.get("chi2"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Common odds ratio", _f(r.get("common_or"))],
             ["95% CI (common OR)", f"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"],
             ["Strata", str(r.get("k"))]],
            footnote=f"Association between {params.get('exposure')} and "
                     f"{params.get('outcome')} adjusted for {params.get('strata')}.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Association remains significant after adjusting for "
                          f"{params.get('strata')} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant association after adjusting for "
                            f"{params.get('strata')} (α = {alpha})."))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no association between {params.get('exposure')} and {params.get('outcome')}}} \quad H_1: \text{{an association is present}}"),
        step(2, "Stratum-specific odds ratios",
             subresult="; ".join(f"{s.get('stratum')}: OR = {_f(s.get('or'), 3)}" for s in strata)),
        step(3, "Cochran-Mantel-Haenszel statistic", rf"\chi^2_{{MH}} = {_f(r.get('chi2'))}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(6, "Common odds ratio (Mantel-Haenszel)",
             rf"OR_{{MH}} = {_f(r.get('common_or'))}"),
    ]
    return result("cmh_test", "Cochran-Mantel-Haenszel Test", blocks, steps=steps)


def _assemble_one_prop(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    p0 = r.get("p0", 0.5)
    ci_pct = int((1 - alpha) * 100)
    blocks = [
        table(
            "One-Sample Proportion Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [[f"Successes ('{r.get('success')}')", str(r.get("k"))],
             ["Sample size (n)", str(r.get("n"))],
             ["Observed proportion", _f(r.get("p_hat"))],
             ["Hypothesized proportion (p₀)", f"{p0:g}"],
             ["Difference", _f((r.get("p_hat") or 0) - p0)],
             ["z-approximation", _f(r.get("z"))],
             ["Exact p-value (binomial)", format_p_value(r.get("p_value"))],
             [f"{ci_pct}% CI lower", _f(r.get("ci_low"))],
             [f"{ci_pct}% CI upper", _f(r.get("ci_high"))]],
            footnote="Exact binomial test; normal-approximation CI.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Proportion differs significantly from {p0:g} (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference from {p0:g} (α = {alpha})."))
    p_hat = r.get("p_hat") or 0
    fig = go.Figure()
    fig.add_trace(go.Bar(x=["Expected", "Observed"], y=[p0, p_hat],
                         marker_color=["rgba(255,99,71,0.7)", "rgba(54,162,235,0.7)"]))
    fig.update_layout(template="plotly_dark", height=380, yaxis=dict(range=[0, 1]),
                      title="Expected vs observed proportion")
    blocks.append(figure("Proportion comparison", fig))
    steps = [
        step(1, "State the hypotheses", rf"H_0: p = {p0:g} \quad H_1: p \neq {p0:g}"),
        step(2, "Observed proportion", rf"\hat{{p}} = k/n = {r.get('k')}/{r.get('n')} = {_f(p_hat)}"),
        step(3, "z-approximation", rf"z = {_f(r.get('z'))}"),
        step(4, "Exact binomial p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(6, f"{ci_pct}% CI", rf"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"),
    ]
    return result("one_sample_proportion", "One-sample Proportion Test", blocks, steps=steps)


def _assemble_two_prop(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g1, g2 = str(r.get("group1")), str(r.get("group2"))
    blocks = [
        table(
            "Group Proportions",
            [{"name": "Group", "type": "str"}, {"name": "Successes", "type": "str"},
             {"name": "n", "type": "int"}, {"name": "Proportion", "type": "float", "format": ".4f"}],
            [[g1, str(r.get("s1")), r.get("n1"), r.get("p1")],
             [g2, str(r.get("s2")), r.get("n2"), r.get("p2")]],
            footnote=f"Success category: '{r.get('success')}'.",
        ),
        table(
            "Two-Sample Proportion Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Difference", _f(r.get("diff"))], ["z-statistic", _f(r.get("z"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["95% CI (difference)", f"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"]],
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Proportions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference between proportions (α = {alpha})."))
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[g1, g2], y=[r.get("p1"), r.get("p2")], name="Proportion",
                         marker_color=["rgba(54,162,235,0.7)", "rgba(255,99,71,0.7)"]))
    fig.update_layout(template="plotly_dark", height=360, yaxis_title="Proportion",
                      yaxis_range=[0, 1],
                      title=f"Proportion of '{r.get('success')}' by {params.get('group')}")
    blocks.append(figure("Group proportions", fig))
    steps = [
        step(1, "State the hypotheses", r"H_0: p_1 = p_2 \quad H_1: p_1 \neq p_2"),
        step(2, "Group proportions",
             rf"\hat{{p}}_1 = {_f(r.get('p1'))}, \quad \hat{{p}}_2 = {_f(r.get('p2'))}"),
        step(3, "Difference", rf"\hat{{p}}_1 - \hat{{p}}_2 = {_f(r.get('diff'))}"),
        step(4, "z-statistic", rf"z = {_f(r.get('z'))}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
        step(7, "95% CI for the difference", rf"[{_f(r.get('ci_low'))}, {_f(r.get('ci_high'))}]"),
    ]
    return result("two_sample_proportion", "Two-sample Proportion Test", blocks, steps=steps)


def _assemble_gtest(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    cats = list(r.get("categories") or [])
    obs = list(r.get("observed") or [])
    exp = list(r.get("expected") or [])
    blocks = [
        table(
            "G-Test (Likelihood Ratio GOF)",
            [{"name": "Category", "type": "str"}, {"name": "Observed", "type": "int"},
             {"name": "Expected", "type": "float", "format": ".2f"}],
            [[cats[i], int(obs[i]), exp[i]] for i in range(len(cats))],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["G", _f(r.get("g"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))]],
            footnote="G = 2 Σ O·ln(O/E), asymptotically χ² with k−1 df under H₀ (uniform).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Observed frequencies differ from uniform (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant deviation from uniform (α = {alpha})."))
    if cats:
        blocks.append(figure("Observed vs expected",
                             _obs_exp_bars(cats, obs, exp, "Observed vs expected")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{observed frequencies match the uniform distribution} \quad H_1: \text{they differ}"),
        step(2, "Expected frequency", rf"E = N/k = {_f((sum(obs) / len(obs)) if obs else None)}"),
        step(3, "Likelihood-ratio statistic", rf"G = 2\sum O\ln(O/E) = {_f(r.get('g'))}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("g_test_gof", "Goodness-of-Fit G-Test", blocks, steps=steps)


def _assemble_cochran_q(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    vars_ = list(r.get("variables") or [])
    means = list(r.get("means") or [])
    blocks = [
        table(
            "Condition Proportions",
            [{"name": "Condition", "type": "str"},
             {"name": "Proportion", "type": "float", "format": ".3f"}],
            [[vars_[i], means[i]] for i in range(len(vars_))],
        ),
        table(
            "Cochran's Q Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Q", _f(r.get("q"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Subjects", str(r.get("n"))], ["Conditions", str(r.get("k"))]],
            footnote="Tests whether k related binary outcomes have the same proportion.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Proportions differ significantly across conditions (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference among conditions (α = {alpha})."))
    pairs = r.get("pairs") or []
    if isinstance(pairs, dict):  # a single pair arrives as an object
        pairs = [pairs]
    if len(vars_) >= 3 and pairs:
        from tests.categorical import cochran_posthoc_block
        blocks.append(cochran_posthoc_block(
            vars_, [{"i": int(p["i"]), "j": int(p["j"]), "b": int(p["b"]), "c": int(p["c"])}
                    for p in pairs], alpha))
    if vars_:
        fig = go.Figure(go.Bar(x=vars_, y=means, name="Proportion",
                               marker_color=group_colors(len(vars_))))
        fig.update_layout(template="plotly_dark", height=360, yaxis=dict(range=[0, 1]),
                          yaxis_title="Proportion", xaxis_title="Condition")
        blocks.append(figure("Condition proportions", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{all conditions have the same proportion} \quad H_1: \text{at least one differs}"),
        step(2, "Condition proportions",
             subresult="; ".join(f"{vars_[i]}: {means[i]:.3f}" for i in range(len(vars_)))),
        step(3, "Cochran's Q statistic", rf"Q = {_f(r.get('q'))}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("cochrans_q", "Cochran's Q Test", blocks, steps=steps)


def _assemble_stuart_maxwell(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    labels = list(r.get("labels") or [])
    tbl = list(r.get("table") or [])
    n = r.get("n") or 1
    row_marg = list(r.get("row_marg") or [])
    col_marg = list(r.get("col_marg") or [])
    blocks = [
        table(
            "Paired Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": str(c), "type": "int"} for c in labels]],
            [[str(labels[i]), *[int(v) for v in tbl[i]]] for i in range(len(labels))],
        ),
        table(
            "Stuart-Maxwell Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["χ² (Stuart-Maxwell)", _f(r.get("chi2"))], ["df", str(r.get("df"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Categories", str(r.get("k"))], ["Sample size", str(int(n))]],
            footnote="Tests marginal homogeneity in paired categorical data (k ≥ 3).",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Marginal distributions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant marginal change (α = {alpha})."))
    if tbl:
        blocks.append(figure("Paired table heatmap", _cat_heatmap(labels, labels, tbl,
                                                                  title=f"{params.get('col1')} → {params.get('col2')}")))
        fig = go.Figure()
        fig.add_trace(go.Bar(x=labels, y=[v / n for v in row_marg],
                             name=f"{params.get('col1')} (row %)", marker_color="#4C78A8"))
        fig.add_trace(go.Bar(x=labels, y=[v / n for v in col_marg],
                             name=f"{params.get('col2')} (col %)", marker_color="#F58518"))
        fig.update_layout(template="plotly_dark", height=360, barmode="group",
                          xaxis_title="Category", yaxis_title="Proportion")
        blocks.append(figure("Marginal distributions", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the marginal distributions are homogeneous} \quad H_1: \text{they differ}"),
        step(2, "Row and column marginals",
             subresult="; ".join(f"{labels[i]}: row={int(row_marg[i])}, col={int(col_marg[i])}"
                                 for i in range(len(labels)))),
        step(3, "Stuart-Maxwell statistic", rf"\chi^2 = \mathbf{{d}}^\top V^{{-1}} \mathbf{{d}} = {_f(r.get('chi2'))}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {r.get('df')}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("stuart_maxwell", "Stuart-Maxwell Test", blocks, steps=steps)


def _scatter_line(xs, ys, xname, yname, title) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", name="Data",
                             marker=dict(color="#4C78A8", size=6)))
    if len(xs) >= 2:
        slope, intercept = np.polyfit(xs, ys, 1)
        xl = np.linspace(min(xs), max(xs), 100)
        fig.add_trace(go.Scatter(x=list(xl), y=list(intercept + slope * xl), mode="lines",
                                 name="Fit", line=dict(color="#E45756", width=2)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=xname,
                      yaxis_title=yname, title=title)
    return fig


def _assemble_pearson(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    xc, yc = str(r.get("x_col")), str(r.get("y_col"))
    rr = r.get("r")
    blocks = [
        table(
            "Summary Statistics",
            [{"name": "Variable", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[xc, r.get("n"), r.get("mean_x"), r.get("sd_x")],
             [yc, r.get("n"), r.get("mean_y"), r.get("sd_y")]],
        ),
        table(
            "Pearson Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["r", _f(rr)], ["R²", _f((rr or 0) ** 2)],
             ["p-value", format_p_value(r.get("p_value"))], ["n", str(r.get("n"))]],
            footnote="Measures the linear relationship between two continuous variables.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Correlation is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant linear correlation (α = {alpha})."))
    xs, ys = list(r.get("values_x") or []), list(r.get("values_y") or [])
    if xs and ys:
        blocks.append(figure("Scatter with regression line",
                             _scatter_line(xs, ys, xc, yc, f"r = {_f(rr, 3)}, n = {r.get('n')}")))
    steps = [
        step(1, "State the hypotheses", r"H_0: \rho = 0 \quad H_1: \rho \neq 0"),
        step(2, "Pearson correlation coefficient", rf"r = {_f(rr)}"),
        step(3, "Coefficient of determination", rf"R^2 = r^2 = {_f((rr or 0) ** 2)}"),
        step(4, "p-value", format_p_value(p)),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("pearson_correlation", "Pearson Correlation", blocks, steps=steps)


def _assemble_spearman(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    rho = r.get("rho")
    blocks = [
        table(
            "Spearman Rank Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["ρ (Spearman)", _f(rho)],
             ["r (Pearson, for comparison)", _f(r.get("r_pearson"))],
             ["p-value", format_p_value(r.get("p_value"))], ["n", str(r.get("n"))]],
            footnote="Nonparametric; measures monotonic association on ranks.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Rank correlation is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant monotonic association (α = {alpha})."))
    xs, ys = list(r.get("values_x") or []), list(r.get("values_y") or [])
    if xs and ys:
        fig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers", name="Data",
                                   marker=dict(color="rgba(100,200,150,0.6)", size=6)))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=str(r.get("x_col")),
                          yaxis_title=str(r.get("y_col")), title=f"Spearman ρ = {_f(rho, 3)}")
        blocks.append(figure("Scatter", fig))
    steps = [
        step(1, "State the hypotheses", r"H_0: \rho_s = 0 \quad H_1: \rho_s \neq 0"),
        step(2, "Rank both variables", subresult=f"n = {r.get('n')} observations ranked."),
        step(3, "Spearman's rank correlation", rf"\rho_s = {_f(rho)}"),
        step(4, "Comparison with Pearson", rf"r = {_f(r.get('r_pearson'))}, \rho_s = {_f(rho)}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("spearman_correlation", "Spearman Rank Correlation", blocks, steps=steps)


def _assemble_kendall(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    tau = r.get("tau")
    blocks = [
        table(
            "Kendall's Tau-b",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["τ-b (Kendall)", _f(tau)], ["p-value", format_p_value(r.get("p_value"))],
             ["n", str(r.get("n"))]],
        ),
        table(
            "Comparison with Other Measures",
            [{"name": "Measure", "type": "str"}, {"name": "Value", "type": "str"},
             {"name": "Type", "type": "str"}],
            [["Pearson's r", _f(r.get("r_pearson")), "Linear (parametric)"],
             ["Spearman's ρ", _f(r.get("rho")), "Monotonic (nonparametric)"],
             ["Kendall's τ-b", _f(tau), "Concordant pairs (nonparametric)"]],
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Association is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant association (α = {alpha})."))
    xs, ys = list(r.get("values_x") or []), list(r.get("values_y") or [])
    if xs and ys:
        fig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers", name="Data",
                                   marker=dict(color="rgba(200,150,100,0.6)", size=7)))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=str(r.get("x_col")),
                          yaxis_title=str(r.get("y_col")), title=f"Kendall's τ-b = {_f(tau, 3)}")
        blocks.append(figure("Scatter", fig))
    steps = [
        step(1, "State the hypotheses", r"H_0: \tau = 0 \quad H_1: \tau \neq 0"),
        step(2, "Count concordant/discordant pairs", subresult=f"n = {r.get('n')} observations."),
        step(3, "Kendall's tau-b", rf"\tau_b = {_f(tau)}"),
        step(4, "Comparison",
             rf"r = {_f(r.get('r_pearson'))}, \rho = {_f(r.get('rho'))}, \tau_b = {_f(tau)}"),
        step(5, "p-value", format_p_value(p)),
        step(6, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("kendall_tau_b", "Kendall's Tau-b", blocks, steps=steps)


def _assemble_point_biserial(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    g0, g1 = str(r.get("group1")), str(r.get("group2"))
    r_pb = r.get("r_pb")
    p = r.get("p_value")
    blocks = []
    if r.get("constant"):
        blocks.append(warning("The dependent variable is constant, so a correlation "
                              "cannot be computed."))
    blocks += [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[g0, r.get("n0"), r.get("mean0"), r.get("sd0")],
             [g1, r.get("n1"), r.get("mean1"), r.get("sd1")]],
        ),
        table(
            "Point-Biserial Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["r_pb", _f(r_pb)],
             ["R² (variance explained)", _f((r_pb or 0) ** 2) if r_pb is not None else "—"],
             ["p-value", format_p_value(p) if p is not None else "—"],
             ["t (independent, for comparison)", _f(r.get("t_ind"))],
             ["t-test p-value", format_p_value(r.get("p_ind"))]],
            footnote=f"Equivalent to Pearson's r between '{params.get('dv')}' and a 0/1 "
                     f"indicator of '{params.get('group')}'.",
        ),
    ]
    blocks.append(success(f"Point-biserial correlation is significant (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant point-biserial correlation (α = {alpha})."))
    v0, v1 = list(r.get("values0") or []), list(r.get("values1") or [])
    if v0 and v1:
        fig = go.Figure()
        fig.add_trace(go.Box(y=v0, name=g0, boxmean="sd"))
        fig.add_trace(go.Box(y=v1, name=g1, boxmean="sd"))
        fig.update_layout(template="plotly_dark", height=400,
                          yaxis_title=str(params.get("dv") or "value"),
                          title=f"Point-biserial r = {_f(r_pb, 3)}")
        blocks.append(figure("Boxplots", fig))
    steps = [
        step(1, "State the hypotheses", r"H_0: r_{pb} = 0 \quad H_1: r_{pb} \neq 0"),
        step(2, "Group means", subresult=f"{g0}: {_f(r.get('mean0'))}; {g1}: {_f(r.get('mean1'))}"),
        step(3, "Point-biserial correlation", rf"r_{{pb}} = {_f(r_pb)}"),
        step(4, "Variance explained", rf"R^2 = {_f((r_pb or 0) ** 2)}"),
        step(5, "Decision",
             subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                        else f"fail to reject H₀ (p ≥ {alpha})")),
    ]
    return result("point_biserial", "Point-Biserial Correlation", blocks, steps=steps)


def _assemble_partial(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    covs = ", ".join(r.get("covariates") or [])
    rr = r.get("r")
    blocks = [
        table(
            "Partial correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Controlling for", covs], ["Zero-order r", _f(r.get("zero"))],
             ["Partial r", _f(rr)],
             ["95% CI", f"[{_f(r.get('ci_low'), 3)}, {_f(r.get('ci_high'), 3)}]"],
             [f"t (df = {r.get('dfree')})", _f(r.get("t")) if r.get("t") is not None else "—"],
             ["p-value", format_p_value(r.get("p_value"))],
             ["r² (residual variance shared)", _f((rr or 0) ** 2)]],
            footnote=f"Correlation of “{params.get('x_col')}” and “{params.get('y_col')}” "
                     f"after removing the linear effect of {covs}.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Partial correlation is significant (p < {alpha}); it survives adjustment.")
                  if (p is not None and p < alpha)
                  else info(f"No significant partial correlation (α = {alpha})."))
    rx, ry = list(r.get("rx") or []), list(r.get("ry") or [])
    if rx and ry:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=rx, y=ry, mode="markers", name="Residuals",
                                 marker=dict(color="rgba(100,150,255,0.7)", size=8)))
        if len(rx) >= 2:
            slope, intercept = np.polyfit(rx, ry, 1)
            xs = np.array([min(rx), max(rx)])
            fig.add_trace(go.Scatter(x=list(xs), y=list(intercept + slope * xs), mode="lines", name="Fit"))
        fig.update_layout(template="plotly_dark", height=400,
                          xaxis_title=f"{params.get('x_col')} | controls",
                          yaxis_title=f"{params.get('y_col')} | controls",
                          title=f"Partial r = {_f(rr, 3)}")
        blocks.append(figure("Partial-residual scatter", fig))
    steps = [
        step(1, "Regress X on the controls", subresult=f"residual r_x (n = {r.get('n')})"),
        step(2, "Regress Y on the controls", subresult="residual r_y"),
        step(3, "Correlate the residuals", rf"r_{{xy\cdot z}} = {_f(rr)}"),
        step(4, "Significance", rf"df = n - k - 2 = {r.get('dfree')}"),
    ]
    return result("partial_correlation",
                  f"Partial Correlation — {params.get('x_col')} · {params.get('y_col')} | {covs}",
                  blocks, steps=steps)


def _assemble_semipartial(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    covs = ", ".join(r.get("covariates") or [])
    rp = r.get("r_part")
    blocks = [
        table(
            "Semi-partial (part) correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Controlling for", covs],
             [f"Part r ({params.get('x_col')} cleaned)", _f(rp)],
             ["Partial r (for comparison)", _f(r.get("r_partial"))],
             [f"t (df = {r.get('dfree')})", _f(r.get("t"))],
             ["p-value", format_p_value(r.get("p_value"))],
             ["Unique variance of X", _f((rp or 0) ** 2)]],
            footnote="Part r removes the controls from X only; its square is the unique "
                     "R² contribution of X.",
        ),
    ]
    p = r.get("p_value")
    blocks.append(success("Significant unique contribution.") if (p is not None and p < alpha)
                  else info("No significant unique contribution."))
    steps = [
        step(1, f"Residualise {params.get('x_col')} on the controls",
             subresult=f"r_x = {params.get('x_col')} − fitted controls (n = {r.get('n')})"),
        step(2, f"Correlate r_x with {params.get('y_col')}",
             rf"r_{{y(x\cdot z)}} = {_f(rp)}"),
        step(3, "Significance", rf"t = {_f(r.get('t'))}"),
    ]
    return result("semipartial_correlation",
                  f"Semi-partial Correlation — {params.get('x_col')} with {params.get('y_col')} | {covs}",
                  blocks, steps=steps)


def _assemble_distance(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    dcor = r.get("dcor")
    pearson = r.get("pearson")
    blocks = [
        table(
            "Distance correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["Distance correlation (dCor)", _f(dcor)],
             ["dCor² (distance covariance share)", _f((dcor or 0) ** 2)],
             ["Pearson r (linear only)", _f(pearson)],
             ["Permutation p-value", format_p_value(r.get("p_value"))],
             ["Permutations", f"{r.get('B'):,}"]],
            footnote="dCor detects any (not only linear) dependence and is 0 iff "
                     "variables are independent.",
        ),
    ]
    null = list(r.get("null") or [])
    if null:
        fig = go.Figure(go.Histogram(x=null, nbinsx=30, marker_color="#8a7bff"))
        fig.update_layout(template="plotly_dark", height=340,
                          xaxis_title="dCor under permutation", yaxis_title="count",
                          title=f"Observed dCor = {_f(dcor, 3)}")
        blocks.append(figure("Permutation null", fig))
    p = r.get("p_value")
    if p is not None and p < alpha and dcor is not None and pearson is not None \
            and dcor > abs(pearson) + 0.05:
        blocks.append(warning("Distance dependence exceeds the linear correlation — "
                              "the relationship is likely **non-linear**."))
    elif p is not None and p < alpha:
        blocks.append(success(f"Significant dependence (p = {_f(p, 4)})."))
    else:
        blocks.append(info(f"No significant dependence (p = {_f(p, 4)})."))
    steps = [
        step(1, "Pairwise distance matrices",
             subresult=f"a_ij = |x_i − x_j|, b_ij = |y_i − y_j| (n = {r.get('n')})"),
        step(2, "Double-centre both matrices", r"A_{ij}, B_{ij} \text{ centred}"),
        step(3, "Distance covariance and correlation",
             rf"\operatorname{{dCor}}^2 = {_f((dcor or 0) ** 2)}"),
        step(4, "Permutation test",
             subresult=f"{format_p_value(p)} ({r.get('B')} permutations)"),
    ]
    return result("distance_correlation",
                  f"Distance Correlation — {params.get('x_col')} vs {params.get('y_col')}",
                  blocks, steps=steps)


def _assemble_exact_2x2(action: str, title: str, r: dict[str, Any],
                        params: dict[str, Any], footnote: str,
                        has_statistic: bool) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    rl = list(r.get("row_labels") or ["Row 1", "Row 2"])
    p1, p2 = r.get("p1") or 0.0, r.get("p2") or 0.0
    rows = []
    if has_statistic:
        rows.append(["Wald statistic", _f(r.get("statistic"))])
    rows += [
        ["p-value", format_p_value(r.get("p_value"))],
        [f"{rl[0]} successes/n", f"{int(r.get('s1') or 0)}/{r.get('n1')} ({p1:.1%})"],
        [f"{rl[1]} successes/n", f"{int(r.get('s2') or 0)}/{r.get('n2')} ({p2:.1%})"],
        ["Observed difference", f"{p1 - p2:+.3f}"],
    ]
    blocks = [
        table(title, [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              rows, footnote=footnote),
    ]
    p = r.get("p_value")
    blocks.append(success(f"Proportions differ significantly (p < {alpha}).")
                  if (p is not None and p < alpha)
                  else info(f"No significant difference (α = {alpha})."))
    fig = go.Figure()
    fig.add_trace(go.Bar(x=rl, y=[p1, p2], name="Proportion",
                         marker_color=["#4C78A8", "#F58518"]))
    fig.update_layout(template="plotly_dark", height=360, yaxis_title="Proportion",
                      yaxis_range=[0, 1])
    blocks.append(figure("Group proportions", fig))
    steps = [
        step(1, "State the hypotheses", r"H_0: p_1 = p_2 \quad H_1: p_1 \neq p_2"),
        step(2, "Group proportions", rf"\hat{{p}}_1 = {_f(p1)}, \quad \hat{{p}}_2 = {_f(p2)}"),
        step(3, "Observed difference", rf"\hat{{p}}_1 - \hat{{p}}_2 = {p1 - p2:+.4f}"),
    ]
    if has_statistic:
        steps.append(step(4, "Wald statistic", rf"W = {_f(r.get('statistic'))}"))
    nxt = len(steps) + 1
    steps.append(step(nxt, "Unconditional exact p-value", subresult=format_p_value(p)))
    steps.append(step(nxt + 1, "Decision",
                      subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                                 else f"fail to reject H₀ (p ≥ {alpha})")))
    return result(action, title, blocks, steps=steps)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "independent_ttest": {
        "action": "ttest_independent",
        "roles": ["dv", "group"],
        "options": ["group1", "group2", "alpha", "tails"],
        "builder": lambda action, r, params: _assemble_independent_ttest(r, params),
    },
    "welch_ttest": {
        "action": "ttest_welch",
        "roles": ["dv", "group"],
        "options": ["group1", "group2", "alpha", "tails"],
        "builder": lambda action, r, params: _assemble_welch(r, params),
    },
    "one_sample_ttest": {
        "action": "ttest_one_sample",
        "roles": ["dv"],
        "options": ["mu", "alpha", "tails"],
        "builder": lambda action, r, params: _assemble_one_sample(r, params),
    },
    "paired_ttest": {
        "action": "ttest_paired",
        "roles": ["dv1", "dv2"],
        "options": ["alpha", "tails"],
        "builder": lambda action, r, params: _assemble_paired(r, params),
    },
    "f_test_variances": {
        "action": "ftest_variances",
        "roles": ["dv", "group"],
        "options": ["group1", "group2", "alpha"],
        "builder": lambda action, r, params: _assemble_ftest(r, params),
    },
    "one_sample_z_test": {
        "action": "ztest_one_sample",
        "roles": ["dv"],
        "options": ["mu", "sigma", "alpha", "tails"],
        "builder": lambda action, r, params: _assemble_ztest(r, params),
    },
    "one_way_anova": {
        "action": "anova_one_way",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_anova_one_way(r, params),
    },
    "welch_anova": {
        "action": "welch_anova",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_welch_anova(r, params),
    },
    "two_way_anova": {
        "action": "anova_two_way",
        "roles": ["dv", "factor_a", "factor_b"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_two_way(r, params),
    },
    "ancova": {
        "action": "ancova",
        "roles": ["dv", "group", "covariate"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_ancova(r, params),
    },
    "repeated_measures_anova": {
        "action": "repeated_measures_anova",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_rm_anova(r, params),
    },
    "mann_whitney": {
        "action": "mann_whitney",
        "roles": ["dv", "group"],
        "options": ["group1", "group2", "alpha", "tails", "method"],
        "builder": lambda action, r, params: _assemble_mann_whitney(r, params),
    },
    "kruskal_wallis": {
        "action": "kruskal_wallis",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_kruskal(r, params),
    },
    "wilcoxon_paired": {
        "action": "wilcoxon_paired",
        "roles": ["dv1", "dv2"],
        "options": ["alpha", "tails", "method"],
        "builder": lambda action, r, params: _assemble_wilcoxon_paired(r, params),
    },
    "two_sample_ks": {
        "action": "two_sample_ks",
        "roles": ["dv", "group"],
        "options": ["group1", "group2", "alpha"],
        "builder": lambda action, r, params: _assemble_ks(r, params),
    },
    "one_sample_wilcoxon": {
        "action": "one_sample_wilcoxon",
        "roles": ["dv"],
        "options": ["mu", "alpha", "tails", "method"],
        "builder": lambda action, r, params: _assemble_one_sample_wilcoxon(r, params),
    },
    "sign_test_one_sample": {
        "action": "sign_test_one_sample",
        "roles": ["dv"],
        "options": ["theta", "alpha"],
        "builder": lambda action, r, params: _assemble_sign_one(r, params),
    },
    "sign_test_paired": {
        "action": "sign_test_paired",
        "roles": ["dv1", "dv2"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_sign_paired(r, params),
    },
    "friedman": {
        "action": "friedman",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_friedman(r, params),
    },
    "moods_median": {
        "action": "moods_median",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_moods_median(r, params),
    },
    "brunner_munzel": {
        "action": "brunner_munzel",
        "roles": ["dv", "group"],
        "options": ["group1", "group2", "alpha"],
        "builder": lambda action, r, params: _assemble_brunner_munzel(r, params),
    },
    "mann_kendall": {
        "action": "mann_kendall",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_mann_kendall(r, params),
    },
    "chi_square_gof": {
        "action": "chi_square_gof",
        "roles": ["dv"],
        "options": ["expected", "alpha"],
        "builder": lambda action, r, params: _assemble_chi_gof(r, params),
    },
    "chi_square_2x2": {
        "action": "chi_square_2x2",
        "roles": ["col1", "col2"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_chi_2x2(r, params),
    },
    "chi_square_independence": {
        "action": "chi_square_independence",
        "roles": ["col1", "col2"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_chi_indep(r, params),
    },
    "mcnemar_test": {
        "action": "mcnemar_test",
        "roles": ["col1", "col2"],
        "options": ["correction", "alpha"],
        "builder": lambda action, r, params: _assemble_mcnemar(r, params),
    },
    "fisher_exact_test": {
        "action": "fisher_exact_test",
        "roles": ["col1", "col2"],
        "options": ["alpha", "tails"],
        "builder": lambda action, r, params: _assemble_fisher(r, params),
    },
    "cmh_test": {
        "action": "cmh_test",
        "roles": ["outcome", "exposure", "strata"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_cmh(r, params),
    },
    "one_sample_proportion": {
        "action": "one_sample_proportion",
        "roles": ["dv"],
        "options": ["success", "p0", "alpha", "tails"],
        "builder": lambda action, r, params: _assemble_one_prop(r, params),
    },
    "two_sample_proportion": {
        "action": "two_sample_proportion",
        "roles": ["dv", "group"],
        "options": ["success", "group1", "group2", "alpha"],
        "builder": lambda action, r, params: _assemble_two_prop(r, params),
    },
    "g_test_gof": {
        "action": "g_test_gof",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_gtest(r, params),
    },
    "cochrans_q": {
        "action": "cochrans_q",
        "roles": [],
        "multi": ["variables"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_cochran_q(r, params),
    },
    "stuart_maxwell": {
        "action": "stuart_maxwell",
        "roles": ["col1", "col2"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_stuart_maxwell(r, params),
    },
    "pearson_correlation": {
        "action": "pearson_correlation",
        "roles": ["x_col", "y_col"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_pearson(r, params),
    },
    "spearman_correlation": {
        "action": "spearman_correlation",
        "roles": ["x_col", "y_col"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_spearman(r, params),
    },
    "kendall_tau_b": {
        "action": "kendall_tau_b",
        "roles": ["x_col", "y_col"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_kendall(r, params),
    },
    "point_biserial": {
        "action": "point_biserial",
        "roles": ["dv", "group"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_point_biserial(r, params),
    },
    "partial_correlation": {
        "action": "partial_correlation",
        "roles": ["x_col", "y_col"],
        "multi": ["covariates"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_partial(r, params),
    },
    "semipartial_correlation": {
        "action": "semipartial_correlation",
        "roles": ["x_col", "y_col"],
        "multi": ["covariates"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_semipartial(r, params),
    },
    "distance_correlation": {
        "action": "distance_correlation",
        "roles": ["x_col", "y_col"],
        "options": ["permutations", "seed", "alpha"],
        "builder": lambda action, r, params: _assemble_distance(r, params),
    },
    "barnard_exact_test": {
        "action": "barnard_exact_test",
        "roles": ["col1", "col2"],
        "options": ["alpha", "tails"],
        "builder": lambda action, r, params: _assemble_exact_2x2(
            "barnard_exact_test", "Barnard's Exact Test", r, params,
            "Unconditional exact test; uniformly more powerful than Fisher's for "
            "2×2 tables.", True),
    },
    "boschloo_exact_test": {
        "action": "boschloo_exact_test",
        "roles": ["col1", "col2"],
        "options": ["alpha", "tails"],
        "builder": lambda action, r, params: _assemble_exact_2x2(
            "boschloo_exact_test", "Boschloo's Exact Test", r, params,
            "Uses Fisher's p-value as the test statistic; uniform power advantage "
            "over Fisher's.", False),
    },
}

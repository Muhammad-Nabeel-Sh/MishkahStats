"""Effect-size tests (P1 quick wins).

Two-group effect sizes (parametric *and* non-parametric) and omnibus effect
sizes across k groups. Pure functions ``(df, spec, params) -> Result``.
"""

from __future__ import annotations

import numpy as np
from scipy import stats as sps
import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, success, table, warning, ci, num


def _two_groups(df, dv, group, group1=None, group2=None):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    if len(levels) < 2:
        raise ValueError("The grouping variable needs at least two levels.")
    g1 = group1 if group1 in levels else levels[0]
    g2 = group2 if (group2 in levels and group2 != g1) else next(l for l in levels if l != g1)
    a = sub[sub[group] == g1][dv].to_numpy(dtype=float)
    b = sub[sub[group] == g2][dv].to_numpy(dtype=float)
    if len(a) < 2 or len(b) < 2:
        raise ValueError("Each group needs at least two observations.")
    return a, b, g1, g2


def _cliffs_delta(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Cliff's δ and a percentile-bootstrap 95% CI (deterministic seed)."""
    n1, n2 = len(a), len(b)
    d = float((np.sign(a[:, None] - b[None, :])).sum() / (n1 * n2))
    rng = np.random.default_rng(12345)
    boot = np.empty(1000)
    for i in range(1000):
        ai = a[rng.integers(0, n1, n1)]
        bi = b[rng.integers(0, n2, n2)]
        boot[i] = (np.sign(ai[:, None] - bi[None, :])).sum() / (n1 * n2)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return d, float(lo), float(hi)


def effect_sizes_two_group(df, dataset_id, dv, group, group1=None, group2=None,
                           alpha: float = 0.05, **_):
    a, b, g1, g2 = _two_groups(df, dv, group, group1, group2)
    n1, n2 = len(a), len(b)
    m1, m2 = float(a.mean()), float(b.mean())
    s1, s2 = float(a.std(ddof=1)), float(b.std(ddof=1))

    pooled = np.sqrt(((n1 - 1) * s1**2 + (n2 - 1) * s2**2) / (n1 + n2 - 2))
    d = (m1 - m2) / pooled if pooled > 0 else np.nan
    j = 1 - 3 / (4 * (n1 + n2) - 9)
    g = d * j
    glass = (m1 - m2) / s2 if s2 > 0 else np.nan

    # point-biserial r from the independent t-test
    t, p = sps.ttest_ind(a, b, equal_var=False)
    dfree = n1 + n2 - 2
    rpb = np.sqrt(t**2 / (t**2 + dfree)) * np.sign(m1 - m2)

    delta, dlo, dhi = _cliffs_delta(a, b)
    a12 = (delta + 1) / 2  # Vargha–Delaney probability of superiority

    # approximate CI for Cohen's d (normal approximation)
    se_d = np.sqrt((n1 + n2) / (n1 * n2) + d**2 / (2 * (n1 + n2))) if np.isfinite(d) else np.nan
    z = sps.norm.ppf(1 - alpha / 2)
    d_ci = (d - z * se_d, d + z * se_d)

    def mag(x: float) -> str:
        ax = abs(x)
        return "negligible" if ax < 0.2 else "small" if ax < 0.5 else "medium" if ax < 0.8 else "large"

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"},
             {"name": "Median", "type": "float", "format": ".3f"}],
            [[str(g1), n1, m1, s1, float(np.median(a))],
             [str(g2), n2, m2, s2, float(np.median(b))]],
        ),
        table(
            "Standardised effect sizes",
            [{"name": "Measure", "type": "str"}, {"name": "Estimate", "type": "str"},
             {"name": "95% CI", "type": "str"}, {"name": "Magnitude", "type": "str"}],
            [
                ["Cohen's d", num(d, ".3f"), ci(d_ci[0], d_ci[1], ".3f"), mag(d)],
                ["Hedges' g (small-sample)", num(g, ".3f"), "—", mag(g)],
                ["Glass's Δ (control SD)", num(glass, ".3f"), "—", mag(glass)],
                ["Point-biserial r", num(rpb, ".3f"), "—", mag(rpb)],
            ],
            footnote=f"Positive values mean “{g1}” > “{g2}”. Cohen's d CI uses a normal approximation.",
        ),
        table(
            "Non-parametric / rank effect sizes",
            [{"name": "Measure", "type": "str"}, {"name": "Estimate", "type": "str"},
             {"name": "95% CI", "type": "str"}, {"name": "Interpretation", "type": "str"}],
            [
                ["Cliff's δ", num(delta, ".3f"), ci(dlo, dhi, ".3f"),
                 "P(a>b) − P(a<b)"],
                ["Vargha–Delaney A", num(a12, ".3f"), "—",
                 f"{a12 * 100:.0f}% chance a random “{g1}” exceeds a random “{g2}”"],
                ["Rank-biserial r", num(delta, ".3f"), ci(dlo, dhi, ".3f"),
                 "same as Cliff's δ (independent samples)"],
            ],
            footnote="Non-parametric sizes make no normality assumption — prefer them for skewed data.",
        ),
    ]
    blocks.append(success(
        f"Best summary: a difference of {m1 - m2:+.3f} units between “{g1}” and “{g2}”, "
        f"Cohen's d = {d:.2f} ({mag(d)}), with {a12 * 100:.0f}% probability of superiority."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=a, name=str(g1), boxmean="sd", marker_color="#4da3ff"))
    fig.add_trace(go.Box(y=b, name=str(g2), boxmean="sd", marker_color="#f58518"))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title=f"{dv} by {group} (Cohen's d = {d:.2f})")
    blocks.append(figure("Boxplots", fig))

    steps = [
        step(1, "Group means",
             subresult=f"{g1}: {m1:.4f} (SD {s1:.4f}, n {n1}); {g2}: {m2:.4f} (SD {s2:.4f}, n {n2})"),
        step(2, "Pooled standard deviation",
             r"s_p = \sqrt{\frac{(n_1-1)s_1^2+(n_2-1)s_2^2}{n_1+n_2-2}} = " + f"{pooled:.4f}"),
        step(3, "Cohen's d",
             r"d = \frac{\bar{x}_1-\bar{x}_2}{s_p} = " + f"{d:.4f}"),
        step(4, "Hedges' g (bias-corrected)",
             r"g = d\left(1-\frac{3}{4(n_1+n_2)-9}\right) = " + f"{g:.4f}"),
        step(5, "Cliff's δ",
             r"\delta = P(x_1>x_2)-P(x_1<x_2) = " + f"{delta:.4f}"),
    ]
    return result("effect_sizes_two_group", f"Effect Sizes — {dv} by {group}", blocks,
                  dataset_id, steps=steps)


def effect_size_generalized_eta(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    groups = [g[dv].to_numpy(dtype=float) for _, g in sub.groupby(group)]
    groups = [g for g in groups if len(g) >= 2]
    k = len(groups)
    if k < 2:
        raise ValueError("Need at least two groups with two or more observations.")
    n = sum(len(g) for g in groups)

    grand = np.concatenate(groups)
    ss_total = float(((grand - grand.mean()) ** 2).sum())
    ss_between = float(sum(len(g) * (g.mean() - grand.mean()) ** 2 for g in groups))
    ss_within = ss_total - ss_between
    df_b, df_w = k - 1, n - k
    ms_within = ss_within / df_w if df_w > 0 else np.nan

    eta2 = ss_between / ss_total if ss_total > 0 else np.nan
    omega2 = (ss_between - df_b * ms_within) / (ss_total + ms_within) if ss_total + ms_within > 0 else np.nan

    f, p = sps.f_oneway(*groups)
    h, hp = sps.kruskal(*groups)
    epsilon2 = (h - k + 1) / (n - k) if n > k else np.nan  # rank-based (ε²_R)

    def mag(x: float) -> str:
        ax = abs(x)
        return "negligible" if ax < 0.01 else "small" if ax < 0.06 else "medium" if ax < 0.14 else "large"

    blocks = [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[str(name), len(g), float(g.mean()), float(g.std(ddof=1))]
             for (name, _), g in zip(sub.groupby(group), groups)],
        ),
        table(
            "Omnibus effect sizes",
            [{"name": "Measure", "type": "str"}, {"name": "Estimate", "type": "str"},
             {"name": "Magnitude", "type": "str"}],
            [
                ["Eta squared (η²)", num(eta2, ".4f"), mag(eta2)],
                ["Omega squared (ω², less biased)", num(omega2, ".4f"), mag(omega2)],
                ["Rank epsilon squared (ε²_R)", num(epsilon2, ".4f"), mag(epsilon2)],
                ["ANOVA F", num(f, ".3f"), f"{format_p_value(p)}"],
                ["Kruskal–Wallis H", num(h, ".3f"), f"{format_p_value(hp)}"],
            ],
            footnote="η²/ω² are parametric; ε²_R uses ranks (Kruskal–Wallis) and is robust to non-normality.",
        ),
    ]
    verdict = "significant" if p < alpha else "not significant"
    blocks.append(
        success(f"Groups differ ({verdict}, F = {f:.2f}, {format_p_value(p)}), "
                f"explaining about {eta2 * 100:.1f}% of the variance (η² = {eta2:.3f}, {mag(eta2)})."))

    fig = go.Figure()
    for (name, _), g in zip(sub.groupby(group), groups):
        fig.add_trace(go.Box(y=g, name=str(name), boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title=f"{dv} by {group} (η² = {eta2:.3f})")
    blocks.append(figure("Boxplots", fig))

    steps = [
        step(1, "Sum of squares",
             subresult=f"SS_between = {ss_between:.4f}; SS_within = {ss_within:.4f}; SS_total = {ss_total:.4f}"),
        step(2, "Eta squared",
             r"\eta^2 = \frac{SS_{between}}{SS_{total}} = " + f"{eta2:.4f}"),
        step(3, "Omega squared",
             r"\omega^2 = \frac{SS_{between}-(k-1)MS_{within}}{SS_{total}+MS_{within}} = " + f"{omega2:.4f}"),
        step(4, "Rank epsilon squared",
             r"\varepsilon^2_R = \frac{H-k+1}{n-k} = " + f"{epsilon2:.4f}"),
    ]
    return result("effect_size_generalized_eta", f"Effect Sizes — {dv} across {k} groups",
                  blocks, dataset_id, steps=steps)

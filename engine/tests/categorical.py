"""Ported categorical tests (Phase 3 batch 4).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute
(features/widgets/categorical.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import (
    ci,
    figure,
    format_p_value,
    group_colors,
    info,
    num,
    result,
    step,
    table,
    warning,
)
from results import success as success_block

_TAILS_MAP = {"two": "two-sided", "greater": "greater", "less": "less"}


def _two_way_table(df, c1, c2):
    """Crosstab of two categorical columns (complete cases)."""
    sub = df[[c1, c2]].dropna()
    ct = pd.crosstab(sub[c1], sub[c2])
    return ct.values.astype(float), [str(l) for l in ct.index], [str(l) for l in ct.columns]


def _require_2x2(table, test_name):
    if table.shape != (2, 2):
        raise ValueError(
            f"{test_name} requires a 2×2 contingency table; "
            "select two binary categorical variables."
        )


def _contingency_figure(table, row_labels, col_labels, title="Contingency Table",
                        colorscale="Blues"):
    fig = go.Figure(data=go.Heatmap(
        z=table, text=table.astype(int), texttemplate="%{text}",
        x=col_labels, y=row_labels, colorscale=colorscale, showscale=False,
    ))
    fig.update_layout(template="plotly_dark", height=340, title=title)
    return fig


def _obs_exp_bars(cells, observed, expected, title):
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Observed", x=cells, y=observed,
                         marker_color="rgba(54,162,235,0.7)"))
    fig.add_trace(go.Bar(name="Expected", x=cells, y=expected,
                         marker_color="rgba(255,99,71,0.7)"))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Cell", yaxis_title="Count", barmode="group",
                      title=title)
    return fig


# =========================
# ONE-SAMPLE PROPORTIONS
# =========================

def _resolve_success(sub, dv, success):
    levels = sub[dv].unique().tolist()
    if success in levels:
        return success
    for cand in (1, "1", True, "True", "yes", "Yes"):
        if cand in levels:
            return cand
    return levels[1] if len(levels) > 1 else (levels[0] if levels else None)


def one_sample_proportion(df, dataset_id, dv, success=None, p0: float = 0.5,
                          alpha: float = 0.05, tails: str = "two", **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    if not (0 < p0 < 1):
        raise ValueError("Hypothesized proportion p₀ must be between 0 and 1.")
    sub = df[[dv]].dropna()
    n = len(sub)
    if n < 5:
        raise ValueError("Need at least 5 observations.")
    success_val = _resolve_success(sub, dv, success)
    if success_val is None:
        raise ValueError(f"Column '{dv}' has no categories.")
    k = int((sub[dv] == success_val).sum())

    p_hat = k / n
    se = np.sqrt(p0 * (1 - p0) / n)
    z = (p_hat - p0) / se if se > 0 else 0.0
    alt = _TAILS_MAP.get(tails, "two-sided")
    res = sps.binomtest(k, n, p0, alternative=alt)
    z_crit = sps.norm.ppf(1 - alpha / 2)
    se_hat = np.sqrt(p_hat * (1 - p_hat) / n)
    ci = (p_hat - z_crit * se_hat, p_hat + z_crit * se_hat)

    blocks = [
        table(
            "One-Sample Proportion Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                [f"Successes ('{success_val}')", f"{k}"],
                ["Sample size (n)", f"{n}"],
                ["Observed proportion", num(p_hat, ".4f")],
                ["Hypothesized proportion (p₀)", f"{p0:g}"],
                ["Difference", f"{p_hat - p0:+.4f}"],
                ["z-approximation", num(z, ".4f")],
                ["Exact p-value (binomial)", format_p_value(res.pvalue)],
                [f"{int((1 - alpha) * 100)}% CI lower", num(ci[0], ".4f")],
                [f"{int((1 - alpha) * 100)}% CI upper", num(ci[1], ".4f")],
            ],
            footnote=f"Exact binomial test (alternative: {alt}); normal-approximation CI.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Proportion differs significantly from {p0:g} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference from {p0:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=["Expected", "Observed"], y=[p0, p_hat],
                         marker_color=["rgba(255,99,71,0.7)", "rgba(54,162,235,0.7)"]))
    fig.add_trace(go.Scatter(x=["Observed"], y=[p_hat], mode="markers",
                             error_y=dict(type="data", symmetric=True,
                                          array=[1.96 * np.sqrt(p_hat * (1 - p_hat) / n)],
                                          color="#4C78A8"),
                             marker=dict(size=8, color="#4C78A8"), showlegend=False))
    fig.update_layout(template="plotly_dark", height=380, yaxis=dict(range=[0, 1]),
                      title="Expected vs observed proportion")
    blocks.append(figure("Proportion comparison", fig))

    steps = [
        step(1, "State the hypotheses",
             rf"H_0: p = {p0:g} \quad \text{{vs}} \quad H_1: p \neq {p0:g}"),
        step(2, "Compute the observed proportion",
             rf"\hat{{p}} = \frac{{k}}{{n}} = \frac{{{k}}}{{{n}}} = {p_hat:.4f}"),
        step(3, "Standard error under H0 and z-approximation",
             rf"SE = \sqrt{{\frac{{p_0(1-p_0)}}{{n}}}} = \sqrt{{\frac{{{p0:g}(1-{p0:g})}}{{{n}}}}} = {se:.4f}, \quad "
             rf"z = \frac{{\hat{{p}} - p_0}}{{SE}} = {z:.4f}"),
        step(4, "Find the exact binomial p-value",
             rf"p = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(6, f"{int((1 - alpha) * 100)}% confidence interval",
                      rf"\hat{{p}} \pm z_{{1-\alpha/2}} \sqrt{{\frac{{\hat{{p}}(1-\hat{{p}})}}{{n}}}} = [{ci[0]:.4f}, {ci[1]:.4f}]"))
    return result("one_sample_proportion", "One-sample Proportion Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def binomial_test(df, dataset_id, dv, success=None, p0: float = 0.5,
                  alpha: float = 0.05, tails: str = "two", **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    if not (0 < p0 < 1):
        raise ValueError("Hypothesized probability p₀ must be between 0 and 1.")
    sub = df[[dv]].dropna()
    n = len(sub)
    success_val = _resolve_success(sub, dv, success)
    if success_val is None:
        raise ValueError(f"Column '{dv}' has no categories.")
    k = int((sub[dv] == success_val).sum())

    alt = _TAILS_MAP.get(tails, "two-sided")
    res = sps.binomtest(k, n, p0, alternative=alt)
    ci = res.proportion_ci(confidence_level=1 - alpha)

    blocks = [
        table(
            "Binomial Test (Exact)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Observed proportion", num(k / n, ".4f")],
                ["Hypothesized p₀", f"{p0:g}"],
                ["Successes", f"{k}"],
                ["Trials (n)", f"{n}"],
                [f"{int((1 - alpha) * 100)}% CI lower", num(ci.low, ".4f")],
                [f"{int((1 - alpha) * 100)}% CI upper", num(ci.high, ".4f")],
                ["Exact p-value", format_p_value(res.pvalue)],
            ],
            footnote=f"Exact binomial test (alternative: {alt}); Clopper-Pearson confidence interval.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Proportion differs significantly from {p0:g} (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference from {p0:g} (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=["Expected", "Observed"], y=[p0, k / n],
                         marker_color=["rgba(255,99,71,0.7)", "rgba(54,162,235,0.7)"]))
    fig.add_hline(y=p0, line_dash="dash", line_color="#E45756",
                  annotation_text=f"p₀ = {p0:g}")
    fig.update_layout(template="plotly_dark", height=360, yaxis=dict(range=[0, 1]))
    blocks.append(figure("Proportion comparison", fig))

    steps = [
        step(1, "State the hypotheses",
             rf"H_0: p = {p0:g} \quad \text{{vs}} \quad H_1: p \neq {p0:g}"),
        step(2, "Observed successes and proportion",
             rf"k = {k}, \quad n = {n}, \quad \hat{{p}} = \frac{{k}}{{n}} = {k / n:.4f}"),
        step(3, "Exact binomial probability under H0",
             rf"p = {res.pvalue:.6f} \quad (\text{{alternative: {alt}}})"),
    ]
    if res.pvalue < alpha:
        steps.append(step(4, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(4, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(5, f"{int((1 - alpha) * 100)}% Clopper-Pearson interval",
                      rf"[{ci.low:.4f}, {ci.high:.4f}]"))
    return result("binomial_test", "Binomial Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def multinomial_test(df, dataset_id, dv, alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    sub = df[[dv]].dropna()
    vc = sub[dv].value_counts()
    categories = [str(l) for l in vc.index]
    observed = vc.to_numpy(dtype=float)
    if len(observed) < 3:
        raise ValueError("Multinomial Test needs at least 3 categories.")
    expected = np.full_like(observed, observed.sum() / len(observed))
    chi2, p = sps.chisquare(observed)
    df_m = len(observed) - 1
    n_m = int(observed.sum())

    blocks = [
        table(
            "Multinomial Test",
            [{"name": "Category", "type": "str"}, {"name": "Observed", "type": "int"},
             {"name": "Expected (uniform)", "type": "float", "format": ".2f"}],
            [[c, int(o), e] for c, o, e in zip(categories, observed, expected)],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", num(chi2, ".4f")],
                ["df", f"{df_m}"],
                ["p-value", format_p_value(p)],
            ],
            footnote="H₀: all categories are equally likely. Uses the χ² approximation (exact enumeration available in the legacy app).",
        ),
    ]
    if p < alpha:
        blocks.append(success_block(f"Observed proportions differ from uniform (p < {alpha})."))
    else:
        blocks.append(info(f"No significant deviation from uniform (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=categories, y=observed, name="Observed",
                         marker_color=group_colors(len(categories))))
    fig.add_trace(go.Scatter(x=categories, y=expected, mode="lines+markers",
                             name="Expected (uniform)",
                             line=dict(color="#E45756", width=3, dash="dash")))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Category",
                      yaxis_title="Count", title=f"Observed vs expected (n={n_m})")
    blocks.append(figure("Observed vs expected", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{all categories are equally likely} \quad \text{vs} \quad H_1: \text{they are not}"),
        step(2, "Expected frequency per category",
             rf"E = \frac{{N}}{{k}} = \frac{{{n_m}}}{{{len(observed)}}} = {expected[0]:.4f}"),
        step(3, "Compute the chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O-E)^2}}{{E}} = {chi2:.4f}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {len(observed)} - 1 = {df_m}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{df_m}}} > {chi2:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("multinomial_test", "Multinomial Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def gof_proportions(spec, categories):
    """Expected proportions from "a=9, b=3" (by category) or "9, 3, 3, 1" (in order); None if blank."""
    spec = str(spec or "").strip()
    if not spec:
        return None
    parts = [t.strip() for t in spec.replace(";", ",").split(",") if t.strip()]
    if all("=" in t for t in parts):
        given = {k.strip(): float(v) for k, v in (t.split("=", 1) for t in parts)}
        missing = [c for c in categories if c not in given]
        if missing:
            raise ValueError(f"No expected proportion for: {', '.join(missing)}")
        w = np.array([given[c] for c in categories], float)
    else:
        w = np.array([float(t) for t in parts], float)
        if len(w) != len(categories):
            raise ValueError(f"Give {len(categories)} expected proportions (one per category: "
                             f"{', '.join(categories)}).")
    if not np.all(np.isfinite(w)) or np.any(w <= 0):
        raise ValueError("Expected proportions must be positive numbers.")
    return w / w.sum()


def chi_square_gof(df, dataset_id, dv, alpha: float = 0.05, expected=None, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    sub = df[[dv]].dropna()
    vc = sub[dv].astype(str).value_counts().sort_index()
    categories = [str(l) for l in vc.index]
    observed = vc.to_numpy(dtype=float)
    if len(observed) < 2:
        raise ValueError("Chi-Square GOF needs at least 2 categories.")
    prob = gof_proportions(expected, categories)
    expected = observed.sum() * prob if prob is not None else np.full_like(observed, observed.mean())
    chi2, p = sps.chisquare(observed, expected)
    n_gof = observed.sum()
    k_gof = len(observed)
    df_gof = k_gof - 1
    cramer_v = np.sqrt(chi2 / (n_gof * (k_gof - 1))) if n_gof > 0 and k_gof > 1 else 0.0

    blocks = [
        table(
            "Chi-Square Goodness-of-Fit",
            [{"name": "Category", "type": "str"}, {"name": "Observed", "type": "int"},
             {"name": "Expected", "type": "float", "format": ".2f"}],
            [[c, int(o), e] for c, o, e in zip(categories, observed, expected)],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", num(chi2, ".4f")],
                ["df", f"{df_gof}"],
                ["p-value", format_p_value(p)],
                ["Cramér's V", num(cramer_v, ".4f")],
            ],
            footnote=("H₀: observed frequencies match the expected proportions given." if prob is not None
                      else "H₀: observed frequencies match a uniform distribution."),
        ),
    ]
    if p < alpha:
        blocks.append(success_block(f"Observed frequencies differ from expected (p < {alpha})."))
    else:
        blocks.append(info(f"No significant deviation from expected (α = {alpha})."))

    blocks.append(figure("Observed vs expected",
                         _obs_exp_bars(categories, observed, expected, "Observed vs expected")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{observed frequencies match the uniform distribution} \quad \text{vs} \quad H_1: \text{they differ}"),
        step(2, "Expected frequency per category",
             rf"E = \frac{{N}}{{k}} = \frac{{{n_gof:.0f}}}{{{k_gof}}} = {observed.mean():.4f}"),
        step(3, "Compute the chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O-E)^2}}{{E}} = {chi2:.4f}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {k_gof} - 1 = {df_gof}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{df_gof}}} > {chi2:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (Cramer's V)",
                      rf"V = \sqrt{{\frac{{\chi^2}}{{n(k-1)}}}} = {cramer_v:.4f}"))
    return result("chi_square_gof", "Chi-Square Goodness-of-Fit Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def poisson_gof(df, dataset_id, dv, alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = pd.to_numeric(df[dv], errors="coerce").dropna().to_numpy(dtype=float)
    if len(x) < 10:
        raise ValueError("Need at least 10 observations.")
    if not np.all(x >= 0) or not np.all(x == np.floor(x)):
        raise ValueError("Poisson GOF needs non-negative integer counts.")

    lam = float(np.mean(x))
    if lam <= 0:
        raise ValueError("Mean must be positive.")
    max_k = int(np.max(x))
    bins = np.arange(max_k + 1)
    observed = np.array([np.sum(x == k) for k in bins], dtype=float)
    # The top bin is the open tail P(X >= max) so the expected counts sum to n.
    expected = np.array([sps.poisson.pmf(k, lam) for k in bins[:-1]]
                        + [sps.poisson.sf(max_k - 1, lam)]) * len(x)
    # Pool sparse upper bins so no expected cell is below 1.
    while len(expected) > 2 and expected[-1] < 1.0:
        observed[-2] += observed[-1]
        expected[-2] += expected[-1]
        observed = observed[:-1]
        expected = expected[:-1]
    df_pois = max(1, len(observed) - 2)
    chi2 = float(np.sum((observed - expected) ** 2 / expected))
    p = float(sps.chi2.sf(chi2, df_pois))
    vmr = np.var(x) / lam if lam > 0 else 1.0

    cat_labels = [str(int(bins[i])) for i in range(len(observed) - 1)] + [f"≥{int(bins[len(observed) - 1])}"]

    blocks = [
        table(
            "Poisson Goodness-of-Fit",
            [{"name": "Count", "type": "str"}, {"name": "Observed", "type": "int"},
             {"name": "Expected", "type": "float", "format": ".2f"}],
            [[cat_labels[i], int(observed[i]), expected[i]]
             for i in range(len(observed))],
            footnote=f"λ̂ = {lam:.3f} (sample mean). The last row is the upper tail; sparse upper bins are pooled so every expected count is ≥ 1.",
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["λ̂ (mean)", num(lam, ".4f")],
                ["χ²", num(chi2, ".4f")],
                ["df", f"{df_pois}"],
                ["p-value", format_p_value(p)],
                ["Variance/Mean ratio", num(vmr, ".3f")],
            ],
            footnote="df = (pooled categories) − 2 because λ is estimated from the data.",
        ),
    ]
    if p < alpha:
        blocks.append(warning(
            f"The data does NOT follow a Poisson distribution (p = {p:.4f}). "
            f"Variance/Mean ratio = {vmr:.3f}."))
        if vmr > 1.2:
            blocks.append(info(
                "Variance > mean indicates over-dispersion; consider Negative Binomial regression."))
    else:
        blocks.append(success_block(
            f"The data is consistent with a Poisson distribution (p = {p:.4f})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=cat_labels, y=observed, name="Observed",
                         marker_color=group_colors(len(cat_labels))))
    fig.add_trace(go.Scatter(x=cat_labels, y=expected, mode="lines+markers",
                             name="Poisson expected",
                             line=dict(color="#E45756", width=3)))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Count",
                      yaxis_title="Frequency")
    blocks.append(figure("Observed vs Poisson expected", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the data follow a Poisson distribution} \quad \text{vs} \quad H_1: \text{they do not}"),
        step(2, "Estimate the Poisson mean",
             rf"\hat{{\lambda}} = \bar{{x}} = {lam:.4f}"),
        step(3, "Expected frequencies from the Poisson pmf",
             subresult="; ".join(
                 f"{cat_labels[i]}: {expected[i]:.2f}" for i in range(len(observed)))),
        step(4, "Compute the chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O-E)^2}}{{E}} = {chi2:.4f}"),
        step(5, "Degrees of freedom (lambda estimated)",
             rf"df = k - 2 = {len(observed)} - 2 = {df_pois}"),
        step(6, "Find the p-value",
             rf"p = P(\chi^2_{{{df_pois}}} > {chi2:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Dispersion check (variance/mean)",
                      rf"\frac{{s^2}}{{\hat{{\lambda}}}} = {vmr:.4f}"))
    return result("poisson_gof", "Poisson Goodness-of-Fit Test", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# TWO-WAY / CONTINGENCY
# =========================

def chi_square_2x2(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    table_m, rows, cols = _two_way_table(df, col1, col2)
    _require_2x2(table_m, "Chi-Square Test (2×2)")
    chi2, p, dof, expected = sps.chi2_contingency(table_m)
    n_cs = table_m.sum()
    cramer_v = np.sqrt(chi2 / (n_cs * min(1, 1))) if n_cs > 0 else 0.0

    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": c, "type": "int"} for c in cols]],
            [[r, *[int(v) for v in table_m[i]]] for i, r in enumerate(rows)],
        ),
        table(
            "Chi-Square Test (2×2)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", num(chi2, ".4f")],
                ["df", f"{dof}"],
                ["p-value", format_p_value(p)],
                ["φ (effect size)", num(cramer_v, ".4f")],
            ],
            footnote="Yates' continuity correction applied (scipy default for 2×2).",
        ),
    ]
    if p < alpha:
        blocks.append(success_block(f"Association is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant association (α = {alpha})."))

    blocks.append(figure("Contingency heatmap", _contingency_figure(table_m, rows, cols)))
    cells = [f"{r} × {c}" for r in rows for c in cols]
    blocks.append(figure("Observed vs expected",
                         _obs_exp_bars(cells, table_m.flatten(), expected.flatten(),
                                       "Observed vs expected counts")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two variables are independent} \quad \text{vs} \quad H_1: \text{they are associated}"),
        step(2, "Expected count for each cell",
             rf"E_{{ij}} = \frac{{R_i C_j}}{{N}} = \frac{{R_i C_j}}{{{n_cs:.0f}}}"),
        step(3, "Compute the chi-square statistic (Yates' correction)",
             rf"\chi^2 = \sum \frac{{(|O-E|-0.5)^2}}{{E}} = {chi2:.4f}"),
        step(4, "Degrees of freedom",
             rf"df = (r-1)(c-1) = (2-1)(2-1) = {dof}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{dof}}} > {chi2:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (phi)",
                      rf"\phi = \sqrt{{\frac{{\chi^2}}{{N}}}} = {cramer_v:.4f}"))
    return result("chi_square_2x2", "Chi-Square Test (2×2)", blocks,
                  dataset_id=dataset_id, steps=steps)


def chi_square_independence(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    table_m, rows, cols = _two_way_table(df, col1, col2)
    if table_m.shape[0] < 2 or table_m.shape[1] < 2:
        raise ValueError("Each variable needs at least 2 categories.")
    chi2, p, dof, expected = sps.chi2_contingency(table_m, correction=False)
    n_cs = table_m.sum()
    k_min = min(table_m.shape[0] - 1, table_m.shape[1] - 1)
    cramer_v = np.sqrt(chi2 / (n_cs * k_min)) if n_cs > 0 and k_min > 0 else 0.0

    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": c, "type": "int"} for c in cols]],
            [[r, *[int(v) for v in table_m[i]]] for i, r in enumerate(rows)],
        ),
        table(
            "Chi-Square Test of Independence",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", num(chi2, ".4f")],
                ["df", f"{dof}"],
                ["p-value", format_p_value(p)],
                ["Cramér's V", num(cramer_v, ".4f")],
            ],
            footnote="No continuity correction (applies to r×c tables).",
        ),
    ]
    if p < alpha:
        blocks.append(success_block(f"Variables are associated (p < {alpha})."))
    else:
        blocks.append(info(f"No significant association (α = {alpha})."))

    blocks.append(figure("Contingency heatmap", _contingency_figure(table_m, rows, cols)))
    cells = [f"{r} × {c}" for r in rows for c in cols]
    blocks.append(figure("Observed vs expected",
                         _obs_exp_bars(cells, table_m.flatten(), expected.flatten(),
                                       "Observed vs expected counts")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two variables are independent} \quad \text{vs} \quad H_1: \text{they are associated}"),
        step(2, "Expected count for each cell",
             rf"E_{{ij}} = \frac{{R_i C_j}}{{N}} = \frac{{R_i C_j}}{{{n_cs:.0f}}}"),
        step(3, "Compute the chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O-E)^2}}{{E}} = {chi2:.4f}"),
        step(4, "Degrees of freedom",
             rf"df = (r-1)(c-1) = {dof}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{dof}}} > {chi2:.4f}) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "Effect size (Cramer's V)",
                      rf"V = \sqrt{{\frac{{\chi^2}}{{N \cdot \min(r-1, c-1)}}}} = {cramer_v:.4f}"))
    return result("chi_square_independence", "Chi-Square Test of Independence", blocks,
                  dataset_id=dataset_id, steps=steps)


def mcnemar_test(df, dataset_id, col1, col2, alpha: float = 0.05, correction: str = "yes", **_):
    from statsmodels.stats.contingency_tables import mcnemar

    table_m, rows, cols = _two_way_table(df, col1, col2)
    _require_2x2(table_m, "McNemar's Test")
    res = mcnemar(table_m, exact=False, correction=str(correction).lower() != "no")
    b_mc = table_m[0, 1]
    c_mc = table_m[1, 0]
    odds_ratio = b_mc / c_mc if c_mc > 0 else np.inf

    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": c, "type": "int"} for c in cols]],
            [[r, *[int(v) for v in table_m[i]]] for i, r in enumerate(rows)],
        ),
        table(
            "McNemar's Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ²", num(res.statistic, ".4f")],
                ["p-value", format_p_value(res.pvalue)],
                [f"b ({rows[0]}→{cols[1]})", f"{int(b_mc)}"],
                [f"c ({rows[1]}→{cols[0]})", f"{int(c_mc)}"],
                ["Odds ratio (b/c)", f"{odds_ratio:.3f}" if np.isfinite(odds_ratio) else "∞"],
            ],
            footnote="Tests marginal homogeneity of paired binary outcomes; χ² with continuity correction.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Marginal change is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant marginal change (α = {alpha})."))

    blocks.append(figure("Contingency heatmap", _contingency_figure(table_m, rows, cols)))
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[f"b ({rows[0]}→{cols[1]})", f"c ({rows[1]}→{cols[0]})"],
                         y=[b_mc, c_mc],
                         marker_color=["rgba(255,99,71,0.7)", "rgba(54,162,235,0.7)"]))
    fig.update_layout(template="plotly_dark", height=360,
                      xaxis_title="Discordant pair type", yaxis_title="Count")
    blocks.append(figure("Discordant pairs", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the paired marginal probabilities are equal} \quad \text{vs} \quad H_1: \text{they differ}"),
        step(2, "Identify the discordant pairs",
             subresult=f"b = {int(b_mc)} ({rows[0]}\u2192{cols[1]}); c = {int(c_mc)} ({rows[1]}\u2192{cols[0]})"),
        step(3, "Chi-square statistic with continuity correction",
             rf"\chi^2 = \frac{{(|b - c| - 1)^2}}{{b + c}} = {res.statistic:.4f}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_1 > {res.statistic:.4f}) = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(6, "Effect size (odds ratio)",
                      rf"OR = \frac{{b}}{{c}} = {odds_ratio:.4f}" if np.isfinite(odds_ratio)
                      else r"OR = \frac{b}{c} = \infty"))
    return result("mcnemar_test", "McNemar's Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def cochran_pairs(data) -> list[dict]:
    """Discordant counts for every pair of conditions (0/1 matrix, subjects × conditions)."""
    k = data.shape[1]
    return [{"i": i, "j": j, "b": int(np.sum((data[:, i] == 1) & (data[:, j] == 0))),
             "c": int(np.sum((data[:, i] == 0) & (data[:, j] == 1)))}
            for i in range(k) for j in range(i + 1, k)]


def cochran_posthoc_block(names, pairs, alpha):
    """Pairwise McNemar tests after Cochran's Q, with Holm and Bonferroni adjustment."""
    from statsmodels.stats.multitest import multipletests

    rows, exact = [], []
    for pr in pairs:
        b, c = int(pr["b"]), int(pr["c"])
        nd = b + c
        chi2 = (b - c) ** 2 / nd if nd else 0.0
        p = float(sps.binomtest(b, nd, 0.5).pvalue) if nd else 1.0
        exact.append(p)
        rows.append([f"{names[pr['i']]} vs {names[pr['j']]}", b, c, chi2])
    holm = multipletests(exact, method="holm")[1]
    bonf = multipletests(exact, method="bonferroni")[1]
    data = [[*r, format_p_value(p), format_p_value(h), format_p_value(bf),
             "Yes" if h < alpha else "No"]
            for r, p, h, bf in zip(rows, exact, holm, bonf)]
    return table(
        "Post-hoc: pairwise McNemar tests",
        [{"name": "Pair (A vs B)", "type": "str"}, {"name": "A = 1, B = 0", "type": "int"},
         {"name": "A = 0, B = 1", "type": "int"},
         {"name": "McNemar χ²", "type": "float", "format": ".3f"},
         {"name": "p (exact)", "type": "str"}, {"name": "p (Holm)", "type": "str"},
         {"name": "p (Bonferroni)", "type": "str"}, {"name": f"Differs (Holm, α = {alpha})", "type": "str"}],
        data,
        footnote="Each pair is tested on its discordant subjects with the exact binomial McNemar test; "
                 "χ² = (b − c)²/(b + c) is shown for reference. Holm's adjustment controls the "
                 "family-wise error and is never less powerful than Bonferroni.",
    )


def cochrans_q(df, dataset_id, variables, alpha: float = 0.05, **_):
    from statsmodels.stats.contingency_tables import cochrans_q as sm_cochrans_q

    if not variables or len(variables) < 2:
        raise ValueError("Cochran's Q needs at least 2 binary columns.")
    for col in variables:
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    data = sub.to_numpy()
    if len(data) < 3:
        raise ValueError("Need at least 3 complete subjects.")
    uniq = set(np.unique(data))
    if not uniq.issubset({0.0, 1.0}):
        raise ValueError("Cochran's Q requires binary (0/1) columns.")

    res = sm_cochrans_q(data)
    k = data.shape[1]
    means = data.mean(axis=0)

    blocks = [
        table(
            "Condition Proportions",
            [{"name": "Condition", "type": "str"}, {"name": "Proportion", "type": "float", "format": ".3f"}],
            [[c, means[i]] for i, c in enumerate(variables)],
        ),
        table(
            "Cochran's Q Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Q", num(res.statistic, ".4f")],
                ["df", f"{k - 1}"],
                ["p-value", format_p_value(res.pvalue)],
                ["Subjects", f"{len(data)}"],
                ["Conditions", f"{k}"],
            ],
            footnote="Tests whether k related binary outcomes have the same proportion.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Proportions differ significantly across conditions (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference among conditions (α = {alpha})."))
    if k >= 3:
        blocks.append(cochran_posthoc_block(variables, cochran_pairs(data), alpha))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=variables, y=means, name="Proportion",
                         marker_color=group_colors(len(variables))))
    fig.update_layout(template="plotly_dark", height=360, yaxis=dict(range=[0, 1]),
                      yaxis_title="Proportion", xaxis_title="Condition")
    blocks.append(figure("Condition proportions", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{all conditions have the same proportion} \quad \text{vs} \quad H_1: \text{at least one differs}"),
        step(2, "Compute the condition proportions",
             subresult="; ".join(f"{c}: {means[i]:.3f}" for i, c in enumerate(variables))),
        step(3, "Cochran's Q statistic",
             rf"Q = \frac{{(k-1)\left[k \sum_j T_j^2 - T^2\right]}}{{k T - \sum_i c_i^2}} = {res.statistic:.4f}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {k - 1}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{k - 1}}} > {res.statistic:.4f}) = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("cochrans_q", "Cochran's Q Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def fisher_exact_test(df, dataset_id, col1, col2, alpha: float = 0.05,
                      tails: str = "two", **_):
    table_m, rows, cols = _two_way_table(df, col1, col2)
    _require_2x2(table_m, "Fisher's Exact Test")
    or_f, p_f = sps.fisher_exact(table_m, alternative=_TAILS_MAP.get(tails, "two-sided"))
    log_or = np.log(or_f) if or_f > 0 else 0.0
    se_log_or = np.sqrt(np.sum(1 / table_m[table_m > 0])) if np.all(table_m > 0) else 0.0
    ci_low = np.exp(log_or - 1.96 * se_log_or) if se_log_or > 0 else 0.0
    ci_high = np.exp(log_or + 1.96 * se_log_or) if se_log_or > 0 else np.inf

    blocks = [
        table(
            "Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": c, "type": "int"} for c in cols]],
            [[r, *[int(v) for v in table_m[i]]] for i, r in enumerate(rows)],
        ),
        table(
            "Fisher's Exact Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Odds ratio", num(or_f, ".4f")],
                ["95% CI (OR)", ci(ci_low, ci_high, ".4f")],
                ["p-value", format_p_value(p_f)],
            ],
            footnote=f"Exact hypergeometric test (alternative: {_TAILS_MAP.get(tails, 'two-sided')}).",
        ),
    ]
    if p_f < alpha:
        blocks.append(success_block(f"Association is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant association (α = {alpha})."))

    fig = _contingency_figure(table_m, rows, cols)
    fig.add_annotation(x=0.5, y=-0.18, xref="paper", yref="paper",
                       text=f"OR = {or_f:.3f}, 95% CI: [{ci_low:.3f}, {ci_high:.3f}]",
                       showarrow=False, font=dict(size=13))
    blocks.append(figure("Contingency heatmap", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the odds ratio equals } 1 \quad \text{vs} \quad H_1: \text{the odds ratio differs from } 1"),
        step(2, "Observed odds ratio",
             rf"OR = \frac{{a d}}{{b c}} = {or_f:.4f}"),
        step(3, "Exact hypergeometric p-value",
             rf"p = {p_f:.6f} \quad (\text{{alternative: {_TAILS_MAP.get(tails, 'two-sided')}}})"),
    ]
    if p_f < alpha:
        steps.append(step(4, "Decision",
                          rf"p = {p_f:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(4, "Decision",
                          rf"p = {p_f:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(5, "95% confidence interval for the odds ratio",
                      rf"\exp\!\left(\ln(OR) \pm 1.96\, SE\right) = [{ci_low:.4f}, {ci_high:.4f}]"))
    return result("fisher_exact_test", "Fisher's Exact Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def cmh_test(df, dataset_id, outcome, exposure, strata, alpha: float = 0.05, **_):
    from statsmodels.stats.contingency_tables import StratifiedTable

    for col in (outcome, exposure, strata):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[outcome, exposure, strata]].dropna()
    stratum_levels = sub[strata].unique().tolist()
    if len(stratum_levels) < 2:
        raise ValueError("CMH needs at least 2 strata.")

    tables = []
    stratum_rows = []
    for s in stratum_levels:
        ssub = sub[sub[strata] == s]
        ct = pd.crosstab(ssub[exposure], ssub[outcome])
        t = ct.values.astype(float)
        if t.shape != (2, 2):
            raise ValueError(
                f"Stratum '{s}' does not produce a 2×2 table; "
                f"{exposure} and {outcome} must be binary within each stratum.")
        tables.append(t)
        or_s = (t[0, 0] * t[1, 1]) / (t[0, 1] * t[1, 0]) if (t[0, 1] * t[1, 0]) > 0 else np.inf
        stratum_rows.append([str(s), int(t[0, 0]), int(t[0, 1]), int(t[1, 0]),
                             int(t[1, 1]),
                             f"{or_s:.3f}" if np.isfinite(or_s) else "∞"])

    st_cmh = StratifiedTable(np.transpose(np.array(tables), (1, 2, 0)))
    res = st_cmh.test_null_odds()
    common_or = float(st_cmh.oddsratio_pooled)
    or_ci = st_cmh.oddsratio_pooled_confint()

    blocks = [
        table(
            "Stratum-level Details",
            [{"name": "Stratum", "type": "str"}, {"name": "a", "type": "int"},
             {"name": "b", "type": "int"}, {"name": "c", "type": "int"},
             {"name": "d", "type": "int"}, {"name": "OR", "type": "str"}],
            stratum_rows,
        ),
        table(
            "Cochran-Mantel-Haenszel Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ² (Mantel-Haenszel)", num(res.statistic, ".4f")],
                ["p-value", format_p_value(res.pvalue)],
                ["Common odds ratio", num(common_or, ".4f")],
                ["95% CI (common OR)", ci(or_ci[0], or_ci[1], ".4f")],
                ["Strata", f"{len(tables)}"],
            ],
            footnote=f"Association between {exposure} and {outcome} adjusted for {strata}.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(
            f"Association remains significant after adjusting for {strata} (p < {alpha})."))
    else:
        blocks.append(info(
            f"No significant association after adjusting for {strata} (α = {alpha})."))

    for i, (t, s) in enumerate(zip(tables, stratum_levels)):
        blocks.append(figure(f"Stratum {s}",
                             _contingency_figure(t, [str(v) for v in
                                                     pd.crosstab(sub[sub[strata] == s][exposure],
                                                                 sub[sub[strata] == s][outcome]).index],
                                                 [str(v) for v in
                                                  pd.crosstab(sub[sub[strata] == s][exposure],
                                                              sub[sub[strata] == s][outcome]).columns],
                                                 title=f"Stratum {s}")))

    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no association between {exposure} and {outcome}}} \quad "
             rf"\text{{vs}} \quad H_1: \text{{an association is present}}"),
        step(2, "Estimate the stratum-specific odds ratios",
             subresult="; ".join(f"{r[0]}: OR = {r[5]}" for r in stratum_rows)),
        step(3, "Cochran-Mantel-Haenszel statistic",
             rf"\chi^2_{{MH}} = {res.statistic:.4f}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_1 > {res.statistic:.4f}) = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(6, "Common odds ratio (Mantel-Haenszel)",
                      rf"OR_{{MH}} = {common_or:.4f} \quad 95\%\ \text{{CI}} = [{or_ci[0]:.4f}, {or_ci[1]:.4f}]"))
    return result("cmh_test", "Cochran-Mantel-Haenszel Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def two_sample_proportion(df, dataset_id, dv, group, success=None, group1=None,
                          group2=None, alpha: float = 0.05, **_):
    from statsmodels.stats.proportion import confint_proportions_2indep, test_proportions_2indep

    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    g1_val = group1 if group1 in levels else (levels[0] if levels else None)
    g2_val = group2 if (group2 in levels and group2 != g1_val) else next(
        (l for l in levels if l != g1_val), None)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    success_val = _resolve_success(sub, dv, success)
    if success_val is None:
        raise ValueError(f"Column '{dv}' has no categories.")

    g1_sub = sub[sub[group] == g1_val]
    g2_sub = sub[sub[group] == g2_val]
    n1, n2 = len(g1_sub), len(g2_sub)
    s1 = int((g1_sub[dv] == success_val).sum())
    s2 = int((g2_sub[dv] == success_val).sum())
    if n1 < 5 or n2 < 5:
        raise ValueError("Each group needs at least 5 observations.")

    p1, p2 = s1 / n1, s2 / n2
    res = test_proportions_2indep(s1, n1, s2, n2, compare="diff")
    diff_ci = confint_proportions_2indep(s1, n1, s2, n2, compare="diff")

    blocks = [
        table(
            "Group Proportions",
            [{"name": "Group", "type": "str"}, {"name": "Successes", "type": "str"},
             {"name": "n", "type": "int"}, {"name": "Proportion", "type": "float", "format": ".4f"}],
            [[str(g1_val), f"{s1}", n1, p1], [str(g2_val), f"{s2}", n2, p2]],
            footnote=f"Success category: '{success_val}'.",
        ),
        table(
            "Two-Sample Proportion Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Difference", f"{p1 - p2:+.4f}"],
                ["z-statistic", num(res.statistic, ".4f")],
                ["p-value", format_p_value(res.pvalue)],
                ["95% CI (difference)", ci(diff_ci[0], diff_ci[1], ".4f")],
            ],
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Proportions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference between proportions (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=[str(g1_val), str(g2_val)], y=[p1, p2], name="Proportion",
                         marker_color=["rgba(54,162,235,0.7)", "rgba(255,99,71,0.7)"],
                         text=[num(p1, ".1%"), num(p2, ".1%")], textposition="outside"))
    fig.update_layout(template="plotly_dark", height=360, yaxis_title="Proportion",
                      yaxis_range=[0, 1], title=f"Proportion of '{success_val}' by {group}")
    blocks.append(figure("Group proportions", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: p_1 = p_2 \quad \text{vs} \quad H_1: p_1 \neq p_2"),
        step(2, "Group proportions",
             rf"\hat{{p}}_1 = \frac{{{s1}}}{{{n1}}} = {p1:.4f}, \quad "
             rf"\hat{{p}}_2 = \frac{{{s2}}}{{{n2}}} = {p2:.4f}"),
        step(3, "Difference in proportions",
             rf"\hat{{p}}_1 - \hat{{p}}_2 = {p1 - p2:+.4f}"),
        step(4, "Test statistic (z)",
             rf"z = {res.statistic:.4f}"),
        step(5, "Find the p-value",
             rf"p = 2\,(1 - \Phi(|{res.statistic:.4f}|)) = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(7, "95% confidence interval for the difference",
                      rf"[{diff_ci[0]:.4f}, {diff_ci[1]:.4f}]"))
    return result("two_sample_proportion", "Two-sample Proportion Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def g_test_gof(df, dataset_id, dv, alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    sub = df[[dv]].dropna()
    vc = sub[dv].value_counts()
    categories = [str(l) for l in vc.index]
    observed = vc.to_numpy(dtype=float)
    if len(observed) < 2:
        raise ValueError("G-test needs at least 2 categories.")
    expected = np.full_like(observed, observed.sum() / len(observed))
    mask = observed > 0
    g_stat = 2 * np.sum(observed[mask] * np.log(observed[mask] / expected[mask]))
    df_g = len(observed) - 1
    p_g = 1 - sps.chi2.cdf(g_stat, df_g)

    blocks = [
        table(
            "G-Test (Likelihood Ratio GOF)",
            [{"name": "Category", "type": "str"}, {"name": "Observed", "type": "int"},
             {"name": "Expected", "type": "float", "format": ".2f"}],
            [[c, int(o), e] for c, o, e in zip(categories, observed, expected)],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["G", num(g_stat, ".4f")],
                ["df", f"{df_g}"],
                ["p-value", format_p_value(p_g)],
            ],
            footnote="G = 2 Σ O·ln(O/E), asymptotically χ² with k−1 df under H₀ (uniform).",
        ),
    ]
    if p_g < alpha:
        blocks.append(success_block(f"Observed frequencies differ from uniform (p < {alpha})."))
    else:
        blocks.append(info(f"No significant deviation from uniform (α = {alpha})."))

    blocks.append(figure("Observed vs expected",
                         _obs_exp_bars(categories, observed, expected, "Observed vs expected")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{observed frequencies match a uniform distribution} \quad \text{vs} \quad H_1: \text{they differ}"),
        step(2, "Expected frequency per category",
             rf"E = \frac{{N}}{{k}} = \frac{{{observed.sum():.0f}}}{{{len(observed)}}} = {expected.mean():.4f}"),
        step(3, "Compute the likelihood-ratio statistic",
             rf"G = 2 \sum O \ln\!\left(\frac{{O}}{{E}}\right) = {g_stat:.4f}"),
        step(4, "Degrees of freedom", rf"df = k - 1 = {len(observed)} - 1 = {df_g}"),
        step(5, "Find the p-value",
             rf"p = P(\chi^2_{{{df_g}}} > {g_stat:.4f}) = {p_g:.6f}"),
    ]
    if p_g < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p_g:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p_g:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("g_test_gof", "Goodness-of-Fit G-Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def barnard_exact_test(df, dataset_id, col1, col2, alpha: float = 0.05,
                       tails: str = "two", **_):
    from scipy.stats import barnard_exact

    table_m, rows, cols = _two_way_table(df, col1, col2)
    _require_2x2(table_m, "Barnard's Exact Test")
    res = barnard_exact(table_m, alternative=_TAILS_MAP.get(tails, "two-sided"))
    p1, p2 = table_m[0, 0] / table_m[0].sum(), table_m[1, 0] / table_m[1].sum()

    blocks = [
        table(
            "Barnard's Exact Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Wald statistic", num(res.statistic, ".4f")],
                ["p-value", format_p_value(res.pvalue)],
                [f"{rows[0]} successes/n", f"{int(table_m[0, 0])}/{int(table_m[0].sum())} ({p1:.1%})"],
                [f"{rows[1]} successes/n", f"{int(table_m[1, 0])}/{int(table_m[1].sum())} ({p2:.1%})"],
                ["Observed difference", f"{p1 - p2:+.3f}"],
            ],
            footnote="Unconditional exact test; uniformly more powerful than Fisher's for 2×2 tables.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Proportions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=rows, y=[p1, p2], name="Proportion",
                         marker_color=["#4C78A8", "#F58518"]))
    fig.update_layout(template="plotly_dark", height=360, yaxis_title="Proportion",
                      yaxis_range=[0, 1])
    blocks.append(figure("Group proportions", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: p_1 = p_2 \quad \text{vs} \quad H_1: p_1 \neq p_2"),
        step(2, "Group proportions",
             rf"\hat{{p}}_1 = {p1:.4f}, \quad \hat{{p}}_2 = {p2:.4f}"),
        step(3, "Observed difference",
             rf"\hat{{p}}_1 - \hat{{p}}_2 = {p1 - p2:+.4f}"),
        step(4, "Wald statistic",
             rf"W = {res.statistic:.4f}"),
        step(5, "Unconditional exact p-value",
             rf"p = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("barnard_exact_test", "Barnard's Exact Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def boschloo_exact_test(df, dataset_id, col1, col2, alpha: float = 0.05,
                        tails: str = "two", **_):
    from scipy.stats import boschloo_exact

    table_m, rows, cols = _two_way_table(df, col1, col2)
    _require_2x2(table_m, "Boschloo's Exact Test")
    res = boschloo_exact(table_m, alternative=_TAILS_MAP.get(tails, "two-sided"))
    p1, p2 = table_m[0, 0] / table_m[0].sum(), table_m[1, 0] / table_m[1].sum()

    blocks = [
        table(
            "Boschloo's Exact Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["p-value (Boschloo)", format_p_value(res.pvalue)],
                [f"{rows[0]} successes/n", f"{int(table_m[0, 0])}/{int(table_m[0].sum())} ({p1:.1%})"],
                [f"{rows[1]} successes/n", f"{int(table_m[1, 0])}/{int(table_m[1].sum())} ({p2:.1%})"],
                ["Observed difference", f"{p1 - p2:+.3f}"],
            ],
            footnote="Uses Fisher's p-value as the test statistic; uniform power advantage over Fisher's.",
        ),
    ]
    if res.pvalue < alpha:
        blocks.append(success_block(f"Proportions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant difference (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=rows, y=[p1, p2], name="Proportion",
                         marker_color=["#4C78A8", "#F58518"]))
    fig.update_layout(template="plotly_dark", height=360, yaxis_title="Proportion",
                      yaxis_range=[0, 1])
    blocks.append(figure("Group proportions", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: p_1 = p_2 \quad \text{vs} \quad H_1: p_1 \neq p_2"),
        step(2, "Group proportions",
             rf"\hat{{p}}_1 = {p1:.4f}, \quad \hat{{p}}_2 = {p2:.4f}"),
        step(3, "Observed difference",
             rf"\hat{{p}}_1 - \hat{{p}}_2 = {p1 - p2:+.4f}"),
        step(4, "Boschloo exact p-value (Fisher p-value as the statistic)",
             rf"p = {res.pvalue:.6f}"),
    ]
    if res.pvalue < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {res.pvalue:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("boschloo_exact_test", "Boschloo's Exact Test", blocks,
                  dataset_id=dataset_id, steps=steps)


def stuart_maxwell(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    sub = df[[col1, col2]].dropna()
    ct = pd.crosstab(sub[col1], sub[col2])
    table_sm = ct.values.astype(float)
    k = table_sm.shape[0]
    if table_sm.shape != (k, k):
        raise ValueError("Stuart-Maxwell needs two categorical variables with the same categories.")
    if k < 3:
        raise ValueError("Stuart-Maxwell needs at least 3 categories (use McNemar for 2).")

    row_marg = table_sm.sum(axis=1)
    col_marg = table_sm.sum(axis=0)
    d = row_marg - col_marg
    V = np.zeros((k, k))
    for i in range(k):
        for j in range(k):
            if i == j:
                V[i, j] = row_marg[i] + col_marg[i] - 2 * table_sm[i, i]
            else:
                V[i, j] = -(table_sm[i, j] + table_sm[j, i])
    V_red, d_red = V[:-1, :-1], d[:-1]
    try:
        chi2_sm = d_red @ np.linalg.inv(V_red) @ d_red
    except np.linalg.LinAlgError:
        chi2_sm = 0.0
    df_sm = k - 1
    p_sm = 1 - sps.chi2.cdf(chi2_sm, df_sm) if chi2_sm > 0 else 1.0
    n_sm = table_sm.sum()
    labels = [str(l) for l in ct.index]

    blocks = [
        table(
            "Paired Contingency Table",
            [{"name": "", "type": "str"}, *[{"name": c, "type": "int"} for c in labels]],
            [[r, *[int(v) for v in table_sm[i]]] for i, r in enumerate(labels)],
        ),
        table(
            "Stuart-Maxwell Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["χ² (Stuart-Maxwell)", num(chi2_sm, ".4f")],
                ["df", f"{df_sm}"],
                ["p-value", format_p_value(p_sm)],
                ["Categories", f"{k}"],
                ["Sample size", f"{int(n_sm)}"],
            ],
            footnote="Tests marginal homogeneity in paired categorical data (k ≥ 3).",
        ),
    ]
    if p_sm < alpha:
        blocks.append(success_block(f"Marginal distributions differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant marginal change (α = {alpha})."))

    blocks.append(figure("Paired table heatmap",
                         _contingency_figure(table_sm, labels, labels,
                                             title=f"{col1} → {col2}")))
    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=row_marg / n_sm, name=f"{col1} (row %)",
                         marker_color="#4C78A8"))
    fig.add_trace(go.Bar(x=labels, y=col_marg / n_sm, name=f"{col2} (col %)",
                         marker_color="#F58518"))
    fig.update_layout(template="plotly_dark", height=360, barmode="group",
                      xaxis_title="Category", yaxis_title="Proportion")
    blocks.append(figure("Marginal distributions", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the marginal distributions are homogeneous} \quad \text{vs} \quad H_1: \text{they differ}"),
        step(2, "Row and column marginal totals",
             subresult="; ".join(
                 f"{labels[i]}: row={int(row_marg[i])}, col={int(col_marg[i])}"
                 for i in range(k))),
        step(3, "Marginal differences",
             subresult="; ".join(f"{labels[i]}: {int(d[i]):+d}" for i in range(k))),
        step(4, "Stuart-Maxwell statistic",
             rf"\chi^2 = \mathbf{{d}}^\top V^{{-1}} \mathbf{{d}} = {chi2_sm:.4f}"),
        step(5, "Degrees of freedom", rf"df = k - 1 = {k} - 1 = {df_sm}"),
        step(6, "Find the p-value",
             rf"p = P(\chi^2_{{{df_sm}}} > {chi2_sm:.4f}) = {p_sm:.6f}"),
    ]
    if p_sm < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_sm:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_sm:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("stuart_maxwell", "Stuart-Maxwell Test", blocks,
                  dataset_id=dataset_id, steps=steps)

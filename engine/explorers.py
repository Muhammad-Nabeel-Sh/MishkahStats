"""Tabulation explorers & educational widgets.

Faithful port of the "Tabulation" section of the legacy Streamlit webapp
(D:\\Projects\\Statistics WebApp\\features\\tabulation.py). These widgets are
self-contained teaching tools: they generate simulated data on the fly,
build APA-style tables and dark-theme Plotly figures, and return a standard
Result dict rendered directly by the frontend.

Every function here is named `explore_*` and dispatched by `compute_explorer`.
They intentionally do NOT take a dataframe — they are pedagogical, not
analytical.
"""

from __future__ import annotations

import itertools
import math
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps
from scipy.stats import chi2_contingency, fisher_exact

from results import figure, info, result, table, text, success, warning, ci, num

_PRIMARY = "#4C78A8"
_CONTRAST = "#E45756"
_GREEN = "#00CC96"
_ORANGE = "#F58518"
_TEAL = "#72B7B2"
_PURPLE = "#B279A2"
_DARK_BG = "rgba(0,0,0,0)"
_DARK_GRID = "#2e303b"
_COLORS = [_PRIMARY, _CONTRAST, _GREEN, _ORANGE, _TEAL, _PURPLE]


def _dark(fig, height=350, title=""):
    fig.update_layout(
        template="plotly_dark",
        height=height,
        title=title,
        paper_bgcolor=_DARK_BG,
        plot_bgcolor=_DARK_BG,
        margin=dict(l=10, r=10, t=40, b=10),
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)
    return fig


def _df_to_table(title: str, df: pd.DataFrame, transpose: bool = False) -> dict:
    """Convert a DataFrame into a table block (columns use dict format)."""
    if transpose:
        out = df.T
        out.columns = out.iloc[0].astype(str)
        out = out.iloc[1:]
        out.insert(0, "Measure", out.index.astype(str))
        out = out.reset_index(drop=True)
        df = out
    columns = [{"name": str(c), "type": "mixed"} for c in df.columns]
    data = [[_js(v) for v in row] for row in df.itertuples(index=False)]
    return table(title, columns, data)


def _df_to_figure(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        data=go.Heatmap(
            z=df.values.astype(float),
            x=[str(c) for c in df.columns],
            y=[str(i) for i in df.index],
            text=np.round(df.values.astype(float), 2),
            texttemplate="%{text}",
            colorscale="Viridis",
            hovertemplate="Row: %{y}<br>Col: %{x}<br>Value: %{z}<extra></extra>",
        )
    )
    _dark(fig, title="")
    return fig


def _js(v):
    """JSON-safe scalar (int/float/str); NaN -> None."""
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(v, (pd.Timestamp,)):
        return str(v)
    return v


def _tally_marks(n: int) -> str:
    """Return a tally string for a count (groups of 5 as `卌`)."""
    if n <= 0:
        return ""
    full, rem = divmod(n, 5)
    glyphs = ["", "|", "||", "|||", "||||", "卌"]
    return " ".join(["卌"] * full) + (" " + glyphs[rem] if rem else "")


def _generate_sample_data(n: int, dist: str = "Normal", seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if dist == "Normal":
        return rng.normal(50, 15, n)
    if dist == "Skewed":
        return rng.gamma(2, 15, n) + 10
    if dist == "Uniform":
        return rng.uniform(10, 90, n)
    if dist == "Bimodal":
        return np.concatenate([rng.normal(35, 10, n // 2), rng.normal(65, 10, n - n // 2)])
    if dist == "Heavy-tailed":
        return rng.standard_t(3, n) * 10 + 50
    return rng.normal(50, 15, n)


def _apa_p(p: float) -> str:
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "—"
    if p < 0.0001:
        return "< .0001"
    return f"{p:.3f}"


# ====================================================================
# 1. DESCRIPTIVE TABULATION — frequency explorer
# ====================================================================


def explore_frequency(p: dict) -> dict:
    n = int(p.get("n", 100))
    bins = int(p.get("bins", 6))
    dist = p.get("dist", "Normal")
    show_abs = bool(p.get("show_abs", True))
    show_rel = bool(p.get("show_rel", True))
    show_cum = bool(p.get("show_cum", True))

    data = _generate_sample_data(n, dist)
    counts, edges = np.histogram(data, bins=bins)
    labels = [f"{edges[i]:.1f}–{edges[i+1]:.1f}" for i in range(len(edges) - 1)]
    rel = counts / n
    cum = np.cumsum(counts)

    fig = go.Figure()
    if show_abs:
        fig.add_trace(go.Bar(x=labels, y=counts, name="Absolute", marker_color=_PRIMARY,
                             hovertemplate="%{x}<br>Freq: %{y}<extra></extra>"))
    if show_rel:
        fig.add_trace(go.Scatter(x=labels, y=rel * 100, mode="lines+markers", name="Relative %",
                                 marker_color=_CONTRAST, yaxis="y2",
                                 hovertemplate="%{x}<br>Relative: %{y:.1f}%<extra></extra>"))
    if show_cum:
        fig.add_trace(go.Scatter(x=labels, y=cum, mode="lines+markers", name="Cumulative",
                                 marker_color=_GREEN, yaxis="y3",
                                 hovertemplate="%{x}<br>Cumulative: %{y}<extra></extra>"))
    fig.update_layout(template="plotly_dark", height=360,
                      margin=dict(l=10, r=70, t=50, b=70),
                      xaxis_title="Class", yaxis_title="Frequency",
                      yaxis2=dict(overlaying="y", side="right", title="Relative %", range=[0, 105]),
                      yaxis3=dict(overlaying="y", side="right", title="Cumulative", position=0.95),
                      hovermode="x unified", paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    cols = [{"name": "Interval", "type": "mixed"}, {"name": "Frequency", "type": "mixed"},
            {"name": "Relative", "type": "mixed"}, {"name": "Cumulative", "type": "mixed"},
            {"name": "Cum %", "type": "mixed"}, {"name": "Tally", "type": "mixed"}]
    rows = [[labels[i], int(counts[i]), f"{rel[i]*100:.1f}%", int(cum[i]),
             f"{cum[i]/n*100:.1f}%", _tally_marks(int(counts[i]))] for i in range(len(counts))]

    blocks = [
        info("**Three Types of Frequency:**\n\n"
             "1. **Absolute Frequency** — raw count per interval\n"
             "2. **Relative Frequency** — proportion of total (always sums to 1.0 or 100%)\n"
             "3. **Cumulative Frequency** — running total (always ends at n or 100%)\n\n"
             f"The histogram shows absolute frequency; the overlay curves show relative and "
             f"cumulative distributions. Distribution: **{dist}**, n = **{n}**."),
        figure("Complete Frequency Distribution", fig),
        table("Frequency Table", cols, rows),
    ]
    return result("explorer:frequency", "Frequency Table Explorer", blocks)


# ====================================================================
# 2. CROSS-TAB EXPLORER
# ====================================================================


def explore_crosstab(p: dict) -> dict:
    rows = int(p.get("rows", 2))
    cols = int(p.get("cols", 2))
    show_expected = bool(p.get("show_expected", True))
    show_conditional = bool(p.get("show_conditional", True))
    seed = int(p.get("seed", 42))

    rng = np.random.default_rng(seed)
    observed = rng.integers(5, 50, (rows, cols))
    if rows == 2 and cols == 2:
        observed = np.array([[40, 20], [10, 30]])
    _, _, _, expected = chi2_contingency(observed)
    row_tot = observed.sum(axis=1, keepdims=True)
    col_tot = observed.sum(axis=0, keepdims=True)
    grand = observed.sum()

    row_names = [f"Row {chr(65 + i)}" for i in range(rows)]
    col_names = [f"Col {j + 1}" for j in range(cols)]

    blocks: list[dict] = []
    blocks.append(info(
        "**Key Concepts:**\n"
        "- **Marginal Totals**: row sums and column sums\n"
        "- **Conditional Probability**: P(Column|Row) = cell / row total\n"
        "- **Independence**: P(A∩B) = P(A) × P(B), so expected = (row×col)/total\n"
        "- **Association**: large differences between observed and expected indicate association"))

    obs_df = pd.DataFrame(observed, index=row_names, columns=col_names)
    obs_df["Total"] = observed.sum(axis=1)
    tot_row = pd.Series(list(observed.sum(axis=0)) + [grand], index=list(col_names) + ["Total"])
    tot_row.name = "Total"
    obs_df = pd.concat([obs_df, tot_row.to_frame().T])
    blocks.append(_df_to_table("Observed Frequencies", obs_df))

    if show_expected:
        exp_df = pd.DataFrame(np.round(expected, 1), index=row_names, columns=col_names)
        exp_df["Total"] = exp_df.sum(axis=1).round(1)
        blocks.append(_df_to_table("Expected Frequencies (under independence)", exp_df))

    if show_conditional:
        p_row_given_col = observed / col_tot
        p_col_given_row = observed / row_tot
        blocks.append(_df_to_table("P(Row | Column) — sums to 1 down each column",
                                   pd.DataFrame(np.round(p_row_given_col, 3), index=row_names, columns=col_names)))
        blocks.append(_df_to_table("P(Column | Row) — sums to 1 across each row",
                                   pd.DataFrame(np.round(p_col_given_row, 3), index=row_names, columns=col_names)))

    chi2_val, p_val, _, _ = chi2_contingency(observed)
    blocks.append(success(f"**χ² = {chi2_val:.3f}**, p = {_apa_p(p_val)}, df = {(rows-1)*(cols-1)}"))
    return result("explorer:crosstab", "Cross-Tabulation Explorer", blocks)


# ====================================================================
# 3. EXPECTED FREQUENCY EXPLORER
# ====================================================================


def explore_expected_freq(p: dict) -> dict:
    rows = int(p.get("rows", 2))
    cols = int(p.get("cols", 2))
    cell = p.get("cells")  # optional 2x2 cells {a,b,c,d}
    seed = int(p.get("seed", 42))

    if rows == 2 and cols == 2 and isinstance(cell, dict):
        observed = np.array([[int(cell["a"]), int(cell["b"])], [int(cell["c"]), int(cell["d"])]])
    else:
        rng = np.random.default_rng(seed)
        observed = np.maximum(rng.integers(5, 50, (rows, cols)), 1)

    chi2_val, p_val, dof, expected = chi2_contingency(observed)
    deviations = observed - expected
    chi2_contrib = deviations**2 / expected
    row_names = [f"Row {chr(65 + i)}" for i in range(observed.shape[0])]
    col_names = [f"Col {j + 1}" for j in range(observed.shape[1])]

    # Bar: observed vs expected
    cells = [f"{r}×{c}" for r in row_names for c in col_names]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Observed", x=cells, y=observed.flatten(),
                         marker_color=_PRIMARY, hovertemplate="%{x}<br>Observed: %{y}<extra></extra>"))
    fig.add_trace(go.Bar(name="Expected", x=cells, y=expected.flatten(),
                         marker_color=_CONTRAST, hovertemplate="%{x}<br>Expected: %{y:.1f}<extra></extra>"))
    fig.update_layout(barmode="group", template="plotly_dark", height=320,
                      yaxis_title="Count", margin=dict(l=10, r=10, t=40, b=10),
                      paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    # Stats table
    stats_cols = [{"name": "Statistic", "type": "mixed"}, {"name": "Value", "type": "mixed"}]
    stats_rows = [
        ["χ² statistic", num(chi2_val, ".4f")],
        ["Degrees of freedom", int(dof)],
        ["p-value", _apa_p(p_val)],
    ]
    blocks = [
        info("This shows observed counts, expected counts under independence, and cell-wise "
             "chi-square contributions — building deep intuition for how the χ² test works. "
             "Expected cell = (row total × column total) / grand total."),
        _df_to_table("Observed", pd.DataFrame(observed, index=row_names, columns=col_names)),
        _df_to_table("Expected (under independence)", pd.DataFrame(np.round(expected, 2), index=row_names, columns=col_names)),
        _df_to_table("Deviation (observed − expected)", pd.DataFrame(np.round(deviations, 2), index=row_names, columns=col_names)),
        _df_to_table("χ² contribution ((O−E)²/E)", pd.DataFrame(np.round(chi2_contrib, 2), index=row_names, columns=col_names)),
        figure("Observed vs Expected", fig),
        table("Chi-square Test", stats_cols, stats_rows),
        success(f"The table above is **{'statistically significant' if p_val < 0.05 else 'not statistically significant'}** "
                f"(χ²({int(dof)}) = {chi2_val:.2f}, p = {_apa_p(p_val)})."),
    ]
    return result("explorer:expected_freq", "Expected Frequency Explorer", blocks)


# ====================================================================
# 4. ODDS RATIO / RISK RATIO EXPLORER
# ====================================================================


def explore_odds_risk(p: dict) -> dict:
    a = int(p.get("a", 40))
    b = int(p.get("b", 20))
    c = int(p.get("c", 10))
    d = int(p.get("d", 30))

    n_exp = a + b
    n_unexp = c + d
    risk_exp = a / n_exp if n_exp > 0 else 0
    risk_unexp = c / n_unexp if n_unexp > 0 else 0
    or_val = (a * d) / (b * c) if b > 0 and c > 0 else float("inf")
    rr_val = risk_exp / risk_unexp if risk_unexp > 0 else float("inf")
    arr_val = risk_unexp - risk_exp
    rrr_val = arr_val / risk_unexp if risk_unexp > 0 else float("inf")
    nnt_val = 1 / abs(arr_val) if abs(arr_val) > 0 else float("inf")
    odds_exp = a / b if b > 0 else float("inf")
    odds_unexp = c / d if d > 0 else float("inf")
    _, p_fisher = fisher_exact(np.array([[a, b], [c, d]]))

    table_df = pd.DataFrame(np.array([[a, b], [c, d]]),
                            index=["Exposed", "Unexposed"],
                            columns=["Outcome +", "Outcome -"])
    table_df["Total"] = [n_exp, n_unexp]
    table_df.loc["Total"] = [a + c, b + d, n_exp + n_unexp]

    fig = go.Figure()
    fig.add_trace(go.Bar(name="Exposed (Risk)", x=["Risk"], y=[risk_exp * 100],
                         marker_color=_CONTRAST))
    fig.add_trace(go.Bar(name="Unexposed (Risk)", x=["Risk"], y=[risk_unexp * 100],
                         marker_color=_PRIMARY))
    fig.update_layout(barmode="group", template="plotly_dark", height=250,
                      yaxis=dict(range=[0, 100], title="Risk (%)"),
                      margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    def _fmt_inf(v, nd=3):
        return "∞" if v == float("inf") else f"{v:.{nd}f}"

    # RRR describes risk *reduction*; a negative value means exposure increased
    # risk and must be reported as a Relative Risk Increase (RRI).
    rri_val = -rrr_val if rrr_val < 0 else 0.0
    rrr_label = "Relative Risk Increase (RRI)" if rrr_val < 0 else "Relative Risk Reduction (RRR)"

    cols = [{"name": "Measure", "type": "mixed"}, {"name": "Value", "type": "mixed"},
            {"name": "Formula", "type": "mixed"}]
    rows = [
        ["Odds Ratio (OR)", _fmt_inf(or_val), "odds(exposed) ÷ odds(unexposed)"],
        ["Relative Risk (RR)", _fmt_inf(rr_val), "risk(exposed) ÷ risk(unexposed)"],
        ["Absolute Risk Reduction (ARR)", num(arr_val, ".4f"), "risk(unexp) − risk(exp)"],
        [rrr_label, _fmt_inf(rri_val if rrr_val < 0 else rrr_val), "ARR ÷ risk(unexp)"],
        ["Number Needed to Treat (NNT)", _fmt_inf(nnt_val, 1), "1 ÷ |ARR|"],
        ["Odds in exposed", _fmt_inf(odds_exp), "a ÷ b"],
        ["Odds in unexposed", _fmt_inf(odds_unexp), "c ÷ d"],
        ["Fisher's exact p", num(p_fisher, ".4f"), "2×2 exact test"],
    ]
    rrr_sentence = ("**RRR = {0}** — proportion of risk reduced by exposure/treatment"
                    if rrr_val >= 0 else
                    "**RRI = {0}** — proportion by which exposure/treatment *increased* the risk")
    blocks = [
        info("**OR = {0}** — odds of outcome in exposed ÷ odds in unexposed\n\n"
             "**RR = {1}** — risk in exposed ÷ risk in unexposed\n\n"
             "**ARR = {2:.3f}** — absolute difference in risk (unexposed − exposed)\n\n"
             + rrr_sentence + "\n\n"
             "**NNT = {4}** — number of patients one needs to treat for one to benefit\n\n"
             "**When to use OR vs RR:**\n"
             "- OR is used in case-control studies and logistic regression\n"
             "- RR is preferred in cohort studies and RCTs\n"
             "- OR ≈ RR when the outcome is rare (<10%)\n"
             "- OR exaggerates the effect when the outcome is common"
             .format(_fmt_inf(or_val), _fmt_inf(rr_val), arr_val,
                     _fmt_inf(rri_val if rrr_val < 0 else rrr_val), _fmt_inf(nnt_val, 1))),
        _df_to_table("2×2 Contingency Table", table_df),
        figure("Risk Comparison", fig),
        table("Effect Measures", cols, rows),
    ]
    return result("explorer:odds_risk", "Odds Ratio / Risk Ratio Explorer", blocks)


# ====================================================================
# 5. CONDITIONAL PROBABILITY EXPLORER
# ====================================================================


def explore_cond_prob(p: dict) -> dict:
    a = int(p.get("a", 30))
    b = int(p.get("b", 10))
    c = int(p.get("c", 20))
    d = int(p.get("d", 40))
    direction = p.get("direction", "P(A | B)")

    total = a + b + c + d
    table_df = pd.DataFrame(np.array([[a, b], [c, d]]),
                            index=["A present", "A absent"],
                            columns=["B present", "B absent"])

    mapping = {
        "P(A | B)": (a, a + c, "P(A | B) = P(A∩B) / P(B)"),
        "P(B | A)": (a, a + b, "P(B | A) = P(A∩B) / P(A)"),
        "P(A | ¬B)": (b, b + d, "P(A | ¬B) = P(A∩¬B) / P(¬B)"),
        "P(¬A | B)": (c, a + c, "P(¬A | B) = P(¬A∩B) / P(B)"),
    }
    numer, den, label = mapping.get(direction, mapping["P(A | B)"])
    prob = numer / den if den > 0 else 0
    p_a = (a + b) / total if total > 0 else 0
    p_b = (a + c) / total if total > 0 else 0
    p_a_and_b = a / total if total > 0 else 0
    p_a_given_b = a / (a + c) if (a + c) > 0 else 0

    cols = [{"name": "Probability", "type": "mixed"}, {"name": "Value", "type": "mixed"},
            {"name": "Computation", "type": "mixed"}]
    rows = [
        ["P(A)", num(p_a, ".4f"), f"({a}+{b})/{total}"],
        ["P(B)", num(p_b, ".4f"), f"({a}+{c})/{total}"],
        ["P(A∩B)", num(p_a_and_b, ".4f"), f"{a}/{total}"],
        [label, num(prob, ".4f"), f"{numer}/{den}"],
    ]
    if direction == "P(A | B)":
        assoc = ("positive association" if p_a_given_b > p_a
                 else "negative association" if p_a_given_b < p_a else "independence")
        interpret = info(
            f"**Interpretation**: the probability that A is present given that B is present is "
            f"**{prob:.3f}**.\n\n- If P(A|B) > P(A), then A and B are positively associated\n"
            f"- If P(A|B) = P(A), then A and B are independent\n"
            f"- If P(A|B) < P(A), then A and B are negatively associated\n\n"
            f"Here: P(A|B) = **{p_a_given_b:.3f}** vs P(A) = **{p_a:.3f}** → **{assoc}**")
    else:
        interpret = info(
            f"**{label} = {prob:.4f} = {numer}/{den}**\n\n"
            "Think of it as: \"Among all cases where the condition is true, what proportion "
            "also have the target?\" The denominator is always the condition (the \"given\" event); "
            "the numerator is the intersection. This is the foundation of Bayes' theorem and of "
            "diagnostic-test reasoning.")

    blocks = [
        info("**Conditional Probability**: P(A|B) = P(A∩B) / P(B)\n\n"
             "The denominator is always the condition (the \"given\" event); the numerator is the "
             "intersection of both events. This is the foundation of Bayes' theorem and diagnostic "
             "testing: P(Disease|Positive) = P(Positive∩Disease) / P(Positive)."),
        _df_to_table("Contingency Table", table_df),
        table("Computed Probabilities", cols, rows),
        interpret,
    ]
    return result("explorer:cond_prob", "Conditional Probability Explorer", blocks)


# ====================================================================
# 6. BAYESIAN UPDATING
# ====================================================================


def explore_bayes(p: dict) -> dict:
    prevalence = float(p.get("prevalence", 0.10))
    sensitivity = float(p.get("sensitivity", 0.85))
    specificity = float(p.get("specificity", 0.90))
    n_pop = int(p.get("n_pop", 1000))

    p_d = prevalence
    p_nd = 1 - prevalence
    p_pos_given_d = sensitivity
    p_neg_given_d = 1 - sensitivity
    p_pos_given_nd = 1 - specificity
    p_pos = p_pos_given_d * p_d + p_pos_given_nd * p_nd
    p_neg = p_neg_given_d * p_d + specificity * p_nd
    p_d_given_pos = (p_pos_given_d * p_d) / p_pos if p_pos > 0 else 0
    p_d_given_neg = (p_neg_given_d * p_d) / p_neg if p_neg > 0 else 0
    pre_odds = p_d / p_nd if p_nd > 0 else float("inf")
    lr_plus = sensitivity / (1 - specificity) if specificity < 1 else float("inf")
    lr_minus = (1 - sensitivity) / specificity if specificity > 0 else float("inf")
    post_odds_pos = pre_odds * lr_plus if lr_plus != float("inf") else float("inf")
    post_prob_pos = post_odds_pos / (1 + post_odds_pos) if post_odds_pos != float("inf") else 1.0
    post_odds_neg = pre_odds * lr_minus
    post_prob_neg = post_odds_neg / (1 + post_odds_neg)

    tp = int(n_pop * p_d * sensitivity)
    fn = int(n_pop * p_d * (1 - sensitivity))
    fp = int(n_pop * (1 - p_d) * (1 - specificity))
    tn = int(n_pop * (1 - p_d) * specificity)
    scale = n_pop / (tp + fn + fp + tn) if (tp + fn + fp + tn) > 0 else 1
    tp, fn, fp, tn = [int(x * scale) for x in [tp, fn, fp, tn]]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=["Pre-test", "Post-test (+)", "Post-test (−)"],
                         y=[prevalence * 100, post_prob_pos * 100, post_prob_neg * 100],
                         marker_color=[_PRIMARY, _CONTRAST, _GREEN],
                         text=[f"{v:.1f}%" for v in [prevalence * 100, post_prob_pos * 100, post_prob_neg * 100]],
                         textposition="outside"))
    fig.update_layout(template="plotly_dark", height=300,
                      yaxis=dict(range=[0, 100], title="Probability (%)"),
                      margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    def _fmt_inf(v, nd=3):
        return "∞" if v == float("inf") else f"{v:.{nd}f}"

    steps = [
        ["Pre-test probability", num(prevalence, ".4f")],
        ["LR+ (sensitivity / (1−specificity))", _fmt_inf(lr_plus)],
        ["LR− ((1−sensitivity) / specificity)", _fmt_inf(lr_minus)],
        ["Post-test prob (if test +)", num(post_prob_pos, ".4f")],
        ["Post-test prob (if test −)", num(post_prob_neg, ".4f")],
    ]
    pop_df = pd.DataFrame(
        {"Disease +": [tp, fn], "Disease −": [fp, tn]},
        index=["Test +", "Test −"],
    )
    pop_df["Total"] = pop_df.sum(axis=1)
    pop_df.loc["Total"] = pop_df.sum(axis=0)

    blocks = [
        info(f"**Bayes' Theorem**: P(D|+) = P(+|D) × P(D) / P(+)\n\n"
             f"**Interpretation:**\n"
             f"- Pre-test probability (prevalence) = {prevalence:.1%}\n"
             f"- If the test is POSITIVE → probability rises to **{post_prob_pos:.1%}**\n"
             f"- If the test is NEGATIVE → probability falls to **{post_prob_neg:.1%}**\n"
             f"- LR+ = **{_fmt_inf(lr_plus, 2)}**: the result is {_fmt_inf(lr_plus, 1)}× more likely "
             f"in diseased vs non-diseased\n"
             f"- **Key insight**: even with good sensitivity/specificity, low prevalence means many "
             f"positives are false positives (the \"base rate fallacy\")"),
        _df_to_table("Bayesian Updating", pd.DataFrame(steps, columns=["Step", "Value"])),
        figure("Probability Update", fig),
        _df_to_table(f"Population simulation (n ≈ {n_pop}): TP={tp}, FN={fn}, FP={fp}, TN={tn}", pop_df),
    ]
    return result("explorer:bayes", "Bayesian Updating Table", blocks)


# ====================================================================
# 7. ONE-WAY FREQUENCY TABLE
# ====================================================================


def explore_oneway(p: dict) -> dict:
    n = int(p.get("n", 100))
    cats = int(p.get("cats", 3))
    probs_opt = p.get("probs_opt", "Equal")
    transpose = bool(p.get("transpose", False))
    seed = int(p.get("seed", 42))

    raw_probs = p.get("custom_probs")  # dict of "p_i": float
    if probs_opt == "Equal":
        probs = np.ones(cats) / cats
    elif probs_opt == "Skewed":
        probs = np.array(list(range(1, 7))[:cats], dtype=float)
        probs = probs / probs.sum()
    elif probs_opt == "Dominant":
        probs = np.array([5] + [1] * (cats - 1), dtype=float)
        probs = probs / probs.sum()
    elif probs_opt == "Custom" and raw_probs:
        arr = np.array([float(raw_probs.get(f"p{i}", 1.0)) for i in range(cats)])
        probs = arr / arr.sum()
    else:
        probs = np.ones(cats) / cats

    labels = [f"Level {i+1}" for i in range(cats)]
    rng = np.random.default_rng(seed)
    data = rng.choice(labels, size=n, p=probs)
    counts = pd.Series(data).value_counts().reindex(labels, fill_value=0)
    pct = counts / n * 100

    df = pd.DataFrame({
        "Variable 1": labels,
        "Frequency": counts.values.astype(int),
        "%": [f"{v:.1f}" for v in pct.values],
        "Cumulative Freq": np.cumsum(counts.values),
        "Cumulative %": [f"{v:.1f}" for v in np.cumsum(pct.values)],
    })

    fig = go.Figure(data=[go.Bar(x=labels, y=counts.values, marker_color=_PRIMARY,
                                 hovertemplate="%{x}<br>Frequency: %{y}<extra></extra>")])
    _dark(fig, height=280, title="")
    fig.update_layout(xaxis_title="Variable 1", yaxis_title="Frequency")

    blocks = [
        info(f"- One-way frequency table shows distribution across **{cats} categories** of Variable 1\n"
             f"- **Total**: {n} observations, no missing values\n"
             f"- Most frequent: **{labels[np.argmax(counts.values)]}** ({pct.max():.1f}%)\n"
             f"- Use **Transpose** to swap rows and columns for an alternative layout"),
        _df_to_table("One-way Frequency Table", df, transpose=transpose),
        figure("One-way Frequency Distribution", fig),
    ]
    return result("explorer:oneway", "One-way Frequency Table", blocks)


# ====================================================================
# 8. TWO-WAY CONTINGENCY TABLE
# ====================================================================


def explore_twoway(p: dict) -> dict:
    n = int(p.get("n", 200))
    rows = int(p.get("rows", 2))
    cols = int(p.get("cols", 2))
    assoc = float(p.get("assoc", 0.3))
    show = p.get("show", "Counts")
    transpose = bool(p.get("transpose", False))
    seed = int(p.get("seed", 42))

    row_labels = [f"Level {i+1}" for i in range(rows)]
    col_labels = [f"Level {j+1}" for j in range(cols)]

    base_probs = np.ones((rows, cols)) / (rows * cols)
    diag = np.zeros((rows, cols))
    for i in range(min(rows, cols)):
        diag[i, i] = assoc
    probs = base_probs + diag / (rows * cols)
    probs = probs / probs.sum()

    rng = np.random.default_rng(seed)
    joint = rng.multinomial(n, probs.flatten()).reshape(rows, cols).astype(int)
    row_tot = joint.sum(axis=1, keepdims=True)
    col_tot = joint.sum(axis=0, keepdims=True)
    grand = joint.sum()

    if show == "Counts":
        display = joint
    elif show == "Row %":
        display = np.where(row_tot > 0, joint / row_tot * 100, 0)
    elif show == "Column %":
        display = np.where(col_tot > 0, joint / col_tot * 100, 0)
    else:
        display = (row_tot @ col_tot / grand).astype(float)

    df = pd.DataFrame(display, index=row_labels, columns=col_labels)
    df.index.name = "Variable 1"
    df.columns.name = "Variable 2"
    if show != "Expected":
        df["Total"] = (df.sum(axis=1).round(1) if show != "Counts" else df.sum(axis=1).astype(int))
        total_row = pd.Series(df.sum(axis=0).round(1) if show != "Counts" else df.sum(axis=0).astype(int))
        total_row.name = "Total"
        df = pd.concat([df, total_row.to_frame().T])
    else:
        df["Row Total"] = joint.sum(axis=1)

    chi2_val, p_val, _, _ = chi2_contingency(joint)
    blocks = [
        info(f"- Two-way contingency table: **Variable 1** ({rows} levels) × **Variable 2** ({cols} levels)\n"
             f"- **Total**: {grand} observations, χ² p-value = **{_apa_p(p_val)}**\n"
             f"- Association-strength slider biases the diagonal cells\n"
             f"- Switch view between Counts, Row %, Column %, or Expected frequencies"),
        _df_to_table(f"Two-way Contingency Table ({show})", df, transpose=transpose),
    ]
    if show != "Expected":
        blocks.append(figure("Two-way Table Heatmap",
                             _df_to_figure(pd.DataFrame(display.astype(float), index=row_labels, columns=col_labels))))
    blocks.append(success(f"**χ² = {chi2_val:.3f}**, p = {_apa_p(p_val)}, df = {(rows-1)*(cols-1)}"))
    return result("explorer:twoway", "Two-way Contingency Table", blocks)


# ====================================================================
# 9. HEALTHCARE EXAMPLE
# ====================================================================


def explore_healthcare(p: dict) -> dict:
    n = int(p.get("n", 500))
    base_rate = float(p.get("base_rate", 0.4))
    treat_effect = float(p.get("treat_effect", 0.2))
    show_pct = bool(p.get("show_pct", False))
    transpose = bool(p.get("transpose", False))

    n_arm = max(1, n // 2)
    rng = np.random.default_rng(42)
    treatment = rng.binomial(1, min(base_rate + treat_effect, 0.99), n_arm)
    control = rng.binomial(1, base_rate, n_arm)
    treat_rec = int(treatment.sum())
    treat_not = n_arm - treat_rec
    ctrl_rec = int(control.sum())
    ctrl_not = n_arm - ctrl_rec

    joint = np.array([[treat_rec, treat_not], [ctrl_rec, ctrl_not]])
    row_labels = ["Treatment", "Control"]
    col_labels = ["Recovered", "Not Recovered"]

    if show_pct:
        display = np.where(joint.sum(axis=1, keepdims=True) > 0,
                           joint / joint.sum(axis=1, keepdims=True) * 100, 0)
        display = np.round(display, 1)
    else:
        display = joint

    df = pd.DataFrame(display, index=row_labels, columns=col_labels)
    df["Total"] = df.sum(axis=1).round(1) if show_pct else df.sum(axis=1).astype(int)
    total_row = pd.Series(df.sum(axis=0).round(1) if show_pct else df.sum(axis=0).astype(int))
    total_row.name = "Total"
    df = pd.concat([df, total_row.to_frame().T])

    rr = (treat_rec / n_arm) / (ctrl_rec / n_arm) if ctrl_rec > 0 else float("inf")
    or_val = (treat_rec * ctrl_not) / (ctrl_rec * treat_not) if ctrl_rec > 0 and treat_not > 0 else float("inf")
    _, p_val, _, _ = chi2_contingency(joint)

    fig = go.Figure(go.Heatmap(z=joint.astype(float), x=col_labels, y=row_labels,
                               colorscale="Blues", text=joint, texttemplate="%{text}"))
    _dark(fig, height=280, title="Treatment × Recovery")

    blocks = [
        info(f"- **Clinical trial** — {n} patients randomized to Treatment or Control\n"
             f"- Recovery rate: Treatment **{treat_rec/n_arm*100:.1f}%** vs Control **{ctrl_rec/n_arm*100:.1f}%**\n"
             f"- Risk Ratio = **{'∞' if rr == float('inf') else f'{rr:.3f}'}** — "
             f"{'favours treatment' if rr > 1 else 'favours control' if rr < 1 else 'no effect'}"
             f"\n- Odds Ratio = **{'∞' if or_val == float('inf') else f'{or_val:.3f}'}**, "
             f"χ² p = {_apa_p(p_val)}"),
        _df_to_table("Clinical Trial Outcomes", df, transpose=transpose),
        figure("Treatment × Recovery Heatmap", fig),
    ]
    return result("explorer:healthcare", "Healthcare Example — Clinical Trial", blocks)


# ====================================================================
# 10. EPIDEMIOLOGY EXAMPLE
# ====================================================================


def explore_epidemiology(p: dict) -> dict:
    n = int(p.get("n", 1000))
    exposure_rate = float(p.get("exposure_rate", 0.4))
    risk_e = float(p.get("risk_e", 0.15))
    risk_u = float(p.get("risk_u", 0.05))
    show_pct = bool(p.get("show_pct", False))
    transpose = bool(p.get("transpose", False))

    n_exp = max(1, int(n * exposure_rate))
    n_unexp = max(1, n - n_exp)
    rng = np.random.default_rng(42)
    exp_disease = int(rng.binomial(1, risk_e, n_exp).sum())
    unexp_disease = int(rng.binomial(1, risk_u, n_unexp).sum())
    exp_healthy = n_exp - exp_disease
    unexp_healthy = n_unexp - unexp_disease

    joint = np.array([[exp_disease, exp_healthy], [unexp_disease, unexp_healthy]])
    row_labels = ["Exposed", "Unexposed"]
    col_labels = ["Disease +", "Disease −"]

    if show_pct:
        display = np.where(joint.sum(axis=1, keepdims=True) > 0,
                           joint / joint.sum(axis=1, keepdims=True) * 100, 0)
        display = np.round(display, 1)
    else:
        display = joint

    df = pd.DataFrame(display, index=row_labels, columns=col_labels)
    df["Total"] = df.sum(axis=1).round(1) if show_pct else df.sum(axis=1).astype(int)
    total_row = pd.Series(df.sum(axis=0).round(1) if show_pct else df.sum(axis=0).astype(int))
    total_row.name = "Total"
    df = pd.concat([df, total_row.to_frame().T])

    rr = (exp_disease / n_exp) / (unexp_disease / n_unexp) if unexp_disease > 0 else float("inf")
    or_val = (exp_disease * unexp_healthy) / (unexp_disease * exp_healthy) if unexp_disease > 0 and exp_healthy > 0 else float("inf")
    _, p_val, _, _ = chi2_contingency(joint)

    def _fmt(v):
        return "∞" if v == float("inf") else f"{v:.3f}"

    blocks = [
        info(f"- **Cohort study** — {n} subjects, exposure rate {exposure_rate:.0%}\n"
             f"- Disease risk: Exposed **{risk_e:.0%}** (obs {exp_disease}/{n_exp}) vs "
             f"Unexposed **{risk_u:.0%}** (obs {unexp_disease}/{n_unexp})\n"
             f"- Relative Risk = **{_fmt(rr)}**, Odds Ratio = **{_fmt(or_val)}**, "
             f"χ² p = {_apa_p(p_val)}"),
        _df_to_table("Epidemiology Example — Disease by Exposure", df, transpose=transpose),
    ]
    return result("explorer:epidemiology", "Epidemiology Example — Cohort Study", blocks)


# ====================================================================
# 11. OUTLIER DETECTION
# ====================================================================


def explore_outliers(p: dict) -> dict:
    n = int(p.get("n", 100))
    dist = p.get("dist", "Normal")
    method = p.get("method", "Z-score (±3σ)")
    inject = bool(p.get("inject", True))
    seed = int(p.get("seed", 42))

    rng = np.random.default_rng(seed)
    if dist == "Skewed":
        data = rng.gamma(2, 15, n) + 10
    elif dist == "Heavy-tailed":
        data = rng.standard_t(3, n) * 10 + 50
    else:
        data = rng.normal(50, 10, n)

    if inject:
        idx = rng.choice(n, max(3, int(n * 0.03)), replace=False)
        data[idx] = data[idx] + rng.choice([-1, 1], len(idx)) * rng.uniform(3, 5, len(idx)) * np.std(data)

    if method.startswith("Z-score"):
        scores = np.abs(sps.zscore(data))
        flags = scores > 3
        col_name = "|Z|"
    elif method == "Modified Z-score":
        # Iglewicz–Hoaglin modified z-score, using the scaled MAD
        # (1.4826 × median absolute deviation) as the robust SD estimate:
        # M_i = 0.6745·(x − median)/MAD ≡ (x − median)/(1.4826·MAD).
        median = np.median(data)
        mad = 1.4826 * np.median(np.abs(data - median))
        scores = (data - median) / (mad if mad > 0 else 1.0)
        flags = np.abs(scores) > 3.5
        col_name = "M-Zscore"
    elif method.startswith("IQR (3×)"):
        q1, q3 = np.percentile(data, [25, 75])
        iqr = q3 - q1
        scores = None
        flags = (data < q1 - 3 * iqr) | (data > q3 + 3 * iqr)
        col_name = "IQR flag"
    else:
        q1, q3 = np.percentile(data, [25, 75])
        iqr = q3 - q1
        scores = None
        flags = (data < q1 - 1.5 * iqr) | (data > q3 + 1.5 * iqr)
        col_name = "IQR flag"

    col_vals = np.round(scores, 3) if scores is not None else flags.astype(int)
    show_n = min(20, n)
    rows = [[i + 1, round(float(data[i]), 3), _js(col_vals[i]), "Yes" if flags[i] else ""]
            for i in range(show_n)]
    n_out = int(flags.sum())

    fig = go.Figure(go.Scatter(
        x=list(range(n)), y=np.round(data, 3), mode="markers",
        marker=dict(color=[_CONTRAST if f else _PRIMARY for f in flags], size=7),
        hovertemplate="Index: %{x}<br>Value: %{y:.2f}<extra></extra>"))
    _dark(fig, height=280, title="")
    fig.update_layout(xaxis_title="Index", yaxis_title="Value")

    cols = [{"name": "Index", "type": "mixed"}, {"name": "Value", "type": "mixed"},
            {"name": col_name, "type": "mixed"}, {"name": "Outlier", "type": "mixed"}]

    blocks = [
        info(f"**Outlier Detection Methods:**\n"
             f"- Z-score > 3: values more than 3 SD from the mean (assumes normality)\n"
             f"- Modified Z-score > 3.5: uses MAD instead of SD (more robust)\n"
             f"- IQR 1.5×: values outside Q1−1.5×IQR or Q3+1.5×IQR (Tukey's method)\n"
             f"- IQR 3×: extreme outliers\n\n"
             f"**{n_out} outliers ({n_out/n*100:.1f}%)** detected using **{method}**"),
        table(f"Outlier Detection — {method} (first {show_n} of {n})", cols, rows),
        figure("Outlier Scatterplot", fig),
        success(f"Total observations: **{n}** · Outliers detected: **{n_out}** · "
                f"Outlier rate: **{n_out/n*100:.2f}%**"),
    ]
    return result("explorer:outliers", "Outlier Detection Table", blocks)


# ====================================================================
# 12. POST-HOC COMPARISON TABLES
# ====================================================================


def explore_posthoc(p: dict) -> dict:
    k = int(p.get("k", 3))
    f_effect = float(p.get("f_effect", 0.4))
    n_per = int(p.get("n_per", 25))
    method = p.get("method", "Tukey HSD")
    seed = int(p.get("seed", 42))

    rng = np.random.default_rng(seed)
    means = [f_effect * i for i in range(k)]
    data = [rng.normal(m, 1, n_per) for m in means]
    grand_mean = np.mean(np.concatenate(data))
    ss_b = sum(n_per * (m - grand_mean) ** 2 for m in means)
    ss_w = sum(np.sum((d - m) ** 2) for d, m in zip(data, means))
    df_b = k - 1
    df_w = k * n_per - k
    ms_w = ss_w / df_w
    ms_b = ss_b / df_b
    f_obs = (ss_b / df_b) / ms_w if ms_w > 0 else float("inf")
    p_anova = 1 - sps.f.cdf(f_obs, df_b, df_w) if f_obs != float("inf") else 0

    pairs = list(itertools.combinations(range(k), 2))
    rows = []
    for i, j in pairs:
        diff = means[i] - means[j]
        se = math.sqrt(ms_w * (1 / n_per + 1 / n_per))
        t_val = diff / se if se > 0 else 0
        if method == "Tukey HSD":
            q_val = abs(diff) / math.sqrt(ms_w / n_per) if ms_w > 0 else 0
            p_adj = 1 - sps.studentized_range.cdf(q_val, k, df_w)
        elif method == "Holm":
            p_raw = 2 * (1 - sps.t.cdf(abs(t_val), df_w))
            p_adj = p_raw  # placeholder; true Holm ordering applied below
        else:
            p_raw = 2 * (1 - sps.t.cdf(abs(t_val), df_w))
            p_adj = min(p_raw * len(pairs), 1.0)
        half_width = se * sps.t.ppf(1 - 0.05 / (2 * len(pairs)), df_w)
        star = "***" if p_adj < 0.001 else "**" if p_adj < 0.01 else "*" if p_adj < 0.05 else ""
        rows.append({
            "cmp": f"{chr(65 + i)} vs {chr(65 + j)}",
            "diff": diff, "se": se, "t": t_val, "p": p_adj, "ci": ci(diff - half_width, diff + half_width, ".3f"), "star": star,
            "raw_idx": None,
        })

    if method == "Holm":
        order = sorted(range(len(rows)), key=lambda r: rows[r]["p"])
        for rank, raw_idx in enumerate(order):
            p_new = min(rows[raw_idx]["p"] * (len(rows) - rank), 1.0)
            rows[raw_idx]["p"] = rows[order[rank - 1]]["p"] if rank > 0 and p_new < rows[order[rank - 1]]["p"] else p_new
        for r in rows:
            r["star"] = "***" if r["p"] < 0.001 else "**" if r["p"] < 0.01 else "*" if r["p"] < 0.05 else ""

    cols = [{"name": "Comparison", "type": "mixed"}, {"name": "Mean Diff", "type": "mixed"},
            {"name": "SE", "type": "mixed"}, {"name": "t", "type": "mixed"},
            {"name": "p-adjusted", "type": "mixed"}, {"name": "95% CI", "type": "mixed"},
            {"name": "", "type": "mixed"}]
    data_rows = [[r["cmp"], round(r["diff"], 3), round(r["se"], 3), round(r["t"], 3),
                  round(r["p"], 4), r["ci"], r["star"]] for r in rows]

    sig_cols = [{"name": "Group", "type": "mixed"}] + [{"name": chr(65 + j), "type": "mixed"} for j in range(k)]
    sig_rows = []
    for i in range(k):
        row = [chr(65 + i)]
        for j in range(k):
            if i == j:
                row.append("—")
            else:
                found = next((r for r in rows if r["cmp"] == f"{chr(65 + i)} vs {chr(65 + j)}"
                              or r["cmp"] == f"{chr(65 + j)} vs {chr(65 + i)}"), None)
                row.append(found["star"] if found else "")
        sig_rows.append(row)

    blocks = [
        info(f"**Post-hoc comparisons** are conducted after a significant ANOVA to identify which "
             f"groups differ.\n"
             f"- **Tukey HSD**: controls FWER for all pairwise comparisons (most powerful for all pairs)\n"
             f"- **Bonferroni**: divides α by the number of comparisons (most conservative)\n"
             f"- **Holm**: sequential Bonferroni (more powerful than Bonferroni)\n\n"
             f"**{method}** was used with **{k} groups** and **{n_per} observations** per group.\n"
             f"Overall ANOVA: F({df_b}, {df_w}) = {f_obs:.2f}, p = {_apa_p(p_anova)} (Cohen's f = {f_effect:.2f})."),
        table(f"Post-hoc Comparisons — {method}", cols, data_rows),
        table("Pairwise Significance Matrix (* p<.05, ** p<.01, *** p<.001)", sig_cols, sig_rows),
    ]
    return result("explorer:posthoc", "Post-Hoc Comparison Tables", blocks)


# ====================================================================
# 13. SURVIVAL / LIFE TABLES
# ====================================================================


def explore_survival(p: dict) -> dict:
    n = int(p.get("n", 100))
    event_rate = float(p.get("event_rate", 0.10))
    censoring = float(p.get("censoring", 0.15))
    n_intervals = int(p.get("n_intervals", 10))
    seed = int(p.get("seed", 42))

    rng = np.random.default_rng(seed)
    times = rng.exponential(1 / event_rate, n)
    censored = rng.random(n) < censoring
    obs_time = np.where(censored, times * rng.uniform(0.3, 0.8, n), times)
    event = (~censored).astype(int)
    max_t = np.percentile(obs_time, 95)
    cut_points = np.linspace(0, max_t, n_intervals + 1)

    life_rows = []
    n_at_risk = n
    prev_surv = 1.0
    for i in range(n_intervals):
        t_start = cut_points[i]
        t_end = cut_points[i + 1]
        in_int = (obs_time >= t_start) & (obs_time < t_end)
        n_events = int(event[in_int].sum())
        n_cens = int(censored[in_int].sum())
        n_exit = n_events + n_cens
        if n_at_risk > 0:
            surv_prob = 1 - n_events / n_at_risk
            cum_surv = prev_surv * surv_prob
        else:
            surv_prob = 1
            cum_surv = prev_surv
        life_rows.append({
            "int": f"{t_start:.1f}–{t_end:.1f}", "at_risk": n_at_risk, "events": n_events,
            "cens": n_cens, "sp": round(surv_prob, 4), "cs": round(cum_surv, 4),
        })
        n_at_risk -= n_exit
        prev_surv = cum_surv

    cols = [{"name": "Interval", "type": "mixed"}, {"name": "At Risk", "type": "mixed"},
            {"name": "Events", "type": "mixed"}, {"name": "Censored", "type": "mixed"},
            {"name": "Survival Prob", "type": "mixed"}, {"name": "Cum. Survival", "type": "mixed"}]
    data_rows = [[r["int"], r["at_risk"], r["events"], r["cens"], r["sp"], r["cs"]] for r in life_rows]

    km_times = [0.0]
    km_surv = [1.0]
    for r in life_rows:
        end = float(r["int"].split("–")[1])
        km_times.append(end)
        km_surv.append(r["cs"])
        km_times.append(end)
        km_surv.append(r["cs"])

    fig = go.Figure(go.Scatter(x=km_times, y=km_surv, mode="lines", name="Kaplan-Meier",
                               line=dict(color=_PRIMARY, width=2)))
    _dark(fig, height=300, title="")
    fig.update_layout(xaxis_title="Time", yaxis_title="Survival Probability", yaxis=dict(range=[0, 1]))

    median_time = next((r["int"] for r in life_rows if r["cs"] <= 0.5), "Not reached")

    blocks = [
        info("**Life Table / Kaplan-Meier** estimates the survival function from censored data.\n"
             "- **At Risk**: number still under observation at interval start\n"
             "- **Events**: number who experienced the event\n"
             "- **Censored**: lost to follow-up or event-free at study end\n"
             "- **Survival Prob**: conditional probability of surviving the interval\n"
             "- **Cum. Survival**: product of interval survival probabilities (Kaplan-Meier estimate)\n"
             "- **Median Survival**: time when cumulative survival drops to 50%"),
        table("Life Table", cols, data_rows),
        figure("Kaplan-Meier Curve", fig),
        success(f"**Median Survival Time**: {median_time}"),
    ]
    return result("explorer:survival", "Survival / Life Table", blocks)


# ====================================================================
# 14. MULTIPLE TESTING CORRECTION
# ====================================================================


def explore_multitest(p: dict) -> dict:
    n_tests = int(p.get("n_tests", 20))
    n_true = int(p.get("n_true", int(n_tests * 0.3)))
    alpha = float(p.get("alpha", 0.05))
    methods = p.get("methods", ["Bonferroni", "Holm", "BH-FDR"])
    seed = int(p.get("seed", 42))

    n_true = min(n_true, n_tests)
    rng = np.random.default_rng(seed)
    p_values = rng.uniform(0, 1, n_tests)
    for i in range(n_true):
        p_values[i] = 1 - rng.random() ** (1 / 20)  # beta(1,20)
    p_values = np.clip(p_values, 0.0001, 0.9999)

    raw_sig = p_values < alpha
    show = [m for m in ["Bonferroni", "Holm", "BH-FDR"] if m in methods]

    cols = [{"name": "Test #", "type": "mixed"}, {"name": "Raw p", "type": "mixed"}]
    data_rows = []
    bonf = np.clip(p_values * n_tests, 0, 1)
    holm = np.ones(n_tests)
    sorted_idx = np.argsort(p_values)
    for rank, idx in enumerate(sorted_idx):
        holm[idx] = min(p_values[idx] * (n_tests - rank), 1.0)
        if rank > 0:
            holm[idx] = max(holm[idx], holm[sorted_idx[rank - 1]])
    bh = np.ones(n_tests)
    for rank, idx in enumerate(sorted_idx):
        bh[idx] = min(p_values[idx] * n_tests / (rank + 1), 1.0)

    sig_counts = {"None (raw)": int(raw_sig.sum())}
    for m in show:
        if m == "Bonferroni":
            sig = bonf < alpha
            cols += [{"name": "Bonferroni", "type": "mixed"}, {"name": "Bonf Sig", "type": "mixed"}]
            sig_counts[m] = int(sig.sum())
        elif m == "Holm":
            sig = holm < alpha
            cols += [{"name": "Holm", "type": "mixed"}, {"name": "Holm Sig", "type": "mixed"}]
            sig_counts[m] = int(sig.sum())
        else:
            sig = bh < alpha
            cols += [{"name": "BH-FDR", "type": "mixed"}, {"name": "BH Sig", "type": "mixed"}]
            sig_counts[m] = int(sig.sum())

    for i in range(n_tests):
        row = [i + 1, round(float(p_values[i]), 4)]
        for m in show:
            if m == "Bonferroni":
                row += [round(float(bonf[i]), 4), "✓" if bonf[i] < alpha else ""]
            elif m == "Holm":
                row += [round(float(holm[i]), 4), "✓" if holm[i] < alpha else ""]
            else:
                row += [round(float(bh[i]), 4), "✓" if bh[i] < alpha else ""]
        data_rows.append(row)

    show_n = min(15, n_tests)
    sum_rows = [[k, f"{v}/{n_tests}"] for k, v in sig_counts.items()]
    blocks = [
        info(f"**Multiple Testing Corrections** control error rates when testing many hypotheses.\n"
             f"- **Bonferroni**: α/n — most conservative, controls FWER\n"
             f"- **Holm**: sequential Bonferroni — more powerful than Bonferroni, controls FWER\n"
             f"- **BH-FDR**: Benjamini-Hochberg — controls false discovery rate (less conservative)\n\n"
             f"With {n_tests} tests at α = {alpha}, we expect **{n_tests * alpha:.1f} false positives** by chance."),
        table(f"Corrected p-values (showing first {show_n} of {n_tests})",
              cols[:4 + 2 * len(show)], data_rows[:show_n]),
        table("Summary — Significant tests", [{"name": "Method", "type": "mixed"},
              {"name": "Sig Count", "type": "mixed"}], sum_rows),
    ]
    return result("explorer:multitest", "Multiple Testing Correction", blocks)


# ====================================================================
# 15. POWER CURVE SUMMARY
# ====================================================================


def explore_power(p: dict) -> dict:
    test_type = p.get("test_type", "Two-sample t-test")
    effect_sizes = p.get("effect_sizes", [0.2, 0.5, 0.8])
    alpha = float(p.get("alpha", 0.05))
    max_n = int(p.get("max_n", 200))

    n_range = np.arange(5, max_n + 1, 5)
    from scipy.stats import nct
    from scipy.stats import norm as norm_dist

    fig = go.Figure()
    table_rows = []
    for idx, d in enumerate(effect_sizes):
        powers = []
        for n_i in n_range:
            if test_type == "Two-sample t-test":
                df = 2 * n_i - 2
                ncp = d / math.sqrt(2 / n_i)
                t_crit = sps.t.ppf(1 - alpha / 2, df)
                power = 1 - nct.cdf(t_crit, df, ncp) + nct.cdf(-t_crit, df, ncp)
            elif test_type == "One-sample t-test":
                df = n_i - 1
                ncp = d * math.sqrt(n_i)
                t_crit = sps.t.ppf(1 - alpha / 2, df)
                power = 1 - nct.cdf(t_crit, df, ncp) + nct.cdf(-t_crit, df, ncp)
            else:
                p1 = 0.3
                p2 = np.clip(p1 + d * 0.15, 0.01, 0.99)
                se = math.sqrt(p1 * (1 - p1) / n_i + p2 * (1 - p2) / n_i)
                z_crit = norm_dist.ppf(1 - alpha / 2)
                power = norm_dist.cdf((p2 - p1) / se - z_crit) + norm_dist.cdf(-(p2 - p1) / se - z_crit)
            powers.append(min(max(float(power), 0), 1))
        fig.add_trace(go.Scatter(x=n_range, y=powers, mode="lines", name=f"d = {d}",
                                 line=dict(color=_COLORS[idx % len(_COLORS)], width=2)))
        for n_sample in [20, 50, 100, 200, 500]:
            if n_sample <= max_n:
                ge = n_range[n_range >= n_sample]
                if len(ge) > 0:
                    idx_n = int(np.where(n_range == ge[0])[0][0])
                    table_rows.append([n_sample, d, round(powers[idx_n], 3)])

    fig.add_hline(y=0.8, line_dash="dash", line_color="gray", opacity=0.5,
                  annotation_text="80% power")
    _dark(fig, height=350, title="")
    fig.update_layout(xaxis_title="Sample Size (per group)", yaxis_title="Power")

    blocks = [
        info("**Statistical Power** = 1 − β = probability of detecting a true effect.\n"
             "- **80% power** is the conventional minimum (20% Type II error rate)\n"
             "- Power increases with: larger sample size, larger effect size, higher α, lower variability\n"
             "- Use power curves to find the minimum sample size that achieves 80% power\n"
             "- Underpowered studies waste resources and fail to detect real effects"),
        figure(f"Power Curves — {test_type}", fig),
    ]
    if table_rows:
        blocks.append(table("Power Values at Selected Sample Sizes",
                            [{"name": "n/group", "type": "mixed"}, {"name": "Effect (d)", "type": "mixed"},
                             {"name": "Power", "type": "mixed"}], table_rows))
    return result("explorer:power", "Power Curve Summary", blocks)


# ====================================================================
# 16. WIDE vs LONG / TIDY DATA
# ====================================================================


def _tidy_principles():
    tidy = pd.DataFrame({
        "Subject": ["A", "A", "B", "B", "C", "C"],
        "Condition": ["Pre", "Post", "Pre", "Post", "Pre", "Post"],
        "Score": [85, 92, 78, 88, 91, 97],
    })
    messy = pd.DataFrame({
        "Subject": ["A", "B", "C"],
        "Pre": [85, 78, 91],
        "Post": [92, 88, 97],
    })
    return info(
        "**Tidy Data** is a standard way of structuring datasets proposed by Hadley Wickham (2014).\n"
        "A dataset is **tidy** when it satisfies three rules:\n\n"
        "1. **Each variable** is a column\n"
        "2. **Each observation** is a row\n"
        "3. **Each value** is a single cell\n\n"
        "The opposite is **messy data** — where variables may be spread across columns, "
        "observations may be split across rows, or values may be crammed into cells."), \
        _df_to_table("Tidy Example (each variable a column)", tidy), \
        _df_to_table("Messy Example (same data, Condition spread across columns)", messy)


def _wide_vs_long():
    wide = pd.DataFrame({"Subject": ["A", "B", "C", "D"],
                         "T1_Score": [85, 78, 91, 88],
                         "T2_Score": [92, 88, 97, 84],
                         "T3_Score": [89, 85, 95, 90]})
    long_df = wide.melt(id_vars=["Subject"], var_name="Timepoint", value_name="Score")
    comp = pd.DataFrame({
        "Aspect": ["Readability", "Statistical modeling", "Plotting (ggplot/plotly)",
                   "Repeated measures", "Memory efficiency", "Common file format"],
        "Wide": ["Easier for human review", "Needs manual reshaping", "Requires melting first",
                 "Implicit (column position)", "More compact (fewer rows)", "Excel, CSV for reporting"],
        "Long": ["Harder to scan", "Built-in support (formulas)", "Native support (hue, facet)",
                 "Explicit (column values)", "More rows, fewer columns", "CSV for analysis, databases"],
    })
    return info(
        "**Wide format** (unstacked) has one row per subject and separate columns for repeated "
        "measures. **Long format** (stacked) has one row per observation with an index column "
        "identifying the subject and a column identifying the measurement occasion.\n\n"
        "Wide is easier for humans to read; long is required by most statistical software."), \
        _df_to_table("Wide Format (1 row per subject)", wide), \
        _df_to_table("Long Format (1 row per measurement)", long_df), \
        _df_to_table("Wide vs Long — When to Use Each", comp)


def _pivoting():
    base = pd.DataFrame({"Subject": ["A", "A", "A", "B", "B", "B", "C", "C", "C"],
                         "Visit": ["Week 1", "Week 2", "Week 3"] * 3,
                         "BP": [120, 118, 115, 130, 128, 125, 140, 138, 135]})
    pivoted = base.pivot(index="Subject", columns="Visit", values="BP")
    return info(
        "**Pivoting** converts data from long to wide format. Each unique value in a \"key\" "
        "column becomes a new column, and values from a \"value\" column fill the cells.\n\n"
        "Three arguments to `pivot()`:\n"
        "1. **index** — the column whose unique values become row labels (e.g. Subject)\n"
        "2. **columns** — the column whose unique values become new column names (e.g. Visit)\n"
        "3. **values** — the column whose values fill the cells\n\n"
        "If duplicates exist, use `pivot_table()` with an `aggfunc` (mean, sum, …).\n"
        "In R: `tidyr::pivot_wider()`; in Excel: PivotTable."), \
        _df_to_table("Starting Data (Long Format)", base), \
        _df_to_table("After pivot(index='Subject', columns='Visit', values='BP') — Wide", pivoted.reset_index())


def _melting():
    wide = pd.DataFrame({"Country": ["USA", "UK", "Japan", "Canada"],
                         "2019": [21.4, 18.2, 15.3, 17.8],
                         "2020": [19.8, 16.5, 14.1, 16.2],
                         "2021": [22.1, 19.0, 16.8, 18.5]})
    melted = wide.melt(id_vars=["Country"], var_name="Year", value_name="GDP_Growth")
    vis = pd.DataFrame({"Column": ["Country", "2019", "2020", "2021"],
                        "Role": ["id_var (stays)", "melt into rows", "melt into rows", "melt into rows"]})
    return info(
        "**Melting** (unpivoting/stacking) converts data from wide to long. You specify which "
        "columns are **identifier variables** (`id_vars`) that stay as columns; all other columns "
        "are melted into a key-value pair.\n\n"
        "Every non-id column becomes a row in the output. This is why melting is sometimes called "
        "\"unpivoting\" — you take the headers and turn them into data.\n"
        "In R: `tidyr::pivot_longer()`; in Excel: Power Query → Unpivot Columns."), \
        _df_to_table("Starting Data (Wide Format — Year columns hold one variable)", wide), \
        _df_to_table("After melt(id_vars=['Country'], var_name='Year', ...) — Long", melted), \
        _df_to_table("Which columns to melt?", vis)


def _transposing():
    orig = pd.DataFrame({"Metric": ["Mean", "SD", "Min", "Max"],
                         "Group_A": [85.3, 6.2, 72, 98],
                         "Group_B": [78.1, 8.5, 61, 95],
                         "Group_C": [91.7, 5.8, 80, 100]})
    transposed = orig.set_index("Metric").T.reset_index()
    transposed = transposed.rename(columns={"index": "Group"})
    mat = pd.DataFrame(np.random.default_rng(42).integers(0, 100, (3, 4)),
                       columns=[f"Col_{c+1}" for c in range(4)],
                       index=[f"Row_{r+1}" for r in range(3)])
    return info(
        "**Transposing** swaps rows and columns — the first row becomes the first column and so "
        "on. Unlike pivoting/melting, transposing ignores data types; it is purely geometric.\n\n"
        "**Good use cases**: converting summary-statistics tables, flipping confusion matrices, "
        "preparing data for specific plotting/export.\n"
        "**Caution**: transposing a DataFrame converts all columns to the same dtype (usually "
        "string/object). It is a *layout* operation, not a *reshaping* operation."), \
        _df_to_table("Original (rows = statistics)", orig), \
        _df_to_table("Transposed (groups × metrics)", transposed), \
        _df_to_table("Interactive: original matrix (3×4)", mat), \
        _df_to_table("Interactive: transposed matrix", mat.T.reset_index())


def _wide_long_overview():
    flowchart = pd.DataFrame({
        "You have...": ["One row per subject, repeated measures in columns",
                        "One row per observation, categorical time column",
                        "Variables as rows, observations as columns",
                        "Summary table (e.g., means per group)"],
        "You want...": ["Long format for analysis / plotting", "Wide format for report / comparison",
                        "Standard data format (observations as rows)", "Different orientation for publication"],
        "Operation": ["Melt / Unpivot → df.melt()", "Pivot → df.pivot()", "Transpose → df.T", "Transpose → df.T"],
    })
    demo = pd.DataFrame({"ID": [1, 2, 3], "Pre_Score": [80, 75, 90], "Post_Score": [88, 82, 95]})
    melted = demo.melt(id_vars=["ID"], var_name="Timepoint", value_name="Score")
    return info(
        "Use these four operations to move between any tabular layout. **Rule of thumb**: if you "
        "find yourself writing loops over column names to do an analysis, your data is probably "
        "not tidy.\n\nReference: Wickham, H. (2014). Tidy Data. *Journal of Statistical Software*, 59(10)."), \
        _df_to_table("Decision Flowchart — which operation?", flowchart), \
        _df_to_table("1. Original (Wide)", demo), \
        _df_to_table("2. Melt → Long", melted), \
        _df_to_table("3. Pivot back → Wide", melted.pivot(index="ID", columns="Timepoint", values="Score").reset_index()), \
        _df_to_table("4. Transpose", demo.reset_index().T.reset_index())


def explore_wide_long(p: dict) -> dict:
    topic = p.get("topic", "Tidy Data Principles")
    blocks: list[dict] = []
    if topic == "Tidy Data Principles":
        blocks += list(_tidy_principles())
    elif topic == "Wide vs Long Format":
        blocks += list(_wide_vs_long())
    elif topic == "Pivoting (Long → Wide)":
        blocks += list(_pivoting())
    elif topic == "Melting / Unpivoting (Wide → Long)":
        blocks += list(_melting())
    elif topic == "Transposing":
        blocks += list(_transposing())
    else:
        blocks += list(_wide_long_overview())
    return result("explorer:wide_long", f"Tidy Data — {topic}", blocks)


# ====================================================================
# 17. APA / JOURNAL EXPORT
# ====================================================================


def explore_apa(p: dict) -> dict:
    table_type = p.get("table_type", "Descriptive Statistics")
    decimal_places = int(p.get("decimal_places", 3))
    include_stars = bool(p.get("include_stars", True))
    include_ci = bool(p.get("include_ci", True))
    rng = np.random.default_rng(42)
    dec = decimal_places

    if table_type == "Descriptive Statistics":
        data = _generate_sample_data(100, "Normal")
        se = np.std(data, ddof=1) / math.sqrt(100)
        cols = [{"name": "Variable", "type": "mixed"}, {"name": "M", "type": "mixed"},
                {"name": "SD", "type": "mixed"}, {"name": "SE", "type": "mixed"},
                {"name": "95% CI", "type": "mixed"}, {"name": "Skew", "type": "mixed"},
                {"name": "Kurtosis", "type": "mixed"}]
        rows = [["Score",
                 f"{np.mean(data):.{dec}f}", f"{np.std(data, ddof=1):.{dec}f}", f"{se:.{dec}f}",
                 f"[{np.mean(data)-1.96*se:.{dec}f}, {np.mean(data)+1.96*se:.{dec}f}]",
                 f"{sps.skew(data):.{dec}f}", f"{sps.kurtosis(data, fisher=True):.{dec}f}"]]
        title = "APA-Style Descriptive Statistics"
    elif table_type == "Correlation Matrix":
        data = rng.multivariate_normal([0] * 4, np.eye(4) * 0.5 + 0.5, 100)
        corr = np.corrcoef(data.T)
        cols = [{"name": "", "type": "mixed"}] + [{"name": f"V{i+1}", "type": "mixed"} for i in range(4)]
        rows = [[f"V{i+1}"] + [f"{corr[i, j]:.{dec}f}" for j in range(4)] for i in range(4)]
        title = "APA-Style Correlation Matrix"
    elif table_type == "Regression Results":
        n_pred = 3
        beta = rng.uniform(-1, 1, n_pred + 1)
        se_v = rng.uniform(0.05, 0.3, n_pred + 1)
        t_vals = beta / se_v
        p_vals = 2 * (1 - sps.t.cdf(abs(t_vals), 96))
        stars = ["***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "" for p in p_vals]
        cols = [{"name": "Predictor", "type": "mixed"}, {"name": "β", "type": "mixed"},
                {"name": "SE", "type": "mixed"}, {"name": "t", "type": "mixed"}]
        rows = []
        for i in range(n_pred + 1):
            row = [("Intercept" if i == 0 else f"X{i}"),
                   f"{beta[i]:.{dec}f}", f"{se_v[i]:.{dec}f}", f"{t_vals[i]:.{dec}f}"]
            if include_stars:
                if len(cols) == 4:
                    cols.append({"name": "", "type": "mixed"})
                row.append(stars[i])
            if include_ci:
                if len(cols) == 5:
                    cols.append({"name": "95% CI", "type": "mixed"})
                elif len(cols) == 4:
                    cols.append({"name": "95% CI", "type": "mixed"})
                row.append(f"[{beta[i]-1.96*se_v[i]:.{dec}f}, {beta[i]+1.96*se_v[i]:.{dec}f}]")
            rows.append(row)
        title = "APA-Style Regression Results"
    elif table_type == "ANOVA Summary":
        cols = [{"name": "Source", "type": "mixed"}, {"name": "SS", "type": "mixed"},
                {"name": "df", "type": "mixed"}, {"name": "MS", "type": "mixed"},
                {"name": "F", "type": "mixed"}, {"name": "p", "type": "mixed"},
                {"name": "η²", "type": "mixed"}]
        rows = [
            ["Between Groups", f"{rng.uniform(10, 50):.{dec}f}", "2", f"{rng.uniform(5, 25):.{dec}f}",
             f"{rng.uniform(3, 15):.{dec}f}", f"{rng.uniform(0.001, 0.05):.{dec}f}", f"{rng.uniform(0.1, 0.5):.{dec}f}"],
            ["Within Groups", f"{rng.uniform(20, 80):.{dec}f}", "57", f"{rng.uniform(0.5, 2):.{dec}f}", "", "", ""],
            ["Total", "", "59", "", "", "", ""],
        ]
        title = "APA-Style ANOVA Summary"
    elif table_type == "Contingency Table":
        mat = rng.integers(5, 50, (2, 3))
        cols = [{"name": "", "type": "mixed"}, {"name": "Cat A", "type": "mixed"},
                {"name": "Cat B", "type": "mixed"}, {"name": "Cat C", "type": "mixed"}]
        rows = [["Group 1"] + [int(x) for x in mat[0]], ["Group 2"] + [int(x) for x in mat[1]]]
        title = "APA-Style Contingency Table"
    else:
        cols = [{"name": "Analysis", "type": "mixed"}, {"name": "Effect Size", "type": "mixed"},
                {"name": "Value", "type": "mixed"}, {"name": "95% CI", "type": "mixed"},
                {"name": "Interpretation", "type": "mixed"}]
        rows = [
            ["Group Comparison", "Cohen's d", f"{rng.uniform(0.2, 0.8):.{dec}f}",
             f"[{rng.uniform(0.1, 0.3):.{dec}f}, {rng.uniform(0.5, 0.9):.{dec}f}]", "Medium"],
            ["Association", "Cramér's V", f"{rng.uniform(0.1, 0.5):.{dec}f}", "", "Medium"],
            ["ANOVA", "η²", f"{rng.uniform(0.06, 0.14):.{dec}f}", "", "Medium"],
        ]
        title = "APA-Style Effect Size Summary"

    blocks = [
        info(f"Publication-ready **{table_type}** table. Copy the table from the Output screen "
             f"(Copy TSV / Copy CSV) to paste it into your manuscript."),
        table(title, cols, rows, footnote="Note. N = 100 (illustrative sample)." if table_type == "Descriptive Statistics" else None),
        warning("Values in this APA generator are **simulated for illustration** — replace them "
                "with your real analysis output before submitting."),
    ]
    return result("explorer:apa", f"APA Export — {table_type}", blocks)


# ====================================================================
# dispatcher
# ====================================================================

_EXPLORERS: dict[str, callable] = {
    "frequency": explore_frequency,
    "crosstab": explore_crosstab,
    "expected_freq": explore_expected_freq,
    "odds_risk": explore_odds_risk,
    "cond_prob": explore_cond_prob,
    "bayes": explore_bayes,
    "oneway": explore_oneway,
    "twoway": explore_twoway,
    "healthcare": explore_healthcare,
    "epidemiology": explore_epidemiology,
    "outliers": explore_outliers,
    "posthoc": explore_posthoc,
    "survival": explore_survival,
    "multitest": explore_multitest,
    "power": explore_power,
    "wide_long": explore_wide_long,
    "apa": explore_apa,
}


def compute_explorer(name: str, params: dict) -> dict:
    fn = _EXPLORERS.get(name)
    if fn is None:
        return result(
            f"explorer:{name}", "Unavailable",
            [warning(f"Unknown explorer: {name!r}")],
        )
    try:
        return fn(params or {})
    except Exception as e:
        return result(
            f"explorer:{name}", "Error",
            [{"type": "error", "content": str(e)}],
        )
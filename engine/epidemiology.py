"""Epidemiology calculator — standalone compute functions for epi measures.

Every function accepts plain numeric inputs (no dataset needed) and returns
a ``result()`` dict with tables, figures, and interpretation blocks.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np
import plotly.graph_objects as go
from scipy import stats as sps

from number_needed import number_needed
from results import (
    _sanitize_nan,
    figure,
    format_p_value,
    info,
    result,
    table,
    text,
    warning,
    success,
    error,
    num, ci,
    step,
)
from scipy.stats import chi2

# ── Shared display constants ──────────────────────────────────────────
_PRIMARY = "#4C78A8"
_CONTRAST = "#E45756"
_GREEN = "#54A24B"
_ORANGE = "#E4875B"
_DARK_BG = "rgba(0,0,0,0)"
_DARK_GRID = "#2e303b"


def _dark(fig: go.Figure, height: int = 350, title: str = "") -> None:
    fig.update_layout(
        template="plotly_dark",
        height=height,
        title=title,
        margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor=_DARK_BG,
        plot_bgcolor=_DARK_BG,
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)


def _fmt(v: float, nd: int = 4) -> str:
    if v == float("inf") or v == float("-inf"):
        return "∞"
    return num(v, f".{nd}f")


def _fmt_pct(v: float, nd: int = 1) -> str:
    if v == float("inf") or math.isnan(v):
        return "∞" if v == float("inf") else "—"
    return f"{v * 100:.{nd}f}%"


def _ci_log_scale(est: float, se: float, z: float = 1.96) -> tuple[float, float]:
    """CI on log scale, returned as (lo, hi) on original scale."""
    if est <= 0 or se <= 0 or not np.isfinite(se):
        return (float("nan"), float("nan"))
    lo = math.exp(math.log(est) - z * se)
    hi = math.exp(math.log(est) + z * se)
    return (lo, hi)


# =====================================================================
# 1.  2×2 TABLE MEASURES
# =====================================================================

def two_by_two_measures(
    a: int, b: int, c: int, d: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Core epidemiological measures from a 2×2 table.

    Layout::

        Outcome+   Outcome−
        ───────────────────
        Exposed      a          b
        Unexposed    c          d

    Parameters
    ----------
    a : exposed, outcome+
    b : exposed, outcome−
    c : unexposed, outcome+
    d : unexposed, outcome−
    alpha : significance level for CIs (default 0.05 → 95% CI)

    Returns
    -------
    Result dict with tables, figure, and interpretation.
    """
    a, b, c, d = int(a), int(b), int(c), int(d)
    n = a + b + c + d
    z = sps.norm.ppf(1 - alpha / 2)

    if n == 0:
        return result("epi:2x2", "2×2 Table Measures", [error("All cells are zero.")])

    # ── Cell totals ────────────────────────────────────────────────
    n_exp = a + b
    n_unexp = c + d
    n_out = a + c
    n_no = b + d

    # ── Risks ──────────────────────────────────────────────────────
    risk_exp = a / n_exp if n_exp > 0 else 0.0
    risk_unexp = c / n_unexp if n_unexp > 0 else 0.0

    # ── Odds ───────────────────────────────────────────────────────
    odds_exp = a / b if b > 0 else float("inf")
    odds_unexp = c / d if d > 0 else float("inf")

    # ── Relative Risk ──────────────────────────────────────────────
    rr = risk_exp / risk_unexp if risk_unexp > 0 else float("inf")
    rr_se = math.sqrt(1 / a - 1 / n_exp + 1 / c - 1 / n_unexp) if min(a, c) > 0 and n_exp > 0 and n_unexp > 0 else float("nan")
    rr_lo, rr_hi = _ci_log_scale(rr, rr_se, z)

    # ── Odds Ratio ─────────────────────────────────────────────────
    or_val = (a * d) / (b * c) if b > 0 and c > 0 else float("inf")
    or_se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d) if min(a, b, c, d) > 0 else float("nan")
    or_lo, or_hi = _ci_log_scale(or_val, or_se, z)

    # ── Risk Difference (Attributable Risk) ────────────────────────
    rd = risk_exp - risk_unexp
    rd_se = math.sqrt(risk_exp * (1 - risk_exp) / n_exp + risk_unexp * (1 - risk_unexp) / n_unexp) if n_exp > 0 and n_unexp > 0 else float("nan")
    rd_lo = rd - z * rd_se if np.isfinite(rd_se) else float("nan")
    rd_hi = rd + z * rd_se if np.isfinite(rd_se) else float("nan")

    # ── Attributable Risk % ────────────────────────────────────────
    ar_pct = rd / risk_exp * 100 if risk_exp > 0 else float("inf")

    # ── Population Attributable Risk ───────────────────────────────
    par = (n_out / n) - risk_unexp if n > 0 else 0.0
    pe = n_exp / n if n > 0 else 0.0  # prevalence of exposure
    par_pct = par / (n_out / n) * 100 if n_out > 0 else 0.0
    paf = pe * (rr - 1) / (1 + pe * (rr - 1)) if (1 + pe * (rr - 1)) != 0 and np.isfinite(rr) else float("inf")

    # ── NNT / NNH ──────────────────────────────────────────────────
    nn = number_needed(rd)
    nnt = nn["value"]

    # ── Statistical tests ──────────────────────────────────────────
    chi2, p_chi2, _, _ = sps.chi2_contingency(np.array([[a, b], [c, d]]), correction=False)
    fisher_or, fisher_p = sps.fisher_exact(np.array([[a, b], [c, d]]))

    # ── Figure: risk comparison ────────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Exposed", x=["Risk"], y=[risk_exp * 100],
        marker_color=_CONTRAST, text=[f"{risk_exp * 100:.1f}%"], textposition="outside",
    ))
    fig.add_trace(go.Bar(
        name="Unexposed", x=["Risk"], y=[risk_unexp * 100],
        marker_color=_PRIMARY, text=[f"{risk_unexp * 100:.1f}%"], textposition="outside",
    ))
    fig.update_layout(
        barmode="group", template="plotly_dark", height=280,
        yaxis=dict(range=[0, max(risk_exp, risk_unexp) * 150 + 5], title="Risk (%)"),
        margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    # ── Contingency table ──────────────────────────────────────────
    ct_cols = [
        {"name": "", "type": "text"},
        {"name": "Outcome +", "type": "number", "format": "d"},
        {"name": "Outcome −", "type": "number", "format": "d"},
        {"name": "Total", "type": "number", "format": "d"},
    ]
    ct_rows = [
        ["Exposed", a, b, n_exp],
        ["Unexposed", c, d, n_unexp],
        ["Total", n_out, n_no, n],
    ]

    # ── Measures table ─────────────────────────────────────────────
    def _ci_str(lo, hi):
        if not np.isfinite(lo) or not np.isfinite(hi):
            return "—"
        return ci(lo, hi, ".4f")

    measures_cols = [
        {"name": "Measure", "type": "text"},
        {"name": "Value", "type": "text"},
        {"name": "95% CI", "type": "text"},
    ]
    measures_rows = [
        ["Risk (exposed)", _fmt(risk_exp), "—"],
        ["Risk (unexposed)", _fmt(risk_unexp), "—"],
        ["Risk Difference (RD)", _fmt(rd), f"[{_fmt(rd_lo)}, {_fmt(rd_hi)}]"],
        ["Relative Risk (RR)", _fmt(rr), f"[{_fmt(rr_lo)}, {_fmt(rr_hi)}]"],
        ["Odds Ratio (OR)", _fmt(or_val), f"[{_fmt(or_lo)}, {_fmt(or_hi)}]"],
        ["Attributable Risk %", f"{ar_pct:.1f}%", "—"],
        ["Population Attributable Risk", _fmt(par), "—"],
        ["Population Attributable Fraction", _fmt(paf) if np.isfinite(paf) else "∞", "—"],
        [nn["label"], _fmt(nnt, 1) if np.isfinite(nnt) else "∞", "—"],
        ["χ² (Pearson)", num(chi2, ".3f"), "—"],
        ["p-value", format_p_value(p_chi2), "—"],
        ["Fisher's exact p", format_p_value(fisher_p), "—"],
    ]

    # ── Interpretation ─────────────────────────────────────────────
    interp_parts = []
    if rr != float("inf") and np.isfinite(rr):
        if rr < 1:
            interp_parts.append(f"Exposure is **protective** (RR = {rr:.3f}).")
        elif rr > 1:
            interp_parts.append(f"Exposure **increases** risk (RR = {rr:.3f}).")
        else:
            interp_parts.append("No association between exposure and outcome.")
    if np.isfinite(or_val):
        interp_parts.append(f"OR = {or_val:.3f}" + (
            " (OR ≈ RR — outcome is rare)" if max(risk_exp, risk_unexp) < 0.1 and abs(or_val - rr) < 0.1
            else " (OR diverges from RR — outcome is common)"))
    if np.isfinite(nnt):
        interp_parts.append(nn["sentence"])
    if p_chi2 < 0.05:
        interp_parts.append(f"The association is statistically significant ({format_p_value(p_chi2)}).")
    else:
        interp_parts.append(f"The association is not statistically significant ({format_p_value(p_chi2)}).")

    blocks = [
        info("\n\n".join(interp_parts) if interp_parts else "No data to interpret."),
        table("2×2 Contingency Table", ct_cols, ct_rows),
        figure("Risk Comparison", fig),
        table("Effect Measures", measures_cols, measures_rows),
    ]

    steps = [
        step(1, "Risks in each group", r"R_1 = \frac{a}{a+b},\quad R_0 = \frac{c}{c+d}",
             subresult=f"R₁ = {a}/{n_exp} = {risk_exp:.4f}; R₀ = {c}/{n_unexp} = {risk_unexp:.4f}"),
        step(2, "Risk difference with a Wald CI",
             r"RD = R_1 - R_0,\quad SE = \sqrt{\frac{R_1(1-R_1)}{a+b} + \frac{R_0(1-R_0)}{c+d}}",
             subresult=f"RD = {rd:.4f}, SE = {rd_se:.4f}, CI {rd_lo:.4f} to {rd_hi:.4f}"),
        step(3, "Relative risk, CI on the log scale",
             r"RR = \frac{R_1}{R_0},\quad SE(\ln RR) = \sqrt{\frac1a - \frac1{a+b} + \frac1c - \frac1{c+d}},\quad "
             r"e^{\ln RR \pm z\,SE}",
             subresult=f"RR = {rr:.4f}, SE(ln RR) = {rr_se:.4f}, CI {rr_lo:.4f} to {rr_hi:.4f}"),
        step(4, "Odds ratio, CI on the log scale (Woolf)",
             r"OR = \frac{ad}{bc},\quad SE(\ln OR) = \sqrt{\frac1a + \frac1b + \frac1c + \frac1d}",
             subresult=f"OR = {or_val:.4f}, SE(ln OR) = {or_se:.4f}, CI {or_lo:.4f} to {or_hi:.4f}"),
        step(5, "Attributable measures",
             r"AR\% = \frac{RD}{R_1},\quad PAF = \frac{p_e(RR-1)}{1 + p_e(RR-1)},\quad NNT = \frac{1}{|RD|}",
             subresult=f"AR% = {ar_pct:.1f}%, p_e = {pe:.4f}, PAF = {paf:.4f}, NNT/NNH = {nnt:.1f}"),
        step(6, "Tests of association",
             r"\chi^2 = \sum \frac{(O - E)^2}{E} \text{ (Pearson, no continuity correction)}; \text{ Fisher's exact test}",
             subresult=f"χ² = {chi2:.3f}, p = {p_chi2:.4g}; Fisher p = {fisher_p:.4g}"),
    ]
    return result("epi:2x2", "2×2 Table Measures", blocks, steps=steps)


# =====================================================================
# 2.  SCREENING / DIAGNOSTIC TESTS
# =====================================================================

def diagnostic_accuracy(
    tp: int, fp: int, fn: int, tn: int,
    prevalence: float | None = None,
) -> dict[str, Any]:
    """
    Full diagnostic test evaluation from a 2×2 confusion matrix.

    Parameters
    ----------
    tp, fp, fn, tn : cell counts
    prevalence : optional — if provided, computes PPV/NPV at this prevalence

    Returns
    -------
    Result dict with sensitivity, specificity, PPV, NPV, LR+, LR−, DOR, etc.
    """
    tp, fp, fn, tn = int(tp), int(fp), int(fn), int(tn)
    n = tp + fp + fn + tn
    if n == 0:
        return result("epi:diag", "Diagnostic Accuracy", [error("All cells are zero.")])

    sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    ppv = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    npv = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    acc = (tp + tn) / n
    youden = sens + spec - 1
    f1 = 2 * ppv * sens / (ppv + sens) if (ppv + sens) > 0 else 0.0
    lr_plus = sens / (1 - spec) if spec < 1 else float("inf")
    lr_minus = (1 - sens) / spec if spec > 0 else float("inf")
    dor = lr_plus / lr_minus if lr_minus > 0 else float("inf")

    # Prevalence-adjusted PPV/NPV (Bayesian)
    prev_adj = prevalence if prevalence is not None else (tp + fn) / n if n > 0 else 0.0
    ppv_adj = (sens * prev_adj) / (sens * prev_adj + (1 - spec) * (1 - prev_adj)) if (sens * prev_adj + (1 - spec) * (1 - prev_adj)) > 0 else 0.0
    npv_adj = (spec * (1 - prev_adj)) / ((1 - sens) * prev_adj + spec * (1 - prev_adj)) if ((1 - sens) * prev_adj + spec * (1 - prev_adj)) > 0 else 0.0

    # NNS (number needed to screen)
    nns = 1 / ppv_adj if ppv_adj > 0 else float("inf")

    # ── Confusion matrix heatmap ───────────────────────────────────
    cm = np.array([[tp, fn], [fp, tn]], dtype=float)
    fig = go.Figure(data=go.Heatmap(
        z=cm,
        x=["Predicted +", "Predicted −"],
        y=["Actual +", "Actual −"],
        text=[[str(int(v)) for v in row] for row in cm],
        texttemplate="%{text}",
        colorscale="Blues",
        showscale=False,
    ))
    _dark(fig, height=300, title="Confusion Matrix")

    # ── Tables ─────────────────────────────────────────────────────
    cm_cols = [
        {"name": "", "type": "text"},
        {"name": "Predicted +", "type": "number", "format": "d"},
        {"name": "Predicted −", "type": "number", "format": "d"},
        {"name": "Total", "type": "number", "format": "d"},
    ]
    cm_rows = [
        ["Actual +", tp, fn, tp + fn],
        ["Actual −", fp, tn, fp + tn],
        ["Total", tp + fp, fn + tn, n],
    ]

    acc_cols = [
        {"name": "Metric", "type": "text"},
        {"name": "Value", "type": "text"},
        {"name": "Interpretation", "type": "text"},
    ]

    def _interp_sens(s):
        if s >= 0.95: return "Excellent — few missed"
        if s >= 0.85: return "Good — acceptable for screening"
        if s >= 0.70: return "Moderate — some cases missed"
        return "Poor — many cases missed"

    def _interp_spec(s):
        if s >= 0.95: return "Excellent — few false positives"
        if s >= 0.85: return "Good — acceptable"
        if s >= 0.70: return "Moderate — many false positives"
        return "Poor — high false positive rate"

    def _interp_lr(lr, is_pos=True):
        if is_pos:
            if lr >= 10: return "Strong — rules IN"
            if lr >= 5: return "Moderate"
            if lr >= 2: return "Weak"
            return "Negligible"
        else:
            if lr <= 0.1: return "Strong — rules OUT"
            if lr <= 0.2: return "Moderate"
            if lr <= 0.5: return "Weak"
            return "Negligible"

    acc_rows = [
        ["Sensitivity (Recall)", _fmt(sens), _interp_sens(sens)],
        ["Specificity", _fmt(spec), _interp_spec(spec)],
        ["PPV (Precision)", _fmt(ppv), ""],
        ["NPV", _fmt(npv), ""],
        ["Accuracy", _fmt(acc), ""],
        ["Youden's J", _fmt(youden), "J ≥ 0.8 = excellent" if youden >= 0.8 else "J ≥ 0.6 = good" if youden >= 0.6 else "J < 0.6 = moderate/poor"],
        ["F1 Score", _fmt(f1), ""],
        ["LR+ (Positive Likelihood Ratio)", _fmt(lr_plus) if np.isfinite(lr_plus) else "∞", _interp_lr(lr_plus, True)],
        ["LR− (Negative Likelihood Ratio)", _fmt(lr_minus), _interp_lr(lr_minus, False)],
        ["Diagnostic Odds Ratio", _fmt(dor) if np.isfinite(dor) else "∞", ""],
    ]

    prev_cols = [
        {"name": "Metric", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    prev_rows = [
        ["Assumed Prevalence", _fmt(prev_adj)],
        ["Post-test Prob (test +)", _fmt(ppv_adj)],
        ["Post-test Prob (test −)", _fmt(1 - npv_adj)],
        ["Number Needed to Screen", _fmt(nns, 1) if np.isfinite(nns) else "∞"],
    ]

    # ── Interpretation ─────────────────────────────────────────────
    interp = []
    if lr_plus >= 10 and lr_minus <= 0.1:
        interp.append("**Excellent test** — LR+ > 10 rules the condition in; LR− < 0.1 rules it out.")
    elif lr_plus >= 10:
        interp.append(f"**LR+ = {lr_plus:.1f}** — strong evidence to rule the condition IN when positive.")
    elif lr_minus <= 0.1:
        interp.append(f"**LR− = {lr_minus:.3f}** — strong evidence to rule the condition OUT when negative.")
    else:
        interp.append("Modest diagnostic value — neither threshold for ruling in/out is met.")

    if prev_adj < 0.05:
        interp.append(f"⚠️ Even with good sensitivity/specificity, low prevalence ({prev_adj:.1%}) means most positives will be false positives.")
    if youden >= 0.8:
        interp.append(f"Youden's J = {youden:.3f} — excellent discrimination.")

    blocks = [
        info("\n\n".join(interp)),
        table("2×2 Confusion Matrix", cm_cols, cm_rows),
        figure("Confusion Matrix", fig),
        table("Diagnostic Accuracy Metrics", acc_cols, acc_rows),
        table("Prevalence-Adjusted Metrics", prev_cols, prev_rows),
    ]

    steps = [
        step(1, "Sensitivity and specificity", r"Se = \frac{TP}{TP+FN},\quad Sp = \frac{TN}{TN+FP}",
             subresult=f"Se = {tp}/{tp + fn} = {sens:.4f}; Sp = {tn}/{tn + fp} = {spec:.4f}"),
        step(2, "Predictive values in this sample", r"PPV = \frac{TP}{TP+FP},\quad NPV = \frac{TN}{TN+FN}",
             subresult=f"PPV = {ppv:.4f}; NPV = {npv:.4f}"),
        step(3, "Likelihood ratios and the diagnostic odds ratio",
             r"LR^+ = \frac{Se}{1-Sp},\quad LR^- = \frac{1-Se}{Sp},\quad DOR = \frac{LR^+}{LR^-}",
             subresult=f"LR+ = {lr_plus:.3f}; LR− = {lr_minus:.3f}; DOR = {dor:.3f}"),
        step(4, "Predictive values at the chosen prevalence (Bayes' theorem)",
             r"PPV = \frac{Se\,\pi}{Se\,\pi + (1-Sp)(1-\pi)},\quad NPV = \frac{Sp(1-\pi)}{(1-Se)\pi + Sp(1-\pi)}",
             subresult=f"π = {prev_adj:.4f}: PPV = {ppv_adj:.4f}, NPV = {npv_adj:.4f}"),
        step(5, "Summary indices", r"J = Se + Sp - 1,\quad \text{accuracy} = \frac{TP+TN}{n}",
             subresult=f"Youden J = {youden:.4f}; accuracy = {acc:.4f}; F1 = {f1:.4f}"),
    ]
    return result("epi:diag", "Diagnostic Accuracy", blocks, steps=steps)


def prevalence_adjusted(
    sensitivity: float,
    specificity: float,
    prevalence: float,
    population: int = 10000,
) -> dict[str, Any]:
    """
    Compute PPV, NPV, and population impact for given sensitivity,
    specificity, and prevalence.

    Parameters
    ----------
    sensitivity : 0–1
    specificity : 0–1
    prevalence : proportion (0–1)
    population : total population screened

    Returns
    -------
    Result dict with Bayesian updating, population table, and interpretation.
    """
    sens = max(0.0, min(1.0, float(sensitivity)))
    spec = max(0.0, min(1.0, float(specificity)))
    prev = max(0.0, min(1.0, float(prevalence)))
    pop = max(1, int(population))

    p_d = prev
    p_nd = 1 - prev
    p_pos = sens * p_d + (1 - spec) * p_nd
    p_neg = (1 - sens) * p_d + spec * p_nd

    ppv = (sens * p_d) / p_pos if p_pos > 0 else 0.0
    npv = (spec * p_nd) / p_neg if p_neg > 0 else 0.0
    post_neg_disease = ((1 - sens) * p_d) / p_neg if p_neg > 0 else 0.0

    lr_plus = sens / (1 - spec) if spec < 1 else float("inf")
    lr_minus = (1 - sens) / spec if spec > 0 else float("inf")
    pre_odds = p_d / p_nd if p_nd > 0 else float("inf")
    post_odds_pos = pre_odds * lr_plus if np.isfinite(lr_plus) else float("inf")
    post_odds_neg = pre_odds * lr_minus

    # Population simulation
    tp = int(pop * p_d * sens)
    fn = int(pop * p_d * (1 - sens))
    fp = int(pop * p_nd * (1 - spec))
    tn = int(pop * p_nd * spec)

    nns = 1 / ppv if ppv > 0 else float("inf")

    # ── Figure: probability update ─────────────────────────────────
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=["Pre-test", "Post-test (+)", "Post-test (−)"],
        y=[prev * 100, ppv * 100, (1 - npv) * 100],
        marker_color=[_PRIMARY, _CONTRAST, _GREEN],
        text=[f"{v:.1f}%" for v in [prev * 100, ppv * 100, (1 - npv) * 100]],
        textposition="outside",
    ))
    _dark(fig, height=300, title="Bayesian Probability Update")

    # ── Tables ─────────────────────────────────────────────────────
    pop_cols = [
        {"name": "", "type": "text"},
        {"name": "Disease +", "type": "number", "format": "d"},
        {"name": "Disease −", "type": "number", "format": "d"},
        {"name": "Total", "type": "number", "format": "d"},
    ]
    pop_rows = [
        ["Test +", tp, fp, tp + fp],
        ["Test −", fn, tn, fn + tn],
        ["Total", tp + fn, fp + tn, pop],
    ]

    bayes_cols = [
        {"name": "Step", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    bayes_rows = [
        ["Pre-test probability (prevalence)", num(prev, ".4f")],
        ["Pre-test odds", num(pre_odds, ".4f")],
        ["LR+", _fmt(lr_plus) if np.isfinite(lr_plus) else "∞"],
        ["LR−", _fmt(lr_minus)],
        ["Post-test odds (if +)", _fmt(post_odds_pos) if np.isfinite(post_odds_pos) else "∞"],
        ["Post-test odds (if −)", _fmt(post_odds_neg)],
        ["PPV = P(D|+)", num(ppv, ".4f")],
        ["NPV = P(¬D|−)", num(npv, ".4f")],
        ["P(D|−) = false reassurance", num(post_neg_disease, ".4f")],
        ["Number Needed to Screen", _fmt(nns, 1) if np.isfinite(nns) else "∞"],
    ]

    # ── Interpretation ─────────────────────────────────────────────
    interp = []
    interp.append(
        f"**Screening {pop:,} people** at prevalence {prev:.1%}:\n"
        f"- **{tp:,}** true positives, **{fp:,}** false positives\n"
        f"- **{fn:,}** false negatives (missed cases), **{tn:,}** true negatives"
    )
    interp.append(
        f"**PPV = {ppv:.1%}** — of those who test positive, {ppv:.1%} actually have the disease.\n"
        f"**NPV = {npv:.1%}** — of those who test negative, {npv:.1%} truly don't have it."
    )
    if prev < 0.05:
        interp.append(
            f"⚠️ **Low prevalence ({prev:.1%})** means most positives are false positives. "
            f"Consider confirmatory testing for all positives."
        )
    if nns < 100:
        interp.append(f"**NNS = {nns:.0f}** — efficient screening program.")
    elif nns < 500:
        interp.append(f"**NNS = {nns:.0f}** — moderate efficiency.")
    else:
        interp.append(f"**NNS = {nns:.0f}** — many need screening for one case detected.")

    blocks = [
        info("\n\n".join(interp)),
        figure("Bayesian Probability Update", fig),
        table("Population Simulation", pop_cols, pop_rows),
        table("Bayesian Updating", bayes_cols, bayes_rows),
    ]

    return result("epi:prevalence_adj", "Prevalence-Adjusted Diagnostic Metrics", blocks)


# =====================================================================
# 3.  STRATIFIED ANALYSIS / CONFOUNDING
# =====================================================================

def stratified_analysis(
    tables: list[dict[str, int]],
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Mantel-Haenszel stratified analysis for confounding assessment.

    Parameters
    ----------
    tables : list of dicts, each with keys a, b, c, d
        Each dict is one stratum (e.g., age group, site).

    Returns
    -------
    Result dict with stratum-specific ORs, MH pooled OR, and confounding assessment.
    """
    if not tables:
        return result("epi:stratified", "Stratified Analysis", [error("No strata provided.")])

    z = sps.norm.ppf(0.975)  # 95% CI

    stratum_data = []
    for i, t in enumerate(tables):
        a, b, c, d = int(t.get("a", 0)), int(t.get("b", 0)), int(t.get("c", 0)), int(t.get("d", 0))
        n = a + b + c + d
        if n == 0:
            continue

        # Stratum-specific OR
        or_s = (a * d) / (b * c) if b > 0 and c > 0 else float("inf")
        or_se = math.sqrt(1/a + 1/b + 1/c + 1/d) if min(a, b, c, d) > 0 else float("nan")
        or_lo, or_hi = _ci_log_scale(or_s, or_se, z)

        # Stratum-specific RR
        risk_exp = a / (a + b) if (a + b) > 0 else 0
        risk_unexp = c / (c + d) if (c + d) > 0 else 0
        rr_s = risk_exp / risk_unexp if risk_unexp > 0 else float("inf")

        stratum_data.append({
            "stratum": i + 1,
            "a": a, "b": b, "c": c, "d": d, "n": n,
            "or": or_s, "or_lo": or_lo, "or_hi": or_hi,
            "rr": rr_s,
            "risk_exp": risk_exp, "risk_unexp": risk_unexp,
        })

    if not stratum_data:
        return result("epi:stratified", "Stratified Analysis", [error("All strata have zero cells.")])

    # ── Mantel-Haenszel pooled OR ──────────────────────────────────
    num_mh = sum(s["a"] * s["d"] / s["n"] for s in stratum_data if s["n"] > 0)
    den_mh = sum(s["b"] * s["c"] / s["n"] for s in stratum_data if s["n"] > 0)
    mh_or = num_mh / den_mh if den_mh > 0 else float("inf")

    # MH pooled RR
    num_rr = sum(s["a"] * (s["c"] + s["d"]) / s["n"] for s in stratum_data if s["n"] > 0)
    den_rr = sum(s["c"] * (s["a"] + s["b"]) / s["n"] for s in stratum_data if s["n"] > 0)
    mh_rr = num_rr / den_rr if den_rr > 0 else float("inf")

    # ── Crude OR (ignoring strata) ─────────────────────────────────
    total_a = sum(s["a"] for s in stratum_data)
    total_b = sum(s["b"] for s in stratum_data)
    total_c = sum(s["c"] for s in stratum_data)
    total_d = sum(s["d"] for s in stratum_data)
    crude_or = (total_a * total_d) / (total_b * total_c) if total_b > 0 and total_c > 0 else float("inf")

    # ── Confounding assessment ─────────────────────────────────────
    pct_diff = abs(crude_or - mh_or) / mh_or * 100 if mh_or > 0 and np.isfinite(mh_or) and np.isfinite(crude_or) else 0
    if pct_diff > 20:
        confounding = "Yes — crude OR differs >20% from adjusted (MH) OR"
    elif pct_diff > 10:
        confounding = "Possible — crude OR differs 10–20% from adjusted (MH) OR"
    else:
        confounding = "Minimal — crude OR and adjusted (MH) OR are similar"

    # ── Breslow-Day homogeneity, CMH test and the MH odds ratio's CI ─────
    # H0 (Breslow-Day): every stratum has the same OR. Each stratum's expected
    # count under the common MH odds ratio solves a quadratic; statsmodels'
    # StratifiedTable implements Breslow & Day (1980) and the Robins-Breslow-
    # Greenland variance for the pooled OR.
    from statsmodels.stats.contingency_tables import StratifiedTable

    usable = [st_ for st_ in stratum_data if st_["n"] > 0]
    st_tab = StratifiedTable([np.array([[st_["a"], st_["b"]], [st_["c"], st_["d"]]], dtype=float) for st_ in usable])
    bd_df = len(usable) - 1
    try:
        bd = st_tab.test_equal_odds(adjust=False)
        bd_stat, bd_p = float(bd.statistic), float(bd.pvalue)
    except Exception:  # pragma: no cover - degenerate strata
        bd_stat, bd_p = float("nan"), float("nan")
    try:
        mh_lo, mh_hi = (float(x) for x in st_tab.oddsratio_pooled_confint(alpha=alpha))
    except Exception:  # pragma: no cover
        mh_lo, mh_hi = float("nan"), float("nan")
    cmh = st_tab.test_null_odds(correction=False)
    cmh_stat, cmh_p = float(cmh.statistic), float(cmh.pvalue)

    # ── Figure: forest plot of stratum-specific ORs ────────────────
    y_labels = [f"Stratum {s['stratum']}" for s in stratum_data] + ["MH Pooled"]
    or_vals = [s["or"] for s in stratum_data] + [mh_or]
    or_los = [s["or_lo"] for s in stratum_data] + [float("nan")]
    or_his = [s["or_hi"] for s in stratum_data] + [float("nan")]

    fig = go.Figure()
    # Stratum-specific ORs with CIs
    for i, (label, or_v, lo, hi) in enumerate(zip(y_labels[:-1], or_vals[:-1], or_los[:-1], or_his[:-1])):
        if np.isfinite(or_v):
            fig.add_trace(go.Scatter(
                x=[lo, hi] if np.isfinite(lo) and np.isfinite(hi) else [or_v, or_v],
                y=[label, label],
                mode="lines", line=dict(color=_PRIMARY, width=2),
                showlegend=False,
            ))
            fig.add_trace(go.Scatter(
                x=[or_v], y=[label], mode="markers",
                marker=dict(color=_PRIMARY, size=10),
                showlegend=False,
            ))
    # MH pooled
    if np.isfinite(mh_or):
        fig.add_trace(go.Scatter(
            x=[mh_or], y=["MH Pooled"], mode="markers",
            marker=dict(color=_CONTRAST, size=12, symbol="diamond"),
            name="MH Pooled OR",
        ))
    # Reference line at OR=1
    fig.add_vline(x=1, line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_layout(
        template="plotly_dark", height=max(250, 60 * len(stratum_data) + 100),
        xaxis_title="Odds Ratio (log scale)", xaxis_type="log",
        margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    # ── Tables ─────────────────────────────────────────────────────
    strata_cols = [
        {"name": "Stratum", "type": "number", "format": "d"},
        {"name": "a", "type": "number", "format": "d"},
        {"name": "b", "type": "number", "format": "d"},
        {"name": "c", "type": "number", "format": "d"},
        {"name": "d", "type": "number", "format": "d"},
        {"name": "OR", "type": "text"},
        {"name": "95% CI", "type": "text"},
        {"name": "RR", "type": "text"},
    ]
    strata_rows = []
    for s in stratum_data:
        ci = f"[{_fmt(s['or_lo'], 3)}, {_fmt(s['or_hi'], 3)}]" if np.isfinite(s["or_lo"]) and np.isfinite(s["or_hi"]) else "—"
        strata_rows.append([
            s["stratum"], s["a"], s["b"], s["c"], s["d"],
            _fmt(s["or"], 3), ci, _fmt(s["rr"], 3),
        ])

    summary_cols = [
        {"name": "Measure", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    summary_rows = [
        ["Crude OR (unadjusted)", _fmt(crude_or, 3)],
        ["MH Pooled OR (adjusted)", _fmt(mh_or, 3)],
        [f"{100 * (1 - alpha):g}% CI (Robins–Breslow–Greenland)", f"[{_fmt(mh_lo, 3)}, {_fmt(mh_hi, 3)}]"],
        ["Cochran–Mantel–Haenszel χ² (H₀: OR = 1)", num(cmh_stat, ".3f")],
        ["CMH p", format_p_value(cmh_p)],
        ["MH Pooled RR", _fmt(mh_rr, 3)],
        ["% Difference (crude vs adjusted)", f"{pct_diff:.1f}%"],
        ["Confounding Assessment", confounding],
        ["Breslow-Day χ²", num(bd_stat, ".3f")],
        ["Breslow-Day p", format_p_value(bd_p)],
        ["Homogeneity", "No evidence the stratum ORs differ (p ≥ 0.05)" if not bd_p < 0.05
         else "The stratum ORs differ (p < 0.05): report them separately (effect modification)"],
        ["N strata", str(len(stratum_data))],
    ]

    blocks = [
        info(
            f"**Crude OR = {crude_or:.3f}**, **MH Adjusted OR = {mh_or:.3f}**\n\n"
            f"{confounding}.\n\n"
            f"{'Strata are homogeneous' if bd_p >= 0.05 else '⚠️ Strata are heterogeneous — interaction may be present'} "
            f"(Breslow-Day {format_p_value(bd_p)})."
        ),
        figure("Forest Plot — Stratum-Specific ORs", fig),
        table("Stratum-Specific Measures", strata_cols, strata_rows),
        table("Summary", summary_cols, summary_rows),
    ]

    steps = [
        step(1, "Odds ratio in each stratum", r"OR_k = \frac{a_k d_k}{b_k c_k}",
             subresult=", ".join(f"stratum {st_['stratum']}: {_fmt(st_['or'], 3)}" for st_ in stratum_data)),
        step(2, "Crude odds ratio (strata collapsed)", r"OR_{crude} = \frac{\sum a \sum d}{\sum b \sum c}",
             subresult=f"{_fmt(crude_or, 4)}"),
        step(3, "Mantel–Haenszel pooled odds ratio", r"OR_{MH} = \frac{\sum_k a_k d_k / n_k}{\sum_k b_k c_k / n_k}",
             subresult=f"{num_mh:.4f} / {den_mh:.4f} = {_fmt(mh_or, 4)}; CI {_fmt(mh_lo, 3)} to {_fmt(mh_hi, 3)} "
                       "(Robins–Breslow–Greenland variance)"),
        step(4, "Confounding", r"\Delta = \frac{|OR_{crude} - OR_{MH}|}{OR_{MH}}",
             subresult=f"{pct_diff:.1f}%: {confounding}"),
        step(5, "Cochran–Mantel–Haenszel test of OR = 1",
             r"\chi^2_{CMH} = \frac{\left(\sum_k (a_k - E[a_k])\right)^2}{\sum_k \operatorname{Var}(a_k)}",
             subresult=f"χ² = {cmh_stat:.3f}, {format_p_value(cmh_p)}"),
        step(6, "Breslow–Day test that the stratum ORs are equal",
             r"\chi^2_{BD} = \sum_k \frac{(a_k - \tilde a_k)^2}{\operatorname{Var}(\tilde a_k)},\ "
             r"\tilde a_k \text{ expected under } OR_{MH}",
             subresult=f"χ²({bd_df}) = {bd_stat:.3f}, {format_p_value(bd_p)}"),
    ]
    return result("epi:stratified", "Stratified Analysis & Confounding Assessment", blocks, steps=steps)


# =====================================================================
# 4.  BIAS ANALYSIS
# =====================================================================

def misclassification_bias(
    observed_or: float,
    sens_exposure: float = 1.0,
    spec_exposure: float = 1.0,
    sens_outcome: float = 1.0,
    spec_outcome: float = 1.0,
) -> dict[str, Any]:
    """
    Correct an observed OR for non-differential misclassification.

    Uses the bias factor method:
        corrected_OR = observed_OR / bias_factor
        bias_factor = [(Se + Sp - 1) for exposure] × [(Se + Sp - 1) for outcome]

    Parameters
    ----------
    observed_or : the OR you computed from misclassified data
    sens_exposure, spec_exposure : sensitivity/specificity of exposure measurement
    sens_outcome, spec_outcome : sensitivity/specificity of outcome measurement

    Returns
    -------
    Result dict with corrected OR and bias factor.
    """
    observed_or = float(observed_or)

    # Bias factor for exposure misclassification
    bf_exp = sens_exposure + spec_exposure - 1
    # Bias factor for outcome misclassification
    bf_out = sens_outcome + spec_outcome - 1
    # Combined bias factor
    bf = bf_exp * bf_out

    corrected_or = observed_or / bf if bf > 0 else float("inf")

    # ── Table ──────────────────────────────────────────────────────
    meas_cols = [
        {"name": "Parameter", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    meas_rows = [
        ["Observed OR", num(observed_or, ".4f")],
        ["Sensitivity (exposure)", num(sens_exposure, ".4f")],
        ["Specificity (exposure)", num(spec_exposure, ".4f")],
        ["Sensitivity (outcome)", num(sens_outcome, ".4f")],
        ["Specificity (outcome)", num(spec_outcome, ".4f")],
        ["Bias Factor (exposure)", num(bf_exp, ".4f")],
        ["Bias Factor (outcome)", num(bf_out, ".4f")],
        ["Combined Bias Factor", num(bf, ".4f")],
        ["Corrected OR", f"{corrected_or:.4f}" if np.isfinite(corrected_or) else "∞"],
    ]

    # ── Interpretation ─────────────────────────────────────────────
    interp = []
    if bf < 1:
        interp.append(
            f"**Bias factor = {bf:.3f} < 1** — misclassification **attenuates** the OR toward the null.\n"
            f"The true OR is likely **stronger** than observed ({corrected_or:.3f} vs {observed_or:.3f})."
        )
    elif bf > 1:
        interp.append(
            f"**Bias factor = {bf:.3f} > 1** — misclassification **inflates** the OR away from the null.\n"
            f"The true OR is likely **weaker** than observed ({corrected_or:.3f} vs {observed_or:.3f})."
        )
    else:
        interp.append("**Bias factor = 1** — no net bias from misclassification.")

    if sens_exposure < 0.8 or spec_exposure < 0.8:
        interp.append("⚠️ Low exposure measurement accuracy — substantial bias expected.")
    if sens_outcome < 0.8 or spec_outcome < 0.8:
        interp.append("⚠️ Low outcome measurement accuracy — substantial bias expected.")

    blocks = [
        info("\n\n".join(interp)),
        table("Misclassification Bias Analysis", meas_cols, meas_rows),
    ]

    return result("epi:misclass", "Misclassification Bias Analysis", blocks)


def _e_of(rr: float) -> float:
    """E-value of a risk ratio on any side of 1 (VanderWeele & Ding 2017)."""
    r = rr if rr >= 1 else 1 / rr
    return r + math.sqrt(r * (r - 1))


def e_value(
    estimate: float,
    is_rr: bool = True,
    ci_lower: float | None = None,
    ci_upper: float | None = None,
    rare_outcome: bool = False,
    baseline_risk: float | None = None,
) -> dict[str, Any]:
    """
    Compute the E-value for unmeasured confounding (VanderWeele & Ding 2017).

    The E-value is the minimum strength of association, on the risk-ratio
    scale, that an unmeasured confounder would need with both the exposure and
    the outcome to fully explain away the observed association.

    Parameters
    ----------
    estimate : the observed RR or OR
    is_rr : True if the estimate is a risk ratio, False if an odds ratio
    ci_lower, ci_upper : optional confidence limits of the estimate
    rare_outcome : for an OR, True when the outcome is rare (< 15%), so OR ≈ RR
    baseline_risk : for an OR, the outcome risk in the unexposed group; when
        given, the OR is converted exactly: RR = OR / (1 − p0 + p0·OR)
    """
    estimate = float(estimate)
    if not np.isfinite(estimate) or estimate <= 0:
        return result("epi:evalue", "E-value", [error("Estimate must be positive and finite.")])
    if baseline_risk is not None and not (0 < float(baseline_risk) < 1):
        return result("epi:evalue", "E-value", [error("Baseline risk must be between 0 and 1.")])

    # Put an odds ratio on the risk-ratio scale before computing the E-value.
    if is_rr:
        conv_note = "The estimate is a risk ratio and is used as it is."

        def to_rr(v: float) -> float:
            return v
    elif baseline_risk is not None:
        p0 = float(baseline_risk)
        conv_note = (f"The odds ratio is converted to a risk ratio with the baseline risk "
                     f"p₀ = {p0:g}: RR = OR / (1 − p₀ + p₀·OR) (Zhang & Yu 1998).")

        def to_rr(v: float) -> float:
            return v / (1 - p0 + p0 * v)
    elif rare_outcome:
        conv_note = "The outcome is rare (< 15%), so the odds ratio approximates the risk ratio."

        def to_rr(v: float) -> float:
            return v
    else:
        conv_note = ("The outcome is common (≥ 15%), so the risk ratio is approximated by "
                     "√OR (VanderWeele & Ding 2017). Give the baseline risk for an exact conversion.")

        def to_rr(v: float) -> float:
            return math.sqrt(v)

    rr = to_rr(estimate)
    e_val = _e_of(rr)

    # E-value for the confidence limit closest to the null.
    e_ci: float | None = None
    ci_note = "Enter the confidence limits to get the E-value for the interval."
    lo = float(ci_lower) if ci_lower not in (None, "") else None
    hi = float(ci_upper) if ci_upper not in (None, "") else None
    if lo is not None and hi is not None:
        if not (0 < lo <= estimate <= hi):
            return result("epi:evalue", "E-value", [error(
                "The confidence limits must be positive and contain the estimate.")])
        rr_lo, rr_hi = to_rr(lo), to_rr(hi)
        if rr_lo <= 1 <= rr_hi:
            e_ci = 1.0
            ci_note = "The interval includes 1, so the E-value for the interval is 1."
        else:
            e_ci = _e_of(rr_lo if rr >= 1 else rr_hi)
            ci_note = ("The E-value for the limit closest to 1: a confounder this strong "
                       "could move the interval to include 1.")

    meas_cols = [
        {"name": "Parameter", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    meas_rows = [
        ["Observed estimate", f"{num(estimate, '.4f')} ({'RR' if is_rr else 'OR'})"],
        ["Risk ratio used", num(rr, ".4f")],
        ["E-value (point estimate)", num(e_val, ".4f")],
        ["E-value (confidence limit)", num(e_ci, ".4f") if e_ci is not None else "—"],
    ]

    if e_val > 10:
        strength = "very robust"
    elif e_val > 5:
        strength = "moderately robust"
    elif e_val > 2:
        strength = "modestly robust"
    else:
        strength = "not robust"
    interp = [
        f"**E-value = {e_val:.2f}** ({strength}). An unmeasured confounder associated with both "
        f"the exposure and the outcome by a risk ratio of {e_val:.2f} each, above and beyond the "
        "measured confounders, could explain away the estimate; a weaker one could not.",
        conv_note,
        ci_note,
    ]

    blocks = [
        info("\n\n".join(interp)),
        table("E-value Analysis", meas_cols, meas_rows),
    ]

    steps = [
        step(1, "Put the estimate on the risk-ratio scale",
             r"RR = OR \text{ (rare outcome)},\quad RR \approx \sqrt{OR} \text{ (common outcome)},"
             r"\quad RR = \frac{OR}{1 - p_0 + p_0\,OR} \text{ (baseline risk known)}",
             subresult=f"RR = {rr:.4f}"),
        step(2, "Take the ratio above 1", r"RR^* = RR \text{ if } RR \ge 1,\ \text{else } 1/RR",
             subresult=f"RR* = {max(rr, 1 / rr):.4f}"),
        step(3, "E-value (VanderWeele & Ding 2017)", r"E = RR^* + \sqrt{RR^*(RR^* - 1)}",
             subresult=f"E = {e_val:.4f}"),
    ]
    if e_ci is not None:
        steps.append(step(4, "E-value for the confidence limit closest to 1",
                          r"E_{CI} = 1 \text{ if the interval includes 1, else } E(\text{that limit})",
                          subresult=f"E_CI = {e_ci:.4f}"))
    return result("epi:evalue", "E-value for Unmeasured Confounding", blocks, steps=steps)


# =====================================================================
# 5.  SAMPLE SIZE
# =====================================================================

def sample_size_cohort(
    rr: float,
    risk_unexposed: float,
    alpha: float = 0.05,
    power: float = 0.80,
    ratio: float = 1.0,
) -> dict[str, Any]:
    """
    Sample size for a cohort study (or RCT) comparing two risks.

    Parameters
    ----------
    rr : expected relative risk
    risk_unexposed : risk in the unexposed/control group
    alpha : significance level (default 0.05)
    power : desired power (default 0.80)
    ratio : allocation ratio (n_exposed / n_unexposed)

    Returns
    -------
    Result dict with required sample sizes.
    """
    rr = float(rr)
    risk_unexposed = float(risk_unexposed)
    alpha = float(alpha)
    power = float(power)
    ratio = float(ratio)

    if rr <= 0 or risk_unexposed <= 0 or risk_unexposed >= 1:
        return result("epi:ss_cohort", "Sample Size — Cohort Study",
                      [error("RR must be > 0; risk must be between 0 and 1.")])

    risk_exposed = risk_unexposed * rr
    if risk_exposed >= 1:
        return result("epi:ss_cohort", "Sample Size — Cohort Study",
                      [error("Exposed risk ≥ 1 — unrealistic scenario.")])

    z_alpha = sps.norm.ppf(1 - alpha / 2)
    z_beta = sps.norm.ppf(power)

    # Variance under H1
    p_bar = (risk_exposed + ratio * risk_unexposed) / (1 + ratio)
    var1 = risk_exposed * (1 - risk_exposed)
    var0 = risk_unexposed * (1 - risk_unexposed)

    # Formula: n_per_group = (z_alpha * sqrt(var_pooled) + z_beta * sqrt(var1 + var0/ratio))^2 / (risk_exposed - risk_unexposed)^2
    numer = (z_alpha * math.sqrt(p_bar * (1 - p_bar) * (1 + 1/ratio)) + z_beta * math.sqrt(var1 + var0 / ratio)) ** 2
    denom = (risk_exposed - risk_unexposed) ** 2
    n_per_group = math.ceil(numer / denom) if denom > 0 else float("inf")

    n_unexposed = n_per_group
    n_exposed = math.ceil(n_per_group * ratio)
    n_total = n_exposed + n_unexposed

    # ── Figure: power curve ────────────────────────────────────────
    ns = np.arange(10, max(n_total * 2, 200), 10)
    powers = []
    for ni in ns:
        n_e = ni * ratio / (1 + ratio)
        n_u = ni / (1 + ratio)
        se = math.sqrt(var1 / n_e + var0 / n_u) if n_e > 0 and n_u > 0 else 1
        z = (abs(risk_exposed - risk_unexposed) - z_alpha * math.sqrt((var1 / ratio + var0) * (1 + ratio) / ni)) / se if se > 0 else 0
        pwr = sps.norm.cdf(z) if np.isfinite(z) else 0
        powers.append(max(0, min(1, pwr)))

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ns, y=powers, mode="lines", name="Power",
        line=dict(color=_PRIMARY, width=2),
    ))
    fig.add_hline(y=power, line_dash="dash", line_color=_CONTRAST, opacity=0.7,
                  annotation_text=f"Target: {power:.0%}")
    fig.add_vline(x=n_total, line_dash="dot", line_color=_GREEN, opacity=0.7,
                  annotation_text=f"N = {n_total}")
    _dark(fig, height=300, title="Power vs Total Sample Size")

    # ── Table ──────────────────────────────────────────────────────
    params_cols = [
        {"name": "Parameter", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    params_rows = [
        ["Risk (unexposed/control)", num(risk_unexposed, ".4f")],
        ["Risk (exposed/treatment)", num(risk_exposed, ".4f")],
        ["Relative Risk", num(rr, ".4f")],
        ["Absolute Risk Difference", num(abs(risk_exposed - risk_unexposed), ".4f")],
        ["Alpha (α)", num(alpha, ".4f")],
        ["Power (1 − β)", num(power, ".4f")],
        ["Allocation Ratio", num(ratio, ".2f")],
        ["N per group (unexposed)", f"{n_unexposed:,}"],
        ["N per group (exposed)", f"{n_exposed:,}"],
        ["**Total N required**", f"**{n_total:,}**"],
    ]

    blocks = [
        info(
            f"To detect RR = {rr:.2f} (risk: {risk_exposed:.1%} vs {risk_unexposed:.1%}) "
            f"with {power:.0%} power at α = {alpha}, you need **{n_total:,} total participants** "
            f"({n_exposed:,} exposed, {n_unexposed:,} unexposed)."
        ),
        figure("Power Curve", fig),
        table("Sample Size Parameters", params_cols, params_rows),
    ]

    steps = [
        step(1, "Risks to detect", r"R_1 = RR \times R_0", subresult=f"R₀ = {risk_unexposed:.4f}, R₁ = {risk_exposed:.4f}"),
        step(2, "Pooled risk", r"\bar p = \frac{R_1 + k R_0}{1 + k}", subresult=f"p̄ = {p_bar:.4f} (k = {ratio:g})"),
        step(3, "Sample size (Fleiss)",
             r"n = \frac{\left(z_{1-\alpha/2}\sqrt{\bar p(1-\bar p)(1 + 1/k)} + z_{1-\beta}\sqrt{R_1(1-R_1) + R_0(1-R_0)/k}\right)^2}{(R_1 - R_0)^2}",
             subresult=f"z_α = {z_alpha:.3f}, z_β = {z_beta:.3f}; n = {numer:.2f}/{denom:.5f} → {n_per_group}"),
        step(4, "Total", subresult=f"{n_exposed} exposed + {n_unexposed} unexposed = {n_total}"),
    ]
    return result("epi:ss_cohort", "Sample Size — Cohort Study", blocks, steps=steps)


def sample_size_case_control(
    or_val: float,
    prob_exposed_control: float,
    alpha: float = 0.05,
    power: float = 0.80,
    ratio: float = 1.0,
) -> dict[str, Any]:
    """
    Sample size for a case-control study.

    Parameters
    ----------
    or_val : expected odds ratio
    prob_exposed_control : proportion exposed among controls
    alpha : significance level
    power : desired power
    ratio : controls per case

    Returns
    -------
    Result dict with required sample sizes.
    """
    or_val = float(or_val)
    prob_exposed_control = float(prob_exposed_control)
    alpha = float(alpha)
    power = float(power)
    ratio = float(ratio)

    if or_val <= 0 or prob_exposed_control <= 0 or prob_exposed_control >= 1:
        return result("epi:ss_cc", "Sample Size — Case-Control Study",
                      [error("OR must be > 0; proportion must be between 0 and 1.")])

    p0 = prob_exposed_control
    p1 = or_val * p0 / (1 + p0 * (or_val - 1))
    if p1 >= 1 or p1 <= 0:
        return result("epi:ss_cc", "Sample Size — Case-Control Study",
                      [error("Invalid OR + exposure proportion combination.")])

    z_alpha = sps.norm.ppf(1 - alpha / 2)
    z_beta = sps.norm.ppf(power)

    p_bar = (p1 + ratio * p0) / (1 + ratio)
    numer = (z_alpha * math.sqrt(p_bar * (1 - p_bar) * (1 + 1/ratio)) + z_beta * math.sqrt(p1 * (1 - p1) + p0 * (1 - p0) / ratio)) ** 2
    denom = (p1 - p0) ** 2
    n_per_case = math.ceil(numer / denom) if denom > 0 else float("inf")

    n_cases = n_per_case
    n_controls = math.ceil(n_per_case * ratio)
    n_total = n_cases + n_controls

    params_cols = [
        {"name": "Parameter", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    params_rows = [
        ["Expected OR", num(or_val, ".4f")],
        ["P(exposed | controls)", num(p0, ".4f")],
        ["P(exposed | cases)", num(p1, ".4f")],
        ["Controls per case", num(ratio, ".2f")],
        ["Alpha (α)", num(alpha, ".4f")],
        ["Power (1 − β)", num(power, ".4f")],
        ["N cases required", f"{n_cases:,}"],
        ["N controls required", f"{n_controls:,}"],
        ["**Total N**", f"**{n_total:,}**"],
    ]

    blocks = [
        info(
            f"To detect OR = {or_val:.2f} (exposure: {p1:.1%} in cases vs {p0:.1%} in controls) "
            f"with {power:.0%} power at α = {alpha}, you need **{n_cases} cases** and "
            f"**{n_controls} controls** ({n_total:,} total)."
        ),
        table("Sample Size Parameters", params_cols, params_rows),
    ]

    steps = [
        step(1, "Exposure among cases implied by the OR", r"p_1 = \frac{OR\,p_0}{1 + p_0(OR - 1)}",
             subresult=f"p₀ = {p0:.4f}, p₁ = {p1:.4f}"),
        step(2, "Pooled exposure", r"\bar p = \frac{p_1 + k p_0}{1 + k}", subresult=f"p̄ = {p_bar:.4f} (k = {ratio:g})"),
        step(3, "Number of cases",
             r"n = \frac{\left(z_{1-\alpha/2}\sqrt{\bar p(1-\bar p)(1 + 1/k)} + z_{1-\beta}\sqrt{p_1(1-p_1) + p_0(1-p_0)/k}\right)^2}{(p_1 - p_0)^2}",
             subresult=f"n = {numer:.2f}/{denom:.5f} → {n_cases}"),
        step(4, "Total", subresult=f"{n_cases} cases + {n_controls} controls = {n_total}"),
    ]
    return result("epi:ss_cc", "Sample Size — Case-Control Study", blocks, steps=steps)


def sample_size_prevalence(
    prevalence: float,
    margin: float = 0.05,
    alpha: float = 0.05,
    design_effect: float = 1.0,
) -> dict[str, Any]:
    """
    Sample size for a prevalence survey.

    Parameters
    ----------
    prevalence : expected prevalence
    margin : desired margin of precision (±)
    alpha : significance level
    design_effect : design effect for complex surveys (1.0 = SRS)

    Returns
    -------
    Result dict with required sample size.
    """
    prevalence = float(prevalence)
    margin = float(margin)
    alpha = float(alpha)
    design_effect = float(design_effect)

    if prevalence <= 0 or prevalence >= 1 or margin <= 0:
        return result("epi:ss_prev", "Sample Size — Prevalence Survey",
                      [error("Prevalence must be 0–1; margin must be > 0.")])

    z = sps.norm.ppf(1 - alpha / 2)
    n_srs = (z ** 2 * prevalence * (1 - prevalence)) / margin ** 2
    n_deff = math.ceil(n_srs * design_effect)

    params_cols = [
        {"name": "Parameter", "type": "text"},
        {"name": "Value", "type": "text"},
    ]
    params_rows = [
        ["Expected Prevalence", num(prevalence, ".4f")],
        ["Margin of Precision (±)", num(margin, ".4f")],
        ["Alpha (α)", num(alpha, ".4f")],
        ["Design Effect", num(design_effect, ".2f")],
        ["N (simple random sample)", f"{math.ceil(n_srs):,}"],
        ["**N (with design effect)**", f"**{n_deff:,}**"],
    ]

    blocks = [
        info(
            f"To estimate prevalence = {prevalence:.1%} ± {margin:.1%} "
            f"(α = {alpha}, design effect = {design_effect}), you need **{n_deff:,}** participants."
        ),
        table("Sample Size Parameters", params_cols, params_rows),
    ]

    steps = [
        step(1, "Simple random sample", r"n = \frac{z_{1-\alpha/2}^2\,P(1-P)}{d^2}",
             subresult=f"z = {z:.3f}: n = {n_srs:.2f}"),
        step(2, "Design effect", r"n_{\text{design}} = \lceil n \times \text{DEFF} \rceil",
             subresult=f"{n_srs:.2f} × {design_effect:g} → {n_deff}"),
    ]
    return result("epi:ss_prev", "Sample Size — Prevalence Survey", blocks, steps=steps)


# =====================================================================
# 6.  INCIDENCE MEASURES
# =====================================================================

def cumulative_incidence(
    cases: int,
    population_at_risk: int,
    follow_up_time: float | None = None,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Cumulative incidence (risk) — proportion developing outcome over a period.

    Parameters
    ----------
    cases : number of new cases
    population_at_risk : people at risk at start of period
    follow_up_time : optional person-time (for rate comparison)
    alpha : significance level

    Returns
    -------
    Result dict with CI, risk, and interpretation.
    """
    cases = int(cases)
    pop = int(population_at_risk)
    z = sps.norm.ppf(1 - alpha / 2)

    if pop == 0:
        return result("epi:cum_inc", "Cumulative Incidence", [error("Population at risk is zero.")])

    risk = cases / pop
    risk_se = math.sqrt(risk * (1 - risk) / pop) if pop > 0 else 0
    risk_lo = max(0, risk - z * risk_se)
    risk_hi = min(1, risk + z * risk_se)

    # Wilson score CI (better for extreme proportions)
    denom = 1 + z**2 / pop
    center = (cases + z**2 / 2) / denom
    margin_w = z * math.sqrt((cases * (pop - cases) / pop + z**2 / 4) / pop) / denom
    wilson_lo = max(0, center - margin_w)
    wilson_hi = min(1, center + margin_w)

    blocks = [
        info(
            f"**Cumulative Incidence = {risk:.4f}** ({risk*100:.1f}%)\n\n"
            f"Of {pop:,} people at risk, {cases:,} developed the outcome.\n\n"
            f"**95% CI (normal):** [{risk_lo:.4f}, {risk_hi:.4f}]\n"
            f"**95% CI (Wilson):** [{wilson_lo:.4f}, {wilson_hi:.4f}]"
        ),
        table("Cumulative Incidence", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["New cases", str(cases)],
            ["Population at risk", str(pop)],
            ["Cumulative Incidence (Risk)", num(risk, ".6f")],
            ["Risk %", f"{risk*100:.2f}%"],
            ["Standard Error", num(risk_se, ".6f")],
            ["95% CI (Normal)", ci(risk_lo, risk_hi, ".4f")],
            ["95% CI (Wilson)", ci(wilson_lo, wilson_hi, ".4f")],
        ]),
    ]

    rate = None
    if follow_up_time is not None and follow_up_time > 0:
        rate = cases / (pop * follow_up_time)
        blocks.append(info(
            f"**Incidence Rate** = {cases}/{pop}×{follow_up_time} = **{rate:.6f}** per person-time "
            f"({rate*1000:.2f} per 1,000 person-units)"
        ))

    steps = [
        step(1, "Cumulative incidence (risk)", r"CI = \frac{\text{new cases}}{\text{population at risk}}",
             subresult=f"{cases}/{pop} = {risk:.5f}"),
        step(2, "Wald interval", r"SE = \sqrt{\frac{CI(1-CI)}{n}},\quad CI \pm z\,SE",
             subresult=f"SE = {risk_se:.5f}; {risk_lo:.5f} to {risk_hi:.5f}"),
        step(3, "Wilson score interval (better for small counts)",
             r"\frac{x + z^2/2}{n + z^2} \pm \frac{z}{n + z^2}\sqrt{\frac{x(n-x)}{n} + \frac{z^2}{4}}",
             subresult=f"{wilson_lo:.5f} to {wilson_hi:.5f}"),
    ]
    if rate is not None:
        steps.append(step(4, "Average rate over the follow-up (everyone followed for the full time)",
                          r"\text{rate} = \frac{\text{new cases}}{N \times t}",
                          subresult=f"{rate:.6g} per person-time unit"))
    return result("epi:cum_inc", "Cumulative Incidence", blocks, steps=steps)


def incidence_rate(
    cases: int,
    person_time: float,
    multiplier: float = 1000,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Incidence rate (incidence density) — events per person-time.

    Parameters
    ----------
    cases : number of new events
    person_time : total person-time at risk (e.g., person-years)
    multiplier : for rate display (1000 = per 1,000, 100,000 = per 100k)
    alpha : significance level

    Returns
    -------
    Result dict with rate, CI, and interpretation.
    """
    cases = int(cases)
    pt = float(person_time)
    mult = float(multiplier)
    z = sps.norm.ppf(1 - alpha / 2)

    if pt <= 0:
        return result("epi:inc_rate", "Incidence Rate", [error("Person-time must be > 0.")])

    rate = cases / pt
    rate_var = cases / pt**2 if cases > 0 else 1 / pt
    rate_se = math.sqrt(rate_var)
    rate_lo = max(0, rate - z * rate_se)
    rate_hi = rate + z * rate_se

    # Exact Poisson CI
    if cases > 0:
        from scipy.stats import chi2
        lo_pois = chi2.ppf(alpha / 2, 2 * cases) / (2 * pt)
        hi_pois = chi2.ppf(1 - alpha / 2, 2 * (cases + 1)) / (2 * pt)
    else:
        lo_pois, hi_pois = 0, chi2.ppf(1 - alpha / 2, 2) / (2 * pt)

    blocks = [
        info(
            f"**Incidence Rate = {rate:.6f}** per person-time\n\n"
            f"= {rate * mult:.2f} per {mult:,.0f} person-units\n\n"
            f"**95% CI (normal):** [{rate_lo * mult:.2f}, {rate_hi * mult:.2f}] per {mult:,.0f}\n"
            f"**95% CI (Poisson exact):** [{lo_pois * mult:.2f}, {hi_pois * mult:.2f}] per {mult:,.0f}"
        ),
        table("Incidence Rate", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Events", str(cases)],
            ["Person-time", num(pt, ",.2f")],
            ["Incidence Rate", num(rate, ".8f")],
            [f"Rate per {mult:,.0f}", num(rate * mult, ".4f")],
            ["SE (normal)", num(rate_se, ".8f")],
            [f"95% CI per {mult:,.0f} (normal)", ci(rate_lo * mult, rate_hi * mult, ".4f")],
            [f"95% CI per {mult:,.0f} (Poisson)", ci(lo_pois * mult, hi_pois * mult, ".4f")],
            ["Person-time unit", "user-specified"],
        ]),
    ]

    steps = [
        step(1, "Incidence rate", r"IR = \frac{\text{cases}}{\text{person-time}}",
             subresult=f"{cases}/{pt:g} = {rate:.6g} = {rate * mult:.3f} per {mult:,.0f}"),
        step(2, "Normal-approximation interval", r"SE = \frac{\sqrt{\text{cases}}}{PT},\quad IR \pm z\,SE",
             subresult=f"{rate_lo * mult:.3f} to {rate_hi * mult:.3f} per {mult:,.0f}"),
        step(3, "Exact Poisson interval",
             r"\left[\frac{\chi^2_{\alpha/2}(2x)}{2\,PT},\ \frac{\chi^2_{1-\alpha/2}(2x+2)}{2\,PT}\right]",
             subresult=f"{lo_pois * mult:.3f} to {hi_pois * mult:.3f} per {mult:,.0f}"),
    ]
    return result("epi:inc_rate", "Incidence Rate (Incidence Density)", blocks, steps=steps)


def nnh(
    risk_exposed: float,
    risk_unexposed: float,
) -> dict[str, Any]:
    """
    Number Needed to Harm (NNH) — inverse of absolute risk increase.

    Parameters
    ----------
    risk_exposed : risk in the exposed/treatment group
    risk_unexposed : risk in the unexposed/control group

    Returns
    -------
    Result dict with NNH, ARR, and interpretation.
    """
    re = float(risk_exposed)
    ru = float(risk_unexposed)

    arr = re - ru
    nn = number_needed(arr)
    nnn = nn["value"]
    is_harm = nn["harm"]
    label = nn["label"]
    verdict = ("⚠️ **Harmful** — the exposed group has the higher risk." if is_harm
               else "✅ **Protective** — the exposed group has the lower risk, so this is a "
                    "number needed to treat." if is_harm is False
               else "The risks are equal.")

    blocks = [
        info(
            f"**Risk difference = {arr:.4f}** ({arr*100:.2f}%)\n\n"
            f"**{label} = {nnn:.1f}** — {nn['sentence']}\n\n" + verdict
        ),
        table("Number Needed to Treat or Harm", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Risk (exposed)", num(re, ".4f")],
            ["Risk (unexposed)", num(ru, ".4f")],
            ["Risk difference (exposed − unexposed)", num(arr, ".4f")],
            ["Risk difference %", f"{arr*100:.2f}%"],
            [label, f"{nnn:.1f}" if np.isfinite(nnn) else "∞"],
        ]),
    ]

    steps = [
        step(1, "Absolute risk difference", r"ARD = R_{exposed} - R_{unexposed}",
             subresult=f"{re:.4f} − {ru:.4f} = {arr:.4f}"),
        step(2, "Number needed", r"\frac{1}{|ARD|}:\ NNH \text{ if } ARD > 0,\ NNT \text{ if } ARD < 0",
             subresult=f"1/{abs(arr):.4f} = {nnn:.2f} (round up) → {label}"),
    ]
    return result("epi:nnh", "Number Needed to Treat or Harm", blocks, steps=steps)


# =====================================================================
# 7.  STANDARDIZED RATES
# =====================================================================

def smr_sir(
    observed: int,
    expected: float,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Standardized Mortality/Morbidity Ratio (SMR) or SIR.

    Parameters
    ----------
    observed : observed number of events
    expected : expected number of events (from reference population rates)
    alpha : significance level

    Returns
    -------
    Result dict with SMR, CI, and interpretation.
    """
    observed = int(observed)
    expected = float(expected)
    z = sps.norm.ppf(1 - alpha / 2)

    if expected <= 0:
        return result("epi:smr", "SMR / SIR", [error("Expected count must be > 0.")])

    smr = observed / expected

    # Exact Poisson CI for SMR
    from scipy.stats import chi2
    smr_lo = chi2.ppf(alpha / 2, 2 * observed) / (2 * expected) if observed > 0 else 0
    smr_hi = chi2.ppf(1 - alpha / 2, 2 * (observed + 1)) / (2 * expected)

    # Normal approximation CI
    smr_se = smr / math.sqrt(observed) if observed > 0 else float("inf")
    smr_norm_lo = max(0, smr - z * smr_se) if np.isfinite(smr_se) else 0
    smr_norm_hi = smr + z * smr_se if np.isfinite(smr_se) else float("inf")

    # Significance test (H0: SMR = 1)
    p_val = 1 - sps.poisson.cdf(observed - 1, expected) if observed > 0 else 1.0
    p_val_two = 2 * min(p_val, 1 - p_val)

    blocks = [
        info(
            f"**SMR = {smr:.4f}** ({smr*100:.1f}% of expected)\n\n"
            + (f"Observed **{observed}** events vs **{expected:.1f}** expected.\n\n"
               + ("⚠️ **Significantly elevated** — excess risk." if smr > 1 and p_val_two < alpha
                  else "✅ **No significant excess** — observed ≈ expected." if abs(smr - 1) < 0.1
                  else f"**Lower than expected** — observed is {abs(smr-1)*100:.0f}% below expected.")
               + f"\n\nExact 95% CI: [{smr_lo:.3f}, {smr_hi:.3f}]")
        ),
        table("SMR / SIR", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Observed events", str(observed)],
            ["Expected events", num(expected, ".2f")],
            ["SMR (Obs/Exp)", num(smr, ".4f")],
            ["SMR %", f"{smr*100:.1f}%"],
            ["95% CI (exact)", ci(smr_lo, smr_hi, ".4f")],
            ["95% CI (normal)", ci(smr_norm_lo, smr_norm_hi, ".4f")],
            ["Poisson p-value", format_p_value(p_val_two)],
        ]),
    ]

    steps = [
        step(1, "Standardized ratio", r"SMR = \frac{O}{E}", subresult=f"{observed}/{expected:g} = {smr:.4f}"),
        step(2, "Exact Poisson interval",
             r"\left[\frac{\chi^2_{\alpha/2}(2O)}{2E},\ \frac{\chi^2_{1-\alpha/2}(2O+2)}{2E}\right]",
             subresult=f"{smr_lo:.4f} to {smr_hi:.4f}"),
        step(3, "Normal approximation", r"SE(SMR) = \frac{SMR}{\sqrt{O}}",
             subresult=f"SE = {smr_se:.4f}; {smr_norm_lo:.4f} to {smr_norm_hi:.4f}"),
        step(4, "Exact Poisson test of O against E",
             r"p = 2\min\{P(X \ge O),\ P(X \le O)\},\ X \sim \text{Poisson}(E)", subresult=f"p = {p_val_two:.4g}"),
    ]
    return result("epi:smr", "Standardized Mortality/Morbidity Ratio (SMR/SIR)", blocks, steps=steps)


def directly_standardized_rate(
    observed_counts: list[int],
    study_pop: list[float] | None = None,
    standard_pop: list[int] | None = None,
    multiplier: float = 100000,
    alpha: float = 0.05,
    standard_rates: list[float] | None = None,
) -> dict[str, Any]:
    """
    Directly standardized rate: the study population's stratum-specific rates
    applied to a standard population's structure,

        DSR = sum_i w_i r_i,  r_i = O_i / N_i,  w_i = P_i / sum P,

    with the gamma confidence interval of Fay & Feuer (1997), which stays valid
    for small counts.

    Parameters
    ----------
    observed_counts : cases O_i in each stratum of the study population
    study_pop : person-years or people N_i in each stratum of the study population
    standard_pop : standard population P_i per stratum (e.g. WHO or census)
    multiplier : for display (100,000 = per 100k)
    standard_rates : not used for direct standardization (indirect
        standardization takes reference rates); kept so old requests get a
        clear message.
    """
    title = "Directly Standardized Rate"
    if not study_pop:
        return result("epi:dsr", title, [error(
            "Direct standardization needs each stratum's study population (people or person-years), so that "
            "the study's own rates O_i/N_i can be applied to the standard population. Reference rates belong "
            "to indirect standardization (the SMR).")])
    O = [int(x) for x in observed_counts]
    N = [float(x) for x in study_pop]
    P = [float(x) for x in (standard_pop or [])]
    mult = float(multiplier)
    k = len(O)
    if not (len(N) == k and len(P) == k) or k == 0:
        return result("epi:dsr", title, [error("Observed counts, study population and standard population "
                                               "need one value per stratum each.")])
    if any(n <= 0 for n in N) or sum(P) <= 0:
        return result("epi:dsr", title, [error("Study populations must be positive and the standard "
                                               "population must not be zero.")])
    total_std = sum(P)
    w = [P[i] / total_std for i in range(k)]
    r = [O[i] / N[i] for i in range(k)]
    dsr = sum(w[i] * r[i] for i in range(k))
    crude = sum(O) / sum(N)
    # Fay & Feuer gamma interval: y = DSR, v = sum (w_i / N_i)^2 O_i, wm = max w_i / N_i.
    v = sum((w[i] / N[i]) ** 2 * O[i] for i in range(k))
    wm = max(w[i] / N[i] for i in range(k))
    if dsr > 0 and v > 0:
        lo = v / (2 * dsr) * chi2.ppf(alpha / 2, 2 * dsr ** 2 / v)
    else:
        lo = 0.0
    hi = (v + wm ** 2) / (2 * (dsr + wm)) * chi2.ppf(1 - alpha / 2, 2 * (dsr + wm) ** 2 / (v + wm ** 2))
    labels = [f"Stratum {i + 1}" for i in range(k)]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Study rate", x=labels, y=[x * mult for x in r], marker_color=_PRIMARY))
    fig.add_trace(go.Bar(name="Weighted contribution", x=labels, y=[w[i] * r[i] * mult for i in range(k)],
                         marker_color=_ORANGE))
    _dark(fig, height=280, title="Stratum rates and their contributions to the DSR")
    rows = [[i + 1, O[i], num(N[i], ".0f"), num(r[i] * mult, ".3f"), num(P[i], ".0f"), num(w[i], ".4f"),
             num(w[i] * r[i] * mult, ".3f")] for i in range(k)]
    level = f"{100 * (1 - alpha):g}%"
    blocks = [
        info(f"**Directly standardized rate = {dsr * mult:.2f} per {mult:,.0f}** "
             f"({level} CI {lo * mult:.2f} to {hi * mult:.2f}, Fay–Feuer gamma method). "
             f"Crude rate {crude * mult:.2f} per {mult:,.0f}."),
        figure("Stratum contributions", fig),
        table("Stratum Details", [
            {"name": "Stratum", "type": "number", "format": "d"}, {"name": "Observed O", "type": "number", "format": "d"},
            {"name": "Study population N", "type": "text"}, {"name": f"Rate per {mult:,.0f}", "type": "text"},
            {"name": "Standard population P", "type": "text"}, {"name": "Weight w = P/ΣP", "type": "text"},
            {"name": f"w × rate per {mult:,.0f}", "type": "text"}], rows,
            footnote="The DSR is the rate the study population would have with the standard population's age "
                     "(or other) structure; compare DSRs only when they use the same standard."),
    ]
    steps = [
        step(1, "Stratum-specific rates in the study population", r"r_i = \frac{O_i}{N_i}",
             subresult=", ".join(f"r_{i + 1} = {O[i]}/{N[i]:g} = {r[i]:.6g}" for i in range(k))),
        step(2, "Standard-population weights", r"w_i = \frac{P_i}{\sum_j P_j}",
             subresult=", ".join(f"w_{i + 1} = {w[i]:.4f}" for i in range(k))),
        step(3, "Weighted average of the rates", r"\text{DSR} = \sum_i w_i\, r_i",
             subresult=f"{dsr:.6g} = {dsr * mult:.3f} per {mult:,.0f}"),
        step(4, "Variance of the DSR (Poisson counts)", r"v = \sum_i \left(\frac{w_i}{N_i}\right)^2 O_i",
             subresult=f"v = {v:.4g}"),
        step(5, "Gamma confidence limits (Fay & Feuer 1997)",
             r"L = \frac{v}{2\,\text{DSR}}\,\chi^2_{\alpha/2}\!\left(\frac{2\,\text{DSR}^2}{v}\right),\quad "
             r"U = \frac{v + w_M^2}{2(\text{DSR} + w_M)}\,\chi^2_{1-\alpha/2}\!\left(\frac{2(\text{DSR} + w_M)^2}{v + w_M^2}\right)",
             subresult=f"w_M = max w_i/N_i = {wm:.4g}; {level} CI {lo * mult:.3f} to {hi * mult:.3f} per {mult:,.0f}"),
    ]
    return result("epi:dsr", "Directly Standardized Rate", blocks, steps=steps)


def indirectly_standardized_rate(
    observed_counts: list[int],
    reference_rates: list[float],
    study_pop: list[int],
    multiplier: float = 100000,
) -> dict[str, Any]:
    """
    Indirectly Standardized Rate (via SMR).

    Parameters
    ----------
    observed_counts : observed cases in each stratum
    reference_rates : rates in each stratum from reference population
    study_pop : study population counts per stratum
    multiplier : for display

    Returns
    -------
    Result dict with ISR, SMR, and confidence intervals.
    """
    observed_counts = [int(x) for x in observed_counts]
    reference_rates = [float(x) for x in reference_rates]
    study_pop = [int(x) for x in study_pop]
    mult = float(multiplier)

    n_strata = len(observed_counts)
    if not (len(reference_rates) == n_strata and len(study_pop) == n_strata):
        return result("epi:isr", "Indirectly Standardized Rate",
                      [error("All input lists must have the same length.")])

    # Expected events
    expected = [reference_rates[i] * study_pop[i] for i in range(n_strata)]
    total_observed = sum(observed_counts)
    total_expected = sum(expected)
    total_pop = sum(study_pop)

    if total_expected == 0:
        return result("epi:isr", "Indirectly Standardized Rate", [error("Total expected count is zero.")])

    smr = total_observed / total_expected

    # ISR = SMR × crude rate of reference population
    # (convention: ISR = SMR × crude_rate_standard)
    isr = smr  # Relative measure; absolute ISR needs reference crude rate

    # Exact Poisson CI
    from scipy.stats import chi2
    smr_lo = chi2.ppf(0.025, 2 * total_observed) / (2 * total_expected) if total_observed > 0 else 0
    smr_hi = chi2.ppf(0.975, 2 * (total_observed + 1)) / (2 * total_expected)

    blocks = [
        info(
            f"**SMR = {smr:.4f}** ({smr*100:.1f}% of expected)\n\n"
            f"Observed: {total_observed}, Expected: {total_expected:.1f}\n"
            f"Study population: {total_pop:,}\n\n"
            f"**95% CI:** [{smr_lo:.4f}, {smr_hi:.4f}]\n\n"
            + ("⚠️ Excess risk in study population." if smr > 1
               else "✅ Lower risk than reference population.")
        ),
        table("Indirect Standardization", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Total observed", str(total_observed)],
            ["Total expected", num(total_expected, ".2f")],
            ["SMR", num(smr, ".4f")],
            ["SMR %", f"{smr*100:.1f}%"],
            ["95% CI (exact)", ci(smr_lo, smr_hi, ".4f")],
            ["Study population", f"{total_pop:,}"],
        ]),
    ]

    steps = [
        step(1, "Expected cases from the reference rates", r"E = \sum_i \lambda_i^{ref} N_i",
             subresult=f"E = {total_expected:.3f}"),
        step(2, "Standardized ratio", r"SMR = \frac{\sum O_i}{E}", subresult=f"{total_observed}/{total_expected:.3f} = {smr:.4f}"),
        step(3, "Exact Poisson interval",
             r"\left[\frac{\chi^2_{0.025}(2O)}{2E},\ \frac{\chi^2_{0.975}(2O+2)}{2E}\right]",
             subresult=f"{smr_lo:.4f} to {smr_hi:.4f}"),
    ]
    return result("epi:isr", "Indirectly Standardized Rate (SMR-based)", blocks, steps=steps)


# =====================================================================
# 8.  RATE MEASURES
# =====================================================================

def rate_ratio(
    cases_e: int, pt_e: float,
    cases_u: int, pt_u: float,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Rate Ratio (Incidence Rate Ratio) — ratio of two incidence densities.

    Parameters
    ----------
    cases_e, pt_e : events and person-time in exposed
    cases_u, pt_u : events and person-time in unexposed
    alpha : significance level

    Returns
    -------
    Result dict with IRR, CI, and p-value.
    """
    cases_e, cases_u = int(cases_e), int(cases_u)
    pt_e, pt_u = float(pt_e), float(pt_u)
    z = sps.norm.ppf(1 - alpha / 2)

    if pt_e <= 0 or pt_u <= 0:
        return result("epi:irr", "Rate Ratio", [error("Person-time must be > 0 for both groups.")])

    rate_e = cases_e / pt_e
    rate_u = cases_u / pt_u
    irr = rate_e / rate_u if rate_u > 0 else float("inf")

    # Log-scale CI
    if cases_e > 0 and cases_u > 0:
        irr_se = math.sqrt(1 / cases_e + 1 / cases_u)
        irr_lo, irr_hi = _ci_log_scale(irr, irr_se, z)
    else:
        irr_se = float("nan")
        irr_lo, irr_hi = float("nan"), float("nan")

    # Rate difference
    rd = rate_e - rate_u
    rd_se = math.sqrt(rate_e / pt_e + rate_u / pt_u) if pt_e > 0 and pt_u > 0 else float("nan")
    rd_lo = rd - z * rd_se if np.isfinite(rd_se) else float("nan")
    rd_hi = rd + z * rd_se if np.isfinite(rd_se) else float("nan")

    # Z-test for rate ratio
    if cases_e > 0 and cases_u > 0:
        z_stat = math.log(irr) / irr_se if irr_se > 0 else 0
        p_val = 2 * (1 - sps.norm.cdf(abs(z_stat)))
    else:
        z_stat = float("nan")
        p_val = float("nan")

    blocks = [
        info(
            f"**IRR = {irr:.4f}** — rate in exposed is {irr:.2f}× rate in unexposed\n\n"
            f"Rate (exposed): {rate_e:.6f} per person-time\n"
            f"Rate (unexposed): {rate_u:.6f} per person-time\n\n"
            f"**95% CI:** [{irr_lo:.4f}, {irr_hi:.4f}]\n"
            f"**P-value:** {format_p_value(p_val)}"
        ),
        table("Rate Ratio", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Events (exposed)", str(cases_e)],
            ["Person-time (exposed)", num(pt_e, ",.2f")],
            ["Rate (exposed)", num(rate_e, ".8f")],
            ["Events (unexposed)", str(cases_u)],
            ["Person-time (unexposed)", num(pt_u, ",.2f")],
            ["Rate (unexposed)", num(rate_u, ".8f")],
            ["Incidence Rate Ratio (IRR)", num(irr, ".4f")],
            ["95% CI", ci(irr_lo, irr_hi, ".4f")],
            ["Rate Difference", num(rd, ".8f")],
            ["95% CI (RD)", ci(rd_lo, rd_hi, ".8f")],
            ["z-statistic", f"{z_stat:.4f}" if np.isfinite(z_stat) else "—"],
            ["p-value", format_p_value(p_val)],
        ]),
    ]

    steps = [
        step(1, "Rates in each group", r"\lambda_1 = \frac{x_1}{PT_1},\quad \lambda_0 = \frac{x_0}{PT_0}",
             subresult=f"λ₁ = {cases_e}/{pt_e:g} = {rate_e:.6g}; λ₀ = {cases_u}/{pt_u:g} = {rate_u:.6g}"),
        step(2, "Rate ratio, CI on the log scale", r"IRR = \frac{\lambda_1}{\lambda_0},\quad SE(\ln IRR) = \sqrt{\frac1{x_1} + \frac1{x_0}}",
             subresult=f"IRR = {irr:.4f}, SE = {irr_se:.4f}, CI {irr_lo:.4f} to {irr_hi:.4f}"),
        step(3, "Wald test", r"z = \frac{\ln IRR}{SE(\ln IRR)}", subresult=f"z = {z_stat:.3f}, p = {p_val:.4g}"),
        step(4, "Rate difference", r"RD = \lambda_1 - \lambda_0,\quad SE = \sqrt{\frac{\lambda_1}{PT_1} + \frac{\lambda_0}{PT_0}}",
             subresult=f"RD = {rd:.6g}, CI {rd_lo:.6g} to {rd_hi:.6g}"),
    ]
    return result("epi:irr", "Rate Ratio (Incidence Rate Ratio)", blocks, steps=steps)


def rate_difference(
    cases_e: int, pt_e: float,
    cases_u: int, pt_u: float,
    multiplier: float = 1000,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Rate Difference (Attributable Rate) — absolute difference in incidence rates.

    Parameters
    ----------
    cases_e, pt_e : events and person-time in exposed
    cases_u, pt_u : events and person-time in unexposed
    multiplier : for display
    alpha : significance level

    Returns
    -------
    Result dict with RD, CI, and NNH.
    """
    cases_e, cases_u = int(cases_e), int(cases_u)
    pt_e, pt_u = float(pt_e), float(pt_u)
    mult = float(multiplier)
    z = sps.norm.ppf(1 - alpha / 2)

    if pt_e <= 0 or pt_u <= 0:
        return result("epi:rd", "Rate Difference", [error("Person-time must be > 0.")])

    rate_e = cases_e / pt_e
    rate_u = cases_u / pt_u
    rd = rate_e - rate_u
    rd_se = math.sqrt(rate_e / pt_e + rate_u / pt_u)
    rd_lo = rd - z * rd_se
    rd_hi = rd + z * rd_se

    nnh_val = 1 / abs(rd) if abs(rd) > 0 else float("inf")
    # 1/|RD| is person-time per extra (RD > 0) or prevented (RD < 0) event.
    pt_label = ("Person-time per extra event" if rd > 0 else
                "Person-time per event prevented" if rd < 0 else "Person-time per event")

    blocks = [
        info(
            f"**Rate Difference = {rd * mult:.4f}** per {mult:,.0f} person-time\n\n"
            f"95% CI: [{rd_lo * mult:.4f}, {rd_hi * mult:.4f}] per {mult:,.0f}\n\n"
            f"**{pt_label} = {nnh_val:.1f}** person-time units of exposure"
            + (" for one extra event." if rd > 0 else " for one event fewer." if rd < 0 else ".")
        ),
        table("Rate Difference", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Rate (exposed)", num(rate_e, ".8f")],
            ["Rate (unexposed)", num(rate_u, ".8f")],
            ["Rate Difference", num(rd, ".8f")],
            [f"RD per {mult:,.0f}", num(rd * mult, ".4f")],
            [f"95% CI per {mult:,.0f}", ci(rd_lo * mult, rd_hi * mult, ".4f")],
            ["SE", num(rd_se, ".8f")],
            [pt_label, f"{nnh_val:.1f}" if np.isfinite(nnh_val) else "∞"],
        ]),
    ]

    steps = [
        step(1, "Rates in each group", r"\lambda_1 = \frac{x_1}{PT_1},\quad \lambda_0 = \frac{x_0}{PT_0}",
             subresult=f"λ₁ = {rate_e:.6g}; λ₀ = {rate_u:.6g}"),
        step(2, "Rate difference with a Wald CI", r"RD = \lambda_1 - \lambda_0,\quad SE = \sqrt{\frac{x_1}{PT_1^2} + \frac{x_0}{PT_0^2}}",
             subresult=f"RD = {rd * mult:.4f} per {mult:,.0f}, CI {rd_lo * mult:.4f} to {rd_hi * mult:.4f}"),
        step(3, pt_label, r"\frac{1}{|RD|}", subresult=f"{nnh_val:.1f}"),
    ]
    return result("epi:rd", "Rate Difference (Attributable Rate)", blocks, steps=steps)


# =====================================================================
# 9.  PREVALENCE MEASURES
# =====================================================================

def prevalence_measures(
    cases: int,
    population: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Prevalence (point prevalence) with CI.

    Parameters
    ----------
    cases : prevalent cases
    population : total population
    alpha : significance level

    Returns
    -------
    Result dict with prevalence, CI, and prevalence odds ratio context.
    """
    cases = int(cases)
    pop = int(population)
    z = sps.norm.ppf(1 - alpha / 2)

    if pop == 0:
        return result("epi:prev", "Prevalence Measures", [error("Population is zero.")])

    prev = cases / pop
    prev_se = math.sqrt(prev * (1 - prev) / pop)
    prev_lo = max(0, prev - z * prev_se)
    prev_hi = min(1, prev + z * prev_se)

    # Prevalence odds
    prev_odds = cases / (pop - cases) if (pop - cases) > 0 else float("inf")
    prev_odds_se = math.sqrt(1 / cases + 1 / (pop - cases)) if cases > 0 and (pop - cases) > 0 else float("inf")
    prev_odds_lo, prev_odds_hi = _ci_log_scale(prev_odds, prev_odds_se, z) if np.isfinite(prev_odds_se) else (float("nan"), float("nan"))

    # Wilson CI
    denom_w = 1 + z**2 / pop
    center_w = (cases + z**2 / 2) / denom_w
    margin_w = z * math.sqrt((cases * (pop - cases) / pop + z**2 / 4) / pop) / denom_w

    blocks = [
        info(
            f"**Prevalence = {prev:.4f}** ({prev*100:.1f}%)\n\n"
            f"{cases:,} cases in {pop:,} people\n\n"
            f"**95% CI:** [{prev_lo:.4f}, {prev_hi:.4f}] (Wald)\n"
            f"**95% CI:** [{max(0, center_w - margin_w):.4f}, {min(1, center_w + margin_w):.4f}] (Wilson)"
        ),
        table("Prevalence Measures", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Cases", str(cases)],
            ["Population", str(pop)],
            ["Prevalence", num(prev, ".6f")],
            ["Prevalence %", f"{prev*100:.2f}%"],
            ["SE (Wald)", num(prev_se, ".6f")],
            ["95% CI (Wald)", ci(prev_lo, prev_hi, ".4f")],
            ["95% CI (Wilson)", ci(max(0, center_w - margin_w), min(1, center_w + margin_w), ".4f")],
            ["Prevalence Odds", f"{prev_odds:.4f}" if np.isfinite(prev_odds) else "∞"],
            ["Prevalence Odds 95% CI", ci(prev_odds_lo, prev_odds_hi, ".4f") if np.isfinite(prev_odds_lo) else "—"],
        ]),
    ]

    steps = [
        step(1, "Prevalence", r"P = \frac{\text{cases}}{N}", subresult=f"{cases}/{pop} = {prev:.5f}"),
        step(2, "Wald interval", r"SE = \sqrt{\frac{P(1-P)}{N}}", subresult=f"SE = {prev_se:.5f}; {prev_lo:.5f} to {prev_hi:.5f}"),
        step(3, "Wilson score interval", r"\frac{x + z^2/2}{N + z^2} \pm \frac{z}{N + z^2}\sqrt{\frac{x(N-x)}{N} + \frac{z^2}{4}}",
             subresult=f"centre {center_w / pop:.5f}" if pop else ""),
        step(4, "Prevalence odds", r"\text{odds} = \frac{x}{N-x},\quad SE(\ln \text{odds}) = \sqrt{\frac1x + \frac1{N-x}}",
             subresult=f"odds = {prev_odds:.5f}"),
    ]
    return result("epi:prev", "Prevalence Measures", blocks, steps=steps)


def prevalence_odds_ratio(
    cases_exp: int, non_cases_exp: int,
    cases_unexp: int, non_cases_unexp: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Prevalence Odds Ratio for cross-sectional studies.

    Parameters
    ----------
    cases_exp, non_cases_exp : cases and non-cases in exposed
    cases_unexp, non_cases_unexp : cases and non-cases in unexposed
    alpha : significance level

    Returns
    -------
    Result dict with POR, CI, and comparison with OR.
    """
    a, b = int(cases_exp), int(non_cases_exp)
    c, d = int(cases_unexp), int(non_cases_unexp)

    n_exp = a + b
    n_unexp = c + d
    n = n_exp + n_unexp

    if b == 0 or c == 0 or d == 0 or a == 0:
        return result("epi:por", "Prevalence Odds Ratio",
                      [warning("Zero cells — POR may be unstable. Consider exact methods.")])

    por = (a * d) / (b * c)
    por_se = math.sqrt(1/a + 1/b + 1/c + 1/d)
    z = sps.norm.ppf(1 - alpha / 2)
    por_lo, por_hi = _ci_log_scale(por, por_se, z)

    # Prevalence ratio for comparison
    prev_exp = a / n_exp if n_exp > 0 else 0
    prev_unexp = c / n_unexp if n_unexp > 0 else 0
    pr = prev_exp / prev_unexp if prev_unexp > 0 else float("inf")

    chi2, p_val, _, _ = sps.chi2_contingency(np.array([[a, b], [c, d]]))

    blocks = [
        info(
            f"**POR = {por:.4f}** — odds of disease in exposed vs unexposed\n\n"
            f"95% CI: [{por_lo:.4f}, {por_hi:.4f}]\n"
            f"Prevalence ratio (for comparison): {pr:.4f}\n\n"
            + (f"Significant association ({format_p_value(p_val)})." if p_val < 0.05
               else f"No significant association ({format_p_value(p_val)}).")
        ),
        table("Prevalence Odds Ratio", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Cases (exposed)", str(a)],
            ["Non-cases (exposed)", str(b)],
            ["Cases (unexposed)", str(c)],
            ["Non-cases (unexposed)", str(d)],
            ["Prevalence (exposed)", num(prev_exp, ".4f")],
            ["Prevalence (unexposed)", num(prev_unexp, ".4f")],
            ["Prevalence Odds Ratio", num(por, ".4f")],
            ["95% CI", ci(por_lo, por_hi, ".4f")],
            ["Prevalence Ratio", f"{pr:.4f}" if np.isfinite(pr) else "∞"],
            ["χ²", num(chi2, ".4f")],
            ["p-value", format_p_value(p_val)],
            ["N", str(n)],
        ]),
    ]

    steps = [
        step(1, "Prevalence in each group", r"P_1 = \frac{a}{a+b},\quad P_0 = \frac{c}{c+d}",
             subresult=f"P₁ = {prev_exp:.4f}; P₀ = {prev_unexp:.4f}; PR = {pr:.4f}"),
        step(2, "Prevalence odds ratio, CI on the log scale",
             r"POR = \frac{ad}{bc},\quad SE(\ln POR) = \sqrt{\frac1a + \frac1b + \frac1c + \frac1d}",
             subresult=f"POR = {por:.4f}, SE = {por_se:.4f}, CI {por_lo:.4f} to {por_hi:.4f}"),
        step(3, "Chi-square test (with Yates' continuity correction)", r"\chi^2 = \sum \frac{(|O - E| - 0.5)^2}{E}",
             subresult=f"χ² = {chi2:.3f}, p = {p_val:.4g}"),
    ]
    return result("epi:por", "Prevalence Odds Ratio", blocks, steps=steps)


def prevalence_ratio(
    cases_exp: int, n_exp: int,
    cases_unexp: int, n_unexp: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Prevalence Ratio — ratio of prevalences (more intuitive than POR).

    Parameters
    ----------
    cases_exp, n_exp : cases and total in exposed
    cases_unexp, n_unexp : cases and total in unexposed
    alpha : significance level

    Returns
    -------
    Result dict with PR, CI, and comparison with POR.
    """
    a, n1 = int(cases_exp), int(n_exp)
    c, n0 = int(cases_unexp), int(n_unexp)

    if n1 == 0 or n0 == 0:
        return result("epi:pr", "Prevalence Ratio", [error("Denominator is zero.")])

    prev_exp = a / n1
    prev_unexp = c / n0
    pr = prev_exp / prev_unexp if prev_unexp > 0 else float("inf")

    # Log-scale CI using delta method
    if a > 0 and c > 0:
        pr_se = math.sqrt(1/a - 1/n1 + 1/c - 1/n0)
        pr_lo, pr_hi = _ci_log_scale(pr, pr_se, sps.norm.ppf(1 - alpha / 2))
    else:
        pr_se = float("nan")
        pr_lo, pr_hi = float("nan"), float("nan")

    # Wald CI on log scale
    if a > 0 and c > 0 and prev_unexp > 0:
        log_pr = math.log(pr)
        log_pr_se = math.sqrt((n1 - a)/(a * n1) + (n0 - c)/(c * n0))
        z_pr = sps.norm.ppf(1 - alpha / 2)
        pr_log_lo = math.exp(log_pr - z_pr * log_pr_se)
        pr_log_hi = math.exp(log_pr + z_pr * log_pr_se)
    else:
        pr_log_lo, pr_log_hi = float("nan"), float("nan")

    blocks = [
        info(
            f"**Prevalence Ratio = {pr:.4f}**\n\n"
            f"Prevalence (exposed): {prev_exp:.4f} ({a}/{n1})\n"
            f"Prevalence (unexposed): {prev_unexp:.4f} ({c}/{n0})\n\n"
            f"95% CI: [{pr_lo:.4f}, {pr_hi:.4f}] (log-scale)\n"
            f"95% CI: [{pr_log_lo:.4f}, {pr_log_hi:.4f}] (Wald log)\n\n"
            + (f"The exposed group has **{(pr-1)*100:.1f}% higher** prevalence." if pr > 1
               else f"The exposed group has **{(1-pr)*100:.1f}% lower** prevalence." if pr < 1
               else "Prevalence is equal in both groups.")
        ),
        table("Prevalence Ratio", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Cases (exposed)", str(a)],
            ["N (exposed)", str(n1)],
            ["Prevalence (exposed)", num(prev_exp, ".4f")],
            ["Cases (unexposed)", str(c)],
            ["N (unexposed)", str(n0)],
            ["Prevalence (unexposed)", num(prev_unexp, ".4f")],
            ["Prevalence Ratio", num(pr, ".4f")],
            ["95% CI (log-scale)", ci(pr_lo, pr_hi, ".4f")],
            ["95% CI (Wald log)", ci(pr_log_lo, pr_log_hi, ".4f")],
        ]),
    ]

    steps = [
        step(1, "Prevalence in each group", r"P_1 = \frac{a}{n_1},\quad P_0 = \frac{c}{n_0}",
             subresult=f"P₁ = {a}/{n1} = {prev_exp:.4f}; P₀ = {c}/{n0} = {prev_unexp:.4f}"),
        step(2, "Prevalence ratio", r"PR = \frac{P_1}{P_0}", subresult=f"{pr:.4f}"),
        step(3, "CI on the log scale (delta method)",
             r"SE(\ln PR) = \sqrt{\frac1a - \frac1{n_1} + \frac1c - \frac1{n_0}},\quad e^{\ln PR \pm z\,SE}",
             subresult=f"SE = {pr_se:.4f}; CI {pr_lo:.4f} to {pr_hi:.4f}"),
    ]
    return result("epi:pr", "Prevalence Ratio", blocks, steps=steps)


# =====================================================================
# 10. ATTRIBUTABLE FRACTIONS
# =====================================================================

def attributable_fractions(
    a: int, b: int, c: int, d: int,
) -> dict[str, Any]:
    """
    Attributable Fraction in Exposed (AF_e) and Population (AF_p).

    Layout: a=exposed+outcome, b=exposed+no, c=unexposed+outcome, d=unexposed+no

    Returns
    -------
    Result dict with AF_e, AF_p, impact fraction, and interpretation.
    """
    a, b, c, d = int(a), int(b), int(c), int(d)
    n = a + b + c + d
    if n == 0 or (a + b) == 0 or (c + d) == 0:
        return result("epi:af", "Attributable Fractions", [error("Insufficient data.")])

    # Risk in exposed and unexposed
    risk_e = a / (a + b)
    risk_u = c / (c + d)
    risk_t = (a + c) / n

    # RR and OR
    rr = risk_e / risk_u if risk_u > 0 else float("inf")
    or_val = (a * d) / (b * c) if b > 0 and c > 0 else float("inf")

    # AF in exposed: (risk_e - risk_u) / risk_e = 1 - 1/RR
    af_e = (risk_e - risk_u) / risk_e if risk_e > 0 else 0
    af_e_or = 1 - 1 / or_val if or_val > 0 and np.isfinite(or_val) else 0

    # AF in population: (risk_t - risk_u) / risk_t
    pe = (a + b) / n  # prevalence of exposure
    af_p = pe * af_e if risk_t > 0 else 0
    # Alternative: (I_all - I_u) / I_all
    af_p_alt = (risk_t - risk_u) / risk_t if risk_t > 0 else 0

    # Impact fraction: proportion of cases attributable to exposure
    impact = (a + c - (c / (c + d) * n)) / (a + c) if (a + c) > 0 else 0

    blocks = [
        info(
            f"**AF in Exposed = {af_e:.4f}** ({af_e*100:.1f}%)\n\n"
            f"{af_e*100:.1f}% of disease in the exposed group is attributable to the exposure.\n\n"
            f"**AF in Population = {af_p:.4f}** ({af_p*100:.1f}%)\n\n"
            f"If the exposure were eliminated, {af_p*100:.1f}% of disease in the population could be prevented.\n\n"
            f"**Impact Fraction = {impact:.4f}** ({impact*100:.1f}%)\n"
            f"Proportion of all cases attributable to the exposure."
        ),
        table("Attributable Fractions", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
            {"name": "Formula", "type": "text"},
        ], [
            ["Risk (exposed)", num(risk_e, ".4f"), "a / (a+b)"],
            ["Risk (unexposed)", num(risk_u, ".4f"), "c / (c+d)"],
            ["Risk (total)", num(risk_t, ".4f"), "(a+c) / n"],
            ["Relative Risk", f"{rr:.4f}" if np.isfinite(rr) else "∞", "risk_e / risk_u"],
            ["Odds Ratio", f"{or_val:.4f}" if np.isfinite(or_val) else "∞", "(a×d)/(b×c)"],
            ["AF in Exposed (AF_e)", num(af_e, ".4f"), "1 − 1/RR"],
            ["AF_e (from OR)", num(af_e_or, ".4f"), "1 − 1/OR"],
            ["AF in Population (AF_p)", num(af_p, ".4f"), "P(E) × AF_e"],
            ["AF_p (alternative)", num(af_p_alt, ".4f"), "(I_all − I_u) / I_all"],
            ["Impact Fraction", num(impact, ".4f"), "(cases − expected_if_no_exposure) / cases"],
            ["Prevalence of Exposure", num(pe, ".4f"), "(a+b) / n"],
        ]),
    ]

    steps = [
        step(1, "Risks", r"R_1 = \frac{a}{a+b},\ R_0 = \frac{c}{c+d},\ R_T = \frac{a+c}{n}",
             subresult=f"R₁ = {risk_e:.4f}; R₀ = {risk_u:.4f}; R_T = {risk_t:.4f}; RR = {rr:.4f}"),
        step(2, "Attributable fraction among the exposed", r"AF_e = \frac{R_1 - R_0}{R_1} = \frac{RR - 1}{RR}",
             subresult=f"{af_e:.4f} (from the OR: 1 − 1/OR = {af_e_or:.4f})"),
        step(3, "Population attributable fraction", r"PAF = \frac{R_T - R_0}{R_T}",
             subresult=f"{af_p_alt:.4f} (p_e × AF_e = {pe:.4f} × {af_e:.4f} = {af_p:.4f})"),
    ]
    return result("epi:af", "Attributable Fractions", blocks, steps=steps)


# =====================================================================
# 11. IMPACT FRACTION & SENSITIVITY ANALYSIS
# =====================================================================

def impact_fraction(
    cases_observed: int,
    risk_exposed: float,
    risk_unexposed: float,
    prevalence_exposure: float,
) -> dict[str, Any]:
    """
    Impact Fraction — proportion of cases that could be prevented
    if the exposure were eliminated.

    Parameters
    ----------
    cases_observed : total observed cases
    risk_exposed : risk in exposed
    risk_unexposed : risk in unexposed
    prevalence_exposure : proportion exposed in population

    Returns
    -------
    Result dict with impact fraction and preventable cases.
    """
    cases = int(cases_observed)
    re = float(risk_exposed)
    ru = float(risk_unexposed)
    pe = float(prevalence_exposure)

    # Expected cases if no one were exposed
    risk_pop = pe * re + (1 - pe) * ru
    expected_cases = cases * (ru / risk_pop) if risk_pop > 0 else 0
    preventable = cases - expected_cases
    impact = preventable / cases if cases > 0 else 0

    blocks = [
        info(
            f"**Impact Fraction = {impact:.4f}** ({impact*100:.1f}%)\n\n"
            f"If the exposure were completely eliminated from the population:\n"
            f"- **{preventable:.0f}** of **{cases}** cases could be prevented\n"
            f"- Expected cases: {expected_cases:.0f}\n"
            f"- Population risk: {risk_pop:.4f} (vs current)"
        ),
        table("Impact Fraction", [
            {"name": "Measure", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Observed cases", str(cases)],
            ["Risk (exposed)", num(re, ".4f")],
            ["Risk (unexposed)", num(ru, ".4f")],
            ["Prevalence of exposure", num(pe, ".4f")],
            ["Population risk (current)", num(risk_pop, ".4f")],
            ["Expected cases (no exposure)", num(expected_cases, ".1f")],
            ["Preventable cases", num(preventable, ".1f")],
            ["Impact Fraction", num(impact, ".4f")],
            ["Impact %", f"{impact*100:.1f}%"],
        ]),
    ]

    steps = [
        step(1, "Risk in the population", r"R_{pop} = p_e R_1 + (1-p_e) R_0", subresult=f"{risk_pop:.5f}"),
        step(2, "Cases expected if nobody were exposed", r"E = \text{cases}\times\frac{R_0}{R_{pop}}",
             subresult=f"{expected_cases:.2f}"),
        step(3, "Preventable cases and the impact fraction", r"IF = \frac{\text{cases} - E}{\text{cases}}",
             subresult=f"{preventable:.2f} preventable; IF = {impact:.4f}"),
    ]
    return result("epi:impact", "Impact Fraction", blocks, steps=steps)


def multi_way_sensitivity(
    base_or: float,
    params: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Multi-way sensitivity analysis — vary multiple parameters simultaneously
    and show how the corrected estimate changes.

    Parameters
    ----------
    base_or : the observed/baseline odds ratio
    params : list of dicts with keys:
        - name : parameter name
        - values : list of values to test
        - bias_factor_func : lambda taking param value → bias factor

    Returns
    -------
    Result dict with sensitivity table and interpretation.
    """
    base_or = float(base_or)

    if not params:
        return result("epi:sens", "Multi-way Sensitivity Analysis",
                      [error("No parameters provided.")])

    # Generate all combinations
    from itertools import product
    param_values = [p["values"] for p in params]
    param_names = [p["name"] for p in params]

    rows = []
    for combo in product(*param_values):
        bf = 1.0
        for i, val in enumerate(combo):
            func = params[i].get("bias_factor_func")
            if func:
                bf *= func(val)
        corrected = base_or / bf if bf > 0 else float("inf")
        rows.append([f"{v:.3g}" for v in combo] + [num(bf, ".4f"), num(corrected, ".4f")])

    # Sort by corrected OR
    rows.sort(key=lambda r: float(r[-1]) if r[-1] != "∞" else 9999)

    cols = [{"name": p["name"], "type": "text"} for p in params] + [
        {"name": "Bias Factor", "type": "text"},
        {"name": "Corrected OR", "type": "text"},
    ]

    # Range of corrected ORs
    corrected_vals = [float(r[-1]) for r in rows if r[-1] != "∞"]
    if corrected_vals:
        min_or = min(corrected_vals)
        max_or = max(corrected_vals)
        range_str = f"Corrected OR ranges from **{min_or:.3f}** to **{max_or:.3f}**"
    else:
        range_str = "Unable to compute range"

    blocks = [
        info(
            f"**Base OR = {base_or:.4f}**\n\n"
            f"Varying {len(params)} parameters simultaneously:\n\n"
            f"{range_str}\n\n"
            f"Rows sorted by corrected OR (ascending)."
        ),
        table("Multi-way Sensitivity Analysis", cols, rows),
    ]

    return result("epi:sens", "Multi-way Sensitivity Analysis", blocks)


# =====================================================================
# 12. RECLASSIFICATION METRICS
# =====================================================================

def reclassification_metrics(
    events: list[dict[str, float]],
    non_events: list[dict[str, float]],
    cutoffs_old: list[float],
    cutoffs_new: list[float],
) -> dict[str, Any]:
    """
    Net Reclassification Improvement (NRI) and Integrated Discrimination
    Improvement (IDI) for comparing two risk models.

    Parameters
    ----------
    events : list of predicted probabilities for cases (event=1) from both models
        Each dict has keys "old" and "new"
    non_events : list of predicted probabilities for non-cases (event=0)
    cutoffs_old : risk category cutoffs for old model
    cutoffs_new : risk category cutoffs for new model

    Returns
    -------
    Result dict with NRI, IDI, and reclassification table.
    """
    if not events or not non_events:
        return result("epi:reclass", "Reclassification Metrics",
                      [error("Need at least one event and one non-event.")])

    events_old = [e["old"] for e in events]
    events_new = [e["new"] for e in events]
    non_old = [e["old"] for e in non_events]
    non_new = [e["new"] for e in non_events]

    n_events = len(events)
    n_nonevents = len(non_events)

    # Category-based NRI
    def _categorize(prob, cutoffs):
        for i, c in enumerate(cutoffs):
            if prob < c:
                return i
        return len(cutoffs)

    # Events: proportion reclassified up vs down
    events_up = sum(1 for o, n in zip(events_old, events_new) if _categorize(n, cutoffs_new) > _categorize(o, cutoffs_old))
    events_down = sum(1 for o, n in zip(events_old, events_new) if _categorize(n, cutoffs_new) < _categorize(o, cutoffs_old))
    nonevents_up = sum(1 for o, n in zip(non_old, non_new) if _categorize(n, cutoffs_new) > _categorize(o, cutoffs_old))
    nonevents_down = sum(1 for o, n in zip(non_old, non_new) if _categorize(n, cutoffs_new) < _categorize(o, cutoffs_old))

    nri_events = (events_up - events_down) / n_events if n_events > 0 else 0
    nri_nonevents = (nonevents_down - nonevents_up) / n_nonevents if n_nonevents > 0 else 0
    nri = nri_events + nri_nonevents

    # IDI
    mean_events_old = sum(events_old) / n_events
    mean_events_new = sum(events_new) / n_events
    mean_non_old = sum(non_old) / n_nonevents
    mean_non_new = sum(non_new) / n_nonevents

    isp_old = mean_events_old - mean_non_old
    isp_new = mean_events_new - mean_non_new
    idi = isp_new - isp_old

    # Reclassification table
    reclass_cols = [
        {"name": "", "type": "text"},
        {"name": "Events ↑", "type": "number", "format": "d"},
        {"name": "Events →", "type": "number", "format": "d"},
        {"name": "Events ↓", "type": "number", "format": "d"},
    ]
    reclass_rows = [
        ["Non-events ↑", str(nonevents_up), "—", "—"],
        ["Non-events →", "—", "—", "—"],
        ["Non-events ↓", str(nonevents_down), "—", "—"],
    ]

    blocks = [
        info(
            f"**NRI = {nri:.4f}** (Net Reclassification Improvement)\n\n"
            f"- Events reclassified up: {events_up}/{n_events} ({events_up/n_events*100:.1f}%)\n"
            f"- Events reclassified down: {events_down}/{n_events} ({events_down/n_events*100:.1f}%)\n"
            f"- Non-events reclassified up: {nonevents_up}/{n_nonevents} ({nonevents_up/n_nonevents*100:.1f}%)\n"
            f"- Non-events reclassified down: {nonevents_down}/{n_nonevents} ({nonevents_down/n_nonevents*100:.1f}%)\n\n"
            f"**IDI = {idi:.4f}** (Integrated Discrimination Improvement)\n"
            f"- ISP (new) = {isp_new:.4f}, ISP (old) = {isp_old:.4f}\n\n"
            + ("✅ Positive NRI — new model classifies better." if nri > 0
               else "⚠️ Negative NRI — old model classifies better.")
        ),
        table("Reclassification Metrics", [
            {"name": "Metric", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["NRI (events)", num(nri_events, ".4f")],
            ["NRI (non-events)", num(nri_nonevents, ".4f")],
            ["**NRI (total)**", f"**{nri:.4f}**"],
            ["IDI", num(idi, ".4f")],
            ["ISP (new model)", num(isp_new, ".4f")],
            ["ISP (old model)", num(isp_old, ".4f")],
            ["Events up", str(events_up)],
            ["Events down", str(events_down)],
            ["Non-events up", str(nonevents_up)],
            ["Non-events down", str(nonevents_down)],
        ]),
    ]

    return result("epi:reclass", "Reclassification Metrics (NRI / IDI)", blocks)


# =====================================================================
# 13. COMPETING RISKS
# =====================================================================

def cumulative_incidence_competing(
    events: list[dict[str, Any]],
    times: list[float],
) -> dict[str, Any]:
    """
    Cumulative Incidence Function (CIF) for competing risks.

    Parameters
    ----------
    events : list of dicts, each with:
        - cause : cause label
        - events_at_time : list of event counts at each time
        - censored_at_time : list of censored counts at each time
    times : time points

    Returns
    -------
    Result dict with CIF estimates and Gray's test for comparing causes.
    """
    if not events or not times:
        return result("epi:cif", "Cumulative Incidence (Competing Risks)",
                      [error("Need events and time points.")])

    n_times = len(times)
    n_causes = len(events)

    # Simple Aalen-Johansen estimator (step function)
    # At each time: CIF_k(t) = sum over s<=t of [d_k(s) / (n(s) - d(s))] * prod over r<s of [1 - d(r)/(n(r))]
    # where d_k(s) = events of cause k at time s, d(s) = all events, n(s) at risk

    cif_data = {}
    for ev in events:
        cause = ev["cause"]
        cif_vals = []
        surv = 1.0  # overall survival (1 - all-cause CIF)
        for j in range(n_times):
            d_k = ev["events_at_time"][j]
            n_at_risk = ev.get("at_risk", [100] * n_times)[j]
            d_total = sum(e["events_at_time"][j] for e in events)

            if n_at_risk > 0:
                cif_increment = (d_k / n_at_risk) * surv
                surv *= (1 - d_total / n_at_risk)
            else:
                cif_increment = 0

            prev = cif_vals[-1] if cif_vals else 0
            cif_vals.append(prev + cif_increment)
        cif_data[cause] = cif_vals

    # Figure
    fig = go.Figure()
    colors = [_PRIMARY, _CONTRAST, _GREEN, _ORANGE, "#9467bd", "#8c564b"]
    for i, ev in enumerate(events):
        cause = ev["cause"]
        fig.add_trace(go.Scatter(
            x=times, y=cif_data[cause],
            mode="lines+markers", name=cause,
            line=dict(color=colors[i % len(colors)], width=2),
        ))
    fig.update_layout(
        template="plotly_dark", height=350,
        xaxis_title="Time", yaxis_title="Cumulative Incidence",
        title="Cumulative Incidence Functions (Competing Risks)",
        margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)

    # Table
    time_cols = [{"name": "Time", "type": "text"}] + [
        {"name": ev["cause"], "type": "text"} for ev in events
    ]
    time_rows = []
    for j, t in enumerate(times):
        row = [num(t, ".2g")] + [f"{cif_data[ev['cause']][j]:.4f}" for ev in events]
        time_rows.append(row)

    blocks = [
        info(
            f"**Competing Risks Analysis** — {n_causes} causes, {n_times} time points\n\n"
            f"CIF estimates account for the competing event (Fine-Gray / Aalen-Johansen)."
        ),
        figure("Cumulative Incidence Functions", fig),
        table("CIF Estimates", time_cols, time_rows),
    ]

    return result("epi:cif", "Cumulative Incidence (Competing Risks)", blocks)


def grays_test(
    cif_group1: list[float],
    cif_group2: list[float],
    weights: list[float] | None = None,
) -> dict[str, Any]:
    """
    Gray's test — test for difference in CIFs between two groups.

    Parameters
    ----------
    cif_group1, cif_group2 : CIF estimates at each time point for each group
    weights : optional weights (default: 1 - overall CIF)

    Returns
    -------
    Result dict with test statistic and p-value.
    """
    cif1 = [float(x) for x in cif_group1]
    cif2 = [float(x) for x in cif_group2]
    n = len(cif1)

    if n == 0:
        return result("epi:grays", "Gray's Test", [error("No data provided.")])

    if weights is None:
        overall_cif = [(a + b) / 2 for a, b in zip(cif1, cif2)]
        weights = [1 - c for c in overall_cif]

    # Simplified Gray's test statistic (weighted log-rank type)
    # K-sample test statistic under H0: CIF1 = CIF2
    d1 = [cif1[i] - (cif1[i-1] if i > 0 else 0) for i in range(n)]
    d2 = [cif2[i] - (cif2[i-1] if i > 0 else 0) for i in range(n)]

    # Weighted sum of differences
    stat = sum(w * (a - b) for w, a, b in zip(weights, d1, d2))
    var_stat = sum(w**2 * (a + b) for w, a, b in zip(weights, d1, d2)) if any(a + b > 0 for a, b in zip(d1, d2)) else 1

    chi2_stat = stat**2 / var_stat if var_stat > 0 else 0
    p_val = 1 - sps.chi2.cdf(chi2_stat, 1)

    # Figure
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(range(n)), y=cif1, mode="lines+markers", name="Group 1", line=dict(color=_PRIMARY, width=2)))
    fig.add_trace(go.Scatter(x=list(range(n)), y=cif2, mode="lines+markers", name="Group 2", line=dict(color=_CONTRAST, width=2)))
    _dark(fig, height=300, title="CIF Comparison (Gray's Test)")

    blocks = [
        info(
            f"**Gray's Test Statistic = {chi2_stat:.4f}**\n\n"
            f"p-value = {format_p_value(p_val)}\n\n"
            + ("✅ Significant difference in CIFs between groups." if p_val < 0.05
               else "No significant difference in CIFs.")
        ),
        figure("CIF Comparison", fig),
        table("Gray's Test Results", [
            {"name": "Metric", "type": "text"},
            {"name": "Value", "type": "text"},
        ], [
            ["Test Statistic", num(chi2_stat, ".4f")],
            ["df", "1"],
            ["p-value", format_p_value(p_val)],
            ["Group 1 final CIF", f"{cif1[-1]:.4f}" if cif1 else "—"],
            ["Group 2 final CIF", f"{cif2[-1]:.4f}" if cif2 else "—"],
        ]),
    ]

    return result("epi:grays", "Gray's Test — CIF Comparison", blocks)


# =====================================================================
# 14. POISSON RATE REGRESSION
# =====================================================================

def poisson_rate_regression(
    events: list[int],
    person_time: list[float],
    covariates: list[dict[str, list[float]]],
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Poisson rate regression — model rates with covariates.

    Parameters
    ----------
    events : event counts per observation
    person_time : person-time per observation
    covariates : dict of {covariate_name: [values per observation]}
    alpha : significance level

    Returns
    -------
    Result dict with IRRs, CIs, and model fit.
    """
    events = [int(x) for x in events]
    pt = [float(x) for x in person_time]
    z = sps.norm.ppf(1 - alpha / 2)

    n = len(events)
    if n < 3:
        return result("epi:poisson", "Poisson Rate Regression",
                      [error("Need at least 3 observations.")])

    # Build design matrix with intercept
    cov_names = list(covariates.keys())
    n_covs = len(cov_names)

    # Simple univariate IRRs (one covariate at a time)
    results_rows = []
    for name in cov_names:
        x = covariates[name]
        if len(x) != n:
            continue

        # Wald test for log(rate) = b0 + b1*x
        # Using simple moment estimator
        log_events = [math.log(max(e, 0.5)) for e in events]
        log_pt = [math.log(p) for p in pt]

        # Simple regression of log(events/pt) on x
        x_arr = np.array(x, dtype=float)
        y_arr = np.array([loge - lpt for loge, lpt in zip(log_events, log_pt)])

        x_mean = x_arr.mean()
        y_mean = y_arr.mean()
        ss_xx = np.sum((x_arr - x_mean) ** 2)
        ss_xy = np.sum((x_arr - x_mean) * (y_arr - y_mean))

        if ss_xx > 0:
            b1 = ss_xy / ss_xx
            b0 = y_mean - b1 * x_mean
            # Approximate SE
            residuals = y_arr - (b0 + b1 * x_arr)
            mse = np.sum(residuals**2) / (n - 2) if n > 2 else 1
            se_b1 = math.sqrt(mse / ss_xx) if ss_xx > 0 else float("inf")
            irr = math.exp(b1)
            irr_lo = math.exp(b1 - z * se_b1)
            irr_hi = math.exp(b1 + z * se_b1)
            z_stat = b1 / se_b1 if se_b1 > 0 else 0
            p_val = 2 * (1 - sps.norm.cdf(abs(z_stat)))
        else:
            b1, se_b1, irr, irr_lo, irr_hi = 0, float("inf"), 1, 1, 1
            z_stat, p_val = 0, 1.0

        results_rows.append([
            name, num(irr, ".4f"), ci(irr_lo, irr_hi, ".4f"),
            num(b1, ".4f"), num(se_b1, ".4f"), num(z_stat, ".3f"),
            format_p_value(p_val),
        ])

    # Model fit (deviance)
    total_events = sum(events)
    total_pt = sum(pt)
    overall_rate = total_events / total_pt if total_pt > 0 else 0
    expected = [overall_rate * p for p in pt]
    deviance = 2 * sum(e * math.log(e / ex) for e, ex in zip(events, expected) if e > 0 and ex > 0)
    deviance = deviance - 2 * (total_events - total_events * math.log(total_events / total_pt if total_pt > 0 else 1))

    blocks = [
        info(
            f"**Poisson Rate Regression** — {n} observations, {n_covs} covariates\n\n"
            f"Total events: {total_events}, Total person-time: {total_pt:,.2f}\n"
            f"Overall rate: {overall_rate:.6f}\n"
            f"Model deviance: {deviance:.4f}"
        ),
        table("Poisson Rate Regression", [
            {"name": "Covariate", "type": "text"},
            {"name": "IRR", "type": "text"},
            {"name": "95% CI", "type": "text"},
            {"name": "β", "type": "text"},
            {"name": "SE(β)", "type": "text"},
            {"name": "z", "type": "text"},
            {"name": "p", "type": "text"},
        ], results_rows),
    ]

    return result("epi:poisson", "Poisson Rate Regression", blocks)


# =====================================================================
# 15. KAPLAN-MEIER WITH COMPETING RISKS (CIF-based)
# =====================================================================

def kaplan_meier_competing(
    times: list[float],
    events: list[int],
    censoring: list[int],
    group_label: str = "All",
) -> dict[str, Any]:
    """
    Kaplan-Meier estimator (for the event of interest, accounting for
    competing risks as censoring).

    Parameters
    ----------
    times : event/censor times
    events : 1 if event occurred, 0 if censored
    censoring : 1 if censored by competing risk, 0 otherwise
    group_label : label for the group

    Returns
    -------
    Result dict with KM curve, median survival, and summary table.
    """
    times = [float(t) for t in times]
    events = [int(e) for e in events]
    censoring = [int(c) for c in censoring]
    n = len(times)

    if n == 0:
        return result("epi:km_comp", "Kaplan-Meier (Competing Risks)",
                      [error("No data provided.")])

    # Combine events and censoring
    # Event = 1 if event, 0 if censored (by either censoring or competing)
    status = [1 if events[i] == 1 else 0 for i in range(n)]
    # Censor indicators
    censored = [1 if censoring[i] == 1 or events[i] == 0 else 0 for i in range(n)]

    # Sort by time
    data = sorted(zip(times, status, censored), key=lambda x: x[0])
    times_s = [d[0] for d in data]
    status_s = [d[1] for d in data]
    censored_s = [d[2] for d in data]

    # KM estimator
    km_times = [0.0]
    km_surv = [1.0]
    n_at_risk = n
    km_at_risk = [n]

    for i in range(n):
        t = times_s[i]
        if status_s[i] == 1:
            # Event observed
            surv = km_surv[-1] * (1 - 1 / n_at_risk)
            km_times.append(t)
            km_surv.append(surv)
            km_at_risk.append(n_at_risk - 1)
        n_at_risk -= 1

    # Median survival
    median_surv = None
    for i, s in enumerate(km_surv):
        if s <= 0.5:
            median_surv = km_times[i]
            break

    # Figure
    fig = go.Figure()
    # Step function
    x_step = []
    y_step = []
    for i in range(len(km_times)):
        x_step.append(km_times[i])
        y_step.append(km_surv[i])
        if i < len(km_times) - 1:
            x_step.append(km_times[i + 1])
            y_step.append(km_surv[i])

    fig.add_trace(go.Scatter(
        x=x_step, y=y_step, mode="lines", name=group_label,
        line=dict(color=_PRIMARY, width=2),
    ))
    if median_surv is not None:
        fig.add_hline(y=0.5, line_dash="dash", line_color="gray", opacity=0.5)
        fig.add_vline(x=median_surv, line_dash="dot", line_color=_CONTRAST, opacity=0.5,
                      annotation_text=f"Median = {median_surv:.2g}")
    _dark(fig, height=350, title=f"Kaplan-Meier Survival — {group_label}")

    # Table
    km_cols = [
        {"name": "Time", "type": "text"},
        {"name": "At Risk", "type": "number", "format": "d"},
        {"name": "Events", "type": "number", "format": "d"},
        {"name": "Survival", "type": "text"},
    ]
    km_rows = []
    for i in range(1, len(km_times)):
        t_diff = km_times[i] - km_times[i-1] if i > 0 else 0
        n_event = sum(1 for j in range(n) if times_s[j] == km_times[i] and status_s[j] == 1)
        km_rows.append([
            num(km_times[i], ".3g"), str(km_at_risk[i]), str(n_event), num(km_surv[i], ".4f"),
        ])

    blocks = [
        info(
            f"**Kaplan-Meier Estimate** — {group_label}\n\n"
            f"Events: {sum(status_s)}/{n}\n"
            f"Median survival: {f'{median_surv:.2g}' if median_surv else 'Not reached'}"
        ),
        figure(f"Kaplan-Meier — {group_label}", fig),
        table("KM Estimates", km_cols, km_rows),
    ]

    return result("epi:km_comp", f"Kaplan-Meier Survival — {group_label}", blocks)

"""ROC criterion analysis (MedCalc parity): every cut-off, and the best one.

* Criterion table: for each cut-off, sensitivity and specificity with exact
  (Clopper-Pearson) CIs, positive and negative likelihood ratios, and the
  predictive values at a stated prevalence (Bayes' theorem), or at the sample's.
* Optimal cut-off by the Youden index J = Se + Sp - 1, or by cost: the cut-off
  that maximises Se - m (1 - Sp), m = (1 - P)/P * C(FP)/C(FN) (Zweig & Campbell
  1993), with a bootstrap CI (stratified by outcome, fixed seed).
* Interval likelihood ratios for result bands: P(band | diseased) /
  P(band | not diseased).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

from results import ci, error_result, figure, info, result, step, table

_SEED = 20261124


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    lo = 0.0 if k == 0 else stats.beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(1 - alpha / 2, k + 1, n - k)
    return float(lo), float(hi)


def criteria(score: np.ndarray, truth: np.ndarray, higher_positive: bool = True) -> pd.DataFrame:
    """Se and Sp of the rule 'positive if score >= c' (or <= c) at every observed value c."""
    s = score if higher_positive else -score
    cuts = np.unique(s)
    pos, neg = s[truth], s[~truth]
    rows = []
    for c in cuts:
        tp = int((pos >= c).sum())
        tn = int((neg < c).sum())
        rows.append((c if higher_positive else -c, tp, len(pos), tn, len(neg)))
    return pd.DataFrame(rows, columns=["cut", "tp", "npos", "tn", "nneg"])


def _optimal(tab: pd.DataFrame, method: str, m: float) -> int:
    se = tab.tp / tab.npos
    sp = tab.tn / tab.nneg
    crit = se + sp - 1 if method == "youden" else se - m * (1 - sp)
    return int(np.argmax(crit.to_numpy()))


def roc_criteria(df, dataset_id, dv=None, score=None, positive=None, direction="higher", prevalence=None,
                 method="youden", cost_ratio=1.0, intervals="", n_boot=1000, alpha=0.05, **_) -> dict:
    if not dv or not score:
        return error_result("roc_criteria", "Choose the true condition and the test result.")
    d = df[[dv, score]].dropna()
    y_raw = d[dv]
    levels = sorted(y_raw.astype(str).unique())
    if len(levels) != 2:
        return error_result("roc_criteria", f"'{dv}' must have two values (diseased / not); it has {len(levels)}.")
    pos_value = str(positive) if positive not in (None, "") else levels[-1]
    if pos_value not in levels:
        return error_result("roc_criteria", f"'{pos_value}' is not a value of '{dv}' ({', '.join(levels)}).")
    truth = (y_raw.astype(str) == pos_value).to_numpy()
    x = pd.to_numeric(d[score], errors="coerce").to_numpy(dtype=float)
    keep = np.isfinite(x)
    x, truth = x[keep], truth[keep]
    higher = direction != "lower"
    tab = criteria(x, truth, higher)
    npos, nneg = int(truth.sum()), int((~truth).sum())
    if npos < 2 or nneg < 2:
        return error_result("roc_criteria", "Both groups need at least two cases.")
    p = float(prevalence) if prevalence not in (None, "") else npos / (npos + nneg)
    if not 0 < p < 1:
        return error_result("roc_criteria", "The prevalence must be between 0 and 1.")
    m = (1 - p) / p * float(cost_ratio)
    best = _optimal(tab, method, m)

    rows = []
    for i, r in tab.iterrows():
        se, sp = r.tp / r.npos, r.tn / r.nneg
        lr_pos = se / (1 - sp) if sp < 1 else float("inf")
        lr_neg = (1 - se) / sp if sp > 0 else float("inf")
        ppv = se * p / (se * p + (1 - sp) * (1 - p)) if (se * p + (1 - sp) * (1 - p)) > 0 else float("nan")
        npv = sp * (1 - p) / (sp * (1 - p) + (1 - se) * p) if (sp * (1 - p) + (1 - se) * p) > 0 else float("nan")
        rows.append([("≥ " if higher else "≤ ") + f"{r.cut:.6g}" + (" ★" if i == best else ""),
                     100 * se, ci(*(100 * v for v in clopper_pearson(int(r.tp), int(r.npos), alpha)), ".1f"),
                     100 * sp, ci(*(100 * v for v in clopper_pearson(int(r.tn), int(r.nneg), alpha)), ".1f"),
                     lr_pos, lr_neg, 100 * ppv, 100 * npv])
    level = f"{100 * (1 - alpha):g}%"
    blocks = [table(
        "Criterion Values and Coordinates of the ROC Curve",
        [{"name": "Criterion", "type": "str"}, {"name": "Sensitivity %", "type": "float", "format": ".1f"},
         {"name": f"{level} CI", "type": "str"}, {"name": "Specificity %", "type": "float", "format": ".1f"},
         {"name": f"{level} CI ", "type": "str"}, {"name": "+LR", "type": "float", "format": ".2f"},
         {"name": "−LR", "type": "float", "format": ".2f"}, {"name": "PPV %", "type": "float", "format": ".1f"},
         {"name": "NPV %", "type": "float", "format": ".1f"}],
        rows, footnote=(f"Positive = {pos_value}; a result {'at or above' if higher else 'at or below'} the criterion "
                        f"is called positive. Exact (Clopper–Pearson) CIs. Predictive values at prevalence "
                        f"{100 * p:.1f}%{' (the sample’s)' if prevalence in (None, '') else ''}. "
                        "★ marks the optimal criterion."))]

    rng = np.random.default_rng(_SEED)
    pos_idx, neg_idx = np.flatnonzero(truth), np.flatnonzero(~truth)
    boot = []
    for _ in range(int(n_boot)):
        idx = np.r_[rng.choice(pos_idx, len(pos_idx)), rng.choice(neg_idx, len(neg_idx))]
        tb = criteria(x[idx], truth[idx], higher)
        boot.append(tb.cut.iloc[_optimal(tb, method, m)])
    lo, hi = np.percentile(boot, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    b = tab.iloc[best]
    what = ("Youden index J = Se + Sp − 1" if method == "youden" else
            f"cost: maximise Se − m(1 − Sp), m = {m:.3g} (prevalence {p:.3g}, cost ratio FP/FN {float(cost_ratio):g})")
    blocks.append(table(
        "Optimal Criterion",
        [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "float", "format": ".4g"},
         {"name": f"{level} CI", "type": "str"}],
        [["Criterion", float(b.cut), ci(float(lo), float(hi), ".4g")],
         ["Sensitivity %", 100 * b.tp / b.npos, ""], ["Specificity %", 100 * b.tn / b.nneg, ""],
         ["Youden J", b.tp / b.npos + b.tn / b.nneg - 1, ""]],
        footnote=f"By {what}. Bootstrap CI of the criterion: {int(n_boot)} resamples within each group."))

    bands = [s_ for s_ in str(intervals or "").replace("\n", ";").split(";") if s_.strip()]
    if bands:
        lr_rows = []
        for band in bands:
            try:
                a_, b_ = (float(v) for v in band.split(","))
            except ValueError:
                return error_result("roc_criteria", f"Give each interval as low, high: '{band.strip()}'")
            inb = (x >= a_) & (x < b_)
            fp, fn = inb[truth].sum() / npos, inb[~truth].sum() / nneg
            lr_rows.append([f"[{a_:g}, {b_:g})", int(inb[truth].sum()), int(inb[~truth].sum()),
                            fp / fn if fn > 0 else float("inf")])
        blocks.append(table("Interval Likelihood Ratios",
                            [{"name": "Interval", "type": "str"}, {"name": "Diseased", "type": "int"},
                             {"name": "Not diseased", "type": "int"}, {"name": "LR", "type": "float", "format": ".3g"}],
                            lr_rows, footnote="LR = P(result in the interval | diseased) / P(result in the interval | not)."))

    pts = sorted(set(zip((1 - tab.tn / tab.nneg).round(12), (tab.tp / tab.npos).round(12))) | {(0.0, 0.0), (1.0, 1.0)})
    fig = go.Figure(go.Scatter(x=[q[0] for q in pts], y=[q[1] for q in pts], mode="lines+markers", name="ROC"))
    fig.add_trace(go.Scatter(x=[1 - b.tn / b.nneg], y=[b.tp / b.npos], mode="markers", name="Optimal",
                             marker=dict(size=13, symbol="star")))
    fig.add_shape(type="line", x0=0, y0=0, x1=1, y1=1, line=dict(dash="dot"))
    fig.update_layout(template="plotly_dark", height=420, title="ROC curve", xaxis_title="1 − Specificity",
                      yaxis_title="Sensitivity")
    blocks.append(figure("ROC curve", fig))
    blocks.append(info("For the AUC with its CI, and to compare curves (DeLong), use ROC Curve Analysis and ROC "
                       "Comparison; for sample sizes, Power & Sample Size → ROC."))
    steps = [step(1, "Sensitivity and specificity", r"Se(c) = P(X \ge c \mid D^+), \ Sp(c) = P(X < c \mid D^-)"),
             step(2, "Likelihood ratios", r"LR^+ = \frac{Se}{1 - Sp}, \quad LR^- = \frac{1 - Se}{Sp}"),
             step(3, "Predictive values", r"PPV = \frac{Se\,P}{Se\,P + (1 - Sp)(1 - P)}"),
             step(4, "Optimal criterion", r"\max_c \{Se - m(1 - Sp)\}, \ m = \frac{1-P}{P}\frac{C_{FP}}{C_{FN}}")]
    return result("roc_criteria", "ROC Criterion Analysis", blocks, dataset_id=dataset_id, steps=steps)

"""Ported survival, diagnostic-accuracy and other tests (Phase 3 batch 5c).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute
(features/widgets/survival.py, diagnostic.py, other.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats as sps

from group_levels import pick_two_levels
import cancellation
from results import (
    figure,
    format_p_value,
    group_colors,
    info,
    num,
    result,
    step,
    success,
    table,
    warning,
)


# =========================
# SURVIVAL
# =========================

def _km_est(tt, ee):
    d = pd.DataFrame({"t": tt, "e": ee}).sort_values("t")
    ut = sorted(d["t"].unique())
    s = 1.0
    ot, os = [0.0], [1.0]
    for ti in ut:
        nr = (d["t"] >= ti).sum()
        ne = d.loc[d["t"] == ti, "e"].sum()
        if nr > 0:
            s *= 1 - ne / nr
        ot.extend([ti, ti])
        os.extend([os[-1], s])
    return np.array(ot), np.array(os)


def _km_ci(tt, ee):
    d = pd.DataFrame({"t": tt, "e": ee}).sort_values("t")
    ut = sorted(d["t"].unique())
    s, cv = 1.0, 0.0
    ot, os, olo, ohi = [0.0], [1.0], [1.0], [1.0]
    for ti in ut:
        nr = (d["t"] >= ti).sum()
        ne = d.loc[d["t"] == ti, "e"].sum()
        if nr > 0 and ne > 0:
            s *= 1 - ne / nr
            if nr > ne:
                cv += ne / (nr * (nr - ne))
        elif nr > 0:
            s *= 1 - ne / nr
        se = s * np.sqrt(cv) if cv > 0 else 0.0
        lo = np.clip(s - 1.96 * se, 0, 1)
        hi = np.clip(s + 1.96 * se, 0, 1)
        ot.extend([ti, ti])
        os.extend([os[-1], s])
        olo.extend([olo[-1], lo])
        ohi.extend([ohi[-1], hi])
    return np.array(ot), np.array(os), np.array(olo), np.array(ohi)


def _logrank(tt, ee, gg):
    sort_idx = np.argsort(tt)
    tt_s, ee_s, gg_s = tt[sort_idx], ee[sort_idx], gg[sort_idx]
    ut = sorted(set(tt_s))
    o1 = e1 = v1 = 0.0
    for ti in ut:
        mask_t = tt_s == ti
        ne = ee_s[mask_t].sum()
        if ne == 0:
            continue
        at_risk = tt_s >= ti
        n1 = (gg_s[at_risk] == 0).sum()
        n2 = (gg_s[at_risk] == 1).sum()
        nr = n1 + n2
        if nr < 2:
            continue
        d1 = (gg_s[mask_t & (ee_s == 1)] == 0).sum()
        o1 += d1
        e1 += ne * n1 / nr
        v1 += ne * n1 * n2 * (nr - ne) / (nr * nr * (nr - 1))
    if v1 <= 0:
        return 0.0, 1.0
    chi2 = (o1 - e1) ** 2 / v1
    return chi2, 1 - sps.chi2.cdf(chi2, 1)


def _survival_inputs(df, time_col, event_col, group, group1, group2):
    for col in (time_col, event_col, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[time_col, event_col, group]].dropna()
    t = pd.to_numeric(sub[time_col], errors="coerce")
    e = pd.to_numeric(sub[event_col], errors="coerce")
    sub = sub.assign(_t=t, _e=e).dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    levels = sub[group].unique().tolist()
    g1_val, g2_val = pick_two_levels(levels, group, group1, group2)
    if g1_val is None or g2_val is None:
        raise ValueError(f"Grouping variable '{group}' has fewer than 2 distinct levels.")
    sub = sub[sub[group].isin([g1_val, g2_val])]
    t = sub["_t"].to_numpy(dtype=float)
    from event_coding import as_event01

    e = as_event01(sub["_e"].to_numpy(dtype=float))
    g = np.array([0 if v == g1_val else 1 for v in sub[group]])
    if not (np.all(t >= 0) and np.isin(np.unique(e), [0, 1]).all()):
        raise ValueError("Time must be non-negative and event must be 0/1 (or 1/2, 2 = event).")
    return t, e, g, str(g1_val), str(g2_val)


def kaplan_meier(df, dataset_id, time_col, event_col, group, group1=None,
                 group2=None, alpha: float = 0.05, **_):
    t, e, g, g1_name, g2_name = _survival_inputs(
        df, time_col, event_col, group, group1, group2)

    t1, s1 = _km_est(t[g == 0], e[g == 0])
    t2, s2 = _km_est(t[g == 1], e[g == 1])
    chi2, p = _logrank(t, e, g)
    med1 = t1[np.where(s1 <= 0.5)[0][0]] if (s1 <= 0.5).any() else None
    med2 = t2[np.where(s2 <= 0.5)[0][0]] if (s2 <= 0.5).any() else None

    blocks = [
        table(
            "Survival Summary",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["N", f"{len(t)}"],
                ["Events", f"{int(e.sum())}"],
                [f"Median survival ({g1_name})",
                 f"{med1:.2f}" if med1 is not None else "Not reached"],
                [f"Median survival ({g2_name})",
                 f"{med2:.2f}" if med2 is not None else "Not reached"],
                ["Log-rank χ²", num(chi2, ".4f")],
                ["Log-rank p-value", format_p_value(p)],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Survival curves differ significantly (p < {alpha})."))
    else:
        blocks.append(info(f"No significant survival difference (α = {alpha})."))

    colors = {g1_name: "#4C78A8", g2_name: "#E45756"}
    fills = {g1_name: "rgba(76,120,168,0.15)", g2_name: "rgba(228,87,86,0.15)"}
    fig = go.Figure()
    for grp, name in ((0, g1_name), (1, g2_name)):
        t_, s_, lo_, hi_ = _km_ci(t[g == grp], e[g == grp])
        fig.add_trace(go.Scatter(
            x=np.concatenate([t_, t_[::-1]]), y=np.concatenate([hi_, lo_[::-1]]),
            fill="toself", fillcolor=fills[name], line=dict(width=0),
            name=f"{name} 95% CI", showlegend=True))
        fig.add_trace(go.Scatter(
            x=t_, y=s_, mode="lines", line=dict(color=colors[name], width=2.5),
            name=name, legendgroup=name,
            hovertemplate="Time=%{x:.1f}<br>Survival=%{y:.3f}<extra></extra>"))
        cens_t = t[(g == grp) & (e == 0)]
        if len(cens_t) > 0:
            idxs = np.searchsorted(t_, cens_t, side="right") - 1
            fig.add_trace(go.Scatter(
                x=cens_t, y=s_[np.maximum(0, idxs)], mode="markers",
                marker=dict(color=colors[name], symbol="line-ns", size=7),
                showlegend=False, hoverinfo="skip"))
    fig.update_layout(template="plotly_dark", height=440, xaxis_title="Time",
                      yaxis_title="Survival probability", hovermode="x unified")
    blocks.append(figure("Kaplan-Meier curves", fig))

    med1_txt = f"{med1:.2f}" if med1 is not None else "not reached"
    med2_txt = f"{med2:.2f}" if med2 is not None else "not reached"
    steps = [
        step(1, "Kaplan-Meier estimate at each event time",
             r"S(t) = \prod_{t_i \leq t} \left(1 - \frac{d_i}{n_i}\right)"),
        step(2, "Median survival",
             subresult=f"{g1_name}: {med1_txt}; {g2_name}: {med2_txt}."),
        step(3, "Log-rank statistic",
             rf"\chi^2 = {chi2:.4f}, \quad df = 1"),
        step(4, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow "
                          rf"\text{{curves differ significantly}}."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow "
                          rf"\text{{no significant difference}}."))
    return result("kaplan_meier", "Kaplan-Meier Survival Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


def log_rank(df, dataset_id, time_col, event_col, group, group1=None,
             group2=None, alpha: float = 0.05, **_):
    t, e, g, g1_name, g2_name = _survival_inputs(
        df, time_col, event_col, group, group1, group2)
    chi2, p = _logrank(t, e, g)

    blocks = [
        table(
            "Log-Rank Test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["N", f"{len(t)}"],
                ["Events", f"{int(e.sum())}"],
                ["χ²", num(chi2, ".4f")],
                ["p-value", format_p_value(p)],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Survival differs significantly between groups (p < {alpha})."))
    else:
        blocks.append(info(f"No significant group difference in survival (α = {alpha})."))

    fig = go.Figure()
    for grp, name in ((0, g1_name), (1, g2_name)):
        tt_g, ee_g = t[g == grp], e[g == grp]
        t_, s_ = _km_est(tt_g, ee_g)
        fig.add_trace(go.Scatter(x=t_, y=s_, mode="lines", name=name,
                                 line=dict(width=2.5)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title="Time",
                      yaxis_title="Survival probability",
                      title=f"Log-rank χ² = {chi2:.3f}")
    blocks.append(figure("Survival curves", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{survival is the same in both groups} \quad \text{vs} \quad "
             r"H_1: \text{survival differs}"),
        step(2, "Compare observed and expected events over time",
             r"\chi^2 = \frac{(O_1 - E_1)^2}{V_1}, \quad df = 1"),
        step(3, "Compute the log-rank statistic",
             rf"\chi^2 = {chi2:.4f}"),
        step(4, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow "
                          rf"\text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow "
                          rf"\text{{fail to reject }} H_0."))
    return result("log_rank", "Log-Rank Test", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# DIAGNOSTIC ACCURACY
# =========================

def _confusion(df, col1, col2):
    """2×2 confusion metrics; rows=col1 (actual), cols=col2 (predicted).

    Positive = the second category in sorted order (1/Yes/True/...).
    """
    sub = df[[col1, col2]].dropna()
    ct = pd.crosstab(sub[col1], sub[col2])
    t = ct.values.astype(float)
    if t.shape != (2, 2):
        raise ValueError("Requires two binary variables (2×2 table).")
    # categories sorted: index 0 = negative, index 1 = positive
    tp = t[1, 1]
    fp = t[0, 1]
    fn = t[1, 0]
    tn = t[0, 0]
    labels1 = [str(ct.index[0]), str(ct.index[1])]
    labels2 = [str(ct.columns[0]), str(ct.columns[1])]
    return tp, fp, fn, tn, labels1, labels2


def sensitivity_specificity(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    tp, fp, fn, tn, l1, l2 = _confusion(df, col1, col2)
    sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    ppv = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    npv = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    accuracy = (tp + tn) / (tp + tn + fp + fn) if (tp + tn + fp + fn) > 0 else 0.0
    lr_pos = sensitivity / (1 - specificity) if (1 - specificity) > 0 else np.inf
    lr_neg = (1 - sensitivity) / specificity if specificity > 0 else np.inf
    f1 = 2 * (ppv * sensitivity) / (ppv + sensitivity) if (ppv + sensitivity) > 0 else 0.0
    dor = lr_pos / lr_neg if lr_neg > 0 else np.inf

    blocks = [
        table(
            "Diagnostic Accuracy",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Sensitivity", num(sensitivity, ".1%")],
                ["Specificity", num(specificity, ".1%")],
                ["Accuracy", num(accuracy, ".1%")],
                ["PPV", num(ppv, ".1%")],
                ["NPV", num(npv, ".1%")],
                ["F1 score", num(f1, ".3f")],
                ["LR+", num(lr_pos, ".3f")],
                ["LR−", num(lr_neg, ".3f")],
                ["Diagnostic odds ratio", f"{dor:.3f}" if np.isfinite(dor) else "∞"],
            ],
            footnote=f"Positive category = '{l1[1]}' (rows: {col1}, columns: {col2}). "
                     f"TP={tp:.0f}, FP={fp:.0f}, FN={fn:.0f}, TN={tn:.0f}.",
        ),
    ]
    blocks.append(info(
        "Rule-of-thumb: LR+ > 10 rules the condition in; LR− < 0.1 rules it out."))

    matrix = np.array([[tp, fn], [fp, tn]])
    fig = go.Figure(data=go.Heatmap(
        z=matrix,
        x=[f"Predicted {l2[1]}", f"Predicted {l2[0]}"],
        y=[f"Actual {l1[1]}", f"Actual {l1[0]}"],
        text=matrix.astype(int), texttemplate="%{text}", colorscale="Blues",
        showscale=False))
    fig.update_layout(template="plotly_dark", height=340, title="Confusion matrix")
    blocks.append(figure("Confusion matrix", fig))

    steps = [
        step(1, "Confusion matrix cells",
             subresult=f"Positive = '{l2[1]}'; TP={int(tp)}, FP={int(fp)}, "
                       f"FN={int(fn)}, TN={int(tn)}."),
        step(2, "Sensitivity (true positive rate)",
             rf"\text{{Sens}} = \frac{{TP}}{{TP + FN}} = "
             rf"\frac{{{int(tp)}}}{{{int(tp + fn)}}} = {sensitivity:.4f}"),
        step(3, "Specificity (true negative rate)",
             rf"\text{{Spec}} = \frac{{TN}}{{TN + FP}} = "
             rf"\frac{{{int(tn)}}}{{{int(tn + fp)}}} = {specificity:.4f}"),
        step(4, "Predictive values",
             rf"PPV = \frac{{TP}}{{TP + FP}} = {ppv:.4f}, \quad "
             rf"NPV = \frac{{TN}}{{TN + FN}} = {npv:.4f}"),
        step(5, "Overall accuracy and F1",
             rf"\text{{Acc}} = \frac{{TP + TN}}{{n}} = {accuracy:.4f}, \quad "
             rf"F_1 = {f1:.4f}"),
        step(6, "Likelihood ratios",
             rf"LR^+ = \frac{{\text{{Sens}}}}{{1 - \text{{Spec}}}} = {lr_pos:.4f}, \quad "
             rf"LR^- = \frac{{1 - \text{{Sens}}}}{{\text{{Spec}}}} = {lr_neg:.4f}"),
    ]
    return result("sensitivity_specificity", "Sensitivity & Specificity Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


def _delong_se(pos: np.ndarray, neg: np.ndarray) -> float:
    """DeLong, DeLong & Clarke-Pearson (1988) standard error of the AUC, from
    the structural components computed with mid-ranks (Sun & Xu 2014)."""
    m, n = len(pos), len(neg)
    if m < 2 or n < 2:
        return float("nan")
    allr = sps.rankdata(np.concatenate([pos, neg]))
    v10 = (allr[:m] - sps.rankdata(pos)) / n        # per positive case
    v01 = 1 - (allr[m:] - sps.rankdata(neg)) / m    # per negative case
    return float(np.sqrt(np.var(v10, ddof=1) / m + np.var(v01, ddof=1) / n))


def roc_curve(df, dataset_id, dv, score, alpha: float = 0.05, **_):
    from sklearn.metrics import auc, roc_curve as sk_roc

    if dv not in df.columns or score not in df.columns:
        raise ValueError("Column not found.")
    sub = df[[dv, score]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 20:
        raise ValueError("Need at least 20 complete observations.")
    y_true = (sub[dv].to_numpy() == sub[dv].to_numpy().max()).astype(int)
    if len(np.unique(sub[dv])) != 2:
        raise ValueError("Outcome must be binary.")
    y_scores = sub[score].to_numpy(dtype=float)
    fpr, tpr, _ = sk_roc(y_true, y_scores)
    roc_auc = auc(fpr, tpr)
    se_auc = _delong_se(y_scores[y_true == 1], y_scores[y_true == 0])
    z = sps.norm.ppf(1 - float(alpha) / 2)
    ci_lo, ci_hi = max(0.0, roc_auc - z * se_auc), min(1.0, roc_auc + z * se_auc)
    level = f"{100 * (1 - float(alpha)):g}%"

    blocks = [
        table(
            "ROC Curve Analysis",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["AUC", num(roc_auc, ".4f")],
                ["SE (DeLong)", num(se_auc, ".4f")],
                [f"{level} CI (DeLong)", f"[{ci_lo:.4f}, {ci_hi:.4f}]"],
                ["n", f"{len(sub)}"],
                ["Events", f"{int(y_true.sum())}"],
            ],
            footnote="AUC: 0.5 = chance, 0.7–0.8 acceptable, 0.8–0.9 excellent, >0.9 outstanding.",
        ),
    ]
    if roc_auc > 0.8:
        blocks.append(success(f"Excellent discrimination (AUC = {roc_auc:.3f})."))
    elif roc_auc > 0.7:
        blocks.append(info(f"Acceptable discrimination (AUC = {roc_auc:.3f})."))
    else:
        blocks.append(info(f"Poor discrimination (AUC = {roc_auc:.3f})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fpr, y=tpr, mode="lines",
                             name=f"ROC curve (AUC = {roc_auc:.3f})", fill="tozeroy"))
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines",
                             line=dict(dash="dash"), name="Random guess"))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="False positive rate (1 − specificity)",
                      yaxis_title="True positive rate (sensitivity)",
                      title=f"ROC — {score} predicting {dv}")
    blocks.append(figure("ROC curve", fig))

    steps = [
        step(1, "Define the ROC axes",
             r"\text{TPR} = \frac{TP}{TP + FN}, \quad "
             r"\text{FPR} = \frac{FP}{FP + TN}"),
        step(2, "Sweep classification thresholds",
             subresult=f"Outcome '{dv}' predicted by score '{score}'; "
                       f"n = {len(sub)}, events = {int(y_true.sum())}."),
        step(3, "Area under the curve",
             rf"AUC = \int_0^1 \text{{TPR}}(\text{{FPR}})\, d(\text{{FPR}}) = {roc_auc:.4f}"),
        step(4, "Interpretation",
             subresult=(f"Excellent discrimination (AUC = {roc_auc:.3f})."
                        if roc_auc > 0.8 else
                        f"Acceptable discrimination (AUC = {roc_auc:.3f})."
                        if roc_auc > 0.7 else
                        f"Poor discrimination (AUC = {roc_auc:.3f}).")),
    ]
    return result("roc_curve", "ROC Curve Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


def likelihood_ratio(df, dataset_id, col1, col2, alpha: float = 0.05, **_):
    tp, fp, fn, tn, l1, l2 = _confusion(df, col1, col2)
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    lr_pos = sens / (1 - spec) if spec < 1 else np.inf
    lr_neg = (1 - sens) / spec if spec > 0 else np.inf

    blocks = [
        table(
            "Likelihood Ratio Analysis",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Sensitivity", num(sens, ".3f")],
                ["Specificity", num(spec, ".3f")],
                ["LR+", f"{lr_pos:.3f}" if np.isfinite(lr_pos) else "∞"],
                ["LR−", f"{lr_neg:.3f}" if np.isfinite(lr_neg) else "∞"],
            ],
        ),
    ]
    if lr_pos > 10 and lr_neg < 0.1:
        blocks.append(success("Strong test: rules the condition both in and out."))
    elif lr_pos > 10:
        blocks.append(info("LR+ > 10: strong evidence to rule the condition in."))
    elif lr_neg < 0.1:
        blocks.append(info("LR− < 0.1: strong evidence to rule the condition out."))
    else:
        blocks.append(info("Modest diagnostic value; neither LR threshold met."))

    steps = [
        step(1, "Define the diagnostic accuracy measures",
             subresult=f"Sens = TP/(TP+FN), Spec = TN/(TN+FP); positive = '{l2[1]}'."),
        step(2, "Sensitivity",
             rf"\text{{Sens}} = \frac{{TP}}{{TP+FN}} = \frac{{{int(tp)}}}{{{int(tp + fn)}}} = {sens:.4f}"),
        step(3, "Specificity",
             rf"\text{{Spec}} = \frac{{TN}}{{TN+FP}} = \frac{{{int(tn)}}}{{{int(tn + fp)}}} = {spec:.4f}"),
        step(4, "Positive likelihood ratio",
             rf"LR^+ = \frac{{\text{{Sens}}}}{{1-\text{{Spec}}}} = {lr_pos:.4f}"),
        step(5, "Negative likelihood ratio",
             rf"LR^- = \frac{{1-\text{{Sens}}}}{{\text{{Spec}}}} = {lr_neg:.4f}"),
        step(6, "Interpretation",
             r"LR^+ > 10 \text{ and } LR^- < 0.1 \text{ together indicate a strong test.}"),
    ]
    return result("likelihood_ratio", "Likelihood Ratio Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# OTHER
# =========================

def runs_test(df, dataset_id, dv, alpha: float = 0.05, **_):
    if dv not in df.columns:
        raise ValueError(f"Column not found: {dv}")
    x = df[dv].dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 10:
        raise ValueError("Need at least 10 observations.")
    median = np.median(x)
    binary = (x > median).astype(int)
    n1 = int(np.sum(binary == 1))
    n2 = int(np.sum(binary == 0))
    runs = 1 + int(np.sum(binary[1:] != binary[:-1]))
    expected = 1 + (2 * n1 * n2) / n
    var = (2 * n1 * n2 * (2 * n1 * n2 - n)) / (n**2 * (n - 1))
    z = (runs - expected) / np.sqrt(var) if var > 0 else 0.0
    p = 2 * (1 - sps.norm.cdf(abs(z)))

    blocks = [
        table(
            "Runs Test for Randomness",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Median", num(median, ".4f")],
                ["Runs (observed)", f"{runs}"],
                ["Runs (expected)", num(expected, ".2f")],
                ["z", num(z, ".4f")],
                ["p-value", format_p_value(p)],
                ["Above median", f"{n1}"],
                ["Below/equal median", f"{n2}"],
            ],
            footnote="Too few runs → clustering; too many runs → alternating pattern.",
        ),
    ]
    if p < alpha:
        blocks.append(warning(f"Sequence is not random (p < {alpha})."))
    else:
        blocks.append(success(f"Sequence is consistent with randomness (p = {p:.4f})."))

    colors = ["#4C78A8" if b == 1 else "#F58518" for b in binary]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.arange(n), y=x, mode="lines+markers",
                             marker=dict(color=colors, size=6),
                             line=dict(color="gray", width=1), name="Sequence"))
    fig.add_hline(y=median, line_dash="dash", line_color="#E45756",
                  annotation_text=f"Median = {median:.2f}")
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title="Position in sequence", yaxis_title=dv,
                      title=f"{runs} runs observed vs {expected:.1f} expected")
    blocks.append(figure("Sequence plot", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the sequence is random} \quad \text{vs} \quad H_1: \text{the sequence is not random}"),
        step(2, "Split the sequence at the median",
             subresult=f"above median: {n1}; below/equal median: {n2}; median = {median:.4f}"),
        step(3, "Count the observed runs",
             rf"R = {runs}"),
        step(4, "Expected number of runs and its variance",
             rf"E[R] = 1 + \frac{{2 n_1 n_2}}{{n}} = {expected:.4f}, \quad "
             rf"\mathrm{{Var}}(R) = \frac{{2 n_1 n_2 (2 n_1 n_2 - n)}}{{n^2 (n - 1)}} = {var:.4f}"),
        step(5, "Compute the z-statistic",
             rf"z = \frac{{R - E[R]}}{{\sqrt{{\mathrm{{Var}}(R)}}}} = {z:.4f}"),
        step(6, "Find the p-value",
             rf"p = 2\,(1 - \Phi(|{z:.4f}|)) = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("runs_test", "Runs Test for Randomness", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# PCA
# =========================

def pca_analysis(df, dataset_id=None, variables=None, n_components=5, **_):
    from sklearn.decomposition import PCA as SkPCA
    from sklearn.preprocessing import StandardScaler

    vars_ = variables or []
    if not vars_ or len(vars_) < 2:
        return result("pca", "PCA", [warning("Need at least 2 variables.")],
                      dataset_id=dataset_id)

    X = df[vars_].dropna().values
    n, p = X.shape
    if n < 3:
        return result("pca", "PCA", [warning("Need at least 3 complete observations.")],
                      dataset_id=dataset_id)

    scaler = StandardScaler()
    X_std = scaler.fit_transform(X)

    n_comp = min(p, int(n_components))

    pca = SkPCA(n_components=n_comp)
    scores = pca.fit_transform(X_std)

    eigvals = pca.explained_variance_ * (n - 1) / n
    var_ratio = pca.explained_variance_ratio_
    cum_var = np.cumsum(var_ratio)
    loadings = pca.components_.T * np.sqrt(eigvals)

    blocks = [
        info(f"Analyzed {p} variables across {n} observations."),
        table(
            "Eigenvalues & Variance Explained",
            [{"name": "Component", "type": "str"}, {"name": "Eigenvalue", "type": "str"},
             {"name": "Variance %", "type": "str"}, {"name": "Cumulative %", "type": "str"}],
            [
                [f"PC{i+1}", num(e, ".4f"), f"{v*100:.1f}%", f"{c*100:.1f}%"]
                for i, (e, v, c) in enumerate(zip(eigvals, var_ratio, cum_var))
            ],
        ),
        table(
            "Component Loadings",
            [{"name": "Variable", "type": "str"}] + [{"name": f"PC{i+1}", "type": "str"} for i in range(n_comp)],
            [
                [vars_[j]] + [f"{loadings[j, i]:.4f}" for i in range(n_comp)]
                for j in range(p)
            ],
        ),
    ]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=[f"PC{i+1}" for i in range(n_comp)],
                         y=var_ratio, name="Individual",
                         marker_color=group_colors(n_comp)))
    fig.add_trace(go.Scatter(x=[f"PC{i+1}" for i in range(n_comp)],
                             y=cum_var, mode="lines+markers", name="Cumulative"))
    fig.update_layout(template="plotly_dark", height=380,
                      title="Scree Plot", yaxis_title="Variance Explained")
    blocks.append(figure("Scree Plot", fig))

    if n_comp >= 2:
        # Biplot of PC1 × PC2: observation scores as points, variable loadings as arrows
        # (loadings = correlations of each variable with the component), rescaled so the
        # longest arrow reaches the score cloud. The arrows' angles show the correlations.
        reach = float(np.max(np.abs(scores[:, :2])))
        longest = float(np.max(np.hypot(loadings[:, 0], loadings[:, 1]))) or 1.0
        k = 0.9 * reach / longest
        bfig = go.Figure()
        bfig.add_trace(go.Scatter(x=scores[:, 0], y=scores[:, 1], mode="markers", name="Observations",
                                  marker=dict(color="#4C78A8", size=6, opacity=0.6)))
        for j, v in enumerate(vars_):
            bfig.add_annotation(x=loadings[j, 0] * k, y=loadings[j, 1] * k, ax=0, ay=0, xref="x", yref="y",
                                axref="x", ayref="y", showarrow=True, arrowhead=2, arrowwidth=1.6,
                                arrowcolor="#E45756")
            bfig.add_trace(go.Scatter(x=[loadings[j, 0] * k * 1.08], y=[loadings[j, 1] * k * 1.08],
                                      mode="text", text=[v], textfont=dict(color="#E45756"),
                                      showlegend=False,
                                      hovertemplate=(f"{v}: loading PC1 {loadings[j, 0]:.3f}, "
                                                     f"PC2 {loadings[j, 1]:.3f}<extra></extra>")))
        bfig.add_hline(y=0, line_color="#888", line_width=1)
        bfig.add_vline(x=0, line_color="#888", line_width=1)
        bfig.update_layout(template="plotly_dark", height=460, title="Biplot (PC1 × PC2)",
                           xaxis_title=f"PC1 ({var_ratio[0] * 100:.1f}%)",
                           yaxis_title=f"PC2 ({var_ratio[1] * 100:.1f}%)")
        bfig.update_yaxes(scaleanchor="x", scaleratio=1)
        blocks.append(figure("Biplot", bfig))

    n_keep = int(np.sum(eigvals > 1.0)) or 1
    blocks.append(success(
        f"Kaiser criterion suggests {n_keep} component(s) "
        f"(eigenvalue > 1). Total variance explained: {cum_var[-1]*100:.1f}%."
    ))

    steps = [
        step(1, "Standardize the variables",
             r"z_{ij} = \frac{x_{ij} - \bar{x}_j}{s_j}"),
        step(2, "Retain principal components",
             subresult=f"{n_comp} component(s) extracted from {p} variables ({n} observations)."),
        step(3, "Eigenvalues and variance explained",
             rf"\lambda_1 = {eigvals[0]:.4f}, \quad \text{{PC1 explains }} {var_ratio[0]*100:.1f}\%"),
        step(4, "Cumulative variance explained",
             rf"\text{{Cumulative}} = {cum_var[-1]*100:.1f}\%"),
        step(5, "Kaiser criterion",
             rf"\lambda > 1 \Rightarrow {n_keep} \text{{ component(s) retained}}"),
    ]
    if n_keep >= 1:
        steps.append(step(6, "Conclusion",
                          rf"\text{{{n_keep} component(s); cumulative variance explained }} "
                          rf"{cum_var[-1]*100:.1f}\%."))
    return result("pca", "PCA", blocks, dataset_id=dataset_id, steps=steps)


# =========================
# CLUSTER ANALYSIS (K-Means)
# =========================

def _hartigan_refine(X, labels, k, max_pass=100):
    """Hartigan's single-point transfers after Lloyd's k-means (as R's default
    Hartigan–Wong): move a point to another cluster whenever that lowers the total
    within-cluster sum of squares, n_j/(n_j+1)·d_j² < n_i/(n_i−1)·d_i²."""
    labels = np.asarray(labels).copy()
    n_ = np.bincount(labels, minlength=k).astype(float)
    c = np.array([X[labels == j].mean(axis=0) for j in range(k)])
    for _ in range(max_pass):
        moved = False
        for i in range(len(X)):
            a = labels[i]
            if n_[a] <= 1:
                continue
            d2 = ((c - X[i]) ** 2).sum(axis=1)
            cost = np.where(np.arange(k) == a, np.inf, n_ / (n_ + 1) * d2)
            b = int(np.argmin(cost))
            if cost[b] < n_[a] / (n_[a] - 1) * d2[a] - 1e-12:
                c[a] = (c[a] * n_[a] - X[i]) / (n_[a] - 1)
                c[b] = (c[b] * n_[b] + X[i]) / (n_[b] + 1)
                n_[a] -= 1
                n_[b] += 1
                labels[i] = b
                moved = True
        if not moved:
            break
    return labels


def cluster_analysis(df, dataset_id=None, variables=None, k=3, **_):
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler

    vars_ = variables or []
    if not vars_ or len(vars_) < 2:
        return result("cluster", "Cluster Analysis",
                      [warning("Need at least 2 variables.")],
                      dataset_id=dataset_id)

    X = df[vars_].dropna().values
    n = X.shape[0]
    if n < 4:
        return result("cluster", "Cluster Analysis",
                      [warning("Need at least 4 complete observations.")],
                      dataset_id=dataset_id)

    k = max(2, min(int(k), n - 1))

    scaler = StandardScaler()
    X_std = scaler.fit_transform(X)

    # Many starts: k-means converges to local optima, and 10 starts often miss the best one.
    km = KMeans(n_clusters=k, n_init=100, random_state=42)
    labels = _hartigan_refine(X_std, km.fit_predict(X_std), k)
    centers = np.array([X_std[labels == i].mean(axis=0) for i in range(k)])
    inertia = float(sum(np.sum((X_std[labels == i] - centers[i]) ** 2) for i in range(k)))

    sizes = [int(np.sum(labels == i)) for i in range(k)]
    within_ss = []
    for i in range(k):
        mask = labels == i
        if mask.sum() > 0:
            within_ss.append(float(np.sum((X_std[mask] - centers[i]) ** 2)))
        else:
            within_ss.append(0.0)

    blocks = [
        info(f"K-Means with k={k} clusters on {n} observations, {X.shape[1]} variables."),
        table(
            "Cluster Sizes",
            [{"name": "Cluster", "type": "str"}, {"name": "Size", "type": "str"}, {"name": "Within SS", "type": "str"}],
            [[f"Cluster {i+1}", s, num(w, ".2f")] for i, (s, w) in enumerate(zip(sizes, within_ss))],
        ),
        table(
            "Cluster Centers (standardized)",
            [{"name": "Variable", "type": "str"}] + [{"name": f"Cluster {i+1}", "type": "str"} for i in range(k)],
            [
                [vars_[j]] + [f"{centers[i, j]:.4f}" for i in range(k)]
                for j in range(X.shape[1])
            ],
        ),
        info(f"Total within-cluster SS: {inertia:.2f}"),
    ]

    if X.shape[1] >= 2:
        from sklearn.decomposition import PCA as SkPCA
        pca = SkPCA(n_components=2)
        X2 = pca.fit_transform(X_std)
        fig = go.Figure()
        colors = px.colors.qualitative.Plotly[:k]
        for i in range(k):
            mask = labels == i
            fig.add_trace(go.Scatter(
                x=X2[mask, 0], y=X2[mask, 1], mode="markers",
                name=f"Cluster {i+1}",
                marker=dict(color=colors[i], size=5, opacity=0.7),
            ))
        fig.add_trace(go.Scatter(
            x=pca.transform(centers)[:, 0], y=pca.transform(centers)[:, 1],
            mode="markers", marker=dict(color="white", size=12, symbol="x"),
            name="Centroids",
        ))
        fig.update_layout(template="plotly_dark", height=420,
                          title=f"K-Means Clustering (k={k})",
                          xaxis_title="PC1", yaxis_title="PC2")
        blocks.append(figure("Cluster Plot", fig))

    blocks.append(success(f"Clustering complete. {k} clusters identified."))

    steps = [
        step(1, "Standardize the variables",
             r"z_{ij} = \frac{x_{ij} - \bar{x}_j}{s_j}"),
        step(2, "Choose the number of clusters",
             subresult=f"k = {k} clusters, {n} observations, {X.shape[1]} variables."),
        step(3, "Minimize the within-cluster sum of squares",
             rf"SS_{{within}} = \sum_{{i=1}}^{{k}} \sum_{{x \in C_i}} "
             rf"\|x - \mu_i\|^2 = {inertia:.2f}"),
        step(4, "Cluster sizes and within SS", table={
            "columns": ["Cluster", "Size", "Within SS"],
            "data": [[f"Cluster {i+1}", f"{s}", num(w, ".2f")]
                     for i, (s, w) in enumerate(zip(sizes, within_ss))],
        }),
        step(5, "Conclusion",
             rf"k = {k} \text{{ clusters identified with total within SS }} {inertia:.2f}."),
    ]
    return result("cluster", "Cluster Analysis", blocks, dataset_id=dataset_id, steps=steps)


# =========================
# HIERARCHICAL CLUSTERING
# =========================

def hierarchical_clustering(df, dataset_id, variables, n_clusters: int = 3,
                            alpha: float = 0.05, **_):
    from scipy.cluster.hierarchy import dendrogram, linkage, fcluster
    from sklearn.preprocessing import StandardScaler

    if not variables or len(variables) < 2:
        raise ValueError("Need at least 2 numeric variables.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < n_clusters + 1:
        raise ValueError("Need more observations than clusters.")
    data = sub.to_numpy(dtype=float)
    n = len(data)

    scaler = StandardScaler()
    data_scaled = scaler.fit_transform(data)

    Z = linkage(data_scaled, method="ward")

    labels = fcluster(Z, t=n_clusters, criterion="maxclust")

    from sklearn.decomposition import PCA
    pca = PCA(n_components=2)
    coords = pca.fit_transform(data_scaled)
    var_explained = pca.explained_variance_ratio_

    silhouette_vals = []
    from sklearn.metrics import silhouette_score
    if n > n_clusters and len(set(labels)) > 1:
        silhouette_vals.append(float(silhouette_score(data_scaled, labels)))

    blocks = [
        table("Hierarchical Clustering",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Algorithm", "Ward's method"],
               ["Distance metric", "Euclidean"],
               ["Number of clusters", f"{n_clusters}"],
               ["Observations", f"{n}"],
               ["Variables", f"{len(variables)}"],
               ["Silhouette score", f"{silhouette_vals[0]:.4f}" if silhouette_vals else "—"],
               ["PC1 variance explained", num(var_explained[0], ".1%")],
               ["PC2 variance explained", num(var_explained[1], ".1%")]]),
    ]

    fig_dend = go.Figure()
    fig_dend.add_trace(go.Scatter(
        x=list(range(len(Z))), y=Z[:, 2], mode="lines",
        line=dict(color="#4C78A8", width=2)))
    fig_dend.update_layout(template="plotly_dark", height=350,
                           xaxis_title="Observation index",
                           yaxis_title="Ward distance",
                           title="Dendrogram (last merges)")
    blocks.append(figure("Dendrogram", fig_dend))

    fig = go.Figure()
    colors = px.colors.qualitative.Plotly
    for c in range(1, n_clusters + 1):
        mask = labels == c
        fig.add_trace(go.Scatter(
            x=coords[mask, 0], y=coords[mask, 1], mode="markers",
            name=f"Cluster {c}",
            marker=dict(color=colors[(c - 1) % len(colors)], size=7)))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=f"PC1 ({var_explained[0]:.1%})",
                      yaxis_title=f"PC2 ({var_explained[1]:.1%})",
                      title=f"Hierarchical Clustering (k = {n_clusters})")
    blocks.append(figure("Cluster plot", fig))

    cluster_sizes = [int(np.sum(labels == c)) for c in range(1, n_clusters + 1)]
    steps = [
        step(1, "Standardize the clustering variables",
             r"z_{ij} = \frac{x_{ij} - \bar{x}_j}{s_j}",
             subresult=f"{n} observations standardized across {len(variables)} variables."),
        step(2, "Choose the linkage method and distance metric",
             subresult="Ward's minimum-variance linkage with Euclidean distance."),
        step(3, "Agglomerative merging",
             r"\text{Merge the pair of clusters that minimizes the increase in } SS_{within}.",
             subresult=f"First merge height = {Z[0, 2]:.4f}, final merge height = {Z[-1, 2]:.4f}."),
        step(4, "Cut the dendrogram",
             subresult=f"Cut into k = {n_clusters} clusters."),
        step(5, "Cluster sizes", table={
            "columns": ["Cluster", "n"],
            "data": [[f"Cluster {c + 1}", f"{s}"] for c, s in enumerate(cluster_sizes)],
        }),
        step(6, "Evaluate cluster separation",
             subresult=(f"Silhouette score = {silhouette_vals[0]:.4f}."
                        if silhouette_vals else "Silhouette score not available.")),
        step(7, "Variance explained by the first two principal components",
             rf"\text{{PC1}} = {var_explained[0]:.1%}, \quad \text{{PC2}} = {var_explained[1]:.1%}"),
    ]
    return result("hierarchical_clustering", "Hierarchical Clustering", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# DISCRIMINANT ANALYSIS
# =========================

def discriminant_analysis(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
    from sklearn.model_selection import cross_val_score

    if not predictors:
        raise ValueError("Need at least 1 predictor variable.")
    cols = [dv, *predictors]
    sub = df[cols].dropna()
    if len(sub) < len(predictors) + 5:
        raise ValueError("Need at least (predictors + 5) complete observations.")
    y = sub[dv].to_numpy()
    X = sub[predictors].to_numpy(dtype=float)
    classes = np.unique(y)
    n_classes = len(classes)

    if n_classes < 2:
        raise ValueError("Need at least 2 groups.")
    if n_classes > len(predictors) + 1:
        raise ValueError(f"Number of groups ({n_classes}) cannot exceed predictors + 1 ({len(predictors) + 1}).")

    lda = LDA()
    lda.fit(X, y)
    y_pred = lda.predict(X)
    acc_train = float(np.mean(y_pred == y))

    cv_scores = cross_val_score(lda, X, y, cv=min(5, min(np.bincount(np.searchsorted(classes, y))))) if len(sub) > 10 else [acc_train]

    from sklearn.metrics import confusion_matrix
    cm = confusion_matrix(y, y_pred)

    blocks = [
        table("LDA Model",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Groups", f"{n_classes}"],
               ["Predictors", f"{len(predictors)}"],
               ["Observations", f"{len(sub)}"],
               ["Training accuracy", num(acc_train, ".4f")],
               ["CV accuracy (mean)", num(np.mean(cv_scores), ".4f")],
               ["CV accuracy (SD)", num(np.std(cv_scores), ".4f")],
               ["Explained variance ratio", num(sum(lda.explained_variance_ratio_), ".4f")]]),
    ]
    cm_headers = [str(c) for c in classes]
    cm_rows = [[cm_headers[i]] + list(cm[i]) for i in range(n_classes)]
    blocks.append(table(
        "Confusion Matrix (training)",
        [{"name": "Actual \\ Predicted", "type": "str"}] +
        [{"name": h, "type": "int"} for h in cm_headers],
        cm_rows))

    if acc_train > 0.8:
        blocks.append(success(f"Good classification accuracy ({acc_train:.1%})."))
    else:
        blocks.append(info(f"Moderate classification accuracy ({acc_train:.1%})."))

    from sklearn.decomposition import PCA
    pca = PCA(n_components=2)
    X_2d = pca.fit_transform(X)
    X_lda = lda.transform(X)
    fig = go.Figure()
    colors_map = px.colors.qualitative.Plotly
    for i, cls in enumerate(classes):
        mask = y == cls
        fig.add_trace(go.Scatter(
            x=X_lda[mask, 0], y=X_lda[mask, 1] if X_lda.shape[1] > 1 else np.zeros(mask.sum()),
            mode="markers", name=str(cls),
            marker=dict(color=colors_map[i % len(colors_map)], size=7)))
    fig.update_layout(template="plotly_dark", height=400,
                      xaxis_title="LD1", yaxis_title="LD2" if X_lda.shape[1] > 1 else "",
                      title="LDA Discriminant Scores")
    blocks.append(figure("LDA scatter", fig))
    class_counts = [int(np.sum(y == c)) for c in classes]
    steps = [
        step(1, "Objective",
             subresult=f"Classify {len(sub)} observations into {n_classes} groups "
                       f"using {len(predictors)} predictor(s)."),
        step(2, "Fit the linear discriminant function",
             r"\delta_k(x) = x^\top \Sigma^{-1}\mu_k - \frac{1}{2}\mu_k^\top \Sigma^{-1}\mu_k + \log \pi_k",
             subresult="The pooled within-class covariance matrix is shared across groups."),
        step(3, "Class distribution", table={
            "columns": ["Group", "n"],
            "data": [[str(c), f"{n_c}"] for c, n_c in zip(classes, class_counts)],
        }),
        step(4, "Variance explained by discriminant functions",
             rf"\text{{Total explained variance ratio}} = {sum(lda.explained_variance_ratio_):.4f}"),
        step(5, "Training classification accuracy",
             rf"\text{{Accuracy}} = \frac{{\text{{correct}}}}{{\text{{total}}}} = {acc_train:.4f}"),
        step(6, "Cross-validated accuracy",
             rf"\overline{{Acc}}_{{CV}} = {np.mean(cv_scores):.4f} \pm {np.std(cv_scores):.4f}"),
        step(7, "Conclusion",
             subresult=f"{'Good' if acc_train > 0.8 else 'Moderate'} training "
                       f"accuracy ({acc_train:.1%})."),
    ]
    return result("discriminant_analysis", "Linear Discriminant Analysis", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# BOOTSTRAP CONFIDENCE INTERVALS
# =========================

def bootstrap_ci(df, dataset_id, variables, estimator: str = "mean",
                 n_boot: int = 1000, alpha: float = 0.05, **_):
    if not variables:
        raise ValueError("Need at least 1 numeric variable.")
    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 5:
        raise ValueError("Need at least 5 observations.")

    estimators = {
        "mean": np.mean,
        "median": np.median,
        "std": lambda x: np.std(x, ddof=1),
        "iqr": lambda x: np.percentile(x, 75) - np.percentile(x, 25),
    }
    if estimator not in estimators:
        raise ValueError(f"Unknown estimator: {estimator}. Choose from {list(estimators.keys())}.")
    est_fn = estimators[estimator]

    rng = np.random.RandomState(42)
    results = {}
    for col in variables:
        x = sub[col].to_numpy(dtype=float)
        boot_stats = np.array([est_fn(rng.choice(x, size=len(x), replace=True))
                               for _ in cancellation.checked(range(n_boot))])
        point_est = est_fn(x)
        ci_low = float(np.percentile(boot_stats, 100 * alpha / 2))
        ci_high = float(np.percentile(boot_stats, 100 * (1 - alpha / 2)))
        se_boot = float(np.std(boot_stats))
        bias = float(np.mean(boot_stats) - point_est)
        results[col] = [point_est, se_boot, ci_low, ci_high, bias]

    blocks = [
        table(f"Bootstrap {estimator.title()} CIs (n_boot = {n_boot})",
              [{"name": "Variable", "type": "str"},
               {"name": f"{estimator.title()}", "type": "float", "format": ".4f"},
               {"name": "SE (bootstrap)", "type": "float", "format": ".4f"},
               {"name": f"{(1-alpha):.0%} CI Lower", "type": "float", "format": ".4f"},
               {"name": f"{(1-alpha):.0%} CI Upper", "type": "float", "format": ".4f"},
               {"name": "Bias", "type": "float", "format": ".4f"}],
              [[col] + vals for col, vals in results.items()],
              footnote=f"Non-parametric bootstrap with {n_boot} resamples. Bias = mean(boot) − point estimate."),
    ]
    blocks.append(success(
        f"Bootstrap CIs computed for {len(variables)} variable(s) using {n_boot} resamples."))

    if len(variables) <= 4:
        fig = go.Figure()
        for i, col in enumerate(variables):
            x = sub[col].to_numpy(dtype=float)
            rng2 = np.random.RandomState(42)
            boot_stats = np.array([est_fn(rng2.choice(x, size=len(x), replace=True))
                                   for _ in cancellation.checked(range(n_boot))])
            fig.add_trace(go.Box(y=boot_stats, name=col, boxpoints=False))
        fig.update_layout(template="plotly_dark", height=350,
                          title=f"Bootstrap distributions ({estimator})")
        blocks.append(figure("Bootstrap distributions", fig))

    steps = [
        step(1, "Objective",
             subresult=f"Estimate a {(1 - alpha):.0%} confidence interval for the "
                       f"{estimator} using {n_boot} bootstrap resamples."),
        step(2, "Resampling procedure",
             r"\hat{\theta}^{*}_{b} = \hat{\theta}(x^{*}_{b}), \quad x^{*}_{b} \sim \text{resample}(x,\, n)",
             subresult="Each resample draws n observations with replacement from the original sample."),
        step(3, "Point estimates and bootstrap standard errors", table={
            "columns": ["Variable", estimator.title(), "SE (bootstrap)"],
            "data": [[col, num(v[0], ".4f"), num(v[1], ".4f")] for col, v in results.items()],
        }),
        step(4, "Percentile confidence interval",
             rf"\left[\hat{{\theta}}^{{*}}_{{(\alpha/2)}}, \hat{{\theta}}^{{*}}_{{(1-\alpha/2)}}\right]"
             rf" = \left[\hat{{\theta}}^{{*}}_{{({alpha / 2:.3f})}}, \hat{{\theta}}^{{*}}_{{({1 - alpha / 2:.3f})}}\right]"),
        step(5, "Bootstrap intervals", table={
            "columns": ["Variable", "CI lower", "CI upper", "Bias"],
            "data": [[col, num(v[2], ".4f"), num(v[3], ".4f"), num(v[4], ".4f")] for col, v in results.items()],
        }),
        step(6, "Conclusion",
             subresult=f"Computed {(1 - alpha):.0%} bootstrap intervals for "
                       f"{len(variables)} variable(s)."),
    ]
    return result("bootstrap_ci", f"Bootstrap Confidence Intervals ({estimator.title()})", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# PARAMETRIC SURVIVAL MODELS
# =========================

def parametric_survival(df, dataset_id, time_col, event_col, group=None,
                        model_type: str = "weibull", alpha: float = 0.05, **_):
    """Weibull, exponential, log-normal or log-logistic model with right censoring, by
    maximum likelihood (log T = mu + sigma W, as R's survreg); shares its fitting code
    with Life Data Analysis."""
    import math

    from tests.life_data import _params_table, fit_dist, quantile, reliability

    for col in (time_col, event_col):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    dist_map = {"weibull": "weibull", "exponential": "exponential",
                "log-normal": "lognormal", "lognormal": "lognormal",
                "log-logistic": "loglogistic", "loglogistic": "loglogistic"}
    if model_type not in dist_map:
        raise ValueError(f"Unknown model type: {model_type}. Choose from weibull, exponential, "
                         "log-normal, log-logistic.")
    dist = dist_map[model_type]
    label = {"weibull": "Weibull", "exponential": "Exponential", "lognormal": "Log-normal",
             "loglogistic": "Log-logistic"}[dist]
    cols = [time_col, event_col] + ([group] if group and group in df.columns else [])
    sub = df[cols].dropna()
    sub = sub[pd.to_numeric(sub[time_col], errors="coerce") > 0]
    if len(sub) < 10:
        raise ValueError("Need at least 10 observations with a positive time.")
    T = sub[time_col].to_numpy(dtype=float)
    E = (pd.to_numeric(sub[event_col], errors="coerce").to_numpy() == 1).astype(int)
    if E.sum() == 0:
        raise ValueError("No events: a parametric survival model needs at least one observed event.")

    def _mean(fit):
        mu = fit["par"][0]
        if dist == "exponential":
            return math.exp(mu)
        sig = math.exp(fit["par"][1])
        if dist == "weibull":
            return math.exp(mu) * math.gamma(1 + sig)
        if dist == "lognormal":
            return math.exp(mu + sig * sig / 2)
        return math.exp(mu) * math.pi * sig / math.sin(math.pi * sig) if sig < 1 else float("inf")

    fit = fit_dist(T, E, dist)
    med, med_lo, med_hi = quantile(fit, 0.5, alpha)
    mean = _mean(fit)
    pct = f"{1 - alpha:.0%}"
    blocks = [
        table(f"Parametric Survival ({label})",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Model", label],
               ["n", f"{len(sub)}"],
               ["Events", f"{int(E.sum())}"],
               ["Median survival", f"{med:.4f}"],
               [f"{pct} CI of the median", f"[{med_lo:.4f}, {med_hi:.4f}]"],
               ["Mean survival", f"{mean:.4f}" if np.isfinite(mean) else "not finite (σ ≥ 1)"],
               ["Log-likelihood", num(fit["loglik"], ".4f")],
               ["AIC", num(fit["aic"], ".2f")]],
              footnote="Maximum likelihood with right censoring; log T = μ + σW as in R's survreg. "
                       "Median CI by the delta method on log t."),
        table("Parameters", [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".5g"},
                             {"name": f"{pct} CI", "type": "str"}], _params_table(fit, alpha)),
    ]

    grid = np.linspace(0, float(T.max()) * 1.05, 200)[1:]
    fig = go.Figure()
    palette = ["#4C78A8", "#E45756", "#54A24B", "#F58518", "#B279A2", "#72B7B2"]
    group_rows = []
    if group and group in sub.columns:
        for gi, lev in enumerate(pd.unique(sub[group])):
            m = (sub[group] == lev).to_numpy()
            if m.sum() < 3 or E[m].sum() == 0:
                continue
            fg = fit_dist(T[m], E[m], dist)
            gm, glo, ghi = quantile(fg, 0.5, alpha)
            group_rows.append([str(lev), int(m.sum()), int(E[m].sum()), gm, f"[{glo:.4g}, {ghi:.4g}]"])
            fig.add_trace(go.Scatter(x=grid, y=reliability(fg, grid), mode="lines", name=str(lev),
                                     line=dict(color=palette[gi % len(palette)], width=2.5)))
        if group_rows:
            blocks.append(table(f"Median survival by {group} (separate fits)",
                                [{"name": group, "type": "str"}, {"name": "n", "type": "int"},
                                 {"name": "Events", "type": "int"},
                                 {"name": "Median", "type": "float", "format": ".4g"},
                                 {"name": f"{pct} CI", "type": "str"}], group_rows))
    else:
        fig.add_trace(go.Scatter(x=grid, y=reliability(fit, grid), mode="lines", name=label,
                                 line=dict(color="#4C78A8", width=2.5)))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title="Time",
                      yaxis_title="Survival probability", title=f"{label} survival function")
    blocks.append(figure("Survival curves", fig))

    steps = [
        step(1, "Objective",
             subresult=f"Fit a {label} model to {len(sub)} observations ({int(E.sum())} events)."),
        step(2, "Maximise the likelihood",
             r"\ell = \sum_i \delta_i \log f(t_i) + (1-\delta_i) \log S(t_i),\quad \log T = \mu + \sigma W",
             subresult="δᵢ = 1 for an observed event, 0 for a censored time."),
        step(3, "Fitted parameters", table={
            "columns": ["Parameter", "Estimate"],
            "data": [[r[0], num(r[1], ".5g")] for r in _params_table(fit, alpha)],
        }),
        step(4, "Median survival", r"t_{0.5} = \exp(\mu + \sigma\, w_{0.5})",
             subresult=f"Median = {med:.4f} [{med_lo:.4f}, {med_hi:.4f}]"),
        step(5, "Goodness of fit",
             rf"\text{{AIC}} = -2\ell + 2k = {fit['aic']:.2f}, \quad \ell = {fit['loglik']:.2f}"),
    ]
    return result("parametric_survival", f"Parametric Survival ({label})", blocks,
                  dataset_id=dataset_id, steps=steps)

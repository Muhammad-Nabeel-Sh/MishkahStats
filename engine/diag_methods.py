"""Diagnostic-accuracy extras: partial AUC, Youden index, NRI/IDI and Fagan.

R-backed analyses (``partial_auc``, ``youden_index``) use ``pROC`` through
``engine/r_scripts/diag.R``; the reclassification (NRI/IDI) and Fagan nomogram
analyses are pure Python.  Registered declaratively through ``r_registry_extra``.
"""

from __future__ import annotations

from math import erfc, sqrt
from typing import Any

import numpy as np
import pandas as pd

from results import error_result, format_p_value, info, result, step, success, table, warning


# ── field helpers (mirror analyzer._role/_num shapes) ───────────────────────

def _role(name: str, label: str, required: bool = True) -> dict:
    return {"name": name, "label": label, "kind": "variable", "required": required}


def _num(name: str, label: str, default, lo=None, hi=None, step_=None) -> dict:
    f = {"name": name, "label": label, "kind": "number", "default": default}
    if lo is not None:
        f["min"] = lo
    if hi is not None:
        f["max"] = hi
    if step_ is not None:
        f["step"] = step_
    return f


def _fmt(x, nd: int = 4) -> str:
    try:
        return f"{float(x):.{nd}f}"
    except (TypeError, ValueError):
        return "—"


def _fnum(value, default: float) -> float:
    try:
        if value is None:
            return float(default)
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _norm_p(z: float) -> float:
    """Two-sided normal p-value without a scipy dependency."""
    return float(erfc(abs(z) / sqrt(2.0)))


def _binary_outcome(series: pd.Series) -> pd.Series | None:
    """Coerce a two-level outcome to 0/1 (higher category = event)."""
    s = series.dropna()
    numeric = pd.to_numeric(s, errors="coerce")
    if numeric.notna().all():
        vals = sorted(numeric.unique())
        if len(vals) != 2:
            return None
        return pd.to_numeric(series, errors="coerce").map({vals[0]: 0, vals[1]: 1})
    vals = sorted(s.unique(), key=lambda v: str(v))
    if len(vals) != 2:
        return None
    return series.map({vals[0]: 0, vals[1]: 1})


# ── R-backed result builder (partial AUC + Youden index) ────────────────────

_TITLES = {
    "partial_auc": "Partial AUC — Clinically Relevant FPR Range",
    "youden_index": "Youden Index — Optimal Cutpoint",
}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    title = _TITLES.get(action, f"Diagnostic Accuracy: {action}")

    def direction_note(direction) -> str:
        return ("higher marker ⇒ case" if direction == "<"
                else "lower marker ⇒ case")

    if action == "partial_auc":
        rows = [
            ["Partial AUC (corrected)", _fmt(r.get("partial_auc"))],
            ["Partial AUC 95% CI",
             f"[{_fmt(r.get('partial_auc_low'))}, {_fmt(r.get('partial_auc_high'))}]"],
            ["Full AUC", _fmt(r.get("full_auc"))],
            ["Full AUC 95% CI",
             f"[{_fmt(r.get('full_auc_low'))}, {_fmt(r.get('full_auc_high'))}]"],
            ["FPR window",
             f"[{_fmt(r.get('fpr_low'), 3)}, {_fmt(r.get('fpr_high'), 3)}]"],
            ["n (cases / controls)",
             f"{r.get('n')} ({r.get('n_cases')} / {r.get('n_controls')})"],
            ["Marker direction", direction_note(r.get("direction"))],
        ]
        blocks = [
            table(
                "Partial AUC over the FPR window",
                [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
                rows,
                footnote="The partial AUC is corrected so 0.5 = chance. Its interval "
                         "uses a stratified bootstrap (DeLong is undefined for partial "
                         "AUC); the full-AUC interval uses DeLong.",
            ),
        ]
        pa = r.get("partial_auc")
        full = r.get("full_auc")
        if pa is not None and full is not None:
            ratio = float(pa) / float(full) if full else float("nan")
            blocks.append(info(
                f"The partial AUC ({_fmt(pa)}) captures "
                f"{ratio * 100:.1f}% of the full AUC ({_fmt(full)}) over the "
                f"FPR window [{_fmt(r.get('fpr_low'), 3)}, {_fmt(r.get('fpr_high'), 3)}]."))
            blocks.append(success(
                f"Partial AUC = {_fmt(pa)} — discrimination is "
                f"{'better' if float(pa) > 0.5 else 'no better'} than chance in the "
                "specified range.") if float(pa) > 0.5 else warning(
                f"Partial AUC = {_fmt(pa)} — discrimination in the specified range "
                "is not clearly better than chance."))
        steps = [
            step(1, "ROC curve and the partial region",
                 r"AUC_{partial} = \frac{1}{2}\left(\text{TPR} + \text{TNR}\right)"
                 r"\ \text{restricted to}\ \text{FPR} \in [f_{low}, f_{high}]",
                 subresult=f"FPR window = [{_fmt(r.get('fpr_low'), 3)}, "
                           f"{_fmt(r.get('fpr_high'), 3)}]"),
            step(2, "Partial AUC (corrected)",
                 subresult=f"{_fmt(r.get('partial_auc'))} "
                           f"[{_fmt(r.get('partial_auc_low'))}, "
                           f"{_fmt(r.get('partial_auc_high'))}]"),
            step(3, "Full AUC (all thresholds)",
                 subresult=f"{_fmt(r.get('full_auc'))} "
                           f"[{_fmt(r.get('full_auc_low'))}, "
                           f"{_fmt(r.get('full_auc_high'))}]"),
        ]
        return result(f"r_{action}", title, blocks, steps=steps)

    # youden_index
    rows = [
        ["Optimal threshold", _fmt(r.get("threshold"))],
        ["Sensitivity", _fmt(r.get("sensitivity"))],
        ["Specificity", _fmt(r.get("specificity"))],
        ["Youden's J (sens + spec − 1)", _fmt(r.get("youden"))],
        ["Positive predictive value (PPV)", _fmt(r.get("ppv"))],
        ["Negative predictive value (NPV)", _fmt(r.get("npv"))],
        ["AUC (95% CI)",
         f"{_fmt(r.get('auc'))} "
         f"[{_fmt(r.get('auc_low'))}, {_fmt(r.get('auc_high'))}]"],
        ["n (cases / controls)",
         f"{r.get('n')} ({r.get('n_cases')} / {r.get('n_controls')})"],
        ["Marker direction", direction_note(r.get("direction"))],
    ]
    blocks = [
        table(
            "Operating characteristics at the optimal cutpoint",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="The cutpoint maximises Youden's J = sensitivity + specificity − 1. "
                     "PPV and NPV depend on the outcome prevalence in this sample.",
        ),
        info(
            f"Classify as positive when the marker is "
            f"{'≥' if r.get('direction') == '<' else '≤'} {_fmt(r.get('threshold'))}: "
            f"sensitivity {_fmt(r.get('sensitivity'))}, specificity "
            f"{_fmt(r.get('specificity'))}, J = {_fmt(r.get('youden'))}."),
    ]
    steps = [
        step(1, "Youden's J criterion",
             r"J = \text{Sensitivity} + \text{Specificity} - 1"),
        step(2, "Optimal cutpoint",
             subresult=f"threshold = {_fmt(r.get('threshold'))} "
                       f"(J = {_fmt(r.get('youden'))})"),
        step(3, "Operating characteristics",
             subresult=f"sensitivity = {_fmt(r.get('sensitivity'))}, "
                       f"specificity = {_fmt(r.get('specificity'))}, "
                       f"PPV = {_fmt(r.get('ppv'))}, NPV = {_fmt(r.get('npv'))}"),
        step(4, "Discrimination (AUC)",
             subresult=f"{_fmt(r.get('auc'))} "
                       f"[{_fmt(r.get('auc_low'))}, {_fmt(r.get('auc_high'))}]"),
    ]
    return result(f"r_{action}", title, blocks, steps=steps)


# ── Python-only: NRI / IDI ──────────────────────────────────────────────────

def _movement(new: np.ndarray, old: np.ndarray) -> dict[str, Any]:
    """Category-free movement statistics for one outcome group."""
    diff = new - old
    m = int(diff.size)
    up = int((diff > 0).sum())
    down = int((diff < 0).sum())
    same = int((diff == 0).sum())
    p_up = up / m if m else 0.0
    p_down = down / m if m else 0.0
    # Multinomial variance of (p_up − p_down); handles ties.
    var = (p_up + p_down - (p_up - p_down) ** 2) / m if m else float("nan")
    return {"m": m, "up": up, "down": down, "same": same,
            "p_up": p_up, "p_down": p_down, "var": var}


def _nri_idi_run(df, dataset_id=None, **params) -> dict:
    outcome = params.get("outcome")
    pred_old = params.get("pred_old")
    pred_new = params.get("pred_new")
    missing = [c for c in (outcome, pred_old, pred_new)
               if not c or c not in df.columns]
    if missing:
        return error_result(
            "nri_idi",
            "Select a binary outcome and two predicted-risk columns (old and new).")

    y = _binary_outcome(df[outcome])
    if y is None:
        return error_result("nri_idi", "The outcome must have exactly two levels (0/1).")
    old = pd.to_numeric(df[pred_old], errors="coerce")
    new = pd.to_numeric(df[pred_new], errors="coerce")

    data = pd.DataFrame({"y": y, "old": old, "new": new}).dropna()
    if len(data) < 5:
        return error_result("nri_idi", "Need at least 5 complete observations.")
    ev = data[data["y"] == 1]
    ne = data[data["y"] == 0]
    if ev.empty or ne.empty:
        return error_result("nri_idi", "Both outcome classes must be present.")

    me = _movement(ev["new"].to_numpy(float), ev["old"].to_numpy(float))
    mn = _movement(ne["new"].to_numpy(float), ne["old"].to_numpy(float))

    # Events: up = improvement. Non-events: down = improvement.
    nri_events = me["p_up"] - me["p_down"]
    nri_nonevents = mn["p_down"] - mn["p_up"]
    nri = nri_events + nri_nonevents
    se = sqrt(me["var"] + mn["var"]) if (me["var"] + mn["var"]) > 0 else float("nan")
    z = nri / se if se and se == se and se > 0 else float("nan")
    p = _norm_p(z) if z == z else float("nan")

    m_old_ev, m_new_ev = float(ev["old"].mean()), float(ev["new"].mean())
    m_old_ne, m_new_ne = float(ne["old"].mean()), float(ne["new"].mean())
    idi = (m_new_ev - m_old_ev) - (m_new_ne - m_old_ne)
    base = m_old_ev - m_old_ne
    rel_idi = idi / base if base else float("nan")

    rows = [
        ["NRI (overall)", _fmt(nri, 4)],
        ["NRI — events", _fmt(nri_events, 4)],
        ["NRI — non-events", _fmt(nri_nonevents, 4)],
        ["NRI z", _fmt(z, 3)],
        ["NRI p-value", format_p_value(p)],
        ["IDI", _fmt(idi, 4)],
        ["Relative IDI", _fmt(rel_idi, 4)],
        ["Mean risk (old → new), events",
         f"{_fmt(m_old_ev)} → {_fmt(m_new_ev)}"],
        ["Mean risk (old → new), non-events",
         f"{_fmt(m_old_ne)} → {_fmt(m_new_ne)}"],
        ["n (events / non-events)", f"{len(data)} ({len(ev)} / {len(ne)})"],
    ]
    blocks = [
        table(
            "Reclassification (NRI) and discrimination (IDI)",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="Category-free (continuous) NRI: for events any increase in "
                     "predicted risk counts as an improvement, for non-events any "
                     "decrease — the movement threshold is 0 (no risk categories). "
                     "IDI is the difference in mean risk change between events and "
                     "non-events.",
        ),
        info(
            f"NRI = {_fmt(nri, 4)} ({format_p_value(p)}) — the new model "
            f"{'improves' if nri > 0 else 'does not improve'} risk reclassification. "
            f"IDI = {_fmt(idi, 4)} (relative IDI {_fmt(rel_idi, 4)})."),
    ]
    steps = [
        step(1, "Category-free movement",
             r"\text{NRI} = \text{NRI}_{events} + \text{NRI}_{non\text{-}events}",
             subresult="movement threshold = 0 (any change in predicted risk)"),
        step(2, "NRI components",
             r"\text{NRI}_{events} = p_{up} - p_{down},\quad "
             r"\text{NRI}_{non\text{-}events} = p_{down} - p_{up}",
             subresult=f"events = {_fmt(nri_events, 4)} "
                       f"(up {me['up']}, down {me['down']}); "
                       f"non-events = {_fmt(nri_nonevents, 4)} "
                       f"(down {mn['down']}, up {mn['up']})"),
        step(3, "NRI test statistic",
             r"z = \frac{\text{NRI}}{\sqrt{\text{Var}_{events} + "
             r"\text{Var}_{non\text{-}events}}}",
             subresult=f"z = {_fmt(z, 3)}, {format_p_value(p)}"),
        step(4, "Integrated Discrimination Improvement",
             r"\text{IDI} = (\bar{p}_{new} - \bar{p}_{old})_{events} - "
             r"(\bar{p}_{new} - \bar{p}_{old})_{non\text{-}events}",
             subresult=f"IDI = {_fmt(idi, 4)}, relative IDI = {_fmt(rel_idi, 4)}"),
    ]
    return result("nri_idi", "NRI / IDI — Reclassification Improvement", blocks,
                  steps=steps)


# ── Python-only: Fagan nomogram ─────────────────────────────────────────────

def _fagan_run(df, dataset_id=None, **params) -> dict:
    pretest = _fnum(params.get("pretest"), 0.2)
    lr_pos = _fnum(params.get("lr_positive"), 5.0)
    lr_neg = _fnum(params.get("lr_negative"), 0.2)
    if not (0.0 < pretest < 1.0):
        return error_result("fagan", "Pre-test probability must lie strictly between 0 and 1.")
    if lr_pos <= 0 or lr_neg < 0:
        return error_result("fagan", "Likelihood ratios must be positive (LR− may be 0).")

    pre_odds = pretest / (1.0 - pretest)
    post_odds_pos = pre_odds * lr_pos
    post_prob_pos = post_odds_pos / (1.0 + post_odds_pos)
    post_odds_neg = pre_odds * lr_neg
    post_prob_neg = post_odds_neg / (1.0 + post_odds_neg)

    rows = [
        ["Pre-test probability", _fmt(pretest, 4)],
        ["Pre-test odds", _fmt(pre_odds, 4)],
        ["LR for a positive test (LR+)", _fmt(lr_pos, 3)],
        ["Post-test probability (positive)", _fmt(post_prob_pos, 4)],
        ["Post-test odds (positive)", _fmt(post_odds_pos, 4)],
        ["LR for a negative test (LR−)", _fmt(lr_neg, 3)],
        ["Post-test probability (negative)", _fmt(post_prob_neg, 4)],
        ["Post-test odds (negative)", _fmt(post_odds_neg, 4)],
        ["Change in probability (positive)", f"{_fmt(post_prob_pos - pretest, 4)}"],
        ["Change in probability (negative)", f"{_fmt(post_prob_neg - pretest, 4)}"],
    ]
    blocks = [
        table(
            "Fagan post-test probabilities",
            [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"}],
            rows,
            footnote="Bayes' theorem in odds form: post-test odds = pre-test odds × LR.",
        ),
        info(
            f"A positive test moves the probability from {_fmt(pretest, 3)} to "
            f"{_fmt(post_prob_pos, 3)}; a negative test moves it to "
            f"{_fmt(post_prob_neg, 3)}."),
    ]
    if post_prob_pos >= pretest:
        blocks.append(success(
            f"Post-test probability after a positive test = {_fmt(post_prob_pos, 4)} "
            f"(LR+ = {_fmt(lr_pos, 3)})."))
    else:
        blocks.append(warning(
            f"LR+ = {_fmt(lr_pos, 3)} does not raise the post-test probability "
            f"above the pre-test value ({_fmt(pretest, 4)})."))
    steps = [
        step(1, "Convert probability to odds",
             r"\text{odds} = \frac{p}{1 - p}",
             subresult=f"pre-test odds = {_fmt(pre_odds, 4)}"),
        step(2, "Apply the likelihood ratio (odds form of Bayes)",
             r"\text{post odds} = \text{pre odds} \times \text{LR}",
             subresult=f"LR+ = {_fmt(lr_pos, 3)} → odds {_fmt(post_odds_pos, 4)}; "
                       f"LR− = {_fmt(lr_neg, 3)} → odds {_fmt(post_odds_neg, 4)}"),
        step(3, "Convert odds back to probability",
             r"p = \frac{\text{odds}}{1 + \text{odds}}",
             subresult=f"positive: {_fmt(post_prob_pos, 4)}; "
                       f"negative: {_fmt(post_prob_neg, 4)}"),
    ]
    return result("fagan", "Fagan Nomogram — Post-Test Probability", blocks,
                  steps=steps)


SPECS: list[dict[str, Any]] = [
    {
        "action": "partial_auc", "name": "Partial AUC (FPR range)",
        "group": "Prediction & Accuracy", "category": "ROC Analysis",
        "sub": "ROC Analysis",
        "roles": [_role("outcome", "Outcome (binary 0/1)"),
                  _role("marker", "Marker / score")],
        "options": [_num("fpr_high", "Upper FPR bound", 0.2, 0.0, 1.0, 0.05),
                    _num("fpr_low", "Lower FPR bound", 0.0, 0.0, 1.0, 0.05)],
        "builder": assemble,
    },
    {
        "action": "youden_index", "name": "Youden Index (optimal cutpoint)",
        "group": "Prediction & Accuracy", "category": "ROC Analysis",
        "sub": "ROC Analysis",
        "roles": [_role("outcome", "Outcome (binary 0/1)"),
                  _role("marker", "Marker / score")],
        "options": [],
        "builder": assemble,
    },
]

PY_SPECS: list[dict[str, Any]] = [
    {
        "id": "nri_idi", "name": "NRI / IDI (reclassification)",
        "group": "Prediction & Accuracy", "category": "Classification Metrics",
        "sub": "Classification Metrics", "kind": "dataset",
        "roles": [_role("outcome", "Outcome (binary 0/1)"),
                  _role("pred_old", "Old model predicted risk"),
                  _role("pred_new", "New model predicted risk")],
        "options": [],
        "run": _nri_idi_run,
    },
    {
        "id": "fagan", "name": "Fagan Nomogram (post-test probability)",
        "group": "Prediction & Accuracy", "category": "Classification Metrics",
        "sub": "Classification Metrics", "kind": "dataset",
        "roles": [],
        "options": [_num("pretest", "Pre-test probability", 0.2, 0.0, 1.0, 0.01),
                    _num("lr_positive", "Likelihood ratio (positive test)", 5.0,
                         0.0, None, 0.1),
                    _num("lr_negative", "Likelihood ratio (negative test)", 0.2,
                         0.0, None, 0.1)],
        "run": _fagan_run,
    },
]

"""Survival + clinical prediction result assembly and Plotly figures.

Maps raw R bridge payloads (``engine/r_scripts/survival.R``) into the app's
result contract. Numeric formatting helpers are shared with ``meta_methods``.
"""

from __future__ import annotations

from bisect import bisect_right
from typing import Any

import numpy as np
import plotly.graph_objects as go

from meta_methods import _fci, _fp, _fx
from results import figure, info, result, table, warning

PALETTE = ["#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2",
           "#B279A2", "#EECA3B", "#9D755D", "#FF9DA6", "#BAB0AC"]

ACTION_TITLES = {
    "cox_assumptions": "Cox PH Assumptions (Schoenfeld)",
    "cox_time_varying": "Cox Model with Time-Varying Covariates",
    "cox_frailty": "Cox Frailty Model",
    "finegray": "Fine-Gray Competing-Risks Regression",
    "cause_specific": "Cause-Specific Hazard Model",
    "rmst": "Restricted Mean Survival Time",
    "aft": "Accelerated Failure Time Model",
    "tdroc": "Time-Dependent ROC / AUC",
    "survival_curves": "Kaplan-Meier Survival Curves",
    "prediction_validate": "Prediction Model Internal Validation",
    "prediction_calibration": "Calibration Curve",
    "decision_curve": "Decision Curve Analysis",
    "penalized_cox": "Penalized Cox (Elastic Net)",
    "roc_compare": "ROC Comparison (DeLong)",
}

CITATIONS = {
    "cox": "Therneau TM, Grambsch PM. Modeling Survival Data. Springer; 2000.",
    "finegray": "Fine JP, Gray RJ. A proportional hazards model for the subdistribution of a competing risk. J Am Stat Assoc. 1999;94(446):496-509.",
    "rmst": "Uno H, et al. Moving beyond the hazard ratio in quantifying the between-group difference in survival analysis. J Clin Oncol. 2014;32(22):2380-2385.",
    "tdroc": "Blanche P, Dartigues JF, Jacqmin-Gadda H. Estimating and comparing time-dependent areas under ROC curves. Stat Med. 2013;32(30):5381-5397.",
    "rms": "Harrell FE Jr. Regression Modeling Strategies. 2nd ed. Springer; 2015.",
    "dcurves": "Vickers AJ, Elkin EB. Decision curve analysis. Med Decis Making. 2006;26(6):565-574.",
    "glmnet": "Simon N, Friedman J, Hastie T, Tibshirani R. Regularization paths for Cox's model. J Stat Softw. 2011;39(5):1-13.",
    "proc": "DeLong ER, DeLong DM, Clarke-Pearson DL. Comparing the areas under two or more correlated ROC curves. Biometrics. 1988;44(3):837-845.",
    "survival": "R Core Team / Therneau T. A package for survival analysis in R (survival).",
}


def _coef_figure(rows: list[dict[str, Any]], title: str) -> go.Figure:
    terms = [str(r.get("term")) for r in rows]
    est = [r.get("estimate") for r in rows]
    lo = [r.get("ci_low") for r in rows]
    hi = [r.get("ci_high") for r in rows]
    k = len(terms)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=est, y=list(range(k)), mode="markers", name="Estimate",
        marker=dict(color="#4C78A8", size=10),
        error_x=dict(
            type="data", symmetric=False, color="#4C78A8", width=3,
            array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(hi, est)],
            arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(est, lo)],
        ),
        customdata=[[_fx(l, 3), _fx(h, 3), _fp(r.get("p"))] for l, h, r in zip(lo, hi, rows)],
        hovertemplate="%{y}<br>est=%{x:.3f} [%{customdata[0]}, %{customdata[1]}]<br>%{customdata[2]}<extra></extra>",
    ))
    fig.add_vline(x=0, line=dict(color="rgba(150,150,150,0.6)", dash="dash"))
    fig.update_yaxes(autorange="reversed", tickmode="array",
                     tickvals=list(range(k)), ticktext=terms)
    fig.update_layout(
        template="plotly_dark", title=title,
        height=max(28 * max(k, 4) + 120, 240),
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Coefficient (linear predictor scale)", yaxis_title="",
    )
    return fig


def _coef_table(rows: list[dict[str, Any]], title: str = "Coefficient estimates",
                stat: str = "z") -> dict[str, Any]:
    data = [[
        str(r.get("term")), _fx(r.get("estimate"), 4), _fx(r.get("se"), 4),
        _fx(r.get("z"), 2), _fp(r.get("p")),
        _fci(r.get("ci_low"), r.get("ci_high"), 4),
    ] for r in rows]
    return table(title, [
        {"name": "Term", "type": "str"},
        {"name": "Estimate", "type": "float", "format": ".4f"},
        {"name": "SE", "type": "float", "format": ".4f"},
        {"name": stat, "type": "float", "format": ".2f"},
        {"name": "p", "type": "str"},
        {"name": "95% CI", "type": "str"},
    ], data)


def _km_figure(groups: list[dict[str, Any]], title: str) -> go.Figure:
    fig = go.Figure()
    for i, g in enumerate(groups):
        color = PALETTE[i % len(PALETTE)]
        t = g.get("time", [])
        s = g.get("surv", [])
        lo = g.get("lower", [])
        hi = g.get("upper", [])
        if not t:
            continue
        # CI band (drawn first, no legend).
        fig.add_trace(go.Scatter(
            x=list(t) + list(t)[::-1], y=list(hi) + list(lo)[::-1],
            fill="toself", fillcolor=_rgba(color, 0.12),
            line=dict(color="rgba(0,0,0,0)"), hoverinfo="skip",
            showlegend=False,
        ))
        fig.add_trace(go.Scatter(
            x=t, y=s, mode="lines", name=str(g.get("label")),
            line=dict(color=color, shape="hv", width=2.5),
            hovertemplate="%{x:.1f}<br>S=%{y:.3f}<extra>" + str(g.get("label")) + "</extra>",
        ))
    fig.update_layout(
        template="plotly_dark", title=title, height=420,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Time", yaxis_title="Survival probability",
        yaxis=dict(range=[0, 1.02]),
    )
    return fig


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _risk_table(groups: list[dict[str, Any]], max_time: float,
                risk_times: list | None = None, risk: list | None = None) -> dict[str, Any]:
    if risk_times and risk:
        # Computed by survfit at these times: #(T >= t) in each group.
        columns = [{"name": "Time", "type": "float", "format": ".1f"}]
        columns += [{"name": str(g.get("label")), "type": "str"} for g in risk]
        rows = []
        for i, t in enumerate(risk_times):
            row: list[Any] = [t]
            for g in risk:
                nr = g.get("n_risk") or []
                nr = nr if isinstance(nr, list) else [nr]
                row.append(str(int(nr[i])) if i < len(nr) else "0")
            rows.append(row)
        return table("Number at risk", columns, rows)
    times = [round(max_time * f, 1) for f in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    columns = [{"name": "Time", "type": "float", "format": ".1f"}]
    for g in groups:
        columns.append({"name": str(g.get("label")), "type": "str"})
    rows = []
    for t in times:
        row: list[Any] = [t]
        for g in groups:
            ts = g.get("time", [])
            nr = g.get("n_risk", [])
            if not ts:
                row.append("—")
                continue
            idx = bisect_right(ts, t) - 1
            row.append(str(int(nr[idx])) if 0 <= idx < len(nr) else "0")
        rows.append(row)
    return table("Number at risk", columns, rows)


def _median_table(medians: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [[
        str(m.get("label")), _fx(m.get("median"), 1),
        _fci(m.get("lower"), m.get("upper"), 1),
    ] for m in medians]
    return table("Median survival", [
        {"name": "Group", "type": "str"},
        {"name": "Median", "type": "float", "format": ".1f"},
        {"name": "95% CI", "type": "str"},
    ], rows)


def _auc_over_time(times: list[float], auc: list[float], se: Any, title: str) -> go.Figure:
    fig = go.Figure()
    err = dict(type="data", color="#4C78A8", width=3, array=[], arrayminus=[])
    if isinstance(se, list) and len(se) == len(auc):
        err["array"] = [1.96 * s if s is not None else 0 for s in se]
        err["arrayminus"] = err["array"]
    fig.add_trace(go.Scatter(
        x=times, y=auc, mode="markers+lines", name="AUC(t)",
        marker=dict(color="#4C78A8", size=10), line=dict(color="#4C78A8"),
        error_y=err if err["array"] else None,
        hovertemplate="t=%{x:.1f}<br>AUC=%{y:.3f}<extra></extra>",
    ))
    fig.add_hline(y=0.5, line=dict(color="rgba(150,150,150,0.6)", dash="dash"))
    fig.update_layout(
        template="plotly_dark", title=title, height=400,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Time", yaxis_title="AUC(t)", yaxis=dict(range=[0.3, 1.0]),
    )
    return fig


def _calibration_figure(r: dict[str, Any], title: str) -> go.Figure:
    pred = r.get("predicted", [])
    obs = r.get("observed", [])
    corr = r.get("corrected", [])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Ideal",
                             line=dict(color="rgba(150,150,150,0.8)", dash="dash")))
    fig.add_trace(go.Scatter(x=pred, y=obs, mode="markers+lines", name="Apparent",
                             marker=dict(color="#4C78A8", size=8), line=dict(color="#4C78A8")))
    if corr:
        fig.add_trace(go.Scatter(x=pred, y=corr, mode="markers+lines", name="Bias-corrected",
                                 marker=dict(color="#E45756", size=8), line=dict(color="#E45756")))
    fig.update_layout(
        template="plotly_dark", title=title, height=420,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Predicted probability", yaxis_title="Observed probability",
        xaxis=dict(range=[0, 1]), yaxis=dict(range=[0, 1]),
    )
    return fig


def _dca_figure(r: dict[str, Any], title: str) -> go.Figure:
    cols = r.get("columns", [])
    tbl = r.get("table", {})

    def col(name: str) -> list[Any]:
        return tbl.get(name, [])

    thr = col("threshold")
    nb = col("net_benefit")
    var = col("variable")
    label = col("label")
    fig = go.Figure()
    seen: dict[str, list[int]] = {}
    for i, v in enumerate(var):
        seen.setdefault(str(v), []).append(i)
    for j, (v, idx) in enumerate(seen.items()):
        lab = str(label[idx[0]]) if label else v
        color = PALETTE[j % len(PALETTE)]
        fig.add_trace(go.Scatter(
            x=[thr[i] for i in idx], y=[nb[i] for i in idx],
            mode="lines", name=lab, line=dict(color=color),
            hovertemplate="%{x:.2f}<br>NB=%{y:.4f}<extra>" + lab + "</extra>",
        ))
    fig.add_hline(y=0, line=dict(color="rgba(150,150,150,0.5)", dash="dot"))
    fig.update_layout(
        template="plotly_dark", title=title, height=420,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Threshold probability", yaxis_title="Net benefit",
    )
    return fig


def _cv_figure(r: dict[str, Any], title: str) -> go.Figure:
    lam = r.get("lambda", [])
    cvm = r.get("cvm", [])
    cvsd = r.get("cvsd", [])
    lmin = r.get("lambda_min")
    l1se = r.get("lambda_1se")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=lam, y=cvm, mode="lines", name="CV partial likelihood deviance",
        line=dict(color="#4C78A8"),
    ))
    if cvsd:
        fig.add_trace(go.Scatter(
            x=list(lam) + list(lam)[::-1],
            y=[c + s for c, s in zip(cvm, cvsd)] + [c - s for c, s in zip(cvm, cvsd)][::-1],
            fill="toself", fillcolor="rgba(76,120,168,0.15)",
            line=dict(color="rgba(0,0,0,0)"), showlegend=False, hoverinfo="skip",
        ))
    if lmin:
        fig.add_vline(x=lmin, line=dict(color="#54A24B", dash="dash"), annotation_text="min")
    if l1se:
        fig.add_vline(x=l1se, line=dict(color="#E45756", dash="dash"), annotation_text="1se")
    fig.update_xaxes(type="log", title="lambda")
    fig.update_layout(
        template="plotly_dark", title=title, height=400,
        margin=dict(l=10, r=10, t=40, b=10), yaxis_title="Deviance",
    )
    return fig


def _indices_table(r: dict[str, Any]) -> dict[str, Any]:
    rows = [[
        str(i.get("index")), _fx(i.get("original"), 4),
        _fx(i.get("optimism"), 4), _fx(i.get("corrected"), 4),
    ] for i in r.get("indices", [])]
    return table("Validation indices", [
        {"name": "Index", "type": "str"},
        {"name": "Apparent", "type": "float", "format": ".4f"},
        {"name": "Optimism", "type": "float", "format": ".4f"},
        {"name": "Corrected", "type": "float", "format": ".4f"},
    ], rows, footnote="Bootstrap optimism-corrected (rms::validate).")


# ── assembly ────────────────────────────────────────────────────────────────

def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    title = params.get("title") or ACTION_TITLES.get(action, f"R: {action}")
    blocks: list[dict[str, Any]] = []
    steps: list[dict[str, Any]] = []
    citations = [CITATIONS["survival"]]

    if action == "cox_assumptions":
        rows = [[str(t.get("term")), _fx(t.get("chisq"), 3), _fx(t.get("df"), 0), _fp(t.get("p"))]
                for t in r.get("terms", [])]
        blocks.append(table("Schoenfeld residual tests", [
            {"name": "Term", "type": "str"},
            {"name": "chi-square", "type": "float", "format": ".3f"},
            {"name": "df", "type": "float", "format": ".0f"},
            {"name": "p", "type": "str"},
        ], rows, footnote="A significant term indicates a non-proportional hazard."))
        g = r.get("global", {})
        blocks.append(info(f"Global test: chi-square = {_fx(g.get('chisq'), 3)}, "
                           f"df = {_fx(g.get('df'), 0)}, {_fp(g.get('p'))}."))
        citations.append(CITATIONS["cox"])

    elif action in ("cox_time_varying", "cause_specific", "aft", "finegray", "cox_frailty"):
        rows = r.get("coefficients", [])
        blocks.append(figure("Coefficient estimates", _coef_figure(rows, "Coefficient estimates")))
        blocks.append(_coef_table(rows))
        if action == "aft" and r.get("dist"):
            blocks.append(info(f"Distribution: {r.get('dist')} · scale = {_fx(r.get('scale'), 4)}."))
        if action == "finegray":
            blocks.append(info(f"Subdistribution hazard model (Fine-Gray) for cause {r.get('cause')}."))
            citations.append(CITATIONS["finegray"])
        if action == "cox_frailty" and r.get("frailty_variance") is not None:
            blocks.append(info(f"Frailty variance = {_fx(r.get('frailty_variance'), 4)} "
                               f"across {r.get('clusters')} clusters."))
        citations.append(CITATIONS["cox"])

    elif action == "rmst":
        levels = r.get("arm_levels") or ["arm 0", "arm 1"]
        levels = levels if isinstance(levels, list) else [levels]
        rows = [
            [str(levels[0]), _fx((r.get("arm0") or {}).get("rmst"), 2),
             _fci((r.get("arm0") or {}).get("lower"), (r.get("arm0") or {}).get("upper"), 2)],
            [str(levels[1]) if len(levels) > 1 else "arm 1", _fx((r.get("arm1") or {}).get("rmst"), 2),
             _fci((r.get("arm1") or {}).get("lower"), (r.get("arm1") or {}).get("upper"), 2)],
        ]
        blocks.append(table("Restricted mean survival time", [
            {"name": "Group", "type": "str"},
            {"name": "RMST", "type": "float", "format": ".2f"},
            {"name": "95% CI", "type": "str"},
        ], rows, footnote=f"Truncation time tau = {_fx(r.get('tau'), 1)}."))
        blocks.append(info(
            f"Difference ({levels[-1]} − {levels[0]}) = {_fx(r.get('difference'), 3)} "
            f"[{_fx(r.get('diff_lower'), 3)}, {_fx(r.get('diff_upper'), 3)}], {_fp(r.get('diff_p'))} · "
            f"Ratio = {_fx(r.get('ratio'), 3)} [{_fx(r.get('ratio_lower'), 3)}, "
            f"{_fx(r.get('ratio_upper'), 3)}], {_fp(r.get('ratio_p'))}."
        ))
        citations.append(CITATIONS["rmst"])

    elif action == "tdroc":
        blocks.append(figure("Time-dependent AUC", _auc_over_time(
            r.get("times", []), r.get("auc", []), r.get("se"), "Time-dependent AUC")))
        rows = [[_fx(t, 1), _fx(a, 4)] for t, a in zip(r.get("times", []), r.get("auc", []))]
        blocks.append(table("AUC by time", [
            {"name": "Time", "type": "float", "format": ".1f"},
            {"name": "AUC(t)", "type": "float", "format": ".4f"},
        ], rows))
        if r.get("iAUC") is not None:
            blocks.append(info(f"Integrated AUC = {_fx(r.get('iAUC'), 4)}."))
        citations.append(CITATIONS["tdroc"])

    elif action == "survival_curves":
        groups = r.get("groups", [])
        blocks.append(figure("Kaplan-Meier curves", _km_figure(groups, "Kaplan-Meier curves")))
        max_time = max((max(g.get("time", [0]) or [0]) for g in groups), default=0)
        blocks.append(_risk_table(groups, max_time, r.get("risk_times"), r.get("risk")))
        blocks.append(_median_table(r.get("medians", [])))
        if r.get("logrank_p") is not None:
            blocks.append(info(f"Log-rank test: {_fp(r.get('logrank_p'))}." if str(_fp(r.get('logrank_p'))).startswith("p")
                               else f"Log-rank test: p = {_fp(r.get('logrank_p'))}."))

    elif action == "prediction_validate":
        blocks.append(_indices_table(r))
        blocks.append(info(f"Bootstrap validation with B = {r.get('B')} on n = {r.get('n')} "
                           f"({r.get('model_type')} model), random seed {r.get('seed')}."))
        citations.append(CITATIONS["rms"])

    elif action == "prediction_calibration":
        pred = list(r.get("predicted") or [])
        obs = list(r.get("observed") or [])
        cor = list(r.get("corrected") or [])
        if pred:
            step_ = max(1, len(pred) // 10)
            idx = list(range(0, len(pred), step_))
            blocks.append(table("Calibration (predicted vs observed)", [
                {"name": "Predicted risk", "type": "float", "format": ".3f"},
                {"name": "Observed (apparent)", "type": "float", "format": ".3f"},
                {"name": "Observed (bias-corrected)", "type": "float", "format": ".3f"},
            ], [[_fx(pred[i], 4), _fx(obs[i], 4), _fx(cor[i], 4) if i < len(cor) else "—"] for i in idx],
                footnote=(f"Smoothed (lowess) observed risk at each predicted risk; bias correction by "
                          f"{r.get('B')} bootstrap repetitions (rms::calibrate), random seed {r.get('seed')}. "
                          f"Mean absolute error (corrected) = "
                          f"{_fx(sum(abs(c - q) for c, q in zip(cor, pred) if c is not None and q is not None) / max(len(cor), 1), 4)}.")))
        blocks.append(figure("Calibration curve", _calibration_figure(r, "Calibration curve")))
        citations.append(CITATIONS["rms"])

    elif action == "decision_curve":
        tbl = r.get("table", {}) or {}
        thr, nb, var = tbl.get("threshold", []), tbl.get("net_benefit", []), tbl.get("variable", [])
        lab = tbl.get("label", []) or var
        names = list(dict.fromkeys(str(v) for v in var))
        pick = [0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5]
        rows = []
        for t in pick:
            row = [f"{t:.2f}"]
            for nm in names:
                v = next((nb[i] for i in range(len(thr)) if str(var[i]) == nm and abs(float(thr[i]) - t) < 1e-9), None)
                row.append(_fx(v, 4))
            rows.append(row)
        if names:
            labels = [str(next((lab[i] for i in range(len(var)) if str(var[i]) == nm), nm)) for nm in names]
            blocks.append(table("Net benefit at selected thresholds", [{"name": "Threshold", "type": "str"}]
                                + [{"name": l_, "type": "float", "format": ".4f"} for l_ in labels], rows,
                                footnote="Net benefit = TP/n − FP/n · pt/(1 − pt); a model is useful where it "
                                         "beats both 'treat all' and 'treat none'."))
        blocks.append(figure("Decision curve", _dca_figure(r, "Decision curve analysis")))
        if r.get("outcome_type") == "survival":
            blocks.append(info(f"Survival decision curve at time = {_fx(r.get('time_point'), 1)}."))
        citations.append(CITATIONS["dcurves"])

    elif action == "penalized_cox":
        blocks.append(figure("Cross-validated deviance", _cv_figure(r, "Penalized Cox (elastic net)")))
        nz = r.get("nonzero", [])
        coef = r.get("coef", [])
        rows = [[str(n), _fx(c, 4)] for n, c in zip(nz, coef)]
        blocks.append(table("Non-zero coefficients (lambda.1se)", [
            {"name": "Term", "type": "str"},
            {"name": "Coefficient", "type": "float", "format": ".4f"},
        ], rows or [["(none retained)", "—"]],
            footnote=f"lambda.min = {_fx(r.get('lambda_min'), 4)}, "
                     f"lambda.1se = {_fx(r.get('lambda_1se'), 4)}. Cross-validation folds "
                     f"drawn with random seed {r.get('seed')}."))
        citations.append(CITATIONS["glmnet"])

    elif action == "roc_compare":
        def _ci(ci: Any) -> tuple[Any, Any]:
            vals = ci or [None, None, None]
            lo = vals[0] if len(vals) > 0 else None
            hi = vals[2] if len(vals) > 2 else (vals[-1] if vals else None)
            return lo, hi

        lo1, hi1 = _ci(r.get("ci1"))
        lo2, hi2 = _ci(r.get("ci2"))
        rows = [
            ["Marker 1", _fx(r.get("auc1"), 4), _fci(lo1, hi1, 4)],
            ["Marker 2", _fx(r.get("auc2"), 4), _fci(lo2, hi2, 4)],
        ]
        blocks.append(table("AUC comparison", [
            {"name": "Marker", "type": "str"},
            {"name": "AUC", "type": "float", "format": ".4f"},
            {"name": "95% CI", "type": "str"},
        ], rows))
        dlo, dhi = _ci(r.get("diff_ci"))
        blocks.append(table("DeLong test (paired)", [
            {"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"},
        ], [
            ["AUC difference (marker 1 − marker 2)", _fx(r.get("difference"), 4)],
            ["95% CI of the difference", _fci(dlo, dhi, 4)],
            ["z", _fx(r.get("z"), 3)],
            ["p-value", _fp(r.get("p"))],
        ], footnote="DeLong, DeLong & Clarke-Pearson (1988): both markers measured on the same cases."))
        citations.append(CITATIONS["proc"])

    else:
        blocks.append(info(f"R action '{action}' completed."))

    return result(f"r_{action}", title, blocks, citations=citations, steps=steps)


__all__ = ["assemble", "ACTION_TITLES"]

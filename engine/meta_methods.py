"""Meta-analysis method catalog and result assembly.

Turns raw R bridge payloads into the app's result contract (blocks + steps +
citations) and draws interactive Plotly figures from R numerics. Static
publication export is handled separately through R (later phase).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import plotly.graph_objects as go

from results import figure, info, result, step, table, warning

_DATA = Path(__file__).resolve().parent / "data" / "meta_methods.json"

MEASURE_LABELS = {
    "OR": "Odds ratio",
    "RR": "Risk ratio",
    "HR": "Hazard ratio",
    "RD": "Risk difference",
    "AS": "Arcsine risk difference",
    "SMD": "Standardised mean difference",
    "MD": "Mean difference",
    "COR": "Correlation",
    "ZCOR": "Fisher's z",
    "PROP": "Proportion",
    "PLO": "Logit proportion",
    "IR": "Incidence rate",
    "IRR": "Incidence rate ratio",
    "IRD": "Incidence rate difference",
    "MN": "Mean",
    "GEN": "Effect",
}

RATIO_MEASURES = {"OR", "RR", "HR", "IRR", "PLO", "GEN"}

_BLUE = "#4C78A8"
_RED = "#E45756"
_GRAY = "rgba(150,150,150,0.55)"

CITATIONS = {
    "metafor": "Viechtbauer W. Conducting meta-analyses in R with the metafor package. J Stat Softw. 2010;36(3):1-48.",
    "dl": "DerSimonian R, Laird N. Meta-analysis in clinical trials. Control Clin Trials. 1986;7(3):177-188.",
    "i2": "Higgins JPT, Thompson SG. Quantifying heterogeneity in a meta-analysis. Stat Med. 2002;21(11):1539-1558.",
    "knha": "Hartung J, Knapp G. A refined method for the meta-analysis of controlled clinical trials. Stat Med. 2001;20(24):3875-3889.",
    "egger": "Egger M, Davey Smith G, Schneider M, Minder C. Bias in meta-analysis detected by a simple, graphical test. BMJ. 1997;315(7109):629-634.",
    "begg": "Begg CB, Mazumdar M. Operating characteristics of a rank correlation test for publication bias. Biometrics. 1994;50(4):1088-1101.",
    "trimfill": "Duval S, Tweedie R. Trim and fill: a simple funnel-plot-based method. Biometrics. 2000;56(2):455-463.",
    "tsa": "Fekete JT, Gyorffy B. MetaAnalysisOnline.com: Web-based tool for rapid meta-analysis. J Med Internet Res. 2025;27:e64016.",
}


def catalog() -> dict[str, Any]:
    return json.loads(_DATA.read_text(encoding="utf-8"))


def _is_ratio(measure: str, log_scale: bool) -> bool:
    return bool(log_scale) or measure.upper() in RATIO_MEASURES


def _fx(value: Any, nd: int = 3) -> str:
    if value is None:
        return "—"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if np.isnan(v) or np.isinf(v):
        return "—"
    return f"{v:.{nd}f}"


def _fci(low: Any, high: Any, nd: int = 3) -> str:
    if low is None or high is None:
        return "—"
    return f"[{_fx(low, nd)}, {_fx(high, nd)}]"


def _fp(p: Any) -> str:
    if p is None:
        return "—"
    try:
        v = float(p)
    except (TypeError, ValueError):
        return str(p)
    if np.isnan(v):
        return "—"
    if v < 0.0001:
        return "< .0001"
    if v < 0.001:
        return f"{v:.4f}"
    return f"{v:.3f}"


# ── figures ─────────────────────────────────────────────────────────────────

def forest_figure(pooled: dict[str, Any], title: str) -> go.Figure:
    ps = pooled.get("per_study") or {}
    names = [str(s) for s in ps.get("studies", [])]
    est = ps.get("display", [])
    lo = ps.get("display_ci_low", [])
    hi = ps.get("display_ci_high", [])
    k = len(names)
    y = list(range(k))

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=est, y=y, mode="markers", name="Studies",
        marker=dict(color=_BLUE, size=9),
        error_x=dict(
            type="data", symmetric=False, color=_BLUE, width=3,
            array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(hi, est)],
            arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(est, lo)],
        ),
        customdata=[[_fx(l), _fx(h)] for l, h in zip(lo, hi)],
        hovertemplate="%{y}<br>%{x:.3f} [%{customdata[0]}, %{customdata[1]}]<extra></extra>",
    ))

    if k:
        fig.add_trace(go.Scatter(
            x=[pooled.get("display")], y=[k + 0.5], mode="markers", name="Pooled",
            marker=dict(color=_RED, size=15, symbol="diamond"),
            error_x=dict(
                type="data", symmetric=False, color=_RED, width=5,
                array=[(pooled.get("display_ci_high", 0) or 0) - (pooled.get("display", 0) or 0)],
                arrayminus=[(pooled.get("display", 0) or 0) - (pooled.get("display_ci_low", 0) or 0)],
            ),
            hovertemplate="Pooled %{x:.3f}<extra></extra>",
        ))

    null = 1.0 if pooled.get("log_scale") else 0.0
    fig.add_vline(x=null, line=dict(color=_GRAY, dash="dash"))

    ticktext = names + [f"Pooled ({MEASURE_LABELS.get(pooled.get('measure', ''), pooled.get('measure', ''))})"]
    fig.update_yaxes(
        autorange="reversed", tickmode="array",
        tickvals=y + [k + 0.5], ticktext=ticktext,
    )
    if _is_ratio(pooled.get("measure", ""), pooled.get("log_scale", False)):
        fig.update_xaxes(type="log")
    fig.update_layout(
        template="plotly_dark",
        title=title,
        height=max(30 * max(k, 4) + 120, 260),
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title=MEASURE_LABELS.get(pooled.get("measure", ""), "Effect"),
        yaxis_title="",
        hovermode="y",
    )
    return fig


def funnel_figure(data: dict[str, Any], title: str) -> go.Figure:
    f = data.get("funnel") or {}
    x = [v for v in f.get("display", [])]
    se = [v for v in f.get("se", [])]
    names = [str(s) for s in f.get("studies", [])]
    measure = data.get("measure", "GEN")
    log_scale = bool(data.get("log_scale"))
    ratio = _is_ratio(measure, log_scale)

    # Inverse-variance pooled estimate for the pseudo-confidence region.
    yi = f.get("yi", [])
    vi = f.get("vi", [])
    pooled_disp = None
    if yi and vi:
        w = np.array([1.0 / v if v else 0.0 for v in vi])
        if w.sum() > 0:
            centre = float(np.sum(w * np.array(yi)) / w.sum())
            pooled_disp = float(np.exp(centre)) if log_scale else centre

    fig = go.Figure()
    if se:
        y_grid = np.linspace(0, max(se) * 1.05, 60)
        if pooled_disp is not None:
            c = np.log(pooled_disp) if log_scale else pooled_disp
            xl = np.exp(c - 1.96 * y_grid) if log_scale else c - 1.96 * y_grid
            xr = np.exp(c + 1.96 * y_grid) if log_scale else c + 1.96 * y_grid
            fig.add_trace(go.Scatter(x=xl, y=y_grid, mode="lines", line=dict(color=_GRAY, dash="dash"), showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=xr, y=y_grid, mode="lines", line=dict(color=_GRAY, dash="dash"), fill="tonexty", fillcolor="rgba(150,150,150,0.12)", showlegend=False, hoverinfo="skip"))

    fig.add_trace(go.Scatter(
        x=x, y=se, mode="markers", name="Studies",
        marker=dict(color=_BLUE, size=9),
        text=names,
        hovertemplate="%{text}<br>%{x:.3f}<br>SE=%{y:.4f}<extra></extra>",
    ))
    if pooled_disp is not None:
        fig.add_vline(x=pooled_disp, line=dict(color=_RED, width=2))
    fig.update_layout(
        template="plotly_dark", title=title, height=420,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title=MEASURE_LABELS.get(measure, "Effect"),
        yaxis_title="Standard error",
    )
    fig.update_yaxes(autorange="reversed")
    if ratio:
        fig.update_xaxes(type="log")
    return fig


def loo_figure(data: dict[str, Any], title: str) -> go.Figure:
    loo = data.get("leave1out") or {}
    names = [str(s) for s in loo.get("studies", [])]
    est = loo.get("display", [])
    low = loo.get("display_ci_low", [])
    high = loo.get("display_ci_high", [])
    overall = (data.get("overall") or {}).get("display")
    k = len(names)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=est, y=list(range(k)), mode="markers", name="Omit study",
        marker=dict(color=_BLUE, size=9),
        error_x=dict(
            type="data", symmetric=False, color=_BLUE, width=3,
            array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(high, est)],
            arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(est, low)],
        ),
        hovertemplate="Omit %{y}<br>%{x:.3f}<extra></extra>",
    ))
    if overall is not None:
        fig.add_vline(x=overall, line=dict(color=_RED, width=2, dash="dot"))
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=list(range(k)), ticktext=names)
    if _is_ratio(data.get("measure", ""), data.get("log_scale", False)):
        fig.update_xaxes(type="log")
    fig.update_layout(
        template="plotly_dark", title=title, height=max(28 * max(k, 4) + 120, 260),
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title=MEASURE_LABELS.get(data.get("measure", ""), "Pooled effect"),
        yaxis_title="", hovermode="y",
    )
    return fig


def cumulative_figure(data: dict[str, Any], title: str) -> go.Figure:
    cum = data.get("cumulative") or {}
    names = [str(s) for s in cum.get("studies", [])]
    est = cum.get("display", [])
    low = cum.get("display_ci_low", [])
    high = cum.get("display_ci_high", [])
    x = list(range(1, len(names) + 1))

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=est, mode="markers+lines", name="Cumulative estimate",
        marker=dict(color=_BLUE, size=8),
        line=dict(color=_BLUE),
        error_y=dict(
            type="data", symmetric=False, color="rgba(76,120,168,0.5)", width=2,
            array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(high, est)],
            arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(est, low)],
        ),
        hovertemplate="+%{text}<br>%{y:.3f}<extra></extra>",
        text=names,
    ))
    fig.update_xaxes(tickmode="array", tickvals=x, ticktext=[f"+{n}" for n in names])
    if _is_ratio(data.get("measure", ""), data.get("log_scale", False)):
        fig.update_yaxes(type="log")
    fig.update_layout(
        template="plotly_dark", title=title, height=max(28 * max(len(x), 4) + 120, 260),
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Studies added (cumulative)",
        yaxis_title=MEASURE_LABELS.get(data.get("measure", ""), "Pooled effect"),
    )
    return fig


def tsa_figure(data: dict[str, Any], title: str) -> go.Figure:
    x = data.get("cumulative_n") or list(range(1, len(data.get("cumulative_z", [])) + 1))
    z = data.get("cumulative_z", [])
    bound = data.get("boundary", [])
    names = [str(s) for s in data.get("studies", [])]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=z, mode="markers+lines", name="Cumulative Z",
        marker=dict(color=_BLUE, size=8), line=dict(color=_BLUE),
        text=names,
        hovertemplate="+%{text}<br>Z=%{y:.3f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=x, y=bound, mode="lines", name="Monitoring boundary (upper)",
        line=dict(color=_RED, dash="dash"),
    ))
    fig.add_trace(go.Scatter(
        x=x, y=[-b for b in bound], mode="lines", name="Monitoring boundary (lower)",
        line=dict(color=_RED, dash="dash"),
    ))
    fig.add_hline(y=1.96, line=dict(color=_GRAY, dash="dot"))
    fig.add_hline(y=-1.96, line=dict(color=_GRAY, dash="dot"))
    fig.update_layout(
        template="plotly_dark", title=title, height=440,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Cumulative sample size",
        yaxis_title="Cumulative Z-score",
    )
    return fig


def group_figure(data: dict[str, Any], title: str) -> go.Figure:
    groups = data.get("groups") or []
    labels = [str(g.get("label")) for g in groups]
    est = [g.get("estimate") for g in groups]
    low = [g.get("ci_low") for g in groups]
    high = [g.get("ci_high") for g in groups]
    log_scale = bool(data.get("log_scale"))
    if _is_ratio(data.get("measure", ""), log_scale):
        disp = [np.exp(e) if e is not None else None for e in est]
        dlo = [np.exp(e) if e is not None else None for e in low]
        dhi = [np.exp(e) if e is not None else None for e in high]
    else:
        disp, dlo, dhi = est, low, high

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=disp, y=list(range(len(labels))), mode="markers", name="Subgroups",
        marker=dict(color=_BLUE, size=10),
        error_x=dict(
            type="data", symmetric=False, color=_BLUE, width=3,
            array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(dhi, disp)],
            arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(disp, dlo)],
        ),
        hovertemplate="%{y}<br>%{x:.3f}<extra></extra>",
    ))
    null = 1.0 if _is_ratio(data.get("measure", ""), log_scale) else 0.0
    fig.add_vline(x=null, line=dict(color=_GRAY, dash="dash"))
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=list(range(len(labels))), ticktext=labels)
    if _is_ratio(data.get("measure", ""), log_scale):
        fig.update_xaxes(type="log")
    fig.update_layout(
        template="plotly_dark", title=title, height=max(30 * max(len(labels), 4) + 120, 260),
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title=MEASURE_LABELS.get(data.get("measure", ""), "Effect"),
        yaxis_title="",
    )
    return fig


# ── tables ──────────────────────────────────────────────────────────────────

def _pooled_table(pooled: dict[str, Any]) -> dict[str, Any]:
    label = MEASURE_LABELS.get(pooled.get("measure", ""), pooled.get("measure", "Effect"))
    rows = [
        ["Studies (k)", str(pooled.get("k", "—"))],
        [f"Pooled {label}", _fx(pooled.get("display"))],
        [f"{_fx(pooled.get('conf_level') or 95, 0)}% CI", _fci(pooled.get("display_ci_low"), pooled.get("display_ci_high"))],
        ["Z", _fx(pooled.get("z"), 2)],
        ["p", _fp(pooled.get("p"))],
        ["Model", f"{pooled.get('model', '')} ({pooled.get('method', '')})"],
    ]
    if pooled.get("pi_low") is not None or pooled.get("display_pi_low") is not None:
        rows.append([
            "Prediction interval",
            _fci(pooled.get("display_pi_low"), pooled.get("display_pi_high")),
        ])
    return table("Overall effect", [
        {"name": "Quantity", "type": "str"},
        {"name": "Value", "type": "str"},
    ], rows)


def _per_study_table(pooled: dict[str, Any]) -> dict[str, Any]:
    ps = pooled.get("per_study") or {}
    names = [str(s) for s in ps.get("studies", [])]
    rows = []
    for i, name in enumerate(names):
        rows.append([
            name,
            _fx(ps.get("display", [None] * len(names))[i]),
            _fci(ps.get("display_ci_low", [None] * len(names))[i], ps.get("display_ci_high", [None] * len(names))[i]),
            _fx(ps.get("weight_pct", [None] * len(names))[i], 1),
        ])
    return table("Study-level effects", [
        {"name": "Study", "type": "str"},
        {"name": "Estimate", "type": "float", "format": ".3f"},
        {"name": "95% CI", "type": "str"},
        {"name": "Weight %", "type": "float", "format": ".1f"},
    ], rows)


def _heterogeneity_table(res: dict[str, Any]) -> dict[str, Any]:
    rows = [
        ["Cochran's Q", _fx(res.get("Q")), str(_fx(res.get("Q_df"), 0)) if res.get("Q_df") is not None else "—", _fp(res.get("Q_p"))],
        ["I²", f"{_fx(res.get('I2'), 1)}%", "", ""],
        ["H²", _fx(res.get("H2")), "", ""],
        ["τ²", _fx(res.get("tau2"), 4), "", ""],
        ["τ", _fx(res.get("tau"), 4), "", ""],
    ]
    return table("Heterogeneity", [
        {"name": "Statistic", "type": "str"},
        {"name": "Estimate", "type": "str"},
        {"name": "df", "type": "str"},
        {"name": "p", "type": "str"},
    ], rows)


# ── assembly ────────────────────────────────────────────────────────────────

def assemble(analysis: str, r: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Build a result-contract payload from an R action result."""
    title = request.get("title") or "Meta-analysis"
    blocks: list[dict[str, Any]] = []
    steps: list[dict[str, Any]] = []
    citations = [CITATIONS["metafor"]]
    if analysis in ("pool", "heterogeneity"):
        citations.append(CITATIONS["i2"])
    if (request.get("method") or "").upper() == "DL":
        citations.append(CITATIONS["dl"])
    if request.get("knha"):
        citations.append(CITATIONS["knha"])

    if analysis == "pool":
        blocks.append(figure("Forest plot", forest_figure(r, "Forest plot")))
        blocks.append(_pooled_table(r))
        blocks.append(_heterogeneity_table(r))
        blocks.append(_per_study_table(r))
        steps = _pool_steps(r, request)
    elif analysis == "heterogeneity":
        blocks.append(_heterogeneity_table(r))
        blocks.append(_pooled_table(r))
    elif analysis == "subgroup":
        blocks.append(figure("Subgroup estimates", group_figure(r, "Subgroup estimates")))
        rows = [[str(g.get("label")), str(g.get("k")), _fx(g.get("estimate")), _fci(g.get("ci_low"), g.get("ci_high")), _fp(g.get("p"))] for g in r.get("groups", [])]
        blocks.append(table("Subgroup results", [
            {"name": "Subgroup", "type": "str"},
            {"name": "k", "type": "str"},
            {"name": "Estimate", "type": "float", "format": ".3f"},
            {"name": "95% CI", "type": "str"},
            {"name": "p", "type": "str"},
        ], rows))
        blocks.append(info(f"Test for subgroup differences: QM = {_fx(r.get('QM'), 2)}, df = {_fx(r.get('QM_df'), 0)}, {_fp(r.get('QM_p'))}"))
    elif analysis == "metareg":
        rows = [[c.get("term"), _fx(c.get("estimate"), 4), _fx(c.get("se"), 4), _fx(c.get("z"), 2), _fp(c.get("p")), _fci(c.get("ci_low"), c.get("ci_high"), 4)] for c in r.get("coefficients", [])]
        blocks.append(table("Meta-regression coefficients", [
            {"name": "Term", "type": "str"},
            {"name": "Estimate", "type": "float", "format": ".4f"},
            {"name": "SE", "type": "float", "format": ".4f"},
            {"name": "z", "type": "float", "format": ".2f"},
            {"name": "p", "type": "str"},
            {"name": "95% CI", "type": "str"},
        ], rows))
        blocks.append(info(f"R² = {_fx(r.get('R2'), 1)}% · QM = {_fx(r.get('QM'), 2)}, {_fp(r.get('QM_p'))} · τ² = {_fx(r.get('tau2'), 4)}"))
    elif analysis == "bias":
        blocks.append(figure("Funnel plot", funnel_figure(r, "Funnel plot")))
        if r.get("egger"):
            e = r["egger"]
            blocks.append(info(f"Egger's test: z = {_fx(e.get('z'), 2)}, {_fp(e.get('p'))} (intercept {_fx(e.get('estimate'), 3)})"))
        if r.get("begg"):
            b = r["begg"]
            blocks.append(info(f"Begg's rank test: τ = {_fx(b.get('tau'), 3)}, {_fp(b.get('p'))}"))
        if r.get("trimfill"):
            t = r["trimfill"]
            blocks.append(table("Trim-and-fill", [
                {"name": "Quantity", "type": "str"},
                {"name": "Value", "type": "str"},
            ], [
                ["Imputed studies", str(t.get("k0", 0))],
                ["Adjusted estimate", _fx(t.get("estimate"))],
                ["95% CI", _fci(t.get("ci_low"), t.get("ci_high"))],
                ["p", _fp(t.get("p"))],
            ]))
        citations += [CITATIONS["egger"], CITATIONS["begg"], CITATIONS["trimfill"]]
    elif analysis == "sensitivity":
        blocks.append(figure("Leave-one-out", loo_figure(r, "Leave-one-out")))
        blocks.append(figure("Cumulative meta-analysis", cumulative_figure(r, "Cumulative meta-analysis")))
    elif analysis == "tsa":
        blocks.append(figure("Trial sequential analysis", tsa_figure(r, "Trial sequential analysis")))
        blocks.append(table("Information size", [
            {"name": "Quantity", "type": "str"},
            {"name": "Value", "type": "str"},
        ], [
            ["Required information", _fx(r.get("required_information"), 1)],
            ["Required studies (approx.)", str(r.get("required_studies", "—"))],
            ["Alpha", _fx(r.get("alpha"), 3)],
            ["Power", _fx(r.get("power"), 2)],
        ]))
        blocks.append(warning(
            "The monitoring boundaries use an O'Brien-Fleming approximation. "
            "Formal trial sequential analysis should be confirmed with dedicated software."
        ))
        citations.append(CITATIONS["tsa"])

    return result(
        f"meta_{analysis}",
        title,
        blocks,
        citations=citations,
        steps=steps,
    )


def _pool_steps(r: dict[str, Any], request: dict[str, Any]) -> list[dict[str, Any]]:
    measure = r.get("measure", "GEN")
    label = MEASURE_LABELS.get(measure, measure)
    steps = [
        step(1, "Compute study-level effects", f"\\text{{{label}}}_i \\;\\text{{and}}\\; v_i", subresult=f"k = {r.get('k', '—')} studies"),
        step(2, "Inverse-variance weights", "w_i = 1 / v_i", subresult="See study-level table"),
        step(3, "Pool effect", "\\hat{\\mu} = \\frac{\\sum w_i y_i}{\\sum w_i}", subresult=f"{_fx(r.get('display'))} ({_fci(r.get('display_ci_low'), r.get('display_ci_high'))})"),
        step(4, "Heterogeneity", "Q = \\sum w_i (y_i - \\hat{\\mu})^2", subresult=f"Q = {_fx(r.get('Q'), 2)}, I² = {_fx(r.get('I2'), 1)}%, τ² = {_fx(r.get('tau2'), 4)}"),
    ]
    return steps

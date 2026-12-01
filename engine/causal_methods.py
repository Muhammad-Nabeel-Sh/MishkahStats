"""Causal-inference result assembly and Plotly figures.

Maps raw R payloads from ``engine/r_scripts/causal.R`` into the result contract.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from meta_methods import _fci, _fp, _fx
from results import figure, info, result, table, warning
from survival_methods import _coef_figure, _coef_table

ACTION_TITLES = {
    "ps_match": "Propensity-Score Matching",
    "ps_weight": "Propensity-Score Weighting",
    "aipw": "Doubly-Robust AIPW",
    "mediation": "Causal Mediation",
    "did": "Difference-in-Differences",
    "dag": "Causal DAG (Adjustment Sets)",
}

CITATIONS = {
    "matchit": "Ho DE, Imai K, King G, Stuart EA. MatchIt: Nonparametric preprocessing for parametric causal inference. J Stat Softw. 2011;42(8):1-28.",
    "weightit": "Greifer N. WeightIt: Weighting for covariate balance in observational studies. R package.",
    "cobalt": "Greifer N. cobalt: Covariate balance tables and plots. R package.",
    "mediation": "Tingley D, Yamamoto T, Hirose K, Keele L, Imai K. mediation: R package for causal mediation analysis. J Stat Softw. 2014;59(5):1-38.",
    "causalweight": "Huber M. causalweight: Causal inference based on inverse probability weighting. R package.",
    "dagitty": "Textor J, van der Zander B, Gilthorpe MS, Liskiewicz M, Ellison GT. Robust causal inference using directed acyclic graphs. Int J Epidemiol. 2016;45(6):1887-1894.",
    "estimatr": "Blair G, Cooper J, Coppock A, Humphreys M, Sonnet L. estimatr: Fast estimators for design-based inference. R package.",
}


def _coef_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"term": r.get("term"), "estimate": r.get("estimate"), "se": r.get("se"),
             "z": r.get("t", r.get("z")),
             "p": r.get("p"), "ci_low": r.get("ci_low"), "ci_high": r.get("ci_high")}
            for r in rows]


def _love_plot(rows: list[dict[str, Any]], title: str) -> go.Figure:
    covs = [str(r.get("covariate")) for r in rows]
    before = [r.get("smd_before") for r in rows]
    after = [r.get("smd_after") for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=before, y=covs, mode="markers", name="Before",
        marker=dict(color="#E45756", size=9, symbol="circle"),
        hovertemplate="%{y} (before): %{x:.3f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=after, y=covs, mode="markers", name="After",
        marker=dict(color="#4C78A8", size=9, symbol="diamond"),
        hovertemplate="%{y} (after): %{x:.3f}<extra></extra>",
    ))
    for x in (0.1, -0.1):
        fig.add_vline(x=x, line=dict(color="rgba(150,150,150,0.6)", dash="dash"))
    fig.add_vline(x=0, line=dict(color="rgba(150,150,150,0.3)"))
    fig.update_layout(
        template="plotly_dark", title=title, height=max(28 * max(len(covs), 3) + 120, 260),
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_title="Standardized mean difference", yaxis_title="",
    )
    return fig


def _balance_table(rows: list[dict[str, Any]]) -> dict[str, Any]:
    data = [[str(r.get("covariate")), _fx(r.get("smd_before"), 3),
             _fx(r.get("smd_after"), 3),
             _fx(r.get("vr_before"), 2), _fx(r.get("vr_after"), 2)] for r in rows]
    return table("Covariate balance", [
        {"name": "Covariate", "type": "str"},
        {"name": "SMD before", "type": "float", "format": ".3f"},
        {"name": "SMD after", "type": "float", "format": ".3f"},
        {"name": "VR before", "type": "float", "format": ".2f"},
        {"name": "VR after", "type": "float", "format": ".2f"},
    ], data, footnote="SMD < 0.1 indicates good balance; VR near 1 is ideal.")


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    title = params.get("title") or ACTION_TITLES.get(action, f"R: {action}")
    blocks: list[dict[str, Any]] = []
    citations: list[str] = []

    if action in ("ps_match", "ps_weight"):
        if r.get("balance"):
            blocks.append(figure("Love plot (balance)", _love_plot(r["balance"], "Covariate balance")))
            blocks.append(_balance_table(r["balance"]))
        coefs = _coef_rows(r.get("coefficients", []))
        if coefs:
            blocks.append(figure("Treatment effect", _coef_figure(coefs, "Treatment effect")))
            blocks.append(_coef_table(coefs, "Treatment effect", stat="t"))
        if action == "ps_match":
            blocks.append(info(f"{r.get('method')} matching · estimand {r.get('estimand')} · "
                               f"{r.get('n_matched')} of {r.get('n_total')} units matched."))
            citations = [CITATIONS["matchit"], CITATIONS["cobalt"], CITATIONS["estimatr"]]
        else:
            blocks.append(info(f"{r.get('estimand')} weighting ({r.get('method')}) · "
                               f"n = {r.get('n')} · effective sample size ≈ {_fx(r.get('ess'), 1)}."))
            citations = [CITATIONS["weightit"], CITATIONS["cobalt"], CITATIONS["estimatr"]]

    elif action == "aipw":
        rows = [
            ["ATE", _fx(r.get("ate"), 4)],
            ["SE", _fx(r.get("se"), 4)],
            ["95% CI", _fci(r.get("ci_low"), r.get("ci_high"), 4)],
            ["z", _fx(r.get("z"), 3)],
            ["p", _fp(r.get("p"))],
        ]
        blocks.append(table("Doubly-robust ATE (AIPW)", [
            {"name": "Quantity", "type": "str"},
            {"name": "Value", "type": "str"},
        ], rows, footnote=f"{r.get('outcome_type')} outcome · n = {r.get('n')} · "
                          f"propensity trimmed at {r.get('trim')}."))
        blocks.append(info("AIPW is consistent if either the propensity or the outcome model is "
                           "correctly specified (doubly robust)."))
        citations = [CITATIONS["causalweight"]]

    elif action == "mediation":
        sims = max(int(r.get("boot") or 1000), 1)

        def _mp(pv):
            # mediation's p is 2·min(share of draws above 0, share below 0): 0 only says p < 2/sims.
            try:
                return f"< {2 / sims:.2g}" if float(pv) == 0 else _fp(pv)
            except (TypeError, ValueError):
                return _fp(pv)

        data = [[str(e.get("effect")), _fx(e.get("estimate"), 4),
                 _fci(e.get("ci_low"), e.get("ci_high"), 4), _mp(e.get("p"))]
                for e in r.get("effects", [])]
        blocks.append(table("Causal mediation effects", [
            {"name": "Effect", "type": "str"},
            {"name": "Estimate", "type": "float", "format": ".4f"},
            {"name": "95% CI", "type": "str"},
            {"name": "p", "type": "str"},
        ], data, footnote=f"n = {r.get('n')} · bootstrap = {r.get('boot')}."))
        citations = [CITATIONS["mediation"]]

    elif action == "did":
        coefs = _coef_rows(r.get("coefficients", []))
        if coefs:
            blocks.append(_coef_table(coefs, "DiD regression", stat="t"))
        dp = _fp(r.get("did_p"))
        blocks.append(info(f"Difference-in-differences estimate = {_fx(r.get('did_estimate'), 4)} "
                           f"({r.get('did_term')}), {dp if str(dp).startswith('p') else 'p = ' + str(dp)}."))
        citations = [CITATIONS["estimatr"]]

    elif action == "dag":
        for i, s in enumerate(r.get("adjustment_sets", []), start=1):
            vals = ", ".join(str(x) for x in s) or "(empty set — no adjustment needed)"
            blocks.append(info(f"Minimal adjustment set {i}: {vals}"))
        if not r.get("adjustment_sets"):
            blocks.append(warning("No adjustment set exists: the effect is not identifiable by covariate "
                                  "adjustment in this DAG."))
        if r.get("paths"):
            blocks.append(info("Open paths (unadjusted): " + "; ".join(str(p) for p in r["paths"])))
        if r.get("closed_paths"):
            blocks.append(info("Paths already blocked: " + "; ".join(str(p) for p in r["closed_paths"])))
        citations = [CITATIONS["dagitty"]]

    else:
        blocks.append(info(f"R action '{action}' completed."))

    return result(f"r_{action}", title, blocks, citations=citations)


__all__ = ["assemble", "ACTION_TITLES"]

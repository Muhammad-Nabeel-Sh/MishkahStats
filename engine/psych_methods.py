"""Psychometrics / SEM / IRT result assembly and Plotly figures.

Maps raw R payloads from ``engine/r_scripts/psych.R`` into the result contract.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from meta_methods import _fp, _fx
from results import figure, info, result, table

ACTION_TITLES = {
    "efa": "Exploratory Factor Analysis",
    "reliability": "Reliability (McDonald's ω / Cronbach's α)",
    "item_analysis": "Item Analysis",
    "cfa": "Confirmatory Factor Analysis",
    "sem": "Structural Equation Model",
    "growth": "Latent Growth Curve Model",
    "irt": "Item Response Theory",
    "dif": "Differential Item Functioning",
}

CITATIONS = {
    "psych": "Revelle W. psych: Procedures for psychological, psychometric, and personality research. R package.",
    "lavaan": "Rosseel Y. lavaan: An R package for structural equation modeling. J Stat Softw. 2012;48(2):1-36.",
    "semTools": "Jorgensen TD, et al. semTools: Useful tools for structural equation modeling. R package.",
    "mirt": "Chalmers RP. mirt: A multidimensional item response theory package for the R environment. J Stat Softw. 2012;48(6):1-29.",
    "difr": "Magis D, Beland S, Tuerlinckx F, De Boeck P. A general framework and an R package for the detection of dichotomous DIF. Behav Res Methods. 2010;42(3):847-862.",
    "growth": "Rosseel Y. lavaan: An R package for structural equation modeling. J Stat Softw. 2012;48(2):1-36.",
}


def _loadings_heatmap(r: dict[str, Any], title: str) -> go.Figure:
    rows = r.get("loadings", [])
    factors = [str(f) for f in r.get("factors", [])]
    items = [str(x.get("item")) for x in rows]
    z = [[x.get(f) for f in factors] for x in rows]
    fig = go.Figure(go.Heatmap(
        z=z, x=factors, y=items, colorscale="RdBu", zmid=0,
        hovertemplate="%{y} · %{x}: %{z:.3f}<extra></extra>",
    ))
    fig.update_layout(
        template="plotly_dark", title=title, height=max(30 * max(len(items), 4) + 120, 260),
        margin=dict(l=10, r=10, t=40, b=10), xaxis_title="Factor", yaxis_title="",
    )
    return fig


def _fit_table(r: dict[str, Any]) -> dict[str, Any]:
    f = r.get("fit", {})
    names = ["chisq", "df", "pvalue", "cfi", "tli", "rmsea", "srmr", "aic", "bic"]
    rows = []
    for n in names:
        if n not in f:
            continue
        v = f[n]
        if n in ("df",):
            rows.append([n, _fx(v, 0)])
        elif n in ("aic", "bic", "chisq"):
            rows.append([n, _fx(v, 2)])
        else:
            rows.append([n, _fx(v, 4)])
    return table("Model fit", [
        {"name": "Measure", "type": "str"},
        {"name": "Value", "type": "str"},
    ], rows, footnote="lavaan fit measures; CFI/TLI ≥ .95 and RMSEA/SRMR ≤ .08 suggest good fit.")


def _param_table(r: dict[str, Any]) -> dict[str, Any]:
    rows = r.get("parameters", [])
    data = [[
        f"{p.get('lhs')} {p.get('op')} {p.get('rhs')}",
        _fx(p.get("est"), 4), _fx(p.get("se"), 4),
        _fx(p.get("z"), 2), _fp(p.get("p")), _fx(p.get("std"), 3),
    ] for p in rows]
    return table("Parameters", [
        {"name": "Parameter", "type": "str"},
        {"name": "Estimate", "type": "float", "format": ".4f"},
        {"name": "SE", "type": "float", "format": ".4f"},
        {"name": "z", "type": "float", "format": ".2f"},
        {"name": "p", "type": "str"},
        {"name": "Std.", "type": "float", "format": ".3f"},
    ], data)


def _dif_figure(r: dict[str, Any]) -> go.Figure:
    rows = r.get("items", [])
    labels = [str(x.get("item")) for x in rows]
    pvals = [x.get("p") for x in rows]
    colors = ["#E45756" if (p is not None and p < 0.05) else "#4C78A8" for p in pvals]
    fig = go.Figure(go.Bar(x=pvals, y=labels, orientation="h", marker_color=colors,
                           hovertemplate="%{y}: p=%{x:.4f}<extra></extra>"))
    fig.add_vline(x=0.05, line=dict(color="rgba(240,192,74,0.8)", dash="dash"))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        template="plotly_dark", title="DIF p-values by item",
        height=max(28 * max(len(labels), 3) + 120, 240),
        margin=dict(l=10, r=10, t=40, b=10), xaxis_title="p-value", yaxis_title="",
    )
    return fig


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    title = params.get("title") or ACTION_TITLES.get(action, f"R: {action}")
    blocks: list[dict[str, Any]] = []
    citations = [CITATIONS["psych"]]

    if action == "efa":
        if r.get("loadings"):
            facs = [str(f) for f in (r.get("factors") or [])]
            h2 = r.get("communality") or []
            h2 = h2 if isinstance(h2, list) else [h2]
            rows = []
            for i, it in enumerate(r["loadings"]):
                vals = [_fx(it.get(f), 3) for f in facs]
                c = h2[i] if i < len(h2) else None
                rows.append([str(it.get("item"))] + vals + [_fx(c, 3), _fx(1 - c, 3) if c is not None else "—"])
            blocks.append(table("Factor loadings", [{"name": "Item", "type": "str"}]
                                + [{"name": f, "type": "float", "format": ".3f"} for f in facs]
                                + [{"name": "h² (communality)", "type": "float", "format": ".3f"},
                                   {"name": "u² (uniqueness)", "type": "float", "format": ".3f"}], rows,
                                footnote=f"{r.get('fm')} extraction, {r.get('rotation')} rotation · n = {r.get('n')}."))
            var = r.get("variance") or []
            ss = r.get("ss_loadings") or []
            if var:
                var = var if isinstance(var, list) else [var]
                ss = ss if isinstance(ss, list) else [ss]
                cum = 0.0
                vrows = []
                for i, f in enumerate(facs):
                    v = var[i] if i < len(var) else None
                    cum += v or 0.0
                    vrows.append([f, _fx(ss[i] if i < len(ss) else None, 3), _fx(v, 3), _fx(cum, 3)])
                blocks.append(table("Variance explained", [
                    {"name": "Factor", "type": "str"}, {"name": "SS loadings", "type": "float", "format": ".3f"},
                    {"name": "Proportion", "type": "float", "format": ".3f"},
                    {"name": "Cumulative", "type": "float", "format": ".3f"}], vrows))
            blocks.append(figure("Factor loadings", _loadings_heatmap(r, "Factor loadings")))
        if r.get("kmo") is not None:
            blocks.append(info(f"KMO = {_fx(r.get('kmo'), 3)}"
                               + (f" · parallel analysis suggests {r.get('parallel_factors')} factors"
                                  if r.get("parallel_factors") else "")
                               + f" · {r.get('nfactors')} factor(s), {r.get('rotation')} rotation."))
        if r.get("bartlett"):
            b = r["bartlett"]
            blocks.append(info(f"Bartlett's test: χ² = {_fx(b.get('chisq'), 2)}, "
                               f"df = {_fx(b.get('df'), 0)}, {_fp(b.get('p'))}."))

    elif action == "reliability":
        rows = [
            ["McDonald's ω (total)", _fx(r.get("omega_total"), 3)],
            ["McDonald's ω (hierarchical)", _fx(r.get("omega_hierarchical"), 3)],
            ["Cronbach's α", _fx(r.get("alpha"), 3)],
            ["Standardized α", _fx(r.get("std_alpha"), 3)],
        ]
        blocks.append(table("Reliability coefficients", [
            {"name": "Coefficient", "type": "str"},
            {"name": "Value", "type": "float", "format": ".3f"},
        ], rows, footnote=f"{r.get('n_items')} items · n = {r.get('n')}." + (
            " ω hierarchical needs a general factor plus group factors, so it is given "
            "only for two or more factors (usually 3)." if (r.get("nfactors") or 1) < 2 else
            f" ω from a bifactor (Schmid-Leiman) solution with {r.get('nfactors')} group factors."
        )))

    elif action == "item_analysis":
        rows = [[
            str(x.get("item")), _fx(x.get("mean"), 3), _fx(x.get("sd"), 3),
            _fx(x.get("r_drop"), 3), _fx(x.get("alpha_if_deleted"), 3),
        ] for x in r.get("items", [])]
        blocks.append(table("Item statistics", [
            {"name": "Item", "type": "str"},
            {"name": "Mean", "type": "float", "format": ".3f"},
            {"name": "SD", "type": "float", "format": ".3f"},
            {"name": "Item-total r", "type": "float", "format": ".3f"},
            {"name": "α if deleted", "type": "float", "format": ".3f"},
        ], rows, footnote=f"Cronbach's α = {_fx(r.get('raw_alpha'), 3)}."))

    elif action in ("cfa", "sem", "growth"):
        labels = {"cfa": "Confirmatory factor analysis", "sem": "Structural equation model",
                  "growth": "Latent growth curve"}[action]
        blocks.append(_fit_table(r))
        if r.get("parameters"):
            blocks.append(_param_table(r))
        conv = r.get("converged")
        blocks.append(info(f"{labels} · n = {r.get('n')} · "
                           f"converged: {'yes' if conv else 'no'}."))
        citations = [CITATIONS["lavaan"]]

    elif action == "irt":
        cols = [str(c) for c in r.get("columns", [])]
        rows = [[str(x.get("item"))] + [_fx(x.get(c), 3) for c in cols]
                for x in r.get("items", [])]
        header = [{"name": "Item", "type": "str"}] + [
            {"name": c, "type": "float", "format": ".3f"} for c in cols]
        blocks.append(table(f"Item parameters ({r.get('itemtype')})", header, rows))
        if r.get("m2"):
            m = r["m2"]
            blocks.append(info(f"Limited-information fit M2 = {_fx(m.get('stat'), 2)}, "
                               f"df = {_fx(m.get('df'), 0)}, {_fp(m.get('p'))}, "
                               f"RMSEA = {_fx(m.get('rmsea'), 3)}."))
        citations = [CITATIONS["mirt"]]

    elif action == "dif":
        rows = [[str(x.get("item")), _fx(x.get("statistic"), 3),
                 _fx(x.get("effect"), 3), _fp(x.get("p"))]
                for x in r.get("items", [])]
        blocks.append(figure("DIF", _dif_figure(r)))
        blocks.append(table(f"DIF tests ({r.get('method')})", [
            {"name": "Item", "type": "str"},
            {"name": "Statistic", "type": "float", "format": ".3f"},
            {"name": "Effect size", "type": "float", "format": ".3f"},
            {"name": "p", "type": "str"},
        ], rows, footnote=f"Focal group: {r.get('focal')} · "
                          f"{r.get('flagged')} item(s) flagged at p < .05."))
        citations = [CITATIONS["difr"]]

    else:
        blocks.append(info(f"R action '{action}' completed."))

    return result(f"r_{action}", title, blocks, citations=citations)


__all__ = ["assemble", "ACTION_TITLES"]

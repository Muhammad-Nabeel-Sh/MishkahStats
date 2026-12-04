"""Mixed-model / GEE / missing-data result assembly and Plotly figures.

Maps raw R payloads from ``engine/r_scripts/mixed.R`` into the result contract.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from meta_methods import _fci, _fp, _fx
from results import figure, info, result, table, warning
from survival_methods import _coef_figure, _coef_table

ACTION_TITLES = {
    "linear_mixed": "Linear Mixed Model",
    "glmm": "Generalized Linear Mixed Model",
    "mmrm": "Mixed Model for Repeated Measures",
    "gee": "Generalized Estimating Equations (GEE)",
    "ordinal_mixed": "Ordinal Mixed Model",
    "emmeans_compare": "Estimated Marginal Means",
    "mixed_slopes": "Simple Slopes (emtrends)",
    "mixed_influence": "Cluster Influence (Cook's distance)",
    "mixed_diagnostics": "Mixed-Model Diagnostics",
    "missing_patterns": "Missing-Data Patterns",
    "multiple_imputation": "Multiple Imputation (pooled)",
}

CITATIONS = {
    "lme4": "Bates D, Mächler M, Bolker B, Walker S. Fitting linear mixed-effects models using lme4. J Stat Softw. 2015;67(1):1-48.",
    "geepack": "Halekoh U, Højsgaard S, Yan J. The R package geepack for generalized estimating equations. J Stat Softw. 2006;15(2):1-11.",
    "mmrm": "Sabanés Bové D, et al. mmrm: Mixed models for repeated measures. R package (open-source MMRM implementation).",
    "ordinal": "Christensen RHB. ordinal: Regression models for ordinal data. R package.",
    "emmeans": "Lenth RV. emmeans: Estimated marginal means, aka least-squares means. R package.",
    "performance": "Lüdecke D, Ben-Shachar MS, Patil I, Waggoner P, Makowski D. performance. J Open Source Softw. 2021;6(60):3139.",
    "dharma": "Hartig F. DHARMa: Residual diagnostics for hierarchical regression models. R package.",
    "mice": "van Buuren S, Groothuis-Oudshoorn K. mice: Multivariate imputation by chained equations in R. J Stat Softw. 2011;45(3):1-67.",
    "naniar": "Tierney N, Cook D. Expanding tidy data principles to facilitate missing data exploration. J Stat Softw. 2023;105(7):1-31.",
}


def _coef_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize coefficient dicts to the shape _coef_figure/_coef_table expect."""
    out = []
    for r in rows:
        out.append({
            "term": r.get("term"),
            "estimate": r.get("estimate"),
            "se": r.get("se"),
            "statistic": r.get("statistic"),
            # Wald z (or t): estimate / SE. Also turns geepack's squared Wald into a signed z.
            "z": (r["estimate"] / r["se"]) if isinstance(r.get("estimate"), (int, float))
            and isinstance(r.get("se"), (int, float)) and r.get("se") else None,
            "p": r.get("p"),
            "ci_low": r.get("ci_low"),
            "ci_high": r.get("ci_high"),
        })
    return out


def _performance_table(rows: list[dict[str, Any]]) -> dict[str, Any]:
    data = [[str(r.get("metric")), _fx(r.get("value"), 4)] for r in rows]
    return table("Model performance", [
        {"name": "Metric", "type": "str"},
        {"name": "Value", "type": "float", "format": ".4f"},
    ], data)


def _random_table(rows: list[dict[str, Any]]) -> dict[str, Any]:
    data = [[str(r.get("group")), str(r.get("term")), _fx(r.get("estimate"), 4)] for r in rows]
    return table("Random effects (variance components)", [
        {"name": "Group", "type": "str"},
        {"name": "Term", "type": "str"},
        {"name": "Estimate", "type": "float", "format": ".4f"},
    ], data)


def _missing_figure(rows: list[dict[str, Any]]) -> go.Figure:
    names = [str(r.get("variable")) for r in rows]
    pct = [r.get("pct_miss") for r in rows]
    fig = go.Figure(go.Bar(x=pct, y=names, orientation="h", marker_color="#E45756",
                           hovertemplate="%{y}: %{x:.1f}% missing<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        template="plotly_dark", title="Percent missing by variable", height=max(30 * max(len(names), 3) + 120, 240),
        margin=dict(l=10, r=10, t=40, b=10), xaxis_title="% missing", yaxis_title="",
    )
    return fig


def _emmeans_figure(r: dict[str, Any]) -> go.Figure:
    rows = r.get("emmeans", [])
    labels = [str(x.get("level")) for x in rows]
    est = [x.get("estimate") for x in rows]
    lo = [x.get("ci_low") for x in rows]
    hi = [x.get("ci_high") for x in rows]
    fig = go.Figure(go.Scatter(
        x=est, y=list(range(len(labels))), mode="markers",
        marker=dict(color="#4C78A8", size=10),
        error_x=dict(type="data", symmetric=False, color="#4C78A8", width=3,
                     array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(hi, est)],
                     arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(est, lo)]),
        hovertemplate="%{y}<br>%{x:.3f}<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=list(range(len(labels))), ticktext=labels)
    fig.update_layout(
        template="plotly_dark", title="Estimated marginal means", height=max(28 * max(len(labels), 3) + 120, 240),
        margin=dict(l=10, r=10, t=40, b=10), xaxis_title="Estimate", yaxis_title="",
    )
    return fig


def _slopes_figure(r: dict[str, Any]) -> go.Figure:
    rows = r.get("slopes", [])
    labels = [str(x.get("level")) for x in rows]
    est = [x.get("slope") for x in rows]
    lo = [x.get("ci_low") for x in rows]
    hi = [x.get("ci_high") for x in rows]
    fig = go.Figure(go.Scatter(
        x=est, y=list(range(len(labels))), mode="markers",
        marker=dict(color="#54A24B", size=10),
        error_x=dict(type="data", symmetric=False, color="#54A24B", width=3,
                     array=[(h - e) if (h is not None and e is not None) else 0 for h, e in zip(hi, est)],
                     arrayminus=[(e - l) if (l is not None and e is not None) else 0 for e, l in zip(est, lo)]),
        hovertemplate="%{y}<br>slope=%{x:.3f}<extra></extra>",
    ))
    fig.add_vline(x=0, line=dict(color="rgba(150,150,150,0.6)", dash="dash"))
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=list(range(len(labels))), ticktext=labels)
    fig.update_layout(
        template="plotly_dark", title=f"Slopes of {r.get('trend_var')}",
        height=max(28 * max(len(labels), 3) + 120, 240),
        margin=dict(l=10, r=10, t=40, b=10), xaxis_title="Slope", yaxis_title="",
    )
    return fig


def _influence_figure(r: dict[str, Any], top: int = 25) -> go.Figure:
    rows = r.get("groups", [])[:top]
    labels = [str(x.get("cluster")) for x in rows]
    cooks = [x.get("cooks") for x in rows]
    fig = go.Figure(go.Bar(x=cooks, y=labels, orientation="h", marker_color="#E45756",
                           hovertemplate="%{y}: %{x:.4f}<extra></extra>"))
    thr = r.get("threshold")
    if thr is not None:
        fig.add_vline(x=thr, line=dict(color="rgba(240,192,74,0.8)", dash="dash"))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        template="plotly_dark", title="Cluster Cook's distance (top)",
        height=max(28 * max(len(labels), 3) + 120, 240),
        margin=dict(l=10, r=10, t=40, b=10), xaxis_title="Cook's distance", yaxis_title="",
    )
    return fig


_DF_METHODS = {"satterthwaite": "Satterthwaite", "kenward-roger": "Kenward-Roger"}


def _linear_fixed_table(r: dict[str, Any]) -> dict[str, Any]:
    """Fixed effects of a linear mixed model: the shared columns, then the df."""
    stat = "z" if r.get("p_method") == "asymptotic" and not r.get("robust") else "t"
    rows = r.get("fixed", [])
    data = [[
        str(x.get("term")), _fx(x.get("estimate"), 4), _fx(x.get("se"), 4), _fx(x.get("statistic"), 2),
        _fp(x.get("p")), _fci(x.get("ci_low"), x.get("ci_high"), 4), _fx(x.get("df"), 2),
    ] for x in rows]
    return table("Coefficient estimates", [
        {"name": "Term", "type": "str"},
        {"name": "Estimate", "type": "float", "format": ".4f"},
        {"name": "SE", "type": "float", "format": ".4f"},
        {"name": stat, "type": "float", "format": ".2f"},
        {"name": "p", "type": "str"},
        {"name": "95% CI", "type": "str"},
        {"name": "df", "type": "float", "format": ".2f"},
    ], data)


def _type3_table(rows: list[dict[str, Any]], p_method: Any = None) -> dict[str, Any]:
    is_f = any(r.get("test") == "F" for r in rows)
    data = []
    for r in rows:
        row = [str(r.get("term")), _fx(r.get("statistic"), 3), _fx(r.get("df"), 0), _fp(r.get("p"))]
        if is_f:
            row.append(_fx(r.get("den_df"), 2))
        data.append(row)
    columns = [
        {"name": "Effect", "type": "str"},
        {"name": "F" if is_f else "Wald χ²", "type": "float", "format": ".3f"},
        {"name": "df", "type": "float", "format": ".0f"},
        {"name": "p", "type": "str"},
    ]
    if is_f:
        columns.append({"name": "Den df", "type": "float", "format": ".2f"})
        how = f"F tests with {_DF_METHODS.get(str(p_method), p_method)} denominator df"
    else:
        how = "Wald chi-square tests, which ignore uncertainty in the variance components"
    return table("Type III tests of fixed effects", columns, data, footnote=f"Sum-to-zero coding; {how}.")


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    title = params.get("title") or ACTION_TITLES.get(action, f"R: {action}")
    blocks: list[dict[str, Any]] = []
    citations = [CITATIONS["lme4"]]

    if action in ("linear_mixed", "glmm"):
        fixed = _coef_rows(r.get("fixed", []))
        if fixed:
            blocks.append(figure("Fixed effects", _coef_figure(fixed, "Fixed effects")))
            blocks.append(_linear_fixed_table(r) if action == "linear_mixed" else _coef_table(fixed))
        if r.get("type3"):
            blocks.append(_type3_table(r["type3"], r.get("p_method")))
        if r.get("type3_error"):
            blocks.append(warning(f"The Type III tests could not be computed: {r['type3_error']}"))
        if r.get("random"):
            blocks.append(_random_table(r["random"]))
        if r.get("performance"):
            blocks.append(_performance_table(r["performance"]))
        notes = [f"{r.get('model_type')} · n = {r.get('n')}"]
        if r.get("re_terms"):
            notes.append("random terms: " + " + ".join(str(t) for t in r["re_terms"]))
        if r.get("robust"):
            notes.append("cluster-robust SE (CR2) with Satterthwaite-corrected p-values")
        elif action == "linear_mixed" and r.get("p_method"):
            notes.append(f"{r.get('p_method')} p-values")
        if r.get("robust_unavailable"):
            notes.append("cluster-robust SE (CR2) could not be computed, so these are model-based")
        if r.get("zero_inflated"):
            notes.append("zero-inflated")
        blocks.append(info(" · ".join(notes) + "."))
        citations = [CITATIONS["lme4"]]

    elif action == "mmrm":
        rows = _coef_rows(r.get("coefficients", []))
        blocks.append(figure("Fixed effects", _coef_figure(rows, "MMRM fixed effects")))
        blocks.append(_coef_table(rows, "MMRM fixed effects", stat="t"))
        blocks.append(info(f"Covariance structure: {r.get('cov_struct')} · "
                           f"{r.get('subjects')} subjects · n = {r.get('n')}."))
        citations = [CITATIONS["mmrm"]]

    elif action == "mixed_slopes":
        rows = r.get("slopes", [])
        if rows:
            blocks.append(figure("Simple slopes", _slopes_figure(r)))
            data = [[str(x.get("level")), _fx(x.get("slope"), 4), _fx(x.get("se"), 4), _fx(x.get("df"), 1),
                     _fx(x.get("t"), 3), _fp(x.get("p")), _fci(x.get("ci_low"), x.get("ci_high"), 4)] for x in rows]
            msgs = r.get("df_method") or []
            df_note = " ".join(str(m) for m in (msgs if isinstance(msgs, list) else [msgs]))
            blocks.append(table(f"Slopes of {r.get('trend_var')} by {r.get('spec')}", [
                {"name": r.get("spec") or "Level", "type": "str"},
                {"name": "Slope", "type": "float", "format": ".4f"},
                {"name": "SE", "type": "float", "format": ".4f"},
                {"name": "df", "type": "float", "format": ".1f"},
                {"name": "t", "type": "float", "format": ".3f"},
                {"name": "p", "type": "str"},
                {"name": "95% CI", "type": "str"},
            ], data, footnote=(f"Each slope is the change in the outcome per unit of {r.get('trend_var')} within that "
                               f"level, from a model with the {r.get('spec')} × {r.get('trend_var')} interaction "
                               "added so the slopes can differ. The t tests whether a slope is 0. "
                               + (df_note + "." if df_note else "")).strip()))
            pairs = r.get("pairs") or []
            if pairs:
                blocks.append(table("Pairwise Differences in Slopes", [
                    {"name": "Comparison", "type": "str"},
                    {"name": "Difference", "type": "float", "format": ".4f"},
                    {"name": "SE", "type": "float", "format": ".4f"},
                    {"name": "df", "type": "float", "format": ".1f"},
                    {"name": "t", "type": "float", "format": ".3f"},
                    {"name": "p (Holm)", "type": "str"},
                ], [[str(x.get("contrast")), _fx(x.get("estimate"), 4), _fx(x.get("se"), 4), _fx(x.get("df"), 1),
                     _fx(x.get("t"), 3), _fp(x.get("p"))] for x in pairs]))
        citations = [CITATIONS["emmeans"], CITATIONS["lme4"]]

    elif action == "mixed_influence":
        rows = r.get("groups", [])
        if rows:
            blocks.append(figure("Cluster influence", _influence_figure(r)))
            data = [[str(x.get("cluster")), _fx(x.get("cooks"), 4)] for x in rows[:25]]
            blocks.append(table("Most influential clusters", [
                {"name": "Cluster", "type": "str"},
                {"name": "Cook's D", "type": "float", "format": ".4f"},
            ], data, footnote=f"Reference threshold 4/n = {_fx(r.get('threshold'), 4)}."))
        citations = [CITATIONS["lme4"]]

    elif action == "gee":
        rows = _coef_rows(r.get("coefficients", []))
        blocks.append(figure("GEE coefficients", _coef_figure(rows, "GEE coefficients")))
        blocks.append(_coef_table(rows, "GEE coefficients"))
        blocks.append(info(f"{r.get('family')} · {r.get('corstr')} working correlation · "
                           f"{r.get('clusters')} clusters · n = {r.get('n')}."))
        citations = [CITATIONS["geepack"]]

    elif action == "ordinal_mixed":
        rows = _coef_rows(r.get("coefficients", []))
        blocks.append(figure("Ordinal model coefficients", _coef_figure(rows, "Ordinal model coefficients")))
        blocks.append(_coef_table(rows, "Ordinal model coefficients"))
        blocks.append(info(f"Cumulative link mixed model ({r.get('link')} link) · n = {r.get('n')}."))
        citations = [CITATIONS["ordinal"]]

    elif action == "emmeans_compare":
        rows = r.get("emmeans", [])
        if rows:
            blocks.append(figure("Estimated marginal means", _emmeans_figure(r)))
            data = [[str(x.get("level")), _fx(x.get("estimate"), 4),
                     _fci(x.get("ci_low"), x.get("ci_high"), 4)] for x in rows]
            blocks.append(table(f"Estimated marginal means ({r.get('spec')})", [
                {"name": "Level", "type": "str"},
                {"name": "Estimate", "type": "float", "format": ".4f"},
                {"name": "95% CI", "type": "str"},
            ], data))
        ctr = r.get("contrasts", [])
        if ctr:
            data = [[str(x.get("contrast")), _fx(x.get("estimate"), 4),
                     _fx(x.get("statistic"), 2), _fp(x.get("p"))] for x in ctr]
            title = "Contrasts" if not r.get("by") else f"Contrasts by {r.get('by')}"
            blocks.append(table(f"{title} ({r.get('contrast')})", [
                {"name": "Contrast", "type": "str"},
                {"name": "Estimate", "type": "float", "format": ".4f"},
                {"name": "t/z", "type": "float", "format": ".2f"},
                {"name": "p", "type": "str"},
            ], data))
        citations = [CITATIONS["emmeans"], CITATIONS["lme4"]]

    elif action == "mixed_diagnostics":
        if r.get("performance"):
            blocks.append(_performance_table(r["performance"]))
        sing = r.get("singular")
        if sing is not None:
            blocks.append(info(f"Singular fit: {'yes' if sing else 'no'}."))
        dh = r.get("dharma", [])
        if dh:
            data = [[str(t.get("test")), _fx(t.get("statistic"), 3), _fp(t.get("p"))] for t in dh]
            blocks.append(table("DHARMa residual tests", [
                {"name": "Test", "type": "str"},
                {"name": "Statistic", "type": "float", "format": ".3f"},
                {"name": "p", "type": "str"},
            ], data, footnote="Simulated-residual diagnostics for hierarchical models."))
        citations = [CITATIONS["performance"], CITATIONS["dharma"]]

    elif action == "missing_patterns":
        rows = r.get("variables", [])
        if rows:
            blocks.append(figure("Missingness", _missing_figure(rows)))
            data = [[str(x.get("variable")), str(x.get("n_miss")), _fx(x.get("pct_miss"), 1)]
                    for x in rows]
            blocks.append(table("Missing values by variable", [
                {"name": "Variable", "type": "str"},
                {"name": "N missing", "type": "str"},
                {"name": "% missing", "type": "float", "format": ".1f"},
            ], data, footnote=f"{r.get('n_complete')} of {r.get('n')} rows complete "
                              f"({_fx(r.get('pct_complete'), 1)}%)."))
        citations = [CITATIONS["naniar"]]

    elif action == "multiple_imputation":
        rows = _coef_rows(r.get("coefficients", []))
        if rows:
            blocks.append(figure("Pooled coefficients", _coef_figure(rows, "Pooled coefficients")))
            blocks.append(_coef_table(rows, "Pooled coefficients (Rubin's rules)", stat="t"))
        blocks.append(info(f"{r.get('model_type')} model · m = {r.get('m')} imputations · "
                           f"n = {r.get('n')} · {r.get('missing_cells')} missing cells imputed."))
        blocks.append(warning("Pooled estimates assume the imputation model is compatible "
                              "with the analysis model; check the fraction of missing information."))
        citations = [CITATIONS["mice"]]

    else:
        blocks.append(info(f"R action '{action}' completed."))

    return result(f"r_{action}", title, blocks, citations=citations)


__all__ = ["assemble", "ACTION_TITLES"]

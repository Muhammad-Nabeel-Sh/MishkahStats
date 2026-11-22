"""Linear Models: the first dialog of the model builder (R-backed).

One dialog for ANOVA, ANCOVA and regression: factors, covariates, interactions,
contrasts, SS type, estimated marginal means with post-hocs and simple effects,
hierarchical blocks and save-back. See ``engine/r_scripts/model_spec.R`` and
``linear_model.R``; registered through ``r_registry_extra``.
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from model_missing import MISSING_OPTIONS, listwise_blocks, mi_result
import model_compat
from results import ci, figure, format_p_value, info, num, result, step, table, warning

SS_LABELS = {"1": "Type I (sequential)", "2": "Type II (marginal to higher-order terms)",
             "3": "Type III (each term last; sum-to-zero coding)"}
CONTRASTS = {
    "treatment": "Treatment (first level is the reference)",
    "treatment_last": "Treatment (last level is the reference, as in SPSS)",
    "sum": "Sum / deviation (each level vs the grand mean)",
    "simple": "Simple (each level vs the first; intercept at the grand mean)",
    "simple_last": "Simple, last reference (SPSS SIMPLE)",
    "helmert": "Helmert (each level vs the mean of later levels)",
    "difference": "Difference (each level vs the mean of earlier levels)",
    "repeated": "Repeated (each level vs the next)",
    "polynomial": "Polynomial (ordered, equally spaced levels)",
}
ADJUST = {
    "tukey": "Tukey HSD", "bonferroni": "Bonferroni", "holm": "Holm", "sidak": "Šidák",
    "scheffe": "Scheffé", "fdr": "Benjamini–Hochberg (FDR)", "none": "None (unadjusted)",
    "skip": "No pairwise comparisons",
}
ROBUST = {"none": "Ordinary", "HC3": "HC3 (recommended)", "HC4": "HC4 (high-leverage points)",
          "HC2": "HC2", "HC1": "HC1 (Stata's robust)", "HC0": "HC0 (White)"}
SAVED = {
    "fitted": ("PRE", "Fitted values"),
    "residuals": ("RES", "Residuals"),
    "standardized": ("ZRE", "Standardized residuals (residual / σ̂)"),
    "studentized": ("SRE", "Studentized residuals"),
    "deleted": ("SDR", "Deleted (externally) studentized residuals"),
    "leverage": ("HAT", "Leverage (hat values)"),
    "cooks": ("COO", "Cook's distance"),
}
_F2 = {"type": "float", "format": ".3f"}
_G = {"type": "float", "format": ".5g"}


def _lst(r: dict | None, key: str) -> list:
    """A result vector as a list (jsonlite sends length-1 vectors as scalars)."""
    v = (r or {}).get(key)
    if v is None:
        return []
    return list(v) if isinstance(v, list) else [v]


def _anova_block(r: dict, level_pct: str) -> dict:
    a = r["anova"]
    terms = _lst(a, "term")
    rows: list[list[Any]] = []
    with_intercept = r.get("intercept") is not False
    if r.get("model_df"):
        rows.append([("Corrected model" if with_intercept else "Model"), r.get("model_ss"), r.get("model_df"),
                     (r.get("model_ss") or 0) / r["model_df"], r.get("f"), format_p_value(r.get("model_p")),
                     None, None, ""])
    for i, term in enumerate(terms):
        eta, omega = _lst(a, "eta")[i], _lst(a, "omega")[i]
        rows.append([term, _lst(a, "ss")[i], _lst(a, "df")[i], _lst(a, "ms")[i], _lst(a, "f")[i],
                     format_p_value(_lst(a, "p")[i]), eta, omega,
                     ci(_lst(a, "eta_low")[i], _lst(a, "eta_high")[i], ".3f") if eta is not None else ""])
    error_df = r.get("error_df")
    rows.append(["Error", r.get("error_ss"), error_df, r["error_ss"] / error_df, None, "", None, None, ""])
    rows.append([("Corrected total" if with_intercept else "Total (uncorrected)"), r.get("total_ss"),
                 (r.get("model_df") or 0) + error_df, None, None, "", None, None, ""])
    foot = (f"{SS_LABELS[str(r.get('ss_type'))]} sums of squares. "
            f"The interval is the {level_pct} CI of partial η², the level that matches the F test (Steiger 2004).")
    return table(
        "Tests of Model Effects",
        [{"name": "Source", "type": "str"}, {"name": "SS", **_G}, {"name": "df", "type": "int"},
         {"name": "MS", **_G}, {"name": "F", **_F2}, {"name": "p", "type": "str"},
         {"name": "Partial η²", **_F2}, {"name": "Partial ω²", **_F2}, {"name": f"{level_pct} CI (η²)", "type": "str"}],
        rows, footnote=foot)


def coding_note(r: dict) -> str:
    """'Factor coding: ...' naming each factor's coding when they differ."""
    default = str(r.get("contrast"))
    coding = r.get("coding") or {}
    factors, codings = _lst(coding, "factor"), [str(c) for c in _lst(coding, "coding")]
    if factors and any(c != default for c in codings):
        return "Factor coding: " + "; ".join(f"{f}: {CONTRASTS.get(c, c)}" for f, c in zip(factors, codings)) + "."
    return f"Factor coding: {CONTRASTS.get(default, default)}."


PLANNED_ADJUST = {"none": "None (planned, unadjusted)", "holm": "Holm", "bonferroni": "Bonferroni",
                  "sidak": "Šidák", "fdr": "Benjamini–Hochberg (FDR)"}

CODING_OPTIONS = [
    {"name": "factor_coding", "label": "Coding for particular factors (overrides the coding above)", "kind": "text",
     "placeholder": "E.g. Dose = polynomial; Group = helmert"},
    {"name": "planned", "label": "Planned contrasts, one per line (weights for the levels in order)",
     "kind": "text", "multiline": True, "rows": 3,
     "placeholder": "Drug vs placebo = Group: -2 1 1\nGroup: 0 -1 1\nA:B: 1 -1 -1 1 (cells)"},
    {"name": "planned_adjust", "label": "Adjustment for planned contrasts", "kind": "select", "default": "none",
     "options": [{"value": k, "label": v} for k, v in PLANNED_ADJUST.items()]},
]


def _finite(x: Any) -> bool:
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


def planned_blocks(r: dict, level: str, ratio_label: str | None = None) -> list[dict]:
    """Tables of planned contrasts (weighted sums of marginal means); z when the df are infinite."""
    blocks: list[dict] = []
    for g in r.get("planned") or []:
        stat = "t" if any(_finite(x) for x in _lst(g, "df")) else "z"
        labels = _lst(g, "label")
        cells = ", ".join(map(str, _lst(g, "cells")))
        has_ratio = ratio_label and _lst(g, "ratio")
        columns = [{"name": "Contrast", "type": "str"}, {"name": "Weights", "type": "str"},
                   {"name": "Estimate", "type": "float", "format": ".5g"}, {"name": "SE", "type": "float", "format": ".5g"}]
        if stat == "t":
            columns.append({"name": "df", "type": "float", "format": ".4g"})
        columns += [{"name": stat, "type": "float", "format": ".3f"}, {"name": "p", "type": "str"},
                    {"name": f"{level} CI", "type": "str"}]
        if has_ratio:
            columns += [{"name": ratio_label, "type": "float", "format": ".5g"},
                        {"name": f"{ratio_label} {level} CI", "type": "str"}]
        rows = []
        for i, label in enumerate(labels):
            row = [label, _lst(g, "weights")[i], _lst(g, "estimate")[i], _lst(g, "se")[i]]
            if stat == "t":
                row.append(_lst(g, "df")[i])
            row += [_lst(g, "stat")[i], format_p_value(_lst(g, "p")[i]), ci(_lst(g, "low")[i], _lst(g, "high")[i], ".4f")]
            if has_ratio:
                row += [_lst(g, "ratio")[i], ci(_lst(g, "ratio_low")[i], _lst(g, "ratio_high")[i], ".4f")]
            rows.append(row)
        notes = [f"Weights apply to: {cells}.",
                 "Each contrast is a weighted sum of estimated marginal means (other factors averaged with equal weights)."]
        if len(labels) > 1:
            notes.append("The contrasts are orthogonal." if g.get("orthogonal") else
                         "The contrasts are not orthogonal, so they overlap in what they test.")
        adjust = str(g.get("adjust") or "none")
        notes.append("p and CI unadjusted for multiple contrasts." if adjust == "none" else
                     f"p adjusted by {PLANNED_ADJUST.get(adjust, adjust)}.")
        welch = g.get("welch")
        blocks.append(table(f"Planned Contrasts: {g.get('factor')}" + (" (assuming equal variances)" if welch else ""),
                            columns, rows, footnote=" ".join(notes)))
        if welch:
            blocks.append(table(
                f"Planned Contrasts: {g.get('factor')} (not assuming equal variances)",
                [{"name": "Contrast", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".5g"},
                 {"name": "SE", "type": "float", "format": ".5g"}, {"name": "df", "type": "float", "format": ".4g"},
                 {"name": "t", "type": "float", "format": ".3f"}, {"name": "p", "type": "str"},
                 {"name": f"{level} CI", "type": "str"}],
                [[labels[i], w.get("estimate"), w.get("se"), w.get("df"), w.get("t"), format_p_value(w.get("p")),
                  ci(w.get("low"), w.get("high"), ".4f")] for i, w in enumerate(welch)],
                footnote="Each group's own variance, with Welch–Satterthwaite df (SPSS ONEWAY's second row). "
                         "Unadjusted for multiple contrasts."))
    return blocks


def _coefficient_block(r: dict, level: str) -> dict:
    c = r["coefficients"]
    terms = _lst(c, "term")
    robust = str(r.get("robust") or "none")
    # A single all-missing value arrives as null, not as [null].
    betas, partial, semi = ((_lst(c, k) or [None] * len(terms)) for k in ("beta", "partial", "semipartial"))
    rows = [[terms[i], _lst(c, "b")[i], _lst(c, "se")[i], betas[i], _lst(c, "t")[i], format_p_value(_lst(c, "p")[i]),
             ci(_lst(c, "low")[i], _lst(c, "high")[i], ".4f"), partial[i], semi[i]]
            for i in range(len(terms))]
    notes = [f"{coding_note(r)}"]
    if robust != "none":
        notes.append(f"{robust} heteroscedasticity-consistent SEs; the tests of model effects above are not robust.")
    notes.append("β = B × SD(x) / SD(y), one per design column.")
    aliased = _lst(c, "aliased")
    if aliased:
        notes.append(f"Not estimable (aliased): {', '.join(map(str, aliased))}.")
    return table(
        "Coefficients",
        [{"name": "Term", "type": "str"}, {"name": "B", **_G}, {"name": "SE", **_G}, {"name": "β", **_F2},
         {"name": "t", **_F2}, {"name": "p", "type": "str"}, {"name": f"{level} CI", "type": "str"},
         {"name": "Partial r", **_F2}, {"name": "Semipartial r", **_F2}],
        rows, footnote=" ".join(notes))


def _emm_blocks(r: dict, level: str) -> list[dict]:
    blocks: list[dict] = []
    for e in r.get("emmeans") or []:
        factors = [str(x) for x in _lst(e, "main") + _lst(e, "by")]
        levels = e.get("levels") or {}
        cols = [_lst(levels, f) for f in factors]
        means, ses, lows, highs, dfs = (_lst(e, k) for k in ("emmean", "se", "low", "high", "df"))
        rows = [[col[i] for col in cols] + [means[i], ses[i], dfs[i], ci(lows[i], highs[i], ".4f")]
                for i in range(len(means))]
        title = f"Estimated Marginal Means: {e.get('spec')}"
        foot = None
        if r.get("covariates"):
            foot = f"Covariates at their means: {', '.join(map(str, _lst(r, 'covariates')))}."
        blocks.append(table(
            title,
            [{"name": f, "type": "str"} for f in factors]
            + [{"name": "Mean", **_G}, {"name": "SE", **_G}, {"name": "df", "type": "float", "format": ".0f"},
               {"name": f"{level} CI", "type": "str"}],
            rows, footnote=foot))
        fig = _emm_figure(e, factors, cols, means, lows, highs, str(r.get("response")))
        if fig is not None:
            blocks.append(figure(f"Means: {e.get('spec')}", fig))
        simple = e.get("simple")
        if simple:
            blocks.append(table(
                f"Simple Effects of {' × '.join(map(str, _lst(e, 'main')))} within {' × '.join(map(str, _lst(e, 'by')))}",
                [{"name": " × ".join(map(str, _lst(e, "by"))), "type": "str"}, {"name": "df₁", "type": "int"},
                 {"name": "df₂", "type": "int"}, {"name": "F", **_F2}, {"name": "p", "type": "str"}],
                [[_lst(simple, "by")[i], _lst(simple, "df1")[i], _lst(simple, "df2")[i], _lst(simple, "f")[i],
                  format_p_value(_lst(simple, "p")[i])] for i in range(len(_lst(simple, "by")))]))
        pairs = e.get("pairs")
        if pairs:
            contrasts = _lst(pairs, "contrast")
            by = _lst(pairs, "by")
            head = [{"name": "Within", "type": "str"}] if by else []
            rows = [([by[i]] if by else [])
                    + [contrasts[i], _lst(pairs, "estimate")[i], _lst(pairs, "se")[i], _lst(pairs, "t")[i],
                       format_p_value(_lst(pairs, "p")[i]), ci(_lst(pairs, "low")[i], _lst(pairs, "high")[i], ".4f")]
                    for i in range(len(contrasts))]
            blocks.append(table(
                f"Pairwise Comparisons: {e.get('spec')}",
                head + [{"name": "Comparison", "type": "str"}, {"name": "Difference", **_G}, {"name": "SE", **_G},
                        {"name": "t", **_F2}, {"name": "p (adj.)", "type": "str"}, {"name": f"{level} CI", "type": "str"}],
                rows, footnote=str(pairs.get("note") or "") or None))
    return blocks


def _emm_figure(e: dict, factors: list[str], cols: list[list], means: list, lows: list, highs: list,
                response: str) -> go.Figure | None:
    if not means or len(factors) > 2:
        return None
    fig = go.Figure()
    x_col = cols[0]
    groups = cols[1] if len(cols) == 2 else [None] * len(means)
    for g in dict.fromkeys(groups):
        idx = [i for i, v in enumerate(groups) if v == g]
        fig.add_trace(go.Scatter(
            x=[x_col[i] for i in idx], y=[means[i] for i in idx],
            error_y=dict(type="data", symmetric=False,
                         array=[highs[i] - means[i] for i in idx],
                         arrayminus=[means[i] - lows[i] for i in idx]),
            mode="lines+markers", name=str(g) if g is not None else "Mean"))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title=factors[0], xaxis_type="category",
                      yaxis_title=f"Estimated mean of {response}",
                      legend_title_text=factors[1] if len(factors) == 2 else None,
                      showlegend=len(factors) == 2)
    return fig


def _assumption_block(r: dict) -> dict | None:
    a = r.get("assumptions") or {}
    rows: list[list[Any]] = []
    if a.get("levene"):
        l = a["levene"]
        rows.append([f"Equal variances (Levene, centred on the {l.get('center')})", l.get("f"),
                     f"{l.get('df1')}, {l.get('df2')}", format_p_value(l.get("p"))])
    if a.get("bp"):
        rows.append(["Constant variance (Breusch–Pagan)", a["bp"].get("stat"), str(a["bp"].get("df")),
                     format_p_value(a["bp"].get("p"))])
    if a.get("shapiro"):
        rows.append(["Normal residuals (Shapiro–Wilk W)", a["shapiro"].get("w"), "", format_p_value(a["shapiro"].get("p"))])
    if a.get("slopes"):
        s = a["slopes"]
        rows.append(["Equal slopes (factor × covariate terms added)", s.get("f"), f"{s.get('df1')}, {s.get('df2')}",
                     format_p_value(s.get("p"))])
    if not rows:
        return None
    return table(
        "Assumption Checks",
        [{"name": "Check", "type": "str"}, {"name": "Statistic", **_F2}, {"name": "df", "type": "str"},
         {"name": "p", "type": "str"}],
        rows,
        footnote=("Descriptive: read these with the residual plots and the size of the departure. Choosing the "
                  "analysis by pre-test distorts error rates (Zimmerman 2004; Rochon et al. 2012). If variances "
                  "differ, use robust SEs rather than switching tests."))


def _residual_figures(r: dict) -> list[dict]:
    p = r.get("plot") or {}
    fitted, residuals = _lst(p, "fitted"), _lst(p, "residuals")
    if not fitted:
        return []
    suffix = " (evenly spaced sample of 5,000)" if p.get("thinned") else ""
    fig = go.Figure(go.Scattergl(x=fitted, y=residuals, mode="markers", marker=dict(color="#8a7bff", size=6)))
    fig.add_hline(y=0, line_dash="dash", line_color="#ff6b6b")
    fig.update_layout(template="plotly_dark", height=340, xaxis_title="Fitted value", yaxis_title="Residual",
                      title="Residuals vs fitted" + suffix)
    blocks = [figure("Residuals vs fitted", fig)]
    qx, qy = _lst(p, "qq_x"), _lst(p, "qq_y")
    if qx:
        qq = go.Figure(go.Scattergl(x=qx, y=qy, mode="markers", marker=dict(color="#8a7bff", size=6)))
        lim = [min(qx), max(qx)]
        qq.add_trace(go.Scatter(x=lim, y=lim, mode="lines", line=dict(color="#ff6b6b", dash="dash"), showlegend=False))
        qq.update_layout(template="plotly_dark", height=340, xaxis_title="Theoretical quantile",
                         yaxis_title="Studentized residual", title="Normal Q–Q of residuals" + suffix, showlegend=False)
        blocks.append(figure("Normal Q–Q", qq))
    return blocks


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    eta_level = f"{100 * (1 - 2 * alpha):g}%"
    response, formula = str(r.get("response")), str(r.get("formula"))
    n, excluded, total = r.get("n"), r.get("n_excluded") or 0, r.get("n_total")
    if r.get("mi"):
        return mi_result("r_linear_model", f"Linear Model — {response}", f"**{response} ~ {formula}**.", r)
    blocks: list[dict[str, Any]] = []

    blocks.append(info(
        f"**{response} ~ {formula}**{'' if r.get('intercept') is not False else ' (no intercept)'}. "
        f"N used = {n} of {total}; excluded = {excluded} (listwise, missing in a selected variable"
        f"{' or zero weight' if _lst(r, 'weight') else ''})."))
    blocks.extend(listwise_blocks(r))
    if r.get("nesting_warning"):
        blocks.append(warning(str(r["nesting_warning"])))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(warning(f"Selected but not in the model terms: {', '.join(map(str, unused))}. "
                              "Their missing values still exclude cases."))
    if _lst(r, "weight"):
        blocks.append(info(f"Weighted least squares with weights from {_lst(r, 'weight')[0]} "
                           "(analytic weights: inversely proportional to each case's error variance)."))

    d = r.get("descriptives")
    if d:
        factors = [str(f) for f in _lst(r, "factors")]
        cols = [_lst(d.get("levels"), f) for f in factors]
        means = _lst(d, "mean")
        blocks.append(table(
            f"Descriptive Statistics: {response}",
            [{"name": f, "type": "str"} for f in factors]
            + [{"name": "n", "type": "int"}, {"name": "Mean", **_G}, {"name": "SD", **_G}],
            [[c[i] for c in cols] + [_lst(d, "n")[i], means[i], _lst(d, "sd")[i]] for i in range(len(means))]))

    blocks.append(_anova_block(r, eta_level))
    blocks.append(table(
        "Model Fit",
        [{"name": "n", "type": "int"}, {"name": "R²", **_F2}, {"name": "Adjusted R²", **_F2},
         {"name": "Residual SD", **_G}, {"name": "F", **_F2}, {"name": "df", "type": "str"},
         {"name": "p", "type": "str"}, {"name": "AIC", **_G}, {"name": "BIC", **_G}],
        [[n, r.get("r2"), r.get("adj_r2"), r.get("sigma"), r.get("f"), f"{r.get('model_df')}, {r.get('error_df')}",
          format_p_value(r.get("model_p")), r.get("aic"), r.get("bic")]],
        footnote=None if r.get("intercept") is not False else
        "Without an intercept, R² compares against y = 0 rather than the mean and cannot be compared with models that have one."))

    if r.get("blocks"):
        rows = r["blocks"]
        blocks.append(table(
            "Hierarchical Blocks",
            [{"name": "Block", "type": "int"}, {"name": "Terms added", "type": "str"}, {"name": "R²", **_F2},
             {"name": "Adj. R²", **_F2}, {"name": "ΔR²", **_F2}, {"name": "F change", **_F2},
             {"name": "df₁", "type": "int"}, {"name": "df₂", "type": "int"}, {"name": "p", "type": "str"},
             {"name": "AIC", **_G}, {"name": "BIC", **_G}],
            [[b.get("block"), b.get("added"), b.get("r2"), b.get("adj_r2"), b.get("delta_r2"), b.get("f"),
              b.get("df1"), b.get("df2"), format_p_value(b.get("p")), b.get("aic"), b.get("bic")] for b in rows],
            footnote="Each block adds to the previous ones; all use the same cases. The tables here describe the final block."))

    blocks.append(_coefficient_block(r, level))
    blocks.extend(_emm_blocks(r, level))
    blocks.extend(planned_blocks(r, level))

    vif = r.get("vif")
    if vif:
        terms = _lst(vif, "term")
        blocks.append(table(
            "Collinearity",
            [{"name": "Term", "type": "str"}, {"name": "GVIF", **_F2}, {"name": "df", "type": "int"},
             {"name": "GVIF^(1/(2·df))", **_F2}],
            [[terms[i], _lst(vif, "gvif")[i], _lst(vif, "df")[i], _lst(vif, "adjusted")[i]] for i in range(len(terms))],
            footnote="For 1-df terms GVIF is the VIF. Square the last column to compare across terms with the usual VIF scale."))

    assumption = _assumption_block(r)
    if assumption:
        blocks.append(assumption)
    inf = r.get("influence") or {}
    blocks.append(info(
        f"Influence: largest Cook's D = {num(inf.get('max_cooks'), '.3f')} ({inf.get('n_cooks')} above 4/n); "
        f"largest leverage = {num(inf.get('max_leverage'), '.3f')}; "
        f"{inf.get('n_std3')} case(s) with |studentized residual| > 3."))
    blocks.extend(_residual_figures(r))

    steps = [
        step(1, "Model", r"y = X\beta + \varepsilon, \quad \varepsilon \sim N(0, \sigma^2 I)",
             subresult=f"{response} ~ {formula}"),
        step(2, "Least-squares fit", r"\hat\beta = (X^\top X)^{-1} X^\top y",
             subresult=f"n = {n}, residual df = {r.get('error_df')}"),
        step(3, "Tests of model effects", r"F = \frac{SS_{term} / df_{term}}{SS_{error} / df_{error}}",
             subresult=SS_LABELS[str(r.get("ss_type"))]),
        step(4, "Effect sizes",
             r"\eta_p^2 = \frac{SS_{term}}{SS_{term} + SS_{error}}, \quad "
             r"\omega_p^2 = \frac{df_{term}(F - 1)}{df_{term}(F - 1) + N}"),
    ]
    out = result("r_linear_model", f"Linear Model — {response}", blocks, steps=steps)

    save = r.get("save") or {}
    columns = []
    for key, (prefix, label) in SAVED.items():
        if key in save:
            columns.append({"prefix": prefix, "label": f"{label} of {response}", "values": _lst(save, key)})
    if columns:
        out["save_columns"] = columns
    return out


SPECS = [{
    "action": "linear_model",
    "name": "Linear Models (ANOVA, ANCOVA, Regression)",
    "group": "Association & Regression",
    "category": "Linear Models",
    "sub": "Linear Models",
    "roles": [
        {"name": "dv", "label": "Response (Y)", "kind": "variable", "numeric": True, "required": True},
        {"name": "factors", "label": "Factors (categorical)", "kind": "variables", "min": 0},
        {"name": "covariates", "label": "Covariates (numeric)", "kind": "variables", "numeric": True, "min": 0},
        {"name": "weight", "label": "Weights (optional)", "kind": "variable", "numeric": True},
    ],
    "multi": ["factors", "covariates"],
    "options": [
        {"name": "terms", "label": "Model terms", "kind": "terms", "from": ["factors", "covariates"],
         "placeholder": "Blank: all factor interactions + covariates. E.g. A*B + x"},
        {"name": "ss_type", "label": "Sums of squares", "kind": "select", "default": "3",
         "options": [{"value": "3", "label": "Type III (SPSS, jamovi default)"},
                     {"value": "2", "label": "Type II (R car default)"},
                     {"value": "1", "label": "Type I (sequential; order matters)"}]},
        {"name": "contrast", "label": "Factor coding in the coefficients table", "kind": "select",
         "default": "treatment", "options": [{"value": k, "label": v} for k, v in CONTRASTS.items()]},
        *CODING_OPTIONS,
        {"name": "intercept", "label": "Include an intercept", "kind": "checkbox", "default": True},
        {"name": "emm", "label": "Estimated marginal means", "kind": "text",
         "placeholder": "A, A:B (cells), A | B (A within each B)"},
        {"name": "adjust", "label": "Post-hoc adjustment", "kind": "select", "default": "tukey",
         "options": [{"value": k, "label": v} for k, v in ADJUST.items()]},
        {"name": "blocks", "label": "Hierarchical blocks, one per line (instead of model terms)",
         "kind": "text", "multiline": True, "rows": 3, "placeholder": "age + sex\nA*B"},
        {"name": "robust", "label": "Coefficient SEs", "kind": "select", "default": "none",
         "options": [{"value": k, "label": v} for k, v in ROBUST.items()]},
        {"name": "levene_center", "label": "Levene test centred on", "kind": "select", "default": "mean",
         "options": [{"value": "mean", "label": "Mean (SPSS)"},
                     {"value": "median", "label": "Median (Brown–Forsythe, R car)"}]},
        {"name": "descriptives", "label": "Descriptive statistics by cell", "kind": "checkbox", "default": True},
        {"name": "assumptions", "label": "Assumption checks", "kind": "checkbox", "default": True},
        {"name": "alpha", "label": "Alpha", "kind": "number", "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
        *MISSING_OPTIONS,
        {"name": "save_fitted", "label": "Save fitted values", "kind": "checkbox", "default": False},
        {"name": "save_residuals", "label": "Save residuals", "kind": "checkbox", "default": False},
        {"name": "save_standardized", "label": "Save standardized residuals", "kind": "checkbox", "default": False},
        {"name": "save_studentized", "label": "Save studentized residuals", "kind": "checkbox", "default": False},
        {"name": "save_deleted", "label": "Save deleted residuals", "kind": "checkbox", "default": False},
        {"name": "save_leverage", "label": "Save leverage", "kind": "checkbox", "default": False},
        {"name": "save_cooks", "label": "Save Cook's distance", "kind": "checkbox", "default": False},
    ],
    "builder": assemble,
}]

# Compatibility mode: another package's defaults (model_compat.py).
SPECS[0]["options"].insert(0, model_compat.OPTION)
SPECS[0]["prepare"] = model_compat.prepare("linear", SPECS[0]["options"])

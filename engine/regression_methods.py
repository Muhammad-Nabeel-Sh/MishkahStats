"""Result builders for the regression tests migrated from Python to R.

Each builder receives the raw R payload (``engine/r_scripts/regression.R``) and
reproduces the *original* Python test's block layout so the UI is unchanged —
only the numbers now come from R's canonical implementations
(``stats::lm`` / ``stats::glm`` / ``stats::cancor``).  Registered through
``r_migration`` (which keeps a Python fallback).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go

from results import (
    figure,
    format_p_value,
    info,
    result,
    step,
    success,
    table,
    warning,
    num,
)


def _lst(r: dict[str, Any], key: str) -> list:
    """r[key] as a list: jsonlite sends a length-1 R vector as a bare scalar."""
    v = r.get(key)
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def _f(x: Any, nd: int = 4) -> str:
    return num(x, f".{nd}f")


def _scatter_with_line(x, y, col_names, title, line_name=None) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Data",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8)))
    slope, intercept = np.polyfit(x, y, 1)
    xs = np.array([min(x), max(x)])
    fig.add_trace(go.Scatter(x=list(xs), y=list(intercept + slope * xs), mode="lines",
                             name=line_name or f"ŷ = {intercept:.2f} + {slope:.2f}x",
                             line=dict(color="#E45756", width=2, dash="dash")))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=col_names[0], yaxis_title=col_names[1],
                      title=title)
    return fig


def _assemble_simple(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    predictor = str(params.get("predictor"))
    dv = str(params.get("dv"))
    n = r.get("n")
    intercept = r.get("intercept")
    slope = r.get("slope")
    se_slope = r.get("se_slope")
    p = r.get("p_value")
    r2 = r.get("r2")

    blocks: list[dict[str, Any]] = [
        table(
            "Regression Coefficients",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "t", "type": "float", "format": ".3f"},
             {"name": "p-value", "type": "str"}],
            [
                ["Intercept (β₀)", intercept, r.get("se_intercept"),
                 r.get("t_intercept"), format_p_value(r.get("p_intercept"))],
                [f"Slope (β₁, {predictor})", slope, se_slope, r.get("t_slope"),
                 format_p_value(p)],
            ],
        ),
        table(
            "Model Fit",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Pearson r", _f(r.get("r"))],
                ["R²", _f(r2)],
                ["Adjusted R²", _f(r.get("adj_r2"))],
                ["RMSE", _f(r.get("rmse"))],
            ],
            footnote=f"ŷ = {_f(intercept, 3)} + ({_f(slope, 3)})x.",
        ),
    ]
    if p is not None and p < alpha:
        blocks.append(success(f"Slope differs significantly from zero (p < {alpha})."))
    else:
        blocks.append(info(f"Slope is not significantly different from zero (α = {alpha})."))

    x = _lst(r, "values_x")
    y = _lst(r, "values_y")
    fitted = _lst(r, "fitted")
    residuals = _lst(r, "residuals")
    if x and y:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observed",
                                 marker=dict(color="rgba(100,150,255,0.6)", size=8)))
        s_idx = list(np.argsort(x))
        fig.add_trace(go.Scatter(x=[x[i] for i in s_idx], y=[fitted[i] for i in s_idx],
                                 mode="lines",
                                 name=f"ŷ = {_f(intercept, 2)} + {_f(slope, 2)}x",
                                 line=dict(color="#E45756", width=3)))
        fig.update_layout(template="plotly_dark", height=420,
                          xaxis_title=predictor, yaxis_title=dv,
                          title=f"Simple linear regression: R² = {_f(r2)}")
        blocks.append(figure("Scatter with regression line", fig))

    if fitted and residuals:
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(x=fitted, y=residuals, mode="markers",
                                  name="Residuals",
                                  marker=dict(color="rgba(255,150,100,0.6)", size=6)))
        fig2.add_hline(y=0, line=dict(color="#E45756", dash="dash"))
        fig2.update_layout(template="plotly_dark", height=380,
                           xaxis_title="Predicted values (ŷ)", yaxis_title="Residuals",
                           title="Residuals vs fitted")
        blocks.append(figure("Residual plot", fig2))

    t_slope = (slope / se_slope) if (se_slope not in (None, 0)) else r.get("t_slope")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad \text{vs} \quad H_1: \beta_1 \neq 0"),
        step(2, "Estimated regression equation",
             rf"\hat{{y}} = {_f(intercept)} + ({_f(slope)})x"),
        step(3, "Standard error of the slope", rf"SE(\beta_1) = {_f(se_slope)}"),
        step(4, "t-statistic for the slope",
             rf"t = \frac{{\beta_1}}{{SE(\beta_1)}} = "
             rf"\frac{{{_f(slope)}}}{{{_f(se_slope)}}} = {_f(t_slope)}"),
        step(5, "Degrees of freedom", rf"df = n - 2 = {n} - 2 = {n - 2}"),
        step(6, "Find the p-value", rf"p = {_f(p, 6)}"),
    ]
    if p is not None and p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Coefficient of determination", rf"R^2 = {_f(r2)}"))
    res = result("simple_linear_regression", "Simple Linear Regression", blocks, steps=steps)
    if n is not None:
        res["dfcom"] = float(n) - 2  # residual df, for pooling over imputations (mi_pool)
    return res


def _assemble_multiple(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    predictors = list(params.get("predictors") or [])
    terms = _lst(r, "terms")
    estimates = _lst(r, "estimates")
    ses = _lst(r, "ses")
    ts = _lst(r, "ts")
    ps = _lst(r, "ps")

    def _label(name: str) -> str:
        return "Intercept (β₀)" if name == "(Intercept)" else name

    rows = [[_label(terms[i]), estimates[i], ses[i], ts[i], format_p_value(ps[i])]
            for i in range(len(terms))]
    # Exactly collinear predictors cannot be estimated; lm() drops them, so
    # list them explicitly instead of letting them vanish from the table.
    aliased = [str(a).strip("`") for a in _lst(r, "aliased")]
    rows += [[name, None, None, None, "not estimable"] for name in aliased]

    blocks: list[dict[str, Any]] = [
        table(
            "Regression Coefficients",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "t", "type": "float", "format": ".3f"},
             {"name": "p-value", "type": "str"}],
            rows,
        ),
        table(
            "Model Fit",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{r.get('n')}"],
                ["R²", _f(r.get("r2"))],
                ["Adjusted R²", _f(r.get("adj_r2"))],
                ["F", _f(r.get("f"))],
                ["F p-value", format_p_value(r.get("f_p"))],
                ["RMSE", _f(r.get("rmse"))],
            ],
            footnote=None if r.get("intercept", True) else (
                "Regression through the origin (no intercept): R² is uncentered "
                "(relative to 0, not the mean of Y), so it is not comparable with "
                "R² from a model with an intercept."),
        ),
    ]
    if aliased:
        blocks.insert(0, warning(
            f"**{', '.join(aliased)} could not be estimated**: "
            f"{'it is' if len(aliased) == 1 else 'they are'} an exact linear combination of "
            "the other predictors, so the model was fitted without "
            f"{'it' if len(aliased) == 1 else 'them'}. Remove the redundant predictor(s)."))
    n_obs = int(r.get("n") or 0)
    if n_obs and n_obs < len(terms) + 5:
        blocks.insert(0, warning(
            f"**Small sample:** {n_obs} observations for {len(terms)} coefficients. "
            "Estimates and tests are unstable; interpret with caution."))
    f_p = r.get("f_p")
    if f_p is not None and f_p < alpha:
        blocks.append(success(f"Overall model is significant (p < {alpha})."))
    else:
        blocks.append(info(f"Overall model is not significant (α = {alpha})."))

    fitted = _lst(r, "fitted")
    residuals = _lst(r, "residuals")
    if fitted and residuals:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fitted, y=residuals, mode="markers",
                                 name="Residuals",
                                 marker=dict(color="rgba(255,150,100,0.6)", size=6)))
        fig.add_hline(y=0, line=dict(color="#E45756", dash="dash"))
        fig.update_layout(template="plotly_dark", height=380,
                          xaxis_title="Predicted values (ŷ)", yaxis_title="Residuals",
                          title="Residuals vs fitted")
        blocks.append(figure("Residual plot", fig))

    has_intercept = bool(terms) and terms[0] == "(Intercept)"
    first = 1 if has_intercept else 0
    eq_terms = " + ".join(
        f"({_f(estimates[i])}){str(terms[i]).strip('`')}" for i in range(first, len(terms))
    )
    equation = f"ŷ = {_f(estimates[0])} + {eq_terms}" if has_intercept else f"ŷ = {eq_terms}"
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = \cdots = \beta_k = 0 \quad \text{vs} \quad "
             r"H_1: \text{at least one } \beta_j \neq 0"),
        step(2, "Estimated regression equation", subresult=equation),
        step(3, "Coefficient tests", table={
            "columns": ["Term", "Estimate", "SE", "t", "p"],
            "data": [[_label(terms[i]), _f(estimates[i]), _f(ses[i]),
                      _f(ts[i]), _f(ps[i], 6)] for i in range(len(terms))],
        }),
        step(4, "Overall F-statistic",
             rf"F = \frac{{MS_{{reg}}}}{{MS_{{res}}}} = {_f(r.get('f'))}, \quad "
             rf"p = {_f(f_p, 6)}"),
        step(5, "Coefficient of determination",
             rf"R^2 = {_f(r.get('r2'))}, \quad R^2_{{adj}} = {_f(r.get('adj_r2'))}"),
    ]
    if f_p is not None and f_p < alpha:
        steps.append(step(6, "Decision",
                          rf"F\ p = {_f(f_p, 6)} < \alpha = {alpha} "
                          rf"\rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"F\ p = {_f(f_p, 6)} \geq \alpha = {alpha} "
                          rf"\rightarrow \text{{fail to reject }} H_0."))
    res = result("multiple_linear_regression", "Multiple Linear Regression", blocks, steps=steps)
    if r.get("n") is not None:
        res["dfcom"] = float(r["n"]) - len(terms)  # residual df (estimated coefficients), for mi_pool
    return res


def _assemble_polynomial(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    predictor = str(params.get("predictor"))
    dv = str(params.get("dv"))
    degree = int(r.get("degree") or params.get("degree") or 2)
    coefs = _lst(r, "coefs")
    ses = _lst(r, "ses")
    ts = _lst(r, "ts")
    ps = _lst(r, "ps")
    n = r.get("n")
    r2 = r.get("r2")
    f_p = r.get("f_p")

    term_names = [f"{predictor}^{degree - i}" for i in range(degree)] + ["(Intercept)"]
    rows = [[term_names[i], _f(coefs[i], 6), _f(ses[i]), _f(ts[i]),
             format_p_value(ps[i])] for i in range(len(term_names))]

    blocks: list[dict[str, Any]] = [
        table(
            f"Polynomial Regression (degree {degree})",
            [{"name": "Term", "type": "str"}, {"name": "Coefficient", "type": "str"},
             {"name": "SE", "type": "str"}, {"name": "t", "type": "str"},
             {"name": "p-value", "type": "str"}],
            rows,
        ),
        table(
            "Model Summary",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["R²", _f(r2)],
                ["Adjusted R²", _f(r.get("adj_r2"))],
                ["RMSE", _f(r.get("rmse"))],
                ["F-statistic", _f(r.get("f"), 3)],
                ["F p-value", format_p_value(f_p)],
            ],
        ),
    ]
    if f_p is not None and f_p < alpha:
        blocks.append(success(f"Polynomial model is significant (F {format_p_value(f_p)})."))
    else:
        blocks.append(info("Polynomial model is not statistically significant."))

    x = _lst(r, "values_x")
    y = _lst(r, "values_y")
    if x and y and coefs:
        x_sorted = np.sort(np.asarray(x, dtype=float))
        y_fit = np.polyval(coefs, x_sorted)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observed",
                                 marker=dict(color="rgba(100,150,255,0.7)", size=7)))
        fig.add_trace(go.Scatter(x=list(x_sorted), y=list(y_fit), mode="lines",
                                 name=f"Degree-{degree} fit",
                                 line=dict(color="#E45756", width=2.5)))
        fig.update_layout(template="plotly_dark", height=400,
                          xaxis_title=predictor, yaxis_title=dv,
                          title=f"Polynomial Regression (degree {degree})")
        blocks.append(figure("Polynomial fit", fig))

    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \beta_1 = \cdots = \beta_{{{degree}}} = 0 \quad \text{{vs}} \quad "
             rf"H_1: \text{{at least one polynomial coefficient }} \neq 0"),
        step(2, f"Fit the degree-{degree} polynomial model",
             subresult="ŷ = " + " + ".join(
                 f"({_f(coefs[i], 6)}){predictor}^{degree - i}"
                 for i in range(degree)) + f" + ({_f(coefs[degree], 6)})"),
        step(3, "Coefficient estimates", table={
            "columns": ["Term", "Coefficient", "SE", "t", "p-value"],
            "data": rows,
        }),
        step(4, "Partition the sums of squares",
             rf"SS_{{reg}} = {_f(r.get('ss_reg'))}, \quad SS_{{res}} = {_f(r.get('ss_res'))}, \quad "
             rf"SS_{{tot}} = {_f(r.get('ss_tot'))}"),
        step(5, "Degrees of freedom and F-statistic",
             rf"df_1 = {degree}, \quad df_2 = n - {degree} - 1 = {n - degree - 1}, \quad "
             rf"F = {_f(r.get('f'))}"),
        step(6, "Coefficient of determination",
             rf"R^2 = {_f(r2)}, \quad R^2_{{adj}} = {_f(r.get('adj_r2'))}"),
    ]
    if f_p is not None and f_p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {_f(f_p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {_f(f_p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("polynomial_regression", f"Polynomial Regression (Degree {degree})",
                  blocks, steps=steps)


def _assemble_canonical(r: dict[str, Any], params: dict[str, Any]) -> dict:
    rows_raw = _lst(r, "rows")
    set1 = _lst(r, "set1")
    set2 = _lst(r, "set2")
    rvals = _lst(r, "r")
    p = r.get("p")
    q = r.get("q")
    n = r.get("n")

    rows = [[str(i + 1), _f(rw.get("r")), _f((rw.get("r") or 0) ** 2),
             _f(rw.get("chi2")), str(rw.get("df")), format_p_value(rw.get("p"))]
            for i, rw in enumerate(rows_raw)]

    blocks: list[dict[str, Any]] = [
        table(
            "Canonical correlations",
            [{"name": "#", "type": "str"}, {"name": "Canonical r", "type": "str"},
             {"name": "r² (shared variance)", "type": "str"},
             {"name": "Bartlett χ²", "type": "str"}, {"name": "df", "type": "str"},
             {"name": "p-value", "type": "str"}],
            rows,
            footnote=f"Set 1: {', '.join(set1)}  ·  Set 2: {', '.join(set2)}. "
                     "Each row tests that this and all smaller correlations are zero.",
        ),
    ]
    if rvals:
        strongest = float(rvals[0])
        blocks.append(info(f"First canonical correlation = {strongest:.3f} "
                           f"({strongest ** 2 * 100:.0f}% shared variance between the two sets)."))

    if rvals:
        fig = go.Figure(go.Bar(x=[f"CC{i + 1}" for i in range(len(rvals))], y=rvals,
                               marker_color="#4da3ff"))
        fig.update_layout(template="plotly_dark", height=340, yaxis_title="canonical r",
                          title="Canonical correlations")
        blocks.append(figure("Canonical correlations", fig))

    steps = [
        step(1, "Standardise both sets and form cross-covariances",
             subresult=f"p = {p}, q = {q}, n = {n}"),
        step(2, "Solve the canonical eigenvalue problem",
             r"\mathbf{S}_{xx}^{-1}\mathbf{S}_{xy}\mathbf{S}_{yy}^{-1}\mathbf{S}_{yx}"),
        step(3, "Canonical correlations",
             subresult=", ".join(f"CC{i + 1} = {float(ri):.3f}" for i, ri in enumerate(rvals))),
        step(4, "Bartlett test for each pair",
             r"\chi^2 = -(n-1-\tfrac{p+q+1}{2})\ln\Lambda"),
    ]
    return result("canonical_correlation",
                  "Canonical Correlation — Set 1 vs Set 2", blocks, steps=steps)


def _assemble_hosmer(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    obs = _lst(r, "obs_counts")
    exp = _lst(r, "exp_counts")
    mid = _lst(r, "mid_probs")
    G = int(r.get("G") or len(obs) or 10)
    n_per = r.get("n_per") or 1
    chi2 = r.get("chi2")
    df_hl = r.get("df")
    p_hl = r.get("p_value")

    blocks: list[dict[str, Any]] = [
        table(
            "Hosmer-Lemeshow Test",
            [{"name": "Decile", "type": "str"},
             {"name": "Observed events", "type": "int"},
             {"name": "Expected events", "type": "float", "format": ".2f"}],
            [[f"D{g + 1}", obs[g], exp[g]] for g in range(len(obs))],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["H-L χ²", _f(chi2)],
                ["df", f"{df_hl}"],
                ["p-value", format_p_value(p_hl)],
                ["n", f"{r.get('n')}"],
                ["Predictors", f"{r.get('n_predictors')}"],
            ],
            footnote="H₀: the logistic model fits well. Significant p suggests poor calibration.",
        ),
    ]
    if p_hl is not None and p_hl < alpha:
        blocks.append(warning(f"Model calibration is poor (p < {alpha})."))
    else:
        blocks.append(success(f"Model fits adequately (p = {_f(p_hl)})."))

    if obs:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=[f"D{g + 1}" for g in range(len(obs))], y=obs,
                             name="Observed events", marker_color="#4C78A8"))
        fig.add_trace(go.Bar(x=[f"D{g + 1}" for g in range(len(obs))], y=exp,
                             name="Expected events", marker_color="#F58518"))
        fig.update_layout(template="plotly_dark", height=380, barmode="group",
                          xaxis_title="Risk decile", yaxis_title="Count")
        blocks.append(figure("Observed vs expected per decile", fig))

    if mid:
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(x=mid, y=[o / max(n_per, 1) for o in obs],
                                  mode="markers+lines", name="Calibration curve",
                                  marker=dict(color="#4C78A8", size=10),
                                  line=dict(color="#4C78A8")))
        fig2.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines",
                                  name="Perfect calibration",
                                  line=dict(color="#E45756", dash="dash")))
        fig2.update_layout(template="plotly_dark", height=380,
                           xaxis_title="Predicted risk", yaxis_title="Observed proportion",
                           xaxis_range=[0, 1], yaxis_range=[0, 1])
        blocks.append(figure("Calibration plot", fig2))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the model fits well} \quad \text{vs} \quad "
             r"H_1: \text{the model does not fit well}"),
        step(2, "Fit the logistic regression model",
             subresult=f"Estimated P(Y=1) from {r.get('n_predictors')} predictor(s) "
                       f"on {r.get('n')} complete observations."),
        step(3, "Rank and group predicted probabilities into deciles",
             subresult=f"G = {G} groups of about {n_per} observations each."),
        step(4, "Observed vs expected events per decile", table={
            "columns": ["Decile", "Observed", "Expected"],
            "data": [[f"D{g + 1}", f"{obs[g]}", _f(exp[g])] for g in range(len(obs))],
        }),
        step(5, "Hosmer-Lemeshow chi-square statistic",
             rf"\chi^2_{{HL}} = \sum_{{g=1}}^{{{G}}} "
             rf"\frac{{(O_g - E_g)^2}}{{E_g\,(1 - E_g/n_g)}} = {_f(chi2)}"),
        step(6, "Degrees of freedom and p-value",
             rf"df = G - 2 = {df_hl}, \quad p = {_f(p_hl, 6)}"),
    ]
    if p_hl is not None and p_hl < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {_f(p_hl, 6)} < \alpha = {alpha} \rightarrow "
                          rf"\text{{reject }} H_0 \text{{ (poor calibration)}}."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {_f(p_hl, 6)} \geq \alpha = {alpha} \rightarrow "
                          rf"\text{{fail to reject }} H_0 \text{{ (adequate fit)}}."))
    return result("hosmer_lemeshow", "Hosmer-Lemeshow Test", blocks, steps=steps)


def _assemble_calibration(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    slope = r.get("cal_slope")
    intercept = r.get("cal_intercept")
    chi2 = r.get("chi2")
    p_hl = r.get("p_value")
    df_hl = r.get("df")
    n_bins = r.get("n_bins")
    centers = _lst(r, "bin_centers")
    obs_props = _lst(r, "obs_proportions")
    counts = _lst(r, "bin_counts")
    expected = _lst(r, "expected")

    slope_ci = _lst(r, "slope_ci")
    int_ci = _lst(r, "intercept_ci")

    def _ci(v: list) -> str:
        return f"[{_f(v[0])}, {_f(v[1])}]" if len(v) == 2 else "—"

    # Fitted on the data the model was estimated from, the logistic recalibration
    # slope is 1 and the intercept 0 by construction, so the verdict rests on the
    # Hosmer-Lemeshow test; the slope matters when the predictions come from
    # another model or another sample.
    hl_ok = p_hl is not None and p_hl >= alpha
    blocks: list[dict[str, Any]] = [
        table(
            "Calibration Assessment",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Calibration slope", _f(slope)],
                ["Slope 95% CI", _ci(slope_ci)],
                ["Calibration intercept", _f(intercept)],
                ["Intercept 95% CI", _ci(int_ci)],
                ["Brier score", _f(r.get("brier"))],
                ["Scaled Brier (1 − Brier / Brier of the base rate)", _f(r.get("brier_scaled"))],
                ["Calibration-in-the-large (observed − mean predicted)", _f(r.get("citl"))],
                ["Hosmer-Lemeshow χ²", _f(chi2)],
                ["Hosmer-Lemeshow p", format_p_value(p_hl)],
                ["n bins", f"{n_bins}"],
            ],
            footnote="Slope and intercept come from the logistic recalibration "
                     "logit P(Y=1) = a + b·logit(p̂); ideal a = 0, b = 1. Slope < 1 means the "
                     "predictions are too extreme, > 1 too modest. On the data the model was "
                     "fitted to they equal 1 and 0 (and calibration-in-the-large is 0) by construction; assess them on new data "
                     "(external or bootstrap validation).",
        ),
    ]
    if hl_ok:
        blocks.append(info(
            f"The Hosmer-Lemeshow test does not detect miscalibration ({format_p_value(p_hl)}). "
            "It has low power in small samples; read it with the calibration plot."))
    else:
        blocks.append(warning(
            f"The Hosmer-Lemeshow test detects miscalibration ({format_p_value(p_hl)}): "
            "predicted probabilities do not match the observed event rates."))

    if centers:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=centers, y=obs_props, mode="markers+lines",
                                 name="Calibration curve",
                                 marker=dict(color="#4C78A8", size=10),
                                 line=dict(color="#4C78A8")))
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect",
                                 line=dict(color="#E45756", dash="dash")))
        fig.update_layout(template="plotly_dark", height=380,
                          xaxis_title="Mean predicted probability",
                          yaxis_title="Observed proportion",
                          xaxis_range=[0, 1], yaxis_range=[0, 1])
        blocks.append(figure("Calibration plot", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the model is well calibrated} \quad \text{vs} \quad "
             r"H_1: \text{the model is miscalibrated}"),
        step(2, "Fit the logistic regression model",
             rf"\ln\!\left(\frac{{p}}{{1-p}}\right) = "
             rf"{_f(r.get('intercept'))} + ({_f(r.get('coef'))})x"),
        step(3, "Bin the predicted probabilities",
             subresult=f"{n_bins} bins over [0, 1]; "
                       f"{len(centers)} non-empty bins retained."),
        step(4, "Observed vs expected per bin", table={
            "columns": ["Bin", "Mean predicted", "Observed", "Expected", "n"],
            "data": [
                [f"B{i + 1}", _f(centers[i]), _f(obs_props[i]),
                 _f(expected[i] if i < len(expected) else None), f"{counts[i]}"]
                for i in range(len(centers))
            ],
        }),
        step(5, "Hosmer-Lemeshow chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O_g - E_g)^2}}{{E_g}} "
             rf"+ \frac{{(n_g - O_g - (n_g - E_g))^2}}{{n_g - E_g}} = {_f(chi2)}, \quad "
             rf"df = {df_hl}, \quad p = {_f(p_hl, 6)}"),
        step(6, "Logistic recalibration: slope and intercept",
             rf"\text{{logit}}\,P(Y=1) = {_f(intercept)} + {_f(slope)}\,"
             rf"\text{{logit}}(\hat{{p}}), \quad \text{{slope}} = {_f(slope)}"),
    ]
    if hl_ok:
        steps.append(step(7, "Decision",
                          rf"p = {_f(p_hl, 6)} \geq \alpha = {alpha} \rightarrow "
                          rf"\text{{no miscalibration detected}}."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {_f(p_hl, 6)} < \alpha = {alpha} \rightarrow "
                          rf"\text{{miscalibration detected}}."))
    return result("calibration", "Calibration Assessment", blocks, steps=steps)


_BUILDERS = {
    "regression_simple": _assemble_simple,
    "regression_multiple": _assemble_multiple,
    "regression_polynomial": _assemble_polynomial,
    "canonical_correlation": _assemble_canonical,
    "hosmer_lemeshow": _assemble_hosmer,
    "calibration": _assemble_calibration,
}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    builder = _BUILDERS.get(action)
    if builder is None:
        from results import error_result

        return error_result(f"r_{action}", f"Unknown regression action: {action}")
    return builder(r, params)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "simple_linear_regression": {
        "action": "regression_simple",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "multiple_linear_regression": {
        "action": "regression_multiple",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha", "intercept"],
        "builder": assemble,
    },
    "polynomial_regression": {
        "action": "regression_polynomial",
        "roles": ["dv", "predictor"],
        "options": ["degree", "alpha"],
        "builder": assemble,
    },
    "canonical_correlation": {
        "action": "canonical_correlation",
        "roles": [],
        "multi": ["set1", "set2"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "hosmer_lemeshow": {
        "action": "hosmer_lemeshow",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "calibration": {
        "action": "calibration",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": assemble,
    },
}

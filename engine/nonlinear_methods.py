"""Nonlinear regression with a user-typed model (R-backed).

The user types the model's right-hand side (e.g. ``b1 * (1 - exp(-b2 * x))``)
and a starting value for every parameter. R checks the expression against an
allow-list, fits it with exact derivatives (Levenberg–Marquardt by default, or
R's own Gauss–Newton / PORT) and returns ``nls()`` inference. See
``engine/r_scripts/nonlinear.R``; registered through ``r_registry_extra``.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, success, table, warning

ALGORITHMS = {
    "lm": "Levenberg–Marquardt",
    "gauss_newton": "Gauss–Newton (R nls default)",
    "port": "PORT / NL2SOL (R nls port)",
}


def _lst(r: dict, key: str) -> list:
    """A result vector as a list (jsonlite sends length-1 vectors as scalars)."""
    v = r.get(key)
    if v is None:
        return []
    return list(v) if isinstance(v, list) else [v]


def _g(x: Any, digits: int = 6) -> str:
    try:
        return f"{float(x):.{digits}g}"
    except (TypeError, ValueError):
        return "—"


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    names = [str(n) for n in _lst(r, "params")]
    est, ses = _lst(r, "estimates"), _lst(r, "ses")
    ts, ps = _lst(r, "ts"), _lst(r, "ps")
    lo, hi = _lst(r, "ci_low"), _lst(r, "ci_high")
    alpha = float(r.get("alpha") or 0.05)
    level = f"{100 * (1 - alpha):g}%"
    profile = r.get("ci_method") == "profile"
    response, model = str(r.get("response")), str(r.get("model"))
    n, p, df = r.get("n"), r.get("p"), r.get("df")
    algorithm = ALGORITHMS.get(str(r.get("algorithm")), str(r.get("algorithm")))

    rows = [[names[i], est[i], ses[i], ts[i], format_p_value(ps[i]), lo[i], hi[i]]
            for i in range(len(names))]
    blocks: list[dict[str, Any]] = [
        table(
            "Parameter Estimates",
            [{"name": "Parameter", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".6g"},
             {"name": "SE", "type": "float", "format": ".6g"},
             {"name": "t", "type": "float", "format": ".3f"},
             {"name": "p-value", "type": "str"},
             {"name": f"{level} CI low", "type": "float", "format": ".6g"},
             {"name": f"{level} CI high", "type": "float", "format": ".6g"}],
            rows,
            footnote=(f"{response} = {model}. SEs from σ̂²(JᵀJ)⁻¹ at the estimates; "
                      f"{'profile-likelihood' if profile else 'Wald (t)'} {level} intervals; "
                      f"t tests of each parameter = 0 on {df} df."),
        ),
        table(
            "Model Summary",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "float", "format": ".6g"}],
            [["Observations (n)", n], ["Parameters (p)", p], ["Residual df", df],
             ["Residual sum of squares", r.get("rss")], ["Residual SD (σ̂)", r.get("sigma")],
             ["R² (1 − SS_res / SS_tot)", r.get("r2")], ["AIC", r.get("aic")], ["BIC", r.get("bic")]],
            footnote=("R² is descriptive only: for a nonlinear model it is not the share of "
                      "variance explained and should not be used to compare models "
                      "(Spiess & Neumeyer 2010); compare models with AIC/BIC or the residual SD."),
        ),
    ]

    corr = r.get("correlation")
    if len(names) >= 2 and isinstance(corr, list):
        blocks.append(table(
            "Correlation of Estimates",
            [{"name": "", "type": "str"}] + [{"name": nm, "type": "float", "format": ".3f"} for nm in names],
            [[names[i]] + list(row) for i, row in enumerate(corr)],
        ))
        strong = [(names[i], names[j], corr[i][j]) for i in range(len(names))
                  for j in range(i + 1, len(names))
                  if corr[i][j] is not None and abs(corr[i][j]) > 0.99]
        if strong:
            a, b, c = max(strong, key=lambda t: abs(t[2]))
            blocks.insert(0, warning(
                f"**{a} and {b} are almost perfectly correlated** (r = {c:.4f}): the data barely "
                "separate them, so their estimates and SEs are unstable. The model may have more "
                "parameters than these data can determine; consider a simpler or reparameterised model."))

    iterations = r.get("iterations")
    offset = r.get("offset")
    conv = (f"Converged after {iterations} iterations ({algorithm}); relative offset "
            f"{_g(offset, 3)} ≤ tolerance {_g(r.get('tolerance'), 3)}.")
    if r.get("numerical_derivatives"):
        conv += (" Exact derivatives were used except where they are undefined at a data point "
                 "(central differences there).")
    else:
        conv += " Exact (symbolic) derivatives."
    blocks.append(success(conv))
    if r.get("ci_note"):
        blocks.append(info(str(r["ci_note"])))
    unused = _lst(r, "unused")
    if unused:
        blocks.append(info(f"Selected but not used in the model: {', '.join(map(str, unused))}."))
    notes = [str(w) for w in _lst(r, "notes")]
    if notes:
        blocks.append(info("R reported: " + "; ".join(notes)))

    observed, fitted, residuals = _lst(r, "observed"), _lst(r, "fitted"), _lst(r, "residuals")
    xs = _lst(r, "x")
    curve = r.get("curve") or {}
    variables = [str(v) for v in _lst(r, "variables")]
    if xs and curve.get("x"):
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=observed, mode="markers", name="Data",
                                 marker=dict(color="rgba(100,150,255,0.75)", size=7)))
        fig.add_trace(go.Scatter(x=_lst(curve, "x"), y=_lst(curve, "y"), mode="lines",
                                 name="Fitted model", line=dict(color="#f58518", width=3)))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=variables[0],
                          yaxis_title=response, title=f"{response} = {model}")
        blocks.append(figure("Fitted curve", fig))
    elif observed and fitted:
        lim = [min(observed + fitted), max(observed + fitted)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fitted, y=observed, mode="markers", name="Observations",
                                 marker=dict(color="rgba(100,150,255,0.75)", size=7)))
        fig.add_trace(go.Scatter(x=lim, y=lim, mode="lines", name="y = ŷ",
                                 line=dict(color="#f58518", dash="dash")))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title="Fitted value",
                          yaxis_title=f"Observed {response}", title="Observed vs fitted")
        blocks.append(figure("Observed vs fitted", fig))
    if fitted and residuals:
        res_fig = go.Figure(go.Scatter(x=fitted, y=residuals, mode="markers",
                                       marker=dict(color="#8a7bff", size=7)))
        res_fig.add_hline(y=0, line_dash="dash", line_color="#ff6b6b")
        res_fig.update_layout(template="plotly_dark", height=340, xaxis_title="Fitted value",
                              yaxis_title="Residual", title="Residuals vs fitted")
        blocks.append(figure("Residual plot", res_fig))

    start = _lst(r, "start")
    update = (r"\theta_{k+1} = \theta_k + (J^\top J + \mu D)^{-1} J^\top r" if r.get("algorithm") == "lm"
              else r"\theta_{k+1} = \theta_k + \lambda\,(J^\top J)^{-1} J^\top r")
    steps = [
        step(1, "Model", subresult=f"{response} = {model}"),
        step(2, "Starting values",
             subresult=", ".join(f"{nm} = {_g(v)}" for nm, v in zip(names, start))),
        step(3, "Minimise the residual sum of squares iteratively",
             r"S(\theta) = \sum_i \bigl(y_i - f(x_i;\theta)\bigr)^2, \quad " + update,
             subresult=f"{algorithm}; J = ∂f/∂θ at θₖ, r = y − f(x; θₖ)"),
        step(4, "Convergence",
             r"\text{relative offset} = \frac{\lVert Q_1^\top r\rVert}{\lVert Q_2^\top r\rVert}",
             subresult=f"{_g(offset, 3)} after {iterations} iterations"),
        step(5, "Estimates and standard errors",
             r"\hat\sigma^2 = \frac{S(\hat\theta)}{n-p}, \quad "
             r"SE(\hat\theta_j) = \hat\sigma \sqrt{[(J^\top J)^{-1}]_{jj}}",
             subresult=", ".join(f"{nm} = {_g(e)} (SE {_g(s, 4)})" for nm, e, s in zip(names, est, ses))),
        step(6, f"{level} confidence intervals",
             (r"\text{profile likelihood: } \{\theta_j : F(\theta_j) \le F_{1,\,n-p,\,1-\alpha}\}" if profile
              else r"\hat\theta_j \pm t_{n-p,\,1-\alpha/2}\, SE(\hat\theta_j)"),
             subresult=f"n − p = {df}"),
    ]
    return result("r_nonlinear_regression", f"Nonlinear Regression — {response}", blocks, steps=steps)


SPECS = [{
    "action": "nonlinear_regression",
    "name": "Nonlinear Regression (Custom Model)",
    "group": "Association & Regression",
    "category": "Curve Fitting",
    "sub": "Curve Fitting",
    "roles": [
        {"name": "dv", "label": "Response (Y)", "kind": "variable", "numeric": True,
         "required": True},
        {"name": "predictors", "label": "Predictor variables used in the model",
         "kind": "variables", "numeric": True, "required": True, "min": 1},
    ],
    "multi": ["predictors"],
    "options": [
        {"name": "model", "label": "Model: right-hand side, using the predictors and parameters",
         "kind": "text", "placeholder": "b1 * (1 - exp(-b2 * x))"},
        {"name": "start", "label": "Starting value for every parameter",
         "kind": "text", "placeholder": "b1 = 500, b2 = 0.0001"},
        {"name": "algorithm", "label": "Algorithm", "kind": "select", "default": "lm",
         "options": [{"value": k, "label": v} for k, v in ALGORITHMS.items()]},
        {"name": "ci_method", "label": "Confidence intervals", "kind": "select", "default": "wald",
         "options": [{"value": "wald", "label": "Wald (estimate ± t·SE)"},
                     {"value": "profile", "label": "Profile likelihood"}]},
        {"name": "max_iter", "label": "Maximum iterations", "kind": "number", "default": 200,
         "min": 1, "max": 100000, "step": 1},
        {"name": "tolerance", "label": "Convergence tolerance (relative offset)", "kind": "number",
         "default": 1e-5, "min": 1e-12, "max": 0.01, "step": "any"},
        {"name": "alpha", "label": "Alpha", "kind": "number",
         "default": 0.05, "min": 0.001, "max": 0.5, "step": 0.01},
    ],
    "builder": assemble,
}]

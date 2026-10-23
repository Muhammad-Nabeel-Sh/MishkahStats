"""Result builders for the generalized linear models migrated from Python to R.

Each builder receives the raw R payload (``engine/r_scripts/glm.R``) and
reproduces the *original* Python test's block layout so the UI is unchanged —
only the numbers now come from R's canonical implementation (``stats::glm``,
``nnet::multinom``, ``MASS::polr`` / ``MASS::glm.nb``).  Registered through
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
)


def _f(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if np.isnan(v):
        return "—"
    if np.isinf(v):
        return "∞" if v > 0 else "−∞"
    return f"{v:.{nd}f}"


def _lst(r: dict[str, Any], key: str) -> list:
    v = r.get(key)
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def _at(seq: list, i: int) -> Any:
    return seq[i] if len(seq) > i else None


def _pred(params: dict[str, Any], r: dict[str, Any], i: int = 0) -> str:
    preds = _lst(r, "predictors")
    if len(preds) > i:
        return str(preds[i])
    val = params.get("predictor")
    if isinstance(val, (list, tuple)):
        val = val[0] if val else None
    return str(val) if val else "predictor"


def _decision(p: Any, alpha: float) -> dict[str, Any]:
    return step(
        0, "Decision",
        subresult=(f"reject H₀ (p < {alpha})" if (p is not None and p < alpha)
                   else f"fail to reject H₀ (p ≥ {alpha})"),
    )


def _renumber(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for i, s in enumerate(steps, start=1):
        s["num"] = i
    return steps


# ── logistic regression ──────────────────────────────────────────────────────
def _assemble_logistic(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    pred = _pred(params, r)
    n = r.get("n")
    dv = str(r.get("dv") or params.get("dv") or "dv")
    levels = _lst(r, "levels")
    est = _lst(r, "estimate")
    se = _lst(r, "se")
    z = _lst(r, "z")
    p = _lst(r, "p")
    orv = _lst(r, "or")
    orl = _lst(r, "or_low")
    orh = _lst(r, "or_high")
    b0, b1 = _at(est, 0), _at(est, 1)
    se1, z1, p1 = _at(se, 1), _at(z, 1), _at(p, 1)
    or1, orl1, orh1 = _at(orv, 1), _at(orl, 1), _at(orh, 1)
    mcf, aic, acc = r.get("mcfadden"), r.get("aic"), r.get("accuracy")
    ci_pct = int((1 - alpha) * 100)
    or_txt = (f"{_f(or1)} [{_f(orl1)}, {_f(orh1)}]" if or1 is not None else "—")

    blocks: list[dict[str, Any]] = [
        table(
            "Logistic Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", str(n)],
                [f"Coefficient β₁ ({pred})", _f(b1)],
                ["SE (β₁)", _f(se1)],
                ["Wald z", _f(z1)],
                ["p-value (β₁)", format_p_value(p1)],
                ["Intercept β₀", _f(b0)],
                ["Odds ratio exp(β₁)", or_txt],
                ["McFadden R²", _f(mcf)],
                ["AIC", _f(aic, 2)],
                ["Classification accuracy", _f(acc, 3)],
            ],
            footnote=f"P(Y=1) = 1/(1 + exp(−(β₀ + β₁x))); OR {ci_pct}% CI is a "
                     "profile-likelihood interval for exp(β₁).",
        ),
    ]
    a0 = str(levels[0]) if len(levels) > 0 else "0"
    a1 = str(levels[1]) if len(levels) > 1 else "1"  # the modelled event (Y = 1)
    if r.get("tp") is not None:
        blocks.append(table(
            "Classification (threshold 0.5)",
            [{"name": "Predicted", "type": "str"},
             {"name": f"Actual {a0}", "type": "int"},
             {"name": f"Actual {a1}", "type": "int"}],
            [[f"Predicted {a0}", r.get("tn"), r.get("fn")],
             [f"Predicted {a1}", r.get("fp"), r.get("tp")]],
            footnote=f"Overall accuracy = {_f(acc, 3)}.",
        ))

    if p1 is not None and p1 < alpha:
        direction = "increases" if (b1 or 0) > 0 else "decreases"
        blocks.append(success(
            f"{pred} {direction} the odds of {dv} = {a1} significantly "
            f"(OR = {_f(or1, 3)} [{_f(orl1, 3)}, {_f(orh1, 3)}], p < {alpha})."))
    else:
        blocks.append(info(
            f"No significant effect of {pred} on the odds of {dv} = {a1} (α = {alpha})."))

    xs, ys = _lst(r, "x"), _lst(r, "y")
    xg, pg = _lst(r, "x_grid"), _lst(r, "probs")
    if xs and ys and xg and pg:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", name="Observed",
                                 marker=dict(size=6, color="rgba(100,150,255,0.6)")))
        fig.add_trace(go.Scatter(x=xg, y=pg, mode="lines", name="Sigmoid fit",
                                 line=dict(color="#E45756", width=3)))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=pred,
                          yaxis_title="Probability", yaxis=dict(range=[-0.05, 1.05]))
        blocks.append(figure("Sigmoid fit", fig))

    steps = _renumber([
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad H_1: \beta_1 \neq 0"),
        step(2, "Model the log-odds",
             rf"\ln\!\left(\frac{{p}}{{1-p}}\right) = \beta_0 + \beta_1 x"
             rf" = {_f(b0)} + ({_f(b1)})x"),
        step(3, "Wald standard error and z-statistic",
             rf"SE(\beta_1) = {_f(se1)}, \quad z = \frac{{{_f(b1)}}}{{{_f(se1)}}} = {_f(z1)}"),
        step(4, "Odds ratio", rf"OR = e^{{\beta_1}} = {_f(or1)}"),
        step(5, "p-value", format_p_value(p1)),
        step(6, "McFadden pseudo-R²",
             rf"R^2_{{McFadden}} = 1 - \frac{{LL_{{model}}}}{{LL_{{null}}}} = {_f(mcf)}"),
        _decision(p1, alpha),
    ])
    return result("logistic_regression", "Logistic Regression", blocks, steps=steps)


# ── multinomial logistic regression ──────────────────────────────────────────
def _assemble_multinomial(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    pred = _pred(params, r)
    rows = list(r.get("rows") or [])
    reference = str(r.get("reference") or "")
    body = []
    for row in rows:
        est = list(row.get("estimate") or [])
        slope = _at(est, 1)
        intercept = _at(est, 0)
        body.append([str(row.get("category")), slope, intercept,
                     _f(np.exp(slope)) if slope is not None else "—"])
    blocks: list[dict[str, Any]] = [
        table(
            "Multinomial Logistic Regression",
            [{"name": "Category", "type": "str"},
             {"name": f"β₁ ({pred})", "type": "float", "format": ".4f"},
             {"name": "Intercept", "type": "float", "format": ".4f"},
             {"name": "exp(β₁)", "type": "str"}],
            body,
            footnote=f"Reference-category softmax parameterization (reference: "
                     f"'{reference}'); maximum-likelihood fit.",
        ),
    ]
    blocks.append(info(
        "Each category is modeled relative to the reference class. Curves show "
        "predicted class probabilities across the predictor range."))

    xg = _lst(r, "x_grid")
    probs = list(r.get("probs") or [])
    cols = _lst(r, "prob_cols")
    if xg and probs and cols:
        fig = go.Figure()
        for j, c in enumerate(cols):
            fig.add_trace(go.Scatter(x=xg, y=[row[j] for row in probs],
                                     mode="lines", name=f"P({c})"))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=pred,
                          yaxis_title="Class probability", yaxis=dict(range=[0, 1]))
        blocks.append(figure("Predicted class probabilities", fig))

    blocks.append(table(
        "Model Fit & Likelihood-Ratio Test",
        [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
        [["n", str(r.get("n"))],
         ["Categories", str(len(_lst(r, "categories")) + 1)],
         ["AIC", _f(r.get("aic"), 2)],
         ["Log-likelihood", _f(r.get("ll_model"), 2)],
         ["LR χ²", _f(r.get("lr"))],
         ["LR df", str(r.get("lr_df"))],
         ["LR p-value", format_p_value(r.get("lr_p"))]],
        footnote="LR test compares the fitted model with the intercept-only model.",
    ))

    lr_p = r.get("lr_p")
    if lr_p is not None and lr_p < alpha:
        blocks.append(success(f"Model is significant overall (LR p < {alpha})."))
    else:
        blocks.append(info(f"Model is not significant overall (α = {alpha})."))

    est_body = [
        [str(row.get("category")),
         f"{_at(list(row.get('estimate') or []), 1):.4f}",
         f"{np.exp(_at(list(row.get('estimate') or []), 1)):.4f}"]
        for row in rows
    ]
    steps = _renumber([
        step(1, "State the hypotheses",
             r"H_0: \beta_j = 0 \text{ for all categories} \quad "
             r"H_1: \text{at least one } \beta_j \neq 0"),
        step(2, "Softmax model",
             r"P(Y = c \mid x) = \frac{e^{\beta_{0c} + \beta_{1c} x}}"
             r"{\sum_{k} e^{\beta_{0k} + \beta_{1k} x}}"),
        step(3, "Estimated coefficients", table={
            "columns": ["Category", f"β₁ ({pred})", "exp(β₁)"],
            "data": est_body,
        }),
        step(4, "Interpretation",
             subresult="exp(β₁) is the multiplicative change in the odds of each "
                       "category versus the reference class per unit increase in "
                       "the predictor."),
        step(5, "Likelihood-ratio test",
             rf"\chi^2 = {_f(r.get('lr'))}, \quad df = {r.get('lr_df')}, \quad "
             rf"p = {format_p_value(lr_p)}"),
        _decision(lr_p, alpha),
    ])
    return result("multinomial_logistic", "Multinomial Logistic Regression",
                  blocks, steps=steps)


# ── ordinal logistic regression ──────────────────────────────────────────────
def _assemble_ordinal(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    pred = _pred(params, r)
    est = _lst(r, "estimate")
    se = _lst(r, "se")
    t = _lst(r, "t")
    p = _lst(r, "p")
    orv = _lst(r, "or")
    b1, se1, t1, p1, or1 = _at(est, 0), _at(se, 0), _at(t, 0), _at(p, 0), _at(orv, 0)
    ll = r.get("loglik")
    thresholds = _lst(r, "thresholds")
    thr_names = _lst(r, "threshold_names")
    blocks: list[dict[str, Any]] = [
        table(
            "Ordinal Logistic Regression (proportional odds)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                [f"β ({pred})", _f(b1)],
                ["SE (β)", _f(se1)],
                ["t", _f(t1)],
                ["p-value", format_p_value(p1)],
                ["Odds ratio exp(β)", _f(or1)],
                ["n", str(r.get("n"))],
                ["Log-likelihood", _f(ll, 2)],
                ["AIC", _f(r.get("aic"), 2)],
            ],
            footnote="Proportional-odds (cumulative logit) model.",
        ),
    ]
    if thresholds:
        blocks.append(table(
            "Thresholds (cut points)",
            [{"name": "Threshold", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"}],
            [[str(thr_names[i]) if i < len(thr_names) else f"θ{i + 1}", thresholds[i]]
             for i in range(len(thresholds))],
        ))
    if or1 is not None and or1 > 1:
        blocks.append(info(
            f"Each unit increase in {pred} multiplies the odds of a higher "
            f"category by {_f(or1, 3)}."))

    xg = _lst(r, "x_grid")
    cum = list(r.get("cum") or [])
    levels = _lst(r, "levels")
    if xg and cum:
        fig = go.Figure()
        for j in range(len(cum[0])):
            label = f"P(Y ≤ {levels[j]})" if j < len(levels) else f"P(Y ≤ level {j + 1})"
            fig.add_trace(go.Scatter(x=xg, y=[row[j] for row in cum],
                                     mode="lines", name=label))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=pred,
                          yaxis_title="Cumulative probability",
                          yaxis=dict(range=[0, 1]))
        blocks.append(figure("Cumulative probability curves", fig))

    steps = _renumber([
        step(1, "State the hypotheses",
             r"H_0: \beta = 0 \quad H_1: \beta \neq 0"),
        step(2, "Proportional-odds (cumulative logit) model",
             r"\text{logit}\,P(Y \leq j) = \theta_j - \beta x"),
        step(3, "Coefficient and standard error",
             rf"\beta = {_f(b1)}, \quad SE(\beta) = {_f(se1)}"),
        step(4, "Odds ratio", rf"OR = e^{{\beta}} = {_f(or1)}"),
        step(5, "p-value", format_p_value(p1)),
        step(6, "Log-likelihood", rf"LL = {_f(ll)}"),
        _decision(p1, alpha),
    ])
    return result("ordinal_logistic", "Ordinal Logistic Regression",
                  blocks, steps=steps)


# ── Poisson regression ───────────────────────────────────────────────────────
def _assemble_poisson(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    pred = _pred(params, r)
    est = _lst(r, "estimate")
    se = _lst(r, "se")
    z = _lst(r, "z")
    p = _lst(r, "p")
    irr = _lst(r, "irr")
    b0, b1 = _at(est, 0), _at(est, 1)
    se1, z1, p1, irr1 = _at(se, 1), _at(z, 1), _at(p, 1), _at(irr, 1)
    blocks: list[dict[str, Any]] = [
        table(
            "Poisson Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", str(r.get("n"))],
                ["β₀ (Intercept)", _f(b0)],
                [f"β₁ ({pred})", _f(b1)],
                ["SE (β₁)", _f(se1)],
                ["exp(β₁) (rate ratio)", _f(irr1)],
                [f"p-value ({pred})", format_p_value(p1)],
                ["AIC", _f(r.get("aic"), 2)],
            ],
            footnote="log(λ) = β₀ + β₁x, fit by iteratively reweighted least squares.",
        ),
        table(
            "Dispersion & Deviance",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Residual df", str(r.get("df_residual"))],
                ["Deviance χ²", _f(r.get("deviance"))],
                ["Pearson χ²", _f(r.get("pearson"))],
                ["Deviance / df", _f(r.get("dispersion_deviance"), 3)],
                ["Pearson / df", _f(r.get("dispersion_pearson"), 3)],
            ],
            footnote="Values ≈ 1 indicate the Poisson variance assumption is "
                     "reasonable; > 1 signals over-dispersion.",
        ),
    ]
    if p1 is not None and p1 < alpha:
        blocks.append(success(f"Predictor effect is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant predictor effect (α = {alpha})."))

    xs, ys = _lst(r, "x"), _lst(r, "y")
    xg, mu = _lst(r, "x_grid"), _lst(r, "mu")
    if xs and ys and xg and mu:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", name="Observed",
                                 marker=dict(color="rgba(100,150,255,0.6)", size=6)))
        fig.add_trace(go.Scatter(x=xg, y=mu, mode="lines", name="Expected count",
                                 line=dict(color="#E45756", width=3)))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=pred,
                          yaxis_title=str(r.get("dv") or "count"))
        blocks.append(figure("Observed vs fitted counts", fig))

    steps = _renumber([
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad H_1: \beta_1 \neq 0"),
        step(2, "Log-linear model",
             rf"\ln(\lambda) = \beta_0 + \beta_1 x = {_f(b0)} + ({_f(b1)})x"),
        step(3, "Coefficient and standard error",
             rf"\beta_1 = {_f(b1)}, \quad SE(\beta_1) = {_f(se1)}"),
        step(4, "Rate ratio", rf"RR = e^{{\beta_1}} = {_f(irr1)}"),
        step(5, "Wald z-statistic",
             rf"z = \frac{{\beta_1}}{{SE(\beta_1)}} = {_f(z1)}"),
        step(6, "p-value", format_p_value(p1)),
        step(7, "Dispersion",
             rf"\text{{deviance}}/df = {_f(r.get('dispersion_deviance'), 3)}"),
        _decision(p1, alpha),
    ])
    return result("poisson_regression", "Poisson Regression", blocks, steps=steps)


# ── negative binomial regression ─────────────────────────────────────────────
def _assemble_negbin(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    pred = _pred(params, r)
    est = _lst(r, "estimate")
    se = _lst(r, "se")
    z = _lst(r, "z")
    p = _lst(r, "p")
    irr = _lst(r, "irr")
    b0, b1 = _at(est, 0), _at(est, 1)
    se1, z1, p1, irr1 = _at(se, 1), _at(z, 1), _at(p, 1), _at(irr, 1)
    disp = r.get("dispersion")
    theta = r.get("theta")
    blocks: list[dict[str, Any]] = [
        table(
            "Negative Binomial Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", str(r.get("n"))],
                ["β₀ (Intercept)", _f(b0)],
                [f"β₁ ({pred})", _f(b1)],
                ["SE (β₁)", _f(se1)],
                ["exp(β₁) (rate ratio)", _f(irr1)],
                ["α (dispersion)", _f(disp)],
                ["θ (size)", _f(theta, 3)],
                [f"p-value ({pred})", format_p_value(p1)],
                ["AIC", _f(r.get("aic"), 2)],
            ],
            footnote="Var(Y) = μ + αμ²; α → 0 reduces to Poisson.",
        ),
    ]
    if disp is not None and disp > 0.05:
        blocks.append(info(f"Dispersion α = {_f(disp)} indicates over-dispersion; "
                           "NB is appropriate."))
    else:
        blocks.append(info("Dispersion close to 0 — Poisson may suffice."))

    xs, ys = _lst(r, "x"), _lst(r, "y")
    xg, mu = _lst(r, "x_grid"), _lst(r, "mu")
    if xs and ys and xg and mu:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", name="Observed",
                                 marker=dict(color="rgba(100,150,255,0.6)", size=6)))
        fig.add_trace(go.Scatter(x=xg, y=mu, mode="lines", name="Expected count",
                                 line=dict(color="#E45756", width=3)))
        fig.update_layout(template="plotly_dark", height=420, xaxis_title=pred,
                          yaxis_title=str(r.get("dv") or "count"))
        blocks.append(figure("Observed vs fitted counts", fig))

    steps = _renumber([
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad H_1: \beta_1 \neq 0"),
        step(2, "Log-linear model",
             rf"\ln(\mu) = \beta_0 + \beta_1 x = {_f(b0)} + ({_f(b1)})x"),
        step(3, "Coefficient and standard error",
             rf"\beta_1 = {_f(b1)}, \quad SE(\beta_1) = {_f(se1)}"),
        step(4, "Rate ratio", rf"RR = e^{{\beta_1}} = {_f(irr1)}"),
        step(5, "Wald z-statistic",
             rf"z = \frac{{\beta_1}}{{SE(\beta_1)}} = {_f(z1)}"),
        step(6, "p-value", format_p_value(p1)),
        step(7, "Dispersion parameter",
             rf"\alpha = {_f(disp)}, \quad Var(Y) = \mu + \alpha \mu^2"),
        _decision(p1, alpha),
    ])
    return result("negative_binomial_regression", "Negative Binomial Regression",
                  blocks, steps=steps)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "logistic_regression": {
        "action": "logistic_regression",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_logistic(r, params),
    },
    "multinomial_logistic": {
        "action": "multinomial_logistic",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_multinomial(r, params),
    },
    "ordinal_logistic": {
        "action": "ordinal_logistic",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_ordinal(r, params),
    },
    "poisson_regression": {
        "action": "poisson_regression",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_poisson(r, params),
    },
    "negative_binomial_regression": {
        "action": "negative_binomial_regression",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": lambda action, r, params: _assemble_negbin(r, params),
    },
}

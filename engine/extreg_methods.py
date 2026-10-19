"""Result builders for the extended-regression tests migrated from Python to R.

Each builder receives the raw R payload (``engine/r_scripts/extreg.R``) and
reproduces the *original* Python test's block layout so the UI is unchanged —
only the numbers now come from R's canonical implementation.  Registered through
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


def _list(x: Any) -> list:
    if x is None:
        return []
    if isinstance(x, (list, tuple)):
        return list(x)
    return [x]


def _pred_figure(y, yhat, title) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=y, y=yhat, mode="markers",
                             marker=dict(color="rgba(100,150,255,0.75)", size=7)))
    lim = [float(min(min(y), min(yhat))), float(max(max(y), max(yhat)))]
    fig.add_trace(go.Scatter(x=lim, y=lim, mode="lines",
                             line=dict(color="#ff6b6b", dash="dash")))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title="Observed",
                      yaxis_title="Predicted", title=title)
    return fig


def _coef_rows(terms, coefs, se, p, ci_low=None, ci_high=None, include_ci=False):
    rows = []
    for i, term in enumerate(terms):
        est = coefs[i] if i < len(coefs) else None
        se_i = se[i] if i < len(se) else None
        p_i = p[i] if i < len(p) else None
        row = [str(term), est, se_i, format_p_value(p_i) if p_i is not None else "—"]
        if include_ci:
            lo = ci_low[i] if ci_low and i < len(ci_low) else None
            hi = ci_high[i] if ci_high and i < len(ci_high) else None
            row.append(f"[{_f(lo)}, {_f(hi)}]")
        rows.append(row)
    return rows


# ── penalised regression (glmnet) ───────────────────────────────────────────

def _assemble_penalized(r: dict[str, Any], params: dict[str, Any]) -> dict:
    model = str(r.get("model") or params.get("model") or "ridge")
    alpha = r.get("alpha", params.get("alpha"))
    preds = _list(r.get("preds"))
    coefs = _list(r.get("coefs"))
    intercept = r.get("intercept")
    r2 = r.get("r2")
    nz = r.get("nz")
    rows = [["(intercept)", intercept, "—"]]
    for i, p in enumerate(preds):
        c = coefs[i] if i < len(coefs) else None
        rows.append([p, c, "yes" if (c is not None and abs(c) > 1e-8) else "no"])
    blocks = [
        table(
            f"{model.title()} coefficients (α = {alpha})",
            [{"name": "Term", "type": "str"},
             {"name": "Coefficient", "type": "float", "format": ".4f"},
             {"name": "Selected", "type": "str"}],
            rows,
            footnote=f"R² (training) = {_f(r2, 4)}; {nz}/{len(preds)} predictors retained.",
        ),
    ]

    alphas = _list(r.get("alphas"))
    path = _list(r.get("path"))
    if alphas and path:
        fig = go.Figure()
        for i, p in enumerate(preds):
            ys = [row[i] if isinstance(row, (list, tuple)) and i < len(row)
                  else row for row in path]
            fig.add_trace(go.Scatter(x=alphas, y=ys, mode="lines", name=p))
        if alpha is not None:
            fig.add_vline(x=alpha, line_dash="dash", line_color="#ff6b6b")
        fig.update_layout(template="plotly_dark", height=400, xaxis_type="log",
                          xaxis_title="α (log)", yaxis_title="coefficient",
                          title="Regularisation path")
        blocks.append(figure("Coefficient path", fig))

    cv_lambda = _list(r.get("cv_lambda"))
    cv_cvm = _list(r.get("cv_cvm"))
    if cv_lambda and cv_cvm:
        cv_sd = _list(r.get("cv_cvsd"))
        fig = go.Figure()
        if cv_sd and len(cv_sd) == len(cv_cvm):
            fig.add_trace(go.Scatter(
                x=cv_lambda, y=[m + s for m, s in zip(cv_cvm, cv_sd)],
                mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(
                x=cv_lambda, y=[m - s for m, s in zip(cv_cvm, cv_sd)],
                mode="lines", line=dict(width=0), fill="tonexty",
                fillcolor="rgba(100,150,255,0.2)", showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=cv_lambda, y=cv_cvm, mode="lines",
                                 name="CV deviance"))
        lmin = r.get("cv_lambda_min")
        if lmin is not None:
            fig.add_vline(x=lmin, line_dash="dash", line_color="#ff6b6b",
                          annotation_text="λ min")
        fig.update_layout(template="plotly_dark", height=400, xaxis_type="log",
                          xaxis_title="λ (log)", yaxis_title="mean CV deviance",
                          title="Cross-validation curve")
        blocks.append(figure("Cross-validation curve", fig))

    y = _list(r.get("y"))
    yhat = _list(r.get("yhat"))
    if y and yhat:
        blocks.append(figure("Predicted vs observed",
                             _pred_figure(y, yhat, f"{model.title()} fit")))
    blocks.append(info("Lasso/elastic-net shrink some coefficients to **zero** "
                       "(variable selection); ridge shrinks but keeps all."))

    steps = [
        step(1, "Penalised least squares",
             r"\hat\beta = \arg\min_\beta \sum_i (y_i - x_i'\beta)^2 + \alpha P(\beta)"),
        step(2, "Penalty", r"P(\beta) = \|\beta\|_2^2\ (\text{ridge})"
             r"\ \text{or}\ (1-\lambda)\|\beta\|_2^2 + \lambda\|\beta\|_1\ (\text{elastic-net})"),
        step(3, "Chosen α", subresult=f"α = {alpha}, selected {nz}/{len(preds)} predictors"),
        step(4, "Training R²", subresult=f"{_f(r2, 4)}"),
    ]
    return result("penalized_regression",
                  f"Penalised Regression ({model}) — {params.get('dv')}",
                  blocks, steps=steps)


# ── robust regression (MASS::rlm) ───────────────────────────────────────────

def _assemble_robust(r: dict[str, Any], params: dict[str, Any]) -> dict:
    norm = str(r.get("norm") or params.get("norm") or "huber")
    terms = _list(r.get("terms"))
    rows = _coef_rows(terms, _list(r.get("coefs")), _list(r.get("se")), _list(r.get("p")))
    blocks = [
        table(
            f"Robust (M-estimator: {norm}) regression",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "p-value", "type": "str"}],
            rows,
            footnote="M-estimators down-weight outliers; SEs assume the robust scale.",
        ),
    ]
    y = _list(r.get("y"))
    yhat = _list(r.get("yhat"))
    if y and yhat:
        blocks.append(figure("Predicted vs observed",
                             _pred_figure(y, yhat, f"Robust fit ({norm})")))
    blocks.append(info("Use robust regression when outliers or heavy-tailed errors "
                       "distort OLS."))
    steps = [
        step(1, "Minimise a robust loss",
             r"\hat\beta = \arg\min_\beta \sum_i \rho\!\left(\frac{y_i - x_i'\beta}{\hat\sigma}\right)"),
        step(2, "Influence function", subresult=f"{norm} (bounded influence)"),
        step(3, "Scale", subresult=f"σ̂ = {_f(r.get('scale'))}"),
    ]
    return result("robust_regression",
                  f"Robust Regression ({norm}) — {params.get('dv')}",
                  blocks, steps=steps)


# ── quantile regression (quantreg::rq) ──────────────────────────────────────

def _assemble_quantile(r: dict[str, Any], params: dict[str, Any]) -> dict:
    tau = r.get("tau", params.get("quantile"))
    terms = _list(r.get("terms"))
    rows = _coef_rows(terms, _list(r.get("coefs")), _list(r.get("se")),
                      _list(r.get("p")), _list(r.get("ci_low")),
                      _list(r.get("ci_high")), include_ci=True)
    n = r.get("n")
    pr2 = r.get("pseudo_r2")
    blocks = [
        table(
            f"Quantile regression (τ = {tau})",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "p-value", "type": "str"},
             {"name": "95% CI", "type": "str"}],
            rows,
            footnote=f"n = {n}; pseudo-R² = {_f(pr2, 4)}.",
        ),
    ]
    y = _list(r.get("y"))
    yhat = _list(r.get("yhat"))
    if y and yhat:
        blocks.append(figure("Predicted vs observed",
                             _pred_figure(y, yhat, f"Quantile τ = {tau}")))
    blocks.append(info(f"Estimates the **{float(tau):.0%} conditional quantile** of "
                       f"{params.get('dv')} — robust to outliers and "
                       "heteroscedasticity; at τ = 0.5 it is median regression."))
    steps = [
        step(1, "Minimise the asymmetric absolute loss",
             r"\hat\beta = \arg\min_\beta \sum_i \rho_\tau(y_i - x_i'\beta)"),
        step(2, "Check loss", r"\rho_\tau(u) = u(\tau - I(u<0))"),
        step(3, "Quantile", subresult=f"τ = {tau}"),
    ]
    return result("quantile_regression",
                  f"Quantile Regression (τ={tau}) — {params.get('dv')}",
                  blocks, steps=steps)


# ── Tobit / censored regression (AER::tobit) ────────────────────────────────

def _limit(v: Any) -> str:
    return "None" if v is None else f"{float(v):g}"


def _assemble_tobit(r: dict[str, Any], params: dict[str, Any]) -> dict:
    terms = _list(r.get("terms"))
    rows = _coef_rows(terms, _list(r.get("coefs")), _list(r.get("se")), _list(r.get("p")))
    blocks = [
        table(
            "Tobit (censored regression) coefficients",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "p-value", "type": "str"}],
            rows,
            footnote=f"left-censored at {_limit(r.get('lower'))} "
                     f"(n = {r.get('n_left')}); right-censored at "
                     f"{_limit(r.get('upper'))} (n = {r.get('n_right')}); "
                     f"uncensored n = {r.get('n_uncensored')}.",
        ),
    ]
    y = _list(r.get("y"))
    yhat = _list(r.get("yhat"))
    if y and yhat:
        blocks.append(figure("Predicted vs observed", _pred_figure(y, yhat, "Tobit fit")))
    blocks.append(info("Tobit models a **latent** outcome that is only observed within "
                       "limits (e.g. a detection floor). OLS on the censored values "
                       "is biased."))
    steps = [
        step(1, "Latent model", r"y^* = x'\beta + \varepsilon, \quad \varepsilon \sim N(0,\sigma^2)"),
        step(2, "Observed value", subresult="y = max(lower, min(upper, y*))"),
        step(3, "Censored log-likelihood",
             r"\ln L = \sum_{uncens}\ln\phi(z_i) + \sum_{left}\ln\Phi\!\left(\tfrac{L-\mu_i}{\sigma}\right)"
             r" + \sum_{right}\ln\!\left[1-\Phi\!\left(\tfrac{U-\mu_i}{\sigma}\right)\right]"),
        step(4, "Fit by maximum likelihood", subresult=f"σ̂ = {_f(r.get('sigma'))}"),
    ]
    return result("tobit_regression", f"Tobit Regression — {params.get('dv')}",
                  blocks, steps=steps)


# ── beta regression (betareg::betareg) ──────────────────────────────────────

def _assemble_beta(r: dict[str, Any], params: dict[str, Any]) -> dict:
    terms = _list(r.get("terms"))
    rows = _coef_rows(terms, _list(r.get("coefs")), _list(r.get("se")), _list(r.get("p")))
    blocks = [
        table(
            "Beta regression — mean model (logit link)",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "p-value", "type": "str"}],
            rows,
            footnote=f"pseudo-R² = {_f(r.get('pseudo_r2'), 4)}.",
        ),
    ]
    y = _list(r.get("y"))
    yhat = _list(r.get("yhat"))
    if y and yhat:
        blocks.append(figure("Predicted vs observed",
                             _pred_figure(y, yhat, "Beta regression")))
    blocks.append(info("Beta regression models a **bounded proportion** directly "
                       "(logit link), avoiding the artefacts of OLS on (0,1) data."))
    phi = r.get("phi")
    steps = [
        step(1, "Model the mean with a logit link",
             r"\log\!\frac{\mu_i}{1-\mu_i} = x_i'\beta"),
        step(2, "Beta likelihood", r"y_i \sim \mathrm{Beta}(\mu_i\phi,\ (1-\mu_i)\phi)"),
        step(3, "Precision parameter φ",
             subresult=f"φ̂ = {_f(phi)}" if phi is not None else "—"),
    ]
    return result("beta_regression", f"Beta Regression — {params.get('dv')}",
                  blocks, steps=steps)


# ── zero-inflated regression (pscl::zeroinfl) ───────────────────────────────

def _assemble_zero_inflated(r: dict[str, Any], params: dict[str, Any]) -> dict:
    model = str(r.get("model") or params.get("model") or "poisson")
    terms = _list(r.get("terms"))
    rows = _coef_rows(terms, _list(r.get("coefs")), _list(r.get("se")), _list(r.get("p")))
    blocks = [
        table(
            f"Zero-inflated {model} coefficients",
            [{"name": "Term", "type": "str"},
             {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "p-value", "type": "str"}],
            rows,
            footnote="Terms prefixed 'inflate_' model the probability of a "
                     "**structural zero**; the rest model the count mean.",
        ),
    ]
    y = _list(r.get("y"))
    yhat = _list(r.get("yhat"))
    if y and yhat:
        blocks.append(figure("Predicted vs observed counts",
                             _pred_figure(y, yhat, "Zero-inflated fit")))

    fit_rows = [
        ["Log-likelihood", _f(r.get("loglik"), 3)],
        ["AIC", _f(r.get("aic"), 3)],
        ["Vuong z (vs. plain " + model + ")", _f(r.get("vuong_z"), 3)],
        ["Vuong p-value", format_p_value(r.get("vuong_p"))],
    ]
    blocks.append(table(
        "Model fit",
        [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
        fit_rows,
        footnote="The Vuong test compares this zero-inflated model with the "
                 "corresponding plain count model (positive z favours zero-inflation).",
    ))

    blocks.append(info("Use when there are **more zeros than a plain Poisson/NegBinom "
                       "predicts** (two processes: never-happens vs happens-and-counts)."))
    steps = [
        step(1, "Two-part mean", r"E[y] = (1-\pi)\,\mu, \quad \mu = e^{x'\beta}"),
        step(2, "Zero-inflation part", r"\mathrm{logit}(\pi) = z'\gamma"),
        step(3, "Fit both parts by maximum likelihood", subresult=f"n = {r.get('n')}"),
    ]
    return result("zero_inflated_regression", f"Zero-Inflated {model} — {params.get('dv')}",
                  blocks, steps=steps)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "penalized_regression": {
        "action": "penalized_regression",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["model", "alpha", "l1_ratio", "standardize"],
        "builder": lambda action, r, params: _assemble_penalized(r, params),
    },
    "robust_regression": {
        "action": "robust_regression",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["norm"],
        "builder": lambda action, r, params: _assemble_robust(r, params),
    },
    "quantile_regression": {
        "action": "quantile_regression",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["quantile", "alpha"],
        "builder": lambda action, r, params: _assemble_quantile(r, params),
    },
    "tobit_regression": {
        "action": "tobit_regression",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["lower", "upper", "alpha"],
        "builder": lambda action, r, params: _assemble_tobit(r, params),
    },
    "beta_regression": {
        "action": "beta_regression",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": [],
        "builder": lambda action, r, params: _assemble_beta(r, params),
    },
    "zero_inflated_regression": {
        "action": "zero_inflated_regression",
        "roles": ["dv"],
        "multi": ["predictors", "inflate"],
        "options": ["model"],
        "builder": lambda action, r, params: _assemble_zero_inflated(r, params),
    },
}

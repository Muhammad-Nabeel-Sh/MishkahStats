"""Nonlinear curve fitting & dose–response (P1 core).

A general nonlinear least-squares fitter over a set of common models, plus
4PL/5PL dose–response curves (EC50/IC50). Pure Python (scipy.optimize).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps
from scipy.optimize import curve_fit
import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, success, table, warning, num


def _xy(df, x_col, y_col):
    for c in (x_col, y_col):
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[[x_col, y_col]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 4:
        raise ValueError("Need at least 4 complete (x, y) points.")
    return sub[x_col].to_numpy(float), sub[y_col].to_numpy(float)


def _logistic_jac(x, L, k, x0):
    e = np.exp(-k * (x - x0))
    d = (1 + e) ** 2
    return np.column_stack([1 / (1 + e), L * e * (x - x0) / d, -L * e * k / d])


# model name -> (function, exact Jacobian, param names, initial-guess fn,
# needs positive x). The exact Jacobians let the optimiser locate the minimum
# about two significant digits more precisely than finite differences (NIST
# StRD DanWood 9.2 -> 10.8 digits) and make the result less platform-dependent.
MODELS: dict[str, dict] = {
    "exponential_growth": {
        "fn": lambda x, a, b: a * np.exp(b * x),
        "jac": lambda x, a, b: np.column_stack([np.exp(b * x), a * x * np.exp(b * x)]),
        "params": ["a", "b"],
        "p0": lambda x, y: [max(y.max(), 1e-3), 0.1],
    },
    "exponential_decay": {
        "fn": lambda x, a, b, c: a * np.exp(-b * x) + c,
        "jac": lambda x, a, b, c: np.column_stack(
            [np.exp(-b * x), -a * x * np.exp(-b * x), np.ones_like(x)]),
        "params": ["a", "b", "c"],
        "p0": lambda x, y: [y.max() - y.min() + 1e-3, 0.1, y.min()],
    },
    "power": {
        "fn": lambda x, a, b: a * np.power(x, b),
        "jac": lambda x, a, b: np.column_stack(
            [np.power(x, b), a * np.power(x, b) * np.log(x)]),
        "params": ["a", "b"],
        "p0": lambda x, y: [max(y.max(), 1e-3), 1.0],
        "positive_x": True,
    },
    "logarithmic": {
        "fn": lambda x, a, b: a + b * np.log(x),
        "jac": lambda x, a, b: np.column_stack([np.ones_like(x), np.log(x)]),
        "params": ["a", "b"],
        "p0": lambda x, y: [y.mean(), 1.0],
        "positive_x": True,
    },
    "michaelis_menten": {
        "fn": lambda x, vmax, km: vmax * x / (km + x),
        "jac": lambda x, vmax, km: np.column_stack([x / (km + x), -vmax * x / (km + x) ** 2]),
        "params": ["Vmax", "Km"],
        "p0": lambda x, y: [y.max(), float(np.median(x))],
        "positive_x": True,
    },
    "logistic": {
        "fn": lambda x, L, k, x0: L / (1 + np.exp(-k * (x - x0))),
        "jac": _logistic_jac,
        "params": ["L", "k", "x0"],
        "p0": lambda x, y: [y.max(), 1.0, float(np.median(x))],
    },
}

MODEL_LABELS = {
    "exponential_growth": "Exponential growth  y = a·e^(bx)",
    "exponential_decay": "Exponential decay  y = a·e^(−bx) + c",
    "power": "Power  y = a·x^b",
    "logarithmic": "Logarithmic  y = a + b·ln(x)",
    "michaelis_menten": "Michaelis–Menten  y = Vmax·x/(Km + x)",
    "logistic": "Logistic  y = L/(1 + e^(−k(x−x0)))",
}


def _fit(fn, x, y, p0, n_params, jac=None):
    # Tight convergence tolerances: the defaults (1.5e-8) stop at ~8 significant
    # digits on the NIST StRD problems; these reach ~10+ at negligible cost.
    popt, pcov = curve_fit(fn, x, y, p0=p0, jac=jac, maxfev=20000,
                           ftol=1e-14, xtol=1e-14, gtol=1e-14)
    resid = y - fn(x, *popt)
    ss_res = float((resid ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    n = len(x)
    dof = max(n - n_params, 1)
    mse = ss_res / dof
    rmse = math.sqrt(mse)
    se = np.sqrt(np.diag(pcov))
    aicc = n * math.log(ss_res / n) + 2 * n_params + (2 * n_params * (n_params + 1)) / max(n - n_params - 1, 1) if ss_res > 0 else np.nan
    return popt, se, r2, rmse, dof, resid, aicc


def nonlinear_curve_fit(df, dataset_id, x_col, y_col, model: str = "exponential_decay",
                        alpha: float = 0.05, **_):
    if model not in MODELS:
        raise ValueError(f"Unknown model: {model}")
    spec = MODELS[model]
    x, y = _xy(df, x_col, y_col)
    if spec.get("positive_x") and (x <= 0).any():
        raise ValueError(f"Model '{model}' requires positive x values.")

    fn, params = spec["fn"], spec["params"]
    popt, se, r2, rmse, dof, resid, aicc = _fit(fn, x, y, spec["p0"](x, y), len(params),
                                                jac=spec.get("jac"))
    tcrit = sps.t.ppf(1 - alpha / 2, dof)
    rows = [[p, float(popt[i]), float(se[i]), float(popt[i] - tcrit * se[i]),
             float(popt[i] + tcrit * se[i])] for i, p in enumerate(params)]

    blocks = [
        table(
            f"Fitted parameters — {MODEL_LABELS[model]}",
            [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "95% CI low", "type": "float", "format": ".4f"},
             {"name": "95% CI high", "type": "float", "format": ".4f"}],
            rows,
            footnote=f"Nonlinear least squares · n = {len(x)} · df = {dof}.",
        ),
        table(
            "Goodness of fit",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["R²", num(r2, ".4f")], ["RMSE", num(rmse, ".4f")], ["AICc", f"{aicc:.2f}" if np.isfinite(aicc) else "—"]],
        ),
    ]

    xs = np.linspace(x.min(), x.max(), 200)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Data",
                             marker=dict(color="rgba(100,150,255,0.75)", size=8)))
    fig.add_trace(go.Scatter(x=xs, y=fn(xs, *popt), mode="lines", name="Fit",
                             line=dict(color="#f58518", width=3)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=x_col, yaxis_title=y_col,
                      title=f"{model} fit (R² = {r2:.3f})")
    blocks.append(figure("Fitted curve", fig))

    res_fig = go.Figure(go.Scatter(x=fn(x, *popt), y=resid, mode="markers",
                                   marker=dict(color="#8a7bff", size=7)))
    res_fig.add_hline(y=0, line_dash="dash", line_color="#ff6b6b")
    res_fig.update_layout(template="plotly_dark", height=340, xaxis_title="Fitted value",
                          yaxis_title="Residual", title="Residuals vs fitted")
    blocks.append(figure("Residual plot", res_fig))

    blocks.append(success(f"{MODEL_LABELS[model]} fits with R² = {r2:.3f}.") if r2 >= 0.8
                  else warning(f"Fit is modest (R² = {r2:.3f}) — inspect the residual plot for structure."))

    steps = [
        step(1, "Model", subresult=MODEL_LABELS[model]),
        step(2, "Minimise the residual sum of squares",
             r"\hat{\theta} = \arg\min_\theta \sum_i (y_i - f(x_i;\theta))^2"),
        step(3, "Parameter estimates",
             subresult=", ".join(f"{p} = {popt[i]:.4g}" for i, p in enumerate(params))),
        step(4, "Goodness of fit",
             r"R^2 = 1 - \frac{SS_{res}}{SS_{tot}} = " + f"{r2:.4f}"),
    ]
    return result("nonlinear_curve_fit", f"Nonlinear Fit — {y_col} vs {x_col}", blocks,
                  dataset_id, steps=steps)


def _four_pl(x, bottom, top, ec50, hill):
    x = np.asarray(x, dtype=float)
    return bottom + (top - bottom) / (1.0 + (ec50 / x) ** hill)


def _five_pl(x, bottom, top, ec50, hill, asym):
    x = np.asarray(x, dtype=float)
    return bottom + (top - bottom) / ((1.0 + (ec50 / x) ** hill) ** asym)


def dose_response(df, dataset_id, x_col, y_col, model: str = "4pl",
                  alpha: float = 0.05, **_):
    x, y = _xy(df, x_col, y_col)
    if (x <= 0).any():
        raise ValueError("Dose–response requires positive concentration/dose values.")
    five = model == "5pl"
    fn = _five_pl if five else _four_pl
    params = ["Bottom", "Top", "EC50", "Hill"] + (["Asymmetry"] if five else [])
    p0 = [y.min(), y.max(), float(np.median(x)), 1.0] + ([1.0] if five else [])
    popt, se, r2, rmse, dof, resid, aicc = _fit(fn, x, y, p0, len(params))
    popt, se = np.array(popt, dtype=float), np.array(se, dtype=float)
    if not five and popt[0] > popt[1]:
        # A falling curve: the same 4PL with Bottom and Top swapped and the Hill slope
        # negated, so Bottom is always the lower asymptote and Hill < 0 means falling.
        popt[[0, 1]] = popt[[1, 0]]
        se[[0, 1]] = se[[1, 0]]
        popt[3] = -popt[3]
    tcrit = sps.t.ppf(1 - alpha / 2, dof)
    rows = [[p, float(popt[i]), float(se[i]), float(popt[i] - tcrit * se[i]),
             float(popt[i] + tcrit * se[i])] for i, p in enumerate(params)]

    ec50 = float(popt[2])
    blocks = [
        table(
            f"{model.upper()} dose–response parameters",
            [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "95% CI low", "type": "float", "format": ".4f"},
             {"name": "95% CI high", "type": "float", "format": ".4f"}],
            rows,
            footnote=f"EC50 = the concentration giving half-maximal response · n = {len(x)}.",
        ),
        table(
            "Goodness of fit",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["R²", num(r2, ".4f")], ["RMSE", num(rmse, ".4f")], ["AICc", f"{aicc:.2f}" if np.isfinite(aicc) else "—"]],
        ),
    ]
    # log-x figure (typical for dose–response)
    xs = np.logspace(math.log10(x.min()), math.log10(x.max()), 200)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Data",
                             marker=dict(color="rgba(100,150,255,0.75)", size=8)))
    fig.add_trace(go.Scatter(x=xs, y=fn(xs, *popt), mode="lines", name="Fit",
                             line=dict(color="#f58518", width=3)))
    fig.add_vline(x=ec50, line_dash="dash", line_color="#21c354",
                  annotation_text=f"EC50 = {ec50:.3g}", annotation_position="top")
    fig.update_layout(template="plotly_dark", height=440, xaxis_type="log",
                      xaxis_title=f"{x_col} (log scale)", yaxis_title=y_col,
                      title=f"{model.upper()} fit (EC50 = {ec50:.4g}, R² = {r2:.3f})")
    blocks.append(figure("Dose–response curve", fig))

    blocks.append(success(f"EC50 = {ec50:.4g} (95% CI "
                          f"{popt[2] - tcrit * se[2]:.4g}–{popt[2] + tcrit * se[2]:.4g}); R² = {r2:.3f}."))

    steps = [
        step(1, "Model",
             r"y = Bottom + \frac{Top-Bottom}{1 + (EC_{50}/x)^{Hill}}" if not five
             else r"y = Bottom + \frac{Top-Bottom}{(1 + (EC_{50}/x)^{Hill})^{Asym}}"),
        step(2, "Fit by nonlinear least squares", subresult=f"n = {len(x)}, df = {dof}"),
        step(3, "Half-maximal concentration",
             rf"EC_{{50}} = {ec50:.4g} \; [95\%\, CI: {popt[2] - tcrit * se[2]:.4g} - {popt[2] + tcrit * se[2]:.4g}]"),
        step(4, "Goodness of fit", r"R^2 = " + f"{r2:.4f}"),
    ]
    return result("dose_response", f"Dose–Response ({model.upper()}) — {y_col} vs {x_col}",
                  blocks, dataset_id, steps=steps)

"""Ported regression & correlation tests (Phase 3 batch 5a).

Pure functions `df, spec -> Result`, mirroring the legacy widgets' compute
(features/widgets/regression.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps
from scipy.optimize import brentq, minimize_scalar
from scipy.special import expit

from results import figure, format_p_value, info, result, step, success, table, warning, num


def newton_finish(model, res):
    """Finish a statsmodels BFGS fit with Newton steps (BFGS leaves 3-6 correct digits).

    Keeps ``res`` if Newton fails, does not converge or lowers the likelihood.
    """
    try:
        out = model.fit(method="newton", start_params=res.params, maxiter=50, tol=1e-8, disp=False)
    except Exception:
        return res
    good = out.mle_retvals.get("converged") and np.isfinite(out.llf) and out.llf >= res.llf - 1e-6
    return out if good else res


def _two_numeric(df, x_col, y_col):
    for col in (x_col, y_col):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[x_col, y_col]].dropna()
    if len(sub) < 3:
        raise ValueError("Need at least 3 complete observations.")
    return sub[x_col].to_numpy(dtype=float), sub[y_col].to_numpy(dtype=float)


def _scatter_with_line(x, y, col_names, title, line_name=None):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Data",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8)))
    slope, intercept, *_ = sps.linregress(x, y)
    xs = np.array([x.min(), x.max()])
    fig.add_trace(go.Scatter(x=xs, y=intercept + slope * xs, mode="lines",
                             name=line_name or f"ŷ = {intercept:.2f} + {slope:.2f}x",
                             line=dict(color="#E45756", width=2, dash="dash")))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=col_names[0], yaxis_title=col_names[1],
                      title=title)
    return fig


def pearson_correlation(df, dataset_id, x_col, y_col, alpha: float = 0.05, **_):
    x, y = _two_numeric(df, x_col, y_col)
    r, p = sps.pearsonr(x, y)
    n = len(x)

    blocks = [
        table(
            "Summary Statistics",
            [{"name": "Variable", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[x_col, n, np.mean(x), np.std(x, ddof=1)],
             [y_col, n, np.mean(y), np.std(y, ddof=1)]],
        ),
        table(
            "Pearson Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["r", num(r, ".4f")],
                ["R²", num(r**2, ".4f")],
                ["p-value", format_p_value(p)],
                ["n", f"{n}"],
            ],
            footnote="Measures the linear relationship between two continuous variables.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Correlation is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant linear correlation (α = {alpha})."))

    blocks.append(figure("Scatter with regression line",
                         _scatter_with_line(x, y, (x_col, y_col),
                                            f"r = {r:.3f}, n = {n}")))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \rho = 0 \quad \text{vs} \quad H_1: \rho \neq 0"),
        step(2, "Compute the Pearson correlation coefficient",
             rf"r = \frac{{\sum (x_i - \bar{{x}})(y_i - \bar{{y}})}}"
             rf"{{\sqrt{{\sum (x_i - \bar{{x}})^2 \sum (y_i - \bar{{y}})^2}}}} = {r:.4f}"),
        step(3, "Coefficient of determination",
             rf"R^2 = r^2 = ({r:.4f})^2 = {r**2:.4f}"),
        step(4, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(5, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("pearson_correlation", "Pearson Correlation", blocks,
                  dataset_id=dataset_id, steps=steps)


def spearman_correlation(df, dataset_id, x_col, y_col, alpha: float = 0.05, **_):
    x, y = _two_numeric(df, x_col, y_col)
    rho, p = sps.spearmanr(x, y)
    r_pearson, _ = sps.pearsonr(x, y)

    blocks = [
        table(
            "Spearman Rank Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["ρ (Spearman)", num(rho, ".4f")],
                ["r (Pearson, for comparison)", num(r_pearson, ".4f")],
                ["p-value", format_p_value(p)],
                ["n", f"{len(x)}"],
            ],
            footnote="Nonparametric; measures monotonic association on ranks.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Rank correlation is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant monotonic association (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Data",
                             marker=dict(color="rgba(100,200,150,0.6)", size=6)))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=x_col, yaxis_title=y_col,
                      title=f"Spearman ρ = {rho:.3f}")
    blocks.append(figure("Scatter", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \rho_s = 0 \quad \text{vs} \quad H_1: \rho_s \neq 0"),
        step(2, "Convert both variables to ranks",
             subresult=f"n = {len(x)} observations ranked independently."),
        step(3, "Compute Spearman's rank correlation",
             rf"\rho_s = 1 - \frac{{6 \sum d_i^2}}{{n(n^2 - 1)}} = {rho:.4f}"),
        step(4, "Comparison with Pearson's r",
             rf"r = {r_pearson:.4f}, \quad \rho_s = {rho:.4f}"),
        step(5, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("spearman_correlation", "Spearman Rank Correlation", blocks,
                  dataset_id=dataset_id, steps=steps)


def kendall_tau_b(df, dataset_id, x_col, y_col, alpha: float = 0.05, **_):
    x, y = _two_numeric(df, x_col, y_col)
    tau, p = sps.kendalltau(x, y)
    r_pearson, _ = sps.pearsonr(x, y)
    rho, _ = sps.spearmanr(x, y)

    blocks = [
        table(
            "Kendall's Tau-b",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["τ-b (Kendall)", num(tau, ".4f")],
                ["p-value", format_p_value(p)],
                ["n", f"{len(x)}"],
            ],
        ),
        table(
            "Comparison with Other Measures",
            [{"name": "Measure", "type": "str"}, {"name": "Value", "type": "str"},
             {"name": "Type", "type": "str"}],
            [
                ["Pearson's r", num(r_pearson, ".4f"), "Linear (parametric)"],
                ["Spearman's ρ", num(rho, ".4f"), "Monotonic (nonparametric)"],
                ["Kendall's τ-b", num(tau, ".4f"), "Concordant pairs (nonparametric)"],
            ],
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Association is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant association (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Data",
                             marker=dict(color="rgba(200,150,100,0.6)", size=7)))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=x_col, yaxis_title=y_col,
                      title=f"Kendall's τ-b = {tau:.3f}")
    blocks.append(figure("Scatter", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \tau = 0 \quad \text{vs} \quad H_1: \tau \neq 0"),
        step(2, "Count concordant and discordant pairs",
             subresult=f"n = {len(x)} observations."),
        step(3, "Compute Kendall's tau-b",
             rf"\tau_b = \frac{{C - D}}{{\sqrt{{(n_0 - n_1)(n_0 - n_2)}}}} = {tau:.4f}"),
        step(4, "Comparison with other measures",
             rf"r = {r_pearson:.4f}, \quad \rho = {rho:.4f}, \quad \tau_b = {tau:.4f}"),
        step(5, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("kendall_tau_b", "Kendall's Tau-b", blocks,
                  dataset_id=dataset_id, steps=steps)


def point_biserial(df, dataset_id, dv, group, alpha: float = 0.05, **_):
    for col in (dv, group):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, group]].dropna()
    levels = sub[group].unique().tolist()
    if len(levels) != 2:
        raise ValueError("Point-Biserial Correlation needs a binary grouping variable.")
    g0 = sub[sub[group] == levels[0]][dv].to_numpy(dtype=float)
    g1 = sub[sub[group] == levels[1]][dv].to_numpy(dtype=float)
    binary = np.concatenate([np.zeros(len(g0)), np.ones(len(g1))])
    y = np.concatenate([g0, g1])

    # Constant DV across groups → correlation is undefined and scipy's
    # pointbiserialr / ttest_ind raise on a zero standard deviation.
    if len(y) < 2 or np.std(y) == 0:
        r_pb, p = np.nan, np.nan
        t_ind, p_ind = np.nan, np.nan
        blocks_note = [warning("The dependent variable is constant in the data, "
                               "so a correlation cannot be computed.")]
    else:
        r_pb, p = sps.pointbiserialr(binary, y)
        try:
            t_ind, p_ind = sps.ttest_ind(g0, g1)
        except (ZeroDivisionError, ValueError):
            t_ind, p_ind = np.nan, np.nan
        blocks_note = []

    blocks = list(blocks_note) + [
        table(
            "Group Statistics",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Mean", "type": "float", "format": ".3f"},
             {"name": "SD", "type": "float", "format": ".3f"}],
            [[str(levels[0]), len(g0), np.mean(g0), np.std(g0, ddof=1)],
             [str(levels[1]), len(g1), np.mean(g1), np.std(g1, ddof=1)]],
        ),
        table(
            "Point-Biserial Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["r_pb", f"{r_pb:.4f}" if np.isfinite(r_pb) else "—"],
                ["R² (variance explained)", f"{r_pb**2:.4f}" if np.isfinite(r_pb) else "—"],
                ["p-value", format_p_value(p) if np.isfinite(p) else "—"],
                ["t (independent, for comparison)", f"{t_ind:.4f}" if np.isfinite(t_ind) else "—"],
                ["t-test p-value", format_p_value(p_ind) if np.isfinite(p_ind) else "—"],
            ],
            footnote=f"Equivalent to Pearson's r between '{dv}' and a 0/1 indicator of '{group}'.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Point-biserial correlation is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant point-biserial correlation (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Box(y=g0, name=str(levels[0]), boxmean="sd"))
    fig.add_trace(go.Box(y=g1, name=str(levels[1]), boxmean="sd"))
    fig.update_layout(template="plotly_dark", height=400, yaxis_title=dv,
                      title=f"Point-biserial r = {r_pb:.3f}")
    blocks.append(figure("Boxplots", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: r_{pb} = 0 \quad \text{vs} \quad H_1: r_{pb} \neq 0"),
        step(2, "Group means",
             subresult=f"{levels[0]}: {np.mean(g0):.4f}; {levels[1]}: {np.mean(g1):.4f}"),
        step(3, "Compute the point-biserial correlation",
             rf"r_{{pb}} = \frac{{\bar{{x}}_1 - \bar{{x}}_0}}{{s_y}} \sqrt{{p(1-p)}} = {r_pb:.4f}"),
        step(4, "Variance explained",
             rf"R^2 = r_{{pb}}^2 = {r_pb**2:.4f}"),
        step(5, "Equivalence to the independent t-test",
             rf"t = {t_ind:.4f}, \quad p = {p_ind:.6f}"),
        step(6, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("point_biserial", "Point-Biserial Correlation", blocks,
                  dataset_id=dataset_id, steps=steps)


def _require_binary(y, name):
    uniq = np.unique(y)
    if len(uniq) != 2:
        raise ValueError(f"Outcome '{name}' must be binary.")
    return (y == uniq[1]).astype(float)


def _logit_mle(y_bin, X):
    """Unpenalised binary-logit MLE (Newton–Raphson), as R's glm(binomial).

    ``X`` excludes the intercept. Raises ValueError when the fit does not
    converge, which in practice means (quasi-)complete separation.
    """
    import warnings

    import statsmodels.api as sm

    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = sm.Logit(y_bin, sm.add_constant(X, has_constant="add")).fit(
                method="newton", maxiter=100, disp=False)
        converged = model.mle_retvals.get("converged", False) and np.all(np.isfinite(model.params))
    except np.linalg.LinAlgError:  # singular information matrix under separation
        converged = False
    if not converged:
        raise ValueError(
            "Maximum-likelihood fit did not converge, usually because the outcome is "
            "(quasi-)perfectly separated by the predictor. Use Firth's penalised "
            "logistic regression instead.")
    return model


def logistic_regression(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    x = pd.to_numeric(df[predictor], errors="coerce")
    sub = pd.DataFrame({"x": x, "y": df[dv]}).dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    y_bin = _require_binary(sub["y"].to_numpy(), dv)
    event = str(np.unique(sub["y"].to_numpy())[1])  # the level modelled as Y = 1
    X = sub["x"].to_numpy(dtype=float).reshape(-1, 1)
    model = _logit_mle(y_bin, X)
    intercept, coef = float(model.params[0]), float(model.params[1])
    y_prob = np.asarray(model.predict())

    ll_null = -np.sum(y_bin * np.log(np.mean(y_bin) + 1e-12)
                      + (1 - y_bin) * np.log(1 - np.mean(y_bin) + 1e-12))
    ll_model = -np.sum(y_bin * np.log(np.clip(y_prob, 1e-12, 1))
                       + (1 - y_bin) * np.log(np.clip(1 - y_prob, 1e-12, 1)))
    pseudo_r2 = 1 - ll_model / ll_null if ll_null > 0 else np.nan

    # Wald test for β₁ from the observed Fisher information (IRLS weights).
    eta = intercept + coef * X[:, 0]
    p_fit = np.clip(expit(eta), 1e-12, 1 - 1e-12)
    W = p_fit * (1 - p_fit)
    Xd = np.column_stack([np.ones_like(X[:, 0]), X[:, 0]])
    fisher = Xd.T @ (W[:, None] * Xd)
    try:
        se_coef = float(np.sqrt(np.linalg.inv(fisher)[1, 1]))
    except np.linalg.LinAlgError:
        se_coef = np.nan
    z_wald = coef / se_coef if np.isfinite(se_coef) and se_coef > 0 else np.nan
    p_wald = 2 * (1 - sps.norm.cdf(abs(z_wald))) if np.isfinite(z_wald) else np.nan

    # Profile-likelihood CI for β₁ (hence for exp(β₁)).
    def _ll(b0, b1):
        eta_p = b0 + b1 * X[:, 0]
        pi = np.clip(expit(eta_p), 1e-12, 1 - 1e-12)
        return float(np.sum(y_bin * np.log(pi) + (1 - y_bin) * np.log(1 - pi)))

    def _profile_ll(b1):
        res = minimize_scalar(
            lambda b0: -_ll(b0, b1), bounds=(-50, 50), method="bounded")
        return -res.fun

    ll_cut = _ll(intercept, coef) - sps.chi2.ppf(1 - alpha, 1) / 2
    try:
        lo = brentq(
            lambda b1: _profile_ll(b1) - ll_cut, coef - 60 * max(1.0, abs(coef)), coef)
        hi = brentq(
            lambda b1: _profile_ll(b1) - ll_cut, coef, coef + 60 * max(1.0, abs(coef)))
        or_lo, or_hi = float(np.exp(lo)), float(np.exp(hi))
    except (ValueError, RuntimeError):
        or_lo, or_hi = np.nan, np.nan

    blocks = [
        table(
            "Logistic Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{len(sub)}"],
                [f"Coefficient β₁ ({predictor})", num(coef, ".4f")],
                ["SE (β₁)", f"{se_coef:.4f}" if np.isfinite(se_coef) else "—"],
                ["Wald z", f"{z_wald:.4f}" if np.isfinite(z_wald) else "—"],
                ["p-value (β₁)", format_p_value(p_wald) if np.isfinite(p_wald) else "—"],
                ["Intercept β₀", num(intercept, ".4f")],
                ["Odds ratio exp(β₁)",
                 f"{np.exp(coef):.4f} [{or_lo:.4f}, {or_hi:.4f}]" if np.isfinite(or_lo) else f"{np.exp(coef):.4f}"],
                ["McFadden R²", f"{pseudo_r2:.4f}" if np.isfinite(pseudo_r2) else "—"],
            ],
            footnote="P(Y=1) = 1/(1 + exp(−(β₀ + β₁x))); OR CI is a profile-likelihood interval for exp(β₁).",
        ),
    ]
    if np.isfinite(p_wald) and p_wald < alpha:
        direction = "increases" if coef > 0 else "decreases"
        blocks.append(success(
            f"{predictor} {direction} the odds of {dv} = {event} significantly "
            f"(OR = {np.exp(coef):.3f} [{or_lo:.3f}, {or_hi:.3f}], p < {alpha})."))
    else:
        blocks.append(info(
            f"No significant effect of {predictor} on the odds of {dv} = {event} (α = {alpha})."))

    x_sorted = np.linspace(X.min(), X.max(), 500)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=X[:, 0], y=y_bin, mode="markers", name="Observed",
                             marker=dict(size=6, color="rgba(100,150,255,0.6)")))
    fig.add_trace(go.Scatter(x=x_sorted,
                             y=1 / (1 + np.exp(-(intercept + coef * x_sorted))),
                             mode="lines", name="Sigmoid fit",
                             line=dict(color="#E45756", width=3)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=predictor,
                      yaxis_title="Probability", yaxis=dict(range=[-0.05, 1.05]))
    blocks.append(figure("Sigmoid fit", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad \text{vs} \quad H_1: \beta_1 \neq 0"),
        step(2, "Model the log-odds",
             rf"\ln\!\left(\frac{{p}}{{1-p}}\right) = \beta_0 + \beta_1 x"
             rf" = {intercept:.4f} + ({coef:.4f})x"),
        step(3, "Wald standard error and z-statistic",
             rf"SE(\beta_1) = {se_coef:.4f}, \quad "
             rf"z = \frac{{{coef:.4f}}}{{{se_coef:.4f}}} = {z_wald:.4f}"),
        step(4, "Odds ratio",
             rf"OR = e^{{\beta_1}} = e^{{{coef:.4f}}} = {np.exp(coef):.4f}"),
        step(5, "Find the p-value",
             rf"p = {p_wald:.6f}"),
        step(6, "McFadden pseudo-R\u00b2",
             rf"R^2_{{McFadden}} = 1 - \frac{{LL_{{model}}}}{{LL_{{null}}}} = {pseudo_r2:.4f}"),
    ]
    if np.isfinite(p_wald) and p_wald < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_wald:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_wald:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("logistic_regression", "Logistic Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def simple_linear_regression(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    x, y = _two_numeric(df, predictor, dv)
    n = len(x)
    slope, intercept, r, p, se_slope = sps.linregress(x, y)
    r2 = r**2
    y_pred = intercept + slope * x
    residuals = y - y_pred
    rmse = np.sqrt(np.mean(residuals**2))
    se_intercept = np.sqrt(np.sum(residuals**2) / (n - 2)) * np.sqrt(1 / n + np.mean(x)**2 / np.sum((x - np.mean(x))**2)) if n > 2 else np.nan
    t_intercept = intercept / se_intercept if se_intercept and se_intercept > 0 else np.nan
    p_intercept = 2 * (1 - sps.t.cdf(abs(t_intercept), n - 2)) if np.isfinite(t_intercept) else np.nan

    blocks = [
        table(
            "Regression Coefficients",
            [{"name": "Term", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "t", "type": "float", "format": ".3f"},
             {"name": "p-value", "type": "str"}],
            [
                ["Intercept (β₀)", intercept, se_intercept, t_intercept,
                 format_p_value(p_intercept) if np.isfinite(p_intercept) else "—"],
                [f"Slope (β₁, {predictor})", slope, se_slope,
                 slope / se_slope if se_slope > 0 else np.nan, format_p_value(p)],
            ],
        ),
        table(
            "Model Fit",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{n}"],
                ["Pearson r", num(r, ".4f")],
                ["R²", num(r2, ".4f")],
                ["Adjusted R²", f"{1 - (1 - r2) * (n - 1) / (n - 2):.4f}" if n > 2 else "—"],
                ["RMSE", num(rmse, ".4f")],
            ],
            footnote=f"ŷ = {intercept:.3f} + ({slope:.3f})x.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Slope differs significantly from zero (p < {alpha})."))
    else:
        blocks.append(info(f"Slope is not significantly different from zero (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observed",
                             marker=dict(color="rgba(100,150,255,0.6)", size=8)))
    s_idx = np.argsort(x)
    fig.add_trace(go.Scatter(x=x[s_idx], y=y_pred[s_idx], mode="lines",
                             name=f"ŷ = {intercept:.2f} + {slope:.2f}x",
                             line=dict(color="#E45756", width=3)))
    fig.update_layout(template="plotly_dark", height=420,
                      xaxis_title=predictor, yaxis_title=dv,
                      title=f"Simple linear regression: R² = {r2:.4f}")
    blocks.append(figure("Scatter with regression line", fig))

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=y_pred, y=residuals, mode="markers",
                              name="Residuals",
                              marker=dict(color="rgba(255,150,100,0.6)", size=6)))
    fig2.add_hline(y=0, line=dict(color="#E45756", dash="dash"))
    fig2.update_layout(template="plotly_dark", height=380,
                       xaxis_title="Predicted values (ŷ)", yaxis_title="Residuals",
                       title="Residuals vs fitted")
    blocks.append(figure("Residual plot", fig2))

    t_slope = slope / se_slope if se_slope > 0 else np.nan
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad \text{vs} \quad H_1: \beta_1 \neq 0"),
        step(2, "Estimated regression equation",
             rf"\hat{{y}} = {intercept:.4f} + ({slope:.4f})x"),
        step(3, "Standard error of the slope",
             rf"SE(\beta_1) = {se_slope:.4f}"),
        step(4, "t-statistic for the slope",
             rf"t = \frac{{\beta_1}}{{SE(\beta_1)}} = \frac{{{slope:.4f}}}{{{se_slope:.4f}}} = {t_slope:.4f}"),
        step(5, "Degrees of freedom",
             rf"df = n - 2 = {n} - 2 = {n - 2}"),
        step(6, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    steps.append(step(8, "Coefficient of determination",
                      rf"R^2 = {r2:.4f}"))
    return result("simple_linear_regression", "Simple Linear Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def multiple_linear_regression(df, dataset_id, dv, predictors, alpha: float = 0.05,
                               intercept: bool = True, **_):
    if not predictors or len(predictors) < 1:
        raise ValueError("Multiple regression needs at least 1 predictor.")
    import statsmodels.api as sm

    cols = [dv, *predictors]
    sub = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    # Defined as long as one residual degree of freedom remains; small samples
    # get a caution in the result rather than a refusal.
    k = len(predictors) + int(bool(intercept))
    if len(sub) <= k:
        raise ValueError(f"Need more complete observations ({len(sub)}) than coefficients ({k}).")
    y = sub[dv].to_numpy(dtype=float)
    X = sub[predictors].to_numpy(dtype=float)
    # Without an intercept statsmodels reports the uncentered R-squared, as R does.
    names = ["const", *predictors] if intercept else list(predictors)
    model = sm.OLS(y, sm.add_constant(X) if intercept else X).fit()

    rows = [[("Intercept (β₀)" if name == "const" else name),
             model.params[i], model.bse[i], model.tvalues[i], model.pvalues[i]]
            for i, name in enumerate(names)]
    blocks = [
        table(
            "Regression Coefficients",
            [{"name": "Term", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": "t", "type": "float", "format": ".3f"},
             {"name": "p-value", "type": "str"}],
            [[r[0], r[1], r[2], r[3], format_p_value(r[4])] for r in rows],
        ),
        table(
            "Model Fit",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{len(sub)}"],
                ["R²", num(model.rsquared, ".4f")],
                ["Adjusted R²", num(model.rsquared_adj, ".4f")],
                ["F", num(model.fvalue, ".4f")],
                ["F p-value", format_p_value(model.f_pvalue)],
                ["RMSE", num(np.sqrt(model.mse_resid), ".4f")],
            ],
            footnote=None if intercept else (
                "Regression through the origin (no intercept): R² is uncentered "
                "(relative to 0, not the mean of Y), so it is not comparable with "
                "R² from a model with an intercept."),
        ),
    ]
    if len(sub) < k + 5:
        blocks.insert(0, warning(
            f"**Small sample:** {len(sub)} observations for {k} coefficients. "
            "Estimates and tests are unstable; interpret with caution."))
    if model.f_pvalue < alpha:
        blocks.append(success(f"Overall model is significant (p < {alpha})."))
    else:
        blocks.append(info(f"Overall model is not significant (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=model.fittedvalues, y=model.resid, mode="markers",
                             name="Residuals",
                             marker=dict(color="rgba(255,150,100,0.6)", size=6)))
    fig.add_hline(y=0, line=dict(color="#E45756", dash="dash"))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Predicted values (ŷ)", yaxis_title="Residuals",
                      title="Residuals vs fitted")
    blocks.append(figure("Residual plot", fig))

    first = 1 if intercept else 0
    eq_terms = " + ".join(
        f"({model.params[i + first]:.4f}){p}" for i, p in enumerate(predictors))
    equation = (f"\u0177 = {model.params[0]:.4f} + {eq_terms}" if intercept
                else f"\u0177 = {eq_terms}")
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = \cdots = \beta_k = 0 \quad \text{vs} \quad "
             r"H_1: \text{at least one } \beta_j \neq 0"),
        step(2, "Estimated regression equation", subresult=equation),
        step(3, "Coefficient tests", table={
            "columns": ["Term", "Estimate", "SE", "t", "p"],
            "data": [
                [("Intercept (\u03b2\u2080)" if name == "const" else name),
                 num(model.params[i], ".4f"), num(model.bse[i], ".4f"),
                 num(model.tvalues[i], ".4f"), num(model.pvalues[i], ".6f")]
                for i, name in enumerate(names)
            ],
        }),
        step(4, "Overall F-statistic",
             rf"F = \frac{{MS_{{reg}}}}{{MS_{{res}}}} = {model.fvalue:.4f}, \quad "
             rf"p = {model.f_pvalue:.6f}"),
        step(5, "Coefficient of determination",
             rf"R^2 = {model.rsquared:.4f}, \quad R^2_{{adj}} = {model.rsquared_adj:.4f}"),
    ]
    if model.f_pvalue < alpha:
        steps.append(step(6, "Decision",
                          rf"F\ p = {model.f_pvalue:.6f} < \alpha = {alpha} "
                          rf"\rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"F\ p = {model.f_pvalue:.6f} \geq \alpha = {alpha} "
                          rf"\rightarrow \text{{fail to reject }} H_0."))
    return result("multiple_linear_regression", "Multiple Linear Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def multinomial_logistic(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    import warnings

    import statsmodels.api as sm

    x = pd.to_numeric(df[predictor], errors="coerce")
    sub = pd.DataFrame({"x": x, "y": df[dv]}).dropna()
    if len(sub) < 15:
        raise ValueError("Need at least 15 complete observations.")
    cats = pd.Categorical(sub["y"])
    classes = [str(c) for c in cats.categories]
    if len(classes) < 3:
        raise ValueError("Multinomial logistic regression needs 3+ outcome categories.")
    ref = classes[0]
    # Baseline-category logit by maximum likelihood (as R's nnet::multinom):
    # one equation per non-reference category, relative to the first level.
    X = sm.add_constant(sub["x"].to_numpy(dtype=float), has_constant="add")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = sm.MNLogit(cats.codes, X).fit(method="newton", maxiter=100, disp=False)
        converged = model.mle_retvals.get("converged", False) and np.all(np.isfinite(model.params))
    except np.linalg.LinAlgError:
        converged = False
    if not converged:
        raise ValueError(
            "Maximum-likelihood fit did not converge (often because a category is "
            "perfectly separated by the predictor).")
    params = np.asarray(model.params)

    x_sorted = np.linspace(sub["x"].min(), sub["x"].max(), 400)
    proba = np.asarray(model.predict(sm.add_constant(x_sorted, has_constant="add")))

    rows = []
    for j, cat in enumerate(classes[1:]):
        b0, b1 = params[0, j], params[1, j]
        rows.append([cat, b1, b0, num(np.exp(b1), ".4f")])
    blocks = [
        table(
            "Multinomial Logistic Regression",
            [{"name": "Category", "type": "str"},
             {"name": f"β₁ ({predictor})", "type": "float", "format": ".4f"},
             {"name": "Intercept", "type": "float", "format": ".4f"},
             {"name": "exp(β₁)", "type": "str"}],
            rows,
            footnote=f"Reference-category softmax parameterization (reference: '{ref}'); "
                     "maximum-likelihood fit.",
        ),
    ]
    blocks.append(info(
        f"Each category is modeled relative to the reference category ({ref}). "
        "Curves show predicted class probabilities across the predictor range."))

    fig = go.Figure()
    for i, cat in enumerate(classes):
        fig.add_trace(go.Scatter(x=x_sorted, y=proba[:, i], mode="lines",
                                 name=f"P({cat})"))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=predictor,
                      yaxis_title="Class probability", yaxis=dict(range=[0, 1]))
    blocks.append(figure("Predicted class probabilities", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_{1c} = 0 \text{ for all } c \neq \text{ref} \quad \text{vs} \quad "
             r"H_1: \text{at least one } \beta_{1c} \neq 0"),
        step(2, "Baseline-category logit model",
             r"\ln\frac{P(Y = c \mid x)}{P(Y = \text{ref} \mid x)} = \beta_{0c} + \beta_{1c} x"),
        step(3, "Estimated coefficients", table={
            "columns": ["Category", f"β₁ ({predictor})", "Intercept", "exp(β₁)"],
            "data": [[r[0], num(r[1], ".4f"), num(r[2], ".4f"), r[3]] for r in rows],
        }),
        step(4, "Interpretation",
             subresult="exp(β₁) is the multiplicative change in the odds of "
                       f"each category versus {ref} per unit increase in the predictor."),
    ]
    return result("multinomial_logistic", "Multinomial Logistic Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def ordinal_logistic(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    from statsmodels.miscmodels.ordinal_model import OrderedModel

    x = pd.to_numeric(df[predictor], errors="coerce")
    sub = pd.DataFrame({"x": x, "y": df[dv]}).dropna()
    if len(sub) < 15:
        raise ValueError("Need at least 15 complete observations.")
    if sub["y"].nunique() < 3:
        raise ValueError("Ordinal logistic regression needs 3+ ordered categories.")
    model = OrderedModel(sub["y"], sub[["x"]], distr="logit")
    res = newton_finish(model, model.fit(method="bfgs", disp=False))
    beta = res.params.get("x", np.nan)

    blocks = [
        table(
            "Ordinal Logistic Regression (proportional odds)",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                [f"β ({predictor})", num(beta, ".4f")],
                ["Odds ratio exp(β)", num(np.exp(beta), ".4f")],
                ["n", f"{len(sub)}"],
                ["Log-likelihood", num(res.llf, ".2f")],
            ],
            footnote="Proportional-odds (cumulative logit) model.",
        ),
    ]
    if np.exp(beta) > 1:
        blocks.append(info(
            f"Each unit increase in {predictor} multiplies the odds of a higher category by {np.exp(beta):.3f}."))

    x_grid = np.linspace(sub["x"].min(), sub["x"].max(), 400)
    pred = res.predict(pd.DataFrame({"x": x_grid}))
    fig = go.Figure()
    for col in pred.columns:
        fig.add_trace(go.Scatter(x=x_grid, y=pred[col], mode="lines", name=str(col)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=predictor,
                      yaxis_title="Cumulative probability", yaxis=dict(range=[0, 1]))
    blocks.append(figure("Cumulative probability curves", fig))

    p_beta = res.pvalues.get("x", np.nan)
    se_beta = res.bse.get("x", np.nan)
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta = 0 \quad \text{vs} \quad H_1: \beta \neq 0"),
        step(2, "Proportional-odds (cumulative logit) model",
             r"\text{logit}\,P(Y \leq j) = \theta_j - \beta x"),
        step(3, "Coefficient and standard error",
             rf"\beta = {beta:.4f}, \quad SE(\beta) = {se_beta:.4f}"),
        step(4, "Odds ratio",
             rf"OR = e^{{\beta}} = e^{{{beta:.4f}}} = {np.exp(beta):.4f}"),
        step(5, "Find the p-value",
             rf"p = {p_beta:.6f}"),
        step(6, "Log-likelihood",
             rf"LL = {res.llf:.4f}"),
    ]
    if np.isfinite(p_beta) and p_beta < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_beta:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_beta:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("ordinal_logistic", "Ordinal Logistic Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def poisson_regression(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    import statsmodels.api as sm

    x = pd.to_numeric(df[predictor], errors="coerce")
    y = pd.to_numeric(df[dv], errors="coerce")
    sub = pd.DataFrame({"x": x, "y": y}).dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    if not np.all(sub["y"] >= 0):
        raise ValueError("Count outcome must be non-negative.")
    X = sm.add_constant(sub["x"].to_numpy(dtype=float))
    model = sm.GLM(sub["y"].to_numpy(dtype=float), X,
                   family=sm.families.Poisson()).fit()
    beta0, beta1 = model.params[0], model.params[1]

    blocks = [
        table(
            "Poisson Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{len(sub)}"],
                ["β₀ (Intercept)", num(beta0, ".4f")],
                [f"β₁ ({predictor})", num(beta1, ".4f")],
                ["exp(β₁) (rate ratio)", num(np.exp(beta1), ".4f")],
                [f"p-value ({predictor})", format_p_value(model.pvalues[1])],
                ["AIC", num(model.aic, ".2f")],
            ],
            footnote="log(λ) = β₀ + β₁x, fit by iteratively reweighted least squares.",
        ),
    ]
    if model.pvalues[1] < alpha:
        blocks.append(success(f"Predictor effect is significant (p < {alpha})."))
    else:
        blocks.append(info(f"No significant predictor effect (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sub["x"], y=sub["y"], mode="markers", name="Observed",
                             marker=dict(color="rgba(100,150,255,0.6)", size=6)))
    x_sorted = np.linspace(sub["x"].min(), sub["x"].max(), 300)
    fig.add_trace(go.Scatter(x=x_sorted, y=np.exp(beta0 + beta1 * x_sorted),
                             mode="lines", name="Expected count",
                             line=dict(color="#E45756", width=3)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=predictor,
                      yaxis_title=dv)
    blocks.append(figure("Observed vs fitted counts", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad \text{vs} \quad H_1: \beta_1 \neq 0"),
        step(2, "Log-linear model",
             rf"\ln(\lambda) = \beta_0 + \beta_1 x = {beta0:.4f} + ({beta1:.4f})x"),
        step(3, "Coefficient and standard error",
             rf"\beta_1 = {beta1:.4f}, \quad SE(\beta_1) = {model.bse[1]:.4f}"),
        step(4, "Rate ratio",
             rf"RR = e^{{\beta_1}} = e^{{{beta1:.4f}}} = {np.exp(beta1):.4f}"),
        step(5, "Wald z-statistic",
             rf"z = \frac{{\beta_1}}{{SE(\beta_1)}} = "
             rf"\frac{{{beta1:.4f}}}{{{model.bse[1]:.4f}}} = {model.tvalues[1]:.4f}"),
        step(6, "Find the p-value",
             rf"p = {model.pvalues[1]:.6f}"),
    ]
    if model.pvalues[1] < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {model.pvalues[1]:.6f} < \alpha = {alpha} "
                          rf"\rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {model.pvalues[1]:.6f} \geq \alpha = {alpha} "
                          rf"\rightarrow \text{{fail to reject }} H_0."))
    return result("poisson_regression", "Poisson Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def negative_binomial_regression(df, dataset_id, dv, predictor,
                                 alpha: float = 0.05, **_):
    import statsmodels.api as sm

    x = pd.to_numeric(df[predictor], errors="coerce")
    y = pd.to_numeric(df[dv], errors="coerce")
    sub = pd.DataFrame({"x": x, "y": y}).dropna()
    if len(sub) < 10:
        raise ValueError("Need at least 10 complete observations.")
    if not np.all(sub["y"] >= 0):
        raise ValueError("Count outcome must be non-negative.")
    X = sm.add_constant(sub["x"].to_numpy(dtype=float))
    model = sm.GLM(sub["y"].to_numpy(dtype=float), X,
                   family=sm.families.NegativeBinomial()).fit(tol=1e-15, maxiter=500)
    beta0, beta1 = model.params[0], model.params[1]
    alpha_disp = float(model.scale)

    blocks = [
        table(
            "Negative Binomial Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["n", f"{len(sub)}"],
                ["β₀ (Intercept)", num(beta0, ".4f")],
                [f"β₁ ({predictor})", num(beta1, ".4f")],
                ["exp(β₁) (rate ratio)", num(np.exp(beta1), ".4f")],
                ["α (dispersion)", num(alpha_disp, ".4f")],
                [f"p-value ({predictor})", format_p_value(model.pvalues[1])],
                ["AIC", num(model.aic, ".2f")],
            ],
            footnote="Var(Y) = μ + αμ²; α → 0 reduces to Poisson.",
        ),
    ]
    if alpha_disp > 0.05:
        blocks.append(info(f"Dispersion α = {alpha_disp:.4f} indicates over-dispersion; NB is appropriate."))
    else:
        blocks.append(info("Dispersion close to 0 — Poisson may suffice."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sub["x"], y=sub["y"], mode="markers", name="Observed",
                             marker=dict(color="rgba(100,150,255,0.6)", size=6)))
    x_sorted = np.linspace(sub["x"].min(), sub["x"].max(), 300)
    fig.add_trace(go.Scatter(x=x_sorted, y=np.exp(beta0 + beta1 * x_sorted),
                             mode="lines", name="Expected count",
                             line=dict(color="#E45756", width=3)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title=predictor,
                      yaxis_title=dv)
    blocks.append(figure("Observed vs fitted counts", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta_1 = 0 \quad \text{vs} \quad H_1: \beta_1 \neq 0"),
        step(2, "Log-linear model",
             rf"\ln(\mu) = \beta_0 + \beta_1 x = {beta0:.4f} + ({beta1:.4f})x"),
        step(3, "Coefficient and standard error",
             rf"\beta_1 = {beta1:.4f}, \quad SE(\beta_1) = {model.bse[1]:.4f}"),
        step(4, "Rate ratio",
             rf"RR = e^{{\beta_1}} = e^{{{beta1:.4f}}} = {np.exp(beta1):.4f}"),
        step(5, "Wald z-statistic",
             rf"z = \frac{{\beta_1}}{{SE(\beta_1)}} = "
             rf"\frac{{{beta1:.4f}}}{{{model.bse[1]:.4f}}} = {model.tvalues[1]:.4f}"),
        step(6, "Find the p-value",
             rf"p = {model.pvalues[1]:.6f}"),
        step(7, "Dispersion parameter",
             rf"\alpha = {alpha_disp:.4f}, \quad Var(Y) = \mu + \alpha \mu^2"),
    ]
    if model.pvalues[1] < alpha:
        steps.append(step(8, "Decision",
                          rf"p = {model.pvalues[1]:.6f} < \alpha = {alpha} "
                          rf"\rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(8, "Decision",
                          rf"p = {model.pvalues[1]:.6f} \geq \alpha = {alpha} "
                          rf"\rightarrow \text{{fail to reject }} H_0."))
    return result("negative_binomial_regression", "Negative Binomial Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def cox_regression(df, dataset_id, time_col, event_col, predictor,
                   alpha: float = 0.05, **_):

    sub = df[[time_col, event_col, predictor]].apply(pd.to_numeric,
                                                     errors="coerce").dropna()
    if len(sub) < 15:
        raise ValueError("Need at least 15 complete observations.")
    t = sub[time_col].to_numpy(dtype=float)
    e = sub[event_col].to_numpy(dtype=float)
    x = sub[predictor].to_numpy(dtype=float)
    if not (np.all(t >= 0) and np.isin(np.unique(e), [0, 1]).all()):
        raise ValueError("Time must be non-negative and event must be 0/1.")

    # Efron's handling of tied times, as R's coxph and the Survival Models dialog.
    # (This used to sum risk over the sort order, so tied times were treated
    # differently depending on their order in the data.)
    import statsmodels.api as sm

    model = sm.PHReg(t, x[:, None], status=e, ties="efron")
    fit = model.fit(disp=False)
    beta = float(np.asarray(fit.params)[0])
    hr = np.exp(beta)
    lr_stat = max(2 * (fit.llf - model.loglike(np.zeros(1))), 0.0)
    p = 1 - sps.chi2.cdf(lr_stat, 1)

    blocks = [
        table(
            "Cox Proportional Hazards Regression",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["N", f"{len(sub)}"],
                ["Events", f"{int(e.sum())}"],
                [f"β ({predictor})", num(beta, ".4f")],
                ["Hazard ratio exp(β)", num(hr, ".4f")],
                ["LR χ²", num(lr_stat, ".4f")],
                ["p-value", format_p_value(p)],
            ],
            footnote="Partial-likelihood fit of h(t) = h₀(t)·exp(βx), with Efron's handling of tied times.",
        ),
    ]
    if p < alpha:
        blocks.append(success(f"Predictor has a significant effect on survival (p < {alpha})."))
    else:
        blocks.append(info(f"No significant effect on survival (α = {alpha})."))

    # Breslow's estimate of the baseline cumulative hazard (at x = 0), so the
    # curves are the model's, not an assumed constant hazard.
    base_t, base_h, _ = fit.baseline_cumulative_hazard[0]
    low_x, high_x = np.percentile(x, 25), np.percentile(x, 75)
    fig = go.Figure()
    for val, lbl, clr in ((low_x, f"Low {predictor} (Q1)", "#4C78A8"),
                          (high_x, f"High {predictor} (Q3)", "#E45756")):
        surv = np.exp(-np.asarray(base_h) * np.exp(beta * val))
        fig.add_trace(go.Scatter(x=np.r_[0, base_t], y=np.r_[1, surv], mode="lines", name=lbl,
                                 line=dict(color=clr, width=2.5, shape="hv")))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title="Time",
                      yaxis_title="Survival probability",
                      title="Predicted survival by predictor level")
    blocks.append(figure("Survival curves", fig))

    steps = [
        step(1, "State the hypotheses",
             r"H_0: \beta = 0 \quad \text{vs} \quad H_1: \beta \neq 0"),
        step(2, "Partial-likelihood estimate of the coefficient",
             rf"\hat{{\beta}} = {beta:.4f}"),
        step(3, "Hazard ratio",
             rf"HR = e^{{\hat{{\beta}}}} = e^{{{beta:.4f}}} = {hr:.4f}"),
        step(4, "Likelihood-ratio statistic",
             rf"LR\ \chi^2 = 2\,(\ell(0) - \ell(\hat{{\beta}})) = {lr_stat:.4f}, \quad df = 1"),
        step(5, "Find the p-value",
             rf"p = {p:.6f}"),
    ]
    if p < alpha:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(6, "Decision",
                          rf"p = {p:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("cox_regression", "Cox Proportional Hazards Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def hosmer_lemeshow(df, dataset_id, dv, predictors, alpha: float = 0.05, **_):
    if not predictors:
        raise ValueError("Hosmer-Lemeshow needs at least 1 predictor.")
    # Predictors must be numeric; the outcome may be 0/1 or two text categories.
    sub = pd.concat([df[[dv]], df[predictors].apply(pd.to_numeric, errors="coerce")], axis=1).dropna()
    if len(sub) < 30:
        raise ValueError("Need at least 30 complete observations.")
    y_bin = _require_binary(sub[dv].to_numpy(), dv)
    X = sub[predictors].to_numpy(dtype=float)
    pred = np.asarray(_logit_mle(y_bin, X).predict())

    G = 10
    n_hl = len(sub)
    order = np.argsort(pred)
    pred_sorted, y_sorted = pred[order], y_bin[order]
    obs_counts, exp_counts, mid_probs = [], [], []
    chi2_hl = 0.0
    n_per = n_hl // G
    for g in range(G):
        start = g * n_per
        end = start + n_per if g < G - 1 else n_hl
        y_g, p_g = y_sorted[start:end], pred_sorted[start:end]
        obs_g, exp_g = y_g.sum(), p_g.sum()
        obs_counts.append(int(obs_g))
        exp_counts.append(float(exp_g))
        mid_probs.append(float(p_g.mean()))
        n_g = len(y_g)
        if n_g > 0 and 0 < exp_g < n_g:
            chi2_hl += (obs_g - exp_g)**2 / (exp_g * (1 - exp_g / n_g) * n_g)

    df_hl = G - 2
    p_hl = 1 - sps.chi2.cdf(chi2_hl, df_hl) if df_hl > 0 else 1.0

    blocks = [
        table(
            "Hosmer-Lemeshow Test",
            [{"name": "Decile", "type": "str"}, {"name": "Observed events", "type": "int"},
             {"name": "Expected events", "type": "float", "format": ".2f"}],
            [[f"D{g + 1}", obs_counts[g], exp_counts[g]] for g in range(G)],
        ),
        table(
            "Test Result",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["H-L χ²", num(chi2_hl, ".4f")],
                ["df", f"{df_hl}"],
                ["p-value", format_p_value(p_hl)],
                ["n", f"{n_hl}"],
                ["Predictors", f"{len(predictors)}"],
            ],
            footnote="H₀: the logistic model fits well. Significant p suggests poor calibration.",
        ),
    ]
    if p_hl < alpha:
        blocks.append(warning(f"Model calibration is poor (p < {alpha})."))
    else:
        blocks.append(success(f"Model fits adequately (p = {p_hl:.4f})."))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=[f"D{g + 1}" for g in range(G)], y=obs_counts,
                         name="Observed events", marker_color="#4C78A8"))
    fig.add_trace(go.Bar(x=[f"D{g + 1}" for g in range(G)], y=exp_counts,
                         name="Expected events", marker_color="#F58518"))
    fig.update_layout(template="plotly_dark", height=380, barmode="group",
                      xaxis_title="Risk decile", yaxis_title="Count")
    blocks.append(figure("Observed vs expected per decile", fig))

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=mid_probs, y=np.array(obs_counts) / max(n_per, 1),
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
             subresult=f"Estimated P(Y=1) from {len(predictors)} predictor(s) "
                       f"on {n_hl} complete observations."),
        step(3, "Rank and group predicted probabilities into deciles",
             subresult=f"G = {G} groups of about {n_per} observations each."),
        step(4, "Observed vs expected events per decile", table={
            "columns": ["Decile", "Observed", "Expected"],
            "data": [[f"D{g + 1}", f"{obs_counts[g]}", num(exp_counts[g], ".4f")]
                     for g in range(G)],
        }),
        step(5, "Hosmer-Lemeshow chi-square statistic",
             rf"\chi^2_{{HL}} = \sum_{{g=1}}^{{{G}}} "
             rf"\frac{{(O_g - E_g)^2}}{{E_g\,(1 - E_g/n_g)}} = {chi2_hl:.4f}"),
        step(6, "Degrees of freedom and p-value",
             rf"df = G - 2 = {df_hl}, \quad p = {p_hl:.6f}"),
    ]
    if p_hl < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_hl:.6f} < \alpha = {alpha} \rightarrow "
                          rf"\text{{reject }} H_0 \text{{ (poor calibration)}}."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_hl:.6f} \geq \alpha = {alpha} \rightarrow "
                          rf"\text{{fail to reject }} H_0 \text{{ (adequate fit)}}."))
    return result("hosmer_lemeshow", "Hosmer-Lemeshow Test", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# POLYNOMIAL REGRESSION
# =========================

def polynomial_regression(df, dataset_id, dv, predictor, degree: int = 2,
                          alpha: float = 0.05, **_):
    import statsmodels.api as sm

    for col in (dv, predictor):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[dv, predictor]].dropna()
    if len(sub) < degree + 2:
        raise ValueError(f"Need at least {degree + 2} observations for degree-{degree} polynomial.")

    x = sub[predictor].to_numpy(dtype=float)
    y = sub[dv].to_numpy(dtype=float)
    n = len(x)

    # Fit polynomial
    coeffs = np.polyfit(x, y, degree)
    y_pred_poly = np.polyval(coeffs, x)

    # Fit via OLS for inference
    X_poly = np.column_stack([x ** d for d in range(degree, 0, -1)] + [np.ones(n)])
    model = sm.OLS(y, X_poly).fit()

    ss_res = np.sum((y - y_pred_poly) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    adj_r2 = 1 - (1 - r2) * (n - 1) / (n - degree - 1) if n > degree + 1 else r2
    rmse = np.sqrt(ss_res / (n - degree - 1)) if n > degree + 1 else np.sqrt(ss_res / n)

    # F-test for polynomial significance
    f_stat = ((ss_tot - ss_res) / degree) / (ss_res / (n - degree - 1)) if n > degree + 1 else np.nan
    p_f = 1 - sps.f.cdf(f_stat, degree, n - degree - 1) if np.isfinite(f_stat) else np.nan

    rows = []
    term_names = [f"{predictor}^{degree - i}" for i in range(degree)] + ["(Intercept)"]
    for i, name in enumerate(term_names):
        coef = model.params[i]
        se = model.bse[i]
        t = coef / se if se > 0 else np.nan
        p = 2 * (1 - sps.t.cdf(abs(t), model.df_resid)) if np.isfinite(t) else np.nan
        rows.append([name, num(coef, ".6f"), num(se, ".4f"), num(t, ".3f"), format_p_value(p)])

    blocks = [
        table("Polynomial Regression (degree {})".format(degree),
              [{"name": "Term", "type": "str"}, {"name": "Coefficient", "type": "str"},
               {"name": "SE", "type": "str"}, {"name": "t", "type": "str"},
               {"name": "p-value", "type": "str"}],
              rows),
        table("Model Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["n", f"{n}"],
               ["R²", num(r2, ".4f")],
               ["Adjusted R²", num(adj_r2, ".4f")],
               ["RMSE", num(rmse, ".4f")],
               ["F-statistic", f"{f_stat:.3f}" if np.isfinite(f_stat) else "—"],
               ["F p-value", format_p_value(p_f) if np.isfinite(p_f) else "—"]]),
    ]
    if np.isfinite(p_f) and p_f < alpha:
        blocks.append(success(f"Polynomial model is significant (F p = {format_p_value(p_f)})."))
    else:
        blocks.append(info("Polynomial model is not statistically significant."))

    x_sorted = np.sort(x)
    X_sorted = np.column_stack([x_sorted ** d for d in range(degree, 0, -1)] + [np.ones(len(x_sorted))])
    y_fit = model.predict(X_sorted)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observed",
                             marker=dict(color="rgba(100,150,255,0.7)", size=7)))
    fig.add_trace(go.Scatter(x=x_sorted, y=y_fit, mode="lines", name=f"Degree-{degree} fit",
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
             subresult="\u0177 = " + " + ".join(
                 f"({coeffs[i]:.6f}){predictor}^{degree - i}"
                 for i in range(degree)) + f" + ({coeffs[degree]:.6f})"),
        step(3, "Coefficient estimates", table={
            "columns": ["Term", "Coefficient", "SE", "t", "p-value"],
            "data": rows,
        }),
        step(4, "Partition the sums of squares",
             rf"SS_{{reg}} = {ss_tot - ss_res:.4f}, \quad SS_{{res}} = {ss_res:.4f}, \quad "
             rf"SS_{{tot}} = {ss_tot:.4f}"),
        step(5, "Degrees of freedom and F-statistic",
             rf"df_1 = {degree}, \quad df_2 = n - {degree} - 1 = {n - degree - 1}, \quad "
             rf"F = \frac{{(SS_{{tot}} - SS_{{res}})/{degree}}}"
             rf"{{SS_{{res}}/{n - degree - 1}}} = {f_stat:.4f}"),
        step(6, "Coefficient of determination",
             rf"R^2 = 1 - \frac{{SS_{{res}}}}{{SS_{{tot}}}} = {r2:.4f}, \quad "
             rf"R^2_{{adj}} = {adj_r2:.4f}"),
    ]
    if np.isfinite(p_f) and p_f < alpha:
        steps.append(step(7, "Decision",
                          rf"p = {p_f:.6f} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."))
    else:
        steps.append(step(7, "Decision",
                          rf"p = {p_f:.6f} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."))
    return result("polynomial_regression", f"Polynomial Regression (Degree {degree})", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# CALIBRATION ASSESSMENT
# =========================

def calibration(df, dataset_id, dv, predictor, alpha: float = 0.05, **_):
    x = pd.to_numeric(df[predictor], errors="coerce")
    sub = pd.DataFrame({"x": x, "y": df[dv]}).dropna()
    if len(sub) < 20:
        raise ValueError("Need at least 20 observations for calibration assessment.")
    y_bin = _require_binary(sub["y"].to_numpy(), dv)
    X = sub["x"].to_numpy(dtype=float).reshape(-1, 1)

    model = _logit_mle(y_bin, X)
    y_prob = np.asarray(model.predict())

    n_bins = min(10, max(3, len(sub) // 10))
    bin_edges = np.linspace(0, 1, n_bins + 1)
    bin_centers = []
    obs_proportions = []
    bin_counts = []
    for i in range(n_bins):
        mask = (y_prob >= bin_edges[i]) & (y_prob < bin_edges[i + 1])
        if i == n_bins - 1:
            mask = (y_prob >= bin_edges[i]) & (y_prob <= bin_edges[i + 1])
        if mask.sum() > 0:
            bin_centers.append(float(np.mean(y_prob[mask])))
            obs_proportions.append(float(np.mean(y_bin[mask])))
            bin_counts.append(int(mask.sum()))

    # Hosmer-Lemeshow-like chi-square
    expected = np.array(bin_centers) * np.array(bin_counts)
    observed = np.array(obs_proportions) * np.array(bin_counts)
    with np.errstate(divide="ignore", invalid="ignore"):
        chi2 = np.sum(
            (observed - expected) ** 2 / np.clip(expected, 1, None) +
            (np.array(bin_counts) - observed - (np.array(bin_counts) - expected)) ** 2 /
            np.clip(np.array(bin_counts) - expected, 1, None)
        )
    df_hl = len(bin_centers) - 2
    p_hl = 1 - sps.chi2.cdf(chi2, df_hl) if df_hl > 0 else 1.0

    # Calibration slope (ideal = 1)
    from scipy.special import logit
    import statsmodels.api as sm

    logit_probs = logit(np.clip(y_prob, 1e-12, 1 - 1e-12))
    cal_model = sm.OLS(y_bin, np.column_stack([logit_probs, np.ones(len(y_bin))])).fit()
    cal_slope = cal_model.params[0]
    cal_intercept = cal_model.params[1]

    blocks = [
        table("Calibration Assessment",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [
                  ["Calibration slope", num(cal_slope, ".4f")],
                  ["Calibration intercept", num(cal_intercept, ".4f")],
                  ["Hosmer-Lemeshow χ²", num(chi2, ".4f")],
                  ["Hosmer-Lemeshow p", format_p_value(p_hl)],
                  ["n bins", f"{n_bins}"],
                  ["Interpretation", "Well-calibrated" if 0.8 <= cal_slope <= 1.2 else "Miscalibrated"],
              ],
              footnote="Calibration slope = 1 indicates perfect calibration. Slope < 1 suggests overconfidence; slope > 1 suggests underconfidence."),
    ]
    if 0.8 <= cal_slope <= 1.2 and p_hl > 0.05:
        blocks.append(success("Model appears well-calibrated."))
    else:
        blocks.append(warning("Model may be miscalibrated — probabilities may not reflect true risk."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=bin_centers, y=obs_proportions, mode="markers+lines",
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
             rf"{model.params[0]:.4f} + ({model.params[1]:.4f})x"),
        step(3, "Bin the predicted probabilities",
             subresult=f"{n_bins} bins over [0, 1]; "
                       f"{len(bin_centers)} non-empty bins retained."),
        step(4, "Observed vs expected per bin", table={
            "columns": ["Bin", "Mean predicted", "Observed", "Expected", "n"],
            "data": [
                [f"B{i + 1}", num(bin_centers[i], ".4f"), num(obs_proportions[i], ".4f"),
                 num(expected[i], ".4f"), f"{bin_counts[i]}"]
                for i in range(len(bin_centers))
            ],
        }),
        step(5, "Hosmer-Lemeshow chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O_g - E_g)^2}}{{E_g}} "
             rf"+ \frac{{(n_g - O_g - (n_g - E_g))^2}}{{n_g - E_g}} = {chi2:.4f}, \quad "
             rf"df = {df_hl}, \quad p = {p_hl:.6f}"),
        step(6, "Calibration slope and intercept",
             rf"\text{{logit}}(p) = {cal_intercept:.4f} + {cal_slope:.4f}\,"
             rf"\text{{logit}}(\hat{{p}}), \quad \text{{slope}} = {cal_slope:.4f}"),
    ]
    if 0.8 <= cal_slope <= 1.2 and p_hl > 0.05:
        steps.append(step(7, "Decision",
                          rf"\text{{Slope}} = {cal_slope:.4f} \in [0.8, 1.2] "
                          rf"\text{{ and }} p = {p_hl:.6f} > 0.05 \rightarrow "
                          rf"\text{{well calibrated}}."))
    else:
        steps.append(step(7, "Decision",
                          rf"\text{{Miscalibration indicated}}: \text{{slope}} = "
                          rf"{cal_slope:.4f}, \; p = {p_hl:.6f}."))
    return result("calibration", "Calibration Assessment", blocks,
                  dataset_id=dataset_id, steps=steps)

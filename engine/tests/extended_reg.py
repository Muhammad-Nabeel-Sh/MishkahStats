"""Extended regression (P1 core).

Penalised (ridge/lasso/elastic-net), quantile, robust, beta, zero-inflated and
Tobit (censored) regression. Pure Python (scikit-learn / statsmodels / scipy).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps
from scipy.optimize import minimize
import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, success, table, warning
from tests.regression import newton_finish


def _design(df, dv, predictors):
    preds = [p for p in (predictors or []) if p in df.columns]
    if dv not in df.columns or not preds:
        raise ValueError("Provide an outcome and at least one predictor.")
    sub = df[[dv] + preds].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(preds) + 3:
        raise ValueError("Too few complete observations for the predictors.")
    X = np.column_stack([np.ones(len(sub)), sub[preds].to_numpy(float)])
    y = sub[dv].to_numpy(float)
    return y, X, ["const"] + preds, preds


def _param_rows(res, names=None):
    params = getattr(res, "params", None)
    if params is None:
        return []
    try:
        idx = list(params.index)
        vals = np.asarray(params, dtype=float)
    except AttributeError:
        vals = np.asarray(params, dtype=float).ravel()
        idx = names or [f"param{i + 1}" for i in range(len(vals))]
    def _flat(attr):
        v = getattr(res, attr, None)
        try:
            return np.asarray(v, dtype=float).ravel()
        except Exception:
            return np.full(len(vals), np.nan)
    bse = _flat("bse")
    pvs = _flat("pvalues")
    rows = []
    for i, nm in enumerate(idx):
        rows.append([
            str(nm),
            float(vals[i]),
            float(bse[i]) if i < len(bse) else float("nan"),
            float(pvs[i]) if i < len(pvs) else float("nan"),
        ])
    return rows


def _coef_table(title, rows, footnote=None):
    return table(
        title,
        [{"name": "Term", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
         {"name": "SE", "type": "float", "format": ".4f"},
         {"name": "p-value", "type": "str"}],
        [[r[0], r[1], r[2], format_p_value(r[3]) if np.isfinite(r[3]) else "—"] for r in rows],
        footnote=footnote,
    )


def _pred_figure(y, yhat, title):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=y, y=yhat, mode="markers",
                             marker=dict(color="rgba(100,150,255,0.75)", size=7)))
    lim = [float(min(y.min(), yhat.min())), float(max(y.max(), yhat.max()))]
    fig.add_trace(go.Scatter(x=lim, y=lim, mode="lines", line=dict(color="#ff6b6b", dash="dash")))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title="Observed",
                      yaxis_title="Predicted", title=title)
    return fig


# ── penalised regression ────────────────────────────────────────────────────

def penalized_regression(df, dataset_id, dv, predictors, model: str = "ridge",
                         alpha: float = 1.0, l1_ratio: float = 0.5,
                         standardize: bool = True, alpha_min: float = 0.01,
                         alpha_max: float = 10.0, n_alphas: int = 30, **_):
    from sklearn.linear_model import ElasticNet, Lasso, Ridge

    y, X, names, preds = _design(df, dv, predictors)
    Xf = X[:, 1:]  # drop const for sklearn (it fits its own intercept)
    scaler_mean = Xf.mean(0) if standardize else np.zeros(Xf.shape[1])
    scaler_std = Xf.std(0, ddof=0) if standardize else np.ones(Xf.shape[1])
    scaler_std[scaler_std == 0] = 1.0
    Xs = (Xf - scaler_mean) / scaler_std

    if model == "ridge":
        est = Ridge(alpha=alpha)
    elif model == "lasso":
        est = Lasso(alpha=alpha, max_iter=50000)
    elif model == "elasticnet":
        est = ElasticNet(alpha=alpha, l1_ratio=l1_ratio, max_iter=50000)
    else:
        raise ValueError(f"Unknown penalised model: {model}")
    est.fit(Xs, y)
    yhat = est.predict(Xs)
    r2 = float(est.score(Xs, y))
    coefs = est.coef_ / scaler_std  # back to original scale
    nz = int(np.sum(np.abs(coefs) > 1e-8))

    rows = [["(intercept)", float(est.intercept_), float("nan")]]
    rows += [[preds[i], float(coefs[i]), float("nan")] for i in range(len(preds))]
    blocks = [
        table(
            f"{model.title()} coefficients (α = {alpha})",
            [{"name": "Term", "type": "str"}, {"name": "Coefficient", "type": "float", "format": ".4f"},
             {"name": "Selected", "type": "str"}],
            [[r[0], r[1], "—" if r[0] == "(intercept)" else ("yes" if abs(r[1]) > 1e-8 else "no")]
             for r in rows],
            footnote=f"R² (training) = {r2:.4f}; {nz}/{len(preds)} predictors retained.",
        ),
    ]

    # coefficient path
    alphas = np.logspace(math.log10(alpha_max), math.log10(alpha_min), n_alphas)
    path = []
    for a in alphas:
        if model == "ridge":
            e = Ridge(alpha=a).fit(Xs, y)
        elif model == "lasso":
            e = Lasso(alpha=a, max_iter=20000).fit(Xs, y)
        else:
            e = ElasticNet(alpha=a, l1_ratio=l1_ratio, max_iter=20000).fit(Xs, y)
        path.append(e.coef_ / scaler_std)
    path = np.array(path)
    fig = go.Figure()
    for i, p in enumerate(preds):
        fig.add_trace(go.Scatter(x=alphas, y=path[:, i], mode="lines", name=p))
    fig.add_vline(x=alpha, line_dash="dash", line_color="#ff6b6b")
    fig.update_layout(template="plotly_dark", height=400, xaxis_type="log",
                      xaxis_title="α (log)", yaxis_title="coefficient",
                      title="Regularisation path")
    blocks.append(figure("Coefficient path", fig))
    blocks.append(figure("Predicted vs observed", _pred_figure(y, yhat, f"{model.title()} fit")))
    blocks.append(info("Lasso/elastic-net shrink some coefficients to **zero** (variable selection); "
                       "ridge shrinks but keeps all."))

    steps = [
        step(1, "Penalised least squares",
             r"\hat\beta = \arg\min_\beta \sum_i (y_i - x_i'\beta)^2 + \alpha P(\beta)"),
        step(2, "Penalty", r"P(\beta) = \|\beta\|_2^2\ (\text{ridge})"
             r"\ \text{or}\ (1-\lambda)\|\beta\|_2^2 + \lambda\|\beta\|_1\ (\text{elastic-net})"),
        step(3, "Chosen α", subresult=f"α = {alpha}, selected {nz}/{len(preds)} predictors"),
        step(4, "Training R²", subresult=f"{r2:.4f}"),
    ]
    return result("penalized_regression", f"Penalised Regression ({model}) — {dv}", blocks,
                  dataset_id, steps=steps)


# ── quantile regression ─────────────────────────────────────────────────────

def quantile_regression(df, dataset_id, dv, predictors, quantile: float = 0.5,
                        alpha: float = 0.05, **_):
    from statsmodels.regression.quantile_regression import QuantReg

    y, X, names, _ = _design(df, dv, predictors)
    q = float(min(max(quantile, 0.01), 0.99))
    res = QuantReg(y, X).fit(q=q)
    rows = _param_rows(res, names)
    blocks = [
        _coef_table(f"Quantile regression (τ = {q})", rows,
                    footnote=f"n = {len(y)}; pseudo-R² = {getattr(res, 'prsquared', float('nan')):.4f}."),
        figure("Predicted vs observed", _pred_figure(y, np.asarray(res.predict(X)), f"Quantile τ = {q}")),
    ]
    blocks.append(info(f"Estimates the **{q:.0%} conditional quantile** of {dv} — robust to outliers "
                       "and heteroscedasticity; at τ = 0.5 it is median regression."))
    steps = [
        step(1, "Minimise the asymmetric absolute loss",
             r"\hat\beta = \arg\min_\beta \sum_i \rho_\tau(y_i - x_i'\beta)"),
        step(2, "Check loss", r"\rho_\tau(u) = u(\tau - I(u<0))"),
        step(3, "Quantile", subresult=f"τ = {q}"),
    ]
    return result("quantile_regression", f"Quantile Regression (τ={q}) — {dv}", blocks,
                  dataset_id, steps=steps)


# ── robust regression ───────────────────────────────────────────────────────

def robust_regression(df, dataset_id, dv, predictors, norm: str = "huber", **_):
    from statsmodels.robust.robust_linear_model import RLM
    from statsmodels.robust import norms

    norm_map = {
        "huber": norms.HuberT(),
        "tukey": norms.TukeyBiweight(),
        "andrew": norms.AndrewWave(),
        "ramsay": norms.RamsayE(),
        "trimmed": norms.TrimmedMean(),
    }
    if norm not in norm_map:
        raise ValueError(f"Unknown robust norm: {norm}")
    y, X, names, _ = _design(df, dv, predictors)
    res = RLM(y, X, M=norm_map[norm]).fit()
    rows = _param_rows(res, names)
    blocks = [
        _coef_table(f"Robust (M-estimator: {norm}) regression", rows,
                    footnote="M-estimators down-weight outliers; SEs assume the robust scale."),
        figure("Predicted vs observed", _pred_figure(y, np.asarray(res.fittedvalues), f"Robust fit ({norm})")),
    ]
    blocks.append(info("Use robust regression when outliers or heavy-tailed errors distort OLS."))
    steps = [
        step(1, "Minimise a robust loss",
             r"\hat\beta = \arg\min_\beta \sum_i \rho\!\left(\frac{y_i - x_i'\beta}{\hat\sigma}\right)"),
        step(2, "Influence function", subresult=f"{norm} (bounded influence)"),
        step(3, "Scale", subresult=f"σ̂ = {getattr(res, 'scale', float('nan')):.4f}"),
    ]
    return result("robust_regression", f"Robust Regression ({norm}) — {dv}", blocks,
                  dataset_id, steps=steps)


# ── beta regression ─────────────────────────────────────────────────────────

def beta_regression(df, dataset_id, dv, predictors, **_):
    from statsmodels.othermod.betareg import BetaModel

    y, X, names, _ = _design(df, dv, predictors)
    if (y <= 0).any() or (y >= 1).any():
        raise ValueError("Beta regression needs the outcome strictly between 0 and 1 "
                         "(proportions; transform with (y*(n-1)+0.5)/n if needed).")
    beta_model = BetaModel(y, X)
    res = newton_finish(beta_model, beta_model.fit(disp=False))
    rows = _param_rows(res, names)
    blocks = [
        _coef_table("Beta regression — mean model (logit link)", rows,
                    footnote=f"pseudo-R² = {getattr(res, 'prsquared', float('nan')):.4f}."),
        figure("Predicted vs observed", _pred_figure(y, np.asarray(res.predict(X)), "Beta regression")),
    ]
    blocks.append(info("Beta regression models a **bounded proportion** directly "
                       "(logit link), avoiding the artefacts of OLS on (0,1) data."))
    steps = [
        step(1, "Model the mean with a logit link",
             r"\log\!\frac{\mu_i}{1-\mu_i} = x_i'\beta"),
        step(2, "Beta likelihood", r"y_i \sim \mathrm{Beta}(\mu_i\phi,\ (1-\mu_i)\phi)"),
        step(3, "Precision parameter φ", subresult=f"φ̂ = {float(res.params[-1]):.4f}"
             if np.isfinite(res.params[-1]) else "—"),
    ]
    return result("beta_regression", f"Beta Regression — {dv}", blocks, dataset_id, steps=steps)


# ── zero-inflated / hurdle ──────────────────────────────────────────────────

def zero_inflated_regression(df, dataset_id, dv, predictors, inflate=None,
                             model: str = "poisson", **_):
    from statsmodels.discrete.count_model import (
        ZeroInflatedNegativeBinomialP,
        ZeroInflatedPoisson,
    )

    preds = [p for p in (predictors or []) if p in df.columns]
    infl = [c for c in (inflate or []) if c in df.columns]
    if dv not in df.columns or not preds:
        raise ValueError("Provide a count outcome and at least one predictor.")
    sub = df[[dv] + preds + infl].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < len(preds) + len(infl) + 4:
        raise ValueError("Too few complete observations.")
    y = sub[dv].to_numpy(float)
    if (y < 0).any() or np.any(y != np.round(y)):
        raise ValueError("Zero-inflated models need a non-negative integer (count) outcome.")
    X = np.column_stack([np.ones(len(sub))] + [sub[p].to_numpy(float) for p in preds])
    names = ["const"] + preds
    if infl:
        Z = np.column_stack([np.ones(len(sub))] + [sub[c].to_numpy(float) for c in infl])
    else:
        Z = np.ones((len(sub), 1))

    if model == "negbin":
        m = ZeroInflatedNegativeBinomialP(y, X, exog_infl=Z, inflation="logit")
    else:
        m = ZeroInflatedPoisson(y, X, exog_infl=Z, inflation="logit")
    res = newton_finish(m, m.fit(disp=False))
    rows = _param_rows(res)
    blocks = [
        table(
            f"Zero-inflated {model} coefficients",
            [{"name": "Term", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"}, {"name": "p-value", "type": "str"}],
            [[r[0], r[1], r[2], format_p_value(r[3]) if np.isfinite(r[3]) else "—"] for r in rows],
            footnote="Terms prefixed 'inflate_' model the probability of a **structural zero**; "
                     "the rest model the count mean.",
        ),
        figure("Predicted vs observed counts", _pred_figure(y, np.asarray(res.predict(X)), "Zero-inflated fit")),
    ]
    blocks.append(info("Use when there are **more zeros than a plain Poisson/NegBinom predicts** "
                       "(two processes: never-happens vs happens-and-counts)."))
    steps = [
        step(1, "Two-part mean", r"E[y] = (1-\pi)\,\mu, \quad \mu = e^{x'\beta}"),
        step(2, "Zero-inflation part", r"\mathrm{logit}(\pi) = z'\gamma"),
        step(3, "Fit both parts by maximum likelihood", subresult=f"n = {len(y)}"),
    ]
    return result("zero_inflated_regression", f"Zero-Inflated {model} — {dv}", blocks,
                  dataset_id, steps=steps)


# ── Tobit (censored) regression ─────────────────────────────────────────────

def tobit_regression(df, dataset_id, dv, predictors, lower: float = None,
                     upper: float = None, alpha: float = 0.05, **_):
    y, X, names, preds = _design(df, dv, predictors)
    if lower is None and upper is None:
        raise ValueError("Specify a lower and/or upper censoring limit.")
    left = np.zeros(len(y), dtype=bool)
    right = np.zeros(len(y), dtype=bool)
    if lower is not None:
        left = y <= lower
    if upper is not None:
        right = y >= upper
    uncens = ~(left | right)
    if uncens.sum() < len(names):
        raise ValueError("Too few uncensored observations.")

    # starting values from OLS
    beta0, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta0
    sigma0 = max(resid.std(ddof=len(names)), 1e-3)

    def negll(theta):
        beta = theta[:-1]
        log_sigma = theta[-1]
        sigma = math.exp(log_sigma)
        mu = X @ beta
        ll = 0.0
        if uncens.any():
            z = (y[uncens] - mu[uncens]) / sigma
            ll += float(np.sum(sps.norm.logpdf(z) - log_sigma))
        if lower is not None and left.any():
            ll += float(np.sum(sps.norm.logcdf((lower - mu[left]) / sigma)))
        if upper is not None and right.any():
            ll += float(np.sum(sps.norm.logsf((upper - mu[right]) / sigma)))
        return -ll

    init = np.concatenate([beta0, [math.log(sigma0)]])
    def negll_grad(theta):
        beta = theta[:-1]
        sigma = math.exp(theta[-1])
        mu = X @ beta
        g_mu = np.zeros(len(y))
        g_ls = 0.0
        if uncens.any():
            z = (y[uncens] - mu[uncens]) / sigma
            g_mu[uncens] = z / sigma
            g_ls += float(np.sum(z ** 2 - 1))
        if lower is not None and left.any():
            z = (lower - mu[left]) / sigma
            lam = np.exp(sps.norm.logpdf(z) - sps.norm.logcdf(z))
            g_mu[left] = -lam / sigma
            g_ls += float(np.sum(-lam * z))
        if upper is not None and right.any():
            z = (upper - mu[right]) / sigma
            lam = np.exp(sps.norm.logpdf(z) - sps.norm.logsf(z))
            g_mu[right] = lam / sigma
            g_ls += float(np.sum(lam * z))
        return -np.concatenate([X.T @ g_mu, [g_ls]])

    res = minimize(negll, init, method="L-BFGS-B")
    # L-BFGS-B on numeric gradients leaves 3-5 correct digits; finish on the exact
    # gradient. res.hess_inv stays the first stage's, which has the curvature history.
    finish = minimize(negll, res.x, jac=negll_grad, method="BFGS",
                      options={"gtol": 1e-8, "maxiter": 2000})
    theta = finish.x if finish.fun <= res.fun else res.x
    try:
        cov = np.asarray(res.hess_inv.todense())
        se = np.sqrt(np.clip(np.diag(cov), 0, None))
    except Exception:
        se = np.full_like(theta, np.nan)
    beta = theta[:-1]
    sigma = math.exp(theta[-1])
    rows = []
    for i in range(len(names)):
        se_i = float(se[i])
        z_i = float(beta[i]) / se_i if se_i > 0 else float("nan")
        pv = 2 * sps.norm.sf(abs(z_i)) if np.isfinite(z_i) else float("nan")
        rows.append([names[i], float(beta[i]), se_i, pv])
    se_sigma = float(se[-1] * sigma) if np.isfinite(se[-1]) else float("nan")
    z_sigma = sigma / se_sigma if se_sigma and se_sigma > 0 else float("nan")
    rows.append(["sigma", sigma, se_sigma,
                 2 * sps.norm.sf(abs(z_sigma)) if np.isfinite(z_sigma) else float("nan")])

    blocks = [
        _coef_table("Tobit (censored regression) coefficients", rows,
                    footnote=f"left-censored at {lower} (n = {int(left.sum())}); "
                             f"right-censored at {upper} (n = {int(right.sum())}); "
                             f"uncensored n = {int(uncens.sum())}."),
        figure("Predicted vs observed", _pred_figure(y, np.asarray(X @ beta), "Tobit fit")),
    ]
    blocks.append(info("Tobit models a **latent** outcome that is only observed within limits "
                       "(e.g. a detection floor). OLS on the censored values is biased."))
    steps = [
        step(1, "Latent model", r"y^* = x'\beta + \varepsilon, \quad \varepsilon \sim N(0,\sigma^2)"),
        step(2, "Observed value", subresult="y = max(lower, min(upper, y*))"),
        step(3, "Censored log-likelihood",
             r"\ln L = \sum_{uncens}\ln\phi(z_i) + \sum_{left}\ln\Phi\!\left(\tfrac{L-\mu_i}{\sigma}\right)"
             r" + \sum_{right}\ln\!\left[1-\Phi\!\left(\tfrac{U-\mu_i}{\sigma}\right)\right]"),
        step(4, "Fit by maximum likelihood", subresult=f"σ̂ = {sigma:.4f}"),
    ]
    return result("tobit_regression", f"Tobit Regression — {dv}", blocks, dataset_id, steps=steps)

"""Life-data (reliability) analysis: distributions fitted to failure times with censoring.

* Weibull, lognormal, exponential and log-logistic by maximum likelihood with
  right censoring (log-location-scale models: log T = mu + sigma W, as R's
  survreg), compared by AIC.
* Percentiles (B10 life and others) and reliability at given times, with CIs by
  the delta method on the log scale.
* Probability plot on Weibull axes with median ranks (Benard) for the observed
  failures (Johnson's adjusted ranks with censoring).
* Competing failure modes: each mode fitted with the others' failures censored;
  the system survives when every mode does, R(t) = prod R_k(t).
* Warranty: expected failures within a warranty period for a fleet of units.
* Degradation: a straight-line path per unit, extrapolated to a failure
  threshold, gives pseudo failure times that are then fitted.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import optimize, stats

from results import ci, error_result, figure, info, result, step, table, warning

# Standardised error distributions of log T = mu + sigma W.
DISTS = {
    "weibull": ("Weibull", lambda w: w - np.exp(w), lambda w: -np.exp(w), lambda p: np.log(-np.log(1 - p))),
    "lognormal": ("Lognormal", lambda w: stats.norm.logpdf(w), lambda w: stats.norm.logsf(w), stats.norm.ppf),
    "loglogistic": ("Log-logistic", lambda w: w - 2 * np.log1p(np.exp(w)), lambda w: -np.log1p(np.exp(w)),
                    lambda p: np.log(p / (1 - p))),
}


def fit_dist(t: np.ndarray, event: np.ndarray, dist: str) -> dict:
    """MLE of (mu, log sigma) for log T = mu + sigma W; sigma = 1 for the exponential."""
    y = np.log(t)
    base = "weibull" if dist == "exponential" else dist
    _, logf, logS, _ = DISTS[base]

    def nll(par):
        mu = par[0]
        sigma = 1.0 if dist == "exponential" else math.exp(par[1])
        w = (y - mu) / sigma
        ll = np.where(event == 1, logf(w) - math.log(sigma) - y, logS(w))
        return -float(np.sum(ll))

    start = [float(np.mean(y)), math.log(max(np.std(y), 0.1))]
    if dist == "exponential":
        start = start[:1]
    r = optimize.minimize(nll, start, method="BFGS", options={"gtol": 1e-10})
    r = optimize.minimize(nll, r.x, method="Nelder-Mead", options={"xatol": 1e-12, "fatol": 1e-13, "maxiter": 20000})
    h = 1e-5
    k = len(r.x)
    H = np.zeros((k, k))
    for i in range(k):
        for j in range(k):
            ei, ej = np.eye(k)[i] * h, np.eye(k)[j] * h
            H[i, j] = (nll(r.x + ei + ej) - nll(r.x + ei - ej) - nll(r.x - ei + ej) + nll(r.x - ei - ej)) / (4 * h * h)
    cov = np.linalg.inv(H)
    return {"dist": dist, "par": r.x, "cov": cov, "loglik": -r.fun, "k": k, "aic": 2 * r.fun + 2 * k}


def quantile(fit: dict, p: float, alpha: float = 0.05) -> tuple[float, float, float]:
    """Time by which a fraction p has failed, with a CI from the delta method on log t."""
    base = "weibull" if fit["dist"] == "exponential" else fit["dist"]
    zp = DISTS[base][3](p)
    mu = fit["par"][0]
    if fit["dist"] == "exponential":
        logt, grad = mu + zp, np.array([1.0])
    else:
        sigma = math.exp(fit["par"][1])
        logt, grad = mu + sigma * zp, np.array([1.0, sigma * zp])
    se = math.sqrt(float(grad @ fit["cov"] @ grad))
    z = stats.norm.ppf(1 - alpha / 2)
    return math.exp(logt), math.exp(logt - z * se), math.exp(logt + z * se)


def reliability(fit: dict, t: np.ndarray) -> np.ndarray:
    base = "weibull" if fit["dist"] == "exponential" else fit["dist"]
    sigma = 1.0 if fit["dist"] == "exponential" else math.exp(fit["par"][1])
    w = (np.log(t) - fit["par"][0]) / sigma
    return np.exp(DISTS[base][2](w))


def _params_table(fit: dict, alpha: float) -> list[list]:
    z = stats.norm.ppf(1 - alpha / 2)
    se = np.sqrt(np.diag(fit["cov"]))
    mu = fit["par"][0]
    rows = []
    if fit["dist"] in ("weibull", "exponential"):
        scale = math.exp(mu)
        rows.append(["Scale η (characteristic life)", scale, ci(math.exp(mu - z * se[0]), math.exp(mu + z * se[0]), ".5g")])
        if fit["dist"] == "weibull":
            ls = fit["par"][1]
            rows.append(["Shape β", math.exp(-ls), ci(math.exp(-ls - z * se[1]), math.exp(-ls + z * se[1]), ".4g")])
        else:
            rows.append(["Failure rate λ = 1/η", 1 / scale, ""])
    else:
        rows.append(["μ (log scale)", mu, ci(mu - z * se[0], mu + z * se[0], ".5g")])
        ls = fit["par"][1]
        rows.append(["σ (log scale)", math.exp(ls), ci(math.exp(ls - z * se[1]), math.exp(ls + z * se[1]), ".4g")])
    return rows


def median_ranks(t: np.ndarray, event: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Johnson's adjusted ranks for censored data, then Benard's median rank (i - 0.3)/(n + 0.4)."""
    order = np.argsort(t, kind="mergesort")
    ts, es = t[order], event[order]
    n = len(ts)
    prev, xs, ps = 0.0, [], []
    for i, (ti, ei) in enumerate(zip(ts, es)):
        reverse_rank = n - i
        if ei == 1:
            prev = prev + (n + 1 - prev) / (1 + reverse_rank)
            xs.append(ti)
            ps.append((prev - 0.3) / (n + 0.4))
    return np.array(xs), np.array(ps)


def life_data(df, dataset_id, time=None, event=None, mode=None, dist="weibull", percentiles="10, 50",
              times="", warranty=None, fleet=None, alpha=0.05, **_) -> dict:
    if not time:
        return error_result("life_data", "Choose the failure or censoring times.")
    cols = [c for c in (time, event, mode) if c]
    d = df[cols].dropna(subset=[time])
    t = pd.to_numeric(d[time], errors="coerce").to_numpy(float)
    e = (pd.to_numeric(d[event], errors="coerce").fillna(0).to_numpy() > 0).astype(int) if event else np.ones(len(t), int)
    ok = np.isfinite(t) & (t > 0)
    t, e = t[ok], e[ok]
    modes = d[mode].astype(str).to_numpy()[ok] if mode else None
    if e.sum() < 3:
        return error_result("life_data", "At least 3 failures are needed.")
    level = f"{100 * (1 - alpha):g}%"
    fits = {k: fit_dist(t, e, k) for k in ("weibull", "lognormal", "exponential", "loglogistic")}
    best = min(fits, key=lambda k: fits[k]["aic"])
    blocks = [table("Distribution Comparison",
                    [{"name": "Distribution", "type": "str"}, {"name": "Log-likelihood", "type": "float", "format": ".4f"},
                     {"name": "AIC", "type": "float", "format": ".3f"}, {"name": "Parameters", "type": "int"}],
                    [[(DISTS.get(k, ('Exponential',))[0] if k != "exponential" else "Exponential") + (" ★" if k == best else ""),
                      f["loglik"], f["aic"], f["k"]] for k, f in fits.items()],
                    footnote=f"{int(e.sum())} failures, {int((1 - e).sum())} censored. ★ lowest AIC. Times are on the "
                             "original scale (the log-likelihood includes the Jacobian).")]
    fit = fits[dist]
    name = "Exponential" if dist == "exponential" else DISTS[dist][0]
    blocks.append(table(f"{name} Parameters", [{"name": "Parameter", "type": "str"},
                                               {"name": "Estimate", "type": "float", "format": ".5g"},
                                               {"name": f"{level} CI", "type": "str"}], _params_table(fit, alpha),
                        footnote="Maximum likelihood with right censoring; CIs from the observed information."))
    prow = []
    for pct in [float(v) for v in str(percentiles).replace(";", ",").split(",") if v.strip()]:
        q, lo, hi = quantile(fit, pct / 100, alpha)
        prow.append([f"B{pct:g} life ({pct:g}% failed)", q, ci(lo, hi, ".5g")])
    for tv in [float(v) for v in str(times or "").replace(";", ",").split(",") if v.strip()]:
        prow.append([f"Reliability at t = {tv:g}", float(reliability(fit, np.array([tv]))[0]), ""])
    if prow:
        blocks.append(table("Percentiles and Reliability", [{"name": "Quantity", "type": "str"},
                                                            {"name": "Value", "type": "float", "format": ".5g"},
                                                            {"name": f"{level} CI", "type": "str"}], prow,
                            footnote="Percentile CIs by the delta method on the log scale."))
    if modes is not None:
        mrows = []
        mfits = {}
        for m in sorted(set(modes[e == 1])):
            em = ((modes == m) & (e == 1)).astype(int)
            if em.sum() >= 2:
                mfits[m] = fit_dist(t, em, dist)
                q10 = quantile(mfits[m], 0.10, alpha)[0]
                mrows.append([m, int(em.sum()), q10])
        if mrows:
            blocks.append(table("Competing Failure Modes", [{"name": "Mode", "type": "str"},
                                                            {"name": "Failures", "type": "int"},
                                                            {"name": "B10 life (this mode alone)", "type": "float",
                                                             "format": ".5g"}], mrows,
                                footnote="Each mode is fitted with the other modes' failures treated as censored; the "
                                         "system survives only if every mode does: R(t) = ∏ Rₖ(t)."))
    if warranty not in (None, "") and fleet not in (None, ""):
        w_, n_ = float(warranty), float(fleet)
        F = 1 - float(reliability(fit, np.array([w_]))[0])
        blocks.append(table("Warranty Prediction", [{"name": "Quantity", "type": "str"},
                                                    {"name": "Value", "type": "float", "format": ".5g"}],
                            [["Probability of failure within the warranty", F], ["Expected failures in the fleet", n_ * F],
                             ["95% range (binomial)", float(stats.binom.ppf(0.975, int(n_), F))]],
                            footnote=f"Warranty period {w_:g}; fleet of {n_:g} units; the range covers the random "
                                     "variation in a fleet of that size, not the uncertainty in the fit."))
    xs, ps = median_ranks(t, e)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.log(xs), y=np.log(-np.log(1 - ps)), mode="markers", name="Failures (median ranks)"))
    grid = np.linspace(np.log(t.min()), np.log(t.max()), 100)
    fig.add_trace(go.Scatter(x=grid, y=np.log(-np.log(reliability(fit, np.exp(grid)))), mode="lines", name=f"{name} fit"))
    fig.update_layout(template="plotly_dark", height=420, title="Probability plot (Weibull axes)",
                      xaxis_title=f"log {time}", yaxis_title="log(−log(1 − F))")
    blocks.append(figure("Probability plot", fig))
    if e.sum() < 10:
        blocks.append(warning("Fewer than 10 failures: the shape and the extreme percentiles are poorly determined."))
    steps = [step(1, "Log-location-scale model", r"\log T = \mu + \sigma W"),
             step(2, "Likelihood with censoring", r"L = \prod_{failed} f(t_i) \prod_{censored} S(t_i)"),
             step(3, "Percentile", r"t_p = \exp(\mu + \sigma w_p), \quad w_p = \log(-\log(1-p)) \ (\text{Weibull})")]
    return result("life_data", "Life Data Analysis", blocks, dataset_id=dataset_id, steps=steps)


def degradation(df, dataset_id, unit=None, time=None, value=None, threshold=None, dist="weibull", alpha=0.05, **_):
    if not (unit and time and value) or threshold in (None, ""):
        return error_result("degradation", "Choose the unit, time and measurement, and give the failure threshold.")
    thr = float(threshold)
    rows, pseudo = [], []
    for u, g in df[[unit, time, value]].dropna().groupby(unit):
        x, y = g[time].to_numpy(float), g[value].to_numpy(float)
        if len(x) < 2 or np.ptp(x) == 0:
            continue
        b, a = np.polyfit(x, y, 1)
        if b == 0 or (thr - a) / b <= 0:
            continue
        tf = (thr - a) / b
        pseudo.append(tf)
        rows.append([str(u), a, b, tf])
    if len(pseudo) < 3:
        return error_result("degradation", "At least three units must head towards the threshold.")
    blocks = [table("Pseudo Failure Times", [{"name": "Unit", "type": "str"},
                                             {"name": "Intercept", "type": "float", "format": ".5g"},
                                             {"name": "Slope", "type": "float", "format": ".5g"},
                                             {"name": "Time to threshold", "type": "float", "format": ".5g"}], rows,
                    footnote=f"A straight line per unit, extrapolated to the threshold {thr:g}.")]
    sub = life_data(pd.DataFrame({"t": pseudo}), dataset_id, time="t", dist=dist, alpha=alpha)
    blocks += [b for b in sub["blocks"] if b.get("type") in ("table", "figure")]
    blocks.append(info("Extrapolating far beyond the observed times assumes the path stays straight."))
    return result("degradation", "Degradation Analysis", blocks, dataset_id=dataset_id,
                  steps=[step(1, "Path per unit", r"y = a + b\,t \Rightarrow t_f = (y_{thr} - a)/b")])

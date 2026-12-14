"""Graph Builder charts from ADDITIONS_BACKLOG §2, second tier (the 2–4 day items).

Same contract as ``graph_builder_more``: ``build(df, mapping, opts, ctx)`` returns
``(figure, x_title, y_title, title)``. Tests check the numbers against R
(dcurves, cmprsk, pROC, metafor) and against the app's own quality analyses.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

from graph_builder_extra import (
    ChartError, _alarm_trace, _chart, _col, _groups, _is_num, _muted, _need_num, _opt, _ordered,
)
from graph_builder_more import _binary_truth, _num_opt

Z975 = 1.959963984540054


# ── Clinical / Diagnostic ───────────────────────────────────────────────────

def net_benefit(prob, truth, thresholds):
    """Net benefit of the model, of treating everyone, at each threshold (dcurves)."""
    n = len(truth)
    prev = truth.mean()
    model, treat_all = [], []
    for pt in thresholds:
        odds = pt / (1 - pt)
        pos = prob >= pt
        tp = np.sum(pos & (truth == 1)) / n
        fp = np.sum(pos & (truth == 0)) / n
        model.append(tp - fp * odds)
        treat_all.append(prev - (1 - prev) * odds)
    return np.array(model), np.array(treat_all)


def decision_curve(df, m, opts, ctx):
    prob, truth, positive = _binary_truth(df, m["x"], m["y"], "Decision Curve")
    if (prob < 0).any() or (prob > 1).any():
        raise ChartError("Decision Curve: the predicted risk must be a probability between 0 and 1.")
    top = min(max(_num_opt(opts, "dca_max", 0.5), 0.02), 0.99)
    thr = np.round(np.arange(0.01, top + 1e-9, 0.01), 4)
    model, treat_all = net_benefit(prob, truth, thr)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=thr, y=model, mode="lines", name=f"Model ({m['x']})",
                             line=dict(color=_col(ctx, 0), width=2.5)))
    fig.add_trace(go.Scatter(x=thr, y=treat_all, mode="lines", name="Treat all",
                             line=dict(color=_col(ctx, 1, "#F58518"), width=1.5)))
    fig.add_trace(go.Scatter(x=thr, y=np.zeros_like(thr), mode="lines", name="Treat none",
                             line=dict(color=_muted(ctx), dash="dash", width=1.5)))
    prev = truth.mean()
    lo = min(-0.05 * prev, float(np.min(model)))
    fig.update_yaxes(range=[lo - 0.01, prev * 1.1 + 0.01])
    better = thr[(model > treat_all) & (model > 0)]
    span = (f"the model adds net benefit for thresholds {better.min():.2f}–{better.max():.2f}"
            if len(better) else "the model does not beat treat-all or treat-none")
    title = f"Decision Curve (positive = {positive}, prevalence {prev:.1%}): {span}"
    return fig, "Threshold probability", "Net benefit", title


def cumulative_incidence(t, cause, k):
    """Aalen-Johansen cumulative incidence of cause k (cause 0 = censored)."""
    times = np.unique(t[cause > 0])
    s, cif, xs, ys = 1.0, 0.0, [0.0], [0.0]
    for tj in times:
        at_risk = np.sum(t >= tj)
        d_all = np.sum((t == tj) & (cause > 0))
        d_k = np.sum((t == tj) & (cause == k))
        cif += s * d_k / at_risk
        s *= 1 - d_all / at_risk
        xs.append(float(tj))
        ys.append(cif)
    return np.array(xs), np.array(ys)


def cif_plot(df, m, opts, ctx):
    time, event, color = m["x"], m["y"], m.get("color")
    chart = "Cumulative Incidence Plot"
    _need_num(df, time, "time variable", chart)
    _need_num(df, event, "event type", chart)
    frame = df.dropna(subset=[time, event] + ([color] if color else []))
    codes = frame[event].to_numpy(dtype=float)
    if (codes < 0).any() or not np.all(codes == np.round(codes)):
        raise ChartError(f"{chart}: code '{event}' as 0 = censored and 1, 2, … for each type of event.")
    causes = sorted(int(c) for c in np.unique(codes) if c > 0)
    if not causes:
        raise ChartError(f"{chart}: no events (codes above 0) in '{event}'.")
    if (frame[time] < 0).any():
        raise ChartError(f"{chart}: '{time}' contains negative times.")
    fig = go.Figure()
    finals = []
    if color:
        k = int(_num_opt(opts, "cif_cause", causes[0]))
        if k not in causes:
            raise ChartError(f"{chart}: event type {k} does not occur; the types are {causes}.")
        for i, (name, g) in enumerate(_groups(frame, color, 12, chart)):
            xs, ys = cumulative_incidence(g[time].to_numpy(dtype=float), g[event].to_numpy(dtype=float), k)
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line_shape="hv", name=str(name),
                                     line=dict(color=_col(ctx, i), width=2.2)))
            finals.append(f"{name} {ys[-1]:.1%}")
        title = f"Cumulative incidence of event type {k} by {color}: " + ", ".join(finals)
    else:
        t, c = frame[time].to_numpy(dtype=float), frame[event].to_numpy(dtype=float)
        for i, k in enumerate(causes[:8]):
            xs, ys = cumulative_incidence(t, c, k)
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line_shape="hv", name=f"Event type {k}",
                                     line=dict(color=_col(ctx, i), width=2.2)))
            finals.append(f"type {k} {ys[-1]:.1%}")
        title = "Cumulative incidence (Aalen-Johansen): " + ", ".join(finals)
    fig.update_yaxes(range=[0, 1], tickformat=".0%")
    return fig, time, "Cumulative incidence", title


def delong(truth, a, b):
    """Paired DeLong test of two AUCs (DeLong et al. 1988). Returns auc_a, auc_b, z, p."""
    pos, neg = truth == 1, truth == 0

    def components(s):
        x, y = s[pos], s[neg]
        psi = (x[:, None] > y[None, :]) + 0.5 * (x[:, None] == y[None, :])
        return psi.mean(), psi.mean(axis=1), psi.mean(axis=0)

    auc_a, v10a, v01a = components(a)
    auc_b, v10b, v01b = components(b)
    s10 = np.cov(np.vstack([v10a, v10b]))
    s01 = np.cov(np.vstack([v01a, v01b]))
    s = s10 / pos.sum() + s01 / neg.sum()
    var = s[0, 0] + s[1, 1] - 2 * s[0, 1]
    z = (auc_a - auc_b) / math.sqrt(var) if var > 0 else float("nan")
    return float(auc_a), float(auc_b), float(z), float(2 * stats.norm.sf(abs(z))) if var > 0 else float("nan")


def roc_comparison(df, m, opts, ctx):
    from sklearn.metrics import roc_curve

    chart = "ROC Comparison"
    a_col, b_col, outcome = m["x"], m["z"], m["y"]
    _need_num(df, b_col, "second score", chart)
    clean = df.dropna(subset=[a_col, b_col, outcome])
    a, truth, positive = _binary_truth(clean, a_col, outcome, chart)
    b = clean[b_col].to_numpy(dtype=float)
    if truth.sum() < 2 or (1 - truth).sum() < 2:
        raise ChartError(f"{chart} needs at least 2 cases in each outcome group.")
    auc_a, auc_b, z, p = delong(truth, a, b)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance",
                             line=dict(color=_muted(ctx), dash="dash", width=1.5), hoverinfo="skip"))
    for i, (col, s, area) in enumerate(((a_col, a, auc_a), (b_col, b, auc_b))):
        fpr, tpr, _ = roc_curve(truth, s)
        fig.add_trace(go.Scatter(x=fpr, y=tpr, mode="lines", name=f"{col} (AUC = {area:.3f})",
                                 line=dict(color=_col(ctx, i), width=2.5)))
    fig.update_xaxes(range=[-0.02, 1.02], constrain="domain")
    fig.update_yaxes(range=[-0.02, 1.02], scaleanchor="x", scaleratio=1)
    title = (f"ROC Comparison: AUC {auc_a:.3f} vs {auc_b:.3f}, DeLong z = {z:.3f}, p = {p:.4g} "
             f"(positive = {positive}, n = {len(truth)})")
    return fig, "1 − Specificity (false positive rate)", "Sensitivity (true positive rate)", title


# ── Meta-analysis ───────────────────────────────────────────────────────────

def _meta_inputs(df, m, opts, chart):
    est, lo, hi = m["x"], m["y2"], m["z"]
    for col, role in ((est, "estimate"), (lo, "lower limit"), (hi, "upper limit")):
        _need_num(df, col, role, chart)
    frame = df.dropna(subset=[est, lo, hi])
    if len(frame) < 3:
        raise ChartError(f"{chart} needs at least 3 studies.")
    if len(frame) > 500:
        raise ChartError(f"{chart}: {len(frame)} rows (limit 500).")
    ratio = opts.get("meta_scale", "Difference") == "Ratio (log scale)"
    e, l, h = (frame[c].to_numpy(dtype=float) for c in (est, lo, hi))
    if ratio:
        if (np.concatenate([e, l, h]) <= 0).any():
            raise ChartError(f"{chart}: ratios must be positive for the log scale.")
        e, l, h = np.log(e), np.log(l), np.log(h)
    se = (h - l) / (2 * Z975)
    if (se <= 0).any():
        raise ChartError(f"{chart}: every study needs an interval of positive width.")
    labels = ([str(s) for s in frame[m["y"]]] if m.get("y") else [f"Study {i + 1}" for i in range(len(e))])
    return e, se, labels, ratio


def _fixed(y, v):
    w = 1 / v
    return float(np.sum(w * y) / np.sum(w)), float(math.sqrt(1 / np.sum(w)))


def egger_test(y, se):
    """Egger's regression test: regress y/se on 1/se; test the intercept (t, k − 2 df)."""
    zs, prec = y / se, 1 / se
    x = np.column_stack([np.ones_like(prec), prec])
    beta, *_ = np.linalg.lstsq(x, zs, rcond=None)
    resid = zs - x @ beta
    k = len(y)
    s2 = float(resid @ resid) / (k - 2)
    cov = s2 * np.linalg.inv(x.T @ x)
    t = float(beta[0] / math.sqrt(cov[0, 0]))
    return float(beta[0]), t, float(2 * stats.t.sf(abs(t), k - 2))


def meta_funnel(df, m, opts, ctx):
    chart = "Meta-Analysis Funnel Plot"
    y, se, labels, ratio = _meta_inputs(df, m, opts, chart)
    theta, _ = _fixed(y, se ** 2)
    top = float(se.max()) * 1.05
    grid = np.linspace(0, top, 50)
    back = np.exp if ratio else (lambda v: v)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=back(np.concatenate([theta - Z975 * grid, (theta + Z975 * grid)[::-1]])),
                             y=np.concatenate([grid, grid[::-1]]), fill="toself", mode="lines",
                             line=dict(color=_muted(ctx), width=1, dash="dot"), fillcolor="rgba(128,128,128,0.12)",
                             name="95% pseudo-confidence region", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=back(y), y=se, mode="markers", name="Studies", text=labels,
                             marker=dict(color=_col(ctx, 0), size=9, line=dict(width=1, color="white")),
                             hovertemplate="%{text}<br>%{x:.4g}, SE %{y:.4g}<extra></extra>"))
    fig.add_vline(x=float(back(theta)), line_color="#E45756", line_width=1.5)
    fig.update_yaxes(autorange="reversed", rangemode="tozero")
    if ratio:
        fig.update_xaxes(type="log")
    if len(y) >= 3:
        b0, t, p = egger_test(y, se)
        egger = f"Egger's test: intercept {b0:.3f}, t = {t:.3f}, p = {p:.4g}"
    else:
        egger = ""
    note = " (fewer than 10 studies: the test has little power)" if len(y) < 10 else ""
    title = f"Funnel plot of {len(y)} studies, fixed-effect estimate {back(theta):.4g}. {egger}{note}"
    return fig, m["x"] + (" (log scale)" if ratio else ""), "Standard error", title


def galbraith(df, m, opts, ctx):
    chart = "Galbraith Plot"
    y, se, labels, ratio = _meta_inputs(df, m, opts, chart)
    theta, _ = _fixed(y, se ** 2)
    prec, zs = 1 / se, y / se
    out = np.abs(zs - theta * prec) > 2
    xs = np.array([0, prec.max() * 1.08])
    fig = go.Figure()
    for off, nm in ((0, "Fixed-effect estimate"), (2, "±2"), (-2, None)):
        fig.add_trace(go.Scatter(x=xs, y=theta * xs + off, mode="lines", name=nm, showlegend=nm is not None,
                                 line=dict(color="#E45756" if off == 0 else _muted(ctx),
                                           dash="solid" if off == 0 else "dash", width=1.5), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=prec, y=zs, mode="markers", name="Studies", text=labels,
                             marker=dict(color=np.where(out, "#E45756", _col(ctx, 0)), size=9),
                             hovertemplate="%{text}<br>1/SE %{x:.4g}, z %{y:.4g}<extra></extra>"))
    fig.add_hline(y=0, line_color=_muted(ctx), line_width=1)
    shown = math.exp(theta) if ratio else theta
    title = (f"Galbraith plot: slope = fixed-effect estimate {shown:.4g}"
             f"{' (ratio)' if ratio else ''}; {int(out.sum())} of {len(y)} studies outside ±2")
    return fig, "Precision (1 / SE)", "Standardised estimate (estimate / SE)", title


def baujat_points(y, se):
    """metafor::baujat for a fixed-effect model: contribution to Q and influence on the estimate."""
    v = se ** 2
    theta, _ = _fixed(y, v)
    xs = (y - theta) ** 2 / v
    ys = []
    for i in range(len(y)):
        keep = np.arange(len(y)) != i
        t_i, s_i = _fixed(y[keep], v[keep])
        ys.append((theta - t_i) ** 2 / s_i ** 2)
    return xs, np.array(ys)


def baujat(df, m, opts, ctx):
    y, se, labels, _ = _meta_inputs(df, m, opts, "Baujat Plot")
    xs, ys = baujat_points(y, se)
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers+text", text=labels, textposition="top center",
                               marker=dict(color=_col(ctx, 0), size=9), showlegend=False,
                               hovertemplate="%{text}<br>Q contribution %{x:.4g}<br>influence %{y:.4g}<extra></extra>"))
    top = int(np.argmax(xs + ys))
    q = float(xs.sum())
    title = (f"Baujat plot: Q = {q:.3f} on {len(y) - 1} df; {labels[top]} contributes most "
             f"({xs[top] / q:.0%} of Q)" if q > 0 else "Baujat plot")
    return fig, "Contribution to overall heterogeneity (Q)", "Influence on the pooled estimate", title


# ── Quality / SPC ───────────────────────────────────────────────────────────

def _limits(fig, labels, center, ucl, lcl):
    for name, lim in (("UCL", ucl), ("LCL", lcl)):
        fig.add_trace(go.Scatter(x=labels, y=np.broadcast_to(lim, (len(labels),)), mode="lines", name=name,
                                 line_shape="hvh", line=dict(color="#E45756", dash="dash", width=1.5),
                                 showlegend=name == "UCL", legendgroup="limits",
                                 hovertemplate=f"{name}=%{{y:.4g}}<extra></extra>"))
    fig.add_hline(y=center, line_color="#2a9d8f", line_width=1.5,
                  annotation_text=f"CL={center:.4g}", annotation_position="right")


def _counts(df, m, chart):
    cnt, order = m["y"], m.get("x")
    _need_num(df, cnt, "count (Y variable)", chart)
    frame, labels = _ordered(df, cnt, order)
    d = frame[cnt].to_numpy(dtype=float)
    if len(d) < 2:
        raise ChartError(f"{chart} needs at least 2 samples.")
    if (d < 0).any():
        raise ChartError(f"{chart}: '{cnt}' contains negative counts.")
    return frame, d, np.array([str(v) for v in labels]) if order and not _is_num(frame, order) else labels


def np_chart(df, m, opts, ctx):
    chart = "NP Chart"
    _need_num(df, m["y2"], "sample size", chart)
    frame, d, labels = _counts(df.dropna(subset=[m["y2"]]), m, chart)
    sizes = frame[m["y2"]].to_numpy(dtype=float)
    if sizes.min() < 1 or not np.allclose(sizes, sizes[0]):
        raise ChartError(f"{chart} needs the same sample size in every row; with varying sizes use a P Chart.")
    n = float(sizes[0])
    if (d > n).any():
        raise ChartError(f"{chart}: some counts exceed the sample size {n:g}.")
    pbar = float(d.sum() / (n * len(d)))
    center = n * pbar
    sigma = math.sqrt(n * pbar * (1 - pbar))
    ucl, lcl = center + 3 * sigma, max(center - 3 * sigma, 0.0)
    fig = go.Figure(go.Scatter(x=labels, y=d, mode="lines+markers", name="Defective items",
                               line=dict(color=_col(ctx, 0))))
    _limits(fig, labels, center, ucl, lcl)
    out = (d > ucl) | (d < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, d, out))
    fig.update_layout(margin=dict(r=90))
    return fig, m.get("x") or "Sample", "Number defective", (
        f"NP Chart (n = {n:g}): centre {center:.4g}, limits {lcl:.4g} to {ucl:.4g}, "
        f"{int(out.sum())} beyond limits")


def c_chart(df, m, opts, ctx):
    chart = "C Chart"
    frame, d, labels = _counts(df, m, chart)
    center = float(d.mean())
    ucl, lcl = center + 3 * math.sqrt(center), max(center - 3 * math.sqrt(center), 0.0)
    fig = go.Figure(go.Scatter(x=labels, y=d, mode="lines+markers", name="Defects",
                               line=dict(color=_col(ctx, 0))))
    _limits(fig, labels, center, ucl, lcl)
    out = (d > ucl) | (d < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, d, out))
    fig.update_layout(margin=dict(r=90))
    return fig, m.get("x") or "Unit", "Defects per unit", (
        f"C Chart: centre {center:.4g}, limits {lcl:.4g} to {ucl:.4g}, {int(out.sum())} beyond limits")


def _measure(df, m, chart):
    y = m["y"]
    _need_num(df, y, "measurement (Y variable)", chart)
    frame, labels = _ordered(df, y, m.get("x"))
    x = frame[y].to_numpy(dtype=float)
    if len(x) < 3:
        raise ChartError(f"{chart} needs at least 3 observations.")
    sigma = float(np.mean(np.abs(np.diff(x))) / 1.128)
    if sigma <= 0:
        raise ChartError(f"{chart}: the measurements do not vary.")
    return x, labels, sigma


def ewma_chart(df, m, opts, ctx):
    chart = "EWMA Chart"
    x, labels, sd = _measure(df, m, chart)
    lam = _num_opt(opts, "ewma_lambda", 0.2)
    big_l = _num_opt(opts, "ewma_L", 3.0)
    if not 0 < lam <= 1:
        raise ChartError(f"{chart}: λ must be between 0 and 1.")
    mu = float(x.mean())
    z = np.empty(len(x))
    prev = mu
    for i, xi in enumerate(x):
        prev = lam * xi + (1 - lam) * prev
        z[i] = prev
    factor = np.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * np.arange(1, len(x) + 1))))
    ucl, lcl = mu + big_l * sd * factor, mu - big_l * sd * factor
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=labels, y=x, mode="markers", name="Observations",
                             marker=dict(color=_muted(ctx), size=5)))
    fig.add_trace(go.Scatter(x=labels, y=z, mode="lines+markers", name="EWMA", line=dict(color=_col(ctx, 0))))
    _limits(fig, labels, mu, ucl, lcl)
    out = (z > ucl) | (z < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, z, out))
    fig.update_layout(margin=dict(r=90))
    return fig, m.get("x") or "Observation", m["y"], (
        f"EWMA Chart (λ = {lam:g}, L = {big_l:g}, σ = MR̄/1.128 = {sd:.4g}): {int(out.sum())} signal(s)")


def cusum_chart(df, m, opts, ctx):
    chart = "CUSUM Chart"
    x, labels, sd = _measure(df, m, chart)
    k = _num_opt(opts, "cusum_k", 0.5)
    h = _num_opt(opts, "cusum_h", 5.0)
    mu = float(x.mean())
    cpos, cneg = np.zeros(len(x)), np.zeros(len(x))
    for i, xi in enumerate(x):
        dev = (xi - mu) / sd
        cpos[i] = max(0.0, (cpos[i - 1] if i else 0.0) + dev - k)
        cneg[i] = max(0.0, (cneg[i - 1] if i else 0.0) - dev - k)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=labels, y=cpos, mode="lines+markers", name="C⁺ (upward)",
                             line=dict(color=_col(ctx, 0))))
    fig.add_trace(go.Scatter(x=labels, y=-cneg, mode="lines+markers", name="C⁻ (downward)",
                             line=dict(color=_col(ctx, 1, "#F58518"))))
    for lim in (h, -h):
        fig.add_hline(y=lim, line_color="#E45756", line_dash="dash", line_width=1.5,
                      annotation_text=f"{'+' if lim > 0 else '−'}h = {h:g}", annotation_position="right")
    fig.add_hline(y=0, line_color=_muted(ctx), line_width=1)
    out = (cpos > h) | (cneg > h)
    if out.any():
        fig.add_trace(_alarm_trace(labels, np.where(cpos > h, cpos, -cneg), out))
    fig.update_layout(margin=dict(r=90))
    return fig, m.get("x") or "Observation", "Cumulative sum (σ units)", (
        f"CUSUM Chart (k = {k:g}, h = {h:g}, target {mu:.4g}, σ = {sd:.4g}): {int(out.sum())} signal(s)")


# ── Time series ─────────────────────────────────────────────────────────────

def lag_plot(df, m, opts, ctx):
    chart = "Lag Plot"
    y = m["y"]
    _need_num(df, y, "value (Y variable)", chart)
    frame, _ = _ordered(df, y, m.get("x"))
    v = frame[y].to_numpy(dtype=float)
    lag = int(_num_opt(opts, "lag_k", 1))
    if lag < 1 or lag >= len(v) - 2:
        raise ChartError(f"{chart}: the lag must be between 1 and {len(v) - 3}.")
    a, b = v[:-lag], v[lag:]
    d = v - v.mean()
    acf = float(np.sum(d[:-lag] * d[lag:]) / np.sum(d * d))
    fig = go.Figure(go.Scatter(x=a, y=b, mode="markers", marker=dict(color=_col(ctx, 0), size=7, opacity=0.75),
                               showlegend=False))
    lo, hi = float(min(a.min(), b.min())), float(max(a.max(), b.max()))
    fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", line=dict(color=_muted(ctx), dash="dash"),
                             showlegend=False, hoverinfo="skip"))
    return fig, f"{y} at time t", f"{y} at time t + {lag}", (
        f"Lag {lag} plot of {y}: autocorrelation r({lag}) = {acf:.3f} (n = {len(v)})")


_SEASONS = {"Month": ("month", ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]),
            "Quarter": ("quarter", ["Q1", "Q2", "Q3", "Q4"]),
            "Day of week": ("dayofweek", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])}


def seasonal_subseries(df, m, opts, ctx):
    chart = "Seasonal Subseries Plot"
    y, x = m["y"], m["x"]
    _need_num(df, y, "value (Y variable)", chart)
    frame = df.dropna(subset=[y, x]).copy()
    season = opts.get("season", "Month")
    if season == "Position in cycle":
        period = int(_num_opt(opts, "season_period", 12))
        if period < 2:
            raise ChartError(f"{chart}: the cycle length must be at least 2.")
        frame = frame.sort_values(x, kind="stable") if _is_num(frame, x) else frame
        frame["_s"] = np.arange(len(frame)) % period
        names = [str(i + 1) for i in range(period)]
    else:
        dates = pd.to_datetime(frame[x], errors="coerce")
        if dates.isna().all():
            raise ChartError(f"{chart}: '{x}' is not a date; choose a date column or "
                             "'Position in cycle' with a cycle length.")
        frame = frame.assign(_d=dates).dropna(subset=["_d"]).sort_values("_d")
        attr, names = _SEASONS.get(season, _SEASONS["Month"])
        frame["_s"] = getattr(frame["_d"].dt, attr) - (1 if attr in ("month", "quarter") else 0)
    fig = go.Figure()
    width = 0.8
    means = []
    for s, label in enumerate(names):
        g = frame[frame["_s"] == s]
        if g.empty:
            continue
        xs = s + np.linspace(-width / 2, width / 2, len(g)) if len(g) > 1 else np.array([float(s)])
        fig.add_trace(go.Scatter(x=xs, y=g[y], mode="lines+markers", showlegend=False,
                                 line=dict(color=_col(ctx, 0), width=1.5), marker=dict(size=4),
                                 hovertemplate=f"{label}<br>%{{y:.4g}}<extra></extra>"))
        mean = float(g[y].mean())
        means.append((label, mean))
        fig.add_trace(go.Scatter(x=[s - width / 2, s + width / 2], y=[mean, mean], mode="lines", showlegend=False,
                                 line=dict(color="#E45756", width=2.5), hovertemplate=f"{label} mean %{{y:.4g}}<extra></extra>"))
    if not means:
        raise ChartError(f"{chart}: no values to plot.")
    fig.update_xaxes(tickvals=list(range(len(names))), ticktext=names)
    hi = max(means, key=lambda t: t[1])
    lo = min(means, key=lambda t: t[1])
    return fig, season, y, f"Seasonal subseries of {y}: highest mean in {hi[0]} ({hi[1]:.4g}), lowest in {lo[0]} ({lo[1]:.4g})"


# ── Composition / comparison ────────────────────────────────────────────────

def _levels(series):
    vals = series.dropna().unique()
    try:
        return sorted(vals, key=float)
    except (TypeError, ValueError):
        return sorted(vals, key=str)


def likert_diverging(df, m, opts, ctx):
    chart = "Likert Diverging Bar"
    item, resp = m["x"], m["y"]
    frame = df.dropna(subset=[item, resp])
    levels = _levels(frame[resp])
    if not 2 <= len(levels) <= 11:
        raise ChartError(f"{chart}: '{resp}' needs 2–11 ordered response levels; it has {len(levels)}.")
    items = list(dict.fromkeys(frame[item]))
    if len(items) > 40:
        raise ChartError(f"{chart}: {len(items)} items (limit 40).")
    pct = pd.crosstab(frame[item], frame[resp], normalize="index").reindex(index=items, columns=levels,
                                                                         fill_value=0) * 100
    k = len(levels)
    mid = k // 2
    neutral = k % 2 == 1
    from plotly.colors import sample_colorscale
    colors = sample_colorscale("RdBu", [i / (k - 1) for i in range(k)])
    fig = go.Figure()
    # Negative side: levels below the middle, drawn outward from 0 (nearest the centre first).
    left = [i for i in range(mid)][::-1]
    right = list(range(mid + (1 if neutral else 0), k))
    labels = [str(i) for i in items]
    if neutral:
        half = pct[levels[mid]] / 2
        fig.add_trace(go.Bar(y=labels, x=-half, base=0, orientation="h", marker_color="#bbbbbb",
                             name=str(levels[mid]), legendgroup="n", showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Bar(y=labels, x=half, base=0, orientation="h", marker_color="#bbbbbb",
                             name=str(levels[mid]), legendgroup="n",
                             customdata=pct[levels[mid]], hovertemplate="%{y}: %{customdata:.1f}%<extra></extra>"))
        start_neg, start_pos = -half, half
    else:
        start_neg = start_pos = pd.Series(0.0, index=pct.index)
    base = start_neg.copy()
    for i in left:
        v = pct[levels[i]]
        fig.add_trace(go.Bar(y=labels, x=-v, base=base, orientation="h", marker_color=colors[i],
                             name=str(levels[i]), customdata=v, hovertemplate="%{y}: %{customdata:.1f}%<extra></extra>"))
        base = base - v
    base = start_pos.copy()
    for i in right:
        v = pct[levels[i]]
        fig.add_trace(go.Bar(y=labels, x=v, base=base, orientation="h", marker_color=colors[i],
                             name=str(levels[i]), customdata=v, hovertemplate="%{y}: %{customdata:.1f}%<extra></extra>"))
        base = base + v
    fig.add_vline(x=0, line_color=_muted(ctx), line_width=1)
    fig.update_layout(barmode="overlay", legend_traceorder="normal")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=labels[::-1])
    ctx["height"] = max(360, 32 * len(items) + 160)
    agree = pct[[levels[i] for i in right]].sum(axis=1)
    return fig, "Percent of responses (negative left, positive right)", "", (
        f"Likert responses to {len(items)} item(s): highest agreement {agree.idxmax()} ({agree.max():.0f}%)")


def marimekko(df, m, opts, ctx):
    chart = "Marimekko Chart"
    col, seg, weight = m["x"], m["color"], m.get("y")
    if weight:
        _need_num(df, weight, "value", chart)
    frame = df.dropna(subset=[col, seg] + ([weight] if weight else []))
    tab = (frame.groupby([col, seg])[weight].sum().unstack(fill_value=0) if weight
           else pd.crosstab(frame[col], frame[seg]))
    if (tab.to_numpy() < 0).any():
        raise ChartError(f"{chart}: values must not be negative.")
    if tab.shape[0] > 30 or tab.shape[1] > 20:
        raise ChartError(f"{chart}: too many categories ({tab.shape[0]} × {tab.shape[1]}; limit 30 × 20).")
    total = float(tab.to_numpy().sum())
    if total <= 0:
        raise ChartError(f"{chart}: the total is zero.")
    widths = tab.sum(axis=1) / total * 100
    lefts = widths.cumsum() - widths
    shares = tab.div(tab.sum(axis=1), axis=0).fillna(0) * 100
    fig = go.Figure()
    for i, s in enumerate(tab.columns):
        fig.add_trace(go.Bar(x=lefts + widths / 2, y=shares[s], width=widths, name=str(s), marker_color=_col(ctx, i),
                             marker_line=dict(color="white", width=1), offset=0,
                             customdata=np.column_stack([tab[s], [str(c) for c in tab.index]]),
                             hovertemplate=f"%{{customdata[1]}} · {s}: %{{y:.1f}}% (%{{customdata[0]}})<extra></extra>"))
    fig.update_traces(offset=None)
    fig.update_layout(barmode="stack", bargap=0)
    fig.update_xaxes(tickvals=list(lefts + widths / 2), ticktext=[str(c) for c in tab.index], range=[0, 100])
    fig.update_yaxes(range=[0, 100], ticksuffix="%")
    return fig, f"{col} (width = share of the total)", f"Share of {seg}", (
        f"Marimekko chart of {col} by {seg}: {tab.shape[0]} columns, total {total:g}")


def streamgraph(df, m, opts, ctx):
    chart = "Streamgraph"
    x, y, color = m["x"], m["y"], m["color"]
    _need_num(df, y, "value (Y variable)", chart)
    frame = df.dropna(subset=[x, y, color])
    if (frame[y] < 0).any():
        raise ChartError(f"{chart}: values must not be negative.")
    wide = frame.pivot_table(index=x, columns=color, values=y, aggfunc="sum", fill_value=0).sort_index()
    if wide.shape[1] > 20:
        raise ChartError(f"{chart}: {wide.shape[1]} groups (limit 20).")
    if len(wide) < 2:
        raise ChartError(f"{chart} needs at least 2 time points.")
    totals = wide.sum(axis=1)
    base = -totals / 2  # symmetric "silhouette" baseline
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=wide.index, y=base, mode="lines", line=dict(width=0), showlegend=False,
                             hoverinfo="skip"))
    run = base.copy()
    for i, g in enumerate(wide.columns):
        run = run + wide[g]
        fig.add_trace(go.Scatter(x=wide.index, y=run, mode="lines", fill="tonexty", name=str(g),
                                 line=dict(width=0.5, color=_col(ctx, i), shape="spline"),
                                 customdata=wide[g], hovertemplate=f"{g}: %{{customdata:.4g}}<extra></extra>"))
    fig.update_yaxes(showticklabels=False, zeroline=False)
    peak = totals.idxmax()
    return fig, x, f"{y} (stacked around a centre line)", (
        f"Streamgraph of {y} by {color}: {wide.shape[1]} groups, largest total at {peak} ({totals.max():.4g})")


# ── registry ────────────────────────────────────────────────────────────────

_META_ROLES = (["x", "y2", "z"], ["y"],
               {"x": "Estimate", "y2": "Lower 95% limit", "z": "Upper 95% limit", "y": "Study label"},
               ["x", "y2", "z"])
_META_SCALE = _opt("meta_scale", "Effect scale", "select", "Difference", options=["Difference", "Ratio (log scale)"])

TIER2_CHARTS = {
    "Decision Curve": _chart(
        "Clinical / Diagnostic", decision_curve, ["x", "y"], [],
        {"x": "Predicted risk (0–1)", "y": "Outcome (2 values)"}, ["x"],
        "Net benefit of acting on the model across threshold probabilities, against treating all or none.",
        [_opt("dca_max", "Highest threshold", "number", 0.5, min=0.02, max=0.99, step=0.01)]),
    "Cumulative Incidence Plot": _chart(
        "Clinical / Diagnostic", cif_plot, ["x", "y"], ["color"],
        {"x": "Time", "y": "Event type (0 = censored, 1, 2, …)", "color": "Group by"}, ["x", "y"],
        "Aalen-Johansen cumulative incidence for competing risks.",
        [_opt("cif_cause", "Event type shown by group", "number", 1, min=1, step=1)]),
    "ROC Comparison": _chart(
        "Clinical / Diagnostic", roc_comparison, ["x", "z", "y"], [],
        {"x": "Score A", "z": "Score B", "y": "Outcome (2 values)"}, ["x", "z"],
        "Two ROC curves on the same cases, with DeLong's test of the difference in AUC."),
    "Meta-Analysis Funnel Plot": _chart(
        "Clinical / Diagnostic", meta_funnel, *_META_ROLES,
        "Study estimates against their standard errors, with Egger's test of asymmetry.", [_META_SCALE]),
    "Galbraith Plot": _chart(
        "Clinical / Diagnostic", galbraith, *_META_ROLES,
        "Radial plot: standardised estimate against precision; studies outside ±2 stand out.", [_META_SCALE]),
    "Baujat Plot": _chart(
        "Clinical / Diagnostic", baujat, *_META_ROLES,
        "Each study's contribution to heterogeneity against its influence on the pooled estimate.", [_META_SCALE]),
    "NP Chart": _chart(
        "Quality / SPC", np_chart, ["y", "y2"], ["x"],
        {"y": "Number defective", "y2": "Sample size (constant)", "x": "Sample ID / order"}, ["y", "y2"],
        "Number of defective items per sample of constant size, with 3σ limits."),
    "C Chart": _chart(
        "Quality / SPC", c_chart, ["y"], ["x"], {"y": "Number of defects", "x": "Unit ID / order"}, ["y"],
        "Defects per inspection unit of constant size, with Poisson 3σ limits."),
    "EWMA Chart": _chart(
        "Quality / SPC", ewma_chart, ["y"], ["x"], {"y": "Measurement", "x": "Order by"}, ["y"],
        "Exponentially weighted moving average, sensitive to small persistent shifts.",
        [_opt("ewma_lambda", "λ (weight of the newest value)", "number", 0.2, min=0.01, max=1, step=0.01),
         _opt("ewma_L", "Limit width L (σ)", "number", 3.0, min=1, max=5, step=0.1)]),
    "CUSUM Chart": _chart(
        "Quality / SPC", cusum_chart, ["y"], ["x"], {"y": "Measurement", "x": "Order by"}, ["y"],
        "Tabular CUSUM of upward and downward deviations from the target.",
        [_opt("cusum_k", "Slack k (σ)", "number", 0.5, min=0, max=3, step=0.1),
         _opt("cusum_h", "Decision interval h (σ)", "number", 5.0, min=1, max=10, step=0.5)]),
    "Lag Plot": _chart(
        "Time Series", lag_plot, ["y"], ["x"], {"y": "Value", "x": "Order by"}, ["y"],
        "Each value against the value k steps later; structure shows autocorrelation.",
        [_opt("lag_k", "Lag", "number", 1, min=1, max=100, step=1)]),
    "Seasonal Subseries Plot": _chart(
        "Time Series", seasonal_subseries, ["y", "x"], [], {"y": "Value", "x": "Date / order"}, ["y"],
        "One small series per season (month, quarter, weekday) with its mean.",
        [_opt("season", "Season", "select", "Month", options=["Month", "Quarter", "Day of week", "Position in cycle"]),
         _opt("season_period", "Cycle length (Position in cycle)", "number", 12, min=2, max=366, step=1)]),
    "Likert Diverging Bar": _chart(
        "Composition", likert_diverging, ["x", "y"], [], {"x": "Item / question", "y": "Response (ordered)"}, [],
        "Percent of each response per item, negative answers left of zero and positive right."),
    "Marimekko Chart": _chart(
        "Composition", marimekko, ["x", "color"], ["y"], {"x": "Column category", "color": "Segment", "y": "Value"},
        ["y"], "Column widths show each category's share of the total; segments show the mix inside it."),
    "Streamgraph": _chart(
        "Composition", streamgraph, ["x", "y", "color"], [], {"x": "Time", "y": "Value", "color": "Group"}, ["y"],
        "Stacked areas flowing around a centre line, to show how a composition changes over time."),
}

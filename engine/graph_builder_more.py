"""More registry-driven Graph Builder charts (ADDITIONS_BACKLOG §2).

Each builder has the signature ``build(df, mapping, opts, ctx)`` and returns
``(figure, x_title, y_title, title)``, like the charts in ``graph_builder_extra``.
The statistics drawn are computed here from the user's rows; tests check them
against independent implementations (scikit-learn, statsmodels, R).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from graph_builder_extra import (
    _SPC, ChartError, _alarm_trace, _chart, _col, _groups, _is_num, _km_table, _limit_lines,
    _muted, _need_num, _opt, _ordered,
)


# ── shared helpers ──────────────────────────────────────────────────────────

def _binary_truth(df, score, outcome, chart):
    """Rows with a numeric score and a 2-level outcome; the higher level is positive."""
    _need_num(df, score, "score (X variable)", chart)
    clean = df.dropna(subset=[score, outcome])
    levels = sorted(clean[outcome].unique(), key=lambda v: (str(type(v)), v))
    if len(levels) != 2:
        raise ChartError(f"{chart} needs an outcome with exactly 2 values; '{outcome}' has "
                         f"{len(levels)}.")
    positive = levels[1]
    truth = (clean[outcome] == positive).to_numpy().astype(int)
    return clean[score].to_numpy(dtype=float), truth, positive


def _event_frame(df, time, event, chart):
    _need_num(df, time, "time variable", chart)
    frame = df.dropna(subset=[time, event])
    ev = frame[event]
    if pd.api.types.is_bool_dtype(ev):
        ev = ev.astype(int)
    if pd.api.types.is_numeric_dtype(ev):
        from event_coding import as_event01
        ev = pd.Series(as_event01(ev.to_numpy()), index=ev.index)
    if not pd.api.types.is_numeric_dtype(ev) or not set(np.unique(ev)) <= {0, 1}:
        raise ChartError(f"{chart}: the event variable '{event}' must be coded 0/1 "
                         "(1 = event occurred, 0 = censored) or 1/2 (2 = event).")
    if (frame[time] < 0).any():
        raise ChartError(f"{chart}: '{time}' contains negative times.")
    if frame.empty:
        raise ChartError(f"{chart}: no rows have both a time and an event value.")
    return frame.assign(**{event: ev.astype(int)})


def _num_opt(opts, key, default):
    v = opts.get(key)
    if isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v):
        return float(v)
    return default


# ── Clinical / Diagnostic ───────────────────────────────────────────────────

def confusion_matrix(df, m, opts, ctx):
    actual, predicted = m["x"], m["y"]
    clean = df.dropna(subset=[actual, predicted])
    if clean.empty:
        raise ChartError("Confusion Matrix: no row has both an actual and a predicted class.")
    a = clean[actual].astype(str).to_numpy()
    p = clean[predicted].astype(str).to_numpy()
    labels = sorted(set(a) | set(p))
    if len(labels) > 20:
        raise ChartError(f"Confusion Matrix: {len(labels)} classes (limit 20).")
    idx = {c: i for i, c in enumerate(labels)}
    mat = np.zeros((len(labels), len(labels)), dtype=int)
    for ai, pi in zip(a, p):
        mat[idx[ai], idx[pi]] += 1
    n = mat.sum()
    row_tot = mat.sum(axis=1, keepdims=True)
    row_pct = np.divide(mat, row_tot, out=np.zeros(mat.shape), where=row_tot > 0)
    po = np.trace(mat) / n
    pe = float((mat.sum(axis=1) * mat.sum(axis=0)).sum()) / n ** 2
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    text = [[f"{mat[i, j]}<br>{row_pct[i, j]:.0%}" for j in range(len(labels))]
            for i in range(len(labels))]
    fig = go.Figure(go.Heatmap(
        z=row_pct, x=labels, y=labels, text=text, texttemplate="%{text}",
        colorscale="Blues", zmin=0, zmax=1, colorbar=dict(title="Row %", tickformat=".0%"),
        customdata=mat, hovertemplate="actual %{y}<br>predicted %{x}<br>n = %{customdata}"
                                      "<br>%{z:.1%} of actual<extra></extra>"))
    fig.update_xaxes(type="category", side="bottom")
    fig.update_yaxes(type="category", autorange="reversed")
    title = f"Confusion Matrix: accuracy = {po:.1%}, Cohen's κ = {kappa:.3f} (n = {n})"
    if len(labels) == 2:
        tn, fp, fn, tp = mat[0, 0], mat[0, 1], mat[1, 0], mat[1, 1]
        if tp + fn and tn + fp:
            title += (f"; sensitivity = {tp / (tp + fn):.1%}, specificity = {tn / (tn + fp):.1%} "
                      f"(positive = {labels[1]})")
    return fig, f"Predicted ({predicted})", f"Actual ({actual})", title


def precision_recall(df, m, opts, ctx):
    from sklearn.metrics import average_precision_score, precision_recall_curve

    score, truth, positive = _binary_truth(df, m["x"], m["y"], "Precision-Recall Curve")
    if truth.sum() == 0:
        raise ChartError("Precision-Recall Curve: no positive outcomes.")
    prec, rec, thr = precision_recall_curve(truth, score)
    ap = float(average_precision_score(truth, score))
    prev = float(truth.mean())
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[prev, prev], mode="lines",
                             name=f"No skill (prevalence = {prev:.3f})",
                             line=dict(color=_muted(ctx), dash="dash", width=1.5), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=rec, y=prec, mode="lines", line_shape="vh",
                             name=f"PR curve (AP = {ap:.3f})", line=dict(color=_col(ctx, 0), width=2.5),
                             customdata=np.append(thr, np.nan),
                             hovertemplate="recall=%{x:.3f}<br>precision=%{y:.3f}"
                                           "<br>threshold=%{customdata:.4g}<extra></extra>"))
    fig.update_xaxes(range=[-0.02, 1.02])
    fig.update_yaxes(range=[-0.02, 1.02])
    title = (f"Precision-Recall Curve: average precision = {ap:.3f} (positive = {positive}, "
             f"prevalence = {prev:.1%})")
    return fig, "Recall (sensitivity)", "Precision (positive predictive value)", title


def threshold_plot(df, m, opts, ctx):
    from sklearn.metrics import roc_curve

    score, truth, positive = _binary_truth(df, m["x"], m["y"], "Sensitivity-Specificity Plot")
    if truth.sum() in (0, len(truth)):
        raise ChartError("Sensitivity-Specificity Plot needs both outcome values present.")
    fpr, tpr, thr = roc_curve(truth, score, drop_intermediate=False)
    keep = np.isfinite(thr)
    thr, sens, spec = thr[keep], tpr[keep], 1 - fpr[keep]
    order = np.argsort(thr)
    thr, sens, spec = thr[order], sens[order], spec[order]
    best = int(np.argmax(sens + spec - 1))
    fig = go.Figure()
    for i, (name, y) in enumerate((("Sensitivity", sens), ("Specificity", spec))):
        fig.add_trace(go.Scatter(x=thr, y=y, mode="lines", line_shape="hv", name=name,
                                 line=dict(color=_col(ctx, i), width=2.5),
                                 hovertemplate=f"threshold=%{{x:.4g}}<br>{name.lower()}=%{{y:.3f}}<extra></extra>"))
    fig.add_vline(x=float(thr[best]), line_dash="dash", line_color="#E45756", line_width=1.5,
                  annotation_text=f"Youden cut-off {thr[best]:.4g}", annotation_position="top")
    fig.update_yaxes(range=[-0.02, 1.02], tickformat=".0%")
    title = (f"Sensitivity and specificity by threshold (positive = {positive}: score ≥ cut-off); "
             f"Youden's J = {sens[best] + spec[best] - 1:.3f} at {thr[best]:.4g}")
    return fig, f"Threshold on {m['x']}", "Proportion", title


def calibration_plot(df, m, opts, ctx):
    import statsmodels.api as sm

    prob, outcome = m["x"], m["y"]
    p, truth, positive = _binary_truth(df, prob, outcome, "Calibration Plot")
    if (p < 0).any() or (p > 1).any():
        raise ChartError(f"Calibration Plot: '{prob}' must hold predicted probabilities between 0 and 1.")
    bins = int(_num_opt(opts, "cal_bins", 10))
    bins = max(2, min(bins, len(p) // 2 or 2))
    groups = pd.qcut(pd.Series(p).rank(method="first"), bins, labels=False)
    tab = pd.DataFrame({"p": p, "y": truth, "g": groups}).groupby("g").agg(
        pred=("p", "mean"), obs=("y", "mean"), n=("y", "size"), k=("y", "sum"))
    z = 1.959963984540054
    # Wilson score interval for each bin's observed proportion.
    denom = 1 + z ** 2 / tab.n
    centre = (tab.obs + z ** 2 / (2 * tab.n)) / denom
    half = z * np.sqrt(tab.obs * (1 - tab.obs) / tab.n + z ** 2 / (4 * tab.n ** 2)) / denom
    lo, hi = centre - half, centre + half
    brier = float(np.mean((p - truth) ** 2))
    citl = float(truth.mean() - p.mean())
    slope = None
    pc = np.clip(p, 1e-6, 1 - 1e-6)
    if 0 < truth.sum() < len(truth):
        try:
            fit = sm.GLM(truth, sm.add_constant(np.log(pc / (1 - pc))),
                         family=sm.families.Binomial()).fit()
            slope = float(fit.params[1])
        except Exception:
            slope = None
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect calibration",
                             line=dict(color=_muted(ctx), dash="dash", width=1.5), hoverinfo="skip"))
    fig.add_trace(go.Scatter(
        x=tab.pred, y=tab.obs, mode="lines+markers", name=f"Observed ({bins} risk groups)",
        line=dict(color=_col(ctx, 0), width=2), marker=dict(size=8),
        error_y=dict(type="data", symmetric=False, array=hi - tab.obs, arrayminus=tab.obs - lo,
                     color=_col(ctx, 0), width=3),
        customdata=np.column_stack([tab.k, tab.n]),
        hovertemplate="predicted=%{x:.3f}<br>observed=%{y:.3f}"
                      " (%{customdata[0]:g}/%{customdata[1]:g})<extra></extra>"))
    fig.add_trace(go.Histogram(x=p, name="Predictions", yaxis="y2", nbinsx=40, opacity=0.35,
                               marker_color=_col(ctx, 1), hoverinfo="skip"))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, showticklabels=False,
                                  range=[0, None]), barmode="overlay")
    fig.update_xaxes(range=[-0.02, 1.02])
    fig.update_yaxes(range=[-0.02, 1.02])
    title = f"Calibration (positive = {positive}): Brier = {brier:.4f}, calibration-in-the-large = {citl:+.3f}"
    if slope is not None:
        title += f", slope = {slope:.3f}"
    return fig, f"Predicted probability ({prob})", "Observed proportion", title


def _logit(q):
    return math.log(q / (1 - q))


def fagan_nomogram(df, m, opts, ctx):
    test, outcome = m["x"], m["y"]
    clean = df.dropna(subset=[test, outcome])

    def two(col, role):
        lv = sorted(clean[col].unique(), key=lambda v: (str(type(v)), v))
        if len(lv) != 2:
            raise ChartError(f"Fagan Nomogram needs a {role} with exactly 2 values; '{col}' has {len(lv)}.")
        return (clean[col] == lv[1]).to_numpy(), lv[1]

    pos, pos_label = two(test, "test result")
    dis, dis_label = two(outcome, "disease status")
    tp, fn = int((pos & dis).sum()), int((~pos & dis).sum())
    fp, tn = int((pos & ~dis).sum()), int((~pos & ~dis).sum())
    if not (tp + fn and fp + tn):
        raise ChartError("Fagan Nomogram needs both diseased and non-diseased rows.")
    sens, spec = tp / (tp + fn), tn / (tn + fp)
    if not (0 < sens < 1 and 0 < spec < 1):
        raise ChartError("Fagan Nomogram: sensitivity and specificity must both lie strictly "
                         "between 0 and 1 to give finite likelihood ratios.")
    lr_pos, lr_neg = sens / (1 - spec), (1 - sens) / spec
    pre = _num_opt(opts, "fagan_pretest", None)
    pre = pre / 100 if pre is not None and pre > 1 else pre
    if pre is None or not 0 < pre < 1:
        pre = (tp + fn) / (tp + fn + fp + tn)

    def post(lr):
        odds = pre / (1 - pre) * lr
        return odds / (1 + odds)

    probs = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8,
             0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999]
    lrs = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200,
           500, 1000]
    muted = _muted(ctx)
    fig = go.Figure()
    # Left axis: -logit(pre-test); middle: log(LR)/2; right: logit(post-test).
    # A straight line through the left and middle values meets the right axis
    # at logit(pre) + log(LR), which is the post-test log-odds.
    for xpos, vals, f in ((0, probs, lambda q: -_logit(q)), (1, lrs, lambda r: math.log(r) / 2),
                          (2, probs, _logit)):
        ys = [f(v) for v in vals]
        fig.add_trace(go.Scatter(x=[xpos] * len(ys), y=ys, mode="markers+text", showlegend=False,
                                 marker=dict(symbol="line-ew-open", size=10, color=muted),
                                 text=[(f"{v:g}" if xpos == 1 else f"{v * 100:g}") for v in vals],
                                 textposition="middle left" if xpos < 2 else "middle right",
                                 textfont=dict(size=10), hoverinfo="skip"))
        fig.add_shape(type="line", x0=xpos, x1=xpos, y0=min(ys), y1=max(ys),
                      line=dict(color=muted, width=1.5))
    for i, (name, lr) in enumerate(((f"Positive test: LR+ = {lr_pos:.3g}", lr_pos),
                                    (f"Negative test: LR− = {lr_neg:.3g}", lr_neg))):
        q = post(lr)
        fig.add_trace(go.Scatter(x=[0, 2], y=[-_logit(pre), _logit(q)], mode="lines+markers",
                                 name=f"{name} → post-test {q:.1%}",
                                 line=dict(color=_col(ctx, i), width=2.5), marker=dict(size=8)))
    for xpos, text in ((0, "Pre-test probability (%)"), (1, "Likelihood ratio"),
                       (2, "Post-test probability (%)")):
        fig.add_annotation(x=xpos, y=1.04, yref="paper", text=text, showarrow=False,
                           font=dict(size=12))
    fig.update_xaxes(visible=False, range=[-0.5, 2.5])
    fig.update_yaxes(visible=False)
    fig.update_layout(legend=dict(orientation="h", y=-0.05))
    ctx["height"] = 620
    title = (f"Fagan Nomogram: pre-test {pre:.1%}; positive {test} = {pos_label} → {post(lr_pos):.1%}, "
             f"negative → {post(lr_neg):.1%} (disease = {dis_label})")
    return fig, "", "", title


def _nelson_aalen(t, e):
    times = np.unique(t[e == 1])
    h, var = 0.0, 0.0
    xs, hs, lo, hi = [0.0], [0.0], [0.0], [0.0]
    for ti in times:
        n = int((t >= ti).sum())
        d = int(((t == ti) & (e == 1)).sum())
        h += d / n
        var += d / n ** 2
        se = math.sqrt(var)
        xs.append(float(ti))
        hs.append(h)
        # Log-transformed CI, as R survival::survfit(ctype = 1) on the cumulative hazard.
        lo.append(h * math.exp(-1.96 * se / h))
        hi.append(h * math.exp(1.96 * se / h))
    return np.array(xs), np.array(hs), np.array(lo), np.array(hi)


def nelson_aalen(df, m, opts, ctx):
    time, event, color = m["x"], m["y"], m.get("color")
    frame = _event_frame(df, time, event, "Nelson-Aalen Plot")
    show_ci = opts.get("km_ci", True)
    fig = go.Figure()
    for i, (name, g) in enumerate(_groups(frame, color, 12, "Nelson-Aalen Plot")):
        t, e = g[time].to_numpy(dtype=float), g[event].to_numpy(dtype=int)
        xs, hs, lo, hi = _nelson_aalen(t, e)
        c = _col(ctx, i)
        label = f"{name or 'All'} (n={len(t)}, events={int(e.sum())})"
        if show_ci and len(xs) > 1:
            sx = np.repeat(xs, 2)[1:]
            s_hi, s_lo = np.repeat(hi, 2)[:-1], np.repeat(lo, 2)[:-1]
            fig.add_trace(go.Scatter(x=np.concatenate([sx, sx[::-1]]), y=np.concatenate([s_hi, s_lo[::-1]]),
                                     fill="toself", mode="none", fillcolor=c, opacity=0.18,
                                     showlegend=False, legendgroup=label, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=xs, y=hs, mode="lines", line_shape="hv", name=label, legendgroup=label,
                                 line=dict(color=c, width=2.5),
                                 hovertemplate=f"{time}=%{{x:.4g}}<br>H(t)=%{{y:.4f}}<extra>{name or ''}</extra>"))
    fig.update_xaxes(rangemode="tozero")
    fig.update_yaxes(rangemode="tozero")
    return fig, time, "Cumulative hazard H(t)", "Nelson-Aalen cumulative hazard"


def _rmst(xs, ys, tau):
    """Area under the KM step function from 0 to tau."""
    edges = np.append(xs[xs < tau], tau)
    return float(np.sum(ys[:len(edges) - 1] * np.diff(edges)))


def rmst_plot(df, m, opts, ctx):
    time, event, color = m["x"], m["y"], m.get("color")
    frame = _event_frame(df, time, event, "RMST Plot")
    groups = _groups(frame, color, 8, "RMST Plot")
    tau = _num_opt(opts, "rmst_tau", None)
    max_common = min(float(g[time].max()) for _, g in groups)
    if tau is None or tau <= 0:
        tau = max_common
    if tau > max_common:
        raise ChartError(f"RMST Plot: τ = {tau:g} is beyond the last follow-up time of a group "
                         f"({max_common:g}); choose τ ≤ {max_common:g}.")
    fig = go.Figure()
    parts = []
    for i, (name, g) in enumerate(groups):
        t, e = g[time].to_numpy(dtype=float), g[event].to_numpy(dtype=int)
        xs, ys, _, _ = _km_table(t, e)
        val = _rmst(xs, ys, tau)
        c = _col(ctx, i)
        inside = xs < tau
        ax = np.append(xs[inside], tau)
        ay = np.append(ys[inside], ys[inside][-1])
        fig.add_trace(go.Scatter(x=ax, y=ay, mode="lines", line_shape="hv", fill="tozeroy",
                                 fillcolor=c, opacity=0.25 if len(groups) > 1 else 0.35,
                                 line=dict(width=0), showlegend=False, hoverinfo="skip"))
        label = f"{name or 'All'}: RMST = {val:.4g}"
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line_shape="hv", name=label,
                                 line=dict(color=c, width=2.5),
                                 hovertemplate=f"{time}=%{{x:.4g}}<br>S(t)=%{{y:.3f}}<extra>{name or ''}</extra>"))
        parts.append((name, val))
    fig.add_vline(x=tau, line_dash="dash", line_color="#E45756", line_width=1.5,
                  annotation_text=f"τ = {tau:g}", annotation_position="top")
    fig.update_yaxes(range=[0, 1.02], tickformat=".0%")
    fig.update_xaxes(rangemode="tozero")
    title = f"Restricted mean survival time to τ = {tau:g}: " + ", ".join(
        f"{n or 'all'} {v:.4g}" for n, v in parts)
    if len(parts) == 2:
        title += f" (difference {parts[1][1] - parts[0][1]:+.4g})"
    return fig, time, "Survival probability", title


def volcano_plot(df, m, opts, ctx):
    eff, pcol, label = m["x"], m["y"], m.get("z")
    _need_num(df, eff, "effect (X variable)", "Volcano Plot")
    _need_num(df, pcol, "p-value (Y variable)", "Volcano Plot")
    clean = df.dropna(subset=[eff, pcol])
    pv = clean[pcol].to_numpy(dtype=float)
    if ((pv <= 0) | (pv > 1)).any():
        raise ChartError(f"Volcano Plot: '{pcol}' must hold p-values in (0, 1].")
    x = clean[eff].to_numpy(dtype=float)
    y = -np.log10(pv)
    alpha = _num_opt(opts, "volcano_p", 0.05)
    cut = _num_opt(opts, "volcano_effect", 1.0)
    sig = pv < alpha
    up, down = sig & (x >= cut), sig & (x <= -cut)
    other = ~(up | down)
    names = clean[label].astype(str).to_numpy() if label and label in clean else np.arange(1, len(x) + 1).astype(str)
    fig = go.Figure()
    for mask, name, colr in ((other, "Not significant", _muted(ctx)),
                             (down, f"Down (effect ≤ −{cut:g}, p < {alpha:g})", _col(ctx, 0)),
                             (up, f"Up (effect ≥ {cut:g}, p < {alpha:g})", "#E45756")):
        fig.add_trace(go.Scatter(x=x[mask], y=y[mask], mode="markers", name=f"{name} ({int(mask.sum())})",
                                 marker=dict(color=colr, size=7, opacity=0.8), text=names[mask],
                                 hovertemplate="%{text}<br>effect=%{x:.4g}<br>−log10 p=%{y:.3g}<extra></extra>"))
    fig.add_hline(y=-math.log10(alpha), line_dash="dash", line_color=_muted(ctx), line_width=1)
    for v in (-cut, cut):
        fig.add_vline(x=v, line_dash="dash", line_color=_muted(ctx), line_width=1)
    title = f"Volcano Plot: {int(up.sum())} up, {int(down.sum())} down of {len(x)}"
    return fig, eff, f"−log10({pcol})", title


def _dl_pool(y, v):
    """DerSimonian-Laird random-effects pooled estimate, SE and tau²."""
    w = 1 / v
    fixed = np.sum(w * y) / np.sum(w)
    q = float(np.sum(w * (y - fixed) ** 2))
    c = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
    tau2 = max(0.0, (q - (len(y) - 1)) / c) if c > 0 else 0.0
    ws = 1 / (v + tau2)
    est = float(np.sum(ws * y) / np.sum(ws))
    return est, float(math.sqrt(1 / np.sum(ws))), tau2


def loo_forest(df, m, opts, ctx):
    label, est, lo, hi = m["y"], m["x"], m["y2"], m["z"]
    for col, role in ((est, "estimate"), (lo, "lower limit"), (hi, "upper limit")):
        _need_num(df, col, role, "Leave-One-Out Forest Plot")
    frame = df.dropna(subset=[est, lo, hi])
    if len(frame) < 3:
        raise ChartError("Leave-One-Out Forest Plot needs at least 3 studies.")
    if len(frame) > 100:
        raise ChartError(f"Leave-One-Out Forest Plot: {len(frame)} rows (limit 100).")
    ratio = opts.get("loo_scale", "Difference") == "Ratio (log scale)"
    e, l, h = (frame[c].to_numpy(dtype=float) for c in (est, lo, hi))
    if ratio:
        if (np.concatenate([e, l, h]) <= 0).any():
            raise ChartError("Leave-One-Out Forest Plot: ratios must be positive for the log scale.")
        e, l, h = np.log(e), np.log(l), np.log(h)
    se = (h - l) / (2 * 1.959963984540054)
    if (se <= 0).any():
        raise ChartError("Leave-One-Out Forest Plot: every study needs an interval of positive width.")
    v = se ** 2
    names = [str(s) for s in frame[label]]
    rows, ests, los, his = [], [], [], []
    for i in range(len(e)):
        keep = np.arange(len(e)) != i
        p, s, _ = _dl_pool(e[keep], v[keep])
        rows.append(f"Omitting {names[i]}")
        ests.append(p)
        los.append(p - 1.959963984540054 * s)
        his.append(p + 1.959963984540054 * s)
    p, s, tau2 = _dl_pool(e, v)
    rows.append("All studies")
    ests.append(p)
    los.append(p - 1.959963984540054 * s)
    his.append(p + 1.959963984540054 * s)
    ests, los, his = np.array(ests), np.array(los), np.array(his)
    if ratio:
        ests, los, his = np.exp(ests), np.exp(los), np.exp(his)
    fig = go.Figure()
    colors = [_col(ctx, 0)] * (len(rows) - 1) + ["#E45756"]
    fig.add_trace(go.Scatter(
        x=ests, y=rows, mode="markers", marker=dict(symbol=["square"] * (len(rows) - 1) + ["diamond"],
                                                     size=[9] * (len(rows) - 1) + [14], color=colors),
        error_x=dict(type="data", symmetric=False, array=his - ests, arrayminus=ests - los, width=4,
                     color=_muted(ctx)),
        customdata=np.column_stack([los, his]), showlegend=False,
        hovertemplate="%{y}<br>%{x:.4g} [%{customdata[0]:.4g}, %{customdata[1]:.4g}]<extra></extra>"))
    fig.add_vline(x=1.0 if ratio else 0.0, line_dash="dash", line_color=_muted(ctx), line_width=1.5)
    fig.add_vline(x=float(ests[-1]), line_dash="dot", line_color="#E45756", line_width=1)
    if ratio:
        fig.update_xaxes(type="log")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=rows[::-1])
    ctx["height"] = max(420, 26 * len(rows) + 170)
    title = (f"Leave-one-out sensitivity (random effects, DerSimonian-Laird): pooled {ests[-1]:.4g} "
             f"[{los[-1]:.4g}, {his[-1]:.4g}], τ² = {tau2:.4g}")
    return fig, f"Pooled {est} with one study left out", "", title


# ── Quality / SPC ───────────────────────────────────────────────────────────

def _c4(n):
    return math.sqrt(2 / (n - 1)) * math.exp(math.lgamma(n / 2) - math.lgamma((n - 1) / 2))


def xbar_s_chart(df, m, opts, ctx):
    y, sub = m["y"], m["x"]
    _need_num(df, y, "measurement (Y variable)", "Xbar-S Chart")
    frame = df.dropna(subset=[y, sub])
    grouped = frame.groupby(sub, sort=_is_num(frame, sub))[y]
    sizes = grouped.size()
    if sizes.empty:
        raise ChartError("Xbar-S Chart: no subgroups found.")
    n = int(sizes.mode().iloc[0])
    if n < 2:
        raise ChartError(f"Xbar-S Chart needs subgroups of at least 2; '{sub}' gives subgroups of {n}. "
                         "Use an I-MR Chart for individual values.")
    keep = sizes[sizes == n].index
    dropped = len(sizes) - len(keep)
    means = grouped.mean().loc[keep]
    sds = grouped.std(ddof=1).loc[keep]
    if len(means) < 2:
        raise ChartError("Xbar-S Chart needs at least 2 complete subgroups.")
    c4 = _c4(n)
    a3 = 3 / (c4 * math.sqrt(n))
    b3 = max(0.0, 1 - 3 * math.sqrt(1 - c4 ** 2) / c4)
    b4 = 1 + 3 * math.sqrt(1 - c4 ** 2) / c4
    xbarbar, sbar = float(means.mean()), float(sds.mean())
    ucl, lcl = xbarbar + a3 * sbar, xbarbar - a3 * sbar
    s_ucl, s_lcl = b4 * sbar, b3 * sbar
    labels = np.array([str(k) for k in means.index])
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=("Subgroup means (X̄)", "Subgroup standard deviations (S)"))
    mv, sv = means.to_numpy(dtype=float), sds.to_numpy(dtype=float)
    fig.add_trace(go.Scatter(x=labels, y=mv, mode="lines+markers", name="Mean",
                             line=dict(color=_col(ctx, 0)), marker=dict(size=6)), row=1, col=1)
    out = (mv > ucl) | (mv < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, mv, out), row=1, col=1)
    _limit_lines(fig, 1, xbarbar, ucl, lcl, ctx)
    fig.add_trace(go.Scatter(x=labels, y=sv, mode="lines+markers", name="SD",
                             line=dict(color=_col(ctx, 1)), marker=dict(size=6)), row=2, col=1)
    s_out = (sv > s_ucl) | (sv < s_lcl)
    if s_out.any():
        alarm = _alarm_trace(labels, sv, s_out)
        alarm.showlegend = False
        fig.add_trace(alarm, row=2, col=1)
    _limit_lines(fig, 2, sbar, s_ucl, s_lcl if b3 > 0 else None, ctx)
    fig.update_xaxes(type="category")
    fig.update_xaxes(title_text=sub, row=2, col=1)
    fig.update_yaxes(title_text="SD", row=2, col=1)
    fig.update_layout(margin=dict(r=90))
    ctx["height"] = 640
    title = f"Xbar-S Chart of {y} (subgroup size {n}, {len(means)} subgroups, A3 = {a3:.3f})"
    if dropped:
        title += f"; {dropped} subgroup{'s' if dropped != 1 else ''} of another size left out"
    return fig, "", f"Mean of {y}", title


def tolerance_plot(df, m, opts, ctx):
    from tests.spc_ts_extra import k_one_sided, k_two_sided_exact

    x = m["x"]
    _need_num(df, x, "measurement (X variable)", "Tolerance Interval Plot")
    v = df[x].dropna().to_numpy(dtype=float)
    n = len(v)
    if n < 3:
        raise ChartError("Tolerance Interval Plot needs at least 3 values.")
    coverage = _num_opt(opts, "tol_coverage", 0.95)
    conf = _num_opt(opts, "tol_confidence", 0.95)
    coverage = coverage / 100 if coverage > 1 else coverage
    conf = conf / 100 if conf > 1 else conf
    if not (0 < coverage < 1 and 0 < conf < 1):
        raise ChartError("Tolerance Interval Plot: coverage and confidence must lie between 0 and 1.")
    sides = opts.get("tol_sides", "Two-sided")
    mean, sd = float(v.mean()), float(v.std(ddof=1))
    if sides == "Two-sided":
        k = k_two_sided_exact(n, coverage, conf)
        lo, hi = mean - k * sd, mean + k * sd
    else:
        k = k_one_sided(n, coverage, conf)
        lo, hi = (mean - k * sd, None) if sides == "Lower bound" else (None, mean + k * sd)
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=v, nbinsx=int(_num_opt(opts, "cap_bins", 30)), name=x,
                               marker_color=_col(ctx, 0), opacity=0.7, histnorm="probability density"))
    grid = np.linspace(min(v.min(), lo if lo is not None else v.min()),
                       max(v.max(), hi if hi is not None else v.max()), 300)
    fig.add_trace(go.Scatter(x=grid, y=stats.norm.pdf(grid, mean, sd), mode="lines", name="Normal fit",
                             line=dict(color=_col(ctx, 1), width=2)))
    for val, name in ((lo, "Lower tolerance limit"), (hi, "Upper tolerance limit")):
        if val is not None:
            fig.add_vline(x=val, line_dash="dash", line_color="#E45756", line_width=2,
                          annotation_text=f"{name.split()[0]} {val:.4g}", annotation_position="top")
    fig.add_vline(x=mean, line_color="#2a9d8f", line_width=1.5)
    span = (f"[{lo:.4g}, {hi:.4g}]" if lo is not None and hi is not None
            else f"≥ {lo:.4g}" if lo is not None else f"≤ {hi:.4g}")
    title = (f"Normal tolerance interval: {coverage:.0%} of the population with {conf:.0%} "
             f"confidence {span} (k = {k:.4f}, n = {n})")
    return fig, x, "Density", title


# ── Agreement ───────────────────────────────────────────────────────────────

def mountain_plot(df, m, opts, ctx):
    a, b = m["x"], m["y"]
    _need_num(df, a, "first method", "Mountain Plot")
    _need_num(df, b, "second method", "Mountain Plot")
    clean = df.dropna(subset=[a, b])
    if len(clean) < 3:
        raise ChartError("Mountain Plot needs at least 3 paired measurements.")
    d = np.sort((clean[a] - clean[b]).to_numpy(dtype=float))
    n = len(d)
    pct = np.arange(1, n + 1) / n * 100
    folded = np.where(pct > 50, 100 - pct + 100 / n, pct)
    med = float(np.median(d))
    q_lo, q_hi = (float(np.percentile(d, q)) for q in (2.5, 97.5))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d, y=folded, mode="lines+markers", name=f"{a} − {b}",
                             line=dict(color=_col(ctx, 0), width=2.5), marker=dict(size=4),
                             hovertemplate="difference=%{x:.4g}<br>folded percentile=%{y:.1f}<extra></extra>"))
    fig.add_vline(x=0, line_dash="dash", line_color=_muted(ctx), line_width=1.5)
    fig.add_vline(x=med, line_color="#2a9d8f", line_width=1.5,
                  annotation_text=f"median {med:.3g}", annotation_position="top")
    fig.update_yaxes(range=[0, 52])
    title = (f"Mountain Plot: median difference {med:.4g}; 95% of differences between "
             f"{q_lo:.4g} and {q_hi:.4g} (n = {n})")
    return fig, f"Difference ({a} − {b})", "Folded percentile", title


# ── General ─────────────────────────────────────────────────────────────────

def waffle_chart(df, m, opts, ctx):
    cat, weight = m["x"], m.get("y")
    clean = df.dropna(subset=[cat] + ([weight] if weight else []))
    if weight:
        _need_num(df, weight, "count / weight", "Waffle Chart")
        tot = clean.groupby(cat)[weight].sum()
    else:
        tot = clean[cat].value_counts()
    tot = tot[tot > 0].sort_values(ascending=False)
    if tot.empty:
        raise ChartError("Waffle Chart: nothing to count.")
    if len(tot) > 10:
        raise ChartError(f"Waffle Chart: '{cat}' has {len(tot)} categories (limit 10).")
    share = tot / tot.sum() * 100
    # Largest-remainder rounding so the squares add up to exactly 100.
    floor = np.floor(share).astype(int)
    rest = int(100 - floor.sum())
    order = np.argsort(-(share - floor).to_numpy())
    cells = floor.to_numpy().copy()
    cells[order[:rest]] += 1
    fig = go.Figure()
    k = 0
    for i, (name, c) in enumerate(zip(tot.index, cells)):
        idx = np.arange(k, k + c)
        k += c
        fig.add_trace(go.Scatter(x=idx % 10, y=idx // 10, mode="markers",
                                 name=f"{name}: {share.iloc[i]:.1f}% ({tot.iloc[i]:g})",
                                 marker=dict(symbol="square", size=26, color=_col(ctx, i)),
                                 hovertemplate=f"{name}<br>{share.iloc[i]:.1f}%<extra></extra>"))
    fig.update_xaxes(visible=False, range=[-0.7, 9.7])
    fig.update_yaxes(visible=False, range=[9.7, -0.7], scaleanchor="x")
    ctx["height"] = 520
    return fig, "", "", f"Waffle Chart of {cat}: each square is 1% of {tot.sum():g}"


def bullet_chart(df, m, opts, ctx):
    cat, actual, target = m["x"], m["y"], m["y2"]
    _need_num(df, actual, "actual value", "Bullet Chart")
    _need_num(df, target, "target", "Bullet Chart")
    clean = df.dropna(subset=[cat, actual, target])
    summary = clean.groupby(cat, sort=False).agg(actual=(actual, "mean"), target=(target, "mean"))
    if summary.empty:
        raise ChartError("Bullet Chart: no category has both an actual value and a target.")
    if len(summary) > 30:
        raise ChartError(f"Bullet Chart: '{cat}' has {len(summary)} categories (limit 30).")
    labels = [str(i) for i in summary.index]
    ratio = summary.actual / summary.target.replace(0, np.nan)
    fig = go.Figure()
    top = float(max(summary.actual.max(), summary.target.max()) * 1.15)
    for frac, shade in ((1.0, 0.10), (0.75, 0.16), (0.5, 0.24)):
        fig.add_trace(go.Bar(x=[top * frac] * len(labels), y=labels, orientation="h", width=0.8,
                             marker_color=_muted(ctx), opacity=shade, showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Bar(x=summary.actual, y=labels, orientation="h", width=0.35, name=f"Actual ({actual})",
                         marker_color=_col(ctx, 0), customdata=ratio,
                         hovertemplate="%{y}<br>actual=%{x:.4g} (%{customdata:.0%} of target)<extra></extra>"))
    fig.add_trace(go.Scatter(x=summary.target, y=labels, mode="markers", name=f"Target ({target})",
                             marker=dict(symbol="line-ns", size=26, line=dict(width=3, color="#E45756")),
                             hovertemplate="%{y}<br>target=%{x:.4g}<extra></extra>"))
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=labels[::-1])
    ctx["height"] = max(360, 46 * len(labels) + 160)
    met = int((summary.actual >= summary.target).sum())
    return fig, actual, "", f"Bullet Chart: {met} of {len(labels)} meet the target"


def slope_chart(df, m, opts, ctx):
    stage, value, entity = m["x"], m["y"], m["color"]
    _need_num(df, value, "value (Y variable)", "Slope Chart")
    clean = df.dropna(subset=[stage, value, entity])
    stages = (sorted(clean[stage].unique()) if _is_num(clean, stage)
              else list(dict.fromkeys(clean[stage])))
    if not 2 <= len(stages) <= 5:
        raise ChartError(f"Slope Chart needs 2–5 time points or stages in '{stage}'; it has {len(stages)}.")
    wide = clean.groupby([entity, stage])[value].mean().unstack(stage).reindex(columns=stages)
    if len(wide) > 40:
        raise ChartError(f"Slope Chart: '{entity}' has {len(wide)} lines (limit 40).")
    names = [str(s) for s in stages]
    fig = go.Figure()
    first, last = wide[stages[0]], wide[stages[-1]]
    for i, (ent, row) in enumerate(wide.iterrows()):
        up = row[stages[-1]] >= row[stages[0]]
        fig.add_trace(go.Scatter(x=names, y=row.to_numpy(dtype=float), mode="lines+markers+text",
                                 name=str(ent), line=dict(color=_col(ctx, i), width=2),
                                 text=[f"{ent}" if j in (0, len(names) - 1) else "" for j in range(len(names))],
                                 textposition=["middle left"] + ["top center"] * (len(names) - 2) + ["middle right"],
                                 hovertemplate=f"{ent}<br>%{{x}}: %{{y:.4g}}<extra>{'up' if up else 'down'}</extra>"))
    fig.update_xaxes(type="category")
    fig.update_layout(showlegend=False, margin=dict(l=110, r=110))
    n_up = int((last >= first).sum())
    return fig, stage, value, (f"Slope Chart: {n_up} of {len(wide)} rise from {names[0]} to {names[-1]}")


def sparklines(df, m, opts, ctx):
    value, order, series = m["y"], m.get("x"), m.get("color")
    _need_num(df, value, "value (Y variable)", "Sparklines")
    groups = _groups(df.dropna(subset=[value]), series, 30, "Sparklines")
    fig = make_subplots(rows=len(groups), cols=1, shared_xaxes=False, vertical_spacing=0.02)
    for i, (name, g) in enumerate(groups):
        frame, labels = _ordered(g, value, order)
        y = frame[value].to_numpy(dtype=float)
        c = _col(ctx, 0)
        fig.add_trace(go.Scatter(x=labels, y=y, mode="lines", line=dict(color=c, width=1.5), showlegend=False,
                                 hovertemplate=f"{name or value}<br>%{{x}}: %{{y:.4g}}<extra></extra>"),
                      row=i + 1, col=1)
        lo_i, hi_i = int(np.argmin(y)), int(np.argmax(y))
        fig.add_trace(go.Scatter(x=[labels[lo_i], labels[hi_i], labels[-1]], y=[y[lo_i], y[hi_i], y[-1]],
                                 mode="markers", showlegend=False, hoverinfo="skip",
                                 marker=dict(size=6, color=["#4C78A8", "#E45756", c])), row=i + 1, col=1)
        fig.add_annotation(xref="paper", yref=f"y{i + 1 if i else ''} domain", x=1.01, y=0.5,
                           xanchor="left", showarrow=False, font=dict(size=11),
                           text=f"{name or value}: {y[-1]:.4g}")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.update_layout(margin=dict(r=170))
    ctx["height"] = max(240, 48 * len(groups) + 120)
    return fig, "", "", f"Sparklines of {value}" + (f" by {series}" if series else "")


# ── registry ────────────────────────────────────────────────────────────────

MORE_CHARTS = {
    "Confusion Matrix": _chart(
        "Clinical / Diagnostic", confusion_matrix, ["x", "y"], [],
        {"x": "Actual class", "y": "Predicted class"}, [],
        "Counts of actual against predicted classes, coloured by the row percentage."),
    "Precision-Recall Curve": _chart(
        "Clinical / Diagnostic", precision_recall, ["x", "y"], [],
        {"x": "Test score", "y": "Outcome (2 values)"}, ["x"],
        "Precision against recall with average precision; useful when positives are rare."),
    "Sensitivity-Specificity Plot": _chart(
        "Clinical / Diagnostic", threshold_plot, ["x", "y"], [],
        {"x": "Test score", "y": "Outcome (2 values)"}, ["x"],
        "Sensitivity and specificity at every threshold, with the Youden cut-off."),
    "Calibration Plot": _chart(
        "Clinical / Diagnostic", calibration_plot, ["x", "y"], [],
        {"x": "Predicted probability", "y": "Outcome (2 values)"}, ["x"],
        "Observed against predicted risk by risk group, with Brier score and calibration slope.",
        [_opt("cal_bins", "Risk groups", "number", 10, min=2, max=50, step=1)]),
    "Fagan Nomogram": _chart(
        "Clinical / Diagnostic", fagan_nomogram, ["x", "y"], [],
        {"x": "Test result (2 values)", "y": "Disease status (2 values)"}, [],
        "Pre-test to post-test probability through the likelihood ratios of the test.",
        [_opt("fagan_pretest", "Pre-test probability (blank = prevalence)", "number", None,
              min=0, max=1, step="any")]),
    "Nelson-Aalen Plot": _chart(
        "Clinical / Diagnostic", nelson_aalen, ["x", "y"], ["color"],
        {"x": "Time", "y": "Event (1 = event, 0 = censored)", "color": "Group by"}, ["x", "y"],
        "Cumulative hazard over time with a 95% CI band.",
        [_opt("km_ci", "95% CI band", "boolean", True)]),
    "RMST Plot": _chart(
        "Clinical / Diagnostic", rmst_plot, ["x", "y"], ["color"],
        {"x": "Time", "y": "Event (1 = event, 0 = censored)", "color": "Group by"}, ["x", "y"],
        "Kaplan-Meier curves with the restricted mean survival time shaded up to τ.",
        [_opt("rmst_tau", "τ (blank = last common time)", "number", None, min=0, step="any")]),
    "Volcano Plot": _chart(
        "Clinical / Diagnostic", volcano_plot, ["x", "y"], ["z"],
        {"x": "Effect (e.g. log fold change)", "y": "p-value", "z": "Label"}, ["x", "y"],
        "Effect size against −log10 p, highlighting large significant effects.",
        [_opt("volcano_p", "p threshold", "number", 0.05, min=0, max=1, step="any"),
         _opt("volcano_effect", "Effect threshold (±)", "number", 1.0, min=0, step="any")]),
    "Leave-One-Out Forest Plot": _chart(
        "Clinical / Diagnostic", loo_forest, ["y", "x", "y2", "z"], [],
        {"y": "Study label", "x": "Estimate", "y2": "Lower 95% limit", "z": "Upper 95% limit"},
        ["x", "y2", "z"],
        "Random-effects pooled estimate recomputed with each study left out.",
        [_opt("loo_scale", "Effect scale", "select", "Difference",
              options=["Difference", "Ratio (log scale)"])]),
    "Xbar-S Chart": _chart(
        "Quality / SPC", xbar_s_chart, ["y", "x"], [], {"y": "Measurement", "x": "Subgroup ID"}, ["y"],
        "Subgroup means and standard deviations; suits subgroups larger than 10."),
    "Tolerance Interval Plot": _chart(
        "Quality / SPC", tolerance_plot, ["x"], [], {"x": "Measurement"}, ["x"],
        "Histogram with the normal tolerance limits that cover a stated share of the population.",
        [_opt("tol_coverage", "Coverage", "number", 0.95, min=0.5, max=0.9999, step="any"),
         _opt("tol_confidence", "Confidence", "number", 0.95, min=0.5, max=0.9999, step="any"),
         _opt("tol_sides", "Interval", "select", "Two-sided",
              options=["Two-sided", "Lower bound", "Upper bound"]),
         _opt("cap_bins", "Bins", "number", 30, min=5, max=200, step=1)]),
    "Mountain Plot": _chart(
        "Clinical / Diagnostic", mountain_plot, ["x", "y"], [], {"x": "Method A", "y": "Method B"}, ["x", "y"],
        "Folded cumulative distribution of the differences between two methods."),
    "Waffle Chart": _chart(
        "Composition", waffle_chart, ["x"], ["y"], {"x": "Category", "y": "Count / weight"}, ["y"],
        "A 10 × 10 grid where each square is one percent of the total."),
    "Bullet Chart": _chart(
        "Comparison", bullet_chart, ["x", "y", "y2"], [],
        {"x": "Category", "y": "Actual value", "y2": "Target"}, ["y", "y2"],
        "Actual value against a target marker for each category."),
    "Slope Chart": _chart(
        "Comparison", slope_chart, ["x", "y", "color"], [],
        {"x": "Time point / stage (2–5)", "y": "Value", "color": "Line for each"}, ["y"],
        "One line per item between two to five time points, to show rises and falls."),
    "Sparklines": _chart(
        "Time Series", sparklines, ["y"], ["x", "color"],
        {"y": "Value", "x": "Order by", "color": "One line per"}, ["y"],
        "Small word-sized trend lines, one per series, marking the low, high and last value."),
}

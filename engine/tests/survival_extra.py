"""Survival extras (P1 quick wins).

Weighted log-rank family (Gehan–Wilcoxon, Tarone–Ware, Peto–Prentice,
Fleming–Harrington), the Nelson–Aalen cumulative hazard estimator, and an
actuarial life table. Implemented without external survival dependencies.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps
import plotly.graph_objects as go

from results import figure, format_p_value, info, result, step, success, table, warning, num


def _survival_data(df, time_col, event_col, group=None):
    cols = [time_col, event_col] + ([group] if group else [])
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[cols].dropna()
    t = pd.to_numeric(sub[time_col], errors="coerce").to_numpy(float)
    e = pd.to_numeric(sub[event_col], errors="coerce").to_numpy(float)
    g = sub[group].to_numpy() if group else None
    return t, e, g


def _two_levels(g, group1=None, group2=None):
    levels = list(dict.fromkeys(g.tolist()))
    if len(levels) < 2:
        raise ValueError("The grouping variable needs at least two levels.")
    g1 = group1 if group1 in levels else levels[0]
    g2 = group2 if (group2 in levels and group2 != g1) else next(l for l in levels if l != g1)
    return g1, g2


def _km_overall(t, e):
    """Return {event_time: S(t-)} and {event_time: modified-KM S̃(t-)}."""
    times = np.sort(np.unique(t[e == 1]))
    surv_before: dict[float, float] = {}
    mod_before: dict[float, float] = {}
    s = 1.0
    ms = 1.0
    for tj in times:
        surv_before[float(tj)] = s
        mod_before[float(tj)] = ms
        n = int((t >= tj).sum())
        d = int(((t == tj) & (e == 1)).sum())
        if n > 0:
            s *= 1 - d / n
            ms *= 1 - d / (n + 1)
    return surv_before, mod_before


def _weight_fn(method, rho, gamma, surv_before, mod_before):
    if method == "gehan":
        return lambda tj, n: n
    if method == "tarone":
        return lambda tj, n: math.sqrt(n)
    if method == "peto":
        return lambda tj, n: mod_before.get(tj, 1.0)
    if method == "fleming":
        return lambda tj, n: (surv_before.get(tj, 1.0) ** rho) * ((1 - surv_before.get(tj, 1.0)) ** gamma)
    return lambda tj, n: 1.0  # standard log-rank


_WEIGHT_LABELS = {
    "logrank": "Standard log-rank (w = 1)",
    "gehan": "Gehan–Wilcoxon (w = n at risk)",
    "tarone": "Tarone–Ware (w = √n)",
    "peto": "Peto–Prentice (w = modified KM)",
    "fleming": "Fleming–Harrington (w = S(t−)^ρ (1−S(t−))^γ)",
}


def weighted_logrank(df, dataset_id, time_col, event_col, group,
                     weights: str = "logrank", rho: float = 1.0, gamma: float = 0.0,
                     group1=None, group2=None, alpha: float = 0.05, **_):
    t, e, g = _survival_data(df, time_col, event_col, group)
    g1, g2 = _two_levels(g, group1, group2)
    keep = (g == g1) | (g == g2)
    t, e, g = t[keep], e[keep], g[keep]
    lvl0 = g == g1
    surv_before, mod_before = _km_overall(t, e)
    wfn = _weight_fn(weights, rho, gamma, surv_before, mod_before)

    times = np.sort(np.unique(t[e == 1]))
    Z = 0.0
    V = 0.0
    for tj in times:
        at_risk = t >= tj
        n = int(at_risk.sum())
        n1 = int((at_risk & lvl0).sum())
        d = int(((t == tj) & (e == 1)).sum())
        d1 = int(((t == tj) & (e == 1) & lvl0).sum())
        if n < 2 or n1 == 0 or n1 == n:
            continue
        w = wfn(float(tj), n)
        Z += w * (d1 - n1 * d / n)
        V += w * w * n1 * (n - n1) * d * (n - d) / (n * n * (n - 1))
    chi2 = (Z * Z) / V if V > 0 else np.nan
    pval = sps.chi2.sf(chi2, 1) if np.isfinite(chi2) else np.nan

    # KM curves for display
    fig = go.Figure()
    for lbl, sel in ((str(g1), lvl0), (str(g2), ~lvl0)):
        tt, ee = t[sel], e[sel]
        xs, ys = _km_curve(tt, ee)
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line_shape="hv", name=lbl))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title=time_col,
                      yaxis_title="Survival", title=f"Kaplan–Meier ({_WEIGHT_LABELS.get(weights, weights)})")

    blocks = [
        table(
            "Group summary",
            [{"name": "Group", "type": "str"}, {"name": "n", "type": "int"},
             {"name": "Events", "type": "int"}],
            [[str(g1), int(lvl0.sum()), int(e[lvl0].sum())],
             [str(g2), int((~lvl0).sum()), int(e[~lvl0].sum())]],
        ),
        table(
            "Weighted log-rank test",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Weight", _WEIGHT_LABELS.get(weights, weights)],
                [f"Weighted O − E for {g1} (U)", num(Z, ".4f")],
                ["Variance of U (V)", num(V, ".4f")],
                ["Z = U / √V", num(Z / np.sqrt(V), ".4f") if V > 0 else "—"],
                ["χ² = Z²", f"{chi2:.4f}" if np.isfinite(chi2) else "—"],
                ["p-value", format_p_value(pval) if np.isfinite(pval) else "—"],
            ],
            footnote="Different weights emphasise early (Gehan/FH ρ>0) or late (FH γ>0) differences.",
        ),
        figure("Kaplan–Meier curves", fig),
    ]
    if np.isfinite(pval) and pval < alpha:
        blocks.append(success(f"Survival differs between groups (p = {pval:.4f})."))
    else:
        blocks.append(info(f"No significant survival difference (p = {pval:.4f})."))
    if weights == "fleming" and gamma > 0:
        blocks.append(info("Fleming–Harrington with γ > 0 emphasises **late** differences."))

    steps = [
        step(1, "At each event time, compare observed and expected events",
             r"Z = \sum_j w_j \left(d_{1j} - n_{1j}\frac{d_j}{n_j}\right)"),
        step(2, "Variance of the weighted statistic",
             r"V = \sum_j w_j^2 \frac{n_{1j}(n_j-n_{1j})}{n_j^2}\cdot"
             r"\frac{d_j(n_j-d_j)}{n_j-1} = " + f"{V:.4f}"),
        step(3, "Test statistic", r"\chi^2 = U^2/V = " + (f"{chi2:.4f}" if np.isfinite(chi2) else "—")),
    ]
    return result("weighted_logrank", f"Weighted Log-Rank — {time_col} by {group}",
                  blocks, dataset_id, steps=steps)


def _km_curve(t, e):
    times = np.sort(np.unique(t))
    xs = [0.0]
    ys = [1.0]
    s = 1.0
    for tj in times:
        n = int((t >= tj).sum())
        d = int(((t == tj) & (e == 1)).sum())
        if n > 0 and d > 0:
            s *= 1 - d / n
            xs.append(float(tj))
            ys.append(s)
    return xs, ys


def nelson_aalen(df, dataset_id, time_col, event_col, group=None,
                 group1=None, group2=None, **_):
    t, e, g = _survival_data(df, time_col, event_col, group)
    fig = go.Figure()
    tables = []
    groups = [None]
    if g is not None:
        g1, g2 = _two_levels(g, group1, group2)
        groups = [(str(g1), g == g1), (str(g2), g == g2)]
    for item in groups:
        if item is None:
            tt, ee, lbl = t, e, "Overall"
        else:
            lbl, sel = item
            tt, ee = t[sel], e[sel]
        times = np.sort(np.unique(tt[ee == 1]))
        xs, ys = [0.0], [0.0]
        cum = 0.0
        rows = []
        for tj in times:
            n = int((tt >= tj).sum())
            d = int(((tt == tj) & (ee == 1)).sum())
            if n > 0:
                inc = d / n
                cum += inc
                xs.append(float(tj))
                ys.append(cum)
                rows.append([lbl, float(tj), n, d, round(inc, 4), round(cum, 4)])
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line_shape="hv", name=lbl))
        tables.extend(rows[:20])

    blocks = [
        table(
            "Nelson–Aalen cumulative hazard (events)",
            [{"name": "Group", "type": "str"}, {"name": "Time", "type": "float", "format": ".2f"},
             {"name": "At risk", "type": "int"}, {"name": "Events", "type": "int"},
             {"name": "d/n", "type": "float", "format": ".4f"},
             {"name": "Cumulative H", "type": "float", "format": ".4f"}],
            tables,
            footnote="Ĥ(t) = Σ d_j / n_j — the non-parametric cumulative hazard (first 20 event times per group).",
        ),
        figure("Cumulative hazard", fig),
    ]
    steps = [
        step(1, "Order the distinct event times", subresult=f"{len(np.unique(t[e == 1]))} event times"),
        step(2, "Accumulate d_j / n_j", r"\hat{H}(t) = \sum_{t_j \le t} \frac{d_j}{n_j}"),
        step(3, "Convert to survival if required", r"\hat{S}(t) = \exp(-\hat{H}(t))"),
    ]
    return result("nelson_aalen", f"Nelson–Aalen Cumulative Hazard — {time_col}",
                  blocks, dataset_id, steps=steps)


def actuarial_life_table(df, dataset_id, time_col, event_col, intervals: int = 10,
                         alpha: float = 0.05, **_):
    t, e, _ = _survival_data(df, time_col, event_col)
    intervals = int(max(2, min(intervals, 30)))
    edges = np.linspace(0, float(t.max()) + 1e-9, intervals + 1)
    rows = []
    surv = 1.0
    se_sum = 0.0
    for k in range(intervals):
        a, b = edges[k], edges[k + 1]
        n = int((t >= a).sum())
        d = int(((t >= a) & (t < b) & (e == 1)).sum())
        w = int(((t >= a) & (t < b) & (e == 0)).sum())
        denom = n - w / 2
        q = d / denom if denom > 0 else 0.0
        p = 1 - q
        surv *= p
        if denom > 0 and p > 0:
            se_sum += q / (denom * p)
        se = surv * math.sqrt(se_sum) if se_sum >= 0 else np.nan
        rows.append([f"[{a:.1f}, {b:.1f})", n, d, w, round(q, 4), round(p, 4),
                     round(surv, 4), round(se, 4)])

    xs = [edges[0]] + [edges[k + 1] for k in range(intervals)]
    ys = [1.0] + [row[6] for row in rows]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines+markers", line_shape="hv",
                               name="Actuarial S(t)"))
    fig.update_layout(template="plotly_dark", height=400, xaxis_title=time_col,
                      yaxis_title="Survival", title="Actuarial survival")

    blocks = [
        table(
            "Actuarial life table",
            [{"name": "Interval", "type": "str"}, {"name": "n at risk", "type": "int"},
             {"name": "Deaths", "type": "int"}, {"name": "Withdrawn", "type": "int"},
             {"name": "q", "type": "float", "format": ".4f"},
             {"name": "p", "type": "float", "format": ".4f"},
             {"name": "Survival", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"}],
            rows,
            footnote="q = d / (n − w/2) is the actuarial estimate of the conditional death probability.",
        ),
        figure("Actuarial survival curve", fig),
    ]
    steps = [
        step(1, "Divide follow-up into intervals", subresult=f"{intervals} intervals"),
        step(2, "Conditional death probability per interval", r"q_k = \frac{d_k}{n_k - w_k/2}"),
        step(3, "Accumulate survival", r"S_k = \prod_{j \le k} (1 - q_j) = " + f"{surv:.4f}"),
        step(4, "Standard error (Greenwood-style)",
             r"SE(S_k) = S_k\sqrt{\sum_{j\le k} \frac{q_j}{(n_j-w_j)p_j}}"),
    ]
    return result("actuarial_life_table", "Actuarial Life Table", blocks, dataset_id, steps=steps)

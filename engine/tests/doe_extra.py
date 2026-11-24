"""Analyses for designed experiments: Taguchi signal-to-noise analysis and
Derringer–Suich desirability optimisation of several responses.

* ``taguchi_analysis``: one S/N ratio per run from its replicate columns (larger-,
  smaller- or nominal-the-best), the mean S/N and mean response at each level of
  each factor, delta (max - min), the rank of each factor and the best level of
  each; the predicted S/N at the best levels is the additive model
  mean + sum(best level - mean) (Phadke 1989, chapter 4).
* ``doe_desirability``: a quadratic response surface (or the model chosen) for
  each response, an individual desirability for each (Derringer & Suich 1980:
  maximise, minimise or hit a target, between the limits given), their weighted
  geometric mean as the overall desirability, and the factor settings in the
  experimental region that maximise it (multistart bounded quasi-Newton).
"""

from __future__ import annotations

import itertools
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import optimize

from calculators.taguchi import sn_ratio
from results import figure, info, num, result, step, success, table, warning


def _cols(v):
    if v is None:
        return []
    return [v] if isinstance(v, str) else [str(c) for c in v]


# ── Taguchi ──────────────────────────────────────────────────────────────────
def taguchi_analysis(df, dataset_id, factors, responses, sn="larger", **_):
    factors, responses = _cols(factors), _cols(responses)
    for c in factors + responses:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    if not factors or not responses:
        raise ValueError("Choose the factor columns and at least one response (replicate) column.")
    if sn == "nominal" and len(responses) < 2:
        raise ValueError("Nominal-the-best needs at least two replicate columns per run.")
    y = df[responses].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    runs = pd.DataFrame({f: df[f].astype(str) for f in factors})
    runs["S/N"] = [sn_ratio(row, sn) for row in y]
    runs["Mean"] = np.nanmean(y, axis=1)
    if not np.isfinite(runs["S/N"]).any():
        raise ValueError("No run has a finite S/N ratio (larger-the-better needs nonzero responses).")
    grand = float(np.nanmean(runs["S/N"].replace([np.inf, -np.inf], np.nan)))
    rows, effects, best = [], {}, {}
    for f in factors:
        g = runs.groupby(f, sort=True)
        sn_m, mean_m = g["S/N"].mean(), g["Mean"].mean()
        effects[f] = sn_m
        best[f] = str(sn_m.idxmax())
        delta = float(sn_m.max() - sn_m.min())
        rows.append([f, *[f"{lv}: {sn_m[lv]:.3f} dB (mean {mean_m[lv]:.4g})" for lv in sn_m.index], delta])
    ranks = {f: r + 1 for r, (f, _) in enumerate(sorted(((f, r[-1]) for f, r in zip(factors, rows)),
                                                       key=lambda t: -t[1]))}
    width = max(len(r) for r in rows)
    table_rows = [[r[0]] + r[1:-1] + [""] * (width - len(r)) + [r[-1], ranks[r[0]], best[r[0]]] for r in rows]
    n_levels = width - 2
    cols = ([{"name": "Factor", "type": "str"}]
            + [{"name": f"Level {i + 1}", "type": "str"} for i in range(n_levels)]
            + [{"name": "Delta (dB)", "type": "float", "format": ".3f"}, {"name": "Rank", "type": "int"},
               {"name": "Best level", "type": "str"}])
    predicted = grand + sum(float(effects[f][best[f]]) - grand for f in factors)
    kind = {"larger": "larger-the-better", "smaller": "smaller-the-better", "nominal": "nominal-the-best"}[sn]
    formula = {"larger": r"S/N = -10\log_{10}\left(\frac{1}{n}\sum 1/y_i^2\right)",
               "smaller": r"S/N = -10\log_{10}\left(\frac{1}{n}\sum y_i^2\right)",
               "nominal": r"S/N = 10\log_{10}\left(\bar y^2 / s^2\right)"}[sn]
    fig = make_subplots(rows=1, cols=len(factors), shared_yaxes=True, subplot_titles=factors)
    for i, f in enumerate(factors, start=1):
        fig.add_trace(go.Scatter(x=list(effects[f].index), y=list(effects[f].values), mode="lines+markers",
                                 showlegend=False, line=dict(color="#4da3ff")), row=1, col=i)
        fig.add_hline(y=grand, line_dash="dot", line_color="#aaa", row=1, col=i)
    fig.update_layout(template="plotly_dark", height=340, title="Main effects on the S/N ratio (dB)")
    run_rows = [[*[runs[f].iloc[i] for f in factors], runs["Mean"].iloc[i], runs["S/N"].iloc[i]]
                for i in range(len(runs))]
    blocks = [
        success(f"Best settings for {kind}: " + ", ".join(f"{f} = {best[f]}" for f in factors)
                + f"; predicted S/N {predicted:.2f} dB (overall mean {grand:.2f} dB)."),
        table("Response Table for S/N Ratios", cols, table_rows,
              footnote=f"{kind.capitalize()} S/N in dB. Rank 1 is the factor with the largest delta."),
        table("Runs", [*[{"name": f, "type": "str"} for f in factors], {"name": "Mean", "type": "float", "format": ".4g"},
                       {"name": "S/N (dB)", "type": "float", "format": ".3f"}], run_rows),
        figure("S/N main effects", fig),
        info("The predicted S/N assumes the factors act additively on the S/N scale; confirm the best settings "
             "with a confirmation run."),
    ]
    steps = [step(1, f"S/N ratio per run ({kind})", formula),
             step(2, "Mean S/N at each level of each factor", subresult=f"overall mean {grand:.3f} dB"),
             step(3, "Predicted S/N at the best levels", r"\hat\eta = \bar\eta + \sum_f (\bar\eta_{f,best} - \bar\eta)",
                  subresult=f"{predicted:.3f} dB")]
    return result("taguchi_analysis", "Taguchi Analysis", blocks, dataset_id, steps=steps)


# ── desirability ─────────────────────────────────────────────────────────────
def parse_goals(text, responses):
    """"y1: max 10 20; y2: target 5 4 6; y3: min 1 3" -> {response: (goal, low, high, target)}.

    max L U: 0 at or below L, 1 at or above U. min L U: 1 at or below L, 0 at or above U.
    target T L U: 1 at T, 0 at L and U. An optional "weight w" sets the importance."""
    goals = {}
    for part in [p.strip() for p in str(text or "").split(";") if p.strip()]:
        if ":" not in part:
            raise ValueError(f"Write each goal as 'response: max low high' (got '{part}').")
        name, spec = [s.strip() for s in part.split(":", 1)]
        if name not in responses:
            raise ValueError(f"'{name}' is not one of the responses ({', '.join(responses)}).")
        tok = spec.split()
        weight = 1.0
        if "weight" in tok:
            i = tok.index("weight")
            weight = float(tok[i + 1])
            tok = tok[:i] + tok[i + 2:]
        goal = tok[0].lower()
        nums = [float(t) for t in tok[1:]]
        if goal in ("max", "maximize", "maximise") and len(nums) == 2:
            goals[name] = ("max", nums[0], nums[1], None, weight)
        elif goal in ("min", "minimize", "minimise") and len(nums) == 2:
            goals[name] = ("min", nums[0], nums[1], None, weight)
        elif goal == "target" and len(nums) == 3:
            goals[name] = ("target", nums[1], nums[2], nums[0], weight)
        else:
            raise ValueError(f"Goal for '{name}': use 'max low high', 'min low high' or 'target T low high'.")
        lo, hi = goals[name][1], goals[name][2]
        if not lo < hi:
            raise ValueError(f"Goal for '{name}': the low limit must be below the high limit.")
        t = goals[name][3]
        if t is not None and not lo < t < hi:
            raise ValueError(f"Goal for '{name}': the target must lie between the limits.")
    missing = [r for r in responses if r not in goals]
    if missing:
        raise ValueError(f"Give a goal for every response; missing: {', '.join(missing)}.")
    return goals


def individual_d(y, goal):
    kind, lo, hi, t, _ = goal
    if kind == "max":
        return float(np.clip((y - lo) / (hi - lo), 0, 1))
    if kind == "min":
        return float(np.clip((hi - y) / (hi - lo), 0, 1))
    if y <= lo or y >= hi:
        return 0.0
    return float((y - lo) / (t - lo)) if y <= t else float((hi - y) / (hi - t))


def overall_d(ds, weights):
    ds, w = np.asarray(ds, float), np.asarray(weights, float)
    if np.any(ds <= 0):
        return 0.0
    return float(np.exp(np.sum(w * np.log(ds)) / np.sum(w)))


def _model_matrix(X, model):
    n, k = X.shape
    cols = [np.ones(n)] + [X[:, i] for i in range(k)]
    if model in ("interaction", "quadratic"):
        cols += [X[:, i] * X[:, j] for i, j in itertools.combinations(range(k), 2)]
    if model == "quadratic":
        cols += [X[:, i] ** 2 for i in range(k)]
    return np.column_stack(cols)


def doe_desirability(df, dataset_id, factors, responses, goals="", model="quadratic", starts=20, **_):
    factors, responses = _cols(factors), _cols(responses)
    if len(factors) < 1 or len(responses) < 1:
        raise ValueError("Choose the factors and the responses.")
    for c in factors + responses:
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[factors + responses].apply(pd.to_numeric, errors="coerce").dropna()
    X = sub[factors].to_numpy(float)
    G = parse_goals(goals, responses)
    p = _model_matrix(X, model).shape[1]
    if len(sub) <= p:
        raise ValueError(f"The {model} model has {p} coefficients; it needs more than {p} complete runs.")
    fits, r2 = {}, {}
    Xm = _model_matrix(X, model)
    for r in responses:
        yv = sub[r].to_numpy(float)
        beta = np.linalg.lstsq(Xm, yv, rcond=None)[0]
        fits[r] = beta
        resid = yv - Xm @ beta
        r2[r] = 1 - float(resid @ resid) / float(((yv - yv.mean()) ** 2).sum())
    lo, hi = X.min(axis=0), X.max(axis=0)

    def predict(x):
        mm = _model_matrix(np.atleast_2d(x), model)
        return {r: float((mm @ fits[r])[0]) for r in responses}

    weights = [G[r][4] for r in responses]

    def neg(x):
        pr = predict(x)
        return -overall_d([individual_d(pr[r], G[r]) for r in responses], weights)

    rng = np.random.default_rng(1)
    candidates = [X[i] for i in range(len(X))] + [lo + (hi - lo) * rng.random(len(factors)) for _ in range(int(starts))]
    best_x, best_v = None, 1.0
    for x0 in candidates:
        res = optimize.minimize(neg, x0, method="L-BFGS-B", bounds=list(zip(lo, hi)))
        if res.fun < best_v:
            best_v, best_x = float(res.fun), res.x
    # The desirability is flat where it is 0; fall back to the best observed run.
    if best_x is None or best_v >= 0:
        i = int(np.argmin([neg(x) for x in X]))
        best_x, best_v = X[i], neg(X[i])
    pr = predict(best_x)
    ds = {r: individual_d(pr[r], G[r]) for r in responses}
    D = -best_v
    goal_text = {"max": "maximise", "min": "minimise", "target": "target"}
    blocks = [
        (success if D > 0 else warning)(
            f"Overall desirability D = {D:.3f} at " + ", ".join(f"{f} = {v:.4g}" for f, v in zip(factors, best_x))
            + ("." if D > 0 else ": no setting in the experimental region meets every goal's limits.")),
        table("Optimal Settings", [{"name": "Factor", "type": "str"}, {"name": "Setting", "type": "float", "format": ".4g"},
                                   {"name": "Range in the data", "type": "str"}],
              [[f, float(v), f"{a:.4g} to {b:.4g}"] for f, v, a, b in zip(factors, best_x, lo, hi)]),
        table("Responses at the Optimum", [
            {"name": "Response", "type": "str"}, {"name": "Goal", "type": "str"},
            {"name": "Predicted", "type": "float", "format": ".4g"}, {"name": "Desirability", "type": "float", "format": ".3f"},
            {"name": "Weight", "type": "float", "format": ".2g"}, {"name": "Model R²", "type": "float", "format": ".3f"}],
            [[r, (f"{goal_text[G[r][0]]} {G[r][3]:g} within {G[r][1]:g}–{G[r][2]:g}" if G[r][0] == "target"
                  else f"{goal_text[G[r][0]]} ({G[r][1]:g} to {G[r][2]:g})"), pr[r], ds[r], G[r][4], r2[r]]
             for r in responses],
            footnote=(f"Each response is fitted by least squares ({model} model in the factors' own units). "
                      "D is the weighted geometric mean of the individual desirabilities (Derringer & Suich 1980); "
                      "the search stays inside the range of each factor in the data.")),
    ]
    if len(factors) >= 1:
        fig = make_subplots(rows=1, cols=len(factors), shared_yaxes=True, subplot_titles=factors)
        for i, f in enumerate(factors):
            grid = np.linspace(lo[i], hi[i], 41)
            vals = []
            for gv in grid:
                x = np.array(best_x, float)
                x[i] = gv
                pv = predict(x)
                vals.append(overall_d([individual_d(pv[r], G[r]) for r in responses], weights))
            fig.add_trace(go.Scatter(x=grid, y=vals, mode="lines", showlegend=False, line=dict(color="#21c354")),
                          row=1, col=i + 1)
            fig.add_vline(x=float(best_x[i]), line_dash="dot", line_color="#e45756", row=1, col=i + 1)
        fig.update_layout(template="plotly_dark", height=320, title="Desirability profile (others at the optimum)",
                          yaxis_range=[0, 1.05])
        blocks.append(figure("Desirability profile", fig))
    steps = [step(1, "Fit a model to each response", subresult=f"{model}, {len(sub)} runs"),
             step(2, "Individual desirability",
                  r"d = \left(\frac{y - L}{U - L}\right) \text{ (maximise)},\ \left(\frac{U - y}{U - L}\right) "
                  r"\text{ (minimise)}, \text{ clipped to } [0, 1]"),
             step(3, "Overall desirability", r"D = \left(\prod d_i^{w_i}\right)^{1/\sum w_i}", subresult=f"D = {D:.4f}")]
    return result("doe_desirability", "Desirability Optimisation", blocks, dataset_id, steps=steps)

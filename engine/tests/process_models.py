"""Mediation and moderation in the style of Hayes's PROCESS (models 1, 4, 6, 7, 14).

Every equation is an OLS regression, as in PROCESS; indirect effects are products
of coefficients with percentile bootstrap CIs (fixed seed), which is PROCESS's
default inference for them.

* Model 1, moderation: Y = b0 + b1 X + b2 W + b3 XW; conditional effects of X at
  values of W and the Johnson-Neyman region of significance.
* Model 4, parallel mediation: M_j = a_j X; Y = c' X + sum b_j M_j; indirect a_j b_j;
  total c = c' + sum a_j b_j (exactly, in OLS).
* Model 6, serial mediation with two mediators: a1 b1, a1 d21 b2, a2 b2.
* Model 7, first-stage moderated mediation: M = a1 X + a2 W + a3 XW; Y = c' X + b M;
  conditional indirect (a1 + a3 W) b and the index of moderated mediation a3 b.
* Model 14, second-stage moderated mediation: Y = c' X + b1 M + b2 W + b3 MW;
  conditional indirect a (b1 + b3 W), index a b3.
Covariates enter every equation.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

import cancellation
from results import ci, error_result, info, result, step, table


def ols(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, int]:
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dfe = len(y) - X.shape[1]
    cov = np.linalg.inv(X.T @ X) * (resid @ resid / dfe)
    return beta, cov, dfe


def _design(cols: list[np.ndarray]) -> np.ndarray:
    return np.column_stack([np.ones(len(cols[0]))] + cols)


def _paths(model: int, x, ms, w, y, cov):
    """Coefficients the model needs; returns a dict of named effects."""
    out = {}
    if model == 1:
        b, _, _ = ols(y, _design([x, w, x * w] + cov))
        out.update(b1=b[1], b2=b[2], b3=b[3])
    elif model == 4:
        for j, m in enumerate(ms):
            a, _, _ = ols(m, _design([x] + cov))
            out[f"a{j + 1}"] = a[1]
        b, _, _ = ols(y, _design([x] + ms + cov))
        out["c'"] = b[1]
        for j in range(len(ms)):
            out[f"b{j + 1}"] = b[2 + j]
    elif model == 6:
        a1, _, _ = ols(ms[0], _design([x] + cov))
        m2, _, _ = ols(ms[1], _design([x, ms[0]] + cov))
        b, _, _ = ols(y, _design([x, ms[0], ms[1]] + cov))
        out.update(a1=a1[1], a2=m2[1], d21=m2[2], **{"c'": b[1]}, b1=b[2], b2=b[3])
    elif model == 7:
        a, _, _ = ols(ms[0], _design([x, w, x * w] + cov))
        b, _, _ = ols(y, _design([x, ms[0]] + cov))
        out.update(a1=a[1], a2=a[2], a3=a[3], **{"c'": b[1]}, b=b[2])
    elif model == 14:
        a, _, _ = ols(ms[0], _design([x] + cov))
        b, _, _ = ols(y, _design([x, ms[0], w, ms[0] * w] + cov))
        out.update(a=a[1], **{"c'": b[1]}, b1=b[2], b2=b[3], b3=b[4])
    return out


def _indirect(model: int, p: dict, n_m: int, wvals: list[float]) -> dict[str, float]:
    if model == 4:
        ind = {f"X → M{j + 1} → Y": p[f"a{j + 1}"] * p[f"b{j + 1}"] for j in range(n_m)}
        if n_m > 1:
            ind["Total indirect"] = sum(ind.values())
        return ind
    if model == 6:
        ind = {"X → M1 → Y": p["a1"] * p["b1"], "X → M1 → M2 → Y": p["a1"] * p["d21"] * p["b2"],
               "X → M2 → Y": p["a2"] * p["b2"]}
        ind["Total indirect"] = sum(ind.values())
        return ind
    if model == 7:
        ind = {f"Indirect at W = {w:.4g}": (p["a1"] + p["a3"] * w) * p["b"] for w in wvals}
        ind["Index of moderated mediation"] = p["a3"] * p["b"]
        return ind
    if model == 14:
        ind = {f"Indirect at W = {w:.4g}": p["a"] * (p["b1"] + p["b3"] * w) for w in wvals}
        ind["Index of moderated mediation"] = p["a"] * p["b3"]
        return ind
    return {}


def johnson_neyman(b1, b3, v11, v13, v33, dfe, alpha=0.05) -> list[float]:
    """W where the conditional effect b1 + b3 W is exactly significant: (b1 + b3W)^2 = t^2 Var."""
    t2 = stats.t.ppf(1 - alpha / 2, dfe) ** 2
    A = b3 ** 2 - t2 * v33
    B = 2 * (b1 * b3 - t2 * v13)
    C = b1 ** 2 - t2 * v11
    disc = B * B - 4 * A * C
    if disc < 0 or A == 0:
        return []
    r = math.sqrt(disc)
    return sorted([(-B - r) / (2 * A), (-B + r) / (2 * A)])


def process(df, dataset_id, x=None, y=None, mediators=None, moderator=None, covariates=None, model="4",
            n_boot=5000, alpha=0.05, center=False, **_) -> dict:
    model = int(model)
    ms_names = [m for m in (mediators or []) if m]
    cov_names = [c for c in (covariates or []) if c]
    need = {1: (0, True), 4: (1, False), 6: (2, False), 7: (1, True), 14: (1, True)}
    if model not in need:
        return error_result("process", "Model must be 1, 4, 6, 7 or 14.")
    n_med, needs_w = need[model]
    if not x or not y:
        return error_result("process", "Choose X and Y.")
    if model == 6 and len(ms_names) != 2:
        return error_result("process", "Model 6 (serial mediation) needs exactly two mediators, in causal order.")
    if model in (7, 14) and len(ms_names) != 1:
        return error_result("process", f"Model {model} takes one mediator.")
    if model == 4 and not ms_names:
        return error_result("process", "Model 4 needs at least one mediator.")
    if needs_w and not moderator:
        return error_result("process", f"Model {model} needs a moderator W.")
    cols = [x, y] + ms_names + ([moderator] if needs_w else []) + cov_names
    d = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    n = len(d)
    if n < 10 + len(cols):
        return error_result("process", "Too few complete cases.")
    X, Y = d[x].to_numpy(float), d[y].to_numpy(float)
    M = [d[m].to_numpy(float) for m in ms_names]
    W = d[moderator].to_numpy(float) if needs_w else None
    if center and needs_w:
        X = X - X.mean()
        W = W - W.mean()
        if model == 14:
            M = [m - m.mean() for m in M]
    C = [d[c].to_numpy(float) for c in cov_names]
    level = f"{100 * (1 - alpha):g}%"
    wvals = []
    if needs_w:
        wm, ws = float(W.mean()), float(W.std(ddof=1))
        wvals = [wm - ws, wm, wm + ws] if len(np.unique(W)) > 2 else sorted(np.unique(W).tolist())

    blocks: list[dict] = []
    # The model's regressions, with t tests (as PROCESS prints them).
    eqs: list[tuple[str, np.ndarray, list[tuple[str, np.ndarray]]]] = []
    if model == 1:
        eqs.append((y, Y, [(x, X), (moderator, W), (f"{x} × {moderator}", X * W)]))
    elif model == 4:
        for name, m in zip(ms_names, M):
            eqs.append((name, m, [(x, X)]))
        eqs.append((y, Y, [(x, X)] + list(zip(ms_names, M))))
    elif model == 6:
        eqs += [(ms_names[0], M[0], [(x, X)]), (ms_names[1], M[1], [(x, X), (ms_names[0], M[0])]),
                (y, Y, [(x, X), (ms_names[0], M[0]), (ms_names[1], M[1])])]
    elif model == 7:
        eqs += [(ms_names[0], M[0], [(x, X), (moderator, W), (f"{x} × {moderator}", X * W)]),
                (y, Y, [(x, X), (ms_names[0], M[0])])]
    else:
        eqs += [(ms_names[0], M[0], [(x, X)]),
                (y, Y, [(x, X), (ms_names[0], M[0]), (moderator, W), (f"{ms_names[0]} × {moderator}", M[0] * W)])]
    fits = {}
    for outcome, yy, preds in eqs:
        Xd = _design([p[1] for p in preds] + C)
        b, cv, dfe = ols(yy, Xd)
        se = np.sqrt(np.diag(cv))
        tq = stats.t.ppf(1 - alpha / 2, dfe)
        names = ["Constant"] + [p[0] for p in preds] + cov_names
        rows = [[nm, b[i], se[i], b[i] / se[i], float(2 * stats.t.sf(abs(b[i] / se[i]), dfe)),
                 ci(b[i] - tq * se[i], b[i] + tq * se[i], ".4f")] for i, nm in enumerate(names)]
        r2 = 1 - np.sum((yy - Xd @ b) ** 2) / np.sum((yy - yy.mean()) ** 2)
        blocks.append(table(f"Outcome: {outcome}", [{"name": "Term", "type": "str"}, {"name": "coeff", "type": "float", "format": ".4f"},
                                                    {"name": "SE", "type": "float", "format": ".4f"},
                                                    {"name": "t", "type": "float", "format": ".3f"},
                                                    {"name": "p", "type": "float", "format": ".4f"},
                                                    {"name": f"{level} CI", "type": "str"}], rows,
                            footnote=f"OLS; R² = {r2:.4f}, n = {n}, df = {dfe}."))
        fits[outcome] = (b, cv, dfe)

    if model == 1:
        b, cv, dfe = fits[y]
        tq = stats.t.ppf(1 - alpha / 2, dfe)
        rows = []
        for w in wvals:
            eff = b[1] + b[3] * w
            se = math.sqrt(cv[1, 1] + 2 * w * cv[1, 3] + w * w * cv[3, 3])
            rows.append([w, eff, se, eff / se, float(2 * stats.t.sf(abs(eff / se), dfe)), ci(eff - tq * se, eff + tq * se, ".4f")])
        blocks.append(table(f"Conditional Effects of {x} at Values of {moderator}",
                            [{"name": moderator, "type": "float", "format": ".4g"}, {"name": "Effect", "type": "float", "format": ".4f"},
                             {"name": "SE", "type": "float", "format": ".4f"}, {"name": "t", "type": "float", "format": ".3f"},
                             {"name": "p", "type": "float", "format": ".4f"}, {"name": f"{level} CI", "type": "str"}], rows,
                            footnote="At the mean and ± 1 SD of W (or at each of its values when it has two)."))
        jn = johnson_neyman(b[1], b[3], cv[1, 1], cv[1, 3], cv[3, 3], dfe, alpha)
        inside = [v for v in jn if W.min() <= v <= W.max()]
        blocks.append(info("**Johnson–Neyman:** " + (
            f"the effect of {x} is significant at α = {alpha:g} on one side of W = "
            + " and of ".join(f"{v:.4g}" for v in inside) + " (within the observed range of W)." if inside else
            "no value of W inside its observed range changes the significance of the effect.")))
    else:
        p0 = _paths(model, X, M, W, Y, C)
        ind = _indirect(model, p0, len(M), wvals)
        rng = np.random.default_rng(20261124)
        boots = {k: [] for k in ind}
        for _ in cancellation.checked(range(int(n_boot))):
            idx = rng.integers(0, n, n)
            pb = _paths(model, X[idx], [m[idx] for m in M], None if W is None else W[idx], Y[idx], [c[idx] for c in C])
            for k, v in _indirect(model, pb, len(M), wvals).items():
                boots[k].append(v)
        rows = []
        for k, v in ind.items():
            bt = np.asarray(boots[k])
            lo, hi = np.percentile(bt, [100 * alpha / 2, 100 * (1 - alpha / 2)])
            rows.append([k, v, float(bt.std(ddof=1)), ci(float(lo), float(hi), ".4f")])
        blocks.append(table("Indirect Effects", [{"name": "Path", "type": "str"}, {"name": "Effect", "type": "float", "format": ".4f"},
                                                 {"name": "Boot SE", "type": "float", "format": ".4f"},
                                                 {"name": f"Boot {level} CI", "type": "str"}], rows,
                            footnote=f"Percentile bootstrap, {int(n_boot)} resamples (seed fixed). An effect whose CI "
                                     "excludes 0 is significant."))
        if model in (4, 6):
            b_tot, cv_tot, dfe_tot = ols(Y, _design([X] + C))
            blocks.append(table("Total and Direct Effects",
                                [{"name": "Effect", "type": "str"}, {"name": "Value", "type": "float", "format": ".4f"}],
                                [["Total effect c", b_tot[1]], ["Direct effect c'", p0["c'"]],
                                 ["c − c' (= total indirect)", b_tot[1] - p0["c'"]]],
                                footnote="In OLS the total effect is exactly the direct plus the indirect effects."))
    steps = [step(1, "Regressions (OLS)", r"M = a X + \ldots, \quad Y = c' X + b M + \ldots"),
             step(2, "Indirect effect", r"ab, \text{ percentile bootstrap CI}"),
             step(3, "Moderation", r"\theta_{X \to Y}(W) = b_1 + b_3 W")]
    return result("process", f"PROCESS Model {model}", blocks, dataset_id=dataset_id, steps=steps)

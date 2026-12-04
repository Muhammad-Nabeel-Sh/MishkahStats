"""Curve fitting with an equation library, global fits, constraints, weights,
ROUT outliers, model comparison and interpolation (GraphPad Prism parity).

* Equations: linear, quadratic, 3- and 4-parameter logistic dose-response
  (log scale, as Prism), 5-parameter asymmetric logistic, Michaelis-Menten,
  one-phase decay and association, two-phase decay, Gaussian, Boltzmann.
* Data sets: a grouping variable splits the data; parameters named as shared
  take one value across all sets (global fitting), the rest one per set.
* Constraints: "Bottom = 0" fixes a parameter, "Hill > 0" or "EC50 < 100" bounds it.
* Weights: none, 1/Y^2 (relative), 1/Y or 1/X^2, applied to the squared residuals.
* ROUT (Motulsky & Brown 2006): a robust fit (Lorentzian loss), outliers by a
  false discovery rate Q on the robust residuals, then an ordinary fit without them.
* Model comparison: extra-sum-of-squares F test (nested models) and AICc with
  each model's probability.
* Interpolation of unknown Y on the fitted curve (standard curves), with CIs by
  the delta method.
* Replicates test for lack of fit, and each parameter's dependency (Prism):
  1 - 1 / (C_ii (C^-1)_ii), near 1 when the data cannot pin the parameter down.
"""

from __future__ import annotations

import math
import re
from typing import Any, Callable

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import optimize, stats

from results import ci, error_result, figure, info, result, step, table, warning


def _p0_logistic(x, y):
    return [float(np.min(y)), float(np.max(y)), float(np.median(x)), 1.0]


EQUATIONS: dict[str, dict[str, Any]] = {
    "linear": {"label": "Straight line  Y = a + b·X", "params": ["a", "b"],
               "fn": lambda x, a, b: a + b * x, "p0": lambda x, y: list(np.polyfit(x, y, 1)[::-1])},
    "quadratic": {"label": "Quadratic  Y = a + b·X + c·X²", "params": ["a", "b", "c"],
                  "fn": lambda x, a, b, c: a + b * x + c * x ** 2, "p0": lambda x, y: list(np.polyfit(x, y, 2)[::-1])},
    "logistic3": {"label": "log(agonist) vs response, standard slope (3 parameters; X = log dose)",
                  "params": ["Bottom", "Top", "LogEC50"],
                  "fn": lambda x, b, t, l: b + (t - b) / (1 + 10 ** (l - x)),
                  "p0": lambda x, y: [float(np.min(y)), float(np.max(y)), float(np.median(x))]},
    "logistic4": {"label": "log(agonist) vs response, variable slope (4PL; X = log dose)",
                  "params": ["Bottom", "Top", "LogEC50", "HillSlope"],
                  "fn": lambda x, b, t, l, h: b + (t - b) / (1 + 10 ** ((l - x) * h)), "p0": _p0_logistic},
    "logistic5": {"label": "Asymmetric 5PL (X = log dose)", "params": ["Bottom", "Top", "LogXb", "HillSlope", "S"],
                  "fn": lambda x, b, t, l, h, s_: b + (t - b) / (1 + 10 ** ((l - x) * h)) ** s_,
                  "p0": lambda x, y: _p0_logistic(x, y) + [1.0]},
    "michaelis_menten": {"label": "Michaelis–Menten  Y = Vmax·X/(Km + X)", "params": ["Vmax", "Km"],
                         "fn": lambda x, v, k: v * x / (k + x), "p0": lambda x, y: [float(np.max(y)), float(np.median(x))]},
    "one_phase_decay": {"label": "One-phase decay  Y = (Y0 − Plateau)·e^(−K·X) + Plateau",
                        "params": ["Y0", "Plateau", "K"],
                        "fn": lambda x, y0, p, k: (y0 - p) * np.exp(-k * x) + p,
                        "p0": lambda x, y: [float(y[np.argmin(x)]), float(np.min(y)), 1.0 / max(np.ptp(x), 1e-9)]},
    "one_phase_association": {"label": "One-phase association  Y = Y0 + (Plateau − Y0)·(1 − e^(−K·X))",
                              "params": ["Y0", "Plateau", "K"],
                              "fn": lambda x, y0, p, k: y0 + (p - y0) * (1 - np.exp(-k * x)),
                              "p0": lambda x, y: [float(y[np.argmin(x)]), float(np.max(y)), 1.0 / max(np.ptp(x), 1e-9)]},
    "two_phase_decay": {"label": "Two-phase decay  Y = Plateau + SpanFast·e^(−Kfast·X) + SpanSlow·e^(−Kslow·X)",
                        "params": ["Plateau", "SpanFast", "Kfast", "SpanSlow", "Kslow"],
                        "fn": lambda x, p, sf, kf, ss, ks: p + sf * np.exp(-kf * x) + ss * np.exp(-ks * x),
                        "p0": lambda x, y: [float(np.min(y)), 0.5 * float(np.ptp(y)), 5.0 / max(np.ptp(x), 1e-9),
                                            0.5 * float(np.ptp(y)), 0.5 / max(np.ptp(x), 1e-9)]},
    "gaussian": {"label": "Gaussian  Y = Amplitude·e^(−0.5·((X − Mean)/SD)²)", "params": ["Amplitude", "Mean", "SD"],
                 "fn": lambda x, a, m, s_: a * np.exp(-0.5 * ((x - m) / s_) ** 2),
                 "p0": lambda x, y: [float(np.max(y)), float(x[np.argmax(y)]), float(np.std(x)) or 1.0]},
    "boltzmann": {"label": "Boltzmann sigmoid  Y = Bottom + (Top − Bottom)/(1 + e^((V50 − X)/Slope))",
                  "params": ["Bottom", "Top", "V50", "Slope"],
                  "fn": lambda x, b, t, v, s_: b + (t - b) / (1 + np.exp((v - x) / s_)),
                  "p0": lambda x, y: [float(np.min(y)), float(np.max(y)), float(np.median(x)), float(np.ptp(x)) / 10 or 1.0]},
}


def parse_constraints(text: str, names: list[str]) -> tuple[dict[str, float], dict[str, tuple[float, float]]]:
    fixed: dict[str, float] = {}
    bounds: dict[str, tuple[float, float]] = {}
    for part in re.split(r"[;\n]+", text or ""):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*(=|<=|>=|<|>)\s*(-?[0-9.eE+-]+)", part)
        if not m or m.group(1) not in names:
            raise ValueError(f"could not read the constraint '{part}'; use e.g. Bottom = 0 or HillSlope > 0 "
                             f"(parameters: {', '.join(names)})")
        name, op, val = m.group(1), m.group(2), float(m.group(3))
        if op == "=":
            fixed[name] = val
        else:
            lo, hi = bounds.get(name, (-np.inf, np.inf))
            bounds[name] = (val, hi) if op in (">", ">=") else (lo, val)
    return fixed, bounds


class Model:
    """Stacked parameters for several data sets with shared, per-set and fixed parameters."""

    def __init__(self, eq: dict, groups: list, shared: set[str], fixed: dict[str, float],
                 bounds: dict[str, tuple[float, float]]):
        self.eq, self.groups = eq, groups
        self.slots: list[tuple[str, Any]] = []  # (param, group or None for shared)
        for p in eq["params"]:
            if p in fixed:
                continue
            if p in shared or len(groups) == 1:
                self.slots.append((p, None))
            else:
                self.slots += [(p, g) for g in groups]
        self.fixed, self.bounds = fixed, bounds

    def values(self, theta: np.ndarray, g) -> list[float]:
        out = []
        for p in self.eq["params"]:
            if p in self.fixed:
                out.append(self.fixed[p])
                continue
            for i, (name, grp) in enumerate(self.slots):
                if name == p and (grp is None or grp == g):
                    out.append(theta[i])
                    break
        return out

    def predict(self, theta, x, g) -> np.ndarray:
        return self.eq["fn"](x, *self.values(theta, g))

    def bound_arrays(self):
        lo = [self.bounds.get(n, (-np.inf, np.inf))[0] for n, _ in self.slots]
        hi = [self.bounds.get(n, (-np.inf, np.inf))[1] for n, _ in self.slots]
        return np.array(lo, float), np.array(hi, float)


def _weights(kind: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore"):
        w = {"none": np.ones_like(y), "1/y2": 1 / y ** 2, "1/y": 1 / np.abs(y), "1/x2": 1 / x ** 2}[kind]
    if not np.all(np.isfinite(w)):
        raise ValueError("these weights need non-zero values")
    return w


def fit(model: Model, x, y, g, w, theta0, loss="linear") -> dict[str, Any]:
    sw = np.sqrt(w)

    def resid(theta):
        out = np.empty_like(y)
        for grp in model.groups:
            m = g == grp
            out[m] = (y[m] - model.predict(theta, x[m], grp)) * sw[m]
        return out

    lo, hi = model.bound_arrays()
    # Start strictly inside any bounds (the trust-region method needs a feasible start).
    finite_bound = np.where(np.isfinite(lo), lo, np.where(np.isfinite(hi), hi, 0.0))
    gap = np.where(np.isfinite(lo) & np.isfinite(hi), (hi - lo) * 1e-6, 1e-6 * (1 + np.abs(finite_bound)))
    th0 = np.clip(np.asarray(theta0, float), np.where(np.isfinite(lo), lo + gap, -np.inf),
                  np.where(np.isfinite(hi), hi - gap, np.inf))
    r = optimize.least_squares(resid, th0, bounds=(lo, hi), loss=loss, x_scale="jac", method="trf",
                               ftol=1e-15, xtol=1e-15, gtol=1e-15, max_nfev=20000, jac="3-point")
    res = resid(r.x)
    ss = float((res ** 2).sum())
    n, k = len(y), len(r.x)
    dof = n - k
    J = r.jac
    cov = None
    try:
        cov = np.linalg.inv(J.T @ J) * (ss / dof if dof > 0 else np.nan)
    except np.linalg.LinAlgError:
        pass
    return {"theta": r.x, "ss": ss, "dof": dof, "n": n, "k": k, "cov": cov, "resid": res, "success": r.success,
            "jac": J}


def _theta0(model: Model, x, y, g) -> np.ndarray:
    starts = {grp: model.eq["p0"](x[g == grp], y[g == grp]) for grp in model.groups}
    out = []
    for name, grp in model.slots:
        idx = model.eq["params"].index(name)
        if grp is None:
            out.append(float(np.mean([starts[gg][idx] for gg in model.groups])))
        else:
            out.append(float(starts[grp][idx]))
    return np.array(out)


def aicc(ss: float, n: int, k: int) -> float:
    """Akaike's criterion, corrected for small samples (K counts the parameters and the variance)."""
    if ss <= 0:
        return float("-inf")  # a perfect fit
    return n * math.log(ss / n) + 2 * (k + 1) + 2 * (k + 1) * (k + 2) / max(n - k - 2, 1)


def rout(model: Model, x, y, g, w, q: float = 0.01) -> np.ndarray:
    """ROUT: a robust (Lorentzian) fit, then outliers by FDR on the robust residuals (Motulsky & Brown 2006)."""
    th = _theta0(model, x, y, g)
    robust = fit(model, x, y, g, w, th, loss="cauchy")
    res = robust["resid"]
    n, k = len(y), robust["k"]
    rsdr = np.percentile(np.abs(res), 68.27) * n / (n - k)
    t = np.abs(res) / rsdr
    p = 2 * stats.t.sf(t, n - k)
    order = np.argsort(p)
    m = len(p)
    out = np.zeros(m, bool)
    # Benjamini-Hochberg at Q over the residuals, applied to the largest ones first.
    below = p[order] <= q * (np.arange(1, m + 1)) / m
    if below.any():
        last = np.max(np.flatnonzero(below))
        out[order[: last + 1]] = True
    return out


def curve_fit_pro(df, dataset_id, x_col=None, y_col=None, group=None, equation="logistic4", compare="",
                  shared="", constraints="", weighting="none", outliers="none", rout_q=1.0, unknowns="",
                  alpha=0.05, **_) -> dict:
    if not x_col or not y_col:
        return error_result("curve_fit_pro", "Choose X and Y.")
    if equation not in EQUATIONS:
        return error_result("curve_fit_pro", f"Unknown equation '{equation}'.")
    cols = [x_col, y_col] + ([group] if group else [])
    d = df[cols].dropna()
    x = pd.to_numeric(d[x_col], errors="coerce").to_numpy(float)
    y = pd.to_numeric(d[y_col], errors="coerce").to_numpy(float)
    g = d[group].astype(str).to_numpy() if group else np.array(["all"] * len(d), dtype=object)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y, g = x[ok], y[ok], g[ok]
    groups = list(dict.fromkeys(g.tolist()))
    eq = EQUATIONS[equation]
    try:
        fixed, bounds = parse_constraints(constraints, eq["params"])
        w = _weights(weighting, x, y)
    except ValueError as exc:
        return error_result("curve_fit_pro", str(exc))
    shared_set = {s_.strip() for s_ in str(shared or "").replace(";", ",").split(",") if s_.strip()}
    unknown_shared = shared_set - set(eq["params"])
    if unknown_shared:
        return error_result("curve_fit_pro", f"'{sorted(unknown_shared)[0]}' is not a parameter of this equation "
                                             f"({', '.join(eq['params'])}).")
    model = Model(eq, groups, shared_set, fixed, bounds)
    if len(y) <= len(model.slots):
        return error_result("curve_fit_pro", f"{len(model.slots)} parameters need more than {len(model.slots)} points.")
    blocks: list[dict] = []
    flagged = np.zeros(len(y), bool)
    if outliers == "rout":
        flagged = rout(model, x, y, g, w, float(rout_q) / 100)
        if flagged.any():
            blocks.append(table("Outliers (ROUT)", [{"name": "X", "type": "float", "format": ".5g"},
                                                    {"name": "Y", "type": "float", "format": ".5g"},
                                                    {"name": "Data set", "type": "str"}],
                                [[float(x[i]), float(y[i]), str(g[i])] for i in np.flatnonzero(flagged)],
                                footnote=f"ROUT with Q = {float(rout_q):g}% (Motulsky & Brown 2006); these points are "
                                         "left out of the fit below."))
    keep = ~flagged
    xs, ys, gs, ws = x[keep], y[keep], g[keep], w[keep]
    f1 = fit(model, xs, ys, gs, ws, _theta0(model, xs, ys, gs))
    tq = stats.t.ppf(1 - alpha / 2, max(f1["dof"], 1))
    se = np.sqrt(np.diag(f1["cov"])) if f1["cov"] is not None else np.full(f1["k"], np.nan)
    dep = np.full(f1["k"], np.nan)
    if f1["cov"] is not None:
        try:
            inv = np.linalg.inv(f1["cov"])
            dep = 1 - 1 / (np.diag(f1["cov"]) * np.diag(inv))
        except np.linalg.LinAlgError:
            pass
    rows = []
    for i, (name, grp) in enumerate(model.slots):
        label = name if grp is None else f"{name} ({grp})"
        th = f1["theta"][i]
        rows.append([label + (" (shared)" if grp is None and len(groups) > 1 else ""), th, se[i],
                     ci(th - tq * se[i], th + tq * se[i], ".5g"), dep[i]])
    for name, val in fixed.items():
        rows.append([f"{name} (fixed)", val, None, "", None])
    level = f"{100 * (1 - alpha):g}%"
    blocks.append(table(f"Best-Fit Values: {eq['label']}",
                        [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".6g"},
                         {"name": "SE", "type": "float", "format": ".4g"}, {"name": f"{level} CI", "type": "str"},
                         {"name": "Dependency", "type": "float", "format": ".4f"}],
                        rows, footnote=(f"Least squares{', weighted ' + weighting if weighting != 'none' else ''}; "
                                        f"asymptotic (Wald) CIs on {f1['dof']} df. Dependency near 1 means the data "
                                        "cannot separate that parameter from the others.")))
    hi_dep = [r[0] for r in rows if r[4] is not None and np.isfinite(r[4]) and r[4] > 0.99]
    if hi_dep:
        blocks.append(warning(f"**Ambiguous fit:** dependency above 0.99 for {', '.join(hi_dep)}. Constrain a parameter, "
                              "share it across data sets, or collect data over a wider range."))
    if not f1["success"]:
        blocks.append(warning("The optimiser did not report convergence; try constraints or better starting values."))
    r2 = 1 - f1["ss"] / float((ws * (ys - np.average(ys, weights=ws)) ** 2).sum())
    stats_rows = [["Sum of squares", f1["ss"]], ["Degrees of freedom", f1["dof"]], ["R²", r2],
                  ["Sy.x", math.sqrt(f1["ss"] / f1["dof"]) if f1["dof"] > 0 else None],
                  ["AICc", aicc(f1["ss"], f1["n"], f1["k"])]]
    # Replicates test: lack of fit against the scatter among replicates at each X (and set).
    keys = pd.Series(list(zip(gs, xs)))
    if keys.duplicated().any():
        pe = sum(float(((ys[(keys == k_).to_numpy()] - ys[(keys == k_).to_numpy()].mean()) ** 2 *
                        ws[(keys == k_).to_numpy()]).sum()) for k_ in keys.unique())
        df_pe = len(ys) - keys.nunique()
        df_lack = f1["dof"] - df_pe
        if df_pe > 0 and df_lack > 0:
            F = ((f1["ss"] - pe) / df_lack) / (pe / df_pe)
            stats_rows += [["Replicates test: F", F],
                           ["Replicates test: p", float(stats.f.sf(F, df_lack, df_pe))]]
    blocks.append(table("Goodness of Fit", [{"name": "Statistic", "type": "str"},
                                            {"name": "Value", "type": "float", "format": ".6g"}], stats_rows,
                        footnote="A small replicates-test p means the curve misses the data by more than the "
                                 "replicates scatter: try another equation."))

    if compare and compare in EQUATIONS and compare != equation:
        eq2 = EQUATIONS[compare]
        m2 = Model(eq2, groups, shared_set & set(eq2["params"]), {}, {})
        f2 = fit(m2, xs, ys, gs, ws, _theta0(m2, xs, ys, gs))
        simple, complex_ = (f1, f2) if f1["k"] < f2["k"] else (f2, f1)
        rows2 = []
        if simple["k"] != complex_["k"] and complex_["ss"] < simple["ss"]:
            F = ((simple["ss"] - complex_["ss"]) / (complex_["k"] - simple["k"])) / (complex_["ss"] / complex_["dof"])
            rows2.append(["Extra sum-of-squares F", F, float(stats.f.sf(F, complex_["k"] - simple["k"], complex_["dof"]))])
        a1, a2 = aicc(f1["ss"], f1["n"], f1["k"]), aicc(f2["ss"], f2["n"], f2["k"])
        prob1 = (1 / (1 + math.exp(-0.5 * (a2 - a1)))) if math.isfinite(a1) and math.isfinite(a2) else float("nan")
        rows2.append([f"AICc: probability {eq['label'].split('  ')[0]} is correct", prob1, None])
        blocks.append(table(f"Compare: {eq['label'].split('  ')[0]} vs {eq2['label'].split('  ')[0]}",
                            [{"name": "Test", "type": "str"}, {"name": "Value", "type": "float", "format": ".4g"},
                             {"name": "p", "type": "float", "format": ".4g"}], rows2,
                            footnote="The F test needs nested models (one a special case of the other); AICc does not."))

    vals = [float(v) for v in re.split(r"[,;\s]+", str(unknowns or "").strip()) if v]
    if vals:
        irows = []
        for grp in groups:
            gx = np.linspace(xs[gs == grp].min(), xs[gs == grp].max(), 2000)
            for yv in vals:
                curve = model.predict(f1["theta"], gx, grp) - yv
                sign = np.flatnonzero(np.diff(np.sign(curve)) != 0)
                if not len(sign):
                    irows.append([grp, yv, None, "outside the fitted range"])
                    continue
                j = sign[0]
                root = optimize.brentq(lambda xx: model.predict(f1["theta"], np.array([xx]), grp)[0] - yv, gx[j], gx[j + 1])
                # Delta method: dX/dθ = -(df/dθ)/(df/dX) at the root.
                h = 1e-6 * max(1.0, abs(root))
                dfdx = (model.predict(f1["theta"], np.array([root + h]), grp)[0] -
                        model.predict(f1["theta"], np.array([root - h]), grp)[0]) / (2 * h)
                grad = np.zeros(f1["k"])
                for i in range(f1["k"]):
                    e = np.zeros(f1["k"])
                    e[i] = 1e-6 * max(1.0, abs(f1["theta"][i]))
                    grad[i] = (model.predict(f1["theta"] + e, np.array([root]), grp)[0] -
                               model.predict(f1["theta"] - e, np.array([root]), grp)[0]) / (2 * e[i])
                se_x = math.sqrt(max(float((grad / dfdx) @ f1["cov"] @ (grad / dfdx)), 0)) if f1["cov"] is not None else float("nan")
                irows.append([grp, yv, root, ci(root - tq * se_x, root + tq * se_x, ".5g")])
        blocks.append(table("Interpolated X for Unknown Y", [{"name": "Data set", "type": "str"},
                                                             {"name": "Y", "type": "float", "format": ".5g"},
                                                             {"name": "X", "type": "float", "format": ".6g"},
                                                             {"name": f"{level} CI", "type": "str"}], irows,
                            footnote="CIs by the delta method from the fit's covariance; they cover the curve's "
                                     "uncertainty, not the scatter of a new measurement."))

    fig = go.Figure()
    for grp in groups:
        m = g == grp
        fig.add_trace(go.Scatter(x=x[m & keep], y=y[m & keep], mode="markers", name=str(grp)))
        if (m & flagged).any():
            fig.add_trace(go.Scatter(x=x[m & flagged], y=y[m & flagged], mode="markers", name=f"{grp}: outliers",
                                     marker=dict(symbol="x", size=11)))
        gx = np.linspace(x[m].min(), x[m].max(), 300)
        fig.add_trace(go.Scatter(x=gx, y=model.predict(f1["theta"], gx, grp), mode="lines", name=f"{grp}: fit"))
    fig.update_layout(template="plotly_dark", height=430, title=eq["label"], xaxis_title=str(x_col),
                      yaxis_title=str(y_col))
    blocks.append(figure("Fitted curves", fig))
    blocks.append(info("Checklist: are the residuals random (no runs above or below the curve)? Is the equation "
                       "plausible for the biology? Do the CIs show each parameter is determined? Are the data "
                       "spread over the range the parameters describe?"))
    steps = [step(1, "Minimise the (weighted) sum of squares", r"SS = \sum_i w_i (y_i - f(x_i;\theta))^2"),
             step(2, "Asymptotic CIs", r"\hat\theta \pm t_{df}\, SE, \quad Cov = (J^\top W J)^{-1} SS/df"),
             step(3, "Compare models", r"F = \frac{(SS_1 - SS_2)/(df_1 - df_2)}{SS_2/df_2}, \quad "
                  r"AICc = n\ln(SS/n) + 2K + \frac{2K(K+1)}{n-K-1}")]
    return result("curve_fit_pro", "Curve Fitting", blocks, dataset_id=dataset_id, steps=steps)

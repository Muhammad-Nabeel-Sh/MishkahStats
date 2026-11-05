"""Correlation extensions (P1 quick wins).

Partial & semi-partial correlation, distance correlation (non-linear dependence,
permutation test), and canonical correlation. Pure ``(df, spec) -> Result``.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as sps
import plotly.graph_objects as go

import cancellation
from results import figure, format_p_value, info, result, step, success, table, warning, ci, num


def _numeric(df, *cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Column not found: {missing[0]}")
    return df[list(cols)].apply(pd.to_numeric, errors="coerce").dropna()


def _residualize(y: np.ndarray, Z: np.ndarray) -> np.ndarray:
    design = np.column_stack([np.ones(len(Z)), Z])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    return y - design @ beta


def _fisher_ci(r: float, n: int, dfree: int, alpha: float) -> tuple[float, float]:
    if abs(r) >= 1 or n <= dfree + 2:
        return (np.nan, np.nan)
    z = 0.5 * math.log((1 + r) / (1 - r))
    se = 1 / math.sqrt(n - dfree - 1)
    crit = sps.norm.ppf(1 - alpha / 2)
    lo, hi = z - crit * se, z + crit * se
    return (math.tanh(lo), math.tanh(hi))


def _partial_r(x, y, Z):
    rx = _residualize(x, Z)
    ry = _residualize(y, Z)
    return float(np.corrcoef(rx, ry)[0, 1]), rx, ry


def partial_correlation(df, dataset_id, x_col, y_col, covariates, alpha: float = 0.05, **_):
    covs = list(covariates or [])
    if not covs:
        raise ValueError("Provide at least one control variable.")
    sub = _numeric(df, x_col, y_col, *covs)
    n, k = len(sub), len(covs)
    if n < k + 3:
        raise ValueError("Too few complete observations for the number of controls.")
    x, y = sub[x_col].to_numpy(float), sub[y_col].to_numpy(float)
    Z = sub[covs].to_numpy(float)
    r, rx, ry = _partial_r(x, y, Z)
    zero = float(np.corrcoef(x, y)[0, 1])
    dfree = n - k - 2
    t = r * math.sqrt(dfree / (1 - r**2)) if abs(r) < 1 else np.inf
    pval = 2 * sps.t.sf(abs(t), dfree) if np.isfinite(t) else 0.0
    lo, hi = _fisher_ci(r, n, dfree, alpha)

    blocks = [
        table(
            "Partial correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Controlling for", ", ".join(covs)],
                ["Zero-order r", num(zero, ".4f")],
                ["Partial r", num(r, ".4f")],
                ["95% CI", ci(lo, hi, ".3f") if np.isfinite(lo) else "—"],
                [f"t (df = {dfree})", num(t, ".4f")],
                ["p-value", format_p_value(pval)],
                ["r² (residual variance shared)", num(r**2, ".4f")],
            ],
            footnote=f"Correlation of “{x_col}” and “{y_col}” after removing the linear effect of {', '.join(covs)}.",
        ),
    ]
    if pval < alpha:
        blocks.append(success(f"Partial correlation is significant (p < {alpha}); it survives adjustment."))
    else:
        blocks.append(info(f"No significant partial correlation (α = {alpha})."))

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=rx, y=ry, mode="markers",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8), name="Residuals"))
    slope, intercept, *_ = sps.linregress(rx, ry)
    xs = np.array([rx.min(), rx.max()])
    fig.add_trace(go.Scatter(x=xs, y=intercept + slope * xs, mode="lines", name="Fit"))
    fig.update_layout(template="plotly_dark", height=400,
                      xaxis_title=f"{x_col} | controls", yaxis_title=f"{y_col} | controls",
                      title=f"Partial r = {r:.3f}")
    blocks.append(figure("Partial-residual scatter", fig))

    steps = [
        step(1, "Regress X on the controls", subresult=f"residual r_x (n={n})"),
        step(2, "Regress Y on the controls", subresult="residual r_y"),
        step(3, "Correlate the residuals", rf"r_{{xy\cdot z}} = {r:.4f}"),
        step(4, "Significance on df = n − k − 2",
             rf"t = r\sqrt{{(n-k-2)/(1-r^2)}} = {t:.4f}"),
    ]
    return result("partial_correlation",
                  f"Partial Correlation — {x_col} · {y_col} | {', '.join(covs)}",
                  blocks, dataset_id, steps=steps)


def semipartial_correlation(df, dataset_id, x_col, y_col, covariates, alpha: float = 0.05, **_):
    covs = list(covariates or [])
    if not covs:
        raise ValueError("Provide at least one control variable.")
    sub = _numeric(df, x_col, y_col, *covs)
    n, k = len(sub), len(covs)
    if n < k + 3:
        raise ValueError("Too few complete observations for the number of controls.")
    x, y = sub[x_col].to_numpy(float), sub[y_col].to_numpy(float)
    Z = sub[covs].to_numpy(float)
    rx = _residualize(x, Z)
    r_part = float(np.corrcoef(rx, y)[0, 1])
    r, _, _ = _partial_r(x, y, Z)
    dfree = n - k - 2
    t = r_part * math.sqrt(dfree / (1 - r_part**2)) if abs(r_part) < 1 else np.inf
    pval = 2 * sps.t.sf(abs(t), dfree) if np.isfinite(t) else 0.0

    blocks = [
        table(
            "Semi-partial (part) correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Controlling for", ", ".join(covs)],
                [f"Part r  ({x_col} cleaned)", num(r_part, ".4f")],
                ["Partial r (for comparison)", num(r, ".4f")],
                [f"t (df = {dfree})", num(t, ".4f")],
                ["p-value", format_p_value(pval)],
                ["Unique variance of X", num(r_part**2, ".4f")],
            ],
            footnote="Part r removes the controls from X only; its square is the unique R² contribution of X.",
        ),
    ]
    blocks.append(success("Significant unique contribution.") if pval < alpha
                  else info("No significant unique contribution."))

    steps = [
        step(1, f"Residualise {x_col} on the controls",
             subresult=f"r_x = {x_col} − fitted controls (n = {n})"),
        step(2, f"Correlate r_x with {y_col}",
             r"r_{y(x\cdot z)} = \operatorname{corr}(r_x,\ y) = " + f"{r_part:.4f}"),
        step(3, "Significance on df = n − k − 2",
             rf"t = r_{{part}}\sqrt{{(n-k-2)/(1-r_{{part}}^2)}} = {t:.4f}"),
    ]
    return result("semipartial_correlation",
                  f"Semi-partial Correlation — {x_col} with {y_col} | {', '.join(covs)}",
                  blocks, dataset_id, steps=steps)


def _distance_cov2(a: np.ndarray, b: np.ndarray) -> float:
    A = np.abs(a[:, None] - a[None, :])
    B = np.abs(b[:, None] - b[None, :])
    A = A - A.mean(0)[None, :] - A.mean(1)[:, None] + A.mean()
    B = B - B.mean(0)[None, :] - B.mean(1)[:, None] + B.mean()
    return float((A * B).mean())


def _distance_corr(x: np.ndarray, y: np.ndarray) -> float:
    dcov2 = _distance_cov2(x, y)
    dvarx = _distance_cov2(x, x)
    dvary = _distance_cov2(y, y)
    den = math.sqrt(dvarx * dvary)
    return math.sqrt(max(dcov2, 0.0) / den) if den > 0 else 0.0


def distance_correlation(df, dataset_id, x_col, y_col, permutations: int = 1000,
                         seed: int = 42, alpha: float = 0.05, **_):
    sub = _numeric(df, x_col, y_col)
    n = len(sub)
    if n < 8:
        raise ValueError("Distance correlation needs at least 8 complete observations.")
    x, y = sub[x_col].to_numpy(float), sub[y_col].to_numpy(float)
    dcor = _distance_corr(x, y)
    pearson = float(np.corrcoef(x, y)[0, 1])

    rng = np.random.default_rng(seed)
    B = int(max(200, permutations))
    null = np.empty(B)
    for i in cancellation.checked(range(B)):
        null[i] = _distance_corr(x, y[rng.permutation(n)])
    pval = (np.sum(null >= dcor) + 1) / (B + 1)

    blocks = [
        table(
            "Distance correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [
                ["Distance correlation (dCor)", num(dcor, ".4f")],
                ["dCor² (distance covariance share)", num(dcor**2, ".4f")],
                ["Pearson r (linear only)", num(pearson, ".4f")],
                ["Permutation p-value", format_p_value(pval)],
                ["Permutations", f"{B:,}"],
            ],
            footnote="dCor detects any (not only linear) dependence and is 0 iff variables are independent.",
        ),
        figure("Permutation null", go.Figure(go.Histogram(x=null, nbinsx=30,
               marker_color="#8a7bff")).update_layout(
               template="plotly_dark", height=340, xaxis_title="dCor under permutation",
               yaxis_title="count", title=f"Observed dCor = {dcor:.3f}")),
    ]
    if pval < alpha and dcor > abs(pearson) + 0.05:
        blocks.append(warning("Distance dependence exceeds the linear correlation — "
                              "the relationship is likely **non-linear**."))
    elif pval < alpha:
        blocks.append(success(f"Significant dependence (p = {pval:.4f})."))
    else:
        blocks.append(info(f"No significant dependence (p = {pval:.4f})."))

    steps = [
        step(1, "Pairwise distance matrices",
             subresult=f"a_ij = |x_i − x_j|, b_ij = |y_i − y_j| (n = {n})"),
        step(2, "Double-centre both matrices",
             r"A_{ij}, B_{ij} \text{ centred by row/col/grand means}"),
        step(3, "Distance covariance and correlation",
             r"\operatorname{dCor}^2 = \frac{\overline{A\circ B}}"
             r"{\sqrt{\overline{A\circ A}\,\overline{B\circ B}}} = "
             + f"{dcor**2:.4f}"),
        step(4, "Permutation test",
             subresult=f"p = ({int(np.sum(null >= dcor))}+1)/({B}+1) = {format_p_value(pval)}"),
    ]
    return result("distance_correlation", f"Distance Correlation — {x_col} vs {y_col}",
                  blocks, dataset_id, steps=steps)


def canonical_correlation(df, dataset_id, set1, set2, alpha: float = 0.05, **_):
    s1, s2 = list(set1 or []), list(set2 or [])
    if len(s1) < 1 or len(s2) < 1:
        raise ValueError("Each set needs at least one variable.")
    sub = _numeric(df, *(s1 + s2))
    n = len(sub)
    if n < len(s1) + len(s2) + 2:
        raise ValueError("Too few complete observations for these variable sets.")
    X = sps.zscore(sub[s1].to_numpy(float), ddof=1)
    Y = sps.zscore(sub[s2].to_numpy(float), ddof=1)
    p, q = X.shape[1], Y.shape[1]
    Sxx = (X.T @ X) / (n - 1)
    Syy = (Y.T @ Y) / (n - 1)
    Sxy = (X.T @ Y) / (n - 1)
    M = np.linalg.solve(Sxx, Sxy) @ np.linalg.solve(Syy, Sxy.T)
    eig = np.real(np.linalg.eigvals(M))
    r = np.sqrt(np.sort(eig)[::-1].clip(0, 1))

    rows = []
    for i, ri in enumerate(r):
        remaining = r[i:]
        lam = float(np.prod(1 - remaining**2))
        chi2 = -(n - 1 - (p + q + 1) / 2) * math.log(lam) if lam > 0 else np.inf
        dfree = (p - i) * (q - i)
        pval = sps.chi2.sf(chi2, dfree) if np.isfinite(chi2) else 0.0
        rows.append([str(i + 1), num(ri, ".4f"), num(ri**2, ".4f"), num(chi2, ".4f"), str(dfree),
                     format_p_value(pval)])

    blocks = [
        table(
            "Canonical correlations",
            [{"name": "#", "type": "str"}, {"name": "Canonical r", "type": "str"},
             {"name": "r² (shared variance)", "type": "str"},
             {"name": "Bartlett χ²", "type": "str"}, {"name": "df", "type": "str"},
             {"name": "p-value", "type": "str"}],
            rows,
            footnote=f"Set 1: {', '.join(s1)}  ·  Set 2: {', '.join(s2)}. "
                     "Each row tests that this and all smaller correlations are zero.",
        ),
    ]
    if len(r):
        strongest = float(r[0])
        blocks.append(info(f"First canonical correlation = {strongest:.3f} "
                           f"({strongest**2 * 100:.0f}% shared variance between the two sets)."))

    fig = go.Figure(go.Bar(x=[f"CC{i+1}" for i in range(len(r))], y=r,
                           marker_color="#4da3ff"))
    fig.update_layout(template="plotly_dark", height=340, yaxis_title="canonical r",
                      title="Canonical correlations")
    blocks.append(figure("Canonical correlations", fig))

    steps = [
        step(1, "Standardise both sets and form cross-covariances",
             subresult=f"p = {p}, q = {q}, n = {n}"),
        step(2, "Solve the canonical eigenvalue problem",
             r"\mathbf{S}_{xx}^{-1}\mathbf{S}_{xy}\mathbf{S}_{yy}^{-1}\mathbf{S}_{yx}"),
        step(3, "Canonical correlations",
             subresult=", ".join(f"CC{i+1} = {ri:.3f}" for i, ri in enumerate(r))),
        step(4, "Bartlett test for each pair",
             r"\chi^2 = -(n-1-\tfrac{p+q+1}{2})\ln\Lambda"),
    ]
    return result("canonical_correlation",
                  "Canonical Correlation — Set 1 vs Set 2", blocks, dataset_id, steps=steps)

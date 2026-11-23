"""Method-comparison regression tests (Passing-Bablok, Deming, Lin's CCC).

Clinical laboratory medicine frequently compares a new measurement method
against a reference method. Bland-Altman describes *agreement*; these tests
describe the *relationship* (slope, intercept, concordance) and whether the
methods are interchangeable.

Pure functions `df, spec -> Result`, mirroring the agreement module style.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

import cancellation
from results import figure, info, result, step, success, table, ci

_SEED = 20261009


def _paired(df, col1, col2, min_n: int = 5):
    for col in (col1, col2):
        if col not in df.columns:
            raise ValueError(f"Column not found: {col}")
    sub = df[[col1, col2]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < min_n:
        raise ValueError(f"Need at least {min_n} paired observations.")
    return (sub[col1].to_numpy(dtype=float), sub[col2].to_numpy(dtype=float), len(sub))


def _pb_slopes(x, y):
    """All positive pairwise slopes S_ij = (y_j - y_i)/(x_j - x_i)."""
    slopes = []
    for i in range(len(x) - 1):
        dx = x[i + 1:] - x[i]
        dy = y[i + 1:] - y[i]
        mask = dx != 0
        if mask.any():
            slopes.extend((dy[mask] / dx[mask]).tolist())
    return np.asarray(slopes, dtype=float)


def _comparison_figure(x, y, label1, label2, slope, intercept, title):
    lo = float(min(x.min(), y.min()))
    hi = float(max(x.max(), y.max()))
    pad = 0.05 * (hi - lo) if hi > lo else 1.0
    grid = np.array([lo - pad, hi + pad])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observations",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8)))
    fig.add_trace(go.Scatter(x=grid, y=grid, mode="lines", name="Identity (y = x)",
                             line=dict(color="#9aa0b5", dash="dash")))
    fig.add_trace(go.Scatter(x=grid, y=intercept + slope * grid, mode="lines",
                             name=f"Fit: y = {intercept:.3f} + {slope:.3f}·x",
                             line=dict(color="#21c354")))
    fig.update_layout(template="plotly_dark", height=440,
                      xaxis_title=label1, yaxis_title=label2, title=title)
    return fig


# =========================
# Passing-Bablok
# =========================

def pb_fit(x, y, alpha: float = 0.05) -> dict:
    """Passing & Bablok (1983): the shifted median of the pairwise slopes and its rank CI.

    Slopes of exactly -1 are left out and the median is shifted by K, the number
    of slopes below -1, which makes the estimate symmetric in the two methods
    (b(y on x) = 1 / b(x on y)); a plain median (Theil-Sen) is not.
    """
    from scipy import stats as _st

    n = len(x)
    s = _pb_slopes(x, y)
    s = np.sort(s[~np.isclose(s, -1.0, rtol=0, atol=1e-12)])
    N = len(s)
    if N == 0:
        raise ValueError("All method-1 values are identical; slope is undefined.")
    K = int(np.sum(s < -1))
    if N % 2:
        slope = float(s[(N + 1) // 2 + K - 1])
    else:
        slope = float(0.5 * (s[N // 2 + K - 1] + s[N // 2 + K]))
    C = _st.norm.ppf(1 - alpha / 2) * np.sqrt(n * (n - 1) * (2 * n + 5) / 18)
    M1 = int(round((N - C) / 2))
    M2 = N - M1 + 1
    lo_i, hi_i = M1 + K - 1, M2 + K - 1
    s_lo = float(s[max(lo_i, 0)]) if 0 <= lo_i < N else float("nan")
    s_hi = float(s[hi_i]) if 0 <= hi_i < N else float("nan")
    intercept = float(np.median(y - slope * x))
    i_lo = float(np.median(y - s_hi * x)) if np.isfinite(s_hi) else float("nan")
    i_hi = float(np.median(y - s_lo * x)) if np.isfinite(s_lo) else float("nan")
    return {"slope": slope, "intercept": intercept, "slope_ci": (s_lo, s_hi), "intercept_ci": (i_lo, i_hi),
            "N": N, "K": K}


def pb_cusum(x, y, slope: float, intercept: float) -> dict:
    """Passing & Bablok's cusum test for linearity.

    Points above the line score sqrt(L/l), points below -sqrt(l/L) (l above, L
    below, points on the line left out), so the scores sum to zero with unit
    variance. Ordered along the line, their cumulative sum behaves like a
    Brownian bridge when the relation is linear, so max|cusum| / sqrt(l + L)
    follows the Kolmogorov distribution (5% critical value 1.36).
    """
    from scipy import stats as _st

    resid = y - (intercept + slope * x)
    above, below = resid > 0, resid < 0
    l, L = int(above.sum()), int(below.sum())
    if l == 0 or L == 0:
        return {"stat": float("nan"), "p": float("nan"), "n": l + L}
    score = np.where(above, np.sqrt(L / l), np.where(below, -np.sqrt(l / L), 0.0))
    keep = above | below
    order = np.argsort((y + x / slope - intercept)[keep] if slope != 0 else x[keep], kind="mergesort")
    cusum = np.cumsum(score[keep][order])
    h = float(np.max(np.abs(cusum)) / np.sqrt(l + L))
    return {"stat": h, "p": float(_st.kstwobign.sf(h)), "n": l + L, "cusum": cusum.tolist()}


def passing_bablok(df, dataset_id, col1, col2, alpha: float = 0.05,
                   n_boot: int = 1000, **_):
    x, y, n = _paired(df, col1, col2)
    fit = pb_fit(x, y, alpha)
    slope, intercept = fit["slope"], fit["intercept"]
    s_lo, s_hi = fit["slope_ci"]
    i_lo, i_hi = fit["intercept_ci"]
    lin = pb_cusum(x, y, slope, intercept)

    prop_bias = not (s_lo <= 1.0 <= s_hi)
    const_bias = not (i_lo <= 0.0 <= i_hi)

    blocks = [
        table(
            "Passing-Bablok Regression",
            [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": f"{(1 - alpha):.0%} CI", "type": "str"}],
            [
                ["Slope", slope, ci(s_lo, s_hi, ".4f")],
                ["Intercept", intercept, ci(i_lo, i_hi, ".4f")],
                ["Paired observations", float(n), "—"],
            ],
            footnote=(f"y = {col2} (test), x = {col1} (reference). Passing & Bablok (1983): shifted median of "
                      f"the {fit['N']} pairwise slopes (K = {fit['K']} below −1), with the paper's rank-based "
                      "confidence interval."),
        ),
        table(
            "Cusum Test for Linearity",
            [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "float", "format": ".4f"}],
            [["max|cusum| / √n", lin["stat"]], ["p", lin["p"]], ["Points off the line", float(lin["n"])]],
            footnote="A small p means the relation is not linear, and Passing–Bablok regression does not apply "
                     "(Passing & Bablok 1983)."),
    ]
    notes = []
    if prop_bias:
        notes.append("slope differs from 1 (proportional bias)")
    if const_bias:
        notes.append("intercept differs from 0 (constant bias)")
    if notes:
        blocks.append(info("Evidence of " + " and ".join(notes) + "."))
    else:
        blocks.append(success(
            "95% CIs include slope = 1 and intercept = 0 — no evidence of bias."))

    blocks.append(figure(
        "Passing-Bablok fit",
        _comparison_figure(x, y, col1, col2, slope, intercept, "Passing-Bablok fit")))

    steps = [
        step(1, "Model",
             rf"y = \beta_0 + \beta_1 x + \varepsilon \quad \text{{(robust, no normality assumption)}}"),
        step(2, "Pairwise slopes",
             rf"\beta_1 = \mathrm{{median}}_{{i<j}}\left(\frac{{y_j-y_i}}{{x_j-x_i}}\right) "
             rf"= {slope:.4f} \quad (x_i \neq x_j)"),
        step(3, "Intercept",
             rf"\beta_0 = \mathrm{{median}}_i\left(y_i - \beta_1 x_i\right) = {intercept:.4f}"),
        step(4, "Rank-based confidence interval",
             rf"\beta_1 \in [{s_lo:.4f},\, {s_hi:.4f}], \quad "
             rf"\beta_0 \in [{i_lo:.4f},\, {i_hi:.4f}]"),
        step(5, "Interpretation",
             subresult=("; ".join(notes) if notes
                        else "No systematic or proportional bias detected.")),
    ]
    return result("passing_bablok", "Passing-Bablok Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


# =========================
# Deming regression
# =========================

def deming_regression(df, dataset_id, col1, col2, lambda_ratio: float = 1.0,
                      alpha: float = 0.05, n_boot: int = 1000, **_):
    if lambda_ratio <= 0:
        raise ValueError("Error-variance ratio (λ) must be positive.")
    x, y, n = _paired(df, col1, col2)
    Sxx = float(np.var(x, ddof=1))
    Syy = float(np.var(y, ddof=1))
    Sxy = float(np.cov(x, y, ddof=1)[0, 1])
    if Sxy == 0.0:
        raise ValueError("Zero covariance; Deming slope is undefined.")

    def _fit(xv, yv):
        sxx = float(np.var(xv, ddof=1))
        syy = float(np.var(yv, ddof=1))
        sxy = float(np.cov(xv, yv, ddof=1)[0, 1])
        term = syy - lambda_ratio * sxx
        denom = 2 * sxy
        b = (term + np.sqrt(term ** 2 + 4 * lambda_ratio * sxy ** 2)) / denom
        a = float(np.mean(yv) - b * np.mean(xv))
        return b, a

    slope, intercept = _fit(x, y)

    # Jackknife standard errors (drop-one).
    jk_b = np.empty(n)
    jk_a = np.empty(n)
    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        jk_b[i], jk_a[i] = _fit(x[mask], y[mask])
    se_b = float(np.sqrt((n - 1) / n * np.sum((jk_b - jk_b.mean()) ** 2)))
    se_a = float(np.sqrt((n - 1) / n * np.sum((jk_a - jk_a.mean()) ** 2)))
    tcrit = float(_t_crit(n - 1, alpha))
    s_lo, s_hi = slope - tcrit * se_b, slope + tcrit * se_b
    i_lo, i_hi = intercept - tcrit * se_a, intercept + tcrit * se_a

    prop_bias = not (s_lo <= 1.0 <= s_hi)
    const_bias = not (i_lo <= 0.0 <= i_hi)

    blocks = [
        table(
            "Deming Regression",
            [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"},
             {"name": f"{(1 - alpha):.0%} CI", "type": "str"}],
            [
                ["Slope", slope, se_b, ci(s_lo, s_hi, ".4f")],
                ["Intercept", intercept, se_a, ci(i_lo, i_hi, ".4f")],
                ["Error-variance ratio λ", float(lambda_ratio), float("nan"), "—"],
            ],
            footnote=(f"Errors-in-variables fit; λ = error variance of {col2} / error variance of {col1} "
                      f"= {lambda_ratio} (1 when both methods are equally precise). "
                      "Jackknife standard errors."),
        ),
    ]
    notes = []
    if prop_bias:
        notes.append("slope differs from 1 (proportional bias)")
    if const_bias:
        notes.append("intercept differs from 0 (constant bias)")
    blocks.append(info("Evidence of " + " and ".join(notes) + ".") if notes
                  else success("CIs include slope = 1 and intercept = 0."))

    blocks.append(figure(
        "Deming fit",
        _comparison_figure(x, y, col1, col2, slope, intercept, "Deming fit")))

    steps = [
        step(1, "Model",
             rf"y_i = \beta_0 + \beta_1 x_i + \varepsilon_i, \quad "
             rf"\lambda = \frac{{\sigma^2_{{\varepsilon,y}}}}{{\sigma^2_{{\varepsilon,x}}}} = {lambda_ratio}"),
        step(2, "Slope",
             rf"\beta_1 = \frac{{(S_{{yy}} - \lambda S_{{xx}}) + "
             rf"\sqrt{{(S_{{yy}} - \lambda S_{{xx}})^2 + 4\lambda S_{{xy}}^2}}}}{{2 S_{{xy}}}} "
             rf"= {slope:.4f}"),
        step(3, "Intercept",
             rf"\beta_0 = \bar{{y}} - \beta_1 \bar{{x}} = {intercept:.4f}"),
        step(4, "Jackknife standard errors",
             rf"SE(\beta_1) = {se_b:.4f}, \quad SE(\beta_0) = {se_a:.4f}"),
        step(5, "Interpretation",
             subresult=("; ".join(notes) if notes
                        else "No systematic or proportional bias detected.")),
    ]
    return result("deming_regression", "Deming Regression", blocks,
                  dataset_id=dataset_id, steps=steps)


def _t_crit(df, alpha):
    from scipy import stats as sps
    return sps.t.ppf(1 - alpha / 2, df)


# =========================
# Lin's concordance correlation
# =========================

def lins_concordance(df, dataset_id, col1, col2, alpha: float = 0.05,
                     n_boot: int = 1000, **_):
    x, y, n = _paired(df, col1, col2)

    def _ccc(xv, yv):
        mx, my = float(np.mean(xv)), float(np.mean(yv))
        sxx = float(np.mean((xv - mx) ** 2))
        syy = float(np.mean((yv - my) ** 2))
        sxy = float(np.mean((xv - mx) * (yv - my)))
        denom = sxx + syy + (mx - my) ** 2
        rc = 2 * sxy / denom if denom > 0 else float("nan")
        r = sxy / np.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float("nan")
        cb = rc / r if r not in (0.0,) and np.isfinite(r) and r != 0 else float("nan")
        return rc, r, cb

    rc, r, cb = _ccc(x, y)
    rng = np.random.default_rng(_SEED)
    boot = np.empty(n_boot)
    for b in cancellation.checked(range(n_boot)):
        idx = rng.integers(0, n, n)
        boot[b] = _ccc(x[idx], y[idx])[0]
    lo_p, hi_p = 100 * alpha / 2, 100 * (1 - alpha / 2)
    rc_lo, rc_hi = float(np.percentile(boot, lo_p)), float(np.percentile(boot, hi_p))

    strength = ("poor" if rc < 0.5 else "moderate" if rc < 0.7
                else "substantial" if rc < 0.9 else "excellent")

    blocks = [
        table(
            "Lin's Concordance Correlation",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "float", "format": ".4f"}],
            [
                ["Concordance r_c", rc],
                ["Pearson r", r],
                ["Bias correction C_b", cb],
            ],
            footnote=(f"r_c = r · C_b; 95% bootstrap CI for r_c: "
                      f"[{rc_lo:.4f}, {rc_hi:.4f}]. n = {n}."),
        ),
        info(f"Concordance is {strength} (r_c = {rc:.3f})."),
    ]

    lo = float(min(x.min(), y.min()))
    hi = float(max(x.max(), y.max()))
    grid = np.array([lo, hi])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Observations",
                             marker=dict(color="rgba(100,150,255,0.7)", size=8)))
    fig.add_trace(go.Scatter(x=grid, y=grid, mode="lines", name="Identity (y = x)",
                             line=dict(color="#21c354", dash="dash")))
    fig.update_layout(template="plotly_dark", height=440,
                      xaxis_title=col1, yaxis_title=col2,
                      title="Concordance with the identity line")
    blocks.append(figure("Concordance plot", fig))

    steps = [
        step(1, "Concordance correlation coefficient",
             rf"\rho_c = \frac{{2 S_{{xy}}}}{{S_{{xx}} + S_{{yy}} + (\bar{{x}}-\bar{{y}})^2}} "
             rf"= {rc:.4f}"),
        step(2, "Decomposition",
             rf"\rho_c = r \cdot C_b = {r:.4f} \times {cb:.4f}"),
        step(3, "Bootstrap confidence interval",
             rf"\rho_c \in [{rc_lo:.4f},\, {rc_hi:.4f}]"),
        step(4, "Interpretation",
             subresult=f"Concordance with the reference method is {strength}."),
    ]
    return result("lins_concordance", "Lin's Concordance Correlation", blocks,
                  dataset_id=dataset_id, steps=steps)

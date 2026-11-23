"""Method comparison report (CLSI EP09): one analysis, every view a reviewer expects.

* Bland-Altman limits of agreement on the absolute, percentage (difference /
  mean) or ratio (log) scale, with exact CIs for the bias and approximate CIs
  for the limits (Bland & Altman 1999).
* With several measurement pairs per subject, Bland & Altman's (2007) limits for
  repeated measurements where the true value varies: the variance of a single
  difference is the between-subject plus the within-subject component, from a
  one-way ANOVA of the differences on subject.
* Passing-Bablok regression with its cusum linearity test (tests/method_compare.py).
* Deming regression, optionally weighted for a constant CV (Linnet 1990): weights
  1 / ((X + Y) / 2)^2 at the estimated true values, iterated; jackknife CIs.
* The mountain plot (Krouwer & Monti 1995): the folded empirical distribution of
  the differences.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

from results import ci, error_result, figure, info, result, step, table
from tests.method_compare import pb_cusum, pb_fit


def deming(x, y, lam: float = 1.0, weighted: bool = False, max_iter: int = 50) -> tuple[float, float]:
    """(Weighted) Deming slope and intercept; lam = error variance of y / error variance of x."""
    w = np.ones_like(x) if not weighted else 1.0 / np.maximum(((x + y) / 2) ** 2, 1e-300)
    b = a = 0.0
    for _ in range(max_iter if weighted else 1):
        sw = w.sum()
        xm, ym = (w * x).sum() / sw, (w * y).sum() / sw
        u = (w * (x - xm) ** 2).sum()
        q = (w * (y - ym) ** 2).sum()
        p = (w * (x - xm) * (y - ym)).sum()
        if p == 0:
            raise ValueError("zero covariance: the Deming slope is undefined")
        b_new = ((q - lam * u) + math.sqrt((q - lam * u) ** 2 + 4 * lam * p ** 2)) / (2 * p)
        a = ym - b_new * xm
        if weighted:
            X = x + b_new * (y - a - b_new * x) / (lam + b_new ** 2)
            Y = a + b_new * X
            w = 1.0 / np.maximum(((X + Y) / 2) ** 2, 1e-300)
            if abs(b_new - b) < 1e-12 * max(1.0, abs(b_new)):
                b = b_new
                break
        b = b_new
    return float(b), float(a)


def jackknife(x, y, fn) -> tuple[np.ndarray, np.ndarray]:
    n = len(x)
    full = np.array(fn(x, y))
    reps = np.array([fn(np.delete(x, i), np.delete(y, i)) for i in range(n)])
    se = np.sqrt((n - 1) / n * ((reps - reps.mean(axis=0)) ** 2).sum(axis=0))
    return full, se


def ba_repeated(d: np.ndarray, subject: np.ndarray) -> dict:
    """Bland & Altman (2007): variance of one difference when each subject has several pairs."""
    groups = [d[subject == s] for s in pd.unique(subject)]
    k = len(groups)
    m = np.array([len(g) for g in groups], dtype=float)
    N = m.sum()
    grand = d.mean()
    ss_b = sum(len(g) * (g.mean() - grand) ** 2 for g in groups)
    ss_w = sum(((g - g.mean()) ** 2).sum() for g in groups)
    ms_b = ss_b / (k - 1)
    ms_w = ss_w / (N - k)
    divisor = (N ** 2 - (m ** 2).sum()) / ((k - 1) * N)
    s2_between = max((ms_b - ms_w) / divisor, 0.0)
    return {"mean": float(grand), "s2_between": float(s2_between), "s2_within": float(ms_w),
            "sd": float(math.sqrt(s2_between + ms_w)), "subjects": k, "pairs": int(N)}


def _mountain(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ds = np.sort(d)
    n = len(ds)
    pct = 100 * (np.arange(1, n + 1) - 0.5) / n
    return ds, np.where(pct <= 50, pct, 100 - pct)


def method_comparison(df, dataset_id, col1=None, col2=None, subject=None, scale="absolute", lambda_ratio=1.0,
                      weighted=False, alpha=0.05, **_) -> dict:
    cols = [c for c in (col1, col2, subject) if c]
    if not col1 or not col2:
        return error_result("method_comparison", "Choose the reference method and the test method.")
    for c in cols:
        if c not in df.columns:
            raise KeyError(f"Column not found: {c}")
    sub = df[cols].dropna()
    x = pd.to_numeric(sub[col1], errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(sub[col2], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    subj = sub[subject].to_numpy()[ok] if subject else None
    n = len(x)
    if n < 10:
        return error_result("method_comparison", "At least 10 pairs are needed (CLSI EP09 recommends 40 or more).")
    z = stats.norm.ppf(1 - alpha / 2)
    level = f"{100 * (1 - alpha):g}%"

    if scale == "percent":
        d = 100 * (y - x) / ((x + y) / 2)
        what = f"100 × ({col2} − {col1}) / mean"
    elif scale == "ratio":
        if np.any(x <= 0) or np.any(y <= 0):
            return error_result("method_comparison", "The ratio scale needs positive values.")
        d = np.log(y / x)
        what = f"log({col2} / {col1})"
    else:
        d = y - x
        what = f"{col2} − {col1}"
    blocks: list[dict] = []
    if subj is not None:
        rep = ba_repeated(d, subj)
        bias, sd = rep["mean"], rep["sd"]
        se_bias = math.sqrt(rep["s2_between"] / rep["subjects"] + rep["s2_within"] / rep["pairs"])
        df_t = rep["subjects"] - 1
        note = (f"Repeated measurements: {rep['pairs']} pairs from {rep['subjects']} subjects; the SD of a single "
                f"difference combines between-subject ({math.sqrt(rep['s2_between']):.4g}) and within-subject "
                f"({math.sqrt(rep['s2_within']):.4g}) components (Bland & Altman 2007).")
    else:
        bias, sd = float(d.mean()), float(d.std(ddof=1))
        se_bias = sd / math.sqrt(n)
        df_t = n - 1
        note = ""
    t = stats.t.ppf(1 - alpha / 2, df_t)
    lo, hi = bias - z * sd, bias + z * sd
    se_lim = sd * math.sqrt(1 / n + z ** 2 / (2 * (n - 1)))
    raw = [("Bias (mean difference)", bias, bias - t * se_bias, bias + t * se_bias),
           ("Lower limit of agreement", lo, lo - t * se_lim, lo + t * se_lim),
           ("Upper limit of agreement", hi, hi - t * se_lim, hi + t * se_lim)]
    back = math.exp if scale == "ratio" else (lambda v: v)
    rows = [[name, back(v), ci(back(l_), back(h_), ".4g")] for name, v, l_, h_ in raw]
    if scale == "ratio":
        what += " (back-transformed: ratios)"
    blocks.append(table(f"Bland–Altman Agreement ({scale})",
                        [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "float", "format": ".5g"},
                         {"name": f"{level} CI", "type": "str"}], rows,
                        footnote=f"Differences: {what}. Limits: bias ± {z:.2f} SD. {note}".strip()))

    pb = pb_fit(x, y, alpha)
    lin = pb_cusum(x, y, pb["slope"], pb["intercept"])
    lam = float(lambda_ratio)
    (b_d, a_d), (se_b, se_a) = jackknife(x, y, lambda xx, yy: deming(xx, yy, lam, bool(weighted)))
    tj = stats.t.ppf(1 - alpha / 2, n - 1)
    blocks.append(table(
        "Regression",
        [{"name": "Method", "type": "str"}, {"name": "Slope", "type": "float", "format": ".4f"},
         {"name": f"{level} CI (slope)", "type": "str"}, {"name": "Intercept", "type": "float", "format": ".4f"},
         {"name": f"{level} CI (intercept)", "type": "str"}],
        [["Passing–Bablok", pb["slope"], ci(*pb["slope_ci"], ".4f"), pb["intercept"], ci(*pb["intercept_ci"], ".4f")],
         [("Weighted Deming" if weighted else "Deming"), b_d, ci(b_d - tj * se_b, b_d + tj * se_b, ".4f"), a_d,
          ci(a_d - tj * se_a, a_d + tj * se_a, ".4f")]],
        footnote=(f"A slope CI that excludes 1 shows proportional bias; an intercept CI that excludes 0, constant bias. "
                  f"Passing–Bablok linearity (cusum): p = {lin['p']:.3g}. Deming λ = {lam:g} (error variance of "
                  f"{col2} / of {col1}); jackknife CIs" + ("; weights for a constant CV (Linnet 1990)." if weighted else "."))))

    fig = go.Figure()
    mean_xy = (x + y) / 2
    fig.add_trace(go.Scatter(x=mean_xy, y=d, mode="markers", name="Pairs", marker=dict(size=7, opacity=0.7)))
    for v, nm, dash in ((bias, "Bias", "solid"), (lo, "Lower LoA", "dash"), (hi, "Upper LoA", "dash")):
        fig.add_hline(y=v, line=dict(dash=dash), annotation_text=nm)
    fig.update_layout(template="plotly_dark", height=400, title="Bland–Altman plot",
                      xaxis_title=f"Mean of {col1} and {col2}", yaxis_title=what)
    blocks.append(figure("Bland–Altman plot", fig))
    ds, folded = _mountain(y - x)
    fig2 = go.Figure(go.Scatter(x=ds, y=folded, mode="lines", name="Folded percentile"))
    fig2.add_vline(x=0, line=dict(dash="dot"))
    fig2.update_layout(template="plotly_dark", height=360, title="Mountain plot", xaxis_title=f"{col2} − {col1}",
                       yaxis_title="Folded cumulative percentile")
    blocks.append(figure("Mountain plot", fig2))
    blocks.append(info("CLSI EP09: compare at least 40 samples spanning the measuring range; judge the bias at the "
                       "medical decision levels against the allowable error, not just its significance."))
    steps = [step(1, "Differences and limits", r"\bar d \pm 1.96\, s_d"),
             step(2, "Repeated pairs (Bland & Altman 2007)", r"s_d^2 = s^2_{between} + s^2_{within}"),
             step(3, "Passing–Bablok", r"b = \text{shifted median of } S_{ij}, \ S_{ij} \ne -1"),
             step(4, "Deming", r"b = \frac{(q - \lambda u) + \sqrt{(q - \lambda u)^2 + 4 \lambda p^2}}{2p}")]
    return result("method_comparison", "Method Comparison Report", blocks, dataset_id=dataset_id, steps=steps)

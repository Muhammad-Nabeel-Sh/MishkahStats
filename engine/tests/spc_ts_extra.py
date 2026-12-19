"""SPC and time-series depth (COMPETITIVE_AUDIT items 6-7, Phase 4).

* ``spectral_analysis``: periodogram (raw or Daniell-smoothed) with Fisher's g
  test for a hidden periodicity.
* ``cross_correlation``: the cross-correlation function of two series and
  Granger causality F-tests in both directions.
* ``tolerance_interval``: normal (exact two-sided, exact one-sided) and
  distribution-free tolerance intervals.
* ``quality_short_run``: the short-run Z-MR chart for several parts on one
  process.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import integrate, optimize
from scipy import stats as sps

from quality_methods import D4, control_chart_figure, d2, detect_runs
from results import figure, format_p_value, info, num, result, step, success, table, warning
from tests.timeseries import _series


# ── spectral analysis ────────────────────────────────────────────────────────
def periodogram(y, detrend="linear"):
    """Raw periodogram I(f_k) = |Σ x_t e^{-2πi f_k t}|² / n at the Fourier
    frequencies f_k = k/n, 0 < f_k <= 1/2 (cycles per observation)."""
    y = np.asarray(y, float)
    n = len(y)
    t = np.arange(n)
    if detrend == "linear":
        b = np.polyfit(t, y, 1)
        x = y - np.polyval(b, t)
    elif detrend == "mean":
        x = y - y.mean()
    else:
        x = y.copy()
    spec = np.abs(np.fft.rfft(x)) ** 2 / n
    freq = np.fft.rfftfreq(n)
    return freq[1:], spec[1:]


def fisher_g(freq, spec, n):
    """Fisher's (1929) exact test of white noise against one hidden periodicity.
    Uses the m = floor((n - 1) / 2) Fourier frequencies strictly below 1/2."""
    m = (n - 1) // 2
    I = np.asarray(spec[:m], float)
    g = float(I.max() / I.sum())
    top = int(np.argmax(I))
    p = 0.0
    for j in range(1, int(math.floor(1.0 / g)) + 1):
        p += (-1) ** (j - 1) * math.comb(m, j) * (1.0 - j * g) ** (m - 1)
    return g, min(max(p, 0.0), 1.0), float(freq[top]), m


def daniell(spec, m):
    """Simple Daniell smoother of half-width m (2m + 1 equal weights), circular,
    as R's kernapply(kernel('daniell', m), circular = TRUE)."""
    if m <= 0:
        return np.asarray(spec, float)
    w = np.ones(2 * m + 1) / (2 * m + 1)
    s = np.asarray(spec, float)
    padded = np.concatenate([s[-m:], s, s[:m]])
    return np.convolve(padded, w, mode="valid")


def spectral_analysis(df, dataset_id, value, time_col=None, detrend="linear", smooth=0,
                      alpha=0.05, **_):
    y, _t = _series(df, value, time_col)
    n = len(y)
    freq, raw = periodogram(y, detrend)
    g, p, f_peak, m = fisher_g(freq, raw, n)
    smooth = int(max(0, smooth or 0))
    est = daniell(raw, smooth) if smooth else raw
    dof = 2.0 * (2 * smooth + 1)
    lo = est * dof / sps.chi2.ppf(1 - alpha / 2, dof)
    hi = est * dof / sps.chi2.ppf(alpha / 2, dof)

    order = np.argsort(est)[::-1][:5]
    rows = [[num(freq[i], ".4f"), num(1 / freq[i], ".2f"), num(est[i], ".4g"),
             f"{num(lo[i], '.4g')} to {num(hi[i], '.4g')}"] for i in order]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=freq, y=hi, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=freq, y=lo, mode="lines", line=dict(width=0), fill="tonexty",
                             fillcolor="rgba(77,163,255,0.18)", name=f"{1 - alpha:.0%} CI"))
    fig.add_trace(go.Scatter(x=freq, y=est, mode="lines", name="Spectrum", line=dict(color="#4da3ff"),
                             customdata=1 / freq, hovertemplate="f = %{x:.4f}<br>period = %{customdata:.2f}"
                             "<br>I = %{y:.4g}<extra></extra>"))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Frequency (cycles per observation)",
                      yaxis_title="Spectral density", yaxis_type="log",
                      title="Periodogram" + (f" (Daniell, m = {smooth})" if smooth else " (raw)"))

    verdict = (f"A periodic component at frequency {f_peak:.4f} (period ≈ {1 / f_peak:.2f} observations) "
               f"stands out from white noise (Fisher's g = {g:.4f}, {format_p_value(p)})."
               if p < alpha else
               f"No single frequency stands out from white noise (Fisher's g = {g:.4f}, {format_p_value(p)}).")
    blocks = [
        (success if p < alpha else info)(verdict),
        table("Largest spectral peaks", [
            {"name": "Frequency", "type": "str"}, {"name": "Period", "type": "str"},
            {"name": "Spectral density", "type": "str"}, {"name": f"{1 - alpha:.0%} CI", "type": "str"}],
            rows, footnote=(f"n = {n}; {'linear trend' if detrend == 'linear' else 'mean' if detrend == 'mean' else 'nothing'} "
                            f"removed before the transform. CI from the χ² distribution with {dof:.0f} df.")),
        table("Fisher's test for a hidden periodicity", [
            {"name": "g", "type": "float", "format": ".4f"}, {"name": "Frequencies (m)", "type": "int"},
            {"name": "Peak frequency", "type": "float", "format": ".4f"}, {"name": "p", "type": "str"}],
            [[g, m, f_peak, format_p_value(p)]],
            footnote="g = largest periodogram ordinate / sum of the m ordinates below the Nyquist frequency; "
                     "exact p-value (Fisher 1929)."),
        figure("Periodogram", fig),
    ]
    steps = [
        step(1, "Remove the trend", subresult=f"detrend = {detrend}"),
        step(2, "Periodogram at the Fourier frequencies",
             r"I(f_k) = \frac{1}{n}\left|\sum_{t} x_t e^{-2\pi i f_k t}\right|^2,\ f_k = k/n"),
        step(3, "Fisher's g", rf"g = \max I(f_k) / \sum_{{k=1}}^{{m}} I(f_k) = {g:.4f}",
             subresult=f"p = {p:.4g}"),
    ]
    if smooth:
        steps.append(step(4, "Smooth with a Daniell kernel", subresult=f"2m + 1 = {2 * smooth + 1} equal weights; "
                                                                      f"{dof:.0f} df for the CI"))
    return result("spectral_analysis", f"Spectral Analysis — {value}", blocks, dataset_id, steps=steps)


# ── cross-correlation and Granger causality ──────────────────────────────────
def ccf(x, y, max_lag):
    """r(k) = corr(x_t, y_{t+k}) with the usual 1/n autocovariance estimator; k > 0 means x leads y."""
    x = np.asarray(x, float) - np.mean(x)
    y = np.asarray(y, float) - np.mean(y)
    n = len(x)
    denom = n * np.std(x) * np.std(y)
    out = {}
    for k in range(-max_lag, max_lag + 1):
        if k >= 0:
            out[k] = float(np.sum(x[: n - k] * y[k:]) / denom)
        else:
            out[k] = float(np.sum(x[-k:] * y[: n + k]) / denom)
    return out


def granger_f(cause, effect, lags):
    """F-test that lags 1..p of ``cause`` add to an AR(p) model of ``effect`` (OLS with a constant)."""
    cause = np.asarray(cause, float)
    effect = np.asarray(effect, float)
    n = len(effect)
    yv = effect[lags:]
    own = np.column_stack([effect[lags - j: n - j] for j in range(1, lags + 1)])
    other = np.column_stack([cause[lags - j: n - j] for j in range(1, lags + 1)])
    ones = np.ones((len(yv), 1))
    xr = np.hstack([ones, own])
    xu = np.hstack([ones, own, other])
    rss_r = float(np.sum((yv - xr @ np.linalg.lstsq(xr, yv, rcond=None)[0]) ** 2))
    rss_u = float(np.sum((yv - xu @ np.linalg.lstsq(xu, yv, rcond=None)[0]) ** 2))
    df2 = len(yv) - xu.shape[1]
    F = ((rss_r - rss_u) / lags) / (rss_u / df2)
    return F, lags, df2, float(sps.f.sf(F, lags, df2))


def cross_correlation(df, dataset_id, x, y, time_col=None, max_lag=10, granger_lags=2, alpha=0.05, **_):
    for c in (x, y):
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    cols = [x, y] + ([time_col] if time_col and time_col in df.columns else [])
    sub = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    if time_col and time_col in sub.columns:
        sub = sub.sort_values(time_col)
    xs, ys = sub[x].to_numpy(float), sub[y].to_numpy(float)
    n = len(xs)
    if n < 12:
        raise ValueError("Need at least 12 paired observations.")
    max_lag = int(min(max(1, max_lag), n // 3))
    r = ccf(xs, ys, max_lag)
    bound = sps.norm.ppf(1 - alpha / 2) / math.sqrt(n)
    lags = list(r)
    best = max(lags, key=lambda k: abs(r[k]))

    fig = go.Figure()
    fig.add_trace(go.Bar(x=lags, y=[r[k] for k in lags], marker_color=[
        "#e45756" if abs(r[k]) > bound else "#4da3ff" for k in lags], name="CCF"))
    for b in (bound, -bound):
        fig.add_hline(y=b, line_dash="dot", line_color="#aaa")
    fig.update_layout(template="plotly_dark", height=360, xaxis_title=f"Lag k ({x} at t, {y} at t + k)",
                      yaxis_title="Cross-correlation", title=f"Cross-correlation of {x} and {y}")

    blocks = [
        info(f"The strongest cross-correlation is r = {r[best]:.3f} at lag {best} "
             + ("(" + (f"{x} leads {y} by {best}" if best > 0 else f"{y} leads {x} by {-best}" if best < 0
                       else "same time") + "). ")
             + ("It lies outside the ±{:.3f} white-noise band.".format(bound) if abs(r[best]) > bound
                else "No lag lies outside the white-noise band.")),
        figure("Cross-correlation", fig),
        table("Cross-correlation by lag", [
            {"name": "Lag", "type": "int"}, {"name": "r", "type": "float", "format": ".4f"},
            {"name": "Outside band", "type": "str"}],
            [[k, r[k], "yes" if abs(r[k]) > bound else ""] for k in lags],
            footnote=f"Band ±z/√n = ±{bound:.4f}, valid when at least one series is white noise. "
                     "Autocorrelated series inflate cross-correlations: prewhiten or difference them first."),
    ]
    gl = int(max(1, min(granger_lags, (n - 2) // 4)))
    rows = []
    for cause, effect, cn, en in ((xs, ys, x, y), (ys, xs, y, x)):
        F, d1, d2_, p = granger_f(cause, effect, gl)
        rows.append([f"{cn} → {en}", F, d1, d2_, format_p_value(p)])
    blocks.append(table(f"Granger causality (lags = {gl})", [
        {"name": "Direction", "type": "str"}, {"name": "F", "type": "float", "format": ".3f"},
        {"name": "df1", "type": "int"}, {"name": "df2", "type": "int"}, {"name": "p", "type": "str"}],
        rows, footnote="H₀: the lags of the first series add nothing to an autoregression of the second. "
                       "Assumes both series are stationary (check with ADF or KPSS); "
                       "'Granger-causes' means 'helps predict', not causation."))
    steps = [
        step(1, "Cross-correlation", r"r_{xy}(k) = \frac{\sum_t (x_t-\bar x)(y_{t+k}-\bar y)}{n\, s_x s_y}"),
        step(2, "White-noise band", rf"\pm z_{{1-\alpha/2}}/\sqrt{{n}} = \pm {bound:.4f}"),
        step(3, "Granger F-test", r"F = \frac{(RSS_r - RSS_u)/p}{RSS_u/(n - 2p - 1 - p)}",
             subresult=f"p = {gl} lags"),
    ]
    return result("cross_correlation", f"Cross-Correlation — {x} and {y}", blocks, dataset_id, steps=steps)


# ── tolerance intervals ──────────────────────────────────────────────────────
def k_one_sided(n, coverage, confidence):
    """Exact one-sided normal tolerance factor via the noncentral t."""
    delta = sps.norm.ppf(coverage) * math.sqrt(n)
    return float(sps.nct.ppf(confidence, n - 1, delta) / math.sqrt(n))


def k_two_sided_howe(n, coverage, confidence):
    z = sps.norm.ppf((1 + coverage) / 2)
    return float(math.sqrt((n - 1) * (1 + 1 / n) * z ** 2 / sps.chi2.ppf(1 - confidence, n - 1)))


def k_two_sided_exact(n, coverage, confidence):
    """Exact two-sided factor (Odeh & Owen): the confidence that x̄ ± k s covers
    ``coverage`` of the population, integrated over the distribution of x̄."""
    nu = n - 1

    def r_of(xv):
        return optimize.brentq(lambda r: sps.norm.cdf(xv + r) - sps.norm.cdf(xv - r) - coverage, 0, 40)

    def conf(k):
        f = lambda xv: (sps.chi2.sf(nu * r_of(xv) ** 2 / k ** 2, nu)
                        * math.exp(-n * xv ** 2 / 2))
        val, _ = integrate.quad(f, 0, 10 / math.sqrt(n), limit=200)
        return math.sqrt(2 * n / math.pi) * val

    k0 = k_two_sided_howe(n, coverage, confidence)
    return float(optimize.brentq(lambda k: conf(k) - confidence, k0 * 0.8, k0 * 1.25))


def nonparametric_confidence(n, m, coverage, sides):
    """Confidence that the order-statistic interval covers ``coverage``: two-sided
    (X_(m), X_(n-m+1)) or one-sided X_(m) / X_(n-m+1)."""
    trimmed = 2 * m if sides == "two" else m
    if trimmed >= n:
        return 0.0
    return float(1 - sps.beta.cdf(coverage, n - trimmed + 1, trimmed))


def tolerance_interval(df, dataset_id, measure, coverage=0.95, confidence=0.95, sides="two",
                       method="normal", alpha=0.05, **_):
    if measure not in df.columns:
        raise ValueError(f"Column not found: {measure}")
    x = pd.to_numeric(df[measure], errors="coerce").dropna().to_numpy(float)
    n = len(x)
    if n < 3:
        raise ValueError("Need at least 3 observations.")
    coverage, confidence = float(coverage), float(confidence)
    if not (0 < coverage < 1 and 0 < confidence < 1):
        raise ValueError("Coverage and confidence must be between 0 and 1.")
    mean, sd = float(x.mean()), float(x.std(ddof=1))
    blocks = []
    steps = []
    label = f"{coverage:.0%} coverage, {confidence:.0%} confidence"
    if method == "normal":
        if sides == "two":
            k = k_two_sided_exact(n, coverage, confidence)
            kh = k_two_sided_howe(n, coverage, confidence)
            lo, hi = mean - k * sd, mean + k * sd
            note = f"Exact factor (Odeh & Owen); Howe's approximation gives k = {kh:.4f}."
            steps.append(step(2, "Exact two-sided factor",
                              r"\sqrt{\tfrac{2n}{\pi}}\int_0^\infty P\!\left(\chi^2_{n-1} > \tfrac{(n-1)r^2(z)}{k^2}\right)"
                              r"e^{-nz^2/2}\,dz = \gamma", subresult=f"k = {k:.4f}"))
        else:
            k = k_one_sided(n, coverage, confidence)
            lo, hi = (mean - k * sd, math.inf) if sides == "lower" else (-math.inf, mean + k * sd)
            note = "Exact factor from the noncentral t distribution."
            steps.append(step(2, "Exact one-sided factor",
                              r"k = t'_{\gamma;\,n-1,\ \delta = z_p\sqrt{n}} / \sqrt{n}", subresult=f"k = {k:.4f}"))
        steps.insert(0, step(1, "Sample mean and SD", subresult=f"x̄ = {mean:.4f}, s = {sd:.4f}, n = {n}"))
        steps.append(step(3, "Limits", r"\bar x \pm k s"))
        sw = sps.shapiro(x) if 3 <= n <= 5000 else None
        rows = [["Normal", label, num(k, ".4f"), num(lo, ".4f") if math.isfinite(lo) else "—",
                 num(hi, ".4f") if math.isfinite(hi) else "—"]]
        blocks.append(table("Tolerance interval", [
            {"name": "Method", "type": "str"}, {"name": "Target", "type": "str"}, {"name": "k", "type": "str"},
            {"name": "Lower", "type": "str"}, {"name": "Upper", "type": "str"}], rows,
            footnote=f"n = {n}, x̄ = {mean:.4f}, s = {sd:.4f}. {note}"))
        if sw is not None and sw.pvalue < alpha:
            blocks.append(warning(f"The data do not look normal (Shapiro–Wilk {format_p_value(sw.pvalue)}). "
                                  "Normal tolerance limits are sensitive to the tails: consider the "
                                  "distribution-free method or a transformation."))
    else:
        xs = np.sort(x)
        best = 0
        for m in range(1, n):
            if nonparametric_confidence(n, m, coverage, sides) >= confidence:
                best = m
            else:
                break
        m = max(best, 1)
        achieved = nonparametric_confidence(n, m, coverage, sides)
        lo = xs[m - 1] if sides in ("two", "lower") else -math.inf
        hi = xs[n - m] if sides in ("two", "upper") else math.inf
        rows = [["Distribution-free", label, f"m = {m}", num(lo, ".4f") if math.isfinite(lo) else "—",
                 num(hi, ".4f") if math.isfinite(hi) else "—", num(achieved, ".4f")]]
        blocks.append(table("Tolerance interval", [
            {"name": "Method", "type": "str"}, {"name": "Target", "type": "str"},
            {"name": "Order statistic", "type": "str"}, {"name": "Lower", "type": "str"},
            {"name": "Upper", "type": "str"}, {"name": "Achieved confidence", "type": "str"}], rows,
            footnote=("Limits are the m-th smallest and/or largest observations; the coverage of such an "
                      "interval follows a beta distribution (Wilks 1941), whatever the population.")))
        if best == 0:
            need = next(nn for nn in range(n, 100000) if nonparametric_confidence(nn, 1, coverage, sides) >= confidence)
            blocks.append(warning(f"With n = {n} even the sample extremes reach only {achieved:.1%} confidence. "
                                  f"At least n = {need} observations are needed for {label}."))
        steps = [step(1, "Sort the data", subresult=f"n = {n}"),
                 step(2, "Coverage of an order-statistic interval",
                      r"P(\text{coverage} \ge p) = 1 - I_p(n - r + 1,\ r)",
                      subresult=f"r = {2 * m if sides == 'two' else m} trimmed, confidence = {achieved:.4f}")]
    text = (f"With {confidence:.0%} confidence, at least {coverage:.0%} of the population lies "
            + (f"between {lo:.4f} and {hi:.4f}." if sides == "two" else
               f"above {lo:.4f}." if sides == "lower" else f"below {hi:.4f}."))
    blocks.insert(0, success(text))
    return result("tolerance_interval", f"Tolerance Interval — {measure}", blocks, dataset_id, steps=steps)


# ── short-run SPC ────────────────────────────────────────────────────────────
def short_run_z(values, parts, sigma="by_part"):
    """Standardise each observation by its part's mean and sigma (MR̄/d₂ within the part,
    or pooled across parts). Returns z, the part means and the sigmas."""
    values = np.asarray(values, float)
    parts = np.asarray(parts, object)
    means, mrs = {}, {}
    for p in dict.fromkeys(parts):
        v = values[parts == p]
        if len(v) < 2:
            raise ValueError(f"Part '{p}' has fewer than 2 observations.")
        means[p] = float(v.mean())
        mrs[p] = np.abs(np.diff(v))
    if sigma == "pooled":
        pooled = float(np.concatenate(list(mrs.values())).mean() / d2[2])
        sig = {p: pooled for p in means}
    else:
        sig = {p: float(mrs[p].mean() / d2[2]) for p in means}
        if any(s <= 0 for s in sig.values()):
            raise ValueError("A part has no variation; use the pooled sigma.")
    z = np.array([(v - means[p]) / sig[p] for v, p in zip(values, parts)])
    return z, means, sig


def quality_short_run(df, dataset_id, measure, part, sigma="by_part", rules=None, alpha=0.05, **_):
    from tests.quality import _rules_from, _violation_table

    for c in (measure, part):
        if c not in df.columns:
            raise ValueError(f"Column not found: {c}")
    sub = df[[measure, part]].copy()
    sub[measure] = pd.to_numeric(sub[measure], errors="coerce")
    sub = sub.dropna()
    if len(sub) < 6:
        raise ValueError("Need at least 6 observations.")
    z, means, sig = short_run_z(sub[measure].to_numpy(float), sub[part].astype(str).to_numpy(object), sigma)
    mr = np.abs(np.diff(z))
    mrbar = float(mr.mean())
    viol = detect_runs(z, 1.0, 0.0, _rules_from(rules))
    blocks = [
        table("Part targets and sigmas", [
            {"name": "Part", "type": "str"}, {"name": "n", "type": "int"},
            {"name": "Mean (target)", "type": "float", "format": ".4f"},
            {"name": "σ̂", "type": "float", "format": ".4f"}],
            [[p, int((sub[part].astype(str) == p).sum()), means[p], sig[p]] for p in means],
            footnote=("σ̂ = MR̄/d₂ within each part." if sigma != "pooled"
                      else "σ̂ = MR̄/d₂ pooled over the moving ranges within parts (one process sigma).")),
        figure("Z chart", control_chart_figure(z, 0.0, 3.0, -3.0, title="Short-run Z chart", ylabel="Z",
                                               sigma=1.0, violations=viol, series_name="Z")),
        figure("MR chart", control_chart_figure(mr, mrbar, D4[2] * mrbar, 0.0, title="Moving range of Z",
                                                ylabel="MR(Z)", xlabel="Observation", series_name="MR")),
    ]
    blocks.append(warning(f"{len(viol)} run-rule violation(s) detected.") if viol
                  else success("Process appears in control across parts (no rule violations)."))
    vt = _violation_table(viol)
    if vt:
        blocks.append(vt)
    steps = [
        step(1, "Group observations by part", subresult=f"{len(means)} parts, {len(z)} observations"),
        step(2, "Standardise", r"Z_i = \frac{x_i - \bar x_{\text{part}}}{\hat\sigma_{\text{part}}},\quad "
                               r"\hat\sigma = \overline{MR}/d_2"),
        step(3, "Limits", r"Z: 0 \pm 3, \quad MR(Z): UCL = D_4\,\overline{MR}_Z",
             subresult=f"MR̄(Z) = {mrbar:.4f}"),
    ]
    return result("quality_short_run", "Short-Run Z-MR Chart", blocks, dataset_id, steps=steps)


# ── zone chart ───────────────────────────────────────────────────────────────
ZONE_SCORES = (1, 2, 4, 8)  # within 1σ, 1–2σ, 2–3σ, beyond 3σ (Jaroszewski 1992)


def zone_scores(x, center, sigma, scores=ZONE_SCORES):
    """Cumulative zone score of each point (signed by side); it restarts when a point
    falls on the other side of the centre line. A total of scores[-1] or more signals."""
    out, side_prev, cum = [], 0, 0
    for v in np.asarray(x, float):
        z = (v - center) / sigma
        side = 1 if z >= 0 else -1
        s = scores[min(int(abs(z)), 3)]
        cum = s if side != side_prev else cum + s
        side_prev = side
        out.append(cum * side)
    return np.array(out)


def quality_zone_chart(df, dataset_id, measure, subgroup=None, alpha=0.05, **_):
    from tests.quality import _subgroups

    def c4(m: int) -> float:
        # Unbiasing constant for s: c4 = sqrt(2/(m-1)) Γ(m/2) / Γ((m-1)/2).
        return math.sqrt(2 / (m - 1)) * math.exp(math.lgamma(m / 2) - math.lgamma((m - 1) / 2))

    if measure not in df.columns:
        raise ValueError(f"Column not found: {measure}")
    if subgroup and subgroup in df.columns:
        groups = _subgroups(df, measure, subgroup)
        x = np.array([g.mean() for g in groups])
        n = int(np.median([len(g) for g in groups]))
        sbar = float(np.mean([g.std(ddof=1) for g in groups]))
        sigma = sbar / c4(n) / math.sqrt(n)
        what = f"subgroup means (n = {n}; σ of the mean = s̄/c₄/√n)"
    else:
        x = pd.to_numeric(df[measure], errors="coerce").dropna().to_numpy(float)
        if len(x) < 5:
            raise ValueError("Need at least 5 observations.")
        sigma = float(np.abs(np.diff(x)).mean() / d2[2])
        what = "individual values (σ = MR̄/d₂)"
    center = float(x.mean())
    cum = zone_scores(x, center, sigma)
    signals = [i + 1 for i, c in enumerate(cum) if abs(c) >= ZONE_SCORES[-1]]
    fig = go.Figure()
    for k, col in zip((1, 2, 3), ("rgba(33,195,84,0.10)", "rgba(245,158,11,0.10)", "rgba(228,87,86,0.12)")):
        for sgn in (1, -1):
            a, b = center + sgn * (k - 1) * sigma, center + sgn * k * sigma
            fig.add_hrect(y0=min(a, b), y1=max(a, b), fillcolor=col, line_width=0)
    fig.add_trace(go.Scatter(x=np.arange(1, len(x) + 1), y=x, mode="lines+markers+text", name=measure,
                             text=[str(abs(int(c))) for c in cum], textposition="top center",
                             marker=dict(color=["#e45756" if abs(c) >= 8 else "#4da3ff" for c in cum])))
    fig.add_hline(y=center, line_color="#aaa")
    fig.update_layout(template="plotly_dark", height=420, title="Zone chart (cumulative zone scores)",
                      xaxis_title="Sample", yaxis_title=measure)
    msg = (f"{len(signals)} signal(s) (cumulative score of 8 or more) at sample(s) "
           f"{', '.join(map(str, signals[:20]))}." if signals else "No signals: the process appears in control.")
    blocks = [
        (warning if signals else success)(msg),
        table("Zone chart", [{"name": "Zone", "type": "str"}, {"name": "Band (each side)", "type": "str"},
                             {"name": "Score", "type": "int"}],
              [["beyond 3σ", f"above {center + 3 * sigma:.4f} / below {center - 3 * sigma:.4f}", 8],
               ["2σ to 3σ", f"{center + 2 * sigma:.4f} to {center + 3 * sigma:.4f}", 4],
               ["1σ to 2σ", f"{center + sigma:.4f} to {center + 2 * sigma:.4f}", 2],
               ["within 1σ", f"{center - sigma:.4f} to {center + sigma:.4f}", 1]],
              footnote=(f"Charted: {what}; centre {center:.4f}, σ {sigma:.4f}. Scores add up while points stay "
                        "on one side of the centre line and restart when one crosses it; a total of 8 signals "
                        "(Jaroszewski 1992). The 1-2-4-8 scores approximate the Western Electric rules.")),
        figure("Zone chart", fig),
    ]
    steps = [step(1, "Centre and σ", subresult=f"centre {center:.4f}, σ {sigma:.4f}"),
             step(2, "Score each point by its zone", subresult="1 / 2 / 4 / 8 for within 1σ, 1–2σ, 2–3σ, beyond 3σ"),
             step(3, "Accumulate on each side of the centre line; signal at 8",
                  subresult=f"{len(signals)} signal(s)")]
    return result("quality_zone_chart", "Zone Chart", blocks, dataset_id, steps=steps)


# ── pre-control ──────────────────────────────────────────────────────────────
def precontrol_zone(v, lsl, usl):
    """green (middle half of the tolerance), yellow (outer quarters) or red (outside)."""
    q = (usl - lsl) / 4
    if v < lsl or v > usl:
        return "red"
    if lsl + q <= v <= usl - q:
        return "green"
    return "yellow"


def _qualify(vals, start, lsl, usl, qualify):
    """Index just after `qualify` consecutive greens from `start`, or None."""
    run = 0
    for j in range(start, len(vals)):
        if precontrol_zone(vals[j], lsl, usl) == "green":
            run += 1
            if run == qualify:
                return j + 1
        else:
            run = 0
    return None


def precontrol_run(values, lsl, usl, qualify=5):
    """Shainin pre-control (Bhote 1991): qualify on `qualify` consecutive greens, then
    judge consecutive pairs. Returns (unit index, decision) events."""
    vals = list(map(float, values))
    mid = (lsl + usl) / 2
    events = []
    i = _qualify(vals, 0, lsl, usl, qualify)
    if i is None:
        return events
    events.append((i - 1, f"qualified: {qualify} consecutive greens; start running"))
    while i + 1 < len(vals):
        a, b = vals[i], vals[i + 1]
        za, zb = precontrol_zone(a, lsl, usl), precontrol_zone(b, lsl, usl)
        if "red" in (za, zb):
            d = "stop: a red unit; find the cause and requalify"
        elif za == zb == "yellow":
            d = ("adjust: two yellows on the same side; recentre and requalify" if (a - mid) * (b - mid) > 0
                 else "stop: yellows on opposite sides (too much variation); requalify")
        else:
            d = "continue"
        events.append((i + 1, d))
        if d == "continue":
            i += 2
            continue
        nxt = _qualify(vals, i + 2, lsl, usl, qualify)
        if nxt is None:
            break
        events.append((nxt - 1, f"qualified again: {qualify} consecutive greens"))
        i = nxt
    return events


def quality_precontrol(df, dataset_id, measure, lsl=None, usl=None, **_):
    if measure not in df.columns:
        raise ValueError(f"Column not found: {measure}")
    if lsl in (None, "") or usl in (None, "") or float(lsl) >= float(usl):
        raise ValueError("Pre-control needs both specification limits, LSL below USL.")
    lsl, usl = float(lsl), float(usl)
    x = pd.to_numeric(df[measure], errors="coerce").dropna().to_numpy(float)
    events = precontrol_run(x, lsl, usl)
    zones = [precontrol_zone(v, lsl, usl) for v in x]
    colors = {"green": "#21c354", "yellow": "#f59e0b", "red": "#e45756"}
    q = (usl - lsl) / 4
    fig = go.Figure()
    fig.add_hrect(y0=lsl + q, y1=usl - q, fillcolor="rgba(33,195,84,0.12)", line_width=0)
    fig.add_hrect(y0=lsl, y1=lsl + q, fillcolor="rgba(245,158,11,0.12)", line_width=0)
    fig.add_hrect(y0=usl - q, y1=usl, fillcolor="rgba(245,158,11,0.12)", line_width=0)
    fig.add_trace(go.Scatter(x=np.arange(1, len(x) + 1), y=x, mode="lines+markers", name=measure,
                             marker=dict(color=[colors[z] for z in zones])))
    for y0, nm in ((lsl, "LSL"), (usl, "USL")):
        fig.add_hline(y=y0, line_color="#e45756", annotation_text=nm)
    fig.update_layout(template="plotly_dark", height=400, title="Pre-control chart", xaxis_title="Unit",
                      yaxis_title=measure)
    counts = {z: zones.count(z) for z in ("green", "yellow", "red")}
    actions = [e for e in events if e[1] != "continue"]
    n_cont = sum(1 for e in events if e[1] == "continue")
    blocks = [
        info(f"Green zone {lsl + q:.4g} to {usl - q:.4g} (middle half of the tolerance); yellow zones out to the "
             f"specification limits; red outside. {counts['green']} green, {counts['yellow']} yellow, "
             f"{counts['red']} red units."),
        table("Pre-control decisions", [{"name": "Unit", "type": "int"}, {"name": "Decision", "type": "str"}],
              [[i + 1, d] for i, d in actions] or [[0, "never qualified: no 5 consecutive greens"]],
              footnote=("Rules (Shainin; Bhote 1991): qualify on 5 consecutive greens, then sample two consecutive "
                        "units. Green-green or green-yellow continue; two yellows on one side adjust; yellows on "
                        "opposite sides or any red stop; requalify after an adjustment or a stop. "
                        f"{n_cont} 'continue' pairs are not listed. Pre-control judges conformance to the "
                        "specification, not statistical control.")),
        figure("Pre-control chart", fig),
    ]
    steps = [
        step(1, "Zones from the specification", rf"\text{{green}} = [{lsl + q:.4g},\ {usl - q:.4g}]",
             subresult="the middle half of the tolerance; yellow out to the limits; red outside"),
        step(2, "Qualify", subresult="5 consecutive greens"),
        step(3, "Run on pairs of consecutive units",
             subresult=f"{len(actions)} action(s), {n_cont} pair(s) continued"),
    ]
    return result("quality_precontrol", "Pre-Control", blocks, dataset_id, steps=steps)

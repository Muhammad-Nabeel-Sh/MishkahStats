"""Explore & Describe — descriptive statistics, frequencies, and charts.

Pure functions `df, dataset_id, *roles, **options -> Result` following the
same conventions as all other test modules.  Every function is **read-only**
(never mutates the dataset).

Plotly dark-theme convention:
  template="plotly_dark", primary="#4C78A8", contrast="#E45756",
  heatmap colorscale "RdBu_r" (correlation) / "Blues" (contingency).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps

from results import CHART_PALETTE, figure, group_color, group_colors, info, result, step, success, table, warning

# ─── colour palette ──────────────────────────────────────────────────
_PRIMARY = "#4C78A8"
_CONTRAST = "#E45756"
_PALETTE = list(CHART_PALETTE)
_DARK_BG = "rgba(0,0,0,0)"
_DARK_GRID = "#2e303b"


# ─── shared helpers ──────────────────────────────────────────────────

def _num_col(df, col):
    """Return numeric Series (NaNs kept) or raise."""
    if col not in df.columns:
        raise ValueError(f"Column not found: {col}")
    return pd.to_numeric(df[col], errors="coerce")


def _cat_col(df, col):
    """Return categorical Series (NaNs kept) or raise."""
    if col not in df.columns:
        raise ValueError(f"Column not found: {col}")
    return df[col]


def _dark(fig, height=420, title=""):
    fig.update_layout(
        template="plotly_dark",
        height=height,
        title=title,
        paper_bgcolor=_DARK_BG,
        plot_bgcolor=_DARK_BG,
        margin=dict(l=50, r=30, t=50, b=50),
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)
    return fig


# Percentile definitions (Hyndman & Fan 1996 types) and the packages that use them.
PERCENTILE_METHODS = {
    "r7": ("linear", "R, Excel, pandas (Hyndman–Fan type 7)"),
    "spss": ("weibull", "SPSS HAVERAGE, Minitab (type 6)"),
    "sas5": ("averaged_inverted_cdf", "SAS PCTLDEF=5, Stata (type 2)"),
}


def _pct(x, q, definition="r7"):
    method = PERCENTILE_METHODS.get(definition, PERCENTILE_METHODS["r7"])[0]
    return np.quantile(np.asarray(x, float), q, method=method)


def _describe_numeric(s: pd.Series, definition: str = "r7") -> dict:
    """Single-variable descriptive statistics row."""
    x = s.dropna()
    n = len(x)
    if n == 0:
        return {
            "N": 0, "Missing": s.isna().sum(), "Mean": np.nan,
            "SD": np.nan, "Variance": np.nan, "SE": np.nan,
            "Min": np.nan, "Max": np.nan, "Range": np.nan,
            "Q1": np.nan, "Median": np.nan, "Q3": np.nan, "IQR": np.nan,
            "Skew": np.nan, "SE Skew": np.nan,
            "Kurtosis": np.nan, "SE Kurt": np.nan,
            "CV": np.nan, "Sum": np.nan, "MAD": np.nan,
            "Trimmed Mean": np.nan, "Geometric Mean": np.nan,
            "CI95 Low": np.nan, "CI95 High": np.nan,
        }
    mean = float(x.mean())
    sd = float(x.std(ddof=1)) if n > 1 else 0.0
    variance = float(x.var(ddof=1)) if n > 1 else 0.0
    se = float(sd / np.sqrt(n)) if n > 1 else 0.0
    mn, mx = float(x.min()), float(x.max())
    skew = float(x.skew()) if n > 2 else np.nan
    kurt = float(x.kurtosis()) if n > 4 else np.nan
    # SE of skewness (Fisher, 1930)
    se_skew = np.sqrt(6 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3))) if n > 2 else np.nan
    # SE of kurtosis (Anscombe & Glynn, 1983)
    se_kurt = np.sqrt(24 * n * (n - 1) ** 2 / ((n - 3) * (n - 2) * (n + 3) * (n + 5))) if n > 4 else np.nan
    cv = (sd / abs(mean) * 100) if mean != 0 and n > 1 else np.nan
    # 95% CI for the mean using the t distribution (falls back to z for n<=1)
    if n > 1:
        tcrit = float(sps.t.ppf(0.975, n - 1))
        ci_low, ci_high = mean - tcrit * se, mean + tcrit * se
    else:
        ci_low = ci_high = mean
    mad = float((x - mean).abs().mean())
    trimmed = float(sps.trim_mean(x, 0.05)) if n >= 3 else mean
    geom = float(np.exp(np.log(x).mean())) if (x > 0).all() else np.nan
    return {
        "N": n,
        "Missing": int(s.isna().sum()),
        "Mean": mean,
        "SD": sd,
        "Variance": variance,
        "SE": se,
        "Min": mn,
        "Max": mx,
        "Range": mx - mn,
        "Q1": float(_pct(x, 0.25, definition)),
        "Median": float(x.median()),
        "Q3": float(_pct(x, 0.75, definition)),
        "IQR": float(_pct(x, 0.75, definition) - _pct(x, 0.25, definition)),
        "Skew": skew,
        "SE Skew": se_skew,
        "Kurtosis": kurt,
        "SE Kurt": se_kurt,
        "CV": cv,
        "Sum": float(x.sum()),
        "MAD": mad,
        "Trimmed Mean": trimmed,
        "Geometric Mean": geom,
        "CI95 Low": float(ci_low),
        "CI95 High": float(ci_high),
    }


def _describe_numeric_full(s: pd.Series, definition: str = "r7") -> dict:
    """Extended percentiles for a single variable."""
    x = s.dropna()
    n = len(x)
    if n == 0:
        return {"P1": np.nan, "P5": np.nan, "P10": np.nan, "P25": np.nan,
                "P50": np.nan, "P75": np.nan, "P90": np.nan, "P95": np.nan, "P99": np.nan}
    q = [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
    vals = _pct(x, q, definition)
    return {f"P{int(p*100)}": float(v) for p, v in zip(q, vals)}


def _freq_table(s: pd.Series, cum_pct: bool = True) -> tuple[list[list], list[dict]]:
    """Frequency table for a categorical variable.

    Returns (rows, columns) suitable for results.table().
    """
    vc = s.value_counts(dropna=False)
    total = len(s)
    valid = s.dropna()
    valid_total = len(valid)
    rows = []
    cum = 0.0
    for val, count in vc.items():
        pct = count / total * 100 if total else 0
        valid_pct = count / valid_total * 100 if valid_total else 0
        cum += valid_pct
        row = [
            str(val) if pd.notna(val) else "(missing)",
            int(count),
            round(pct, 1),
            round(valid_pct, 1),
        ]
        if cum_pct:
            row.append(round(cum, 1))
        rows.append(row)
    cols = [
        {"name": "Value", "type": "str"},
        {"name": "N", "type": "integer", "format": "d"},
        {"name": "%", "type": "float", "format": ".1f"},
        {"name": "Valid %", "type": "float", "format": ".1f"},
    ]
    if cum_pct:
        cols.append({"name": "Cum %", "type": "float", "format": ".1f"})
    return rows, cols


# =====================================================================
# 4.1.1 Sub: Descriptives
# =====================================================================

def _fmt(x, nd: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{float(x):.{nd}f}"


def _summary_steps(var: str, row: dict) -> list[dict]:
    """Step-by-step derivation of the descriptive statistics for one variable."""
    n = int(row["N"])
    if n == 0:
        return [step(0, f"Descriptive statistics — {var}", subresult="No non-missing values.")]
    steps: list[dict] = []
    steps.append(step(0, f"Observations — {var}",
                      subresult=f"n = {n} (missing excluded: {int(row['Missing'])})"))
    steps.append(step(0, f"Mean — {var}",
                      formula=rf"\bar{{x}} = \frac{{1}}{{n}}\sum_{{i=1}}^{{n}} x_i "
                              rf"= \frac{{{_fmt(row['Sum'])}}}{{{n}}} = {_fmt(row['Mean'])}"))
    steps.append(step(0, f"Median — {var}",
                      formula=rf"\tilde{{x}} = {_fmt(row['Median'])}",
                      subresult="Middle value of the sorted sample (average of the two middle values when n is even)."))
    steps.append(step(0, f"Standard deviation & variance — {var}",
                      formula=rf"s = \sqrt{{\frac{{\sum (x_i - \bar{{x}})^2}}{{n-1}}}} = {_fmt(row['SD'])}, "
                              rf"\quad s^2 = {_fmt(row['Variance'])}"))
    steps.append(step(0, f"Standard error — {var}",
                      formula=rf"SE = \frac{{s}}{{\sqrt{{n}}}} = \frac{{{_fmt(row['SD'])}}}{{\sqrt{{{n}}}}} = {_fmt(row['SE'])}"))
    if n > 1:
        tcrit = float(sps.t.ppf(0.975, n - 1))
        steps.append(step(0, f"95% confidence interval for the mean — {var}",
                          formula=rf"\bar{{x}} \pm t_{{{n - 1},\,0.975}}\,SE "
                                  rf"= {_fmt(row['Mean'])} \pm {tcrit:.4f} \times {_fmt(row['SE'])} "
                                  rf"= [{_fmt(row['CI95 Low'])}, {_fmt(row['CI95 High'])}]"))
    steps.append(step(0, f"Quartiles & IQR — {var}",
                      formula=rf"Q_1 = {_fmt(row['Q1'])},\quad Q_2 = {_fmt(row['Median'])},\quad "
                              rf"Q_3 = {_fmt(row['Q3'])},\quad IQR = {_fmt(row['IQR'])}"))
    steps.append(step(0, f"Range — {var}",
                      formula=rf"\text{{range}} = \max - \min = {_fmt(row['Max'])} - {_fmt(row['Min'])} = {_fmt(row['Range'])}"))
    steps.append(step(0, f"Robust measures — {var}",
                      formula=rf"\text{{MAD}} = \frac{{1}}{{n}}\sum |x_i - \bar{{x}}| = {_fmt(row['MAD'])}, "
                              rf"\quad \text{{trimmed mean (5\%)}} = {_fmt(row['Trimmed Mean'])}"))
    if np.isfinite(row["Skew"]):
        steps.append(step(0, f"Shape — {var}",
                          formula=rf"\text{{skewness}} = {_fmt(row['Skew'])},\quad "
                                  rf"\text{{excess kurtosis}} = {_fmt(row['Kurtosis'])}"))
    if np.isfinite(row["CV"]):
        steps.append(step(0, f"Coefficient of variation — {var}",
                          formula=rf"CV = \frac{{s}}{{|\bar{{x}}|}} \times 100 = {_fmt(row['CV'], 2)}\%"))
    if np.isfinite(row["Geometric Mean"]):
        steps.append(step(0, f"Geometric mean — {var}",
                          formula=rf"GM = \exp\!\left(\frac{{1}}{{n}}\sum \ln x_i\right) = {_fmt(row['Geometric Mean'])}"))
    return steps


def _lag1_autocorrelation(s: pd.Series) -> tuple[float, int]:
    """Lag-1 sample autocorrelation of a series in row order.

    r1 = sum (y_t - ybar)(y_{t+1} - ybar) / sum (y_t - ybar)^2, the definition
    NIST certifies (and R's acf()). A pair with a missing member is skipped, so
    a gap in the series is never bridged. Returns (r1, adjacent pairs used).
    """
    y = s.to_numpy(dtype=float, na_value=np.nan)
    ok = ~np.isnan(y)
    both = ok[:-1] & ok[1:]
    pairs = int(both.sum())
    if ok.sum() < 3 or pairs == 0:
        return np.nan, pairs
    d = y - y[ok].mean()
    denom = float(np.sum(d[ok] ** 2))
    if denom == 0:
        return np.nan, pairs
    return float(np.sum(d[:-1][both] * d[1:][both]) / denom), pairs


def explore_summary(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    skew_kurtosis: bool = True,
    percentiles: bool = True,
    ci_mean: bool = True,
    histogram: bool = True,
    boxplot: bool = True,
    normality_test: bool = True,
    lag1_autocorrelation: bool = False,
    group_by: str | None = None,
    percentile_def: str = "r7",
    **_,
) -> dict:
    """Summary statistics for one or more numeric variables."""
    if variables is None:
        raise ValueError("Select at least one numeric variable.")
    if isinstance(variables, str):
        variables = [variables]
    if not variables:
        raise ValueError("Select at least one numeric variable.")
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    central_rows = []
    spread_rows = []
    shape_rows = []
    pct_rows = []
    norm_rows = []
    serial_rows = []

    for v in variables:
        s = _num_col(df, v)
        row = _describe_numeric(s, percentile_def)
        x = s.dropna()
        n = row["N"]

        # ── Central tendency & dispersion ──
        central = [v, n, row["Missing"], row["Mean"], row["SD"],
                   row["Variance"], row["SE"], row["Sum"]]
        if ci_mean:
            central += [row["CI95 Low"], row["CI95 High"]]
        central_rows.append(central)

        # ── Position & spread ──
        spread_rows.append([v, row["Min"], row["Max"], row["Range"],
                            row["Q1"], row["Median"], row["Q3"], row["IQR"],
                            row["MAD"], row["Trimmed Mean"], row["Geometric Mean"]])

        # ── Shape (skew / kurtosis) ──
        if skew_kurtosis:
            shape_rows.append([v, row["Skew"], row["SE Skew"],
                               row["Kurtosis"], row["SE Kurt"], row["CV"]])

        # ── Percentiles ──
        if percentiles and n > 0:
            pct = _describe_numeric_full(s, percentile_def)
            pct_rows.append([v] + list(pct.values()))

        # ── Normality tests ──
        if normality_test and n >= 3:
            sw_stat, sw_p = sps.shapiro(x) if n <= 5000 else (np.nan, np.nan)
            # Lilliefors: the KS test with the mean and SD estimated from the sample.
            if n >= 5:
                from lilliefors import lilliefors_normal
                ks_stat, ks_p = lilliefors_normal(x)
            else:
                ks_stat, ks_p = np.nan, np.nan
            ad_result = sps.anderson(x, dist="norm") if n >= 8 else None
            ad_stat = float(ad_result.statistic) if ad_result else np.nan
            ad_crit = ad_result.critical_values[2] if ad_result else np.nan  # 5% level
            norm_rows.append([v, n,
                              sw_stat, sw_p,
                              ks_stat, ks_p,
                              ad_stat, ad_crit])

        # ── Serial dependence (row order) ──
        if lag1_autocorrelation:
            r1, pairs = _lag1_autocorrelation(s)
            serial_rows.append([v, n, pairs, r1, 1.96 / np.sqrt(n) if n else np.nan])

    # ── Build Table 1: Central tendency & dispersion ──
    cols1 = [{"name": "Variable", "type": "str"},
             {"name": "N", "type": "float", "format": "d"},
             {"name": "Missing", "type": "float", "format": "d"},
             {"name": "Mean", "type": "float", "format": ".4f"},
             {"name": "Std Dev", "type": "float", "format": ".4f"},
             {"name": "Variance", "type": "float", "format": ".4f"},
             {"name": "Std Error", "type": "float", "format": ".4f"},
             {"name": "Sum", "type": "float", "format": ".4f"}]
    if ci_mean:
        cols1 += [{"name": "95% CI Low", "type": "float", "format": ".4f"},
                  {"name": "95% CI High", "type": "float", "format": ".4f"}]
    blocks.append(table("Descriptive Statistics", cols1, central_rows))

    # ── Build Table 1b: Position & spread ──
    cols1b = [{"name": "Variable", "type": "str"},
              {"name": "Minimum", "type": "float", "format": ".4f"},
              {"name": "Maximum", "type": "float", "format": ".4f"},
              {"name": "Range", "type": "float", "format": ".4f"},
              {"name": "Q1 (25%)", "type": "float", "format": ".4f"},
              {"name": "Median (50%)", "type": "float", "format": ".4f"},
              {"name": "Q3 (75%)", "type": "float", "format": ".4f"},
              {"name": "IQR", "type": "float", "format": ".4f"},
              {"name": "MAD", "type": "float", "format": ".4f"},
              {"name": "Trimmed Mean (5%)", "type": "float", "format": ".4f"},
              {"name": "Geometric Mean", "type": "float", "format": ".4f"}]
    blocks.append(table("Position & Spread", cols1b, spread_rows))

    # ── Build Table 2: Shape ──
    if skew_kurtosis and shape_rows:
        cols2 = [{"name": "Variable", "type": "str"},
                 {"name": "Skewness", "type": "float", "format": ".4f"},
                 {"name": "SE Skewness", "type": "float", "format": ".4f"},
                 {"name": "Kurtosis", "type": "float", "format": ".4f"},
                 {"name": "SE Kurtosis", "type": "float", "format": ".4f"},
                 {"name": "CV (%)", "type": "float", "format": ".2f"}]
        blocks.append(table("Distribution Shape", cols2, shape_rows))

    # ── Build Table 3: Percentiles ──
    if percentiles and pct_rows:
        pct_keys = ["P1", "P5", "P10", "P25", "P50", "P75", "P90", "P95", "P99"]
        cols3 = [{"name": "Variable", "type": "str"}]
        for k in pct_keys:
            cols3.append({"name": k, "type": "float", "format": ".4f"})
        blocks.append(table("Percentiles", cols3, pct_rows, footnote=(
            "Percentile definition: " + PERCENTILE_METHODS.get(percentile_def, PERCENTILE_METHODS["r7"])[1]
            + ". Quartiles and IQR use the same definition.")))

    # ── Build Table 4: Normality Tests ──
    if normality_test and norm_rows:
        cols4 = [{"name": "Variable", "type": "str"},
                 {"name": "N", "type": "float", "format": "d"},
                 {"name": "Shapiro-Wilk W", "type": "float", "format": ".4f"},
                 {"name": "Shapiro p", "type": "float", "format": ".4f"},
                 {"name": "K-S Statistic", "type": "float", "format": ".4f"},
                 {"name": "K-S p", "type": "float", "format": ".4f"},
                 {"name": "A-D Statistic", "type": "float", "format": ".4f"},
                 {"name": "A-D Critical (5%)", "type": "float", "format": ".4f"}]
        blocks.append(table("Normality Tests", cols4, norm_rows))
        blocks.append(info(
            "Shapiro-Wilk: p > 0.05 suggests normality (best for N < 2000). "
            "Kolmogorov-Smirnov: p > 0.05 suggests normality (large samples). "
            "Anderson-Darling: Statistic < Critical (5%) suggests normality."
        ))

    # ── Build Table 5: Lag-1 autocorrelation ──
    if lag1_autocorrelation and serial_rows:
        cols5 = [{"name": "Variable", "type": "str"},
                 {"name": "N", "type": "float", "format": "d"},
                 {"name": "Adjacent pairs", "type": "float", "format": "d"},
                 {"name": "Lag-1 r", "type": "float", "format": ".4f"},
                 {"name": "±1.96/√N", "type": "float", "format": ".4f"}]
        blocks.append(table(
            "Lag-1 Autocorrelation", cols5, serial_rows,
            footnote="r₁ = Σ(yₜ − ȳ)(yₜ₊₁ − ȳ) / Σ(yₜ − ȳ)², taking the rows in their current order, "
                     "so it is meaningful only when that is time or collection order. Pairs with a "
                     "missing value are skipped; a gap is never bridged. |r₁| beyond 1.96/√N suggests "
                     "consecutive observations are not independent (drift or carry-over).",
        ))

    # ── Figures ──
    if histogram and len(variables) <= 6:
        for v in variables:
            s = _num_col(df, v).dropna()
            if len(s) < 2:
                continue
            fig = go.Figure()
            fig.add_trace(go.Histogram(x=s, name=v, opacity=0.7,
                                       marker_color=_PRIMARY, nbinsx=30))
            # Normal curve overlay
            mean, sd = s.mean(), s.std(ddof=1)
            if sd > 0:
                xr = np.linspace(s.min() - 0.5 * sd, s.max() + 0.5 * sd, 200)
                yr = sps.norm.pdf(xr, mean, sd)
                yr_scaled = yr * len(s) * (s.max() - s.min()) / 30
                fig.add_trace(go.Scatter(x=xr, y=yr_scaled, mode="lines",
                                         name="Normal", line=dict(color=_CONTRAST, width=2)))
            fig.update_layout(barmode="overlay", template="plotly_dark", height=350,
                              title=f"Distribution — {v}", xaxis_title=v, yaxis_title="Frequency",
                              paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
                              legend=dict(orientation="h", yanchor="bottom", y=1.02))
            blocks.append(figure(f"Histogram — {v}", fig))

    if boxplot and len(variables) >= 1:
        fig = go.Figure()
        for i, v in enumerate(variables):
            s = _num_col(df, v).dropna()
            if len(s) < 2:
                continue
            fig.add_trace(go.Box(y=s, name=v, boxmean=True,
                                 marker_color=group_color(i), line_color=group_color(i)))
        fig.update_layout(template="plotly_dark", height=380,
                          title="Boxplot Comparison", yaxis_title="Value",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
        blocks.append(figure("Boxplot", fig))

    # ── Summary info ──
    n_vars = len(variables)
    n_obs = len(df)
    blocks.append(info(
        f"Descriptive statistics for {n_vars} variable(s) across {n_obs} observations. "
        "Missing values are excluded from calculations but reported separately. "
        "The 95% CI for the mean uses the t distribution."
    ))

    # ── Step-by-step derivations (one block of steps per variable) ──
    steps: list[dict] = []
    num = 0
    serial = {r[0]: r for r in serial_rows}
    for v in variables:
        row = _describe_numeric(_num_col(df, v))
        var_steps = _summary_steps(v, row)
        if v in serial and np.isfinite(serial[v][3]):
            var_steps.append(step(0, f"Lag-1 autocorrelation — {v}",
                                  formula=rf"r_1 = \frac{{\sum_t (y_t - \bar{{y}})(y_{{t+1}} - \bar{{y}})}}"
                                          rf"{{\sum_t (y_t - \bar{{y}})^2}} = {_fmt(serial[v][3])}",
                                  subresult=f"{serial[v][2]} adjacent pairs in row order"))
        for st in var_steps:
            num += 1
            st["num"] = num
            steps.append(st)

    return result(
        "explore_summary",
        "Summary Statistics",
        blocks,
        dataset_id=dataset_id,
        
        steps=steps,
    )


def explore_summary_by_group(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    group: str | None = None,
    **_,
) -> dict:
    """Descriptives split by a grouping variable."""
    if variables is None:
        raise ValueError("Select at least one numeric variable.")
    if isinstance(variables, str):
        variables = [variables]
    if not variables:
        raise ValueError("Select at least one numeric variable.")
    if not group:
        raise ValueError("Select a grouping variable.")
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")
    if group not in df.columns:
        raise ValueError(f"Column not found: {group}")

    blocks = []
    groups = sorted(df[group].dropna().unique(), key=str)

    # Two tables: central tendency/dispersion, then position/spread/shape.
    central_cols = [{"name": "Group", "type": "str"}, {"name": "Variable", "type": "str"},
                    {"name": "N", "type": "float", "format": "d"},
                    {"name": "Missing", "type": "float", "format": "d"},
                    {"name": "Mean", "type": "float", "format": ".4f"},
                    {"name": "Std Dev", "type": "float", "format": ".4f"},
                    {"name": "Variance", "type": "float", "format": ".4f"},
                    {"name": "Std Error", "type": "float", "format": ".4f"},
                    {"name": "Sum", "type": "float", "format": ".4f"},
                    {"name": "95% CI Low", "type": "float", "format": ".4f"},
                    {"name": "95% CI High", "type": "float", "format": ".4f"}]
    spread_cols = [{"name": "Group", "type": "str"}, {"name": "Variable", "type": "str"},
                   {"name": "Minimum", "type": "float", "format": ".4f"},
                   {"name": "Maximum", "type": "float", "format": ".4f"},
                   {"name": "Range", "type": "float", "format": ".4f"},
                   {"name": "Q1 (25%)", "type": "float", "format": ".4f"},
                   {"name": "Median (50%)", "type": "float", "format": ".4f"},
                   {"name": "Q3 (75%)", "type": "float", "format": ".4f"},
                   {"name": "IQR", "type": "float", "format": ".4f"},
                   {"name": "MAD", "type": "float", "format": ".4f"},
                   {"name": "Trimmed Mean (5%)", "type": "float", "format": ".4f"},
                   {"name": "Geometric Mean", "type": "float", "format": ".4f"},
                   {"name": "Skewness", "type": "float", "format": ".4f"},
                   {"name": "Kurtosis", "type": "float", "format": ".4f"},
                   {"name": "CV (%)", "type": "float", "format": ".2f"}]
    central_rows = []
    spread_rows = []
    for g in groups:
        sub = df[df[group] == g]
        for v in variables:
            row = _describe_numeric(_num_col(sub, v))
            central_rows.append(
                [str(g), v, row["N"], row["Missing"], row["Mean"], row["SD"],
                 row["Variance"], row["SE"], row["Sum"], row["CI95 Low"], row["CI95 High"]])
            spread_rows.append(
                [str(g), v, row["Min"], row["Max"], row["Range"], row["Q1"], row["Median"],
                 row["Q3"], row["IQR"], row["MAD"], row["Trimmed Mean"], row["Geometric Mean"],
                 row["Skew"], row["Kurtosis"], row["CV"]])

    if central_rows:
        blocks.append(table("Descriptives by Group", central_cols, central_rows))
        blocks.append(table("Spread & Shape by Group", spread_cols, spread_rows))

    n_groups = len(groups)
    blocks.append(info(
        f"Descriptive statistics split by {group} ({n_groups} groups). "
        "Compare central tendency and spread across groups. "
        "The 95% CI for each group mean uses the t distribution."
    ))

    # ── Step-by-step derivations (one set of steps per variable) ──
    steps: list[dict] = []
    num = 0
    for v in variables:
        rows = [(str(g), _describe_numeric(_num_col(df[df[group] == g], v))) for g in groups]
        num += 1
        steps.append(step(num, f"Group means — {v}",
                          subresult="; ".join(f"{g}: n={r['N']}, mean={_fmt(r['Mean'])}" for g, r in rows)))
        num += 1
        steps.append(step(num, f"Group medians — {v}",
                          subresult="; ".join(f"{g}: median={_fmt(r['Median'])}" for g, r in rows)))
        num += 1
        steps.append(step(num, f"Group standard deviations — {v}",
                          formula=rf"s_g = \sqrt{{\frac{{\sum_i (x_{{gi}} - \bar{{x}}_g)^2}}{{n_g - 1}}}}",
                          subresult="; ".join(
                              f"{g}: s={_fmt(r['SD'])}, s²={_fmt(r['Variance'])}" for g, r in rows)))
        num += 1
        steps.append(step(num, f"Group standard errors & 95% CIs — {v}",
                          formula=rf"SE_g = \frac{{s_g}}{{\sqrt{{n_g}}}},\quad "
                                  rf"\bar{{x}}_g \pm t_{{(n_g-1),\,0.975}}\,SE_g",
                          subresult="; ".join(
                              f"{g}: SE={_fmt(r['SE'])}, CI=[{_fmt(r['CI95 Low'])}, {_fmt(r['CI95 High'])}]"
                              for g, r in rows)))
        ns = np.array([r["N"] for _, r in rows], dtype=float)
        sds = np.array([r["SD"] for _, r in rows], dtype=float)
        valid = ns > 1
        denom = float(np.sum(ns[valid] - 1)) if valid.any() else 0.0
        if valid.sum() >= 2 and denom > 0:
            pooled = float(np.sqrt(np.sum((ns[valid] - 1) * sds[valid] ** 2) / denom))
            num += 1
            steps.append(step(num, f"Pooled standard deviation — {v}",
                              formula=rf"s_p = \sqrt{{\frac{{\sum (n_g - 1) s_g^2}}{{\sum (n_g - 1)}}}} = {pooled:.4f}"))
        num += 1
        steps.append(step(num, f"Spread & shape by group — {v}",
                          subresult="; ".join(
                              f"{g}: range={_fmt(r['Range'])}, IQR={_fmt(r['IQR'])}, CV={_fmt(r['CV'], 2)}%"
                              for g, r in rows)))

    return result(
        "explore_summary_by_group",
        "Descriptives by Group",
        blocks,
        dataset_id=dataset_id,
        
        steps=steps,
    )


# =====================================================================
# 4.1.2 Sub: Frequencies
# =====================================================================

def explore_frequencies(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    cumulative_pct: bool = True,
    bar_chart: bool = True,
    pareto: bool = False,
    **_,
) -> dict:
    """Frequency tables for categorical variable(s)."""
    if variables is None:
        raise ValueError("Select at least one categorical variable.")
    if isinstance(variables, str):
        variables = [variables]
    if not variables:
        raise ValueError("Select at least one categorical variable.")

    blocks = []
    for v in variables:
        s = _cat_col(df, v)
        rows, cols = _freq_table(s, cum_pct=cumulative_pct)
        blocks.append(table(f"Frequencies — {v}", cols, rows))

        if bar_chart and rows:
            labels = [r[0] for r in rows]
            counts = [r[1] for r in rows]
            fig = go.Figure(go.Bar(
                x=labels, y=counts,
                marker_color=group_colors(len(labels)), text=counts, textposition="outside",
            ))
            _dark(fig, height=380, title=f"Bar Chart — {v}")
            fig.update_layout(xaxis_title=v, yaxis_title="Count", showlegend=False)
            blocks.append(figure(f"Bar Chart — {v}", fig))

            if pareto:
                # Pareto: sorted bars + cumulative line
                sorted_rows = sorted(rows, key=lambda r: r[1], reverse=True)
                slabels = [r[0] for r in sorted_rows]
                scounts = [r[1] for r in sorted_rows]
                total = sum(scounts)
                cum = np.cumsum(scounts) / total * 100

                fig2 = go.Figure()
                fig2.add_trace(go.Bar(
                    x=slabels, y=scounts, marker_color=group_colors(len(slabels)),
                    name="Count", text=scounts, textposition="outside",
                ))
                fig2.add_trace(go.Scatter(
                    x=slabels, y=cum.tolist(), mode="lines+markers",
                    name="Cum %", yaxis="y2",
                    line=dict(color=_CONTRAST, width=2),
                ))
                _dark(fig2, height=400, title=f"Pareto Chart — {v}")
                fig2.update_layout(
                    xaxis_title=v, yaxis_title="Count",
                    yaxis2=dict(title="Cumulative %", overlaying="y", side="right"),
                    showlegend=True,
                )
                blocks.append(figure(f"Pareto Chart — {v}", fig2))

    n_vars = len(variables)
    blocks.append(info(
        f"Frequency table(s) for {n_vars} categorical variable(s). "
        "Valid % excludes missing values from the denominator."
    ))

    return result(
        "explore_frequencies",
        "Frequencies",
        blocks,
        dataset_id=dataset_id,
        
    )


def explore_numeric_bins(
    df: pd.DataFrame,
    dataset_id: str,
    variable: str | None = None,
    n_bins: int = 10,
    **_,
) -> dict:
    """Frequency table for a numeric variable binned into intervals."""
    if not variable:
        raise ValueError("Select a numeric variable.")
    if variable not in df.columns:
        raise ValueError(f"Column not found: {variable}")

    s = _num_col(df, variable).dropna()
    n = len(s)
    if n < 2:
        raise ValueError("Need at least 2 non-missing observations.")

    n_bins = max(2, min(int(n_bins), 30))
    counts, edges = np.histogram(s.to_numpy(dtype=float), bins=n_bins)

    rows = []
    cum = 0
    total = int(counts.sum())
    for i in range(len(counts)):
        lo, hi = edges[i], edges[i + 1]
        cnt = int(counts[i])
        pct = cnt / total * 100 if total else 0
        cum += pct
        label = f"[{lo:.3g}, {hi:.3g}" + ("]" if i == len(counts) - 1 else ")")  # numpy's last bin includes its upper edge
        rows.append([label, cnt, round(pct, 1), round(cum, 1)])

    cols = [
        {"name": "Interval", "type": "str"},
        {"name": "N", "type": "integer", "format": "d"},
        {"name": "%", "type": "float", "format": ".1f"},
        {"name": "Cum %", "type": "float", "format": ".1f"},
    ]

    blocks = [table(f"Frequencies — {variable} (binned)", cols, rows)]

    # Histogram figure
    fig = go.Figure(go.Histogram(
        x=s.to_numpy(dtype=float), nbinsx=n_bins,
        marker_color=_PRIMARY, opacity=0.8,
        text=counts, textposition="outside",
    ))
    _dark(fig, height=380, title=f"Histogram — {variable}")
    fig.update_layout(xaxis_title=variable, yaxis_title="Count", showlegend=False)
    blocks.append(figure(f"Histogram — {variable}", fig))

    blocks.append(info(
        f"Histogram of {variable} with {n_bins} equal-width bins. "
        f"N = {n}, range [{s.min():.4g}, {s.max():.4g}]."
    ))

    return result(
        "explore_numeric_bins",
        f"Frequencies (numeric binned) — {variable}",
        blocks,
        dataset_id=dataset_id,
    )


# =====================================================================
# 4.1.3 Sub: Graphs
# =====================================================================

def explore_histogram(
    df: pd.DataFrame,
    dataset_id: str,
    variable: str | None = None,
    n_bins: int = 0,
    overlay_normal: bool = True,
    group_by: str | None = None,
    **_,
) -> dict:
    """Histogram with optional normal curve overlay and group facets."""
    if not variable:
        raise ValueError("Select a numeric variable.")
    if variable not in df.columns:
        raise ValueError(f"Column not found: {variable}")

    s = _num_col(df, variable).dropna()
    n = len(s)
    if n < 2:
        raise ValueError("Need at least 2 non-missing observations.")

    auto_bins = max(10, min(int(np.sqrt(n)), 50))
    use_bins = int(n_bins) if n_bins and int(n_bins) >= 2 else auto_bins

    if group_by and group_by in df.columns:
        groups = sorted(df[group_by].dropna().unique(), key=str)
        fig = go.Figure()
        for i, g in enumerate(groups):
            sub = df[df[group_by] == g]
            xg = _num_col(sub, variable).dropna().to_numpy(dtype=float)
            fig.add_trace(go.Histogram(
                x=xg, nbinsx=use_bins, name=str(g),
                marker_color=_PALETTE[i % len(_PALETTE)], opacity=0.65,
            ))
        fig.update_layout(barmode="overlay")
        _dark(fig, height=420, title=f"Histogram — {variable} by {group_by}")
        fig.update_layout(xaxis_title=variable, yaxis_title="Count", showlegend=True)
    else:
        x = s.to_numpy(dtype=float)
        fig = go.Figure(go.Histogram(
            x=x, nbinsx=use_bins, marker_color=_PRIMARY, opacity=0.8,
        ))
        _dark(fig, height=420, title=f"Histogram — {variable}")
        fig.update_layout(xaxis_title=variable, yaxis_title="Count", showlegend=False)

        if overlay_normal:
            mu, sigma = float(s.mean()), float(s.std(ddof=1))
            if sigma > 0:
                xr = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
                # Scale normal PDF to match histogram
                bin_width = (s.max() - s.min()) / use_bins if use_bins else 1
                y_scaled = sps.norm.pdf(xr, mu, sigma) * n * bin_width
                fig.add_trace(go.Scatter(
                    x=xr.tolist(), y=y_scaled.tolist(), mode="lines",
                    line=dict(color=_CONTRAST, width=2.5), name="Normal fit",
                ))
                fig.update_layout(showlegend=True)

    blocks = [figure(f"Histogram — {variable}", fig)]

    # Skewness / normality hint
    skew_val = float(s.skew()) if n > 2 else 0
    if abs(skew_val) > 1:
        direction = "right" if skew_val > 0 else "left"
        blocks.append(warning(
            f"Distribution is {direction}-skewed (skewness = {skew_val:.2f}). "
            "Consider checking normality with Shapiro-Wilk."
        ))
    else:
        blocks.append(info(
            f"Histogram of {variable} (N = {n}, {use_bins} bins)."
        ))

    return result(
        "explore_histogram",
        f"Histogram — {variable}",
        blocks,
        dataset_id=dataset_id,
        
    )


def explore_boxplot(
    df: pd.DataFrame,
    dataset_id: str,
    variable: str | None = None,
    group_by: str | None = None,
    **_,
) -> dict:
    """Boxplot with optional group-by and outlier points."""
    if not variable:
        raise ValueError("Select a numeric variable.")
    if variable not in df.columns:
        raise ValueError(f"Column not found: {variable}")

    s = _num_col(df, variable).dropna()
    n = len(s)
    if n < 2:
        raise ValueError("Need at least 2 non-missing observations.")

    if group_by and group_by in df.columns:
        groups = sorted(df[group_by].dropna().unique(), key=str)
        data = []
        for g in groups:
            xg = _num_col(df[df[group_by] == g], variable).dropna().to_numpy(dtype=float)
            data.append(xg.tolist() if len(xg) > 0 else [np.nan])
        labels = [str(g) for g in groups]
        fig = go.Figure()
        for i, (d, lbl) in enumerate(zip(data, labels)):
            fig.add_trace(go.Box(
                y=d, name=lbl, boxpoints="outliers",
                marker_color=group_color(i),
                line_color=group_color(i),
            ))
        _dark(fig, height=420, title=f"Boxplot — {variable} by {group_by}")
        fig.update_layout(yaxis_title=variable, showlegend=False)
    else:
        fig = go.Figure(go.Box(
            y=s.to_numpy(dtype=float), name=variable,
            boxpoints="outliers", marker_color=_PRIMARY, line_color=_PRIMARY,
        ))
        _dark(fig, height=420, title=f"Boxplot — {variable}")
        fig.update_layout(yaxis_title=variable, showlegend=False)

    blocks = [figure(f"Boxplot — {variable}", fig)]

    # Summary stats callout
    q1, med, q3 = float(s.quantile(0.25)), float(s.median()), float(s.quantile(0.75))
    iqr = q3 - q1
    n_outliers = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
    blocks.append(info(
        f"Median = {med:.4g}, IQR = [{q1:.4g}, {q3:.4g}], "
        f"{n_outliers} outlier(s) detected (>1.5×IQR)."
    ))

    return result(
        "explore_boxplot",
        f"Boxplot — {variable}",
        blocks,
        dataset_id=dataset_id,
    )


def explore_violin(
    df: pd.DataFrame,
    dataset_id: str,
    variable: str | None = None,
    group_by: str | None = None,
    **_,
) -> dict:
    """Violin plot showing distribution density."""
    if not variable:
        raise ValueError("Select a numeric variable.")
    if variable not in df.columns:
        raise ValueError(f"Column not found: {variable}")

    s = _num_col(df, variable).dropna()
    if len(s) < 2:
        raise ValueError("Need at least 2 non-missing observations.")

    if group_by and group_by in df.columns:
        groups = sorted(df[group_by].dropna().unique(), key=str)
        fig = go.Figure()
        for i, g in enumerate(groups):
            xg = _num_col(df[df[group_by] == g], variable).dropna().to_numpy(dtype=float)
            fig.add_trace(go.Violin(
                y=xg, name=str(g), box_visible=True, meanline_visible=True,
                fillcolor=group_color(i), line_color=group_color(i), opacity=0.7,
            ))
        _dark(fig, height=420, title=f"Violin — {variable} by {group_by}")
        fig.update_layout(yaxis_title=variable, showlegend=False)
    else:
        fig = go.Figure(go.Violin(
            y=s.to_numpy(dtype=float), name=variable,
            box_visible=True, meanline_visible=True,
            fillcolor=_PRIMARY, opacity=0.7,
        ))
        _dark(fig, height=420, title=f"Violin — {variable}")
        fig.update_layout(yaxis_title=variable, showlegend=False)

    blocks = [figure(f"Violin — {variable}", fig)]
    blocks.append(info(
        f"Violin plot of {variable} (N = {len(s)}). "
        "The box shows median and IQR; the white line shows the mean."
    ))

    return result(
        "explore_violin",
        f"Violin Plot — {variable}",
        blocks,
        dataset_id=dataset_id,
    )


def explore_qq(
    df: pd.DataFrame,
    dataset_id: str,
    variable: str | None = None,
    **_,
) -> dict:
    """Q-Q plot comparing sample quantiles to normal distribution."""
    if not variable:
        raise ValueError("Select a numeric variable.")
    if variable not in df.columns:
        raise ValueError(f"Column not found: {variable}")

    s = _num_col(df, variable).dropna()
    n = len(s)
    if n < 4:
        raise ValueError("Need at least 4 non-missing observations.")

    data = s.to_numpy(dtype=float)
    # Plotting positions as R's ppoints()/qqnorm(): (i − a)/(n + 1 − 2a), a = 3/8 for n ≤ 10, else 1/2.
    a_ = 0.375 if n <= 10 else 0.5
    theoretical = sps.norm.ppf((np.arange(1, n + 1) - a_) / (n + 1 - 2 * a_))
    sample = np.sort(data)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=theoretical.tolist(), y=sample.tolist(), mode="markers",
        marker=dict(color=_PRIMARY, size=5), name="Observed",
    ))
    # Reference line as R's qqline(): through the first and third quartiles (type 7), so it fits
    # data on any scale, not only standardised data.
    q1, q3 = np.quantile(data, [0.25, 0.75])
    z1, z3 = sps.norm.ppf([0.25, 0.75])
    slope = (q3 - q1) / (z3 - z1)
    intercept = q1 - slope * z1
    lo, hi = float(theoretical.min()), float(theoretical.max())
    fig.add_trace(go.Scatter(
        x=[lo, hi], y=[intercept + slope * lo, intercept + slope * hi], mode="lines",
        line=dict(color=_CONTRAST, dash="dash"), name="Reference (through the quartiles)",
    ))
    _dark(fig, height=400, title=f"Q-Q Plot — {variable}")
    fig.update_layout(
        xaxis_title="Theoretical quantiles", yaxis_title="Sample quantiles",
        showlegend=True,
    )

    # Correlation with reference line (Shapiro-Francia style)
    r = float(np.corrcoef(theoretical, sample)[0, 1])

    blocks = [figure(f"Q-Q Plot — {variable}", fig)]
    if r < 0.95:
        blocks.append(warning(
            f"Points deviate from a straight line (correlation = {r:.4f}). "
            "The distribution may not be normal. Consider Shapiro-Wilk test."
        ))
    else:
        blocks.append(info(
            f"Q-Q plot shows good alignment with normal "
            f"(correlation = {r:.4f}). Distribution appears approximately normal."
        ))

    return result(
        "explore_qq",
        f"Q-Q Plot — {variable}",
        blocks,
        dataset_id=dataset_id,
    )


def explore_scatter(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    color_by: str | None = None,
    **_,
) -> dict:
    """Scatter plot (2 vars) or scatter matrix (3+ vars)."""
    if variables is None:
        raise ValueError("Select at least 2 numeric variables.")
    if isinstance(variables, str):
        variables = [variables]
    if len(variables) < 2:
        raise ValueError("Select at least 2 numeric variables.")

    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    n_vars = len(variables)

    if n_vars == 2:
        x, y = variables
        sub = df[[x, y]].dropna()
        if color_by and color_by in df.columns:
            sub = df[[x, y, color_by]].dropna()
            groups = sorted(sub[color_by].unique(), key=str)
            fig = go.Figure()
            for i, g in enumerate(groups):
                mask = sub[color_by] == g
                fig.add_trace(go.Scatter(
                    x=sub.loc[mask, x].tolist(),
                    y=sub.loc[mask, y].tolist(),
                    mode="markers", name=str(g),
                    marker=dict(color=_PALETTE[i % len(_PALETTE)], size=5),
                ))
            fig.update_layout(showlegend=True)
        else:
            fig = go.Figure(go.Scatter(
                x=sub[x].tolist(), y=sub[y].tolist(),
                mode="markers", marker=dict(color=_PRIMARY, size=5),
            ))
            fig.update_layout(showlegend=False)

        _dark(fig, height=420, title=f"Scatter — {x} vs {y}")
        fig.update_layout(xaxis_title=x, yaxis_title=y)

        blocks = [figure(f"Scatter — {x} vs {y}", fig)]

        # Pearson r
        r = float(sub[x].corr(sub[y]))
        blocks.append(info(
            f"Pearson r = {r:.4f} (N = {len(sub)}). "
            f"{'Strong' if abs(r) > 0.7 else 'Moderate' if abs(r) > 0.4 else 'Weak'} "
            f"{'positive' if r > 0 else 'negative'} association."
        ))

    else:
        # Scatter matrix (SPLOM)
        # Drawn as ordinary scatter plots, not Plotly's WebGL-only Splom, so it shows
        # on machines without WebGL (virtual machines, remote desktops); histograms
        # on the diagonal.
        from plotly.subplots import make_subplots
        sub = df[variables].dropna()
        fig = make_subplots(rows=n_vars, cols=n_vars, horizontal_spacing=0.03,
                            vertical_spacing=0.03)
        for i, yv in enumerate(variables):
            for j, xv in enumerate(variables):
                if i == j:
                    trace = go.Histogram(x=sub[xv].tolist(), name=xv,
                                         marker=dict(color=_PRIMARY), opacity=0.75)
                else:
                    trace = go.Scatter(x=sub[xv].tolist(), y=sub[yv].tolist(),
                                       mode="markers", name=f"{yv} vs {xv}",
                                       marker=dict(color=_PRIMARY, size=3, opacity=0.5))
                fig.add_trace(trace, row=i + 1, col=j + 1)
                if i == n_vars - 1:
                    fig.update_xaxes(title_text=xv, row=i + 1, col=j + 1)
                if j == 0:
                    fig.update_yaxes(title_text=yv, row=i + 1, col=j + 1)
        fig.update_layout(showlegend=False)
        _dark(fig, height=max(500, 160 * n_vars), title="Scatter Matrix")
        blocks = [figure("Scatter Matrix", fig)]
        blocks.append(info(
            f"Scatter matrix for {n_vars} variables (N = {len(sub)}). "
            "Diagonal shows distributions; off-diagonal shows pairwise relationships."
        ))

    return result(
        "explore_scatter",
        f"Scatter Plot",
        blocks,
        dataset_id=dataset_id,
    )


def explore_corr_matrix(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    method: str = "pearson",
    **_,
) -> dict:
    """Correlation matrix table + heatmap."""
    if variables is None:
        raise ValueError("Select at least 2 numeric variables.")
    if isinstance(variables, str):
        variables = [variables]
    if len(variables) < 2:
        raise ValueError("Select at least 2 numeric variables.")

    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    sub = df[variables].apply(pd.to_numeric, errors="coerce").dropna()
    n = len(sub)
    if n < 3:
        raise ValueError("Need at least 3 complete observations.")

    method = method.lower().strip()
    if method not in ("pearson", "spearman", "kendall"):
        method = "pearson"

    corr = sub.corr(method=method)
    n_vars = len(variables)

    # Table rows
    rows = []
    for i, v in enumerate(variables):
        rows.append([v] + [round(corr.iloc[i, j], 4) for j in range(n_vars)])

    cols = [{"name": "Variable", "type": "str"}] + [
        {"name": v, "type": "float", "format": ".3f"} for v in variables
    ]

    blocks = [table(f"Correlation Matrix ({method.title()})", cols, rows,
                    footnote=f"n = {len(sub)} complete cases (listwise deletion across the selected variables).")]

    # Heatmap
    fig = go.Figure(data=go.Heatmap(
        z=corr.values.tolist(),
        x=variables, y=variables,
        colorscale="RdBu_r", zmid=0,
        text=[[f"{corr.iloc[i, j]:.3f}" for j in range(n_vars)] for i in range(n_vars)],
        texttemplate="%{text}",
        showscale=True,
    ))
    _dark(fig, height=max(400, 80 * n_vars + 100), title=f"Correlation Matrix ({method.title()})")
    blocks.append(figure(f"Correlation Matrix ({method.title()})", fig))

    # Assumption hint
    if method == "pearson":
        blocks.append(info(
            "Pearson correlation assumes linear relationship and bivariate normality. "
            "Use Spearman for monotonic or ordinal data."
        ))
    elif method == "spearman":
        blocks.append(info(
            "Spearman rank correlation assesses monotonic association. "
            "No assumption of linearity or normality."
        ))
    else:
        blocks.append(info(
            "Kendall's tau-b measures ordinal association. "
            "Preferred for small samples with many ties."
        ))

    return result(
        "explore_corr_matrix",
        f"Correlation Matrix ({method.title()})",
        blocks,
        dataset_id=dataset_id,
        
    )


# =====================================================================
# 4.1.4 Sub: Cross-tabulation
# =====================================================================

def explore_crosstab(
    df: pd.DataFrame,
    dataset_id: str,
    row: str | None = None,
    column: str | None = None,
    expected: bool = False,
    row_pct: bool = True,
    col_pct: bool = True,
    total_pct: bool = False,
    **_,
) -> dict:
    """Crosstabulation of two categorical variables."""
    if not row:
        raise ValueError("Select a row variable.")
    if not column:
        raise ValueError("Select a column variable.")
    if row not in df.columns:
        raise ValueError(f"Column not found: {row}")
    if column not in df.columns:
        raise ValueError(f"Column not found: {column}")

    sub = df[[row, column]].dropna()
    ct = pd.crosstab(sub[row], sub[column])
    observed = ct.values.astype(float)
    row_labels = [str(l) for l in ct.index]
    col_labels = [str(l) for l in ct.columns]

    # Build cell labels
    cell_rows = []
    for i, rl in enumerate(row_labels):
        for j, cl in enumerate(col_labels):
            obs = int(observed[i, j])
            parts = [str(obs)]
            if expected:
                exp_val = observed.sum(axis=1)[i] * observed.sum(axis=0)[j] / observed.sum()
                parts.append(f"E={exp_val:.1f}")
            if row_pct:
                row_total = observed[i, :].sum()
                parts.append(f"R={obs/row_total*100:.1f}%" if row_total else "R=0%")
            if col_pct:
                col_total = observed[:, j].sum()
                parts.append(f"C={obs/col_total*100:.1f}%" if col_total else "C=0%")
            if total_pct:
                total = observed.sum()
                parts.append(f"T={obs/total*100:.1f}%" if total else "T=0%")
            cell_rows.append([rl, cl, " | ".join(parts)])

    # Table
    cols = [
        {"name": row, "type": "str"},
        {"name": column, "type": "str"},
        {"name": "Cell", "type": "str"},
    ]

    blocks = [table("Crosstabulation", cols, cell_rows)]

    # Stacked bar
    fig = go.Figure()
    for j, cl in enumerate(col_labels):
        fig.add_trace(go.Bar(
            name=cl, x=row_labels, y=observed[:, j].tolist(),
            marker_color=_PALETTE[j % len(_PALETTE)],
        ))
    _dark(fig, height=420, title=f"Crosstabulation — {row} × {column}")
    fig.update_layout(
        barmode="stack", xaxis_title=row, yaxis_title="Count", showlegend=True,
    )
    blocks.append(figure(f"Crosstabulation — {row} × {column}", fig))

    # Chi-square suggestion
    blocks.append(info(
        f"Crosstabulation of {row} × {column} ({len(row_labels)}×{len(col_labels)}). "
        "Consider running Chi-Square Test of Independence for significance."
    ))


    return result(
        "explore_crosstab",
        f"Crosstabulation — {row} × {column}",
        blocks,
        dataset_id=dataset_id,
        
    )


# =====================================================================
# 4.1.5 Sub: Missing Data
# =====================================================================

def explore_missing(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    **_,
) -> dict:
    """Missing values profile — per-variable counts and patterns."""
    if variables is None:
        variables = list(df.columns)
    elif isinstance(variables, str):
        variables = [variables]
    if not variables:
        variables = list(df.columns)

    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    n = len(df)
    rows = []
    for v in variables:
        total = n
        missing = int(df[v].isna().sum())
        valid = total - missing
        pct = missing / total * 100 if total else 0
        dtype = str(df[v].dtype)
        rows.append([v, dtype, valid, missing, round(pct, 1)])

    cols = [
        {"name": "Variable", "type": "str"},
        {"name": "Type", "type": "str"},
        {"name": "N Valid", "type": "integer", "format": "d"},
        {"name": "N Missing", "type": "integer", "format": "d"},
        {"name": "% Missing", "type": "float", "format": ".1f"},
    ]

    blocks = [table("Missing Values Profile", cols, rows)]

    # Top missing patterns
    sub = df[variables]
    patterns = sub.isna().value_counts().head(10)
    pattern_rows = []
    for pat, cnt in patterns.items():
        if isinstance(pat, tuple):
            pat_str = ", ".join(
                f"{variables[i]}={'miss' if v else 'ok'}"
                for i, v in enumerate(pat)
            )
        else:
            pat_str = str(pat)
        pattern_rows.append([pat_str, int(cnt), round(cnt / n * 100, 1)])

    if pattern_rows:
        blocks.append(table(
            "Top Missing Patterns",
            [
                {"name": "Pattern", "type": "str"},
                {"name": "N", "type": "integer", "format": "d"},
                {"name": "%", "type": "float", "format": ".1f"},
            ],
            pattern_rows,
        ))

    # Heatmap of missingness
    miss_counts = [int(df[v].isna().sum()) for v in variables]
    if any(m > 0 for m in miss_counts):
        fig = go.Figure(data=go.Heatmap(
            z=[miss_counts], x=variables, y=["Missing"],
            colorscale="Reds", showscale=True,
            text=[[str(m) for m in miss_counts]],
            texttemplate="%{text}",
        ))
        _dark(fig, height=200, title="Missing Values Heatmap")
        blocks.append(figure("Missing Values Heatmap", fig))

    n_miss_vars = sum(1 for m in miss_counts if m > 0)
    blocks.append(info(
        f"Missing data profile for {len(variables)} variables. "
        f"{n_miss_vars} variable(s) have at least one missing value."
    ))

    if n_miss_vars > 0:
        blocks.append(info(
            "Missing values detected. Consider Data Preparation > Missing Data "
            "to drop cases (prep_drop_missing), impute values (prep_fill_missing), "
            "or create missing-value indicators (prep_missing_indicator)."
        ))

    return result(
        "explore_missing",
        "Missing Values Profile",
        blocks,
        dataset_id=dataset_id,
    )


# =====================================================================
# 4.1.6 Sub: Variable Overview
# =====================================================================

def explore_variable_overview(
    df: pd.DataFrame,
    dataset_id: str,
    **_,
) -> dict:
    """Data dictionary — variable type, N, missing, unique, example values."""
    n = len(df)
    rows = []
    for col in df.columns:
        s = df[col]
        dtype = str(s.dtype)
        missing = int(s.isna().sum())
        valid = n - missing
        n_unique = int(s.nunique())
        # Example values (up to 3)
        examples = s.dropna().unique()[:3]
        ex_str = ", ".join(str(v) for v in examples)
        if len(ex_str) > 50:
            ex_str = ex_str[:47] + "..."
        # Measurement level
        if pd.api.types.is_numeric_dtype(s):
            level = "Scale"
        elif pd.api.types.is_datetime64_any_dtype(s):
            level = "Date"
        elif n_unique <= 10:
            level = "Nominal"
        else:
            level = "Nominal"
        rows.append([col, level, dtype, valid, missing, n_unique, ex_str])

    cols = [
        {"name": "Variable", "type": "str"},
        {"name": "Level", "type": "str"},
        {"name": "Dtype", "type": "str"},
        {"name": "N Valid", "type": "integer", "format": "d"},
        {"name": "N Missing", "type": "integer", "format": "d"},
        {"name": "Unique", "type": "integer", "format": "d"},
        {"name": "Example", "type": "str"},
    ]

    blocks = [table("Variable Overview", cols, rows)]

    n_num = sum(1 for c in df.columns if pd.api.types.is_numeric_dtype(df[c]))
    n_cat = len(df.columns) - n_num
    blocks.append(info(
        f"Data dictionary for {len(df.columns)} variables "
        f"({n_num} numeric, {n_cat} categorical). "
        f"{n} rows in dataset."
    ))

    return result(
        "explore_variable_overview",
        "Data Dictionary / Variable Overview",
        blocks,
        dataset_id=dataset_id,
    )

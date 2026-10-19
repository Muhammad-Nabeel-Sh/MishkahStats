"""Result builders for the independence / autocorrelation / collinearity
diagnostics migrated from Python to R.

Each builder receives the raw R payload (``engine/r_scripts/diag_indep.R``) and
reproduces the *original* Python test's block layout (``engine/tests/diagnostics.py``)
so the UI is unchanged — only the numbers now come from R's canonical
implementation.  Registered through ``r_migration`` (which keeps a Python
fallback).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go

from results import (
    figure,
    format_p_value,
    info,
    result,
    step,
    success,
    table,
    warning,
)


def _f(x: Any, nd: int = 4) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if np.isnan(v):
        return "—"
    if np.isinf(v):
        return "∞" if v > 0 else "−∞"
    return f"{v:.{nd}f}"


_TITLES = {
    "durbin_watson": "Durbin-Watson Test (Autocorrelation)",
    "ljung_box": "Ljung-Box Test (Autocorrelation)",
    "breusch_godfrey": "Breusch-Godfrey Test (Serial Correlation)",
    "von_neumann": "von Neumann Ratio Test",
    "rainbow_test": "Rainbow Test (Linearity)",
    "reset_test": "Ramsey RESET Test",
    "chow_test": "Chow Test (Structural Break)",
    "kpss": "KPSS Test (Stationarity)",
    "adf": "Augmented Dickey-Fuller Test (Unit Root)",
    "pettitt": "Pettitt Test (Change Point)",
    "vif": "Variance Inflation Factor (Multicollinearity)",
    "tolerance": "Tolerance (Multicollinearity)",
    "condition_index": "Condition Index (Multicollinearity)",
}


def _resid_fig(resid, fitted, x_title="Order", y_title="Residual",
               title="Residuals over order") -> go.Figure:
    fig = go.Figure(go.Scatter(x=list(range(len(resid))), y=list(resid),
                               mode="lines+markers",
                               marker=dict(color="#E45756", size=4),
                               line=dict(color="#E45756")))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title=x_title, yaxis_title=y_title, title=title)
    return fig


def _series_fig(values, title="Series", dv="value") -> go.Figure:
    fig = go.Figure(go.Scatter(x=list(range(len(values))), y=list(values),
                               mode="lines+markers",
                               marker=dict(color="#4C78A8", size=4),
                               line=dict(color="#4C78A8")))
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Order", yaxis_title=dv, title=title)
    return fig


def _resid_vs_fitted(fitted, resid) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(fitted), y=list(resid), mode="markers",
                             marker=dict(color="#4C78A8", size=6), name="Residuals"))
    fig.add_hline(y=0, line_dash="dash", line_color="#E45756")
    fig.update_layout(template="plotly_dark", height=380,
                      xaxis_title="Fitted values", yaxis_title="Residuals",
                      title="Residuals vs fitted")
    return fig


def _assemble_durbin_watson(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    d = r.get("d")
    autocorr = ("Positive" if (d is not None and d < 1.5)
                else "Negative" if (d is not None and d > 2.5)
                else "No significant")
    blocks = [
        table("Durbin-Watson Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["d", _f(d)], ["Interpretation", autocorr],
               ["n", str(r.get("n"))],
               ["Predictors", str(int(r.get("predictors") or 0))]]),
    ]
    if d is not None and d < 1.5:
        blocks.append(warning(f"d = {d:.3f} suggests positive autocorrelation."))
    elif d is not None and d > 2.5:
        blocks.append(warning(f"d = {d:.3f} suggests negative autocorrelation."))
    else:
        blocks.append(success(f"d = {_f(d, 3)} — residuals appear independent."))
    resid = list(r.get("residuals") or [])
    if resid:
        blocks.append(figure("Residuals over order",
                             _resid_fig(resid, r.get("fitted"))))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the residuals are uncorrelated} \quad \text{vs} \quad H_1: \text{they are autocorrelated}"),
        step(2, "Fit the linear model and extract the residuals",
             r"e_t = y_t - \hat{y}_t, \qquad \hat{y} = \hat{\beta}_0 + \hat{\beta}_1 x",
             subresult=f"n = {r.get('n')} residuals."),
        step(3, "Compute the Durbin-Watson statistic",
             rf"d = \frac{{\sum_{{t=2}}^{{n}} (e_t - e_{{t-1}})^2}}{{\sum_{{t=1}}^{{n}} e_t^2}} = {_f(d)}"),
        step(4, "Interpret the statistic",
             rf"d = {_f(d)} \rightarrow \text{{{autocorr.lower()} autocorrelation}} \quad (d \approx 2 \text{{ means no autocorrelation}})",
             subresult="d < 1.5 suggests positive autocorrelation; d > 2.5 suggests negative autocorrelation."),
    ]
    return result("durbin_watson", _TITLES["durbin_watson"], blocks, steps=steps)


def _assemble_ljung_box(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    q = r.get("q")
    lags = r.get("lags")
    p = r.get("p_value")
    blocks = [
        table("Ljung-Box Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Q", _f(q)], ["p-value", format_p_value(p)],
               ["Lags", str(lags)], ["n", str(r.get("n"))]]),
    ]
    blocks.append(
        success(f"Reject H₀ — autocorrelation present up to lag {lags} (p < {alpha}).")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — no autocorrelation up to lag {lags} (α = {alpha})."))
    values = list(r.get("values") or [])
    if values:
        blocks.append(figure("Series plot",
                             _series_fig(values, "Series", str(params.get("dv") or "value"))))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \rho_1 = \dots = \rho_{{{lags}}} = 0 \quad \text{{vs}} \quad H_1: \text{{some autocorrelation is non-zero}}"),
        step(2, "Estimate the autocorrelations",
             r"r_k = \frac{\sum_{t=k+1}^{n}(x_t - \bar{x})(x_{t-k} - \bar{x})}{\sum_{t=1}^{n}(x_t - \bar{x})^2}",
             subresult=f"n = {r.get('n')}, tested up to lag {lags}."),
        step(3, "Form the Ljung-Box statistic",
             rf"Q = n(n+2)\sum_{{k=1}}^{{{lags}}} \frac{{r_k^2}}{{n-k}} = {_f(q)} \sim \chi^2_{{{lags}}}"),
        step(4, "Find the p-value", rf"p = P(\chi^2_{{{lags}}} > Q) = {_f(p, 6)}"),
        step(5, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."
              if (p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("ljung_box", _TITLES["ljung_box"], blocks, steps=steps)


def _assemble_breusch_godfrey(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    lm, lm_p = r.get("lm"), r.get("lm_p")
    fv, fv_p = r.get("f"), r.get("f_p")
    lags = r.get("lags")
    blocks = [
        table("Breusch-Godfrey Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["LM", _f(lm)], ["LM p-value", format_p_value(lm_p)],
               ["F", _f(fv)], ["F p-value", format_p_value(fv_p)],
               ["Lags", str(lags)]]),
    ]
    blocks.append(
        success(f"Reject H₀ — serial correlation present up to lag {lags} (p < {alpha}).")
        if (lm_p is not None and lm_p < alpha)
        else info(f"Fail to reject H₀ — no serial correlation up to lag {lags} (α = {alpha})."))
    fitted, resid = list(r.get("fitted") or []), list(r.get("residuals") or [])
    if fitted and resid:
        blocks.append(figure("Residuals vs fitted", _resid_vs_fitted(fitted, resid)))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no serial correlation}} \quad \text{{vs}} \quad H_1: \text{{serial correlation up to lag }} {lags}"),
        step(2, "Regress the residuals on their lagged values",
             r"e_t = \alpha_0 + \sum_{j=1}^{q} \alpha_j e_{t-j} + \sum_k \beta_k x_{tk} + u_t"),
        step(3, "Form the LM statistic",
             rf"LM = n \cdot R^2_{{aux}} = {_f(lm)} \sim \chi^2_{{{lags}}}"),
        step(4, "Find the p-value",
             rf"p = P(\chi^2_{{{lags}}} > {_f(lm)}) = {_f(lm_p, 6)}"),
        step(5, "F variant", rf"F = {_f(fv)}, \qquad p_F = {_f(fv_p, 6)}"),
        step(6, "Decision",
             (rf"p = {_f(lm_p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."
              if (lm_p is not None and lm_p < alpha)
              else rf"p = {_f(lm_p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("breusch_godfrey", _TITLES["breusch_godfrey"], blocks, steps=steps)


def _assemble_von_neumann(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    v, z, p = r.get("v"), r.get("z"), r.get("p_value")
    blocks = [
        table("von Neumann Ratio Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["V", _f(v)], ["z", _f(z)],
               ["p-value", format_p_value(p)], ["n", str(r.get("n"))]]),
    ]
    blocks.append(
        success(f"Reject H₀ — sequence is not random (p < {alpha}).")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — sequence is consistent with randomness (α = {alpha})."))
    values = list(r.get("values") or [])
    if values:
        blocks.append(figure("Sequence plot",
                             _series_fig(values, "Sequence", str(params.get("dv") or "value"))))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the sequence is random} \quad \text{vs} \quad H_1: \text{it is not}"),
        step(2, "Compute the mean square successive difference and the variance",
             r"\delta^2 = \frac{\sum_{i=1}^{n-1}(x_{i+1} - x_i)^2}{n-1}, \qquad s^2 = \frac{\sum_{i=1}^{n}(x_i - \bar{x})^2}{n-1}",
             subresult=f"n = {r.get('n')}."),
        step(3, "Form the von Neumann ratio",
             rf"V = \frac{{\delta^2}}{{s^2}} = {_f(v)}"),
        step(4, "Standardize the statistic",
             rf"z = \frac{{V - 2}}{{\sqrt{{4(n-2)/(n^2-1)}}}} = {_f(z)}"),
        step(5, "Find the p-value", rf"p = 2(1 - \Phi(|z|)) = {_f(p, 6)}"),
        step(6, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."
              if (p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("von_neumann", _TITLES["von_neumann"], blocks, steps=steps)


def _assemble_rainbow(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    f_stat, p = r.get("f"), r.get("p_value")
    finite = f_stat is not None and np.isfinite(f_stat)
    blocks = [
        table("Rainbow Test (linearity)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", _f(f_stat) if finite else "N/A"],
               ["p-value", format_p_value(p) if finite else "N/A"],
               ["RSS full", _f(r.get("rss_full"), 2)],
               ["RSS center", _f(r.get("rss_center"), 2)]]),
    ]
    if finite and p is not None:
        blocks.append(
            success(f"Reject H₀ — relationship may be non-linear (p < {alpha}).")
            if p < alpha
            else info(f"Fail to reject H₀ — linear model is adequate (α = {alpha})."))
    xs = list(r.get("x") or [])
    ys = list(r.get("y") or [])
    center = [int(i) - 1 for i in (r.get("center_index") or [])]
    if xs and ys:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", name="Observed",
                                 marker=dict(color="#4C78A8", size=5, opacity=0.7)))
        if r.get("slope") is not None:
            x_line = [min(xs), max(xs)]
            b, m = r.get("intercept") or 0.0, r.get("slope") or 0.0
            fig.add_trace(go.Scatter(x=x_line, y=[b + m * t for t in x_line],
                                     mode="lines", name="Linear fit",
                                     line=dict(color="#E45756", width=3)))
        cx = [xs[i] for i in center if 0 <= i < len(xs)]
        cy = [ys[i] for i in center if 0 <= i < len(ys)]
        if cx:
            fig.add_trace(go.Scatter(x=cx, y=cy, mode="markers",
                                     name="Central observations",
                                     marker=dict(color="#F58518", size=8, symbol="circle-open")))
        fig.update_layout(template="plotly_dark", height=400,
                          xaxis_title=str(r.get("predictor") or params.get("predictor")),
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Rainbow test — linear fit")
        blocks.append(figure("Rainbow plot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the relationship is linear} \quad \text{vs} \quad H_1: \text{the relationship is non-linear}"),
        step(2, "Fit the model on the full sample",
             r"RSS_{full} = \sum_{i=1}^{n} (y_i - \hat{y}_i)^2",
             subresult=f"RSS_full = {_f(r.get('rss_full'), 2)} over n = {r.get('n')} observations."),
        step(3, "Fit the model on the central observations only",
             r"\text{Sort by } x \text{ and drop } n_c = \max(n/3, k+1) \text{ from each end}",
             subresult=f"Central subset: {len(center)} observations, RSS_center = {_f(r.get('rss_center'), 2)}."),
        step(4, "Compare the two fits with an F test",
             rf"F = \frac{{(RSS_{{full}} - RSS_{{center}})/df_1}}{{RSS_{{center}}/df_2}} = {_f(f_stat)}",
             subresult=(f"df1 = {r.get('df1')}, df2 = {r.get('df2')}." if finite
                        else "Not enough central observations to compute the F statistic.")),
        step(5, "Find the p-value",
             (rf"p = P(F_{{{r.get('df1')}, {r.get('df2')}}} > {_f(f_stat)}) = {_f(p, 6)}" if finite
              else r"p = \text{N/A}")),
        step(6, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0."
              if (finite and p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0."
              if finite else r"\text{Insufficient central observations to reach a conclusion.}")),
    ]
    return result("rainbow_test", _TITLES["rainbow_test"], blocks, steps=steps)


def _assemble_reset(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    f_stat, p = r.get("f"), r.get("p_value")
    blocks = [
        table("Ramsey RESET Test",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["F", _f(f_stat)], ["p-value", format_p_value(p)],
               ["df", f"{int(r.get('df_num') or 0)}, {int(r.get('df_denom') or 0)}"]]),
    ]
    blocks.append(
        success(f"Reject H₀ — model is misspecified (omitted non-linear terms), p < {alpha}.")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — linear specification is adequate (α = {alpha})."))
    fitted, resid = list(r.get("fitted") or []), list(r.get("residuals") or [])
    if fitted and resid:
        blocks.append(figure("Residuals vs fitted", _resid_vs_fitted(fitted, resid)))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the model is correctly specified (linear)} \quad \text{vs} \quad H_1: \text{it is misspecified}"),
        step(2, "Augment the regression with powers of the fitted values",
             r"y_i = \beta_0 + \sum_j \beta_j x_{ij} + \gamma_2 \hat{y}_i^2 + \gamma_3 \hat{y}_i^3 + \varepsilon_i"),
        step(3, "Test the added terms jointly",
             rf"F = {_f(f_stat)}, \qquad df = ({int(r.get('df_num') or 0)}, {int(r.get('df_denom') or 0)})"),
        step(4, "Find the p-value", rf"p = {_f(p, 6)}"),
        step(5, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (add non-linear terms).}}"
              if (p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (linear model adequate).}}")),
    ]
    return result("reset_test", _TITLES["reset_test"], blocks, steps=steps)


def _assemble_chow(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    p = r.get("p_value")
    brk = r.get("brk")
    k = int(r.get("df_num") or 0)
    df_denom = int(r.get("df_denom") or 0)
    blocks = [
        table("Chow Test (structural break)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Break row", str(brk)], ["F", _f(r.get("f"))],
               ["df", f"{k}, {df_denom}"], ["p-value", format_p_value(p)],
               ["RSS pooled", _f(r.get("rss_pooled"), 2)],
               ["RSS segment 1 + 2", _f(r.get("rss_segments"), 2)]]),
    ]
    blocks.append(
        success(f"Reject H₀ — the relationship changes at row {brk} (p < {alpha}).")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — no structural break detected (α = {alpha})."))
    values = list(r.get("values") or [])
    if values:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(len(values))), y=values, mode="markers",
                                 marker=dict(color="#4C78A8", size=5), name="Observed"))
        fig.add_vline(x=float(brk) - 0.5, line_dash="dash", line_color="#E45756",
                      annotation_text=f"Break at row {brk}")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Row",
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Chow test — break point")
        blocks.append(figure("Break point", fig))
    steps = [
        step(1, "State the hypotheses",
             rf"H_0: \text{{no structural break at row }} {brk} \quad \text{{vs}} \quad H_1: \text{{a break occurs there}}"),
        step(2, "Fit the pooled and the two segment regressions",
             r"\text{Pooled } y = X\beta + \varepsilon, \qquad \text{Segment 1 } y_1 = X_1\beta_1 + \varepsilon_1, \qquad \text{Segment 2 } y_2 = X_2\beta_2 + \varepsilon_2"),
        step(3, "Compare the residual sums of squares",
             table={"columns": ["Model", "RSS"],
                    "data": [["Pooled", _f(r.get("rss_pooled"), 2)],
                             ["Segment 1", _f(r.get("rss1"), 2)],
                             ["Segment 2", _f(r.get("rss2"), 2)]]}),
        step(4, "Compute the Chow F statistic",
             rf"F = \frac{{(RSS_p - (RSS_1 + RSS_2))/k}}{{(RSS_1 + RSS_2)/(n - 2k)}} = {_f(r.get('f'))}, \qquad df = ({k}, {df_denom})",
             subresult=f"Break fraction {params.get('break_frac')} places the split at row {brk}."),
        step(5, "Find the p-value",
             rf"p = P(F_{{{k}, {df_denom}}} > {_f(r.get('f'))}) = {_f(p, 6)}"),
        step(6, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (structural break).}}"
              if (p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (no break).}}")),
    ]
    return result("chow_test", _TITLES["chow_test"], blocks, steps=steps)


def _assemble_kpss(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p = r.get("statistic"), r.get("p_value")
    blocks = [
        table("KPSS Test (stationarity)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["KPSS statistic", _f(stat)], ["p-value", _f(p)],
               ["Lags", str(r.get("lags"))],
               ["10% critical", _f(r.get("crit_10"))],
               ["5% critical", _f(r.get("crit_5"))],
               ["1% critical", _f(r.get("crit_1"))]]),
    ]
    blocks.append(
        success(f"Reject H₀ — series is not stationary (p < {alpha}).")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — series is stationary (α = {alpha})."))
    values = list(r.get("values") or [])
    if values:
        fig = go.Figure(go.Scatter(x=list(range(len(values))), y=values, mode="lines",
                                   line=dict(color="#4C78A8")))
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                          yaxis_title=str(params.get("dv") or "value"), title="Series")
        blocks.append(figure("Series plot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the series is stationary (level or trend)} \quad \text{vs} \quad H_1: \text{it has a unit root}"),
        step(2, "Form the partial sums of the demeaned series",
             r"S_t = \sum_{i=1}^{t} (x_i - \bar{x})"),
        step(3, "Compute the KPSS statistic",
             r"KPSS = \frac{1}{n^2}\sum_{t=1}^{n}\frac{S_t^2}{\hat{\sigma}^2}",
             subresult=f"KPSS = {_f(stat)}, using {r.get('lags')} Newey-West lag(s)."),
        step(4, "Compare with the critical values",
             table={"columns": ["Significance", "Critical value"],
                    "data": [["10%", _f(r.get("crit_10"))], ["5%", _f(r.get("crit_5"))],
                             ["1%", _f(r.get("crit_1"))]]}),
        step(5, "Decision",
             (rf"p = {_f(p)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (non-stationary).}}"
              if (p is not None and p < alpha)
              else rf"p = {_f(p)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (stationary).}}")),
    ]
    return result("kpss", _TITLES["kpss"], blocks, steps=steps)


def _assemble_adf(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    stat, p = r.get("statistic"), r.get("p_value")
    blocks = [
        table("Augmented Dickey-Fuller Test (unit root)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["ADF statistic", _f(stat)], ["p-value", _f(p)],
               ["Lags", str(r.get("lags"))], ["n", str(r.get("n"))],
               ["1% critical", _f(r.get("crit_1"))],
               ["5% critical", _f(r.get("crit_5"))],
               ["10% critical", _f(r.get("crit_10"))]]),
    ]
    blocks.append(
        success(f"Reject H₀ — series is stationary (no unit root, p < {alpha}).")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — unit root present, series is non-stationary (α = {alpha})."))
    values = list(r.get("values") or [])
    if values:
        fig = go.Figure(go.Scatter(x=list(range(len(values))), y=values, mode="lines",
                                   line=dict(color="#4C78A8")))
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                          yaxis_title=str(params.get("dv") or "value"), title="Series")
        blocks.append(figure("Series plot", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the series has a unit root (non-stationary)} \quad \text{vs} \quad H_1: \text{it is stationary}"),
        step(2, "Estimate the augmented Dickey-Fuller regression",
             r"\Delta y_t = \alpha + \gamma y_{t-1} + \sum_{i=1}^{k}\delta_i \Delta y_{t-i} + \varepsilon_t"),
        step(3, "Compute the test statistic",
             rf"ADF = \frac{{\hat{{\gamma}}}}{{SE(\hat{{\gamma}})}} = {_f(stat)}",
             subresult=f"{r.get('lags')} lag(s) with {r.get('n')} observations."),
        step(4, "Compare with the critical values",
             table={"columns": ["Significance", "Critical value"],
                    "data": [["1%", _f(r.get("crit_1"))], ["5%", _f(r.get("crit_5"))],
                             ["10%", _f(r.get("crit_10"))]]}),
        step(5, "Find the p-value", rf"p = {_f(p, 6)}"),
        step(6, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (stationary).}}"
              if (p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0 \text{{ (unit root).}}")),
    ]
    return result("adf", _TITLES["adf"], blocks, steps=steps)


def _assemble_pettitt(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    k_stat, cp, p = r.get("k"), r.get("change_point"), r.get("p_value")
    blocks = [
        table("Pettitt Test (change point)",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["K", _f(k_stat, 1)],
               ["Change point (row)", str(cp)],
               ["p-value", format_p_value(p)], ["n", str(r.get("n"))]]),
    ]
    blocks.append(
        success(f"Reject H₀ — a change point is detected around row {cp} (p < {alpha}).")
        if (p is not None and p < alpha)
        else info(f"Fail to reject H₀ — no change point detected (α = {alpha})."))
    values = list(r.get("values") or [])
    if values and cp is not None:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(len(values))), y=values, mode="lines+markers",
                                 marker=dict(color="#4C78A8", size=4),
                                 line=dict(color="#4C78A8")))
        fig.add_vline(x=float(cp) - 1, line_dash="dash", line_color="#E45756",
                      annotation_text=f"Change point (row {cp})")
        fig.update_layout(template="plotly_dark", height=380, xaxis_title="Order",
                          yaxis_title=str(params.get("dv") or "value"),
                          title="Series with detected change point")
        blocks.append(figure("Change point", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the series is homogeneous (no change point)} \quad \text{vs} \quad H_1: \text{a change point exists}"),
        step(2, "Accumulate the sign differences for every candidate change point",
             r"U_t = \sum_{i=1}^{t}\sum_{j=t+1}^{n} \operatorname{sign}(x_i - x_j), \qquad K = \max_t |U_t|"),
        step(3, "Locate the maximum",
             rf"K = {_f(k_stat, 1)} \text{{ at row }} {cp} \quad (n = {r.get('n')})"),
        step(4, "Approximate the p-value",
             rf"p = 2 \exp\left(\frac{{-6K^2}}{{n^3 + n^2}}\right) = {_f(p, 6)}"),
        step(5, "Decision",
             (rf"p = {_f(p, 6)} < \alpha = {alpha} \rightarrow \text{{reject }} H_0 \text{{ (change point detected).}}"
              if (p is not None and p < alpha)
              else rf"p = {_f(p, 6)} \geq \alpha = {alpha} \rightarrow \text{{fail to reject }} H_0.")),
    ]
    return result("pettitt", _TITLES["pettitt"], blocks, steps=steps)


def _assemble_vif(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    names = list(r.get("predictors") or [])
    vifs = list(r.get("vif") or [])
    tol = list(r.get("tolerance") or [])
    rows, n_severe, n_mod = [], 0, 0
    for i, nm in enumerate(names):
        v = float(vifs[i])
        sev = "Severe" if v > 10 else "Moderate" if v > 5 else "None"
        n_severe += 1 if v > 10 else 0
        n_mod += 1 if 5 < v <= 10 else 0
        rows.append([str(nm), v, tol[i] if i < len(tol) else 1.0 / v, sev])
    blocks = [
        table("Variance Inflation Factors",
              [{"name": "Predictor", "type": "str"},
               {"name": "VIF", "type": "float", "format": ".3f"},
               {"name": "Tolerance", "type": "float", "format": ".4f"},
               {"name": "Collinearity", "type": "str"}],
              rows,
              footnote="VIF > 5 moderate; VIF > 10 severe."),
    ]
    if n_severe:
        blocks.append(warning(f"{n_severe} predictor(s) show severe multicollinearity (VIF > 10)."))
    elif n_mod:
        blocks.append(info("Moderate multicollinearity (VIF > 5) — investigate further."))
    else:
        blocks.append(success("No concerning multicollinearity detected."))
    corr = list(r.get("corr") or [])
    if corr and names:
        fig = go.Figure(data=go.Heatmap(
            z=corr, x=names, y=names, colorscale="RdBu_r", zmin=-1, zmax=1,
            text=np.round(np.asarray(corr, dtype=float), 2), texttemplate="%{text}"))
        fig.update_layout(template="plotly_dark", height=420,
                          title="Predictor correlation matrix")
        blocks.append(figure("Correlation matrix", fig))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the predictors are not collinear} \quad \text{vs} \quad H_1: \text{collinearity is present}"),
        step(2, "Regress each predictor on the others and compute R²",
             r"R_j^2 \text{ from } x_j \sim x_k, \qquad VIF_j = \frac{1}{1 - R_j^2}"),
        step(3, "Compute the variance inflation factors and tolerances",
             table={"columns": ["Predictor", "VIF", "Tolerance", "Collinearity"],
                    "data": [[r0[0], _f(r0[1], 3), _f(r0[2], 4), str(r0[3])] for r0 in rows]}),
        step(4, "Decision",
             (rf"{n_severe} \text{{ predictor(s) show severe multicollinearity (VIF > 10).}}"
              if n_severe else
              (r"\text{Moderate multicollinearity (VIF > 5) — investigate further.}"
               if n_mod else r"\text{No concerning multicollinearity detected.}"))),
    ]
    return result("vif", _TITLES["vif"], blocks, steps=steps)


def _assemble_tolerance(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    names = list(r.get("predictors") or [])
    tols = list(r.get("tolerance") or [])
    vifs = list(r.get("vif") or [])
    rows, n_low = [], 0
    for i, nm in enumerate(names):
        t = float(tols[i])
        v = vifs[i] if i < len(vifs) else (1.0 / t if t > 0 else float("inf"))
        status = "Low" if t < 0.2 else "Acceptable"
        n_low += 1 if t < 0.2 else 0
        rows.append([str(nm), t, v, status])
    blocks = [
        table("Tolerance Values",
              [{"name": "Predictor", "type": "str"},
               {"name": "Tolerance", "type": "float", "format": ".4f"},
               {"name": "VIF", "type": "float", "format": ".3f"},
               {"name": "Status", "type": "str"}],
              rows,
              footnote="Tolerance = 1/VIF. Tolerance < 0.2 indicates potential multicollinearity."),
    ]
    if n_low:
        blocks.append(warning(
            f"{n_low} predictor(s) have tolerance < 0.2 (VIF > 5), indicating multicollinearity."))
    else:
        blocks.append(success("All predictors have acceptable tolerance values (≥ 0.2)."))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the predictors are not collinear} \quad \text{vs} \quad H_1: \text{collinearity is present}"),
        step(2, "Regress each predictor on the others and compute its R²",
             r"R_j^2 \text{ from } x_j \sim x_k, \qquad T_j = 1 - R_j^2 = \frac{1}{VIF_j}"),
        step(3, "Compute the tolerance for each predictor",
             table={"columns": ["Predictor", "Tolerance", "VIF", "Status"],
                    "data": [[r0[0], _f(r0[1], 4), _f(r0[2], 3), str(r0[3])] for r0 in rows]}),
        step(4, "Apply the threshold",
             rf"T_j < 0.2 \Leftrightarrow VIF_j > 5, \qquad n = {r.get('n')}, p = {r.get('p')}",
             subresult=f"{n_low} predictor(s) fall below 0.2."),
        step(5, "Decision",
             (rf"{n_low} predictor(s) with T < 0.2 \rightarrow \text{{multicollinearity to address.}}"
              if n_low else
              r"\text{All } T_j \geq 0.2 \rightarrow \text{no concerning multicollinearity.}")),
    ]
    return result("tolerance", _TITLES["tolerance"], blocks, steps=steps)


def _assemble_condition_index(r: dict[str, Any], params: dict[str, Any]) -> dict:
    alpha = float(params.get("alpha") or 0.05)
    indices = list(r.get("indices") or [])
    cond_number = r.get("condition_number")
    sev = "Severe" if cond_number > 100 else "Moderate" if cond_number > 30 else "None"
    blocks = [
        table("Condition Indices",
              [{"name": "Dimension", "type": "int"},
               {"name": "Condition index", "type": "float", "format": ".3f"}],
              [[i + 1, float(v)] for i, v in enumerate(indices)]),
        table("Summary",
              [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
              [["Condition number", _f(cond_number, 2)],
               ["Interpretation", sev]]),
    ]
    if cond_number > 100:
        blocks.append(warning("Severe multicollinearity (condition number > 100)."))
    elif cond_number > 30:
        blocks.append(info("Moderate multicollinearity (condition number > 30)."))
    else:
        blocks.append(success("No concerning multicollinearity (condition number ≤ 30)."))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the predictors are not collinear} \quad \text{vs} \quad H_1: \text{collinearity is present}"),
        step(2, "Decompose the design matrix with the SVD",
             r"X = U D V^{T}, \qquad \kappa_j = \frac{s_{\max}}{s_j}",
             subresult=f"Design matrix: {r.get('n')} rows, {r.get('p')} columns."),
        step(3, "Condition indices per dimension",
             table={"columns": ["Dimension", "Condition index"],
                    "data": [[str(i + 1), _f(v, 3)] for i, v in enumerate(indices)]}),
        step(4, "Condition number and interpretation",
             rf"\kappa = \frac{{s_{{\max}}}}{{s_{{\min}}}} = {_f(cond_number, 2)}",
             subresult=f"Interpretation: {sev}. $\\kappa > 30$ moderate; $\\kappa > 100$ severe."),
        step(5, "Decision",
             (r"\kappa > 100 \rightarrow \text{severe multicollinearity; revise the predictor set.}"
              if cond_number > 100 else
              (r"30 < \kappa \leq 100 \rightarrow \text{moderate multicollinearity; investigate further.}"
               if cond_number > 30 else
               r"\kappa \leq 30 \rightarrow \text{no concerning multicollinearity.}"))),
    ]
    return result("condition_index", _TITLES["condition_index"], blocks, steps=steps)


_BUILDERS = {
    "durbin_watson": _assemble_durbin_watson,
    "ljung_box": _assemble_ljung_box,
    "breusch_godfrey": _assemble_breusch_godfrey,
    "von_neumann": _assemble_von_neumann,
    "rainbow_test": _assemble_rainbow,
    "reset_test": _assemble_reset,
    "chow_test": _assemble_chow,
    "kpss": _assemble_kpss,
    "adf": _assemble_adf,
    "pettitt": _assemble_pettitt,
    "vif": _assemble_vif,
    "tolerance": _assemble_tolerance,
    "condition_index": _assemble_condition_index,
}


def assemble(action: str, r: dict[str, Any], params: dict[str, Any]) -> dict:
    """Build the result for the R-backed diagnostics independence actions."""
    builder = _BUILDERS.get(action)
    if builder is None:
        raise ValueError(f"unknown diagnostics action: {action}")
    return builder(r, params)


MIGRATIONS: dict[str, dict[str, Any]] = {
    "durbin_watson": {
        "action": "durbin_watson",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "ljung_box": {
        "action": "ljung_box",
        "roles": ["dv"],
        "options": ["lags", "alpha"],
        "builder": assemble,
    },
    "breusch_godfrey": {
        "action": "breusch_godfrey",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["lags", "alpha"],
        "builder": assemble,
    },
    "von_neumann": {
        "action": "von_neumann",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "rainbow_test": {
        "action": "rainbow_test",
        "roles": ["dv", "predictor"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "reset_test": {
        "action": "reset_test",
        "roles": ["dv"],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "chow_test": {
        "action": "chow_test",
        "roles": ["dv", "predictor"],
        "options": ["break_frac", "alpha"],
        "builder": assemble,
    },
    "kpss": {
        "action": "kpss",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "adf": {
        "action": "adf",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "pettitt": {
        "action": "pettitt",
        "roles": ["dv"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "vif": {
        "action": "vif",
        "roles": [],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "tolerance": {
        "action": "tolerance",
        "roles": [],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
    "condition_index": {
        "action": "condition_index",
        "roles": [],
        "multi": ["predictors"],
        "options": ["alpha"],
        "builder": assemble,
    },
}

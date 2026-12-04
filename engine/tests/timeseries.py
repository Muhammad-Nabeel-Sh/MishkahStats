"""Time-series modelling & forecasting (P1 core).

ARIMA/SARIMA, Holt–Winters exponential smoothing, and seasonal decomposition
(with ACF/PACF). Pure Python (statsmodels).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.stattools import acf, pacf
from statsmodels.stats.diagnostic import acorr_ljungbox

from results import figure, format_p_value, info, result, step, success, table, warning, num


def _series(df, value, time_col=None):
    if value not in df.columns:
        raise ValueError(f"Column not found: {value}")
    cols = [value] + ([time_col] if time_col and time_col in df.columns else [])
    sub = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    if time_col and time_col in sub.columns:
        sub = sub.sort_values(time_col)
    y = sub[value].to_numpy(float)
    if len(y) < 12:
        raise ValueError("Need at least 12 ordered observations for time-series modelling.")
    t = sub[time_col].to_numpy(float) if time_col and time_col in sub.columns else np.arange(len(y))
    return y, t


def arima_forecast(df, dataset_id, value, time_col=None, p: int = 1, d: int = 1, q: int = 1,
                   P: int = 0, D: int = 0, Q: int = 0, s: int = 0, steps: int = 10,
                   auto: bool = False, alpha: float = 0.05, **_):
    y, t = _series(df, value, time_col)
    steps = int(max(1, min(steps, 200)))

    order = (int(p), int(d), int(q))
    seasonal_order = (int(P), int(D), int(Q), int(s))
    from statsmodels.tsa.arima.model import ARIMA

    if auto:
        # d first, by KPSS (H0: level-stationary), as auto.arima does; AICs are only
        # comparable between models fitted to the same (equally differenced) series.
        from statsmodels.tsa.stattools import kpss

        import warnings as _w
        with _w.catch_warnings():
            _w.simplefilter("ignore")
            dd = 0 if kpss(y, regression="c", nlags="auto")[1] > 0.05 else 1
        best = None
        for pp in range(3):
            for qq in range(3):
                try:
                    m = ARIMA(y, order=(pp, dd, qq), trend="c" if dd == 0 else "n").fit()
                    if best is None or m.aic < best[1]:
                        best = ((pp, dd, qq), m.aic)
                except Exception:
                    continue
        if best is not None:
            order = best[0]

    # Exact maximum likelihood (state space with stationary initialisation), as R's
    # arima(method = "ML"); a constant only when the series is not differenced.
    has_diff = order[1] > 0 or seasonal_order[1] > 0
    model = ARIMA(y, order=order, seasonal_order=seasonal_order, trend="n" if has_diff else "c")
    import warnings as _w2
    with _w2.catch_warnings():
        _w2.simplefilter("ignore")
        res = model.fit()
    fc = res.get_forecast(steps=steps)
    mean = np.asarray(fc.predicted_mean)
    ci = np.asarray(fc.conf_int(alpha=alpha))
    lo = ci[:, 0]
    hi = ci[:, 1]

    # The first d (+ seasonal) residuals are start-up values of the differenced model.
    lb = acorr_ljungbox(np.asarray(res.resid)[order[1] + seasonal_order[1] * max(seasonal_order[3], 1):], lags=[10], return_df=True,
                        model_df=order[0] + order[2] + seasonal_order[0] + seasonal_order[2])
    lb_p = float(lb["lb_pvalue"].iloc[0])

    names = list(getattr(res.model, "param_names", []))
    pvals = np.asarray(res.params).ravel()
    bvals = np.asarray(getattr(res, "bse", np.full(pvals.shape, np.nan))).ravel()
    rows = [
        [names[i] if i < len(names) else f"param{i + 1}", float(pvals[i]),
         float(bvals[i]) if i < len(bvals) else float("nan")]
        for i in range(len(pvals))
    ]

    blocks = [
        table(
            f"ARIMA{order}{('×' + str(seasonal_order)) if s else ''} coefficients",
            [{"name": "Parameter", "type": "str"}, {"name": "Estimate", "type": "float", "format": ".4f"},
             {"name": "SE", "type": "float", "format": ".4f"}],
            rows,
            footnote=f"n = {len(y)} · AIC = {res.aic:.2f} · BIC = {res.bic:.2f}",
        ),
        table(
            "Model diagnostics",
            [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}],
            [["AIC", num(res.aic, ".2f")], ["BIC", num(res.bic, ".2f")],
             ["Ljung–Box p (lag 10)", format_p_value(lb_p)]],
            footnote="Ljung–Box p > .05 suggests the residuals are not autocorrelated (good).",
        ),
    ]

    xs = np.arange(len(y))
    fx = np.arange(len(y), len(y) + steps)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=y, mode="lines", name="Observed"))
    fig.add_trace(go.Scatter(x=fx, y=mean, mode="lines", name="Forecast",
                             line=dict(color="#f58518", width=3)))
    fig.add_trace(go.Scatter(x=np.concatenate([fx, fx[::-1]]),
                             y=np.concatenate([hi, lo[::-1]]), fill="toself",
                             fillcolor="rgba(245,133,24,0.2)", line=dict(width=0),
                             name=f"{int((1 - alpha) * 100)}% interval"))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title="time",
                      yaxis_title=value, title=f"ARIMA{order} forecast ({steps} steps)")
    blocks.append(figure("Forecast", fig))

    if lb_p < 0.05:
        blocks.append(warning(f"Residual autocorrelation remains (Ljung–Box p = {lb_p:.3f}); "
                              "consider a different order."))
    else:
        blocks.append(success(f"Forecast produced; residuals pass the Ljung–Box check (p = {lb_p:.3f})."))

    steps_list = [
        step(1, "Difference to stationarity", subresult=f"d = {order[1]}, D = {seasonal_order[1]}, s = {s}"),
        step(2, "Fit ARIMA order", subresult=f"(p,d,q) = {order}, (P,D,Q,s) = {seasonal_order}"),
        step(3, "Check residual autocorrelation",
             r"Q = n(n+2)\sum_k \frac{\hat\rho_k^2}{n-k} \quad (\text{Ljung–Box})"),
        step(4, "Forecast", subresult=f"{steps} steps ahead with a {int((1 - alpha) * 100)}% interval"),
    ]
    return result("arima_forecast", f"ARIMA Forecast — {value}", blocks, dataset_id, steps=steps_list)


def exponential_smoothing(df, dataset_id, value, time_col=None, trend: str = "add",
                          seasonal: str = "add", seasonal_periods: int = 12, steps: int = 10,
                          alpha: float = 0.05, **_):
    y, t = _series(df, value, time_col)
    steps = int(max(1, min(steps, 200)))
    trend_v = None if trend == "none" else trend
    seasonal_v = None if seasonal == "none" else seasonal
    if seasonal_v and len(y) < 2 * int(seasonal_periods):
        raise ValueError("Not enough observations for the requested seasonal period.")

    fit = ExponentialSmoothing(y, trend=trend_v, seasonal=seasonal_v,
                               seasonal_periods=int(seasonal_periods) if seasonal_v else None).fit()
    fc = np.asarray(fit.forecast(steps))

    rows = [[str(k), float(v)] for k, v in fit.params.items() if isinstance(v, (int, float))]
    blocks = [
        table(
            "Smoothing parameters",
            [{"name": "Parameter", "type": "str"}, {"name": "Value", "type": "float", "format": ".4f"}],
            rows,
            footnote=f"trend = {trend}, seasonal = {seasonal}, period = {seasonal_periods} · AIC = {fit.aic:.2f}",
        ),
    ]

    xs = np.arange(len(y))
    fx = np.arange(len(y), len(y) + steps)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=y, mode="lines", name="Observed"))
    fig.add_trace(go.Scatter(x=xs, y=np.asarray(fit.fittedvalues), mode="lines", name="Fitted",
                             line=dict(color="#8a7bff")))
    fig.add_trace(go.Scatter(x=fx, y=fc, mode="lines", name="Forecast",
                             line=dict(color="#f58518", width=3)))
    fig.update_layout(template="plotly_dark", height=420, xaxis_title="time", yaxis_title=value,
                      title=f"Holt–Winters forecast ({steps} steps)")
    blocks.append(figure("Forecast", fig))
    blocks.append(success(f"Holt–Winters fit (AIC = {fit.aic:.2f}); {steps}-step forecast shown."))

    steps_list = [
        step(1, "Level update", r"\ell_t = \alpha y_t + (1-\alpha)(\ell_{t-1}+b_{t-1})"),
        step(2, "Trend / seasonal components", subresult=f"trend = {trend}, seasonal = {seasonal}"),
        step(3, "Estimate smoothing weights by maximum likelihood", subresult=f"AIC = {fit.aic:.2f}"),
        step(4, "Forecast", subresult=f"{steps} steps ahead"),
    ]
    return result("exponential_smoothing", f"Exponential Smoothing — {value}", blocks,
                  dataset_id, steps=steps_list)


def seasonal_decomposition(df, dataset_id, value, time_col=None, period: int = 12,
                           model: str = "additive", alpha: float = 0.05, **_):
    y, t = _series(df, value, time_col)
    period = int(max(2, period))
    if len(y) < 2 * period:
        raise ValueError("Need at least two full periods for decomposition.")
    dec = seasonal_decompose(y, model=model, period=period)

    observed = np.asarray(dec.observed)
    trend_c = np.asarray(dec.trend)
    seasonal_c = np.asarray(dec.seasonal)
    resid = np.asarray(dec.resid)
    var_total = float(np.nanvar(observed))
    shares = {
        "Trend": float(np.nanvar(trend_c)) / var_total if var_total else np.nan,
        "Seasonal": float(np.nanvar(seasonal_c)) / var_total if var_total else np.nan,
        "Residual": float(np.nanvar(resid)) / var_total if var_total else np.nan,
    }

    fig = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.04,
                        subplot_titles=("Observed", "Trend", "Seasonal", "Residual"))
    fig.add_trace(go.Scatter(x=np.arange(len(y)), y=observed, mode="lines", name="Observed"), row=1, col=1)
    fig.add_trace(go.Scatter(x=np.arange(len(y)), y=trend_c, mode="lines", name="Trend",
                             line=dict(color="#f58518")), row=2, col=1)
    fig.add_trace(go.Scatter(x=np.arange(len(y)), y=seasonal_c, mode="lines", name="Seasonal",
                             line=dict(color="#21c354")), row=3, col=1)
    fig.add_trace(go.Scatter(x=np.arange(len(y)), y=resid, mode="markers", name="Residual",
                             marker=dict(color="#8a7bff", size=5)), row=4, col=1)
    fig.update_layout(template="plotly_dark", height=680, title=f"Seasonal decomposition ({model}, period {period})")
    blocks = [
        table(
            "Variance shares",
            [{"name": "Component", "type": "str"}, {"name": "Share of variance", "type": "float", "format": ".3f"}],
            [[k, v] for k, v in shares.items()],
            footnote="Approximate decomposition of the series variance.",
        ),
        figure("Decomposition", fig),
    ]

    # ACF / PACF
    nlags = min(20, len(y) // 2)
    acf_vals = acf(y, nlags=nlags, fft=False)
    pacf_vals = pacf(y, nlags=nlags, method="ywm")
    acf_fig = go.Figure()
    acf_fig.add_trace(go.Bar(x=list(range(len(acf_vals))), y=acf_vals, name="ACF", marker_color="#4da3ff"))
    acf_fig.update_layout(template="plotly_dark", height=340, xaxis_title="lag", yaxis_title="ACF",
                          title="Autocorrelation (ACF)")
    blocks.append(figure("ACF", acf_fig))

    steps_list = [
        step(1, "Decompose", r"y_t = T_t + S_t + R_t \ (\text{additive})" if model == "additive"
             else r"y_t = T_t \times S_t \times R_t \ (\text{multiplicative})"),
        step(2, "Estimate the trend by a centred moving average", subresult=f"period = {period}"),
        step(3, "Seasonal component by averaging detrended values",
             subresult=f"seasonal variance share ≈ {shares['Seasonal']:.2f}"),
        step(4, "Residual", subresult=f"residual variance share ≈ {shares['Residual']:.2f}"),
    ]
    return result("seasonal_decomposition", f"Seasonal Decomposition — {value}", blocks,
                  dataset_id, steps=steps_list)

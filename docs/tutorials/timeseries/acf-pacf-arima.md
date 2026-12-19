# ACF/PACF and ARIMA forecasting

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `air_passengers` ·
> **Manual links:** [Graph cookbook — Time series charts](../../manual/21-graph-gallery.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Inspect autocorrelation/partial autocorrelation of monthly airline passengers and fit a seasonal SARIMA model to forecast 12 future months.

## Steps

1. On **Data**, choose **air_passengers** (144 rows: `month` 1949-01…1960-12, `t` 1…144, `passengers`). Open **Graph Builder**, choose the **Time Series Plot** chart, set X = `month` and Y = `passengers` and press **Render** to see trend and seasonality.
2. Choose the **ACF / PACF Plot** chart. Set **Series** = `passengers`, optional **Order by** = `t`, **Lags** = 36. Press **Render**; note the slow decay of the ACF and the bumps at lags 12 and 24.
3. On **Analyze**, open **Advanced / Specialized → Time Series → ARIMA / SARIMA Forecast**. Set **Series (numeric)** = `passengers`, **Time / order variable (optional)** = `t`, leave **Auto-select (p,d,q) by AIC** unticked, and enter **AR order p** = 1, **Difference d** = 1, **MA order q** = 1, **Seasonal AR P** = 1, **Seasonal difference D** = 1, **Seasonal MA Q** = 1, **Seasonal period s (0 = none)** = 12, **Forecast horizon** = 12. Run.
4. Read the coefficient table (estimate and SE), the **Model diagnostics** table (AIC, BIC, Ljung–Box p at lag 10) and the **Forecast** figure. Optional: run with **Auto-select** ticked and compare AIC and Ljung–Box.

## What you should see

- The raw series has a strong upward trend and 12-month seasonal peaks. The ACF decays slowly (0.95 at lag 1, 0.76 at lag 12, 0.53 at lag 24, with small bumps at those lags). The PACF has one dominant spike at lag 1 (0.95) and a large negative spike near lag 13 (−0.54). Slow ACF decay signals that differencing, including seasonal differencing, is needed.
- Manual **ARIMA(1, 1, 1)×(1, 1, 1, 12)**: n = 144, **AIC = 1022.30, BIC = 1036.67**, **Ljung–Box p = .147**; residuals show no significant autocorrelation. Message: **“Forecast produced; residuals pass the Ljung–Box check (p = 0.147).”** Coefficients: ar.L1 −0.127 (SE 0.356), ma.L1 −0.215 (0.325), ar.S.L12 −0.927 (0.214), ma.S.L12 0.839 (0.309), sigma2 130.78. The first two have large SEs relative to their size, so the non-seasonal terms are not well determined. The forecast figure shows 12 future months with intervals and a continued seasonal pattern.
- Auto-select gives **ARIMA(2, 1, 2)×(0, 0, 0, 12)**: AIC **1353.35**, BIC 1368.16, **Ljung–Box p < .001**. Residual autocorrelation remains (the app warns “consider a different order”) because auto-select searches only the non-seasonal orders, so it has no seasonal terms.
- Lower AIC/BIC and acceptable residual diagnostics favour the seasonal model; always check residual autocorrelation and whether the forecast is plausible.

## Common pitfalls

- Choosing order by AIC alone without residual diagnostics; the auto model has residual autocorrelation here.
- Forgetting seasonal period s=12 for monthly data, or setting d/D without checking stationarity/differencing.
- Extrapolating forecasts far beyond the data/assuming stationarity; 12-month horizon is reasonable, longer is speculative.

## Next steps

- [Stationarity and ADF test](stationarity-adf.md)
- [Time series plots, run charts and calendar heatmaps](time-series-plots.md)

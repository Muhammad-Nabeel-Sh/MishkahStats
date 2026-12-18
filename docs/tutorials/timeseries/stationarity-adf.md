# Stationarity and ADF test

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `air_passengers` ·
> **Manual links:** [Reading results](../../manual/04-reading-results.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Test `passengers` for a unit root with the Augmented Dickey–Fuller test, compare with KPSS, and decide what transformation/differencing is needed before ARIMA.

## Steps

1. On **Data**, choose **air_passengers** (144 monthly observations). Plot it in **Graph Builder** with the **Time Series Plot** chart (X = `month`, Y = `passengers`) to see trend and seasonality.
2. On **Analyze**, open **Independence & Collinearity → Augmented Dickey-Fuller Test (Unit Root)**. Set **Variable** = `passengers`, Alpha .05. Run. Record the ADF statistic, p-value, lags, n and critical values.
3. Run **KPSS Test (Stationarity)** on the same variable. Compare the null hypotheses: ADF H₀ = unit root (non-stationary); KPSS H₀ = level stationary.
4. The dialogs have no differencing option, so create a differenced copy: **Analyze → Data Preparation → Transform Variables → Compute New Variable** with **New variable name** = `d1` and **Expression (SQL)** = `passengers - lag(passengers) OVER (ORDER BY t)`. Run ADF and KPSS on `d1` and compare with the raw series.

## What you should see

- **ADF** on raw `passengers`: **ADF statistic = −7.3186, p-value 0.01** (the lowest value the table gives, so read it as p ≤ .01), lags 5, n = 138, critical values 1% −4.025, 5% −3.444, 10% −3.144. Message: **“Reject H₀ — series is stationary (no unit root, p < 0.05).”**
- **KPSS** on raw `passengers`: **statistic = 1.1196, p = .01**, lags 13, critical values 10% .347, 5% .463, 1% .739. Message: **“Reject H₀ — series is not stationary (p < 0.05).”**
- The two tests seem to conflict, but they test different things. This ADF test allows a constant and a linear trend, so its rejection says the series is not a random walk, but it can still be trend-stationary. The KPSS test here checks stationarity around a constant level, and the obvious upward trend makes it reject. Neither test handles the growing seasonal swings. Inspect the plot and use differencing (d = 1, D = 1 with s = 12) or trend and seasonal terms.
- After first differencing (`d1`, n = 137): ADF statistic −7.018 (p ≤ .01) and KPSS statistic 0.068 (p-value reported as 0.1, do not reject), so both now point to stationarity in the mean.
- Stationarity means constant mean/variance/autocovariance over time; ARIMA's d/D differences aim to achieve it. Do not rely on one test alone; combine plots, ACF/PACF, ADF and KPSS.

## Common pitfalls

- Interpreting failure to reject ADF as proof of stationarity (low power with short samples; ADF can miss near-unit roots).
- Ignoring trend/seasonality because ADF rejected on raw data; check the series plot and KPSS/residual ACF.
- Using different lag lengths/trend specifications without reporting them; settings change conclusions.

## Next steps

- [ACF/PACF and ARIMA forecasting](acf-pacf-arima.md)
- [Change point on the Nile flow](change-point-nile.md)

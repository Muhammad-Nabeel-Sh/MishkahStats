# Time series plots, run charts and calendar heatmaps

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `air_passengers` ·
> **Manual links:** [Graph cookbook — Time series charts](../../manual/21-graph-gallery.md) · [Reports and graphs](../../manual/05-reports-and-graphs.md)

## Goal

Use Graph Builder to visualize monthly airline passengers as a time-series line, a run chart with a median line, and a calendar heatmap.

## Steps

1. On **Data**, choose **air_passengers** (`month`, `t`, `passengers`). Open **Graph Builder**.
2. Choose the **Time Series Plot** chart. Set X = `month`, Y = `passengers`, leave Color by empty, and press **Render**. Note the trend and seasonality.
3. Change the chart to **Run Chart**. Set X = `t` (or `month`), Y = `passengers`; Render. Observe the dashed median line (labelled with its value) and the runs of points above and below it.
4. Change the chart to **Calendar Heatmap** (its fields are **Date** and **Value (summed per day)**). Set Date = `month` and Value = `passengers` and Render. This data set spans 12 years (1949–1960), more than the chart allows, so the app shows an error (“the dates span more than 10 years”). That is expected: a calendar heatmap lays out daily values by week and weekday, and these data have one value per month. Use it for daily data over 10 years or less.
5. Optional: press **Add to report** for one chart and adjust its title/caption.

## What you should see

- **Time Series Plot**: monthly passengers rise from 112 in Jan 1949 to 432 in Dec 1960, with the peak of 622 in Jul 1960 and a summer peak every year; the swings grow with the level.
- **Run Chart**: a dashed median line (265.5) divides the points; a long run of points below it early and above it late reflects the trend, a sign of non-random behaviour, not a stable process.
- **Calendar Heatmap** with these data: an error message, as explained in step 4. Using the numeric index `t` as the date gives a different error (the chart needs a date variable).
- Each chart can be added to the report with **Add to report**.

## Common pitfalls

- Trying a calendar heatmap on a numeric index (`t`) instead of a date column, or on dates spanning more than 10 years.
- Interpreting run-chart runs above/below median as process control without accounting for trend/autocorrelation.
- Using a line plot for categories or an unordered X; for time series set X to the date/order variable.

## Next steps

- [ACF/PACF and ARIMA forecasting](acf-pacf-arima.md)
- [Graph Builder essentials](../reporting/graph-builder-essentials.md)

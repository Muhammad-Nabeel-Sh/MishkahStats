# Change point on the Nile flow

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `nile_flow` ·
> **Manual links:** [Interpreting statistics](../../manual/13-interpreting-statistics.md) · [Reading results](../../manual/04-reading-results.md)

## Goal

Detect a change point in annual Nile flow with the Pettitt test, identify where the shift occurs, and inspect pre/post means.

## Steps

1. On **Data**, choose **nile_flow** (100 years, 1871–1970; `year`, `flow`). Plot `flow` by `year` in **Graph Builder** with the **Run Chart** chart (X = `year`, Y = `flow`, then **Render**).
2. On **Analyze**, open **Independence & Collinearity → Pettitt Test (Change Point)** (or search “Pettitt”). Set **Variable** = `flow`, Alpha .05. Run.
3. Read K, **Change point (row)**, p-value and n; map the row to the `year` value (row = year − 1870).
4. Compare mean flow before and after the change point: open **Analyze → Data Preparation → Select Cases**, enter the condition `year <= 1898`, then run **Explore & Describe → Descriptives → Summary Statistics** on `flow`. Repeat with `year > 1898`. Finally clear the condition (empty = all cases) to turn Select Cases off.

## What you should see

- **Pettitt test**: **K = 1617**, **change point (row) = 28**, **p = 3.59×10⁻⁷**, n = 100. Message: **“Reject H₀ — a change point is detected around row 28 (p < 0.05).”**
- Row 28 corresponds to **year 1898**; the series shifts lower afterward.
- Pre/post summary (Select Cases): `year <= 1898` has n = 28, mean **1097.75** (SD 135.0); `year > 1898` has n = 72, mean **849.97** (SD 124.8), a drop of about 248. State the cut rule you used, because the test locates the shift only between two neighbouring years.
- Pettitt is a nonparametric test for a single shift in location at an unknown time; it does not prove the cause (e.g., dam/irrigation/drought) or exclude multiple change points.

## Common pitfalls

- Testing many change-point locations/dates post hoc without acknowledging multiplicity or using a formal change-point method.
- Treating a detected change point as causal proof; pair with historical context and sensitivity to boundary/cut-point.
- Ignoring nonstationarity/trend in downstream time-series analyses after detecting a shift.

## Next steps

- [Stationarity and ADF test](stationarity-adf.md)
- [Time series plots, run charts and calendar heatmaps](time-series-plots.md)

# EWMA and CUSUM charts

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `spc_individuals` ·
> **Manual links:** [Quality control and design of experiments — EWMA/CUSUM](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compare EWMA and CUSUM charts on individual measurements, read their settings/signals, and explain why they detect small persistent shifts.

## Steps

1. On **Data**, choose **spc_individuals** (60 observations in time order; `observation`, `measurement`). Recall the I-MR chart shows no rule violations.
2. Open **Analyze → Quality & SPC → EWMA Control Chart**. Set **Measurement** = `measurement`; keep **Smoothing λ** = 0.2, **Control width L** = 3.0 and **Apply run rules (WE + Nelson)** checked. Run. Read the **EWMA chart** table (μ₀, σ₀, final EWMA), the chart with its time-varying limits, and the warning or success message.
3. Open **Analyze → Quality & SPC → CUSUM Control Chart**. Set **Measurement** = `measurement`; keep **Slack k (σ/2)** = 0.5 and **Decision interval h** = 5.0. Run. Read the **CUSUM chart** table (target μ₀, σ₀, signal points) and the message.
4. Optional: change EWMA λ to 0.1 and 0.4 (and/or L) and observe the sensitivity/response trade-off.

## What you should see

- **EWMA** (λ=.2, L=3): μ₀ = **50.0257**, σ₀ = **1.6527**, final EWMA = **50.4836**; limits at steady state 48.3730 to 51.6784; warning **“2 run-rule violation(s) detected.”** No EWMA point falls outside its limits: the two signals come from the run rules applied to the smoothed series (8 points in a row on one side of the center line, and 15 points in a row within 1σ). Treat them as a prompt to look at the chart, not proof of a shift: the I-MR chart of the same data is clean, and EWMA points are autocorrelated, so run rules on them raise false alarms more easily than on raw points. Smaller λ smooths more and targets smaller shifts but responds more slowly; larger λ reacts faster but is noisier.
- **CUSUM** (k=.5, h=5.0): target μ₀ = **50.0257**, σ₀ = **1.6527**, **Signal points: none**; message **“No CUSUM signal (process in control).”**
- EWMA is weighted moving average with λ weight on the newest observation; CUSUM sums deviations above/below target with slack k and signals when the cumulative sum exceeds h. Both use sequential information, unlike a single-point Shewhart chart.
- Settings must be chosen in advance (λ/L or k/h) and affect average run length/sensitivity; a negative result is not proof of no small drift.

## Common pitfalls

- Applying run rules designed for Shewhart charts to an EWMA series without remembering that its points are autocorrelated; the chart's own limits are the primary signal, and run-rule hits (as here) need a judgement call. You can untick **Apply run rules (WE + Nelson)** to see only the limit signals.
- Comparing final EWMA value with center without computing its time-dependent control limits.
- Ignoring the trade-off between detecting small shifts quickly and false alarms when choosing λ/k.

## Next steps

- [p, np, c and u charts](attribute-charts.md)
- [SPC and process capability](../../course/lab26-spc-and-capability.md)

# Tolerance intervals

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `spc_individuals` ·
> **Manual links:** [Quality control and design of experiments — Tolerance intervals](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compute a two-sided 95%/95% tolerance interval for individual measurements and interpret the coverage/confidence statement.

## Steps

1. On **Data**, choose **spc_individuals** (n=60; `measurement`).
2. Open **Analyze → Quality & SPC → Tolerance Interval**. Set **Measurement** = `measurement`, **Coverage (proportion of population)** = .95, **Confidence** = .95, **Interval** = **Two-sided**, **Method** = **Normal (exact factors)**. Run.
3. Read the success message and the **Tolerance interval** table (method, target coverage/confidence, k factor, lower and upper limits), and the footnote with n, mean, SD and factor method.
4. Optional: change **Method** to **Distribution-free (order statistics)**, or change coverage and confidence, and observe the interval width.

## What you should see

- Summary: n = **60**, x̄ = **50.0257**, s = **1.5661**.
- Normal tolerance interval (95% coverage, 95% confidence): k = **2.3351**, **46.3687 to 53.6827**; message: **“With 95% confidence, at least 95% of the population lies between 46.3687 and 53.6827.”**
- Exact factor (Odeh & Owen); Howe's approximation gives k = 2.3329 (similar).
- Interpretation: the interval is built to contain at least 95% of individual values, with 95% confidence that it does. That is a different statement from a CI for the mean (which is much narrower) and from a prediction interval for one future observation.
- Distribution-free method on the same data: **45.41 to 53.435** (the sample minimum and maximum, order statistic m = 1), but the table reports an achieved confidence of only **80.8%**, and a warning says at least **n = 93** observations are needed for 95% coverage with 95% confidence. With n = 60 the nonparametric interval cannot reach the 95/95 target.

## Common pitfalls

- Reporting a tolerance interval as a confidence interval of the mean or a reference range for “normal”.
- Ignoring distribution assumptions for the normal method; check histogram/Shapiro–Wilk first.
- Expecting a 95/95 tolerance interval from small samples: the distribution-free method needs at least 93 observations for 95/95 (the app tells you the achieved confidence when n is too small).

## Next steps

- [Process capability Cp/Cpk/Pp/Ppk](capability.md)
- [Quality control and design of experiments](../../manual/19-quality-control-and-doe.md)

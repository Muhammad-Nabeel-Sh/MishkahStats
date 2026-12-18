# Comparing curves

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `puromycin` ·
> **Manual links:** [Interpreting statistics](../../manual/13-interpreting-statistics.md) · [Reading results](../../manual/04-reading-results.md)

## Goal

Use Curve Fitting Pro to compare competing curve models and to fit separate Michaelis–Menten curves for treated vs untreated cells.

## Steps

1. On **Data**, choose **puromycin** (23 rows; `conc`, `rate`, `state`). On **Analyze**, open **Advanced / Specialized → Curve Fitting (equation library, global fits, ROUT, interpolation)** (or search “Curve Fitting”).
2. Set **X** = `conc`, **Y** = `rate`, **Equation** = **Michaelis–Menten  Y = Vmax·X/(Km + X)**. Under **Compare with (optional)**, choose **Straight line  Y = a + b·X**. Run.
3. Read **Best-Fit Values** (estimate, SE, 95% CI, dependency), **Goodness of Fit** (sum of squares, degrees of freedom, R², Sy.x, AICc, replicates test) and **Compare: Michaelis–Menten vs Straight line** (AICc probability). Record which model is supported.
4. Set **Compare with (optional)** back to **No comparison**, set **Data sets (optional; for global fits)** = `state` and run again. Read the separate Vmax/Km values for treated and untreated and compare with the pooled fit.
5. Optional: change **Compare with** to **Quadratic** and/or set **Outliers** = **Find and remove (ROUT)** to see sensitivity; discuss whether the extra model complexity is justified.

## What you should see

- Pooled Michaelis–Menten: **Vmax = 190.81** (SE 8.765, 95% CI 172.58–209.03), **Km = .06039** (SE .01077, CI .03799–.08278); Sum of squares 7276.55, df 21, **R²=.8535**, Sy.x 18.61, AICc 139.67, replicates test F=.853, p=.512.
- Compare with straight line: **AICc probability Michaelis–Menten is correct = .99996** (≈1.000) — far better than a linear fit. Compare with quadratic: probability Michaelis–Menten = **.988** (still favoured; AICc does not require nested models).
- Grouped by `state`: **treated Vmax = 212.68** (CI 198.85–226.51), **Km = .06412** (CI .04763–.08061); **untreated Vmax = 160.28** (CI 145.85–174.71), **Km = .04771** (CI .03038–.06504); R²=.9586, Sy.x=10.40, AICc=116.86, replicates p=.376. Treated cells have a higher maximum rate (the Vmax CIs do not overlap). The Km CIs overlap; that is not a formal test, but it suggests the difference in Km is much less certain.
- The grouped fit has a lower residual scatter (Sy.x 10.40 against 18.61) and a lower AICc (116.86 against 139.67) than the pooled fit, so separate curves describe the data better; avoid over-reading the overlapping Km CIs.

## Common pitfalls

- Using an F-test to compare non-nested models (linear vs Michaelis–Menten); use AICc as the app notes.
- Treating a higher R² as the only criterion; compare AICc, residuals, replicates test and parameter plausibility.
- Ignoring parameter dependency or pooling distinct groups when group-specific curves differ.

## Next steps

- [4-parameter logistic dose–response](dose-response-4pl.md)
- [Nonlinear curve fitting](nonlinear-curve-fitting.md)

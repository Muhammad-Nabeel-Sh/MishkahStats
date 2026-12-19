# Nonlinear curve fitting

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `puromycin` ·
> **Manual links:** [Interpreting statistics](../../manual/13-interpreting-statistics.md) · [Reading results](../../manual/04-reading-results.md)

## Goal

Fit a Michaelis–Menten curve to enzyme reaction rate vs substrate concentration and interpret Vmax, Km, R² and residual diagnostics.

## Steps

1. On **Data**, choose **puromycin** (23 rows; `conc`, `rate`, `state` treated/untreated). Plot `rate` vs `conc` in **Graph Builder** with the **Scatter Plot** chart to see the saturating shape.
2. On **Analyze**, open **Association & Regression → Curve Fitting → Nonlinear Curve Fit**. Set **X (predictor)** = `conc`, **Y (response)** = `rate`, **Model** = **Michaelis–Menten**. Run.
3. Read **Fitted parameters** (Vmax, Km with SE and 95% CIs; the footnote gives n and df), **Goodness of fit** (R², RMSE, AICc), the message, and the **Fitted curve** and **Residual plot** figures.
4. Optional: use **Curve Fitting (equation library, global fits, ROUT, interpolation)** with the Michaelis–Menten equation to compare against a straight line or quadratic, or to fit each `state` separately (see the comparing curves tutorial).

## What you should see

- Equation `y = Vmax·x/(Km + x)`, n=23, df=21:
  - **Vmax = 190.81** (SE 8.765, 95% CI **172.58–209.03**)
  - **Km = 0.06039** (SE .01077, 95% CI **.03799–.08278**)
- **R² = .8535**, **RMSE = 18.61**, **AICc = 137.01**; message: **“Michaelis–Menten  y = Vmax·x/(Km + x) fits with R² = 0.853.”**
- Interpretation: maximum reaction rate approaches ~191 units; Km (substrate concentration at half-maximal rate) ≈ 0.060 — smaller Km = higher affinity. CIs are wide because concentration range/sample size are limited; the curve explains 85% of rate variation.
- Check residuals for systematic curvature and whether the equation is biologically plausible; saturation shape supports Michaelis–Menten over a straight line.

## Common pitfalls

- Fitting a linear regression to a saturating relationship and misinterpreting slope.
- Extrapolating Vmax far beyond the highest tested concentration (`conc` max 1.1 vs Km .06, so saturation is reasonably covered).
- Ignoring parameter uncertainty/dependency and residual pattern; report CIs and RMSE, not just R².

## Next steps

- [4-parameter logistic dose–response](dose-response-4pl.md)
- [Comparing curves](comparing-curves.md)

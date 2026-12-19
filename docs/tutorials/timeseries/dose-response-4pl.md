# 4-parameter logistic dose–response

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `dose_response_4pl` ·
> **Manual links:** [Clinical, diagnostic and survival analysis](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit a 4-parameter logistic (4PL) dose–response curve, read Bottom/Top/EC50/Hill slope with CIs, and interpret EC50 and R².

## Steps

1. On **Data**, choose **dose_response_4pl** (48 rows; `compound` A/B, `concentration`, `replicate`, `response`; 3 replicates at 8 concentrations per compound).
2. On **Analyze**, open **Association & Regression → Curve Fitting → Dose–Response (4PL / 5PL)**. Set **Concentration / dose** = `concentration`, **Response** = `response`, **Model** = **4-parameter logistic (symmetric)**, Alpha .05. Run.
3. Read **4PL dose–response parameters** (Bottom, Top, EC50, Hill with SE and 95% CI), **Goodness of fit** (R², RMSE, AICc) and the message.
4. Optional: open **Analyze → Data Preparation → Select Cases**, enter the condition `compound = 'A'` (then `compound = 'B'`) and re-run to compare compounds; try the 5-parameter model to see whether the extra asymmetry parameter is supported (compare AICc). Clear the condition afterwards.

## What you should see

- 4PL fit on all 48 rows: **Bottom = 4.085** (95% CI −1.31 to 9.48), **Top = 100.90** (91.58–110.23), **EC50 = 1.3559** (0.934–1.778), **Hill = 1.033** (.714–1.352); SEs: Bottom 2.675, Top 4.629, EC50 .2093, Hill .1583.
- **R² = .9554**, **RMSE = 8.115**, **AICc = 205.75**; message: **“EC50 = 1.356 (95% CI 0.934–1.778); R² = 0.955.”**
- EC50 is the concentration producing half-maximal response between Bottom and Top; Hill ~1 is a standard sigmoid slope. Bottom near 4, Top near 101 — response rises ~97 units across doses.
- The Bottom CI includes 0. More importantly, pooling both compounds hides a real difference: fitted separately, compound A has EC50 = **0.828** (Bottom 4.97, Top 101.73, Hill 1.14, R² = .9966, RMSE 2.41, AICc 48.00) and compound B has EC50 = **2.310** (Bottom 3.80, Top 100.20, Hill 1.06, R² = .9964, RMSE 2.28, AICc 45.32). The pooled R² of .955 is lower because one curve cannot fit both.
- The 5PL model is not supported: AICc 50.78 for A against 48.00 for 4PL, 48.38 for B against 45.32, and 208.24 against 205.75 for all rows.

## Common pitfalls

- Reading EC50 as the maximum concentration or as a response value; it is a concentration at half-max effect.
- Reporting R² high without checking residual/CI sanity, especially when Bottom/Top CIs are wide.
- Fitting 4PL without enough concentrations spanning the lower and upper plateaus; log-scale spacing and replicates help.

## Next steps

- [Comparing curves](comparing-curves.md)
- [Nonlinear curve fitting](nonlinear-curve-fitting.md)

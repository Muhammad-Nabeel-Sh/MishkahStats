# Linear regression in the model builder

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Building regression models](../../manual/11-model-builder.md) · [Reading results](../../manual/04-reading-results.md)

## Goal

Fit `mpg ~ wt` in **Linear Models**, read coefficients, model fit and assumption checks, and interpret the slope.

## Steps

1. On **Data**, choose **mtcars** (32 rows). Open **Analyze → Association & Regression → Linear Models → Linear Models (ANOVA, ANCOVA, Regression)** (the model builder).
2. Set **Response (Y)** = `mpg`, **Covariates (numeric)** = `wt`; leave **Factors**, **Model terms**, and defaults (Type III SS, treatment coding, intercept included). Run.
3. Read **Tests of Model Effects**, **Model Fit**, **Coefficients**, **Assumption Checks**, and the influence line.
4. Optional: add `hp` to **Covariates (numeric)** to see a multiple regression, or tick **Save residuals** to add them to the dataset.

## What you should see

- Model info: **mpg ~ wt**, N used **32 of 32**.
- Model Fit: R² **.753**, adjusted R² **.745**, Residual SD **3.046**, F(1, 30) = **91.38, p < .001**, AIC **166.03**, BIC **170.43**.
- Coefficients: Intercept **37.29** (SE 1.878, t = 19.86, p < .001); `wt` **B = −5.344** (SE 0.559, t = −9.559, p < .001, 95% CI **−6.486 to −4.203**), standardized β = **−.868**.
- Interpretation: each additional 1,000 lb is associated with **5.34 fewer mpg** on average. Model effect F for `wt` = 91.38, p < .001.
- Assumption checks: Breusch–Pagan p = **.841**, Shapiro–Wilk W = **.945**, p = **.104** — no strong evidence of non-constant variance or non-normal residuals. Influence: largest Cook's D = .532 (3 above 4/n), largest leverage .195, 0 cases with |studentized residual| > 3.
- `wt` itself is the weight in 1,000 lb; keep units clear when reporting the slope.

## Common pitfalls

- Interpreting the intercept as a meaningful predicted mpg for a zero-weight car (outside the data range).
- Calling the association causal: heavier cars also differ in size, cylinders and horsepower (see Lab 11).
- Using R² alone: inspect the scatter/residuals and influence diagnostics.

## Next steps

- [What Type I/II/III sums of squares do to your p-value](ss-types.md)
- [Regression and its diagnostics](../../course/lab2-regression.md)

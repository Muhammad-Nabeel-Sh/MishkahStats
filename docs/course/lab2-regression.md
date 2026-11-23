# Lab 2: multiple regression and its diagnostics

**Goals.** Interpret coefficients "holding the others constant"; read residual plots; know what a normality
test does and does not tell you.

**Data.** `mtcars`: `mpg` predicted by weight (`wt`, 1000 lb) and horsepower (`hp`).

1. Run **Linear Models** with `mpg` as the response and `wt`, `hp` as covariates.
2. Interpret the `wt` coefficient in one sentence, with its unit.
3. Look at the residuals-versus-fitted plot. Do you see curvature?
4. Shapiro–Wilk on the residuals gives p ≈ 0.03. Does that invalidate the model? What would you look at
   instead?
5. Use **Copy code** and run the R code in R. Do you get the same coefficients?

**Answers.** mpg = 37.23 − 3.878·wt − 0.0318·hp, R² = 0.827. Each extra 1000 lb lowers expected mpg by about
3.9 at fixed horsepower. The residual plot shows mild curvature: a quadratic in `hp` or modelling 1/mpg fits
better. With n = 32 the normality test is not the point: the curvature matters more than the shape of the
residuals, and the coefficients' CIs are robust to mild non-normality. The R code reproduces the
coefficients exactly.

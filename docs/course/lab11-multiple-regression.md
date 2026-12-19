# Lab 11: Multiple regression and diagnostics

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `us_arrests`, `mtcars` ·
> **Prerequisites:** Labs 5 and 10 recommended
> **Manual links:** [Building regression models](../manual/11-model-builder.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- fit a multiple linear regression in **Linear Models** and read the model
  fit, effect tests and coefficient tables;
- interpret a partial regression coefficient with its confidence interval and
  standardized β;
- check multicollinearity (GVIF), residual assumptions, and influence;
- decide when to report robust standard errors.

## Before you start

On **Data**, choose **US Arrests by State** (`us_arrests`: 50 states, murder
rate `Murder` and predictors `Assault`, `UrbanPop`, `Rape`). Keep Select Cases
and Weight Cases off. Research question: **what is associated with `Murder`
rates when the other predictors are held constant?**

## Part 1 — Fit the multiple linear model

1. Open **Analyze → Association & Regression → Linear Models**. Set
   **Response (Y)** = `Murder`, **Covariates (numeric)** = `Assault`,
   `UrbanPop`, `Rape`. Leave **Model terms** blank (uses covariates) and keep
   **Sums of squares** at Type III. Run.
2. Read the **Model Fit** table: n, R², adjusted R², residual SD, F(df1, df2),
   p and AIC.
3. Read the **Tests of Model Effects** and **Coefficients** tables. For each
   predictor record B, its SE, t, p, 95% CI and standardized β.

**Questions.**

- Report the fitted model sample size, F statistic (with df), p-value, R²
  and adjusted R².
- Interpret the coefficient for `Assault` in one sentence with units and its
  95% CI. Which predictor has the largest standardized coefficient?
- Which predictors are statistically significant at α = .05? How would you
  phrase the result for `UrbanPop` and `Rape`?

## Part 2 — Check assumptions and influence

1. Look at the result's **Collinearity** table (GVIF). Are there signs of
   multicollinearity? (Common rule of thumb: VIF > 10 is severe.)
2. Read **Assumption Checks**: Breusch–Pagan (constant variance),
   Shapiro–Wilk (normal residuals), and the **Influence** line (largest Cook's
   D, leverage, number of large studentized residuals). If residual plots are
   available in the result, inspect them too.
3. Return to **Linear Models** and change **Coefficient SEs** to **HC3**
   (robust). Run again and compare the coefficient p-values and confidence
   intervals with the ordinary model. Note that the tests of model effects
   above the coefficients table are not made robust by this option.

**Questions.**

- Report the three GVIF values (or VIFs). Is multicollinearity a concern here?
- Report the Breusch–Pagan and Shapiro–Wilk p-values. What do they suggest?
- Report the largest Cook's D and leverage, and the number of large
  studentized residuals. Is any single state strongly influential?
- With HC3 robust SEs, which coefficients remain significant? Why might
  robust SEs be reported even when the diagnostic p-values are > .05?

## Part 3 — Practice on a second dataset (optional, `mtcars`)

1. On **Data**, choose `mtcars`. Fit **Linear Models** with Response = `mpg`,
   Covariates = `wt`, `hp`, and Factor = `am`. Run.
2. Record R², adjusted R², overall F, and the three predictor coefficients
   with p-values.
3. Compare the intercept-only vs full model in your head: does the model
   explain much of the variation in fuel economy? What is the effect of `am`
   after adjusting for weight and horsepower?

**Questions.**

- Report the model fit and the `wt` and `hp` coefficients with p-values.
  How much does each extra 1000 lb reduce predicted mpg at fixed `hp` and
  `am`?
- Is adjustment for weight and horsepower enough to interpret `am` as a
  causal effect? Why or why not?

## Discussion questions

- Explain the difference between the **Tests of Model Effects** and the
  **Coefficients** table for this model. When can they give different
  conclusions?
- The fitted model is observational. Name two variables not in the model that
  could confound the association between assault rates and murder rates.
- Would you drop non-significant predictors from the model and refit? What
  would be the consequences for inference and prediction?

## Instructor notes and answers

**Answers.**

- **Part 1 (us_arrests, n = 50):** model F(3, 46) = **31.42, p < .001**;
  R² = **0.672**, adjusted R² = **0.651**, residual SD = 2.574, AIC = 242.28.
  Effects (Type III): Assault F = 45.27, p < .001, partial η² = .496;
  UrbanPop F = 3.85, p = **.056**, partial η² = .077; Rape F = 1.21, p =
  **.276**, partial η² = .026.
  Coefficients: Intercept 3.277 (p = .066); **Assault B = 0.0398 (SE 0.00591),
  t = 6.73, p < .001, 95% CI 0.0279 to 0.0517, β = .761**; UrbanPop B =
  −0.0547 (SE 0.0279), t = −1.96, p = .056, CI −0.1108 to 0.0014, β = −.182;
  Rape B = 0.0614 (SE 0.0557), t = 1.10, p = .276, CI −0.0508 to 0.1736,
  β = .132. Interpretation: each additional assault per 100,000 residents is
  associated with 0.040 more murders per 100,000 on average, holding urban
  population and rape constant. Assault has the largest standardized
  coefficient. UrbanPop and Rape are not significant at .05 (UrbanPop
  borderline; do not say "no effect", say "no evidence of an association").
- **Part 2:** GVIF: Assault 1.795, UrbanPop 1.204, Rape 2.015 (all well below
  10; no collinearity concern). Breusch–Pagan χ²(3) = 2.96, p = .398 →
  no evidence of non-constant variance; Shapiro–Wilk W = .968, p = .197 →
  no evidence against normal residuals. Influence: largest Cook's D = .303
  (3 states above the 4/n = .08 flag), largest leverage = .281, 0 states with
  |studentized residual| > 3. No strong evidence of a single distorting
  outlier, though 3 states exceed the Cook's D flag; inspect the residuals and
  do not drop states automatically. No Validity & assumptions caution was
  added by the engine. HC3 robust SEs: Assault SE .00677, t = 5.88, p < .001
  (CI 0.0262 to 0.0534); UrbanPop SE .0336, t = −1.63, p = .110; Rape SE
  .0721, t = 0.85, p = .399. Conclusions unchanged; robust SEs are a
  sensitivity check (and often a default choice) because diagnostic pre-tests
  are not reliable gatekeepers.
- **Part 3 (mtcars, n = 32, mpg ~ wt + hp + am):** overall F(3, 28) = **48.96,
  p < .001**, R² = **0.840**, adjusted R² = **0.823**, residual SD = 2.538,
  AIC = 156.13. Coefficients: Intercept 34.00 (p < .001); `am[1]` B = 2.08,
  t = 1.51, p = **.141**, CI −0.736 to 4.903; `wt` B = **−2.879**, SE 0.905,
  t = −3.18, p = **.004**, CI −4.732 to −1.025 (per 1000 lb, fixed hp and
  am); `hp` B = **−0.0375**, SE 0.00961, t = −3.90, p < .001, CI −0.0572 to
  −0.0178 (per 1 hp). `am` is not significant after weight and horsepower;
  observational data cannot justify a causal effect of transmission.
- Block vs coefficient tests can differ when factors have more than one df or
  when collinearity/coding distributes effects; model-effect tests answer
  whether a term adds explanatory value overall.

**Teaching notes.** Have students compare the standardized β ranking with
the raw B ranking; this shows why unstandardized coefficients are not
directly comparable across predictors. Emphasise "associated with" not
"causes" for both datasets. HC3 does not change the model-effect table; this
is stated in the result footnote. For classes short on time, Part 3 can be
homework.

**Extension.** In **Model terms**, test an interaction (`Assault * UrbanPop`)
or add **Hierarchical blocks**. Or save standardized residuals/fitted values
via the save-back checkboxes and plot them in Graph Builder.

**Checklist for marking.**

- [ ] Model fit F(df), p, R² and adjusted R² correct.
- [ ] Coefficients, CIs and standardized β interpreted correctly for Assault.
- [ ] GVIF, BP/Shapiro, influence and HC3 results reported and interpreted.
- [ ] Causality and model-effect vs coefficient distinction discussed.

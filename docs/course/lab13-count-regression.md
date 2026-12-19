# Lab 13: Count regression: Poisson vs negative binomial

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `quine_absence` ·
> **Prerequisites:** Lab 12 recommended
> **Manual links:** [Building regression models](../manual/11-model-builder.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- recognise when an outcome is a count and why ordinary linear regression is
  unsuitable;
- fit a log-link Poisson model in **Generalized Linear Models** and check
  overdispersion;
- fit a negative binomial model, compare AIC/likelihood and interpret rate
  ratios;
- explain how overdispersion changes standard errors and substantive
  conclusions.

## Before you start

On **Data**, choose **School Absence of Australian Children** (`quine_absence`:
146 children; `Days` = school days absent; categorical predictors `Eth`,
`Sex`, `Age`, `Lrn`). The question: **which characteristics are associated
with days absent?**

## Part 1 — Explore the count outcome

1. On **Data → Data View**, press **Summary** and look at `Days`: mean,
   variance-like spread and range.
2. Run **Analyze → Explore & Describe → Summary Statistics** for `Days` and
   note mean, SD, median, min and max.
3. In **Analyze → Explore & Describe → Frequencies** (or Summary by group),
   look at the distribution: are there many zeros? Is it right-skewed?

**Questions.**

- Report the mean, SD, median, minimum and maximum of `Days`.
- For a Poisson distribution, variance equals the mean. Compute the sample
  variance and variance/mean ratio from SD² / mean. What does this suggest
  before fitting any model?
- Why is a linear regression of `Days` on the predictors not ideal?

## Part 2 — Fit a Poisson model with main effects

1. Open **Analyze → Association & Regression → Generalized Linear Models**.
   Set **Response (Y)** = `Days`; **Factors (categorical)** = `Eth`, `Sex`,
   `Age`, `Lrn`; **Outcome type (family)** = **Poisson (counts)**. In **Model terms**, type
   `Eth + Sex + Age + Lrn` (main effects only — leaving it blank asks for all
   interactions, which overfits this small dataset and can fail to converge).
   Run.
2. Read the **Model Fit** table and the overdispersion warning above the
   tables. Record the residual deviance (and its df) and Pearson χ²/df.
3. Read the **Coefficients** table: note the coefficients are on the **log**
   scale and the app also shows **Rate ratio** = exp(B).
4. There is no separate overdispersion test: rely on Pearson χ²/df and the
   warning; note what the warning says about standard errors.

**Questions.**

- Report the Poisson model LR χ²(df), p, residual deviance (df) and Pearson
  χ²/df. Is overdispersion present? What does that do to standard errors and
  p-values?
- Report the Poisson rate ratio for `Eth = N`, its CI and p-value. What would
  you conclude if you ignored overdispersion?
- What does the app warn you to do instead?

## Part 3 — Negative binomial model

1. Return to **Generalized Linear Models** (or change **Outcome type (family)** to
   **Negative binomial (overdispersed counts)** in the same dialog — use **Choose dataset** if
   needed). Keep the same response, factors and model terms
   `Eth + Sex + Age + Lrn`. Set **Outcome type (family)** = **Negative binomial**. Run.
2. Record the model fit (LR χ²(df), p, AIC, residual deviance, Pearson
   χ²/df, θ) and the **Tests of Model Effects** for each factor.
3. Read the rate ratios and CIs for each factor level. Compare `Eth = N` and
   `Lrn = SL` with the Poisson values.
4. Compare the AIC of the Poisson and negative binomial models. Which model
   does it favour? Why might a negative binomial be the more appropriate
   starting model for these data?

**Questions.**

- Report the negative binomial LR χ²(df), p, AIC, Pearson χ²/df and θ (with
  SE).
- Report negative-binomial model-effect LR χ² and p for each factor. Which
  factors are significant? How does `Sex` change from the Poisson model?
- Report the rate ratio and CI for `Eth = N`. Interpret it carefully ("rate
  ratio", not "risk").
- Compare the Pearson χ²/df and the p-values from the two models.
  What changed and why?

## Discussion questions

- The overdispersion warning says Poisson standard errors are too small.
  Explain in your own words why a negative binomial model fixes this.
- Suppose you presented only the Poisson model. Which conclusion would be
  overstated? How would you explain the correction to a non-statistician?
- Why does the Poisson model include no offset variable here? When would a
  count outcome need an **Exposure** (log offset) term?

## Instructor notes and answers

**Answers.**

- `Days`: n = 146; **mean 16.46**, **SD 16.25**, median 11; range 0–81.
  Sample variance = SD² ≈ **264.17**; variance/mean ≈ **16.05**, far above
  1, indicating strong overdispersion. There are only 9 zeros in 146 children;
  the extra variance comes from the strong right skew, not from excess zeros.
- Poisson `Days ~ Eth + Sex + Age + Lrn` (main effects):
  - Warning: **Overdispersion — Pearson χ²/df = 13.17**, so Poisson SEs and
    p-values are too small; message suggests negative binomial, quasi-Poisson
    or robust SEs.
  - Model LR χ²(6) = **376.83, p < .001**; residual deviance 1696.71 on df
    139; **Pearson χ²/df = 13.17**; AIC = **2299.18**; deviance explained
    18.2%.
  - Poisson coefficients/rate ratios: `Eth[N]` rate ratio **0.586**
    (95% CI 0.540–0.637), p < .001; `Sex[M]` 1.175, p < .001; `Lrn[SL]`
    1.418 (1.280–1.570), p < .001; Age levels: F1 0.716, F2 1.294, F3 1.534
    (all p < .001), etc. These p-values are not trustworthy given
    overdispersion.
- Negative binomial `Days ~ Eth + Sex + Age + Lrn`:
  - Model LR χ²(6) = **27.33, p < .001**; **AIC = 1109.15**, BIC 1133.02;
    residual deviance 167.95 on df 139; **Pearson χ²/df = 0.991**; θ
    (NB size) = **1.275**, SE .161; deviance explained 14.0%. No
    overdispersion warning.
  - Tests of model effects: **Eth LR χ²(1) = 13.06, p < .001**; **Sex
    χ²(1) = 0.25, p = .617**; **Age χ²(3) = 11.98, p = .007**; **Lrn
    χ²(1) = 2.52, p = .112**.
  - Key rate ratios: `Eth[N]` **0.566** (95% CI 0.419–0.764), p < .001;
    `Lrn[SL]` **1.339** (0.929–1.930), p = .117; `Sex[M]` 1.086 (0.794–1.485),
    p = .607. Age is significant overall (LR χ²(3) = 11.98), but no single age
    level differs clearly from the reference (all p > .05; their rate-ratio
    CIs include 1), so report the overall LR test for Age.
  - AIC strongly favours NB (1109 vs 2299; lower is better). `Sex` and `Lrn`
    lose significance after accounting for overdispersion — classic
    consequence of Poisson SEs being too small. `Eth` remains highly
    significant: children with ethnicity N have lower absence rate (rate
    ratio ≈ 0.57 times that of reference).
- Rate ratio interpretation: at fixed other covariates, the expected count
  for `Eth = N` is about 0.566 times that of the reference group (about 43%
  lower), not a "43% lower risk" unless counts are modelled as rates.
- A count needs an **Exposure** offset when follow-up times/units differ
  across rows (for example events per person-year); here every child has the
  same school-year exposure so no offset is needed.

**Teaching notes.** The single biggest pitfall is leaving **Model terms**
blank and generating all interactions; show students the explicit formula
`Eth + Sex + Age + Lrn` and explain that the full interaction model is
unstable with 146 observations. Also note that if `Sex` or `Lrn` were
continuous/ordered they could be covariates; here the dataset codes them as
categorical factors. Ask students to compare AIC across the two families
(same response, different variance function).

**Extension.** Fit `Days` as `glm(... family = "poisson")` equivalent using
**Use the defaults of: Stata** or **R** and compare the output coding/p-values.
Or test **Quasi-Poisson** family and compare with NB (it keeps the Poisson
estimates but widens the intervals by the dispersion: `Eth` p ≈ .0006, `Sex`
p ≈ .30, `Lrn` p ≈ .064, Age overall F(3, 139) = 4.26, p = .007). (For a second dataset,
`warpbreaks` with `breaks ~ wool + tension` gives a quick NB vs Poisson
comparison; optional.)

**Checklist for marking.**

- [ ] Mean/SD/median/range and variance/mean ratio correct.
- [ ] Poisson LR χ², AIC, residual deviance, Pearson χ²/df and warning
      correctly reported.
- [ ] NB fit values, model effects and rate ratios correct; Sex/Lrn
      conclusion change explained.
- [ ] Rate-ratio interpretation and offset concept clear.

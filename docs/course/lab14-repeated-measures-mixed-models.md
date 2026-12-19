# Lab 14: Repeated measures and mixed models

> **Level:** Advanced · **Time:** 60–75 min · **Datasets:** `sleepstudy` ·
> **Prerequisites:** Labs 11 and 12 recommended
> **Manual links:** [Building regression models](../manual/11-model-builder.md) ·
> [Common study workflows](../manual/22-common-workflows.md)

## Learning goals

By the end of this lab, students should be able to:

- explain why repeated observations on the same subject require a mixed model;
- fit a random-intercept and random-slope model in **Mixed Models** and read
  fixed effects, variance components and tests;
- interpret conditional vs marginal R² and the random-effects correlation;
- avoid the common mistake of treating all 180 observations as independent.

## Before you start

On **Data**, choose **Sleep Deprivation (reaction time)** (`sleepstudy`; 180
reaction-time observations from 18 subjects over 10 consecutive days of sleep
restriction, variables `Reaction`, `Days`, `Subject`). The question: **does
reaction time change with days of sleep restriction, and how much do people
differ?**

## Part 1 — See the data structure

1. On **Data → Data View**, inspect `Reaction`, `Days`, `Subject`; note there
   are 180 rows and 18 unique subjects with 10 observations each.
2. On **Graph Builder**, choose **Line Plot** (or **Scatter Plot**): X = `Days`,
   Y = `Reaction`, optional Color by = `Subject`; render. Also try one subject
   or all subjects; you should see generally increasing reaction times and
   visible differences in baseline/slopes across subjects.
3. Run **Analyze → Explore & Describe → Summary Statistics** for `Reaction`.

**Questions.**

- How many observations and subjects are there? How many observations per
  subject?
- What does the figure show about the relationship between `Days` and
  `Reaction`? Why would an ordinary linear regression treating every row as
  independent be wrong?
- Why is this dataset balanced (every subject measured on every day)? Would
  a mixed model be more useful with unbalanced/missing visits?

## Part 2 — Fit a random-slope mixed model

1. Open **Analyze → Mixed Models → Mixed Models (Repeated Measures, Clustered
   Data)**. Set **Response (Y)** = `Reaction`, **Fixed covariates (numeric)** =
   `Days`, **Grouping variables** = `Subject`, **Random slopes (also select
   them as fixed)** = `Days`. Leave **Random terms** blank (the model shows
   `(1 + Days | Subject)`). Keep **Estimation** REML and **Denominator df**
   Satterthwaite. Run.
2. Read the result:
   - **Tests of Fixed Effects** and **Fixed Effects** (estimate, SE, df, t,
     p, 95% CI for intercept and Days);
   - **Random Effects** table (Subject intercept, Subject Days slope,
     Residual) with variances and SDs;
   - **Correlations of Random Effects**;
   - **Tests of Random Effects** and **Model Fit** (R² marginal, R²
     conditional, AIC, BIC, REML log-likelihood).
3. Record the Days slope and its CI, the random-effect SDs, marginal vs
   conditional R², and AIC/BIC.

**Questions.**

- Report the fixed effect of `Days` (B, SE, df, t, p, 95% CI). Interpret it
  in reaction-time units per day.
- Report the three variance components (intercept, slope, residual) and their
  SDs. What does a Subject slope SD of about 5.9 ms per day mean?
- What is the correlation between random intercepts and slopes? What does a
  value near .07 suggest?
- Interpret R² marginal = .279 and R² conditional = .799. What does the large
  difference say about between-subject variability?
- Report the LRT for the random terms (χ², df, p). Why does the footnote say
  this p-value is conservative (boundary issue)?

## Part 3 — Compare with a simpler/alternative model (optional discussion)

1. Remove `Days` from **Random slopes** (leave only **Grouping variables** =
   `Subject`) and run again. Compare the fixed Days estimate and model fit
   (AIC/BIC, conditional R²). Does adding a random slope improve the model in
   this dataset?
2. Try **Estimation** = ML and compare AIC/BIC for models with the same fixed
   effects but different random effects (do not compare REML likelihoods
   across different fixed effects; see the result footnote).
3. Optional second dataset: `orthodont` has repeated distances by age for
   children by sex (`distance`, `age`, `Sex`, `Subject`); fit a random-slope
   model with `age` and `Sex` and an `age × Sex` interaction.

**Questions.**

- When you remove random slopes, how do the fixed-effect SE/CI and AIC/BIC
  change? Which model fits this dataset better?
- In a few sentences, explain the difference between **marginal** R²
  (fixed-effects-only prediction) and **conditional** R² (including subject
  random effects).

## Discussion questions

- In a clinical trial with repeated measures on the same patients, why is a
  mixed model generally preferred to repeated-measures ANOVA when visits are
  missing or unbalanced?
- What is the difference between a random intercept and a random slope in
  subject-matter terms?
- What would a large negative correlation between random intercepts and
  slopes imply about people who start with higher reaction times?

## Instructor notes and answers

**Answers.**

- Dataset: **180 rows, 18 subjects × 10 days**, balanced, no missing values on
  Reaction/Days/Subject.
- Random-slope model `Reaction ~ Days + (1 + Days | Subject)` (REML,
  Satterthwaite): fixed effects: **Intercept 251.41** (SE 6.82, df ≈ 17,
  t = 36.84, p < .001, CI 237.01 to 265.80); **Days 10.467** (SE 1.546,
  t(17) = 6.771, p < .001, 95% CI 7.206 to 13.729). Test of fixed effect
  Days F(1, 17) = 45.85, p < .001. Over 10 days the fixed predicted increase
  is ≈ 104.7 units, before subject-specific deviations.
- Random effects (variance, SD): Subject intercept **612.10, SD 24.74**;
  Subject Days slope **35.07, SD 5.92**; Residual **654.94, SD 25.59**. LRT
  for random terms: χ²(2) = 42.84, p < .001 (REML; boundary-conservative).
  Intercept–slope correlation = **.066** (very little linear association
  between baseline reaction time and rate of decline/increase).
- Model fit: marginal R² **.279**, conditional R² **.799**, AIC **1755.63**,
  BIC **1774.79**, REML log-likelihood −871.81. Conditional R² is much
  larger because individual differences in baseline/slope explain a lot of
  variance.
- Removing random slopes (random-intercept model, `Reaction ~ Days + (1 |
  Subject)`): the Days estimate is unchanged (10.467) but its SE drops from
  1.546 to 0.804 (df 161, 95% CI 8.88 to 12.06): the interval is too narrow
  because it ignores that subjects differ in slope. Subject intercept SD 37.12,
  residual SD 30.99, ICC = .589; AIC rises to **1794.47** (BIC 1807.24) and
  conditional R² falls to .704. The random-slope model fits better. LRT/boundary
  note: for a variance forced to be ≥ 0, the usual χ² p-value is about twice
  as large as the correct one, so a small p is still strong evidence; a large
  p is not by itself a reason to remove a design term.
- Marginal R² is variance explained by fixed effects alone; conditional R²
  includes random-subject effects (subject-specific fits).
- Mixed models use all available observations if some visits are missing
  (assuming missing at random) and model the within-subject correlation
  directly; repeated-measures ANOVA requires complete data per subject and
  has restrictive sphericity assumptions.

**Teaching notes.** Emphasise the 180 observations are **not 180 independent
people**. Ask students what happens to SE/p-values if you ignore Subject and
fit an OLS of Reaction on Days. Point out that the `Days` slope SD (5.92 ms per day) is large
relative to the mean slope (10.47 ms per day), meaning some subjects increase much more than
others; this motivates random slopes. Use the Graph Builder Line Plot color
coded by Subject to make the variability tangible.

**Extension.** Try adding `(1 | Subject)` only and compare AIC/BIC using ML
for both; or request `blups = true` (List random effect estimates) and inspect
each subject's random intercept/slope. Or use **Save conditional fitted
values** and plot observed vs fitted.

**Checklist for marking.**

- [ ] Recognises repeated-measures structure (180 obs, 18 subjects).
- [ ] Fixed Days effect (B, CI, p), variance components/SDs and correlation
      reported correctly.
- [ ] LRT and marginal vs conditional R² interpreted correctly.
- [ ] Explains why mixed model > OLS/complete-case in this design; boundary
      caution understood.

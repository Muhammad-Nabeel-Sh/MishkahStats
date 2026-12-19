# 11. Building regression models

Six analysis dialogs — **Linear Models**, **Generalized Linear Models**,
**Mixed Models**, **Generalized Mixed Models**, **GEE** and **Survival
Models** — share one model-builder specification. They offer the same roles
and options vocabulary, so learning one dialog teaches most of the others.
This article is the practical guide; the short reference is also in
[The model builder](../guide/model-builder.md).

## The six dialogs

Find them in **Analyze → Association & Regression** (or **Mixed Models** /
**Advanced / Specialized** for the later ones).

| Dialog | Use it for | Outcome and link |
|---|---|---|
| **Linear Models (ANOVA, ANCOVA, Regression)** | Continuous outcome with factors, covariates and interactions; ANOVA, ANCOVA, multiple regression | Identity link, normal errors; robust SE options |
| **Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)** | Binary, count or skewed positive outcomes | Families: binomial, Poisson, quasi-Poisson, negative binomial, Gamma, inverse Gaussian; links logit, probit, cloglog, log, identity, sqrt, inverse |
| **Mixed Models (Repeated Measures, Clustered Data)** | Clustered or repeated continuous outcomes: random effects, repeated measures with a residual covariance structure | REML or ML; Satterthwaite, Kenward–Roger or asymptotic denominator df |
| **Generalized Mixed Models (Logistic, Poisson, Negative Binomial)** | Clustered binary, count or Gamma outcomes | Binomial, Poisson, negative binomial, Gamma; Laplace or adaptive Gauss–Hermite quadrature |
| **Generalized Estimating Equations (Population-Averaged GEE)** | Population-averaged clustered outcomes with a working correlation | Normal, binomial, Poisson, Gamma; exchangeable, independence, AR(1), unstructured; robust sandwich SEs |
| **Survival Models (Cox Regression, Kaplan–Meier)** | Time-to-event outcomes; Cox proportional hazards with Kaplan–Meier curves | Time, event status, optional entry time, strata, cluster, subject id and weights |

Many narrow classic analyses (**one-way ANOVA**, **two-way ANOVA**, **ANCOVA**,
**simple/multiple/polynomial regression**, **logistic/Poisson/negative
binomial regression**, **Cox regression**) are presets of these dialogs.
Their results carry **Open in model builder**, which reopens the same model
with all options available.

## Filling the dialog

The top of each dialog lists **roles** (the data columns the model takes) and
**options** (how the model is estimated, tested and reported). Roles for the
shared core:

- **Response (Y)** — the outcome; required.
- **Factors (categorical)** — grouping variables that become dummy-coded terms.
- **Covariates (numeric)** — continuous predictors, entered as linear terms.
- **Weights (optional)** — a numeric case-weight column.

Then dialog-specific roles:

- **GLM:** **Exposure, for rates** (enters as log offset), **Number of
  trials** (binomial counts; the response holds events).
- **Mixed Models:** **Grouping variables** (subject, school…), **Random
  slopes** (also select the slope variable as a fixed effect), **Repeated
  measure** (visit/time, for residual covariance), and **Weights**.
- **Generalized Mixed Models:** like Mixed, plus **Number of trials**,
  **Exposure** and **Weights**.
- **GEE:** required **Cluster**; **Order within cluster** (for AR(1) or
  unstructured correlation); optional **Number of trials**, **Exposure**,
  **Weights**; **Family** and **Link**.
- **Survival Models:** required **Time to event or censoring** and **Event
  status**; optional **Entry time**, **Strata**, **Cluster for robust SEs**,
  **Subject id** (for time-varying covariates), and **Weights**. Use **Value
  of status meaning the event happened** to say which status value is the
  event (blank: the last in sort order).

### Model terms and formula syntax

The **Model terms** field accepts a compact formula notation:

- blank — all factor interactions plus covariates (the usual starting point);
- `A + B` — main effects only;
- `A*B` — main effects and their interaction (`A + B + A:B`);
- `A/B` — B nested within A;
- `A:B` — the interaction only;
- `poly(x, 2)` — a second-order polynomial term for covariate `x`.

The dialog has **Full factorial**, **Main effects** and clickable interaction
chips built from the selected roles, so you do not have to type terms by hand.

**Hierarchical blocks** (a multiline text box in Linear Models, GLM and
Survival Models) lets you enter one model per line, for example:

```text
age + sex
A * B
```

The blocks are fitted cumulatively, so you see incremental tests between
nested models; when you use blocks, they replace **Model terms**.

For mixed and generalized mixed models, **Random terms** takes the standard
`( ... | group)` syntax, for example `(1 + age | subject)` for a random
intercept and slope per subject, or `(1 | school/class)` for nesting. Leave
it blank to get a random intercept per grouping variable (plus any random
slopes selected in the roles).

## Tests of effects and coding

- **Sums of squares / Tests of effects (Linear, Mixed, Survival):**
  - **Type I** — sequential; the order of terms matters;
  - **Type II** — marginal to higher-order terms (the R `car` default);
  - **Type III** — each term last, with sum-to-zero coding (the SPSS and
    jamovi default).
- **GLM tests:** choose the **Test statistic** — likelihood-ratio (default)
  or Wald (SPSS default) — and **Coefficient intervals** — Wald
  (estimate ± z·SE) or profile likelihood (better in small samples).
- **GLMM:** Type III or Type II effects. **Survival:** Type III, II or I
  effects, with a likelihood-ratio or Wald test statistic.
- **Robust coefficient SEs:** in Linear Models, HC3 (recommended), HC4 (high
  leverage), HC2, HC1 (Stata's robust) or HC0 (White); in Generalized Linear
  Models, model-based, HC3, HC0 or HC1. Robust SEs change the coefficient
  tests, not the model-effect tests; if you want to avoid a switch of test
  after seeing unequal variances, use robust SEs.

**Factor coding** sets the contrast used in the coefficients table:

| Coding | Meaning |
|---|---|
| Treatment (first level is reference) | Dummy coding, default |
| Treatment (last level is the reference, as in SPSS) | SPSS-style dummy coding |
| Sum / deviation | Each level vs the grand mean |
| Simple / Simple, last reference | Each level vs the first/last; intercept at the grand mean |
| Helmert | Each level vs the mean of later levels |
| Difference | Each level vs the mean of earlier levels |
| Repeated | Each level vs the next |
| Polynomial | Ordered, equally spaced levels |

Use **Coding for particular factors** to override the global coding, for
example `Dose = polynomial; Group = helmert`. The coefficients table footnote
always names the coding, so a reader can see how to interpret each row.

## Estimated marginal means, post-hoc tests and planned contrasts

- **Estimated marginal means (EMMs):** list the margins you want, one per
  comma-separated entry. `A` gives marginal means over A; `A:B` gives cell
  means; `A | B` gives A within each level of B. A pairwise-comparison table
  is produced for each EMM term, with a chosen adjustment.
- **Post-hoc adjustment:** Tukey HSD, Bonferroni, Holm, Šidák, Scheffé,
  Benjamini–Hochberg (FDR), none, or **No pairwise comparisons**.
- **Planned contrasts** (one per line, with weights in the order of the
  factor's levels), for example:

  ```text
  Drug vs placebo = Group: -2 1 1
  Group: 0 -1 1
  A:B: 1 -1 -1 1 (cells)
  ```

  In a generalized linear model with a log or logit link, each planned
  contrast also gets a ratio column (a rate ratio or an odds ratio), because
  the model is multiplicative. Choose an **Adjustment for planned contrasts**
  (none, Holm, Bonferroni, Šidák, FDR) as well. Contrasts
  that are not orthogonal are flagged, so overlapping tests are not read as
  independent.

## Options by dialog

**Linear Models** also offers **Include an intercept**, **Levene test centred
on** mean (SPSS) or median (Brown–Forsythe, R `car`), **Descriptive
statistics by cell**, **Assumption checks**, **Alpha**, and save-back
checkboxes (fitted values, residuals, standardized residuals, studentized
residuals, deleted residuals, leverage, Cook's distance).

**Generalized Linear Models** adds **Outcome type (family)** and **Link**,
**Event category** for binomial outcomes (blank: the last level in sort order), **Classification cutoff** (default
0.5), **Alpha**, robust SE options and save-back checkboxes for predicted
values, linear predictor, deviance/Pearson/standardized residuals, leverage
and Cook's distance.

**Mixed Models** adds the residual **covariance** structure for repeated
measures: none, unstructured, Toeplitz, heterogeneous Toeplitz, AR(1),
heterogeneous AR(1), antedependence, heterogeneous antedependence, compound
symmetry, or heterogeneous compound symmetry. Estimation is REML (default;
less biased variances) or ML (for comparing fixed effects by likelihood).
Denominator df are Satterthwaite (SPSS/jamovi default), Kenward–Roger (better
in small samples, slower), or asymptotic (z, χ²; Stata default). Options
include **Likelihood-ratio tests of random terms**, **Profile intervals for
random SDs**, **List random effect estimates (BLUPs)**, and save-back for
conditional/marginal fitted values and residuals.

**Generalized Mixed Models** has **Likelihood approximation**: Laplace
(default; handles any random terms) or adaptive Gauss–Hermite quadrature
(one random intercept; more accurate in small samples, set **Quadrature
points**, default 15). **Generalized Estimating Equations** has **Working
correlation** (exchangeable default, independence, AR(1), unstructured) and
**Standard errors** (robust sandwich default, approximate jackknife, fully
iterated jackknife).

**Survival Models** adds **Tied event times** (Efron default; Breslow;
exact), **Check proportional hazards**, optional **Adjusted survival curves
by** a factor with times for the table, and save-back for linear predictor,
relative risk score, martingale residuals and deviance residuals.

## Missing data in the models

Every model-builder result shows a **Missing Values** table when any selected
variable has missing values: which variable, its role, how many cases and
what happened to them. By default **Listwise deletion** drops any case missing
any model variable.

Switch **Missing data** to **Multiple imputation of predictors (mice),
pooled** to multiply impute predictors and pool the estimates by Rubin's
rules. You can set:

- **Imputations (m):** default 20 (2–200);
- **Imputation iterations:** default 10;
- **Imputation seed:** default 1, so a repeated analysis is reproducible;
- **Interactions in the imputation model:** carry them automatically or
  main effects only;
- **MNAR sensitivity:** a variable (the response or a numeric predictor)
  whose imputed values are shifted, and the shifts (δ) to try; leave both
  blank for no sensitivity analysis.

Notes:

- Only predictor values are imputed; a case missing a non-imputed variable
  is still excluded, and the footnote states how many cases are used.
- Multiple imputation is available for Linear, Generalized Linear, Mixed
  (without a residual covariance structure) and Survival Models (not with
  entry times). It is not available for GEE or Generalized Mixed Models; the
  result or dialog says so.
- If no predictor value is missing, the model runs normally and reports an
  information note.
- Mixed models also support a two-level imputation model with a cluster
  random intercept (methods `2l.pan`, `2l.bin`).

## Choosing package defaults

The first option in every model-builder dialog is **Use the defaults of** —
Mishkah Stats (recommended settings), **SPSS**, **SAS**, **Stata** or **R**.
Selecting a package sets that procedure's default options before the analysis
runs and the result says what was changed and which conventions of that
package are not available here. For example, choosing **SPSS** gives Type III
tests and last-level reference dummy coding, while **R** uses Type I sums of
squares or likelihood-ratio tests and profile likelihood intervals where
appropriate. Your own choices for options the preset does not touch are kept.

This is a convenience for replicating a familiar workflow, not a claim that
every package feature exists here. Read the compatibility notes in the result
when you use a preset.

## Reading the model result

A model-builder result on the **Output** page contains, depending on the
dialog and options:

- the fitted model formula and number of cases used;
- **Tests of model effects** (ANOVA-style table with SS, df, test statistic,
  p and effect sizes such as partial η² with CI);
- the **Coefficients** table (estimates, SE, test statistic, p, CI), with a
  footnote naming the factor coding and any robust SE choice;
- **Estimated marginal means** tables and **Pairwise comparisons**, with
  simple effects where requested;
- **Planned contrasts** table;
- descriptives by cell when requested, assumption checks, missing-value
  table, model fit indices (AIC/BIC or likelihood-ratio change across blocks),
  and any warnings;
- the step-by-step derivation, validation badge and provenance, as every
  other result;
- for the Linear Model and Generalized Linear Model, a **Prediction
  profiler** under the result — expand it to move one predictor at a time and
  see the predicted outcome from the fitted model;
- **Copy code** for runnable R.

## Saving columns back to the dataset

The save-back checkboxes add columns to the dataset when the analysis runs.
For example, a linear model can save fitted values (`PRE`), residuals
(`RES`), standardized residuals (`ZRE`), studentized residuals (`SRE`),
deleted residuals (`SDR`), leverage (`HAT`) and Cook's distance (`COO`).
Survival models can save linear predictor, relative risk score, martingale
residuals and deviance residuals; mixed models conditional and marginal fitted
values and residuals. Saved columns are prefixed by the code shown in the
checkbox description. Use them for follow-up plots and assumption checks.

Save-back is not available for analyses added to **Data Tables**, because
those rerun on every edit and must not modify the table's dataset (see
[Data Tables](12-data-tables.md)).

## A worked example

**Two-factor ANOVA with interaction (Linear Models)**
1. **Analyze → Association & Regression → Linear Models**.
2. **Response (Y):** `battery_life`; **Factors:** `material`, `temperature`;
   leave **Model terms** blank to get both factors and their interaction.
3. Choose **Sums of squares** Type III, **Post-hoc adjustment** Tukey,
   and enter `material, temperature` in **Estimated marginal means** if you
   want marginal means with comparisons.
4. Run. Read the tests of model effects (F, p, partial η²) and the
   coefficients table (whose footnote states the coding), then the EMM and
   pairwise-comparison tables. Check the caution panel and the assumption
   checks, and use the saved residual columns if you asked for them.

**Logistic regression (Generalized Linear Models)**
1. Choose **Generalized Linear Models**. Set **Response (Y)** to the binary
   outcome column, add factors and covariates, and check that **Outcome type
   (family)** is **Binomial**.
2. Set the **Event category** to the level that means the event if it is not
   the last level in sort order.
3. Choose Type III tests, likelihood-ratio test, and a classification cutoff
   if you want the classification table.
4. Run and read the odds ratios (exponentiated coefficients) with CIs and
   the model-effect tests. Check the events-per-variable caution if events
   are few.

## Tips

- Start simple: fit main effects, then add interactions with a reason.
- Decide the coding and sum-of-squares type before looking at p-values; the
  result footnote tells you what was used.
- Report effect sizes and confidence intervals alongside p-values.
- When observations are clustered or repeated, use **Mixed Models** or
  **GEE** rather than ordinary linear/GLM models.
- For survival models, always check the proportional-hazards result.
- If a factor has a level with very few observations, expect warnings and
  interpret coefficients for that level cautiously.

Next article: [12. Data Tables](12-data-tables.md).

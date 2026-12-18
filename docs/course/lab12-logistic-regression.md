# Lab 12: Logistic regression and prediction

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `pima_diabetes` ·
> **Prerequisites:** Lab 11 recommended
> **Manual links:** [Building regression models](../manual/11-model-builder.md) ·
> [Clinical, diagnostic and survival analysis](../manual/14-clinical-and-diagnostic-analysis.md)

## Learning goals

By the end of this lab, students should be able to:

- fit a binary logistic regression in **Generalized Linear Models**;
- interpret odds ratios and their confidence intervals;
- read classification performance and in-sample optimism;
- use model fit statistics (AIC, McFadden R², AUC) and discuss data-quality
  issues such as implausible zeros.

## Before you start

On **Data**, choose **Pima Indians Diabetes** (`pima_diabetes`; 768 women,
variables include `glucose`, `bmi`, `age` and binary `outcome`: 1 = diabetes,
0 = no diabetes). Research question: **are glucose, BMI and age associated
with diabetes?**

## Part 1 — Fit the logistic model

1. Open **Analyze → Association & Regression → Generalized Linear Models**.
   Set **Response (Y)** = `outcome`, **Covariates (numeric)** = `glucose`,
   `bmi`, `age`. Set **Outcome type (family)** = **Binomial**; leave **Link**
   auto and **Event category** blank (the higher value, 1, is the event).
   Leave **Model terms** blank and run.
2. Read the **Tests of Model Effects**, **Model Fit** and **Coefficients**
   tables. Note that the model models the probability `outcome = 1` (the info
   line confirms this).
3. Record the odds ratio (OR), its 95% CI and p-value for each predictor.

**Questions.**

- How many observations and how many events (diabetes cases) are in the
  dataset? What percentage is that?
- Report the three ORs with 95% CIs and p-values (3 decimals for ORs).
- Interpret the OR for `glucose` per 1 mg/dL and per 10 mg/dL. What is the
  odds ratio for a 10 mg/dL higher glucose at fixed BMI and age? (Compute
  OR^10.)
- Which predictors are statistically significant?

## Part 2 — Classification and model performance

1. Read the **Classification at a Predicted Probability of 0.50** table:
   sensitivity, specificity and overall accuracy. Note the footnote that this
   is measured on the same data used to fit the model.
2. In **Model Fit**, record the model likelihood-ratio χ² with df and p, AIC,
   McFadden R², Nagelkerke R², Tjur R² and AUC.
3. Read the **Hosmer–Lemeshow** note below the classification table (p
   value). Why might a non-significant Hosmer–Lemeshow result not guarantee
   good calibration?
4. Optional: re-run with **Classification cutoff** = 0.30 instead of 0.50 and
   compare sensitivity and specificity. Which cutoff is preferable depends on
   the cost of false negatives vs false positives.

**Questions.**

- Report sensitivity, specificity and overall accuracy at the 0.50 cutoff.
- Report model LR χ²(df), p, AIC, McFadden R² and AUC. Is the model
  discriminative? How would you describe AUC = .82?
- Why are these performance numbers likely optimistic? What would you add
  before clinical use?

## Part 3 — Check data quality and sensitivity (discussion and extension)

1. In **Data → Data View**, inspect `bmi`, `glucose`, `insulin` and
   `skin_thickness`: some entries are 0. Are these plausible physiological
   values? Check with **Summary**.
2. Discuss: should zeros in `bmi` or `glucose` be treated as missing codes
   before analysis? (If your instructor asks, use **Variable View → Missing**
   or **Define Missing Values** to mark 0 as missing, then rerun the model
   and compare. Report that this changes the sample size and results.)
3. Optional second dataset: choose `heart_disease` and fit `disease` from
   `age`, `sex`, `oldpeak`, `exang` (enter all four as **Covariates**; they
   are numeric or 0/1 codes) as a binomial GLM; compare effect sizes and the
   AUC. If you enter `sex` and `exang` as **Factors**, the default model adds
   their interaction. (`heart_disease` is used again in Lab 17.)

## Discussion questions

- Why report odds ratios instead of raw logit coefficients? When is an odds
  ratio misleading as a summary of risk?
- The dataset has 768 rows and no missing cells in the usual sense, yet
  domain knowledge suggests some zeros are missing codes. How should a
  statistician handle this? What would you document?
- Sensitivity at cutoff .50 is much lower than specificity. If this were a
  screening test, would you lower the cutoff? Explain the trade-off.

## Instructor notes and answers

**Answers.**

- n = **768**; `outcome` = 1 for **268** women (**34.9%**), 0 for 500. Note
  zeros on this data check: `bmi` has 11 zeros and `glucose` has 5 zeros
  (plus many zeros in `insulin`/`skin_thickness`); these are commonly treated
  as missing in domain analyses. For Part 1 we keep the dataset as provided
  so every student reproduces the same output; Part 3 asks them to critique
  this.
- Model: **Model LR χ²(3) = 237.80, p < .001**; AIC **763.68**; McFadden
  R² **.239**, Cox–Snell .266, Nagelkerke **.367**, Tjur .290; **AUC = .821**;
  residual deviance 755.68 on df 764; Pearson χ²/df 1.09. No cautions.
- Coefficients/ORs:
  - Intercept B = −8.394 (SE .666), p < .001.
  - **glucose:** B = .03251, z = 9.77, p < .001; **OR = 1.033** (95% CI
    1.026 to 1.040). Per 10 mg/dL: 1.033^10 ≈ **1.38**.
  - **bmi:** B = .08159, z = 6.03, p < .001; **OR = 1.085** (1.057 to
    1.114). Per 10 units ≈ **2.26**.
  - **age:** B = .03016, z = 3.95, p < .001; **OR = 1.031** (1.015 to
    1.046). Per 10 years ≈ **1.35**.
  All three are statistically significant. Model effects LR χ²: glucose
  119.99, bmi 41.68, age 15.72 (each df 1, p < .001; age p < .001 as well).
- Classification at .50: observed 0 → 439 predicted 0, 61 predicted 1;
  observed 1 → 117 predicted 0, **151 predicted 1**. **Sensitivity = 56.3%**,
  **specificity = 87.8%**, overall accuracy **76.8%**. Hosmer–Lemeshow
  χ²(8) = **8.92, p = .349** (little power in small samples; large samples
  flag trivial departures; read with calibration plot).
- Performance is in-sample (optimistic): the model was fitted and evaluated
  on the same 768 women; external validation (new setting/time), optimism
  correction (bootstrap/cross-validation) and calibration are needed before
  clinical use. AUC .821 means good discrimination (a common rough guide calls .7–.8
  acceptable and .8–.9 excellent, but this value is in-sample and so
  optimistic; "good" is a safe description).
- Cutoff 0.30: sensitivity rises to **78.0%** (209/268), specificity falls to
  **68.4%** (342/500) and overall accuracy is **71.7%**.
- Optional `heart_disease` (n = 303; `age`, `sex`, `oldpeak`, `exang` as
  covariates): LR χ²(4) = 122.98, AIC = 305.01, AUC = .843. ORs: age 1.054
  (1.019 to 1.090) per year, sex 4.10 (2.14 to 7.86), oldpeak 2.03 (1.53 to
  2.71) per unit, exang 5.55 (2.98 to 10.35); all p < .01.
- Lowering cutoff to .30 raises sensitivity and lowers specificity; choice
  depends on consequences/prevalence and should be pre-specified (see Lab 17
  for cut-offs and decision curves).

**Teaching notes.** Watch for students leaving `family` on something other
than Binomial; confirm the info line says "Modelling the probability that
outcome = 1". OR interpretation: a common error is saying "risk increases
1.033-fold" — it is the **odds**. Ask why a 1 mg/dL OR looks small: scale
matters, so report per 10 mg/dL too. Part 3 is a rich discussion about data
quality; if you have time, run the missing-zero sensitivity and compare
sample sizes/ORs.

**Extension.** Use **Save predicted values**? (GLM dialog offers save-back
checkboxes) to add predicted probabilities to the dataset, then run
**ROC Curve Analysis** or **Calibration Curve** on heart_disease/gbsg. Keep
the model predictions in mind as in-sample.

**Checklist for marking.**

- [ ] Event count/percentage and model LR χ²(df), p, AIC, R² and AUC correct.
- [ ] ORs with CIs and per-10-unit conversions correct; significance stated.
- [ ] Sensitivity/specificity/accuracy and HL result reported.
- [ ] Explains in-sample optimism and the zero-coded missing-data issue.

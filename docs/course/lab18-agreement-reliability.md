# Lab 18: Agreement and reliability

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `psych_diagnoses`, `lab_method_comparison` ·
> **Prerequisites:** Labs 4 and 10 recommended
> **Manual links:** [Agreement and psychometrics](../manual/28-agreement-and-psychometrics.md) ·
> [Clinical, diagnostic and survival analysis](../manual/14-clinical-and-diagnostic-analysis.md)

## Learning goals

By the end of this lab, students should be able to:

- choose between chance-corrected categorical agreement coefficients;
- report Fleiss' kappa and Krippendorff's alpha with their interpretation;
- quantify agreement and reliability for continuous methods using ICC,
  Bland–Altman, Passing–Bablok and Deming regression;
- explain why repeated replicates complicate inference and how study design
  affects agreement statistics.

## Before you start

Two datasets:

1. **Psychiatric diagnoses by six raters** (`psych_diagnoses`: 30 patients,
   six raters `rater1`–`rater6`, five diagnostic categories).
2. **Laboratory method comparison** (`lab_method_comparison`: 80 samples × 2
   replicates = 160 rows, variables `sample`, `replicate`, `reference`,
   `new_method`).

## Part 1 — Categorical agreement among six raters (`psych_diagnoses`)

1. On **Data**, choose `psych_diagnoses`. On **Data → Summary**, inspect the
   rating categories and note the number of subjects (rows) and raters.
2. Run **Analyze → Reliability & Agreement → Fleiss' Kappa** with
   **Rater columns (3+)** = `rater1` through `rater6`. Record κ, SE, z, p,
   number of subjects/raters/categories and the interpretation.
3. Run **Krippendorff's Alpha** with the same six rater columns and
   **Measurement level** = **Nominal**. Record α, interpretation, observed
   disagreement (Dₒ), expected disagreement (Dₑ), subjects, raters and missing
   ratings.
4. Compare the two coefficients. Are they on the same scale (roughly 0–1 with
   chance correction)? Why might they differ slightly?

**Questions.**

- Report Fleiss' κ with SE and p. What is the verbal interpretation given by
  the app?
- Report Krippendorff's α, Dₒ and Dₑ, and its interpretation. What does
  "expected disagreement" represent?
- Is agreement acceptable for clinical diagnosis? What would you recommend
  before using these diagnoses as a gold standard?

## Part 2 — Method comparison and reliability (`lab_method_comparison`)

### A. Linear relationship between methods (all 160 pairs)

1. On **Data**, choose `lab_method_comparison`. Confirm the 160 rows (80
   samples × 2 replicates) and that no Select Cases/Weight settings are on.
2. Run **Reliability & Agreement → Passing-Bablok Regression** with
   **Reference method** = `reference` and **Test method** = `new_method`
   (order matters: y = `new_method`, x = `reference`). Record slope and its
   95% CI, intercept and CI, n pairs, and the cusum linearity p-value.
3. Run **Deming Regression** with the same roles and default error-variance
   ratio λ = 1.0. Record slope, intercept and CIs.
4. Compare: Passing-Bablok's slope CI excludes 1 (what does that imply about
   proportional bias?), while Deming's CIs include 1 and 0. Why might their
   conclusions differ? Note the duplicate pairs per sample.

### B. One pair per sample: Bland–Altman and ICC

5. Turn on **Select Cases** (`replicate = 1`) using Analyze → Data
   Preparation → Select Cases. Re-run **Passing-Bablok Regression** on the
   80 first replicates. Record slope, CI, intercept, CI and cusum p. Did the
   confidence interval change compared with all 160 pairs?
6. With the same selection active, run **Reliability & Agreement →
   Bland-Altman Analysis** with **Method 1** = `reference`, **Method 2** =
   `new_method`. Record mean difference (bias) with CI, SD of differences,
   upper and lower limits of agreement with CIs, and number of points outside
   limits.
7. Still with the selection active, run **Intraclass Correlation Coefficient
   (ICC)** with **Rater columns** = `reference`, `new_method`; choose
   **ICC type** = **ICC(2,1) — two-way random**. Record ICC(2,1), 95% CI, F
   with df, and subjects/raters. (Optional: compare with default ICC(1,1).)
8. Turn **Select Cases** off (run with empty condition) afterwards.

**Questions.**

- For PB on all 160 pairs: report slope, CI, intercept, CI, cusum p.
  For PB on 80 replicate-1 pairs: report values. What changed and why?
- For Deming: report slope and intercept CIs. Does λ = 1 seem reasonable?
  How would you justify another λ?
- For Bland–Altman: report bias with CI and limits of agreement with CIs.
  How many of 80 points lie outside? Which method reads higher on average?
  Is the bias clinically acceptable? What information do you need to judge?
- For ICC(2,1): report ICC and CI, F(df1,df2). How do you interpret it?
  What is the difference between ICC(1,1) and ICC(2,1) in design terms?

## Discussion questions

- Why are kappa and ICC not interchangeable with raw percentage agreement?
  Give an example where raw agreement is high but kappa is low.
- Passing-Bablok and Deming use different assumptions about measurement error.
  Which would you trust if both methods have substantial measurement error?
  What does the Bland–Altman plot add beyond a regression line?
- Replicate measurements on the same samples are correlated. How could this
  distort confidence intervals or tests in this lab? What design would avoid
  the issue?

## Instructor notes and answers

**Answers.**

- **Fleiss' kappa** (`psych_diagnoses`, 6 raters, 30 patients, 5 categories):
  **κ = 0.4302**, SE = 0.0244, z = 17.65, p < .001 (shown as 0.0),
  interpretation **Moderate Agreement**. Table marginals p_j: Cat 1 .306,
  Cat 2 .144, Cat 3 .239, Cat 4 .144, Cat 5 .167.
- **Krippendorff's alpha** (Nominal): **α = 0.4334**, interpretation **Fair**;
  Dₒ = 0.4444, Dₑ = 0.7844; 30 subjects, 6 raters, 0 missing ratings. Both
  coefficients are chance-corrected and just above .43; wording differs
  between the app's scales ("moderate" vs "fair"). Chance-corrected numbers
  address different chance models/weighting; do not expect identical values.
- Agreement around .43 is far from excellent; diagnoses are not interchangeable
  as a reference standard. Recommend clearer operational criteria, rater
  training, consensus/adjudication, and investigating specific categories with
  low agreement.
- **Passing–Bablok (all 160 pairs):** slope **1.0404** (95% CI 1.0167 to
  1.0652), intercept **0.0774** (95% CI −0.0475 to 0.1797); cusum linearity
  **p = .919** (linearity plausible). Slope CI excludes 1 → evidence of
  proportional bias (new method slopes ~4% higher per unit).
- **Deming (λ = 1, all 160):** slope **1.0342** (95% CI 0.9759 to 1.0925),
  intercept **0.1067** (95% CI −0.2052 to 0.4185). Both CIs include 1 and 0;
  no significant proportional/constant bias at .05. Deming assumes errors in
  both methods with variance ratio λ; Passing–Bablok is non-parametric and
  robust to outliers, so different assumptions/SEs can disagree. With
  duplicates (160 pairs from 80 samples), CIs that treat pairs as independent
  are too narrow / miscalibrated; results should be interpreted with care.
- **Passing–Bablok with `replicate = 1` (80 pairs):** slope **1.0298**
  (95% CI 0.9946 to 1.0662), intercept **0.0953** (95% CI −0.0739 to 0.2632);
  cusum **p = .759**. CI now includes 1 (no significant proportional bias);
  demonstrates sensitivity to the replicate handling/sample size and
  confirms the importance of not treating 160 correlated pairs as 160
  independent samples.
- **Bland–Altman (replicate = 1, Method 1 = reference, Method 2 = new):**
  bias = **−0.2784** (95% CI −0.3578 to −0.1990); SD of differences = .3568;
  upper LoA **0.4209** (95% CI 0.2834 to 0.5584); lower LoA **−0.9778**
  (95% CI −1.1153 to −0.8403); 5 of 80 points outside limits (about the
  expected 5%). Difference = reference − new_method; equivalently new method
  reads on average 0.278 higher than reference. Limits are −0.978 to +0.421
  for reference−new (or −0.421 to +0.978 for new−reference). Whether this is
  clinically acceptable depends on the pre-specified total allowable error,
  not on statistical significance; the CI for bias excludes 0 (systematic
  bias) and the interval width matters.
- **ICC (replicate = 1, reference vs new_method, ICC(2,1)):** **ICC = 0.9930**
  (95% CI 0.9899 to 0.9961), F(79, 79) = **454.52**, p < .001. Very high
  reliability/consistency. With default ICC(1,1): ICC = 0.9930 (CI 0.9899 to
  0.9961), F(79, 80) = 284.71. ICC(1,1) is one-way random, ICC(2,1) two-way
  random (both raters random and subjects crossed); ICC describes consistency/
  agreement relative to between-subject spread so high ICC does not by itself
  prove agreement limits are clinically acceptable — always pair with
  Bland–Altman and absolute agreement criteria.

**Teaching notes.** The duplicates in `lab_method_comparison` are a deliberate
trap for CIs: students should notice that 160 pairs are not 160 independent
samples; selecting replicate=1 changes the PB CI from excluding to including
1. The stability of the Bland-Altman 5/80 outside limits illustrates normal
variation around limits; not all outliers are errors. Use the manual's
[Agreement and psychometrics](../manual/28-agreement-and-psychometrics.md)
for coefficient choices. Also emphasise that the bias sign flips if methods
are swapped.

**Extension.** Run **Gwet's AC2** or **Conger's Kappa** on `psych_diagnoses`;
or **SEM & MDC** on the two methods (with replicate=1) to translate error into
measurement units. Or use **Bland–Altman Limits of Agreement (Proportional
Bias)** to test whether difference depends on magnitude.

**Checklist for marking.**

- [ ] Fleiss κ and Krippendorff α values, SEs/interpretations and chance
      correction explained.
- [ ] PB all-160 vs replicate-1 and Deming CIs reported; proportional bias
      discussed.
- [ ] Bland–Altman bias/CIs/LoAs/outliers and clinical-acceptance caveat.
- [ ] ICC(2,1) value/CI, model difference, and replicate dependence discussed.

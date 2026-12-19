# Lab 23: Survey sampling, weights and complex samples

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `survey_api_strat`, `survey_api_clus1` ·
> **Prerequisites:** Labs 6 and 8 recommended
> **Manual links:** [Preparing and cleaning data](../manual/10-preparing-and-cleaning-data.md) ·
> [Data entry and editing](../manual/02-data-entry.md)

## Learning goals

By the end of this lab, students should be able to:

- recognise sampling weights, strata, clusters (PSUs) and finite population
  correction in a survey dataset;
- run **Complex Samples** for weighted means, proportions and regression and
  read design effects and design df;
- draw a stratified sample with a fixed seed and inspect the generated
  design columns;
- explain why ignoring the survey design changes standard errors and
  conclusions.

## Before you start

Two bundled survey datasets derived from California schools:

- **Stratified sample** (`survey_api_strat`, 200 schools; strata `stype`,
  sampling weight `pw`, finite-population size `fpc`).
- **One-stage cluster sample** (`survey_api_clus1`, 183 schools in 15
  school districts; PSU/cluster `dnum`, weight `pw`, `fpc`).

Both include school API scores `api00`, `api99`, meal programme `meals`,
English learners `ell`, enrolment `enroll`, etc. Design metadata is encoded
in the columns `pw`, `fpc`, `stype`, `dnum`.

## Part 1 — Inspect the survey files

1. On **Data**, choose `survey_api_strat`. Note rows and columns. In
   **Summary**, record counts of `stype` (E/M/H), and the mean of `pw` and
   `fpc`.
2. On **Data → Variable View**, check the types/labels of `pw`, `fpc`,
   `stype`, `dnum`.
3. Switch to `survey_api_clus1` and repeat: rows, unique clusters (`dnum`),
   counts by `stype`, values of `pw`/`fpc`.

**Questions.**

- How many schools are in each dataset? How many strata in the stratified
  file, and how many clusters in the cluster file?
- What are the distinct values of `pw` and `fpc` in each file? Why might they
  be constant within a design?
- Which variables would you declare as **Weight**, **Strata**, **Clusters
  (PSU)** and **FPC** for each dataset?

## Part 2 — Complex Samples on the stratified design

1. With `survey_api_strat` active, open **Analyze → Advanced / Specialized
   → Complex Samples** (search "Complex Samples").
2. Fill the roles:
   - **Sampling weights** = `pw`;
   - **Strata (optional)** = `stype`;
   - leave **Clusters / primary sampling units (optional)** empty (there is
     no PSU column for this stratified sample);
   - **Population size per stratum, for the FPC (optional)** = `fpc`;
   - **Means and totals (numeric)** = `api00`;
   - **Proportions (categorical)** = `stype`;
   - **Regression: outcome** = `api00`; **predictors** = `meals`, `ell`,
     `enroll`; **Regression family** = Gaussian.
   Run.
3. Read the **Survey design** info line, **Weighted Means and Totals**,
   **Weighted Proportions** and **Design-Based Regression** tables.

**Questions.**

- Report the design description: weights, population size, number of strata,
  sampled cases and design df. What is the weighted mean of `api00` with SE
  and 95% CI? What is its design effect?
- Describe the weighted proportions of school types E/H/M.
- In the design-based regression, report the coefficients, SEs and p-values
  for `meals`, `ell` and `enroll`. What do the signs mean?
- Why does the design df equal 197 here (close to n − 1)? What happens to
  residual degrees of freedom if you misspecify the design?

## Part 3 — Complex Samples on the cluster design

1. Switch to `survey_api_clus1`. Run **Complex Samples** with:
   - **Sampling weights** = `pw`; **Clusters / primary sampling units** =
     `dnum`; **Population size ... for the FPC** = `fpc`;
   - no strata;
   - Means = `api00`; Proportions = `stype`; Regression outcome = `api00`,
     predictors = `meals`, `ell`, `enroll`.
2. Read the survey design info line, weighted means/proportions, and
   design-based regression. Also note any **Validity & assumptions** caution
   about constant `pw`/`fpc`—these are expected when weights/FPC are constant
   by design, not data errors.
3. Compare the standard error and design effect for the mean `api00` between
   the stratified and cluster analyses.

**Questions.**

- Report the weighted mean `api00`, SE, 95% CI and design effect for the
  cluster sample. How does the design effect compare with the stratified
  design?
- Report cluster design df. Why is the design df so much smaller than n?
  What does that do to regression standard errors/p-values?
- Report the regression coefficients for `meals`, `ell`, `enroll`. Are they
  similar to the stratified estimates? Compare SEs and p-values for `meals`
  and `enroll`.
- Why do cluster samples usually have design effects > 1 while stratified
  samples can have design effects < 1?

## Part 4 — Draw a sample with a fixed seed

1. With `survey_api_strat` active, open **Analyze → Data Preparation → Draw
   a Sample (new dataset)**.
2. Set **Method** = **Stratified**, **Strata** = `stype`,
   **Sampling fraction** or **Sample size** = 60, **Allocation** =
   **Proportional**, **Seed** = 7, **New dataset name** = `survey_sample`.
   Apply.
3. Read the result: cases in frame, sample size, sampled per stratum, seed
   recorded. Open `survey_sample` in **Data** (Browse datasets or data picker).
4. Inspect its rows/columns: which new columns were added (`sample_prob`,
   `sample_weight`, `sample_population`, `sample_stratum`)?
5. Optional: with `survey_sample` active, run **Complex Samples** using
   Weight `sample_weight`, Strata `sample_stratum`, FPC `sample_population`,
   Means `api00`. Does the result use the sample weights?

**Questions.**

- How many cases were sampled from each stratum? What were the frame sizes
  and the selected cases? How many new columns did the new dataset gain?
- What are `sample_prob`, `sample_weight` and `sample_population` for a
  sampled school? Why must the original dataset remain unchanged?
- If you re-run the sampling step with the same seed, on the same data/frame,
  do you get the same rows? Why is the seed reported and recorded in history?
- Why is a simple random sample not the same as this stratified sample when
  estimating precision?

## Discussion questions

- Suppose a colleague ignores the survey design and runs ordinary regression
  `api00 ~ meals + ell + enroll` on the cluster dataset. Which results would
  differ (coefficients, SEs, p-values)? Why?
- For which of these designs is **finite population correction** (FPC)
  important? What happens to standard errors if the sample is a large
  fraction of the population (for example n = 60 from N = 200)?
- Survey weights and `Weight Cases` both use weights. How do sampling
  weights differ from frequency weights, and why can using frequency-weight
  machinery on sampling weights be wrong?
- If you were planning a new survey with a 5% margin of error and 95%
  confidence, how would you use the **Survey Sample Size (Margin of Error)**
  calculator in **Power & Sample Size**? (Consult the calculator; try
  DEFF = 1 vs 1.5 and response rate 70%.)

## Instructor notes and answers

**Answers.**

- **File inspection:**
  - `survey_api_strat`: **200 rows**, 12 columns; `stype` counts **E 100,
    H 50, M 50**; `pw` varies by stratum (E 44.21, H 15.10, M 20.36; weights sum to
    6,194); `fpc` is constant within a stratum (E 4421, M 1018, H 755; sum
    6,194).
  - `survey_api_clus1`: **183 rows**, 12 columns; **15 unique clusters**
    (`dnum`); `stype` counts **E 144, H 14, M 25**; `pw` constant 33.847
    (~6194/183) and `fpc` constant **757** by design.
  - Design variables: Weight = `pw`; Strata = `stype` (strat file); Clusters
    = `dnum` (cluster file); FPC = `fpc`.
- **Complex Samples stratified:**
  - Survey design info: weights `pw` (population size **6,194**); **3
    strata** (`stype`); FPC; **200 sampled cases**; **197 design df**
    (clusters minus strata, i.e., no PSU -> n − strata = 197). Taylor
    linearisation SEs.
  - Weighted mean `api00` = **662.29**, SE **9.41**, 95% CI **643.85 to
    680.73**, design effect **1.204**, weighted total 4,102,207.9 (SE
    58,278.98).
  - Weighted proportions `stype`: E **.7138**, H **.1219**, M **.1644**;
    SEs and design effects are 0 because `stype` is also the stratification
    variable: the stratum shares are fixed by the design, so there is no
    sampling error to estimate (a good point to raise; do not report these
    as real SEs).
  - Design-based regression: intercept 869.88 (SE 10.76, p < .001);
    **meals B = −3.184** (SE .254), t = −12.55, p < .001, CI −3.685 to
    −2.683; **ell B = −0.432** (SE .362), t = −1.19, p = .235, CI −1.147 to
    0.283; **enroll B = −0.0742** (SE .0090), t = −8.25, p < .001, CI
    −0.0920 to −0.0565; residual df = 194. Negative coefficients mean higher
    meals/ell/enrollment associated with lower API, though ell is not
    significant.
- **Complex Samples cluster:**
  - Design: weights `pw`, population 6,194, **15 clusters** (`dnum`), FPC,
    **183 sampled cases**, **14 design df** (clusters − 1); the regression t tests use
    **11 df** (14 minus the 3 predictors). The app shows a high-severity
    caution that `pw` and `fpc` are constant; that is expected in this file
    (equal-probability cluster sample), not a data error.
  - Weighted mean `api00` = **644.17**, SE **23.54**, 95% CI **598.03 to
    690.31**, design effect **9.346** (~9.3× variance of SRS), weighted
    total 3,989,985.47 (SE 898,363.64). Proportions E .7869 (SE .0463, deff
    2.40), H .0765 (.0268, deff 1.91), M .1366 (.0296, deff 1.40).
  - Design-based regression: intercept 861.82 (SE 15.38, p < .001); meals
    **−3.258** (SE .296), t = −11.01, p < .001, CI −3.909 to −2.607;
    ell −0.520 (SE .379), p = .198, CI −1.355 to 0.315; enroll **−0.0703**
    (SE .0130), t = −5.39, p = .00022, CI −0.0990 to −0.0416; df 11.
    Coefficients are similar to strat, but SEs/p-values reflect the clustered
    design; `enroll` p changes from about 8e-11 (ordinary regression, SE .0102) to
    .00022 (design-based, SE .0130), still significant; ignoring the design
    makes SEs too small (for `meals` .185 instead of .296, for `ell` the
    naive p is .075 against .198).
  - Clustering reduces effective information (deff 9.3 for mean) because
    schools within districts are similar; stratification reduces variance
    (deff 1.2 because between-stratum variation); finite-population
    correction further reduces variance when sampling fraction is large.
- **Draw a Sample** (stratified, n=60, seed=7 on `survey_api_strat`):
  Created `survey_sample`: **60 of 200 cases**, seed 7, **E 30, H 15, M 15**
  (proportional to frame E100 H50 M50); no cases excluded; 16 columns (the
  original 12 plus 4 new). The new columns take values: `sample_prob` **.3**
  for all rows (30/100 = 15/50); `sample_weight` **3.3333**; `sample_population`
  **100** for E and **50** for H/M (stratum sizes); `sample_stratum` E/H/M.
  - Re-running with the same seed on the same frame yields an identical
    sample; the original dataset is unchanged.
- Survey sample size calculator in **Power & Sample Size** (`Survey Sample
  Size (Margin of Error)`): specify prevalence/expected proportion, margin of
  error, confidence, design effect and expected response rate. It reports the
  required sample size before and after design/response adjustments. For
  margin of error 0.05, expected proportion 0.5 and 95% confidence it gives
  n = 385 (n₀ = 384.15); with DEFF 1.5 and a 70% response rate it gives
  n = 577 and tells you to contact 825.

**Teaching notes.** Distinguish `Weight Cases` (frequency weights, repeats
rows) from survey sampling weights (inverse selection probability with design
inference) — using frequency weights for survey weights understates
uncertainty. Point out cluster design has fewer design df (number of PSUs
minus strata), causing heavier-tailed t tests and wider CIs; the regression df
(11) reflects this. For the stratified dataset, leave Clusters blank; adding
a PSU that is actually a unique school would mis-specify. Caution about
constant `pw`/`fpc` is expected in cluster file. Make sure students clear
Select Cases before Complex Samples.

**Extension.** In Part 4, run Complex Samples on `survey_sample` with
`sample_weight`, `sample_stratum`, `sample_population`, means `api00`; compare
weighted mean with the full stratified sample (662.29): the 60-case sample gives
mean 654.55, SE 13.00, 95% CI 629.07 to 680.03, design effect 0.924, with 57
design df and population size 200. Or use **Power &
Sample Size → Survey Sample Size (Margin of Error)** to plan a new survey
with DEFF 1.5 and expected response rate.

**Checklist for marking.**

- [ ] Survey structure and correct design variables identified for both files.
- [ ] Stratified weighted mean/SE/CI/deff and regression coefficients correct.
- [ ] Cluster design df/deff/mean/regression correct; explains design effect
      and SE impact.
- [ ] Draw sample output: 60 rows, 30/15/15 per stratum, seed 7, design
      columns, original unchanged, reproducibility.

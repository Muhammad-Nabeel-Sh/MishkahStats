# Lab 15: MMRM, dropout and multiple imputation

> **Level:** Advanced · **Time:** 60–75 min · **Datasets:** `mmrm_trial` ·
> **Prerequisites:** Labs 6 and 14 recommended
> **Manual links:** [Building regression models](../manual/11-model-builder.md) ·
> [Preparing and cleaning data](../manual/10-preparing-and-cleaning-data.md)

## Learning goals

By the end of this lab, students should be able to:

- inspect a longitudinal trial dataset with monotone dropout;
- fit a mixed model for repeated measures (MMRM) and read treatment-by-visit
  estimates;
- compare covariance structures (unstructured vs AR(1));
- explain how MMRM handles missing outcomes under MAR and how that differs
  from complete-case analysis and multiple imputation.

## Before you start

On **Data**, choose **Repeated-Measures Trial (synthetic)** (`mmrm_trial`:
120 subjects measured at weeks 0, 4, 8, 12 and 16; variables `subject`, `visit`,
`trt` (Drug/Placebo), `baseline`, `outcome`). The synthetic outcomes decline
over time with dropout; `outcome` has missing values after dropout. This is
not real patient data.

## Part 1 — Inspect the missingness pattern

1. On **Data → Data View**, check the row/column counts: 600 rows (120 × 5
   visits). Open **Summary** for `outcome` and note the missing percentage;
   or run **Analyze → Data Preparation → Missing Values Report** for
   `outcome`.
2. Run **Check data**; read any missingness caution.
3. Look at the data by `visit`: run **Analyze → Explore & Describe →
   Descriptives by Group** for `outcome` with *Grouping variable* = `visit` and
   read the *Missing* column, or inspect a few subjects in **Data View**. Notice
   that a subject missing a later visit still has earlier visits; dropout is
   monotone (once missing, later visits missing).
4. Note `baseline` is complete for all rows; `outcome` is the incomplete
   variable.

**Questions.**

- How many subjects, visits and total rows are there? How many `outcome`
  values are missing, and what percent is that?
- Why is a complete-case analysis (dropping any subject with a missing visit)
  wasteful here? What assumption does it make?
- What does MMRM assume about the missing outcomes given the observed data?

## Part 2 — Fit an unstructured MMRM

1. Open **Analyze → Mixed Models → Mixed Model for Repeated Measures**
   (search "Mixed Model for Repeated Measures" or "MMRM" if not visible).
2. Set **Outcome** = `outcome`, **Time (factor)** = `visit`, **Subject id** =
   `subject`, **Treatment group (optional)** = `trt`, **Covariates
   (optional)** = `baseline`, and **Covariance structure** = **Unstructured**
   (`us`). Run.
3. Read the **MMRM fixed effects** table. Key terms include `trtPlacebo`,
   `baseline`, and treatment × visit terms at weeks 4, 8, 12 and 16. Record:
   - baseline coefficient and p;
   - the week-16 Drug and Placebo visit coefficients and their CIs;
   - the covariance structure/info line and the number of subjects.
4. Check the **Validity & assumptions** caution panel on the result: what
   missing-data caution is shown?

**Questions.**

- Report the baseline coefficient (SE, p) and interpret it.
- For the `us` model, what is the estimated change from week 0 at **week 16**
  for Drug and for Placebo (baseline-adjusted)? Which arm declines more, and
  by how much (difference of the two visit coefficients)?
- What covariance structure was used, and how many subjects/rows did the
  model use?
- What missing-data caution appears, and why is it still relevant even though
  MMRM uses all observed outcomes?

## Part 3 — Sensitivity to covariance structure and missing-data strategy

1. Re-run the same MMRM with **Covariance structure** = **AR(1)** (first-order
   autoregressive). Compare the baseline coefficient, week-16 treatment
   visit coefficients and their SEs with the `us` model.
2. Discuss: would you expect MMRM and complete-case regression to agree? Under
   what missingness mechanism (MCAR/MAR/MNAR) is MMRM valid? What would you
   do as a sensitivity analysis for MNAR?
3. Compare with the **Multiple Imputation (new dataset)** approach from
   Lab 6 and the model builder's **Missing data → Multiple imputation**
   option in Linear/Generalized Linear/Survival models. Why is the dedicated
   MMRM already a likelihood-based missing-data method, while a simple
   complete-case regression is not?

**Questions.**

- Give the week-16 coefficients for `us` and `ar1` and state whether the
  conclusion changes. Which model has smaller SEs at week 16?
- Describe one sensitivity analysis you would run if dropout might be related
  to the unobserved outcome (MNAR).
- Why is multiple imputation not simply a substitute for MMRM in this
  dialog? (What covariance structure does MMRM require versus MI?)

## Discussion questions

- Write a one-sentence result for the week-16 treatment comparison suitable
  for a trial report, including the estimate, CI and the fact that the model
  uses all observed outcomes.
- A reviewer says: "10% of outcomes are missing; just drop those rows." Give
  a concise methodological response.
- The dataset is synthetic and the true effects are known to the instructor;
  what does this teach about checking a method's assumptions?

## Instructor notes and answers

**Answers.**

- Dataset: **600 rows = 120 subjects × 5 visits** (weeks 0, 4, 8, 12, 16);
  `outcome` missing in **62 of 600 (10.3%)** cells (week 8: 9, week 12: 23,
  week 16: 30; none at weeks 0 and 4); `baseline` is complete.
  Treatment rows: Placebo 305 / Drug 295 (61/59 subjects). Missingness is
  monotone dropout after some visit.
- Complete-case analysis drops every subject with any missing visit: 30 of
  120 subjects (25%) have a missing outcome, so 90 remain and the 88 outcome
  values those 30 subjects did provide are thrown away. It is unbiased only
  under MCAR (or a benign missingness mechanism that the model accounts for). MMRM uses all available outcome
  observations under **MAR** (missing at random given observed data), with a
  specified covariance across repeated measures.
- Unstructured (`us`) MMRM output (120 subjects, 600 rows):
  - baseline **B = 1.0201**, SE 0.0246, t = 41.47, p < .001, 95% CI 0.9714 to
    1.0688;
  - `trtPlacebo` B = −0.4011 (SE 0.5041, p = .428) — at week 0 (reference);
  - week-16 visit terms: **Drug −23.1466** (SE 1.0445, t = −22.16, p < .001,
    CI −25.2157 to −21.0775); **Placebo −11.5645** (SE 1.0110, t = −11.44,
    p < .001, CI −13.5677 to −9.5613). Drug declines more by **−11.58**
    points (Drug minus Placebo) at week 16. (Other weeks: Drug −5.64, −10.79,
    −17.98 and Placebo −2.12, −5.07, −7.71 at weeks 4, 8, 12 respectively.)
  - info: covariance structure `us`, 120 subjects, n = 600. The result also
    carries a "Missing values in outcome" caution (10% of `outcome` is
    missing; consider imputation or check whether missingness relates to the
    outcome).
- AR(1) comparison: baseline B = 1.0060 (SE 0.0380, p < .001); week 16 Drug
  **−23.5064** (SE 0.8997), Placebo **−11.4069** (SE 0.8705); difference
  ≈ −12.10. SEs at weeks 12 and 16 are smaller than in `us` (AR(1) has far fewer
  covariance parameters), but the baseline SE is larger (0.0380 against
  0.0246); smaller SEs are not evidence that AR(1) is right, because it
  imposes a correlation pattern that the data may not follow. The substantive
  conclusion is unchanged (Drug declines more). Both
  structures impose different correlation assumptions; `us` is more general
  but costs more parameters; compare fit/likelihood and plausibility.
- For MNAR sensitivity, options include pattern-mixture/delta-adjusted
  imputation or tipping-point analyses (or the model builder's MNAR shift
  option for multiple imputation in models that support it). Complete-case
  plus best/worst-case bounds is another simple sensitivity check.
- MMRM and MI are both missing-data methods but differ: MMRM is a
  likelihood-based repeated-measures model requiring a residual covariance
  structure (US/AR1/CS/…), valid under MAR with observed data; MI creates m
  complete datasets and pools estimates (Rubin's rules) and can be used for
  general models. Choosing between them depends on your estimand, software
  support and missingness assumptions. Do not simply run complete-case
  regression and call it equivalent.

**Teaching notes.** The main teaching point is that MMRM uses partial
follow-up rather than deleting 120 subjects. Make students compute the
Drug − Placebo difference at week 16 by subtracting the two visit×treatment
coefficients (signs can trip them up; the Drug arm declines about 23 points,
Placebo about 12). Emphasise that the missingness caution is still displayed
because MAR is an assumption that cannot be verified from observed data.
Note the synthetic data's true treatment effect is built in; technical
replication is not proof of real-world validity.

**Extension.** Change **Covariance structure** to **Compound symmetry**, **Toeplitz** or
**Ante-dependence**; compare SEs and conclusions. As an advanced discussion
only, ask how multiple imputation of a long-format dataset (one row per visit)
differs from MMRM: imputation treats rows, not subjects, so the repeated-
measures structure needs care.

**Checklist for marking.**

- [ ] Missingness counts/percent and subject/visit structure correct.
- [ ] US baseline and week-16 estimates/SEs and Drug vs Placebo difference
      correct.
- [ ] AR(1) comparison and covariance-structure trade-off explained.
- [ ] MAR/MNAR/sensitivity and MMRM vs complete-case/MI distinction clear.

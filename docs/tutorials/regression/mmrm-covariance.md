# MMRM covariance structures

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `mmrm_trial` ·
> **Manual links:** [Building regression models — MMRM](../../manual/11-model-builder.md) · [Preparing and cleaning data — Missing data](../../manual/10-preparing-and-cleaning-data.md)

## Goal

Fit an unstructured MMRM on a longitudinal trial with dropout and compare it with an AR(1) covariance structure, understanding the MAR assumption.

## Steps

1. On **Data**, choose **mmrm_trial** (600 rows = 120 subjects × 5 visits; `outcome` missing in 62/600 = 10.3%; `baseline` complete; `trt` Drug 59 and Placebo 61 subjects). Use **Analyze → Data Preparation → Missing Data → Missing Values Report** to confirm missingness.
2. Open **Analyze → Mixed Models → Mixed Model for Repeated Measures**. Set **Outcome** = `outcome`, **Time (factor)** = `visit`, **Subject id** = `subject`, **Treatment group (optional)** = `trt`, **Covariates (optional)** = `baseline`, **Covariance structure** = **Unstructured**. Run.
3. Read the **MMRM fixed effects** table: `baseline`, `trtPlacebo`, and the treatment-by-visit terms (`trtDrug:visit16` and so on; visits are coded 4, 8, 12, 16 weeks). Note the info line (covariance structure, subjects, n) and the missing-data caution.
4. Change **Covariance structure** to **AR(1)**, rerun and compare the week-16 visit coefficients, baseline SE and conclusions.

## What you should see

- **Unstructured** model: **baseline B=1.0201** (SE .0246, t=41.47, p<.001, CI .9714–1.0688); `trtPlacebo` −.4011 (SE .5041, p=.428 at visit 0 reference).
- Week 16 visit effects: **Drug −23.1466** (SE 1.0445, t=−22.16, p<.001, CI −25.216 to −21.078); **Placebo −11.5645** (SE 1.0110, p<.001, CI −13.568 to −9.561). **Drug − Placebo difference = −11.58 points** at week 16 (Drug declines more).
- **AR(1)** comparison: baseline B=1.0060 (SE .0380, larger than the .0246 under Unstructured); week 16 Drug **−23.5064** (SE .8997), Placebo **−11.4069** (SE .8705), difference ≈ **−12.10**. The week-16 SEs are smaller than under Unstructured (1.04 and 1.01) but the baseline SE is not; the substantive conclusion is unchanged.
- MMRM uses all observed outcomes under MAR; the caution still notes 10.3% missing outcome and recommends sensitivity thinking. Complete-case regression would drop subjects with any missing visit and is valid only under stronger assumptions.

## Common pitfalls

- Calling MMRM “imputation”: it is a likelihood-based repeated-measures model using observed outcomes, not filling values.
- Ignoring the covariance-structure choice: Unstructured is flexible but parameter-heavy; AR(1) is more parsimonious. Compare fit/plausibility and pre-specify.
- Believing MAR can be verified from the data: it is an assumption; MNAR needs tipping-point/delta sensitivity analyses.

## Next steps

- [GEE vs mixed models](gee-vs-mixed.md)
- [MMRM, dropout and multiple imputation](../../course/lab15-mmrm-dropout-missing.md)

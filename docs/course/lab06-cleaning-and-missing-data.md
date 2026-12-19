# Lab 6: Cleaning data and handling missing values

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `nhanes` ·
> **Prerequisites:** Lab 4
> **Manual links:** [Preparing and cleaning data](../manual/10-preparing-and-cleaning-data.md) ·
> [Data entry and editing](../manual/02-data-entry.md)

## Learning goals

By the end of this lab, students should be able to:

- quantify missingness with **Missing Values Report**;
- decide between dropping cases, single-value replacement and **Multiple
  Imputation**;
- apply preparation steps and use **Undo last prep** / **Reset to original**;
- recognise how multiple imputation creates a stacked dataset and how later
  analyses pool across imputations.

## Before you start

On **Data**, choose **NHANES subset (with missing values)** (`nhanes`). It is
a small 25-row extract with `age`, `bmi`, `hyp` and `chl`; several values are
missing. Check that no Select Cases/Weight Cases setting is active (from
earlier labs) before starting.

## Part 1 — Find and describe the missingness

1. Run **Analyze → Data Preparation → Missing Values Report**. Select all four
   variables (or leave the selection empty to report every variable) and
   apply.
2. Read the **Missing Values** table: N Valid, N Missing and % Missing for
   each variable.
3. On **Data → Data View**, press **Check data** and read the readiness
   scan. It gives warning-level findings for more than 5% missing.

**Questions.**

- How many rows and columns does `nhanes` have? How many total cells are
  missing, and how many cases are complete across all four variables?
- Which variables are missing, and what percentage of each is missing (to the
  nearest whole percent)?
- Does the readiness scan raise any other kind of issue (look for the
  `hyp` small-group note)?

## Part 2 — Compare simple approaches (and undo them)

Use **Analyze → Data Preparation** and apply one step at a time. After each
result, open **Preparation history** to see the command; then press **Undo
last prep** to restore the dataset before the next approach.

1. **Replace Missing Values** for `bmi` using method **mean**. Apply it.
   Read the result and inspect the `bmi` column in **Data → Data View** (or
   run **Missing Values Report** for `bmi` again).
2. Undo last prep. Then **Drop Cases with Missing** for all four variables
   with scope **Any variable missing**. How many rows remain? (Do not keep
   this change; undo it afterwards.)
3. Open **Preparation history** and note both commands were logged with
   times.
4. If needed, use **Reset to original** only if an edit cannot be undone;
   in this lab, Undo last prep is sufficient.

**Questions.**

- What value replaced the missing `bmi` entries, and how many missing values
  does `bmi` have afterwards? (Calculate the mean of the 16 observed `bmi`
  values, to 2 decimals.)
- After dropping cases missing any of the four variables, how many complete
  cases remain? What information is lost by that choice?
- Why is replacing every missing value with the mean generally too
  optimistic for uncertainty in later inference?

## Part 3 — Multiple imputation (new dataset)

1. Choose **Analyze → Data Preparation → Multiple Imputation (new dataset)**.
   Select all four variables (`age`, `bmi`, `hyp`, `chl`). Include the
   outcome/variables you would later analyse — here select all four so the
   imputation model uses them all.
2. Set **Imputations (m)** = 5, **Iterations** = 10, **Seed** = 1, and leave
   **New dataset name** blank (it will default to `nhanes_imputed`). Press
   **Apply to dataset**. This step needs the bundled R runtime (mice) and
   may take a few seconds.
3. Read the result:
   - how many copies of the dataset were created and how many rows in total;
   - which variables were imputed and with what method;
   - the new dataset name.
4. Open the new dataset from the **Data** page dataset picker (find
   `nhanes_imputed`). Inspect **Data View**: find the `Imputation_` column.
   Switch to **Variable View** or use **Missing Values Report** to confirm
   there are no missing values in the five copies.
5. The original `nhanes` dataset remains unchanged. For the rest of the lab,
   you can delete `nhanes_imputed` from the Data page or keep it for
   comparison.

**Questions.**

- How many rows are in `nhanes_imputed`, and what values does
  `Imputation_` take? How many rows per imputation?
- Which variables were imputed, and which method did mice choose for them?
- What is the difference between imputing into a new stacked dataset
  (`Imputation_`) and filling values inside `nhanes`?
- Why does the app warn that every analysis of `nhanes_imputed` runs once per
  imputation and pools the results? What does Rubin's rules do in one
  sentence?

## Discussion questions

- What questions would you ask about **why** values are missing before
  choosing a method? (Consider missing completely at random vs missingness
  related to the outcome.)
- If you later planned to model `chl` from `age` and `bmi`, should all four
  variables still be included in the imputation model? Why?
- When would dropping incomplete cases be acceptable, and when would multiple
  imputation be preferable?

## Instructor notes and answers

**Answers.**

- `nhanes`: **25 rows × 4 columns**; **27 missing cells** in total. Variable
  missingness: `age` 0 missing (0%), `bmi` **9/25 (36%)**, `hyp` **8/25
  (32%)**, `chl` **10/25 (40%)**. Complete cases across all four variables:
  **13 of 25**.
- **Check data** flags the three missingness warnings plus an info finding
  that `hyp` has a category with fewer than 5 rows. (Hyp is a two-level coded
  variable; one level occurs rarely once missingness is present.)
- Replace Missing Values (mean) on `bmi`: observed `bmi` mean is **26.56**;
  after filling, `bmi` has 0 missing (all 25 present). The original values are
  not marked as imputed in this simple replacement, so uncertainty is
  understated.
- Drop Cases with Missing across all four variables: **13 rows** remain.
  Undo last prep restores all 25 rows.
- Multiple Imputation: creates **`nhanes_imputed`** with **125 rows** (25 × 5)
  and `Imputation_` values **1–5** (25 rows each). `bmi`, `hyp` and `chl` are
  imputed (all by predictive mean matching / PMM in this run); `age` has no
  missing values. No missing values remain in the imputed copies.
- Every analysis of an imputed dataset runs once per imputation and combines
  estimates by **Rubin's rules** (between- and within-imputation variance);
  the result states the imputation model information. Use the model
  builder's own missing-data option for regression models when you want the
  imputation and pooling inside the model dialog.

**Teaching notes.** Sequence the lab so students undo the single replacement
and drop steps before running MI, otherwise they will impute already-modified
data. Point out the **Preparation history** entry for each step. Ask why
single mean imputation shrinks standard errors. Mention that the MI step
creates a **new** dataset; do not confuse `nhanes` with `nhanes_imputed`.

**Extension.** Ask students to run **Missing Values Report** on
`nhanes_imputed` (no missing) and a simple analysis such as **Explore →
Summary Statistics** for `bmi` on `nhanes_imputed`; compare with the original
dataset and note the pooling message.

**Checklist for marking.**

- [ ] Correct counts of missingness per variable and complete cases.
- [ ] Correct mean used for `bmi` replacement and reason it is too simple.
- [ ] Drop result 13 rows and the information-loss explanation.
- [ ] Multiple imputation: 125 rows, 5 copies, `Imputation_`, PMM, pooling by
      Rubin's rules, original unchanged.

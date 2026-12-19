# Finding missing values with Missing Values Report

> **Level:** Intro · **Time:** 5–10 min ·
> **Datasets:** `nhanes` ·
> **Manual links:** [Preparing and cleaning data — Missing values](../../manual/10-preparing-and-cleaning-data.md)

## Goal

Run the read-only **Missing Values Report** on `nhanes`, read per-variable missing counts/percentages, and decide the next handling step.

## Steps

1. On **Data**, choose **NHANES subset (with missing values)** (`nhanes`, 25 rows × 4 columns).
2. Open **Analyze → Data Preparation → Missing Data → Missing Values Report**. Select all variables (`age`, `bmi`, `hyp`, `chl`), or leave the selection empty (the role is labelled **Variables (all if empty)**).
3. Press **Run analysis**. Read the **Missing Values** table: for each variable N Valid, N Missing and % Missing.
4. Compare with **Data View → Summary**, where **Missing** is shown as a percentage. Then open **Analyze → Explore & Describe → Missing Data → Missing Values Profile**, which also lists the most common missing patterns.
5. Optional: run **Create Missing-Value Indicators** for `bmi` to add a 0/1 column `bmi_missing` (1 = missing; 9 ones and 16 zeros), then press **Undo last prep** in **Preparation history**.

## What you should see

- `nhanes`: **age 0 missing (0%)**, **bmi 9 missing (36%)**, **hyp 8 missing (32%)**, **chl 10 missing (40%)** out of 25 rows, 27 missing values in all. N Valid is 25, 16, 17 and 15.
- Only **13 of the 25 rows are complete** (52%); the Missing Values Profile shows that 7 rows lack `bmi`, `hyp` and `chl` together.
- The report does not change data: the dataset still has 25 rows and no cell is filled in.

## Common pitfalls

- Expecting the report to fix missing values: it only describes them; use **Replace Missing Values**, **Drop Cases with Missing** or **Multiple Imputation (new dataset)** separately.
- Looking only at total missingness across the whole dataset and assuming complete cases are plentiful — check per-variable and per-row overlap.
- Treating a user-missing code (for example `-99`) as valid data when it has not been declared in the **Missing** column of **Variable View** (or with **Define Missing Values**): until then it is just another value.

## Next steps

- [Multiple imputation in 5 minutes](multiple-imputation.md)
- [Cleaning data and handling missing values](../../course/lab06-cleaning-and-missing-data.md)

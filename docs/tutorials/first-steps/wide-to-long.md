# Wide → Long with variable groups

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Preparing and cleaning data — Reshaping](../../manual/10-preparing-and-cleaning-data.md) · [Data entry and editing](../../manual/02-data-entry.md)

## Goal

Create a small wide dataset with three repeated score columns and reshape it to long format with **Restructure: Wide → Long**.

## Steps

1. Save the following as `scores_wide.csv` and import it with **Import data** on the **Data** page. The dataset is named `scores_wide`.

   ```csv
   subject,score_t1,score_t2,score_t3
   S1,10,12,15
   S2,8,9,11
   S3,14,13,16
   S4,11,12,12
   ```

2. Open **Analyze → Data Preparation → Restructure: Wide → Long**.
3. Choose **Columns to stack** = `score_t1`, `score_t2`, `score_t3`. Columns that you do not stack (here `subject`) stay as they are and identify each row.
4. Set **New 'name' column** = `time` and **New 'value' column** = `score`. Set **Output** = **Add as a new dataset** and **New dataset name (optional)** = `scores_long`. Press **Apply to dataset**. (The option **Variable groups** is for several parallel sets of columns, for example `score_t1..3` and `dose_t1..3`; leave it empty here.)
5. Open `scores_long` from **Data** and check the values.

## What you should see

- New dataset `scores_long` with **12 rows** (4 subjects × 3 repeated columns) and columns `subject`, `score`, `time`.
- The rows are ordered by time: the first four rows are S1 to S4 at `score_t1` (10, 8, 14, 11). `S1` has `score_t1` = 10, `score_t2` = 12, `score_t3` = 15; `S4` has 11, 12, 12. The `time` column holds the old column names.
- Original `scores_wide` remains unchanged with 4 rows.
- Long format enables repeated-measures/mixed models and line charts with one row per time point.

## Common pitfalls

- Selecting `subject` as a column to stack by mistake: only the repeated measures should be stacked.
- Mixing columns that measure different constructs (e.g., `score` and `age`) into one stack; stack only repeated measures of the same variable.
- Leaving the default name `variable` for the time column: give it a meaningful name such as `time`. Recode `score_t1` and so on to 1, 2, 3 afterwards if a numeric time is needed.

## Next steps

- [Random slopes in Mixed Models](../regression/random-slopes-mixed.md)
- [Creating and using multiple-response sets](multiple-response-sets.md)

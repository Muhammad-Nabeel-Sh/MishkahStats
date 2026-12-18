# Check data: reading the readiness scan

> **Level:** Intro · **Time:** 5 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Data entry and editing — Checking data quality](../../manual/02-data-entry.md) · [Choosing the right analysis](../../manual/09-choosing-an-analysis.md)

## Goal

Run **Check data** on `clinical_example`, interpret its analysis-readiness issues, and distinguish it from formal validation rules.

## Steps

1. On **Data**, choose **Clinical Example (synthetic)** (`clinical_example`, 240 rows × 21 columns; no missing values).
2. Click **Check data** on the Data View toolbar.
3. Read the **Analysis readiness** window. Its first line gives the dataset, the size and the number of issues; each issue has a message and a hint, and warnings are coloured differently from info notes.
4. Note which issue appears (here a skewness note for `event`), and decide whether it needs a data fix or a choice of statistical method.
5. Contrast with **Analyze → Data Preparation → Validate Data** (see Lab 25), which checks duplicates and explicit rules such as ranges and allowed codes (for example `age: 0-120; sex: F, M`).

## What you should see

- The first line reads `clinical_example · 240 rows × 21 columns · 1 issue`. The data have **no missing values**; group sizes are **A 73, B 57, C 55, D 55**.
- The one issue is an info note: `“event” is highly skewed (skewness 2.4)` with the hint `Consider a transformation or a non-parametric method.` `event` is a 0/1 indicator with 28 events in 240 rows (11.7%), so it is skewed simply because events are rare.
- The scan flags columns with more than 5% missing, constant columns, pairs of numeric columns with |r| of at least 0.9, categories with fewer than 5 rows and very skewed numeric columns (|skewness| above 2). It does **not** find invalid codes or out-of-range values.
- Closing the window changes nothing; no rows or values are edited.

## Common pitfalls

- Treating a skew note as a data-entry error. Here the skew only reflects a rare 0/1 outcome, which needs no fix; a model for a binary outcome (such as logistic regression) is the right choice, not a transformation.
- Assuming “no readiness issues” means “data validated”: use **Validate Data** with rules for ranges, allowed categories and required fields.
- Ignoring small-category notes before fitting models with many predictors.

## Next steps

- [Data validation and regulated-style checks](../../course/lab25-data-validation.md)
- [Frequency tables, crosstabs and Table 1](frequency-tables-crosstabs-table1.md)

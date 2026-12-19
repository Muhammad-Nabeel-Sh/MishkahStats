# Split File and Weight Cases

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `ucb_admissions`, `clinical_example` ·
> **Manual links:** [Preparing and cleaning data — Case settings](../../manual/10-preparing-and-cleaning-data.md) · [Data entry — Data preparation steps](../../manual/02-data-entry.md)

## Goal

Use **Weight Cases** to turn count data into frequency weights and **Split File** to run analyses separately by group, then switch both off.

## Steps

1. On **Data**, choose **UC Berkeley admissions 1973 (counts)** (`ucb_admissions`, 24 rows of counts: `admit`, `gender`, `dept`, `count`).
2. Open **Analyze → Data Preparation → Weight Cases**, set **Weight variable (empty = off)** = `count` and press **Apply to dataset**. Open **Analyze → Explore & Describe → Frequencies** with `admit` and `gender`: the first note says `Weight Cases by count: 4,526 weighted cases from 24 rows`. Then run **Crosstabulation** with **Row variable** = `gender` and **Column variable** = `admit`.
3. Open **Analyze → Data Preparation → Split File / Group Processing** and set **Grouping variables** = `dept`. Run the same **Crosstabulation**: the output is repeated **separately for each level** of `dept` (six blocks, A to F, each headed `Split File: dept = A` and so on).
4. Turn Split File off: open **Split File / Group Processing** again, leave the grouping variables empty and apply. Do the same in **Weight Cases** (leave the weight variable empty). The next analysis returns to one table on all rows.
5. Now choose **Clinical Example (synthetic)** (`clinical_example`, 240 rows, no weight). Split by `group`, then run **Explore & Describe → Summary Statistics** on `score`: you get four sets of tables, one per group. Turn Split File off again.

## What you should see

- Weighted `ucb_admissions`: total weighted N = **4,526**; the dataset still has 24 rows. Frequencies: Admitted 1,755 (38.8%), Rejected 2,771 (61.2%); Female 1,835 (40.5%), Male 2,691 (59.5%).
- The weighted crosstab shows 557 of 1,835 women admitted (30.4%) against 1,198 of 2,691 men (44.5%).
- Split by `dept` produces **6 blocks** (A to F) with 933, 585, 918, 792, 584 and 714 weighted cases. Split by `group` on `clinical_example` produces **4 blocks** with n **73, 57, 55, 55** and `score` means **30.06, 42.18, 53.30, 66.17**.
- Each result starts with a note naming the active settings (`Weight Cases by count: ...`, `Split File by dept: 6 groups`). Turning the settings off restores a single combined analysis.

## Common pitfalls

- Leaving Weight Cases on: the setting stays with the dataset and applies to every later analysis until you clear it. Check the first note of each result.
- Treating the unweighted row count (24) as the sample size for `ucb_admissions` when each row represents many applicants.
- Splitting a dataset that already has only one group per split level and expecting group comparisons; split-file runs the same analysis in each stratum.

## Next steps

- [Frequency tables, crosstabs and Table 1](../descriptives/frequency-tables-crosstabs-table1.md)
- [Chi-square vs Fisher's exact](../comparisons/chi-square-fisher.md)

# Frequency tables, crosstabs and Table 1 in Tabulation

> **Level:** Intro · **Time:** 10–15 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Reading results](../../manual/04-reading-results.md) · [Publication tables and exports](../../manual/20-publication-tables-and-exports.md)

## Goal

Build a frequency table, a two-way crosstab and a baseline “Table 1” for `clinical_example`, and read counts/percentages and tests.

## Steps

1. On **Data**, choose **clinical_example** (240 rows).
2. Open **Analyze → Explore & Describe → Frequencies → Frequencies**: select `group`, `sex`, `response` and `outcome` and run it. Read the columns N, %, Valid % and Cum %. (The **Frequency Tables** analysis in the Tabulation section is for numeric variables in bins, not for categories.)
3. Open **Analyze → Explore & Describe → Cross-tabulation → Crosstabulation**: **Row variable** = `group`, **Column variable** = `response`; tick **Show expected counts** and keep **Show row %**. Run. This analysis gives counts and percentages but no test. For the test, open **Analyze → Categorical → Chi-Square Test of Independence** with the same two variables.
4. For a clinical-style Table 1, open **Report**, choose the **Curated** source and **Table type** = **Table 1 — Baseline characteristics** (see Lab 28). Set **Group / strata (optional)** = Treatment Group, tick the variables Age (years), Outcome Score, Sex and Treatment Response, tick **Overall** and **N**, and press **Generate & add**.
5. Check the table and its footnote: N, the overall column, one column per group and the p-values.

## What you should see

- Frequencies: `sex` F **123**, M **117**; `response` Success **171**, Fail **69**; `outcome` Healthy **169**, Diseased **71**; `group` A **73**, B **57**, C **55**, D **55**.
- Crosstab `group × response`: Fail/Success counts A 22/51, B 16/41, C 16/39, D 15/40 (totals 69 and 171). Row percentages for Fail are 30.1%, 28.1%, 29.1% and 27.3%; each row sums to 100%.
- The chi-square test of independence gives χ²(3) = 0.14, p = .986, Cramér's V = 0.02: the response rate does not differ between groups.
- Table 1 has columns Characteristic, N, Overall N = 240 and A N = 73, B N = 57, C N = 55, D N = 55, then p-value. Continuous variables are shown as **median (Q1, Q3)**: Age 48 (29, 64) overall, Outcome Score 46 (34, 58). Categorical variables show n (%): Sex F 123 (51%), M 117 (49%); Response Fail 69 (29%), Success 171 (71%). The p-values are .185 for age, below .001 for score, .095 for sex and .986 for response (rank-based tests for the continuous variables, chi-square tests for the categorical ones).
- The mean and SD of age (47.85, 18.55) are in **Summary Statistics**, not in this Table 1. The one-way ANOVA for score gives F(3, 236) = 291.05, p < .001.

## Common pitfalls

- Percentages of total vs percentages within row/column: the same counts can yield very different percentages; state the base.
- Using p-values in Table 1 to decide which baseline variables to adjust for; baseline tests do not identify confounders.
- Missing values in categorical variables get a separate “Unknown” row depending on the **Missing** setting (If any, Always, None); check it before copying a table.

## Next steps

- [Building Table 1 from the Report page](../reporting/table1-report.md)
- [Means with confidence intervals](means-confidence-intervals.md)

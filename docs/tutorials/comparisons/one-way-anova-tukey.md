# One-way ANOVA + Tukey HSD

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Interpreting statistics](../../manual/13-interpreting-statistics.md) · [Reading results](../../manual/04-reading-results.md)

## Goal

Test whether `score` differs across the four `group` levels, read η², and interpret Tukey HSD pairwise comparisons.

## Steps

1. On **Data**, choose **clinical_example** (240 rows).
2. Open **Analyze → Parametric → One-way ANOVA**. Set **Test variable** = `score`, **Grouping variable** = `group`. Keep **Alpha** at .05. Run. (The Tukey HSD table is always part of the output; there is no option to switch it on.)
3. Read the **Group Statistics**, **ANOVA** and **Tukey HSD (95% family-wise)** tables. Note the η² footnote under the ANOVA table.
4. Look for a **Validity & assumptions** panel; for these data it does not appear. Optionally run **Analyze → Variance & Homogeneity → Levene's Test (Variance Homogeneity)** from Lab 8 to confirm equal variances (F = 0.866, p = .460).
5. Write a one-paragraph result: omnibus F, df, p, η², and which pairs differ (all six Tukey pairs).

## What you should see

- Group n/mean(SD): A **73 / 30.06 (6.85)**, B **57 / 42.18 (7.29)**, C **55 / 53.30 (6.50)**, D **55 / 66.17 (7.97)**.
- ANOVA: **F(3, 236) = 291.05, p < .001**; SS between 44,628.68, SS within 12,062.52; **η² = .787** (about 79% of score variance is between groups).
- Tukey HSD: all six pairwise comparisons significant at adjusted **p < .001**; e.g. D − A has 95% CI **32.81–39.42** (the table lists the interval and adjusted p; the difference itself, 36.12, is the middle of the interval).
- Result message: **“Significant difference among groups (p < 0.05).”** No **Validity & assumptions** panel appears for `clinical_example`, and Levene supports equal variances.

## Common pitfalls

- Running multiple unadjusted t-tests instead of one omnibus test + adjusted post-hoc comparisons.
- Treating a significant ANOVA as evidence every group differs: inspect Tukey intervals; here all pairs differ, but that is not automatic.
- Confusing η² (variance explained) with p-value (evidence against equal means); with n=240 even small differences can be significant.

## Next steps

- [Kruskal-Wallis + Dunn/Bonferroni](kruskal-wallis-dunn.md)
- [One-way ANOVA and post-hoc comparisons](../../course/lab08-one-way-anova.md)

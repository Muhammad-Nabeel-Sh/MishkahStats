# Kruskal-Wallis + Dunn/Bonferroni

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Choosing the right analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run the Kruskal–Wallis test for `score` across `group`, report H, df, p and ε², then follow with Dunn pairwise comparisons.

## Steps

1. On **Data**, choose **clinical_example**. Open **Analyze → Non-parametric → Kruskal-Wallis Test** with **Test variable** = `score`, **Grouping variable** = `group`, alpha .05. Run.
2. Record H, df, p-value and the **Epsilon-squared (ε²)** row from the **Kruskal-Wallis Test** table. The page also shows a **Post-hoc pairwise comparisons (Bonferroni)** table (pairwise Mann-Whitney U); you can read it as a quick check, but the next step runs Dunn's test itself.
3. Open **Analyze → Advanced / Specialized → Post-hoc Tests (Between Groups)**, set **Test variable** = `score`, **Grouping variable** = `group`, **Post-hoc method** = **Kruskal-Wallis · Dunn**. Run.
4. Read the **Pairwise Comparisons** table: each pair's **Difference** in mean ranks and its **Adjusted p** (Dunn's test here is Holm-adjusted; the CI columns are not used for this method). There is no raw-p column.
5. Compare the conclusion with the one-way ANOVA.

## What you should see

- Kruskal–Wallis: **H = 194.19, df = 3, p < .001**, **ε² = .810** (large); message **“Distributions differ significantly among groups (p < 0.05).”**
- Dunn pairwise comparisons (six pairs, Holm-adjusted): every pair has adjusted p < .001 (the largest is D vs C, p = .00016); the mean-rank ordering matches A < B < C < D. The built-in Bonferroni table on the Kruskal-Wallis page agrees (all six adjusted p < .001).
- The parametric one-way ANOVA on the same data gives F(3,236)=291.05, p<.001, η²=.787; both agree strongly, so report ANOVA if assumptions hold and use Kruskal–Wallis as a sensitivity check.
- Levene's test p = .460 supports homogeneity, so there is no assumption-driven need to abandon ANOVA here.

## Common pitfalls

- Running Dunn's test without multiplicity adjustment: use the adjusted p-values and say which adjustment was used.
- Reporting only p for Kruskal–Wallis; include H, df and ε², plus group medians/IQR.
- Assuming Kruskal–Wallis compares means; it tests distribution/rank differences (medians if shapes are similar).

## Next steps

- [One-way ANOVA + Tukey HSD](one-way-anova-tukey.md)
- [One-way ANOVA and post-hoc comparisons](../../course/lab08-one-way-anova.md)

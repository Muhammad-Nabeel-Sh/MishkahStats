# Lab 8: One-way ANOVA and post-hoc comparisons

> **Level:** Core · **Time:** 45–60 min · **Datasets:** `clinical_example` ·
> **Prerequisites:** Lab 4 recommended
> **Manual links:** [Choosing the right analysis](../manual/09-choosing-an-analysis.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- run a one-way ANOVA on four groups and read the omnibus test;
- check homogeneity of variance and choose/justify Welch or Kruskal-Wallis
  where needed;
- read Tukey HSD pairwise comparisons and effect size (η²);
- explain why multiple unadjusted t-tests would be a poor analysis plan.

## Before you start

On **Data**, choose **Clinical Example (synthetic)** (`clinical_example`) and
make sure **Select Cases** and **Weight Cases** are off (see Labs 4 and 7).
The question: **does `score` differ across the four `group`s (A–D)?**

## Part 1 — Run the omnibus ANOVA

1. Open **Analyze → Parametric → One-way ANOVA**. Set **Test variable** =
   `score` and **Grouping variable** = `group`. Run.
2. Read the **Group Statistics** and **ANOVA** tables: group n, mean, SD for
   each group; between-groups and within-groups sums of squares, df, mean
   squares, F and p.
3. Record whether the result has a **Validity & assumptions** caution panel.

**Questions.**

- Give n, mean and SD for each group (2 decimal places).
- Report the ANOVA F statistic with its two degrees of freedom and p-value.
- Calculate η² = SS_between / SS_total (to 3 decimals). What proportion of
  the variation in `score` is between groups?
- Is there evidence that the group means differ?

## Part 2 — Check assumptions and robust alternatives

1. Run **Analyze → Assumptions & Diagnostics → Levene's Test (Variance
   Homogeneity)** with `score` and `group`. Record F, p and the decision.
2. Run **Analyze → Non-parametric → Kruskal-Wallis Test** with `score` and
   `group`. Record H, df, p and ε², and look at the pairwise comparisons.
3. Decide: do the checks justify moving away from the ANOVA? Would you
   report Kruskal-Wallis as the primary analysis, or as a sensitivity
   analysis? Explain.

**Questions.**

- Report Levene's F and p. Are the group variances significantly different?
- Report Kruskal-Wallis H, df, p and ε². How do its conclusions compare with
  the ANOVA?
- Why does the Kruskal-Wallis test compare distributions (medians if shapes
  are similar) rather than means?

## Part 3 — Post-hoc comparisons

1. Return to the **One-way ANOVA** result. Read the **Tukey HSD (95%
   family-wise)** table: for each pair it gives the confidence interval of the
   difference (first-named group minus second) and the adjusted p-value. Which
   pairs differ? Take the size of each difference from the group means in
   *Group Statistics*.
2. Use the table to write one sentence comparing group D with group A
   (include the adjusted p-value and confidence interval).
3. Optional: in **Graph Builder**, make a **Means Plot (CI)** (X = `group`,
   Y = `score`) or **Interval Plot** to show the four means with
   confidence intervals.

**Questions.**

- Are all six pairwise comparisons significant after Tukey adjustment? What
  are the smallest and largest mean differences?
- Give the Tukey 95% confidence interval for D − A.
- If you had instead run six separate unadjusted t-tests at α = .05, what
  would go wrong?

## Discussion questions

- The group names A–D are arbitrary labels in a synthetic dataset. What
  additional information would you need before giving a clinical
  interpretation of the ordering of means?
- Suppose the data were observational, with patients self-selecting their
  group. What causal claim could you make? What could explain the group
  differences?
- With η² ≈ .79, is the result "statistically significant" or also
  "practically large"? How would you report both?

## Instructor notes and answers

**Answers.**

- Group statistics (n, mean, SD): **A 73, 30.06 (6.85)**; **B 57, 42.18
  (7.29)**; **C 55, 53.30 (6.50)**; **D 55, 66.17 (7.97)**.
- ANOVA: **F(3, 236) = 291.05, p < .001**. SS between = 44,628.68, SS within
  = 12,062.52, SS total = 56,691.21; η² = **0.787** (about 79% of the
  variance in score is between groups). No caution panel is attached to this
  result.
- Levene's test: **F = 0.866, p = .460** → fail to reject equal variances; no
  evidence of heteroscedasticity. Kruskal-Wallis: **H = 194.19, df = 3,
  p < .001, ε² = 0.810**; all six Bonferroni pairwise comparisons have
  adjusted p < .001. ANOVA assumptions look plausible, so keep ANOVA as the
  primary analysis and use Kruskal-Wallis as a sensitivity check (or report
  it if the distributional assumption is doubted).
- Tukey HSD: every pair is significant at adjusted p < .001 (the smallest
  is C − B, p ≈ 8 × 10⁻¹⁴; the app shows the other five as 0). The table lists
  the confidence intervals and adjusted p-values, so the mean differences below come
  from the group means (larger minus smaller): B − A ≈ 12.12, C − A ≈ 23.24, D − A ≈
  36.12, C − B ≈ 11.12, D − B ≈ 23.99, D − C ≈ 12.87. For D − A the Tukey
  95% CI is **32.81 to 39.42**. (If students report confidence intervals for
  other pairs from the table, accept the displayed values.)
- Six unadjusted t-tests inflate the family-wise Type I error rate (chance of
  at least one false positive rises well above .05) and ignore the pooled
  error estimate; use the omnibus test and a multiplicity-adjusted post-hoc
  procedure.
- The synthetic group labels have no clinical meaning; an observational
  design would also leave confounding by indication/selection. Report the
  effect size with CIs and note the synthetic/observational limitations.

**Teaching notes.** Students should notice the confidence intervals from
Tukey line up with the large mean differences. Ask them to explain why the
ANOVA result and Kruskal-Wallis agree here even though the latter uses ranks.
A common error is reading raw pairwise p-values without the adjustment; check
that students quote "adjusted p". There are no missing values or clashes in
this dataset.

**Extension.** Ask students to tick **Bayesian: add Bayes factors** in the one-way
ANOVA dialog and compare the Bayes factor (BF₁₀ is astronomically large, of the order of
10⁷⁵) with the ANOVA p-value (the synthetic separation is strong). Or
re-run with **Select Cases** `"group" IN ('A', 'B')` (the double quotes are
needed because `group` is a reserved SQL word) and
compare an independent t-test / Welch test with the Tukey comparison.

**Checklist for marking.**

- [ ] Group n/means/SDs and ANOVA F(df1, df2), p and η² correct.
- [ ] Levene result and decision stated; Kruskal-Wallis compared.
- [ ] Tukey table read correctly, including adjusted p-values and D−A CI.
- [ ] Multiple-comparison rationale and interpretation/limitations discussed.

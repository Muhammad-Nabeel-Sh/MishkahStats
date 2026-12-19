# Means with confidence intervals

> **Level:** Intro · **Time:** 5–10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Interpreting statistics — Confidence intervals](../../manual/13-interpreting-statistics.md) · [Reading results](../../manual/04-reading-results.md)

## Goal

Compute group means with 95% confidence intervals and a confidence-interval plot for `score` by `group`.

## Steps

1. On **Data**, choose **clinical_example** (240 rows).
2. Open **Analyze → Explore & Describe → Descriptives → Descriptives by Group**. Set **Numeric variables** = `score` and **Grouping variable** = `group`, then run it. The first table includes the 95% CI of each group mean.
3. Then open **Graph Builder** (Reporting group), choose **Dataset** = Clinical Example (synthetic), the chart **Means Plot (CI)** (category **Comparison**), **Factor (X)** = `group`, **Outcome** = `score`, and **Error bars** = 95% CI (the default). Press **Render**.
4. Read the four n, mean, SD, SE and 95% CI values in the table and compare them with the error bars in the graph. Switch **Error bars** to SE or SD to see how the bars change.

## What you should see

- `score` by group (overall n = 240):
  - A: n **73**, mean **30.06**, SD **6.85**, 95% CI approx **28.46–31.66**
  - B: n **57**, mean **42.18**, SD **7.29**, 95% CI approx **40.25–44.11**
  - C: n **55**, mean **53.30**, SD **6.50**, 95% CI approx **51.54–55.06**
  - D: n **55**, mean **66.17**, SD **7.97**, 95% CI approx **64.02–68.33**
- CI = mean ± t*·SE, with SE = SD/√n; smaller groups have wider intervals.
- The table also gives the SE (A 0.80, B 0.97, C 0.88, D 1.08).
- In the Means Plot, the four intervals do not overlap, consistent with the one-way ANOVA **F(3, 236) = 291.05, p < .001**. A higher confidence level (99% rather than 95%) would give wider intervals.

## Common pitfalls

- Calling the SD interval a confidence interval of the mean: CIs shrink with √n, SD does not.
- Treating overlap or non-overlap of CIs as a formal test: for pairwise claims, use Tukey HSD or planned comparisons.
- Reporting CI as “95% probability the mean lies here” — the frequentist interpretation is coverage over repeated samples.

## Next steps

- [One-way ANOVA + Tukey HSD](../comparisons/one-way-anova-tukey.md)
- [One-way ANOVA and post-hoc comparisons](../../course/lab08-one-way-anova.md)

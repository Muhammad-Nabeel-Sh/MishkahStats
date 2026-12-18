# Correlation: Pearson vs Spearman vs Kendall

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `iris`, `mtcars` ·
> **Manual links:** [Interpreting statistics](../../manual/13-interpreting-statistics.md) · [Choosing the right analysis](../../manual/09-choosing-an-analysis.md)

## Goal

Compare Pearson, Spearman and Kendall correlations for a monotonic and a grouped relationship, and choose the appropriate summary.

## Steps

1. On **Data**, choose **iris** (150 rows). Run **Analyze → Association & Regression → Correlation → Pearson Correlation** with **Variable X** = `Petal.Length`, **Variable Y** = `Petal.Width`; note r, p-value and n. Optional: use a scatter plot colored by `Species` (Graph Builder).
2. Run **Spearman Rank Correlation** and **Kendall's Tau-b** (same menu) on the same pair. Record ρ, τ-b, p-value and n. The Kendall page also shows a **Comparison with Other Measures** table with all three coefficients.
3. Switch to **mtcars** (32 rows). Run Pearson and Spearman for `mpg` and `wt`, and Kendall's tau-b. Optional: add `hp` for another negative correlation.
4. Inspect the `mtcars` scatter plot (`mpg` vs `wt`): identify the heavy, low-mpg cars at the lower right. Compare how much the coefficients move for Pearson vs rank methods.

## What you should see

- `iris`, `Petal.Length` vs `Petal.Width`: Pearson **r = .963** (p < .001), Spearman **ρ = .938**, Kendall **τ-b = .807** (all p < .001, n=150). Within species the Pearson correlations are much lower (setosa ≈ .33, versicolor ≈ .79, virginica ≈ .32) because species clusters inflate the pooled correlation.
- `mtcars`, `mpg` vs `wt`: Pearson **r = −.868**, Spearman **ρ = −.886**, Kendall **τ-b = −.728** (all p < .001, n=32). Spearman is slightly stronger than Pearson, which fits a monotonic relationship that is a little curved; Kendall's τ-b is smaller in magnitude because it is on a different scale (a difference between probabilities of concordant and discordant pairs), not because the relationship is weaker.
- Pearson measures linear association and is sensitive to outliers; Spearman measures monotonic rank association; Kendall is based on concordant/discordant pairs and is often smaller in magnitude.
- Always plot first: grouped data (iris) can show a strong pooled r that does not hold within groups; correlation is not causation.

## Common pitfalls

- Reporting Pearson r on a clearly curved or outlier-driven scatter; use Spearman/Kendall or a robust fit and show the plot.
- Comparing r and ρ magnitudes as if on identical scales; τ-b is typically smaller than ρ even with the same underlying monotonicity.
- Interpreting a high pooled correlation across clusters as evidence of a within-group relationship (ecological/Simpson-like issue).

## Next steps

- [Correlation, causation and within-group relationships](../../course/lab10-correlation-causation.md)
- [PCA and factor analysis](../causal-multivariate/pca-factor-analysis.md)

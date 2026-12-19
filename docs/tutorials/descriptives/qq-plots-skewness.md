# Interpreting Q-Q plots and skewness

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Graph cookbook](../../manual/21-graph-gallery.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Use a Q-Q plot and normality/skewness diagnostics to judge departures from normality for `Petal.Length` and `Sepal.Width`, and choose a suitable summary.

## Steps

1. On **Data**, choose **iris** (150 rows).
2. Open **Graph Builder** (Reporting group), choose **Dataset** = Iris (Fisher, 1936) and the chart **Q-Q Plot** (category **Distribution**), set **X variable** = `Sepal.Width` and Render. Repeat with `Petal.Length`, and render a **Histogram** of each as well. (**Analyze → Explore & Describe → Graphs → Q-Q Plot (Normal)** draws the same kind of plot.)
3. Run **Analyze → Normality & Distribution → Shapiro-Wilk Test (Normality)** for `Sepal.Width` and separately for `Petal.Length` (role **Variable**); note W and p. For skewness run **Analyze → Explore & Describe → Summary Statistics** on both variables and read the **Distribution Shape** table.
4. Compare the Q-Q plots: for `Petal.Length` the points leave the line in two clusters; for `Sepal.Width` they roughly follow the line.
5. Decide what to do: if the values are non-normal, use medians and IQR, a nonparametric test, or look at the group structure rather than applying a normal-theory method blindly.

## What you should see

- `Sepal.Width`: mean **3.057**, SD **0.436**, skewness **0.32**, roughly bell-shaped; the Q-Q points follow the diagonal fairly closely. Shapiro-Wilk **W = .985, p = .101** (n = 150): no evidence against normality.
- `Petal.Length`: two clusters by species (setosa 1.0–1.9, versicolor median 4.35, virginica median 5.55); the Q-Q plot shows strong curvature and steps. Skewness is only **−0.27**, yet Shapiro-Wilk gives **W = .876, p < .001**: the pooled distribution is not normal. (`Sepal.Length` has W = .976, p = .010.)
- The histogram makes the species mixture obvious; skewness alone does not reveal it.
- When normality fails due to clusters, model `Species` as a grouping factor rather than treating the pooled variable as one normal sample; use median/IQR or nonparametric tests if a single skewed measure must be summarized.

## Common pitfalls

- Deciding normality only from a p-value with a large n (small departures become significant) or only from skewness (a two-cluster distribution can have a small skew, as `Petal.Length` does).
- Testing raw values when you should check model residuals; Q-Q plots of residuals matter for regression/ANOVA assumptions.
- Transforming a grouped or two-cluster variable instead of including the grouping factor.

## Next steps

- [Histogram, boxplot and violin in Graph Builder](histogram-boxplot-violin.md)
- [Correlation: Pearson vs Spearman vs Kendall](../comparisons/correlation-pearson-spearman-kendall.md)

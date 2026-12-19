# Lab 5: Describing distributions and choosing summaries

> **Level:** Intro · **Time:** 45–60 min · **Datasets:** `iris` ·
> **Prerequisites:** Lab 4 recommended
> **Manual links:** [Interpreting statistics](../manual/13-interpreting-statistics.md) ·
> [Graph cookbook](../manual/21-graph-gallery.md)

## Learning goals

By the end of this lab, students should be able to:

- summarise a numeric variable with mean, SD, median and quartiles;
- draw and read a histogram, boxplot and grouped summaries;
- test normality with Shapiro-Wilk and explain why the overall test can differ
  from tests within groups;
- explain why a collinearity warning is relevant to regression but not to
  describing one variable.

## Before you start

On **Data**, choose **Iris (Fisher, 1936)** (`iris`) from the example
datasets. It has 150 flowers of three species (`setosa`, `versicolor`,
`virginica`) with four measurements (cm).

## Part 1 — Summarise one variable

1. Open **Analyze → Explore & Describe → Summary Statistics**.
2. Select `Sepal.Length` as a *Numeric variable* (and optionally all four
   numeric measurements) and run. Read the *Descriptive Statistics* and
   *Position & Spread* tables carefully: count, mean, standard deviation,
   median, quartiles, minimum, maximum and the confidence interval of the mean.
3. On the **Data** page press **Check data** and read the readiness dialog.

**Questions.**

- What are the mean, SD, median, minimum and maximum of `Sepal.Length`
  (2 decimal places)?
- Is the mean larger or smaller than the median? What does that suggest about
  skew?
- What issue does **Check data** report for `iris`, and why might it matter
  only for certain analyses?

## Part 2 — Look at the distribution

1. Run **Analyze → Explore & Describe → Histogram (+ Normal Curve)** with
   variable `Sepal.Length`. Does the overall shape look like one bell curve?
2. Run **Boxplot** for `Sepal.Length` with **Group by** = `Species`. Compare
   the three boxes.
3. Run **Analyze → Explore & Describe → Descriptives by Group** for
   `Sepal.Length` with *Grouping variable* = `Species`; record the mean and SD
   for each species.
4. Optionally, in **Graph Builder** choose **Box Plot**, Y = `Sepal.Length`,
   X = `Species` (or draw a histogram with **Color by** = `Species`).

**Questions.**

- Which species has the highest mean `Sepal.Length`? Which has the smallest
  spread (SD)?
- Does the overall histogram look approximately normal? Does the grouped
  boxplot suggest why the overall distribution might be non-normal?

## Part 3 — Test normality and interpret it in context

1. Open **Analyze → Assumptions & Diagnostics → Shapiro-Wilk Test
   (Normality)**. Select `Sepal.Length` and run. Record W, p and the decision
   at α = 0.05.
2. Now use **Select Cases** with `Species = 'setosa'` (Analyze → Data
   Preparation → Select Cases), rerun Shapiro-Wilk on `Sepal.Length`, and
   record the p-value. Repeat for `versicolor` and `virginica` (remember to
   change the condition each time).
3. Turn **Select Cases** off again (run it with an empty condition).

**Questions.**

- What is the Shapiro-Wilk result for all 150 `Sepal.Length` values?
- What happens to normality when each species is tested separately? Give the
  three p-values.
- Why does the overall test reject normality even though the values within
  each species are consistent with a normal distribution? What does this
  teach about running assumption tests on pooled groups?

## Discussion questions

- Which summary would you report for `Sepal.Length` in each species: mean
  (SD) or median (IQR)? Why?
- If you were comparing species with ANOVA, would the overall Shapiro-Wilk
  p = .010 stop you? What else would you inspect?
- The readiness scan warns that `Petal.Length` and `Petal.Width` are
  correlated (|r| = 0.96). Is that a problem for drawing a histogram of
  `Sepal.Length`? For fitting a multiple regression using both petal
  variables? Explain.

## Instructor notes and answers

**Answers.**

- `Sepal.Length` (n = 150): mean **5.84**, SD **0.83**, median **5.80**,
  minimum **4.30**, maximum **7.90**, quartiles **5.10 / 6.40**. Mean is
  slightly above the median, suggesting a mild right skew (skewness ≈ 0.31).
- **Check data:** one **warning** — `Petal.Length` and `Petal.Width` are
  highly correlated (|r| = **0.96**); this matters for models using both as
  predictors, not for univariate summaries.
- Species means (SD) for `Sepal.Length`: **setosa 5.006 (0.352)**, **versicolor
  5.936 (0.516)**, **virginica 6.588 (0.636)**; 50 flowers per species.
- Overall Shapiro-Wilk: **W = 0.976, p = .010** (reject normality at .05).
  Within groups: **setosa p ≈ .460, versicolor p ≈ .465, virginica p ≈ .258**
  — none reject at .05. The overall non-normality reflects the mixture of
  three species with different means, not severe non-normality within groups.

**Teaching notes.** The key insight is that pooled distributions mix group
structure. Emphasise that assumption checks apply to **model residuals** or
within-group data, not blindly to marginal variables pooled across groups.
The readiness scan's collinearity warning is not a verdict on all analyses;
ask students when collinearity matters.

**Extension.** Ask students to run the same comparison on `Petal.Length`.
What happens to the overall normality test and the grouped summaries? Why is
the species separation even more obvious? (Optional: compare histograms with
`Color by Species` in Graph Builder.)

**Checklist for marking.**

- [ ] Correct sample size, mean/SD/median/range and species summaries.
- [ ] Correct reading of the collinearity warning.
- [ ] Shapiro-Wilk overall result (W, p) and decision reported.
- [ ] Within-species normality tested; explains pooling explanation.

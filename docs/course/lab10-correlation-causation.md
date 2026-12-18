# Lab 10: Correlation, causation and within-group relationships

> **Level:** Core · **Time:** 45–60 min · **Datasets:** `iris`, `mtcars` ·
> **Prerequisites:** Lab 9 recommended
> **Manual links:** [Interpreting statistics](../manual/13-interpreting-statistics.md) ·
> [Graph cookbook](../manual/21-graph-gallery.md) ·
> [Choosing the right analysis](../manual/09-choosing-an-analysis.md)

## Learning goals

By the end of this lab, students should be able to:

- inspect a scatter plot before and alongside a correlation coefficient;
- run Pearson and Spearman correlation in the app and compare them;
- demonstrate how pooling groups can inflate or distort a correlation;
- explain the difference between correlation and causation with a concrete
  example.

## Before you start

You will use two bundled datasets: **Iris (Fisher, 1936)** (`iris`) and
**Motor Trend Car Road Tests** (`mtcars`). Make sure Select Cases is off.

## Part 1 — Plot before you correlate (iris)

1. On **Data**, choose `iris`. Open **Graph Builder**, choose **Scatter Plot**
   (Relationship group), Dataset = `iris`, X = `Petal.Length`, Y = `Petal.Width`,
   optional **Color by** = `Species`. Render.
2. Look at the scatter: is the relationship linear? Are there clusters? How
   many clusters?
3. Open **Analyze → Association & Regression → Pearson Correlation** with
   *Variable X* = `Petal.Length` and *Variable Y* = `Petal.Width`. Record r, R², p and
   n.
4. Run **Spearman Rank Correlation** on the same two variables. Record ρ and
   the Pearson comparison value.

**Questions.**

- What does the scatter plot show that the single number r does not?
- Report Pearson r, R², p and n; then Spearman ρ and p. Are both associations
  strong? Which is slightly smaller?
- Why could the pooled r be high because of the three species rather than a
  strong within-species relationship?

## Part 2 — Correlate within each species (iris)

1. Use **Analyze → Data Preparation → Select Cases** with
   `Species = 'setosa'`. Run **Pearson Correlation** on `Petal.Length` and
   `Petal.Width` again.
2. Repeat for `versicolor` and then `virginica` (change the condition each
   time).
3. Turn **Select Cases** off with an empty condition.

**Questions.**

- Record r and p for each species separately: setosa, versicolor, virginica.
- Compare the three within-species r values with the pooled r from Part 1.
  What happened? Which species drives the pooled association?
- Explain how this is related to Simpson's paradox (Lab 7). Should you report
  the pooled r, the within-species r, or both?

## Part 3 — Correlation in cars (mtcars)

1. On **Data**, choose `mtcars` (or click **Choose dataset** in the analysis dialog).
2. Run **Pearson Correlation** for `mpg` and `wt`. Record r, p and n; then
   **Spearman Rank Correlation** for the same pair.
3. In **Graph Builder**, draw a **Scatter Plot** of `wt` (X) vs `mpg` (Y) and
   optionally tick **Overlays → Trend line** and/or **Regression**.
4. Optional: add `hp` as another variable with Pearson correlation (r with
   `mpg`).

**Questions.**

- Report Pearson r, Spearman ρ, p and n for mpg vs wt. Interpret the sign and
  magnitude in words.
- Which car is the heaviest? How does it appear on the scatter plot? Does it
  create a problem for the correlation?
- Is the association causal? Name at least two alternative explanations for
  why heavier cars have lower fuel economy.

## Discussion questions

- A colleague reports "petal length strongly predicts petal width, r = .96"
  without mentioning species. What feedback would you give?
- If you wanted to use weight to predict fuel economy, what other variables
  might improve the model? Would correlation alone tell you? (See Lab 11.)
- When is Spearman preferred over Pearson? When might both be reported?

## Instructor notes and answers

**Answers.**

- `iris`: 150 rows; species each 50. Pooled **Pearson r = 0.963** (R² =
  **0.927**), p < .001; **Spearman ρ = 0.938**, p < .001.
- Within-species `Petal.Length` vs `Petal.Width`:
  - **setosa: r ≈ 0.332, p ≈ .019**
  - **versicolor: r ≈ 0.787, p < .001**
  - **virginica: r ≈ 0.322, p ≈ .023**
  The pooled r (.963) is much higher than each within-species r. The overall
  scatter shows three distinct clusters with different means; species
  membership inflates the marginal correlation. Report the stratified
  relationships and show the colour-coded scatter; do not treat the pooled r
  as a within-species law.
- `mtcars`: 32 rows. `mpg` vs `wt`: **Pearson r = −0.868 (R² ≈ 0.753), p <
  .001**; **Spearman ρ = −0.886, p < .001**. Heavier cars tend to have lower
  mpg; the heaviest cars (Lincoln Continental 5.42, Chrysler Imperial 5.34 and
  Cadillac Fleetwood 5.25 thousand lb, at 10.4, 14.7 and 10.4 mpg) sit at the
  lower right and pull on the line, but the negative association remains clear.
- Optional `hp` vs `mpg`: Pearson r ≈ **−0.776**, p < .001.
- Correlation is not causation: engine size/cylinders, horsepower, weight,
  vehicle class and era could confound the mpg–weight association; the data
  are observational. Use regression with covariates/design considerations
  and avoid causal language.

**Teaching notes.** Make students inspect the cluster structure in the iris
plot. A common mistake is to run only the pooled
correlation and declare a strong petal relationship without noticing species.
Ask students to compare scatter plots of iris with `Color by Species` and
without. Emphasise that Pearson measures linear association; Spearman measures
monotonic rank association and is less sensitive to skew/outliers.

**Extension.** Ask students to compute a **Correlation Matrix Heatmap** for
all four iris measurements (Analyze → Explore & Describe → Correlation Matrix
Heatmap) and identify which pairs to treat carefully; or to run partial
correlation of petal length and width controlling for species if offered.

**Checklist for marking.**

- [ ] Scatter plot inspected before correlation; three clusters noted.
- [ ] Pooled Pearson/Spearman values and within-species r values correct.
- [ ] Explains pooled inflation / species mix; report recommendation sensible.
- [ ] mtcars correlation, direction, influential points and non-causal
      explanations accurate.

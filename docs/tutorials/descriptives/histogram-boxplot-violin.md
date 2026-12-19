# Histogram, boxplot and violin in Graph Builder

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Graph cookbook](../../manual/21-graph-gallery.md) · [Reports and graphs](../../manual/05-reports-and-graphs.md)

## Goal

Use **Graph Builder** to make a histogram of petal length and grouped box/violin plots across species, and read what each reveals.

## Steps

1. Open **Graph Builder** (in the **Reporting** group of the navigation rail). Choose **Dataset** = Iris (Fisher, 1936).
2. Press the chart button and choose **Histogram** (category **Distribution**). Set **X variable** = `Petal.Length` and press **Render**. Note the shape and clusters.
3. Change the chart to **Box Plot**. Set **Y variable** = `Petal.Length` and **X variable** = `Species` (optional grouping). Render.
4. Change the chart to **Violin Plot** with the same two variables; Render.
5. Optional: repeat the box plot with **Y variable** = `Sepal.Width` and observe the species differences.

## What you should see

- The histogram of `Petal.Length` has two clear clusters, ranging **1.0–6.9**, with a gap between the small setosa cluster (1.0–1.9) and the larger versicolor and virginica values.
- The grouped box plots show setosa `Petal.Length` from **1.0 to 1.9** (median 1.50), versicolor median **4.35** (range 3.0–5.1) and virginica median **5.55** (range 4.5–6.9); versicolor and virginica overlap a little. This separation explains the shape of the overall histogram.
- For `Sepal.Width` the medians are setosa 3.4, versicolor 2.8 and virginica 3.0, so the species overlap far more.
- Violin plots show each group's density shape; box plots summarise median, quartiles and outliers.
- Pressing **Add to report** under the figure sends it to the **Report** page.

## Common pitfalls

- Leaving the grouping **X variable** empty: you then get one box or violin for all species together.
- Reading a violin width as sample count: width is density; check n per group separately.
- Comparing means only: a boxplot/violin exposes skew, gaps, outliers and group separation.

## Next steps

- [Making a publication figure](../reporting/publication-figure.md)
- [Interpreting Q-Q plots and skewness](qq-plots-skewness.md)

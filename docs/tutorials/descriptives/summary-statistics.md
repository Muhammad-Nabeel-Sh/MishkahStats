# Summary statistics in 60 seconds

> **Level:** Intro · **Time:** 5 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Reading results](../../manual/04-reading-results.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Get and read summary statistics for `iris` and spot which variables need different summaries.

## Steps

1. Open **Data** and choose **Iris** (`iris`, 150 rows × 5 columns).
2. Press **Summary** in the Data View toolbar. The **Column summary** lists, per column, Type, Measure, Missing (percentage), Distinct, Min, Max, Mean, Std, Q25, Median and Q75.
3. Note the rows for `Sepal.Length`, `Petal.Length` and `Species`.
4. Open **Analyze → Explore & Describe → Descriptives → Summary Statistics**, select the four numeric variables as **Numeric variables**, keep the default options and run it.
5. Compare the **Descriptive Statistics** and **Position & Spread** tables with the Column summary.

## What you should see

- Numeric variables: 150 valid, 0% missing. `Sepal.Length`: mean **5.843**, SD **0.828**, median **5.8**, range **4.3–7.9**. `Petal.Length`: mean **3.758**, SD **1.765**, median **4.35**, range **1.0–6.9**.
- `Species` is text with 3 distinct values (setosa, versicolor, virginica, 50 each; the Column summary does not give counts, use **Frequencies** for that).
- The numeric summaries are overall (all species combined); a species-level pattern is hidden until you group by Species (see the next tutorials).
- For petal length the mean (3.758) is **below** the median (4.35) and the skewness is −0.27: the mean is pulled down by the small setosa cluster, and the two-cluster structure matters more than the skew. Do not report only the overall mean without checking group structure.

## Common pitfalls

- Reporting mean/SD for a nominal variable such as `Species`; use counts/percentages.
- Mixing up SD (spread of observations) with the standard error (precision of the mean); both appear in the **Descriptive Statistics** table (Std Dev and Std Error).
- Ignoring missing values: summaries use the valid cases, which can differ by column in other datasets (the **Missing** column shows the share).

## Next steps

- [Histogram, boxplot and violin in Graph Builder](histogram-boxplot-violin.md)
- [Interpreting Q-Q plots and skewness](qq-plots-skewness.md)

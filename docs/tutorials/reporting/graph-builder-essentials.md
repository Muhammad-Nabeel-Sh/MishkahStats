# Graph Builder essentials

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Reports and graphs](../../manual/05-reports-and-graphs.md) · [Graph cookbook](../../manual/21-graph-gallery.md)

## Goal

Build and interpret a scatter plot, boxplot and means plot for `iris` in Graph Builder, and add a chart to the Report page.

## Steps

1. On **Data**, choose **iris** (150 rows). Open **Graph Builder** from the **Reporting** group in the left rail.
2. Press the chart button and choose **Scatter Plot** (Relationship). Set **Dataset** = `iris`, **X variable** = `Petal.Length`, **Y variable** = `Petal.Width`, **Color by** = `Species`, then press **Render**. Observe the three species clusters.
3. Choose **Box Plot** (Distribution): **Y variable** = `Petal.Length`, **X variable** = `Species`; set the points display if you want to see the individual values. **Render**.
4. Choose **Means Plot (CI)** (Comparison): **Factor (X)** = `Species`, **Outcome** = `Sepal.Length`, **Error bars** = 95% CI. **Render**.
5. Press **Add to output** under a chart to keep it in the Output log. To send a chart to the Report page, press **Publication figure** on it and then **Add to report** (see the next tutorial); edit its title and note on the Report page.

## What you should see

- Scatter plot: setosa points cluster at low `Petal.Length`/`Petal.Width` (~1–2 / .1–.6); versicolor intermediate (~3–5 / 1–1.8); virginica largest (~4.5–7 / 1.4–2.5), with slight overlap between versicolor/virginica.
- Box plot: petal length medians setosa **1.50**, versicolor **4.35**, virginica **5.55**; setosa IQR is tight and clearly separated; with the default settings a few outlying points can appear beyond the whiskers.
- Means plot with 95% CIs: mean Sepal.Length increases setosa **5.01** → versicolor **5.94** → virginica **6.59**; CIs for versicolor/virginica may overlap slightly while setosa is distinct.
- Graph Builder remembers the dataset, chart, roles and options; **Add to output** puts the chart in the Output log, and **Publication figure → Add to report** creates a figure block in the Report page; charts with Color by add legends.

## Common pitfalls

- Choosing a chart type whose roles don't match (e.g., categorical X for scatter); use the role hints/descriptions in the picker.
- Forgetting `Color by` for grouped data and missing clusters/overlap.
- Interpreting overlapping boxplot whiskers or CI bars as “no difference” without a formal test.

## Next steps

- [Making a publication figure](publication-figure.md)
- [Report export matrix](../../cheat-sheets/report-export-matrix.md)

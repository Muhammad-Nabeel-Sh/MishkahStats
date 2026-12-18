# Correlation and network exploration

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `us_arrests` ·
> **Manual links:** [Graph cookbook — Correlation charts](../../manual/21-graph-gallery.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Explore the correlation structure of US arrest rates with a correlation matrix heatmap/correlogram, identify strong/weak links, and discuss network-style interpretation (brain_networks is not bundled).

## Steps

1. On **Data**, choose **us_arrests** (50 states; `Murder`, `Assault`, `UrbanPop`, `Rape`).
2. Open **Analyze → Explore & Describe → Graphs → Correlation Matrix Heatmap**. Select the four numeric variables as **Numeric variables (2+)** and set **Correlation method** = Pearson. Run; read the **Correlation Matrix (Pearson)** table and its footnote (n = 50 complete cases).
3. Open **Graph Builder** (Reporting group) and choose **Correlation Heatmap** or **Correlogram** (both are in the Multivariate category); select the four variables and render. Use the colours to identify strong positive links.
4. Optional: set **Correlation method** = Spearman (rank correlations); try removing `UrbanPop` or select different pairs to see how the structure changes. There is no bundled `brain_networks` dataset, so this focuses on the correlation network of the four crime/urban variables.

## What you should see

- Pearson correlations (n=50): **Murder–Assault .802**, **Assault–Rape .665**, **Murder–Rape .564**, **Assault–UrbanPop .259**, **UrbanPop–Rape .411**, **Murder–UrbanPop .070**.
- Heatmap/correlogram shows a strong cluster (edge-like structure) among Murder–Assault–Rape (r .56–.80) and weaker links to UrbanPop (r .07–.41); Assault and Murder are the strongest pair.
- Treating variables as nodes and correlations as edge weights: strong edges suggest common variation (violent-crime/urban factors), not causal influence; partial correlations or shrinkage would be needed for a more formal network.
- Note correlations are based on 50 states (ecological units) and may not apply to individuals; check outliers/scatterplots before overinterpreting.

## Common pitfalls

- Interpreting a strong correlation edge as a directional/causal path; network edges from correlations are undirected associations.
- Using raw correlations with many variables without correcting for multiple comparisons/shrinkage; spurious edges can appear.
- Treating state-level correlations as individual-level relationships (ecological fallacy).

## Next steps

- [PCA and factor analysis](pca-factor-analysis.md)
- [Correlation, causation and within-group relationships](../../course/lab10-correlation-causation.md)

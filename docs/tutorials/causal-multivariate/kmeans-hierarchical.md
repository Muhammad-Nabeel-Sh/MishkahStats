# K-means and hierarchical clustering

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `iris`, `breast_cancer` ·
> **Manual links:** [Dimension reduction and multivariate analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Cluster iris measurements with K-means (k=3), compare clusters with species, and run Ward hierarchical clustering on breast-cancer features (k=2).

## Steps

1. On **Data**, choose **iris** (150 rows; four numeric measurements). Open **Analyze → Dimension Reduction → Cluster Analysis (K-Means)**. Set **Clustering variables (2+)** = `Sepal.Length`, `Sepal.Width`, `Petal.Length`, `Petal.Width`, **Number of clusters (k)** = `3`. Run.
2. Read **Cluster Sizes** (size and within SS), **Cluster Centers (standardized)**, total within-cluster SS and message. Optional: plot the clusters in Graph Builder using two variables/PCA components or color by cluster if available.
3. On **Data**, choose **breast_cancer** (699 rows; numeric features `clump_thickness`, `cell_size_uniformity`, `cell_shape_uniformity`, `marginal_adhesion`, `normal_nucleoli`; binary `malignant` class). Open **Analyze → Dimension Reduction → Factor Analysis → Hierarchical Clustering**. Set **Clustering variables (2+)** = the five features, **Number of clusters** = `2`. Run. Read the **Hierarchical Clustering** table: algorithm (Ward's method), distance (Euclidean), number of clusters, silhouette, PC1/PC2 variance.
4. Compare cluster sizes and centers; check whether clusters align with known groups (species/class) by cross-tab or summaries.

## What you should see

- **K-means on `iris` (k=3, 4 variables, n=150):** cluster sizes **53, 50, 47**, within SS 44.38, 47.67, 47.77, total within-cluster SS **139.82**. Standardized centers show Cluster 2 has low Sepal.Length (−1.015), high Sepal.Width (.853) and very low petal lengths/widths (−1.305/−1.255) — clearly the setosa-like cluster; Clusters 1 and 3 separate intermediate vs large petals. Clusters closely (not perfectly) match species.
- **Ward hierarchical on `breast_cancer` (5 features, k=2, n=699):** algorithm Ward's method, Euclidean distance; **silhouette score = .5892** (moderate structure); PC1 variance explained .7372, PC2 .1053. With k=2, clusters roughly separate benign/malignant-type feature profiles, but check overlap before treating clusters as diagnosis.
- On `iris`, hierarchical Ward with k=2 gives silhouette .5770 (if you try it); choice of k, distance and variables affects clusters.
- Clustering is unsupervised: clusters need external validation against species/class/clinical outcomes and stability checks.

## Common pitfalls

- Choosing k by reading labels or maximizing silhouette post hoc without pre-specification/stability checks.
- Clustering raw variables with different scales without standardizing/checking units (the dialog standardizes displayed centers; distances can be scale-sensitive).
- Treating clusters as definite biological/clinical groups; clusters always exist even in random data.

## Next steps

- [Discriminant analysis](discriminant-analysis.md)
- [PCA and factor analysis](pca-factor-analysis.md)

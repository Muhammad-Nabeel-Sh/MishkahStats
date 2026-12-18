# PCA and factor analysis

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `us_arrests`, `iris` ·
> **Manual links:** [Dimension reduction and multivariate analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run PCA on US arrest rates to reduce four correlated variables to components, then run exploratory factor analysis on iris measurements and read KMO, eigenvalues, loadings and communalities.

## Steps

1. On **Data**, choose **us_arrests** (50 states; `Murder`, `Assault`, `UrbanPop`, `Rape`). Open **Analyze → Dimension Reduction → PCA (Principal Component Analysis)**. Set **Analysis variables (2+)** = all four, **Number of components** = 2. Run. Read **Eigenvalues & Variance Explained** and **Component Loadings**.
2. On **Data**, choose **iris** (150 rows; four numeric measurements). Open **Analyze → Dimension Reduction → Factor Analysis → Factor Analysis (PCA / PAF)**. Set **Analysis variables (3+)** = `Sepal.Length`, `Sepal.Width`, `Petal.Length`, `Petal.Width`; **Extraction method** = Principal Component Analysis (PCA); **Factor retention** = Eigenvalue > 1 (Kaiser); **Rotation method** = Varimax (Orthogonal). Run.
3. Read the **Sampling Adequacy** table (KMO, Bartlett), **Eigenvalues and Variance Explained** (including the parallel 95th percentile), **Factor Loading Matrix (Varimax-rotated)**, **Communalities**, the **Cronbach's Alpha** tables and the message about low communality.
4. Compare PCA components vs factor loadings and decide whether all items are suitable for a single factor.

## What you should see

- **PCA `us_arrests` (2 components):** PC1 eigenvalue **2.480 (62.0%)**, PC2 **0.990 (24.7%)**, cumulative **86.8%**; message says Kaiser suggests 1 component (eigenvalue >1) while 2 requested components explain 86.8%.
- PC1 loadings: Murder **.844**, Assault **.918**, UrbanPop **.438**, Rape **.856** (general crime/urban dimension); PC2: Murder −.416, Assault −.187, UrbanPop **.868**, Rape .166 (urban-population contrast).
- **Factor analysis `iris`:** **KMO = .5401 (Miserable)**, **Bartlett χ²(6) = 706.96, p<.001**; one factor eigenvalue **2.918** exceeds parallel 95th 1.300 (explains **72.96%**; cumulative 72.96%); loadings Sepal.Length .890, Sepal.Width −.460, Petal.Length .992, Petal.Width .965.
- Communalities: Sepal.Length .792, **Sepal.Width .212 (low)**, Petal.Length .983, Petal.Width .931. Cronbach's α = .708; message notes removing Sepal.Width raises α to .877. KMO .54 warns factor analysis may not be suitable (also species mixture not modelled); Sepal.Width is poorly represented.

## Common pitfalls

- Treating PCA components as latent “factors” with causal meaning; PCA maximizes variance, factor analysis models shared covariance.
- Ignoring KMO/Bartlett and low communality; with KMO .54 and Sepal.Width .21, the single-factor solution is weak.
- Using eigenvalue >1 alone when parallel analysis suggests otherwise; report retention criterion.

## Next steps

- [K-means and hierarchical clustering](kmeans-hierarchical.md)
- [Discriminant analysis](discriminant-analysis.md)

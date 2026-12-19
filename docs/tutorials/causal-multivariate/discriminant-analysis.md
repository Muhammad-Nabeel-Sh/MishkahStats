# Discriminant analysis

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `iris` ·
> **Manual links:** [Dimension reduction and multivariate analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit linear discriminant analysis to predict iris species from measurements, read training/CV accuracy and the confusion matrix, and compare with unsupervised clustering.

## Steps

1. On **Data**, choose **iris** (150 rows; `Species` setosa/versicolor/virginica, four measurements).
2. Open **Analyze → Dimension Reduction → Factor Analysis → Linear Discriminant Analysis** (or search “Discriminant”). Set **Group variable** = `Species`, **Predictor columns (1+)** = `Sepal.Length`, `Sepal.Width`, `Petal.Length`, `Petal.Width`. Run.
3. Read the **LDA Model** table (groups, predictors, observations, training accuracy, CV accuracy mean/SD, explained variance ratio) and the **Confusion Matrix (training)**; read the message.
4. Optional: use a subset of predictors (e.g., petal measurements only) or compare with K-means clusters; check cross-validated accuracy.

## What you should see

- LDA model: 3 groups, 4 predictors, n=150; **training accuracy = 98.0%**, **CV accuracy (mean) = 98.0%** (SD 2.67%), explained variance ratio **1.0**; message **“Good classification accuracy (98.0%).”**
- Confusion matrix (training): setosa **50/50** correct; versicolor 48/50 correct (2 predicted virginica); virginica 49/50 correct (1 predicted versicolor); total 147/150 correct, 3 errors.
- Petal measurements largely separate species; setosa is perfectly separated, while versicolor/virginica overlap slightly at the boundary. LDA is supervised and uses known labels; K-means is unsupervised and cannot guarantee matching labels.
- Report CV accuracy alongside training accuracy to show generalisation; on a new dataset validate with independent predictions.

## Common pitfalls

- Reporting only training accuracy (optimistic); use cross-validation/external validation.
- Treating LDA as causal/biological proof or applying to nonlinearly separable groups without checking assumptions (normality, equal covariance).
- Confusing LDA with PCA/factor analysis: LDA uses group labels to maximize separation; PCA/factor analysis is unsupervised.

## Next steps

- [K-means and hierarchical clustering](kmeans-hierarchical.md)
- [Correlation and network exploration](correlation-network-exploration.md)

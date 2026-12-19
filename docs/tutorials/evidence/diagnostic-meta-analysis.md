# Diagnostic accuracy meta-analysis

> **Level:** Advanced · **Time:** 15 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Meta-analysis in depth — Diagnostic accuracy](../../manual/18-meta-analysis-in-depth.md) · [Clinical, diagnostic and survival analysis](../../manual/14-clinical-and-diagnostic-analysis.md)

## Goal

Enter a small set of diagnostic 2×2 studies in the Meta-Analysis page and run the bivariate Reitsma/SROC analysis to get pooled sensitivity, specificity and AUC.

## Steps

1. Open **Meta-Analysis** and set **Input mode** = **Diagnostic 2×2 (TP / FP / FN / TN)**; **Effect measure** = **DTA**. Read the hint line under the mode. Choosing the mode also fills the table with demo rows, which you will overwrite.
2. In the study table (columns `label`, `tp`, `fp`, `fn`, `tn`; use **Add study** or the × button to get 5 rows), enter one study per row. Example data:

   | Study | TP | FP | FN | TN |
   |---|---|---|---|---|
   | Study 1 | 45 | 12 | 8 | 60 |
   | Study 2 | 38 | 15 | 10 | 55 |
   | Study 3 | 52 | 20 | 6 | 65 |
   | Study 4 | 30 | 8 | 14 | 58 |
   | Study 5 | 41 | 18 | 9 | 52 |

3. Set **Analysis** = **Diagnostic accuracy (bivariate Reitsma / SROC)** (keep the mode and measure from step 1). **Model** and **Estimator** can stay as they are. Press **Run analysis**.
4. Read the **SROC (study points)** plot and the **Pooled diagnostic accuracy** table (sensitivity and specificity with 95% CIs, AUC, number of studies). Press **Copy reproducible R script** to see the `mada::reitsma` code behind it.

## What you should see

- A bivariate random-effects model (`mada::reitsma`). Pooled **sensitivity = 0.812 (95% CI 0.730–0.873)**, pooled **specificity = 0.800 (95% CI 0.742–0.848)**, **AUC = 0.868**, k = 5. The table does not show likelihood ratios, the diagnostic odds ratio or the between-study correlation.
- With 5 studies the CIs are wide. The bivariate model analyses sensitivity and specificity together and allows for their correlation across studies (for example from different thresholds); pooling each separately with univariate models ignores this.
- Bivariate models estimate several variance and correlation parameters, so they need more studies than 5 to be stable; 5 is a teaching size, not a recommendation. Risk-of-bias assessment (QUADAS-2, available as a Risk of bias analysis) is also needed.

## Common pitfalls

- Entering `fp`/`fn` swapped; always check the 2×2 orientation: TP = diseased test+, FP = non-diseased test+, FN = diseased test−, TN = non-diseased test−.
- Pooling sensitivity and specificity with univariate random effects; it misses the threshold dependence captured by bivariate models.
- Ignoring QUADAS-2/risk of bias and publication bias; diagnostic accuracy estimates are sensitive to study quality and spectrum.

## Next steps

- [Network meta-analysis from contrast data](network-meta-analysis.md)
- [Meta-analysis in depth](../../manual/18-meta-analysis-in-depth.md)

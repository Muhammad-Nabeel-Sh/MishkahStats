# Forest plot, ROC curve, Kaplan–Meier and Bland–Altman charts

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `bcg_meta`, `heart_disease`, `lung`, `lab_method_comparison` ·
> **Manual links:** [Graph cookbook — Clinical charts](../../manual/21-graph-gallery.md) · [Clinical, diagnostic and survival analysis](../../manual/14-clinical-and-diagnostic-analysis.md)

## Goal

Produce the four common evidence/clinical figures in Graph Builder or their analysis pages and read their key features.

## Steps

1. **Forest plot:** Open **Meta-Analysis** and press **Load example (BCG)**. Check **Input mode** = **Events + total (two groups)**, **Effect measure** = **OR**, **Analysis** = **Pooled effect + forest plot**, then press **Run analysis**. (In **Graph Builder**, the **Forest Plot** chart needs ready-made columns for **Study / subgroup label**, **Estimate**, **Lower limit** and **Upper limit**, with **No-effect line at** = 1 for ratios. `bcg_meta` holds raw counts, not estimates, so use the Meta-Analysis page for BCG.)
2. **ROC curve:** On **Data**, choose **heart_disease**. In **Graph Builder** choose the **ROC Curve** chart with **Test score** = `oldpeak` and **Outcome (2 values)** = `disease` (the higher value, 1, is treated as positive), then **Render**. Alternatively run **Analyze → ROC Curve Analysis** with **Outcome (binary)** = `disease` and **Test score (continuous)** = `oldpeak`.
3. **Kaplan–Meier:** On **Data**, choose **lung**. In `lung`, `status` is coded 1 = censored, 2 = dead, and the Graph Builder chart needs 0/1. On the **Data** page open **Show transform tools**, set **Compute variable — name** = `event` and **Expression** = `status - 1`, and press **Compute**. In **Graph Builder** choose **Kaplan-Meier Plot** with **Time** = `time`, **Event (1 = event, 0 = censored)** = `event` and **Group by** = `sex`, then **Render**. (Or run **Analyze → Survival Models (Cox Regression, Kaplan–Meier)** with `status` as it is: that analysis reads 1/2 coding and says which value it treats as the event.)
4. **Bland–Altman:** On **Data**, choose **lab_method_comparison**. Open **Analyze → Data Preparation → Select Cases** and set **Condition** = `replicate = 1` (80 rows remain). In **Graph Builder** choose **Bland-Altman Plot** with **Method A** = `reference` and **Method B** = `new_method`, keep **Difference as** = Absolute, and **Render**. (Or run **Analyze → Bland-Altman Analysis** with **Method 1** = `reference`, **Method 2** = `new_method`.)
5. Under a Graph Builder chart, press **Add to output** to keep it in the Output log. To send a chart to the Report page, press **Publication figure** on it and then **Add to report**. Note that Graph Builder charts are interactive, while analysis-result figures come with the result tables.

## What you should see

- **Forest plot** (BCG): 13 study rows with OR/CI and weight boxes, pooled diamond at OR **0.475 (95% CI 0.330 to 0.683)**, left of the no-effect line at 1; heterogeneity is high (I² = 92.1%, Q(12) = 163.2).
- **ROC** (`heart_disease`, `disease` by `oldpeak`): the curve lies above the diagonal, **AUC = 0.735** (n = 303, 139 events); the chart title reads "ROC Curve: AUC = 0.735 (positive = 1, n = 139 of 303)".
- **Kaplan–Meier** (`lung`, grouped by `sex`): two step curves with censoring tick marks and 95% bands. Sex 1: n = 138, 112 events, median **270 days**; sex 2: n = 90, 53 events, median **426 days**. The chart title shows log-rank χ²(1) = **10.33**, p = **.0013**; **Survival Models** shows the same unadjusted log-rank test (χ²(1) = 10.327).
- **Bland–Altman** (`lab_method_comparison`, replicate 1, n = 80): bias **−0.278** (reference − new_method, 95% CI −0.358 to −0.199), limits of agreement **−0.978 to +0.421**, **5 of 80** points outside the limits; the chart plots difference against mean with bias and limit lines.
- These are the same statistical quantities as the analysis tables; the chart helps communicate them but does not replace reading estimates and CIs.

## Common pitfalls

- Feeding lung `status` (1 = censored, 2 = dead) straight to the Kaplan-Meier Plot: the chart refuses anything that is not coded 0/1 and shows an error, so compute a 0/1 `event` variable first (and check which value means the event).
- Drawing a forest plot from raw counts: Graph Builder's Forest Plot needs an estimate with lower and upper limits per row. Use the Meta-Analysis page for counts, and put the no-effect line at 1 for ratios.
- Treating Bland–Altman outliers/limits as proof of interchangeability or error without clinical allowable-error judgement.

## Next steps

- [Building Table 1 from the Report page](table1-report.md)
- [Graph cookbook](../../manual/21-graph-gallery.md)

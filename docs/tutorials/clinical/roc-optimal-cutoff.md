# ROC and optimal cut-off

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `asah_biomarkers` ·
> **Manual links:** [Clinical, diagnostic and survival analysis — ROC](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Find the Youden-optimal `s100b` cut-off for poor outcome, read sensitivity/specificity, likelihood ratios and predictive values, and see how prevalence affects PPV/NPV.

## Steps

1. On **Data**, choose **asah_biomarkers** (113 patients; `outcome` Good 72, Poor 41; Poor prevalence **36.3%**). Check `s100b` has no missing values.
2. Open **Analyze → Advanced / Specialized → ROC Criterion Analysis (cut-offs, likelihood ratios, predictive values)** (or search “ROC Criterion”).
3. Set **True condition (two values)** = `outcome`, **Test result** = `s100b`, **Value meaning diseased (blank: the last in sort order)** = blank (uses the last sorted category, Poor), **Positive when the result is** = Higher, **Optimal cut-off by** = Youden index, **Prevalence for predictive values (blank: the sample's)** blank. Keep the **Bootstrap resamples (cut-off CI)** default (1000) and run.
4. In **Criterion Values and Coordinates of the ROC Curve** find the row marked ★ and read its sensitivity, specificity, +LR, −LR, PPV and NPV. The **Optimal Criterion** table gives the cut-off (with its bootstrap CI), sensitivity, specificity and Youden J.
5. Re-run with **Prevalence for predictive values** = `0.10` and compare PPV/NPV in the ★ row while sensitivity/specificity and LRs stay the same.

## What you should see

- Optimal cut-off **s100b ≥ 0.22** (bootstrap 95% CI 0.13 to 0.49); **Youden J = 0.4397**.
- **Sensitivity 63.4%** (95% CI ≈ 46.9–77.9), **specificity 80.6%** (69.5–88.9); **+LR 3.26**, **−LR 0.454**.
- At sample prevalence 36.3%: **PPV 65.0%**, **NPV 79.5%**. With **Prevalence for predictive values** = 0.10, PPV falls to **26.6%** and NPV rises to **95.2%** (prevalence-dependent), while Se/Sp/LRs remain the same.
- Interpretation: LR+ 3.26 gives only modest probability increases (not >10 “rule in”); LR− .454 is far from <.1 “rule out”. `s100b` alone is not diagnostic; combining with clinical information may help.
- Higher cut-offs (e.g. ≥ 0.30: Se 51.2%, Sp 83.3%) trade sensitivity for specificity.

## Common pitfalls

- Running **ROC Curve Analysis** on text `outcome`: it needs a numeric 0/1 outcome and stops with “Need at least 20 complete observations”; use **ROC Criterion Analysis** for text categories or recode the outcome.
- Ignoring the direction of the marker (`Positive when the result is` Higher vs Lower).
- Interpreting PPV/NPV as intrinsic test properties; they depend on prevalence.

## Next steps

- [Calibration and decision curves](calibration-decision-curves.md)
- [Diagnostic accuracy and clinical utility](../../course/lab17-diagnostic-accuracy.md)

# Logistic regression and odds ratios

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `pima_diabetes` ·
> **Manual links:** [Building regression models — Generalized linear models](../../manual/11-model-builder.md) · [Interpreting statistics — Odds ratios](../../manual/13-interpreting-statistics.md)

## Goal

Fit a binary logistic regression for diabetes, interpret adjusted odds ratios per unit and per 10 units, and read classification performance.

## Steps

1. On **Data**, choose **pima_diabetes** (768 women; `outcome` 1 = diabetes in 268, 34.9%; 0 = 500).
2. Open **Analyze → Association & Regression → GLM → Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)**. Set **Response (Y)** = `outcome`; **Covariates (numeric)** = `glucose`, `bmi`, `age`; **Outcome type (family)** = **Binomial** (the default); leave **Link** on Automatic (logit), **Event category** blank (the last value in sort order, 1), and **Model terms** blank. Run.
3. Read **Model Fit**, **Coefficients** (the Odds ratio column is exp(B)), **Classification at a Predicted Probability of 0.50**, and the Hosmer–Lemeshow line.
4. Compute the per-10-unit ORs: OR^10 for glucose, bmi and age; or set **Classification cutoff (binomial)** to .30 and compare sensitivity/specificity.

## What you should see

- Model: **LR χ²(3) = 237.80, p < .001**, AIC **763.68**, McFadden R² **.239**, Nagelkerke **.367**, AUC **.821**; residual deviance 755.68 on df 764.
- ORs (95% CI): **glucose 1.033 (1.026–1.040)**, B=.0325, p<.001 → per 10 mg/dL **1.38**; **bmi 1.085 (1.057–1.114)**, B=.0816, p<.001 → per 10 units **2.26**; **age 1.031 (1.015–1.046)**, B=.0302, p<.001 → per 10 years **1.35**.
- Classification at .50: sensitivity **56.3%**, specificity **87.8%**, accuracy **76.8%** (observed 1: 151 predicted 1, 117 predicted 0; observed 0: 61 predicted 1, 439 predicted 0).
- Hosmer–Lemeshow **χ²(8) = 8.92, p = .349**; note this is in-sample and does not prove calibration.
- OR interpretation: at fixed BMI and age, a 1 mg/dL higher glucose is associated with **3.3% higher odds** of diabetes; risk vs odds must not be confused (outcome 34.9% is common).

## Common pitfalls

- Saying “risk increases 3.3%” per mg/dL: it is **odds**.
- Ignoring scale: OR 1.033 looks tiny until expressed per 10 mg/dL (1.38).
- Treating in-sample accuracy/AUC as validated performance; use external validation and calibration/decision curves.
- Ignoring implausible zeros in `bmi` (11 rows), `glucose` (5 rows) and `insulin` (374 rows) that are probably missing codes; they are used as real values here unless you define them as missing first.

## Next steps

- [Calibration and decision curves](../clinical/calibration-decision-curves.md)
- [Logistic regression and prediction](../../course/lab12-logistic-regression.md)

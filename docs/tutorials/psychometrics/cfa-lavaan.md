# CFA with lavaan syntax

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `holzinger_swineford` ·
> **Manual links:** [Agreement and psychometrics — CFA](../../manual/28-agreement-and-psychometrics.md) · [Building regression models](../../manual/11-model-builder.md)

## Goal

Specify a three-factor confirmatory factor model in lavaan syntax, check convergence and fit indices, and read standardized loadings and factor correlations.

## Steps

1. On **Data**, choose **holzinger_swineford** (n=301; `x1`–`x9`). Open **Analyze → Psychometrics → SEM / CFA → Confirmatory Factor Analysis**.
2. Set **Indicators** = `x1`–`x9`. Keep **Estimator** = ML and **Missing** = Listwise. Replace the default text in **lavaan model syntax** with:

   ```text
   visual =~ x1 + x2 + x3
   textual =~ x4 + x5 + x6
   speed =~ x7 + x8 + x9
   ```

3. Run. Read the **Model fit** table (rows chisq, df, pvalue, cfi, tli, rmsea, srmr, aic, bic), the **Parameters** table (Estimate, SE, z, p and the standardized loading in **Std.**), and the info line with n and convergence.
4. In the **Parameters** table find the factor correlations (the `visual ~~ textual`, `visual ~~ speed` and `textual ~~ speed` rows, in the **Std.** column) and the lowest standardized loading.

## What you should see

- Fit: **χ² = 85.31, df = 24, p < .001**; **CFI = .9306**, **TLI = .8958**, **RMSEA = .0921**, **SRMR = .0652**; AIC **7517.49**, BIC **7595.34**; converged: yes, n=301.
- Fit is mixed: SRMR ≤ .08 acceptable, but CFI/TLI < .95 and RMSEA > .08 fall short of strict guidelines; do not call it excellent.
- Standardized loadings: visual x1 **.772**, x2 **.424** (lowest), x3 **.581**; textual x4 **.852**, x5 **.855**, x6 **.838**; speed x7 **.570**, x8 **.723**, x9 **.665**.
- Factor correlations: visual–textual **.459**, visual–speed **.471**, textual–speed **.283** — moderately positive, related but not identical factors.
- Model degrees of freedom: 24 = 45 observed variances and covariances − 21 free parameters (6 free loadings, 9 residual variances, 3 factor variances, 3 factor covariances). The first indicator of each factor is fixed at 1 to set the factor's scale (the three rows with SE 0.0000).

## Common pitfalls

- Running EFA and CFA on the same sample and treating the CFA as independent confirmation; it is exploratory/optimistic.
- Adding residual covariances or dropping items just to improve fit without theory; this changes the construct and risks overfitting.
- Judging fit by χ² p-value alone with n=301; use multiple fit indices and theory.

## Next steps

- [SEM path model basics](sem-path-model.md)
- [Psychometrics: reliability → EFA → CFA](../../course/lab19-psychometrics-efa-cfa.md)

# SEM path model basics

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `holzinger_swineford` ·
> **Manual links:** [Agreement and psychometrics — Structural equation models](../../manual/28-agreement-and-psychometrics.md) · [Building regression models](../../manual/11-model-builder.md)

## Goal

Fit a structural equation model that adds a regression path between latent factors, read fit indices and standardized path coefficients, and understand direct vs indirect effects.

## Steps

1. On **Data**, choose **holzinger_swineford** (n=301; `x1`–`x9`). Open **Analyze → Psychometrics → SEM / CFA → Structural Equation Model** (or search “Structural Equation”).
2. Set **Observed variables** = `x1`–`x9`; **Estimator** = ML; **Missing** = Listwise. Replace the default text in **lavaan model syntax** with:

   ```text
   visual =~ x1 + x2 + x3
   textual =~ x4 + x5 + x6
   speed =~ x7 + x8 + x9
   textual ~ visual
   speed ~ textual
   ```

3. Run. Read the **Model fit** table (chisq, df, pvalue, cfi, tli, rmsea, srmr, aic, bic) and the **Parameters** table (Estimate, SE, z, p and **Std.** for measurement and structural paths). Check convergence in the info line.
4. Identify the two structural paths (`textual ~ visual`, `speed ~ textual`), their standardized coefficients and p-values. Optional: add `speed ~ visual` to see direct + indirect paths (a mediation model) and compare fit.

## What you should see

- Convergence: yes, n=301. Fit: **χ² = 103.41, df=25, p<.001**, **CFI=.9112**, TLI=.8721, **RMSEA=.1021**, **SRMR=.0884**, AIC 7533.60, BIC 7607.74 — CFI/TLI below .95 and RMSEA and SRMR above .08, so the fit is poor by the usual guidelines.
- Structural paths: **textual ← visual**: Estimate=**0.5107** (SE .0960, z=5.32, p<.001, **Std. .469**); **speed ← textual**: Estimate=**0.1884** (SE .0516, z=3.65, p<.001, **Std. .277**). Interpret on the latent factor scale: a 1-SD higher visual factor is associated with ~.47 SD higher textual; textual positively predicts speed.
- Measurement model loadings similar to CFA: visual x1 .780, x2 .430, x3 .567; textual x4 .851, x5 .853, x6 .839; speed x7 .618, x8 .764, x9 .591 (standardized).
- The indirect path visual → textual → speed is 0.5107 × 0.1884 ≈ **0.096** unstandardized; with no direct visual → speed path, this model makes a mediation assumption that should be justified theoretically and tested against a model with a direct path.

## Common pitfalls

- Adding structural paths post hoc and interpreting them causally from cross-sectional data; SEM paths are covariances under a model, not proof of causation.
- Ignoring measurement fit when interpreting structural paths; poor fit undermines path estimates.
- Confusing unstandardized estimates (factor units) with standardized coefficients; report both and the factor scaling.

## Next steps

- [CFA with lavaan syntax](cfa-lavaan.md)
- [Psychometrics: reliability → EFA → CFA](../../course/lab19-psychometrics-efa-cfa.md)

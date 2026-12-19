# Model comparison with AIC/BIC and blocks

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `us_arrests` ·
> **Manual links:** [Building regression models — Hierarchical blocks and fit](../../manual/11-model-builder.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compare a reduced and full regression for US murder rates using AIC/BIC and hierarchical block tests, and see how model-effect tests are reported.

## Steps

1. On **Data**, choose **us_arrests** (50 states; `Murder`, `Assault`, `UrbanPop`, `Rape`).
2. Open **Analyze → Association & Regression → Linear Models → Linear Models (ANOVA, ANCOVA, Regression)**. Set **Response (Y)** = `Murder`, **Covariates (numeric)** = `Assault`; run and record Model Fit (R², adjusted R², AIC, BIC).
3. Edit the model: add `UrbanPop` and `Rape` to covariates. For the block test, keep all three as covariates and type `Assault` on the first line and `UrbanPop + Rape` on the second line of **Hierarchical blocks, one per line (instead of model terms)**. Run and read **Model Fit**, **Hierarchical Blocks** (ΔR², F, p) and **Tests of Model Effects**.
4. Compare AIC and BIC between the two models (lower is better) and decide whether the extra two predictors are justified.

## What you should see

- Reduced model `Murder ~ Assault`: R² **.643**, adjusted R² .636, F(1,48)=**86.45, p<.001**, **AIC 242.53**, **BIC 248.26**.
- Full model `Murder ~ Assault + UrbanPop + Rape`: R² **.672**, adjusted R² .651, F(3,46)=**31.42, p<.001**, **AIC 242.28**, **BIC 251.84**.
- Hierarchical blocks: block 1 `Assault` R²=.643; block 2 adds `UrbanPop + Rape`, **ΔR²=.0291, F(2,46)=2.038, p=.142** (not significant). AIC is slightly lower for the full model (242.28 vs 242.53) but BIC is worse (251.84 vs 248.26) because of the two extra parameters.
- Full-model coefficients: Assault B=.0398 (p<.001), UrbanPop −.0547 (p=.056), Rape .0614 (p=.276); overall model effects Assault F=45.27 p<.001, UrbanPop F=3.85 p=.056, Rape F=1.21 p=.276. `Assault` dominates.
- With n=50, prefer the simpler model unless the extra predictors have a pre-specified rationale; AIC/BIC differences are small.

## Common pitfalls

- Comparing AIC/BIC across models with different outcomes or sample sizes; they are only comparable for the same response and data.
- Choosing the lower AIC as proof of a “better” model: ΔAIC ≈ 0.25 is negligible; use theory, BIC, CV and interpretation.
- Treating nonsignificant block ΔR² as proof that UrbanPop/Rape have no association; the CI may include meaningful effects.

## Next steps

- [Estimated marginal means and interactions](emmeans-interactions.md)
- [Multiple regression and diagnostics](../../course/lab11-multiple-regression.md)

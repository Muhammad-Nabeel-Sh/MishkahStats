# Random slopes in Mixed Models

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `sleepstudy` ·
> **Manual links:** [Building regression models — Mixed models](../../manual/11-model-builder.md) · [Common study workflows](../../manual/22-common-workflows.md)

## Goal

Fit a random-intercept and random-slope model for repeated reaction times, read variance components, LRT and conditional R², and explain why subjects are not independent observations.

## Steps

1. On **Data**, choose **sleepstudy** (180 rows, 18 subjects × 10 days; variables `Reaction`, `Days`, `Subject`). Optionally plot Reaction vs Days by Subject in **Graph Builder** (a line plot) to see subject trajectories.
2. Open **Analyze → Mixed Models → Mixed Models (Repeated Measures, Clustered Data)**. Set **Response (Y)** = `Reaction`, **Fixed covariates (numeric)** = `Days`, **Grouping variables** = `Subject`, **Random slopes (also select them as fixed)** = `Days`. Keep **Estimation** = REML and **Denominator df** = Satterthwaite. Run.
3. Read **Fixed Effects**, **Random Effects**, **Correlations of Random Effects**, **Tests of Random Effects** and **Model Fit**. Record Days B/SE/df/t/p, the three variance components/SDs, r, marginal/conditional R² and AIC/BIC.
4. Remove `Days` from **Random slopes** (random intercept only), run again and compare Days SE, variance components and AIC/BIC (the random-intercept model gives AIC 1794.5, BIC 1807.2, Days SE 0.804, Subject intercept SD 37.12, residual SD 30.99). Keep random slopes if they improve fit/reflect design.

## What you should see

- Fixed effects: Intercept **251.41** (SE 6.82, df≈17, t=36.84, p<.001, CI 237.01–265.80); **Days 10.467** (SE 1.546, t(17)=6.771, **p<.001**, CI **7.206–13.729**); fixed-effect F(1,17)=**45.85**, p<.001. About **+10.5 reaction-time units per day**, ≈105 over 10 days.
- Random effects (variance, SD): Subject intercept **612.10 (24.74)**; Subject Days slope **35.07 (5.92)**; Residual **654.94 (25.59)**. Intercept–slope correlation **.066**.
- LRT for random terms **χ²(2)=42.84, p<.001** (boundary-conservative). **Marginal R²=.279**, **conditional R²=.799**, AIC **1755.63**, BIC **1774.79**.
- The random-intercept-only model has a larger AIC/BIC (1794.5 / 1807.2) and a much smaller Days SE (0.804 instead of 1.546), so it is overconfident about the Days effect because it ignores that subjects change at different rates. In the slopes model the conditional R² is much higher than the marginal R² because subject differences explain much variance.

## Common pitfalls

- Treating 180 rows as 180 independent people (SEs too small, p-values too optimistic).
- Comparing REML log-likelihoods/AIC across models with different fixed effects; use ML when comparing fixed effects.
- Treating a non-significant variance LRT as proof of no subject variability (boundary issue; design term should stay).

## Next steps

- [MMRM covariance structures](mmrm-covariance.md)
- [Repeated measures and mixed models](../../course/lab14-repeated-measures-mixed-models.md)

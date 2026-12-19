# GEE vs mixed models

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `dietox` ·
> **Manual links:** [Building regression models — Mixed models and GEE](../../manual/11-model-builder.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit a population-averaged GEE and a subject-specific mixed model to repeated pig weights, compare SEs and interpret the difference.

## Steps

1. On **Data**, choose **dietox** (861 rows, 72 pigs, repeated `Time` up to 12 weeks; `Weight` outcome; categorical `Cu` levels Cu000, Cu035, Cu175).
2. Open **Analyze → Mixed Models → Generalized Estimating Equations** (listed under **GEE**; the fuller **Generalized Estimating Equations (Population-Averaged GEE)** page gives the same estimates plus a model-based SE column). Set **Dependent variable** = `Weight`, **Fixed effects** = `Time`, `Cu`, **Cluster / subject id** = `Pig`, **Family** = **Gaussian**, **Working correlation** = **Exchangeable**. Run. Record coefficients, SEs, z and p.
3. Open **Analyze → Mixed Models → Mixed Models (Repeated Measures, Clustered Data)**. Set **Response** = `Weight`, **Fixed factors** = `Cu`, **Fixed covariates** = `Time`, **Grouping variables** = `Pig`, **Repeated measure** = `Time`, **Residual covariance** = **Compound symmetry (all pairs equally correlated)**. Run. Record the tests and fixed effects, the **Residual Covariance** table and AIC (4805.6).
4. Compare the `Time` and `Cu` estimates and SEs; note that point estimates are nearly identical but inference differs.

## What you should see

- GEE (exchangeable, 72 clusters, n=861): `Time` **6.9425** (SE .0796, z=87.20, p<.001); `CuCu035` −.8354 (SE 1.564, p=.593); `CuCu175` 1.7735 (SE 1.877, p=.345). GEE gives **population-averaged** effects.
- Mixed model (CS residual covariance, REML): `Time` **6.9425** (SE .0334, t(788)=207.94, p<.001); **Cu overall F(2,69)=1.046, p=.357**; Cu035 −.835 (SE 1.857, p=.654); Cu175 1.774 (SE 1.875, p=.348). **Residual Covariance (Compound symmetry)** table: variance 51.71 on the diagonal, covariance 40.34 off it (correlation **.780**).
- Point estimates agree, but GEE `Time` SE is more than twice the mixed-model SE (0.080 vs 0.033) because GEE uses robust sandwich SEs based on the clusters and does not rely on the working correlation being right. The compound-symmetry mixed model assumes every pair of weeks is equally correlated and that every pig grows at the same rate, so its `Time` SE is probably too small. Giving the mixed model a random slope for `Time` (**Random slopes** = `Time`, no repeated-measure covariance) raises that SE to 0.080, matching GEE. For a Gaussian outcome with an identity link, the population-averaged and subject-specific `Time` effects are the same number (6.94); they only differ for nonlinear links.
- Cu is not significant either way for weight; each week adds about 6.94 units on average.

## Common pitfalls

- Interpreting GEE and mixed-model coefficients as the same estimand: population-averaged vs subject-specific (for nonlinear links they differ more than for identity/Gaussian).
- Ignoring the working-correlation choice: with few clusters, robust GEE SEs can be unstable; use small-sample corrections or a mixed model.
- Treating clusters as independent: both methods account for within-pig correlation; OLS would not.

## Next steps

- [Random slopes in Mixed Models](random-slopes-mixed.md)
- [Mixed and GEE diagnostics in the manual](../../manual/11-model-builder.md)

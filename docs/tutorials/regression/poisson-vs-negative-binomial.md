# Poisson vs negative binomial

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `quine_absence`, `warpbreaks` ·
> **Manual links:** [Building regression models — Count outcomes](../../manual/11-model-builder.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Recognise overdispersed count data, compare Poisson and negative-binomial models for school absence, and interpret rate ratios and model fit.

## Steps

1. On **Data**, choose **quine_absence** (146 children; `Days` mean **16.46**, SD **16.25**, median 11, range 0–81). Sample variance/mean ≈ **16.05**, far above 1.
2. Open **Analyze → Association & Regression → GLM → Generalized Linear Models (Logistic, Poisson, Negative Binomial, Gamma)**. Set **Response (Y)** = `Days`, **Factors** = `Eth`, `Sex`, `Age`, `Lrn`, **Outcome type (family)** = **Poisson (counts)**, **Model terms** = `Eth + Sex + Age + Lrn`. Run.
3. Read **Model Fit**, the **overdispersion warning**, **Coefficients** (rate ratios = exp(B)), and **Tests of Model Effects**. Record AIC and Pearson χ²/df.
4. Change **Outcome type (family)** to **Negative binomial (overdispersed counts)** with the same response, factors and terms. Run. Compare fit, θ (NB dispersion), model-effect tests and rate ratios.
5. Optional: repeat on `warpbreaks` with response `breaks` and factors `wool`, `tension` (Poisson): it also shows the overdispersion warning, with Pearson χ² / df = 3.76.

## What you should see

- Poisson: LR χ²(6) = **376.83, p < .001**, AIC **2299.18**, residual deviance 1696.71 on 139 df, **Pearson χ²/df = 13.17**; warning: **“Overdispersion: Pearson χ² / df = 13.17 where a Poisson model expects about 1, so its standard errors and p-values are too small.”**
- Negative binomial: LR χ²(6) = **27.33, p < .001**, **AIC 1109.15**, BIC 1133.02, Pearson χ²/df **0.991**, θ = **1.275** (SE .161); no overdispersion warning.
- NB model effects: **Eth LR χ²(1)=13.06, p<.001**; Sex χ²(1)=0.25, p=.617; Age χ²(3)=11.98, p=.007; Lrn χ²(1)=2.52, p=.112.
- Rate ratio for `Eth = N`: Poisson 0.586; NB **0.566 (95% CI 0.419–0.764), p<.001** — about 43% lower expected absence count than the reference group at fixed covariates. `Sex` and `Lrn` lose significance after accounting for overdispersion.

## Common pitfalls

- Reading Poisson SEs/p-values despite the overdispersion warning: p-values are anti-conservative.
- Interpreting rate ratio as a risk ratio without an exposure offset; counts per fixed follow-up are expected counts, not risks.
- Leaving **Model terms** blank, which requests all interactions and can overfit 146 observations.

## Next steps

- [Model comparison with AIC/BIC and blocks](model-comparison-aic-bic.md)
- [Count regression: Poisson vs negative binomial](../../course/lab13-count-regression.md)

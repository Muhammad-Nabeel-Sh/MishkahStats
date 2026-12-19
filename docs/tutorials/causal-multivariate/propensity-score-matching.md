# Propensity-score matching and weighting

> **Level:** Advanced · **Time:** 15 min ·
> **Datasets:** `lalonde` ·
> **Manual links:** [Building regression models — Causal inference](../../manual/11-model-builder.md) · [Choosing the right analysis](../../manual/09-choosing-an-analysis.md)

## Goal

Estimate the effect of a job-training program on `re78` earnings using propensity-score matching and weighting, inspect covariate balance, and compare matched vs weighted estimates.

## Steps

1. On **Data**, choose **lalonde** (614 observations; `treat` 1=185 treated, 0=429 control; covariates `age`, `educ`, `race`, `married`, `nodegree`, `re74`, `re75`; outcome `re78`).
2. Open **Analyze → Causal Inference → Matching & Weighting → Propensity-Score Matching** (or search “Propensity”). Set **Treatment / exposure** = `treat`, **Outcome** = `re78`, **Covariates** = `age`, `educ`, `race`, `married`, `nodegree`, `re74`, `re75`. Keep **Matching method** = Nearest neighbour, **Match ratio** = 1, **Estimand** = ATT. Run.
3. Read the **Covariate balance** table (SMD before/after; |SMD| < .1 is good balance) and the **Treatment effect** table (the `treat` row: estimate, SE, t, p, 95% CI), plus the message with the number of matched units.
4. Open **Analyze → Causal Inference → Matching & Weighting → Propensity-Score Weighting** with the same variables; **Estimand** = ATE, **Weights** = GLM, **Stabilize weights** unchecked. Run and compare covariate balance and treatment effect/effective sample size.

## What you should see

- **Matching (ATT, nearest 1:1):** 370 of 614 units matched. Treatment effect on `re78`: **894.37** (SE 730.29, t=1.22, **p=.221**, 95% CI **−541.71 to 2330.44**) — not statistically significant. Balance improved for many covariates but not all (after matching: age SMD .072, married −.022, nodegree .070, re74 −.050, re75 −.026; but educ −.129, race_hispan −.157, race_black .373, race_white −.216 and distance .974 are still beyond ±.1), so residual imbalance remains.
- **Weighting (ATE, glm):** n=614, effective sample size ≈ **213.5**. Treatment effect **224.68** (SE 924.25, t=0.24, **p=.808**, 95% CI **−1590.40 to 2039.76**). Balance after weighting: prop.score SMD .136, race_black .050, race_hispan .005, race_white −.055, nodegree −.055, married −.094, but age −.168, educ .130, re74 −.274 and re75 −.158 are still beyond ±.1; mixed but generally improved.
- Both analyses find no significant earnings effect, with wide CIs including clinically/economically meaningful effects in either direction; ATT and ATE answer different estimands and weighting uses more units (higher effective N).
- Observational design still requires no unmeasured confounding/positivity; balance tables and sensitivity analysis are essential.

## Common pitfalls

- Reading the treatment coefficient as causal without checking balance/positivity and unmeasured confounding.
- Ignoring residual SMDs > .1 after matching (e.g., race/distance here) and reporting the matched estimate as clean.
- Confusing ATT (effect in the treated) with ATE (average over everyone); matched and weighted estimands differ.

## Next steps

- [Mediation and moderation](mediation-moderation.md)
- [Building regression models](../../manual/11-model-builder.md)

# Mediation and moderation

> **Level:** Advanced · **Time:** 15 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Building regression models — PROCESS models](../../manual/11-model-builder.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run a simple mediation (PROCESS model 4) and moderation (model 1) analysis, read indirect/direct/total effects and conditional effects, and interpret bootstrap CIs.

## Steps

1. On **Data**, choose **clinical_example** (240 rows). For **mediation**, open **Analyze → Advanced / Specialized → Mediation & Moderation (PROCESS models 1, 4, 6, 7, 14)**.
2. Set **Model** = **4: (parallel) mediation**, **X (predictor)** = `age`, **Y (outcome)** = `score`, **Mediators M** = `bp`, **Bootstrap resamples** = 500 (the default is 5000), **Mean-centre the variables in products** unchecked. Run. Read the two tables **Outcome: bp** (M model: `bp` on age) and **Outcome: score** (Y model: `score` on age + bp), **Indirect Effects** (Boot SE/CI) and **Total and Direct Effects**.
3. For **moderation**, re-run with **Model** = **1: moderation**, **X** = `age`, **Y** = `score`, **Moderator W** = `test_marker` (numeric; the dialog requires numeric variables for X/Y/M/W). Keep 500 bootstrap resamples (they do not affect this model's tables). Run. Read the **Outcome: score** table with the `age × test_marker` interaction, **Conditional Effects of age at Values of test_marker** at low/mean/high W, and the Johnson–Neyman message.

## What you should see

- **Mediation (model 4):**
  - M model (`bp` on `age`): age B=**0.2227** (SE .0315, t=7.06, p<.001), R²=.1732; Y model (`score` on age + bp): age direct c′ = **0.0844** (SE .0589, p=.153), bp B=.0454 (SE .1101, p=.680), R²=.0137.
  - Indirect `age → bp → score`: effect **0.01011**, Boot SE .02407, **95% CI −.03312 to .06513** (includes 0 → no significant indirect effect at 500 resamples).
  - Total effect c = **0.09455** = direct c′ .08444 + indirect .01011 (OLS identity). Evidence for mediation is weak/absent in this synthetic example; report CI, not just point estimate.
- **Moderation (model 1, numeric moderator `test_marker`):**
  - Interaction `age × test_marker`: B=**0.000777** (SE .005898, t=0.132, **p=.895**), no evidence that test_marker moderates the age–score association.
  - Conditional effects of age at test_marker values 11.40 (B=.0870, p=.248), 20.40 (.0940, p=.0798), 29.39 (.1010, p=.182); **Johnson–Neyman: no value of W inside its observed range changes the significance of the effect**.
- Numbers depend on bootstrap seed/resamples (the footnote says the seed is fixed); 500 vs 5000 changes the CI slightly. Mediation/moderation models are observational associations; causal language requires design assumptions.

## Common pitfalls

- Using categorical `sex`/`site` as moderator when the dialog requires numeric variables; use a numeric moderator or verify coding.
- Declaring mediation because the total effect or direct path is significant, or because the indirect point estimate is positive; the bootstrap CI for the indirect effect must exclude 0.
- Interpreting conditional effects/interaction p-values without centering or checking range of moderator; and confusing statistical interaction with causal moderation.

## Next steps

- [Propensity-score matching and weighting](propensity-score-matching.md)
- [PCA and factor analysis](pca-factor-analysis.md)

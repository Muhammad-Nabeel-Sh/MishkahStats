# Meta-regression

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `bcg_meta` ·
> **Manual links:** [Meta-analysis in depth — Meta-regression](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Regress the BCG trial log odds ratios on study-level latitude, report the coefficient, moderator test and R², and interpret it at the study level.

## Steps

1. Open **Meta-Analysis** and press **Load example (BCG)** (Events + total, OR).
2. In **Extra columns (comma separated)**, enter `latitude`. Fill the added `latitude` column with the 13 study values in table order: `44, 55, 42, 52, 13, 44, 19, 13, 27, 42, 18, 33, 33` (see the Lab 21 table).
3. Set **Analysis** = **Meta-regression**; keep **Model** = Random effects, **Estimator** = REML, **Confidence level** = 95. Press **Run analysis**.
4. Read the **Meta-regression coefficients** table (rows `intrcpt` for the intercept and `latitude`), and the line below it with R², QM (test of moderators) with its p-value, and residual τ².
5. Compute the odds-ratio change per 10° increase: exp(10 × latitude coefficient) (the app does not print this).

## What you should see

- **Latitude coefficient B = −0.0315** (log-OR scale; −0.03153 before rounding), **SE = 0.0063**, z = −5.02, **p < .001**, 95% CI −0.0438 to −0.0192; intercept 0.3010 (SE 0.2146, p = .161). Moderator test **QM = 25.24, p < .0001** (1 df, REML).
- **R² = 85.1%** of between-study heterogeneity explained by latitude; residual **τ² = 0.0504** (down from .3378 without latitude, though some heterogeneity remains).
- Per 10° higher latitude, the odds ratio multiplies by **exp(10 × −.03153) = 0.730** (about 27% lower odds of TB per 10° latitude — observational study-level association). Higher latitude is associated with more protective BCG effect.
- The coefficient is study-level, not an individual-level effect, and latitude is confounded with other study-level differences (vaccine strain, population, year, design).

## Common pitfalls

- Interpreting the coefficient on the OR scale directly: the linear predictor is log OR, so exponentiate (and multiply by the latitude unit).
- Calling the association causal or individual-level: ecological/study-level regression with 13 studies.
- Ignoring residual heterogeneity (τ² = .050) and small-study bias/overfitting with one moderator and 13 studies.

## Next steps

- [Publication bias and trim-and-fill](publication-bias.md)
- [Leave-one-out sensitivity](leave-one-out.md)

# Pairwise meta-analysis from events/totals

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `bcg_meta` ·
> **Manual links:** [Meta-analysis in depth](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Load the BCG vaccine example in **Meta-Analysis**, pool the 13 trials as an odds ratio with a random-effects model, and read the forest plot and weights.

## Steps

1. Open **Meta-Analysis** (Calculators group). Confirm the R runtime indicator is ready.
2. Set **Input mode** = **Events + total (two groups)**, **Effect measure** = **OR**. Press **Load example (BCG)** (top right of the page). It sets the mode and measure for you and fills the 13 trial rows with columns `ai` (events, vaccinated), `n1i` (total vaccinated), `ci` (events, control) and `n2i` (total control).
3. Keep **Analysis** = **Pooled effect + forest plot**, **Model** = **Random effects**, **Estimator** = **REML**, **Confidence level** = 95%, **Knapp–Hartung** unchecked. Press **Run analysis**.
4. Read the **Forest plot**, then the tables **Overall effect** (pooled odds ratio, 95% CI, Z, p), **Heterogeneity** and **Study-level effects** (estimate, 95% CI and **Weight %** for each trial). Compare a study's weight with its CI width.
5. Optional: change **Estimator** to DL or tick **Knapp–Hartung adjustment** and run again to compare CIs.

## What you should see

- 13 studies pooled (standard BCG dataset; the trial labels are the study name plus year, for example `Aronson 1948`). **Pooled OR = 0.475** (95% CI **0.330–0.683**), Z = −4.01, p < .001; random effects, REML. BCG vaccination is associated with lower odds of tuberculosis.
- The forest plot shows each trial's OR and CI. Under random effects the weights are fairly even (from 4.0% for Comstock & Webster 1969 to 10.1% for TPT Madras 1980), because the large between-study variance is added to every trial's variance. Five of the 13 trial CIs include 1 (for example TPT Madras 1980, OR 1.01, 0.89–1.15), yet the pooled estimate is clearly below 1.
- Overall heterogeneity is substantial: **Q(12) = 163.16, p<.001, I² = 92.07%, τ² = .3378** (full heterogeneity tutorial next).
- The pooled OR scale is multiplicative: OR .475 means about 52.5% lower odds, not a 47.5 percentage-point risk difference.
- With the optional changes: DL gives OR 0.474 (0.325–0.690); Knapp–Hartung gives OR 0.475 with a wider CI, 0.316–0.713. Model = Fixed effect gives OR 0.647 (0.595–0.702), where TPT Madras alone carries 44.6% of the weight; that is a different answer, and with this heterogeneity it is not a sensible summary.

## Common pitfalls

- Choosing fixed effect despite large heterogeneity; random effects is usually a better default when effects vary.
- Reading OR as risk ratio when the outcome is common; report the scale and absolute risks if available.
- Pressing Run before loading/filling data or using the wrong input mode (e.g. effect+CI while rows are events/totals).

## Next steps

- [Heterogeneity: I², Q and tau²](heterogeneity.md)
- [Meta-analysis from question to forest plot](../../course/lab21-meta-analysis.md)

# Heterogeneity: I², Q and tau²

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `bcg_meta` ·
> **Manual links:** [Meta-analysis in depth — Heterogeneity](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Interpret Q, I², H² and τ² for the BCG meta-analysis and explain why heterogeneity matters for the pooled estimate.

## Steps

1. Open **Meta-Analysis** and press **Load example (BCG)**. It sets **Input mode** = **Events + total (two groups)** and **Effect measure** = **OR** and fills the 13 trials.
2. Set **Analysis** = **Heterogeneity**; keep **Model** = Random effects, **Estimator** = REML, confidence level 95%. Press **Run analysis**.
3. In the **Heterogeneity** table read Cochran's Q with its df and p, I², H², τ² and τ. The **Overall effect** table below it gives the pooled OR, its CI and the prediction interval.
4. Optional: set **Analysis** back to **Pooled effect + forest plot**, change **Model** to **Fixed effect** and run again to see how the pooled estimate, CI and weights change.

## What you should see

- **Q(12) = 163.16**, p < .001; **I² = 92.1%** (92.07 before rounding); **τ² = 0.3378** (log-OR scale), τ = 0.5812; **H² = 12.615** (= 1/(1−I²), up to rounding).
- I² ≈ 92% means most of the variability in the study estimates is beyond chance; τ² is the estimated between-study variance in log-OR units (τ ≈ .581, so true log ORs spread by roughly ±0.58 around the mean). A τ of this size implies that the true effect in a new setting could plausibly range from strong protection to harm: the **Overall effect** table's **Prediction interval** is **[0.144, 1.570]** around the pooled OR **0.475 (0.330–0.683)**. The CI says where the average effect lies; the prediction interval says where the effect of a new trial would be expected to fall.
- A fixed-effect model treats all trials as estimating one common effect, which is inappropriate here. It gives OR **0.647 (0.595–0.702)**, a much narrower CI and a different estimate, because the huge TPT Madras trial gets 44.6% of the weight. Random effects (REML) gives the pooled OR **0.475 (0.330–0.683)** with weights between 4.0% and 10.1%.
- Heterogeneity can reflect real differences (population, vaccine strain, latitude) or methodological/clinical diversity — explore with subgroup/meta-regression and leave-one-out, not just I².

## Common pitfalls

- Using I² thresholds mechanically (25/50/75%) to decide fixed vs random effects; inspect τ², prediction interval and clinical diversity.
- Saying I² is the proportion of studies that disagree; it is the proportion of variability in effect estimates beyond sampling error.
- Ignoring that with 13 studies, τ² and I² are imprecise.

## Next steps

- [Subgroup analysis by latitude](subgroup-latitude.md)
- [Meta-regression](meta-regression.md)

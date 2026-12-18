# Publication bias and trim-and-fill

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `bcg_meta` ·
> **Manual links:** [Meta-analysis in depth — Publication bias](../../manual/18-meta-analysis-in-depth.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Assess small-study effects/publication bias in the BCG meta-analysis using funnel plot, Egger's test, Begg's test and trim-and-fill.

## Steps

1. Open **Meta-Analysis** and press **Load example (BCG)** (Events + total, OR).
2. Set **Analysis** = **Publication bias (funnel / Egger / Begg / trim-fill)**; keep **Model** = Random effects, **Estimator** = REML, confidence level 95. Press **Run analysis**.
3. Read the **Funnel plot**, the lines for **Egger's test** (z, p and the intercept) and **Begg's rank test** (τ and p), and the **Trim-and-fill** table (imputed studies, adjusted estimate, CI, p).
4. Compare the original random-effects estimate with the trim-and-fill adjusted estimate. The trim-and-fill table is on the log-OR scale, so exponentiate it (exp(−0.745) = 0.475) to compare with the OR 0.475.

## What you should see

- **Egger's test: z = −1.51, p = .160** (intercept −0.157); **Begg's rank test: τ = 0.026, p = .952**. There is no statistically significant evidence of funnel asymmetry or small-study effects.
- **Trim-and-fill: 0 imputed studies**; the adjusted estimate is unchanged at **−0.745 on the log scale (95% CI −1.110 to −0.381), which is OR 0.475 (0.330–0.683)**. Because heterogeneity is so large (I² = 92%), the points scatter widely around the funnel and asymmetry is hard to judge by eye.
- With only 13 studies, these tests have low power and can miss bias; a non-significant Egger/Begg result does not rule out publication bias, and funnel asymmetry can have other causes (true heterogeneity, study quality).
- Compare with leave-one-out: the overall protective direction is stable, though heterogeneity is high; a publication bias check is one robustness check, not proof.

## Common pitfalls

- Treating non-significant Egger/Begg as proof of no publication bias; tests are low-powered, especially with few studies.
- Using trim-and-fill as a bias correction method that magically fixes the estimate; k0=0 means no imputed studies, not no bias.
- Confusing funnel-plot asymmetry due to small-study effects with true effect modification (e.g., latitude).

## Next steps

- [Leave-one-out sensitivity](leave-one-out.md)
- [Meta-analysis from question to forest plot](../../course/lab21-meta-analysis.md)

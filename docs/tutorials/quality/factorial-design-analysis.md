# Factorial design analysis

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `doe_factorial` ·
> **Manual links:** [Quality control and design of experiments — Factorial analysis](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Analyse a replicated 2³ factorial experiment, convert coded coefficients to effects, identify significant main effects/interactions, and find the best factor settings.

## Steps

1. On **Data**, choose **doe_factorial** (16 rows = full 2³ design × 2 replicates; coded factors `A`, `B`, `C` at −1/+1, `response`).
2. Open **Analyze → Quality & SPC → Factorial Design Analysis**. Set **Response** = `response`, **Factor columns (2+)** = `A`, `B`, `C`, **Model** = **Main + 2-way interactions**, **Alpha** = 0.05. Run.
3. Read the **Coded effects** table (coefficient and effect = 2 × coefficient), the **Factorial ANOVA** table (SS, df, F, p, with a Residual row) and the model R² message.
4. Optional: plot the interaction in **Graph Builder**: chart **Means Plot (CI)**, **X variable** = `A`, **Y variable** = `response`, **Color by** = `B`.

## What you should see

- Coefficients (and effects): **A 1.94875 (3.8975)**, **B 1.4935 (2.9870)**, **C 0.350875 (.70175)**, **A:B .81275 (1.6255)**, **A:C .078125 (.15625)**, **B:C .008125 (.01625)**.
- Factorial ANOVA: **A** F(1,9)=**1141.87, p<.001**; **B** F=**670.68, p<.001**; **C** F=**37.02, p<.001**; **A:B** F=**198.62, p<.001**; **A:C** F=**1.84, p=.209**; **B:C** F=**.020, p=.891**; residual SS .4789, df 9. **R²=.996, adj R²=.993**, n=16.
- Significant: A, B, C, A:B; A:C and B:C not significant. The intercept is not shown in the tables; it equals the grand mean of `response` (**10.022**, e.g. from Descriptives). Adding the grand mean and all six coefficients gives a predicted response at **A=B=C=+1** of **14.714** (observed mean at +++ = 14.748). The highest predicted setting is the high level of all three factors, with A and B dominating.
- Because A:B is positive, the A effect is larger when B is high: approx 2×(1.949−0.813)=2.271 at B=−1 vs 2×(1.949+0.813)=5.523 at B=+1.
- Coded factors: to convert an effect to original units divide by half the high−low range (ΔX/2); use the run sheet to map −1/+1 to real units.

## Common pitfalls

- Reporting the coefficient as the full effect: effect = 2×coefficient for coded ±1 factors.
- Dropping terms or interpreting main effects without the significant A:B interaction.
- Extrapolating outside the experimental region or ignoring randomization/replication assumptions.

## Next steps

- [Response surface analysis](response-surface-analysis.md)
- [Measurement systems and DOE](../../course/lab27-msa-and-doe.md)

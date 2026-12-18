# Response surface analysis

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `doe_rsm` ·
> **Manual links:** [Quality control and design of experiments — Response surface](../../manual/19-quality-control-and-doe.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Fit a quadratic response-surface model for two factors, check interaction/curvature, locate the stationary point, and determine whether it is a maximum or minimum.

## Steps

1. On **Data**, choose **doe_rsm** (13 runs, central composite design; factors `A`, `B` at axial ±1.414, centre points 5; `response`).
2. Open **Analyze → Quality & SPC → Response Surface Analysis**. Set **Response** = `response`, **Factor columns (2–3)** = `A`, `B`. Run.
3. Read the **Response surface ANOVA** table (rows A, B, A:B, `I(A ** 2)` for A², `I(B ** 2)` for B², Residual), the **Model coefficients** table, the stationary-point message, the **Contour** plot and the quadratic R² message.
4. Classify the stationary point from the signs of the A² and B² coefficients and the contour plot (the app does not print the second-derivative matrix; see the check below). Optional: **Desirability Optimisation (several responses)** in the same group handles more than one response.

## What you should see

- ANOVA: **A** F(1,7)=**2236.45, p<.001**; **B** F=**993.98, p<.001**; **A:B** F=**279.60, p<.001**; **A²** F=**893.85, p<.001**; **B²** F=**893.85, p<.001**; residual SS .2253, df 7.
- Coefficients: Intercept **50.0682**; **A +3.0000**, **B +2.0000**, **A:B +1.5000**, **A² −2.03416**, **B² −2.03416**. **Quadratic R² = .999**, n=13.
- Stationary point: **A = 1.063, B = 0.884**, predicted response **52.547**. Both squared coefficients are negative. By hand, the second-derivative matrix [[−4.068, 1.5], [1.5, −4.068]] (twice each squared coefficient on the diagonal, the A:B coefficient off the diagonal) has eigenvalues −2.568 and −5.568, both negative (determinant 14.30 > 0), so the surface is a **maximum**. The point lies inside the CCD region (axial ±1.414).
- Significant interaction + curvature means one-factor-at-a-time misses the combined optimum; confirm by running replicate confirmation runs at the stationary setting and checking constraints/specifications.

## Common pitfalls

- Testing one factor at a time and missing the interaction/curved optimum.
- Classifying the stationary point from linear coefficients or only one squared sign; check the second-derivative matrix (all eigenvalues negative for a maximum) or the contours.
- Extrapolating beyond the experimental region or trusting R²=.999 without confirmation runs and lack-of-fit/residual checks.

## Next steps

- [Factorial design analysis](factorial-design-analysis.md)
- [Measurement systems and DOE](../../course/lab27-msa-and-doe.md)

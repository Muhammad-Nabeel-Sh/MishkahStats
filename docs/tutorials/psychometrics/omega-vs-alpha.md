# McDonald's omega vs Cronbach's alpha

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `big5_personality` ·
> **Manual links:** [Agreement and psychometrics — Reliability](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Estimate McDonald's omega and Cronbach's alpha for the five Extraversion items and explain what omega adds beyond alpha.

## Steps

1. On **Data**, choose **big5_personality** (200 respondents, 25 personality items `Extraversion_1`–`Extraversion_5`, etc., plus `gender`).
2. Open **Analyze → Psychometrics → Reliability → Reliability (omega / alpha)**. Select **Items** = `Extraversion_1`, `Extraversion_2`, `Extraversion_3`, `Extraversion_4`, `Extraversion_5`. Set **Factors** = `1`. Run.
3. Read the **Reliability coefficients** table: McDonald's ω (total), ω (hierarchical), Cronbach's α, standardized α; note n and item count.
4. Optional: select all 25 items and set **Factors** = 5 (or 1) to see how omega changes when multidimensionality is modelled (leave `gender` out).

## What you should see

- Five Extraversion items, n=200: **McDonald's ω (total) = .873**, **ω (hierarchical) = .873** (with one factor it equals total ω), **Cronbach's α = .871**, standardized α = .872.
- Omega is based on a factor model with unequal loadings; alpha assumes tau-equivalence (equal loadings) and is a lower bound when that fails. Here the scale is nearly unidimensional, so omega and alpha are close (.873 vs .871).
- With all 25 Big Five items: Cronbach's α = **.744**, standardized α = .746. With **Factors** = 5, ω (total) = **.889**, far above α because α ignores the five-factor structure, while ω (hierarchical) = **.220**, so little of the total variance is a single general factor. With **Factors** = 1, ω (total) = .753 and ω (hierarchical) = .766 (the engine's one-factor value of ω hierarchical is slightly above ω total here; treat the two as about equal).
- Both coefficients are internal-consistency/reliability estimates, not proof of unidimensionality or validity.

## Common pitfalls

- Saying “alpha > .9 is best”: very high alpha can reflect redundant items; unidimensionality should be checked with factor analysis.
- Treating alpha as a measure of single-factor structure; it can be high with multiple correlated factors.
- Using omega with a misspecified factor count/loading model without checking it converges and fits.

## Next steps

- [Item analysis and removing weak items](item-analysis.md)
- [EFA with parallel analysis](efa-parallel-analysis.md)

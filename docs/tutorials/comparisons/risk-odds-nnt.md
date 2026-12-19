# 2×2 odds ratio, risk ratio and NNT

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Clinical, diagnostic and survival analysis — Epi Calculator](../../manual/14-clinical-and-diagnostic-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Enter the exposure × outcome counts from `clinical_example` into the Study Designs **Epi Calculator → 2x2 table** and interpret OR, RR, risk difference and NNT/NNH.

## Steps

1. On **Data**, choose **clinical_example** and check the crosstab (or run Chi-square 2×2 from the previous tutorial): Exposed — 52 Diseased, 64 Healthy; Unexposed — 19 Diseased, 105 Healthy.
2. Open **Study designs** (in the **Reference** group of the navigation rail), press **Epi Calculator**, then choose **Association** → **2×2 table**.
3. Enter the cells in the calculator's table (rows **Exposed** and **Unexposed**, columns **Outcome +** and **Outcome −**): exposed with outcome `a` = 52, exposed without `b` = 64, unexposed with `c` = 19, unexposed without `d` = 105. Keep **α** at .05 and press **Compute**.
4. Read the **Effect Measures** table: risk (exposed), risk (unexposed), risk difference (RD), relative risk (RR), odds ratio (OR), attributable risk %, population attributable risk and fraction, NNH, Pearson χ² and Fisher's exact p.
5. Cross-check the OR against Fisher's exact output (**4.49**) from the previous tutorial.

## What you should see

- Exposed risk = 52/116 = **44.8%**; unexposed risk = 19/124 = **15.3%**; risk difference ≈ **29.5 percentage points**.
- **Risk ratio ≈ 2.93**; **odds ratio = (52×105)/(64×19) ≈ 4.49** (matches Fisher's exact OR); NNH ≈ **3.4** (about 3–4 exposed people per one extra case; the summary message rounds up to 4) because the outcome is harmful.
- OR exceeds RR when the outcome is common (44.8% in exposed); RR/RD are easier to communicate for risks, while OR is needed for case-control designs/logistic regression.
- The same table also lists attributable risk % (65.8%), the population attributable fraction (.482), Pearson χ² = 25.05 (no continuity correction, so larger than the Yates-corrected 23.65 on the chi-square page) and Fisher's exact p < .001. The 95% CIs are RD [.185, .406], RR [1.85, 4.64] and OR [2.44, 8.27].

## Common pitfalls

- Calling the OR a “risk ratio”: for common outcomes OR exaggerates RR (4.49 vs 2.93).
- Entering row/column totals instead of cell counts, or swapping exposed/unexposed: label the 2×2 orientation explicitly.
- Saying “3.4 people need treatment” for a harmful exposure: it is a number needed to harm (NNH), and counts are rounded up in practice.

## Next steps

- [E-value and unmeasured confounding](../clinical/e-value-confounding.md)
- [Chi-square vs Fisher's exact](chi-square-fisher.md)

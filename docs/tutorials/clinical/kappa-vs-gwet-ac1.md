# Kappa vs Gwet's AC1

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** `psych_diagnoses` ·
> **Manual links:** [Agreement and psychometrics — Kappa and AC1](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compare Cohen's kappa and Gwet's AC1 for two raters on `psych_diagnoses`, and explain why chance correction differs with skewed categories.

## Steps

1. On **Data**, choose **psych_diagnoses** (30 patients × 6 raters; 5 diagnostic categories). Select two raters to compare, for example `rater1` and `rater2`.
2. Open **Analyze → Reliability & Agreement → Agreement → Cohen's Kappa (Agreement Analysis)**. Set **Variable 1 (binary/categorical)** = `rater1`, **Variable 2 (binary/categorical)** = `rater2`. Run. In the **Cohen's Kappa** table read observed agreement pₒ, chance agreement pₑ, κ, SE, 95% CI, z, p and the interpretation; also note PABAK.
3. Open **Analyze → Reliability & Agreement → Agreement → Gwet's AC1** with the same two variables. Run. In the **Gwet's AC1** table read pₒ, pₑ, **AC1**, subjects/categories and the interpretation.
4. Compare the two coefficients and their chance-agreement values. Optional: run the same pair with `rater3` or another rater pair to see how prevalence/skew affects κ vs AC1.

## What you should see

- `rater1` vs `rater2`: observed agreement **pₒ = .733**.
- **Cohen's κ = .651** (SE .0997, 95% CI **.456–.847**, z=7.00, p<.001), interpretation **Substantial Agreement**; PABAK = .667.
- **Gwet's AC1 = .672** (chance agreement pₑ = .1868 vs κ's pₑ = .2356), interpretation **Substantial Agreement**; the message below the table reads “Moderate agreement between raters.” because it uses coarser cut-offs (it says moderate for any AC1 from .4 to .8), so rely on the number and the table's label
- AC1's chance agreement is lower than κ's here, so AC1 (.672) exceeds κ (.651); the difference is small for this pair, but AC1 is less affected by skewed prevalence/marginal distributions (the “kappa paradox”).
- Both coefficients show substantial but imperfect agreement; chance-corrected values should be reported with CIs and the observed agreement table.

## Common pitfalls

- Treating κ and AC1 as interchangeable: they use different chance-agreement models and can disagree, especially when one category dominates.
- Reading the app's interpretation as universal: labels (moderate/substantial/fair) are conventions; report the number and CI.
- Using two-rater κ for >2 raters: use Fleiss' Kappa, Krippendorff's Alpha or Gwet's AC2 (all in the same Agreement group) when appropriate.

## Next steps

- [Bland-Altman and proportional bias](bland-altman-proportional-bias.md)
- [Agreement and reliability](../../course/lab18-agreement-reliability.md)

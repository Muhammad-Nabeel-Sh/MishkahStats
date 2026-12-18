# Chi-square vs Fisher's exact

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Choosing the right analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Test association between `exposure` and `outcome` using the 2×2 chi-square and Fisher's exact test, and compare the results.

## Steps

1. On **Data**, choose **clinical_example** (240 rows, no missing). Open **Analyze → Categorical → Chi-Square Test (2×2)** (or **Chi-Square Test of Independence**).
2. Set **Variable 1** = `exposure`, **Variable 2** = `outcome`. Keep alpha .05. Run.
3. Read the contingency table, χ² with df and p, effect size φ, and the Yates correction footnote.
4. Run **Analyze → Categorical → Fisher's Exact Test** with the same two variables. Read the odds ratio, its 95% CI and the exact p.
5. Compare both p-values and interpret the association.

## What you should see

- Contingency table: Exposed — **52 Diseased, 64 Healthy** (n=116); Unexposed — **19 Diseased, 105 Healthy** (n=124). Disease proportion: 44.8% vs 15.3%.
- Chi-square (2×2, Yates continuity correction): **χ² = 23.65, df = 1, p < .001**, **φ = .314** (moderate association).
- Fisher's exact test: **OR = 4.49**, 95% CI **2.44–8.27**, **p < .001**; exact hypergeometric test.
- Both agree association is significant. Fisher does not rely on large expected counts and reports the exact OR/CI here; the chi-square φ gives effect size on the table.

## Common pitfalls

- Using the chi-square p-value when expected counts are tiny (e.g., <1 or >20% of cells <5): use Fisher/Freeman–Halton exact test.
- Reading φ or Cramér's V as a risk ratio: they measure association strength, not effect on risk.
- Ignoring the orientation of rows/columns when computing an odds ratio: OR is symmetric for 2×2, but risks and their interpretation are not.

## Next steps

- [2×2 odds ratio, risk ratio and NNT](risk-odds-nnt.md)
- [Categorical association and Simpson's paradox](../../course/lab07-categorical-and-simpson.md)

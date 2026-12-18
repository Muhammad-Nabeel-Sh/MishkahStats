# Mann-Whitney U when normality fails

> **Level:** Core · **Time:** 5–10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Choosing the right analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run the Mann–Whitney U test on `mpg` by `am`, report the rank-biserial effect size, and compare its interpretation with the t-test.

## Steps

1. On **Data**, choose **mtcars**. Open **Analyze → Non-parametric → Mann-Whitney U Test**.
2. Set **Test variable** = `mpg`, **Grouping variable** = `am`, alpha .05, set **Alternative** to **Two-tailed**; leave **p-value** on its default, *Exact when n < 50 and no ties (as R)*. The app uses the exact test only when n < 50 and there are no ties; `mpg` has ties, so it falls back to the normal approximation.
3. Run and read **Group Statistics** (group n, mean rank/median) and **Mann-Whitney U Test** (U, p-value, Method, rank-biserial r).
4. Check the interpretation message and, if offered, compare with the independent t-test tutorial.

## What you should see

- Group summaries: `am = 1` n **13**, mean rank **22.77**; `am = 0` n **19**, mean rank **12.21**.
- Mann–Whitney **U = 205.0**, **p = .00187** (Method: *normal approximation (continuity-corrected)*), rank-biserial **r = .660**. The sign is positive because group 1 (`am = 1`) tends to have the higher `mpg`: r = 2·U/(n₁·n₂) − 1 = P(group 1 > group 2) − P(group 1 < group 2), the same as Cliff's δ. By common rules of thumb this is a large effect.
- Message: **“Distributions differ significantly (p < 0.05).”**
- The t-test gave p < .001; both agree here, but Mann–Whitney compares ranks/medians (distributions) and is robust to skew/outliers. Report medians/IQR alongside U/p.

## Common pitfalls

- Interpreting Mann–Whitney as a test of means: it tests stochastic ordering/ranks (medians if distributions have similar shape).
- Using it automatically whenever Shapiro–Wilk rejects in a large sample; inspect distributions/outliers and pre-specify the primary test.
- Reporting only p: include group medians/IQR and the effect size.

## Next steps

- [Correlation: Pearson vs Spearman vs Kendall](correlation-pearson-spearman-kendall.md)
- [Independent t-test vs Welch's](independent-vs-welch-t.md)

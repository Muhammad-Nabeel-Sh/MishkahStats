# What Type I/II/III sums of squares do to your p-value

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** `warpbreaks` ·
> **Manual links:** [Building regression models — Sums of squares](../../manual/11-model-builder.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

See how Type I, II and III sums of squares agree in a balanced factorial design and diverge when cell sizes are unequal.

## Steps

1. On **Data**, choose **warpbreaks** (54 rows; balanced 2×3, 9 per wool × tension cell).
2. Open **Analyze → Association & Regression → Linear Models → Linear Models (ANOVA, ANCOVA, Regression)**. Set **Response (Y)** = `breaks`, **Factors** = `wool`, `tension`, **Model terms** = `wool * tension`. Run with **Sums of squares** = **Type III** (default).
3. Change **Sums of squares** to **Type I** and run; repeat for **Type II**. Compare the model-effect F and p values for `wool`, `tension`, `wool × tension`.
4. To see a difference, make the design unbalanced. Run **Analyze → Data Preparation → Clean & Filter → Filter Cases** with the expression `NOT (wool = 'A' AND tension = 'H') OR breaks = 26`. This keeps all rows except eight of the nine `wool = A, tension = H` rows (46 rows remain). Re-run all three SS types. Filter Cases changes the working dataset, so use the preparation history's undo (or reset to the original) afterwards.

## What you should see

- Balanced `warpbreaks`: Type I, II and III give identical results because all cells have n=9 and factors are orthogonal. (The assumption checks do flag unequal variances across cells, Levene p < .001, which is a separate issue.) F/p: **wool F(1,48) = 3.765, p = .058**; **tension F(2,48) = 8.498, p < .001**; **wool × tension F(2,48) = 4.189, p = .021**. Model R² = .378.
- After removing eight A×H rows (unbalanced, n=46): **wool** Type I F=6.705, p=.013; Type II F=2.821, p=.101; Type III F=1.850, p=.181. Tension and the interaction also change some values (e.g. tension Type I/II p=.004, Type III p=.014), while the interaction stays p=.024.
- With Type I, order in `Model terms` matters (each term tested after earlier ones); Type II tests main effects without interactions but the interaction last; Type III tests each term after all others (with sum-to-zero coding).
- The statistical significance of `wool` changes by SS type and specification — pre-specify the SS type/coding your field expects and report it.

## Common pitfalls

- Assuming Type III is always “correct”: with unbalanced data and strong interactions, Type III can be affected by coding and may test a different hypothesis; Type II often has more power for main effects. Report the choice.
- Assuming **Factor coding in the coefficients table** changes the effect tests: it only changes how the Coefficients table is parameterised; the Type III tests always use sum-to-zero coding. Check which table you are reading.
- Dropping rows to create imbalance and acting surprised by changed p-values; that is the point of the tutorial.

## Next steps

- [Estimated marginal means and interactions](emmeans-interactions.md)
- [Multiple regression and diagnostics](../../course/lab11-multiple-regression.md)

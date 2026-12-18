# Paired t-test vs Wilcoxon signed-rank

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Choosing the right analysis](../../manual/09-choosing-an-analysis.md) · [Data Tables: typed tables](../../manual/12-data-tables.md)

## Goal

Import paired pre/post measurements and compare the paired t-test with the Wilcoxon signed-rank test.

## Steps

1. Create `pair_demo.csv` (comma-separated) and import it on **Data**:

   ```csv
   subject,before,after
   S1,10,11
   S2,12,13
   S3,9,10
   S4,11,13
   S5,13,14
   S6,10,12
   S7,14,15
   S8,12,13
   ```

2. Open **Analyze → Parametric → Paired t-test**. Set **Variable 1** = `before`, **Variable 2** = `after`, **Alternative** = **Two-tailed**, **Alpha** = .05. Run.
3. Read **Paired Samples Statistics** and **Paired Samples Test**: mean difference, SD and SE of differences, t, df, p-value, 95% CI, correlation (r) and Cohen's d (paired).
4. Run **Analyze → Non-parametric → Wilcoxon Signed-Rank Test (paired)** with the same two variables. Read W, z (approx.), p-value, Method and Effect size r.
5. For real repeated-measures data with more than two time points (for example `sleepstudy`), use a mixed model instead; see [Random slopes in Mixed Models](../regression/random-slopes-mixed.md).

## What you should see

- Paired t-test: before mean **11.375**, after mean **12.625**; mean difference (before − after) **−1.25**, SD diff **0.463**, SE 0.164, **t(7) = −7.638, p = .00012**, 95% CI **−1.637 to −0.863**, paired d = **−2.70** (large increase after).
- Wilcoxon signed-rank: **W = 0.0**, z ≈ **−2.52**, p = **.0103** (Method: *normal approximation (continuity-corrected)*), effect size r = .891; message that the paired differences are not centred on zero.
- Both reject no difference; the paired t-test assumes normal differences (with n=8 hard to verify), while Wilcoxon uses ranks/signs and gives a larger p.
- The app's W is the sum of the positive ranks of the differences (before − after). Every difference here is negative (every `after` is larger), so W = 0.

## Common pitfalls

- Entering pre/post as one column with a group variable: paired data need one row per subject with two columns (`before`,`after`).
- Testing `before` and `after` as independent groups: that ignores pairing and loses power.
- Using Wilcoxon automatically for small n without checking differences; report both when assumptions are uncertain.

## Next steps

- [Random slopes in Mixed Models](../regression/random-slopes-mixed.md)
- [Repeated measures and mixed models](../../course/lab14-repeated-measures-mixed-models.md)

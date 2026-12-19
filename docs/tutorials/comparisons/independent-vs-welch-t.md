# Independent t-test vs Welch's

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `mtcars` ·
> **Manual links:** [Choosing the right analysis](../../manual/09-choosing-an-analysis.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Compare Student's and Welch's independent t-tests for `mpg` by transmission (`am`) and decide which to report when variances differ.

## Steps

1. On **Data**, choose **mtcars** (32 rows). Open **Analyze → Parametric → Student's t-test (Independent)**.
2. Set **Test variable** = `mpg`, **Grouping variable** = `am`; leave **Alpha** at .05 and **Alternative** at **Two-tailed**. The app picks the group levels itself and notes that it is comparing `1` with `0`. Run.
3. Read **Group Statistics** and **Test Results**: Student's t, Welch's t, df, p and 95% CIs both appear side by side; read **Effect Size & Assumption Check** (Cohen's d, Hedges' g, Levene's F/p).
4. Open the **Validity & assumptions** panel under the result. It shows an **Unequal variances** caution for these data. Click its **Run welch_ttest** button (or open **Analyze → Parametric → Welch's t-test (Unequal Variances)** yourself) and compare.
5. Report the group means (am=1 manual vs am=0 automatic), mean difference, CI and the test choice.

## What you should see

- Group statistics: `am = 1` n **13**, mean **24.39**, SD **6.17**; `am = 0` n **19**, mean **17.15**, SD **3.83**.
- Difference (group 1 − group 0): **7.245**, SE 1.764.
- Student's t = **4.106**, df **30**, p = **.000285** (< .001), 95% CI **3.64–10.85**.
- Welch's t = **3.767**, df **18.33**, p = **.00137**, 95% CI **3.21–11.28**.
- Cohen's d = **1.478** (large), Hedges' g = 1.441; Levene's F = **5.921, p = .021** (mean-centred), so equal variances are questionable. The **Validity & assumptions** panel raises an **Unequal variances** caution and offers Welch's, which is the safer default anyway. The caution's check is the median-centred Brown–Forsythe version of Levene's test and gives p ≈ .050, so its number differs slightly from the table's mean-centred Levene.
- Both tests agree on a significant difference; Welch's CI is wider because it accounts for unequal variances/smaller effective df.

## Common pitfalls

- Choosing Student's vs Welch's by Levene's p-value only: many statisticians recommend Welch's by default (the app shows both and explains the Type I error issue).
- Reporting the group order backwards: difference is group 1 (`am=1`) minus group 0 (`am=0`).
- Calling the difference “automatic vs manual” causally: `am` was not randomly assigned.

## Next steps

- [Mann-Whitney U when normality fails](mann-whitney.md)
- [Comparing two groups](../../course/lab1-comparing-groups.md)

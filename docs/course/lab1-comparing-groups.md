# Lab 1: comparing two groups

**Goals.** Choose between Student's and Welch's t test; read a confidence interval and an effect size; check
assumptions without over-reacting to them.

**Data.** `mtcars` (bundled): fuel economy (`mpg`) of 32 cars by transmission (`am`: 0 automatic, 1 manual).

1. On the Data page, open `mtcars`. In Analyze, run **Independent t-test** with `mpg` as the outcome and `am`
   as the group.
2. Read *Group Statistics*: which transmission has the higher mean mpg, and by how much?
3. The output shows Student's and Welch's tests side by side. Which would you report, and why?
4. Read the effect size. Is the difference large?
5. Tick **Bayesian** and run again. What does BF₁₀ add to the p value?

**Questions for discussion.** The cars were not randomised to their transmission. What could explain the
difference other than the transmission itself? (Lab 2 returns to this.)

**Answers.** Means 17.15 (automatic) and 24.39 (manual). Welch: t = 3.77, df = 18.3, p = 0.0014. Welch is
the safer default: it does not assume equal variances and costs almost nothing when they are equal. Heavier,
more powerful cars tend to be automatics, so weight confounds the comparison.

# Lab 1: comparing two groups

**Goals.** Choose between Student's and Welch's t test; read a confidence interval and an effect size; check
assumptions without over-reacting to them.

**Data.** `mtcars` (bundled): fuel economy (`mpg`) of 32 cars by transmission (`am`: 0 automatic, 1 manual).

1. On the Data page, open `mtcars`. In Analyze, run **Student's t-test (Independent)** with `mpg` as the *Test variable*
   and `am` as the *Grouping variable*.
2. Read the *Group Statistics* table: which transmission has the higher mean mpg, and by how much?
3. The *Test Results* table shows Student's and Welch's tests side by side. Which would you report, and why?
4. Read *Effect Size & Assumption Check*: Cohen's d and Levene's test. Is the difference large?
5. Tick **Bayesian: add Bayes factors** and run again. What does BF₁₀ add to the p value?

**Questions for discussion.** The cars were not randomised to their transmission. What could explain the
difference other than the transmission itself? (Lab 2 returns to this.)

**Answers.** Means 17.15 (automatic, n = 19) and 24.39 (manual, n = 13); the difference (manual minus
automatic) is 7.24 mpg. Welch: t = 3.77, df = 18.3, p = 0.0014, 95% CI 3.21 to 11.28. Student: t = 4.11,
df = 30, p = 0.0003. Cohen's d = 1.48 (large). Levene's test gives F = 5.92, p = 0.021: the spreads differ
(SD 3.83 against 6.17). Welch is the safer default: it does not assume equal variances and costs almost
nothing when they are equal. The result also carries an
"Unequal variances" caution in the *Validity & assumptions* panel (variance ratio about 2.6), which points to Welch's test. BF₁₀ is about 87, very strong evidence for a difference; it adds how strongly
the data favour an effect, not just whether p crosses 0.05.
For the discussion: heavier, more powerful cars tend to be automatics, so weight confounds the comparison.

# Lab 7: Categorical association and Simpson's paradox

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `ucb_admissions` ·
> **Prerequisites:** none
> **Manual links:** [Choosing the right analysis](../manual/09-choosing-an-analysis.md) ·
> [Common study workflows](../manual/22-common-workflows.md)

## Learning goals

By the end of this lab, students should be able to:

- use **Weight Cases** correctly on frequency-count data;
- run and interpret a chi-square test of independence with Cramér's V;
- use **Select Cases** to study a subgroup and compare conditional
  relationships;
- explain **Simpson's paradox** and why aggregated tables can mislead.

## Before you start

On **Data**, choose **UC Berkeley admissions 1973 (counts)**
(`ucb_admissions`). This dataset has 24 rows: one row per `dept` (A–F), `gender`
(Female/Male) and `admit` (Admitted/Rejected), with the number of applicants
in `count`. Each row is a count, **not one person**.

## Part 1 — Weight the counts and read the overall table

1. Because each row represents `count` applicants, open **Analyze → Data
   Preparation → Weight Cases**, select `count` as the weight variable and
   apply. Confirm the message that each case now counts as many times as its
   weight. (You can verify Weight Cases is on because results show weighted
   cases; each analysis records it.)
2. Open **Analyze → Categorical → Chi-Square Test of Independence**. Set
   **Variable 1** to `gender` and **Variable 2** to `admit`. Run it.
3. Read the contingency table, the chi-square result and the effect size. Also
   calculate (or note) the admission rate for each gender from the table:
   admitted / (admitted + rejected) per gender, separately for Female and
   Male.

**Questions.**

- How many weighted cases does the chi-square result report? How many rows
  were weighted?
- Give the 2×2 counts and compute the overall admission percentage for women
  and for men (1 decimal place).
- Report χ², df, p and Cramér's V. Is the association statistically
  significant? Is it strong or weak by Cramér's V?
- What would happen to the chi-square p-value if you had not applied Weight
  Cases? (Reason about sample size, not an exact number.)

## Part 2 — Condition on department

1. With Weight Cases still on, open **Analyze → Data Preparation → Select
   Cases** and set the condition `dept = 'A'`. Apply it.
2. Re-run **Chi-Square Test of Independence** with `gender` and `admit` (or
   simply read the updated weighted contingency table). Record the admission
   percentages for Female and Male in department A.
3. Change the condition to `dept = 'B'` and repeat; optionally check `dept =
   'F'` (the most competitive department).
4. Turn **Select Cases** off (run it again with an empty condition), and turn
   **Weight Cases** off (run Weight Cases with no variable selected). Both
   off messages should confirm all cases/unweighted use is restored.

**Questions.**

- In department A, what percentage of women and men were admitted? Which
  group has the higher admission rate there?
- What about department F? Give the approximate rates for women and men.
- Compare the overall direction (Part 1) with the within-department
  directions. What explains the reversal?
- Why is it misleading to say "the overall table shows women were admitted at
  a lower rate, therefore departments discriminated against women" without
  examining department?

## Part 3 — From counts to reports

1. With Weight Cases still on (turn it off afterwards), run **Tabulation →
   Cross-Tabulation → 2×2 Table** with `gender` as the row variable and
   `admit` as the column variable, or **Analyze → Explore & Describe →
   Crosstabulation**. Inspect the counts, the row/column percentages
   (Crosstabulation) and the chi-square output (2×2 Table). Compare the
   percentages to your hand calculations.
2. If you want a formatted table in the **Report**, add the crosstab to the
   report (**Add to report**), then remove it from the report if you do not
   need it.
3. Make sure Weight Cases is off before the next lab.

## Discussion questions

- This is the classic Berkeley admissions dataset (Bickel, Hammel & O'Connell,
  1975). What is the lurking variable, and how could you decide whether the
  within-department comparison or the overall comparison answers the policy
  question?
- Identify one situation in clinical research where an aggregated 2×2 table
  could show Simpson's paradox (for example treatment, centre or severity).
- Which is more relevant for causal claims: statistical significance of the
  weighted chi-square or the study design and confounding control? Explain.

## Instructor notes and answers

**Answers.**

- `ucb_admissions` has **24 rows**; with Weight Cases by `count`, the weighted
  dataset has **4,526 weighted cases**.
- Overall counts: Female **557 admitted, 1,278 rejected** (557/1,835 =
  **30.4% admitted**); Male **1,198 admitted, 1,493 rejected** (1,198/2,691 =
  **44.5% admitted**).
- Chi-square (weighted, 2×2): **χ² = 92.21, df = 1, p < .001**, **Cramér's V
  = 0.143**. The association is statistically significant but the effect size
  is small; do not confuse a tiny p-value (large N) with a strong
  association.
- Without Weight Cases, the test treats 24 group cells as 24 observations and
  the effective sample size is wrong (p-values not meaningful for the
  applicant-level question).
- Department A: Female **82.4%** admitted (89/108) vs Male **62.1%**
  (512/825) — women higher. Department F: Female **7.0%** (24/341) vs Male
  **5.9%** (22/373). Across departments, women were admitted at higher rates
  in A, B, D and F and slightly lower in C and E, yet their overall rate is
  lower.
- Explanation: women applied disproportionately to more competitive
  departments with low admission rates; the aggregate comparison confounds
  gender with department competitiveness (Simpson's paradox).
- Tabulation crosstab consistent; weight setting is noted on results.

**Teaching notes.** Students often forget to turn Weight Cases on or off;
check this before letting them proceed to later labs. Emphasise that counts
in `count` are large; p-values depend on weighted N. Use the department
condition via Select Cases to avoid the temptation to sum cells by hand and
skip the app. Mention that `Select Cases` stores a condition; when students
change it, rerun the analysis.

**Extension.** Ask students to repeat with unweighted `count` (to see how
results differ) or to compute odds ratios for each department using **Study
Designs → Epi Calculator** and interpret. Then reset all settings to off.

**Checklist for marking.**

- [ ] Weight Cases applied correctly (4,526 weighted cases).
- [ ] Overall 2×2 counts, percentages, χ², df, p and Cramér's V correct.
- [ ] Department A/B/F rates correct and contrasted with overall.
- [ ] Simpson's paradox explained via department mix; settings cleared.

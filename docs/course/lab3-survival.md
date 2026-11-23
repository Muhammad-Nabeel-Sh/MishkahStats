# Lab 3: survival analysis

**Goals.** Understand censoring; read a Kaplan–Meier curve and a median survival; interpret a hazard ratio
and check proportional hazards.

**Data.** `lung` (bundled; North Central Cancer Treatment Group): `time` in days, `status` (2 = died,
1 = censored), `sex` (1 male, 2 female).

1. Run **Survival Models** with `time`, `status` (event value 2) and `sex` as a factor.
2. Read the Kaplan–Meier medians by sex. Why is a median better than a mean here?
3. Read the hazard ratio for women versus men, with its CI.
4. Look at the proportional-hazards check. Is one hazard ratio a fair summary?
5. Ask for **adjusted survival curves** by sex with `age` added as a covariate. How do they differ from the
   Kaplan–Meier curves?

**Answers.** Median survival 270 days for men and 426 for women. Censored patients' times are lower bounds,
so a mean would be biased low; the median uses them correctly. Hazard ratio for women 0.59 (95% CI 0.42 to
0.82, Efron ties): at any time, women's death rate is about 40% lower. The Schoenfeld test for sex gives
p = 0.09: not significant at 5%, but borderline, so look at the curves before trusting one hazard ratio for the
whole follow-up. Adjusted for age, the standardised survival at 270 days is 0.51 for men and 0.67 for women
(0.30 and 0.49 at 426 days): close to the Kaplan–Meier picture, because age is similar in the two sexes.

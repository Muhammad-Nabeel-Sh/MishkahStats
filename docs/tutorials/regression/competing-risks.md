# Competing risks

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `competing_risks` ·
> **Manual links:** [Clinical, diagnostic and survival analysis — Competing risks](../../manual/14-clinical-and-diagnostic-analysis.md) · [Choosing the right analysis](../../manual/09-choosing-an-analysis.md)

## Goal

Estimate cumulative incidence for two competing events by treatment arm, read Gray's test, and explain why treating a competing event as censoring biases naïve Kaplan–Meier risk.

## Steps

1. On **Data**, choose **competing_risks** (400 subjects; `status` 0=censored, 1=event of interest, 2=competing event; 127/165/108; `trt` A=215, B=185).
2. Open **Analyze → Advanced / Specialized → Survival Analysis → Competing Risks: Cumulative Incidence and Gray's Test** (or type “Competing Risks” in the Analyze search box).
3. Set **Time** = `time`, **Event type (0 = censored, 1, 2, …)** = `status`, **Group (optional, for Gray's test)** = `trt`. Run.
4. Read the **Cumulative incidence at selected times** table (the app reports three times, the quartiles of the event times: 3.4, 8.1 and 17.0). Use the last time, 17.0, for event 1 and event 2 by group, then read the **Gray's test (equality of cumulative incidence across groups)** table for each event type.
5. Optional: run **Fine-Gray Competing-Risks Regression** and **Cause-Specific Hazard Model** with **Time** = `time`, **Event type** = `status`, **Predictors** = `trt`, `age` and **Cause of interest** = 1 to compare coefficients. Both are listed under **Survival Analysis** too.

## What you should see

- At time **17.0** (the last of the three reported times):
  - Event 1: **A 0.341 (95% CI 0.272–0.412)**, **B 0.395 (0.316–0.472)**.
  - Event 2: **A 0.270 (0.206–0.338)**, **B 0.214 (0.152–0.283)**.
  - Sums ≈ 0.611 (A) and 0.609 (B), ≤1; the rest is event-free/censored at that time.
- Gray's tests: event 1 **χ²(1)=3.104, p=.078**; event 2 **χ²(1)=3.529, p=.060** — no statistically significant group difference at .05 (the app's message says Gray's test finds no difference between groups); do not read that as equivalence.
- Optional Fine-Gray (cause 1): trtB estimate **.2728** (SE .1539, p=.076), age −.0044 (p=.468); cause-specific model trtB .1791 (SE .1587, p=.259). Neither significant; they estimate different hazards (subdistribution vs cause-specific).
- Naïve Kaplan–Meier censoring event 2 would treat competing events as non-informative censoring and can overestimate event-1 incidence.

## Common pitfalls

- Censoring the competing event in standard KM/Cox and interpreting the cumulative risk as if the competing event could not occur.
- Summing cumulative incidences to 1: they sum to ≤1 at any time because some subjects remain event-free.
- Saying “no difference” from p=.06/.08: report estimates, CIs and limited evidence.

## Next steps

- [Cox regression + proportional hazards](cox-ph.md)
- [Competing risks and survival extensions](../../course/lab16-competing-risks.md)

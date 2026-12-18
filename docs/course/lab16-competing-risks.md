# Lab 16: Competing risks and survival extensions

> **Level:** Advanced · **Time:** 60–75 min · **Datasets:** `competing_risks` ·
> **Prerequisites:** Lab 3 recommended
> **Manual links:** [Clinical, diagnostic and survival analysis](../manual/14-clinical-and-diagnostic-analysis.md) ·
> [Choosing the right analysis](../manual/09-choosing-an-analysis.md)

## Learning goals

By the end of this lab, students should be able to:

- explain why a competing event changes how survival/risk is estimated;
- run and read **Competing Risks: Cumulative Incidence and Gray's Test**;
- distinguish cumulative incidence from a naïve Kaplan–Meier event
  probability;
- optionally interpret Fine-Gray subdistribution hazard and cause-specific
  Cox models.

## Before you start

On **Data**, choose the synthetic **Competing Risks** dataset
(`competing_risks`: 400 subjects, variables `id`, `time`, `status` where
**0 = censored, 1 = event of interest, 2 = competing event**, plus `age`,
`sex`, `trt`). Research question: **do event risks differ between treatment
groups after allowing for the competing event?**

## Part 1 — Understand the event coding

1. On **Data → Data View**, press **Summary** for `status` and inspect the
   categories/counts. (Status is numeric: 0/1/2.)
2. Run **Analyze → Explore & Describe → Frequencies** for `status` and `trt`
   (or use Summary) to record counts.
3. Check the data: how many subjects are censored, have event 1, or have the
   competing event 2? How many in each treatment arm?

**Questions.**

- Give the counts for status 0, 1 and 2 and for each treatment arm.
- Why is classifying status 2 as "censored" in a standard Kaplan–Meier
  analysis problematic? What assumption does that require?
- What does the competing event mean for the maximum possible probability of
  event 1 (hint: the cumulative incidences of event 1 and event 2 sum to at
  most 1)?

## Part 2 — Cumulative incidence and Gray's test

1. Open **Analyze → Advanced / Specialized** (or search) and choose
   **Competing Risks: Cumulative Incidence and Gray's Test**.
2. Set **Time** = `time`, **Event type** = `status`, **Group** = `trt`. Run.
3. Read the **Cumulative incidence at selected times** table: for each group
   (A/B) and event type (1/2) at three time points. Also read **Gray's test**
   for each event type.
4. On **Graph Builder**, try **Cumulative Incidence Plot** (or use the
   result's figure if available): Time = `time`, Event type = `status`,
   Group by = `trt`. Compare the curves for event 1 and event 2.

**Questions.**

- At the latest selected time (time 17.0), what is the cumulative incidence
  of event 1 in each arm? Give the estimates and 95% CIs.
- What are the corresponding cumulative incidences of event 2? Check that
  event 1 + event 2 ≤ 1 in each arm at that time.
- Report Gray's test χ², df and p for event 1 and event 2. Is there evidence
  of a difference between groups at α = 0.05? How would you phrase this
  without claiming the arms are equivalent?

## Part 3 — Optional extension: regression models

1. Search **Fine-Gray Competing-Risks Regression** (`r_finegray`), set Time =
   `time`, Event type = `status`, Predictors = `trt`, `age`, Cause = 1. Run.
   Read the coefficient table: which treatment/age terms are associated with
   the subdistribution hazard for event 1?
2. Run **Cause-Specific Hazard Model** with the same roles/options and
   compare the treatment estimates.
3. Discuss why a Fine-Gray coefficient and a cause-specific hazard
   coefficient answer different questions (subdistribution hazard vs cause-
   specific hazard) and can differ in size/significance.

**Questions (if you run the extension).**

- Report the treatment B, SE and p for the Fine-Gray model and for the
  cause-specific model, and calculate HR = exp(B) yourself (the table shows
  B and its 95% CI, not the HR). Are they statistically significant at .05?
- Why is the Fine-Gray subdistribution hazard not the same as a cause-
  specific hazard?

## Discussion questions

- In transplant studies, death is a competing event for transplant. Why might
  a cause-specific hazard model and a Fine-Gray model both be reported?
- What is the interpretation of the cumulative incidence at a given time, and
  how does it differ from a "1 − Kaplan–Meier" event probability?
- If everyone had complete follow-up until the event or competing event, would
  competing risks still matter for risk estimation? Why?

## Instructor notes and answers

**Answers.**

- Dataset: **400 rows**, variables `id`, `time`, `status`, `age`, `sex`,
  `trt`; status counts **0 (censored) = 127, 1 = 165, 2 = 108**; treatment
  groups **A = 215, B = 185**. (Age is continuous; sex M/F.)
- Competing Risks on time/status/group=trt (`r_competing_risks`; Aalen–Johansen
  cumulative incidence and Gray's test):
  - The table shows three times (the quartiles of the event times: 3.4, 8.1
    and 17.0). At the latest, **17.0**:
    - Event **1**: **A 0.341** (95% CI 0.272–0.412); **B 0.395** (0.316–0.472).
    - Event **2**: **A 0.270** (0.206–0.338); **B 0.214** (0.152–0.283).
    - Sums: A ≈ 0.611, B ≈ 0.609 (≤ 1; remaining probability is event-free/
      censored at that time).
  - Gray's tests: event type 1 **χ²(1) = 3.104, p = .078**; event type 2
    **χ²(1) = 3.529, p = .060**. Neither is significant at .05; the app
    reports "Gray's test finds no difference between groups (α = 0.05)." Phrase as "no
    statistically significant difference was detected", not proof of no
    difference. Estimated incidence of event 1 is somewhat higher in B at
    time 17, and event 2 higher in A, but uncertainty is large.
  - Earlier table values (the time unit is not specified in the dataset): time 3.4 event1 A .107 B .133; time 8.1 A .209 B
    .261; event2 time3.4 A .069 B .061; time8.1 A .150 B .138.
- Optional regression (cause 1, predictors trt + age):
  - **Fine-Gray:** `trtB` B = **0.2728** (SE 0.1539, p = .076), HR ≈
    exp(0.2728) ≈ 1.31 (CI from coefficient CI −0.0290 to 0.5745 → HR CI
    ~0.97 to 1.78); `age` B = −0.0044 (SE .0061, p = .468).
  - **Cause-specific:** `trtB` B = **0.1791** (SE .1587, p = .259), HR ≈
    exp(0.1791) ≈ 1.20 (CI −0.1319 to 0.4901 → HR CI ~0.88 to 1.63); `age`
    B = −0.0045 (SE .0065, p = .487). Neither model shows significant group
    or age associations at .05.
  - Fine-Gray models the **subdistribution hazard** (risk of event 1 while
    keeping subjects who had a competing event in the risk set via inverse
    probability censoring weights), directly linked to cumulative incidence;
    cause-specific Cox models the **instantaneous hazard among those still
    event-free** (censoring competing events). They answer different clinical
    questions and need not agree.
- Naïve Kaplan–Meier treating competing events as censored estimates event-1
  risk in a hypothetical world where competing events never happen; because
  censoring is informative (competing event changes future risk), it can
  overestimate cumulative incidence of event 1. Aalen–Johansen cumulative
  incidence properly accounts for competing risks and event-type probabilities
  sum to ≤ 1.
- With complete follow-up and no censoring, competing events still define
  mutually exclusive outcomes; the cumulative incidence of each event is
  simply its observed proportion, but the need to model event types remains.

**Teaching notes.** Check that students read the status coding: 0 censored,
1 event of interest, 2 competing. In the dialogue for Competing Risks there
are no extra options. The synthetic data generator gives 400 subjects and
event times; results are deterministic under the app. This lab pairs well
with Lab 3 (Kaplan–Meier/Cox) — ask students to redo a standard KM treating
status=2 as censored only in discussion (not needed in software) and explain
the bias.

**Extension.** Ask students to run `r_competing_risks` without a group (empty
Group) to see overall cumulative incidence; or run Fine-Gray vs cause-specific
with `age` and `trt` and compare. Or use the `pbc` dataset (Mayo PBC trial;
status 0/1/2) for a real-data discussion if available.

**Checklist for marking.**

- [ ] Status counts and group counts correct; explains competing event vs
      censoring.
- [ ] Cumulative incidence estimates/CIs at ~17 correct for both events and
      arms; sum ≤ 1 noted.
- [ ] Gray's tests χ²/df/p reported and interpreted without overclaiming.
- [ ] Optional regression distinguishes subdistribution vs cause-specific
      hazards.

# Lab 21: Meta-analysis from question to forest plot

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `bcg_meta` ·
> **Prerequisites:** Labs 5 and 11 recommended
> **Manual links:** [Meta-analysis in depth](../manual/18-meta-analysis-in-depth.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- enter a binary-outcome meta-analysis from events and group totals and read
  the forest plot and pooled odds ratio;
- quantify and interpret heterogeneity (Q, I², τ²);
- run publication-bias and sensitivity analyses;
- explain a meta-regression by study-level latitude and the limits of
  study-level explanations.

## Before you start

Open **Meta-Analysis** in the **Calculators** group of the navigation rail.
You will use the built-in **BCG vaccine** example: 13 trials of BCG
vaccination and tuberculosis, with events/non-events by arm and a study-level
`latitude`. Confirm the R runtime chip says R is ready (if not, see the
banner/remediation).

## Part 1 — Pool the studies

1. Press **Load example (BCG)**. This fills the study table with the 13
   trials using the **Events + total (two groups)** input mode and **OR**
   effect measure.
2. Keep **Analysis** = **Pooled effect + forest plot**, **Model** = **Random
   effects**, **Estimator** = **REML**, **Confidence level** = 95% and leave
   **Knapp–Hartung** unchecked for now. Press **Run analysis**.
3. Read the result: forest plot, pooled effect table, heterogeneity and
   weights. Record the pooled odds ratio, 95% CI, k and p.

**Questions.**

- How many studies are pooled? Report the pooled odds ratio, its 95% CI and
  p-value. Does BCG vaccination look protective overall?
- How does each study's weight relate to its precision (CI width)? Which
  studies appear most precise?
- Did the example load 13 rows? (Check the 13 labels; this is the standard
  BCG meta-analysis dataset, and each label is the study name followed by
  its year.)

## Part 2 — Heterogeneity

1. Set **Analysis** = **Heterogeneity** and run. (Or read the heterogeneity
   block/forest result from Part 1.)
2. Record Q with df and p, I², τ² and H².

**Questions.**

- Report Q(df), p, I² and τ². What does I² ≈ 92% mean in plain language?
- Would you consider a fixed-effect pooled estimate appropriate here? Why
  does the random-effects model change the interpretation?
- Compare τ² = .338 with the log-OR scale: what does it mean that study
  effects vary beyond chance?

## Part 3 — Publication bias and sensitivity

1. Set **Analysis** = **Publication bias (funnel / Egger / Begg / trim-fill)**;
   keep Random effects/REML. Run. Record Egger p, Begg p, trim-and-fill
   number of imputed studies and pooled estimate.
2. Set **Analysis** = **Sensitivity (leave-one-out, cumulative)**; run. The
   result is two figures (no table): hover over each point of the
   **Leave-one-out** figure to read the pooled OR when that study is omitted.
   Record the range of leave-one-out pooled ORs and which study's omission
   changes the result most.
3. Remove the `TPT Madras` row (the large trial near OR = 1; the Remove study
   button at the end of its row), set **Analysis** back to **Pooled effect +
   forest plot** and run again. How do the pooled OR and the heterogeneity
   move? Does the overall conclusion change? (Press **Load example (BCG)**
   again afterwards to restore all 13 rows.)

**Questions.**

- Report Egger's test result, Begg's test result and trim-and-fill results.
  Is there evidence of small-study effects/publication bias? What are the
  limitations of these tests with 13 studies?
- Report the leave-one-out range of pooled ORs and whether every estimate
  remains below 1. Which study has the largest influence on the pooled OR
  and heterogeneity?
- Would you describe the overall evidence as consistent? Explain using I²
  and the forest plot.

## Part 4 — Meta-regression on latitude

1. In the **Extra columns** box enter `latitude`, then fill the added
   `latitude` column for the 13 loaded studies in order (copy the values from
   the list below).

   | Study (year) | Latitude | | Study (year) | Latitude |
   |---|---|---|---|---|
   | Aronson (1948) | 44 | | Coetzee & Berjak (1968) | 27 |
   | Ferguson & Simes (1949) | 55 | | Rosenthal et al (1961) | 42 |
   | Rosenthal et al (1960) | 42 | | Comstock et al (1974) | 18 |
   | Hart & Sutherland (1977) | 52 | | Comstock & Webster (1969) | 33 |
   | Frimodt-Moller et al (1973) | 13 | | Comstock et al (1976) | 33 |
   | Stein & Aronson (1953) | 44 | | | |
   | Vandiviere et al (1973) | 19 | | | |
   | TPT Madras (1980) | 13 | | | |

2. Set **Analysis** = **Meta-regression**. Run. Read the coefficient table
   for the intercept and `latitude`, plus the test of moderators (QM), R²
   and residual τ².

**Questions.**

- Report latitude's coefficient, SE, p and the moderator test QM(df), p. Is
  latitude associated with the log odds ratio?
- On the odds-ratio scale, by what factor does the pooled odds ratio change
  per 10° increase in latitude? (exp(10 × coefficient).)
- Report R² and residual τ². How much of the between-study heterogeneity is
  explained by latitude?
- Why must you be careful interpreting a study-level (aggregate) latitude
  association as an individual-level effect or a causal effect?

## Discussion questions

- Write a short results paragraph (3–4 sentences) covering pooled effect,
  heterogeneity, publication bias and the latitude meta-regression.
- If a reviewer asks for **Knapp–Hartung** adjustment, what does it change
  conceptually (hint: uncertainty in the heterogeneity estimate)? Would you
  expect the CI to widen or narrow?
- The BCG example is old and well known. What would you need to update this
  meta-analysis to today's standard (search, eligibility, risk of bias,
  GRADE, protocol)?

## Instructor notes and answers

**Answers.**

- **Pooled effect** (`Load example (BCG)`, random effects, REML, OR):
  **k = 13**; pooled **OR = 0.475** (95% CI **0.330 to 0.683**),
  z = −4.006, **p < .001**; **prediction interval 0.144 to 1.570** (the
  Overall effect table). Odds of TB are about 52% lower in the vaccinated
  group overall. Remember random-effects estimates are computed on the log scale then
  back-transformed; per-study first rows display ORs (Aronson 0.391, CI
  0.121–1.262; etc.).
- **Heterogeneity:** **Q(12) = 163.16, p < .001**; **I² = 92.1%**; **τ² =
  0.3378** (τ = .581 on log-OR scale); H² = 12.61. Very high heterogeneity;
  fixed effect is not appropriate for a single common effect; random-effects
  model is reasonable but heterogeneity should be investigated/interpreted.
- **Publication bias:** Egger intercept **−0.157**, z = −1.507, **p = .160**;
  Begg τ = .0256, **p = .952**; trim-and-fill **k0 = 0** imputed studies
  (the table shows **Adjusted Odds ratio 0.475**, 95% CI 0.330 to 0.683,
  unchanged). No statistical evidence of
  small-study effects in these 13 studies; tests have low power and asymmetry
  can have other causes; inspect funnel plot.
- **Sensitivity (leave-one-out):** display pooled OR ranges from **0.437**
  to **0.515**; all remain well below 1 (all p < .001). Omitting **TPT
  Madras** (a very large trial with OR ≈ 1.01) gives the lowest pooled OR,
  **.437** (CI .303 to .629); omitting Hart & Sutherland gives the highest,
  .515. Re-running the pooled analysis without TPT Madras (step 3) gives
  Q(11) = 72.72 (down from 163.17), I² = 86.8% and τ² = 0.2942, so
  heterogeneity falls a lot but remains high; the conclusion is unchanged.
  The leave-one-out figure itself shows only the pooled OR and its CI, not
  Q.
- **Meta-regression on latitude:** intercept **0.301** (SE .2146, p = .161);
  latitude **B = −0.03153** (SE .00628), z = −5.024, **p < .001**; **QM(1) =
  25.24, p < .001**; **R² = 85.06%** of between-study variance explained;
  residual **τ² = 0.0504** (down from .3378). Each 1° higher latitude is
  associated with a lower log OR (more protective); per 10° OR multiplier =
  exp(−0.3153) ≈ **0.73** (27% lower odds ratio). Latitude is study-level and
  observational (ecological); it may proxy for other differences (era,
  strain, setting, trial conduct), so this is hypothesis-generating, not
  individual-level or causal proof.
- Knapp–Hartung uses a t distribution (df = k − 1 for the pooled effect) and
  accounts for uncertainty in τ²; it typically widens CIs (especially with
  few studies or high heterogeneity) and may reduce significance. Ticked here,
  the pooled OR stays 0.475 but its 95% CI widens from 0.330-0.683 to
  0.316-0.713 and p rises to .0018.

**Teaching notes.** Make students read the forest plot and weights before
the numbers; show how `Load example (BCG)` is a great reproducible teaching
dataset. `Load example` labels include study and year so students can match
the latitude table. The extra-columns mechanism: typing `latitude` creates a
new column; values must be filled before switching Analysis to Meta-regression
(or reload example and refill). Be careful with comma-separated number entry:
use plain decimals. The CI scale is OR; coefficients in meta-regression are
log odds ratios.

**Extension.** Add a second extra column `group` and set it to the allocation
group (random/alternate/systematic) for a subgroup analysis (QM ≈ 1.65,
df 2, p ≈ .439 under the random-effects model), or use **Knapp–Hartung** to
see the CI widen. Use **Copy reproducible R script** (above the results) to inspect
the metafor code.

**Checklist for marking.**

- [ ] Correct pooled OR/CI/k/p and forest plot reading.
- [ ] Q/df/p, I², τ² and random-effects interpretation correct.
- [ ] Egger/Begg/trim-fill and leave-one-out sensitivity values reported and
      interpreted.
- [ ] Meta-regression coefficients, QM, R², residual τ² and ecological/ratio
      interpretation correct.

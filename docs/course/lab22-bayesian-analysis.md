# Lab 22: Bayesian thinking and Bayes factors

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `mtcars`, `warpbreaks` ·
> **Prerequisites:** Labs 8 and 11 recommended
> **Manual links:** [Bayesian analysis](../manual/27-bayesian-analysis.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- interpret a Bayes factor as relative support for H₁ versus H₀;
- use the Bayesian checkbox on a classical test and read the added block;
- run dedicated Bayesian ANOVA, correlation and linear regression analyses;
- read posterior summaries and 95% credible intervals;
- explain why a Bayes factor depends on the model and prior and how it differs
  from a p-value.

## Before you start

Familiarise yourself with **mtcars** (`mpg`, `am`, `wt`, `hp`) and
**warpbreaks** (`breaks`, `wool`, `tension`). The Bayesian analyses use the
bundled R runtime and BayesFactor. Notes:

- A Bayes factor **BF₁₀** > 1 favours H₁; < 1 favours H₀. **BF₀₁** is its
  reciprocal.
- In the app, the evidence label uses Jeffreys' thresholds: 3–10 moderate,
  10–30 strong, 30–100 very strong, ≥ 100 extreme evidence (with analogous
  labels for H₀ via BF₀₁).
- Credible intervals have the direct interpretation: given model, prior and
  data, there is a 95% posterior probability the parameter is in the
  interval.

## Part 1 — Add a Bayes factor to a classical t-test

1. On **Data**, choose `mtcars`. Run **Analyze → Parametric → Student's
   t-test (Independent)** with Test variable `mpg`, Grouping variable `am`.
2. Before running, tick **Bayesian: add Bayes factors (JZS default priors)**.
   Run.
3. Read both the classical result (group means, Student's/Welch's tests,
   Cohen's d) and the new **Bayesian analysis** block/tables: BF₁₀, BF₀₁,
   evidence label, method, prior scale (0.707) and posterior summary.
   (Ignore/note the default `am` auto-selected group order.)

**Questions.**

- Report the classical mean difference and t-test p-value. Is the
  equal-variance assumption supported? (Recall Levene from Lab 1.)
- Report BF₁₀ and BF₀₁ for the Bayesian block (these are exact and
  repeat every run; the posterior summary below them comes from sampling and
  changes slightly from run to run, so expect small differences in the second
  or third digit). What does BF₁₀ = 86.6 mean in
  words? What is the Jeffreys evidence label?
- What are the posterior median and 95% credible interval for the
  standardized effect `delta` (and for the mean difference beta)? How do you
  interpret the credible interval in Bayesian terms?
- Can a Bayes factor below 1 support the null hypothesis? Why or why not?

## Part 2 — Dedicated Bayesian analyses

### A. Bayesian ANOVA on `warpbreaks`

1. On **Data**, choose `warpbreaks`. Open **Analyze → Bayesian → Bayesian ANOVA** (or
   search "Bayesian ANOVA"): Outcome = `breaks`, Grouping
   variable = `tension`. Leave **Posterior draws** = 10000. Run.
2. Record BF₁₀, BF₀₁, evidence label, n, method and the posterior summary for
   `mu` and tension effects.

**Questions.**

- Report BF₁₀, BF₀₁, n and the evidence label for the effect of `tension` on
  `breaks`.
- Compare the posterior estimates for tension-H, tension-L and tension-M
  (medians and 95% credible intervals) with the group means from Lab 9's
  cell table. Which tension contrasts have credible intervals excluding 0?
- What evidence does BF₁₀ provide that ANOVA's p-value does not?

### B. Bayesian correlation on `mtcars`

1. Choose `mtcars` and run **Bayesian Correlation** with Variable X = `mpg`,
   Variable Y = `wt`. Use 10,000 posterior draws.
2. Record BF₁₀/BF₀₁, evidence label, and the posterior median and 95% credible
   interval for `rho` (and `zeta`).

**Questions.**

- Report BF₁₀ and the evidence label. What is the posterior median `rho` and
  its 95% credible interval? Compare with Pearson r ≈ −.868 from Lab 10.
- What is the Bayesian interpretation of the 95% credible interval for `rho`?
  Does it include 0?

### C. Bayesian linear regression on `mtcars`

1. Run **Bayesian Linear Regression** with Outcome = `mpg`, Predictors =
   `wt`, `hp`; posterior draws 10,000.
2. Record the Bayes factor, evidence label, and posterior medians and 95%
   credible intervals for `mu`, `wt` and `hp`.

**Questions.**

- Report BF₁₀ and label for the full model versus intercept-only.
- Report posterior medians and 95% credible intervals for `wt` and `hp`. Do
  the intervals exclude 0? Interpret each coefficient in units of mpg per
  1000 lb and per hp.
- How do these Bayesian interval estimates compare with the frequentist
  coefficients/CI in Lab 11? What is conceptually different about the
  interpretation?

## Discussion questions

- A p-value answers "how surprising are the data under H₀?" A Bayes factor
  compares H₁ and H₀. Explain this difference to a colleague who asks "why
  not just use p-values?"
- If you re-ran Bayesian ANOVA with different `rscale`/prior settings, how
  might BF₁₀ change? Why should a report include the prior? (Changing `rscale`
  is available in the dedicated Bayesian t-test/meta-analysis/mixed-model
  dialogs; if time permits, run **Bayesian Random-Effects Linear Model** or
  **Bayesian t-test** with two rscale values and compare.)
- Is a BF₁₀ of 86 with a wide credible interval for delta a "large effect"
  claim? What information is in the posterior besides the Bayes factor?
- What are the limitations of default JZS priors and model comparisons in
  small samples or with many candidate models (for example all-subsets
  regression)?

## Instructor notes and answers

**Answers.**

- **t-test with Bayesian checkbox (`mtcars`, `mpg` by `am`):** classical:
  group `am=1` mean 24.39 (n=13), `am=0` mean 17.15 (n=19); Welch t(18.3) =
  3.77, p = .0014; mean diff 7.245 (95% CI 3.210 to 11.280); Cohen's d =
  1.48. Levene p = .021 → caution suggests Welch.
  Bayesian block: **BF₁₀ = 86.58**, **BF₀₁ = 0.01155**, label **very strong
  evidence for H₁** (JZS/CAUCHY prior scale 0.707, 10,000 draws; the
  helper table's n display is from BayesFactor internals; the groups are 13
  vs 19). Posterior median `beta (x - y)` about **−6.5** (95% CrI about −10.2 to
  −2.8; the label x − y orders the groups opposite to the classic G1 − G2
  difference, so read magnitude and direction relative to the label);
  standardized effect `delta` median about **−1.30** (95% CrI about −2.1 to
  −0.5); `mu` about 20.7 (CrI about 18.9 to 22.5). These posterior numbers
  come from sampling and change slightly between runs. Interpretation: consistently strong
  evidence for a difference; the CI/credible interval for effect excludes 0.
- **Bayesian ANOVA (`warpbreaks`, tension):** **BF₁₀ = 21.45**, BF₀₁ =
  0.0466, **strong evidence for H₁**; method BayesFactor::anovaBF; n = 54;
  draws 10,000. Posterior summary (approximate, from sampling): `mu` median about
  28.2 (CrI about 25.0 to 31.4); tension-H about **−5.4** (CrI about −10.0
  to −1.0), tension-L about **+6.9** (CrI about 2.3 to 11.6), tension-M
  about −1.4 (CrI about −5.7 to +2.6). The tension terms are deviations of
  each level from the overall mean `mu` (shrunk a little toward 0 by the
  prior; the raw deviations are −6.48, +8.24 and −1.76); the H and L
  intervals exclude 0 and M includes 0. These align with the cell means from Lab 9: tension L mean
  **36.39**, M **26.39**, H **21.67**, overall mean ≈ 28.15. Bayes factor
  quantifies evidence for an effect (BF₁₀ = 21) rather than a p-value under the null.
- **Bayesian Correlation (`mpg` vs `wt`):** **BF₁₀ ≈ 1.33 × 10⁷**
  (13,286,626), BF₀₁ ≈ 7.53 × 10⁻⁸, **extreme evidence for H₁**;
  posterior median **rho about −0.82** (95% CrI about −0.90 to −0.56), zeta
  median about −1.14 (95% CrI about −1.49 to −0.63); these vary a little
  between runs, and the interval is fairly wide on the upper side. The 95% CrI
  excludes 0 by a wide margin. Contrast Pearson r = −.868; the posterior
  median is shrunk slightly toward 0 by the prior.
- **Bayesian Linear Regression (`mpg ~ wt + hp`):** **BF₁₀ = 7.89 × 10⁸**
  (788,547,604), BF₀₁ ≈ 1.27 × 10⁻⁹, **extreme evidence for H₁**; posterior
  medians/95% CrI (approximate): `mu` about 20.1 (19.1 to 21.0); `wt` about
  **−3.8** (95% CrI about −5.1 to −2.4); `hp` about **−0.031** (95% CrI about
  −0.049 to −0.012). Both predictor CrIs exclude 0. The ordinary
  least-squares fit of the same model (`mpg ~ wt + hp`) gives wt −3.878 (95%
  CI −5.17 to −2.58) and hp −0.0318 (−0.0502 to −0.0133), so the posterior
  medians are close but slightly shrunk by the prior. (Lab 11's model has
  `am` as well, which is why its wt and hp coefficients, −2.879 and −0.0375,
  differ.) Interpret each as "given data
  and prior, 95% posterior probability the coefficient lies in this interval"
  (conditional on model).
- Bayes factor vs p-value: BF gives relative predictive evidence for H₁ vs
  H₀, can favour H₀ when BF₁₀ < 1, does not depend on a sampling-plan tail
  area, and requires priors. A p-value is a tail probability under H₀ and
  cannot quantify evidence for H₀. Reports should present both or state the
  question; do not convert p to BF.
- Prior sensitivity: rscale smaller (more skeptical) generally reduces
  BF₁₀ for nonzero effects; larger permits bigger effects and can change BF.
  Report prior scale (displayed in table) and preferably sensitivity runs.
  All-subsets model comparison gets large model space; prior/model
  assumptions matter; posterior summary and BF should be read with design.

**Teaching notes.** `mtcars` group `am` has auto-selected order; the
Bayesian block's `beta (x − y)` sign may look opposite the classic mean
difference—check the row label and group order rather than treating sign
mismatch as error. In the dedicated Bayesian t-test dialog, roles are raw
columns (Sample 1, optional Sample 2), not a grouping variable; the checkbox
on classical t-test is the group-column route. Remind students the Bayesian
analyses need R runtime. Posterior summary labels come from BayesFactor;
explain credible intervals carefully.

**Extension.** Run **Bayesian All-Subsets Regression** on `mtcars` with
predictors `wt`, `hp`, `disp`, `qsec` (or `wt`, `hp`, `am`) and compare model
ranking. Or run **Bayesian Binomial Test** without data (successes 7, trials
10, p=0.5) to practice direct BF interpretation.

**Checklist for marking.**

- [ ] Correct classical result plus BF₁₀/BF₀₁ and label for t-test.
- [ ] Bayesian ANOVA/correlation/regression values and posterior intervals
      read correctly.
- [ ] Interpretations use "evidence"/posterior probability correctly; no
      p-value=Bayes-factor confusion.
- [ ] Prior/dependence and sensitivity discussed.

# 27. Bayesian analysis

Mishkah Stats includes a Bayesian inference section powered by the bundled R
package **BayesFactor**, plus a **Bayesian** checkbox on several core tests.
This article explains the ideas, shows where each analysis lives and how to
read and report the output.

## Bayesian results in one paragraph

Frequentist tests (t-tests, ANOVA, chi-square) ask how surprising the data
would be if there were no effect. A Bayesian analysis compares how probable
the data are under two models — an effect model (H₁) and a null model (H₀) —
as a **Bayes factor**, and then updates prior beliefs into a **posterior
distribution**. The summary is a Bayes factor, a posterior estimate with a
credible interval, and often a plot. The app uses Jeffreys' labels for the
strength of evidence and JZS default priors (the BayesFactor package).

## The Bayesian checkbox on core tests

Several familiar analyses gain a **Bayesian** option in their dialog:

> **Bayesian: add Bayes factors (JZS default priors)**

The checkbox appears on:

- t-tests: **Student's t-test (Independent)**, **Paired t-test**,
  **One-sample t-test**;
- **Pearson correlation**;
- **One-way ANOVA**;
- **Chi-square test of independence** and **2×2 chi-square**.

Tick it and run the analysis normally. The classical result is unchanged;
the result gains an extra **Bayesian analysis** block with the Bayes factor
and posterior information for the same data and design. The **Bayesian**
checkbox is not a separate method — it complements the p-value with a
likelihood-based comparison of the two models.

## Dedicated Bayesian analyses

Open **Analyze** and expand the **Bayesian** group (or search for
"Bayesian"). It has two categories: **Bayesian Inference**, and **Bayesian
Model Comparison** for the model-selection tools. All are
R-backed and need the bundled R runtime.

| Analysis | Roles / inputs | Options |
|---|---|---|
| **Bayesian t-test** | **Sample 1** (`x`), optional **Sample 2** (`y`); two variables for two-sample, one for one-sample | **Paired samples** checkbox; **Null value (one-sample)** (`mu`, default 0); **Prior scale (rscale)** (default 0.707); **Posterior draws** (default 10000) |
| **Directional Bayesian t-test** | Same roles as Bayesian t-test | Adds **Directional hypothesis**: **Greater than 0** or **Less than 0** (one-sided) |
| **Bayesian ANOVA** | Outcome, grouping variable | Posterior draws |
| **Bayesian Linear Regression** | Outcome, predictors | Posterior draws |
| **Bayesian Correlation** | Variable X, Variable Y | Posterior draws |
| **Bayesian Binomial Test** | No dataset required: **Successes**, **Trials**, **Null proportion** (`p`, default 0.5) | Posterior draws |
| **Bayesian Contingency Table** | Row variable, column variable (categorical) | **Sampling plan** (Joint multinomial, Independent multinomial, Poisson, Hypergeometric); **Fixed margin** (Rows or Columns, for independent multinomial); posterior draws |
| **Bayesian Meta-Analysis (t-tests)** | **t statistics** (comma-separated) and **Sample sizes** (comma-separated) | Directional hypothesis; prior scale; posterior draws |
| **Bayesian Random-Effects Linear Model** | Outcome, predictors, **Random grouping variable** | Prior scale (default 0.354); posterior draws |
| **Bayesian All-Subsets Regression** (Model Comparison) | Outcome, predictors | Posterior draws |
| **Bayesian General Linear Model** (Model Comparison) | Outcome, predictors | Posterior draws |

**Posterior draws** controls simulation stability; the default 10,000 draws
is usually sufficient and increasing it reduces Monte Carlo error at the cost
of run time. **Prior scale (rscale)** controls how skeptical or optimistic the
prior is about effect size (smaller = more conservative; larger = allows
larger effects). The default 0.707 is the JZS medium-width Cauchy prior used
for t-tests; the random-effects linear model uses a narrower default 0.354.
You can change it to check sensitivity.

## Reading the Bayes factor

For a comparison of H₁ (effect) against H₀ (no effect), the app reports:

- **BF₁₀** — the Bayes factor in favour of H₁: the data are BF₁₀ times more
  probable under H₁ than under H₀;
- **BF₀₁** — its reciprocal, evidence in favour of H₀;
- **Evidence (Jeffreys)** — a verbal label; **Method**, **n**, the prior
  scale used and the number of posterior draws.

The evidence labels follow Jeffreys' convention as implemented in the app:

| BF₁₀ | Label for H₁ |
|---|---|
| ≥ 100 | Extreme evidence for H₁ |
| 30 to < 100 | Very strong evidence for H₁ |
| 10 to < 30 | Strong evidence for H₁ |
| 3 to < 10 | Moderate evidence for H₁ |
| > 1 to < 3 | Anecdotal evidence for H₁ |
| < 1 | Read the reciprocal BF₀₁: 3–10 moderate, 10–100 strong and ≥ 100 extreme evidence for H₀ (1–3 anecdotal) |

Interpretation points:

- **A Bayes factor below 1 can support the null.** Unlike a non-significant
  p-value, BF₀₁ directly quantifies evidence *for* H₀ (within the models and
  priors compared). "BF₁₀ = 0.2" means the data are five times more probable
  under H₀; report BF₁₀ = 0.20 or BF₀₁ = 5.
- **Labels are conventions, not laws.** The numbers BF₁₀ and BF₀₁ are the
  evidence; "moderate", "strong" are aids. Do not treat the thresholds as
  proof.
- **A Bayes factor is a relative quantity.** It compares the two models you
  specified, with their priors. It does not tell you whether either model is
  true.
- **Bayes factors and p-values answer different questions.** They often point
  the same way but not always; report both or make clear which question you
  are asking. Do not convert a p-value into a Bayes factor.
- **Directional Bayesian t-test:** the one-sided BF compares the stated
  direction against δ = 0 (as JASP's BF₊₀), and a second row compares the
  interval with its complement (for example δ > 0 against δ < 0).
- **Bayesian Meta-Analysis (t-tests):** enter the study t statistics and
  sample sizes as comma-separated lists; use the directional options for
  one-sided evidence.

## Reading the posterior summary and figure

When posterior draws are summarised, each parameter has:

- **Mean**, **Median**, **2.5%** and **97.5%** columns;
- a **95% credible interval** — given the model, prior and data, there is a
  95% posterior probability the parameter lies in that interval. This direct
  probability statement is what distinguishes it from a frequentist
  confidence interval (and is conditional on the model/prior being right);
- a **Posterior (credible intervals)** forest plot with a dashed zero line.

The result ends with a coloured callout repeating the Jeffreys label and
BF₁₀, followed by a three-step derivation (Bayes factor in odds form, Bayes'
rule for the posterior, evidence label).

For **Bayesian All-Subsets Regression**, the table **Predictor subsets ranked
by Bayes factor** lists each predictor subset's BF₁₀ compared with the
intercept-only model (and each subset's Bayes factor relative to the best
model). For the **Bayesian General Linear Model**, the **Per-term inclusion
Bayes factors** table reports the Bayes factor for including each term; a
value above 1 supports including it.

## Prior sensitivity

A Bayesian result depends on the prior. The defaults are deliberately
neutral/objective-style JZS priors, but a careful report checks that the
conclusion is not driven by that choice:

1. Run the analysis with the default prior scale.
2. Re-run with a smaller (more skeptical) and a larger (more permissive)
   prior scale — for example 0.5 and 1.0 around the 0.707 t-test default — or
   for the random-effects linear model around 0.354.
3. Report whether the Bayes factor direction (favours H₁ or H₀) and the
   posterior interval are stable. If they change, report the sensitivity
   rather than selecting the most favourable prior.

The prior scale used is printed in the Bayes-factor table, so each output
documents its own settings.

## Worked examples

**Adding a Bayes factor to a t-test**
1. Run **Student's t-test (Independent)** as usual.
2. Tick **Bayesian: add Bayes factors (JZS default priors)** and run again.
3. Read the classical result (p-value, CI, effect size) and the added
   Bayesian block (BF₁₀/BF₀₁, evidence label, posterior summary). In the
   course lab, this lets you compare how a p-value and a Bayes factor describe
   the same evidence.

**Bayesian one-sample or two-sample t-test**
1. **Analyze → Bayesian → Bayesian t-test**.
2. To compare two groups, select **Sample 1** and **Sample 2**; for a paired
   comparison tick **Paired samples** and select the two columns as Sample 1
   and Sample 2. For a one-sample test, select only **Sample 1** and set the
   null value.
3. Leave prior scale 0.707 and draws 10,000 or try other values.
4. Run; read the Bayes factor, evidence label, posterior summary and forest
   plot.

**Bayesian correlation**
1. Open **Bayesian Correlation**, select the two numeric variables.
2. Choose draws and run. The posterior correlation median and 95% credible
   interval appear with the BF₁₀ for a non-zero correlation.

**Binomial test from counts**
1. **Bayesian Binomial Test** needs no dataset; enter **Successes**,
   **Trials** and the **Null proportion** (e.g. 0.5).
2. Run to compare H₁ (unknown proportion) with H₀ (proportion = p).

**Bayesian model comparison**
1. **Bayesian All-Subsets Regression**: choose outcome and predictors. The
   ranked subsets show which predictors matter.
2. **Bayesian General Linear Model**: choose outcome and predictors; read the
   per-term inclusion Bayes factors (BF > 1 supports including the term).

## Reporting checklist

- [ ] Name the model tested (H₁ vs H₀, or one-sided interval).
- [ ] Report **BF₁₀ and BF₀₁** (or one with the reciprocal clear), not only
      the verbal label.
- [ ] State the **prior scale (rscale)** and that JZS priors (BayesFactor)
      were used.
- [ ] For parameter estimates, report the **posterior median/mean** with the
      **95% credible interval**.
- [ ] Mention the number of posterior draws and, for a model comparison, how
      many models were compared.
- [ ] Report a prior-sensitivity check if the Bayes factor is near a decision
      threshold or central to the conclusion.
- [ ] Keep the Bayes factor separate from p-value decision rules; they answer
      different questions.

## Limitations

- The dedicated Bayesian analyses require the bundled R runtime. If it is
  unavailable, run is blocked and a banner explains; the **Bayesian** checkbox
  on core tests also needs the runtime for its added block.
- Default priors are conventions (JZS). A Bayes factor is only as meaningful
  as the models and priors compared; other priors can change conclusions,
  especially with small samples or near the null.
- The simulation-based posterior summaries have Monte Carlo error; increasing
  **Posterior draws** reduces it for final analyses. Each run uses the
  **Random seed** option (default 20261009), shown in the Bayes factor table,
  so a result repeats exactly; change the seed to see the Monte Carlo spread.
- The Bayesian analyses are independent of the app's interval/validation
  badge system unless listed; see each result's badge and
  [VALIDATION.md](../VALIDATION.md).

Next article: [28. Agreement and psychometrics](28-agreement-and-psychometrics.md).

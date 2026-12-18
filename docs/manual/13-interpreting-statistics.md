# 13. Interpreting statistics

A result in Mishkah Stats is more than a p-value. This article is a
plain-language guide to reading the numbers, tables and figures critically.
It complements [Reading results](04-reading-results.md), which describes the
interface; here the focus is on what the statistics mean.

## Four questions to ask of every result

1. **How big is the effect?** (effect size and direction)
2. **How precise is it?** (confidence interval)
3. **How surprising are the data if there were no effect?** (test statistic
   and p-value)
4. **Can I trust the design and the assumptions?** (validity cautions,
   assumptions, study design)

A useful result answers all four. A p-value alone answers only the third.

## P-values

A p-value is the probability of seeing data at least as extreme as yours if
the null hypothesis were true **and** the model's assumptions held. It is not:

- the probability that the null hypothesis is true;
- the probability that your result is due to chance;
- the probability that your result will replicate;
- the size of the effect.

The conventional threshold of 0.05 is a convention, not a law of nature.

- **Report the exact p-value** where possible (for example `p = .032`,
  `p = .118`); `p < .001` is used for very small values. The number style
  selected for a report controls the formatting (APA, AMA, NEJM).
- **p > .05 does not mean no difference or no association.** It means the data
  are not sufficiently improbable under the null with this sample and test.
  Read the confidence interval for what effects are still compatible with the
  data.
- **p < .05 does not mean the effect matters.** A tiny, unimportant effect can
  be significant in a large sample; a large effect can miss significance in a
  small one.
- **Avoid "trend towards significance"** for .05 < p < .10: it is neither a
  finding nor a proof of no effect.

## Confidence intervals

A 95% confidence interval is a range of effect values consistent with the
data under the model; in repeated sampling, intervals built this way cover the
true value 95% of the time. Read it as the **precision** of the estimate:

- a **narrow interval** means the data pin the effect down well;
- a **wide interval** means the data are compatible with both small and large
  effects, even if the p-value is small;
- consider the **whole interval**: if it includes values that would change a
  decision, the study is inconclusive;
- "not significant" with an interval from −0.2 to +0.2 might support
  practical equivalence if that range is negligible — but only if the study
  was actually designed to test equivalence, not as a post-hoc interpretation;
- "no evidence of an effect" is not the same as "evidence of no effect."

**Do not decide significance by whether two intervals overlap.** Two
confidence intervals can overlap while their difference is statistically
significant; an analysis of the difference or ratio is the right test.

## Effect sizes

An effect size expresses the magnitude of the finding in a unit that matters:

| Result type | Typical measures | How to read it |
|---|---|---|
| Difference between means | Mean difference; standardized d; partial η²; ω² | Difference in original units if the scale means something; standardized if comparing across scales. |
| Association between numeric variables | r; R² | Direction and strength of a linear association; R² is the share of variance explained in the sample, not causation. |
| Binary outcome / risk | Odds ratio (OR); risk ratio (RR); risk difference; number needed to treat/harm (NNT/NNH) | OR compares odds, not risks; it exaggerates risk ratios when the outcome is common. RR and RD are usually easier to communicate. |
| Counts | Rate ratio; incident rate ratio (IRR) | Ratio of rates per unit exposure. |
| Time to event | Hazard ratio (HR) | Relative change in the instantaneous event rate; not the same as a risk ratio, and interpretation depends on the model and time horizon. |
| Diagnostic accuracy | Sensitivity, specificity, predictive values, likelihood ratios, AUC | Depends on the threshold and the population; PPV and NPV depend on prevalence. |
| Agreement and reliability | Kappa; ICC; coefficient of variation; limits of agreement | Kappa and ICC judge agreement relative to between-subject variation; a decimal cut-off alone does not prove clinical acceptability. |
| Model fit / comparisons | R²; Akaike/Bayesian information criteria (AIC/BIC); C-statistic | AIC/BIC compare models on the same data (lower is better); they do not test a single model. |

Conventional "small, medium, large" benchmarks (for example d = 0.2/0.5/0.8
or r = .1/.3/.5) are rough starting points from a particular psychological
literature. **Interpret magnitude in your field**, for your outcome and the
smallest difference that matters clinically.

### Ratios close to 1 and their intervals

Odds ratios, risk ratios and hazard ratios are interpreted relative to 1 (no
difference). An OR of 2.0 means the odds are twice as high. Multiplying the
ratio to see the effect for a bigger exposure difference is often clearer
(for example a 10-year age increase). Read the interval on the ratio scale:
an OR interval of 1.1 to 3.5 excludes 1, but includes a very modest effect and
a sizable one.

## Reading tables

When you open a result's table:

1. **Read the title and footnote.** The footnote states what the test was
   (for example "Type III sums of squares", "Factor coding: Treatment",
   "Tukey HSD", "95% CI", a missing-data note or a warning about an expected
   count). Those notes change how rows are interpreted.
2. **Identify the estimate and its uncertainty.** Usually there is an
   estimate, a standard error or test statistic, a p-value and a confidence
   interval. Check whether the interval is in the same units or standardized.
3. **Check the groups being compared.** In a model's coefficients table, a
   coefficient compares a factor level to the reference category noted in the
   footnote; the sign tells the direction. In marginal-means and post-hoc
   tables, the comparison column names the two levels.
4. **Check the sample count.** Look for the N used, missing/excluded cases,
   and whether Select Cases/Weight Cases/Split File were on (they are recorded
   on the result).
5. **Watch for multiplicity.** Pairwise and planned-contrast tables name the
   adjustment (Tukey, Holm, FDR, none). "Unadjusted" means more chance of a
   false positive among many comparisons.

For frequency tables, check whether percentages are of **column**, **row** or
**total**; for multiple-response sets, read **% of Responses** and **% of
Cases** separately (they can add to more than 100%).

## Reading figures

- **Look at the axes first.** Check scales (linear or log), what is plotted
  (raw data or model summary), and units. A truncated axis exaggerates
  differences.
- **Error bars are not all the same.** Read whether they are standard errors,
  standard deviations or confidence intervals, and the sample size. Overlapping
  standard-error bars do not mean a test is non-significant; use the reported
  test for that.
- **Boxplots** show a median, quartiles and whiskers. By convention the box
  spans the middle half of the data, with whiskers covering most observations; points
  beyond them are flagged as potential outliers, not automatically errors.
- **Q–Q plots and residual plots** are for judging assumptions. Points near
  the line are compatible with normality; systematic curvature or a funnel
  shape suggests skewness or unequal variance.
- **Kaplan–Meier curves** should show numbers at risk and censoring; a
  separation that crosses late or is based on few events is fragile.
- **ROC curves** show the trade-off of sensitivity and false positives at all
  thresholds; AUC is only one summary and should be read with the chosen
  operating point and clinical consequences.
- **Forest plots** in meta-analysis show each study's estimate with its
  interval and the pooled diamond; a confidence interval for the pooled effect
  crossing the null line means the pooled estimate is not statistically
  significant at the chosen level; heterogeneity (I², τ², Q) tells you how
  consistent the studies are.
- In Graph Builder, preview on the dark screen theme for reading, and switch
  the figure to the light page theme or **Publication figure** for print.

## Assumptions, cautions and checklists

Every analysis has assumptions. The app helps in three ways:

- **Validity & assumptions** on the Output page lists cautions computed from
  your actual data and fit. Read the high-severity items first. The
  recommendations are suggestions, not automatic switches, and some have a
  button to run an alternative analysis.
- **Analysis checklists** list what to check and what to report for the
  method.
- The assumption-testing sections of **Analyze** (**Normality &
  Distribution**, **Variance & Homogeneity**, **Independence & Collinearity**,
  **Outliers & Influence**) test specific conditions. The **Analysis
  readiness** scan on the Data page checks data quality before analysis.

A p-value computed from a model whose assumptions fail poorly can be
misleading. A non-significant assumption test also does not prove the
assumption holds. Use the cautions together with your design and knowledge of
the data.

## Validation tiers and evidence

Each analysis carries a badge:

- **Validated** — reproduces values printed in a published reference;
- **Cross-checked** — an automated test compares it with another calculation;
- **Experimental** — not yet checked against an independent reference.

On a result, open **Evidence (n)** to see the specific tests/references. A
validated tier means the method's numbers were verified for the cases tested;
it does **not** guarantee your data meet the assumptions or that the design is
sound. Treat **Experimental** results with extra care and check them against
another implementation before relying on them.

## Reproducibility as evidence

- **Step-by-step explanation** shows the formula and the intermediate values
  that produced the numbers. Check it when something surprises you.
- **Copy code** gives runnable R or Python. Running it elsewhere and comparing
  outcomes is a strong check.
- **Provenance** records app, engine and package versions and the seed; the
  code, provenance and exact analysis settings are what to quote when asking
  for help or reporting a wrong result.
- **Verify: re-run every result** in a project re-runs and compares every
  number; see [Projects and automation](08-projects-and-automation.md).

## About Bayes factors

When the **Bayesian** option is ticked on a core test, the result adds a
Bayes factor comparing the effect model with the null (JZS default priors).
A Bayes factor (BF₁₀) above 1 favours the effect, below 1 the null; 3 and 10
are commonly described as moderate and strong evidence. Unlike a p-value, a
Bayes factor can support the null, but it depends on the prior and model
specification, so report which prior and analysis were used. The dedicated
**Bayesian** analyses have their own priors and output.

## Common misinterpretations

| Common statement | Why it is wrong | Better wording |
|---|---|---|
| "p = .04 proves the treatment works." | A p-value is evidence against a null, not proof; design and effect size matter. | "There is evidence of a difference (estimate, CI, p); the effect is …" |
| "p = .30 proves no difference." | Absence of evidence is not evidence of absence. | "No statistically significant difference was detected; the CI includes effects from … to …" |
| "The groups differ because one CI includes 0 and the other does not." | This is a difference-in-significance fallacy; test the difference. | Report the between-group test or model. |
| "The odds ratio of 3 means the risk is three times higher." | OR compares odds; RR compares risks. | "The odds are … times higher; the risk ratio was …" |
| "Correlation .7 proves causation." | Association is not causation; confounding and reverse causation are possible. | "Associated with; causal interpretation requires design assumptions." |
| "R² 60% means the model predicts well for new patients." | In-sample R² is optimistic and says nothing about calibration/transportability. | "Explains 60% of variance in this sample; validate externally." |
| "Non-significant heterogeneity means all studies agree." | I² and Q have low power; heterogeneity may still exist. | "Little statistical heterogeneity was detected; inspect the forest plot." |
| "The effect is trend-significant at p = .07." | There is no such category. | "Not statistically significant at .05 (estimate, CI, p)." |
| "Experimental just means it is new." | It means not yet checked against an independent reference. | Treat as unverified; check or use a validated alternative. |

## Template sentences for reporting

- Mean difference: *"Mean systolic blood pressure was 4.2 mmHg lower in the
  treatment group (95% CI −6.1 to −2.3; p < .001)."*
- Odds ratio: *"The odds of remission were 2.1 times higher in the treatment
  group (OR 2.1, 95% CI 1.3 to 3.4; p = .003)."*
- Correlation: *"Age was weakly associated with score (r = .21, 95% CI .07 to
  .34; n = 180; p = .005)."*
- Non-significant: *"There was no statistically significant difference
  (difference 0.8, 95% CI −1.1 to 2.7; p = .41)."*
- Effect with caution: *"The estimate suggests …, but the validity checks
  show unequal variances; Welch's test gave …"*

## A short reading routine

1. Look at the **title, dataset, and validation badge**.
2. Read **Validity & assumptions** and the checklist.
3. Find the **effect size and confidence interval** for the main comparison.
4. Check the **p-value** alongside them.
5. Scan table footnotes for coding, sums of squares, adjustment and missing
   handling.
6. Look at the figure for shape, spread and outliers.
7. Open the step-by-step derivation and copy the code if you need to archive
   or check the computation.

Next article: [14. Clinical, diagnostic and survival analysis](14-clinical-and-diagnostic-analysis.md).

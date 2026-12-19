# 9. Choosing the right analysis

Mishkah Stats has hundreds of analyses. The fastest route to the right one is
to start from your **research question and study design**, not from the list of
test names. This article shows how to choose, how to check the assumptions,
and what the app's guardrails mean.

## Three ways to find an analysis

1. **Test Finder** — best when you want a suggestion. Answer the research
   objective and study characteristics; it returns ranked matches with
   reasons, caveats and guidance. Open a match for its reference page, then
   press **Open in Analyze ▶**.
2. **Search the catalogues** — type part of the method into the **Search
   tests** box on **Analyze** or **Test Catalog** (for example `Wilcoxon`,
   `mixed`, `kappa`, `ROC`). The matching sections open automatically.
3. **Browse by workflow stage** — expand a section on **Analyze**. The 21
   sections follow the order of a study: prepare the data (1), describe it
   (2–7), then test or model it (8–21).

If a data column is the wrong type, fix it in **Variable View** or with
**Change Variable Type** first. Analyses only offer columns they can use.

## Match your question to a family

Use this table to find the right area, then read the **Test Catalog** page of
the specific method for its assumptions, formula and interpretation.

| Your question | Data shape | Where to look / methods to consider |
|---|---|---|
| How is one variable distributed? | One numeric variable | **Explore & Describe** — summary statistics, histograms, boxplots, Q-Q plots; **Normality & Distribution** for Shapiro-Wilk, Anderson-Darling, D'Agostino and others. |
| How are categories distributed? | One or more categorical variables | **Explore & Describe** — frequencies, crosstabs, multiple-response frequencies; **Categorical** for goodness-of-fit. |
| Do two independent groups differ? | Numeric outcome, two groups | **Parametric** — Student's t-test (Independent), Welch's t-test; **Non-parametric** — Mann-Whitney U, Brunner-Munzel. Use the assumption sections (**Normality & Distribution**, **Variance & Homogeneity**) to check normality and variance. |
| Do paired or repeated measurements differ? | Numeric, same cases measured twice or more | **Parametric** — Paired t-test, repeated-measures ANOVA; **Non-parametric** — Wilcoxon signed-rank, Friedman; **Mixed Models** when there are missing visits, time-varying covariates or unbalanced data. |
| Do three or more independent groups differ? | Numeric outcome, 3+ groups | **Parametric** — one-way ANOVA with post-hoc comparisons (Tukey etc.), Welch ANOVA; **Non-parametric** — Kruskal-Wallis with post-hoc. |
| Do two factors or a covariate matter? | Numeric outcome with factors/covariates | **Linear Models** in the model builder (two-way ANOVA, ANCOVA, regression with interactions). The narrow presets (two-way ANOVA, ANCOVA, multiple regression…) are shortcuts to the same model. |
| Are two variables associated? | Two numeric variables | **Association & Regression** — Pearson correlation, Spearman rank correlation, Kendall's tau, distance correlation; check scatter plots and outliers first. |
| Does a set of predictors predict an outcome? | Numeric or binary/count/time-to-event outcome | **Linear Models**, **Generalized Linear Models** (logistic, Poisson, negative binomial, Gamma), **Mixed Models**, **GEE**, **Survival Models** in the model builder. |
| Are categorical variables associated? | Contingency table | **Categorical** — Chi-square test of independence, Fisher's exact test, Barnard, Boschloo, McNemar for paired data (Fisher–Freeman–Halton for R×C tables is under **Association & Regression**). |
| How accurate is a diagnostic test? | A test value and a true disease/reference status | **Prediction & Accuracy** — ROC analysis, sensitivity/specificity, likelihood ratios, predictive values, optimal cut-off, calibration. |
| How well do raters or instruments agree? | Two or more raters, or repeated measurements on the same scale | **Reliability & Agreement** — Cohen's kappa, weighted kappa, ICC, Bland–Altman, concordance correlation, agreement tables. |
| How long until an event? | Time and event/censoring status | **Advanced / Specialized** — Kaplan-Meier, Log-Rank, Cox regression and **Survival Models** in the model builder (check proportional hazards). |
| Are there quality problems or is a process in control? | Measurements or defect counts over time | **Quality & SPC** — Shewhart, EWMA, CUSUM, Hotelling T², zone/pre-control/short-run charts, capability analysis, Gage R&R (acceptance sampling plans are in **Power & Sample Size**). |
| Do you want a Bayesian answer? | Same designs as above | **Bayesian** section (Bayesian t-test, ANOVA, regression, correlation, binomial, contingency, mixed model); or tick **Bayesian** in a core test's dialog to add Bayes factors alongside the classical result. |
| Do you need to reduce variables or find scales? | Many numeric or categorical variables | **Dimension Reduction** (principal components, factor analysis, clustering), **Psychometrics** (reliability, IRT, measurement invariance). |

The `Test Finder` also carries a **Screening** block for each recommendation
with the assumption checks that suit it, with a button to run each check on
the active dataset.

## Check the data before you test

A test is only meaningful if the data can support it. Two built-in checks:

- **Check data** on the Data page gives an **Analysis readiness** scan before
  any analysis: missingness above 5%, constant columns, highly correlated
  pairs (|r| ≥ 0.9), categories with fewer than five cases and severe skew
  (skewness above 2).
- The **Normality & Distribution**, **Variance & Homogeneity**,
  **Independence & Collinearity** and **Outliers & Influence** sections of
  Analyze hold the tests for normality, variance homogeneity, independence,
  outliers and influence. Run
  these when the Test Catalog page lists them under **Recommended Assumption
  Checks**.

Data-preparation issues belong before the analysis: missing values, recodes,
merges and derived variables are covered in
[Preparing and cleaning data](10-preparing-and-cleaning-data.md).

## What the validity cautions tell you

After every analysis, the engine inspects your actual data and fit and
attaches cautions under **Validity & assumptions** on the result. They are
suggestions — the guardrails do not silently switch the method, and they cite
the literature against choosing a test solely from a pre-test of normality
(Zimmerman 2004; Rochon et al. 2012). Read them, then decide.

Typical cautions by family:

| Analysis | Cautious finding | What the app may suggest |
|---|---|---|
| t-test | Variances clearly unequal | Welch's t-test |
| t-test | Data non-normal and group n small | Mann–Whitney |
| t-test | Influential outliers | Yuen trimmed t-test |
| ANOVA | Levene p < .05 (variances unequal) | Welch ANOVA |
| ANOVA | Non-normal, small groups | Kruskal–Wallis |
| Chi-square / 2×2 | Expected count < 1, or > 20% below 5 | Fisher's exact, Freeman–Halton, Barnard |
| Correlation | r and a rank correlation differ by > .15 | Spearman |
| Linear regression | Heteroscedasticity | A robust SE option |
| Linear regression | High multicollinearity (VIF > 10), influential points, few cases per predictor, non-normal residuals | Check the reported detail |
| Logistic regression | Few events per variable (< 10), separation | Penalised or Firth logistic |
| Poisson regression | Overdispersion (deviance/df > 1.5) | Negative binomial |
| Cox model | Fewer than 10 events | Interpret with caution; check proportional hazards |
| Any analysis | A used column > 5% missing, a constant variable, n < 10 | Fix the data or interpret with the caveat |

Some cautions carry a button that runs the suggested alternative and adds the
new result to the Output page. Use it when the caution applies to your
question; if your design fixes the method (for example a pre-specified
primary analysis), record why you kept it in your notes or protocol.

## Bayesian option on the core tests

The t-tests, Pearson correlation, one-way ANOVA and chi-square tests have a
**Bayesian** checkbox. Ticking it adds a Bayesian analysis (Bayes factor and
posterior summaries, BayesFactor/JZS default priors) alongside the classical
result. A Bayes factor above 1 favours an effect, below 1 its absence;
values around 3 and 10 are commonly read as moderate and strong evidence.
The full Bayesian analyses live in the **Bayesian** section.

## Common mistakes to avoid

- **Testing three groups with several t-tests.** Use ANOVA or its
  non-parametric alternative and a proper post-hoc adjustment.
- **Ignoring pairing.** If the same cases contribute two measurements, a
  paired test or repeated-measures model is usually right.
- **Choosing a test only after a normality test.** Use the design, the type of
  data and the shape together with the test; do not switch blindly on a
  pre-test.
- **Treating p-values as effect sizes.** Read the effect size and confidence
  interval next to the p-value; add them to your report.
- **Picking a test from the list by name alone.** Check the Test Catalog page
  for assumptions and the data layout it expects.
- **Running a model with too few events or cases per predictor.** The
  guardrails warn about this; heeding them early prevents unstable results.

## Two worked examples

**Two independent groups.** You compare systolic blood pressure in a treated
and a control group.
1. Check the data with **Check data**; confirm both groups have enough cases
   and no impossible values.
2. Run **Student's t-test (Independent)** from **Parametric**.
3. If the result's **Validity & assumptions** panel flags unequal variances,
   press the button to run Welch's t-test; if normality is doubtful with
   small groups, consider Mann–Whitney.
4. Read the effect size, confidence interval and the step-by-step explanation.

**A regression question.** You want to know whether sex and treatment
predict a numeric outcome after adjusting for age and baseline.
1. Use **Analyze → Association & Regression → Linear Models**.
2. Set the response and select factors and covariates; in **Model terms**
   enter `baseline + age + sex*treatment` (or leave blank for all factor interactions
   plus covariates).
3. Choose **Sums of squares** (Type III is the SPSS/jamovi default) and the
   factor coding to match the question or the reporting convention.
4. Run the analysis and read the tests of model effects and coefficients;
   check the cautions and assumption checks.

## Before you run: a short checklist

- What is the outcome, and is it continuous, binary, count or time-to-event?
- Are observations independent, paired, or clustered/repeated?
- How many groups or predictors are there, and how many cases per group or
  per predictor?
- Are the assumptions plausible? (Run the relevant checks.)
- Is there a decision rule and an effect-size measure in mind before seeing
  the result?
- Does the method need the R runtime? (Results show an **R** badge when they
  do; the runtime is bundled with the app.)

More detail on individual methods is in the **Test Catalog** and
[VALIDATION.md](../VALIDATION.md). For the mechanics of running analyses see
[Running analyses](03-running-analyses.md).

Next article: [10. Preparing and cleaning data](10-preparing-and-cleaning-data.md).

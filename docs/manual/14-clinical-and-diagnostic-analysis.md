# 14. Clinical, diagnostic and survival analysis

Mishkah Stats has dedicated analysis families for clinical research,
laboratory medicine and evidence synthesis. This article gathers the common
workflows: diagnostic accuracy, method comparison and laboratory QC, survival
analysis and the epidemiology calculators.

Most of these analyses use the same dialog and Output page as everything
else: choose the columns, set the options, run, then read the
**Validity & assumptions** panel, tables, figures and step-by-step
explanation.

## Diagnostic accuracy

Data: a **reference condition** (disease present/absent, binary) and an
**index test** result (binary or a continuous score).

### Where to find them

- **Analyze → Prediction & Accuracy** and **Advanced / Specialized** — the core
  diagnostic analyses:
  - **Sensitivity & Specificity Analysis** — from a binary test result and
    the reference condition. Reports sensitivity, specificity, accuracy,
    predictive values, F1, likelihood ratios and the diagnostic odds ratio,
    with a confusion-matrix figure.
  - **ROC Curve Analysis** — from a continuous test score and a binary
    outcome. Plots the ROC curve and reports the AUC with its DeLong
    standard error and confidence interval, n and the number of events.
  - **Likelihood Ratio Analysis** — likelihood ratios from a binary test
    result and the outcome.
  - **ROC Criterion Analysis** (in **Advanced / Specialized**) — finds cut-offs and reports sensitivity,
    specificity, likelihood ratios and predictive values; can take a chosen
    **prevalence** for predictive values, custom **intervals** for likelihood
    ratios, and uses a chosen **method** (Youden index or costs/prevalence)
    with a **cost ratio** for false positives/false negatives.
  - **Optimal ROC Cut-off** — chooses a cut-off by Youden, Liu,
    Closest-to-(0,1) or cost criteria.
  - Additional R-backed analyses include **ROC Comparison (DeLong)**,
    **Partial AUC (FPR range)**, **Youden Index (optimal cutpoint)** and
    **Time-Dependent ROC / AUC** (in **Advanced / Specialized**) for
    time-to-event outcomes.
- **Tabulation → Diagnostic Accuracy** — ready-made two-by-two summaries
  (counts, sensitivity, specificity, predictive values, likelihood ratios)
  for a table or report.
- **Diagnostic Accuracy via Data Tables / Report** — the diagnostic accuracy
  table can be added from the curated sources in the report.

### How to run a diagnostic-accuracy analysis

1. Check the reference condition is binary and coded sensibly (0/1 or named
   categories); rename or label it in **Variable View** so table labels are
   readable.
2. For a binary test, open **Sensitivity & Specificity Analysis**; put the
   test result in **Variable 1** and the reference condition in
   **Variable 2**. It reports the values below from the sample, with a
   confusion-matrix figure. For a continuous score, open **ROC Curve
   Analysis**, which reports the AUC, n and number of events and draws the
   ROC curve.
3. To choose and describe a cut-off for a continuous score, open **ROC
   Criterion Analysis**. If the direction of the test is not obvious (for
   example lower = disease), set **Positive when the result is** to Higher
   or Lower, and use **Value meaning diseased** if the last value in sort
   order is not the condition.
4. Set **Prevalence for predictive values** in **ROC Criterion Analysis** if
   your setting differs from the sample's proportion (PPV and NPV depend
   strongly on prevalence). Leave it blank to use the sample's prevalence.
   Choose **Optimal cut-off by** the Youden index, or by costs and
   prevalence with a cost ratio.
5. Run and read:
   - **sensitivity** (people with disease correctly identified) and
     **specificity** (people without disease correctly ruled out);
   - **predictive values** (PPV/NPV), **accuracy** and the F1 score;
   - **likelihood ratios** (LR+ and LR−) and the diagnostic odds ratio;
   - the **ROC curve** and AUC; a diagonal line is chance discrimination;
   - in **ROC Criterion Analysis**, the **Criterion Values and Coordinates of
     the ROC Curve** table (sensitivity and specificity with confidence
     intervals, likelihood ratios, PPV and NPV at each threshold) and the
     **Optimal Criterion** table, to choose an operating point for your
     decision context. Each result also includes the step-by-step
     derivation of these values.
6. Add the result tables to the **Report** or open a **Tabulation**
   diagnostic table if you need a formatted summary.

### Calibration and clinical usefulness

Discrimination (AUC) is not calibration (whether predicted probabilities
match observed risks). Related analyses in the catalogue:

- **Calibration Assessment** — fits a logistic calibration model to a binary
  outcome and a continuous predictor and reports the calibration slope and
  intercept (with intervals), Brier score and scaled Brier score, calibration
  in the large, a Hosmer–Lemeshow chi-square and a calibration plot.
- **Calibration Curve** and **Prediction Model Validation** — R-backed
  calibration curves and validation metrics for predicted risks.
- **Hosmer–Lemeshow Test** — goodness-of-fit test for a binary prediction
  model.
- **Decision Curve Analysis** — compares net benefit of prediction models or
  treat-all/treat-none strategies across risk thresholds.

Read these with the model's validation history: performance in the development
sample is optimistic; external validation is needed before clinical use.

### Limits to keep in mind

- Sensitivity and specificity depend on the case mix and the threshold;
  predictive values depend on prevalence. Always state the population.
- A study that only includes clearly diseased and clearly healthy volunteers
  overestimates accuracy (spectrum bias).
- Choosing the cut-off on the same data used to report performance biases it;
  pre-specify a threshold or use internal/external validation.
- Compare AUCs with a paired method (DeLong) when the curves come from the
  same subjects; do not infer difference from overlapping intervals.

## Method comparison and laboratory medicine

These analyses live in **Analyze → Advanced / Specialized** under
**Method Comparison & Laboratory**, plus agreement analyses under
**Reliability & Agreement**.

### Agreement between two methods

- **Bland–Altman Analysis** — mean difference (bias), limits of agreement and
  a plot of difference vs mean, to see proportional bias and patterns. A
  separate **Bland–Altman Limits of Agreement** analysis reports proportional
  bias (regression of difference on mean).
- **Passing–Bablok Regression** — non-parametric regression for comparing two
  measurement methods, robust to outliers.
- **Deming Regression** — measurement-error model with optional error-variance
  ratio λ and weighted errors (constant CV).
- **Method Comparison Report (CLSI EP09)** — combines Bland–Altman,
  Passing–Bablok and Deming for a **reference method** and a **test method**,
  with an optional **subject** column for repeated pairs. Choose Bland–Altman
  **scale** (absolute differences, percentage of the mean, or ratios on the
  log scale) and the Deming λ/weighted options.

For method-comparison data, the reference and test values should be paired on
the same sample; repeated measurements per subject are accounted for with the
subject column where offered. Read bias, the limits of agreement, whether the
difference changes with magnitude, and the regression slope/intercept against
the clinical acceptance criteria for your laboratory.

### Reference intervals

**Reference Intervals (CLSI EP28-A3c)** estimates the central interval of a
reference population (usually the 2.5th–97.5th percentile for 95% coverage)
from measurements of healthy reference individuals.

- Roles: **value** (required), optional **partition** group (for example
  sex) and optional **age**.
- **Method**: Nonparametric (CLSI, n ≥ 120), Parametric (normal), Parametric
  after Box–Cox, or Robust (biweight; small samples).
- **Coverage** (default 0.95) and **outlier screen**: Dixon / Reed (CLSI),
  Tukey fences, or none; optionally **Leave flagged outliers out**.

Run it per partitioning variable when you choose a group role. Report the
sample size and any partitions; with fewer than 120 reference individuals,
CLSI guidance limits how confidently you can claim a nonparametric interval.

### Laboratory quality control

**Laboratory QC (Levey–Jennings, Westgard Rules, Sigma Metric)** monitors a
control material across runs.

- Roles: **Control results (in time order)** (required), optional **Control
  material / level**, and optional **Run** number (needed for rules across
  levels).
- Options: **Target mean** and **Target SD** (if blank they are estimated
  from the first **Baseline results**, default 20), **Allowable total error
  TEa, %** and **Bias, %** for the **sigma metric**.
- Read the Levey–Jennings chart and the Westgard rule flags (for example
  1–3s, 2–2s, R–4s, 4–1s, 10x rules) and the sigma metric (higher is more
  capable; values above 6 are commonly considered world-class). A rule
  rejection indicates the run should be investigated under your laboratory's
  procedure.

Related quality tools are in **Quality & SPC**: Gage R&R (crossed ANOVA),
gage linearity and bias, attribute agreement analysis,
capability analysis and control charts (acceptance-sampling plans are in
**Power & Sample Size**). For lab
medicine, **Study Designs → Epi Calculator** also offers diagnostic test and
misclassification-bias calculators.

### Agreement and reliability (clinical measurement)

From **Reliability & Agreement**:

- **Cohen's Kappa (Agreement Analysis)** (two raters), **Weighted Kappa**
  (ordered categories) and **Fleiss' Kappa** (three or more raters);
- **ICC** (intraclass correlation) for consistency or absolute agreement;
- **Bland–Altman** for agreement between numeric measurements;
- **Tabulation → Agreement Tables** (**Inter-Rater Agreement**) for formatted
  cross-tab summaries.

Kappa and ICC are affected by prevalence and between-subject spread; report
the confidence interval and the actual 2×2/measurement table, not only the
statistic.

## Survival analysis

Time-to-event data need two columns: **time** (to event or censoring) and
**event status** (for example 1 = event, 0 = censored). A grouping variable is
optional.

- **Kaplan–Meier Survival Analysis** — estimates the survival curve per group,
  with median survival and confidence intervals and a curve figure.
- **Log-Rank Test** — compares curves between groups.
- **Survival Models (Cox Regression, Kaplan–Meier)** — the model builder
  dialog for Cox proportional hazards, in **Analyze → Advanced / Specialized**
  (or search `Survival Models`). It supports:
  - time, event status (set the event value if not the last level), optional
    entry time (delayed entry), factors, covariates, strata, cluster-robust
    SEs, subject id for time-varying covariates, weights;
  - model terms and hierarchical blocks; factor coding; ties (Efron, Breslow,
    exact); Type I/II/III tests; Wald or likelihood-ratio tests;
  - pairwise hazard-ratio comparisons, planned contrasts, adjusted survival
    curves by a factor, and a proportional-hazards check;
  - save-back of linear predictor, relative risk score, martingale and
    deviance residuals.
- **Parametric Survival Model** and **Time-Dependent ROC / AUC** are available in
  the catalogue for parametric survival models and time-dependent
  discrimination.

Read the proportional-hazards check and the events-per-variable caution; with
fewer than 10 events, a Cox model is fragile. Kaplan–Meier medians need enough
follow-up; censoring should be non-informative. For a quick Kaplan–Meier and
log-rank pair, use the standalone analyses; for adjustment and interactions,
use the model builder.

## Epidemiology calculators

Open **Study Designs** in the **Reference** group and choose **Epi Calculator**
in the sidebar. The calculators are grouped by what they answer:

| Group | Calculators |
|---|---|
| **Association** | 2×2 table (risks, risk difference, relative risk, odds ratio, attributable risk, NNH, χ² and Fisher's exact test), rate ratio (IRR), rate difference, prevalence odds ratio, prevalence ratio, number needed to harm |
| **Impact** | Attributable fractions in the exposed and the population, impact fraction |
| **Frequency and rates** | Prevalence, cumulative incidence, incidence rate, SMR/SIR, direct standardisation, indirect standardisation |
| **Tests and bias** | Diagnostic test (sensitivity/specificity, predictive values, likelihood ratios, post-test probabilities), prevalence-adjusted values, misclassification-bias correction, E-value for unmeasured confounding |
| **Sample size** | Cohort study, case-control study, prevalence survey |
| **Regression** | Poisson regression for counts with person-time offset |

Enter the counts or parameters and read the result in the right-hand panel.
Results can be added to the report where offered. Each calculator states what
it returns in its description; check the assumptions (for example the rare
disease assumption for some odds-ratio interpretations) before applying the
result.

For choosing a design and anticipating its biases, use the **Study Designs**
sidebar's **Design Wizard**, **Bias Matrix** and **Bias Checklist** (see
[Reference pages](07-reference-pages.md)).

## Power and sample size for these studies

- For diagnostic accuracy, method comparison and survival studies with
  dedicated planners, see **Power & Sample Size** and **Trial Design**
  ([Calculators and design tools](06-calculators-and-design-tools.md)).
- **Test Finder** (`Analyze` → Reference) links to the power calculator for a
  recommendation.
- **Study Designs → Epi Calculator** provides cohort, case-control and
  prevalence survey sample sizes.

## Worked examples

**A diagnostic accuracy study**
1. Your dataset has `disease` (0/1 by reference standard) and `biomarker`
   (continuous).
2. Run **ROC Curve Analysis** with `disease` as outcome and `biomarker` as
   score. Read the AUC.
3. Open **ROC Criterion Analysis** to select an operating cut-off by Youden
   index (or costs/prevalence), set the prevalence in your clinic and read
   sensitivity, specificity, PPV, NPV and likelihood ratios at that
   threshold.
4. Check calibration if you intend to use a predicted risk; use
   **Calibration Assessment** or **Calibration Curve**.
5. Send the tables to the report; use the 2×2 counts in the paper.

**Comparing a new assay to a reference method**
1. Data has paired `reference` and `new_assay` values per sample, plus
   `sample_id`.
2. Run **Method Comparison Report (CLSI EP09)**, choose **Differences** as the
   Bland–Altman scale (or **Percentage of the mean** / **Ratios (log scale)**), set the Deming error
   ratio if known.
3. Read bias, limits of agreement, the regression slope and intercept, and
   check the plots for proportional bias and outliers.
4. Pre-specify acceptance limits from your clinical or regulatory context.

**Survival by treatment**
1. Data has `time`, `event` (1/0) and `arm`.
2. Run **Kaplan–Meier Survival Analysis** and **Log-Rank Test** for the
   unadjusted comparison.
3. For adjusted hazard ratios, run **Survival Models** with `arm` and
   covariates; check proportional hazards and save residuals if needed.
4. Add the curves and table to the report.

**Routine QC**
1. Each run has the control measurement in time order, optionally a control
   level and run number.
2. Run **Laboratory QC**; set TEa and bias if you want the sigma metric.
3. Read the Levey–Jennings chart and rule flags; investigate rejected runs
   using your laboratory's QC policy.

## Reporting

- Results from these analyses appear on **Output** with the same validity
  cautions, steps, validation badge and **Copy code** as other analyses.
- **Add to report** (or **Publication figure** for figures) builds the
  methods and results tables and lists references automatically.
- Tabulation has dedicated **Diagnostic Accuracy**, **Agreement Tables** and
  **Survival / Life Tables** sections for formatted output.
- **Test Catalog** pages give the assumptions and formulas for methods such
  as ROC analysis, kappa and Cox regression.

Next article: [15. Troubleshooting and FAQ](15-troubleshooting-and-faq.md).

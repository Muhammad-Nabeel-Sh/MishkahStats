# 28. Agreement and psychometrics

This article brings together the measures used for inter-rater and
test-retest agreement, measurement error and questionnaire/psychometric
analyses. Most are in **Analyze → Reliability & Agreement** and **Analyze →
Psychometrics**; some laboratory method-comparison tools are in
**Advanced / Specialized**.

## Reliability vs agreement

- **Reliability** is about consistency: do repeated measurements (or raters)
  rank/score cases similarly? ICC and Cronbach's alpha/McDonald's omega are
  reliability measures.
- **Agreement** is about whether the values are close enough to be
  interchangeable: Bland–Altman agreement, standard error of measurement and
  minimal detectable change address this.
- Reliability can be high while agreement is poor (for example a rater who is
  consistently 10 units too high). Report the measure that matches your
  question, plus confidence intervals and the underlying table or plot.

## Agreement and reliability analyses

All are in **Reliability & Agreement** unless noted. Set `alpha` or
`conflev` (confidence level) where the dialog offers it.

### Categorical ratings

| Analysis | Roles | Notes |
|---|---|---|
| **Cohen's Kappa (Agreement Analysis)** | Variable 1, Variable 2 (categorical/binary) | Two raters; expected chance agreement from margins |
| **Weighted Kappa** | Variable 1, Variable 2 (ordered categories) | Two raters; quadratic weights for ordinal closeness (no weighting option; the output also shows unweighted kappa). For linear weights use **Gwet's AC2** or **Brennan–Prediger** |
| **Fleiss' Kappa** | 3+ rater columns | Multiple raters, same cases |
| **Conger's Kappa (Multiple Raters)** | 2+ rater columns | Generalisation for multiple raters; confidence level option |
| **Gwet's AC1** | Two categorical variables | Less affected by the "kappa paradox" with skewed margins or high agreement |
| **Gwet's AC2 (Weighted Agreement)** | 2+ rater columns | Ordinal weighting (quadratic default, linear), bootstrap resamples (default 2000) |
| **Brennan–Prediger Coefficient** | 2+ rater columns | Weighting: unweighted, linear or quadratic |
| **Krippendorff's Alpha** | 2+ rater columns | Measurement level Nominal, Ordinal, Interval |
| **Kendall's W (Coefficient of Concordance)** | 2+ numeric rater columns | Agreement in rankings across raters |
| **Bangdiwala's B (Agreement Chart)** | 2+ rater columns | Graphical agreement strength with confidence band |

### Numeric measurements

| Analysis | Roles | Notes |
|---|---|---|
| **Intraclass Correlation Coefficient (ICC)** | 2+ numeric rater columns | ICC type: **ICC(1,1)** one-way random, **ICC(2,1)** two-way random, **ICC(3,1)** two-way mixed |
| **ICC — Average-Measures Reliability** | 2+ rater columns | Reliability of the average of raters/measurements; confidence level |
| **Lin's Concordance Correlation** | Reference method, Test method | Agreement on a linear scale around the 45° line |
| **Bland-Altman Analysis** | Method 1, Method 2 | Bias, limits of agreement and difference-versus-mean plot |
| **Bland–Altman Limits of Agreement (Proportional Bias)** | Method 1, Method 2 | Checks whether bias depends on the magnitude (proportional bias) |
| **Passing-Bablok Regression** | Reference method, Test method | Non-parametric slope/intercept for method comparison |
| **Deming Regression** | Reference method, Test method | Measurement-error model with **Error-variance ratio (λ)** (default 1.0) |
| **SEM & MDC (Measurement Error)** | 2+ rater columns | Standard error of measurement and minimal detectable change |
| **Intra-Rater Reliability (Test-Retest)** | Test measurement, Retest measurement | Test–retest reliability for the same measurement |
| **Method Comparison Report (CLSI EP09)** *(Advanced / Specialized)* | Reference method, Test method, optional subject | Combines Bland–Altman, Passing–Bablok and Deming; choose Bland–Altman scale |
| **Laboratory QC** *(Advanced / Specialized)* | Control results, optional material and run | Levey–Jennings charts, Westgard rules, sigma metric |

For tabulation, **Tabulation → Agreement Tables** provides formatted
agreement tables for reports.

### Reading agreement statistics

- **Kappa and weighted kappa** subtract chance agreement. Values near 0 mean
  agreement no better than chance, 1 perfect agreement; negative values mean
  systematic disagreement. Common verbal bands (slight/fair/moderate/
  substantial/almost perfect) are conventions. Report the **CI** and the 2×2
  table; kappa can be low despite high raw agreement when one category is
  very common (the prevalence problem). **Gwet's AC1/AC2** or **Brennan–Prediger**
  can be reported alongside when prevalence is extreme.
- **ICC** depends on which model you choose and whether you evaluate a single
  rater or the average of raters. Choose the ICC type that matches your
  design before seeing results:
  - ICC(1,1): one-way random, different raters for each subject;
  - ICC(2,1): two-way random, same raters represent a wider population;
  - ICC(3,1): two-way mixed, the same fixed raters are the only raters of
    interest.
  Report the model, the estimate and the CI. ICC is affected by the spread of
  the sample: a wider range of true values usually increases ICC.
- **Bland–Altman** reports the mean difference (bias), the limits of
  agreement (typically bias ± 1.96 SD of differences) and their intervals.
  Judge the limits against a **pre-specified clinical/analytical acceptance
  criterion**, not against zero. Inspect the plot for increasing spread or
  trend; the **Proportional Bias** analysis tests whether bias depends on the
  measurement magnitude.
- **SEM and MDC**: SEM is the measurement error in the units of the scale;
  MDC is the change in an individual that exceeds measurement noise (at a
  chosen confidence). Use for individual-level test–retest interpretation.
- **Defining "acceptable" agreement** is context-specific; the app does not
  set thresholds for you.

## Psychometrics

Open **Analyze → Psychometrics**. Most analyses are R-backed with the bundled
runtime.

### Reliability and item analysis

- **Reliability (omega / alpha)** — roles: **Items** (several numeric item
  columns); option **Factors** (default 1). Reports **McDonald's omega**
  (total, and hierarchical when **Factors** is 2 or more; with one factor
  it is not defined and shows a dash) and **Cronbach's alpha** (plus
  standardised alpha), with item-level reliability information.
- **Item Analysis** — roles: items. Summarises item performance (item-total
  relationships and reliability if items are dropped; use it to spot weak or
  redundant items before revising a scale).

**Cautions:** Cronbach's alpha assumes tau-equivalence and is not a measure
of unidimensionality; omega is often preferred. High alpha can reflect
redundant items; low alpha can reflect multidimensionality. Report the
estimate with its CI and describe the scale, sample and dimensionality
evidence.

### Factor analysis and structural equation models

| Analysis | Roles | Key options |
|---|---|---|
| **Exploratory Factor Analysis** | Items / indicators | **Factors** (default 1), **Rotation** (oblimin default, varimax, promax, none), extraction (`minres` default, ml, pa), **Polychoric correlations** checkbox, **Parallel analysis** checkbox |
| **Confirmatory Factor Analysis** | Indicators | **lavaan model syntax** (for example `F1 =~ x1 + x2 + x3`), **Estimator** ML / MLR / WLSMV, **Missing** listwise / FIML |
| **Structural Equation Model** | Observed variables | **lavaan model syntax**, estimator ML / MLR / WLSMV, missing listwise / FIML |
| **Latent Growth Curve** | Indicators (repeated measures) | **lavaan model syntax**, estimator ML / MLR, missing listwise / FIML |
| **Differential Item Functioning** | Dichotomous items + **Group** variable | **Method**: Mantel–Haenszel or logistic regression |
| **Item Response Theory** | Items | **Model**: Rasch (1PL), 2PL, 3PL, Graded response, GPCM, Nominal; **Dimensions** (1–5) |

**EFA output:** variable-to-item mapping, rotated **factor loadings** (a
loading table and heatmap), variance explained per factor, and — when
**Parallel analysis** is ticked — the number of factors suggested by parallel
analysis. Treat factor extraction as iterative: check sample adequacy
(the output shows the KMO measure and Bartlett's test of sphericity; the
stand-alone **Bartlett's Test of Sphericity** is under **Assumptions &
Diagnostics**), choose an extraction/rotation, inspect loadings and
cross-loadings, and avoid naming factors solely from a small sample.

**CFA / SEM / growth output:** using the lavaan model syntax you supply
(`F1 =~ x1 + x2 + x3` defines a latent factor; regression/path lines use
`~`), the result reports model fit — chi-square with df and p, CFI, TLI,
RMSEA, SRMR and AIC/BIC — and parameter estimates with CIs. The app's footnote
notes the common heuristic that CFI/TLI ≥ .95 and RMSEA/SRMR ≤ .08 suggest
good fit, but **fit indices are guidelines, not a pass/fail test**; consider
the model's theory, chi-square sensitivity to n, and local misfit. The
estimator (ML/MLR/WLSMV) must match your variable types and distributional
assumptions; **Missing** listwise vs FIML changes the cases used.

**IRT:** select the model appropriate to your items (e.g. **Rasch**/1PL,
**2PL**, **3PL** for dichotomous; **Graded response** for ordered
categories), set dimensions, and check item fit and parameter estimates. For
DIF, dichotomous items and a grouping variable are needed; **method**
Mantel–Haenszel or logistic regression.

### Psychometrics workflow

1. **Reliability first:** run **Reliability (omega / alpha)** and **Item
   Analysis**; inspect item-total behaviour and alpha-if-deleted.
2. **Dimensionality (exploratory sample):** run **EFA** with parallel
   analysis (and polychoric correlations for ordinal items). Inspect loadings
   and cross-loadings; remove problematic items only with a substantive
   rationale.
3. **Confirm the structure (independent sample):** run **CFA** (or **SEM**
   if testing structural paths) with a pre-specified lavaan model. Read fit
   indices and modification indices cautiously; report CFI/TLI/RMSEA/SRMR and
   chi-square.
4. **Item-level:** for educational/psychological tests, fit **IRT** models
   and check **DIF** across groups.
5. **Reliability in final scores:** re-run omega/alpha with the final items;
   report McDonald's omega (and alpha if required) with CIs.
6. Add the tables and factor loading figure to the **Report**; export the
   project.

## Worked examples

### Two raters, ordinal ratings

1. Data has two rating columns (ordered categories).
2. Run **Weighted Kappa** (and **Cohen's Kappa** for comparison) plus **Gwet's
   AC2** with quadratic weighting and bootstrap CI.
3. Report the kappa estimate with its CI and the agreement table; discuss
   prevalence/class imbalance if kappa and raw agreement disagree.
4. To check systematic bias, add a paired comparison of ratings (for example
   **Wilcoxon signed-rank** or **Bland–Altman** if numeric).

### Test–retest of a numeric measure

1. Data has test and retest measurements per participant.
2. Run **Intraclass Correlation Coefficient (ICC)** choosing ICC(2,1) for
   two-way random absolute agreement (or ICC(3,1) if these raters are fixed).
3. Run **Bland–Altman Analysis** and **SEM & MDC** to quantify agreement in
   units and the minimal detectable change.
4. If two different measurement devices are compared, also use the **Method
   Comparison Report (CLSI EP09)**.

### Developing a questionnaire scale

1. Enter items (numeric columns) in a dataset.
2. Run **Reliability (omega / alpha)**; note omega, alpha and items.
3. Run **EFA** with polychoric correlations and parallel analysis; examine
   loadings and the suggested number of factors.
4. On an independent sample, run **CFA** with the proposed factor structure.
   Read fit indices and standardised loadings.
5. Finish with final reliability (omega).

## Cautions and limits

- Many of these analyses need the bundled R runtime (EFA/CFA/SEM/IRT/DIF and
  several agreement coefficients). If the runtime is unavailable, the result
  says so.
- Small samples give unstable ICCs, kappas, factor loadings and fit indices.
  Report confidence intervals and sample size.
- Do not treat conventional cut-offs as decisions; agreement thresholds should
  be pre-specified for your measurement context.
- Exploratory and confirmatory analyses should use independent samples; EFA
  findings are hypotheses until confirmed.
- Seeing the result from an **Experimental** analysis? Open **Evidence** and
  the [validation dossier](../VALIDATION.md); confirm important results
  against another implementation.

Next article: [29. What's new](29-whats-new.md).

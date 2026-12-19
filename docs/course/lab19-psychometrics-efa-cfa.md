# Lab 19: Psychometrics: reliability → EFA → CFA

> **Level:** Advanced · **Time:** 60–75 min · **Datasets:** `holzinger_swineford` ·
> **Prerequisites:** Labs 10 and 18 recommended
> **Manual links:** [Agreement and psychometrics](../manual/28-agreement-and-psychometrics.md) ·
> [Interpreting statistics](../manual/13-interpreting-statistics.md)

## Learning goals

By the end of this lab, students should be able to:

- distinguish Cronbach's alpha from McDonald's omega and interpret both;
- run exploratory factor analysis (EFA) with parallel analysis and read
  rotated loadings, communalities and variance explained;
- specify a confirmatory factor analysis (CFA) in lavaan syntax and read fit
  indices and standardized loadings;
- explain how EFA and CFA answer different questions and why factor solutions
  need theory and replication.

## Before you start

On **Data**, choose **Holzinger-Swineford (mental ability, 9 tests)**
(`holzinger_swineford`: 301 students from two schools, variables `school`,
`sex`, `ageyr`, `agemo`, `grade` and nine ability tests `x1`–`x9`). The
classic three-factor interpretation is **visual** (`x1`–`x3`), **textual**
(`x4`–`x6`) and **speed** (`x7`–`x9`). No analysis in this lab needs the
demographic columns.

## Part 1 — Internal consistency

1. Open **Analyze → Psychometrics → Reliability (omega / alpha)**. Select
   **Items** = `x1` through `x9`; set **Factors** = 3. Run.
2. Read the **Reliability coefficients** table: McDonald's ω (total and
   hierarchical), Cronbach's α and standardized α; note n and number of
   items.

**Questions.**

- Report McDonald's ω (total), ω (hierarchical), Cronbach's α and
  standardized α, plus n and item count.
- Why is ω total higher than α here? What assumption does α make that ω does
  not?
- What does the low hierarchical ω (.45) suggest about the scale? Would you
  summarize these nine tests with one total score? Why or why not?

## Part 2 — Exploratory factor analysis

1. Open **Analyze → Psychometrics → Exploratory Factor Analysis**. Select
   `x1`–`x9` as items; **Factors** = 3; **Rotation** = **Oblimin**;
   **Extraction** = **Minres**; leave **Polychoric correlations** unchecked
   and tick **Parallel analysis**. Run.
2. Read the **Factor loadings** table (rotated pattern coefficients,
   communality h², uniqueness u²); the **Variance explained** table; and the
   info lines (KMO, Bartlett, parallel analysis).
3. Look at which items load on MR1, MR2 and MR3. Note any cross-loadings.

**Questions.**

- Report KMO, Bartlett's χ²(df) and p, and how many factors parallel
  analysis suggests.
- Report the proportion of variance explained by each factor and the
  cumulative proportion.
- Which items load on MR1, MR2 and MR3? Does the pattern match the expected
  visual/textual/speed structure? Which item cross-loads and on which factors?
- Why check parallel analysis rather than simply keeping all factors with
  eigenvalue > 1? (What does parallel analysis compare against?)

## Part 3 — Confirmatory factor analysis

1. Open **Analyze → Psychometrics → Confirmatory Factor Analysis**. Set
   **Indicators** = `x1`–`x9`; in **lavaan model syntax**, enter:

   ```text
   visual =~ x1 + x2 + x3
   textual =~ x4 + x5 + x6
   speed =~ x7 + x8 + x9
   ```

   Keep **Estimator** = ML and **Missing** = listwise. Run.
2. Read the **Model fit** table (chi-square, df, p, CFI, TLI, RMSEA, SRMR,
   AIC, BIC) and **Parameters** table (unstandardized estimates, SE, z/p and
   standardized loadings).
3. Read the info line for convergence and n, and the footnote's guideline
   values.

**Questions.**

- Report χ², df, p, CFI, TLI, RMSEA and SRMR. According to the footnote
  (CFI/TLI ≥ .95, RMSEA/SRMR ≤ .08), what aspects of fit are acceptable and
  what aspects fall short?
- Report the standardized loadings for each factor (range and values).
  Which indicator has the lowest standardized loading?
- Report the factor correlations (visual–textual, visual–speed,
  textual–speed). What do they mean? Are the factors perfectly distinct?
- EFA and CFA were run on the same 301 students here for teaching. In a real
  scale-development study, why should CFA be run on an independent sample?

## Discussion questions

- A colleague reports α = .76 and says "the scale is unidimensional."
  Explain why alpha does not establish unidimensionality and what evidence
  you would ask for.
- The CFA fit is borderline (CFI .93, RMSEA .092). Would you modify the
  model by adding residual covariances? What are the risks of data-driven
  modification?
- The three factors correlate moderately to strongly. What does that imply
  for scoring (total score vs subscales) and for interpreting the EFA
  rotation?

## Instructor notes and answers

**Answers.**

- Reliability (`r_reliability`, items x1–x9, n = 301): **McDonald's ω total =
  0.851**, ω hierarchical = **0.449**, **Cronbach's α = 0.760**,
  standardized α = 0.760. ω total exceeds α because α assumes equal factor
  loadings (tau-equivalence), which is violated here; ω accounts for unequal
  loadings. Hierarchical ω (.45) is much lower: only about 45% of the variance of
  the total score is due to a single general factor (about 53% of the common
  variance, .449/.851), so a good part of the reliable variance belongs to
  the group factors. The nine tests are better described by multiple
  correlated factors than by a single total score.
- EFA (3 factors, minres, oblimin, n = 301):
  - **KMO = .752**; **Bartlett χ²(36) = 904.10, p < .0001**; parallel analysis
    suggests **3 factors**.
  - The app lists the factors in the order MR3, MR1, MR2 (the order of
    variance explained), so do not expect MR1 first.
  - Variance explained: MR3 **2.240 (24.9%)**, MR1 **1.343 (14.9%)**, MR2
    **1.274 (14.2%)**; cumulative **54.0%**.
  - Pattern loadings: **MR3** = textual items `x4 .846, x5 .886, x6 .805`;
    **MR1** = visual items `x1 .592, x2 .509, x3 .686`; **MR2** = speed
    items `x7 .737, x8 .686`. `x9` cross-loads: **.382 on MR1** (visual) and
    **.456 on MR2** (speed). Communalities:
    x1 .477, x2 .255, x3 .453, x4 .728, x5 .754, x6 .691, x7 .519, x8 .520,
    x9 .460.
  - Parallel analysis compares the observed eigenvalues with those from random
    data of the same size/variables; retain factors whose observed variance
    exceeds random-data thresholds.
- CFA (ML, listwise, n = 301, converged yes): χ² = **85.31**, df = **24**,
  p < .001; **CFI = .9306**, **TLI = .8958**, **RMSEA = .0921**, **SRMR =
  .0652**; AIC 7517.49, BIC 7595.34. SRMR ≤ .08 is acceptable; CFI/TLI are
  below .95 guidelines and RMSEA above .08, so fit is mixed/borderline.
  Standardized loadings: visual x1 **.772**, x2 **.424**, x3 **.581**;
  textual x4 **.852**, x5 **.855**, x6 **.838**; speed x7 **.570**, x8
  **.723**, x9 **.665**. Lowest standardized loading is x2 (.424), also low
  communality in EFA (.255).
  Factor correlations: visual–textual **.459**, visual–speed **.471**,
  textual–speed **.283** — moderately positive, distinct but related factors.
- CFA should use an independent sample to avoid capitalizing on EFA-derived
  structure and sample-specific error correlations; same-sample EFA + CFA is
  optimistic and fit indices are not cross-validated. Modifying the model
  purely to improve fit risks overfitting and changes the constructs after
  seeing data; require theoretical justification and replication.

**Teaching notes.** Ask students to compare EFA loadings and CFA standardized
loadings: both identify textual items as strongest and visual items weaker.
Point out the omitted x9 complexity and x2 weakness. The dataset's `school`
variable can be discussed as potential measurement invariance later (Group
CFA / multi-group SEM if covered). Warn against saying "validated scale"
from alpha/EFA alone.

**Extension.** Run **Item Analysis** on x1–x9 to inspect item-total
correlations and α-if-deleted. Or rerun CFA with `estimator = MLR` and compare
fit/coefficients. Or test a one-factor CFA (`g =~ x1 + x2 + x3 + x4 + x5 + x6
+ x7 + x8 + x9`) and compare fit with the three-factor model.

**Checklist for marking.**

- [ ] Reliability coefficients and alpha vs omega explanation correct.
- [ ] EFA KMO/Bartlett/parallel factor number, variance and loading pattern
      correctly read.
- [ ] CFA syntax correct, fit indices and standardized loadings reported, fit
      limitation recognized.
- [ ] EFA vs CFA sampling and modification discussion thoughtful.

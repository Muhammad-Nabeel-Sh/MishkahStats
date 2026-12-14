# Additions Backlog — Tests, Charts and Study Designs

**Date:** 2026-12-11  
**Progress:** ✅ marks an item that is now implemented and tested.  
**Purpose:** a candidate list of analyses, chart types and study-design pages that
are **not currently registered**, are useful for clinical/health research, and can
be added with the existing architecture. This is a backlog, not a claim that every
missing method is required for the app's intended audience.

**Baseline used**

| Inventory | Current count |
|---|---:|
| Registered analyses + preparation steps | 355 + 28 |
| Catalog detail pages | 297 |
| Graph Builder chart entries | 57 (56 unique) |
| Graph Explorer teaching graphs | 76 |
| Study-design reference pages | 30 |

Counts come from `analyzer.TEST_REGISTRY`, `registry_details.REGISTRY_DETAILS`,
`graph_builder.GRAPH_TYPES`, `graphs.GRAPHS_BY_ID` and
`engine/data/study_designs.json`.

Priority meanings:

- **P1** — high-value clinical/epidemiology/trial method; data model and most
  dependencies already exist.
- **P2** — useful specialist method or a chart that fills a visible reporting gap.
- **P3** — advanced/nice-to-have or depends on a new package/runtime feature.

**Burden scale.** Estimates are in developer-days for one developer who knows the
codebase, covering engine, dialog/roles, result blocks, tests, catalog/docs and a
basic review. They exclude independent external validation against a gold-standard
data set, formal usability work and release packaging. Ranges are deliberately
broad; items share infrastructure (for example, a design page can reuse its linked
analysis), so the numbers are **not additive**.

| Class | Effort | Typical scope |
|---|---|---|
| **S** | 1–2 days | Pure calculation or one chart using existing data roles; one result and one test. |
| **M** | 3–7 days | New dialog/roles, engine path, several result blocks, tests and catalog text. |
| **L** | 8–20 days | New data shape or model family, multiple outputs, validation, docs and UI work. |
| **XL** | 20–50 days | New module/architecture, complex model or data contract, simulation/validation and substantial UI. |
| **L/XL** | 15–30 days | Borderline case: a large analysis plus a new data shape, simulation or design page. |

**Raw aggregate (not a plan).** The 124 listed items sum to roughly **570–1,030
developer-days** if every item were costed alone. That number double-counts
design pages that reuse an analysis and charts that reuse an existing engine
output. The **P1** set alone is 69 items (roughly 270–460 raw days); the
**suggested first wave** in §5 is about **60–100 days** because it shares model
and chart infrastructure.


---

## 1. Missing tests and analyses

### 1.1 Clinical, epidemiological and causal analyses

| # | Priority | Missing analysis | Why add it | Feasible path | Burden |
|---|---|---|---|---|---|
| T-01 | **P1** | Conditional logistic regression (matched case-control) | Standard analysis for matched case-control studies; currently only ordinary logistic regression is available. | `survival::clogit` is bundled; add pair/stratum role, matched OR, Wald/LR tests, stratified baseline. | M (4–6 d) |
| T-02 | **P1** | Case-cohort analysis (Prentice weighted Cox) | Common when the cohort is large but only a subcohort is measured; different from nested case-control. | `survival::coxph` with case-cohort weights, or a small weighted-partial-likelihood implementation. | L (7–12 d) |
| T-03 | **P1** | Self-controlled case series (SCCS) | Standard vaccine/drug-safety design; removes time-invariant confounding by using within-person periods. | Conditional Poisson via `survival::clogit` or the `SCCS` package (add to manifest). | M (5–8 d) |
| T-04 | **P1** | Test-negative design (vaccine effectiveness) | Standard for influenza/COVID vaccine effectiveness; currently only generic 2×2/proportion tools exist. | Logistic regression of test result on vaccination, adjusted for covariates; reuse GLM. | M (3–5 d) |
| T-05 | **P1** | Interrupted time series / segmented regression | The workhorse quasi-experimental design for policy and formulary changes. | Segmented OLS with level/slope changes and autocorrelation; `nlme`/`segmented` or statsmodels. | M (5–8 d) |
| T-06 | **P1** | Regression discontinuity design | Common for thresholds (scores, cut-offs, eligibility rules). | Local linear regression, bandwidth, robust bias correction; `rdrobust` (new package) or Python. | L (8–15 d) |
| T-07 | **P1** | Instrumental variables / 2SLS | Basic causal-inference method for unmeasured confounding; absent from the causal group. | `AER::ivreg` is available via `AER`; report first-stage F, weak-instrument diagnostics, overidentification. | M (4–7 d) |
| T-08 | **P1** | Mendelian randomization (IVW, MR-Egger, weighted median) | High-demand genetic epidemiology; currently only generic IV (after T-07) would exist. | Implement summary-data IV estimators; optionally add `MendelianRandomization`/`TwoSampleMR`. | L (8–15 d) |
| ✅ T-09 | **P1** | Cumulative incidence function + Gray's test as a registered analysis (added via R `cmprsk::cuminc`; the `grays_test` helper in `epidemiology.py` is not Gray's test and was not used) | The math already exists in `epidemiology.py`; it is not exposed as an Analyze entry or chart. | Register `cumulative_incidence_competing` and `grays_test` with a competing-risk data role; add a CIF chart. | S (2–4 d) |
| T-10 | **P1** | Win ratio / win probability | Standard hierarchical composite endpoint in cardiovascular trials; no equivalent exists. | Pure Python; pair all treated/control patients, compare components in priority order, bootstrap CI. | M (4–7 d) |
| T-11 | **P1** | NMA node-splitting / design-by-treatment inconsistency | The meta-analysis page has NMA but no formal inconsistency check. | `netmeta` is bundled; add node-split and design-by-treatment tables/plots. | M (4–7 d) |
| T-12 | **P1** | Diagnostic-test-accuracy meta-regression | DTA meta-analysis exists (`mada`), but moderator analysis is missing. | `metafor`/`mada` are bundled; add bivariate meta-regression with sensitivity/specificity covariates. | M (4–7 d) |
| ✅ T-13 | **P1** | Brier score, scaled Brier, calibration-in-the-large | Prediction-model reporting expects these alongside AUC and calibration slope. | `sklearn.metrics.brier_score_loss` / R `rms`; add to the prediction and calibration results. | S (1–2 d) |
| ✅ T-14 | **P1** | Additional cutpoint methods (Liu, closest-to-(0,1), cost-based) | The app only offers Youden; clinical cutpoint choice often uses these alternatives. | Pure Python from the ROC coordinates; add CIs and a comparison table. | S (2–4 d) |
| ✅ T-15 | **P1** | Conditional Poisson / case-crossover analysis (conditional logistic via `survival::clogit`) | The case-crossover design page exists (`study_designs.json`) but no analysis is registered. | `survival::clogit` or conditional Poisson; add case/control-period roles. | S (2–4 d) |
| T-16 | **P1** | Landmark analysis | Standard for time-dependent covariates and immortal-time avoidance in survival. | `survival` is bundled; add landmark time, eligibility at landmark, KM/log-rank/Cox after landmark. | M (4–7 d) |
| T-17 | **P1** | MaxCombo / combination weighted log-rank | Useful when hazards are non-proportional; only single-weight weighted log-rank exists. | Implement the max-combo permutation test or add the `maxcombo` package. | M (5–10 d) |
| T-18 | **P2** | Joint model / Royston–Parmar flexible parametric survival | Advanced survival; useful when a longitudinal biomarker and survival are modelled together. | `JM`/`rstpm2`/`flexsurv` (new packages) or a staged implementation. | XL (20–40 d) |

### 1.2 Regression, psychometrics and diagnostics

| # | Priority | Missing analysis | Why add it | Feasible path | Burden |
|---|---|---|---|---|---|
| T-19 | **P2** | GAM / restricted cubic splines / fractional polynomials | The model builder has polynomial terms but no spline/GAM terms; non-linear dose–response is a common clinical need. | `rms` is bundled; add `mgcv` or use statsmodels GAM; expose spline terms and a predicted curve. | L (8–15 d) |
| T-20 | **P2** | Tweedie / hurdle regression | Count data with a point mass at zero or a Tweedie mean–variance relationship is common in health economics and utilization. | Zero-inflated Poisson/NB already exists; add `statmod`/`tweedie` or statsmodels Tweedie and a hurdle model. | M (4–7 d) |
| T-21 | **P2** | Beta-binomial / Dirichlet / multivariate probit | Better models for clustered proportions and correlated binary outcomes. | `VGAM`/`DirichletReg` (new) or custom MLE. | L (8–15 d) |
| T-22 | **P2** | Measurement invariance / network analysis / Rasch | Psychometrics currently has EFA/CFA/IRT/DIF but no invariance testing or network models. | `lavaan`/`mirt`/`psych` are bundled; add configural/metric/scalar invariance and partial-correlation networks. | L/XL (15–30 d) |
| ✅ T-23 | **P2** | Conger's kappa and PABAK | Agreement for multiple raters and prevalence-adjusted kappa; current set has Cohen/Fleiss/weighted/Gwet/Krippendorff. | Pure Python; add CIs and interpretation. | S (1–2 d) |
| T-24 | **P2** | Box's M, O'Brien, Harvey–Collier, Glejser/Park tests | Fills multivariate-homogeneity and specification-diagnostic gaps. | `biotools`/`car`/`lmtest` or custom formulas. | M (3–5 d) |
| ✅ T-25 | **P2** | Shapiro–Francia and Cramér–von Mises GOF | The normality/GOF family has Shapiro–Wilk, KS (now Lilliefors), AD, JB, D'Agostino; these are common alternatives. | `nortest`/`goftest` are bundled; add to the Normality group. | S (1–2 d) |
| T-26 | **P2** | Circular statistics: Watson–Williams, Kuiper, Rao spacing, circular correlation | Rayleigh/Watson U² exist; the rest of the circular toolkit is absent. | `circular` is bundled; add tests and a circular plot. | M (4–7 d) |
| ✅ T-27 | **P2** | Kendall's W / coefficient of concordance | Friedman reports/mentions W but there is no stand-alone multiple-rater concordance analysis. | Pure Python; report W, χ², df, p, and pairwise post-hoc. | S (1–2 d) |
| ✅ T-28 | **P2** | G-test of independence | G-test exists only for goodness of fit, not for contingency tables. | Pure Python; add to the categorical group next to chi-square/Fisher. | S (1–2 d) |
| T-29 | **P2** | Equivalence for correlation / ICC; non-inferiority for proportions/survival | TOST exists for means and proportions, but not for correlation/ICC; non-inferiority is continuous-only. | Reuse TOST/GLM/survival machinery; add margin inputs and one-sided tests. | M (5–10 d) |
| ✅ T-30 | **P2** | Cochran's Q post-hoc (pairwise McNemar; Holm and Bonferroni, no letter table) | The omnibus test exists but no corrected pairwise follow-up is registered. | Pure Python; McNemar with Bonferroni/Holm and a compact-letter table. | S (1–2 d) |
| T-31 | **P2** | IPD meta-analysis / multivariate meta-analysis / component NMA / network meta-regression | The meta module is strong but these evidence-synthesis extensions are missing. | `metafor`/`netmeta` are bundled; IPD needs a data-shape contract. | XL (25–50 d) |
| T-32 | **P2** | GARCH / VAR / cointegration / STL / Diebold–Mariano / intervention / state-space / PELT | Time-series coverage stops at ARIMA/ETS/decomposition/spectral; these are common applied extensions. | `statsmodels` (VAR, state space, STL), `forecast`/`urca`/`changepoint` (add). | XL (20–40 d) |
| T-33 | **P2** | Bayesian ordinal regression, Bayesian survival, Bayesian equivalence/ROPE, Bayesian assurance | Bayesian coverage is broad on core tests but not on these clinical designs. | `brms`/`rstanarm` or `BayesFactor`; assurance can reuse the power kernels. | L/XL (15–30 d) |
| T-34 | **P3** | Conditional inference trees / random forests / gradient boosting / causal forests | Prediction and variable-importance analyses are absent; scikit-learn is already installed. | Pure Python/scikit-learn; add cross-validation, importance, partial dependence. | M (6–12 d) |

### 1.3 Power / sample-size additions

These are calculator-level gaps, not full analyses:

| # | Priority | Missing calculator | Why add it | Burden |
|---|---|---|---|---|
| ✅ P-01 | **P1** | Non-inferiority/equivalence for survival (HR margin; Schoenfeld events, exponential survival with uniform accrual; matches rpact exactly, gsDesign's Lachin–Foulkes variance gives about 0.6% more events; checked by simulated Cox trials) | Common in oncology and device trials; parametric/log-rank power exists but not margin-based. | M (5–8 d) |
| ✅ P-02 | **P1** | RMST difference/ratio power (exponential survival, uniform accrual; checked by simulation) | Complements the existing RMST analysis. | S (2–4 d) |
| ✅ P-03 | **P2** | Ordinal outcome power (proportional odds, Whitehead variance; matches Hmisc `popower`; `posamsize` omits the (N/(N+1))² factor and is about 1% smaller; checked by simulated proportional-odds fits) | The app has many ordinal analyses but no ordinal power calculator. | M (4–7 d) |
| ✅ P-04 | **P2** | Multilevel/cluster longitudinal power (difference in slopes, 2- or 3-level, balanced and complete data; exact t on randomised units; checked by simulation; dropout over visits is not modelled) | Cluster RCT and stepped-wedge exist; longitudinal mixed-model power is missing. | M (5–8 d) |
| ✅ P-05 | **P2** | GEE power (continuous outcome, exchangeable correlation, time-averaged mean or slope) | Complements the GEE analysis. | S (2–4 d) |
| ✅ P-06 | **P2** | Prediction-model sample size extensions (external validation for binary outcomes added via `pmvalsampsize`; time-to-event development was already covered; pmvalsampsize 0.1.0 has no continuous/survival validation) | `pmsampsize` exists; add external validation and time-to-event variants if not covered. | S (2–4 d) |
| ✅ P-07 | **P2** | NMA power (A vs B through a common comparator plus optional direct trials, known τ, consistency; variance matches netmeta with `tau.preset`; general network shapes are not covered) | No sample-size path for network meta-analysis. | M (4–7 d) |
| ✅ P-08 | **P2** | Partial-AUC and ICC power (ICC: exact F, checked by simulation. Partial AUC: binormal model, empirical pAUC as in pROC, delta-method variance within about 2% of simulation; marked Approximate) | ROC/AUC power exists; partial AUC and ICC power are absent. | M (4–7 d) |
| ✅ P-09 | **P3** | Bayesian assurance (normal prior on d or log HR, O'Hagan closed form, checked by Monte Carlo; reports when the target exceeds the prior probability of benefit) | The Bayesian analyses exist; assurance is the missing planning counterpart. | M (5–8 d) |

---

## 2. Missing chart types

The **Graph Builder** has 57 entries (56 unique; Pareto is listed twice). The
**Graph Explorer** has 76 teaching graphs. "Builder" below means the chart is
missing from the main user-data chart surface; "Explorer" means a teaching
version exists and could be promoted or adapted.

### 2.1 Clinical / diagnostic / survival

| # | Priority | Chart | Status | Why add it | Burden |
|---|---|---|---|---|---|
| ✅ C-01 | **P1** | Precision–recall curve | Explorer only | Complements ROC when events are rare; `sklearn`/R data already exist. | S (1–2 d) |
| ✅ C-02 | **P1** | Calibration plot | Explorer only | The calibration analysis exists; the Builder has no plot. | S (1–2 d) |
| ✅ C-03 | **P1** | Decision curve | Neither | `r_decision_curve` exists; a net-benefit plot is the missing visual. | S (2–3 d) |
| ✅ C-04 | **P1** | Confusion matrix heatmap | Explorer only | Diagnostic accuracy tables exist; a matrix is the expected visual. | S (1 d) |
| ✅ C-05 | **P1** | Threshold / sensitivity–specificity plot | Explorer only | Pairs with ROC and Youden/Liu cutpoints. | S (1–2 d) |
| ✅ C-06 | **P1** | Fagan nomogram | Neither | `fagan` analysis exists; visual post-test probability is missing. | S (1–2 d) |
| ✅ C-07 | **P1** | Nelson–Aalen cumulative hazard | Explorer only | `nelson_aalen` analysis exists; Builder only has KM. | S (1–2 d) |
| ✅ C-08 | **P1** | Cumulative incidence function / competing risks | Neither | CIF/Gray calculator exists in epidemiology; no chart or Analyze page. | S (2–3 d) |
| ✅ C-09 | **P1** | Cumulative hazard / RMST curve | Explorer has cumulative hazard; RMST neither | Complements KM/RMST analyses. | S (1–2 d) |
| ✅ C-10 | **P1** | Volcano plot | Neither | Useful for DIF, omics and many effect/p comparisons. | S (1–2 d) |
| C-11 | **P1** | Manhattan plot | Neither | Standard for genomic association; generic position/effect/p roles. | M (2–4 d) |
| ✅ C-12 | **P1** | ROC comparison / DeLong curves | Neither | `r_roc_compare` exists; only single ROC is charted. | S (2–3 d) |

### 2.2 Meta-analysis and multivariate

| # | Priority | Chart | Status | Why add it | Burden |
|---|---|---|---|---|---|
| ✅ C-13 | **P1** | Meta-analysis funnel plot | Explorer only | The Builder's "Funnel Chart" is a stage funnel, not a meta-analysis funnel. | S (2–3 d) |
| ✅ C-14 | **P1** | Galbraith radial plot | Explorer only | Pairs with the forest/funnel output. | S (2–3 d) |
| ✅ C-15 | **P1** | Baujat plot | Explorer only | Highlights studies driving heterogeneity. | S (2–3 d) |
| ✅ C-16 | **P1** | Leave-one-out forest plot | Builder has a generic forest; LOO variant is Explorer only | Sensitivity analysis is already computed. | S (1–2 d) |
| C-17 | **P1** | NMA network graph | Neither | `netmeta` output exists; a network geometry plot is missing. | M (3–5 d) |
| ✅ C-18 | **P1** | PCA biplot (added to the PCA analysis) | Explorer has a PCA scatter, not a biplot | PCA analysis exists; scores + loadings are the expected visual. | S (2–3 d) |
| C-19 | **P1** | Dendrogram | Neither | Hierarchical clustering exists; no tree view. | M (3–5 d) |
| C-20 | **P2** | Correlation-network / chord diagram | Neither | Useful for multivariate and psychometric structures. | M (3–5 d) |

### 2.3 SPC, time series and regression diagnostics

| # | Priority | Chart | Status | Why add it | Burden |
|---|---|---|---|---|---|
| ✅ C-21 | **P1** | X̄-S chart | Neither | X̄-R exists; X̄-S is the standard alternative for larger subgroups. | S (1–2 d) |
| ✅ C-22 | **P1** | np / c charts | Neither | p and u charts exist; np and c are the constant-size counterparts. | S (2–3 d) |
| ✅ C-23 | **P1** | EWMA / CUSUM charts | Neither | Both analyses exist; Builder has no control chart. | S (2–4 d) |
| C-24 | **P1** | Hotelling T² / MEWMA charts | Neither | Both analyses exist; no multivariate control chart in Builder. | M (2–4 d) |
| C-25 | **P1** | Zone / pre-control / short-run charts | Neither | Analyses exist; charts are missing. | M (4–6 d) |
| ✅ C-26 | **P1** | Acceptance-sampling OC curve (already drawn by the acceptance-sampling calculator) | Neither | Acceptance plans exist in the power calculator; an OC curve is expected. | S (2–3 d) |
| ✅ C-27 | **P1** | Tolerance-interval plot | Neither | `tolerance_interval` exists; no visual. | S (1–2 d) |
| C-28 | **P1** | Time-series decomposition / periodogram / cross-correlation / forecast fan | Builder has only ACF/PACF, run and calendar plots | The time-series analyses exist; their standard plots are missing. | L (8–12 d) |
| C-29 | **P1** | Regression diagnostics: residuals vs fitted, residual Q–Q, Cook's distance, leverage, partial residual, added-variable | Explorer has residuals vs fitted only | Model results exist; the other diagnostic plots are not first-class chart types. | M (4–7 d) |
| ✅ C-30 | **P2** | Lag plot / month plot / seasonal subseries (month plot = seasonal subseries) | Neither | Standard time-series diagnostics. | S (2–4 d) |

### 2.4 Agreement, composition and general charts

| # | Priority | Chart | Status | Why add it | Burden |
|---|---|---|---|---|---|
| ✅ C-31 | **P1** | Mountain plot / empirical Q–Q for method comparison | Neither | Complements Bland–Altman and Passing–Bablok. | S (1–2 d) |
| ✅ C-32 | **P1** | Bland–Altman percentage/ratio difference | Builder has classical Bland–Altman only | Needed when variability is proportional to magnitude. | S (1–2 d) |
| ✅ C-33 | **P1** | Likert diverging stacked bar | Neither | Standard for ordinal survey/quality items. | S (2–3 d) |
| C-34 | **P2** | Sankey / alluvial diagram | Explorer has Sankey; no alluvial anywhere | Shows flows between two/three categorical variables. | M (3–6 d) |
| C-35 | **P2** | Venn / Euler diagram | Explorer only | Set overlap for up to 3–4 sets. | M (3–5 d) |
| C-36 | **P2** | UpSet plot | Neither | Better than Venn for >4 sets. | M (4–6 d) |
| ✅ C-37 | **P2** | Marimekko / Mekko chart | Neither | Two categorical dimensions with widths and heights. | S (2–3 d) |
| ✅ C-38 | **P2** | Waffle chart | Neither | Parts of whole for a small number of categories. | S (1–2 d) |
| ✅ C-39 | **P2** | Bullet / gauge chart (bullet added; gauge not) | Neither | Target-versus-actual and KPI displays. | S (1–2 d) |
| ✅ C-40 | **P2** | Streamgraph / horizon chart (streamgraph added; horizon not) | Neither | Composition over time / compact time-series display. | S (2–4 d) |
| ✅ C-41 | **P2** | Slope / bump chart | Neither | Rank or category change between two/three time points. | S (1–2 d) |
| ✅ C-42 | **P2** | Sparkline | Neither | Compact in-table trend; useful for reports. | S (1–2 d) |
| C-43 | **P3** | Gantt / timeline | Neither | Study schedules and milestone tracking. | M (3–5 d) |

---

## 3. Missing study designs

These are reference pages for the **Study Designs** section. Each should name
the design, when it is used, its bias profile, assumptions, analysis path and a
worked example. Where an analysis is listed in §1, the design page should link to
it.

### 3.1 Clinical and epidemiological designs

| # | Priority | Missing design | Why add it | Analysis to link | Burden |
|---|---|---|---|---|---|
| ✅ D-01 | **P1** | Case-cohort study (page added; the Prentice case-cohort analysis (T-02) is not built yet) | Common in large cohorts with expensive exposure measurement; distinct from nested case-control. | Case-cohort Cox (T-02). | M (5–8 d) |
| ✅ D-02 | **P1** | Self-controlled case series (SCCS) (page added; the conditional Poisson analysis (T-03) is not built yet) | Standard vaccine/drug-safety design; within-person comparison. | Conditional Poisson (T-03). | M (5–8 d) |
| ✅ D-03 | **P1** | Test-negative design | Standard vaccine-effectiveness design; currently absent. | Test-negative logistic (T-04). | M (3–5 d) |
| ✅ D-04 | **P1** | Matched cohort study | Common alternative to case-control when follow-up is available. | Cox/logistic with matching; add matching diagnostics. | M (3–5 d) |
| ✅ D-05 | **P1** | Case-only study | Gene–environment interaction and some screening questions. | Logistic interaction; E-value/sensitivity. | M (3–5 d) |
| ✅ D-06 | **P1** | Case-case study | Compares subtypes to avoid control selection. | Multinomial/conditional logistic. | M (3–5 d) |
| ✅ D-07 | **P1** | Case-time-control study | Controls for time trends in case-crossover designs. | Conditional logistic + trend term. | L (6–10 d) |
| ✅ D-08 | **P1** | Prediction-model development/validation study | The app has prediction analyses but no design page describing the study. | `pmsampsize`, calibration, bootstrap validation. | M (4–7 d) |
| ✅ D-09 | **P2** | Twin / family study | Heritability and familial aggregation. | ICC/variance components. | M (4–7 d) |
| ✅ D-10 | **P2** | Mendelian randomization study (page added; the MR analyses (T-08) are not built yet) | Genetic instrument design; high demand. | IV/MR (T-07/T-08). | L (8–12 d) |
| ✅ D-11 | **P2** | Vaccine-effectiveness study | Broader than test-negative; includes cohort/screening designs. | Test-negative/cohort. | M (3–5 d) |

### 3.2 Quasi-experimental and causal designs

| # | Priority | Missing design | Why add it | Analysis to link | Burden |
|---|---|---|---|---|---|
| ✅ D-12 | **P1** | Interrupted time series (page added; dedicated ITS analysis (T-05) not built, segmented regression via Linear Models) | Policy/formulary/quality-improvement evaluation. | ITS (T-05). | M (5–8 d) |
| ✅ D-13 | **P1** | Regression discontinuity design (page added; the RDD analysis (T-06) is not built yet) | Threshold-based eligibility or exposure. | RDD (T-06). | L (8–12 d) |
| ✅ D-14 | **P1** | Instrumental variable / natural experiment (page added; the IV/2SLS analysis (T-07) is not built yet) | Mendelian randomization, preference-based instruments, policy instruments. | IV/2SLS (T-07). | M (5–7 d) |
| ✅ D-15 | **P1** | Synthetic control (page added; no synthetic-control analysis yet) | Single-treated-unit policy evaluation. | Synthetic control (add). | L (8–15 d) |
| ✅ D-16 | **P2** | Event-study difference-in-differences (page added; the event-study DiD analysis is not built yet) | Dynamic treatment effects and pre-trend testing; DiD exists but not the event-study form. | DiD event study (add). | M (4–7 d) |
| ✅ D-17 | **P2** | Before–after study | Simple quality-improvement design; missing as a formal page. | ITS/segmented regression. | S (2–4 d) |

### 3.3 Trial and adaptive designs

| # | Priority | Missing design | Why add it | Analysis to link | Burden |
|---|---|---|---|---|---|
| ✅ D-18 | **P1** | SMART (sequential multiple assignment randomized trial) | Adaptive treatment strategies; common in mental health/chronic disease. | Nested sequence analysis (add). | L (10–15 d) |
| ✅ D-19 | **P1** | Dose-escalation design (3+3, CRM, BOIN) (page added; no dose-escalation simulator yet) | Phase I oncology; the app has no early-phase design page. | Dose-escalation simulator/analysis. | L/XL (15–25 d) |
| ✅ D-20 | **P1** | Basket trial | One targeted therapy across tumour types. | Bayesian hierarchical borrowing. | L (10–20 d) |
| ✅ D-21 | **P1** | Umbrella trial | One disease, multiple biomarker-defined treatments. | Multi-arm/hierarchical analysis. | L (10–20 d) |
| ✅ D-22 | **P1** | Seamless phase II/III trial | Adaptive go/no-go and confirmatory stages. | Group-sequential/adaptive design. | L (10–20 d) |
| ✅ D-23 | **P1** | Cluster crossover trial | Cluster randomization with within-cluster crossover. | Cluster crossover power/analysis. | M (7–12 d) |
| ✅ D-24 | **P1** | External / historical control trial | Single-arm and externally controlled studies. | Propensity matching/weighting, bias assessment. | L (8–15 d) |
| ✅ D-25 | **P2** | Multi-arm multi-stage (MAMS) trial | Efficient multi-arm screening. | Group-sequential/adaptive design. | L (10–18 d) |
| ✅ D-26 | **P2** | Enrichment design | Biomarker-selected populations. | Subgroup/prediction analysis. | M (4–7 d) |
| ✅ D-27 | **P2** | Micro-randomized trial (MRT) (page added; the WCLS estimator is approximated with GEE) | Digital-health just-in-time adaptive interventions. | MRT causal effect (add). | L/XL (15–25 d) |
| ✅ D-28 | **P2** | Pragmatic / hybrid implementation trial | Effectiveness and implementation outcomes together. | Mixed-methods; cluster designs. | M (4–7 d) |
| ✅ D-29 | **P3** | Platform/master protocol | The adaptive/platform page exists but not the master-protocol family. | Adaptive design. | L (10–20 d) |
| ✅ D-30 | **P3** | Multi-arm response-adaptive randomization | Adaptive allocation; specialist. | Simulation operating characteristics. | L (10–20 d) |

### 3.4 Evidence synthesis and other designs

| # | Priority | Missing design | Why add it | Analysis to link | Burden |
|---|---|---|---|---|---|
| ✅ D-31 | **P2** | Diagnostic test accuracy meta-analysis | Different data structure and bias tool (QUADAS-2) from intervention meta-analysis. | `mada` DTA meta-analysis. | M (5–8 d) |
| ✅ D-32 | **P2** | Individual participant data (IPD) meta-analysis (page added; one-stage IPD via mixed models, two-stage via Meta-analysis) | Common in high-impact evidence synthesis. | IPD meta-analysis (T-31). | L/XL (15–30 d) |
| ✅ D-33 | **P2** | Rapid review / umbrella review / living review / realist review (four pages: rapid, umbrella, living and realist review) | Extends the existing review typology beyond the current systematic/narrative/scoping/critical pages. | Review workflow pages. | S (5–8 d) |
| ✅ D-34 | **P2** | Qualitative study designs (one page covering the five approaches) | Grounded theory, phenomenology, ethnography, case study, participatory action research. | Qualitative analysis guidance; no inferential engine. | M (5–10 d) |
| ✅ D-35 | **P2** | Mixed-methods study | Combining quantitative and qualitative strands. | Mixed-methods guidance. | S (2–4 d) |
| ✅ D-36 | **P2** | Delphi / consensus study | Guideline and core-outcome-set development. | Consensus metrics (content validity, agreement). | S (2–4 d) |
| ✅ D-37 | **P3** | Simulation study | Methodological evaluation of estimators/operating characteristics. | Code-based simulation; no new design engine. | M (4–7 d) |
| ✅ D-38 | **P3** | Bench / animal / in vitro study | Translational research designs; PREPARE/ARRIVE reporting. | Reporting checklist; descriptive analysis. | S (2–4 d) |

---

## 4. Already present — do not duplicate

The documentation is behind the code in several places. These already exist:

- **Complex samples / survey weights** — `r_complex_samples` (means, proportions,
  crosstabs, regression with strata/PSUs/FPC).
- **Cumulative incidence and Gray's test math** — `epidemiology.cumulative_incidence_competing`
  and `epidemiology.grays_test`; only the Analyze registration and chart are missing.
- **Decision curve, ROC comparison/DeLong, partial AUC, Youden cutpoint, NRI/IDI,
  Fagan, prediction validation/calibration** — `r_decision_curve`,
  `r_roc_compare`, `r_partial_auc`, `r_youden_index`, `nri_idi`, `fagan`,
  `r_prediction_validate`, `r_prediction_calibration`.
- **RMST, AFT, Fine-Gray, cause-specific hazards, time-dependent ROC, penalized Cox**
  — `r_rmst`, `r_aft`, `r_finegray`, `r_cause_specific`, `r_tdroc`,
  `r_penalized_cox`.
- **Mixed models, MMRM, GEE, GLMM, ordinal mixed, EMMs, missing-data patterns and
  multiple imputation** — `r_linear_mixed`, `r_mmrm`, `r_gee`, `r_glmm`,
  `r_ordinal_mixed`, `r_emmeans_compare`, `r_missing_patterns`,
  `r_multiple_imputation`.
- **SEM/CFA/growth/IRT/DIF/EFA/reliability/item analysis** — the `r_sem` family.
- **Causal matching, weighting, AIPW, mediation, DiD, DAG** — the `r_ps_*`,
  `r_aipw`, `r_mediation`, `r_did`, `r_dag` entries.
- **DOE**: full factorial, fractional factorial, Plackett–Burman, Box–Behnken,
  optimal D/I, Taguchi, definitive screening, mixture, space-filling and CCD
  already exist in the DOE page.
- **SPC**: Shewhart, EWMA, CUSUM, T², MEWMA, zone, pre-control, short-run,
  capability, Gage R&R, linearity, attribute agreement and Pareto already exist
  in Analyze; the **charts** are the missing part.
- **Effect sizes**: Cliff's delta, Vargha–Delaney, common-language effect sizes
  already exist in `effect_sizes_two_group`.
- **Zero-inflated Poisson/negative binomial** — `zero_inflated_regression`
  already supports both; only hurdle/Tweedie are missing.

---

## 5. Suggested first wave

If only ten things are added next, these give the most clinical value for the
least new infrastructure:

1. **Conditional logistic regression** (matched case-control).
2. **Cumulative incidence function + Gray's test** as an Analyze page and chart.
3. **Interrupted time series** (design page + segmented-regression analysis).
4. **Regression discontinuity** (design page + local-linear analysis).
5. **Instrumental variables / 2SLS** (design page + first-stage diagnostics).
6. **Self-controlled case series** and **test-negative design**.
7. **NMA node-splitting** (meta-analysis inconsistency).
8. **Brier score + calibration-in-the-large** in prediction results.
9. **Precision–recall, calibration, decision-curve and confusion-matrix charts**.
10. **SPC chart pack** (X̄-S, np, c, EWMA, CUSUM, T², MEWMA, zone/pre-control,
    acceptance OC, tolerance interval) using the existing analyses.

---

## 6. Related content gap: 50 analyses without a catalog page

Separate from missing methods, **50 registered analyses have no entry in
`REGISTRY_DETAILS`** (347 analyses vs 297 pages). These are mostly the Explore
graph/summary entries, the 17 Tabulation tables, post-hoc tests, method
comparison, laboratory QC, reference intervals, ROC criteria, spectral analysis,
Taguchi and the newer SPC charts. They should get catalog pages before or while
the new methods above are added, otherwise the Test Finder and Test Catalog will
continue to under-represent what the engine can run.

A complete list is available from:

```python
import analyzer, registry_details
analyses = {k for k, v in analyzer.TEST_REGISTRY.items()
            if v.get("kind") in ("dataset", "r") and not v.get("module")}
missing = sorted(analyses - set(registry_details.REGISTRY_DETAILS))
print(len(missing), missing)
```

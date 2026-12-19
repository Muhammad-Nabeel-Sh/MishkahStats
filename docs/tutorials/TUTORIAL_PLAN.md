# Tutorial and Lab Plan

This is the working plan for building a tutorial library around Mishkah
Stats. It turns the proposal into a checklist. Completed items are ticked
`[x]`; unchecked items are next in sequence.

All tutorials should use only the datasets bundled in
`engine/data/datasets/` plus the deterministic synthetic datasets created by
the engine (`clinical_example`, `mmrm_trial`, `competing_risks`, `dif_items`),
so they work in any installation with no downloads. (`penguins`, `geyser`,
`ToothGrowth`, `anscombe`, `titanic`, `car_crashes` and a few other legacy
examples are in the registry only when the old datasets folder is present, so
this plan uses embedded equivalents.)

## Three layers

| Layer | Audience | Length | Location | Style |
|---|---|---|---|---|
| **Instructor labs** | Lecturers and students | 45–90 min | `docs/course/` | Learning goals, guided steps, discussion questions, instructor answers and marking notes |
| **Micro-tutorials** | Self-service users | 5–15 min | `docs/tutorials/<track>/` | Goal → exact steps → what to expect → common pitfalls → next steps |
| **Cheat sheets** | Everyone | 1 page | `docs/cheat-sheets/` | Dense reference (shortcuts, which test, model options, report formats, data folder) |

## Foundation checklist

- [x] Create `docs/tutorials/` structure and index (`README.md`)
- [x] Add instructor-lab template (`docs/course/_TEMPLATE.md`)
- [x] Add micro-tutorial template (`docs/tutorials/_TEMPLATE.md`)
- [x] Add tutorial validation test (`engine/tests_auto/test_tutorial_docs.py`) checking dataset IDs, metadata and relative links
- [x] Add `docs/cheat-sheets/` index (`README.md`)
- [x] Wire the manual, new labs, tutorials and cheat sheets into `mkdocs.yml`
- [x] Document authoring rules in `docs/tutorials/README.md`

## Instructor labs

Existing labs (already in `docs/course/`):

- [x] **Lab 1: Comparing two groups** — `mtcars`
- [x] **Lab 2: Regression and its diagnostics** — `mtcars`
- [x] **Lab 3: Survival analysis** — `lung`

New labs (45–90 minutes each; student tasks plus instructor answers):

- [x] **Lab 4: Data tour and data quality** — `clinical_example`
- [x] **Lab 5: Describing distributions and choosing summaries** — `iris`
- [x] **Lab 6: Cleaning data and handling missing values** — `nhanes`
- [x] **Lab 7: Categorical association and Simpson's paradox** — `ucb_admissions`
- [x] **Lab 8: One-way ANOVA and post-hoc comparisons** — `clinical_example`
- [x] **Lab 9: Two factors, interactions and marginal means** — `warpbreaks`
- [x] **Lab 10: Correlation, causation and within-group relationships** — `iris`, `mtcars`
- [x] **Lab 11: Multiple regression and diagnostics** — `us_arrests`, `mtcars`
- [x] **Lab 12: Logistic regression and prediction** — `pima_diabetes`, `heart_disease`
- [x] **Lab 13: Count regression, Poisson vs negative binomial** — `quine_absence`, `warpbreaks`
- [x] **Lab 14: Repeated measures and mixed models** — `sleepstudy`, `orthodont`
- [x] **Lab 15: MMRM, dropout and multiple imputation** — `mmrm_trial`
- [x] **Lab 16: Competing risks and survival extensions** — `competing_risks`
- [x] **Lab 17: Diagnostic accuracy and clinical utility** — `asah_biomarkers`, `heart_disease`
- [x] **Lab 18: Agreement and reliability** — `psych_diagnoses`, `lab_method_comparison`
- [x] **Lab 19: Psychometrics: reliability → EFA → CFA** — `holzinger_swineford`
- [x] **Lab 20: IRT and differential item functioning** — `lsat6`, `dif_items`
- [x] **Lab 21: Meta-analysis from question to forest plot** — `bcg_meta`
- [x] **Lab 22: Bayesian thinking and Bayes factors** — `mtcars`, `warpbreaks`
- [x] **Lab 23: Survey sampling, weights and complex samples** — `survey_api_strat`, `survey_api_clus1`
- [x] **Lab 24: Data Tables mini-studies** — data entered in the lab
- [x] **Lab 25: Data validation and regulated-style checks** — `clinical_example`
- [x] **Lab 26: SPC and process capability** — `spc_subgroups`, `spc_individuals`
- [x] **Lab 27: Measurement systems and DOE** — `gage_rr`, `attribute_agreement`, `doe_factorial`, `doe_rsm`
- [x] **Lab 28: Reporting and reproducibility capstone** — `clinical_example`
- [x] **Lab 29: Automation capstone** — `mtcars`, `bcg_meta`, `lab_qc_controls`
- [x] **Lab 30: Module authoring workshop** — `engine/modules/weighted_kappa`

## Micro-tutorial library

Each item is a 5–15 minute task page under `docs/tutorials/`.

### Track A — First steps and data

- [x] Choose and open a dataset (`mtcars`)
- [x] Importing CSV with delimiters, decimals, encodings and missing codes
- [x] Importing SPSS, Stata and SAS files and checking labels (`ucb_admissions`/exported file)
- [x] Variable View: labels, value labels, types and missing codes (`clinical_example`)
- [x] Fixing a wrong column type (`nhanes` or created data)
- [x] Filter Cases vs Select Cases (`clinical_example`)
- [x] Split File and Weight Cases (`ucb_admissions`, `clinical_example`)
- [x] Finding missing values with Missing Values Report (`nhanes`)
- [x] Multiple imputation in 5 minutes (`nhanes`)
- [x] Wide → Long with variable groups (`warpbreaks`/created data)
- [x] Creating and using multiple-response sets (created data)
- [x] Exporting CSV, Excel, SPSS, Stata, SAS XPT and Parquet (`iris`)

### Track B — Descriptives and exploration

- [x] Summary statistics in 60 seconds (`iris`)
- [x] Histogram, boxplot and violin in Graph Builder (`iris`)
- [x] Check data: reading the readiness scan (`clinical_example`)
- [x] Frequency tables, crosstabs and Table 1 in Tabulation (`clinical_example`)
- [x] Means with confidence intervals (`clinical_example`)
- [x] Interpreting Q-Q plots and skewness (`iris`)
- [x] Nested one-way ANOVA in Data Tables (created data)

### Track C — Group comparisons and categorical data

- [x] Independent t-test vs Welch's (`mtcars`)
- [x] Mann-Whitney U when normality fails (`clinical_example`/`mtcars`)
- [x] One-way ANOVA + Tukey HSD (`clinical_example`)
- [x] Kruskal-Wallis + Dunn/Bonferroni (`clinical_example`)
- [x] Paired t-test vs Wilcoxon signed-rank (`sleepstudy` derived/created data)
- [x] Chi-square vs Fisher's exact (`clinical_example`/`ucb_admissions`)
- [x] 2×2 odds ratio, risk ratio and NNT (`clinical_example`, Study Designs Epi Calculator)
- [x] Correlation: Pearson vs Spearman vs Kendall (`iris`, `mtcars`)

### Track D — Regression and models

- [x] Linear regression in the model builder (`mtcars`)
- [x] What Type I/II/III sums of squares do to your p-value (`warpbreaks`)
- [x] Logistic regression and odds ratios (`pima_diabetes`)
- [x] Poisson vs negative binomial (`quine_absence`, `warpbreaks`)
- [x] Random slopes in Mixed Models (`sleepstudy`)
- [x] MMRM covariance structures (`mmrm_trial`)
- [x] GEE vs mixed models (`dietox`)
- [x] Cox regression + proportional hazards (`lung`/`veteran`)
- [x] Competing risks (`competing_risks`)
- [x] Model comparison with AIC/BIC and blocks (`us_arrests`)
- [x] Estimated marginal means and interactions (`warpbreaks`)
- [x] Multiple imputation inside a model (`nhanes`)

### Track E — Clinical, diagnostic and laboratory

- [x] ROC and optimal cut-off (`asah_biomarkers`)
- [x] Calibration and decision curves (`heart_disease`/`gbsg`)
- [x] Kappa vs Gwet's AC1 (`psych_diagnoses`)
- [x] Bland-Altman and proportional bias (`lab_method_comparison`)
- [x] Reference intervals CLSI EP28 (`reference_interval_alt`)
- [x] Laboratory QC and Westgard rules (`lab_qc_controls`)
- [x] Designing a simple clinical study: power and sample size
- [x] E-value and unmeasured confounding (Study Designs Epi Calculator)

### Track F — Psychometrics and measurement

- [x] McDonald's omega vs Cronbach's alpha (`big5_personality`)
- [x] Item analysis and removing weak items (`big5_personality`)
- [x] EFA with parallel analysis (`holzinger_swineford`)
- [x] CFA with lavaan syntax (`holzinger_swineford`)
- [x] IRT: Rasch and 2PL (`lsat6`)
- [x] DIF in 10 minutes (`dif_items`)
- [x] ICC model choices: ICC(1,1), ICC(2,1), ICC(3,1) (`lab_method_comparison`)
- [x] SEM path model basics (`holzinger_swineford`)

### Track G — Evidence synthesis and Bayesian analysis

- [x] Pairwise meta-analysis from events/totals (`bcg_meta`)
- [x] Heterogeneity: I², Q and tau² (`bcg_meta`)
- [x] Subgroup analysis by latitude (`bcg_meta`)
- [x] Meta-regression (`bcg_meta`)
- [x] Publication bias and trim-and-fill (`bcg_meta`)
- [x] Leave-one-out sensitivity (`bcg_meta`)
- [x] Diagnostic accuracy meta-analysis (entered 2×2 data)
- [x] Network meta-analysis from contrast data (entered contrasts)
- [x] Adding a Bayes factor to a t-test (`mtcars`)
- [x] Bayesian regression and all-subsets comparison (`mtcars`)
- [x] Prior sensitivity: changing `rscale` (`mtcars`)

### Track H — Quality, DOE and reliability

- [x] Xbar-R and I-MR control charts (`spc_subgroups`, `spc_individuals`)
- [x] EWMA and CUSUM charts (`spc_individuals`)
- [x] p, np, c and u charts (`spc_attribute`, `spc_defects`)
- [x] Process capability Cp/Cpk/Pp/Ppk (`spc_individuals`)
- [x] Tolerance intervals (`spc_individuals`)
- [x] Hotelling T² and MEWMA (`spc_multivariate`)
- [x] Gage R&R (`gage_rr`)
- [x] Gage linearity and bias (`gage_linearity`)
- [x] Attribute agreement (`attribute_agreement`)
- [x] Factorial design analysis (`doe_factorial`)
- [x] Response surface analysis (`doe_rsm`)
- [x] Generate a DOE run sheet and create a dataset (Design of Experiments page)
- [x] Acceptance sampling plan (Power & Sample Size)
- [x] Reliability and survival for industrial data (`bearing_life`)

### Track I — Time series, dose–response and curve fitting

- [x] ACF/PACF and ARIMA forecasting (`air_passengers`)
- [x] Stationarity and ADF test (`air_passengers`)
- [x] Change point on the Nile flow (`nile_flow`)
- [x] Time series plots, run charts and calendar heatmaps (`air_passengers`)
- [x] Nonlinear curve fitting (`puromycin`)
- [x] 4-parameter logistic dose–response (`dose_response_4pl`)
- [x] Comparing curves (`puromycin`)

### Track J — Causal inference, multivariate and clustering

- [x] Propensity-score matching and weighting (`lalonde`)
- [x] Mediation and moderation (PROCESS model 4 / 1) (`clinical_example`)
- [x] PCA and factor analysis (`us_arrests`, `iris`)
- [x] K-means and hierarchical clustering (`iris`, `breast_cancer`)
- [x] Discriminant analysis (`iris`)
- [x] Correlation and network exploration (`brain_networks` only if bundled; otherwise `us_arrests`)

### Track K — Visualization and reporting

- [x] Graph Builder essentials (`iris`)
- [x] Making a publication figure (size, DPI, fonts)
- [x] Forest plot, ROC curve, Kaplan–Meier and Bland–Altman charts
- [x] Building Table 1 from the Report page (`clinical_example`)
- [x] Exporting Word, PDF, PowerPoint, HTML, LaTeX and Markdown
- [x] Adding references and managing table/figure numbering
- [x] Saving and verifying a project with **Verify**
- [x] Exporting ready-to-use code from any result

### Track L — Automation and extension

- [x] First Python script: `data`, `table`, `figure` (`clinical_example`)
- [x] `analyze()` every catalogue test from Python (`mtcars`)
- [x] DuckDB SQL inside a script (`nhanes`)
- [x] First R script with `sd_table`, `sd_figure`, `sd_plot` (`mtcars`)
- [x] Building and running a pipeline (`mtcars`)
- [x] Scheduling a weekly QC pipeline (`lab_qc_controls`)
- [x] Packaging and installing a module (weighted kappa example)
- [x] Command-line batch runs (`--run-script`, `--run-recipe`, `--run-batch`)

## Cheat sheets

- [x] Shortcut sheet by page
- [x] "Which analysis should I use?" decision flow
- [x] Model builder options at a glance (SS types, coding, EMMs)
- [x] Report export matrix
- [x] Data file formats and import/export
- [x] Where data lives and backup/restore
- [x] Desktop installation and updating essentials

## What makes a good tutorial

1. **Use bundled datasets** where possible, with the exact dataset name at the
   top.
2. **One primary outcome per tutorial** — decide a specific question or
   deliverable, not a feature tour.
3. **Show expected results.** Run the tutorial against the engine and put a
   short "What you should see" block (numbers, warnings, cautions). Keep the
   instructor answer key verified.
4. **Teach interpretation, not clicks.** Each lab should ask at least one
   "what would you report / what could change this conclusion?" question.
5. **Tie into safety nets:** link to **Validity & assumptions**,
   **Step-by-step explanation**, **Copy code** and the manual.
6. **Cross-link, don't duplicate.** Point to manual articles for concepts and
   focus on doing.
7. **Validate automatically:** `engine/tests_auto/test_tutorial_docs.py`
   checks tutorial dataset IDs against the embedded/synthetic sets, internal
   links and required metadata.
8. **Number and tag everything** (Intro / Core / Advanced, time estimate,
   dataset, manual chapter) and keep indexes in `docs/course/README.md`,
   `docs/tutorials/README.md` and `docs/cheat-sheets/README.md`. Add new
   sections to `mkdocs.yml` as pages are created.

## Suggested rollout

- **Phase 1 (fast wins):** foundation and validation; instructor labs 4–10;
  then micro-tutorial tracks A–C; shortcuts/analysis cheat sheets.
- **Phase 2:** clinical, agreement, psychometrics and meta-analysis labs
  (11–21) and micro-tutorials in D–G.
- **Phase 3:** quality/DOE, time series, causal/multivariate, automation,
  Bayesian and modules (labs 22–30; tracks H–L), remaining cheat sheets and
  optional video/walkthrough scripts.

## Execution sequence

Work down the checklists above in order. Each completed item is ticked in
this file once its page passes `test_tutorial_docs.py` and its relative links
resolve.

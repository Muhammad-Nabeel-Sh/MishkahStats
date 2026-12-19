# Tutorials

Short, task-based walkthroughs (5–15 minutes each) for Mishkah Stats users.
For instructor-led sessions see the [course labs](../course/README.md); for
concept explanations see the [user manual](../manual/README.md); for dense
one-page references see the [cheat sheets](../cheat-sheets/README.md). The
working plan and checklist live in [TUTORIAL_PLAN.md](TUTORIAL_PLAN.md).

All tutorials use datasets bundled with the app (the files under
`engine/data/datasets/` and the synthetic datasets created by the engine), so
nothing needs downloading. Each page states its level, time, dataset IDs and
manual links, and gives verified "What you should see" values.

## Tracks at a glance

| Track | Folder | Focus |
|---|---|---|
| **A — First steps and data** | [first-steps/](first-steps/) | Choosing datasets, importing/exporting, Variable View, missing values, reshaping, multiple-response sets |
| **B — Descriptives and exploration** | [descriptives/](descriptives/) | Summary statistics, graphs, readiness check, frequencies/crosstabs/Table 1, CIs, Q-Q plots, Data Tables |
| **C — Group comparisons and categorical data** | [comparisons/](comparisons/) | t/Welch, Mann–Whitney, ANOVA/Tukey, Kruskal–Wallis/Dunn, paired tests, chi-square/Fisher, 2×2 measures, correlation |
| **D — Regression and models** | [regression/](regression/) | Linear/GLM/count models, mixed/MMRM/GEE, Cox/competing risks, AIC/BIC/blocks, EMMs, multiple imputation |
| **E — Clinical, diagnostic and laboratory** | [clinical/](clinical/) | ROC/cut-offs, calibration/decision curves, kappa/AC1, Bland–Altman, reference intervals, lab QC, power, E-value |
| **F — Psychometrics and measurement** | [psychometrics/](psychometrics/) | Omega/alpha, item analysis, EFA, CFA, IRT, DIF, ICC, SEM path models |
| **G — Evidence synthesis and Bayesian** | [evidence/](evidence/) | Meta-analysis, heterogeneity, subgroup/meta-regression, bias, sensitivity, diagnostic/network meta-analysis, Bayes factors |
| **H — Quality, DOE and reliability** | [quality/](quality/) | SPC charts, capability, tolerance intervals, Hotelling/MEWMA, MSA, factorial/RSM, DOE generation, acceptance sampling, life data |
| **I — Time series, dose–response and curves** | [timeseries/](timeseries/) | ACF/PACF, ARIMA, stationarity, change point, time-series plots, nonlinear/4PL curves |
| **J — Causal inference, multivariate and clustering** | [causal-multivariate/](causal-multivariate/) | Propensity scores, mediation/moderation, PCA/factor analysis, clustering, discriminant analysis, correlation networks |
| **K — Visualization and reporting** | [reporting/](reporting/) | Graph Builder, publication figures, clinical charts, Table 1, report exports, references/numbering, Verify, Copy code |
| **L — Automation and extension** | [automation/](automation/) | Python/R scripts, `analyze()`, DuckDB SQL, pipelines, scheduler, module install, CLI batched runs |

## Track A — First steps and data

| Tutorial | Time |
|---|---|
| [Choose and open a dataset](first-steps/choose-and-open-dataset.md) | 5 min |
| [Importing CSV with delimiters, decimals, encodings and missing codes](first-steps/import-csv.md) | 10 min |
| [Importing SPSS, Stata and SAS files and checking labels](first-steps/import-spss-stata-sas.md) | 10–15 min |
| [Variable View: labels, value labels, types and missing codes](first-steps/variable-view-labels.md) | 10 min |
| [Fixing a wrong column type](first-steps/fix-column-type.md) | 5–10 min |
| [Filter Cases vs Select Cases](first-steps/filter-vs-select-cases.md) | 10 min |
| [Split File and Weight Cases](first-steps/split-file-weight-cases.md) | 10–15 min |
| [Finding missing values with Missing Values Report](first-steps/missing-values-report.md) | 5–10 min |
| [Multiple imputation in 5 minutes](first-steps/multiple-imputation.md) | 10–15 min |
| [Wide → Long with variable groups](first-steps/wide-to-long.md) | 10 min |
| [Creating and using multiple-response sets](first-steps/multiple-response-sets.md) | 10 min |
| [Exporting CSV, Excel, SPSS, Stata, SAS XPT and Parquet](first-steps/export-formats.md) | 5–10 min |

## Track B — Descriptives and exploration

| Tutorial | Time |
|---|---|
| [Summary statistics in 60 seconds](descriptives/summary-statistics.md) | 5 min |
| [Histogram, boxplot and violin in Graph Builder](descriptives/histogram-boxplot-violin.md) | 10 min |
| [Check data: reading the readiness scan](descriptives/check-data-readiness.md) | 5 min |
| [Frequency tables, crosstabs and Table 1 in Tabulation](descriptives/frequency-tables-crosstabs-table1.md) | 10–15 min |
| [Means with confidence intervals](descriptives/means-confidence-intervals.md) | 5–10 min |
| [Interpreting Q-Q plots and skewness](descriptives/qq-plots-skewness.md) | 10 min |
| [Nested one-way ANOVA in Data Tables](descriptives/nested-one-way-anova-data-tables.md) | 10–15 min |

## Track C — Group comparisons and categorical data

| Tutorial | Time |
|---|---|
| [Independent t-test vs Welch's](comparisons/independent-vs-welch-t.md) | 10 min |
| [Mann-Whitney U when normality fails](comparisons/mann-whitney.md) | 5–10 min |
| [One-way ANOVA + Tukey HSD](comparisons/one-way-anova-tukey.md) | 10 min |
| [Kruskal-Wallis + Dunn/Bonferroni](comparisons/kruskal-wallis-dunn.md) | 10 min |
| [Paired t-test vs Wilcoxon signed-rank](comparisons/paired-t-wilcoxon.md) | 10 min |
| [Chi-square vs Fisher's exact](comparisons/chi-square-fisher.md) | 10 min |
| [2×2 odds ratio, risk ratio and NNT](comparisons/risk-odds-nnt.md) | 10 min |
| [Correlation: Pearson vs Spearman vs Kendall](comparisons/correlation-pearson-spearman-kendall.md) | 10 min |

## Track D — Regression and models

| Tutorial | Time |
|---|---|
| [Linear regression in the model builder](regression/linear-regression-model-builder.md) | 10 min |
| [What Type I/II/III sums of squares do to your p-value](regression/ss-types.md) | 10–15 min |
| [Logistic regression and odds ratios](regression/logistic-regression-odds-ratios.md) | 10–15 min |
| [Poisson vs negative binomial](regression/poisson-vs-negative-binomial.md) | 10–15 min |
| [Random slopes in Mixed Models](regression/random-slopes-mixed.md) | 10–15 min |
| [MMRM covariance structures](regression/mmrm-covariance.md) | 10–15 min |
| [GEE vs mixed models](regression/gee-vs-mixed.md) | 10–15 min |
| [Cox regression + proportional hazards](regression/cox-ph.md) | 10–15 min |
| [Competing risks](regression/competing-risks.md) | 10–15 min |
| [Model comparison with AIC/BIC and blocks](regression/model-comparison-aic-bic.md) | 10 min |
| [Estimated marginal means and interactions](regression/emmeans-interactions.md) | 10–15 min |
| [Multiple imputation inside a model](regression/multiple-imputation-in-model.md) | 10–15 min |

## Track E — Clinical, diagnostic and laboratory

| Tutorial | Time |
|---|---|
| [ROC and optimal cut-off](clinical/roc-optimal-cutoff.md) | 10–15 min |
| [Calibration and decision curves](clinical/calibration-decision-curves.md) | 10–15 min |
| [Kappa vs Gwet's AC1](clinical/kappa-vs-gwet-ac1.md) | 10 min |
| [Bland-Altman and proportional bias](clinical/bland-altman-proportional-bias.md) | 10–15 min |
| [Reference intervals CLSI EP28](clinical/reference-intervals-clsi.md) | 10 min |
| [Laboratory QC and Westgard rules](clinical/lab-qc-westgard.md) | 10–15 min |
| [Designing a simple clinical study: power and sample size](clinical/power-sample-size.md) | 10 min |
| [E-value and unmeasured confounding](clinical/e-value-confounding.md) | 5–10 min |

## Track F — Psychometrics and measurement

| Tutorial | Time |
|---|---|
| [McDonald's omega vs Cronbach's alpha](psychometrics/omega-vs-alpha.md) | 10 min |
| [Item analysis and removing weak items](psychometrics/item-analysis.md) | 10 min |
| [EFA with parallel analysis](psychometrics/efa-parallel-analysis.md) | 10–15 min |
| [CFA with lavaan syntax](psychometrics/cfa-lavaan.md) | 10–15 min |
| [IRT: Rasch and 2PL](psychometrics/irt-rasch-2pl.md) | 10–15 min |
| [DIF in 10 minutes](psychometrics/dif.md) | 10–15 min |
| [ICC model choices: ICC(1,1), ICC(2,1), ICC(3,1)](psychometrics/icc-models.md) | 10 min |
| [SEM path model basics](psychometrics/sem-path-model.md) | 10–15 min |

## Track G — Evidence synthesis and Bayesian

| Tutorial | Time |
|---|---|
| [Pairwise meta-analysis from events/totals](evidence/pairwise-meta-analysis.md) | 10 min |
| [Heterogeneity: I², Q and tau²](evidence/heterogeneity.md) | 5–10 min |
| [Subgroup analysis by latitude](evidence/subgroup-latitude.md) | 10 min |
| [Meta-regression](evidence/meta-regression.md) | 10 min |
| [Publication bias and trim-and-fill](evidence/publication-bias.md) | 10 min |
| [Leave-one-out sensitivity](evidence/leave-one-out.md) | 5–10 min |
| [Diagnostic accuracy meta-analysis](evidence/diagnostic-meta-analysis.md) | 15 min |
| [Network meta-analysis from contrast data](evidence/network-meta-analysis.md) | 15 min |
| [Adding a Bayes factor to a t-test](evidence/bayes-factor-t-test.md) | 5–10 min |
| [Bayesian regression and all-subsets comparison](evidence/bayesian-regression-subsets.md) | 10–15 min |
| [Prior sensitivity: changing `rscale`](evidence/prior-sensitivity-rscale.md) | 5–10 min |

## Track H — Quality, DOE and reliability

| Tutorial | Time |
|---|---|
| [Xbar-R and I-MR control charts](quality/xbar-r-imr.md) | 10 min |
| [EWMA and CUSUM charts](quality/ewma-cusum.md) | 10 min |
| [p, np, c and u charts](quality/attribute-charts.md) | 10 min |
| [Process capability Cp/Cpk/Pp/Ppk](quality/capability.md) | 10 min |
| [Tolerance intervals](quality/tolerance-intervals.md) | 5–10 min |
| [Hotelling T² and MEWMA](quality/hotelling-mewma.md) | 10–15 min |
| [Gage R&R](quality/gage-rr.md) | 10–15 min |
| [Gage linearity and bias](quality/gage-linearity.md) | 10 min |
| [Attribute agreement](quality/attribute-agreement.md) | 10 min |
| [Factorial design analysis](quality/factorial-design-analysis.md) | 10–15 min |
| [Response surface analysis](quality/response-surface-analysis.md) | 10–15 min |
| [Generate a DOE run sheet and create a dataset](quality/generate-doe-run-sheet.md) | 10 min |
| [Acceptance sampling plan](quality/acceptance-sampling.md) | 5–10 min |
| [Reliability and survival for industrial data](quality/reliability-life-data.md) | 10–15 min |

## Track I — Time series, dose–response and curve fitting

| Tutorial | Time |
|---|---|
| [ACF/PACF and ARIMA forecasting](timeseries/acf-pacf-arima.md) | 10–15 min |
| [Stationarity and ADF test](timeseries/stationarity-adf.md) | 5–10 min |
| [Change point on the Nile flow](timeseries/change-point-nile.md) | 5–10 min |
| [Time series plots, run charts and calendar heatmaps](timeseries/time-series-plots.md) | 10 min |
| [Nonlinear curve fitting](timeseries/nonlinear-curve-fitting.md) | 10 min |
| [4-parameter logistic dose–response](timeseries/dose-response-4pl.md) | 10 min |
| [Comparing curves](timeseries/comparing-curves.md) | 10 min |

## Track J — Causal inference, multivariate and clustering

| Tutorial | Time |
|---|---|
| [Propensity-score matching and weighting](causal-multivariate/propensity-score-matching.md) | 15 min |
| [Mediation and moderation](causal-multivariate/mediation-moderation.md) | 15 min |
| [PCA and factor analysis](causal-multivariate/pca-factor-analysis.md) | 10–15 min |
| [K-means and hierarchical clustering](causal-multivariate/kmeans-hierarchical.md) | 10–15 min |
| [Discriminant analysis](causal-multivariate/discriminant-analysis.md) | 10 min |
| [Correlation and network exploration](causal-multivariate/correlation-network-exploration.md) | 10 min |

## Track K — Visualization and reporting

| Tutorial | Time |
|---|---|
| [Graph Builder essentials](reporting/graph-builder-essentials.md) | 10 min |
| [Making a publication figure](reporting/publication-figure.md) | 10 min |
| [Forest plot, ROC curve, Kaplan–Meier and Bland–Altman charts](reporting/clinical-charts.md) | 10–15 min |
| [Building Table 1 from the Report page](reporting/table1-report.md) | 10 min |
| [Exporting Word, PDF, PowerPoint, HTML, LaTeX and Markdown](reporting/report-exports.md) | 10 min |
| [Adding references and managing table/figure numbering](reporting/references-numbering.md) | 10 min |
| [Saving and verifying a project with Verify](reporting/save-verify-project.md) | 10 min |
| [Exporting ready-to-use code from any result](reporting/export-code.md) | 5–10 min |

## Track L — Automation and extension

| Tutorial | Time |
|---|---|
| [First Python script: data, table, figure](automation/first-python-script.md) | 10 min |
| [`analyze()` every catalogue test from Python](automation/analyze-catalogue-python.md) | 10 min |
| [DuckDB SQL inside a script](automation/duckdb-sql-script.md) | 10 min |
| [First R script with sd_table, sd_figure, sd_plot](automation/first-r-script.md) | 10 min |
| [Building and running a pipeline](automation/building-running-pipeline.md) | 10 min |
| [Scheduling a weekly QC pipeline](automation/scheduling-weekly-qc.md) | 10 min |
| [Packaging and installing a module](automation/package-install-module.md) | 10 min |
| [Command-line batch runs](automation/cli-batch-runs.md) | 10 min |

## Creating a tutorial

1. Copy [_TEMPLATE.md](_TEMPLATE.md) into the appropriate track folder (for
   example `docs/tutorials/first-steps/choose-and-open-dataset.md`).
2. Fill in the metadata line: **Level**, **Time**, **Datasets**, **Manual
   links**. Use backticked dataset IDs from the bundled set; for data created
   in the tutorial write `**Datasets:** none (created in the tutorial)` (do not
   put unlisted dataset names/backticks on that line).
3. Keep one primary outcome, use exact menu/button names, and add verified
   "What you should see" values.
4. Add the page to this index and to `mkdocs.yml`.
5. Run `engine\.venv\Scripts\python.exe -m pytest engine\tests_auto\test_tutorial_docs.py -q`;
   the test checks dataset IDs, required metadata, index links and relative
   links.
6. Tick the item in [TUTORIAL_PLAN.md](TUTORIAL_PLAN.md).

## Authoring rules

- One task and one outcome per page; link to the manual for background.
- Only bundled datasets; exact variable names.
- Show what success looks like, including warnings or caution panels.
- Mention the common pitfall and the next logical step.
- Use relative links (`../../manual/...`, `../../course/...`, sibling pages).
- Instructor lab answers must be verified with the engine; keep instructor
  answers in the `Instructor notes and answers` section.

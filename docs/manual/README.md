# Mishkah Stats — User Manual

This manual is written for people **using** Mishkah Stats to enter, explore and
report data. It walks through the app page by page, in the order most users meet
them. For developer and validation documentation, see the
[developer guide](../DEVELOPER.md), the [validation dossier](../VALIDATION.md),
and the [roadmap](../ROADMAP.md).

## Contents

| # | Article | What it covers |
|---|---|---|
| 1 | [Introduction and the interface](01-introduction-and-interface.md) | What Mishkah Stats is, starting the app, the navigation rail, and your first five-minute walkthrough |
| 2 | [Data entry and editing](02-data-entry.md) | Importing files, typing data by hand, the three dataset views, transforms, data-preparation steps and data-quality checks |
| 3 | [Running analyses](03-running-analyses.md) | The Analyze page, choosing an analysis, analysis dialogs, running and cancelling, summary-statistics input, model dialogs and data-preparation steps |
| 4 | [Reading results](04-reading-results.md) | The Output page, result headers, validity cautions, result blocks, step-by-step derivations, reproducible code, validation tiers and provenance |
| 5 | [Reports and graphs](05-reports-and-graphs.md) | Graph Builder, Graph Explorer, the Report builder, publication figures, page setup and exports, Tabulation |
| 6 | [Calculators and design tools](06-calculators-and-design-tools.md) | Power & Sample Size, Distributions, Meta-Analysis, Trial Design and Design of Experiments |
| 7 | [Reference pages](07-reference-pages.md) | Test Catalog, Test Finder, Glossary, Study Designs and Modules |
| 8 | [Projects and automation](08-projects-and-automation.md) | `.mishkah` projects and verification, Script editor, Pipelines, Run history, Scheduler and batch/CLI |
| 9 | [Choosing the right analysis](09-choosing-an-analysis.md) | Matching your question to an analysis family, checking assumptions, reading validity cautions, the Bayesian option and common mistakes |
| 10 | [Preparing and cleaning data](10-preparing-and-cleaning-data.md) | The 29 Data Preparation steps: filtering, recoding and computing, missing values and multiple imputation, reshaping, merging, sampling and validation |
| 11 | [Building regression models](11-model-builder.md) | The six model-builder dialogs: formulas, factor coding, sums of squares, marginal means and contrasts, mixed models, missing data, compatibility presets and save-back |
| 12 | [Data Tables: typed tables](12-data-tables.md) | The eight table layouts, entering and formatting data, fill series, replicate summaries, automatic and added analyses, and workspace saving |
| 13 | [Interpreting statistics](13-interpreting-statistics.md) | Plain-language guide to p-values, confidence intervals, effect sizes, reading tables and figures, cautions, validation tiers, Bayes factors and common misinterpretations |
| 14 | [Clinical, diagnostic and survival analysis](14-clinical-and-diagnostic-analysis.md) | Diagnostic accuracy and ROC, calibration, method comparison, reference intervals, laboratory QC, agreement, survival/Cox models and epidemiology calculators |
| 15 | [Troubleshooting and FAQ](15-troubleshooting-and-faq.md) | Engine offline, R runtime issues, run/save problems, data location and backup, updates, error-message table, FAQ and how to report a wrong result |
| 16 | [Scripting with Python](16-scripting-python.md) | The Script editor, the `statsdesk` SDK (`table`, `figure`, `analyze`, `sql`, `r_call`, `save_dataset`, `step`), work with pandas and examples |
| 17 | [Scripting with R](17-scripting-r.md) | R scripts in the bundled runtime: `sd_table`, `sd_figure` (ggplot2), `sd_plot`, `sd_show`, `sd_save`, and differences from Python |
| 18 | [Meta-analysis in depth](18-meta-analysis-in-depth.md) | All input modes and effect measures, models and estimators, subgroup/meta-regression, publication bias, sensitivity, network, diagnostic, dose–response, risk of bias, GRADE and RevMan |
| 19 | [Quality control and design of experiments](19-quality-control-and-doe.md) | SPC control charts, capability, tolerance intervals, MSA/Gage R&R, factorial/RSM/Taguchi/desirability analyses, the DOE designer page and acceptance sampling |
| 20 | [Publication tables and exports](20-publication-tables-and-exports.md) | Curated table sources, report blocks, numbering, templates, number styles, page setup, publication figures and export formats |
| 21 | [Graph cookbook](21-graph-gallery.md) | Chart-by-chart recipes for distributions, comparisons, relationships, composition, time series, clinical/diagnostic and SPC charts |
| 22 | [Common study workflows](22-common-workflows.md) | End-to-end recipes: two groups, ANOVA, repeated measures, regression, surveys, diagnostic accuracy, survival, agreement, meta-analysis, quality and planning |
| 23 | [Coming from SPSS, Stata, R or SAS](23-migrating-from-spss-stata-sas-r.md) | Import/export, task mapping, model-default presets and known differences, per-package quick starts and migration checklist |
| 24 | [Settings, shortcuts and your data](24-settings-shortcuts-and-data.md) | About screen, preferences, keyboard shortcuts, accessibility, data-folder layout, backups, privacy and resetting defaults |
| 25 | [Extending with modules](25-extending-with-modules.md) | Installing trusted modules, the manifest and entry-function contract, a complete example module, packaging/testing checklist and limits |
| 26 | [For instructors](26-for-instructors.md) | Course kit, bundled datasets, classroom-friendly pages, lesson flows, reproducible coursework with Verify and setup notes |
| 27 | [Bayesian analysis](27-bayesian-analysis.md) | Bayes factors and Jeffreys labels, the Bayesian checkbox on core tests, all dedicated Bayesian analyses, priors, posterior summaries, reporting |
| 28 | [Agreement and psychometrics](28-agreement-and-psychometrics.md) | Kappa family, ICC, Bland–Altman/SEM–MDC, method comparison, reliability omega/alpha, EFA, CFA/SEM, IRT, DIF and cautions |
| 29 | [What's new](29-whats-new.md) | User-oriented summary of recent releases, reliability fixes, validation tiers, known limitations and release links |

## Related reading

- [Getting started](../guide/getting-started.md) — the three-step workflow.
- [Data, cases and formats](../guide/data.md) — detailed notes on formats,
  multiple-response sets, sampling and restructuring.
- [The model builder](../guide/model-builder.md) and
  [Reports and code](../guide/reporting.md) — guides to model dialogs and
  publication output.
- [Writing an analysis module](../guide/modules.md) — extending the app.

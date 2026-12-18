# Course kit

Instructor-led labs of about one teaching hour each, using the datasets
bundled with the app (no files to distribute). Each lab states its learning
goals, walks through the analysis, asks questions that need judgement rather
than button-pressing, and gives verified answers for the instructor (computed
with the app; your numbers should match to the decimals shown).

Suggested use: students work in pairs, then save the session as a project
(`.mishkah`) and hand it in. The instructor opens it and presses **Verify** on
the Output page to see that every result reproduces.

## Available labs

| Lab | Topic | Dataset(s) | Level |
|---|---|---|---|
| [1](lab1-comparing-groups.md) | Comparing two groups; assumptions; effect sizes | `mtcars` | Intro |
| [2](lab2-regression.md) | Multiple regression and its diagnostics | `mtcars` | Core |
| [3](lab3-survival.md) | Kaplan-Meier curves and Cox regression | `lung` | Core |
| [4](lab04-data-tour-and-quality.md) | Data tour and data quality | `clinical_example` | Intro |
| [5](lab05-describing-distributions.md) | Describing distributions and choosing summaries | `iris` | Intro |
| [6](lab06-cleaning-and-missing-data.md) | Cleaning data and handling missing values | `nhanes` | Core |
| [7](lab07-categorical-and-simpson.md) | Categorical association and Simpson's paradox | `ucb_admissions` | Core |
| [8](lab08-one-way-anova.md) | One-way ANOVA and post-hoc comparisons | `clinical_example` | Core |
| [9](lab09-two-way-anova-and-interactions.md) | Two factors, interactions and marginal means | `warpbreaks` | Core |
| [10](lab10-correlation-causation.md) | Correlation, causation and within-group relationships | `iris`, `mtcars` | Core |
| [11](lab11-multiple-regression.md) | Multiple regression and diagnostics | `us_arrests`, `mtcars` | Core |
| [12](lab12-logistic-regression.md) | Logistic regression and prediction | `pima_diabetes`, `heart_disease` | Core |
| [13](lab13-count-regression.md) | Count regression: Poisson vs negative binomial | `quine_absence` | Core |
| [14](lab14-repeated-measures-mixed-models.md) | Repeated measures and mixed models | `sleepstudy` | Advanced |
| [15](lab15-mmrm-dropout-missing.md) | MMRM, dropout and multiple imputation | `mmrm_trial` | Advanced |
| [16](lab16-competing-risks.md) | Competing risks and survival extensions | `competing_risks` | Advanced |
| [17](lab17-diagnostic-accuracy.md) | Diagnostic accuracy and clinical utility | `asah_biomarkers`, `heart_disease` | Core |
| [18](lab18-agreement-reliability.md) | Agreement and reliability | `psych_diagnoses`, `lab_method_comparison` | Core |
| [19](lab19-psychometrics-efa-cfa.md) | Psychometrics: reliability → EFA → CFA | `holzinger_swineford` | Advanced |
| [20](lab20-irt-and-dif.md) | IRT and differential item functioning | `lsat6`, `dif_items` | Advanced |
| [21](lab21-meta-analysis.md) | Meta-analysis from question to forest plot | `bcg_meta` | Core |
| [22](lab22-bayesian-analysis.md) | Bayesian thinking and Bayes factors | `mtcars`, `warpbreaks` | Core |
| [23](lab23-survey-sampling.md) | Survey sampling, weights and complex samples | `survey_api_strat`, `survey_api_clus1` | Core |
| [24](lab24-data-tables-mini-studies.md) | Data Tables mini-studies | created in the lab | Intro |
| [25](lab25-data-validation.md) | Data validation and regulated-style checks | `clinical_example` | Core |
| [26](lab26-spc-and-capability.md) | SPC and process capability | `spc_subgroups`, `spc_individuals` | Core |
| [27](lab27-msa-and-doe.md) | Measurement systems and DOE | `gage_rr`, `gage_linearity`, `attribute_agreement`, `doe_factorial`, `doe_rsm` | Advanced |
| [28](lab28-reporting-reproducibility-capstone.md) | Reporting and reproducibility capstone | `clinical_example` | Core |
| [29](lab29-automation-capstone.md) | Automation capstone | `mtcars`, `bcg_meta`, `lab_qc_controls` | Core |
| [30](lab30-module-authoring.md) | Module authoring workshop | `clinical_example`, `engine/modules/weighted_kappa` | Advanced |

All labs use the instructor template ([_TEMPLATE.md](_TEMPLATE.md)) with
verified answers and teaching notes. Each lab's dataset IDs are embedded or
engine-synthetic, so no downloads are required.

## Related materials

- [Micro-tutorials](../tutorials/README.md) — 5–15 minute self-service tasks.
- [Cheat sheets](../cheat-sheets/README.md) — one-page references.
- [User manual](../manual/README.md) — concept and feature articles.
- [Tutorial and lab plan](../tutorials/TUTORIAL_PLAN.md) — checklist and authoring rules.

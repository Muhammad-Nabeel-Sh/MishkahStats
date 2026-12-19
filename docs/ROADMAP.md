# Roadmap and status

**Updated:** 2026-12-19, for the 1.0 release. ✅ marks a finished step.

This is the single place for what Mishkah Stats can do, what is still missing and
what the 1.0 release needs. Two companion documents:
[VALIDATION.md](VALIDATION.md) gives the evidence that the numbers are right, and
[DEVELOPER.md](DEVELOPER.md) explains how the app is built, run and released.

It replaces the earlier review, backlog and audit documents (critical review,
competitive audit, additions backlog, missing-tests status, data-tables audit, test
finder audit and the report-builder plan). Their open items are below; finished items
are kept only where they explain what the app now does.

---

## 1. Where the app stands

| Inventory | Count |
|---|---:|
| Built-in analyses | 357 (239 in Python, 118 in R) |
| Python analyses whose numbers now come from R, with a Python fallback | 95 |
| Data-preparation steps | 29 |
| Test Catalog pages | 357 (one for every analysis) |
| Graph Builder chart types | 87 |
| Graph Explorer teaching graphs | 76 |
| Power and sample-size calculators | 46, plus 8 trial-design calculators |
| Study-design reference pages | 71 |
| Analyses that run from summary statistics | 48 |

The counts come from the registry (`analyzer.TEST_REGISTRY`),
`registry_details.REGISTRY_DETAILS`, `graph_builder.CHARTS_BY_CATEGORY`,
`graphs.GRAPHS_BY_ID`, `calculators.power.SPEC`,
`calculators.trial_design` and `engine/data/study_designs.json`. The README and
website quote the same numbers, and `tests_auto/test_website_numbers.py` keeps them
in step.

**Settled since the first review (October 2026).** Each of these was a gap and is
now done:

- ✅ **Security.** A per-launch bearer token, strict CORS and Host checks, and guarded
  SQL and filters. A malicious web page cannot reach the engine (tested).
- ✅ **Provenance.** Every result records the engine, packages, versions and seed. A
  fallback from R to Python is visible on the result.
- ✅ **Persistence.** `.mishkah` projects hold datasets, results, analysis specs and
  notes, with autosave. Opening a project re-runs every analysis and lists any
  number that changed. There is an append-only, hash-chained audit trail with
  signatures.
- ✅ **Speed.** A persistent R worker pool (a warm t-test on 10k rows takes about 0.14 s),
  a concurrent job queue with cancellation, and binary column transport.
- ✅ **Models.**
  - Linear, generalized linear, mixed, generalized mixed, survival and GEE models
    share one specification: factors, interactions, nesting, contrasts, SS I/II/III,
    marginal means, blocks, robust SEs, save-back and a prediction profiler.
  - SPSS/SAS/Stata/R compatibility presets.
  - Multiple imputation with pooling, including MNAR sensitivity and imputation that
    respects interactions.
  - Complex samples, Custom Tables, PROCESS models, a Bayesian option on the core
    tests, and DOE, SPC, MSA, reliability and time-series depth.
- ✅ **Reporting.** Whole-report export to Word, PowerPoint, HTML, Markdown, LaTeX and
  PDF. Every result has runnable R or Python code, journal figure themes and
  number styles (APA 7, AMA, NEJM).
- ✅ **Regulated use.**
  - SAS XPT import and export, and CDISC SDTM/ADaM checks.
  - IQ/OQ reports.
  - Release defaults locked per release ([VALIDATION.md §5](VALIDATION.md#5-release-defaults)).
- ✅ **Updates.** Signed in-app updates.
  - The update must be signed for the exact version the manifest announces.
  - An older release cannot replace the published manifest.
  - Signature failures are reported as such.
- ✅ **Audits.** The statistical and factual audit of 2026-12-11 is fixed
  (S-01–S-18, T-01–T-18, D-01–D-10). So are the power-calculator and test-finder
  audits. See [VALIDATION.md §2](VALIDATION.md#2-audits-and-what-they-fixed).

---

## 2. The road to 1.0

The next public release is **1.0.0**, not another beta. It has to be stable, and
every number it reports must be checked against an independent reference.

| # | Step | State |
|---|---|---|
| 1 | Finish the spreadsheet fixes: row and column changes reach the dataset where they were made, and rows stay addressable after deletes | ✅ Done (branch `v1-fixes`) |
| 2 | Merge `audit-fixes` (PR #15) and `v1-fixes` into `main` | ✅ Both merged |
| 3 | Harden the updater and release pipeline: version-bound signatures, manifest guard, pinned third-party actions, MSI versions for release candidates and 1.x | ✅ Done. Tag builds run in the GitHub environment `release`, which only `v*` tags may use; the signing secrets are to be copied into it and the repository-level copies removed (the repository owner) |
| 4 | Decide the 1.0 scope (below) | Open: the maintainer's decision |
| 4a | Check the learning materials (manual, labs, tutorials, cheat sheets) against the app, fix the engine bugs found, and publish them as the Learn portal on the website and in the app | ✅ Done (branch `v1-fixes`) |
| 5 | Validation pass: bring the 15 experimental analyses to cross-checked, or label them clearly; regenerate the dossier for 1.0 ([VALIDATION.md §3](VALIDATION.md#3-what-is-still-open)) | Open |
| 6 | Release-candidate rehearsal: tag `v1.0.0-rc.1`, install on clean Windows, macOS and Ubuntu machines, update from the last beta | `v1.0.0-rc.1` tagged; clean-machine installs open. 0.9.0-beta.2 has no updater, so beta users reinstall by hand |
| 7 | Release 1.0.0 | Open |

**Recommended 1.0 scope.** Ship what exists, validated. Everything in §3 goes into
1.x releases. The 50 missing catalog pages (§3.7), which had to come before 1.0
because the Test Finder and Test Catalog cannot recommend what they do not
describe, are written.

### Blocked (needs the maintainer, other machines or outside output)

1. **Code signing.** Windows Authenticode and Apple notarization need certificates.
   Until then Windows SmartScreen warns, and macOS users open the app once with
   right-click → Open.
2. **Clean-machine installs** of every installer, and an update from the previous
   release.
3. **Golden outputs from SPSS, Stata or SAS**, plus MedCalc's and Prism's worked
   examples and the data and printed output of Field's *Discovering Statistics*.
   They need those programs or books.
4. **Publishing** the documentation site, the validation dossier per release and the
   JOSS paper draft (`paper/`).

---

## 3. Open work

Burden: **S** 1–2 developer-days, **M** 3–7, **L** 8–20, **XL** 20–50, **L/XL**
15–30. Estimates cover engine, dialog, results, tests and catalog text. They exclude
external validation, and they are not additive, because items share infrastructure.

### 3.1 Analyses not yet built

**Clinical, epidemiological and causal (P1)**

| # | Analysis | Path | Burden |
|---|---|---|---|
| T-01 | Matched case-control conditional logistic regression | The model already runs as *Case-Crossover Analysis* (`survival::clogit` on a stratum and a case flag). It needs its own entry, with matched-set roles, matched OR and Wald/LR tests. | S |
| T-02 | Case-cohort analysis (Prentice-weighted Cox) | `survival::coxph` with case-cohort weights | L |
| T-03 | Self-controlled case series | Conditional Poisson via `survival::clogit`, or the `SCCS` package | M |
| T-04 | Test-negative design (vaccine effectiveness) | Logistic regression of test result on vaccination, adjusted; reuse GLM | M |
| T-05 | Interrupted time series / segmented regression | Segmented OLS with level and slope changes and autocorrelation | M |
| T-06 | Regression discontinuity | Local linear regression with bandwidth choice and robust bias correction (`rdrobust`, new) | L |
| T-07 | Instrumental variables / 2SLS | `AER::ivreg` (bundled): first-stage F, weak-instrument and overidentification tests | M |
| T-08 | Mendelian randomization (IVW, MR-Egger, weighted median) | Summary-data IV estimators | L |
| T-10 | Win ratio / win probability | Python: all treated–control pairs compared by component in priority order, bootstrap CI | M |
| T-16 | Landmark analysis | `survival`: landmark time, eligibility at the landmark, KM, log-rank and Cox after it | M |
| T-17 | MaxCombo (combination weighted log-rank) | Max-combo permutation test, or the `maxcombo` package | M |

**Meta-analysis (P1)**

| # | Analysis | Path | Burden |
|---|---|---|---|
| T-11 | Network meta-analysis node-splitting and design-by-treatment inconsistency | `netmeta` (bundled) | M |
| T-12 | Diagnostic-accuracy meta-regression | Bivariate meta-regression with `metafor`/`mada` (bundled) | M |

**Specialist (P2–P3)**

| # | Analysis | Path | Burden |
|---|---|---|---|
| T-18 | Joint models; Royston–Parmar flexible parametric survival | `JM`, `rstpm2` or `flexsurv` (new) | XL |
| T-19 | GAM, restricted cubic splines, fractional polynomials | `rms` (bundled) or `mgcv`; spline terms in the model builder | L |
| T-20 | Tweedie and hurdle regression | statsmodels Tweedie; hurdle model | M |
| T-21 | Beta-binomial, Dirichlet, multivariate probit | `VGAM`/`DirichletReg` (new) or custom MLE | L |
| T-22 | Measurement invariance, network analysis, Rasch | `lavaan`, `mirt`, `psych` (bundled) | L/XL |
| T-24 | Box's M, O'Brien, Harvey–Collier, Glejser and Park tests | `car`, `lmtest` or the formulas | M |
| T-26 | Watson–Williams, Kuiper, Rao spacing, circular correlation (Rayleigh and Watson U² exist) | `circular` (bundled) | M |
| T-29 | Equivalence for correlation and ICC; non-inferiority for proportions and survival | Reuse the TOST, GLM and survival code with margin inputs | M |
| T-31 | IPD, multivariate and component network meta-analysis; network meta-regression | `metafor`/`netmeta`; IPD needs a data-shape contract | XL |
| T-32 | GARCH, VAR, cointegration, STL, Diebold–Mariano, intervention models, state space, PELT (spectral analysis and cross-correlation exist) | statsmodels; `urca`, `changepoint` (new) | XL |
| T-33 | Bayesian ordinal regression, Bayesian survival, ROPE equivalence | `brms`/`rstanarm` or `BayesFactor` | L/XL |
| T-34 | Conditional inference trees, random forests, gradient boosting, causal forests | scikit-learn with cross-validation, importance and partial dependence | M |

### 3.2 Chart types missing from Graph Builder

Several of these already appear as the figure of an analysis. What is missing is a
Graph Builder chart that works on any dataset.

| # | Chart | Note | Burden |
|---|---|---|---|
| C-11 | Manhattan plot (P1) | Position, effect and p roles | M |
| C-17 | Network meta-analysis network graph (P1) | `netmeta` output exists | M |
| C-19 | Dendrogram (P1) | Hierarchical Clustering exists | M |
| C-24 | Hotelling T² and MEWMA charts (P1) | Both are analyses already | M |
| C-25 | Zone, pre-control and short-run charts (P1) | All three are analyses already | M |
| C-28 | Decomposition, periodogram, cross-correlation, forecast fan (P1) | The analyses exist; Builder has ACF/PACF, run and calendar plots | L |
| C-29 | Residuals vs fitted, residual Q–Q, Cook's distance, leverage, partial-residual and added-variable plots (P1) | The models and Cook's distance exist | M |
| C-20 | Correlation network and chord diagram (P2) | | M |
| C-34 | Sankey and alluvial diagrams (P2) | Graph Explorer has a Sankey | M |
| C-35 | Venn and Euler diagrams (P2) | Graph Explorer only | M |
| C-36 | UpSet plot (P2) | | M |
| C-43 | Gantt chart and timeline (P3) | | M |

### 3.3 Study designs whose analysis is missing

All 38 study-design pages from the backlog exist (D-01–D-38). For these, the page
describes the design but the dedicated analysis is not built yet: case-cohort
(T-02), self-controlled case series (T-03), Mendelian randomization (T-08),
interrupted time series (T-05; segmented regression through Linear Models works
meanwhile), regression discontinuity (T-06), instrumental variables (T-07),
synthetic control, event-study difference-in-differences, and dose-escalation
simulation (3+3, CRM, BOIN).

### 3.4 Power and sample size

All 46 calculators run in every advertised mode on one numerical kernel, and each
one shows its status. 34 are **Validated** against R packages or published tables.
**Mixed** (one): Fisher's exact test, whose exact two-sided option is validated.
**Approximate** (eight): logistic regression, repeated-measures ANOVA, Cohen's kappa,
cluster-randomised trial, Friedman, MANOVA, partial AUC and network meta-analysis.
**Heuristic** (three, by design): precision, pilot study and simulation. The trial-design
page adds group-sequential designs, prediction-model sample size (development and
external validation), cluster and stepped-wedge trials, mixed-model simulation,
SEM (RMSEA) and mediation power.

Open:
- an exact or simulation check for each Approximate calculator, so it can become
  Validated;
- adaptive sample-size re-estimation;
- competing-risks survival power;
- links from DOE designs to their power;
- a richer PDF than browser print, and component-level accessibility tests.

### 3.5 Data

Done for 1.0 (how to use each is in the [data guide](guide/data.md)):

- ✅ **Series fill.** Dragging the fill handle continues numbers, dates and text with a
  number; Ctrl swaps copy and series.
- ✅ **Nested ANOVA in Data Tables.** A nested table suggests a nested one-way ANOVA
  (outer level fixed, inner level random).
- ✅ **Draw a Sample.** A data-preparation step: simple, stratified, systematic and
  cluster samples, written to a new dataset with probability and weight columns.
- ✅ **Survey sample size.** A calculator on the Power & Sample Size page, with design
  effect, population size, response rate and allocation across strata.
- ✅ **Variables to cases with several groups.** Restructure: Wide → Long takes named
  variable groups.
- ✅ **Multiple-response sets.** Defined in Variable View, imported from `.sav`, and
  analysed by Multiple Response Frequencies and Multiple Response Crosstabs.
- ✅ **Any analysis inside a data table.** "Add analysis" puts a catalog analysis on a
  table; it reruns when the cells change.
- ✅ **Split File on a multiply-imputed dataset.** Each split group is pooled over the
  imputations by Rubin's rules, checked against `mice::pool()`; Multiple Imputation
  carries Split File over to the new dataset.

Open, planned for 1.x:

- **Spreadsheet.**
  - Live formulas: formula cells save their result value; **Compute New Variable**
    is the reproducible path.
  - Per-cell colours, borders, fonts and number formats (bold, italic, underline and
    alignment are stored).
- **Scale.** Server-side aggregation for very large datasets and large-data figures.

### 3.6 Quality, DOE and MSA

DOE covers full, fractional, Plackett–Burman, Box–Behnken, CCD and RSM designs, plus
optimal D/I designs with constraints and augmentation, definitive screening, mixture
and space-filling designs, Taguchi with S/N analysis, and multi-response
desirability. SPC covers Shewhart, EWMA, CUSUM, Hotelling T², MEWMA, zone,
pre-control and short-run Z-MR charts, capability, tolerance intervals and
acceptance-sampling plans. Gage R&R (crossed ANOVA) and gage linearity and bias are
the MSA studies.

Open:
- a custom run-rule builder, phased baselines and T² contribution plots;
- MSA: the X̄-R Gage R&R method, a stability study, and attribute agreement with
  within-appraiser replicates.

### 3.7 Content, finder and reporting

- ✅ **Every analysis has a Test Catalog page.** The 50 that had none now have one:
  full pages for the post-hoc tests, method comparison, laboratory QC, reference
  intervals, ROC criteria, tolerance intervals, spectral analysis, cross-correlation,
  curve fitting, life data and degradation, Taguchi, desirability, the newer SPC charts,
  mediation and moderation (PROCESS) and Custom Tables, and shorter pages for the
  Explore graphs and summaries and the 17 Tabulation tables. The Test Finder can now
  recommend 16 of them; the rest say in the catalog why the finder leaves them out. `test_catalog.py` fails if an analysis is added without a page.
- **Test Finder.**
  - Branching questions beyond the one refinement step; this needs new authored
    dimensions, not just another widget.
  - Separate SPC and Bayesian workspaces (the links go to the catalog today).
- **Report builder.**
  - Phase 3, live links, is not started: re-running an analysis does not update the
    report.
  - Word figures are PNG, because SVG needs `rsvg`, which is not in the locked
    library.
- **Results update by re-running**, not live in place as in jamovi. The exception is
  the Data Tables page.
- **Projects** have no recent-files list.

### 3.8 Platform and engineering

- **Distribution.**
  - Code signing and notarization (blocked, §2).
  - ✅ File associations, so a `.mishkah` file opens by double-click (also when the
    app is already open). Still to check in an installed build.
  - A core install with optional module packs: `engine/r/win-x64` is 1.1 GB.
- **Ecosystem.**
  - The module SDK exists, with install from a zip and a weighted-kappa example. A
    public module library and GitHub Discussions are for launch.
  - There is no SPSS-style command syntax; Python and R scripting cover power users.
- **Accessibility and language.**
  - WCAG 2.1 AA basics are in place, with contrast enforced by a test.
  - A screen-reader pass and an audit of every dialog are still to do.
  - The interface is English only.
- **Tests.**
  - Playwright end-to-end tests through the Tauri driver.
  - Component tests: there is no Svelte testing library yet.
  - Semantic versioning of the result contract.
- **Code health.**
  - Frontend code-splitting by page, with Plotly, Perspective and Univer loaded lazily.
  - Declarative manifests for the built-in registry: `analyzer.py` (about 5.4k
    lines) and `calculators/power.py` (about 6.4k) still hold specs in code.
  - Glossary and catalog prose are still in code.
  - Retire the duplicate fixed-effect helper in `engine/study_designs.py`.

---

## 4. Competitive position

Legend: ● strong · ◐ partial · ○ missing.

| Capability | **Mishkah Stats** | SPSS | Minitab | jamovi | JASP |
|---|---|---|---|---|---|
| Install on Windows, macOS, Linux | ◐ (installers built by CI; not code-signed) | ● | ◐ | ● | ● |
| Price / licence | free / AGPL-3.0 | $$$ | $$$ | free / AGPL | free / AGPL |
| General linear model (SS III, contrasts, EMMs) | ● | ● | ● | ● | ● |
| Logistic and other GLMs | ● | ● | ● | ● | ● |
| Mixed models | ● | ● | ◐ | ● | ● |
| SEM / CFA / IRT | ◐ (lavaan, mirt) | ◐ | ○ | ● | ● |
| Bayesian counterparts | ◐ (core tests) | ◐ | ○ | ◐ | ● |
| Meta-analysis | ● | ◐ | ○ | ● | ● |
| Survival / clinical prediction | ● | ● | ◐ | ◐ | ◐ |
| DOE / SPC / MSA | ● | ◐ | ● | ○ | ◐ |
| Complex samples / weights | ● | ● | ○ | ◐ | ○ |
| Multiple imputation with pooling | ● | ● | ○ | ◐ | ○ |
| Project file (data + results) | ● | ● | ● | ● | ● |
| Live-updating results | ◐ (Data Tables) | ○ | ○ | ● | ● |
| Reproducible code for every result | ● | ● | ◐ | ● | ◐ |
| Publication export | ● | ● | ◐ | ◐ | ● |
| Step-by-step derivations | ● | ○ | ◐ | ○ | ○ |
| Summary-statistics input | ● | ○ | ◐ | ◐ | ◐ |
| Validity guardrails and checklists | ● | ○ | ● | ○ | ○ |
| Plugin ecosystem | ◐ (SDK, no public library) | ◐ | ○ | ● | ● |
| Public validation evidence | ◐ (dossier built, not yet published) | ◐ | ◐ | ◐ | ◐ |
| Localisation | ○ (English only) | ● | ● | ● | ● |

| Capability | **Mishkah Stats** | MedCalc | GraphPad Prism | SAS | JMP |
|---|---|---|---|---|---|
| One model dialog for many model types | ● | ○ | ○ | ◐ | ● |
| Nonlinear curve fitting (library, global fits, comparison) | ● | ◐ | ● | ● | ● |
| Typed data tables (eight Prism-style layouts, replicates) | ● | ○ | ● | ○ | ◐ |
| ROC: DeLong, optimal cut-off, likelihood ratios | ● | ● | ◐ | ● | ◐ |
| Method comparison (CLSI EP09) and reference intervals (EP28) | ● | ● | ◐ | ◐ | ◐ |
| Laboratory QC (Westgard) | ● | ● | ○ | ◐ | ◐ |
| Optimal DOE, screening, mixture, Taguchi | ● | ○ | ○ | ◐ | ● |
| Interactive linked graphics, prediction profiler | ◐ | ○ | ○ | ○ | ● |
| Regulated use (XPT, CDISC, audit trail, IQ/OQ) | ◐ (present; not a validated SAS replacement) | ○ | — | ● | ◐ |

**Positioning.** The app is aimed at *clinical and health-science researchers and
their teachers*: a transparent statistics workbench where every number shows its
derivation, its software provenance and its validation evidence. No competitor offers
these three together: engine-authored derivations, clinical-laboratory depth, and a
validation dossier with runnable code. The closest competitor for clinicians is
**MedCalc**, and for bench scientists **GraphPad Prism**. **SAS** is the reference
to validate against, and **JMP** the model for interactive exploration. SPSS's survey
ecosystem and Minitab's industrial depth are matched only where they serve that
audience. Success is measured by citations in published papers and adoption in
courses, not by the analysis count.

# Statistics Desktop

Cross-platform desktop statistics application — an SPSS-like workflow (Data Editor → Analysis Dialogs → Output Viewer) built with **Tauri 2 + Svelte 5 + Python/FastAPI + DuckDB**. Migrated from the Streamlit mini-apps in `../Statistics WebApp`.

Designed for **medical and scientific researchers**, with dedicated modules for epidemiology, diagnostic test evaluation, survival analysis, bias assessment, and study design — alongside a full general-purpose statistics engine.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Desktop shell | Tauri 2 (Rust), spawns engine sidecar + native window |
| Frontend | Svelte 5 (runes), TypeScript 5.8, Vite 7 |
| Charting | Plotly.js (plotly.js-dist-min 3.x) |
| Spreadsheet | @univerjs/presets (sheet editor) |
| Data grid | @finos/perspective (interactive pivot/table) |
| Math rendering | KaTeX |
| Engine | Python 3.12+, FastAPI, uvicorn |
| Database | DuckDB (embedded, `~/.statistics-desktop/datasets.duckdb`) |
| Data science | NumPy, SciPy, Pandas, PyArrow |
| File support | pyreadstat (.sav/.sas7bdat), openpyxl (.xlsx) |

---

## Project Layout

```
StatisticsDesktop/
├── engine/                    Python FastAPI sidecar
│   ├── main.py                App factory, CORS, router wiring
│   ├── analyzer.py            Statistical test registry (343 analyses: 230 Python + 108 R-backed)
│   ├── results.py             Result formatting + Plotly figure helpers
│   ├── graph_builder.py       36 chart types for user data
│   ├── graphs/                76 teaching graphs (10 category modules)
│   │   ├── distribution.py    15 graphs
│   │   ├── comparison.py      13 graphs
│   │   ├── correlation.py     6 graphs
│   │   ├── regression.py      10 graphs
│   │   ├── diagnostic.py      5 graphs
│   │   ├── agreement.py       3 graphs
│   │   ├── multivariate.py    6 graphs
│   │   ├── survival.py        6 graphs
│   │   ├── meta_analysis.py   5 graphs
│   │   ├── post_hoc.py        7 graphs
│   │   └── shared.py          Data-gen helpers + theming
│   ├── calculators/
│   │   └── power.py           34 power/sample-size calculators
│   ├── epidemiology.py        28 epidemiology calculator functions
│   ├── distributions.py       30+ distributions, CLT, patterned data, fit
│   ├── explorers.py           Tabulation, crosstab, frequency explorers
│   ├── datasets.py            DuckDB CRUD, import/export, transforms
│   ├── finder.py              Statistical test finder logic
│   ├── study_designs.py       Study design wizard + bias scoring
│   ├── summary_input.py       Summary-input runs via synthetic datasets
│   ├── registry_details.py    Rich explanations for every test
│   ├── schemas.py             Pydantic request models
│   ├── routers/               12 API route modules (88 endpoints)
│   ├── tests/                 13 test modules (~11,700 lines)
│   ├── tests_auto/            21 automated test files
│   └── data/                  JSON catalogs, DuckDB database
├── frontend/                  Svelte 5 + TypeScript UI (26,300 lines)
│   └── src/lib/
│       ├── components/        35 Svelte components
│       ├── api.ts             API client layer (968 lines)
│       ├── stores.ts          Svelte 5 runes-based state
│       ├── types.ts           Shared TypeScript types
│       └── solvedExamples/    Summary-statistics field specs (summarySpecs.ts)
├── desktop/                   Tauri 2 shell (Rust)
└── shared/                    JSON schemas (result contract)
```

---

## Pages

The sidebar is organized into five groups:

### Workflow
| Page | Description |
|---|---|
| **Data** | Import CSV/Excel/SPSS/text files, browse built-in datasets, view data in a spreadsheet or Perspective data grid, manage dataset metadata |
| **Analyze** | Run 343 analyses grouped by category (descriptives, t-tests, ANOVA, regression, nonparametric, correlation, proportions, effect sizes, reliability, diagnostics, tabulation, exploration, preparation). Each test opens a configuration dialog, runs on the active dataset, and appends results to the Output page |
| **Output** | Scrollable log of all analysis results, each rendered as a styled card with Plotly charts, APA-formatted tables, and interpretation text. Supports PNG export and LaTeX modal for individual equations |

### Calculators
| Page | Description |
|---|---|
| **Power & Sample Size** | 34 interactive calculators for t-test, ANOVA, correlation, proportion, regression, survival, reliability, equivalence, dose-response, mediation, MANOVA, IRT, measurement, and cost. Each shows a power curve and accepts parameter input |
| **Distributions** | 30+ probability distributions with parameter controls, PDF/PMF/CDF/PPF plots, CLT simulator, overlay comparison, random data generator, patterned sequences, and distribution fitting |

### Design
| Page | Description |
|---|---|
| **Trial Design** | R-backed trial design (R7): group-sequential boundaries (`gsDesign`/`rpact`), prediction-model sample size (`pmsampsize`), cluster-randomised power (`WebPower`), stepped-wedge (`swdpwr`), mixed-model simulation power (`simr`), and SEM/mediation power |
| **Design of Experiments** | Pure-Python design generator: full factorial (2ᵏ/3ᵏ), fractional 2^(k−p), Plackett-Burman, Box-Behnken, and central composite (CCD) run sheets, with CSV export and one-click dataset creation |

### Quality & SPC (Analyze workflow)
| Section | Description |
|---|---|
| **Quality & SPC** | SPC control charts (X̄-R, X̄-S, I-MR, p, np, c, u, EWMA, CUSUM, **Hotelling T², MEWMA**) with Western Electric + Nelson run-rule detection; process capability (Cp/Cpk/Pp/Ppk, Box-Cox/percentile for non-normal data); MSA (**Gage R&R** crossed ANOVA, **Gage linearity & bias**, **attribute agreement**); factorial & response-surface (RSM, 2D contour + 3D surface) analysis; Pareto charts |

### Reference
| Page | Description |
|---|---|
| **Test finder** | Decision-tree wizard: answer questions about your data and research design, get recommended statistical tests with links to run them |
| **Step-by-Step** | Worked examples for common tests (t-test, ANOVA, chi-square, correlation, regression, etc.) showing formulas, calculations, and interpretation with interactive math display |
| **Glossary** | ~200 statistical terms across 18 sections with KaTeX-rendered formulas, difficulty badges, "When to use" callouts, "Common mistakes" warnings, cross-references, favorites, and recently-viewed tracking |
| **Study designs** | Interactive wizard that recommends study designs based on your research constraints, plus Bias Matrix, Bias Checklist, and **Epidemiology Calculator** (28 functions) |

### Graphs
| Page | Description |
|---|---|
| **Graph Builder** | Point-and-click chart builder over user datasets. 36 chart types across 7 categories with full control over axes, labels, palettes, overlays, annotations, and data labels |
| **Graph Explorer** | 76 pre-built teaching graphs organized into 10 categories. Each graph generates its own synthetic data with interactive controls. Optionally runs on the user's real dataset |

### Data Management
| Page | Description |
|---|---|
| **Data** | Import CSV/Excel/SPSS/text files, browse built-in datasets, and view a dataset three ways: a read-only **Data View** (paged, searchable, labeled grid with a column-summary modal and CSV export), an editable **Spreadsheet** (type-coerced auto-save, non-destructive structural edits, undo/redo), and a **Variable View** (labels/measures). A **Float data** button opens a draggable, resizable viewer that stays on screen while you switch pages. See [`docs/DATA_VIEW.md`](docs/DATA_VIEW.md) |
| **Tabulation** | Frequency tables, crosstabs, descriptive statistics, correlation matrices, pivot tables, conditional probability, Bayes' theorem, and educational exploration widgets |

### Analysis quality
| Feature | Description |
|---|---|
| **Validity guardrails** | Every result carries a **Validity & assumptions** panel derived from the *actual data and fit* — not generic advice. Examples: unequal variances → “run Welch's t-test”; small expected counts → Fisher's exact; few events per predictor → penalised logistic; overdispersion → negative binomial; non-proportional hazards → RMST/time-varying; multicollinearity, influential points, missingness, constant columns. Where a fix exists, a **“Run <recommended test>”** button re-runs it with the same roles. |
| **Analysis readiness** | A **Check data** scan on the Data View flags missingness, high collinearity, single-value columns, tiny groups, and extreme skew *before* you analyse, each with a short hint. |
| **Smart role defaults** | Analysis dialogs pre-select the most likely variables for required roles from the dataset's metadata (scale variables for continuous roles, nominal for grouping), so you confirm rather than map every field. See [`docs/VALIDITY_GUARDRAILS.md`](docs/VALIDITY_GUARDRAILS.md) |

### Meta-Analysis
| Page | Description |
|---|---|
| **Meta-Analysis** | R-backed evidence synthesis (`metafor`/`meta`/`netmeta`/`mada`): 8+ input modes, fixed/random models, DL/REML/PM/SJ/MH/Peto estimators, Knapp–Hartung, forest & funnel plots, heterogeneity, subgroup, meta-regression, publication bias (Egger/Begg/trim-fill), sensitivity (leave-one-out/cumulative), trial sequential analysis, Baujat/influence, robust variance estimation, network meta-analysis (P-scores), bivariate diagnostic accuracy (SROC), dose-response (spline), risk of bias (native robvis traffic-light + summary figures, rendered inline and downloadable), GRADE, RevMan CSV import/export, and reproducible R script export |

### Reporting
| Page | Description |
|---|---|
| **Publication Tables** | Report composer: assemble Table 1 (`gtsummary`), cross-tab, continuous-by-group,
  univariate/multivariable regression, and survival summary tables from curated R tables, any of the 343
  analyses, the Tabulation page, or the Output log; reorder/annotate and export one report to Word/PowerPoint/HTML/CSV (`flextable` + `officer`) |

### Automation
| Page | Description |
|---|---|
| **Script editor** | Write **Python or R** against the active dataset in a CodeMirror 6 editor, with a searchable gallery of **166 ready-made examples** (84 Python + 82 R, every Python example mirrored in R). Python's `statsdesk` SDK exposes `data`, `table()`, `figure()` (plotly **or** matplotlib), `analyze()` (reuse any of the 343 analyses), `sql()` (DuckDB), `r_call()`, and `save_dataset()`; R's `sd_*` SDK exposes `data`, `sd_table()`, `sd_figure()` (ggplot), `sd_plot()` (base graphics), `sd_show()`, and `sd_save()`. Script charts render with their **standard white background** (like console output). Scripts run in an **isolated child process** with timeout + cancel. See [`docs/SCRIPTING_IMPLEMENTATION.md`](docs/SCRIPTING_IMPLEMENTATION.md) |
| **Run history** | Every analysis and script run is logged with its parameters/source; **replay** it, export **reproducible code**, export a **recipe** (JSON), or select several and re-run them as a **batch**. Backed by a DuckDB `run_history` table |
| **Batch & CLI** | The same recipes run headlessly: `python main.py --run-batch batch.json --out report.html` (or `--run-script`/`--run-recipe`), producing a self-contained HTML report or JSON with a `0/1` exit code — ready for cron / Task Scheduler / CI |
| **Pipelines** | A visual builder for saved automations: an ordered list of steps (data prep, any analysis, or a Python/R script) run over a dataset, with a **gallery of 12 preset pipelines** (descriptive, comparison, regression, SPC, DOE, survival, data-prep) you can load and adapt. Adding a test step pre-fills its params JSON from the test's spec, so you just type the variable names; a click-to-copy **column reference** is shown, and both column **names** and display **labels** are accepted. Prep steps run on a **clone**, so the source is never modified; the cleaned dataset is offered as an output. |
| **Scheduler** | Run a saved pipeline or an inline recipe on an interval while the app is open; each run is logged, its **output is stored and viewable** (Output button), and the schedule shows its last status. |

### Advanced Models (in the Analyze workflow)

R-backed mixed models, psychometrics/SEM/IRT, and causal inference are not
separate pages — they appear as sections in the **Analyze** workflow (and the
Test Catalog / Finder). Each opens in the standard analysis dialog, which
supports multi-select roles, free-text model/DAG syntax, and a "Choose dataset"
picker.

| Section | Methods (`recommended_for` examples) |
|---|---|
| **Mixed Models** | `lme4`, `lmerTest`, `glmmTMB`, `mmrm`, `geepack`, `ordinal`, `emmeans`, `car`, `clubSandwich`, `performance`, `DHARMa`, `mice` — linear/GLMM/ordinal mixed models, multiple/nested/crossed random effects, Satterthwaite/KR p-values and Type III tests, MMRM, GEE, EMMs and simple slopes, cluster-robust SE, influence, missing-data patterns, multiple imputation |
| **Psychometrics** | `psych`, `lavaan`, `semTools`, `mirt`, `difR` — EFA (polychoric, parallel analysis), reliability (ω, α, item analysis), CFA, SEM, latent growth, IRT (Rasch/2PL/3PL/GRM/GPCM), DIF |
| **Causal Inference** | `MatchIt`, `WeightIt`, `cobalt`, `mediation`, `causalweight`, `dagitty`, `estimatr` — propensity-score matching & weighting with balance/love plots, doubly-robust AIPW, causal mediation, difference-in-differences, DAG adjustment sets |

---

## Graph Builder — 36 Chart Types

Build publication-quality charts from your data with a visual interface:

| Category | Chart Types |
|---|---|
| Distribution (8) | Histogram, density, box, violin, strip/swarm, ridgeline, Q-Q, ECDF |
| Comparison (7) | Bar, grouped bar, stacked bar, dot plot, funnel, radar, interval |
| Relationship (9) | Scatter, line, bubble, SPLOM, contour, 3D scatter, hexbin, marginal, dual-axis combo |
| Composition (5) | Pie, area, sunburst, treemap, waterfall |
| Multivariate (5) | Heatmap, correlation heatmap, parallel coordinates, parallel categories, correlogram |
| Time Series (2) | Time series, run chart |
| SPC (1) | Pareto |

**Features:**
- Variable mapping contextual per chart type (X, Y, Y2, Z, color/group, facet, size, SPLOM dims, etc.)
- Aggregation (mean/sum/count/median/min/max) for categorical X
- Axes: linear/log/ln/sqrt/reversed scale, manual min/max, tick format, grid, zero baseline
- Palettes: 10 qualitative + 10 continuous colorscales; per-series color overrides
- Overlays: regression line (w/ R²), trend lines (polynomial 1-6, exp, log, power) with 95% CI, error bars (SE/SD/95% CI), reference lines, mean/median lines
- Data labels (9 positions, decimals, font size)
- Annotations with arrows
- Export: PNG/SVG/JPEG/HTML at 1-4x scale, CSV data download, copy reproducible Python code
- Collapsible option panels (Axes, Legend & color, Aggregation, Values & markers, Labels & legend, Overlays, Format, Annotation, Chart-specific)
- AbortController-powered cancel for in-flight renders
- Debounced live preview (400ms)

---

## Graph Explorer — 76 Teaching Graphs

Interactive educational visualizations organized into 10 categories:

| Category | Graphs | Examples |
|---|---|---|
| Distribution | 15 | Histogram, KDE, box, violin, Q-Q, P-P, raincloud, stem-and-leaf, frequency polygon, polar density, PDF, Pareto, dot, population pyramid, ridgeline |
| Comparison | 13 | Grouped bar, error-bar, paired line, box/violin comparison, beeswarm, time series, pie, area, stacked bar, Sankey, Cleveland dot, Venn |
| Correlation | 6 | Scatter, heatmap, bubble, monotonic-vs-linear, SPLOM, hexbin |
| Regression | 10 | Linear, multiple-regression surface, logistic, multinomial, ordinal, Poisson, residuals-vs-fitted, polynomial, regularization path, growth curve |
| Diagnostic | 5 | Confusion matrix, ROC, precision-recall, sensitivity-specificity threshold, calibration |
| Agreement | 3 | Bland-Altman, Cohen's kappa, ICC |
| Multivariate | 6 | PCA biplot, loading plot, scree, explained variance, component heatmap, 2D/3D scatter |
| Survival | 6 | Kaplan-Meier, Nelson-Aalen, hazard, cumulative hazard, Cox PH, survival heatmap |
| Meta-Analysis | 5 | Forest, funnel, Galbraith, Baujat, L'Abbe, trim-and-fill |
| Post-Hoc | 7 | Tukey HSD, Bonferroni, Sidak, Dunn, pairwise letter, Gardner-Altman, raincloud post-hoc |

**Features:**
- Schema-driven controls (number, boolean, select) — one generic `ExplorerControls.svelte` renders all 76 widgets
- Three-pane layout: left (category + chart list), center (chart), right (controls)
- Interpretation & Guidance panel below the chart (4 boxes: Interpretation, When to Use, Associated Tests, Common Mistake)
- "Use current dataset" toggle — run any teaching graph on your real data
- Deterministic synthetic data (seeded `np.random.seed`)
- Debounced renders with AbortController cancellation

---

## Epidemiology Calculator — 28 Functions

A comprehensive epidemiology calculator integrated into the Study Designs page, organized into sub-tabs:

### Incidence Measures
| Function | Description |
|---|---|
| **2×2 Measures** | Risk ratio, odds ratio, ARR, RRR, NNT from a 2×2 table |
| **Cumulative Incidence** | Risk with Wilson score CI, optional person-time rate |
| **Incidence Rate** | Events per person-time with Poisson exact CI |
| **SMR / SIR** | Standardized mortality/morbidity ratio with exact Poisson CI |

### Rate Measures
| Function | Description |
|---|---|
| **Rate Ratio (IRR)** | Incidence rate ratio with log-scale CI and z-test |
| **Rate Difference** | Attributable rate with CI and NNH |

### Prevalence Measures
| Function | Description |
|---|---|
| **Prevalence** | Point prevalence with Wald and Wilson CI |
| **Prevalence Odds Ratio** | POR from cross-sectional data with χ² test |
| **Prevalence Ratio** | PR with log-scale and Wald CI |

### Standardization
| Function | Description |
|---|---|
| **Directly Standardized Rate** | DSR with stratum-specific contributions and bar chart |
| **Indirectly Standardized Rate** | ISR via SMR with exact Poisson CI |

### Bias & Sensitivity
| Function | Description |
|---|---|
| **Misclassification Bias** | Corrected OR from differential/non-differential misclassification |
| **Multi-way Sensitivity Analysis** | Vary multiple parameters simultaneously, show corrected OR range |
| **E-value** | Minimum strength of unmeasured confounding to explain away result |
| **Attributable Fractions** | AF in exposed, AF in population, impact fraction |

### Sample Size
| Function | Description |
|---|---|
| **SS: Cohort** | Sample size for cohort studies (RR-based) |
| **SS: Case-Control** | Sample size for case-control studies (OR-based) |
| **SS: Prevalence** | Sample size for prevalence surveys |

### Diagnostic Tests
| Function | Description |
|---|---|
| **Diagnostic Accuracy** | Sensitivity, specificity, PPV, NPV, LR±, AUC, DOR, Youden's J |

### Competing Risks & Survival
| Function | Description |
|---|---|
| **Cumulative Incidence (Competing)** | CIF via Aalen-Johansen with cause-specific curves |
| **Gray's Test** | Test for difference in CIFs between two groups |
| **Kaplan-Meier (Competing Risks)** | KM estimator with competing risks as censoring |

### Regression
| Function | Description |
|---|---|
| **Poisson Rate Regression** | Rate regression with covariates, IRRs, and model fit |

### Reclassification
| Function | Description |
|---|---|
| **NRI / IDI** | Net Reclassification Improvement and Integrated Discrimination Improvement |

---

## Statistical Test Registry — 343 Analyses

All tests are registered in `analyzer.py` and accessible via `POST /api/analyze`:

| Category | Count | Examples |
|---|---|---|
| Data Preparation | 22 | Missing data handling, outliers, transformations, winsorize, recode, bin, impute |
| Exploration | 13 | Descriptives, frequency, cross-tab, correlation matrix, outlier suite, missing data suite |
| Compare/Group | 35 | One/independent/paired t-test, Welch, one/two-way ANOVA, repeated measures, mixed ANOVA, Mann-Whitney, Wilcoxon, Kruskal-Wallis, Friedman, permutation |
| Categorical | 17 | Chi-square (independence/goodness/2×2), Fisher exact, McNemar, Cochran Q, G-test, Cramér's V, φ, binary/ordinal logistic |
| Correlation | 4 | Pearson, Spearman, Kendall τ, point-biserial |
| Regression/Survival | 37 | Simple/multiple/polynomial/logistic/ordinal/Cox regression, plus all diagnostic checks |
| Diagnostics | 40 | Shapiro-Wilk, Levene, Brown-Forsythe, Bartlett, Durbin-Watson, VIF, Cook's distance, Breusch-Pagan, White, Jarque-Bera, Anderson-Darling, reset test, influence |
| Agreement | 8 | Cohen's κ, weighted κ, Fleiss' κ, Gwet's AC1, Krippendorff's α, ICC, CCC |
| Post-hoc | 7 | Tukey HSD, Bonferroni, Šidák, Games-Howell, Dunn, paired comparisons, REGWQ |
| Factor/PCA | 8 | Factor analysis, PCA, reliability α, KMO, Bartlett sphericity, rotation, item analysis, parallel analysis |
| Tabulation | 17 | Frequency, crosstab, descriptives, correlation, group stats, pivot, margins |

---

## Power & Sample Size — 34 Calculators

| Calculator | Description |
|---|---|
| `one_mean` | One-sample t-test |
| `two_means` | Two-sample t-test (independent) |
| `paired` | Paired t-test |
| `one_prop` | One-proportion z-test |
| `two_prop` | Two-proportion z-test |
| `anova` | One-way ANOVA |
| `rm_anova` | Repeated-measures ANOVA |
| `twoway_anova` | Two-way ANOVA |
| `mixed_anova` | Mixed (split-plot) ANOVA |
| `correlation` | Pearson correlation |
| `regression` | Simple linear regression |
| `polynomial_regression` | Polynomial regression |
| `logistic` | Logistic regression |
| `chisq` | Chi-square test |
| `mannwhitney` | Mann-Whitney U |
| `wilcoxon_sr` | Wilcoxon signed-rank |
| `kruskal` | Kruskal-Wallis |
| `friedman` | Friedman test |
| `mcnemar` | McNemar test |
| `fisher` | Fisher exact test |
| `logrank` | Log-rank test |
| `cox` | Cox regression |
| `parametric_survival` | Parametric survival (exponential/weibull) |
| `roc_auc` | ROC AUC |
| `kappa` | Cohen's kappa |
| `cluster_rct` | Cluster-randomized trial |
| `manova` | MANOVA |
| `equiv` | Equivalence test |
| `non_inferiority` | Non-inferiority test |
| `precision` | Precision-based sample size |
| `pilot` | Pilot study sample size |
| `binomial` | Binomial test |
| `simulation` | Monte Carlo simulation |
| `permutation_test` | Permutation test |

Each calculator shows a power curve and accepts alpha, power, effect size, allocation ratio, and design-specific parameters.

---

## Distributions Module

30+ probability distributions with full interactive exploration:

**Supported distributions:** Normal, t, F, χ², Beta, Gamma, Exponential, Weibull, Log-normal, Bernoulli, Binomial, Poisson, Negative Binomial, Geometric, Uniform, Triangular, Gumbel, Laplace, Logistic, Pareto, Rayleigh, Cauchy, Studentized Range, and more.

**Features:**
- PDF/PMF, CDF, PPF (quantile), random sampling
- Parameter sliders with live update
- Moments (mean, variance, skewness, kurtosis)
- Probability calculations (P(X ≤ x), P(a ≤ X ≤ b))
- **Central Limit Theorem simulator** — watch sample means converge to normality
- **Distribution overlay** — compare multiple distributions on one plot
- **Distribution fitting** — fit candidate distributions to user data with AD/KS statistics
- **Patterned data generator** — random sequences with configurable token probabilities, variable length, GC-content, no-consecutive-repeats, unique tokens, composition, prefix/suffix
- **Random data generator** — generate random samples from any fitted distribution

---

## Glossary — ~200 Terms

A comprehensive statistical glossary redesigned with:

- **A-Z sidebar navigation** — click any letter to jump
- **18 sections:** Variable Types, Descriptive Statistics, Data Visualization, Study Designs, Sampling & Research Design, Hypothesis Testing, Distribution & Assumptions, Effect Size & Power, Correlation & Regression, Reliability & Validity, Clinical/Biostatistics, Survival Analysis, Bayesian Statistics, Missing Data, Epidemiology Measures, Diagnostic Test Evaluation, Bias & Confounding, Meta-Analysis Concepts
- **KaTeX-rendered formulas** for every term with a mathematical definition
- **Difficulty badges** — 🟢 Basic / 🟡 Intermediate / 🔴 Advanced
- **"When to use"** contextual guidance on each term
- **"Common mistakes"** callout boxes (amber warnings)
- **Cross-references** — "See also" links navigate to related terms
- **Favorites** — star any term, persisted to localStorage
- **Recently viewed** — auto-tracked in sidebar
- **Keyboard navigation** — `/` to search, `↑/↓` between results, `Esc` to clear
- **Difficulty filter** — show All / Basic / Intermediate / Advanced

---

## Engine Architecture

All engine functions are **pure** — no Streamlit dependencies, no side effects, no session state. Every function returns data (Plotly figure dicts, test results, etc.).

**Key modules:**

| Module | Lines | Purpose |
|---|---|---|
| `analyzer.py` | 3,005 | Central test registry (343 analyses), `analyze()` dispatch |
| `epidemiology.py` | 2,598 | 28 epidemiology calculator functions |
| `distributions.py` | 3,699 | 30+ distributions, CLT, patterned data, fitting |
| `graph_builder.py` | 1,168 | 36 chart types for user data |
| `graphs/` | 6,370 | 76 teaching graphs across 10 category modules |
| `calculators/power.py` | 4,841 | 34 power/sample-size calculators |
| `datasets.py` | 1,634 | DuckDB CRUD, import/export, transforms, SQL |
| `finder.py` | 833 | Test finder matching logic (objective-scoped, wildcard-aware) |
| `finder_schema.py` | 613 | Authored objective → inputs/refinements configuration for the finder |
| `study_designs.py` | 991 | Study design wizard, bias scoring, checklists |
| `summary_input.py` | ~130 | Summary-statistics runs via synthetic datasets |
| `explorers.py` | 1,452 | Tabulation, crosstab, frequency explorers |
| `registry_details.py` | 1,340 | Rich explanations for every test |
| `quality_methods.py` | 240 | SPC constants, run rules (WE + Nelson), control/capability/Gage/DOE figure builders |
| `calculators/doe.py` | 300 | Pure-Python DOE design generator (factorial, fractional, PB, Box-Behnken, CCD) |
| `routers/` | 1,306 | 12 API route modules (88 endpoints) |
| `tests/` | 11,681 | 13 statistical test modules |
| `tests_auto/` | 1,227 | 21 automated test files |

**Total engine:** ~49 Python files, ~41,600 lines

---

## API Endpoints — 98 Total

| Router | Endpoints | Purpose |
|---|---|---|
| `routers/datasets.py` | 32 | Import, CRUD, variables, window, SQL, transforms (incl. rename/add/drop columns, insert/delete rows), checkpoint/rollback, undo/redo history, merge, Arrow IPC export, per-column summary (DuckDB `SUMMARIZE`), whole-dataset CSV export, grid count/search, persisted per-dataset view state |
| `routers/epidemiology.py` | 28 | All epi calculators (2×2, diagnostic, prevalence, rates, standardization, bias, sample size, competing risks, Poisson, NRI) |
| `routers/distributions.py` | 10 | Distribution plot, probability/quantile, CLT sim, overlay, sampling, generate, patterned, fit |
| `routers/study_designs.py` | 9 | Design listing, bias matrix, detail, checklist, compute, wizard |
| `routers/calculators.py` | 4 | Calculator listing, execution, effect-size conversions (d↔r, d↔OR, η²↔f, R²↔f²) |
| `routers/graphs.py` | 5 | Graph Explorer catalog/render + Graph Builder catalog/render/preview |
| `routers/tests.py` | 4 | Registry listing, test finder, recommended checks |
| `routers/jobs.py` | 3 | Background analysis jobs with semaphore-bounded concurrency |
| `routers/examples.py` | 2 | Solved examples compute + explorers compute |
| `routers/health.py` | 1 | Health check + dataset count |

---

## Frontend Architecture — 35 Components

| Component | Lines | Purpose |
|---|---|---|
| `StepByStepPanel.svelte` | 193 | Collapsible engine-authored step-by-step derivations in Output |
| `GlossaryPage.svelte` | 2,476 | Statistical glossary with search, KaTeX, cross-refs, favorites |
| `TabulationPage.svelte` | 2,207 | Cross-tabulation, frequency, descriptive, correlation, pivot |
| `StudyDesignsPage.svelte` | 1,983 | Study design explorer, bias matrix, bias checklist, epi calculator |
| `DistributionsPage.svelte` | 1,923 | 30+ distributions with parameter controls and live charts |
| `GraphBuilderPage.svelte` | 1,228 | Visual chart builder over user datasets |
| `AnalyzePage.svelte` | 1,204 | Statistical analysis launcher with configuration dialogs |
| `DataPage.svelte` | 946 | Dataset management: server-side paged read-only grid (page size/nav), cross-column search, column show/hide, persisted view state, CSV export, column-summary modal |
| `CalculatorPage.svelte` | 858 | Z/t/F probability calculator with live curves |
| `TrialDesignPage.svelte` | 232 | R-backed trial design: group-sequential, prediction-model N, cluster RCT |
| `DoeDesignerPage.svelte` | 300 | Pure-Python DOE design generator with CSV export / create dataset |
| `TestCatalogPage.svelte` | 712 | Hypothesis-test catalog browser with filtering |
| `GenericDialog.svelte` | 680 | Reusable modal dialog with focus trap |
| `FigureBlock.svelte` | 660 | Plotly chart wrapper with responsive resize and download |
| `OutputPage.svelte` | 500 | Statistical output renderer |
| `FinderPage.svelte` | 495 | Guided wizard for selecting statistical tests |
| `GraphExplorerPage.svelte` | 474 | Graph explorer with search and statistics panel |
| `SpreadsheetView.svelte` | 370 | Univer-based editable spreadsheet: type-coerced auto-save, non-destructive structural sync (targeted column/row ops), undo/redo (Ctrl+Z/Y), paged loading, CSV export |
| `DatasetSummaryPanel.svelte` | 150 | Sortable per-column profile (type, missing %, distinct, min/max/mean/std, quartiles) |
| `LatexModal.svelte` | 244 | LaTeX input modal with KaTeX preview |
| `VariableView.svelte` | 232 | Variable metadata display |
| `RichText.svelte` | 189 | Text with embedded LaTeX via KaTeX |
| `ExplorerControls.svelte` | 120 | Filter/sort toolbar for graph explorer |
| `InlineText.svelte` | 77 | Lightweight inline LaTeX renderer |
| `SplashScreen.svelte` | 260 | Glass-neomorphic boot splash with animated aurora + loader |
| `Logo.svelte` | 60 | Reusable glass brand mark (bell curve over histogram) |
| `BlockRenderer.svelte` | 190 | Shared result-block renderer (tables/figures/callouts/images) |
| `ScriptPage.svelte` | 430 | Python script editor: run/stop, examples, Result/Console/Saved panes |
| `ScriptEditor.svelte` | 110 | CodeMirror 6 editor (Python/R highlighting, Ctrl+Enter to run) |
| `ScriptExamplesModal.svelte` | 300 | Searchable examples gallery (166 scripts in 12 categories) |
| `RunHistoryPage.svelte` | 320 | Run log with replay, reproducible-code view, and delete |
| `PipelinesPage.svelte` | 430 | Visual pipeline builder: add/reorder steps, run, inspect results |
| `PipelineExamplesModal.svelte` | 300 | Preset-pipeline gallery (12 ready-made workflows) |
| `SchedulerPage.svelte` | 320 | Interval schedules for pipelines/recipes (enable, run now, view output) |
| `DataFloatWindow.svelte` | 300 | Floating, resizable dataset viewer that persists across pages |
| `ValidityCautions.svelte` | 180 | Assumption/validity cautions with one-click "run recommended test" |

**Total frontend:** ~30,200 lines across 35 Svelte components + 16 TypeScript modules

---

## Automated Test Suite — 8 Files, 90 Tests

| Test File | Tests | Purpose |
|---|---|---|
| `test_api_app.py` | 13 | ASGI smoke tests: health, dataset roundtrip, registry, calculators, graphs, jobs |
| `test_result_contract.py` | 11 | Validates every analysis result against `result.schema.json` |
| `test_definitions_schema.py` | 18 | Validates test catalog fields, typo detection, registry sync |
| `test_distributions.py` | 32 | Smoke tests for all distribution functions |
| `test_golden_batch1.py` | 6 | Golden engine-vs-scipy comparisons (t-test, ANOVA, Mann-Whitney, etc.) |
| `test_graph_phase5.py` | 8 | Graph regressions: KM CI, axis transforms, area ordering |
| `test_corner_cases.py` | 5 | Zero-variance regressions, constant data, NaN handling |
| (total) | **93** | |

---

## Glassmorphism Design

The entire app uses a consistent glassmorphism aesthetic:
- Dark theme with `plotly_dark` Plotly template
- Transparent paper/plot backgrounds on all charts (glass shows through)
- Frosted glass cards with `backdrop-filter: blur` + `saturate`
- SVG icons, Source Sans 3 + Source Code Pro fonts
- Fullscreen chart modal via `document.body` portal (escapes transformed ancestors)
- Section-specific color coding across modules (epi, glossary, graphs)

---

## R Integration

The **Evidence Synthesis** section runs R in a subprocess (`Rscript --vanilla` +
JSON I/O — not `rpy2`). Each call drives `engine/r_scripts/dispatch.R`, which
returns a JSON envelope that `engine/r_bridge.py` parses; results are then shaped
into the shared result contract.

| Piece | Location |
|---|---|
| Bridge (locate R, run actions, health, reproducible scripts) | `engine/r_bridge.py` |
| Multi-domain dispatcher + action registry | `engine/r_scripts/dispatch.R` |
| R handlers | `engine/r_scripts/*.R` (e.g. `meta_analysis.R`) |
| Typed wrappers | `engine/r_modules/*.py` |
| Result assembly + Plotly figures | `engine/meta_methods.py` |
| R-backed test adapter (`kind: "r"`) | `engine/r_runner.py` |
| Generic endpoints | `engine/routers/r_compute.py` (`/api/r/actions`, `/compute`, `/file`) |
| Meta endpoints | `engine/routers/meta.py` (`/api/r/health`, `/api/meta/*`) |
| Pinned runtime manifest | `engine/r/manifest.json` |
| Bundle build scripts | `scripts/build_r_bundle.ps1`, `scripts/build_r_bundle.sh` |

R-backed analyses (**108** in total) are registered in `engine/analyzer.py::TEST_REGISTRY` with
`"kind": "r"` and a `run` from `r_runner.make_r_test(...)`, then mapped in
`engine/finder.py` so they appear in the Analyze workflow and Finder alongside
the Python tests. Current R-backed analyses: survival (`r_cox_assumptions`,
`r_cox_time_varying`, `r_cox_frailty`, `r_finegray`, `r_cause_specific`, `r_rmst`,
`r_aft`, `r_tdroc`, `r_survival_curves`), and clinical prediction
(`r_prediction_validate`, `r_prediction_calibration`, `r_decision_curve`,
`r_penalized_cox`, `r_roc_compare`), and reporting (`r_summary_table`,
`r_cross_table`, `r_continuous_table`, `r_univariate_regression`,
`r_regression_table`, `r_survival_table`), and mixed/missing-data
(`r_linear_mixed`, `r_glmm`, `r_mmrm`, `r_gee`, `r_ordinal_mixed`,
`r_emmeans_compare`, `r_mixed_slopes`, `r_mixed_influence`,
`r_mixed_diagnostics`, `r_missing_patterns`, `r_multiple_imputation`),
psychometrics/SEM/IRT (`r_efa`, `r_reliability`, `r_item_analysis`, `r_cfa`,
`r_sem`, `r_growth`, `r_irt`, `r_dif`), causal inference (`r_ps_match`,
`r_ps_weight`, `r_aipw`, `r_mediation`, `r_did`, `r_dag`), the extended
nonparametrics / association / trend / agreement / equivalence / diagnostic
domains added in the backlog pass, and the Bayesian family. Adding a new domain
is: one `engine/r_scripts/<domain>.R` file, one wrapper, one registry entry, one
`_SUB`/`_WORKFLOW` row. Meta-analysis is **not** a catalog test — it has its own
**Meta-Analysis** tab; the six Reporting tables are catalog-only and their
section is hidden in the Test Catalog.

On top of the R-backed analyses, **93 classical analyses** have been **migrated
from Python to R** — they keep their id, dialog spec and result contract, but
their statistics now come from R's canonical implementations (with an automatic
Python fallback if R is unavailable or a call fails). Covered: t-tests, ANOVA,
classical nonparametrics, categorical, correlations, linear/GLM/extended
regression, and the full diagnostics suite. See
[`docs/R_MIGRATION.md`](docs/R_MIGRATION.md).

R-backed tests also appear in the **Test Catalog** with full explanations
(`engine/registry_details_r.py`) and are reachable from the **Test Finder**
(objectives: Causal Inference, Multilevel / Longitudinal, Missing Data, plus
Structure Discovery / Agreement for psychometrics). The finder wizard is driven
by `engine/finder_schema.py` (per-objective input fields, refinements, and
hints); matching treats unanswered/`any` fields as wildcards and intersects
refinement options with the matched set. Category colors are defined
once in `frontend/src/lib/sectionColors.ts`.

The bundled runtime lives in `engine/r/<platform>/` and is located via
`STATISTICS_R_HOME` (set by the Tauri launcher, `desktop/src-tauri/src/lib.rs`).
When R is unavailable the API returns 503 and the page degrades gracefully.
The multi-phase expansion plan (survival/clinical prediction, mixed models,
SEM/IRT, causal inference, reporting, and trial design) is in
`docs/R_INTEGRATION_ROADMAP.md` (**R1–R7 complete**); the meta-analysis section
plan is in `docs/META_ANALYSIS_PLAN.md`; and user scripting (Python console +
run history; R designed) is in `docs/SCRIPTING_IMPLEMENTATION.md`.

---

## Dev Quickstart

```sh
# 1. Engine (once)
cd engine
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py --port 8765

# 2. Frontend (browser-only dev)
cd frontend
npm install
npm run dev            # http://localhost:1420

# 3. Full desktop shell (once Rust deps are cached)
cd desktop
npm install            # @tauri-apps/cli
npx tauri dev          # spawns engine + frontend, opens native window
```

The engine reads built-in datasets from the legacy repo's `datasets/` folder (read-only).
Override with env var `STATSDESKTOP_LEGACY_DATASETS`.

**Preset datasets** (bundled, `engine/data/datasets/`) give every analysis a
worked example (BCG meta-analysis, lung/veteran/pbc survival, gbsg/heart-disease
prediction, sleepstudy/dietox mixed models, Holzinger-Swineford psychometrics,
LSAT6 IRT, synthetic MMRM/competing-risks/DIF sets, and a full **Quality & SPC**
suite — X̄-R subgroups, individuals, attribute/defect counts, multivariate
characteristics, Gage R&R, gage linearity, attribute agreement, and DOE
factorial/CCD run sheets). They are described by
`engine/data/datasets.json` (provenance, license, `recommended_for`) and can be
regenerated with `python scripts/fetch_datasets.py`; see
`engine/data/datasets/README.md` and `LICENSES.md`. Analysis pages expose a
**Load example** button that selects the recommended dataset, and the **Data**
page lists all of them for browsing.

## Building

```sh
cd frontend && npm run build   # produces dist/
cd desktop && npx tauri build   # produces native installer
```

## Running Tests

```sh
# Engine tests (90 pass)
cd engine
.\.venv\Scripts\python -m pytest tests_auto/ -x -q

# Frontend type-check
cd frontend
npm run check
```

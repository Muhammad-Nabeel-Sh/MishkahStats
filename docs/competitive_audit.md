# Competitive Audit — Statistics Desktop vs. SPSS, Minitab, MedCalc, GraphPad Prism, jamovi, JASP, and the Julia ecosystem

> **Status as of 2026-10-13:** This audit predates the R-integration phases
> (R1–R7) and the Quality/DOE build. Several "strategic gaps" it lists are now
> **closed**: meta-analysis computation, mixed-effects/GEE, SEM/CFA/IRT, causal
> inference, reporting/DOCX export, clinical ROC/prediction, adaptive trial
> design, the full quality/SPC/DOE toolkit, and **scripting & automation**
> (Python/R consoles, run history/replay/code export, recipes, batch, headless
> CLI, pipelines, scheduler). The registry is now
> **345** analyses (237 Python + 108 R-backed). See the
> [Resolution log](#resolution-log-2026-10-09) for the corrected status and
> §9 [Remaining work](#9-remaining-work-2026-10-10) for what is still open; the
> body below is retained as the original competitive snapshot.

**Scope.** A feature-by-feature audit of this desktop application ("the app") against
seven widely used statistical packages. It is grounded in the app's own registry
(`engine/analyzer.py`, 345 registered analyses: 237 Python + 108 R-backed), graph catalogs
(`engine/graphs/`, 76 teaching graphs; `engine/graph_builder.py`, 37 chart types),
calculators (`engine/calculators/power.py`, 34 types), distributions
(`engine/distributions.py`, 26), the data engine (`engine/datasets.py`, DuckDB),
the FastAPI routers (`engine/routers/`), and the Svelte UI
(`frontend/src/lib/components/`, 17 pages).

**Method & caveats.** Competitor capabilities are summarized from their documented
feature sets at a practitioner level, not from license-by-license enumeration.
Ratings use ● (full / first-class), ◐ (partial / via a module or workaround),
○ (absent / weak). Verdicts are directional, and intended to drive a roadmap.

---

## Resolution log (2026-10-09)

What changed since this audit was written — each item is built on the bundled R
runtime (see `docs/R_INTEGRATION_ROADMAP.md` and `docs/META_ANALYSIS_PLAN.md`).

| Audit claim | Status now |
|---|---|
| "No meta-analysis computation (plots only)" | ✅ Pooling/heterogeneity/forest/funnel/Egger/trim-fill via `metafor`/`meta` (Evidence Synthesis tab → Meta-Analysis) |
| "No mixed-effects / multilevel / GEE" | ✅ `lme4`/`glmmTMB`/`geepack`/`mmrm` — 11 Mixed-Models analyses (incl. ordinal, contrasts, diagnostics) |
| "No SEM" | ✅ `lavaan` — CFA/SEM/growth curve; plus EFA, reliability (ω/α), item analysis, IRT, DIF |
| "No ROC statistics (DeLong, partial AUC, decision curves)" | ✅ `r_roc_compare` (DeLong), `r_decision_curve`, `r_prediction_validate`, calibration, penalized Cox |
| "No method comparison (Passing-Bablok, Deming, Lin's CCC)" | ✅ Done — `passing_bablok`, `deming_regression`, `lins_concordance` |
| "No MANOVA statistics (Pillai/Roy/HL)" | ✅ Done — `manova` now reports Wilks, Pillai, Hotelling-Lawley and Roy |
| "Limited reporting/export; no dataset export endpoint" | ✅ Dataset CSV/Arrow export; R reporting (`gtsummary`) → DOCX/PDF/HTML/PPTX; report composer |
| "No scripting/automation" | ✅ **Complete** — Python & R consoles (`statsdesk` / `sd_*` SDKs, isolated subprocess runner, CodeMirror editor), run history / replay / code export / recipes, batch runner, headless CLI, a 166-example gallery, a visual **pipeline builder**, and an interval **scheduler** |
| "No validity / assumption guidance on results" | ✅ **Validity guardrails** — data-driven cautions with one-click recommended tests (Welch, Fisher, penalised logistic, negative binomial, RMST…), an analysis-**readiness** scan, and **smart role defaults** (`docs/VALIDITY_GUARDRAILS.md`) |
| "No Bayesian inference" | ✅ **Bayes factors** (R `BayesFactor`) — Bayesian t-test / ANOVA / regression / correlation / binomial with posteriors, credible intervals and Jeffreys evidence labels |
| "No adaptive / group-sequential trial design" | ✅ Done (R7 — Trial Design page: gsDesign, pmsampsize, WebPower) |
| "No quality/industrial toolkit (control charts, DOE, MSA)" | ✅ Done — **Quality & SPC** group: SPC charts (X̄-R/S, I-MR, p/np/c/u, EWMA, CUSUM, **Hotelling T², MEWMA**), capability, **Gage R&R + linearity/bias + attribute agreement**, Pareto; plus a **Design of Experiments** page (full/fractional factorial, Plackett-Burman, Box-Behnken, CCD) and factorial/RSM analysis |
| "No quality/DOE; no curve fitting; no time-series forecasting" | ✅ Done — Quality/DOE, nonlinear curve fitting / dose–response, and time-series (ARIMA / Holt–Winters / seasonal decomposition) all shipped (P1 #9, #11) |
| "No RevMan / risk-of-bias / GRADE tooling" | ✅ RevMan-5 CSV import/export, robvis traffic-light + summary (inline + PNG), and a GRADE summary-of-findings |
| "Finder wiring is a decision tree" | ✅ Rewritten objective-driven (`finder_schema.py`): per-objective inputs, `any` wildcard, refinements intersect matches |

**Current registry:** **345** analyses (237 Python + 108 R-backed) across 24
categories; **51 bundled datasets**; the R-backed families add Mixed Models,
Psychometrics, Causal Inference, Reporting, Clinical Prediction, advanced
Survival, and Trial Design. In addition, **93 classical analyses** are now
**R-standardized** — their statistics come from R's canonical implementations
while keeping the same id, dialog spec and result contract (with an automatic
Python fallback). See [`R_MIGRATION.md`](R_MIGRATION.md). The **Meta-Analysis**
section lives in its own tab (not the Catalog/Finder).

---

## 1. Executive summary

The app is a **free, open, cross-platform desktop statistics workbench** built on
Tauri 2 + Svelte 5 + Python/FastAPI + DuckDB. Its distinguishing bets are:

1. **Breadth of classical & clinical statistics in one place** — 345 registered
   analyses spanning means, proportions, nonparametrics, categorical/exact tests,
   regression, multivariate, survival, agreement, diagnostics, and epidemiology.
2. **Teaching-first output** — every analysis emits an **engine-authored step-by-step
   derivation** (`Result.steps`) and plain-language callouts, and 48 tests also accept
   **summary-statistics input** (mean/SD/n, counts, contingency tables, group means).
3. **Rich secondary content** — Test Finder, Test Catalog, Glossary, Study-Designs
   wizard with bias scoring, 26 distributions, 34 power/sample-size calculators, 18
   data-preparation recipes, a 76-graph teaching gallery, and a 37-chart builder.
4. **Medical/clinical depth unusual for a free tool** — agreement (κ/AC1/ICC/
   Krippendorff/Fleiss/Bland-Altman/SEM-MDC), diagnostic accuracy (ROC, Se/Sp, LR,
   CMH/Stuart-Maxwell/McNemar), and an epidemiology calculator suite (SMR/DSR/ISR,
   attributable fractions, E-value, competing risks, Poisson rate regression).

Its principal **strategic gaps** versus the incumbents are (✅/⏳ = status as of 2026-10-09):

- **No scripting / automation / reproducibility language.** ⏳ Open. SPSS Syntax, Minitab
  macros, jamovi/JASP R, and Julia all provide programmatic control; the app removed
  its generated `syntax` strings and offers none in their place (the data-preparation
  log remains).
- ~~**No Bayesian inference**~~ ✅ **Closed** — R `BayesFactor`: Bayesian t-test /
  ANOVA / regression / correlation / binomial with Bayes factors, posteriors and
  credible intervals (plus Tier-1 directional, contingency, model-comparison and
  meta-analytic Bayes factors).
- ~~**No mixed-effects / multilevel / GEE, no SEM**~~ ✅ **Closed** — R4/R4.5 (lme4/
  glmmTMB/geepack/mmrm) and R5 (lavaan: CFA/SEM/growth) ship today.
- ~~**No quality/industrial toolkit**~~ ✅ **Closed** — SPC control charts,
  process capability, Gage R&R, Pareto, and a Design of Experiments page.
- **No nonlinear curve fitting / dose-response** ⏳ Open (Prism's moat).
- ~~**No meta-analysis computation**~~ ✅ **Closed** — `metafor`/`meta` pooling,
  heterogeneity, bias and sensitivity in the Meta-Analysis tab.
- ~~**Limited reporting/export**~~ ✅ Mostly closed — dataset CSV/Arrow export, R
  `gtsummary` reporting to DOCX/PDF/HTML/PPTX, and a report composer.
- **No R/Python plugin ecosystem** ⏳ Open (jamovi/JASP modules; Julia packages).

---

## 2. The app at a glance

| Dimension | What ships today | Evidence |
|---|---|---|
| Registered analyses | **345** (237 Python + 108 R-backed) across 24 categories | `comp/registry` via `/api/tests` |
| Data engine | DuckDB (SQL console, transforms, checkpoints/rollback) | `engine/datasets.py` |
| Import | CSV (auto-sniff), Excel `.xlsx`, SPSS `.sav` (pyreadstat) | `datasets.import_file` |
| Export | Figures (PNG/JPEG/SVG/HTML/CSV + Python code); dataset CSV/Arrow; R report → DOCX/PDF/HTML/PPTX | `FigureBlock.svelte`; `routers/report.py` |
| Data preparation | 18 recipes + split-file + weight cases, preview + undo | `tests/preparation.py`, `PREP_BUILDERS` |
| Descriptive/Explore | 13 tests (summary, by-group, frequencies, binned, histogram, box, violin, QQ, scatter, corr-matrix, crosstab, missing, data-dictionary) | registry cat. *Explore & Describe* |
| Tests by family | Compare Groups 48 · Diagnostics 39 · Data Prep 22 · **Quality & SPC 18** · Tabulation 17 · Advanced 16 · Association & Regression 14 · Explore 13 · Reliability & Agreement 12 · Mixed Models 11 · Prediction & Accuracy 8 · Psychometrics 8 · Reporting 6 · Causal Inference 6 · Dimension Reduction 5 · Other 2 | registry (`/api/tests`) |
| Distributions | 26 interactive PDF/CDF views | `distributions.py` |
| Power & sample size | 34 calculators | `calculators/power.py` |
| Epidemiology | 2×2, diagnostic, prevalence, standardization, E-value, competing risks, Poisson rate regression, etc. (≈30 endpoints) | `routers/epidemiology.py`, Study-Designs page |
| Graphs | 76 teaching graphs (10 categories) + 37-chart builder (7 categories) | `graphs/`, `graph_builder.py` |
| Output | Typed blocks (text/table/figure/callouts), per-test step-by-step, summary-input runs, cached results | `results.py`, `OutputPage.svelte` |
| Learning content | Finder, Catalog, Glossary, Study Designs (bias matrix/checklist) | `finder.py`, `GlossaryPage`, `StudyDesignsPage` |
| Platform | Tauri desktop (Win/macOS/Linux); frontend + local Python engine | repo layout |

---

## 3. Competitor snapshots

**IBM SPSS Statistics** — the academic/social-science standard. Enormous breadth
(descriptives → GLM/MANOVA → mixed models → complex samples → survival → SEM via AMOS),
a full **Syntax** language and macro system, pivot-table Output Viewer, and mature
survey/categorical tooling. Strengths: comprehensiveness, syntax-based reproducibility,
survey/complex-samples, documentation. Weaknesses: dated UI, cost, heavy.

**Minitab** — the industrial/quality standard. Best-in-class **Design of Experiments**
(factorial → response surface → mixture → Taguchi), **control charts**, **process
capability (Cp/Cpk)**, **MSA/Gage R&R**, reliability/survival, and the "Assistant"
guided flows. Also solid general stats (GLM, regression, time series/ARIMA). Strengths:
quality engineering, DOE, guided UX. Weaknesses: cost; lighter on clinical diagnostics
and Bayesian.

**MedCalc** — clinical/biomedical statistics. Deep **diagnostic accuracy** (ROC curve
comparison, DeLong, partial AUC, reference intervals), **method comparison**
(Passing-Bablok, Deming, Bland-Altman), epidemiology, meta-analysis (some), many
medical calculators, and import of clinical data formats. Strengths: clinical method
comparison/ROC, compact and validated. Weaknesses: narrower general/multivariate scope.

**GraphPad Prism** — the life-sciences favorite. Exceptional **nonlinear regression /
curve fitting** (dose-response, binding, kinetics, global fitting), clean **scientific
graphs**, guided analyses (t/ANOVA/nonparametric), survival, and strong multiple-
comparisons handling. Strengths: curve fitting, publication plotting, ease of use.
Weaknesses: limited multivariate/ML, limited scripting, cost.

**jamovi** — free, open, spreadsheet-style, built on **R** (`jmv`). Rich core plus an
installable **module** ecosystem (GAMLj mixed models, MAJOR meta-analysis, medmod
mediation, reliability, Bayesian via modules, etc.). Strengths: free, extensible,
R-powered, friendly. Weaknesses: dependence on R runtime; some modules vary in polish.

**JASP** — free, open, with a standout **Bayesian** first-class workflow alongside
frequentist; beautiful clean output; ANOVA/regression/mixed models/meta-analysis/ML,
and an R-based module system. Strengths: Bayesian breadth, UX, teaching. Weaknesses:
slightly narrower on industrial/quality and some specialized clinical methods.

**Julia ecosystem** (JuliaStats and friends) — not a GUI but a **language**:
`Distributions.jl`, `GLM.jl`, `MixedModels.jl`, `HypothesisTests.jl`,
`MultivariateStats.jl`, `Survival.jl`, `StatsPlots.jl`, Bayesian via `Turing.jl`,
ML via `MLJ.jl`. Strengths: performance, arbitrary/custom modeling, reproducibility
as code, first-class mixed models and Bayesian. Weaknesses: no point-and-click UI,
expects programming, fragmented documentation.

---

## 4. Domain-by-domain comparison

Legend: ● first-class · ◐ partial/module/workaround · ○ absent/weak.

### 4.1 Data management & file I/O

| Capability | App | SPSS | Minitab | MedCalc | Prism | jamovi | JASP | Julia |
|---|---|---|---|---|---|---|---|---|
| In-app grid + editing | ● (Perspective + UNIVER) | ● | ● | ◐ | ◐ | ● | ◐ | ○ |
| SQL console | ● (DuckDB) | ○ | ○ | ○ | ○ | ○ | ○ | ● (query.jl) |
| CSV import | ● | ● | ● | ● | ● | ● | ● | ● |
| Excel import/export | ◐ import only | ● | ● | ● | ● | ● | ● | ◐ (pkg) |
| SPSS `.sav` import | ● | ● | ◐ | ◐ | ○ | ● | ● | ◐ |
| Dataset export endpoint | ○ (grid CSV only) | ● | ● | ● | ● | ● | ● | ● |
| Variable labels/levels | ● | ● | ● | ◐ | ◐ | ● | ◐ | ◐ |
| Checkpoints/rollback | ● | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| Multiple imputation | ○ (single fill only) | ● | ◐ | ○ | ○ | ◐ | ◐ | ◐ |

**Verdict:** strong modern data core (DuckDB + SQL + checkpoint/undo is better than
several incumbents), but **export and missing-data tooling are the weak spots**.

### 4.2 Data preparation

| Capability | App | SPSS | Minitab | jamovi | JASP |
|---|---|---|---|---|---|
| Recode/compute/transform | ● (18 recipes) | ● | ● | ● | ◐ |
| Z-standardize, rank, bin, dummy | ● | ● | ● | ● | ◐ |
| Filter/split/weight | ● | ● | ● | ◐ | ◐ |
| Aggregate/merge | ● | ● | ● | ● | ◐ |
| Undo/rollback of a step | ● | ○ | ○ | ○ | ○ |

**Verdict:** the app's **preview + checkpoint/undo** workflow is arguably best-in-class
for safety; only missing multiple/pattern-based imputation.

### 4.3 Descriptive & exploratory

| Capability | App | SPSS | Minitab | MedCalc | Prism | jamovi | JASP |
|---|---|---|---|---|---|---|---|
| Summary stats + CI | ● | ● | ● | ● | ● | ● | ● |
| Descriptives by group | ● | ● | ● | ● | ● | ● | ● |
| Frequencies / crosstabs | ● | ● | ● | ● | ◐ | ● | ● |
| Histogram/box/violin/QQ | ● | ◐ | ● | ◐ | ● | ● | ● |
| Correlation matrix heatmap | ● | ◐ | ● | ◐ | ◐ | ● | ● |
| Missing-values profile | ● | ● | ◐ | ○ | ○ | ◐ | ◐ |

**Verdict:** parity with the general packages; Prism still wins on plot aesthetics.

### 4.4 Foundations: means, proportions, nonparametrics

| Capability | App | SPSS | Minitab | MedCalc | Prism | jamovi | JASP |
|---|---|---|---|---|---|---|---|
| One/paired/independent t, z | ● | ● | ● | ● | ● | ● | ● |
| Welch, Yuen, TOST, non-inferiority | ● | ◐ | ◐ | ● | ◐ | ◐ | ◐ |
| Mann-Whitney, Wilcoxon, sign, KS, Brunner-Munzel | ● | ● | ● | ● | ◐ | ● | ● |
| Runs, Mann-Kendall, permutation test | ● | ◐ | ◐ | ◐ | ○ | ◐ | ○ |
| One/two-sample proportion, binomial | ● | ● | ● | ● | ◐ | ● | ● |

**Verdict:** **above-parity** for a free tool (equivalence/non-inferiority and
permutation built in). Missing exotic two-sample tests (Fligner-Policello,
Baumgartner-Weiss-Schindler, Epps-Singleton, Cucconi — see §6).

### 4.5 ANOVA family & repeated measures

| Capability | App | SPSS | Minitab | Prism | jamovi (GAMLj) | JASP |
|---|---|---|---|---|---|---|
| One-way / Welch ANOVA, Kruskal-Wallis | ● | ● | ● | ● | ● | ● |
| Two-way (Type II), ANCOVA | ● | ● | ● | ● | ● | ● |
| Repeated-measures / mixed (between×within) | ● | ● | ◐ | ● | ● | ● |
| Post-hoc (Tukey, LSD, Scheffé, Bonferroni, Games-Howell, Dunnett…) | ◐ (several) | ● | ● | ● | ● | ● |
| MANOVA / Hotelling | ● (Wilks, Pillai, Hotelling-Lawley, Roy) | ● | ● | ○ | ● | ● |
| Mixed-effects (LMM/GLMM), GEE | ○ | ● | ◐ | ○ | ● | ● |
| Sphericity / assumption tooling | ● (Mauchly, Levene, Bartlett…) | ● | ◐ | ◐ | ● | ● |

**Verdict:** the **fixed-effects** ANOVA family is strong; the app trails on
**random/mixed models** and reports **only Wilks' Λ** for MANOVA (no Pillai/Roy/
Lawley-Hotelling).

### 4.6 Categorical & exact tests

| Capability | App | SPSS | Minitab | MedCalc | jamovi | JASP |
|---|---|---|---|---|---|---|
| χ² independence/GOF, G-test | ● | ● | ● | ● | ● | ● |
| Fisher / Barnard / Boschloo | ● | ◐ | ◐ | ● | ◐ | ◐ |
| McNemar, Stuart-Maxwell, Cochran's Q | ● | ● | ◐ | ● | ◐ | ◐ |
| CMH stratified | ● | ◐ | ○ | ● | ○ | ○ |
| Cochran-Armitage trend, Breslow-Day, Fisher-Freeman-Halton, Bowker | ○ | ◐ | ○ | ◐ | ○ | ○ |

**Verdict:** **excellent** exact/clinical categorical coverage (Boschloo and CMH are
rare); the gap is a handful of trend/stratified-homogeneity exact tests.

### 4.7 Correlation & regression

| Capability | App | SPSS | Minitab | MedCalc | Prism | jamovi | JASP | Julia |
|---|---|---|---|---|---|---|---|---|
| Pearson/Spearman/Kendall, point-biserial | ● | ● | ● | ● | ● | ● | ● | ● |
| Simple/multiple linear regression | ● | ● | ● | ● | ● | ● | ● | ● |
| Logistic (binary/ordinal/multinomial), Poisson, negative binomial | ● | ● | ◐ | ● | ○ | ● | ● | ● |
| Polynomial regression | ● | ◐ | ● | ◐ | ● | ◐ | ● | ● |
| Model diagnostics (VIF, DW, BP, White, RESET, Chow, Cook, DFFITS, leverage, DFBETAs) | ● | ● | ◐ | ◐ | ◐ | ◐ | ◐ | ● |
| Regularized (ridge/lasso/elastic-net), robust, quantile, Tobit, beta, zero-inflated | ○ | ◐ | ◐ | ○ | ○ | ◐ | ◐ | ● |
| Mixed/panel models | ○ | ● | ◐ | ○ | ○ | ● | ● | ● |

**Verdict:** the **classical GLM + diagnostics** set is a highlight (better than
several incumbents). Missing modern/extended regression and mixed models.

### 4.8 Multivariate

| Capability | App | SPSS | Minitab | jamovi | JASP | Julia |
|---|---|---|---|---|---|---|
| PCA | ● | ● | ● | ● | ● | ● |
| Factor analysis + rotations + KMO/Bartlett + Cronbach α | ● (varimax/promax, parallel analysis, KMO/Bartlett, α, biplot) | ● | ● | ● | ● | ● |
| Cluster (k-means, hierarchical) | ● | ● | ● | ● | ● | ● |
| Discriminant analysis | ● | ● | ● | ◐ | ◐ | ● |
| MANOVA statistics (Pillai/Roy/HL) | ○ | ● | ● | ● | ● | ● |
| SEM / path analysis | ○ | ● (AMOS) | ○ | ◐ (module) | ◐ | ● (StructEquality) |

**Verdict:** basic multivariate is present and **factor analysis is well-covered**
(varimax/promax, KMO, Bartlett, parallel analysis, Cronbach α); the remaining gap is
**SEM / path analysis**.

### 4.9 Survival

| Capability | App | SPSS | MedCalc | Prism | jamovi | Julia |
|---|---|---|---|---|---|---|
| Kaplan-Meier, log-rank | ● | ● | ● | ● | ● | ● |
| Cox proportional hazards | ● | ● | ● | ● | ● | ● |
| Parametric survival (Weibull etc.) | ● | ● | ◐ | ○ | ◐ | ● |
| Competing risks (CIF, Gray's test) | ● (epi endpoints) | ◐ | ◐ | ○ | ○ | ◐ |
| Weighted log-rank, RMST, Schoenfeld/martingale, AFT, time-varying | ○ | ◐ | ◐ | ○ | ◐ | ● |

**Verdict:** **above-parity for a free tool**, including competing risks; lacks the
advanced weighted/assumption family.

### 4.10 Agreement & reliability

App ships **κ, weighted κ, Gwet's AC1, ICC, Krippendorff, Fleiss, intra-rater,
SEM/MDC, Bland-Altman** — matching or exceeding most general packages. Missing AC2,
Brennan-Prediger, Bangdiwala B, and average-measures ICC forms with exact CIs (JASP's
reliability module leads on ICC variants).

### 4.11 Diagnostic accuracy, ROC & method comparison

| Capability | App | MedCalc | SPSS | Prism | jamovi |
|---|---|---|---|---|---|
| Se/Sp, PPV/NPV, LR±, ROC/AUC | ● | ● | ● | ● | ◐ |
| Cutpoint (Youden), diagnostic accuracy table | ● | ● | ◐ | ◐ | ○ |
| **ROC comparison (DeLong), partial AUC, decision curves** | ○ | ● | ◐ | ○ | ○ |
| **Passing-Bablok, Deming, Lin's CCC** | ● | ● | ○ | ◐ | ○ |
| NRI/IDI | ◐ (epi reclassification) | ● | ◐ | ○ | ○ |

**Verdict:** a solid foundation but **the method-comparison/ROC-statistics niche is
where MedCalc is the clear benchmark** and the app's biggest clinical gap.

### 4.12 Epidemiology & clinical

The app's Study-Designs page exposes 2×2 measures, diagnostic accuracy, prevalence-
adjusted Se/Sp, misclassification, E-value, sample sizes, cumulative incidence,
incidence rate, NNH, SMR, directly/indirectly standardized rates, rate ratio/
difference, prevalence measures, attributable/impact fractions, multi-way sensitivity,
reclassification, competing risks, and Poisson rate regression. This is **comparable
to MedCalc's epi suite** and ahead of Minitab/Prism/jASP for epidemiology.

### 4.13 Power & sample size

34 calculators across t/ANOVA/proportions/correlation/regression/equivalence/survival/
epidemiology. **On par with** G*Power-style breadth and ahead of Prism/Minitab for a
built-in free module; missing Monte-Carlo/simulation-based power and exact power for
some nonparametrics.

### 4.14 Meta-analysis / evidence synthesis

| | App | Prism | MedCalc | jamovi (MAJOR) | JASP | Julia |
|---|---|---|---|---|---|---|
| Meta-analysis computation | ○ | ● | ◐ | ● | ● | ● (MetaAnalysis.jl) |
| Meta-analysis plots (forest/funnel) | ● | ● | ● | ● | ● | ● |

**Verdict:** the app **visualizes** meta-analysis but does **not compute** pooled
effects/heterogeneity/forest statistics — a concrete, high-value gap.

### 4.15 Bayesian statistics

App: ●. Bayesian t-test / ANOVA / regression / correlation / binomial **Bayes
factors** with posteriors and credible intervals (R `BayesFactor`), plus Tier-1
directional, contingency-table, all-subsets / general-model and meta-analytic
Bayes factors. JASP still leads on breadth (Stan-based GLMM/survival); jamovi
reaches Bayesian via modules and Julia via Turing.

### 4.16 Time series & trend

App has **Mann-Kendall, Pettitt, Ljung-Box, Durbin-Watson, Breusch-Godfrey, KPSS,
ADF, von Neumann, runs** — a respectable change/stationarity toolkit. Missing ARIMA/
SARIMA forecasting, exponential smoothing, seasonal decomposition, spectral, and
Phillips-Perron (Minitab/SPSS/Julia lead).

### 4.17 Quality, DOE, control charts, MSA

App: ○. **This is Minitab's uncontested moat** — DOE, control charts, process
capability, Gage R&R/MSA, reliability. If the app targets industry/metrology, this is
a strategic decision point.

### 4.18 Graphs & visualization

| Capability | App | Prism | Minitab | jamovi | JASP |
|---|---|---|---|---|---|
| Teaching graph gallery | ● (76) | ◐ | ◐ | ◐ | ◐ |
| Point-and-click chart builder | ● (37 types) | ● | ● | ◐ | ◐ |
| Grouped bar/box/violin/Pareto coloring | ● (shared palette) | ● | ● | ● | ● |
| Chart editing (drag/restyle) | ○ | ● | ● | ◐ | ○ |
| Interactive charts (zoom/hover) | ● (Plotly) | ◐ | ◐ | ◐ | ● |
| Export PNG/SVG/JPEG/HTML | ● | ● | ● | ● | ● |

**Verdict:** strong interactive/gallery breadth; **Prism still owns polished,
editable publication graphics**.

### 4.19 Output, reporting & reproducibility

| Capability | App | SPSS | Minitab | Prism | jamovi | JASP |
|---|---|---|---|---|---|---|
| Typed result output | ● | ● (pivot) | ● | ● | ● | ● |
| Step-by-step derivations | ● | ○ | ○ | ○ | ○ | ◐ |
| Summary-statistics input | ● (48 tests) | ◐ | ● | ◐ | ◐ | ○ |
| Syntax / script log | ○ | ● | ● | ◐ | ● (R) | ● (R) |
| Copy Python code for a figure | ● | ○ | ○ | ○ | ◐ | ◐ |
| PDF report export | ○ | ● | ● | ● | ◐ | ● |
| Results cache / re-run | ● | ◐ | ◐ | ◐ | ◐ | ◐ |

**Verdict:** the app **leads on pedagogy** (step-by-step + summary input + figure→Python)
but **lags on reporting/export and scripting**.

### 4.20 Scripting, extensibility & licensing

| Capability | App | SPSS | Minitab | MedCalc | Prism | jamovi | JASP | Julia |
|---|---|---|---|---|---|---|---|---|
| Scripting language | ○ | ● | ◐ | ◐ | ◐ | ● (R) | ● (R) | ● |
| Plugin/module ecosystem | ○ | ◐ | ◐ | ○ | ○ | ● | ● | ● |
| Open source / free | ● | ○ | ○ | ○ | ○ | ● | ● | ● |
| Cross-platform desktop | ● | ● | ● | ● | ● | ● | ● | ● |
| Large-data performance | ● (DuckDB) | ◐ | ◐ | ◐ | ○ | ◐ | ◐ | ● |

**Verdict:** the app competes on **free + open + modern stack + performance**; it
**cannot be extended by users** today, which is jamovi/JASP/Julia's key advantage.

---

## 5. Where the app leads (unique strengths)

1. **Teaching-grade output everywhere.** Engine-authored step-by-step derivations for
   essentially every analysis (a rare feature; only JASP edges near it in places).
2. **Summary-statistics input** for 48 analyses with a single-source-of-truth design —
   unusual outside dedicated calculators.
3. **Safety-first data prep** — preview + checkpoint/rollback of every transformation.
4. **Clinical exact/rare tests** (Boschloo, CMH, Stuart-Maxwell, Gwet AC1, SEM/MDC)
   and a **full epidemiology calculator suite** in a free tool.
5. **Interactive D3/Plotly graphs + a 76-graph teaching gallery + 37-chart builder.**
6. **Grounded test Finder + Catalog + Glossary + Study-Designs bias scoring** — a
   built-in methodology tutor.
7. **Modern data core** — DuckDB with SQL, fast imports, live grid (Perspective/UNIVER).
8. **Figure → Python code** and multi-format image/HTML export for reproducible figures.

---

## 6. Gap analysis & prioritized roadmap

Effort: S (≤1 week) · M (2–4 weeks) · L (1–3 months).

### P0 — close credibility gaps (high value, low/moderate effort)

| # | Gap | Why it matters | Competitor anchor | Effort | Status |
|---|---|---|---|---|---|
| 1 | **Meta-analysis computation** (fixed/random effects, DerSimonian-Laird/REML, I², τ², forest/funnel, Egger) | App has the plots, not the maths | Prism, jamovi MAJOR, JASP | M | ✅ Done (R1) |
| 2 | **ROC statistics**: DeLong AUC comparison, partial AUC, Youden cutpoint, decision curves | Core clinical use-case | MedCalc | M | ✅ Done (`r_roc_compare`, `r_decision_curve`) |
| 3 | **Method comparison**: Passing-Bablok, Deming, Lin's CCC | Clinical lab medicine | MedCalc | S–M | ✅ Done |
| 4 | **MANOVA statistics**: Pillai, Roy, Lawley-Hotelling (+ report all) | Only Wilks today | SPSS/Minitab | S | ✅ Done |
| 5 | **Dataset & report export** (CSV/Excel; HTML/PDF report of Output) | Basic expectation | all | S–M | ✅ Done (CSV/Arrow + R reporting → DOCX/PDF/HTML/PPTX) |
| 6 | **Scripting/automation** (a Python or R-style command log + batch runner; or restore a neutral, validated command language) | Reproducibility & power users | SPSS/Min/Minitab/R | M–L | ⏳ Open |

### P1 — expand into the incumbents' strongholds (strategic)

| # | Gap | Anchor | Effort | Status |
|---|---|---|---|---|
| 7 | **Bayesian analyses** (t, ANOVA, regression, correlation; priors, Bayes factors) | JASP/jamovi/Julia | L | ✅ Done (R `BayesFactor`: 5 core + Tier-1 directional/contingency/model-comparison/meta) |
| 8 | **Mixed-effects / multilevel models & GEE** | SPSS/jamovi GAMLj/JASP/Julia | L | ✅ Done (R4/R4.5, 11 analyses) |
| 9 | **Curve fitting / nonlinear regression** (dose-response, 4PL/5PL, global fit, Ki) | Prism | L | ✅ Done (`nonlinear_curve_fit`, `dose_response`) |
| 10 | **Quality & DOE** (control charts, Cp/Cpk, MSA/Gage R&R, factorial/RSM) | Minitab | L | ✅ Done (SPC + capability + Gage R&R + DOE design/analysis) |
| 11 | **Time-series forecasting** (ARIMA/SARIMA, ES, seasonal decomposition) | Minitab/SPSS | M–L | ✅ Done (`arima_forecast`, `exponential_smoothing`, `seasonal_decomposition`) |
| 12 | **Categorical exact extensions** (Cochran-Armitage, Breslow-Day, Fisher-Freeman-Halton, Bowker, exact McNemar) | SPSS/MedCalc | M | ✅ Done (`cochran_armitage`, `breslow_day`, `fisher_freeman_halton`, `bowker_test`, `mcnemar_exact_test`) |
| 13 | **Extended regression** (ridge/lasso/elastic-net, robust/quantile, beta/Tobit/zero-inflated) | SPSS/R/Julia | L | ✅ Done (`penalized_regression`, `robust_regression`, `quantile_regression`, `beta_regression`, `tobit_regression`, `zero_inflated_regression`) |
| 14 | **Additional two-sample/scale nonparametrics** (Fligner-Policello, BWS, Epps-Singleton, Cucconi, Ansari-Bradley, Siegel-Tukey, Klotz) | SPSS/R | M | ✅ Done (BWS, Fligner-Policello, Epps-Singleton, Zhang Z_C/Z_A/Z_K, two-sample CvM, Siegel-Tukey, Moses, Conover, Klotz, Ansari-Bradley, Lepage, Cucconi, Mood, exact Wilcoxon; plus k-sample Brown-Forsythe/Alexander-Govern/van der Waerden/k-sample AD/Quade/Durbin/Skillings-Mack) |
| 15 | **Missing data** (multiple imputation, pattern analysis) | SPSS/jamovi | M–L | ✅ Done (`r_missing_patterns`, `r_multiple_imputation`) |

### P2 — polish & parity niceties

| # | Gap | Anchor | Effort |
|---|---|---|---|
| 16 | Export-friendly table styling (APA/LaTeX) and an editable chart surface | Prism/SPSS | M |
| 17 | Exact/permutation power (Monte-Carlo power) | G*Power/R | M |
| 18 | Survey/complex-samples weighting and design effects beyond split/weight | SPSS | L |
| 19 | ICC average-measures forms with exact CIs; AC2; Brennan-Prediger | JASP | S–M |
| 20 | Plugin/module system (user scripts or WASM/R bridges) | jamovi/JASP | L |

---

## 7. Positioning recommendations

1. **Don't fight Minitab on DOE/quality and Prism on curve fitting yet.** Lean into the
   app's identities: *teaching-grade output*, *free/open*, *clinical exact tests +
   epidemiology*, and *modern data core*.
2. **Make reproducibility a headline again** — the step-by-step + summary-input +
   figure→Python story is strong, but the removal of the command log leaves a
   reproducibility hole. Restore it as a **neutral, validated** run record (JSON
   recipe per run) with a **batch/replay** runner and an **R/Python export**.
3. **Win the clinical niche** by shipping P0 #1–#3 (meta-analysis, ROC comparison,
   method comparison) — this is where a free tool with the app's clinical breadth can
   displace paid seats.
4. **Close the multivariate credibility gap** (P0 #4) so the "345 analyses" claim
   is uniformly deep.
5. **Treat Bayesian + mixed models as the next frontier** (P1 #7–#8) — these are the
   most common reasons users cite for choosing JASP/jamovi/SPSS/Julia over a desktop
   tool.

---

## 8. Deep dive — the burden of adding scripting (Python / R)

> **Update 2026-10-13:** Stage 2 below (**Python console**) is now **shipped**,
> together with Stage 0/1 (**run history + replay + code export**). See
> [`SCRIPTING_IMPLEMENTATION.md`](./SCRIPTING_IMPLEMENTATION.md). The **R
> console** (Stage 3) is designed and stubbed but not yet enabled; the rest of
> this section is the original cost analysis.

**Short answer.** The cost ranges from **small** to **very large** depending on what
"scripting" means. Because the app is already a Python application with a spawned
Python engine, **Python scripting is comparatively cheap**; **R scripting is expensive**
mainly because of runtime bundling.

Relevant architecture (verified):
- The Tauri shell (`desktop/src-tauri/src/lib.rs`) spawns `python main.py --auto-port`,
  reads the announced port, and hands `base_url` to the frontend via the
  `engine_config` command. The engine is therefore **already a local Python process**.
- Results render through the typed block contract (`engine/results.py`,
  `shared/result.schema.json`).
- There is a **planned R bridge** for built-in modules — `Rscript` + JSON subprocess —
  in `docs/MEDICAL_RESEARCH_EXPANSION_PLAN.md` (§3–4), but **no user scripting**
  exists anywhere today.
- Precursors already present: the data-preparation **syntax log**
  (`engine/datasets.py::syntax_log`) and **"Copy Python code"** on figures
  (`frontend/src/lib/components/FigureBlock.svelte`). The removed result-level `syntax`
  field was cosmetic and often invalid, which is why any export should emit *real,
  runnable* code rather than command strings.

### 8.1 Five things "scripting" could mean

| Option | What it is | New runtime? | Effort | Risk |
|---|---|---|---|---|
| **0. Recipe replay** | Record each run/prep as a JSON recipe; re-run/batch. No arbitrary code. | No | **S (1–3 wk)** | Low |
| **1. Code export** | Generate **R/Python** code for a completed analysis (not executed). | No | **S–M (2–4 wk)** | Low |
| **2. Python console** | User writes Python; engine runs it; tables/figures become blocks. | No (engine is Python) | **M (4–7 wk)** | Med–High |
| **3. Command syntax (DSL)** | SPSS/Minitab-style command language parsed & executed. | No | **M–L (6–10 wk)** | High (parser/coverage) |
| **4. R console** | User writes R; needs R runtime + bridge. | **Yes (+100–150 MB)** | **L (8–14 wk)** | High |

### 8.2 What each option actually costs (grounded in this repo)

**Common to any executing console (options 2/3/4):**
- A **subprocess runner** — never run user code in the FastAPI process:
  `engine/script_runner.py` + `/api/script/run` + `/api/script/cancel`, with timeout,
  memory cap, stdout/error capture, and cancellation. *(2–3 wk)*
- A **block bridge** — expose `data` (the current DuckDB dataset as a pandas
  DataFrame) plus helpers `result()`, `table()`, `figure()`, `text()` from
  `results.py`, and capture figures/tables into the existing contract. This is the
  design crux: either an explicit SDK, or auto-capture of stdout/matplotlib/plotly.
  *(1–2 wk)*
- A **console page** — `ScriptPage.svelte` + CodeMirror 6 editor, run/stop, dataset
  picker, output pane reusing the OutputPage block renderers, save/load, history, and
  a nav entry. *(2–3 wk)*
- **Hardening/tests** — infinite-loop kill, Windows/macOS process handling, and golden
  tests. *(1–2 wk)*

**Option 2 (Python)** reuses the bundled engine venv (pandas/scipy/statsmodels/
sklearn/plotly/lifelines are already present) and can import the engine's own modules
(`results`, `analyzer`), so a solid v1 is **~4–7 weeks** with **no packaging change**.

**Option 4 (R)** must additionally add: R runtime bundling per OS, the `Rscript`
bridge + JSON I/O, offline package installation/versioning, macOS signing/notarization
of `R.framework`, and separate golden tests. The existing plan budgets **~4 weeks just
for bridge + bundling + the first module** (`MEDICAL_RESEARCH_EXPANSION_PLAN.md` §5,
Phase A); a scripting UI on top brings it to **~8–14 weeks** with far higher ongoing
maintenance.

**Options 0/1** avoid execution risk entirely and recover much of the *value*
(reproducibility) at low cost.

### 8.3 Main risks and non-obvious burdens

1. **Security model.** Arbitrary scripting is intentional code execution on the user's
   machine — acceptable for a single-user desktop app, but the engine currently uses a
   placeholder token (`"dev"`) and binds localhost; if it ever becomes remote this is
   dangerous. Keep execution in a child process.
2. **Robustness.** Infinite loops, huge memory, blocking plots, and native crashes must
   not take down the engine — hence subprocess isolation is mandatory.
3. **Cross-platform packaging.** Trivial for Python (already bundled); significant for R
   (signing/notarization, `R.framework` on macOS, portable R on Windows/Linux).
4. **Scope creep.** Once scripting exists, users expect the full engine API, data
   frames, graphics, saving, and rich error surfaces — it becomes a product, not a
   feature.
5. **Maintenance.** R package/version drift is a recurring cost the Python side largely
   avoids.

### 8.4 Recommended staging

Build cheapest-first and only invest in the expensive tier when a concrete audience
needs it:

1. **Stage 0 — recipe replay (S):** persist a neutral JSON recipe for every run/prep
   and add "re-run"/batch. Recovers reproducibility without execution.
   *(✅ run history + replay shipped; batch runner still open.)*
2. **Stage 1 — code export (S–M):** generate runnable **Python** (later **R**) for a
   completed analysis; reuses the figure→Python precedent and carries zero execution
   risk. *(✅ shipped for analyses and scripts.)*
3. **Stage 2 — Python console (M):** subprocess runner + block SDK + editor page. This
   is where real power-user scripting lives, at moderate cost and no packaging change.
   *(✅ shipped — `script_runner.py`, `statsdesk` SDK, CodeMirror editor, isolated
   process + timeout + cancel.)*
4. **Stage 3 — R (L):** only if users need R libraries/scripting specifically; build on
   the planned `r_bridge.py`, and prefer **internal R-backed modules**
   (metafor/lavaan/mirt) over an open R console initially.
   *(✅ shipped — R console via the `run_script` action + `sd_*` SDK; ggplot/base
   graphics render to PNG `image` blocks. See `SCRIPTING_IMPLEMENTATION.md` §8.)*

### 8.5 Decisions needed before an executable plan

1. **Goal** — *reproducibility* (record/replay, export code) or *extensibility* (users
   add new analyses)? This decides Stage 0/1 vs Stage 2/3.
2. **Python, R, or both?** If both, is R for *running user code* or only for the
   built-in metafor/lavaan/mirt modules already planned?
3. **Audience** — power users only, or a teaching tool (favoring a small, documented
   API and safe examples)?
4. **Acceptable risk** — may scripts execute on the user's machine (single-user
   desktop), or must they be sandboxed/read-only with no network?
5. **Bundle tolerance** — is a **+100–150 MB** increase acceptable for R? (Python adds
   ~0.)

---

## Appendix A — analysis inventory by category

| Category | Count | Representative tests |
|---|---|---|
| Assumptions & Diagnostics | 39 | Shapiro-Wilk, Anderson-Darling, Levene/Bartlett/Fligner/Brown-Forsythe/Cochran C, VIF/tolerance/condition index, Cook/DFFITS/leverage/DFBETAs, Durbin-Watson/Breusch-Godfrey/Ljung-Box, KPSS/ADF/Pettitt, Grubbs/Rosner/MCD/IQR, Mardia/Bartlett sphericity/Mauchly |
| Data Preparation | 24 | filter, select/drop vars, compute, recode, bin, rank, standardize, scale range, dummy code, missing fill/indicators/profile, merge, split file, weight, type convert, aggregate, **pivot long↔wide via tidyr — spread in place (replace / new dataset / add columns)** |
| Tabulation | 17 | frequency/relative/cumulative, crosstab 2×2 & R×C, proportion, odds ratio/RR, effect sizes, outliers, regression coefficients, ANOVA table, multiple testing, pivot, post-hoc, diagnostic accuracy, agreement |
| Compare Groups | 17 | independent/Welch t, Mann-Whitney, Kruskal-Wallis, Friedman, Mood, Jonckheere, Page, Wilcoxon (1-sample/paired), sign (1-sample/paired), Brunner-Munzel, two-sample KS, permutation test/MANOVA, post-hoc (between/repeated) |
| Compare Means | 16 | 1-sample t/z, paired/independent/Welch t, Yuen, F-test variances, one-way/Welch/two-way/repeated/mixed ANOVA, ANCOVA, MANOVA, Hotelling T², TOST, non-inferiority |
| Categorical | 16 | χ² independence/2×2/GOF, G-test, multinomial, Fisher/Barnard/Boschloo, CMH, McNemar, Cochran's Q, Stuart-Maxwell, proportion (1-/2-sample), Poisson GOF |
| Explore & Describe | 13 | summary, by-group, frequencies, binned, histogram, box, violin, QQ, scatter, corr-matrix, crosstab, missing profile, data dictionary |
| Regression | 10 | SLR, MLR, polynomial, logistic, ordinal/multinomial logistic, Poisson, negative binomial, calibration, Hosmer-Lemeshow |
| Agreement | 9 | Cohen/weighted κ, Gwet AC1, ICC, Krippendorff, Fleiss, intra-rater, SEM-MDC, Bland-Altman |
| Correlation | 4 | Pearson, Spearman, Kendall τ-b, point-biserial |
| Survival | 4 | Kaplan-Meier, log-rank, Cox PH, parametric survival |
| Diagnostic | 3 | ROC, Se/Sp, likelihood-ratio analysis |
| Cluster | 2 | k-means, hierarchical |
| Estimation | 2 | bootstrap CI, prediction interval |
| Dimension Reduction / Factor / Multivariate | 3 | PCA, factor analysis, discriminant analysis |
| Other / Trend-TS | 2 | runs test, Mann-Kendall |

**Total: 345 registered analyses** (plus ~30 epidemiology endpoints and, separately,
76 teaching graphs, 37 chart types, 34 power calculators, 26 distributions).

---

## Appendix B — sources of truth in this repository

- Analyses: `engine/analyzer.py` (`TEST_REGISTRY`), exposed at `GET /api/tests`.
- Result contract & step-by-step: `engine/results.py`, `shared/result.schema.json`.
- Summary-statistics input: `engine/summary_input.py`, `shared/summary_tests.json`.
- Graphs: `engine/graphs/` (76), `engine/graph_builder.py` (37).
- Power: `engine/calculators/power.py` (34).
- Distributions: `engine/distributions.py` (26).
- Epidemiology: `engine/epidemiology.py`, `engine/routers/epidemiology.py`.
- Data engine: `engine/datasets.py` (DuckDB, prep log, checkpoints).
- UI pages: `frontend/src/lib/components/` (17 pages).
- Existing gap backlog: `MISSING_TESTS.md` (Part B), `docs/audit_report*.md`.

---

## 9. Remaining work (2026-10-10)

What is still **not** shipped, ordered by priority. (Closed items are in the
[Resolution log](#resolution-log-2026-10-09); the app now has **345** analyses,
51 datasets, and full quality/DOE + R-integration coverage.)

### P0 — credibility / completeness

| # | Gap | Anchor | Notes |
|---|---|---|---|
| 1 | **Scripting / automation / reproducibility** | SPSS / jamovi / JASP / Julia | ✅ **Complete** — Python & R consoles, run history, replay, code export, recipes, batch runner, headless CLI, a visual **pipeline builder**, and an interval **scheduler**. |
| 2 | **Method-comparison extras** — partial AUC, NRI/IDI reporting, non-parametric slope tests | MedCalc | Passing-Bablok/Deming/Lin's CCC are done; partial AUC via `pROC` and a clean NRI/IDI block are still missing. |
| 3 | **RevMan round-trip fidelity** — events/means modes beyond generic | Cochrane workflows | CSV import/export ships for the common layouts; deeper RevMan field mapping is still thin. |

### P1 — expand into incumbent strongholds

| # | Gap | Anchor | Notes |
|---|---|---|---|
| 4 | ~~**Bayesian inference**~~ (t, ANOVA, regression, correlation; priors, Bayes factors) | JASP / jamovi / Julia | ✅ Done via R `BayesFactor`. |
| 5 | ~~**Nonlinear curve fitting / dose-response**~~ (4PL/5PL, binding, kinetics, global fit) | Prism | ✅ Done (`nonlinear_curve_fit`, `dose_response`). |
| 6 | ~~**Time-series forecasting**~~ (ARIMA/SARIMA, ES, seasonal decomposition, spectral, Phillips-Perron) | Minitab / SPSS | ✅ Done (`arima_forecast`, `exponential_smoothing`, `seasonal_decomposition`); Phillips-Perron still open. |
| 7 | ~~**Extended regression**~~ — ridge/lasso/elastic-net (general), robust/quantile, Tobit, beta, zero-inflated/hurdle | SPSS / R / Julia | ✅ Done (`penalized_regression`, `robust_regression`, `quantile_regression`, `tobit_regression`, `beta_regression`, `zero_inflated_regression`). |
| 8 | ~~**Categorical exact extensions**~~ — Cochran-Armitage, Breslow-Day, Fisher-Freeman-Halton, Bowker, exact McNemar | SPSS / MedCalc | ✅ Done (`cochran_armitage`, `breslow_day`, `fisher_freeman_halton`, `bowker_test`, `mcnemar_exact_test`). |
| 9 | **Additional two-sample / scale nonparametrics** — Fligner-Policello, Baumgartner-Weiss-Schindler, Epps-Singleton, Cucconi, Lepage, Zhang, Ansari-Bradley, Siegel-Tukey, Klotz | SPSS / R | |
| 10 | **Correlation extensions** — partial/semi-partial, distance correlation, tetrachoric/polychoric/polyserial, canonical correlation | R / SPSS | |
| 11 | **Effect sizes** — Cliff's delta, Vargha-Delaney, common-language, generalized η² | R | |
| 12 | **Survival extras** — weighted log-rank (Gehan/Tarone-Ware/Fleming-Harrington), Nelson-Aalen, actuarial life tables | SAS / R | RMST/AFT/Fine-Gray/time-varying/Schoenfeld are done (R2). |

### P2 — quality / DOE polish

| # | Gap | Notes |
|---|---|---|
| 13 | **DOE depth** — mixture designs, Taguchi / robust parameter design, definitive screening, multi-response desirability optimisation, design augmentation | Generation covers factorial/fractional/PB/Box-Behnken/CCD; RSM has contour + 3D surface + stationary point. |
| 14 | **SPC extras** — zone charts, pre-control, short-run (Z-MR), acceptance sampling (OC curves), tolerance intervals, custom rule builder, phased baselines, T² contribution plots | Core Shewhart/EWMA/CUSUM/T²/MEWMA + WE/Nelson rules ship. |
| 15 | **MSA extras** — Gage R&R X̄-R method variant, bias-only study, stability study, attribute within-appraiser (replicates) | ANOVA Gage R&R, linearity/bias and attribute agreement ship. |

### Platform / infrastructure

| # | Gap | Notes |
|---|---|---|
| 16 | **macOS/Linux R bundles** (`scripts/build_r_bundle.sh`) + release packaging | Windows bundle is built; other platforms pending. |
| 17 | **Auto-updater, file associations, code-signing/notarization** | Deferred. |
| 18 | **Golden fixtures vs direct R** for meta/mixed/psych (`tests_auto/fixtures/`) | Confidence in R parity. |
| 19 | **Survey weights / complex samples** | Only split/weight currently. |
| 20 | **Plugin / module ecosystem** | jamovi/JASP/Julia advantage. |
| 21 | **Tech debt** — retire the duplicate fixed-effect helper in `engine/study_designs.py`; verify the concurrency model (audit S6); accessibility/contrast pass | |

**Note.** Meta-Analysis is now complete through Phase 5 (pairwise core,
diagnostics incl. Baujat/influence + RVE, NMA, DTA, dose-response,
risk-of-bias/robvis, GRADE, RevMan). Remaining meta depth would be NMA
node-splitting/design-by-treatment, DTA meta-regression, and network
inconsistency plots.

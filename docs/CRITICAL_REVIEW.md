# Critical Review & Roadmap to a Research-Grade Statistics Package

**Status:** updated 2026-11-24 to the state of branch `phase2-continued` (local
commits; not yet merged or run in CI). The first review was a code-level audit of
`main` @ `bb6bf80` on 2026-10-23; where this version says "was", it quotes that
audit.

The bar is unchanged: the project aims to be a *research standard* next to SPSS,
Minitab, jamovi and JASP, and in its clinical, laboratory and industrial niches next
to MedCalc, GraphPad Prism, SAS and JMP (§9.1). That bar is not "has many features".
It is **"a reviewer, a regulator or a thesis committee will accept numbers produced
by this tool without re-running them in R."**

The October review found the biggest gaps in **security, distribution, model depth,
validation and output persistence**. All of them except distribution are now closed
in code. Distribution and the last validation evidence need things this repository
cannot produce alone: other operating systems, a signing certificate, CI minutes and
other packages' printed outputs (§10, "Blocked").

---

## 0. Executive summary

| # | October 2026 | Now |
|---|---|---|
| 1 | **Breadth, shallow core.** 345 fixed-shape dialogs; regression, logistic and factorial ANOVA weaker than jamovi's free core. | **A real model builder.** Linear, Generalized Linear, Mixed, Generalized Mixed, Survival and GEE models on one specification: factors, interactions, nesting, contrasts, SS I/II/III, EMMs, blocks, robust SEs, save-back, a prediction profiler and SPSS/SAS/Stata/R compatibility presets. 375 built-in analyses; the narrow ids are aliases of builder presets. |
| 2 | **Not shippable.** No auth, open CORS, arbitrary code execution reachable from any web page; Python not bundled. | **Safe; not yet installable.** Per-launch bearer token, strict CORS and Host checks, guarded SQL. The engine bundle script and launcher exist, but the bundle has not been built, tested on a clean machine or signed, and macOS has no bundle. |
| 3 | **Numbers can't be audited.** Silent R→Python fallback, no versions recorded, circular tests. | **Auditable.** Every result carries provenance (engine, packages, versions, seed); fallbacks are visible. A validation dossier checks all 58 NIST StRD datasets and 25 published worked examples. Golden files from SPSS, Stata or SAS are still missing. |
| 4 | **Results don't persist.** In-memory output log, no project file. | **Persistent and reproducible.** `.sdproj` projects with notes, autosave, re-run-and-compare on open, runnable R or Python code for every result, an append-only hash-chained audit trail with signatures. |
| 5 | **Slow architecture.** Rscript per call (~4.5 s), one global lock, JSON transport. | **Fast enough.** Persistent R worker pool (warm t-test on 10k rows ~0.14 s), concurrent job queue with cancellation, binary column transport. |
| 6 | **Teaching layer stands out.** | **Still the wedge**, now with analysis checklists, a course kit and a user guide. |

**What is left** (§10): build and sign the installers and test them on clean
Windows, macOS and Linux machines; run the one CI pass reserved for the end of the
project; collect golden outputs from SPSS/Stata/SAS and MedCalc/Prism; reproduce
Field's chapters; publish the dossier, guide and paper. Engineering debt that does
not block research use is listed in §6 and §7.

---

## 1. What is genuinely good (keep and amplify)

- **Engine-authored derivations.** `steps` come from the same locals as the tables,
  enforced by an AST test (`test_steps_source.py`). No competitor does this.
- **Summary-statistics input** that reproduces the full derivation.
- **Validity guardrails and analysis checklists** that act on the data and fit and
  suggest (not force) alternatives with one-click reruns, with citations against
  two-stage testing (§3.5). `engine/guardrails.py`, `engine/checklists.py`.
- **Typed result contract** (`shared/result.schema.json` → generated TS types), the
  base of the module SDK, publication export and the audit trail.
- **Clinical and laboratory depth**: exact 2×2 family, agreement, ROC criteria and
  comparison, method comparison (CLSI EP09), reference intervals (CLSI EP28), Westgard
  QC, decision curves, competing risks, meta-analysis, adjusted survival curves.
- **Validation you can read**: [VALIDATION.md](VALIDATION.md), IQ/OQ reports and a
  locked list of every default ([RELEASE_DEFAULTS.md](RELEASE_DEFAULTS.md)).
- **DuckDB** as the data store, with SPSS-style Select Cases, Weight Cases, Split File
  and multiple imputation as dataset states honoured by every analysis.

---

## 2. P0: blockers

### 2.1 Security — **resolved**
Was: `allow_origins=["*"]`, an unchecked `"dev"` token, and endpoints that run Python,
R and raw SQL, reachable by any web page through a fixed or scannable port.

Now: a 256-bit per-launch token passed outside argv and required as
`Authorization: Bearer` on every request; CORS limited to the Tauri origin (and the
dev origin behind a flag); Host header checked against `127.0.0.1:<port>`; SQL and
filter expressions go through `engine/sql_guard.py` with external access disabled.
An automated test checks that a foreign origin is refused. *(`engine/security.py`,
`engine/sql_guard.py`)*

Still worth doing: move IPC off TCP (named pipe or Tauri commands).

### 2.2 Distribution — **open (blocked on machines, a certificate and CI)**
Was: Python, the venv and the engine sources not bundled; R only for Windows; no
signing.

Now: `scripts/build_engine_bundle.ps1` stages a relocatable Python
(python-build-standalone) with the locked packages, and the launcher resolves the
bundled engine and R. Still to do, none of which this repository can finish alone:
- run the staging script (a ~50 MB download, awaiting approval) and install the
  result on a clean Windows VM;
- macOS: ship XQuartz's X11 libraries for `gdtools` inside the bundle (relink with
  `install_name_tool`) or require XQuartz; build the macOS R bundle (needs a Mac or CI);
- Linux bundle and a clean-VM test;
- code signing (Authenticode, Apple notarization) once a certificate exists;
- the updater, file associations, and a core install plus optional module packs
  (`engine/r/win-x64` is 1.1 GB).

### 2.3 Numerical provenance — **resolved**
Every result has a `provenance` block (engine R or Python, package and function,
app version, git SHA, seed, dataset hash), shown as a footer and stored in run
history. Python runs only when R is unavailable or fails, and then with a visible
banner naming the R error. The sklearn logistic fallback was replaced by true MLE.
*(`engine/provenance.py`, `engine/r_migration.py`)*

### 2.4 Validation — **mostly resolved; golden files blocked**
Was: tests compared the engine with the library it calls.

Now ([VALIDATION.md](VALIDATION.md)): every certified value of the 58 NIST StRD
datasets (nonlinear models from both NIST starting points), 16 NIST/SEMATECH
e-Handbook examples computed by Dataplot, and 9 textbook examples (Montgomery,
Hosmer & Lemeshow, Agresti ×2, Fisher's analysis of Student's sleep data, Hollander
& Wolfe ×3, Mendel's peas), each run through the analysis a user would run and
required to the printed digits. Building it found and fixed real bugs: `lm()`
dropping terms on Filip, cancellation in one-way ANOVA, loose nonlinear tolerances,
Passing–Bablok implemented as Theil–Sen, Deming's λ labelled backwards, Cox risk
sets summed in data order, rank tests reporting only the normal approximation for
small samples, and a goodness-of-fit test that could not take expected proportions. Cross-checking the most-used analyses
(`engine/tests_auto/test_cross_checks_common.py`, against R and hand formulas) then found
more: the TOST equivalence test used the wrong tail for both one-sided tests (equivalent
data came out "not equivalent"); paired TOST tested standardized bounds while labelling
them raw; Fleiss' kappa had a zero standard error; Cronbach's alpha was the standardized
alpha; PCA eigenvalues were inflated by n/(n − 1); Krippendorff's alpha was wrong at every
level (it now reproduces Krippendorff's 2011 worked example and handles missing ratings);
the mixed ANOVA's sums of squares were wrong (negative SS, infinite F); and four analyses
did not run from their dialogs at all (prediction interval, mixed ANOVA, RMST with text
arms or the default τ, and grouped Nelson–Aalen, which showed an empty table). A third
batch (`test_cross_checks_batch3.py`, against PMCMRplus, DescTools, pROC, survival, MASS,
polycor and scipy) found the most yet. In the post-hoc tests, Holm's adjustment ran its
monotone step backwards, so every adjusted p became the largest one. Dunnett's test was
a one-sided z with a Bonferroni factor rather than the multivariate t. Games–Howell
reported unadjusted Welch p-values. Tukey used one harmonic-mean n instead of
Tukey–Kramer. Dunn and Conover were unadjusted, although the column said "Adjusted p".
Conover used Σ R̄²/N where the formula has the Kruskal–Wallis H. Nemenyi and Conover
after Friedman ranked all values together instead of within subjects. p-values were
computed as 1 − cdf, so they floored at 2.2e-16. The repeated-measures default applied
no adjustment at all; it is now Holm, and the unadjusted methods are labelled as such.
Other analyses were also wrong:
- Breslow–Day flipped some strata's tables and did not compute the Breslow–Day statistic.
- Jonckheere–Terpstra reported increasing trends as decreasing.
- Siegel–Tukey, through a DescTools 0.99.60 bug, dropped most continuous values before
  ranking (it is now computed directly).
- Cox–Stuart reported p = 0.
- The Poisson goodness-of-fit test left out the upper tail, rescaled every expected count
  and used the wrong df.
- The Tabulation 2×2 table reported Yates' χ² as Pearson's.
- The diagnostic-accuracy cutoff came out as ∞.
- The DeLong comparison printed both AUCs as "the difference".
- The Tabulation frequency table crashed on categories.
- The survival summary table was empty.

A fourth batch (`test_cross_checks_batch4.py`, against irrCAC, vegan, polycor,
survival, lmtest, scikit-learn and the published formulas) found more of the same kind:
- **Statistics that were not what their names said:** Cucconi's test was a Wilcoxon +
  Mood sum. Fligner–Policello used a Welch-type variant whose z was twice the 1981
  statistic. Klotz used Blom's scores instead of Klotz's. The Tabulation "Tukey" was
  Bonferroni with unadjusted z intervals. Gwet's AC2 used the unweighted chance
  agreement (0.79 instead of irrCAC's 0.59).
- **Analyses that did not run:** the exact r×c test failed on any table larger than
  2×2; Parametric Survival needed a package the app does not ship (it now shares Life
  Data's maximum-likelihood fits, checked against `survreg`); the relative and
  cumulative frequency tables crashed on categories.
- **Wrong or misleading numbers:**
  - ARIMA was not the exact maximum-likelihood fit (it now matches R's
    `arima(method = "ML")`), and its automatic order search compared AICs across
    different differencing.
  - The continuous-outcome table showed means with a rank-test p.
  - The weighted log-rank "Z" was the unstandardised O − E.
  - Zelen's p was read from text rounded to 3 decimals.
  - Brennan–Prediger, AC2, Buishand and SNHT printed p = 0.
  - Phillips–Perron hid that its p is a table bound.
  - EWMA and CUSUM took σ from the overall SD (now MR̄/d₂).
  - The Hotelling T² chart used the Phase II limit for its own baseline points.
  - Quade is now the standard F test.
- **Display:** about two dozen sentences printed "p = p = …".

A fifth batch (`test_cross_checks_batch5.py` and `test_cross_checks_prep.py`, against
statsmodels, psych/`factanal`, `cmprsk`, `nls`, `hclust`/`kmeans`, scikit-learn and
pandas) checked the data-preparation steps and the remaining tractable analyses:
- **Data steps that turned missing values into numbers:** binning put a missing value in
  the top bin, equal-count binning ranked missing values, ranking gave them ranks, and
  dummy coding made them 0. "High" tie ranking reversed the whole order.
- **Wrong results:**
  - The response-surface stationary point dropped half of every interaction term, so the
    optimum and its predicted response were wrong.
  - k-means stopped at local optima (Lloyd's algorithm with 10 starts); it now uses 100
    starts and Hartigan's transfers, and reaches R's optimum.
  - The survival-curve risk table showed 0 at risk at time 0, and every later count
    was one step behind.
  - MANCOVA called a factor "significantly associated" at p = 0.77.
  - A falling 4PL curve reported Bottom > Top.
- **Missing output:** Factor Analysis crashed (a missing import). It now warns on Heywood
  cases and fixes the sign of each factor. EFA showed no loadings, communality or
  variance table.
- **Display:** the DiD and weighting tables showed an empty z column (now t), RSM listed
  internal term names, and the binned frequencies labelled the first bin "−∞".

The data-preparation steps have no tier of their own (the tiers cover analyses), but
all 28 are now compared with pandas, missing values included.

A sixth batch (`test_cross_checks_batch6.py`) reached the specialised analyses:
- **References used:**
  - Bayes factors by numerical integration of the published likelihoods and priors
    (JZS t, Zellner–Siow regression, Jeffreys' exact correlation, logistic-prior
    binomial, Gunel–Dickey contingency).
  - CFA and growth models by direct maximum likelihood.
  - MMRM against `nlme::gls`, mixed models against statsmodels.
  - Causal, clinical-prediction and DIF results by their formulas.
- **Wrong labels or statistics:**
  - The "Zhang" tests were ECDF distances, not Zhang's likelihood-ratio statistics; they
    are renamed.
  - The Epps–Singleton statistic is now the published one (it matches scipy).
  - The directional Bayes t-test said its BF compared the interval with its complement;
    it compares it with δ = 0. Both are now shown.
  - The QQ plot used non-standard plotting positions.
  - The Phillips–Perron table bound was 0.99, not 0.10.
- **Broken output:**
  - The decision curve drew one merged curve because its text columns became NA. It
    now also has a net-benefit table, and calibration has a table.
  - DAG adjustment sets printed "1" for { Z } and listed blocked paths as open.
  - Marginal-means labels were numbers.
  - Mixed-model, MMRM and imputation tables had empty test-statistic and CI columns.
  - Mediation printed p = 0 for p < 2/B.

15 analyses remain experimental. They are mostly simulation-based or have no
independent reference beyond the R package itself: anovaBF and generalTestBF, Bayesian
mixed models, GLMM and ordinal mixed models (Laplace), IRT, time-dependent ROC,
penalized Cox, cox.zph, bootstrap calibration, matching, multiple imputation, and two
plot-only views.

OQ reruns all of it on the installed software.

Every analysis now carries a **validation tier**, derived from this evidence
(`engine/validation_tiers.py`, [VALIDATION_TIERS.md](VALIDATION_TIERS.md)) and shown in
its dialog, on each result and in the Test Catalog: 33 validated (published
values), 299 cross-checked (compared with another calculation in the
tests) and 15 experimental. A test keeps the list in step with the evidence.

Still to do: the last 15 experimental analyses (above); golden files from SPSS, Stata or SAS for the defaults that differ
between packages, and MedCalc's and Prism's worked examples (they need those
programs' output); publishing the dossier per release.

### 2.5 Results and sessions — **resolved**
The Output log is saved in the engine and restored on start; `.sdproj` projects hold
datasets, results, analysis specs and notes; opening a project can re-run every
analysis and report any number that changed (`project.verify_project`).

---

## 3. Statistical depth

### 3.1 The workhorse models — **resolved**
| Area | Now |
|---|---|
| Linear Models | any factors and covariates, weights, interactions and nesting, Type I/II/III SS, treatment/sum/Helmert/polynomial/simple/difference/repeated coding per factor, partial η² (CI) and ω², β, partial/semipartial r, robust SEs, EMMs with post-hocs, simple effects, planned contrasts, hierarchical blocks with ΔR², assumption checks, save-back, prediction profiler |
| Generalized Linear Models | binomial (logit, probit, cloglog; events/trials), Poisson, quasi-Poisson, negative binomial, Gamma, inverse Gaussian; exposure; LR or Wald tests; ratios; profile CIs; classification table, AUC, Hosmer–Lemeshow; separation and overdispersion warnings; profiler |
| Mixed Models | random intercepts and slopes, nested and crossed; REML/ML; Satterthwaite, Kenward–Roger; variance components with profile CIs; ICC, Nakagawa R²; MMRM residual covariance structures |
| Generalized Mixed Models, GEE | binomial, Poisson, NB, Gamma mixed models by Laplace or quadrature; GEE with four working correlations, sandwich or jackknife SEs, QIC |
| Survival Models | Cox with strata, cluster-robust SEs, ties, entry times and time-varying covariates, PH check, concordance, KM and log-rank, adjusted survival curves (G-formula) |

The narrow dialogs (one-way, two-way, ANCOVA, simple/multiple/polynomial regression,
logistic, Poisson, NB, Cox, GEE) keep their output and open their builder preset with
the same numbers (`engine/model_aliases.py`).

### 3.2 Defaults — **resolved**
"Use the defaults of" SPSS, SAS, Stata or R in every model-builder dialog sets SS
type, ties, df, estimation and coding together and names the conventions the app
cannot give (`engine/model_compat.py`). Elsewhere the conventions are options with
footnotes:
- percentile definition in Summary Statistics: R/Excel (type 7), SPSS/Minitab
  (type 6), SAS `PCTLDEF=5`/Stata (type 2);
- rank tests' p-value: exact when n < 50 without ties (as R), exact, or normal
  approximation (as SPSS), with both shown;
- McNemar with or without continuity correction; Levene (mean) and Brown–Forsythe
  (median) as separate tests; Kendall τ-b and τ-c;
- the independent t-test shows Student's and Welch's side by side;
- mixed-model df (Satterthwaite, Kenward–Roger); p-value styles APA 7, AMA, NEJM.

### 3.3 Missing data — **resolved**
- SPSS user-missing definitions are kept on import, can be declared in the app
  (Define Missing Values: codes and ranges), show in Variable View and are written
  back to `.sav`.
- Every model-builder result says how many cases were used and excluded and why,
  variable by variable.
- Multiple imputation in the Linear, Generalized Linear, Mixed and Survival dialogs:
  Rubin's rules with Barnard–Rubin df, D1 term tests, pooled R², pooled marginal
  means and contrasts, MNAR delta adjustment with tipping points, two-level
  imputation for clustered data.
- **Interactions are no longer biased toward zero**: an interaction with a complete
  factor is imputed within its groups; otherwise Linear and logistic models are
  imputed compatibly with the model itself (jomo, Goldstein et al. 2014). Tests show
  main-effects imputation attenuating x:z to 0.64–0.76 where the compatible method
  gives 0.95–1.0.
- Pooled hierarchical blocks (pooled R², ΔR², D1 test of each block's terms) and
  assumption checks run on every imputation.
- **MI as a dataset state**: *Multiple Imputation (new dataset)* stacks m completed
  copies with an `Imputation_` column; every analysis of that dataset runs once per
  imputation and is pooled, by Rubin's rules where a table gives an estimate and its
  SE, otherwise as median and range (median p, Eekhout et al. 2017).

### 3.4 Other depth — **resolved**
Complex samples (`survey`: strata, clusters, FPC, Rao–Scott, design-based
regression); Weight Cases for every analysis; Custom Tables with significance
letters; PROCESS models 1, 4, 6, 7, 14 with Johnson–Neyman; reliability; a Bayesian
option on t-tests, correlation, ANOVA and χ²; time series (ARIMA, ETS, decomposition,
spectral analysis with Fisher's g, cross-correlation and Granger tests); DOE
(optimal D/I designs with constraints and augmentation, definitive screening,
mixture, space-filling, Taguchi arrays with S/N analysis, multi-response
desirability); SPC (Shewhart, EWMA, CUSUM, T², MEWMA, short-run Z-MR, zone charts,
pre-control, capability, tolerance intervals, acceptance-sampling plans); reliability
and life data.

### 3.5 Methodological hygiene — **resolved**
Guardrails suggest ("consider") rather than switch, cite the literature against
choosing a test from a pre-test (Zimmerman 2004; Rochon et al. 2012), and the t-test
reports Welch's alongside Student's. The Test Finder gives estimation-first guidance
(the effect size and CI to report) with every recommendation. p-value styles are
configurable.

---

## 4. Output, reporting and reproducibility — **resolved**

- **Project file**: `.sdproj` (datasets, results, analysis specs, notes), autosave,
  re-run on open with a diff of changed numbers. (A recent-files list is not there yet.)
- **Publication output**: raw cells with render-time number styles; the whole report
  to Word and PowerPoint (native tables, footnotes, figures), HTML, Markdown, LaTeX
  (booktabs) and PDF; rich clipboard; SVG figures with journal themes; Table 1 and
  regression tables with the dataset's value and variable labels.
- **Code**: every result has *Copy code*: readable R for the model builder, generated
  from the fitted model, and runnable R or Python for everything else; tests run the
  code in vanilla R and Python and require the app's numbers. Select Cases, Weight
  Cases, Split File and multiple imputation are named in the code.
- **Audit**: an append-only, hash-chained audit trail of analyses and data changes
  with signatures (authored, reviewed, approved).

Open: results are re-run rather than live-updated in place (jamovi style), except on
the Data Tables page; Word figures are PNG (SVG needs `rsvg`, not in the locked
library).

---

## 5. Data management

| Area | Now |
|---|---|
| Import | SPSS (sav, zsav, por), Stata, SAS (sas7bdat, xpt), R (rds), Parquet, ODS, Excel with sheet and range, text with delimiter, decimal mark, thousands separator, encoding and missing codes |
| Export | sav (labels, measurement levels, user-missing), dta, xpt (8-character names, 40-character labels), xlsx, Parquet, CSV |
| Types and compute | dates and date-times with parse formats; Compute with a 41-function library; Recode; columns keep their order |
| Restructure, merge | long↔wide (tidyr), aggregate, merge with key diagnostics (relationship, repeated and unmatched keys, a many-to-many warning) |
| Case settings | Select Cases, Weight Cases, Split File and multiple imputation honoured by every analysis |
| Data quality | readiness scan; **Validate Data** (duplicate cases and identifiers, range, allowed-value and required rules); **CDISC Check** (SDTM/ADaM recognition, required variables, XPT v5 limits, ISO 8601 dates) |
| Linked exploration | box or lasso selection in Graph Builder scatter, bubble, 3D and marginal plots highlights the rows in every linked graph; the Data page turns it into Select Cases |
| Scale | binary column transport (1M-row t-test 72.6 s → 11.5 s) |

Open: server-side aggregation for very large data and large-data figures; SPSS
VARSTOCASES with several variable groups; multiple-response sets.

---

## 6. Architecture & performance

1. **R process model — resolved.** Persistent worker pool, warm calls 5–20 ms.
2. **Global lock — resolved.** Concurrent job queue with cancellation; data
   preparation runs exclusively.
3. **Monolith files — open.** `analyzer.py` (~5.3k lines) and `power.py` (~5.9k)
   still hold specs in code. The module SDK (`engine/module_sdk.py`) gives new
   analyses a declarative manifest; moving the built-in registry to manifests is
   refactoring, not a research blocker.
4. **Duplicate implementations — mitigated.** R is canonical for migrated tests; the
   Python side is a visible fallback, and parity tests compare them.
5. **Frontend bundle — open.** Pages are imported eagerly; code-splitting by page
   and lazy Plotly/Perspective/Univer would cut start-up time.
6. **Content in code — open.** Glossary and catalog prose are still in code. The
   interface chrome is translatable (§7); the content is not yet.

---

## 7. Engineering process & project hygiene

| Issue | Now |
|---|---|
| CI | Full suite was green on Windows, macOS and Linux with locked R and Python. GitHub Actions minutes are reserved for one final run, so recent work is verified with the local suite only. |
| Suite | ~2,800 engine tests (including cross-checks of 299 analyses against independent references) plus the frontend unit tests. |
| Frontend tests | Still thin for the size of the UI; Playwright end-to-end tests through the Tauri driver are still to do. |
| Licence, citation | AGPL-3.0-or-later, third-party notices, `CITATION.cff`, a JOSS paper draft in `paper/`. |
| Versioning | Semantic versioning from 0.9.0-beta.1 (app, engine, citation; the MSI carries 0.9.0); locked defaults per release (`release_defaults.json`, checked by IQ) and a changelog that lists changed defaults. A version of the result contract is still to do. |
| Accessibility | Skip link, `lang` follows the interface language, visible focus ring, reduced motion, named modal dialogs, colour tokens at WCAG AA (4.5:1, enforced by a unit test), drag-and-drop with a keyboard alternative. A screen-reader pass and an audit of every dialog are still to do. |
| Localisation | The interface chrome in English, Spanish, French, German and Portuguese; page bodies and all statistical output stay in English. Native-speaker review of the translations is still to do. |

---

## 8. Ecosystem & community

- **Module SDK and library**: declarative manifest + R or Python entry point +
  result contract; install from a zip; a weighted-kappa example module.
- **Validation dossier** per release (§2.4); IQ/OQ reports.
- **Documentation**: a user guide (`docs/guide`, MkDocs) and a course kit with three
  labs and answers (`docs/course`).
- Contribution guide, code of conduct, governance, security policy and issue forms
  (a **Wrong result** report first) are in the repository.
- Still to do: publish the site, dossier and paper; open community channels
  (GitHub Discussions) at launch.

---

## 9. Competitor comparison (now)

Legend: ● strong · ◐ partial · ○ missing.

| Capability | **Statistics Desktop** | SPSS | Minitab | jamovi | JASP |
|---|---|---|---|---|---|
| Install & run on Win/macOS/Linux | ◐ (dev build; bundles not yet built or signed) | ● | ◐ | ● | ● |
| Price / licence | free / AGPL-3.0 | $$$ | $$$ | free / AGPL | free / AGPL |
| General linear model (SS III, contrasts, EMMs) | ● | ● | ● | ● | ● |
| Logistic and other GLMs | ● | ● | ● | ● | ● |
| Mixed models | ● | ● | ◐ | ● (GAMLj) | ● |
| SEM / CFA / IRT | ◐ (lavaan, mirt) | ◐ | ○ | ● | ● |
| Bayesian counterparts | ◐ (toggle on core tests) | ◐ | ○ | ◐ | ● |
| Meta-analysis | ● | ◐ | ○ | ● | ● |
| Survival / clinical prediction | ● | ● | ◐ | ◐ | ◐ |
| DOE / SPC / MSA | ● | ◐ | ● | ○ | ◐ |
| Complex samples / weights | ● | ● | ○ | ◐ | ○ |
| Multiple imputation with pooling | ● (model dialogs and imputed datasets) | ● | ○ | ◐ | ○ |
| User-missing values & value labels | ● | ● | ◐ | ● | ● |
| Project file (data + results) | ● | ● | ● | ● | ● |
| Live-updating results | ◐ (Data Tables; elsewhere re-run) | ○ | ○ | ● | ● |
| Reproducible code | ● (R or Python for every result) | ● | ◐ | ● | ◐ |
| Publication export | ● | ● | ◐ | ◐ | ● |
| Step-by-step derivations | ● | ○ | ◐ | ○ | ○ |
| Summary-statistics input | ● | ○ | ◐ | ◐ | ◐ |
| Teaching reference | ● | ○ | ◐ | ◐ | ● |
| Validity guardrails and checklists | ● | ○ | ● | ○ | ○ |
| Plugin ecosystem | ◐ (SDK; no public library yet) | ◐ | ○ | ● | ● |
| Public validation evidence | ◐ (dossier built, not yet published) | ◐ | ◐ | ◐ | ◐ |
| Localisation | ◐ (5 languages, chrome only) | ● | ● | ● | ● |

### 9.1 Specialist and enterprise competitors

| Capability | **Statistics Desktop** | MedCalc | GraphPad Prism | SAS | JMP / JMP Pro |
|---|---|---|---|---|---|
| One model dialog for many model types | ● (six dialogs on one specification) | ○ | ○ | ◐ | ● |
| Mixed models, MMRM | ● | ○ | ◐ | ● | ● |
| Multiple imputation with pooling | ● (incl. MNAR, interactions, imputed datasets) | ○ | ○ | ● | ◐ |
| Nonlinear curve fitting (library, global fits, comparison) | ● | ◐ | ● | ● | ● |
| Dose–response, standard-curve interpolation | ● | ◐ | ● | ◐ | ● |
| ROC: DeLong, optimal cut-off, LRs | ● | ● | ◐ | ● | ◐ |
| Method comparison (CLSI EP09) | ● | ● | ◐ | ◐ | ◐ |
| Reference intervals (CLSI EP28) | ● | ● | ○ | ◐ | ○ |
| Laboratory QC (Westgard) | ● | ● | ○ | ◐ | ◐ |
| Optimal DOE, screening, mixture, Taguchi | ● | ○ | ○ | ◐ | ● |
| SPC, capability, MSA | ● | ◐ | ○ | ● | ● |
| Interactive linked graphics | ◐ (point charts and the Data page) | ○ | ○ | ○ | ● |
| Prediction profiler | ◐ (Linear and GLM; desirability in DOE) | ○ | ○ | ◐ | ● |
| Save script for every result | ● | ○ | ◐ | ● | ● |
| Regulatory use (XPT, CDISC, audit trail, IQ/OQ) | ◐ (all present; not a validated SAS replacement) | ○ | — | ● | ◐ |
| Step-by-step derivations | ● | ○ | ◐ | ○ | ◐ |

**Reading these tables:** the app now matches the general packages on the core
models and data handling, and leads on derivations, guardrails and clinical-laboratory
depth. What keeps it from being *used* is installation (§2.2), and what keeps it from
being *trusted at a glance* is published evidence against the incumbents' own outputs
(§2.4). Both are on the blocked list.

---

## 10. Roadmap

### Phase 0: Safe and installable
- [x] Per-launch bearer token, strict CORS, Host check; guarded SQL and filters (§2.1).
- [x] Keep SPSS user-missing definitions on import (§3.3).
- [x] Provenance on every result and in run history; visible fallback (§2.3).
- [ ] **Blocked:** macOS bundle (`gdtools` needs XQuartz's X11 libraries) — needs a Mac or CI.
- [ ] **Blocked:** build the embedded-Python engine bundle (download awaiting approval), install it on a clean VM, sign it (needs a certificate) (§2.2).
- [x] LICENSE, third-party notices, `CITATION.cff`, repo clean-up (§7).
- **Exit:** an outside tester installs from a single file and runs a t-test (blocked on the items above); a malicious page can't reach the engine (tested).

### Phase 1: Foundations for trust
- [x] Persistent R worker pool; concurrent job queue with cancellation (§6).
- [x] Validation dossier: NIST StRD (58 datasets) and published worked examples (§2.4).
- [x] Textbook and cross-package fixtures for the most-used analyses: 25 worked
      examples (NIST/SEMATECH, Montgomery, Hosmer & Lemeshow, Agresti, Fisher,
      Hollander & Wolfe, Mendel) on top of the 58 StRD datasets. **Blocked:** golden
      files from SPSS, Stata or SAS.
- [x] Coverage gaps the dossier exposed (regression through the origin, lag-1
      autocorrelation, custom nonlinear regression to ≥ 10 digits on every NIST model).
- [x] Output persistence and `.sdproj` projects with re-run-and-compare (§2.5).
- **Exit:** a session saved, reopened elsewhere, reproduces identical numbers (met by
  `verify_project`); the dossier is published (**blocked** on the user's decision).

### Phase 2: The core model builder
- [x] Model specification + Linear / GLM / Mixed / Generalized Mixed / Survival / GEE dialogs (§3.1).
- [x] Compatibility mode (SPSS, SAS, Stata, R) and convention footnotes (§3.2).
- [x] Missing-data reporting and multiple imputation: pooled coefficients, tests, R²,
      marginal means and contrasts; MNAR sensitivity; two-level imputation;
      interactions carried by the imputation model; pooled blocks and diagnostics;
      MI as a dataset state shared by every analysis (§3.3).
- [x] Select Cases, Weight Cases, Split File honoured by every analysis.
- [x] Runnable R syntax for every analysis, verified by executing it (§4).
- [x] Narrow regression and ANOVA ids aliased to builder presets.
- [x] SAS in the compatibility mode, and `PCTLDEF=5` percentiles in Summary Statistics.
- [x] MNAR sensitivity analysis; GEE on the specification.
- **Exit (blocked, needs their data and printed outputs):** Field's *Discovering
  Statistics* SPSS chapters reproduce to the printed decimals.

### Phase 3: Publication & data parity
- [x] Whole-report export to Word, PowerPoint, HTML, Markdown, LaTeX, PDF; rich clipboard; journal figure themes.
- [x] Import and export formats (§5).
- [x] Compute/Recode function library; date types.
- [x] Complex samples; Custom Tables.
- [x] Define Missing Values and Validate Data.
- **Exit:** Table 1, regression table and KM figure from raw `.sav` to a journal-ready
  Word document without leaving the app (met).

### Phase 3b: Clinical-laboratory and curve-fitting depth (MedCalc and Prism parity)
- [x] ROC criteria, optimal cut-offs, interval LRs, AUC sample sizes.
- [x] Method comparison (CLSI EP09): repeated-measures Bland–Altman, Passing–Bablok with CUSUM, (weighted) Deming with jackknife CIs, mountain plot, combined report.
- [x] Reference intervals (CLSI EP28-A3c), robust and age-related.
- [x] Laboratory QC: Levey–Jennings with Westgard multirules and sigma metrics.
- [x] Nonlinear regression with an equation library, global fits, model comparison, weighting, ROUT, interpolation.
- [x] Typed data tables that recompute; analysis checklists.
- **Exit (blocked, needs their outputs):** MedCalc's and Prism's worked examples reproduce to the printed decimals.

### Phase 4: Ecosystem & reach
- [x] Module SDK and module library (§8).
- [x] Bayesian toggle on core analyses.
- [x] PROCESS models and reliability.
- [x] i18n (5 languages for the interface chrome) and WCAG 2.1 AA basics, with
      contrast enforced by a test. Remaining (not blocking): a screen-reader pass,
      native-speaker review, translating page content (§6.6, §7).
- [x] User guide, course kit, JOSS paper draft (publishing is the user's call).
- [x] DOE, SPC and time-series depth from COMPETITIVE_AUDIT (§3.4).
- [x] Interactive exploration: linked brushing across point charts and the Data page,
      drag-and-drop roles in Graph Builder, prediction profiler for Linear and GLM
      fits, multi-response desirability optimisation.
- [x] "Save script" on every result.
- [x] Optimal design of experiments (D/I-optimal, constraints, augmentation, power,
      definitive screening, mixture, space-filling).
- [x] Reliability: life distributions with censoring, competing modes, degradation, warranty.
- [x] Regulated-use track: SAS XPT import and export, CDISC SDTM/ADaM checks,
      hash-chained audit trail with signatures, IQ/OQ reports, locked release
      defaults verified by IQ.

### Blocked (needs the user, other machines or CI)
1. Build, install and sign the engine bundle on Windows; macOS and Linux bundles (§2.2).
2. The one CI run reserved for the end of the project.
3. Golden outputs from SPSS, Stata or SAS; MedCalc and Prism worked examples; Field's data.
4. Publishing the dossier, documentation site and paper.

### Engineering debt (not blocking research use)
Declarative manifests for the built-in registry; frontend code-splitting; content
files for translation; live in-place result updates outside Data Tables; Playwright
end-to-end tests; semver of the result contract; server-side aggregation for very
large data.

---

## 11. Strategic positioning

Win clearly on **one audience** first:

> **"The transparent statistics workbench for clinical and health-science
> researchers and their teachers: every number shows its derivation, its
> software provenance and its validation evidence."**

The three things nobody else has together (derivations, clinical-laboratory depth,
and a validation dossier with runnable code) now exist. Measure success by
**citations in published papers and adoption in courses**, not by the analysis
count. For clinicians the closest competitor is **MedCalc**, for bench scientists
**GraphPad Prism**; **SAS** is the reference to validate against, and **JMP** the
model for interactive exploration.

---

## Appendix A: Quick wins from October — all done

1. Keep SPSS missing-value definitions on import.
2. Replace the sklearn logistic fallback with true MLE (and fix the multinomial one).
3. SS type option for two-way ANOVA and ANCOVA (through the builder presets).
4. "N used / excluded" in every model result.
5. APA p-format and other number styles.
6. Repository clean-up.
7. LICENSE and `CITATION.cff`.
8. Persist the Output log.
9. Excel sheet picker.
10. *(Not done: code-splitting the frontend; see Engineering debt.)*

## Appendix B: Where things are

| Topic | Location |
|---|---|
| Security | `engine/security.py`, `engine/sql_guard.py` |
| Provenance and fallback | `engine/provenance.py`, `engine/r_migration.py` |
| Validation dossier | `engine/validation/`, `docs/VALIDATION.md` |
| Model builder | `engine/r_scripts/model_spec.R`, `*_model.R`, `*_model_methods.py` |
| Multiple imputation | `engine/r_scripts/model_mi.R`, `engine/model_missing.py`, `engine/r_scripts/dataset_mi.R`, `engine/mi_pool.py` |
| Case settings | `engine/case_state.py` |
| Projects and audit | `engine/project.py`, `engine/audit_trail.py`, `engine/qualification.py`, `engine/release_lock.py` |
| CDISC and data checks | `engine/cdisc.py`, `engine/tests/preparation.py` |
| DOE and SPC | `engine/calculators/doe*.py`, `engine/calculators/taguchi.py`, `engine/tests/quality.py`, `engine/tests/spc_ts_extra.py`, `engine/tests/doe_extra.py` |
| Interface language and accessibility | `frontend/src/lib/i18n.ts`, `frontend/src/app.css`, `frontend/src/lib/contrast.test.ts` |

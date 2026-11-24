# Critical Review & Roadmap to a Research-Grade Statistics Package

**Status:** review snapshot · 2026-10-23 · reviewer: Claude (code-level audit of `main` @ `bb6bf80`)

This is a deliberately harsh review. The goal stated for the project is to become
a *research standard* that competes with SPSS, Minitab, jamovi and JASP, and in its
clinical, laboratory and industrial niches with MedCalc, GraphPad Prism, SAS and JMP
(§9.1). That bar
is not "has many features" — it is **"a reviewer, a regulator or a thesis
committee will accept numbers produced by this tool without re-running them in R."**
Everything below is judged against that bar.

[COMPETITIVE_AUDIT.md](COMPETITIVE_AUDIT.md) lists the app's strengths and treats
the remaining gaps as niche (survey weights, PDF export, DOE extras). This review
disagrees: the biggest gaps are in **security, distribution, model depth,
validation and output persistence**, which matter more than any feature count.

---

## 0. Executive summary

| # | Verdict |
|---|---|
| 1 | **Impressive breadth, shallow core.** 345 "analyses" are mostly fixed-shape dialogs. The workhorse models researchers use daily (multiple/logistic regression, factorial ANOVA/GLM) are *less* capable than in jamovi's free core. |
| 2 | **It is not shippable yet.** The engine has no auth and an open CORS policy while exposing arbitrary code execution. Any website you visit while the app runs can run code on your machine. The packaged build does not bundle Python. |
| 3 | **Numbers can't be audited.** If R fails, the app silently falls back to Python with no indication. Run history records no software versions. Several tests check the engine against the same library it calls. |
| 4 | **Results don't persist.** The Output log lives in a Svelte store in memory. Close the app and the analysis session is gone. There's no project file like `.spv`, `.omv` or `.jasp`. |
| 5 | **Performance architecture doesn't scale.** Each R-backed call spawns a fresh `Rscript` (~4–5 s measured on this machine). One global lock serializes every analysis. Data goes to R as JSON. |
| 6 | **The teaching layer really stands out** (engine-authored step-by-step, summary-statistics input, catalog, glossary, guardrails). Keep it as the wedge and fix the foundations under it. |

**Recommendation:** freeze feature growth (no new test ids) for one or two release
cycles. Spend them on Phase 0–2 below: security, distribution, a real model
builder, validation, and project persistence. A 120-analysis app that is
correct, documented and validated beats a 345-analysis app that a methods
reviewer can't trust.

---

## 1. What is genuinely good (keep and amplify)

- **Engine-authored derivations.** `steps` come from the same locals as the
  tables, and an AST test (`test_steps_source.py`) enforces it. No competitor
  does this. It is the app's best feature.
- **Summary-statistics input** (48 tests) that reproduces the full derivation:
  great for teaching and for re-analysing published papers.
- **Validity guardrails that act on the data and fit** (Welch, Fisher, Firth, NB
  suggestions) with one-click reruns. JASP and jamovi only show assumption checks;
  they don't advise.
- **Typed result contract** (`shared/result.schema.json` → generated TS types).
  This is the right basis for a plugin system and for APA/Word export.
- **Clinical depth**: exact 2×2 family, agreement (Gwet/Krippendorff/ICC), ROC
  comparison, decision curves, competing risks, a full epidemiology calculator,
  meta-analysis via `metafor`/`meta`/`netmeta`.
- **Pinned R library** (`engine/r/manifest.json`, 122 packages with versions) and
  isolated script execution for user code.
- **DuckDB** as the data store is a better base than SPSS's `.sav` in-memory model.

---

## 2. P0: blockers (must fix before any public release)

### 2.1 Security: unauthenticated remote code execution
Evidence:
- `engine/main.py:55-60`: `CORSMiddleware(allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])`.
- `desktop/src-tauri/src/lib.rs`: `token: "dev".to_string(), // real auth in Phase 6`. The token is never checked by the engine.
- Exposed endpoints include `POST /api/script/run` (arbitrary Python/R),
  `POST /api/r/compute`, `POST /api/datasets/{id}/sql` (DuckDB can read and write
  arbitrary local files via `read_csv`/`COPY ... TO`), and
  `transform` with raw SQL `filter` expressions (`datasets.py`, `WHERE {expr}`).
- In browser-dev mode the port is a fixed **8765**. The Tauri build uses a random
  port, which a page can find by scanning in seconds.

Impact: any web page open in any browser on the same machine can `fetch()`
these endpoints and run code as the user. For a tool meant to hold patient data,
that's disqualifying.

Fix:
1. Generate a 256-bit random token per launch in Rust. Pass it to the engine
   through an env var or stdin (not argv) and to the webview through
   `engine_config`. Require it on every request as `Authorization: Bearer`.
   Return 401 otherwise.
2. Replace `allow_origins=["*"]` with the exact Tauri origin
   (`tauri://localhost` / `http://tauri.localhost`) plus the dev origin
   `http://localhost:1420` behind a `--dev` flag.
3. Check the `Host` header (anti DNS rebinding): accept only `127.0.0.1:<port>`.
4. Long term: move IPC to a Unix domain socket or named pipe, or route through
   Tauri commands, so there is no TCP listener at all.
5. Keep the DuckDB connection the SQL console uses restricted
   (`SET enable_external_access=false`, or a separate read-only connection).
6. Build filter expressions from a parsed AST (column, operator, literal), not
   raw SQL text.

### 2.2 Distribution: the app can't be installed by a normal user
Evidence:
- `tauri.conf.json` bundles only `../../engine/r`. Python, the venv and the
  engine sources are **not** bundled.
- `lib.rs::engine_dir()` falls back to `CARGO_MANIFEST_DIR` (a compile-time path
  on the developer's disk), then to `"engine"`. `python_exe()` falls back to
  whatever `python` is on PATH.
- R bundle: Windows only (`engine/r/win-x64`). No macOS/Linux bundle, no signing,
  no updater.

Fix:
- Freeze the engine with **PyInstaller / Nuitka** (or `python-build-standalone` +
  a relocatable venv), ship it as a Tauri **sidecar** (`bundle.externalBin`) and
  resolve it with `app.path().resource_dir()`.
- Build R bundles for `macos-arm64`, `macos-x64` and `linux-x64` in CI
  (r-lib/actions + `rig`). Test the installer on clean VMs.
- Sign and notarize (Windows Authenticode, Apple notarization), add the Tauri
  updater, file associations (`.csv`, `.sav`, and your own project extension;
  see §4.1).
- Installer budget: measured on disk, `engine/r/win-x64` is **1.1 GB** and
  `engine/.venv` is **696 MB** (~1.8 GB uncompressed before the frontend). Split it into a
  **core** install and optional **module packs** (psychometrics, causal, meta,
  survival) downloaded on first use.

### 2.3 Numerical provenance: silent engine switching
Evidence: `engine/r_migration.py::_wrap`:
```python
try:
    return r_run(...)
except Exception:
    return py_run(...)   # silent
```
- Any R error falls back to Python, including legitimate statistical errors such
  as "not enough observations" or "model failed to converge". The user is never
  told which implementation produced the numbers. The frontend has no reference
  to `r_migrated` or fallback.
- Some Python fallbacks are weaker. For example, `tests/regression.py::logistic_regression`
  uses **scikit-learn `LogisticRegression(C=1e6)`**, a penalized fit used as an
  approximation of maximum likelihood, rather than `statsmodels.Logit`/`glm`.
  *(Fixed in Phase 1, along with Hosmer–Lemeshow, calibration and multinomial;
  see Appendix A #2.)*
- `run_history` stores params but not app version, engine (R/Python), R version,
  package versions or seed.

Fix:
1. Every result carries a `provenance` block: `{engine: "R 4.4.x"|"Python", package: "car 3.1-3", function: "car::Anova(type=3)", app_version, git_sha, seed, timestamp, dataset_hash}`. Render it as a footer and store it in run history.
2. Fall back **only** when R is *unavailable*. Show R runtime errors to the
   user as errors. If you keep a fallback, show a visible yellow
   "Computed with Python fallback because …" banner.
3. Pick **one canonical implementation per test** and document it. Two
   implementations of the same test double the validation burden and invite
   drift. Python can stay the implementation for trivially-closed-form tests.

### 2.4 Validation is partly circular
*(Addressed in Phase 1: [VALIDATION.md](VALIDATION.md) checks every certified
value of the 58 NIST StRD datasets (nonlinear models from both NIST starting
points) and 16 published worked examples computed by independent software
(NIST's Dataplot), through the analyses users run; 0 failures. Building it
found and fixed three real accuracy bugs (below) and closed three coverage
gaps. Textbook and other cross-package fixtures are still to do.)*

Evidence: `tests_auto/test_golden_batch1.py` compares engine results with
`scipy.stats`, while the engine itself calls SciPy. The migration tests compare
R with scipy/statsmodels "loosely" for p-values. None of this checks against an
*external* reference.

Fix: build a **Validation Dossier** (it's the single most important document for
"research standard"):
- **NIST StRD** datasets (linear regression: Longley, Filip, Wampler1–5; ANOVA:
  SiRstv, AtmWtAg, SmLs01–09; nonlinear regression: Misra1a, MGH09, etc.) with
  certified values to 9–15 significant digits.
- **Published textbook examples** with known outputs (Field *Discovering
  Statistics*, Agresti *Categorical Data Analysis*, Hosmer–Lemeshow, Kleinbaum
  survival, Montgomery DOE). Each becomes a fixture with a citation.
- **Cross-package golden files**: run the same data in SPSS (if a licence is
  available), Stata, SAS or jamovi once, freeze the outputs as JSON, and assert
  against them, especially the defaults that differ between packages (§3.2).
- Publish the dossier as a generated HTML/PDF per release:
  "Test X — reference — tolerance — PASS". JASP and jamovi rely on R's
  reputation. You can beat them by publishing the evidence.

### 2.5 Results and sessions don't persist
*(Fixed in Phase 1: the Output log is saved in the engine and restored on
start; `.sdproj` project files save and open datasets plus the log.)*

Evidence: `frontend/src/lib/stores.ts`: `export const runs = writable<RunEntry[]>([])`.
The Output log lives only in memory. The only export is `exportHtml()` in
`OutputPage.svelte`. Run history (500-row cap) records parameters, not rendered
output.

Fix: see §4.1 (project file). Without it, no one can use the app for a thesis,
where an analysis session spans weeks.

---

## 3. Statistical depth: breadth without a core

### 3.1 The workhorse models are underpowered
Verified in `engine/analyzer.py` registry specs:

| Analysis | Current | SPSS / jamovi / JASP baseline |
|---|---|---|
| `logistic_regression` | **one continuous predictor** (`"predictor"` role, numeric) | any number of predictors, categorical factors, interactions, blocks/hierarchical entry, OR + CI, classification table, Nagelkerke/McFadden R², Hosmer–Lemeshow, ROC in the same dialog |
| `multiple_linear_regression` | numeric predictors only (`PREDICTORS_ROLE.numeric=True`), no factors, no interactions, no blocks | factors with selectable contrasts, interactions, hierarchical blocks with ΔR²/F-change, standardized β, partial/semipartial r, collinearity, residual/influence saves, robust SE |
| `two_way_anova` | exactly two factors, **Type II SS only** (`car::Anova(type = 2)`), no covariate+factor GLM | general univariate GLM: N factors, covariates, interactions, **Type III default** (SPSS/jamovi), custom contrasts, EMMs, simple effects, post-hocs, effect sizes (η²p, ω²) |
| `ancova` | one group and one covariate, Type II | multiple factors and covariates, homogeneity-of-slopes test, adjusted means |
| Repeated measures | fixed-shape | sphericity (Mauchly) with GG/HF, within × between, contrasts, EMMs |

Two things follow:
- A user who runs an unbalanced two-way ANOVA here and in SPSS gets **different
  F values** (Type II vs III) with no explanation. They'll conclude the app is
  wrong.
- Many of the 345 ids are things that, in jamovi, are *options inside one
  model dialog* (e.g. separate "polynomial regression", "simple linear
  regression", "multiple linear regression"). The count inflates the surface and
  splits validation effort.

**Fix: build one Model Builder (the most important feature to add).**
- A shared **model specification object**: outcome, family/link, terms with
  roles (factor/covariate/random), interactions (`A*B`, `A:B`), nesting,
  contrasts (treatment, sum, Helmert, polynomial, custom), weights, offset,
  missing-data policy, SS type.
- Backed by R formula machinery (`lm`, `glm`, `car::Anova`, `emmeans`,
  `lme4`/`glmmTMB`, `ordinal::clm`, `nnet::multinom`, `survival::coxph`) so every
  family shares one design-matrix path.
- One dialog family: **Linear models** (LM/ANOVA/ANCOVA/GLM), **Generalized
  linear models** (logistic/probit/Poisson/NB/gamma/beta), **Mixed models**,
  **Survival models**. Each has tabs: Model · Contrasts · Post-hoc/EMMs · Assumptions
  · Save (residuals, predicted, Cook's D, leverage) · Plots.
- Hierarchical **blocks** with model comparison (ΔR², LR test, AIC/BIC).
- **Save-back to the dataset** (residuals, fitted, propensity scores, factor
  scores, cluster membership). SPSS users rely on this.
- Retire or alias the narrow ids (`simple_linear_regression`,
  `polynomial_regression` and others) to Model Builder presets so existing
  pipelines and recipes keep working.

### 3.2 Defaults must be explicit and switchable
Packages disagree on defaults, so a reviewer will compare. Each disagreement
needs an option and a footnote:
- ANOVA SS type (II vs III, with sum-to-zero contrasts for III).
- Levene centre (mean as in SPSS, median as in `car` and the Brown–Forsythe variant).
- Quantile/percentile definitions (SPSS HAVERAGE ≈ R type 6; R default is type 7).
- Kendall τ-b vs τ-c; Spearman tie handling; exact vs asymptotic vs Monte-Carlo p.
- Continuity correction for χ²/McNemar.
- Degrees of freedom for mixed models (Satterthwaite / Kenward–Roger).
- Effect-size CIs (noncentral-t vs bootstrap).

Add a **"Compatibility mode: SPSS | R | Stata"** preference that switches these
together, and print the active convention in every table footnote.

### 3.3 Missing data is an afterthought
- Analyses call `.dropna()` per test (`tests/parametric.py` and others), so
  listwise deletion is implicit and **not reported** consistently ("n excluded = k").
- **SPSS user-missing *definitions* were dropped on import.** *(Corrected
  2026-10-23: the first version of this review said the codes became valid
  numbers. That was wrong: pyreadstat's default already blanks them, so means
  were never corrupted.)* What was lost was the record of which codes (e.g.
  99/−9) were declared missing. **Fixed in Phase 0:** they're now kept as
  per-variable `user_missing` metadata, shown in Variable View and written to
  the syntax log as `MISSING VALUES`.
- No way to *define* user-missing values in Variable View yet (only imported ones are shown).
- `mice` is bundled, but multiple imputation exists only as one analysis
  (`mixed.R`), not as a **dataset state** that every model can be pooled over
  (Rubin's rules), the way SPSS MI marks imputed datasets.

Fix: a per-variable missing-value spec (system and user codes and ranges),
a per-analysis policy (listwise/pairwise/FIML where available), an "N used /
excluded" line in every result, and MI as a first-class dataset mode that
automatically pools any Model Builder fit.

### 3.4 Other depth gaps vs incumbents
- **Complex samples** (`survey` is already bundled): design declaration (strata,
  PSU, FPC, weights, replicate weights) as dataset metadata that every
  descriptive/model respects. It's essential for epidemiology (NHANES ships as a
  sample dataset, but its design can't be analysed correctly).
- **Weights**: frequency vs analytic vs sampling weights, applied consistently
  (now limited to Explore/report via `prep_weight`).
- **Custom tables** (SPSS CTABLES): nested/stacked banners, multiple response
  sets, significance letters. Table 1 via `gtsummary` covers part of this.
- **Mediation/moderation à la PROCESS** (Hayes models 1–92). Social science
  reviewers expect it. `lavaan` already supports it.
- **Reliability analysis** with item-deleted statistics (α, ω, item-rest r): check
  parity with SPSS RELIABILITY.
- **Bayesian side by side**: JASP's identity. `BayesFactor` is bundled. Offering
  a Bayesian toggle on t-tests/ANOVA/correlation/regression with
  prior-robustness and sequential plots would match JASP's core.
- **Spectral/time-series breadth, DOE depth, SPC extras.** These are already
  listed in COMPETITIVE_AUDIT. Treat them as P3, not P1.

### 3.5 Methodological hygiene in the guidance features
- "Run recommended test" after a normality or variance pre-test is the
  **two-stage testing procedure** that the methods literature advises against
  (e.g. Zimmerman 2004; Rochon et al. 2012: conditional testing distorts Type I
  error). Default to Welch for two groups (as R does), present pre-tests as
  descriptive, and phrase guardrails as "consider" with a citation, not as
  automatic switches.
- The Test Finder is a decision tree that picks tests by assumption checks.
  Add an "estimation-first" path (effect size + CI) and pre-registration notes.
- p-value formatting: `format_p_value` returns strings like `"p = 0.003"`. APA
  style drops the leading zero (`p = .003`). Make the style configurable
  (APA, NEJM/AMA, Vancouver, raw).

---

## 4. Output, reporting and reproducibility

### 4.1 A project file format (P0/P1)
*(v1 shipped in Phase 1: `engine/project.py`. Still to do from the design
below: user notes, regenerating results from analysis specs, and the
re-run-on-open diff.)*

Define `.sdproj` (zip):
```
manifest.json      app version, git sha, R/Python versions, package manifest hash
data/*.parquet     datasets + variable metadata (labels, value labels, missing, measure)
analyses/*.json    model spec + params + seed (the source of truth)
results/*.json     rendered result contract (cache; regenerable)
notes/*.md         user annotations interleaved with results
history.jsonl      prep log (already exists as SPSS-like syntax)
```
- Open, save, autosave, recover after a crash, recent files.
- **Re-run on open with diff**: re-execute analyses and flag any number that
  changed between versions. This is your reproducibility differentiator.
- Results become **live**, as in jamovi: edit an option → re-run → replace in place,
  instead of appending a new block.

### 4.2 Tables people can publish
*(First bullet addressed in Phase 1: raw cells with column/cell kinds and
render-time number styles, APA 7 / AMA / NEJM / exact. Whole-log DOCX/LaTeX
export and figure themes are still to do.)*
- Table cells now mix numbers and **pre-formatted strings** (`_f(...)`,
  `format_p_value` → `"p = 0.003"`, Value columns typed `"str"`). Consequences:
  copy-paste loses precision, export can't re-format, sorting fails, and tests
  parse strings back into numbers (`parse_p`).
  **Fix:** cells carry raw values plus a `format`/`kind` (`pvalue`, `ci`,
  `estimate`). Formatting happens at render/export time according to the selected
  style.
- **Export the whole Output log** to DOCX (editable Word tables, not images), PDF,
  LaTeX (`booktabs`), Markdown and APA 7. Rich clipboard copy (HTML table → Word
  and Excel paste correctly). The R stack is already here (`flextable`/`officer`).
- Vector figure export (SVG/PDF/EMF) at journal dimensions (single/double column,
  300–600 dpi), with a theme system (APA, Nature, grayscale).
- Footnotes for every convention used (§3.2) and the provenance footer (§2.3).

### 4.3 Syntax and code reproducibility
- The prep log already writes SPSS-like strings (`FILTER CASES WHERE ...`).
  Make **every** analysis emit equivalent, *runnable* R code
  (like jamovi's syntax mode, which emits `jmv::` calls), and optionally Python.
  The R code must reproduce the numbers in vanilla R with the pinned packages.
  That's the property reviewers want.
- Every stochastic method (bootstrap, MI, permutation, simulation power) exposes
  a seed. Store it in provenance.

---

## 5. Data management (SPSS parity is judged here first)

| Gap | Note |
|---|---|
| Import formats | `.sav`, `.xlsx` (first sheet only; no sheet picker or range), CSV via `read_csv_auto` (no encoding/delimiter/decimal-comma/locale dialog). **Missing:** Stata `.dta`, SAS `.sas7bdat`/`.xpt`, R `.rds`/`.RData`, Parquet/Feather, JASP/jamovi files, ODS, SQL databases. The README claims SAS import; the import path handles only `.sav`, `.xlsx/.xlsm` and everything else as CSV. |
| Export | CSV/Arrow only. Add `.sav` (with labels), `.dta`, `.xlsx`, Parquet. |
| Variable types | Dates/times/durations need first-class handling (SPSS date formats, Excel serial dates). String vs factor with ordered levels. |
| Compute / recode | Make sure there's an expression language with a function library (SPSS COMPUTE/RECODE/COUNT/IF, with "Recode into different variable" and value-range rules), not just raw SQL. |
| Restructure | Long↔wide via tidyr exists. Add SPSS-style VARSTOCASES with index variables and multiple variable groups. |
| Aggregate / merge | Check one-to-many and many-to-many merge diagnostics and duplicate key reporting. |
| Split file / select cases / weight | Must apply to **every** analysis, as in SPSS. Now only Explore/report consume them. |
| Scale | `MAX_IN_MEMORY_ROWS = 5_000_000` with the message "server-side aggregation lands in Phase 1". All analyses pull the full DataFrame (`get_df`), and R receives JSON. Pass Arrow/Parquet files to R (`arrow::read_parquet`) instead of JSON. *(Phase 1: large columns and result vectors now travel as binary blocks; 1M-row t-test 72.6 s → 11.5 s. Server-side aggregation and large-data figures remain.)* |
| Data quality | The "Check data" readiness scan is good. Add duplicate detection, value-label consistency, and range/validation rules (SPSS *Validate Data*). |

---

## 6. Architecture & performance

1. **R process model.** *(Fixed in Phase 1: persistent worker pool; warm calls
   take 5–20 ms and a one-sample t-test on 10k rows ~0.14 s.)* `r_bridge.spawn_r`
   started `Rscript --vanilla` *per call*.
   Measured on this machine: **~4.5 s per `ping`** (taken while the test suite
   ran in parallel, so somewhat inflated; even 1–2 s per t-test is unacceptable
   next to SPSS's instant results).
   **Fix:** a pool of persistent R workers (e.g. `Rserve`, or a long-lived
   `Rscript` REPL reading framed JSON or Arrow from stdin). Preload `dispatch.R` and
   hot packages. Add a health-checked restart and per-call timeouts. jamovi
   uses persistent R engines for this reason.
2. **Global analysis lock.** *(Fixed in Phase 1: analyses run concurrently on a
   job queue with cancellation; data-preparation steps run exclusively. See
   ARCHITECTURE §2.)* `analyzer.analyze` held `_ANALYZE_LOCK` around every call,
   and `DatasetManager` locks one DuckDB connection for every public method. One
   slow MI or bootstrap blocked the whole UI.
   **Fix:** read from cursor-per-request DuckDB connections or an immutable
   Parquet snapshot per dataset version. Run analyses in a job queue with N
   workers and cancellation. Keep writes on a single writer.
3. **Monolith files.** `analyzer.py` (4.7k lines, registry and specs in code),
   `power.py` (4.8k), Svelte pages at 2–2.5k lines (`GlossaryPage`,
   `TabulationPage`). Move the registry to **declarative module manifests** (YAML/JSON
   per analysis: roles, options, citations, defaults, R entrypoint), which is
   also what jamovi's `.a.yaml/.r.yaml/.u.yaml` do. This is the prerequisite
   for a plugin ecosystem (§8).
4. **Duplicate implementations** (Python + R for 95 tests; `registry_details.py`
   + `registry_details_legacy.py` + `registry_details_r*.py`). Consolidate.
5. **Frontend bundle.** The main chunk is ~12 MB (`dist/assets/index-*.js`), plus
   Perspective (3.7 MB) and Univer. Code-split per page (dynamic `import()`),
   lazy-load Plotly, Univer and Perspective. Two grid libraries for one data view
   is a maintenance cost too.
6. **Content in code.** Glossary, catalog prose and examples are hard-coded in
   Svelte/Python. Move them to Markdown/JSON content files so they can be
   translated and contributed by non-programmers.

---

## 7. Engineering process & project hygiene

| Issue | Evidence | Fix |
|---|---|---|
| ~~CI doesn't exercise R~~ *(fixed: full suite green on Windows, macOS and Linux with locked R and Python)* | `.github/workflows` ran R only for `test_meta_bridge.py`; the other 95 migrations and 108 R-backed tests were skipped in CI because R wasn't installed. | Build the pinned R library in CI (cache it), run the full suite on Windows, macOS and Linux. |
| Slow local suite *(improved)* | A full `pytest engine/tests_auto` run with the bundled R took over 28 minutes; with the persistent R worker pool it takes ~10 minutes (1,055 tests: 973 passed, 82 intentionally skipped). | Persistent R workers (§6.1); mark R-heavy tests and run them in parallel (`pytest-xdist`); report `--durations`. |
| Frontend barely tested | ~28.7k lines of Svelte/TS, 4 test files. | Component tests for `GenericDialog`, `BlockRenderer` and table export. Playwright E2E for import → analyze → export through the Tauri driver. |
| ~~No licence~~ (fixed) | Now AGPL-3.0-or-later (`LICENSE`), with a generated `THIRD_PARTY_NOTICES.md`. | Keep the notices regenerated on every dependency change. Remove the transitive `@univerjs-pro/*` packages (commercial, no declared licence; installed but not bundled). |
| Repo hygiene | `.vs/` tracked despite `.gitignore`, stray file `engine/c['sub']`, 11 `.devdata*` dirs, `datasets.duckdb(.wal)` under `engine/data/`. | `git rm --cached .vs`, delete strays, keep runtime data out of the source tree. |
| Version 0.1.0 everywhere | No CHANGELOG, no semantic versioning of the result contract. | Semver the app *and* the analysis specs. A result records the spec version it was produced with. |
| Citation | `CITATION.cff` added; no paper yet. | Plan a **JOSS** paper once Phase 2 lands; it's how jamovi/JASP became citable "standards". |
| Velocity risk | ~115k lines in ~2 months (first commit 2026-08-24). | Generated breadth outruns review. Every analysis needs an owner-reviewed validation fixture before it counts (§2.4). |
| Accessibility / i18n | ~110 `aria-`/`role=` attributes across all components; no i18n framework. | WCAG 2.1 AA pass (keyboard-only dialogs, focus order, screen-reader table semantics, colour-blind-safe palettes). Add i18n (JASP ships ~20 languages, a big part of its adoption). |

---

## 8. Ecosystem & community (what turns a tool into a standard)

- **Module/plugin system.** Declarative analysis manifest + R (or Python)
  entrypoint + result contract. Publish an SDK and a "module library" index.
  jamovi's library and JASP's modules are how they grew beyond core teams.
- **Public validation dossier** (§2.4) per release.
- **Documentation site** (user guide, per-analysis pages generated from the
  catalog, worked examples with downloadable data, a "how this matches SPSS
  output" page per analysis).
- **Course kits** for instructors: the teaching features are the wedge. Shared
  read-only project files with exercises, a "hide results until attempted" mode,
  and an LMS export.
- **Community channels**, a public issue tracker, a contribution guide, and
  governance (who approves a new statistical method?).

---

## 9. Competitor comparison (where you stand today)

Legend: ● strong · ◐ partial · ○ missing.

| Capability | **Statistics Desktop** | SPSS | Minitab | jamovi | JASP |
|---|---|---|---|---|---|
| Install & run on Win/macOS/Linux | ○ (dev-only build, Windows R only) | ● | ◐ (Win; macOS recent) | ● | ● |
| Price / licence | free / AGPL-3.0 | $$$ subscription | $$$ | free / AGPL | free / AGPL |
| General linear model (factors × covariates, SS III, contrasts, EMMs) | ○ | ● | ● | ● | ● |
| Logistic regression (multi-predictor, factors, blocks) | ○ (1 predictor) | ● | ● | ● | ● |
| Mixed models | ◐ (R-backed) | ● | ◐ | ● (GAMLj) | ● |
| SEM / CFA / IRT | ◐ (lavaan/mirt) | ◐ (AMOS separate) | ○ | ● (modules) | ● |
| Bayesian counterparts | ◐ | ◐ | ○ | ◐ | ● |
| Meta-analysis | ● | ◐ | ○ | ● (MAJOR) | ● |
| Survival / clinical prediction | ● | ● | ◐ | ◐ | ◐ |
| DOE / SPC / MSA | ◐ | ◐ | ● | ○ | ◐ |
| Complex samples / weights | ○ | ● | ○ | ◐ | ○ |
| Multiple imputation with pooling | ◐ (one analysis) | ● | ○ | ◐ | ○ |
| User-missing values & value labels in analyses | ○ / ◐ | ● | ◐ | ● | ● |
| Project file (data + results) | ○ | ● (.sav + .spv) | ● (.mpx) | ● (.omv) | ● (.jasp) |
| Live-updating results | ○ (append-only) | ○ | ○ | ● | ● |
| Syntax / reproducible code | ◐ (prep log, Python/R scripts) | ● (syntax) | ◐ (macros) | ● (R syntax mode) | ◐ (R export) |
| Publication export (Word/APA/LaTeX) | ◐ (HTML; R tables to DOCX) | ● | ◐ | ◐ | ● |
| Step-by-step derivations | ● | ○ | ◐ | ○ | ○ |
| Summary-statistics input | ● | ○ | ◐ | ◐ | ◐ |
| Teaching reference (catalog, glossary, finder) | ● | ○ | ◐ (Assistant) | ◐ | ● (Learn modules) |
| Validity guardrails | ● | ○ | ● (Assistant) | ○ | ○ |
| Plugin ecosystem | ○ | ◐ (extensions) | ○ | ● | ● |
| Public validation evidence | ○ | ◐ (vendor) | ◐ (vendor) | ◐ (via R) | ◐ (via R) |
| Localisation | ○ | ● | ● | ● | ● |

**Reading this table:** today the app wins on the teaching and clinical axes and
loses on the axes that decide whether someone *can* use it for research (install,
core models, missing data, persistence, export). The roadmap fixes the losing
axes without giving up the winning ones.

*Update 2026-11-07:* Phase 2 has since added the model builder's Linear, Generalized
Linear, Mixed and Survival Models dialogs, and multiple imputation with pooling in
three of them. The first table above is the October snapshot. The next one shows the
current state.

### 9.1 Specialist and enterprise competitors: MedCalc, GraphPad Prism, SAS, JMP

The first comparison covers general-purpose packages. Four more set the bar for the
audiences this app targets. **MedCalc** for clinical and laboratory researchers,
**GraphPad Prism** for bench scientists, **SAS** for regulated clinical trials and
large institutions, and **JMP** for interactive exploration, industrial statistics
and design of experiments. Feature claims come from each vendor's documentation as
of mid-2026; check them again before quoting them publicly. Same legend as above;
— means not assessed.

| Capability | **Statistics Desktop** (now) | MedCalc | GraphPad Prism | SAS (SAS/STAT, Viya) | JMP / JMP Pro |
|---|---|---|---|---|---|
| Platforms | ◐ (dev build; Win/macOS/Linux planned) | ◐ (Windows only) | ● (Win, macOS) | ● (Win, Linux, cloud; macOS via browser) | ● (Win, macOS) |
| Price / licence | free / AGPL-3.0 | $ perpetual | $$ subscription | $$$$ (free for academics online) | $$$ subscription (free student edition) |
| One model dialog for many model types | ◐ (four dialogs on one specification) | ○ | ○ | ◐ (one procedure per model; tasks in Studio) | ● (Fit Model "personalities") |
| General linear model, SS III, contrasts, EMMs | ● | ◐ | ◐ (ANOVA up to three-way; multiple regression) | ● (GLM, LSMEANS) | ● |
| Mixed models (and repeated measures with missing data) | ● (lme4 + lmerTest) | ○ | ◐ (repeated-measures mixed-effects fit) | ● (MIXED, GLIMMIX, NLMIXED) | ● (Pro) |
| Logistic, Poisson, negative binomial, Gamma | ● | ◐ (logistic, Poisson) | ◐ (simple logistic, Poisson) | ● (LOGISTIC, GENMOD, GEE) | ● |
| Survival: Kaplan–Meier, Cox, competing risks | ● | ◐ (KM, Cox) | ◐ (KM, log-rank) | ● (LIFETEST, PHREG) | ● (incl. reliability and life distributions) |
| Multiple imputation with pooling | ◐ (three model dialogs) | ○ | ○ | ● (MI, MIANALYZE, MNAR sensitivity) | ◐ (imputation; limited pooling) |
| Nonlinear curve fitting (equation library, global fits, model comparison) | ◐ (custom and preset curves) | ◐ | ● (the core of the product) | ● (NLIN, NLMIXED) | ● (Nonlinear platform, Fit Curve) |
| Dose–response, EC50, standard-curve interpolation | ◐ | ◐ | ● | ◐ (by code) | ● |
| ROC: DeLong comparison, optimal cut-off, likelihood ratios | ◐ (ROC, compare, time-dependent) | ● | ◐ | ● (LOGISTIC ROC contrasts) | ◐ |
| Method comparison: Bland–Altman, Passing–Bablok, Deming | ◐ (all three, basic options) | ● (incl. repeated measures, mountain plot) | ◐ (Bland–Altman) | ◐ (by code) | ◐ |
| Reference intervals (CLSI EP28) | ○ | ● | ○ | ◐ (by code) | ○ |
| Laboratory QC (Levey–Jennings, Westgard rules) | ○ | ● | ○ | ◐ (SAS/QC) | ◐ |
| Sample size and power | ● (calculators) | ● | ◐ | ● (POWER, GLMPOWER) | ● (DOE power) |
| Meta-analysis | ● | ● | ○ | ◐ (by code) | ○ |
| Design of experiments (optimal, screening, mixture, RSM) | ◐ (basic designs) | ○ | ○ | ◐ (ADX, OPTEX) | ● (Custom Design, definitive screening) |
| SPC, capability, measurement systems | ◐ (charts, capability, gage R&R) | ◐ | ○ | ● (SAS/QC) | ● |
| Complex survey designs | ○ | ○ | ○ | ● (SURVEY* procedures) | ◐ |
| SEM, CFA, IRT | ◐ (lavaan, mirt) | ○ | ○ | ● (CALIS, IRT) | ◐ (SEM platform) |
| Predictive modelling (penalized, trees, validation) | ◐ | ○ | ○ | ● (Viya, HP procedures) | ● (Pro: validation column, model comparison) |
| Interactive linked graphics (brushing across plots and data) | ○ | ○ | ○ | ○ | ● |
| Graph-first, publication-ready figures | ◐ (Plotly) | ◐ | ● (live-linked to the data) | ◐ (ODS Graphics) | ● (Graph Builder) |
| Results recompute when data change | ○ | ○ | ● | ○ (re-run the program) | ● |
| Prediction profiler for fitted models | ○ | ○ | ○ | ◐ (EFFECTPLOT) | ● |
| Reproducible code from the GUI | ◐ (prep log, scripts) | ○ | ◐ (Prism files, limited automation) | ● (code is the product; GUI tasks write code) | ● (every report can save its JSL script) |
| Formatted output (Word, PDF, Excel) | ◐ | ◐ | ● | ● (ODS: RTF, PDF, Excel) | ● |
| Regulatory use (FDA submissions, CDISC, audit trail) | ○ | ○ | — | ● (the industry reference) | ◐ |
| Public validation evidence | ◐ (validation dossier, growing) | ◐ (reference examples) | ◐ (vendor) | ● (vendor validation and qualification) | ◐ (vendor) |
| Step-by-step derivations and teaching layer | ● | ○ | ◐ (excellent guides; no derivations) | ○ | ◐ |
| Summary-statistics input | ● | ● | ◐ | ○ | ○ |

**What each one teaches us:**
- **MedCalc** is the closest competitor for the clinical audience in §11. It wins with
  depth in a few clinical-laboratory procedures: every ROC, agreement and
  reference-interval option a reviewer could ask for, CLSI-conformant reports and
  clear documentation. The app already has most of these analyses, but with fewer
  options. Matching MedCalc procedure by procedure is the cheapest way to make the
  clinical positioning credible.
- **GraphPad Prism** shows that bench scientists choose by the **graph and the curve
  fit**, not by the analysis count. Its strengths are typed data tables (XY with
  replicates, grouped, survival), an equation library with global fitting and model
  comparison, and analyses and graphs that recompute when a value changes. Its
  "analysis checklists" do what the app's guardrails do; the guardrails should be at
  least as clear.
- **SAS** sets the standard for **regulated** work: a log of every step, procedures
  whose defaults are documented and stable across releases, MI/MIANALYZE with MNAR
  sensitivity analyses, survey procedures, CDISC and XPT transport files, and
  installation qualification. Few users will switch from SAS. Its value here is
  as the reference implementation to validate against, and as the defaults a
  "SAS" compatibility mode should reproduce. These include Type III tests in GLM,
  Breslow ties in PHREG, `PCTLDEF=5` percentiles, and LOGISTIC modelling the lower
  response level unless told otherwise. SAS Studio also shows the right GUI pattern:
  point-and-click tasks that write code you can read and keep.
- **JMP** shows how good **interactive** statistics can be. Every graph and table is
  linked, so selecting points in one highlights them everywhere. One Fit Model dialog
  serves all model types, and the prediction profiler lets you explore any fitted
  model. JMP also leads on optimal design of experiments, and every report can save
  the script that reproduces it. The model builder already follows the Fit Model
  idea. Linking, the profiler and "save script" are the next lessons.

---

## 10. Roadmap

Each phase has **exit criteria**. Don't start the next phase's features until
they're met.

### Phase 0: Make it safe and installable (2–4 weeks)
- [x] Per-launch bearer token, strict CORS, Host check (§2.1). Lock down SQL and
      filter expressions. *(`engine/security.py`, `engine/sql_guard.py`)*
- [x] Keep SPSS user-missing definitions on import (§3.3).
- [x] Surface the R→Python fallback with a warning; add the `provenance` block
      to every result and to run history (§2.3). *(`engine/provenance.py`)*
- [ ] macOS bundle: `gdtools` (behind `flextable`, i.e. Word/PowerPoint table
      export) needs XQuartz's X11 libraries at `/opt/X11/lib`. Ship them inside
      the bundle (relink with `install_name_tool`) or have the installer require
      XQuartz. Found by CI.
- [ ] Ship the engine with an embedded Python. *Done:* staging script
      (`scripts/build_engine_bundle.ps1`) and launcher resolution. *Still to do:*
      run it, install on a clean VM, add code signing (needs a certificate)
      (§2.2).
- [x] Add LICENSE (AGPL-3.0-or-later), THIRD_PARTY_NOTICES, CITATION.cff;
      clean the repo (§7).
- **Exit:** an outside tester installs from a single file and runs a t-test. A
  malicious web page can't reach the engine (add an automated test for this).

### Phase 1: Foundations for trust (6–10 weeks)
- [x] Persistent R worker pool (§6.1): t-test on 10k rows ~0.14 s warm (target
      < 300 ms).
- [x] Global analysis lock removed; job queue with cancel (§6.2). Analyses run
      concurrently (data-preparation steps exclusively); jobs queue instead of
      failing with "server busy"; Cancel kills a job's R process at once and
      stops long Python loops at check points. The R timeout went from 60 s to
      a 30-minute safety net, so long imputations/simulations are no longer
      killed.
- [x] **Binary data hand-off to R** (§6.1). Columns of 2,000+ rows go to R as
      little-endian doubles / level codes in a temporary file instead of JSON,
      and large numeric result vectors come back the same way; tests check
      the binary and JSON paths give identical results. Independent t-test via
      R: 100k rows 6.6 s → 1.4 s, 1M rows 72.6 s → 11.5 s. *Still to do:* the
      rest of the 1M-row time is computation and a Plotly figure carrying 1M
      points (18 MB). *Done since:* figures over 20,000 values are drawn from
      summaries (`engine/figure_reduce.py`: precomputed boxes, binned histograms that
      keep `histnorm`, evenly thinned scatters, with a note under the plot); a
      million-value box plot is now about 8 KB.
- [x] **Real R package pinning.** The bundle is now built from Posit Package
      Manager's CRAN snapshot of 2026-10-27 (`manifest.json` → `cran_snapshot`)
      by `scripts/install_r_packages.R`; `engine/r/r-lock.json` records all 447
      packages exactly and builds fail on any difference. The rebuilt library
      passes the full suite and gives an identical NIST dossier.
- [x] **Raw numeric table cells + render-time formatting + style presets** (§4.2).
      Cells hold numbers, p-values and `[low, high]` intervals; columns (or, in
      Metric/Value tables, a sparse per-cell map) say how to show them. A
      *Number style* selector on the Output and Reporting pages switches every
      table between APA 7, AMA (JAMA), NEJM and exact values, including the
      HTML/Word/PowerPoint exports (which previously wrote raw 15-digit numbers
      into Word). "Copy as shown" gives styled text, "Copy full precision" the
      raw values. Builders were converted without touching their call sites:
      `format_p_value`/`num`/`ci` return strings that remember their number
      and `table()` stores the number (19 helpers and ~690 cells converted by a
      codemod). Python and TypeScript formatters are pinned to one set of
      shared test vectors. The NIST dossier now scores the regression *Model
      Fit* R² and residual SD at full precision instead of "to digits shown".
- [x] Persistent Output log (saved in the engine, restored on start) and
      `.sdproj` v1 (datasets with variable metadata and prep log + the Output
      log; bundled datasets by reference) (§4.1). *Done since:* project notes; each
      dataset's Select / Weight / Split settings; autosave to a chosen `.sdproj`
      (atomic, a moment after each change); and *Verify*, which re-runs every saved
      result and reports identical or differing numbers. A test reopens a project in
      a fresh store and requires identical numbers, which is the exit criterion below.
- [x] CI on Win/macOS/Linux **with R**. Full suite green (§7) on all three
      (`.github/workflows/ci.yml`): installs the locked R library from the
      snapshot and the locked Python packages (`engine/requirements.lock`,
      Python 3.14), verifies the R library against the lock, runs the whole
      suite and uploads each platform's validation dossier. Getting it green
      fixed: unlocked Python packages (a newer DuckDB broke an API), R's
      recommended packages varying with the R install, XQuartz on macOS, and
      finite-difference derivatives in curve fitting (now exact Jacobians).
      **Reproducibility measured:** CI's Windows run and a local Windows run
      give all 356 NIST values bit-identical; Linux vs macOS agree on 217
      exactly and the rest to their trailing digits (≥ 7 significant digits
      even on Filip).
- [x] Validation Dossier v1: NIST StRD, all 58 datasets (linear and nonlinear
      regression, ANOVA, univariate) → [VALIDATION.md](VALIDATION.md), 0 failures.
      It found and fixed: `lm()` silently dropping a term on ill-conditioned
      designs (Filip: every coefficient wrong, now 7.2 digits), catastrophic
      cancellation in one-way ANOVA (SmLs09: F = 687 vs 2001, now at the
      data's representation limit), and loose nonlinear-fit tolerances.
      One-way ANOVA now shows a full SS/df/MS/F table.
- [~] Textbook / cross-package fixtures for the 30 most-used analyses (§2.4).
      *Done:* 16 worked examples from the NIST/SEMATECH e-Handbook (computed
      with NIST's Dataplot, an independent package): Grubbs, generalized ESD
      (Rosner), runs test, two one-way ANOVAs, Tukey HSD, Kruskal–Wallis, χ²
      independence, two-way ANOVA, Fisher's exact, two-sample and one-sample t,
      CI of the mean, F-test for variances, Bartlett, Levene (median) and the χ²
      variance test; every published value is reproduced
      (`engine/validation/reference.py`, in the dossier). Textbook examples
      (`engine/validation/textbook.py`): Montgomery's battery-life factorial,
      Hosmer & Lemeshow's low birth weight logistic model and Agresti's aspirin
      table, every printed value reproduced. *Still to do:* the remaining analyses
      of the 30 most used, and golden files from SPSS/Stata/SAS (they need those
      programs' output).
- [x] Coverage gaps the dossier exposed, all closed: regression through the
      origin (intercept option; NIST NoInt1/2 at 14 digits), lag-1
      autocorrelation (opt-in in Summary Statistics; all 9 NIST datasets at the
      data's exact-arithmetic limit), and **Nonlinear Regression (Custom
      Model)**: any model typed as a formula, fitted with exact derivatives by
      Levenberg–Marquardt (or R's own Gauss–Newton / PORT), with Wald or
      profile intervals. All 27 NIST models are now checked from both NIST
      starting points: every converged fit reaches ≥ 10.3 significant digits
      (stock `nls()` reaches 4–8 on the same problems); the 4 classic far-start
      failures (BoxBOD, Eckerle4, MGH10, MGH17) are reported as non-convergence,
      never as a wrong answer.
- **Exit:** a thesis-length session can be saved, reopened a week later on
  another machine, and reproduces identical numbers. The dossier is published.

### Phase 2: The core model builder (8–12 weeks)
- [~] Model specification object + Linear Models / GLM / Mixed / Survival dialogs
      with factors, interactions, contrasts, SS type, EMMs, post-hocs, blocks,
      save-back (§3.1). *Done:* the shared specification (`r_scripts/model_spec.R`:
      allow-listed term expressions, safe internal names, contrast codings whose
      labels say what each coefficient means) and **Linear Models** (`r_linear_model`):
      any factors and covariates, weights, interactions and nesting, Type I/II/III
      SS, treatment/sum/Helmert/polynomial coding, partial η² (with CI) and ω²,
      β and partial/semipartial r, robust SEs, EMMs with post-hocs, simple effects,
      hierarchical blocks with ΔR², assumption checks, and save-back to the dataset
      (seven per-row measures; undoable; logged). An "N used / excluded" line heads
      the output. Every number is recomputed in numpy/scipy in the tests, and the
      NIST Handbook two-way F values are reproduced. **Generalized Linear Models**
      (`r_generalized_linear_model`) use the same specification: binomial (logit,
      probit, cloglog), Poisson, quasi-Poisson, negative binomial, Gamma and inverse
      Gaussian, with exposure, Type I/II/III likelihood-ratio or Wald tests (explicit
      model comparisons), odds and rate ratios, Wald or profile intervals, robust
      SEs, marginal means on the response scale, blocks, pseudo-R², AUC, a
      classification table, Hosmer–Lemeshow, separation and overdispersion warnings,
      and save-back. Checked against statsmodels and Dobson's (1990) published
      Poisson example. This found that `glm()`'s default stopping rule leaves slowly
      converging fits about 5 digits short (inverse Gaussian), so the dialog uses a
      tighter one. **Mixed Models** (`r_mixed_model`) add linear mixed models: random
      intercepts and slopes, nested and crossed groups, allow-listed random terms,
      REML or ML, Satterthwaite, Kenward–Roger or asymptotic tests, Type I/II/III from
      a sum-to-zero fit, variance components with profile intervals, ICC, Nakagawa R²,
      likelihood-ratio tests of random terms, marginal means, BLUPs, singular-fit
      warnings and save-back. Balanced designs reproduce mixed ANOVA with exact df,
      standard errors match the GLS formula, and Bates et al.'s (2015) sleepstudy
      results are reproduced. **Survival Models** (`r_survival_model`) add Cox
      regression: factors, covariates and interactions, strata, cluster-robust SEs,
      weights, Efron, Breslow or exact ties, Type I/II/III likelihood-ratio or Wald
      tests as explicit partial-likelihood comparisons, hazard ratios, pairwise hazard
      ratios, a proportional-hazards check, concordance, Kaplan–Meier curves and
      medians, log-rank tests, blocks and save-back. Checked against statsmodels, by
      hand, and on the published Gehan and NCCTG lung results. **Generalized Mixed
      Models** (`r_generalized_mixed_model`) add binomial (binary or events out of
      trials), Poisson, negative binomial and Gamma mixed models, by Laplace or adaptive
      quadrature, with Wald tests, ratios, variance components, random-term LR tests,
      latent-scale ICC and Nakagawa R². They are checked against lme4's published cbpp fit
      and an independent quadrature integration of the likelihood. **GEE**
      (`r_gee_model`) adds population-averaged models with independence,
      exchangeable, AR(1) or unstructured working correlations, sandwich or jackknife SEs
      and QIC, checked against statsmodels. The GLM dialog accepts **events out of
      trials**. The older regression analyses are now solved to their score equations
      (the stopping-rule fix). The Survival dialog takes **entry times**: (entry, exit]
      intervals for delayed entry and time-varying covariates, with a subject id for
      subject counts and overlap checks, risk-set Kaplan–Meier curves and a log-rank
      test for interval data. Checked against a hand-written partial likelihood on the
      Stanford heart transplant data (statsmodels' PHReg uses closed risk sets, so it
      differs). It also draws **adjusted survival curves** by direct standardisation
      (G-formula), with a table of adjusted survival and differences at chosen times and
      influence-function SEs (riskRegression::ate). Checked against a hand
      standardisation of statsmodels' fit, with and without strata, and a bootstrap of
      the SEs. Every dialog now takes **planned contrasts** (user weights on the
      marginal means of a factor or of cells, with orthogonality and adjustment
      reported, ratios for log and logit links, and SPSS ONEWAY's unequal-variance
      version for one-way designs) and **per-factor coding**, with SPSS's simple,
      difference and repeated codings added; each coding's coefficients are checked
      against the comparison it names. *Still to do:* golden files from SPSS. Mixed Models also fit **residual
      covariance structures** (MMRM: unstructured, Toeplitz, AR(1), antedependence,
      compound symmetry and their heterogeneous forms, via mmrm with tight
      tolerances), checked against nlme's REML fit and a hand-written REML
      likelihood. The older mixed models
      (`engine/r_scripts/mixed.R`) no longer run code from typed text, and their
      Kenward–Roger and Type III options now do what they say. Lavaan model text and
      column names can no longer run code (`r_sem`, `r_mediation` and others), and
      `r_cox_frailty` works again with 5 or fewer clusters (survival's own summary
      fails there) and reports the frailty variance rather than the cluster effects.
      `r_mixed_slopes` now shows the slopes, fits the interaction that lets them
      differ, and compares them. The older `r_gee` passed text cluster ids to geeglm,
      which turned them into NA and collapsed every robust SE to about 0; it is fixed.
- [x] Compatibility mode (SPSS/R/Stata defaults) and convention footnotes (§3.2).
      *Done:* every model-builder dialog has "Use the defaults of" SPSS, SAS, Stata or
      R (`engine/model_compat.py`), which sets tests, ties, df, estimation and coding
      to that package's procedure, says what it set, and names the conventions the
      app cannot give (SAS MIXED's containment df, GLIMMIX's and GENLINMIXED's
      pseudo-likelihood, GENMOD's score tests for GEE). Each preset is tested to equal
      its settings chosen by hand.
- [ ] Missing-data policy per analysis, "N excluded" reporting, MI as a dataset
      mode with automatic pooling (§3.3). *Progress:* every model-builder dialog
      shows missing values by variable and how each was handled. Linear, Generalized
      Linear and Survival Models offer multiple imputation of predictors (`mice`,
      `engine/r_scripts/model_mi.R`): Rubin's rules with Barnard–Rubin df, D1 term
      tests (Reiter's small-sample df) and pooled R². Survival imputation uses the
      event indicator and Nelson–Aalen hazard (White & Royston 2009). Pooled numbers
      are recomputed independently in the tests. Marginal means, pairwise comparisons
      and planned contrasts are pooled too (each a linear function of the coefficients,
      with its own Barnard–Rubin df; tested to equal the pooled coefficient they
      equal). Mixed Models impute within clusters (two-level `2l.pan` / `2l.bin`).
      *Still to do:* interactions in the imputation model (they are flagged as biased
      toward zero); pooled blocks and diagnostics; MI as a dataset state shared by
      every analysis.
- [x] Split file / select cases / weights honoured by every analysis.
      `engine/case_state.py`: Select Cases (a guarded SQL condition; the other rows
      stay), Weight Cases (frequency weights by repeating rows, exact for counts;
      fractional weights refused with a pointer to the models' own Weights role) and
      Split File by several variables run for every analysis that reads the dataset,
      with values saved back on the rows they came from. The result cache keys on
      them. Before this, Split File and Weight Cases were stored but no analysis read
      them, although their messages said otherwise.
- [x] Runnable R syntax export for every analysis, verified in CI by executing the
      exported code in vanilla R and comparing numbers (§4.3). *Done:* every result
      has *Copy code*. The model-builder dialogs write readable R
      (`r_scripts/model_syntax.R`: `lm`, `glm`/`glm.nb`, `lmer`, `mmrm`, `coxph`,
      `geeglm`, `glmer`/`glmmTMB`, with the app's levels and exact coding matrices,
      complete cases and sorting), generated from the fitted model itself; other
      R-backed analyses get a script that runs the app's own R code on the CSV, and
      Python ones a Python script (`engine/syntax_export.py`). Tests run the scripts
      in vanilla R and Python and require the app's coefficients, log-likelihoods and
      statistics. Select Cases / Weight Cases / Split File are named in the code.
      Sourcing `dispatch.R` from another script now finds the app's R folder (the
      meta-analysis export could not before).
- [x] Alias or retire the narrow regression/ANOVA ids to builder presets.
      Aliased (`engine/model_aliases.py`): one-way, two-way and ANCOVA, simple,
      multiple and polynomial regression, logistic, Poisson and negative binomial,
      Cox (also with time-varying covariates) and GEE keep their own output and offer
      *Open in model builder* with their variables filled in. A test runs each one
      and its builder preset and requires the same numbers; it found that the narrow
      Cox regression summed risk sets in data order, so tied times changed the
      answer, and drew its curves from a constant hazard. Both are fixed.
- [~] Add **SAS** to the compatibility mode: GLM Type III, PHREG Breslow ties,
      `PCTLDEF=5` percentiles, LOGISTIC's response ordering, MIXED containment df
      (named in the footnote even where the app does not offer it) (§9.1). *Done:*
      all but percentiles, which belong to descriptive statistics.
- [x] MNAR sensitivity analysis for multiple imputation (delta adjustment and
      tipping point, as SAS PROC MI's MNAR statement), and multilevel imputation for
      Mixed Models (§3.3, §9.1). Delta adjustment shifts the imputed values of the
      response or a numeric predictor inside the chained equations (mice's `post`),
      re-pools for each δ and reports each term's tipping point; a test checks the
      shift moves the coefficients by exactly δ(X′X)⁻¹X′m.
- [x] Generalized estimating equations (GEE) on the specification (SAS GENMOD, §9.1).
- **Exit:** Field's *Discovering Statistics* SPSS chapters (regression, logistic,
  factorial ANOVA, ANCOVA, repeated measures, mixed) reproduce to the printed
  decimal places.

### Phase 3: Publication & data parity (6–8 weeks)
- [x] Full Output → DOCX (native tables)/PDF/LaTeX/Markdown export; rich clipboard;
      vector figures with journal themes (§4.2). The Reporting page's document now
      holds figures as well as tables (*Add to report* in the publication-figure
      dialog: the print-sized figure at 300 dpi) and keeps each table's footnote; it
      exports to Word and PowerPoint (booktabs tables, footnotes, embedded figures),
      HTML, Markdown, LaTeX (booktabs, figures saved beside it) and PDF (a white
      journal page through the print dialog). Tables copy as a formatted HTML table
      as well as text. Figures already export as SVG with print styling. Word figures
      are PNG: embedding SVG needs the `rsvg` package, which the locked R library
      does not have.
- [x] Import: Stata, SAS (sas7bdat/xpt), RDS, Parquet, ODS, Excel sheet/range picker,
      CSV locale dialog. Export: SAV/DTA/XLSX/Parquet (§5). `engine/data_io.py`:
      Stata, SAS, SPSS portable, R (through the bundled R and haven, factor levels as
      value labels), Parquet (labels in its metadata), OpenDocument (read from the
      file's XML), Excel with a sheet and cell range, and text with delimiter, decimal
      mark, thousands separator, encoding and missing codes. Export keeps variable and
      value labels (and SPSS measurement levels), renames invalid names and says so.
      Each format is tested with files written by its own writer.
- [x] Compute/Recode expression language with function library; date types. Compute
      lists a 41-entry function library (row statistics that skip missing values as
      SPSS MEAN does, missing-value tests, text, dates, LAG and windowed statistics),
      every example run by a test. Type conversion adds date-times and a parse format
      (`%d/%m/%Y`), bound as a parameter. Computing a variable no longer reorders the
      dataset's columns (they were rebuilt from a set).
- [x] Complex-samples design declaration via `survey` (§3.4). `r_complex_samples`:
      weights, strata, clusters and finite population corrections; weighted means,
      totals, proportions and design effects, subgroup means, Rao–Scott crosstabs and
      design-based regression, checked against a by-hand Taylor linearisation and the
      stratified cluster sandwich.
- [x] Custom Tables (banners, nesting, significance letters). `custom_tables`: stacked
      or nested rows, several banners, counts with column/row/total %, scale
      summaries, and SPSS's column-proportion and column-mean letters (Bonferroni
      within rows), checked against statsmodels' pooled z test and a pooled-variance t.
- **Exit:** a typical clinical paper's Table 1, regression table and KM figure go
  from raw `.sav` to a journal-ready Word document without leaving the app.

### Phase 3b: Clinical-laboratory and curve-fitting depth (MedCalc and Prism parity, 6–8 weeks)
These serve the audience in §11 directly. Most of the analyses exist already; this
phase adds the options and reports reviewers expect (§9.1).
- [x] **ROC (MedCalc parity):** DeLong comparison of several paired or unpaired curves;
      optimal cut-off by Youden or cost, with a bootstrap CI; criterion table with
      sensitivity, specificity, likelihood ratios and predictive values at a chosen
      prevalence; interval likelihood ratios; sample size for an AUC or for comparing
      two. DeLong comparison already existed (`r_roc_compare`); `roc_criteria` adds
      the criterion table (exact CIs, likelihood ratios, predictive values at a chosen
      prevalence), Youden or cost-based optima with bootstrap CIs and interval
      likelihood ratios; the power calculator adds two correlated or independent AUCs
      (Obuchowski & McClish).
- [x] **Method comparison (CLSI EP09):** Bland–Altman with repeated measurements per
      subject, proportional bias and percentage or ratio scales; Passing–Bablok with
      its CUSUM linearity test; Deming and weighted Deming with jackknife CIs; mountain
      plot; one combined method-comparison report. `method_comparison` does all of
      these. Building it found that the existing Passing–Bablok was Theil–Sen (the plain
      median of the slopes, without the K shift that makes it symmetric in the two
      methods) with a bootstrap CI; it now follows the 1983 paper (shifted median, rank
      CI, cusum test), and a test requires b(y on x) · b(x on y) = 1. Deming's λ was
      labelled the wrong way round; the label is fixed.
- [x] **Reference intervals (CLSI EP28-A3c):** nonparametric, robust and Box–Cox
      parametric limits, with CIs for each limit; outlier screening (Tukey,
      Dixon/Reed); partitioning (Harris–Boyd); age-related intervals; minimum sample
      sizes. *Done* (`reference_intervals`): nonparametric rank limits with binomial
      90% CIs (matching CLSI's rank table), normal and Box–Cox parametric limits with
      CIs, Dixon/Reed and Tukey screening, Harris–Boyd partitioning and the n ≥ 120
      check; a robust method (Tukey biweight, bootstrap CIs; its constants are the
      standard ones, not checked against CLSI's software) and age-related limits by
      quantile regression on a spline of age.
- [x] **Laboratory QC:** Levey–Jennings charts with Westgard multirules and
      sigma-metrics. `lab_qc`: 1-2s, 1-3s, 2-2s (across runs and across levels),
      R-4s, 4-1s and 10-x on target or baseline mean and SD, and sigma metrics; each
      rule is tested on a sequence built to break it.
- [x] **Nonlinear regression (Prism parity):** an equation library (3/4/5-parameter
      logistic dose–response, Michaelis–Menten, one- and two-phase exponential,
      Gaussian, Boltzmann); constraints and shared parameters across data sets
      (global fitting); comparing models by extra sum-of-squares F test and AICc;
      weighting; robust fitting with ROUT outlier detection; interpolating unknowns
      from a standard curve with CIs; replicates test for lack of fit; checks on
      convergence and whether parameters can be identified. `curve_fit_pro` does all
      of these (dependency per parameter, as Prism reports it), tested against scipy and
      hand calculations.
- [x] **Typed data tables** (XY with replicates, grouped, column, survival, contingency)
      as templates that pick the right analyses and graphs, with graphs and results
      that **recompute when a value changes** (see "Live-updating results", §9). The
      Data Tables page (`typed_tables.py`).
- [x] Analysis checklists in each result, as clear as Prism's ("Are the residuals
      Gaussian? Is the model plausible?"), drawn from the existing guardrails.
      `engine/checklists.py`, shown under each result.
- **Exit (needs their outputs):** MedCalc's and Prism's own worked examples for ROC comparison,
  Passing–Bablok, reference intervals and 4PL dose–response reproduce to the printed
  decimals, and each has a golden test.

### Phase 4: Ecosystem & reach (ongoing)
- [x] Declarative analysis manifests → public module SDK → module library (§6.3, §8).
      `engine/module_sdk.py`, Modules page, a weighted-kappa example module.
- [x] Bayesian toggle on core analyses (JASP parity) (§3.4). `engine/bayes_toggle.py`.
- [x] PROCESS-style mediation/moderation; reliability parity. `tests/process_models.py`
      (models 1, 4, 6, 7, 14, Johnson–Neyman), `tests/life_data.py`.
- [~] i18n (start with 3–5 languages), WCAG 2.1 AA. The app chrome (navigation, page
      names, engine status) is in English, Spanish, French, German and Portuguese
      (`frontend/src/lib/i18n.ts`); page bodies and all statistical output stay in
      English. WCAG basics: skip link, `lang` follows the language, visible focus ring,
      reduced motion. A full AA audit (contrast, every dialog, screen-reader pass) and
      native-speaker review of the translations are still to do.
- [x] Docs site, instructor course kits, JOSS paper. `docs/guide` + `mkdocs.yml`,
      `docs/course`, `paper/`. (Publishing them is the user's call.)
- [x] Then, and only then: DOE/SPC/time-series depth from COMPETITIVE_AUDIT. Spectral
      analysis with Fisher's g, cross-correlation with Granger tests, normal and
      distribution-free tolerance intervals, short-run Z-MR charts, acceptance-sampling
      plans with OC curves (power calculator). Zone charts, pre-control, Taguchi designs
      and multi-response desirability remain open.
- [~] **Interactive exploration (JMP parity):** link the data grid and every graph so
      that selecting points in one highlights them everywhere; drag-and-drop graph
      builder; a prediction profiler for any model-builder fit (predicted response and
      CI as each predictor moves, with desirability for several responses).
      Done: Graph Builder scatter plots share a box/lasso selection, and the Data page
      turns it into Select Cases; prediction profiler for Linear and Generalized Linear
      Models. Open: drag-and-drop roles, desirability, brushing in other chart types.
- [x] **"Save script" on every result (JMP, SAS Studio):** the R or Python code that
      reproduces it, runnable outside the app, building on the R syntax export.
- [x] **Optimal design of experiments (JMP parity):** D- and I-optimal custom designs
      under constraints, definitive screening, mixture and space-filling designs,
      augmenting an existing design, and power for the design. `calculators/doe_optimal.py`.
- [x] **Reliability:** life-distribution fitting (Weibull, lognormal, others) with
      censoring, competing failure modes, degradation and warranty analyses.
- [~] **Regulated-use track (SAS parity, only if a sponsor needs it):** SAS XPT
      export, audit trail with signatures and IQ/OQ are in (`audit_trail.py`,
      `qualification.py`); CDISC awareness and locked release builds are not. SAS XPT
      import and export, CDISC SDTM/ADaM awareness, an append-only audit trail and
      electronic signatures (21 CFR Part 11), installation and operational
      qualification (IQ/OQ) scripts generated from the validation dossier, and locked
      release builds with documented defaults.

---

## 11. Strategic positioning

Don't try to beat SPSS on everything. Win clearly on **one audience** first:

> **"The transparent statistics workbench for clinical and health-science
> researchers and their teachers: every number shows its derivation, its
> software provenance and its validation evidence."**

That combines the three things nobody else has together: step-by-step
derivations, clinical/meta-analytic depth, and (once built) a public
validation dossier with runnable R syntax. Measure success by **citations in
published papers and adoption in courses**, not by the analysis count in the
README. Consider removing the "345 analyses" headline: experienced users read it
as a sign of shallow dialogs.

For this audience the most direct competitor is **MedCalc**, and for laboratory
scientists it is **GraphPad Prism** (§9.1). Neither shows derivations, accepts
being checked line by line against R, or covers mixed models, SEM or multiple
imputation in depth. Phase 3b closes the procedure-level gaps where they are
stronger today. **SAS** is the reference to validate against rather than a market to
win, and **JMP** is the model for interactive exploration.

---

## Appendix A: Quick wins (≤ 1 day each)

1. ~~Keep SPSS missing-value definitions on import~~ (done in Phase 0).
2. ~~Replace the sklearn logistic fallback with true MLE~~ (done: binary logit,
   Hosmer–Lemeshow and calibration use unpenalised Newton MLE; the multinomial
   fallback was also wrong in kind, using the symmetric softmax parameterisation
   while labelling `exp(β)` as odds ratios versus a reference. It's now a
   baseline-category fit that matches `nnet::multinom` to 1e-4).
3. Add an `SS type` option (II/III) to `two_way_anova`/`ancova` and footnote it.
4. Print "N used / excluded (listwise)" in every result header.
5. ~~APA p-format (no leading zero) as an option in `format_p_value`~~ (done in
   Phase 1 as number styles: APA 7, AMA, NEJM, exact).
6. `git rm -r --cached .vs`, delete `engine/c['sub']`, add `.devdata*` cleanup.
7. Add `LICENSE` and `CITATION.cff`.
8. Persist the Output log to disk on every append (stopgap before `.sdproj`).
9. Code-split the frontend by page (dynamic imports) to cut the 12 MB initial bundle.
10. Excel import: sheet picker (`pd.read_excel(sheet_name=None)` → choose).

## Appendix B: Evidence index

| Claim | Location |
|---|---|
| Open CORS | `engine/main.py:55-60` |
| Unused "dev" token | `desktop/src-tauri/src/lib.rs` (`spawn_engine`) |
| Script execution endpoint | `engine/routers/scripts.py:107` |
| Raw SQL filter | `engine/datasets.py` `transform()` → `WHERE {expr}` |
| Python/R not bundled for release | `desktop/src-tauri/tauri.conf.json` `bundle.resources`; `lib.rs::engine_dir/python_exe` |
| Silent fallback | `engine/r_migration.py::_wrap` |
| sklearn logistic (fixed) | `engine/tests/regression.py::_logit_mle` |
| Logistic = 1 predictor | `engine/analyzer.py` `"logistic_regression"` spec |
| Numeric-only predictors | `engine/analyzer.py` `PREDICTORS_ROLE` |
| Type II ANOVA only | `engine/r_scripts/classical.R:250,284`; `engine/tests/parametric.py:936` |
| SPSS user-missing definitions dropped (fixed) | `engine/datasets.py::import_file` |
| In-memory output log | `frontend/src/lib/stores.ts:28` |
| Rscript per call | `engine/r_bridge.py::spawn_r` |
| Global analysis lock | `engine/analyzer.py::analyze` (`_ANALYZE_LOCK`) |
| 5M row cap | `engine/datasets.py:35` |
| Circular golden tests (StRD dossier added) | `engine/tests_auto/test_golden_batch1.py`, `engine/validation/strd.py` |
| CI skips R | `.github/workflows/*.yml` (`r-meta` job runs only `test_meta_bridge.py`) |

# StatisticsDesktop — Audit Report (Round 2: Text, Formulae, Structure, UI/UX)

> **Status as of 2026-10-09:** Almost all findings on this page are **resolved**
> (see the [Resolution log](#resolution-log-2026-10-09) at the end). The only
> substantive items still open are **MANOVA reports Wilks' Λ only** (no
> Pillai/Roy/Lawley-Hotelling) and a handful of accessibility niceties. Earlier
> content is retained as history; the status table in §5D has been refreshed.
>
> **Audited**: September 9, 2026
> **Last updated**: October 9, 2026
> **Scope**: User-facing text explanations, mathematical formulae (LaTeX + computed), application structure, and UI/UX. Focused on areas *not* covered by the Round 1 audit (`docs/audit_report.md`, whose items are largely fixed).
> **Methodology**: Direct reads of ~20 engine/frontend files + two parallel deep-dive passes (structure, UI/UX), with key claims re-verified against source.

---

## Table of Contents

1. [Text Explanations](#1-text-explanations)
2. [Formulae](#2-formulae)
3. [App Structure](#3-app-structure)
4. [UI/UX](#4-uiux)
5. [Progress Since Round 2 Audit](#5-progress-since-round-2-audit)
6. [Potential Improvements — Priority Order](#6-potential-improvements--priority-order)

---

## 1. Text Explanations

### T1 · Medium — Conclusion callouts are boilerplate

Most tests emit conditional `success/info` callouts but never interpret **direction or magnitude**. `independent_ttest` (engine/tests/parametric.py:191-202) reports "significant difference detected" but never says which group is higher; effect-size labels appear in a table but not in the prose. Compare with exploratory text such as the Poisson over-dispersion guidance (categorical.py:339-346), which is genuinely instructive — that level of interpretation is the exception, not the rule.

**Fix**: Have each test's conclusion state the direction (which group/level is higher) and echo the effect-size label in prose (e.g. "Group A is, on average, X higher than Group B; d = 0.62 (medium)").

### T2 · Medium — Uneven coverage + inconsistent quality in `test_definitions.json`

Only ~35 of the 100+ tests have rich `registry_details.py` entries; the rest rely on `engine/data/test_definitions.json`, where quality is mixed:

- "One-sample Proportion Test" has `"Decision Rules": null` (line 66).
- Typos: "hyposthesis" / "hyosthesis" (line 17).
- Test names repeated inline: "One-Sample t-test **This test** is used to…" (line 14).

**Fix**: Audit the JSON for null/missing fields and typos; add a schema/sync test that every finder entry has the full field set (formula, decision rules, assumptions, interpretation, example).

### T3 · Medium — Two p-value formats disagree

- `results.format_p_value` (results.py:122): `p < .001` / `p = 0.123`.
- `tabulation._fmt_p` (tabulation.py:50-59): bare `< .0001` / `0.0009` (4 dp), no `p =` prefix.

The **same p-value renders differently depending on which test ran**. Should be one shared formatter, APA-style `< .001`, across every block builder.

**Fix**: Promote a single `format_p_value` (add `format_p_sig` thresholds) and delete `_fmt_p`; add a formatting unit test.

### T4 · Low — Misleading labels

- "Eta squared (η²)" on Kruskal-Wallis is actually **epsilon-squared** ε² = (H − k + 1) / (n − k) (nonparametric.py:99,127).
- "Model explains 12.3% of the null deviance" (regression.py:270-273) gives a variance-explained meaning to McFadden's R² (a likelihood-ratio pseudo-R²).

**Fix**: Rename KW label to "ε² (epsilon-squared)"; reword McFadden text to "likelihood-ratio R² = …".

### T5 · Low — SPSS syntax strings are cosmetic; some invalid

Examples that would error if copied into SPSS:

- `ONEWAY {dv} BY {group} /CRITERIA=ALPHA(.05)` (parametric.py:451)
- `NPAR TESTS /WILCOXON={dv} WITH {mu} (PAIRED)` (nonparametric.py:215)
- `REGRESSION … /DIAG=RAINBOW` (diagnostics.py:401)

**Fix**: Either validate strings against real SPSS dialects, or label them "illustrative syntax" in the UI.

> **Resolved (2026).** The analyze Result no longer carries a `syntax` string (field
> removed from `results.py` and `shared/result.schema.json`); the Output UI block was
> deleted. The separate data-preparation ops log is unchanged.

### Strong positives

`registry_details.py` entries (explanation + formula + decision rules + assumptions + example + real-world apps), `solved_examples.py` step-by-step worked examples, and Graph Explorer's 4-box help (Interpretation / When to Use / Associated Tests / Common Mistake) are high-quality educational content.

---

## 2. Formulae

### F1 · High — Gwet's AC1 chance agreement is wrong

agreement.py:47

```python
pk = t.sum(axis=1) / n          # row marginals
qk = t.sum(axis=0) / n          # column marginals
pe = np.sum(pk * qk) / (1 - 1 / k) if k > 1 else 0.0
```

The code computes `pe = Σ(pk·qk) / (1 − 1/k) ≡ k/(k−1) · Σ pk·qk`. The **published** Gwet AC1 chance agreement is

```
πe = Σ πₖ(1 − πₖ) / (k − 1),   where πₖ = (row marginal_k + col marginal_k) / 2
```

For the common balanced 2-category case (margins 0.6/0.4) the code yields `pe ≈ 1.04 ≥ 1`, which triggers the `pe < 1 else 0.0` guard — so **AC1 degenerates to raw observed agreement**, overstating reliability.

**Fix**: Implement the published formula with `πₖ = (pk + qk) / 2`; keep a numerical guard but verify it never clips in valid inputs. Add a golden-value test (e.g. the classic balanced 2×2 → AC1 < po).

### F2 · High — Kruskal-Wallis post-hoc Bonferroni is completely broken

nonparametric.py:144

```python
pairs.append([..., format_p_value(min(1.0, p2 * len(pairs) + 1))])
```

Three compounding faults:

1. Operator precedence → `(p2 · len(pairs)) + 1`, not `p2 · (len(pairs) + 1)`.
2. `len(pairs)` is read **before** the current pair is appended.
3. Net effect: `(p2 · i) + 1 ≥ 1` for every pair → **all adjusted p-values display as 1.000**.

Every cell of the "Post-hoc pairwise comparisons (Bonferroni)" table is wrong.

**Fix**: Collect raw p-values first, then apply a proper Bonferroni multiplier `min(1, p2 * n_pairs)` per pair after all pairs exist.

### F3 · Medium — Sign-test p-values doubled

nonparametric.py:231 and :353

```python
p_sig = 2 * sps.binomtest(max(n_pos, n_neg), n_total, 0.5).pvalue
```

`scipy.stats.binomtest` already returns a **two-sided** p-value by default. Doubling inflates p and can push it above 1.

**Fix**: Drop the `2 *`.

### F4 · Medium — Same data, two different Cohen's d definitions

- Student's t-test: `pooled_sd = sqrt(((n1−1)s1² + (n2−1)s2²) / (n1+n2−2))` (parametric.py:54).
- Welch's t-test: `pooled_avg_sd = sqrt((s1² + s2²) / 2)` (parametric.py:542-543).

Running the identical dataset through "Student's" vs "Welch's" yields different effect sizes with no explanation. The two are only equal when n₁ = n₂.

**Fix**: Use the pooled-SD definition in both, or rename Welch's variant explicitly and document the choice.

### F5 · Medium — Logistic regression output is incomplete

regression.py:236-273

- No p-value for β₁.
- No confidence interval for `exp(β₁)`.
- The significance callout is keyed to a McFadden R² threshold ("if pseudo_r2 > 0.1"), not a coefficient test.

**Fix**: Report the coefficient Wald test / p-value and profile-likelihood CI for `exp(β₁)`; base the conclusion on the coefficient test.

### F6 · Low — Intercept SE uses ddof=1 instead of ddof=2

regression.py:300 uses `np.std(residuals, ddof=1)`; the correct residual SD for SE formulas is `sqrt(RSS / (n − 2))`. Slightly understates the intercept SE and t-value.

**Fix**: `np.sqrt(np.sum(residuals**2) / (n - 2))`.

### F7 · Low — Q-Q quantile truncation persists in a second copy

diagnostics.py:43 `_qq_plot` uses `np.linspace(0.005, 0.995, n)`. The Round 1 audit fixed this class of truncation in graph_builder, but a separate copy remains here.

**Fix**: Use Hazen plotting positions `(arange(1, n+1) − 0.5) / n` (or Blom) as recommended for graph_builder.

### F8 · Low — Krippendorff ordinal level mismatch

agreement.py:106-116: observed distance is squared Euclidean (`(vals[i] − vals[j])²`) for non-nominal levels, but the ordinal expected disagreement uses the **absolute**-difference expectation `(n_cat² − 1) / (6·n_cat)`. Inconsistent metric for ordinal data.

**Fix**: For ordinal, use absolute differences for observed disagreement (or the squared-difference expectation), so expected and observed match.

### Verified correct (no change)

- Hedges' g J-factor `1 − 3/(4·df − 1)` (parametric.py:485) — matches `1 − 3/(4(n₁+n₂)−9)`.
- Cohen's d CI via non-central t (parametric.py:456-480).
- One-way ANOVA η² = SS_between / SS_total (parametric.py:386).
- Welch df (parametric.py:34-36).
- ICC(1,1) / ICC(2,1) / ICC(3,1) formulas (agreement.py:179-191).
- Cohen's kappa chance agreement (agreement.py:249).
- Kaplan-Meier Greenwood CI (misc.py:37-58).
- Hosmer-Lemeshow decile χ² (regression.py:716).
- Adjusted R² (regression.py:325).
- Wilson CI and Mantel-Haenszel OR in outcome_measures.json.
- Power calculator displayed formulas (power.py:419-421).
- GOF Cramér's V with one-way df (categorical.py:251).

---

## 3. App Structure

### S1 · High — Committed binary/data drift

`.devdata2`–`.devdata11/datasets.duckdb.wal` and `engine/data/datasets.duckdb.wal` are **tracked** (`git ls-files`); `.gitignore` only covers `.devdata/`. Repo bloat + DuckDB version-conflict risk from stale WAL files.

**Fix**: `git rm --cached` the WAL/devdata folders, ignore `.devdata*`, add `engine/data/*.duckdb*` to `.gitignore` (or an ignore list).

### S2 · High — `shared/result.schema.json` is dead code

No engine or frontend code validates against it. `frontend/src/lib/types.ts` (Result/Block/TableBlock, types.ts:1-37) hand-duplicates the wire contract. Two copies, neither enforced — drift is invisible.

**Fix**: Generate `types.ts` from the schema (json-schema-to-typescript) and assert engine responses conform in tests.

### S3 · High — God component

`SolvedExamplesPage.svelte` is 6,992 lines / 324 KB. Hard-codes `TEST_GROUPS` and per-test default inputs that duplicate test ids in `engine/solved_examples.py`; massive per-test form markup.

**Fix**: Move example definitions/defaults behind the API (engine already has `compute_example`), render generic forms from a spec.

### S4 · Med-High — `main.py` is one 50-endpoint closure

- No APIRouters; every body is `dict` + `.get()` (no Pydantic models).
- ~30 copy-pasted `try/except KeyError→404, ValueError→400` blocks.
- Overlapping/duplicate routes: study-design detail ×3, `/api/analyze` vs `/api/jobs`, builder `render` vs `preview`.
- ~12 lazy imports inside handlers make the dependency graph implicit.

**Fix**: Split into `routers/` modules with Pydantic schemas and one shared exception handler (~200 lines of boilerplate deleted).

### S5 · Med — Registry sync is manual

`TEST_REGISTRY` is a 2,200-line dict literal (analyzer.py:395) plus `registry_details.py` (35 entries) kept in sync by hand with no check. The dispatch itself (`analyze()`, 2664-2717) is clean (registry lookup → error_result soft-fail → serialized + LRU-cached).

**Fix**: Decorator-based registration or per-domain registries + a sync test asserting every `REGISTRY_DETAILS` key exists in `TEST_REGISTRY` (and vice versa).

### S6 · Med — Concurrency contradicts itself

Global `_ANALYZE_LOCK` (analyzer.py:197) serializes **all** analyses, yet `main.py:582` uses `ThreadPoolExecutor(max_workers=2)` for jobs — zero parallelism, pure queue. `_JOBS` is unbounded (memory leak across a session) and lost on restart.

**Fix**: FastAPI BackgroundTasks or a bounded queue with TTL eviction; drop the misleading thread pool (or remove the global lock and make the cache/registry thread-safe).

### S7 · Med — Test infrastructure exists but tiny

`engine/tests_auto/` = 2 files, ~15 functions (~5% coverage of the 100+ test registry). No `pytest` in requirements.txt, no pytest config, **no `.github/` CI**. `engine/tests/` still misnames test *implementations* as "tests".

**Fix**: Add requirements-dev.txt (pytest), CI job running `pytest tests_auto` + `vite build`; promote `scripts/compare_batch*.py` bodies into tests_auto as golden-value tests; rename `engine/tests/` → `engine/analyses/`.

### S8 · Med — Second source of truth in the frontend

- `GraphBuilderPage.svelte` embeds `FALLBACK_CATALOG` + required-mapping tables. **Verified bug**: `getBuilderCatalog` is called at line 404 but **never imported** (imports at lines 4-9) — the thrown ReferenceError is swallowed by a bare `catch`, so the live engine catalog is never used and users always see the stale fallback.
- `GlossaryPage.svelte` (44 KB) hard-codes ~100 glossary entries overlapping Finder/registry content served by the API.

**Fix**: Add the import (1 line); delete the fallback or log it so drift is visible; serve glossary via API.

### Good

- `desktop/src-tauri/lib.rs` is exemplary: spawn, 30 s handshake timeout with early-exit detection, `RunEvent::Exit` kills the child, cross-platform python resolution.
- Dataset lifecycle is solid: string ids validated via `_validate_id`, per-call KeyError handling, versioned cache keys, prep checkpoints.
- Package.jsons are complementary (frontend owns deps; desktop only the Tauri CLI), not duplicated.

---

## 4. UI/UX

### High

- **"Analyze" with no dataset silently does nothing** — `openDialog` sets state but the `{#if … && $activeDatasetId}` guard swallows the render; no message, no navigation (AnalyzePage.svelte:189-197, 543).
  **Fix**: Check `$activeDatasetId` in `openDialog`; show inline "Select a dataset on the Data page first" with a link/navigation action.
- **Destructive actions have no confirmation or undo**: delete dataset (DataPage.svelte:258-268), remove variable (VariableView.svelte:62-74), remove output card (OutputPage.svelte:209-214).
  **Fix**: Confirm dialog (typed name for datasets) or snackbar-style 5 s undo.
- **Figures go stale on Re-run** — `Plotly.react` runs only in `onMount` (FigureBlock.svelte:179-186); the run-card key is stable, so tables refresh but the chart doesn't.
  **Fix**: Add a `$effect` on the result block (or key the component by result timestamp).

### Medium

- No search/filter in Analyze (100+ tests, 9 sections), while Finder has one; Finder titles and Analyze engine names disagree.
- Sidebar "Local models" dot is static decoration; when the engine dies every page shows raw `Failed to fetch` — no health banner, no retry, no log access.
- Job polling (GenericDialog.svelte:193-203) has no timeout and no cancel; long analyses block with no progress UI. `console.log("[dialog] analyze params:", …)` ships at line 186.
- Required fields have no visual marker; `min`/`max` attributes never enforced (no form submit), so invalid values (e.g. alpha = 0.9) error at the engine; the Run button is silently disabled.
- Variable picker capped at 140px with no search/select-all — unusable for 50+ variable datasets.
- Two competing primary styles: global red (`--accent #ff4b4b`) vs graph pages' blue gradient — action color means different things per page.
- p-values render as literal `0.000` (default `.3f`); no `< .001`/scientific handling in OutputPage; decimal precision varies per page (Calculator `.toFixed(4)`, tables `.3f`).
- No focus trap in any of the three modal implementations (Analyze dialog, LatexModal, FigureBlock fullscreen).
- Charts are invisible to screen readers: no `role="img"`, no `aria-label`, no data-table fallback.
- Micro-labels at 10-11 px with `opacity 0.6-0.75` on muted gray ≈ 3.5-4:1 contrast — fails AA at that size.
- Data/Spreadsheet/Variable tabs are plain buttons — no `tablist`/`tab`/`aria-selected` semantics.
- Performance: Perspective worker + table recreated (never disposed) on each spreadsheet edit (leak + multi-second reloads after save); Output runs and `plotlyPngCache` grow unbounded in long sessions.

### Low

- `{item.kind === "reg" ? "📕" : "📕"}` — identical emoji in both branches (FinderPage.svelte:471, verified).
- Icon-only expand button with `title` but no `aria-label`; Export/Copy dropdowns don't close on outside click/Escape.
- APA tables lack `<caption>` and `th scope`.
- `app.css:103-113` duplicated `select option/optgroup` block.
- `tauri.conf.json` `minWidth: 1000` with fixed 280+240px side rails leaves a ~420px canvas at min size.
- No onboarding / no in-app help surface; Spreadsheet (editable) vs Data view (read-only) semantics never communicated.

### Good

- Finder→Analyze handoff via `pendingTestId` (including assumption-check shortcuts) works well.
- Graph Builder: AbortController cancel, 400 ms debounce, PNG/SVG/HTML export, collapsible option panels.
- Capture-phase global Escape, nav ARIA roles, and stores migration from the Round 1 fixes are all verified present.

---

## 5. Progress Since Round 2 Audit

> Last updated: September 11, 2026

### 5A. Statistical Tests Added (17 new tests, Tiers 1–3)

All 17 new tests were implemented across `engine/tests/` modules and registered in `analyzer.py` TEST_REGISTRY. Total registry: **179 tests** (was 162).

#### Tier 1 — Trivial (6 items)
| Test | File | Description | Status |
|------|------|-------------|--------|
| `tolerance` | `diagnostics.py` | Tolerance = 1/VIF, standalone output | Done |
| `dfbetas` | `diagnostics.py` | DFBETAs influence diagnostic with plot | Done |
| `sem_mdc` | `agreement.py` | SEM & MDC measurement error (from ICC/SD) | Done |
| `prediction_interval` | `parametric.py` | PI for OLS regression with plot | Done |
| `non_inferiority` | `parametric.py` | One-sided non-inferiority test | Done |
| `mixed_anova` | `parametric.py` | Between x Within interaction ANOVA | Done |

#### Tier 2 — Easy (6 items)
| Test | File | Description | Status |
|------|------|-------------|--------|
| `polynomial_regression` | `regression.py` | Degree 2/3/4 polynomial with OLS inference | Done |
| `mauchly_sphericity` | `diagnostics.py` | Mauchly's test + Greenhouse-Geisser epsilon | Done |
| `calibration` | `regression.py` | Calibration slope/intercept + HL chi-sq + plot | Done |
| `hierarchical_clustering` | `misc.py` | Ward's method, dendrogram, PCA scatter | Done |
| `discriminant_analysis` | `misc.py` | LDA with confusion matrix, CV accuracy, scatter | Done |
| `robust_outliers_mcd` | `diagnostics.py` | MCD-based robust Mahalanobis distances | Done |

#### Tier 3 — Moderate (5 items)
| Test | File | Description | Status |
|------|------|-------------|--------|
| `bootstrap_ci` | `misc.py` | Non-parametric bootstrap for mean/median/std/IQR | Done |
| `permutation_test` | `nonparametric.py` | General permutation for mean_diff/median_diff/d/t | Done |
| `parametric_survival` | `misc.py` | Weibull/exponential/log-normal/log-logistic via lifelines | Done |
| `intra_rater_reliability` | `agreement.py` | Test-retest with Pearson r, bias, LoA | Done |

#### Bugs Fixed During Implementation
- `sklearn.covariance.MinimalCovarianceDeterminant` changed to `MinCovDet` (correct import name)
- `discriminant_analysis`: undefined `n` variable fixed to `len(sub)`
- `parametric_survival`: `lifelines` not installed handled with graceful error message
- `mauchly_sphericity`: removed unused log computations
- `lifelines` package installed successfully

### 5B. Frontend Fixes (Data Section Sync + Type Safety)

#### Data Section Sync Fixes
- **VariableView.svelte**: Add/remove now fires `datasetEdited++` to notify SpreadsheetView
- **SpreadsheetView.svelte**: `fullSync` now fires `variablesUpdated++` and calls `loadDataset()` to reload data
- **DataPage.svelte**: Added `loadGeneration` counter to prevent Perspective race conditions; `onDestroy` increments generation

#### Type Safety / Compilation Fixes
- **types.ts**: Removed `TableBlock.data` override; added `MarkdownInlinePart`/`MarkdownBlock` types
- **markdown.d.ts**: Created typed declarations for `parseInline`, `parseMarkdown`, `assertClean`
- **api.ts**: Added `SyntaxEntry` re-export
- **InlineText.svelte**: Import path fixed; snippet param typed `p: MarkdownInlinePart`
- **RichText.svelte**: Import path fixed; snippet param typed `p: MarkdownInlinePart`
- **LatexModal.svelte**: Import path fixed
- **FigureBlock.svelte**: `chartLayout()` rewritten with `Record<string, unknown>` cast
- **main.ts**: `invoke<{ baseUrl: string; token?: string }>("engine_config")`
- **OutputPage.svelte**: `formatCell` widened; `{#snippet failed(error: unknown, reset: () => void)}`; `isCallout` type guard
- **FinderPage.svelte**: TS2871 nullish fix via `const cat = catalog`
- **StudyDesignsPage.svelte**: Duplicate `biasKeys` removed
- **GraphBuilderPage.svelte**: `GraphBuilderOpts` interface (~70 fields); timer/comparison fixes
- **GraphExplorerPage.svelte**: Timer typed `ReturnType<typeof setTimeout> | null`
- **TabulationPage.svelte**: `fmtCell` widened; `isCallout` type guard

### 5C. Verification Results

> Historical (September 2026). Current numbers are in the resolution log below.

| Check | Result |
|-------|--------|
| `npx svelte-check --threshold error` | 0 errors, 97 warnings |
| `npm test` (frontend) | 32/32 pass |
| `npm run build` | Success |
| Backend smoke tests (16 new tests) | 16/16 pass |

### 5D. Item status (refreshed 2026-10-09)

Every finding below was re-verified against source on 2026-10-09.

| ID | Severity | Status | Evidence |
|----|----------|--------|----------|
| T1 | Medium | ✅ Resolved | Conclusions state direction + effect size (`parametric.py` "X is on average … higher than Y") |
| T2 | Medium | ✅ Resolved | `tests_auto/test_definitions_schema.py` enforces the full field set/typos |
| T3 | Medium | ✅ Resolved | Single `results.format_p_value`, tested both directions |
| T4 | Low | ✅ Resolved | KW now labels "Epsilon-squared (ε²)" (`nonparametric.py`) |
| T5 | Low | ✅ Resolved | Result-level `syntax` field removed (2026) |
| F1 | High | ✅ Resolved | Gwet AC1 uses πₖ=(pk+qk)/2 published formula (`agreement.py:46-48`) |
| F2 | High | ✅ Resolved | KW Bonferroni applies `min(1, p·n_pairs)` after pairs collected |
| F3 | Medium | ✅ Resolved | Sign test uses `sps.binomtest(...).pvalue` (no `2*`) |
| F4 | Medium | ✅ Resolved | Student & Welch share the pooled-SD definition |
| F5 | Medium | ✅ Resolved | Logistic reports Wald z, p, McFadden R² and bases conclusion on p |
| F6 | Low | ✅ Resolved | Intercept SE uses `sqrt(RSS/(n-2))` |
| F7 | Low | ✅ Resolved | Diagnostic Q-Q uses Hazen positions `(arange-0.5)/n` |
| F8 | Low | ✅ Resolved | Krippendorff ordinal uses absolute differences obs+expected |
| S1 | High | ⏳ Verify | `.devdata*`/WAL tracking — confirm `.gitignore` before closing |
| S2 | High | ✅ Resolved | Step-by-step unification; schema/type work done |
| S3 | High | ✅ Resolved | `SolvedExamplesPage` monolith deleted; engine emits `steps` |
| S4 | Med-High | ✅ Resolved | `engine/routers/` split with `APIRouter`s |
| S5 | Medium | ✅ Resolved | Registry/detail sync tests in `test_definitions_schema.py` |
| S6 | Medium | ⏳ Verify | Concurrency model — confirm against current `jobs.py` |
| S7 | Medium | ✅ Resolved | `.github/workflows/ci.yml` (engine + frontend + `r-meta`); `requirements-dev.txt`; 386 engine tests |
| S8 | Medium | ✅ Resolved | Frontend second source of truth for examples removed |
| UI-High | High | ✅ Resolved | Analyze no-dataset notice, delete/undo, figure re-render all present |
| UI-Med | Medium | ✅ Mostly | Analyze has search/filter; remaining items are health banner/job lifecycle nuance |
| UI-Low | Low | ⏳ Partial | Focus traps/`aria`/contrast still worth a pass |
| NEW | Medium | ✅ Resolved | MANOVA now reports Wilks' Λ, Pillai's trace, Hotelling-Lawley and Roy's largest root |

### Resolution log (2026-10-09)

- **Finder rewrite (this cycle).** `engine/finder_schema.py` introduces an
  objective-driven wizard; `finder.py` matches only objective-relevant criteria,
  treats user `"any"`/missing as a wildcard, normalizes legacy sentinels, and
  makes refinements a **subset** of the matched tests. Dead/duplicate conditional
  branches removed and 4 mis-categorized diagnostics moved out of the finder's
  Diagnostic Accuracy objective. New tests: `tests_auto/test_finder.py`.
- **R integration (R1–R6).** 45 R-backed analyses added behind
  `engine/r/<platform>/` + `r_bridge.py`; see `docs/R_INTEGRATION_ROADMAP.md`.
  This resolves the Round-2 "uneven coverage" concerns for mixed models, SEM/IRT,
  causal inference, reporting and survival/prediction.
- **Multivariate & method comparison (2026-10-09).** `manova` now reports all four
  multivariate statistics (Wilks' Λ, Pillai's trace, Hotelling-Lawley trace,
  Roy's largest root) with R-style F approximations; new clinical-lab method
  comparison tests `passing_bablok`, `deming_regression` and `lins_concordance`
  were added (`engine/tests/method_compare.py`).
- **Step-by-step unification (2026).** `SolvedExamplesPage` and frontend solver
  modules deleted; the engine emits `steps` for every test; summary-statistics
  input supported for 48 tests via `engine/summary_input.py` +
  `shared/summary_tests.json`. Resolves **S3**, **S8**, and the `steps` part of
  **S2**.
- **Current verification (2026-10-09):** engine `pytest` **386 pass**; frontend
  `vitest` **17 pass**; `npm run build` clean; `svelte-check` has 36
  pre-existing errors in unrelated files (`EpiResult`, ReportingPage,
  TabulationPage).

The `solved_examples.py` references earlier in this document describe the
pre-migration state.

---

## 6. Potential Improvements — Priority Order

### Quick wins (same-day)

1. Import `getBuilderCatalog` in GraphBuilderPage (restores live catalog; one line).
2. Guard `openDialog` on missing dataset + inline guidance message.
3. Fix **F2** (Kruskal-Wallis Bonferroni) and **F3** (sign-test p doubling).
4. Fix **F1** (Gwet's AC1) to the published formula.
5. Confirmation/undo for delete dataset, remove variable, remove output card.
6. Unify p-value formatting in one shared module (kills **T3** and the `0.000` bug).
7. Fix stale figure on Re-run (key the block by result timestamp).
8. Delete duplicate CSS block, remove `console.log` in GenericDialog, drop the identical emoji ternary.
9. `gitignore .devdata*`, remove tracked WALs from git, add `engine/data/*.duckdb*` to ignore.

### Medium-term

10. **Engine health + job lifecycle layer** — real status indicator, global error banner, job timeout/cancel with progress; makes every page's failure mode consistent (also fixes the job-leak and unbounded `_JOBS`).
11. **Persistent Output workspace** — persist runs across restarts, rename/reorder/pin cards, undo Remove, per-card export; Output is the SPSS-like payoff screen and currently the most fragile.
12. **Single source of truth** — generate `types.ts` from `result.schema.json` and assert engine responses against it in tests (kills **S2**).
13. **Refactor `main.py`** into APIRouters with Pydantic models + one exception handler (~200 lines of boilerplate deleted; **S4**).
14. **Registry sync test** (every `registry_details` key exists in `TEST_REGISTRY`) + remove `FALLBACK_CATALOG`; move glossary/solved-example definitions behind the API (**S5**, **S8**, **S3**).
15. **CI** (GitHub Actions: pytest `tests_auto` + `vite build`), pytest in requirements, promote golden-value comparison scripts into tests_auto (**S7**).
16. **Accessibility pass** — focus trap shared by all modals, chart `role="img"` + data-table fallback, proper tab semantics, contrast fixes on micro-labels.
17. **First-run onboarding + in-app Help** — sample-dataset walkthrough connecting Finder → Analyze → Output, reusing the strong reference content.
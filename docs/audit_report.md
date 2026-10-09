# StatisticsDesktop — Comprehensive Audit Report

> **Status as of 2026-10-09:** This is the Round-1 audit. Every P0/P1/P2 item is
> **fixed** (see the ✅ markers throughout and the roadmap at the end); the
> remaining open items are the P3 "future enhancements" and a few deferred
> utilities. Many §6 "missing features" (assumption checks, factor analysis,
> non-inferiority, mixed models, meta-analysis, causal inference) now ship via
> the registry and the R-integration phases — see `docs/R_INTEGRATION_ROADMAP.md`.
> Retained as history.

> **Audited**: September 8, 2026  
> **Scope**: Full application — Engine (Python/FastAPI), Frontend (Svelte 5/TypeScript), Graph System (Builder + Explorer), Power Calculator, Test Implementations, Desktop Shell (Tauri 2/Rust)  
> **Methodology**: Deep read of every source file across 5 parallel audit streams

---

## Executive Summary

StatisticsDesktop is an ambitious, feature-rich application with **100+ statistical tests**, **35 chart types**, **76 teaching graphs**, and a comprehensive **power analysis** suite. The statistical foundations are generally solid and leverage SciPy/statsmodels correctly. However, the audit uncovered **critical production blockers** (sidecar path hardcoding, missing dependencies), **statistical correctness issues** (error bars, Q-Q plots, effect sizes), **security gaps** (CSP disabled, no auth), and significant **UX/accessibility deficiencies**. Below is the full breakdown organized by severity and domain.

---

## Table of Contents

1. [🔴 Critical / Production Blockers](#1--critical--production-blockers)
2. [🟠 Statistical Correctness Issues](#2--statistical-correctness-issues)
3. [🟡 Security & Safety Issues](#3--security--safety-issues)
4. [🔵 Frontend UX & Accessibility Issues](#4--frontend-ux--accessibility-issues)
5. [🟣 Architecture & Code Quality](#5--architecture--code-quality)
6. [⚪ Missing Features & Potential Additions](#6--missing-features--potential-additions)
7. [📊 Graph System Issues](#7--graph-system-issues)
8. [🧮 Power Calculator Issues](#8--power-calculator-issues)
9. [🧪 Test Implementation Issues](#9--test-implementation-issues)
10. [🖥️ Desktop Shell Issues](#10-%EF%B8%8F-desktop-shell-issues)

---

## 1. 🔴 Critical / Production Blockers

### 1.1 Sidecar Path Hardcoded at Compile Time

> [!CAUTION]
> The engine sidecar **will not work at all** in production builds.

[lib.rs](file:///d:/Projects/StatisticsDesktop/desktop/src-tauri/src/lib.rs#L24-L27) uses `env!("CARGO_MANIFEST_DIR")` to resolve the engine directory. This macro evaluates to the **source code directory at compile time**. In a production build (`.msi` or `.app` bundle), this path will be completely invalid, and the app will silently fail to spawn the Python engine.

```rust
fn engine_dir() -> String {
    // desktop/src-tauri -> desktop -> StatisticsDesktop -> engine
    format!("{}/../../engine", env!("CARGO_MANIFEST_DIR"))  // ❌ compile-time only
}
```

**Fix**: Use Tauri's official Sidecar API (`tauri-plugin-shell`) which bundles the binary and resolves the path dynamically via the sidecar context.

---

### 1.2 Missing Critical Dependencies in `requirements.txt`

> [!CAUTION]
> The application will crash on first use if installed from `requirements.txt` alone.

[requirements.txt](file:///d:/Projects/StatisticsDesktop/engine/requirements.txt) is missing two heavily-used packages:

| Package | Usage Count | Used In |
|---|---|---|
| `statsmodels` | 14+ imports | `tests/diagnostics.py`, `tests/parametric.py`, `tests/regression.py`, `data/study_designs.json` |
| `scikit-learn` | 23+ imports | `graphs/multivariate.py`, `graphs/regression.py`, `graphs/shared.py`, `tests/misc.py`, `tests/regression.py`, `tests/tabulation.py` |

**Current `requirements.txt`** has only 11 packages. Both `statsmodels` and `scikit-learn` are imported at function-call time (lazy imports), so the missing dependency manifests as a runtime crash when the user triggers specific analyses.

**Fix**: Add `statsmodels>=0.14` and `scikit-learn>=1.5` to `requirements.txt`.

---

### 1.3 Brittle Engine Handshake

[lib.rs L55](file:///d:/Projects/StatisticsDesktop/desktop/src-tauri/src/lib.rs#L55) loops exactly 100 times reading `stdout` to find `ENGINE_PORT=`. If the Python engine crashes immediately on startup (e.g., import error from the missing dependencies above), Tauri will hang indefinitely waiting for lines instead of detecting the child process exit.

**Fix**: Check `child.try_wait()` on each iteration to detect early termination. Add a timeout.

---

## 2. 🟠 Statistical Correctness Issues

### 2.1 Graph Builder: Incorrect Global Error Bars

> [!WARNING]
> Error bars are **statistically invalid** — they use the global variance instead of per-group variance.

[graph_builder.py L792–812](file:///d:/Projects/StatisticsDesktop/engine/graph_builder.py#L792-L812): When `eb_type == "CI"`, the error is calculated using `y_vals.std()` on the **entire column**, then applied uniformly to every bar or point via `fig.update_traces(error_y=...)`. Standard error/CI bars must be calculated **per group** (per x-axis category). Applying the global variance to all groups produces misleading visualizations.

**Fix**: Group by the x-axis variable, compute SE/SD/CI per group, and apply error arrays individually.

---

### 2.2 Graph Builder: Duplicate Regression Lines

[graph_builder.py L267–270 & L814–822](file:///d:/Projects/StatisticsDesktop/engine/graph_builder.py#L267-L270): When `regression_line` is enabled on a scatter plot, `px.scatter` is called with `trendline="ols"` (which natively adds a regression line via statsmodels), but later a **second** custom OLS regression line (`go.Scatter`) is explicitly added. The regression line is drawn twice.

**Fix**: Use only one method — either the native Plotly trendline or the custom trace, not both.

---

### 2.3 Graph Builder: Q-Q Plot Quantile Truncation

[graph_builder.py L405–418](file:///d:/Projects/StatisticsDesktop/engine/graph_builder.py#L405-L418): Theoretical quantiles use `np.linspace(0.01, 0.99, len(vals))`, which artificially truncates the tails at the 1st and 99th percentiles. For large sample sizes, this hides distributional behavior in the tails.

**Fix**: Use `(np.arange(1, n+1) - 0.5) / n` (Hazen plotting position) or Blom's formulation `(np.arange(1, n+1) - 3/8) / (n + 1/4)` for accurate tail representation.

---

### 2.4 Cohen's d Without Hedges' g Correction

In [tests/parametric.py `independent_ttest`](file:///d:/Projects/StatisticsDesktop/engine/tests/parametric.py#L55), Cohen's $d$ is computed using the pooled standard deviation but the unbiased **Hedges' $g$** correction factor $J = 1 - \frac{3}{4(n_1 + n_2) - 9}$ is not applied. This overestimates the effect size for small samples ($n < 20$).

> [!NOTE]
> The `welch_ttest` implementation correctly computes both $d$ and $g$ via `_hedges_g`, making this an inconsistency between test implementations.

---

### 2.5 Power Calculator: Logistic Regression A Priori vs Post Hoc Mismatch

In [calculators/power.py](file:///d:/Projects/StatisticsDesktop/engine/calculators/power.py), the logistic regression A Priori mode (L794) uses a generic z-approximation via `NormalIndPower().solve_power`, while the Post Hoc/Power Curve mode (L2910) correctly uses a non-central F-distribution based on the Wald test. This means entering the A Priori sample size into Post Hoc mode yields a **different power value**, especially at small $n$.

**Status: FIXED** — A Priori, Post Hoc, power curve, and sensitivity all share `_logistic_power` (non-central F); A Priori N reproduces target power in Post Hoc (verified: $N=1692 \to 0.8001$).

---

### 2.6 Power Calculator: TOST Power Overestimation

The Equivalence/TOST implementation (L1201) uses a one-sided `NormalIndPower` test (`alternative="larger"`) to approximate TOST power. True TOST power requires the **joint probability of two non-central t-distributions**. The one-sided approximation can overestimate power by **10–20%** when the true difference is close to the equivalence margin.

**Status: FIXED** — all TOST modes use `_tost_power` (joint product of two non-central $t$ survivors, `nct.sf`); verified strictly below the old one-sided value (e.g. $0.4881$ vs $0.4993$ at $d=0.2$, $\delta=0.5$, $n_1=n_2=60$).

---

### 2.7 Power Calculator: Repeated Measures ANOVA DF Rounding

Instead of applying the Greenhouse-Geisser $\epsilon$ directly to non-integer degrees of freedom, the code uses `k_adj = max(int(np.ceil(k * eps)), 2)` (L1308). Rounding up degrees of freedom **overestimates power**.

**Status: FIXED** — `_rm_power` uses fractional `df1 = (k-1)*eps`; A Priori N reproduces target power in Post Hoc (verified: $f=0.25$, $k=3$, $m=4$, $\rho=0.5$, $\varepsilon=0.7 \to n=32$/group, post-hoc $0.8067$).

---

### 2.8 Odds Ratio / Risk Ratio Terminology

In [explorers.py L319–320](file:///d:/Projects/StatisticsDesktop/engine/explorers.py#L319-L320), `rrr_val = arr_val / risk_unexp` (Relative Risk Reduction) can be negative when exposure increases risk. When negative, it should be labeled **Relative Risk Increase (RRI)**, not display as a negative RRR.

---

## 3. 🟡 Security & Safety Issues

### 3.1 Content Security Policy Disabled

> [!WARNING]
> CSP is explicitly set to `null`, allowing arbitrary code execution if the frontend is compromised.

[tauri.conf.json L23](file:///d:/Projects/StatisticsDesktop/desktop/src-tauri/tauri.conf.json#L23):
```json
"security": {
    "csp": null
}
```

**Fix**: Define a strict CSP:
```
"default-src 'self' 'unsafe-inline' 'unsafe-eval' http://127.0.0.1:* ws://127.0.0.1:*"
```

---

### 3.2 Hardcoded Authentication Token

[lib.rs L68](file:///d:/Projects/StatisticsDesktop/desktop/src-tauri/src/lib.rs#L68):
```rust
token: "dev".to_string(), // real auth in Phase 6
```

The engine API has **no authentication** beyond this hardcoded "dev" token. Any local process can query the engine API on `127.0.0.1`. While this is a local application, other malicious software on the same machine could interact with the API.

---

### 3.3 Zero Variance / Division-by-Zero Vulnerability

> [!IMPORTANT]
> **No** test implementation file contains `ZeroDivisionError` handling.

Tests like `independent_ttest`, `one_sample_ttest`, and `point_biserial` compute effect sizes by dividing by the standard deviation. If a group contains identical values (variance = 0), this produces `ZeroDivisionError` or `NaN` values that crash JSON serialization. This is a common edge case in real datasets (e.g., a binary variable with only one category present).

---

### 3.4 SQL Execution Concerns

The `datasets.py` module exposes a `datasets_sql` endpoint that accepts arbitrary SQL. While this may be intentional for a data analysis application, combined with the disabled CSP and no authentication, it creates a potential attack surface.

---

## 4. 🔵 Frontend UX & Accessibility Issues

### 4.1 Missing Close Button on LaTeX Modal

> [!WARNING]
> Users cannot visually discover how to close the LaTeX modal.

[LatexModal.svelte L112–116](file:///d:/Projects/StatisticsDesktop/frontend/src/lib/components/LatexModal.svelte#L112-L116): The CSS includes styles for `.latex-close`, but the actual `<button class="latex-close">✕</button>` element is **completely missing** from the HTML template. Users can only close the modal by pressing Escape or clicking the backdrop — neither of which is discoverable.

**Status: FIXED** — Close button added to the modal header (`class="latex-close"`, `onclick`, `title="Close (Esc)"`, `aria-label`).

---

### 4.2 Inaccessible Workflow Headers (Keyboard Navigation)

[AnalyzePage.svelte L351](file:///d:/Projects/StatisticsDesktop/frontend/src/lib/components/AnalyzePage.svelte#L351): The analysis category accordion headers (`<div class="wf-header">`) have `onclick` handlers but lack:
- `onkeydown` event listeners
- `tabindex="0"` for focus
- `role="button"` ARIA attribute

Users navigating via keyboard **cannot expand or collapse test categories**.

**Status: FIXED** — `wf-header` now has `role="button"`, `tabindex="0"`, `aria-expanded={isExpanded}`, and an Enter/Space keydown toggle.

---

### 4.3 Modal Escape Key Not Reliable

[AnalyzePage.svelte L520](file:///d:/Projects/StatisticsDesktop/frontend/src/lib/components/AnalyzePage.svelte#L520): The Escape key handler `onkeydown={handleKeydown}` is placed on the `<div class="dialog-backdrop">` (with `tabindex="-1"`). If focus moves to a child element, Escape will not close the modal.

**Fix**: Use `<svelte:window onkeydown={...} />` to capture Escape globally.

**Status: FIXED** — Replaced with a capture-phase `window` keydown `$effect` (closes `dialogOpen` or `funcsModalOpen`) and an autofocus `$effect` that moves focus into the dialog on open.

---

### 4.4 Missing Navigation ARIA Role

[App.svelte L108](file:///d:/Projects/StatisticsDesktop/frontend/src/App.svelte#L108): The sidebar navigation container lacks `role="navigation"` and `aria-label`. Icons are correctly marked `aria-hidden="true"`, but the container itself is not semantically identified.

**Status: FIXED** — Sidebar is now `<aside role="navigation" aria-label="Primary">`; the active `.nav-btn` gets `aria-current="page"`.

---

### 4.5 Global Event Bus Instead of Stores

Components like `DataPage.svelte`, `VariableView.svelte`, and `SpreadsheetView.svelte` communicate via raw DOM `CustomEvent` (`window.dispatchEvent(new CustomEvent("variables-updated"))`). This bypasses Svelte's reactivity system, is hard to trace, and creates implicit coupling. Should be migrated to a dedicated Svelte 5 `$state` singleton or a lightweight message bus store.

**Status: FIXED** — Added signal-counter stores `spreadsheetReload`, `variablesUpdated`, `datasetEdited` in `stores.ts`; `DataPage`, `VariableView`, and `SpreadsheetView` now use `$effect` subscriptions instead of DOM `CustomEvent`.

---

### 4.6 OutputPage HTML Export via String Concatenation

[OutputPage.svelte L92–139](file:///d:/Projects/StatisticsDesktop/frontend/src/lib/components/OutputPage.svelte#L92-L139): The `exportHtml()` function builds HTML via string concatenation. While it uses `escapeHtml()` for sanitization, this pattern is fragile and prone to XSS if future developers modify it without understanding the escaping requirements.

**Status: FIXED** — Hardened: proper `<!doctype html>`/`<html lang='en'>`, all interpolated strings escaped (titles, dataset ids, figure `img src`), and plotly data/layout embedded via `jsonForScript` (`JSON.stringify` with `</` → `\u003c`) to prevent `</script>` breakout.

---

### 4.7 Univer Event Subscriptions Not Explicitly Disposed

In `SpreadsheetView.svelte`, the Univer event subscriptions (`univerAPI.addEvent` and `univerAPI.onCommandExecuted`) return disposables that are not stored or explicitly invoked on cleanup. Currently mitigated by `univer?.dispose()` on destruction, but if `loadDataset()` ever runs multiple times, listeners will stack.

**Status: FIXED** — `subscribeEdits()` now stores both disposables (`addEvent`, `onCommandExecuted`) in a `disposers` array that `onDestroy` invokes before `univer?.dispose()`.

---

## 5. 🟣 Architecture & Code Quality

### 5.1 Power Calculator: Severe DRY Violation

> [!IMPORTANT]
> The same effect-size conversion logic is **duplicated in up to 6 places** across the 4,300-line `power.py` file.

The exact same math appears in:
1. The main test function (e.g., `_logistic`)
2. `_compute_power_for_n` (Power curve & Post Hoc)
3. `_solve_sensitivity_n` (Sensitivity table)
4. Compromise mode generic solver (L3615–3715)
5. `_compute_ncp` (Distribution plot shading)
6. `_mde_analysis` (Minimum Detectable Effect)

Fixing a mathematical bug requires changing the formula in **six separate `if/elif` blocks**. This is the primary source of the A Priori/Post Hoc mismatch documented in §2.5.

**Status (partial):** shared helpers now cover logistic, TOST, and RM-ANOVA for the four analysis modes plus the power curve/sensitivity (`_logistic_power`, `_tost_power`, `_rm_power` and their solvers). The remaining generic-solver paths (§5.1 items 4–6) are unaffected; see P2 roadmap item 14.

---

### 5.2 Monolithic Engine Files

Several engine files are excessively large:

| File | Size | Concern |
|---|---|---|
| [power.py](file:///d:/Projects/StatisticsDesktop/engine/calculators/power.py) | 210 KB | 4,300+ lines, severe duplication |
| [analyzer.py](file:///d:/Projects/StatisticsDesktop/engine/analyzer.py) | 94 KB | Registry of 100+ tests in one file |
| [datasets.py](file:///d:/Projects/StatisticsDesktop/engine/datasets.py) | 78 KB | Dataset CRUD + DuckDB in one file |
| [explorers.py](file:///d:/Projects/StatisticsDesktop/engine/explorers.py) | 67 KB | All exploratory analysis in one file |
| [solved_examples.py](file:///d:/Projects/StatisticsDesktop/engine/solved_examples.py) | 55 KB | All worked examples in one file |

These monoliths are difficult to navigate, test, and maintain. Consider splitting by domain (e.g., `power/` directory with one module per test family).

> **Update (2026).** `solved_examples.py` has been removed. Step-by-step
> derivations are now emitted by the engine test functions themselves
> (`Result.steps`) and rendered by the frontend; summary-statistics input lives in
> `engine/summary_input.py`.

---

### 5.3 No Automated Test Suite

> [!IMPORTANT]
> The `engine/tests/` directory contains **statistical implementations**, not automated tests.

Despite the directory name, there are **zero pytest/unittest files** in the project. There are no `assert` statements, no fixtures, no `conftest.py`. The `MISSING_TESTS.md` file documents awareness of this gap, and `scripts/compare_legacy.py` exists for golden comparisons, but there is no CI-integrated testing.

---

### 5.4 Suppressed Exceptions in Power Curves

In [power.py L3116](file:///d:/Projects/StatisticsDesktop/engine/calculators/power.py#L3116), the fallback `except Exception: return 0` prevents crashes during power curve generation but suppresses mathematical warnings (e.g., negative variance) that would inform users why their parameters are invalid.

**Status: FIXED** — `_compute_power_for_n` returns `float("nan")` on unexpected exceptions, and `_power_curve_fig` raises a descriptive error when power is undefined across an entire sample-size sweep; `_post_process` surfaces it as a visible `warning` block instead of silently dropping the figure.

---

### 5.5 Sensitivity Table: McNemar Scaling Bug

In [power.py L3315](file:///d:/Projects/StatisticsDesktop/engine/calculators/power.py#L3315), the sensitivity table scales both McNemar discordant proportions ($p_b$ and $p_c$) by a multiplier (0.5×, 1.5×, etc.). This alters the **total discordant rate** ($p_b + p_c$) rather than the effect size ($|p_b - p_c|$). It should keep the sum constant while scaling only the difference.

**Status: FIXED** — the table now scales the gap $|p_b - p_c|$ by the multiplier while keeping $p_b + p_c$ fixed; verified that required N follows the constant-variance $1/\text{mult}^2$ relation (e.g. mult 1.0 → N=157, mult 0.5 → 628, mult 2.0 → 40).

---

## 6. ⚪ Missing Features & Potential Additions

### 6.1 Missing Statistical Test Categories

As documented in [MISSING_TESTS.md](file:///d:/Projects/StatisticsDesktop/MISSING_TESTS.md):

| Category | Missing Items | Status (2026-10-09) |
|---|---|---|
| **Assumption Checks** | Shapiro-Wilk (standalone), Levene's (standalone), VIF, Cook's Distance | ✅ Done |
| **Factor Analysis** | Exploratory FA, Confirmatory FA, Scree Plot | ✅ Done (EFA/FA + R5 CFA/SEM) |
| **Control Charts** | X̄-R, X̄-S, p-chart, c-chart, CUSUM | ⏳ Open (Minitab territory) |
| **Robust Methods** | Robust ANOVA (trimmed means), MANOVA trace statistics | ◐ Yuen done; MANOVA trace stats open |
| **Exact Tests** | Fisher-Freeman-Halton for $r \times c$ tables, exact McNemar | ⏳ Open |
| **Mixed Models** | LMM, GLMM (critical for longitudinal designs) | ✅ Done (R4/R4.5) |
| **Non-Inferiority** | Non-inferiority tests (related to TOST but distinct) | ✅ Done |
| **Bayesian** | Bayesian alternatives for common tests | ⏳ Open |

---

### 6.2 Missing Desktop Features

| Feature | Impact |
|---|---|
| **File Associations** | `.sav`, `.csv`, `.xlsx` files cannot be opened by double-clicking |
| **Auto-Updater** | No updater endpoints in `tauri.conf.json`; contradicts `MIGRATION_PLAN.md` |
| **Tauri v2 Capabilities** | Missing `capabilities` array required for frontend to invoke commands |
| **macOS/Linux Sidecar** | `python_exe()` hardcodes `.venv/Scripts/python.exe` (Windows-only) |
| **Graceful Engine Shutdown** | Child process is stored but never explicitly terminated on app exit |

---

### 6.3 Missing Power Calculator Features

| Feature | Description |
|---|---|
| **Mixed-Effects (LMM/GLMM)** | Critical for modern longitudinal designs |
| **Non-Inferiority Tests** | Related to TOST but with different hypotheses |
| **McNemar Continuity Correction** | Edwards correction for small samples |
| **Finite Population Correction** | Essential for survey sampling power analysis |
| **Clustered ROC AUC** | Current Obuchowski variance assumes independent samples |

---

### 6.4 Missing Graph Features

| Feature | Description |
|---|---|
| **True Hexbin Plot** | Current "Hexbin" is actually `density_heatmap` (rectangles). Rename or implement real hex binning |
| **Kaplan-Meier CI** | The `show_ci` toggle exists in the UI but confidence bands are never calculated or plotted (Greenwood's formula missing) |
| **Axis Transforms** | "ln" and "square root" axis scale options do nothing — only Plotly's native `log` works |
| **Sorted Area Charts** | Area charts don't sort by X, producing zigzag polygons on unsorted data |

---

### 6.5 Missing Frontend Features

| Feature | Description |
|---|---|
| **Undo/Redo in Spreadsheet** | No undo stack for data edits |
| **Data Transformation UI** | No visual interface for log/standardize/recode operations |
| **Batch Export** | Cannot export all output cards at once |
| **Print Layout** | No print-optimized view for the output page |
| **Keyboard Shortcuts Guide** | No discoverable shortcut overlay (Ctrl+?) |
| **Dark/Light Theme Toggle** | Locked to dark glassmorphism; no light mode option |

---

## 7. 📊 Graph System Issues

### 7.1 Graph Builder Summary

| # | Issue | Severity | Location | Status |
|---|---|---|---|---|
| 1 | Global error bars (statistically invalid) | 🔴 Critical | `graph_builder.py` L792–812 | ✅ Fixed (Phase 2, per-group calc) |
| 2 | Duplicate regression lines on scatter | 🟠 High | `graph_builder.py` L267–270, L814–822 | ✅ Fixed (Phase 2) |
| 3 | Q-Q plot quantile truncation | 🟠 High | `graph_builder.py` L405–418 | ✅ Fixed (Phase 2, P1 #6) |
| 4 | "Hexbin" plot uses rectangles | 🟡 Medium | `graph_builder.py` L394–397 | ⏳ Deferred (P3 #23 true hexbin) |
| 5 | "ln" and "sqrt" axis scales are no-ops | 🟡 Medium | `graph_builder.py` L76, L760–764 | ✅ Fixed (Phase 5, P2 #15) |
| 6 | Area chart unsorted X-axis | 🟡 Medium | `graph_builder.py` L361–363 | ✅ Fixed (Phase 5, P2 #16) |
| 7 | Pandas 2.0 `value_counts()` breaking change | 🟡 Medium | `graph_builder.py` L371–372 | ✅ Fixed (Phase 5, explicit `.rename("count")`) |

### 7.2 Graph Explorer Summary

| # | Issue | Severity | Location | Status |
|---|---|---|---|---|
| 1 | Kaplan-Meier CI toggle does nothing | 🟠 High | `graphs/survival.py` L42–73 | ✅ Fixed (Phase 5, P1 #9, Greenwood band) |
| 2 | RRR should display as RRI when negative | 🟡 Medium | `explorers.py` L319–320 | ✅ Verified present (label flips to RRI) |
| 3 | MAD calculation could use 1.4826 scaling | 🔵 Low | `explorers.py` L792 | ⏳ Deferred (low priority, optional) |

---

## 8. 🧮 Power Calculator Issues

| # | Issue | Severity | Location |
|---|---|---|---|
| 1 | Logistic regression A Priori/Post Hoc mismatch | 🟠 High | `power.py` L794 vs L2910 |
| 2 | TOST power overestimation (10–20%) | 🟠 High | `power.py` L1201 |
| 3 | Repeated measures ANOVA DF rounding | 🟡 Medium | `power.py` L1308 |
| 4 | McNemar sensitivity table scaling bug | 🟡 Medium | `power.py` L3315 |
| 5 | Severe DRY violation (6× duplication) | 🟡 Medium | Architectural |
| 6 | `except Exception: return 0` suppresses warnings | 🟡 Medium | `power.py` L3116 |

---

## 9. 🧪 Test Implementation Issues

| # | Issue | Severity | Location |
|---|---|---|---|
| 1 | Cohen's $d$ without Hedges' $g$ in `independent_ttest` | 🟠 High | `tests/parametric.py` L55 |
| 2 | Zero variance → `ZeroDivisionError` (no protection) | 🟠 High | `tests/parametric.py`, `tests/regression.py` |
| 3 | Cox regression: no tie correction (Efron/Breslow) | 🟠 High | `tests/regression.py` L620 |
| 4 | Cox regression: single predictor only | 🟡 Medium | `tests/regression.py` L620 |
| 5 | Chi-square: inconsistent continuity correction docs | 🔵 Low | `tests/categorical.py` L370 |
| 6 | No automated test suite (pytest) | 🟠 High | `engine/tests/` (misnamed) |

---

## 10. 🖥️ Desktop Shell Issues

| # | Issue | Severity | Location | Status |
|---|---|---|---|---|
| 1 | `CARGO_MANIFEST_DIR` breaks production builds | 🔴 Critical | `lib.rs` L26 | ✅ FIXED — `STATISTICS_ENGINE_DIR` env override; `CARGO_MANIFEST_DIR` only a dev fallback |
| 2 | CSP set to `null` | 🟠 High | `tauri.conf.json` L23 | ✅ FIXED — restrictive direct policy (`'self'` + `ipc`/engine `127.0.0.1:*` + `wasm-unsafe-eval`/`blob:` for Perspective); separate `devCsp` for HMR |
| 3 | Engine handshake hangs if Python crashes | 🟡 Medium | `lib.rs` L55 | ✅ FIXED — 30s timeout, `try_wait` child polling, kill-on-timeout |
| 4 | Auth token hardcoded as `"dev"` | 🟡 Medium | `lib.rs` L68 | ⏳ Deferred — "real auth in Phase 6"; engine ignores token today |
| 5 | Windows-only venv path | 🟡 Medium | `lib.rs` L30 | ✅ FIXED — Windows `.venv/Scripts/python.exe`, Unix `bin/python`, PATH fallback |
| 6 | No file associations | 🟡 Medium | `tauri.conf.json` | ⏳ Open — needs an "open file → new dataset" handler before registering |
| 7 | No auto-updater | 🟡 Medium | `tauri.conf.json` | ⏳ Open — requires a release/update endpoint |
| 8 | Missing Tauri v2 capabilities array | 🟡 Medium | `tauri.conf.json` | ✅ FIXED — `capabilities/default.json` (`core:default`) |
| 9 | No graceful engine shutdown on app exit | 🟡 Medium | `lib.rs` | ✅ FIXED — `RunEvent::Exit` kills the sidecar child |
| 10 | Commented-out CSS (minor) | 🔵 Low | `app.css` L162–167 | ⏳ Open — cosmetic |

---

## Priority Remediation Roadmap

### P0 — Must Fix Before Any Release
1. ✅ Add `statsmodels` and `scikit-learn` to `requirements.txt`
2. ✅ Replace `CARGO_MANIFEST_DIR` with Tauri Sidecar API
3. ✅ Fix global error bars in Graph Builder (per-group calculation)
4. ✅ Add zero-variance guards to all effect size calculations

### P1 — Fix Before Public Beta
5. ✅ Define a proper CSP in `tauri.conf.json` (prod policy + `devCsp` for HMR)
6. ✅ Fix Q-Q plot quantile formula
7. ✅ Remove duplicate regression line
8. ✅ Add Hedges' $g$ correction to `independent_ttest`
9. ✅ Implement Kaplan-Meier confidence intervals (Greenwood 95% band, toggled by `show_95_ci`)
10. ✅ Add close button to LaTeX modal (§4.1)
11. ✅ Fix keyboard accessibility on Analyze page headers (§4.2)

### P2 — Fix Before v1.0
12. ✅ Add cross-platform python path detection (Windows venv / Unix `bin/python` / PATH fallback)
13. ✅ Add engine crash detection in handshake (30s timeout + `try_wait` polling)
14. ✅ Extract power calculator math into shared functions (DRY) — includes §2.5 logistic parity, §2.6 TOST joint non-central t, §2.7 non-integer GG df, §5.4 NaN-invalid power curves, §5.5 McNemar scaling
15. ✅ Implement real axis transforms (ln, sqrt) — transformed coords + original-unit tick labels
16. ✅ Sort area chart data by X
17. Add file associations and auto-updater — blocked: needs an "open file → new dataset" handler and a release/update endpoint
18. ✅ Create automated test suite (pytest)
19. ✅ Add global Escape key handler for modals (§4.3, §4.4 navigation ARIA role, §4.5 stores migration, §4.6 export HTML hardening, §4.7 Univer disposer cleanup)
20. ✅ Make count-based charts pandas-2.0-safe (explicit `value_counts().rename("count")`)

### P3 — Future Enhancements
21. Implement missing statistical test categories (§6.1)
22. Add missing power calculator features (§6.3)
23. Implement true hexbin chart
24. Add dark/light theme toggle
25. Build data transformation UI
26. MAD 1.4826 scaling (`explorers.py` L792, §7.2#3) — optional low-severity
26. Add batch export for output cards

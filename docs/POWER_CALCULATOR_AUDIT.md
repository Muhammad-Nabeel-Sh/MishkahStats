# Power & Sample Size Calculator — Complete Audit and Upgrade Plan

**Audit date:** 14 November 2026 (upgrade completed 16 November 2026)  
**Status:** **Phases 0, 1, and 2 implemented.** Remaining approximation cautions are shown per calculator in the UI and in each result.  
**Scope:** `engine/calculators/power.py`, `engine/calculators/power_core.py`, `engine/routers/calculators.py`, `frontend/src/lib/components/CalculatorPage.svelte`, the calculator `SPEC`/API contract, tests, and documentation.  
**Supersedes:** `engine/calculators/POWER_AUDIT.md` (dated 2026-08-29). The older audit predates the shared-kernel rewrite, the TOST correction, the exact-two-proportion option, and the full mode support.

**Verdict: 🟡 Amber — usable with explicit validation status and independent verification.**  
All 34 calculators run in every advertised mode. Core kernels, exact TOST/Fisher/binomial paths, MDE, curves, sensitivity tables, heatmaps, and Compromise mode now share the same numerical layer. Eight calculators still use documented approximations and are labelled **Approximate** in the UI; validated calculators carry a **Validated** badge. Do not treat approximate results as confirmatory without an independent check.

---

**Contents**

- [0. Executive summary](#0-executive-summary)
- [1. How the module works today](#1-how-the-module-works-today)
- [2. Audit method and evidence](#2-audit-method-and-evidence)
- [3. Findings](#3-findings)
  - [3.1 P0: wrong results, crashes, or unusable modes](#31-p0-wrong-results-crashes-or-unusable-modes)
  - [3.2 P1: high-severity functional and quality gaps](#32-p1-high-severity-functional-and-quality-gaps)
  - [3.3 Per-calculator audit](#33-per-calculator-audit)
  - [3.4 Code quality and maintainability](#34-code-quality-and-maintainability)
  - [3.5 UI/UX/API findings](#35-uiuxapi-findings)
- [4. Upgrade plan](#4-upgrade-plan)
  - [4.1 Design principles](#41-design-principles)
  - [4.2 Target architecture](#42-target-architecture)
  - [4.3 Spec and result contract changes](#43-spec-and-result-contract-changes)
  - [4.4 Phased roadmap](#44-phased-roadmap)
  - [4.5 Work breakdown by test family](#45-work-breakdown-by-test-family)
  - [4.6 Test strategy](#46-test-strategy)
  - [4.7 Migration and compatibility](#47-migration-and-compatibility)
  - [4.8 Risks and mitigations](#48-risks-and-mitigations)
  - [4.9 Success metrics](#49-success-metrics)
- [5. Appendices](#5-appendices)

---

## 0. Executive summary

### 0.1 What was tested

- Static review of every calculator definition, compute function, solver, plot builder, and post-processing block.
- Dynamic execution of all 34 calculators across all five advertised modes, where possible, with default parameters and with edge cases.
- A Priori → Post Hoc round-trips (take the recommended N, feed it back as the sample size, compare achieved power with the target).
- Cross-checks against the bundled R 4.6.1 packages (WebPower, TOSTER, exact2x2) and against statsmodels 0.14.6 / SciPy 1.18.1.
- Runtime and stress testing (large N, small effects, simulation).
- Review of the Svelte form, the API, the result contract, CI, and all calculator tests (there are none).

### 0.2 Headline findings

1. **The module confuses total N with per-group n.** One-way ANOVA asks for 474 subjects where 157 are required; Kruskal–Wallis asks for 495 where about 165 are required; two-way ANOVA asks for 948 where about 157 are required for a main effect; RM-ANOVA and Friedman have the same class of error. This is the single biggest source of wrong sample sizes.
2. **Two-sample Post Hoc power uses total N as group-1 n.** At the module's own recommended N = 128 for a two-sample t-test, Post Hoc reports 97.9% power instead of 80%; the summary simultaneously shows n₁ = n₂ = 64. Two-proportion behaves identically.
3. **One-sample proportion is calculated with the two-sample formula.** The module recommends 170 subjects where 85 are required; at the correct n = 85 it reports 51% power instead of about 79%.
4. **Multiple regression uses R² as if it were f².** It recommends 114 subjects instead of about 102 and its power curve disagrees with its A Priori result (84.8% at the reported N).
5. **The exact binomial test inverts power.** It recommends N = 3 for p₀ = 0.5 vs p₁ = 0.65; the exact answer is 74. Its Post Hoc power is 1.0 because the code computes the acceptance region, not the rejection region.
6. **Mann–Whitney has three mutually inconsistent kernels.** A Priori uses `√12·(P−0.5)` with an ARE divisor; the power curve uses `√3·(P−0.5)` without ARE; the sensitivity table uses `√3` with ARE. At the recommended 68/group the power curve shows 32.8% and the sensitivity table says 542/group.
7. **Most non-A Priori modes are not implemented for half the catalogue.** 17 of the 34 types do not expose an `n_total` parameter, so Post Hoc, Sensitivity, and Criterion receive no N and return N = 0 / power = 0. The UI nevertheless offers all five modes because it ignores each type's declared `modes`.
8. **Seven statsmodels-based tests never display the solved value.** For one-sample/paired/two-sample t, one/two-proportion, ANOVA, and chi-square, the Sensitivity summary repeats the input effect size and the Criterion summary repeats the input alpha. One-sample and two-sample Criterion can also fail outright (`statsmodels` evaluates power as NaN at α = 1e-8).
9. **Five recently added calculators are incomplete.** Non-inferiority displays the input-derived 25/group instead of the computed 50/group and claims 80% power; mixed ANOVA and polynomial regression display the user's input N while computing power at the solved N; parametric survival and permutation test use the input N (50/100) for their side sections instead of the solved N.
10. **The interpretation guide can say "Power is adequate (≥ 80%)" when achieved power is 14–42%.** It only recognises a table row named exactly `Power`, while five calculators use `Power (1−β)`.
11. **Power curves are flat zero for one-sample t, paired t, and Friedman** because `_compute_power_for_n` computes a value and then falls through to `return 0`.
12. **Distribution plots are fabricated for 20 rendered types.** `_compute_ncp` returns a hard-coded `2.5` for 21 types (ANOVA, regression, chi-square, RM-ANOVA, two-way ANOVA, ROC, kappa, cluster RCT, precision, pilot, Wilcoxon, Kruskal, Friedman, MANOVA, simulation, non-inferiority, mixed ANOVA, polynomial, parametric survival, and permutation). Simulation skips the plot; the other 20 render it as if it were a real null/alternative distribution.
13. **The MDE block is broadly wrong.** It uses the user's input N rather than the solved N and maps many effects onto the wrong scale (e.g. "minimum detectable Pr(X>Y) = 0.3962", which is below 0.5 and impossible; "minimum detectable AUC = 0.3962").
14. **Kappa's default is degenerate.** With the default null κ = 0 the variance term is zero; A Priori returns an arbitrary floor of 30 and Post Hoc returns power 0.
15. **Performance is a user-facing defect.** The default logistic A Priori calculation takes ≈9 s; solving for OR = 1.1 takes ≈58 s in one call, and the sensitivity table/heatmap call that solver 22 more times. The log-rank/TOST solvers are linear scans; the power-curve grid can grow to millions of points.

### 0.3 What works

- Simple A Priori sample size for one-sample t, paired t, two-sample t, two-proportion, correlation, chi-square GOF, log-rank, and Cox (with the usual normal approximations).
- The exact-binomial *engine* would be a strength if the rejection region were computed correctly.
- The simulation A Priori/Post Hoc path is reasonable and produces confidence intervals.
- The typed block output, formula hero, and Plotly figures are a good foundation.
- The registry/self-registration pattern and the generic calculator API are sound.
- The R bundle already contains WebPower, TOSTER, exact2x2, pROC, rpact, gsDesign, pmsampsize, swdpwr, and simr — enough to build a strong reference suite.

### 0.4 Recommended decision

- **Immediately:** add a visible "Beta — sample sizes must be independently verified" banner to the calculator, and fix the P0 defects in §3.1 before the next release.
- **Then:** execute the phased upgrade in §4. The minimum credible target is a single, shared power kernel per test, a mandatory reference test for every calculator, and a UI that only shows supported modes and parameters.

### 0.5 Phase 0 status (implemented)

Phase 0 was implemented on 14 November 2026. The following changes are in the working tree:

- Added a visible verification banner to `CalculatorPage.svelte` (later replaced by per-calculator Validated / Approximate badges).
- Fixed the missing `return` for one-sample t, paired t, and Friedman power curves.
- Fixed two-sample t/proportion Post Hoc to use `n₁ = N/(1+ratio)`.
- Replaced the one-sample-proportion kernel (now 85, not 170).
- Fixed total-N semantics for one-way ANOVA (159 balanced), Kruskal–Wallis (165), and two-way ANOVA (162 for the default main effect; 948 → 162).
- Converted regression to f² in A Priori, Post Hoc, Sensitivity, Criterion, and auxiliary paths (103, not 114).
- Replaced the inverted exact-binomial power with the rejection-region calculation (74, not 3).
- Unified Mann–Whitney on `d = √12(P−0.5)` with the ARE applied consistently (136 total; curve/sensitivity agree).
- Fixed log-rank sensitivity/heatmap to include the allocation factor and event fraction (382, not 96).
- Fixed TOST `n₂` allocation; Sensitivity no longer crashes and Criterion no longer silently returns 0.05.
- Rebuilt non-inferiority around a correct primary result (100 total; 50/group; actual Post Hoc power at 50 total is ≈55%).
- Rebuilt mixed ANOVA and polynomial regression so the displayed N is the solved N (156 and 128) and the displayed power is the achieved power.
- Rebuilt parametric survival and permutation results so side sections use the solved N (494 and 126) and the table exposes a real `Power` row.
- Fixed the interpretation guide to read `Power (1−β)` and to special-case precision (no power claim).
- Guarded kappa against null κ = 0; default null κ is now 0.2 and the arbitrary 30-subject floor was removed (default N = 6 under the current approximation).
- Hid unsupported modes per type; Compromise was temporarily disabled in Phase 0 and is now implemented. Added the missing `n_total` input to every non-precision/non-simulation calculator.
- Added `engine/tests_auto/test_power_calculators.py` (25 tests): reference A Priori values, Post Hoc round-trips, curve/aux consistency, interpretation, precision, kappa, TOST, non-inferiority, mixed/polynomial/parametric/permutation, unsupported-mode handling, and performance guards.
- Capped the power-curve grid at 80 log-spaced points and replaced the logistic/TOST linear scans with binary search (logistic OR = 1.1 solve: 57.7 s → 0.007 s; full default logistic: 9.2 s → 1.1 s).
- Temporarily disabled the MDE block and fake distribution plots in Phase 0; both were rebuilt in Phase 2 on the shared kernels and actual sampling families.

**Verification:** the new 25-test calculator suite passes; the full engine suite passes on the bundled R runtime; `npm test` (63 tests) and `npm run build` pass. `svelte-check` still reports pre-existing unrelated type/a11y issues in other components (not `CalculatorPage.svelte`).

Phase 0 exit criteria are met: all 34 calculators run without unhandled exceptions in their advertised modes, unsupported modes are hidden, the P0 hotfixes are covered by tests, and the beta banner has been replaced by per-calculator validation badges. The remaining approximation cautions are listed at the end of §0.7.

### 0.6 Phase 1 status (implemented)

Phase 1 is complete for the shared numerical layer and the core catalogue:

- Added `engine/calculators/power_core.py` with:
  - `Sample` and `PowerResult` dataclasses;
  - generic bracketing/Brent solvers (`solve_n`, `solve_effect`, `solve_alpha`);
  - exact noncentral-t kernels for one-sample/paired/two-sample tests;
  - one- and two-sample proportion kernels;
  - noncentral-F kernels for ANOVA and regression;
  - Fisher-z correlation, log-rank and Cox event kernels;
  - validation helpers.
- Refactored `one_mean`, `paired`, `two_means`, `one_prop`, `two_prop`, `anova`, `correlation`, `regression`, `logrank`, and `cox` to use the shared kernels for A Priori, Post Hoc, Sensitivity, and Criterion. The previous statsmodels/linear-scan paths for these calculators are no longer the source of truth.
- Added core kernels for chi-square GOF, Mann–Whitney, McNemar, logistic regression, kappa, ROC/AUC, MANOVA (all four statistics), cluster RCTs, non-inferiority, mixed ANOVA, polynomial regression, parametric survival, permutation tests, and precision. `_compute_power_for_n` and `_solve_sensitivity_n` now call these kernels for their respective calculators.
- Refactored chi-square, Mann–Whitney, McNemar, and Fisher compute functions to the core kernels; logistic now uses core through its wrappers. Fisher has an **Exact (two-sided)** option that enumerates all 2×2 tables and matches `exact2x2::ss2x2` (default p₁ = 0.5, p₂ = 0.3 → 102/group, total 204).
- Refactored the one-sample-proportion calculator to offer **Normal approximation** and **Exact binomial**; the exact default p₀ = 0.5, p₁ = 0.65 gives 74. The two-proportion calculator now offers **Exact (Fisher)** as well as the normal approximation.
- **TOST now uses the exact two-one-sided-test kernel** in `power_core`: Gauss-Legendre quadrature for df ≤ 500 and the normal limit above that. It matches TOSTER at the default (70/group, total 140) and passes the small-margin performance test.
- Every calculator result now carries a structured `meta` object (`test_id`, `mode`, `sample`, `effect`, `effect_scale`, `alpha`, `achieved_power`, `status`, `warnings`, `assumptions`). A central parameter-aware builder fills effect/scale/sample detail for the remaining presentation-only compute functions.
- Every supported mode now has a working primary path: A Priori, Post Hoc, Sensitivity, Criterion, and Compromise for all power calculators; precision/pilot/simulation keep their restricted mode sets.
- Added `engine/tests_auto/power_reference_values.json` with 22 reference cases and sources (WebPower, TOSTER, exact2x2, pROC, exact enumeration, noncentral-F derivations), regenerated reproducibly by `scripts/generate_power_reference.R`.
- Expanded the calculator test suite to **55 tests**, including core-kernel golden values, A Priori→Post Hoc round-trips for every power calculator, shared-meta checks, curve/sensitivity kernel consistency, monotonicity, reference fixtures, exact-option behaviour, unsupported-mode handling, TOST/F/χ² distribution plots, exact-Fisher sensitivity/MDE/auxiliary plots, Compromise, validation badges, per-mode solved-parameter mapping, simulation reproducibility, base-rate conversions, typed observed-effect extraction, precision FPC/DEFF curves, and performance guards.
- Targeted API/result-contract/registry/DOE/Trial-Design suites pass.

The reference fixture is generated by `scripts/generate_power_reference.R`; CI reruns it against the locked R library and fails if the committed JSON drifts.

Approximate calculators remain explicitly flagged: RM-ANOVA, Friedman, kappa, MANOVA, logistic regression, cluster RCT, and the asymptotic Fisher option. Fisher is marked **Mixed** because the exact two-sided option is validated. ROC/AUC has moved to the pROC/Obuchowski variance and is validated against `pROC::power.roc.test`.

---

### 0.7 Phase 2 status (implemented)

Phase 2 auxiliary work is implemented:

- **MDE is re-enabled** as the exact inverse of each calculator's power kernel at the reported N. It now reports the correct scale and label (Cohen's d/f, risk difference, R², r, OR, HR, AUC, κ, Pr(X>Y), margin, f², etc.) instead of the old generic z approximation.
- MDE is omitted for precision, pilot and simulation calculators, where no inferential effect size applies.
- **Power curves** are available for every applicable calculator; precision/pilot/simulation intentionally omit them.
- **Sensitivity tables** and **what-if heatmaps** are available for all applicable calculators; the "current" row/cell equals the A Priori N. Exact Fisher has a reduced-grid exact power curve and exact what-if heatmap plus a fixed-N sensitivity table. Exact two-proportion keeps the fixed-N exact table and omits its curve/heatmap because enumeration at N≈366 is too expensive.
- All auxiliary paths use the structured `meta`/core kernels first; the table-derived fallback is used only for presentation metadata.
- Distribution plots use the actual sampling family where available: exact t distributions for t tests, central/noncentral F for ANOVA, regression, two-way, mixed, polynomial, MANOVA, Kruskal and Friedman, central/noncentral χ² for chi-square GOF, z where appropriate, and a two-panel lower/upper one-sided t view for TOST. The fabricated NCP is gone; tests without a known sampling distribution omit the plot.
- Dropout-adjusted N is rounded to feasible design multiples: group counts for ANOVA/Kruskal/RM/MANOVA/mixed designs, cells for two-way ANOVA, and cluster-size multiples for cluster RCTs (the cluster count row is updated too). Power curves/sensitivity use statistical N; MDE, what-if heatmaps, and budget use recruitment N after dropout, with an explicit note.
- Multiple-testing corrections include **Šidák**, label Holm as the conservative worst-case threshold, label BH as a mid-rank approximation, and omit the correction controls for precision/pilot/simulation.
- **Compromise mode is implemented** for all power calculators: it solves α from each test's own power kernel so that β/α equals the requested cost ratio. The UI exposes N and the cost ratio and hides α.
- **Simulation fixes:** distribution controls are shown for all t/Mann–Whitney tests, the uniform option is correctly labelled light-tailed, the two-proportion path uses a pooled two-proportion z-test, the seed is an input and is reported, and the A Priori confirmation run warns if Monte Carlo noise leaves it below target. The UI aborts superseded requests and exposes a Cancel button while computing.
- Auxiliary failures no longer disappear silently: distribution, sensitivity, allocation, MDE, budget, interpretation, protocol, and reference failures append visible warning blocks.
- Exact Fisher now has a real exact power curve and exact what-if heatmap (reduced grid), in addition to the fixed-N sensitivity table and exact Sensitivity/MDE/Criterion bisection paths.
- The R/closed-form reference fixture is regenerated by `scripts/generate_power_reference.R`; CI reruns it against the locked R library and verifies that the committed JSON is unchanged.
- Current calculator test count: **55**.

Phases 0-2 are complete. Remaining caveats are explicit rather than hidden: the seven approximate calculators listed in §0.6 stay labelled **Approximate**, exact two-proportion omits its curve/heatmap for performance, and every result still advises independent verification before protocol or clinical use. The old global **Beta** badge is gone; validation status is now per calculator.

### 0.8 Phase 3 status (implemented)

Phase 3 UI/API work is implemented:

- Per-test/per-mode `solve_for` mapping hides the actual solved parameter (e.g. `hr` for log-rank/COX sensitivity, `auc`, `kappa`, `p2`, `half_width`, and the selected two-way ANOVA focus).
- Inline field validation checks numeric bounds and incompatible pairs (proportions, kappa/null kappa, AUC/null AUC, equivalence margin/expected difference), with `role="alert"` errors and `aria-invalid` inputs.
- Auto-run is debounced by 350 ms; superseded requests are aborted, and heavy calculations expose a Cancel button.
- Results have a sticky live summary (N, power, α, status), plus Copy protocol, Summary CSV, All CSV, and Print/PDF actions.
- **Saved scenarios** are stored in the browser, can be reloaded, removed, and compared against the current result.
- **Send to Reporting** adds all result tables to the report workspace; **Send to Output** writes a `RunEntry` to the Output log.
- **Use observed effect** offers a typed dataset path (`POST /api/calculators/observed-effect`) that computes two-group Cohen's d with a confidence interval from a chosen outcome and grouping variable, plus a fallback scan of recent analyses for other effect measures.
- The effect-size converter now covers base-rate-aware risk difference, odds ratio, and risk ratio conversions in both directions.
- Keyboard and ARIA support includes native controls, alert/live regions, labelled inputs, and a print layout for PDF output.

Phase 3 is complete. Optional future polish: a richer report-template PDF (the current PDF path uses browser print) and component-level accessibility tests in CI.

### 0.9 Phase 4 status (started)

Phase 4 advanced methods work has started:

- **ROC/AUC** was moved from the simplified variance to the pROC/Obuchowski one-curve calculation. The default AUC 0.75, null 0.5, 1:1 ratio now returns **19 cases + 19 controls (N = 38)**, matching `pROC::power.roc.test`; a reference case was added to the R fixture and the approximate warning was removed.
- **Precision/CI width** now supports design effects and finite-population correction, and renders a dedicated **CI Half-Width Curve** instead of a power curve.
- Remaining Phase 4 items: group-sequential/adaptive designs, stepped-wedge/cluster extensions, mixed-model and longitudinal simulation, SEM/mediation, prediction-model sample size, accrual/competing-risk survival, agreement/ICC, Bayesian assurance, and DOE links.

---

## 1. How the module works today

```
CalculatorPage.svelte
  └─ GET /api/calculators/power/spec  → calculators.power.SPEC
  └─ POST /api/calculators/power/calculate
        → power_calculate(params)
             ├─ global adjustments (alpha correction, dropout)
             ├─ Compromise special case
             ├─ _TYPES[type]["compute"](mode, params)
             ├─ _inject_formula()
             └─ _post_process()
                  ├─ _power_curve_fig()      → _compute_power_for_n()
                  ├─ _distribution_fig()     → _compute_ncp()
                  ├─ _sensitivity_table()    → _solve_sensitivity_n()
                  ├─ _whatif_heatmap()       → _solve_sensitivity_n()
                  ├─ _allocation_pie()
                  ├─ _mde_analysis()
                  ├─ _budget_block()
                  ├─ _interpretation_guide()
                  ├─ _protocol_text()
                  └─ _references_block()
```

- **Registry:** 34 test types (`_TYPES`) × 5 advertised modes. The spec advertises `modes` per type, but `_build_spec` also emits a global `modes` set and the UI uses the global set.
- **Compute:** each type has a bespoke `compute(mode, params)` function. The A Priori path, Post Hoc path, Sensitivity path, and Criterion path are duplicated inside many functions.
- **Auxiliary:** a second, third, and fourth implementation of the same power calculation live in `_compute_power_for_n`, `_solve_sensitivity_n`, and `_compute_ncp`. They frequently disagree with the main compute path.
- **Results:** a summary table of stringified values, then optional text/table/figure blocks. Downstream sections find the sample size by scanning table rows for the string `"N"`, `"n"`, `"Pairs (N)"`, `"Per group (n)"`, or `"Per cell (n)"`.

That last design decision is the root cause of several P0 defects: the "primary result" is not data, it is a table label. When a calculator uses a different label (`"Pairs (n)"`, `"n per group"`, `"Total N"`, `"Sample size per group"`), the post-processing silently falls back to `params["n_total"]` (often 50), so the power curve, MDE, dropout adjustment, interpretation, protocol, and budget all describe the wrong study.

---

## 2. Audit method and evidence

### 2.1 Reference sources

| Tool | Version | Used for |
|---|---|---|
| Python | project venv | execution |
| statsmodels | 0.14.6 | t, ANOVA, proportions, chi-square power |
| SciPy | 1.18.1 | noncentral F/t/χ², root finding |
| NumPy | 2.5.2 | vectors, simulation |
| R | 4.6.1 (bundled) | reference |
| WebPower | bundled | `wp.t`, `wp.anova`, `wp.prop`, `wp.correlation`, `wp.regression`, `wp.logistic`, `wp.rmanova`, `wp.crt2arm` |
| TOSTER | bundled | `power_t_TOST`, `power_twoprop` |
| exact2x2 | bundled | `ss2x2` for Fisher exact |
| pROC | bundled | `power.roc.test` |
| rpact / gsDesign / pmsampsize / swdpwr / simr | bundled | advanced design references |

### 2.2 Reproducing the key numbers

```powershell
# Native engine
engine\.venv\Scripts\python.exe -m pytest engine\tests_auto -q

# Examples used in this audit
$env:PYTHONIOENCODING="utf-8"
@'
import sys
sys.path.insert(0, r"D:\Projects\StatisticsDesktop\engine")
from calculators.power import power_calculate
r = power_calculate({"type":"anova","mode":"A Priori","effect_size":0.25,
                     "k_groups":3,"alpha":0.05,"power":0.8})
for b in r["blocks"]:
    if b.get("type") == "table":
        print(b.get("title"), b.get("data"))
'@ | engine\.venv\Scripts\python.exe -
```

```powershell
# R reference
engine\r\win-x64\bin\Rscript.exe -e "library(WebPower); print(wp.anova(f=0.25,k=3,power=0.8,alpha=0.05))"
engine\r\win-x64\bin\Rscript.exe -e "library(WebPower); print(wp.t(type='two.sample',d=0.5,power=0.8,alpha=0.05))"
engine\r\win-x64\bin\Rscript.exe -e "library(WebPower); print(wp.prop(h=2*asin(sqrt(.65))-2*asin(sqrt(.5)),type='1p',power=0.8,alpha=0.05))"
```

### 2.3 Reference values for default inputs

> This table is the **pre-upgrade baseline** that motivated the rewrite. TOST, Friedman, the exact tests, total-N semantics, and the auxiliary inconsistencies were fixed in Phases 0–2; see §0.5–§0.7 and the generated fixture for current values.

| Calculator | Module A Priori | Reference | Status |
|---|---:|---:|---|
| One-sample t | 34 | 33.37 → 34 | ✅ |
| Paired t | 34 | 33.37 → 34 | ✅ |
| Two-sample t | 128 total | 63.77/group → 128 total | ✅ A Priori; ❌ Post Hoc |
| One-sample proportion | 170 | 84.54 → 85 | ❌ 2.0× |
| Two-sample proportion | 340 total | 169.09/group → 340 total | ✅ A Priori; ❌ Post Hoc |
| One-way ANOVA | 474 total | 157.19 total | ❌ 3.0× |
| Correlation | 85 | 83.95 → 84 | ✅ (rounding) |
| Multiple regression | 114 | 102.12 | ❌ 1.12× |
| Chi-square GOF | 108 | 107.05 | ✅ |
| Mann–Whitney | 68/group | 67.6/group | ✅ A Priori; ❌ curve/Post Hoc |
| Log-rank | 382 (191 events) | 381.9 (191 events) | ✅ A Priori; ❌ sensitivity |
| Cox | 120 (60 events) | 119.4 (60 events) | ✅ A Priori |
| TOST (means) | 136 total (68/group) | 140 total (70/group at 80.6%) | ⚠️ 2.9% optimistic |
| RM-ANOVA | 129 total (43/group) | 155.7 total (WebPower, interaction; different definition) | ❌ / ambiguous |
| Two-way ANOVA main A | 948 total | 157.25 total | ❌ 6.0× |
| Two-way ANOVA interaction | 948 total | 966.5 total | ⚠️ close but wrong df |
| Kruskal–Wallis | 495 total | 164.6 total | ❌ 3.0× |
| Friedman | 243 total | no credible reference; likely several× high | ❌ unvalidated |
| McNemar | 157 pairs | 157 | ✅ A Priori |
| Fisher exact | 224 total | 204 total (102/group exact) | ⚠️ 9.8% conservative |
| Binomial exact | 3 | 74 | ❌ 24.7× |
| Logistic (OR 2, event .2) | 1,082 | 351 (WebPower binary predictor); ≈108 (Hsieh) | ⚠️ outlier; needs validation |
| ROC/AUC | 48 | no local reference | ⚠️ unvalidated |
| Kappa (κ0 = 0) | 30 (floor) | variance degenerate | ❌ |
| Cluster RCT | 280 | plausible | ⚠️ unvalidated; cluster df ignored |
| Precision (mean) | 18 | 18 | ✅ |
| Wilcoxon signed-rank | 61 | plausible | ⚠️ unvalidated |
| Non-inferiority | displays 25/group | 50/group | ❌ displays half |
| Mixed ANOVA | displays 50, power at solved N | ≈156 total | ❌ displays 1/3 |
| Polynomial regression | displays 50, power at solved N | ≈128 | ❌ displays 0.39× |
| Parametric survival | 494 | 494 (Schoenfeld, equal allocation) | ✅ A Priori; side sections use 100 |
| Permutation test | 63/group | 63/group | ✅ A Priori; side sections use 50 total |

> Reference values are for the default parameters shown in the spec. "Total" means all groups/arms; "per group" means each arm. Where a reference method uses a different model (e.g. logistic regression), the table says so rather than declaring a false exact match.

---

## 3. Findings

> The defect register below is the **pre-upgrade evidence**. Resolution status is recorded in §0.5–§0.7; unresolved items are limited to the explicitly labelled approximations and the performance trade-offs documented there.

### 3.1 P0: wrong results, crashes, or unusable modes

#### PC-01 — Total N and per-group n are conflated (ANOVA family, Kruskal, Friedman, RM-ANOVA)

**Evidence**

- One-way ANOVA defaults (`f = 0.25`, `k = 3`, α = 0.05, power = 0.8):
  - `_anova` calls `FTestAnovaPower.solve_power(...)`, which returns **total N** (157.19), then treats it as **n per group** and returns N = 158 × 3 = **474**.
  - `_solve_sensitivity_n` repeats the error and reports 474 in the "current" row.
  - Post Hoc correctly uses total N, so the two modes disagree: at N = 50 Post Hoc gives 0.315; at the A Priori N = 474 it gives 0.999.
- Kruskal–Wallis: same multiply-by-k error: **495** vs 164.6 total.
- Friedman: `n_base = FTestAnovaPower.solve_power(k_groups=k)` is total N, then the code multiplies by `m/ARE` and by `k`; the curve returns 0 (see PC-12). The result is not a validated Friedman power calculation.
- Two-way ANOVA: `n_cell = solve_power(...)` is total N, then `n_total = n_cell × rows × cols`; for the default 3×2 main effect this is **948 vs 157**.
- RM-ANOVA: `_rm_power`/`_solve_rm_n` use a custom noncentral-F approximation with `df1 = (k−1)ε` where `k` is labelled "number of groups", while the design also has `m` repeated measurements. WebPower's `wp.rmanova` gives 155.7 total for the interaction; the module gives 129 total under a different design definition. The parameter semantics are not documented, and the formula is not the standard within-subject RM-ANOVA power.

**Impact:** over-recruitment by 3× (ANOVA, Kruskal) or 6× (two-way main effect), or under-recruitment/misdirected designs (RM, Friedman). This is the highest-cost defect in the module.

**Fix:** represent sample size as a structured `Sample` object (`n_total`, `n_per_group`, `n_events`, `n_clusters`, `n_pairs`). Make every kernel accept and return total N; derive per-group values only at the presentation layer. Replace the one-way/ANOVA-family calls with a noncentral-F helper that takes explicit `df1`, `df2`, and `ncp`. Re-derive RM-ANOVA and Friedman from a named design (between/within/interaction, number of measurements, correlation/non-sphericity) and validate against WebPower or simulation.

#### PC-02 — Two-sample Post Hoc uses total N as group-1 n

**Evidence**

- `_two_means` Post Hoc passes `nobs=p["n_total"]` as `nobs1` to `TTestIndPower.solve_power`. The summary then computes `n1 = N/(1+ratio)` but the power is evaluated at `n1 = N`.
- Default A Priori N = 128; Post Hoc at N = 128 reports **0.9786** while showing `n₁ = 64`, `n₂ = 64`. The correct power at 64/group is **0.8015**.
- `_two_prop` has the identical bug: at N = 340 it reports **0.9779** while showing 170/group; correct is ≈0.802.
- The power curve inherits the same error: for two-sample t with N = 128, the curve crosses 80% at about N = 64, while the vertical line is drawn at 128.

**Impact:** users who switch from A Priori to Post Hoc are told their study is far more powered than it is; the curve contradicts the summary.

**Fix:** in Post Hoc, compute `n1 = n_total/(1+ratio)`, `n2 = n_total − n1`, and pass `nobs1=n1`; display both. Use the same conversion in `_compute_power_for_n`, `_solve_sensitivity_n`, the distribution NCP, and the MDE.

#### PC-03 — One-sample proportion uses the two-sample formula

**Evidence**

- `_one_prop` calls `NormalIndPower` with `nobs1=n` and default `ratio=1`. `NormalIndPower` is the two-sample z-test; its `nobs1` is the size of group 1. The result is approximately twice the correct one-sample sample size.
- Default p₀ = 0.5, p₁ = 0.65: module **170**; exact/WebPower one-sample **84.54 → 85**.
- Post Hoc at n = 85: module **0.5106**; exact one-sample **0.7898**. At n = 170 the exact power is 0.9745, so the module both over-recruits and under-reports power at the correct n.
- `_compute_power_for_n` uses the same two-sample formula, so the curve is internally consistent but describes the wrong test.

**Fix:** implement the one-sample proportion kernel directly:
`n = ((z₁₋α/₂√(p₀(1−p₀)) + z₁₋β√(p₁(1−p₁)))/(p₁−p₀))²`
and the corresponding power/criterion/sensitivity inversions. Offer an exact-binomial option (reuse the fixed binomial kernel) and a continuity correction option.

#### PC-04 — Multiple regression uses R² as f²

**Evidence**

- `_regression` A Priori sets `ncp = r2 * n` instead of `f² = R²/(1−R²)` times N. For R² = 0.10, k = 3: module **114**; reference (`wp.regression(f2 = .1/.9, p1 = 3)`) **102.12**.
- `_compute_power_for_n` *does* convert to f², so the power curve at N = 114 shows **0.8475**, not 0.80.
- `_solve_sensitivity_n` uses `ncp = effect_size * nc` (R² again), so the sensitivity table repeats 114.
- The displayed formula already says `f² = R²/(1−R²)`, so the formula and the code disagree.

**Impact:** ~12% over-recruitment and a curve that contradicts the recommendation. The old audit claimed this was fixed; it was not.

**Fix:** use f² in every regression path, and add a regression variant for "R² change" with `f² = ΔR²/(1−R²)`; expose `p` predictors and `p₀` nuisance covariates.

**Logistic regression (additional concerns).** `_logistic_power` is a crude Wald approximation: `k` only affects `df2 = n − k − 1`, the "10 × k" rule is applied to N rather than to the number of events, and the model does not distinguish a binary predictor from a continuous one. The module recommends 1,082 subjects for OR = 2, event rate 0.20; WebPower's binary-predictor method gives 351 and the Hsieh formula gives about 108 under different assumptions. This is not necessarily "wrong" in every design, but it is an unvalidated outlier and must be replaced with a documented model (Hsieh/Whittemore, Demidenko, or `pmsampsize`) and an events-based EPV rule.

#### PC-05 — Exact binomial power is inverted

**Evidence**

- In `_binomial`, the two-sided "power" is computed as
  `P(clo ≤ X ≤ chi | p₁)`, i.e. the probability of **not** rejecting, where `clo = binom.ppf(α/2,n,p₀)` and `chi = binom.ppf(1−α/2,n,p₀)`.
- Default p₀ = 0.5, p₁ = 0.65: module **N = 3**, because at n = 3 the acceptance region covers all outcomes and the computed "power" is 1.0. The exact answer is **74**.
- Post Hoc returns 1.0 for the same reason. The one-sided branches are closer to correct (they use the upper/lower tail), but the two-sided default is wrong.

**Impact:** a 24.7× under-estimate; a severe underpowered study.

**Fix:** define the rejection region explicitly and compute
`power = P(X ≤ k_lo | p₁) + P(X ≥ k_hi | p₁)`.
Choose the two-sided boundaries to respect the nominal α (equal-tailed or minimum-volume), verify actual α, and add optional continuity/Mid-p. Add `_N` for Post Hoc and expose exact vs normal-approximation modes.

#### PC-06 — Mann–Whitney has three different kernels

**Evidence**

| Path | Effect-size conversion | ARE applied? | Result at defaults |
|---|---|---|---|
| A Priori `_mannwhitney` | `√12·(P−0.5)` | n/ARE | 68/group |
| Post Hoc `_mannwhitney` | `√12·(P−0.5)` | **no** | 85.8% at 68/group |
| Power curve `_compute_power_for_n` | `√3·(P−0.5)` | **no** | 32.8% at 68/group |
| Sensitivity/heatmap `_solve_sensitivity_n` | `√3·(P−0.5)` | n/ARE | 542/group |

- The formula block correctly says `d = √12·(P(X>Y)−0.5)`.
- The sensitivity scaling also has an ordering bug: the generic `effect_size` branch runs before the dedicated Mann–Whitney branch, so the table scales `P(X>Y)` directly (e.g. 0.65 × 1.5 = 0.975) instead of scaling the distance from 0.5.

**Impact:** the three auxiliary sections contradict the A Priori result; users cannot tell which number is correct.

**Fix:** one kernel, `d = √12·(P−0.5)`, with `n_eff = n × ARE` consistently; scale `P` around 0.5 in sensitivity/heatmap; add tests that the current row/cell equals A Priori N and the curve passes through the target at the recommended n.

#### PC-07 — Log-rank sensitivity/heatmap omit the allocation factor

**Evidence**

- A Priori events: `(z_a+z_b)² (r+1)²/(r log²HR)` → 190.97 events, N = 382 at event fraction 0.5.
- `_solve_sensitivity_n` uses `(z_a+z_b)²/log²HR` with no `(r+1)²/r` factor and no event fraction → **96** total.
- Power curve/Post Hoc use the correct factor at r = 1 but ignore the allocation ratio; the "Median survival + duration" input method is ignored by the curve (it always reads `event_fraction`).
- The `alternative` parameter is accepted but ignored (always two-sided).
- HR < 1 cannot be entered (UI min 1.01), although protective effects are common.

**Fix:** one survival kernel with `events`, allocation fractions, event probability (from event fraction or median/duration), two-/one-sided alpha, and HR on the log scale with `abs(log HR)`. Add `_N` and an "events known" input; validate against `rpact`/`gsDesign`.

#### PC-08 — TOST Sensitivity crashes; Criterion always returns 0.05

**Evidence**

- In `_equiv`, the Mean Sensitivity branch assigns `n1` but not `n2`, then calls `_solve_tost_margin(..., n1, n2, ...)` → `UnboundLocalError: n2`. The API returns "Computation failed: cannot access local variable 'n2'".
- The Criterion branch assigns only `n1`, then defines `_f(a)` using `n2`; the first call raises, the bare `except Exception` returns `alpha_req = 0.05`. This affects both Mean and Proportion.
- The Proportion Criterion branch has the same missing `n2`.
- A Priori TOST at margin 0.5, SD 1 totals 136 (68/group), while TOSTER gives 79.1% at 68/group and needs 70/group for 80.6%; the module is slightly optimistic.

**Fix:** allocate `n1`/`n2` once at the top of the function; use a proper TOST power calculation (TOSTER or a bivariate noncentral-t approximation); add `_N` and expected difference for proportions; return "not achievable" rather than 0.05 when no root exists.

#### PC-09 — Five recently added calculators are incomplete

| Calculator | What it shows | What is actually true |
|---|---|---|
| Non-inferiority | "Sample size per group 25", "Power 0.8" | Required 50/group; power at 25/group is 54.9% |
| Mixed ANOVA | "Total N 50", "Power 0.8009" | Power is computed at the solved N (≈152); at N = 50 it is 32.4%; the required N is never displayed |
| Polynomial regression | "Total N 50", "Power 0.8014" | Power is computed at the solved N (≈128); at N = 50 it is 41.0%; the required N is never displayed |
| Parametric survival | A Priori table N = 494 is correct | Power curve, MDE, interpretation, and protocol use the input N = 100 |
| Permutation test | A Priori shows 63/group | Side sections use the input total N = 50, not the solved 126 |

- None of the five uses the common `_pack` path, so they have no standardized primary result and no mode-aware summary.
- Their `Criterion`/`Sensitivity`/`Compromise` branches either return the input power unchanged or fall through; the UI still offers those modes.
- Non-inferiority's Post Hoc does not compute power at all; it prints the requested target.
- Mixed ANOVA/polynomial start their search at the user's default N and never search downward, so if power at the input already exceeds the target they return that input without finding the minimum.

**Fix:** rebuild all five around the shared `Sample`/`PowerResult` contract, use `_pack` (or its replacement), and validate with the R references. Hide unsupported modes until implemented.

#### PC-10 — Interpretation says "adequate" when power is 14–42%

**Evidence**

`_post_process` only reads achieved power from a summary row whose first cell is exactly `"Power"`. Five calculators use `"Power (1−β)"`:
- mixed ANOVA at N = 50: actual 0.324 → guide says "✅ Power is adequate (≥ 80%)";
- polynomial at N = 50: actual 0.410 → says adequate;
- parametric survival at N = 50: actual 0.143 → says adequate;
- permutation at N = 50 total: actual 0.424 → says adequate;
- non-inferiority at 25/group: actual ≈0.549 but the table displays 0.8 → says adequate.

**Impact:** dangerous reassurance in exactly the underpowered scenarios the guide is supposed to catch.

**Fix:** drive interpretation from structured result metadata, never from table labels. Use `result.achieved_power` and `result.target_power`. Add a regression test for every calculator that asserts the guide's classification matches the computed power.

#### PC-11 — Kappa default is degenerate

**Evidence**

- `_kappa` uses `nk = null_kappa × (1 − null_kappa)`. With the default null κ₀ = 0, `nk = 0`, so:
  - A Priori cannot solve; it returns `max(0, raters × categories × 5) = 30` – an arbitrary floor with no statistical basis;
  - Post Hoc returns power 0;
  - Sensitivity/Criterion return `None`/fallbacks;
  - the power curve returns 0.
- The correct variance depends on the marginal agreement probabilities, not on κ₀(1−κ₀). The current formula cannot represent the default hypothesis.

**Fix:** require marginal distributions (or a chance-agreement P₀) and use a documented variance (Donner–Eliasziw / Fleiss–Cohen). At minimum, replace the null-κ default with a valid chance-agreement formulation and remove the arbitrary floor. Validate against simulation or a dedicated R implementation.

#### PC-12 — Power curves flat zero for one-sample t, paired t, Friedman

**Evidence**

- `_compute_power_for_n` computes `raw` for `one_mean`/`paired` and then falls through to `return 0`. The same happens for `friedman`.
- The rendered power curve is all zeros for these three calculators; the target line and N marker remain, so the figure looks valid but is meaningless.

**Fix:** add explicit `return raw` and a unit test that the curve is not constant and passes through the target at the recommended N. Better: delete `_compute_power_for_n` and derive all curves from the per-test kernel.

#### PC-13 — Distribution plots fabricated for 21 types

**Evidence**

`_compute_ncp` returns the constant `2.5` for: ANOVA, regression, chi-square, equivalence, RM-ANOVA, two-way ANOVA, ROC, kappa, cluster RCT, precision, pilot, Wilcoxon, Kruskal, Friedman, MANOVA, simulation, non-inferiority, mixed ANOVA, polynomial, parametric survival, permutation. Simulation skips the distribution section; the other 20 calculators render it.

The figure is still labelled "Distribution Plot (Null & Alternative)" and "Test Statistic (z)", so users see a plausible but fake null/alternative picture. Even for the 13 types with a custom NCP, several are inconsistent with the power kernel (two-sample uses total N; log-rank ignores event fraction; Mann–Whitney uses the wrong d).

**Fix:** only render a distribution plot when the kernel can return the actual sampling distribution (z, t, F, χ²) and critical value. Otherwise omit it with an explicit "not available for this test" note. Never use a fallback NCP.

#### PC-14 — MDE block uses the wrong N and wrong scales

**Evidence**

- `_mde_analysis` reads `params["n_total"]` (the user's input) instead of the solved N; e.g. parametric survival reports MDE at N = 100 while A Priori solved 494; paired reports at 50 while A Priori solved 34.
- Many labels/scales are wrong:
  - Mann–Whitney/Wilcoxon: "minimum detectable Pr(X>Y) = 0.3962" (below 0.5, impossible);
  - ROC: "minimum detectable AUC = 0.3962";
  - regression: labels `(z_a+z_b)²/n` as R² (it is f², and even R² = f²/(1+f²));
  - log-rank/Cox: labels `z/√N` as log(HR), omitting the events/allocation factor;
  - one/two-proportion: labels `z/√N` as a proportion difference, omitting the null variance;
  - McNemar: labels `z/√N` as a discordant proportion;
  - MANOVA: labels `z/√N` as f².

**Impact:** users may plan for an effect far smaller or larger than the study can actually detect.

**Fix:** implement MDE as the exact inverse of the same power kernel (`solve_effect`), with the correct scale and bounds. Hide the block for calculators where no effect-size inversion is meaningful (precision, pilot).

#### PC-15 — 17 of 34 calculators have no `n_total` input for non-A Priori modes

**Evidence**

Types without `_N` in their param list: `logrank`, `cox`, `equiv`, `rm_anova`, `twoway_anova`, `roc_auc`, `kappa`, `cluster_rct`, `precision`, `pilot`, `wilcoxon_sr`, `kruskal`, `friedman`, `mcnemar`, `fisher`, `manova`, `binomial`.

Because the UI hides the solved-for parameter (`power` in Post Hoc), and there is no `n_total` field to show, the request arrives with no N. The compute functions default to `p.get("n_total", 0)`, so Post Hoc/Sensitivity/Criterion return N = 0 or power = 0 for all 17. The same applies to Compromise for types without N.

**Impact:** half the catalogue advertises five modes but can only run A Priori.

**Fix:** add a mandatory `n_total` (or `n_pairs`, `n_events`, `n_clusters`) parameter to every type, filtered by mode; make mode support explicit in the spec and enforce it in the engine (`UnsupportedMode` error rather than silent 0).

#### PC-16 — Seven statsmodels-based tests never display the solved value

**Evidence**

For `one_mean`, `paired`, `two_means`, `one_prop`, `two_prop`, `anova`, and `chisq`:
- **Sensitivity:** the code solves `raw = effect_size`, but the summary repeats the user's effect size (e.g. one-sample d = 0.5 at n = 50) and never shows the minimum detectable value.
- **Criterion:** the code solves `raw = alpha`, but the summary repeats the user's alpha (0.05). For one-sample/paired and two-sample t, `statsmodels` can also raise `ValueError: f(a) and f(b) must have different signs` because its power function returns NaN at α = 1e-8; the whole calculation becomes "Computation failed".
- The UI hides the input field because `solve_for` says `effect_size`/`alpha`, so the user cannot even see what was solved.

**Fix:** add explicit summary rows (`Min detectable effect`, `Required α`) and a proper bracketing solver that avoids NaN. Use the same noncentral-t/F kernels directly where statsmodels is fragile.

#### PC-17 — Compromise mode is effectively unusable

**Evidence**

- `_solve_for("Compromise")` returns `None`; the UI falls back to `n_total`, so it hides the N field even though Compromise needs N as input.
- `cost_ratio` is in `SPEC["common"]` but not in the UI's `ADJUST_IDS`, so the user cannot change β/α from the default 1.0.
- The engine solves a generic z-approximation, then re-runs the compute function with `mode="Compromise"`; most compute functions do not handle that mode and return stale values. For the five new calculators the compromise effect size is `None`, so the mode only produces "could not converge".
- The adjusted α is shown in an info block but the summary table still shows the user's α; power curves and distribution plots use the original α, not the compromise α.

**Fix:** define Compromise as "given N and cost ratio, solve α"; add N and cost-ratio inputs; use each test's own power kernel; display the adjusted α as the primary result and use it consistently in all sections. Disable the mode where it is not meaningful (precision, pilot, simulation, five new tests until implemented).

### 3.2 P1: high-severity functional and quality gaps

#### PC-18 — Auxiliary engines have missing branches

- `_compute_power_for_n` has no branch for `non_inferiority`, `mixed_anova`, `polynomial_regression`, `parametric_survival`, or `permutation_test`; it returns 0. Their power curves are flat zero.
- `_solve_sensitivity_n` has no branch for `one_prop`, `two_prop`, `non_inferiority`, `mixed_anova`, `polynomial_regression`, `parametric_survival`, or `permutation_test`; sensitivity tables are all "—" and heatmaps are hidden.
- `_compute_ncp` has no branch for 21 types (see PC-13).
- `_FORMULAS` lacks Criterion for `precision`, `pilot`, `binomial`, `simulation`, `mixed_anova`, `polynomial_regression`, and `parametric_survival`; `_inject_formula` silently falls back to the A Priori formula, so the wrong equation is displayed in those modes.

**Fix:** replace the three duplicate engines with the per-test kernel (one place per test). Add a spec completeness test that every supported mode has a formula, a kernel, a primary result, and an auxiliary policy.

#### PC-19 — One-sided alternatives are ignored in several tests

`_logrank`, `_cox`, `_roc_auc`, `_kappa`, and most `_mcnemar` paths hard-code α/2 / two-sided critical values even though the UI exposes "Larger (one-sided)" and "Smaller (one-sided)". The power curve and sensitivity table inherit the same problem. Either implement the alternative everywhere or remove the option from those tests.

#### PC-20 — Performance and denial-of-service risk

**Measured on the project venv:**

| Case | Time |
|---|---:|
| Logistic A Priori defaults (OR 2, event .2) | ≈9.2 s |
| Logistic `_logistic_n_for_power(k=10, ev=.1, OR=1.1, power=.9)` | ≈57.7 s |
| TOST `_solve_tost_n(margin=.02)` | ≈12.7 s |
| TOST margin .01 | may hit the 50,000-iteration cap and return 0 |
| One-sample A Priori defaults | ≈1.7 s |
| ANOVA defaults | ≈0.5 s |

- `_logistic_n_for_power` linearly scans from the base to 300,000, calling `scipy.stats.ncf` each time. The sensitivity table calls it 7 times and the heatmap 15 times; a small OR can take many minutes or effectively hang the app.
- `_solve_tost_n` linearly increments n1 to 50,000 with `nct` calls; margin .01 can be both slow and incorrect.
- `_power_curve_fig` uses `np.arange(5, max(n_total*3, 30)+1, 2)` for four alpha levels. For N = 1,000,000 that is ~6 million solver calls.
- The API is synchronous and has no timeout/cancellation; the UI fires a request on every slider `oninput` without debouncing or aborting the previous request.
- Simulation can run 10,000 replications per evaluation inside a search loop.

**Fix:** bracketed root finding for every solve (exponential expansion + Brent); vectorize power over N; cap curve grids at 60–120 log-spaced points; debounce/abort in the UI; run heavy/simulation calculations as cancellable jobs with timeouts; cache repeated evaluations within a request.

#### PC-21 — `_post_process` silently swallows failures

Every auxiliary section is wrapped in `try/except Exception: pass` (power curve logs a warning; distribution, sensitivity, heatmap, pie, MDE, budget, interpretation, protocol, and references do not). When a section fails, it simply disappears, so users and developers never learn that the result is incomplete. This is how several of the above defects stayed hidden.

**Fix:** log failures with the calculator/mode/params; append a `warning` or `caution` block with the section name; add a test that no expected section is missing for a valid calculation.

#### PC-22 — Summary tables are stringly typed and drive downstream logic

`_pack` converts every value to `str` and `_post_process` searches row labels. This is why different labels (`Pairs (n)`, `n per group`, `Total N`, `Sample size per group`) break the N extraction, and why `Power (1−β)` is ignored. It also prevents proper number formatting/APA styles and makes the result contract weaker than the rest of the app.

**Fix:** return structured metadata (`primary`, `sample`, `achieved_power`, `solved_value`, `effect_scale`, `warnings`) alongside the display blocks. Derive tables and text from that metadata; use `num()`/typed cells for numeric display.

#### PC-23 — Dropout, multiple testing, and adjustment semantics are inconsistent

- `dropout_rate` is a type-level parameter for some tests and a global adjustment for others; 15 types do not offer it at all.
- Dropout is applied only in A Priori, and to the first matching N row. For per-group outputs it inflates the per-group n but not the displayed total; for cluster RCT it does not round to whole clusters; for survival it inflates N without adjusting events/accrual.
- The sensitivity table, heatmap, budget, and MDE do not apply dropout, so they disagree with the A Priori recommendation.
- Holm–Bonferroni is treated exactly like Bonferroni (the worst-case threshold); Benjamini–Hochberg uses a mid-rank approximation `α(m+1)/(2m)` that is not an exact BH threshold; no Šidák or Hochberg options.
- The correction is applied to precision/pilot/simulation even where it is meaningless or not reported.
- The `num_tests` / `mc_method` fields are in the "Study Adjustments" panel but not tied to a family of tests or a stated correction plan.

**Fix:** define a single adjustment pipeline with explicit semantics: `n_statistical`, `n_recruitment`, `events_statistical`, `events_recruitment`, `n_clusters`, and a `correction` object with method, family size, and exact/approximate label. Apply consistently to every section. Hide inapplicable adjustments.

#### PC-24 — Simulation spec/UI mismatch

- The UI offers all five modes for simulation; the engine only implements A Priori and Post Hoc. Sensitivity/Criterion/Compromise silently return the empirical power at `n_per` (or a compromise warning) without saying so.
- `dist_type` is shown only for "Mann-Whitney U test" (`when` clause), but the code uses it for pooled/Welch t-tests too. Users cannot choose skewed data for a t-test.
- The label "Heavy-tailed (Uniform)" is wrong: the uniform distribution is light-tailed. The code's exponential generator uses `rng.exponential(sd) + mu`, treating `sd` as the scale (mean), not the standard deviation.
- The two-proportion path uses `chi2_contingency(correction=False)` rather than a two-proportion z-test.
- No seed input; the seed is hard-coded to 42, and the result does not report it.
- The A Priori confirmation run may report an empirical power below the target if the coarse search (400 simulations) is noisy; it does not increase N or warn.
- No ANOVA/logistic/survival/paired simulation options.

**Fix:** make simulation a first-class engine with a documented test list, distribution/seed controls, vectorized simulation, a power curve, and a target-power check. Limit modes to A Priori/Post Hoc (or implement the others properly).

#### PC-25 — Effect-size converter has conceptual and coverage gaps

- `prop_to_d` uses `statsmodels.stats.proportion.proportion_effectsize`, which returns **Cohen's h**, but labels the result "d". Applying it to a t-test as Cohen's d is dimensionally wrong.
- `APPLY_TARGETS` maps `d` to `Pr(X>Y)` for Mann–Whitney/Wilcoxon using `0.5 + d/(2√3)`, which is the inverse of the module's `√12` convention; it is correct only under that convention, but the UI labels it as a generic d → P conversion.
- No `h → d`/`d → h`, risk difference/risk ratio/odds ratio conversions with base rates, η² ↔ ω², or conversion from an observed analysis result.
- The "Apply to current test" button is unavailable for two-proportion/Fisher even though the converter can produce proportions.

**Fix:** label measures correctly, add base-rate-aware conversions, and connect the converter to the active dataset/analysis result.

#### PC-26 — Result contract does not carry calculator metadata

Calculator results use `result("power", "Power Analysis", blocks)` with no:
- structured primary result,
- assumptions/cautions,
- citations (references are plain text),
- provenance (engine/package versions),
- seed for simulation,
- step-by-step derivation.

The rest of the app has these facilities (`cautions`, `steps`, `provenance`, `citations`), so the calculator feels like a separate, less trustworthy feature.

**Fix:** extend the calculator result with a `meta`/`primary` object and use the existing contract fields. Add `steps` (formula, substitution, result), `cautions` (normality, equal variance, proportional hazards, EPV, ICC uncertainty, etc.), `citations`, and `provenance`.

#### PC-27 — Documentation and counts are stale

- UI hint: "28 statistical tests" (`CalculatorPage.svelte:372`).
- Spec meta and README: 34.
- `POWER_AUDIT.md`: "29 test types".
- The old audit claims the regression f², TOST, and "all modes" issues are fixed; they are not.
- No methods/references page per calculator; the in-result references omit key sources (Hsieh for logistic, Donner/Fleiss for kappa, Obuchowski for ROC, Riley for prediction models, etc.).

**Fix:** derive the count from `len(_TYPES)` in the UI/spec, update all docs, and add a generated methods/reference table.

### 3.3 Per-calculator audit

Legend: ✅ correct/usable; ⚠️ works with caveats or partial; ❌ wrong/broken; — not applicable/not implemented.

| # | Calculator | A Priori | Post Hoc | Sensitivity | Criterion | Auxiliary | Key defects |
|---:|---|---|---|---|---|---|---|
| 1 | One-sample t | ✅ 34 | ✅ | ⚠️ solved d not shown | ❌ solver fails / shows input α | ❌ curve flat 0 | PC-12, PC-16 |
| 2 | Two-sample t | ✅ 128 | ❌ total N used as n₁ | ⚠️ solved d not shown | ❌ fails / shows input α | ⚠️ curve crosses at half N | PC-02, PC-16 |
| 3 | Paired t | ✅ 34 | ✅ | ⚠️ solved d not shown | ❌ solver fails | ❌ curve flat; side N=50 | PC-12, PC-16 |
| 4 | One-sample proportion | ❌ 170 vs 85 | ❌ wrong model | ⚠️ solved p not shown | ❌ | ❌ sensitivity table missing | PC-03, PC-16 |
| 5 | Two-sample proportion | ✅ 340 | ❌ total N used as n₁ | ⚠️ solved effect not shown | ❌ | ❌ sensitivity table missing | PC-02, PC-16, PC-18 |
| 6 | One-way ANOVA | ❌ 474 vs 157 | ✅ power at total N | ⚠️ solved f not shown | ⚠️ shows input α | ❌ distribution fake; sensitivity 474 | PC-01, PC-16 |
| 7 | Correlation | ✅ 85 | ✅ | ✅ | ✅ | ✅ (approx z) | minor |
| 8 | Multiple regression | ❌ 114 vs 102 | ❌ uses R² not f² | ⚠️ uses R² | ❌ not solved | ⚠️ curve correct f² but inconsistent | PC-04 |
| 9 | Logistic regression | ⚠️ 1082 unvalidated | ✅ internal | ✅ shows OR | ⚠️ fallback .05 | ⚠️ slow; fake MDE | PC-20, PC-14 |
| 10 | Chi-square GOF | ✅ 108 | ✅ | ⚠️ solved w not shown | ⚠️ shows input α | ⚠️ distribution fake | PC-16 |
| 11 | Mann–Whitney | ✅ 68 | ❌ no ARE | ❌ 542 vs 68 | ❌ | ❌ curve 32.8%; fake MDE | PC-06 |
| 12 | Log-rank | ✅ 382 | ❌ no N input | ❌ no N; sensitivity 96 | ❌ no N | ❌ ratio/median ignored | PC-07, PC-15 |
| 13 | Cox | ✅ 120 | ❌ no N input | ❌ no N | ❌ no N | ⚠️ approximate; alt ignored | PC-15, PC-19 |
| 14 | Equivalence/TOST | ✅ 136 (slight) | ❌ no N input | ❌ crash (n2) | ❌ always .05 | ❌ fake distribution | PC-08 |
| 15 | RM-ANOVA | ❌ 129 vs ≈156 | ❌ no N | ❌ no N | ❌ no N | ❌ ambiguous design | PC-01 |
| 16 | Two-way ANOVA | ❌ 948 vs 157 main | ❌ no N | ❌ no N | ❌ no N | ❌ fake distribution | PC-01 |
| 17 | ROC/AUC | ⚠️ 48 unvalidated | ❌ no N | ❌ no N | ❌ no N | ⚠️ simplified variance | PC-15 |
| 18 | Kappa | ❌ 30 floor | ❌ power 0 | ❌ | ❌ | ❌ default degenerate | PC-11 |
| 19 | Cluster RCT | ⚠️ 280 plausible | ❌ no N | ❌ no N | ❌ no N | ⚠️ ignores cluster df | PC-15 |
| 20 | Precision/CI width | ✅ 18 | ❌ no N | ❌ no N | — | ❌ power curve = 1 | PC-15, PC-18 |
| 21 | Pilot | ✅ heuristic | ❌ no N | ❌ | — | ❌ power curve = 1 | PC-15, PC-18 |
| 22 | Wilcoxon signed-rank | ✅ 61 | ❌ no N | ❌ no N | ❌ no N | ⚠️ fake distribution | PC-15 |
| 23 | Kruskal–Wallis | ❌ 495 vs 165 | ❌ no N | ❌ no N | ❌ no N | ❌ fake distribution | PC-01 |
| 24 | Friedman | ❌ 243 unvalidated | ❌ no N | ❌ no N | ❌ no N | ❌ curve flat 0 | PC-01, PC-12 |
| 25 | McNemar | ✅ 157 | ❌ no N | ❌ no N | ❌ no N | ⚠️ alternative ignored | PC-15, PC-19 |
| 26 | Fisher exact | ⚠️ 224 vs 204 | ❌ no N | ❌ no N | ❌ no N | ⚠️ approximate ARE | PC-15 |
| 27 | MANOVA | ⚠️ 393 unvalidated | ❌ no N | ❌ no N | ❌ no N | ❌ Pillai-only | PC-15 |
| 28 | Binomial exact | ❌ 3 vs 74 | ❌ no N; inverted | ❌ | ❌ | ❌ curve 1.0 | PC-05 |
| 29 | Simulation | ✅ 63/group | ✅ empirical | — | — | — | UI offers unsupported modes | PC-24 |
| 30 | Non-inferiority | ❌ shows 25 vs 50 | ❌ no power | ❌ | ❌ | ❌ flat curve | PC-09 |
| 31 | Mixed ANOVA | ❌ shows 50 vs ≈156 | ⚠️ power computed | ❌ | ❌ | ❌ wrong N in side sections | PC-09, PC-10 |
| 32 | Polynomial regression | ❌ shows 50 vs ≈128 | ⚠️ power computed | ❌ | ❌ | ❌ wrong N in side sections | PC-09 |
| 33 | Parametric survival | ✅ 494 | ⚠️ power computed | ❌ | ❌ | ❌ side N=100 | PC-09, PC-10 |
| 34 | Permutation test | ✅ 63/group | ⚠️ power computed | ❌ | ❌ | ❌ side N=50 | PC-09, PC-10 |

### 3.4 Code quality and maintainability

| Issue | Evidence | Consequence |
|---|---|---|
| Monolith | 4,463-line single file, 34 test definitions, 34 compute functions, 3 duplicate aux engines | Hard to review, test, or change safely |
| Duplicate kernels | `compute`, `_compute_power_for_n`, `_solve_sensitivity_n`, `_compute_ncp`, `_mde_analysis` each re-derive the same effect | Divergence and contradictory outputs (PC-04, PC-06, PC-07, PC-13) |
| Dead code | `_solve_compromise`, `_posthoc_power`, `_sensitivity_effect`, `_z`, `_unsupported_mode_warning`, `_A_PRIORI_ONLY` | Misleads maintainers; old audit describes behaviour that no longer exists |
| Magic numbers | 300000, 50000, 10000, 5000, 2000, 60, 2.5, 0.833, 0.955, 0.86, 10×k | No justification; inconsistent caps |
| Naming | `n`, `N`, `n_total`, `n1`, `n_eff`, `n_indep`, `n_adj`, `n_per`; `k`, `k_groups`, `rows`, `cols`, `G`, `T`, `m` | Root cause of PC-01/PC-02 |
| Silent failures | bare `except Exception: pass` in `_post_process` | Missing sections and wrong side outputs go unnoticed |
| Stringly typed results | `_pack` stringifies all values; downstream scans labels | Fragile extraction, no number styles, no contract |
| Test coverage | No `test_power*.py`; no frontend calculator tests | Every defect above was unguarded |
| Docs drift | 28 vs 29 vs 34; stale audit | Loss of trust |

### 3.5 UI/UX/API findings

| Issue | Location | Impact |
|---|---|---|
| Modes not filtered by type | `CalculatorPage.svelte:410` uses `spec.modes` instead of `typeDef.modes` | Simulation/precision/pilot expose unsupported modes |
| `solve_for` is generic | `_solve_for()` returns `effect_size` for Sensitivity and `None` for Compromise | Wrong parameter hidden; Compromise hides N; sensitivity hides only `effect_size`, not `hr`, `auc`, `kappa`, etc. |
| No N input for 17 types | see PC-15 | Post Hoc/Sensitivity/Criterion always zero |
| Solved values not shown | see PC-16 | Sensitivity/Criterion appear to return the input |
| No debounce/abort | `autoRun()` on every slider tick; no AbortController | Slow/racing requests; stale results can overwrite newer ones |
| Table titles not rendered | `CalculatorPage.svelte:570-595` | Users see unlabelled tables |
| No result export/save | result panel only | Cannot send protocol to Output/Reporting or save scenarios |
| No validation | inputs rely on `min`/`max`; blank/NaN can reach engine | "Computation failed" instead of actionable errors |
| Converter label | `prop_to_d` returns h but says d | Wrong effect size applied to t-tests |
| No cost-ratio field | `ADJUST_IDS` excludes `cost_ratio` | Compromise fixed at 1.0 |
| No accessibility/status | no `aria-live`, no error summary, no `aria-pressed` on type buttons | Screen-reader and keyboard gaps |
| Stale counts | hint says 28 | Confusing |

---

## 4. Upgrade plan

### 4.1 Design principles

1. **One kernel per test.** Every mode, curve, table, MDE, and protocol line must call the same power function. No parallel formulas.
2. **Structured results, not table labels.** A calculator returns a `primary` object and typed metrics; display blocks are generated from it.
3. **Total N is the canonical sample size.** Per-arm, pairs, events, and clusters are derived and labelled explicitly.
4. **Only advertise what is implemented.** Modes, parameters, and plots are declared per test and enforced by the engine and UI.
5. **Fail loudly and usefully.** Invalid inputs produce an actionable message; approximations produce a visible caution; no silent `pass`.
6. **Validate against an external reference.** Every calculator has at least one golden value from R or a published formula; every mode has a round-trip test.
7. **Performance is part of correctness.** A calculator that takes minutes is not usable; use bracketing, vectorization, caching, and cancellable jobs.
8. **Protocol-ready output.** State assumptions, effect size, alpha, power, allocation, dropout, events/clusters, software versions, and references.

### 4.2 Target architecture

Proposed split (keeping the public calculator id `power`):

```
engine/calculators/power/
├── __init__.py          # registry + SPEC assembly
├── spec.py              # declarative test/mode/param/result specs
├── model.py             # Sample, PowerResult, ParamSpec, ValidationError
├── solvers.py           # shared bracketing, brentq, integer rounding, status
├── kernels/
│   ├── means.py         # one/paired/two-sample t
│   ├── proportions.py   # one/two-proportion, binomial, McNemar, Fisher
│   ├── anova.py         # one-way, two-way, RM, mixed
│   ├── regression.py    # correlation, R², logistic, polynomial
│   ├── survival.py      # log-rank, Cox, parametric
│   ├── agreement.py     # kappa, ROC/AUC
│   ├── multivariate.py  # MANOVA
│   ├── clinical.py      # TOST, non-inferiority, cluster
│   └── precision.py     # CI-width, pilot
├── simulation.py        # Monte Carlo engine
├── plots.py             # curve, distribution, sensitivity, allocation
├── report.py            # _pack, interpretation, protocol, references
└── references.py        # citations, assumptions, cautions
```

Core contracts:

```python
@dataclass(frozen=True)
class Sample:
    n_total: int
    n_per_group: tuple[int, ...] | None = None
    n_pairs: int | None = None
    n_events: int | None = None
    n_clusters: tuple[int, ...] | None = None
    allocation: tuple[float, ...] | None = None
    integer: bool = True

@dataclass(frozen=True)
class PowerResult:
    test_id: str
    mode: str
    solved_for: str
    sample: Sample
    effect: float
    effect_scale: str          # "d", "f", "OR", "HR", "AUC", ...
    alpha: float
    target_power: float
    achieved_power: float
    status: str                # "ok", "not_achievable", "approximate", "invalid"
    warnings: list[str]
    assumptions: list[str]
    citations: list[str]
```

Kernel interface (all tests implement it, or declare unsupported):

```python
def power(test, params, sample: Sample, alpha: float) -> float
def solve_sample(test, params, alpha: float, power: float) -> Sample
def solve_effect(test, params, sample: Sample, alpha: float, power: float) -> float | None
def solve_alpha(test, params, sample: Sample, power: float) -> float | None
def ncp(test, params, sample: Sample) -> float
```

The generic `solvers.py` handles:
- validation and cross-field rules,
- bracketing with exponential expansion,
- Brent root finding,
- integer rounding/ceil and re-evaluation,
- "not achievable" status (e.g. target power above the maximum at α = 0.5),
- consistent one-/two-sided critical values.

### 4.3 Spec and result contract changes

Per test:

```json
{
  "id": "two_means",
  "label": "Independent two-sample t-test",
  "family": "means",
  "effect": {"name": "effect_size", "label": "Cohen's d", "scale": "d",
             "min": 0.001, "max": 5, "step": 0.01},
  "params": [
    {"name": "n_total", "label": "Total N", "kind": "number", "min": 4,
     "max": 1000000, "modes": ["Post Hoc", "Sensitivity", "Criterion", "Compromise"]},
    {"name": "ratio", "label": "Allocation ratio n₂/n₁", "kind": "number",
     "default": 1, "min": 0.1, "max": 10, "step": 0.1}
  ],
  "modes": ["A Priori", "Post Hoc", "Sensitivity", "Criterion", "Compromise"],
  "solve_for": {
    "A Priori": "n_total",
    "Post Hoc": "power",
    "Sensitivity": "effect_size",
    "Criterion": "alpha",
    "Compromise": "alpha"
  },
  "primary": ["n_total", "n_per_group", "achieved_power"],
  "plots": ["power_curve", "distribution", "sensitivity", "allocation"],
  "cautions": ["normality", "equal_variance"],
  "citations": ["Cohen1988", "Lachin1981"]
}
```

Extend the result metadata (additive, backward compatible):

```json
{
  "meta": {
    "calculator": "power",
    "test_id": "two_means",
    "mode": "A Priori",
    "solved_for": "n_total",
    "primary": {
      "n_total": 128,
      "n_per_group": [64, 64],
      "n_events": null,
      "achieved_power": 0.8,
      "effect": 0.5,
      "effect_scale": "d",
      "alpha": 0.05,
      "status": "ok"
    },
    "assumptions": ["independent observations", "approximately normal data"],
    "warnings": [],
    "seed": null,
    "provenance": {"engine": "Python", "statsmodels": "0.14.6"}
  }
}
```

Use the existing `cautions`, `citations`, `steps`, and `provenance` fields where possible. Display blocks are generated from `primary`; `_post_process` no longer searches table labels.

### 4.4 Phased roadmap

Assume one senior engineer (or two engineers in parallel). Durations are indicative.

#### Phase 0 — Safe release and safety net (1 week)

**Goal:** stop wrong numbers from being presented as authoritative while the rewrite begins.

- Add a visible banner: "Beta — sample sizes should be independently verified."
- Fix the highest-impact hotfixes:
  - missing `return raw` for one-sample/paired/Friedman curves;
  - two-sample Post Hoc `n1 = N/(1+ratio)`;
  - ANOVA/Kruskal/two-way total-N semantics (minimum correct values, even before full redesign);
  - one-proportion correct formula;
  - regression f² in all paths;
  - binomial rejection region;
  - Mann–Whitney single kernel;
  - log-rank sensitivity allocation factor;
  - TOST `n2` assignment;
  - non-inferiority table/power;
  - mixed/polynomial N output;
  - interpretation `Power (1−β)` fallback;
  - kappa null-0 guard.
- Add `engine/tests_auto/test_power_calculators.py` with golden values and round-trip tests for the fixed cases.
- Hide unsupported modes in the UI (`typeDef.modes`) and add the missing `n_total` fields (even if some modes still return "not implemented").
- Add `cost_ratio` to the adjustments panel and fix Compromise's `solve_for`.
- Cap the power-curve grid and add binary search for logistic/TOST.

**Exit criteria:** no P0 calculator returns a known-wrong value for the default/reference cases; all 34 calculators run without unhandled exceptions; the UI no longer offers unsupported modes; tests pass in CI.

#### Phase 1 — Correctness for the core catalogue (2–3 weeks)

**Goal:** the common tests are reference-validated in all supported modes.

- Implement the shared `Sample`/`PowerResult` model and `solvers.py`.
- Refactor means, proportions, ANOVA family, correlation/regression, survival, and the exact tests onto one kernel each.
- Add exact/normal-approximation options for proportion/binomial/Fisher.
- Fix total/per-group/events/clusters semantics everywhere.
- Implement Sensitivity/Criterion inversions for the seven statsmodels-based tests and display the solved values.
- Add `_N` to every type that supports Post Hoc/Sensitivity/Criterion.
- Add reference fixtures from WebPower/TOSTER/exact2x2 and a CI cross-validation job.
- Add property tests: A Priori → Post Hoc round-trip, monotonicity, current-row consistency.

**Exit criteria:** all core calculators match reference A Priori values within 1 subject or 0.5%; every supported mode has a visible solved value and a round-trip test; no calculator uses a total N as a per-group n.

#### Phase 2 — Auxiliary engine and complete modes (2–3 weeks)

**Goal:** curves, tables, MDE, and interpretation tell the same story as the primary result.

- Replace `_compute_power_for_n`, `_solve_sensitivity_n`, `_compute_ncp`, and `_mde_analysis` with the per-test kernel.
- Implement power curves for every test; remove fake distribution plots; implement actual sampling distributions only where the kernel provides them.
- Implement sensitivity tables and heatmaps for every test, with correct effect scaling and the current row equal to A Priori N.
- Implement MDE as the exact inverse of the kernel; hide it where meaningless.
- Implement the remaining five calculators (non-inferiority, mixed ANOVA, polynomial, parametric survival, permutation) or mark them "not yet supported" and remove their modes.
- Implement Compromise properly (solve α given N and cost ratio) or disable it.
- Make dropout/multiple-testing adjustments consistent across all sections.
- Add performance budgets and caching; vectorize curves; move heavy simulation to jobs.

**Exit criteria:** for every calculator/mode, the power curve passes through the achieved power at the reported N; the sensitivity current row equals A Priori N; the MDE at the reported N returns the specified effect; no fake NCP; all default calculations <2 s, worst case <10 s, simulation cancellable.

#### Phase 3 — UI/UX and API (1–2 weeks)

- Render modes from `typeDef.modes`; reset/handle unsupported modes when the type changes.
- Show only the actual solved parameter (per-mode `solve_for`); show all required inputs, including N, pairs, events, clusters, and cost ratio.
- Add units, examples, tooltips, and cross-field validation with inline messages.
- Debounce auto-run (300–500 ms), abort superseded requests, and show a "calculating" state; keep an explicit Calculate button for heavy/simulation runs.
- Render table titles, number formats, and collapsible sections; add a sticky result summary.
- Add "Copy protocol", "Export CSV/PDF", "Send to Output/Reporting", "Save scenario", and "Compare scenarios".
- Add "Use observed effect from the active dataset/analysis" with effect size and CI.
- Improve keyboard/ARIA support and add a result `aria-live` region.
- Fix the effect-size converter labels and add base-rate-aware conversions.

**Exit criteria:** a user can select a test, see only valid modes/inputs, get a labelled result, save/export it, and never sees a stale or unsupported result.

#### Phase 4 — Advanced methods and breadth (3–4 weeks)

Prioritise clinical/research value, reusing the R bundle:

| Area | Method | Implementation |
|---|---|---|
| Group sequential / adaptive | Boundaries, sample size, conditional power | `rpact`/`gsDesign` (Trial Design) |
| Cluster / stepped-wedge | Parallel, stepped-wedge, unequal cluster sizes | WebPower/`swdpwr` (Trial Design) |
| Mixed models / longitudinal | Random-intercept/slope simulation, MMRM | `simr`, WebPower `wp.mmrm` |
| SEM / mediation | RMSEA, indirect effect | WebPower `wp.sem.rmsea`, `wp.mediation` |
| Prediction models | `pmsampsize` | Trial Design |
| Survival | Accrual/follow-up, non-proportional hazards, competing risks | `rpact`, `gsDesign`, simulation |
| ROC/AUC | Obuchowski variance, prevalence, clustered data | `pROC::power.roc.test` |
| Agreement | Kappa with marginal distributions, ICC | Donner/Eliasziw, simulation |
| Bayesian assurance | Prior on effect, probability of success | simulation |
| DOE power | Factorial/RSM power | link to DOE module |
| Precision | CI-width curves, FPC, design effects | new precision kernel |

**Exit criteria:** advanced designs are either implemented and validated or explicitly linked to Trial Design; no duplicate calculators with conflicting methods.

#### Phase 5 — Validation, documentation, release (2 weeks)

- Generate a validation dossier with every calculator/mode and reference source.
- Add methods pages with formulas, assumptions, references, and worked examples.
- Update README/docs counts (derive from code), replace the stale `POWER_AUDIT.md`, and add a changelog.
- Add a "report a problem" link that captures test/mode/params/version.
- Run the full CI matrix (Windows/Linux/macOS), frontend build, and accessibility checks.
- Tag a release with a clear "validated calculators" list and a "beta" list.

**Exit criteria:** all validated calculators pass golden/reference tests; docs match the code; the release notes state exactly what is validated and what is approximate.

### 4.5 Work breakdown by test family

| Family | Work | Tests |
|---|---|---|
| Means | one-sample, paired, two-sample kernels; Post Hoc scaling; exact t distribution; criterion/sensitivity display | WebPower `wp.t`; round-trip; monotonicity |
| Proportions | one-sample formula; two-sample ratio; exact binomial; continuity; risk difference/ratio | WebPower `wp.prop`; exact enumeration |
| ANOVA | one-way total N; two-way df1/df2; RM-ANOVA design; Kruskal/Friedman; noncentral F | WebPower `wp.anova`, `wp.rmanova`; simulation |
| Regression | R²/f²; R² change; logistic (binary/continuous); polynomial | WebPower `wp.regression`, `wp.logistic`; Hsieh |
| Survival | log-rank/Cox events; ratio; median/duration; accrual; HR<1; parametric | `rpact`, `gsDesign`; published formulas |
| Categorical | McNemar; Fisher exact; binomial; kappa; ROC | exact2x2, pROC, simulation |
| Multivariate | MANOVA df/NCP for Pillai/Wilks/HLT/Roy | simulation / `MANOVA.SSRI` if added |
| Clinical | TOST; non-inferiority; cluster; mixed; simulation | TOSTER, WebPower, swdpwr, simr |
| Precision | CI-width curves, FPC, design effect | closed form/exact |
| Auxiliary | curves, distributions, sensitivity, MDE, interpretation, protocol | property tests |
| UI/API | spec filtering, validation, export, jobs | component/e2e tests |

### 4.6 Test strategy

**Backend (`engine/tests_auto/test_power_calculators.py` and related):**

1. **Spec tests** — every type has a label, params, modes, `solve_for` per mode, formula per supported mode, and a kernel; every parameter default is within bounds; no duplicate names; every type has a primary result.
2. **Golden A Priori tests** — reference values from R/published formulas; integer N exact or ±1; power ±0.005.
3. **Round-trip tests** — for every type/mode: A Priori N → Post Hoc power ≈ target; Post Hoc power → A Priori N; Sensitivity effect → Post Hoc power; Criterion α → Post Hoc power; Compromise α → Post Hoc power. Tolerance ±0.01 (Monte Carlo ±CI for simulation).
4. **Auxiliary consistency** — power curve at the reported N = achieved power; sensitivity current row = A Priori N; heatmap current cell = A Priori N; MDE at reported N = input effect; allocation sums to total; dropout adjusted N = ceil(N/(1−d)); no fake NCP.
5. **Monotonicity/property** — power increases with N and effect; required N decreases with effect; N increases with power; N decreases with α; N increases with variance/ICC; no NaN for valid inputs.
6. **Validation/error tests** — invalid combinations produce an `error`/`warning`, not a traceback or 500; boundary values; blank/NaN inputs; number of tests = 0; dropout = 1; α = 0.5; power = 0.999.
7. **Fuzz tests** — random valid parameter combinations for all 34×5 paths; no unhandled exceptions; finite outputs or explicit "not achievable".
8. **Performance tests** — default calculation <2 s; curve <1 s; stress cases bounded; no grid above a cap; simulation cancellable.
9. **Reference harness** — `scripts/generate_power_reference.R` writes JSON fixtures for WebPower/TOSTER/exact2x2/pROC/rpact/gsDesign/pmsampsize/swdpwr/simr; CI runs it (or uses committed fixtures with a version stamp).

**Frontend:**

- `CalculatorPage.test.ts`: mode filtering; solved-parameter visibility; N input for non-A Priori; validation messages; table titles; debounce/abort; converter labels/apply; no stale result.
- Accessibility snapshot: labels, keyboard order, `aria-live`, contrast.
- E2E: select each test, run default, assert a primary result and no console errors.

**Docs:**

- A test that the displayed calculator count equals `len(SPEC["types"])`.
- A test that every type with a mode has a formula and a reference entry.

### 4.7 Migration and compatibility

- Keep the calculator id `power`, the endpoint paths, and existing parameter names where possible.
- Add metadata fields; do not remove or rename result blocks without a deprecation period.
- Saved projects currently do not store calculator scenarios; add a versioned scenario schema for the new "Save scenario" feature.
- If a calculator is temporarily disabled, return a clear `warning`/`status: "not_implemented"` and hide it in the UI rather than returning a wrong number.
- Keep a changelog of corrected values so users can re-run old protocols.

### 4.8 Risks and mitigations

| Risk | Mitigation |
|---|---|
| Formula changes alter previously published recommendations | Publish a correction changelog; label old results; require re-validation |
| R unavailable for advanced references | Keep Python closed-form fallbacks; reference tests can be skipped with a warning in CI if R is absent, but CI should install the bundle |
| Scope creep across 34+ calculators | Prioritise common/clinical tests in Phases 1–2; defer advanced/breadth |
| Performance regressions | Budgets in CI; vectorized kernels; curve caps; jobs |
| UI rewrite destabilises other pages | Keep the calculator page isolated; use component tests |
| Users ignore "beta" | Require an explicit acknowledgement before copying a protocol from an unvalidated calculator |

### 4.9 Success metrics

- 100% of validated calculators have a reference test and a round-trip test.
- 0 unhandled exceptions/NaNs for valid inputs across the fuzz matrix.
- 0 contradictions between primary result and power curve/sensitivity/MDE.
- All default calculations <2 s; worst-case <10 s.
- 0 unsupported modes shown in the UI.
- Documentation counts/formulas/references generated from the spec.
- At least the 20 most-used calculators marked "validated"; the rest clearly "beta".

---

## 5. Appendices

### A. Current mode-support matrix

| Mode | Status today | Required change |
|---|---|---|
| A Priori | Available for all 34; 12+ have wrong or unvalidated values | One kernel, reference tests |
| Post Hoc | 17 types lack N; 2 two-sample types scale N wrong; 5 new types partial | Add N/events/clusters; fix scaling; shared kernel |
| Sensitivity | 17 lack N; 7 statsmodels types don't display the answer; 7 types have no auxiliary solver; 5 new types fake | Implement inversion and display |
| Criterion | 17 lack N; 9+ don't solve/display; statsmodels NaN; TOST always 0.05; 5 new types fake | Implement inversion with robust bracketing |
| Compromise | UI hides N/cost ratio; generic z approximation; 5 new types no-op | Redesign or disable |

### B. Proposed reference fixtures

| Calculator | R/Python reference | Fixture |
|---|---|---|
| t-tests | `WebPower::wp.t` | one/paired/two-sample |
| One/two proportions | `WebPower::wp.prop` | 1p/2p |
| ANOVA | `WebPower::wp.anova` | k=2,3,5 |
| Correlation | `WebPower::wp.correlation` | r=.1,.3,.5 |
| Regression | `WebPower::wp.regression` | f²=.02,.15,.35 |
| Logistic | `WebPower::wp.logistic` + Hsieh | binary predictor |
| RM-ANOVA | `WebPower::wp.rmanova` | between/within/interaction |
| Cluster | `WebPower::wp.crt2arm` | ICC .01,.05,.2 |
| TOST | `TOSTER::power_t_TOST`, `power_twoprop` | means/proportions |
| Fisher | `exact2x2::ss2x2` | p0/p1 grid |
| ROC | `pROC::power.roc.test` | AUC .6,.7,.8 |
| Group sequential | `rpact`, `gsDesign` | k=2,3,5 |
| Survival | `rpact::getSampleSizeSurvival` | HR .5,.7,.8 |
| Prediction | `pmsampsize` | binary/continuous/survival |
| Stepped wedge | `swdpwr` | K=8,12 |
| Mixed simulation | `simr` | random intercept/slope |
| Binomial | exact Python enumeration | p0/p1 grid |
| McNemar | exact enumeration/simulation | p_b/p_c grid |
| Kappa | Donner/Eliasziw or simulation | κ0/κ grid |
| MANOVA | simulation | 2×3, 3×3 |
| Friedman/Kruskal | simulation/noncentral F | small grids |

### C. Immediate hotfix checklist

- [x] Add a visible verification banner (now per-calculator validation badges).
- [x] `_compute_power_for_n`: correct one_sample/paired/Friedman curves.
- [x] Two-sample Post Hoc: `n1 = N/(1+ratio)`; same for two-proportion.
- [x] One-proportion formula.
- [x] Regression f² everywhere.
- [x] Binomial rejection region.
- [x] Mann–Whitney single kernel + correct scaling.
- [x] Log-rank sensitivity/ratio.
- [x] TOST `n2` and Criterion.
- [x] Non-inferiority table/power; mixed/poly N output.
- [x] Interpretation `Power (1−β)`.
- [x] Kappa null-0 guard.
- [x] Hide unsupported modes; add N inputs.
- [x] Cap curve grid; binary search logistic/TOST.
- [x] Add golden/round-trip tests.

### D. Definition of "done" for the upgrade

- All 34 calculators have a declarative spec and one kernel.
- Every supported mode returns a structured primary result and a visible solved value.
- Every calculator has at least one reference test and one round-trip test.
- Power curves, sensitivity tables, MDE, interpretation, and protocol are generated from the same primary result.
- No fake distribution/NCP or silent exception.
- Unsupported modes/parameters are not shown.
- Default calculations run in under 2 seconds; heavy simulation is cancellable.
- Docs, formulas, counts, and references are generated from the spec.
- The validated/beta status is explicit in the UI and release notes.

---

### E. Files reviewed

- `engine/calculators/power.py` — all 4,463 lines.
- `engine/calculators/__init__.py`, `engine/routers/calculators.py`.
- `engine/schemas.py` (`CalculatorRequest`), `engine/results.py` (block/result contract).
- `frontend/src/lib/components/CalculatorPage.svelte` (all 858 lines).
- `frontend/src/lib/api.ts` (`getCalculatorSpec`, `calculate`, `convertEffectSize`).
- `docs/README.md`, `docs/COMPETITIVE_AUDIT.md`, `docs/CRITICAL_REVIEW.md`, `engine/calculators/POWER_AUDIT.md`.
- `.github/workflows/ci.yml`, `engine/tests_auto` (no power tests), frontend tests (no calculator tests).

### F. Evidence summary for the most consequential claims

| Claim | Evidence |
|---|---|
| ANOVA 474 vs 157 | `FTestAnovaPower` returns total N; module multiplies by k; WebPower `wp.anova` = 157.19 |
| One-proportion 170 vs 85 | `NormalIndPower` is two-sample; WebPower `wp.prop(type="1p")` = 84.54 |
| Regression 114 vs 102 | `ncp = r2*n`; WebPower `wp.regression(f2=.1/.9,p1=3)` = 102.12 |
| Binomial 3 vs 74 | module computes acceptance region; exact enumeration = 74 |
| Two-sample Post Hoc .9786 vs .8015 | module passes total N as `nobs1`; `TTestIndPower.power(nobs1=64)` = .8015 |
| Mann–Whitney 68/542/.328 | three kernels: √12+ARE, √3+ARE, √3 no ARE |
| Log-rank 382/96 | sensitivity omits `(r+1)²/r` |
| TOST crash/.05 | `n2` unbound; `except` returns .05 |
| Non-inferiority 25/50 | table uses `n_total//2`; formula computes 50/group |
| Mixed 50 vs ≈156 | table uses input N; power is computed at target N; WebPower = 155.7 |
| Interpretation "adequate" at 14–42% | `_post_process` only reads `"Power"`, five tables use `"Power (1−β)"` |
| Flat curves | `_compute_power_for_n` falls through to `return 0` for one_mean/paired/friedman |
| Fake distribution | `_compute_ncp` returns 2.5 for 21 types |
| 17 types no N | `_TYPES` param lists |
| Logistic 9–58 s | timed with the project venv; linear scan to 300,000 with `ncf` |

---

**Bottom line:** the module has a good UI shell and a useful idea, but its statistical core is not yet trustworthy. Fix the P0s first, then move to a single-kernel architecture with reference tests. Do not present the current A Priori numbers as final without independent verification.

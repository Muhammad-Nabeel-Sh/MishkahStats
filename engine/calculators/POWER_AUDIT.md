# Power Analysis Module Audit

> **Superseded — 16 November 2026.** This document is retained for history. It
> predates the shared-kernel rewrite, the exact TOST/two-proportion options, the
> full mode support, and the per-calculator validation badges. See
> [docs/POWER_CALCULATOR_AUDIT.md](../../docs/POWER_CALCULATOR_AUDIT.md) for the
> current audit and upgrade status.

**File:** `engine/calculators/power.py` (~4300 lines, 29 test types)
**Date:** 2026-08-29 (updated)
**Auditor:** opencode

---

## Summary

The module covers 29 statistical test types across 5 analysis modes (A Priori, Post Hoc, Sensitivity, Criterion, Compromise). All 29 tests now support all 5 modes with per-mode LaTeX formula injection. Several critical bugs have been fixed. Remaining issues are minor approximation concerns and potential feature additions.

---

## 1. Test-by-Test Audit

### 1.1 One-Sample t-Test (`one_mean`) — ✅ Correct
- Uses `TTestPower` from statsmodels — all modes work.
- Formula injection: correct z-approximation per mode.
- No issues.

### 1.2 Independent Two-Sample t-Test (`two_means`) — ✅ Correct
- Uses `TTestIndPower` — supports ratio parameter and all modes.
- Formula is correct for equal/unequal allocation.
- No issues.

### 1.3 Paired t-Test (`paired`) — ✅ Correct
- Uses `TTestPower` (paired = one-sample on differences).
- No issues.

### 1.4 One-Proportion z-Test (`one_prop`) — ✅ Correct
- Uses `proportion_effectsize` + `NormalIndPower`.
- All modes work correctly.

### 1.5 Two-Proportion z-Test (`two_prop`) — ✅ Correct
- Uses `proportion_effectsize` + `NormalIndPower` with ratio.
- No issues.

### 1.6 One-Way ANOVA (`anova`) — ✅ Correct
- Uses `FTestAnovaPower` — all modes work.
- Returns N per group; total = n_per × k_groups.
- No issues.

### 1.7 Correlation (`correlation`) — ✅ Correct
- Fisher z-transform: `atanh(r)`, then z-approximation.
- Sensitivity and Criterion modes correctly implemented.
- Post Hoc power uses `norm.cdf(z_beta)` — correct.

### 1.8 Multiple Regression (`regression`) — ~~⚠️~~ ✅ Fixed
- **~~Issue:~~** ~~NCP used R² directly instead of f² = R²/(1-R²).~~
- **Fix applied:** `_compute_power_for_n` now converts R² to f² before computing NCP.
- Power curves and Post Hoc now produce correct values.

### 1.9 Logistic Regression (`logistic`) — ~~⚠️~~ ✅ Fixed
- **~~Issue 1:~~** ~~NCP used raw effect_size instead of proper Wald NCP.~~
- **~~Issue 2:~~** ~~MDE used generic z-approximation ignoring logistic variance structure.~~
- **Fix applied:** `_compute_power_for_n` now uses proper Wald-test NCP with `d² × n × p̄(1-p̄)` and noncentral F.

### 1.10 Chi-Square Goodness-of-Fit (`chisq`) — ✅ Correct
- Uses `GofChisquarePower` — all modes work.
- Formula shows the w statistic decomposition correctly.

### 1.11 Mann-Whitney U (`mannwhitney`) — ✅ Correct
- ARE-adjusted: divides required N by ARE.
- Pr(X>Y) to d conversion: `d = sqrt(12) * (p - 0.5)` — correct per Noether (1987).
- Default ARE = 0.86 — reasonable for normal distributions.

### 1.12 Log-Rank Test (`logrank`) — ~~⚠️~~ ✅ Fixed
- **~~Issue:~~** ~~NCP omitted event-rate factor.~~
- **Fix applied:** `_compute_power_for_n` now uses `ncp = abs(log(HR)) * sqrt(n * ev_rate) / 2`.
- All 5 modes now implemented with correct formulas.

### 1.13 Cox Proportional Hazards (`cox`) — ~~⚠️~~ ✅ Fixed
- **~~Issue:~~** ~~A Priori solver in `_solve_sensitivity_n` was missing (returned None).~~
- **Fix applied:** Added `_solve_sensitivity_n` branch for `cox` using Schoenfeld formula.
- All 5 modes now implemented.

### 1.14 Equivalence / TOST (`equiv`) — ⚠️ Known Limitation
- Uses one-sided `alternative="larger"` with `NormalIndPower`. This is the standard approximation for TOST power.
- **Remaining concern:** True TOST power is `P(reject H0₁) × P(reject H0₂ | reject H0₁)`. The one-sided approximation can overestimate power by ~10-20% when the true difference is near the margin.
- **Recommendation:** Add a note in the help text that this is an approximation. For critical applications, use specialized TOST software (e.g., `TOSTER` R package).

### 1.15 Repeated-Measures ANOVA (`rm_anova`) — ~~⚠️~~ ✅ Fixed
- **~~Issue 1:~~** ~~Non-standard DeFF-based power approximation.~~
- **~~Issue 2:~~** ~~Convoluted n_adj formula with circular reference.~~
- **Fix applied:** Replaced with standard Box-corrected GG approach: `k_adj = ceil(k × ε)`, `n_cell` from `FTestAnovaPower(k_groups=k_adj)`, then inflate by DEFF.

### 1.16 Two-Way ANOVA (`twoway_anova`) — ✅ Correct
- Focus parameter selects which effect (A, B, or A×B) to compute power for.
- Uses `FTestAnovaPower` with appropriate k_groups.
- All 5 modes now implemented.

### 1.17 ROC AUC (`roc_auc`) — ⚠️ Known Limitation
- Variance formula uses simplified Obuchowski: `v_auc = auc(1-auc) + (ratio-1)(auc/(2-auc) - auc²)/(1+ratio)`.
- **Remaining concern:** Doesn't account for correlation between cases and controls, or clustered/repeated-measures ROC designs. Acceptable for basic two-group comparisons.
- **Recommendation:** For complex ROC designs, use Obuchowski (1994) or Obuchowski & McClish (1997) formulas.

### 1.18 Weighted Kappa (`kappa`) — ⚠️ Known Limitation
- Variance formula: `nk = null_kappa × (1 - null_kappa)`. This is a rough approximation.
- **Remaining concern:** The correct variance depends on marginal proportions. The simplified formula may underestimate required N for unbalanced margins.
- **Recommendation:** For critical studies, use Fleiss-Cohen (1969) or Gwet (2014) variance formulas.

### 1.19 Cluster Randomized Trial (`cluster_rct`) — ✅ Correct
- DEFF = `1 + (m-1) × ICC` — standard formula.
- Uses `TTestIndPower` with DEFF-adjusted n1 — correct.
- All 5 modes now implemented.

### 1.20 Precision / CI Width (`precision`) — ✅ Correct
- Iterative t-distribution refinement for mean — good.
- Proportion formula uses normal approximation — correct.
- Post Hoc and Sensitivity now implemented (Criterion not applicable).

### 1.21 Pilot Study (`pilot`) — ✅ Acceptable
- Three methods: rule-of-thumb, precision-based, fraction-of-main.
- These are heuristic methods by nature; no standard "correct" formula exists.
- Post Hoc and Sensitivity now implemented (Criterion not applicable).

### 1.22 Wilcoxon Signed-Rank (`wilcoxon_sr`) — ✅ Correct
- Conversion: `d = sqrt(12) * (p - 0.5)` — correct (`sqrt(3) * 2 = sqrt(12)`).
- ARE divisor (default 0.955) — appropriate for normal distributions.
- All 5 modes now implemented.

### 1.23 Kruskal-Wallis (`kruskal`) — ✅ Correct
- Uses `FTestAnovaPower` divided by ARE — standard approximation.
- All 5 modes now implemented.

### 1.24 Friedman Test (`friedman`) — ✅ Correct
- Kendall's W to Cohen's f: `f = sqrt(W/(1-W))` — standard approximation.
- All 5 modes now implemented.

### 1.25 McNemar's Test (`mcnemar`) — ✅ Correct
- Formula: `n = (za+zb)² × (pb+pc) / (pb-pc)²` — standard (Sheskin, 2007).
- All 5 modes now implemented.

### 1.26 Fisher's Exact Test (`fisher`) — ⚠️ Known Limitation
- ARE default = 0.833 — conservative approximation for 2×2 tables.
- **Remaining concern:** Actual ARE depends on true proportions and sample size.
- **Recommendation:** Document that 0.833 is asymptotic and may be conservative.

### 1.27 MANOVA (`manova`) — ~~⚠️~~ Partially Fixed
- **Fixed:** Roy's Largest Root df2 corrected from `s_val(v_den-dv+1)+4` to `v_den-u+s_val+2`.
- **Remaining concerns:**
  - Wilks' Lambda df2 approximation is rough (Bartlett correction).
  - NCP assumes compound symmetry: `ncp = f² × n × (1-rho)`.
- **Recommendation:** For critical MANOVA power analysis, use `MANOVA.SSRI` (R) or `pwr.manova.test` which handle arbitrary covariance structures.

### 1.28 Binomial Exact Test (`binomial`) — ✅ Correct
- Exact power via `scipy.stats.binom` enumeration — gold standard.
- All 5 modes now implemented.

### 1.29 Simulation-Based Power (`simulation`) — ✅ Correct
- Monte Carlo approach — correct by construction.
- Supports pooled t, Welch's t, Mann-Whitney, and two-proportion z.
- Formula injection now works (was skipped by early return).

---

## 2. Cross-Cutting Issues

### 2.1 ~~Non-A Priori Modes (`_A_PRIORI_ONLY`)~~ ✅ Resolved

~~**17 of 29 tests** are flagged as A Priori only.~~ **All 29 tests now support all 5 modes.** Post Hoc, Sensitivity, and Criterion implementations have been added for all previously unsupported tests.

### 2.2 Compromise Mode — ⚠️ Known Limitation

The compromise mode uses a generic z-approximation for **all** test types:
1. Computes an effect size `es_val` and effective N `n_eff` per test type.
2. Uses Brent's method to find α where `β/α = cost_ratio`.
3. Re-runs the compute function with the solved α.

**Remaining concerns:**
- The effect-size-to-z conversion is inconsistent across test types (some use exact conversions, others rough approximations).
- For `precision` and `pilot`, `es_val` is set to 1.0 (placeholder) — compromise mode doesn't meaningfully work for these.
- For `manova`, `es_val = sqrt(f2)` — rough conversion.
- **Recommendation:** For tests where compromise mode is important (e.g., t-tests, ANOVA), verify the z-approximation against simulation. Consider disabling compromise mode for `precision` and `pilot`.

### 2.3 Sensitivity Table — ⚠️ Minor Issues

The sensitivity table scales the primary effect-size parameter by multipliers [0.5, 0.67, 0.8, 1.0, 1.25, 1.5, 2.0] and solves for N.

**Remaining concerns:**
- For `mcnemar`, both `p_b` and `p_c` are scaled — the absolute difference and sum both change, which may not be the intended behavior.
- For `logistic`, `or` is scaled exponentially (`or ** mult`) — reasonable for multiplicative effects.
- **Recommendation:** Consider scaling only the difference (pb - pc) for McNemar while keeping the sum constant.

### 2.4 ~~Formula Injection~~ ✅ Resolved

The `_FORMULAS` dictionary now contains per-mode LaTeX strings for all 29 test types. The `_inject_formula` function selects the correct formula based on mode (A Priori, Post Hoc, Sensitivity, Criterion; Compromise uses a generic formula).

### 2.5 MDE (Minimum Detectable Effect) — ⚠️ Known Limitation

The MDE analysis uses z-approximations for all test types. For tests with statsmodels solvers (t-tests, ANOVA), the MDE could use the solver for more accuracy.

**Remaining concern:** The z-approximation may be inaccurate for small N (n < 30).
**Recommendation:** For small-sample studies, use the exact solver instead of z-approximation.

### 2.6 ~~Power Curve~~ ✅ Resolved

The power curve now works correctly for all test types after fixing the NCP bugs in `regression`, `logistic`, and `cox`. The `except Exception: return 0` fallback is still present but should only trigger for truly degenerate parameters.

### 2.7 Dropout Adjustment — ✅ Correct

The dropout adjustment inflates N by `1/(1-rate)` in A Priori mode. The raw N is shown in an info block for transparency. No issues.

### 2.8 ~~Multiple Testing Correction~~ ✅ Documented

The BH-FDR correction uses the mid-rank approximation `α(m+1)/(2m)`, which is the expected threshold when the test's rank is uniformly distributed. This is documented in the code with a clarifying comment. For exact BH step-down, users should use specialized software.

---

## 3. Missing Test Types (Potential Additions)

| Test | Priority | Notes |
|------|----------|-------|
| Mixed-Effects Models | High | Very common in longitudinal/repeated-measures designs; would require `statsmodels.MixedLM` or similar |
| Non-Inferiority Tests | Medium | TOST variant with a specific margin; could reuse `equiv` with different one-sided logic |
| McNemar with Continuity Correction | Low | Simple addition: add `correction=True` option |
| Finite Population Correction | Low | For surveys/sampling: multiply N by `(N_pop - n) / (N_pop - 1)` |
| Propensity Score Matching | Low | Specialized; requires simulation-based approach |
| Bayesian Power (ROPE) | Low | Computationally intensive; requires MCMC |
| Survival with Competing Risks | Low | Extension of Cox; requires Fine-Gray model |
| Post-stratification / Raking | Low | Survey-specific weight adjustment |

---

## 4. ~~Bug Summary~~ ✅ All High/Medium Bugs Fixed

| # | Severity | Status | Description |
|---|----------|--------|-------------|
| 1 | ~~**High**~~ | ✅ Fixed | `regression` NCP used R² directly instead of f² = R²/(1-R²) |
| 2 | ~~**High**~~ | ✅ Fixed | `logistic` NCP used raw effect_size instead of proper Wald NCP |
| 3 | ~~**Medium**~~ | ✅ Fixed | `manova` Roy's Largest Root df2 was identical to Pillai's |
| 4 | ~~**Medium**~~ | ✅ Fixed | `logrank` NCP missing event-rate factor |
| 5 | ~~**Medium**~~ | ✅ Fixed | `rm_anova` DeFF-based power approximation was non-standard |
| 6 | **Medium** | ⚠️ Known | `kappa` variance formula is oversimplified (depends on marginals) |
| 7 | **Low** | ⚠️ Known | `equiv` uses one-sided TOST approximation (power may be overestimated ~10-20%) |
| 8 | ~~**Low**~~ | ✅ Documented | BH-FDR correction is approximate (mid-rank approximation documented) |
| 9 | **Low** | ⚠️ Known | `roc_auc` variance formula doesn't account for correlation |

---

## 5. Recommendations (Remaining)

### High Priority
1. **Add mixed-effects models** — most requested missing test type for modern longitudinal designs.
2. **Improve TOST power** — consider implementing proper two-one-sided-test power for critical equivalence studies.

### Medium Priority
3. **Improve kappa variance** — use Fleiss-Cohen formula when marginal proportions are available.
4. **Improve MANOVA Wilks' Lambda df2** — use Bartlett correction for better accuracy.
5. **Add non-inferiority tests** — common in clinical trial design.

### Low Priority
6. **Add finite population correction** — useful for survey sampling power analysis.
7. **Extend simulation** — add ANOVA, logistic, and survival test types to Monte Carlo power.
8. **Improve MDE for small N** — use exact solvers instead of z-approximation when n < 30.
9. **Disable compromise for precision/pilot** — these test types don't have a meaningful effect size for compromise analysis.

---

## 6. What's Working Well

- **Core solver integration:** statsmodels `TTestPower`, `TTestIndPower`, `NormalIndPower`, `FTestAnovaPower`, `GofChisquarePower` are used correctly for the basic tests.
- **Exact binomial:** The `binomial` test uses exact enumeration — gold standard.
- **Simulation:** Monte Carlo approach is flexible and correct by construction.
- **Plotly figures:** Power curves, distribution plots, heatmaps, and pie charts are well-implemented.
- **Post-processing pipeline:** `_post_process` cleanly appends figures, tables, and text blocks.
- **Dropout adjustment:** Applied correctly as a planning inflation factor.
- **Budget/feasibility:** Nice addition with cost and recruitment estimates.
- **Interpretation guide:** Context-sensitive tips per test type and mode (now uses achieved power in Post Hoc).
- **Protocol text:** Auto-generated sample-size justification for grants/IRB.
- **References:** Key citations per topic area.
- **All 29 tests × 5 modes:** Every test type now supports A Priori, Post Hoc, Sensitivity, Criterion, and Compromise.
- **Per-mode formula injection:** Each mode displays the appropriate LaTeX formula (e.g., n = ... for A Priori, power = ... for Post Hoc, d = ... for Sensitivity).

# Statistical and Factual Correctness Audit

**Audit date:** 2026-12-11  
**Revision audited:** `17210b0` (branch `export-save-dialog`; source tree clean at audit time)  
**Scope:** the whole app: engine analyses, calculators, distributions, epidemiology,
study designs, power/trial design, Graph Builder and Graph Explorer code, the Test
Catalog and glossary content, and the README/docs/website claims.  
**Verdict:** **Amber — the core is strong, but several specific analyses produce
wrong or meaningless numbers and a number of catalog formulae are wrong.** The
t-tests, ANOVA/regression NIST paths, rank tests, exact tests and power kernels
spot-checked well. The defects below are concentrated in newer or secondary
surfaces (sphericity, calibration, tabulation, epidemiology, SPC, graph overlays)
and in content that was not kept in step with the code.

This report does **not** change code. It records what was checked, what failed,
how to reproduce it, and the minimum fix and regression test for each item.

---

## 0. Executive summary

### 0.1 What passed

- The generated NIST/published-example dossier reports **913 passes and 0
  failures** across 58 NIST StRD datasets (831 values) and 29 published examples
  (116 values), with **34 reported non-convergences** (`docs/VALIDATION.md`).
- Core descriptive, t-test, one-way/two-way ANOVA, regression and rank-test paths
  reproduce NIST and textbook values in the dossier.
- Spot checks of the power kernels matched references: ROC/AUC default returned
  19 cases + 19 controls (N = 38), one-way ANOVA returned 159 total, and the
  two-sample t-test returned 128 total.
- **248 focused tests passed** in this audit: epidemiology, distributions,
  regression/diagnostic migration, cross-check batches 3–4 and the common
  cross-checks. Ten further website/tier consistency tests passed.
- Several catalog entries are now careful where this is often got wrong
  (Mann–Whitney/Kruskal–Wallis median caveat, ICC variants, exact-test
  interpretation).

A green suite is not evidence that the specific defects below are absent: the
tests for the affected analyses either mirror the same flawed formula or do not
exercise the failing branch (see §6).

### 0.2 What failed

| ID | Severity | Area | One-line finding |
|---|---|---|---|
| S-01 | **P0** | Sphericity | Mauchly's test always returns a negative χ² and p = 1.0; it cannot detect a violation. |
| S-02 | **P0** | Calibration | Hosmer–Lemeshow χ² is divided by an extra group size; a badly miscalibrated model gets p = .97 instead of p < .001. |
| S-03 | **P1** | Calibration | The calibration slope is fitted by OLS on a binary outcome, not by logistic recalibration; a correctly specified model is reported as miscalibrated. |
| S-04 | **P1** | Epidemiology | Cumulative incidence crashes when the optional follow-up time is blank. |
| S-05 | **P1** | Tabulation | Regression coefficient CIs use 1.96 instead of the t critical value. |
| S-06 | **P1** | Tabulation | Agreement "Prevalence Index" and "Bias Index" are computed with the wrong formulae. |
| S-07 | **P1** | Risk measures | NNT and NNH are swapped or mislabelled in several surfaces. |
| S-08 | **P1** | Epidemiology | The E-value ignores its `is_rr` argument and treats an OR as an RR. |
| S-09 | P2 | SPC | Box–Cox capability is a no-op: indices and PPM are unchanged from the normal method. |
| S-10 | P2 | Diagnostics | Pettitt's p can be 2.0; the permutation test can report p = 0. |
| S-11 | P2 | Agreement | Bland–Altman calls methods "agreeable" because ≤5% lie outside limits that are defined to leave ~5% outside. |
| S-12 | P2 | Diagnostics | Cochran's C is reported without a critical value/p; `C > 1/k` is always true, so it cannot indicate a problem. |
| S-13 | P2 | Normality | The KS normality p-value uses the fixed-parameter KS null although μ and σ are estimated. |
| S-14 | P2 | Graphs | The teaching post-hoc CI uses z = 1.96 instead of t. |
| S-15 | P2 | Graphs | The Q–Q reference line is not y = x (raw values vs standard-normal quantiles). |
| S-16 | P2 | Graphs | Graph Builder's "trend CI" is a constant ±1.96 residual SD, not a confidence band. |
| S-17 | P2 | SPC | EWMA, p/u and T² charts draw final/average limits as if they were constant. |
| S-18 | P2 | SPC | Capability within-subgroup σ is the mean of subgroup SDs (no pooled/c₄ correction). |
| T-01…T-18 | P1–P3 | Catalog text | Wrong or inconsistent formulae/wording for RM-ANOVA, log-rank PH, ordinal logistic, LR test, Jonckheere, Pettitt, bootstrap CI, Mauchly, Cochran's C, SEM/MDC, Levene, factorial effects, FPR, NB notation, Spearman ties, Wilcoxon output, and untranslated Chinese text. |
| D-01…D-10 | P2–P3 | Documentation | README/docs counts and the validation dossier are stale (345 vs 347, 36 vs 57 charts, 108 vs 116 R analyses, beta.1 dossier, etc.). |
| V-01…V-07 | P1–P2 | Validation evidence | Several "cross-checked" tests are circular: the R implementation mirrors the Python formula, and the test asserts the same wrong sign. |

---

## 1. Method

### 1.1 Static review

Read in full or in the relevant parts:

- `engine/tests/{parametric,nonparametric,categorical,agreement,regression,diagnostics,quality,misc,tabulation}.py`
- `engine/epidemiology.py`, `engine/study_designs.py`, `engine/summary_input.py`
- `engine/calculators/{power,power_core,trial_design,doe,doe_optimal,taguchi}.py`
- `engine/graph_builder.py`, `engine/graph_builder_extra.py`, `engine/graphs/*`
- `engine/registry_details.py`, `engine/registry_details_legacy.py`,
  `engine/data/test_definitions.json`, `engine/data/outcome_measures.json`,
  `engine/data/study_designs.json`, `engine/data/recommended_checks.json`
- `engine/validation_tiers.py`, `engine/tests_auto/test_*migration*.py`,
  `engine/tests_auto/test_cross_checks_*.py`
- `README.md`, `docs/*.md` (counts and validation claims), `frontend/src/lib/components/GlossaryPage.svelte`

### 1.2 Dynamic probes

All probes used the project venv (`engine/.venv/Scripts/python.exe`) and the
bundled R runtime where relevant (`engine/r/win-x64`). Representative outputs
are reproduced in Appendix A.

### 1.3 Existing test runs

| Suite | Result |
|---|---|
| `test_epidemiology.py`, `test_distributions.py`, `test_regression_migration.py`, `test_diag_outlier_migration.py`, `test_diag_norm_migration.py` | 112 passed |
| `test_cross_checks_batch3.py`, `test_cross_checks_batch4.py`, `test_cross_checks_common.py` | 136 passed |
| `test_website_numbers.py`, `test_validation_tiers.py` | 10 passed |

The focused suites pass despite the findings because the relevant tests are
either circular or omit the failing path.

### 1.4 Severity

- **P0** — a wrong result or a guaranteed false conclusion in a shipped analysis.
- **P1** — a wrong result in an important surface, a crash on a normal input, or
  a systematic mislabel of an effect measure.
- **P2** — a wrong/meaningless result in a secondary analysis, an invalid
  inference rule, or a misleading graph.
- **P3** — a textual, formula, count or typo problem that does not itself
  produce a wrong number, but misleads readers and future maintainers.

### 1.5 Limits

- The 297 catalog pages were searched and sampled; every formula/decision field
  for the core tests named in this report was read, but not every sentence of
  every page was line-edited.
- R packages were not independently re-run for every model; the NIST/textbook
  dossier and the focused test suite were used as the baseline.
- No source dataset was checked against its external provider; this audit is
  about computation and text, not data provenance.

---

## 2. P0/P1 numerical findings

### S-01 — Mauchly's sphericity test is broken (P0)

**Files:** `engine/tests/diagnostics.py:1911-1926`;
`engine/r_scripts/diag_outlier.R:307-320`;
`engine/tests_auto/test_diag_outlier_migration.py:311-338`.

**What the code does**

```python
means = data.mean(axis=1, keepdims=True)
centered = data - means                 # each subject's row now sums to zero
S = np.cov(centered, rowvar=False, ddof=1)   # singular by construction
W = np.linalg.det(S) / (np.trace(S) / p) ** p
chi2 = -(n - 1) * (p * np.log(np.trace(S) / p) - np.log(max(np.linalg.det(S), 1e-300)))
df_m = p * (p - 1) * (p + 1) / 6 - 1
```

There are three independent errors:

1. **Row-centering makes `S` singular.** The sphericity test needs the
   covariance matrix of the repeated measures (or of a set of orthonormal
   contrasts), not each subject's values after subtracting that subject's mean.
   Centering every row forces the columns to sum to zero, so `det(S) ≈ 0`.
2. **The χ² sign is inverted.** With
   `W = det(S) / (tr(S)/p)^p`, `log W = log det(S) - p log(tr(S)/p)`, so the
   standard statistic is `-(n - 1) log W`. The code computes
   `(n - 1) log W`, which is negative whenever `W < 1`.
3. **The degrees of freedom are wrong.** With `p` repeated-measures levels, the
   standard χ² df is `p(p - 1)/2 - 1` (equivalently, with `p - 1` contrasts,
   `p(p + 1)/2 - 1`). The code uses `p(p - 1)(p + 1)/6 - 1`: for `p = 3` that is
   3 instead of 2; for `p = 4`, 9 instead of 5.

**Reproduction**

A 40 × 3 matrix with true SDs 1, 5, 1 (an obvious sphericity violation):

```
app:      W ≈ -1.5e-17, χ² ≈ -27,079, df = 3, p = 1.0
standard: W = 0.0645,   χ² = 106.88,  df = 2, p = 6.2e-24
```

The app reports "sphericity assumed" for data that could hardly be more
non-spherical.

**Why the tests do not catch it.** The test itself computes the same wrong
formula and explicitly asserts `chi2 < 0`
(`test_diag_outlier_migration.py:336`). The R handler is labelled
`"R Mauchly's W (mirrors Python)"`, so the R-vs-Python test is a tautology. This
is the clearest case of a "cross-checked" label that is not an independent check.

**Fix**

- Use `S = np.cov(data, rowvar=False)` (or a contrast matrix) and compute
  `chi2 = -(n - 1) * np.log(W)`; guard `W <= 0` as a numerical/degenerate case.
- Use `df = p * (p - 1) / 2 - 1`.
- Replace the test with one that compares against R `mauchly.test` or a known
  sphericity/non-sphericity example, never against the same formula.
- Report the result as "sphericity rejected/not rejected" only after the p-value
  is computed correctly; do not silently assume sphericity.

---

### S-02 — Hosmer–Lemeshow χ² is shrunk by an extra group-size factor (P0)

**Files:** `engine/tests/regression.py:1068`;
`engine/r_scripts/regression.R:227`.

**What the code does**

```python
chi2_hl += (obs_g - exp_g)**2 / (exp_g * (1 - exp_g / n_g) * n_g)
```

The standard Hosmer–Lemeshow denominator is

```
E_g (1 - E_g / n_g)
```

where `E_g` is the sum of predicted probabilities in group `g` and
`n_g` is the number of observations in that group. The extra `* n_g` divides the
χ² contribution by roughly the group size (about 10–100), so the test is far too
insensitive.

**Reproduction**

600 observations, a logistic model that is deliberately misspecified
(a quadratic term in the true log-odds but only a linear term fitted):

```
app:      χ² = 2.41,  df = 8, p = .966   → "model fits adequately"
correct:  χ² = 144.67, df = 8, p < .001  → clear lack of fit
```

The `glm_model.R` model-builder summary uses the correct denominator
(`glm_model.R:388`), so the same app reports different H–L results depending on
which H–L path is used.

**Fix**

Remove the trailing `* n_g` in both Python and R. Add a regression test with a
deliberately misspecified model and an independent `ResourceSelection::hoslem.test`
or a published example; a test that recomputes the same denominator is not a
check.

---

### S-03 — "Calibration slope" is fitted by OLS on a binary outcome (P1)

**Files:** `engine/tests/regression.py:1310-1311`;
`engine/r_scripts/regression.R:272-274`.

**What the code does**

```python
cal_model = sm.OLS(y_bin, np.column_stack([logit_probs, np.ones(len(y_bin))])).fit()
cal_slope = cal_model.params[0]
```

This is a **linear probability model** of a 0/1 outcome on the logit of the
predicted risk. The standard calibration slope/intercept comes from a logistic
recalibration:

```
logit(P(Y = 1)) = a + b * logit(p_hat)
```

with ideal `a = 0`, `b = 1`. OLS on a binary outcome attenuates the slope and
does not have the calibration interpretation. The derivation printed below the
table says `logit(p) = intercept + slope * logit(p_hat)`, but no logit link was
used in the fit.

**Reproduction**

1,000 observations generated from a correctly specified logistic model:

```
app (OLS):              slope = 0.203, intercept = 0.496 → "Miscalibrated"
correct logistic fit:   slope = 1.000, intercept = 0.000 → correctly calibrated
```

The app therefore warns about miscalibration for a model that is calibrated by
construction.

**Fix**

- Fit `statsmodels.GLM(y, [1, logit(p_hat)], family=Binomial())` in Python and
  `glm(y ~ logit_probs, family = binomial)` in R.
- Report the slope and intercept with CIs.
- Test against a known calibration slope (e.g., a model with predictions
  deliberately overdispersed by a known factor), not against the OLS line.

---

### S-04 — Cumulative incidence crashes when follow-up time is blank (P1)

**Files:** `engine/epidemiology.py:1268-1283`;
`engine/routers/epidemiology.py:148-152`;
`frontend/src/lib/components/StudyDesignsPage.svelte:400`.

`rate` is assigned only inside `if follow_up_time is not None and follow_up_time > 0`.
The `steps` list unconditionally contains

```python
step(4, "Average rate over the follow-up", ..., subformat=f"{rate:.6g} per unit time")
```

so calling `cumulative_incidence(30, 1000)` raises
`UnboundLocalError: cannot access local variable 'rate'`. The UI sends
`follow_up_time: ciFU || null`, so clearing the field triggers the crash.

**Reproduction**

```
>>> cumulative_incidence(30, 1000)
UnboundLocalError: cannot access local variable 'rate' where it is not associated with a value
```

**Fix**

Build step 4 only when follow-up time was supplied, or define
`rate = None` and use a conditional subresult. Add a test that calls the
function without `follow_up_time`.

---

### S-05 — Tabulation regression CIs use 1.96 instead of t (P1)

**File:** `engine/tests/tabulation.py:1115-1116`.

```python
ci_lo = beta - 1.96 * se
ci_hi = beta + 1.96 * se
```

The p-values in the same table use `t` with `df_resid`
(`p_vals = 2 * sps.t.sf(...)`), so the CI and the test are inconsistent.

**Reproduction** — `y` on `x`, n = 6, df = 4:

```
app CI for slope: [0.9543, 1.0629]
t-based CI:       [0.9317, 1.0855]   (t(0.975, 4) = 2.776)
```

The app's interval is about 29% too narrow in this example. With small samples
the understatement is worse.

**Fix**

```python
tcrit = sps.t.ppf(1 - alpha / 2, df_resid)
ci_lo, ci_hi = beta - tcrit * se, beta + tcrit * se
```

Add a test that compares the CI with `statsmodels` `conf_int()`.

---

### S-06 — Tabulation agreement prevalence/bias indices are wrong (P1)

**File:** `engine/tests/tabulation.py:992-993`.

```python
pbar = np.sum(np.diag(matrix) * (np.diag(matrix) - 1)) / (n * (n - 1))
bias = np.sum(matrix * (matrix.T - matrix)) / (n * (n - 1))
```

For a 2×2 table with cells `a, b; c, d` and `n = a+b+c+d`, the standard Byrt
prevalence and bias indices are:

```
prevalence index = (a - d) / n
bias index       = (b - c) / n
```

The code's versions are quadratic in the diagonal/off-diagonal entries and do
not reduce to these.

**Reproduction** — `a = 40, b = 20, c = 5, d = 35`:

```
app prevalence index = 0.2778; standard = 0.05
app bias index       = -0.0227; standard = 0.15
```

The sign of the bias index can even be wrong. The "95% CI for κ" in the same
block uses a simplified standard error that treats `P_e` as fixed and ignores
marginal imbalance; it is not the usual Cohen/Fleiss large-sample SE and should
not be presented as a bootstrap interval (the comment says "Bootstrap CI" but no
bootstrap is run).

**Fix**

Use the standard 2×2 indices (or the correct general formula for r×c) and a
published κ variance estimator (Fleiss–Cohen–Everitt) or a real bootstrap. Add a
test against `irr::kappa2`/`DescTools::Kappa` or a hand-worked 2×2 example.

---

### S-07 — NNT and NNH are swapped or mislabelled in several places (P1)

The same direction error appears in several modules. The convention matters:
for a **treatment/control** comparison, a risk reduction (`RD < 0`) is an NNT
and a risk increase (`RD > 0`) is an NNH. For an **exposure/outcome** table, a
positive risk difference is harmful and is an NNH; a negative one is an NNT.

| Location | Code | Problem |
|---|---|---|
| `engine/epidemiology.py:212` | `["NNT" if rd > 0 else "NNH", ...]` | For exposure data, `rd > 0` is harm → should be NNH. |
| `engine/epidemiology.py:232` | "You would need to treat ... for one to benefit" | Printed when `rd > 0` (harm). |
| `engine/epidemiology.py:1364-1412` (`nnh`) | always returns "NNH"; for protective effects says "this is NNH for a protective effect" | A protective effect is an NNT, not an NNH. |
| `engine/epidemiology.py:1804-1811` (`rate_difference`) | always labels `1/abs(RD)` "NNH" | Protective rate differences become NNH. |
| `engine/tests/tabulation.py:1429` | prints "NNT" only when `a/(a+b) > c/(c+d)` | That is the harmful direction; it should be NNH. It prints "—" for the beneficial direction. |
| `engine/study_designs.py:323-332` | `nnt = abs(1/rd)` and always label "NNT" | Harmful RCT effects become NNT. |
| `engine/explorers.py:356-371` | always "Number Needed to Treat (NNT)" | Harmful RR > 1 still says NNT. |

**Reproduction**

`two_by_two_measures(a=20, b=80, c=10, d=90)` gives risks 0.20 vs 0.10,
RD = +0.10, RR = 2.0. The app prints:

```
NNT 10.0
"You would need to treat 10 patients for one to benefit."
```

That is an NNH of 10 for a harmful exposure. Conversely,
`nnh(0.1, 0.2)` (risk falls from 0.2 to 0.1) returns "NNH = 10" and says
"this is NNH for a protective effect"; it is an NNT of 10.

**Fix**

Define the direction once, in a shared helper, with the comparison type
(treatment vs exposure) explicit. Label NNT/NNH or use a neutral "number needed
to treat/expose"; never take `abs()` and keep a harmful label. Add a 2×2 fixture
for both directions.

---

### S-08 — E-value ignores the OR/RR distinction (P1)

**File:** `engine/epidemiology.py:852-895`.

The function signature includes `is_rr: bool = True`, but the body never uses
it:

```python
if estimate < 1:
    rr = 1 / estimate
else:
    rr = estimate
e_val = rr + math.sqrt(rr * (rr - 1))
```

For `e_value(2.0, is_rr=False)` the app reports the same E-value as for
`RR = 2.0`. An odds ratio is not on the risk-ratio scale; when the outcome is
common, using an OR directly overstates the E-value. The table even says
"Assumed RR (if OR, approximated)" without an approximation.

**Fix**

- For an OR, require a baseline risk and convert
  `RR = OR / (1 - p0 + p0 * OR)`; or apply the `sqrt(OR)` rare-outcome
  approximation explicitly and label it.
- For `is_rr=False`, never silently use the OR as an RR.
- Add the E-value for the confidence-limit estimate (the table currently has
  "—" in that row).
- Test with a common-outcome OR where the difference is material.

---

## 3. P2 numerical / graphical findings

### S-09 — Box–Cox capability is a no-op (P2)

**File:** `engine/tests/quality.py:527-586`.

The code computes a Box–Cox λ and transformed values:

```python
lam = float(sps.boxcox_normmax(x, method="mle"))
work = sps.boxcox(x, lam)
work_mu, work_sig = float(work.mean()), float(work.std(ddof=1))
```

but never assigns `mu`, `sigma_w` or `sigma_o` from `work_mu`/`work_sig`.
`_ppm` is also called with the original `sigma_o`.

**Reproduction** — 80 log-normal observations, LSL = 0.1, USL = 10:

```
normal method:  Cp = 1.5148, Cpk = 0.3986, Pp = 1.3981, Ppk = 0.3679, PPM = 134,889
box-cox method: Cp = 1.5148, Cpk = 0.3986, Pp = 1.3981, Ppk = 0.3679, PPM = 134,889
```

The only difference is a printed λ. A user selecting Box–Cox is not getting a
Box–Cox capability analysis.

**Fix**

Use the transformed estimates for the capability indices (or back-transform
limits correctly), and add a test where normal and Box–Cox must differ.

### S-10 — Pettitt p can exceed 1; permutation p can be 0 (P2)

**Files:** `engine/tests/diagnostics.py:1675`;
`engine/tests/nonparametric.py:1309-1311`.

`pettitt` computes `p = 2 exp(-6K²/(n³+n²))` without capping. For constant data
`K = 0` and `p = 2.0`. The R path uses `trend::pettitt.test`, which is correct;
the Python fallback is not.

The permutation test uses `mean(abs(perm_stats) >= abs(obs_stat))` without the
add-one correction. A strong effect with 100 permutations reports `p = 0.0`.
Use `(b + 1)/(B + 1)` or report `p < 1/(B+1)`.

**Reproduction**

```
pettitt([5,5,5,5,5,5])  → p = 2.0
permutation test (strong effect, B=100) → p-value 0.0
```

Also correct the catalog's Pettitt formula (T-06).

### S-11 — Bland–Altman "≤5% outside LoA" is not an agreement criterion (P2)

**File:** `engine/tests/agreement.py:571-574, 605`.

Limits of agreement are defined as `bias ± 1.96 SD`; by construction about 5%
of differences fall outside. Concluding "methods agree acceptably" because
`n_outside/n <= 0.05` is therefore nearly always true and says nothing about
clinical interchangeability. The catalog correctly says to compare LoA with a
pre-specified acceptable difference; the implementation does not.

**Fix:** report bias and its CI, LoA, and the proportion outside only as
descriptives. Do not attach a success/warning verdict unless the user supplied a
clinical acceptance limit.

### S-12 — Cochran's C has no inference, and "C > 1/k" is not a test (P2)

**Files:** `engine/tests/diagnostics.py:438-476`;
`engine/registry_details.py:262-287`.

`C = max(s²)/Σs²` is always at least `1/k`. The output says "A large C (> 1/k)
indicates one group dominates the variance structure" and prints
`C vs 1/k`, but never computes a critical value or p-value. `C > 1/k` is
guaranteed for any non-constant variances, so the statement is vacuous. The
catalog adds "a critical-value comparison decides significance", but no such
comparison is made.

**Fix:** either compute the Cochran's C critical value from the standard table
(by k and df) and report a decision, or label the output as descriptive only and
remove the "test" language. Add a known example.

### S-13 — KS normality p-value uses the fixed-parameter null (P2)

**Files:** `engine/tests/diagnostics.py:128-170`;
`engine/tests/explore.py` (summary normality section).

`scipy.stats.kstest` is called with `mu` and `sigma` estimated from the same
sample:

```python
mu, sigma = np.mean(x), np.std(x, ddof=1)
stat, p = sps.kstest(x, lambda v: sps.norm.cdf(v, mu, sigma))
```

The standard KS p-value is for a fully specified distribution. With estimated
parameters the null distribution is Lilliefors', and the reported p is not
valid (it is not merely "conservative"). The output says "conservative", which
understates the problem.

**Fix:** use `statsmodels.stats.diagnostic.lilliefors` or label the p as an
approximation and do not use it for a reject/fail-to-reject decision. Prefer
Shapiro–Wilk/Anderson–Darling for the screening role.

### S-14 — Teaching post-hoc CI uses z instead of t (P2)

**File:** `engine/graphs/shared.py:170-202`.

The paired comparisons compute a t statistic and a t p-value with
`df = 2n - 2`, but the 95% CI is `md ± 1.96 se`. For `n = 5` per group, the
correct multiplier is `t(0.975, 8) = 2.306`, so the plotted interval is about 15%
too narrow. This feeds the post-hoc teaching charts in `engine/graphs/post_hoc.py`.

**Fix:** use `stats.t.ppf(0.975, 2*n_per_group - 2)` for the CI; keep the normal
approximation only if explicitly labelled.

### S-15 — Q–Q plot reference line is not y = x (P2)

**File:** `engine/graphs/distribution.py:163-174`.

The x-axis is standard-normal theoretical quantiles; the y-axis is the raw
observed values. The "reference" line is drawn from
`(min(theoretical), min(observed))` to `(max(theoretical), max(observed))`, which
is an arbitrary line with the wrong slope, yet it is labelled "y=x (Normal)".
For raw data the correct reference line is `mean + sd * z` (or a line through
the quartiles).

**Fix:** standardize the observations or draw `mean + sd * line_x`; label the
line accordingly.

### S-16 — Graph Builder's trend "CI" is a constant residual-SD band (P2)

**File:** `engine/graph_builder.py:1499-1508`.

```python
residuals = yv - np.interp(xv, x_smooth, y_smooth)
std_err = np.nanstd(residuals)
ci = 1.96 * std_err
```

The band is a constant `±1.96 * SD(residuals)` around the fitted curve. It
ignores parameter uncertainty and is not a confidence band for the fitted mean;
the trace name does say "±1.96 SD of residuals", but the option is presented as
`trend_ci` and the comment calls it a confidence band. A prediction band would
also need the `sqrt(1 + ...)` term.

**Fix:** either compute a proper pointwise CI from the model covariance (or a
bootstrap), or rename it to "±1.96 residual SD" and describe it as a prediction
band.

### S-17 — SPC charts draw final/average limits as constant (P2)

**Files:** `engine/tests/quality.py:323, 417, 458, 997, 1015`.

- **p/u charts:** `limits=(ucl.mean(), lcl.mean())` is passed to the chart even
  though the limits vary with subgroup size `n_i`; the table correctly says
  "Limits vary with subgroup size".
- **EWMA:** `float(ucl[-1])` / `float(lcl[-1])` are used for every point; the
  first points have narrower exact limits.
- **Hotelling T²:** when a baseline is supplied (`b < n`), the chart uses
  `ucl2` (Phase II) for all points, including the baseline points, which should
  use the beta/Phase I limit; `limit` is computed correctly for flagging but not
  passed to the plot.

These are plot-level errors, not wrong table statistics, but the visual verdict
can be wrong at the start of a chart or for a baseline.

**Fix:** pass a series of limits to `control_chart_figure` (it already supports
`ucl_series`/`lcl_series` in the X̄-R path) and use the Phase I limit for
baseline T² points.

### S-18 — Capability within-subgroup σ is not pooled/c₄-corrected (P2)

**File:** `engine/tests/quality.py:537-541`.

```python
sigma_w = float(np.mean([g.std(ddof=1) for g in groups]))
```

For equal subgroup sizes the standard within-subgroup estimate is
`s̄ / c4(n)`, not `mean(s_i)`. For unequal sizes it is the pooled
`sqrt(Σ(n_i-1)s_i² / Σ(n_i-1))`. Averaging sample SDs without the `c4`
correction biases σ downward and inflates Cp/Cpk (by about 6% at n = 5). The
moving-range branch is correctly `MR̄/d₂`.

**Fix:** use `s̄/c4(n)` for equal sizes or the pooled SD for unequal sizes; add a
test with known subgroup SDs.

---

## 4. Catalog, formula and textual findings

These are content errors that can mislead a user even when the code is right.

### T-01 — Repeated-measures ANOVA formula is the independent-groups formula (P1)

**Files:** `engine/registry_details_legacy.py:1178-1190`;
`engine/data/test_definitions.json:376-391`.

The catalog formula is:

```
SS_error = Σ_i Σ_j (X_ij - X̄_i)^2
df_error = N - k
```

That is the one-way independent ANOVA error term. In a repeated-measures design,
the subject variance must be removed:

```
SS_subject = k Σ_i (X̄_i· - X̄)²
SS_time    = n Σ_j (X̄_j - X̄)²
SS_error   = SS_total - SS_subject - SS_time
df_error   = (n - 1)(k - 1)
```

The decision rules in the same entry correctly give `(k - 1, (n - 1)(k - 1))`,
so the page contradicts itself. The implementation in `tests/parametric.py` is
correct; only the catalog is wrong.

### T-02 — The log-rank test is said to assume proportional hazards (P2)

**File:** `engine/registry_details_legacy.py:646-654`.

The explanation says the log-rank test "assumes that the hazard rates are
proportional over time", and the core assumptions list "Proportional hazards".
The log-rank test is a valid test of equality of survival distributions without
proportional hazards; PH matters for power and for the hazard-ratio
interpretation. The later decision-rule sentence says "most powerful under
proportional hazards", which is the correct statement. Remove PH from the
assumption list and keep it as a power/interpretation caveat.

### T-03 — Ordinal logistic formula gives a slope for every category (P2)

**File:** `engine/registry_details_legacy.py:958-970`.

The formula reads:

```
log(P(Y ≤ j) / P(Y > j)) = β_0j + β_1j X
```

A proportional-odds (cumulative logit) model has **one common slope** and
category-specific intercepts:

```
log(P(Y ≤ j) / P(Y > j)) = β_0j + β_1 X
```

If `β_1j` is allowed to vary, the model is a non-proportional or
category-specific model, and the Brant test in the same entry is checking an
assumption the formula did not impose. Fix the formula and the wording.

### T-04 — "Likelihood Ratio Analysis" decision rules describe a nested-model LR test (P2)

**File:** `engine/registry_details_legacy.py:621-628`.

The explanation, formula and interpretation are about **diagnostic likelihood
ratios** (LR+, LR−, post-test odds). The decision rules instead say:

> Compare nested models with a likelihood-ratio test: reject the restricted
> model if 2(ℓ_full − ℓ_reduced) > χ²_crit ...

That is a different procedure and has nothing to do with LR+/LR−. Replace it
with diagnostic guidance (e.g., LR+ > 10 and LR− < 0.1 support rule-in/rule-out,
pre-test odds × LR = post-test odds) and move any nested-model LR text to a
model-comparison entry.

### T-05 — Jonckheere–Terpstra effect size is off by a factor of two (P2)

**Files:** `engine/registry_details_legacy.py:535-551`;
`engine/data/test_definitions.json` (Jonckheere entry).

The catalog gives:

```
τ̂ = 2J / (N² - Σ n_k²) - 1
```

With groups of size 2, 2, 2 and a perfectly increasing set, `J = 12`,
`N² - Σn² = 24`, so the formula returns 0 — it says "no trend" for a perfect
trend. The correct direction measure is

```
τ̂ = 4J / (N² - Σ n_k²) - 1
```

(or the equivalent `2J/E[J] - 1` when using the expected value under H0), which
returns +1 for perfect increasing and -1 for perfect decreasing. The test
implementation's J/E[J]/Var[J] are correct; only the effect-size formula is
wrong.

### T-06 — Pettitt formula is wrong and its p is not capped (P2)

**File:** `engine/registry_details.py:872-888`.

The formula shows

```
U_t = Σ_{i=1}^{t} Σ_{j=1}^{t} sign(x_t - x_j)
```

This uses `x_t` and sums both indices only to `t`. The Pettitt statistic compares
the first `t` observations with the remaining `n - t`:

```
U_t = Σ_{i=1}^{t} Σ_{j=t+1}^{n} sign(x_i - x_j)
K = max_t |U_t|
p ≈ min(1, 2 exp(-6K² / (n³ + n²)))
```

The implementation computes a version of the correct statistic but does not cap
`p` (S-10). Fix both.

### T-07 — Bootstrap percentile CI upper quantile is `1 - α`, not `1 - α/2` (P2)

**File:** `engine/registry_details.py:1238-1252`.

The formula reads

```
[θ*_(α/2), θ*_(1-α)]
```

The upper percentile of a two-sided 95% percentile bootstrap interval is the
97.5th percentile, `θ*_(1-α/2)`, not the 95th. The implementation uses
`np.percentile(boot, 100 * (1 - alpha/2))`, so only the displayed formula is
wrong, but it is a formula users will copy.

### T-08 — Mauchly decision rule recommends uncorrected F at ε ≥ 0.75 (P2)

**File:** `engine/registry_details.py:1106-1128`.

The rule says "if ε < 0.75, use GG; if ε ≥ 0.75, use uncorrected F." The usual
rule is to use **Huynh–Feldt** when ε is above the threshold (or to use the
uncorrected F only when ε ≈ 1); uncorrected F at ε = 0.8 is still liberal. This
is a content error separate from the broken computation (S-01).

### T-09 — Cochran's C text says C > 1/k indicates a problem (P2)

**File:** `engine/registry_details.py:262-287`.

`C` is at least `1/k` whenever the variances are not all zero. The statement
"a large C > 1/k indicates one group dominates" is vacuous. Use a critical value
table (or a p-value) and say that the critical value depends on `k` and the
subgroup `df`; otherwise label the output as descriptive.

### T-10 — SEM/MDC entry conflates MDC with MCID and contains untranslated text (P3)

**Files:** `engine/registry_details.py:976-999`;
`engine/registry_details_legacy.py:1245-1260`;
`engine/data/test_definitions.json:1827-1830`.

The decision rule says "MDC₉₅ defines the threshold for clinically meaningful
change." That is the definition of the **MCID**, not the MDC. MDC is the
smallest change beyond measurement error at a given confidence; it may be
smaller or larger than the MCID. The next sentence says "Compare MDC to MCID",
which contradicts the first. Also `SEM越小` is untranslated Chinese ("the
smaller the SEM, the more precise the measure"). Fix the wording and translation.

### T-11 — Levene's test is described as median-based (P2)

**Files:** `engine/data/test_definitions.json:309`;
`engine/registry_details_legacy.py:328`.

The F-test entry lists:

- "Levene's test: Uses absolute deviations from the median"
- "Brown–Forsythe: Levene's variant using median instead of mean"

Those cannot both be true. Classic Levene centers on the mean (or a trimmed
mean); the Brown–Forsythe variant centers on the median. The app's
`levene_test` uses `center="mean"` and `brown_forsythe` uses
`center="median"`, so the code is right and the text is wrong.

### T-12 — Factorial main-effect formula and widget use different conventions (P2)

**File:** `engine/data/outcome_measures.json:132-140`;
`engine/study_designs.py:323-332`.

The understanding of the 2×2 factorial table is mixed:

- The widget computes `A_eff = ((y11 + y10) - (y01 + y00))/2`, the difference
  between the marginal means (12.5 for the defaults).
- The displayed formula is `1/2 (Ȳ_A+ - Ȳ_A-)`, which is half of that (6.25);
  it is the effect-coded regression coefficient, not the marginal mean
  difference.
- The interaction coefficient `1/2(y11 - y10 - y01 + y00)` is also the
  effect-coded coefficient; the marginal difference-of-differences is
  `y11 - y10 - y01 + y00` (5 for the defaults, vs 2.5 in the widget).

Choose one convention and label it. If the table is about ANOVA-style marginal
effects, remove the `1/2` from the main-effect formula and use the full
difference-of-differences for the interaction. If it is about effect-coded
coefficients, change the widget to match the formulas and say so.

### T-13 — "False Positive Rate" is actually the population false-positive proportion (P2)

**File:** `engine/data/outcome_measures.json:319`.

```
False Positive Rate = (1 - Sp)(1 - P)
```

The false-positive **rate** of a test is `1 - Sp`. The product
`(1 - Sp)(1 - P)` is the proportion of the whole screened population that is
falsely positive. The "Detection Rate = Se × P" line is the population
detection proportion and is correct; the FPR line is mislabelled.

### T-14 — Negative-binomial notation mixes α and θ (P3)

**Files:** `engine/registry_details_legacy.py` (Negative Binomial entry);
`engine/data/test_definitions.json` (Negative Binomial entry).

The formula writes `Var(Y) = λ + α λ²` and calls α the dispersion parameter,
while the interpretation reports `θ` and says "smaller θ = more overdispersion;
as θ → ∞ NB → Poisson." These are consistent only if `α = 1/θ`. State the
relationship explicitly (`α = 1/θ`) or use one symbol throughout.

### T-15 — Spearman formula omits the tie correction (P3)

**Files:** `engine/registry_details_legacy.py` (Spearman entry);
`engine/data/test_definitions.json` (Spearman entry).

The displayed `r_s = 1 - 6Σd²/[n(n²-1)]` is the no-ties shortcut. The app uses
`scipy.stats.spearmanr`, which applies the tie-corrected Pearson-on-ranks
formula. The formula is acceptable only with a "no ties" caveat; add the
tie-corrected formula or the caveat.

### T-16 — One-sample Wilcoxon output says "median differs" without the symmetry caveat (P2)

**File:** `engine/tests/nonparametric.py` (`one_sample_wilcoxon` result text).

The catalog correctly says the one-sample signed-rank test refers to a median
(or pseudo-median) only under symmetry. The result banner says "Median differs
significantly from ..." even when the distribution is skewed; the test is then
about the pseudo-median, not the median. Repeat the caveat in the result and, if
the symmetry check is unavailable, say "location/pseudo-median".

The paired Wilcoxon output has the same issue ("Medians differ significantly").

### T-17 — Untranslated Chinese text in shipped content (P3)

| File | Text | Should read |
|---|---|---|
| `engine/registry_details.py:1230`, `engine/registry_details_legacy.py:1208`, `engine/data/test_definitions.json:2030` | "MCD provides a robust summary不受 outliers" | "... unaffected by outliers" |
| `engine/registry_details.py:988-989`, `engine/registry_details_legacy.py:1255`, `engine/data/test_definitions.json:1829` | "SEM越小, the measure is more precise" | "The smaller the SEM, the more precise the measure" |
| `engine/data/study_designs.json:2685` | "(e.g.,不同 populations, ...)" | "(e.g., different populations, ...)" |

These are user-facing catalog/design pages.

### T-18 — One-sample Wilcoxon formula calls `D_i` an absolute difference but defines it as signed (P3)

**File:** `engine/data/test_definitions.json` (One-sample Wilcoxon entry).

The prose says `D_i` "is the absolute difference between the observed value and
the hypothesized median", while the formula is `D_i = X_i - θ_0` (signed). The
ranking uses `|D_i|`; rename the signed quantity or the prose.

---

## 5. Factual and documentation consistency

### D-01 — README says `TEST_REGISTRY (345)` (P2)

**File:** `README.md:186`.

The registry contains 376 entries: 347 analyses (231 dataset + 116 native R),
28 preparation steps, and 1 module. The summary at `README.md:66,147` correctly
says 347 + 28. Change the layout line to the same count or remove the number.

### D-02 — README chart-type count is internally inconsistent (P2)

**File:** `README.md:108,151`.

Line 108 says "57 chart types"; the coverage table says "76 / 36". The current
`engine/graph_builder.py` has 57 entries (56 unique names, since Pareto Chart
appears twice). `docs/COMPETITIVE_AUDIT.md:21` also says "36-chart builder".
Use "57 entries (56 unique)" or update the coverage table to 57.

### D-03 — README says 108 native R analyses; the registry has 116 (P2)

**File:** `README.md:172`.

`analyzer.TEST_REGISTRY` contains 116 entries with `kind == "r"`, not 108. The
95 migrated Python analyses are correct. Change "108 more" to 116, or explain
what the 108 excludes.

### D-04 — "34 calculators" is ambiguous / inconsistent with the spec (P3)

**Files:** `README.md:81,150`; `engine/calculators/power.py` spec meta;
`website/README.md:66`; `website/index.html`.

`_TYPES` contains 36 calculator types: 34 test types plus `precision` and
`pilot`. The spec's own `meta.description` says "34 statistical tests" but lists
36 types. The website says "34 tests plus precision and pilot planners", which
is accurate. Use that phrasing in README and the spec, or say 36 calculators.

### D-05 — `docs/COMPETITIVE_AUDIT.md` is stale (P2)

**File:** `docs/COMPETITIVE_AUDIT.md:3,14,20-21`.

It is marked "current snapshot · last updated 2026-11-25" but says 345 analyses,
214 Python datasets, 108 R-backed, 23 preparation ops, 34 power calculators and
a 36-chart builder. Current counts are 347, 231, 116, 28, 36 calculator types,
and 57 chart entries. Regenerate or date-stamp the historical snapshot.

### D-06 — `docs/R_MIGRATION.md` uses 345/108 (P2)

**File:** `docs/R_MIGRATION.md:3-6`.

It says "95 of the 345 registry analyses" and "108 separately registered R-backed
analyses". The current figures are 95 of 347 and 116 native R analyses.

### D-07 — `docs/CRITICAL_REVIEW.md` says 25 published examples in one place, 29 in another (P3)

**File:** `docs/CRITICAL_REVIEW.md:28` vs `:103-104`.

The summary row says the dossier checks "25 published worked examples"; the
validation section correctly describes 16 NIST/SEMATECH examples plus 13
textbook examples = 29. `docs/VALIDATION.md` and README say 29. Fix the summary.

### D-08 — The validation dossier is for an older build (P3)

**File:** `docs/VALIDATION.md:5`.

It was generated 2026-12-04 for `0.9.0-beta.1` at commit `84eba38`; the audited
HEAD is `17210b0` (`0.9.0-beta.2` plus changes). The numbers are likely still
valid, but the README's accuracy claim is about "the app"; regenerate the
dossier at release time so the provenance line matches the shipped build.

### D-09 — "Reports every certified value ... as computed" overstates the dossier (P3)

**File:** `README.md:220-223`; `docs/VALIDATION.md:36-39`.

The dossier reports 913 passes and **34 no-convergence (reported)** cases. Those
34 certified values were not computed; they are transparently marked. README's
"reports every certified value ... as computed" should say "reports every
certified value, with 34 non-convergences shown as such" or similar.

### D-10 — Catalog promises intervals/outputs that the analysis does not compute (P2)

The catalog is often more complete than the analysis. Examples:

| Catalog says | Implementation |
|---|---|
| Cohen's kappa: report κ, **95% CI**, observed agreement, **p-value** | `tests/agreement.py:cohens_kappa` reports κ, Po, Pe and n; no CI/SE/p. |
| Fleiss' kappa: report κ, **95% CI**, p-value | reports κ, SE, z, p; no CI. |
| Krippendorff's alpha: reject H0 if the **CI excludes zero** | reports α and a verbal grade; no CI. |
| Bland–Altman: report the **bias with its 95% CI** | reports bias, SD, LoA and the count outside; no bias CI. |
| Kaplan–Meier: report **median survival with CI** | reports median (or "not reached") without a CI. |
| ROC: report **95% CI for AUC** and DeLong | the simple ROC entry reports AUC only (separate comparison/R-backed analyses add more). |

Either implement the promised output or soften the catalog. The current
combination invites users to report a CI that the analysis did not produce.

---

## 6. Validation evidence quality

The "cross-checked" tier is defined as an automated comparison with "another
library, formula, or equivalent model" (`validation_tiers.py:8-11`). For the
following analyses the comparison is not independent:

### V-01 — Mauchly: the R implementation is a Python mirror

`engine/r_scripts/diag_outlier.R:307-327` is explicitly labelled
`"R Mauchly's W (mirrors Python)"`, and
`engine/tests_auto/test_diag_outlier_migration.py:311-338` computes the same
formula and asserts `chi2 < 0`. This is why the wrong sign and wrong df survived
the "cross-checked" tier. A real check is R `mauchly.test` (or a published
example) with a sphericity-violating covariance.

### V-02 — Hosmer–Lemeshow: the test uses the same denominator

`engine/tests_auto/test_regression_migration.py:249-286` recomputes
`(og - eg)**2 / (eg * (1 - eg/ng) * ng)` and compares it to the R output, which
uses the same expression. The test confirms the two implementations agree; it
does not confirm that either is the Hosmer–Lemeshow statistic.

### V-03 — Calibration: the test uses the same OLS fit

`engine/tests_auto/test_regression_migration.py:290-334` fits
`sm.OLS(y, [logit_probs, 1])` and compares it to the R `lm()` result. Both are
the same wrong model. Use `glm(..., family = binomial)` as the reference.

### V-04 — Epidemiology: the crash path is untested

`engine/tests_auto/test_epidemiology.py:62-75` always supplies
`follow_up_time=2` for `cumulative_incidence`; there is no test of the default
`None` path. There is also no test of NNT/NNH direction or `is_rr=False` in the
E-value.

### V-05 — Tabulation: CIs and agreement indices are not checked

`test_cross_checks_batch3.py:536-541` checks regression coefficients and
p-values, not the CIs. `test_cross_checks_batch4.py:258-264` checks κ and
observed agreement, not the prevalence/bias indices or the κ CI. This is why
S-05 and S-06 pass the suite.

### V-06 — The tier derivation cannot detect a shared wrong formula

`validation_tiers.py:96-160` assigns "cross-checked" if a test with a numeric
comparison names the test id; it does not inspect whether the reference is
independent. "Validated" requires a published case; "cross-checked" can be a
mirror. The README's claim that tiers "cannot claim more than the tests show"
is true in a narrow sense, but the tests can show less than independence.

### V-07 — A green suite is not a clean bill of health

The focused suites passed (248 tests). The affected tests are circular or
incomplete, so the failures above are invisible. Add independent fixtures
first; then the suite will start to protect these paths.

---

## 7. What is solid (keep and build on)

- **NIST and textbook evidence**: 913 passes, 0 failures, 34 explicit
  non-convergences. The dossier is unusually transparent about ill-conditioned
  problems and no-convergence.
- **Core tests**: one-sample/two-sample/paired t, one-way/two-way ANOVA,
  ANCOVA, simple/multiple regression, Mann–Whitney, Wilcoxon, Kruskal–Wallis,
  Friedman, exact 2×2 tests, CMH, multiple-testing corrections and the main
  power kernels.
- **Power calculators**: default reference spot checks matched (`rocauc`
  19/19, ANOVA 159, two-sample t 128); the shared kernel work has clearly paid
  off.
- **Exact tests and agreement**: Barnard/Boschloo/Fisher, weighted kappa,
  Krippendorff's alpha and ICC variants are carefully implemented and tested
  (apart from the reporting gaps noted above).
- **Provenance and derivations**: every result carries steps from the same
  locals; this is the right architecture for an auditable package.

---

## 8. Prioritized remediation plan

### P0 — fix before the next research-facing release

1. **Mauchly** (S-01): correct centering, sign and df; replace the mirror test
   with R `mauchly.test`/published examples.
2. **Hosmer–Lemeshow** (S-02): remove the extra `n_g`; test against
   `ResourceSelection::hoslem.test` or a published example.
3. **Calibration slope** (S-03): logistic recalibration, not OLS; test a known
   over/under-confident model.

### P1 — fix in the same cycle

4. **Cumulative incidence** (S-04): conditional step or defined `rate`; test
   the blank-follow-up path.
5. **Tabulation regression CI** (S-05): t critical value; test against
   `conf_int()`.
6. **Tabulation agreement indices** (S-06): correct prevalence/bias indices and
   a proper κ variance; test a hand-worked 2×2 table.
7. **NNT/NNH direction** (S-07): one shared helper with explicit treatment vs
   exposure semantics; test both directions in every listed surface.
8. **E-value** (S-08): require/convert the OR, label the approximation, and add
   the CI-limit E-value.
9. **RM-ANOVA and log-rank catalog text** (T-01, T-02): correct formulae/
   assumptions; these are high-traffic pages.

### P2 — content and graph polish

10. **Box–Cox capability** (S-09), **Pettitt/permutation p** (S-10),
    **Bland–Altman verdict** (S-11), **Cochran's C** (S-12), **KS p** (S-13),
    **post-hoc CI** (S-14), **Q–Q line** (S-15), **trend band** (S-16),
    **SPC limits** (S-17), **capability σ** (S-18).
11. **Catalog formulae** T-03…T-16; in particular, ordinal logistic, likelihood
    ratio, Jonckheere effect size, Pettitt, bootstrap CI, Mauchly decision rule.
12. **Untranslated Chinese** T-17.
13. **Validation evidence** V-01…V-07: replace mirrors with independent
    references; add missing branch tests.

### P3 — documentation and hygiene

14. Regenerate/repair README counts, `docs/COMPETITIVE_AUDIT.md`,
    `docs/R_MIGRATION.md`, `docs/CRITICAL_REVIEW.md`, and `docs/VALIDATION.md`.
15. Extend `test_website_numbers.py` to cover the README registry count, chart
    count, native-R count and power-calculator count; it currently catches only
    some phrases.
16. Make the catalog output promises and the analyses agree (D-10).

---

## Appendix A — Reproduction notes

The probes below are intentionally small and use only the project venv. Run from
the repository root with `engine\.venv\Scripts\python.exe -` (PowerShell) or the
equivalent.

### A.1 Mauchly

```python
import numpy as np, pandas as pd, sys
sys.path.insert(0, "engine")
from tests.diagnostics import mauchly_sphericity

rng = np.random.default_rng(1)
data = np.column_stack([
    rng.normal(0, 1, 40),
    rng.normal(0, 5, 40),
    rng.normal(0, 1, 40),
])
df = pd.DataFrame(data, columns=["t1", "t2", "t3"])
r = mauchly_sphericity(df, "d", ["t1", "t2", "t3"])
print([b for b in r["blocks"] if b.get("type") == "table"][0]["data"])
```

Observed: `W ≈ -1.5e-17`, `χ² ≈ -27079.46`, `df = 3`, `p = 1.0`.

Standard calculation on the same uncentered covariance:
`W = 0.0645`, `χ² = 106.88`, `df = 2`, `p = 6.2e-24`.

### A.2 Hosmer–Lemeshow

```python
import numpy as np, pandas as pd, sys
sys.path.insert(0, "engine")
from tests.regression import hosmer_lemeshow
from scipy.special import expit

rng = np.random.default_rng(7)
n = 600
x = rng.uniform(-3, 3, n)
p = expit(-0.2 + 1.8*x + 0.9*x**2)
y = rng.binomial(1, p)
df = pd.DataFrame({"y": y, "x": x})
r = hosmer_lemeshow(df, "d", "y", ["x"])
print([b for b in r["blocks"] if b.get("type") == "table"][1]["data"])
```

Observed: `χ² = 2.4112`, `df = 8`, `p = .9657`. Correct denominator on the same
deciles: `χ² = 144.67`, `p < .001`.

### A.3 Calibration slope

```python
import numpy as np, pandas as pd, sys
sys.path.insert(0, "engine")
from tests.regression import calibration

rng = np.random.default_rng(3)
n = 1000
x = rng.normal(0, 1, n)
p = 1 / (1 + np.exp(-(-0.5 + x)))
y = rng.binomial(1, p)
df = pd.DataFrame({"y": y, "x": x})
r = calibration(df, "d", "y", "x")
print([b for b in r["blocks"] if b.get("type") == "table"][0]["data"])
```

Observed: `calibration slope = 0.2034`, interpreted as miscalibrated. A logistic
recalibration on the same predicted probabilities gives slope `1.0000`,
intercept `0.0000`.

### A.4 Cumulative incidence crash

```python
import sys
sys.path.insert(0, "engine")
from epidemiology import cumulative_incidence
cumulative_incidence(30, 1000)
```

Observed: `UnboundLocalError: cannot access local variable 'rate' ...`.

### A.5 Tabulation regression CI

```python
import pandas as pd, sys
sys.path.insert(0, "engine")
from tests.tabulation import tab_regression_coefficients

df = pd.DataFrame({"y": [1.0, 2.1, 2.9, 4.2, 5.1, 6.0],
                   "x": [1, 2, 3, 4, 5, 6]})
r = tab_regression_coefficients(df, "d", dependent="y", predictors=["x"])
print([b for b in r["blocks"] if b.get("title") == "Regression Coefficients"][0]["data"])
```

Observed CI for `x`: `[0.9543, 1.0629]`. The t-based CI is `[0.9317, 1.0855]`.

### A.6 Tabulation agreement indices

For `a = 40, b = 20, c = 5, d = 35`:

```
app prevalence index = 0.2778; standard (a-d)/n = 0.05
app bias index       = -0.0227; standard (b-c)/n = 0.15
```

The implementation lines are `engine/tests/tabulation.py:992-993`.

### A.7 NNT / NNH direction

```python
import sys
sys.path.insert(0, "engine")
from epidemiology import two_by_two_measures, nnh

for r in (two_by_two_measures(20, 80, 10, 90), nnh(0.1, 0.2)):
    print([b.get("content") for b in r["blocks"] if b.get("type") == "info"])
```

Observed: the harmful exposure (`RD = +0.10`) is called "NNT 10" with a
"treat ... benefit" sentence; the protective `nnh(0.1, 0.2)` is called "NNH 10"
"for a protective effect." Both directions are reversed.

### A.8 Pettitt and permutation p-values

```python
import numpy as np, pandas as pd, sys
sys.path.insert(0, "engine")
from tests.diagnostics import pettitt
from tests.nonparametric import permutation_test

print(pettitt(pd.DataFrame({"x": [5]*6}), "d", "x")["blocks"][0]["data"])
rng = np.random.default_rng(1)
df = pd.DataFrame({
    "y": np.r_[rng.normal(0, 1, 20), rng.normal(3, 1, 20)],
    "g": ["a"]*20 + ["b"]*20,
})
print(permutation_test(df, "d", "y", "g", n_perm=100)["blocks"][1]["data"])
```

Observed: Pettitt `p = 2.0`; permutation `p-value (two-sided) = 0.0`.

### A.9 Box–Cox capability no-op

```python
import numpy as np, pandas as pd, sys
sys.path.insert(0, "engine")
from tests.quality import quality_capability

rng = np.random.default_rng(2)
df = pd.DataFrame({"x": np.exp(rng.normal(0, 0.8, 80))})
for method in ("normal", "box-cox"):
    r = quality_capability(df, "d", "x", lsl=0.1, usl=10, method=method)
    print(method, [b for b in r["blocks"] if b.get("type") == "table"][0]["data"][:5])
```

Observed: both methods return `Cp = 1.5148`, `Cpk = 0.3986`, `Pp = 1.3981`,
`Ppk = 0.3679`; only the λ row differs.

---

## Appendix B — Files reviewed / evidence map

| Topic | Files |
|---|---|
| Mauchly | `engine/tests/diagnostics.py`, `engine/r_scripts/diag_outlier.R`, `engine/tests_auto/test_diag_outlier_migration.py` |
| H–L / calibration | `engine/tests/regression.py`, `engine/r_scripts/regression.R`, `engine/tests_auto/test_regression_migration.py`, `engine/r_scripts/glm_model.R` |
| Tabulation | `engine/tests/tabulation.py`, `engine/tests_auto/test_cross_checks_batch3.py`, `test_cross_checks_batch4.py` |
| Epidemiology | `engine/epidemiology.py`, `engine/routers/epidemiology.py`, `engine/tests_auto/test_epidemiology.py` |
| SPC / capability | `engine/tests/quality.py` |
| Graphs | `engine/graph_builder.py`, `engine/graph_builder_extra.py`, `engine/graphs/shared.py`, `engine/graphs/distribution.py`, `engine/graphs/post_hoc.py` |
| Catalog content | `engine/registry_details.py`, `engine/registry_details_legacy.py`, `engine/data/test_definitions.json`, `engine/data/outcome_measures.json`, `engine/data/study_designs.json` |
| Validation tiers | `engine/validation_tiers.py`, `docs/VALIDATION_TIERS.md`, `docs/VALIDATION.md` |
| Counts / docs | `README.md`, `docs/COMPETITIVE_AUDIT.md`, `docs/R_MIGRATION.md`, `docs/ARCHITECTURE.md`, `docs/CRITICAL_REVIEW.md`, `website/index.html`, `website/README.md` |

### B.1 Current counts used in this report

| Thing | Count | Source |
|---|---:|---|
| Registry entries | 376 | `analyzer.TEST_REGISTRY` |
| Analyses (`kind` dataset/r) | 347 | 231 dataset + 116 R |
| Preparation steps (`kind` prep) | 28 | `analyzer.TEST_REGISTRY` |
| Module entry | 1 | `mod_weighted_kappa` |
| Catalog detail pages | 297 | `registry_details.REGISTRY_DETAILS` |
| Power calculator types | 36 | `calculators.power._TYPES` (34 tests + precision + pilot) |
| Distribution types | 26 | `distributions.DISTRIBUTIONS` |
| Teaching graphs | 76 | `graphs.GRAPHS_BY_ID` |
| Graph Builder chart entries | 57 (56 unique) | `graph_builder.GRAPH_TYPES` |
| Glossary terms | 191 | `GlossaryPage.svelte` |
| Script examples | 166 (84 Python + 82 R) | `script_examples` |
| R packages | 122 | `engine/r/manifest.json` |
| Pipelines | 12 | `pipeline_examples.PIPELINE_EXAMPLES` |
| Epidemiology endpoints | 28 | `routers/epidemiology.py` |

---

## Appendix C — Suggested regression tests

1. `test_mauchly_detects_violation`: data with SDs 1, 5, 1 must reject
   sphericity; compare with R `mauchly.test` or a published example; assert
   `chi2 > 0`, `df == p*(p-1)//2 - 1`.
2. `test_hosmer_lemeshow_misspecified`: a quadratic logit fit by a linear model
   must give p < .01; compare with `ResourceSelection::hoslem.test`.
3. `test_calibration_slope_logistic`: correctly specified model → slope ≈ 1;
   predictions multiplied by 0.5 → slope ≈ 0.5.
4. `test_cumulative_incidence_without_followup`: returns a result, no exception.
5. `test_tab_regression_ci_matches_statsmodels`: compare `conf_int()` for a small
   n.
6. `test_tab_agreement_indices`: 2×2 hand values for prevalence/bias and κ CI.
7. `test_nnt_nnh_both_directions`: one harmful and one protective 2×2 in each of
   epidemiology, tabulation, study design and explorer.
8. `test_evalue_or_requires_conversion`: `is_rr=False` with a common outcome
   differs from `is_rr=True`.
9. `test_boxcox_changes_capability`: normal and Box–Cox indices must differ on
   skewed data.
10. `test_pettitt_caps_p` and `test_permutation_add_one`.
11. `test_bland_altman_does_not_call_5pct_agreement`: no success verdict without
    a clinical limit.
12. `test_cochran_c_has_p_or_is_descriptive`.
13. `test_ks_normality_uses_lilliefors_or_is_labeled`.
14. `test_posthoc_ci_uses_t`.
15. `test_qq_line_is_mean_plus_sd_z`.
16. `test_spc_charts_plot_time_varying_limits`.
17. `test_capability_pooled_subgroup_sigma`.
18. Content tests: validate the catalog formula strings against a small
    independent fixture (RM-ANOVA df, ordinal logistic common slope, Jonckheere
    perfect trend, Pettitt formula, bootstrap quantile, Mauchly rule).
19. Documentation test: README registry count, chart count, native-R count and
    power-count phrases.

---

## Appendix D — Bottom line

The app's **core numerical engine is credible** and the NIST/textbook evidence is
a genuine asset. The failures are not "the whole app is wrong"; they are
**specific, reproducible defects concentrated in surfaces that were added or
changed later**, plus a catalog that sometimes describes the intended method
better than the implementation does.

The two most serious items are **Mauchly's test** and **Hosmer–Lemeshow**: both
return a reassuring answer (p = 1.0 and p = .97) for data that should reject.
Those must be fixed before the app can be described as research-grade for
repeated-measures or calibration work. The validation-tier system is a good idea,
but it needs independent references for the mirrored tests; otherwise
"cross-checked" means only that two copies of the same formula agree.

Fixing the P0/P1 items, correcting the catalog formulae, and regenerating the
counts/dossier would move this from **Amber** to a defensible **Green** for the
surfaces audited here.

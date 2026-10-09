# R Integration Roadmap — Evidence Synthesis, Survival, Prediction, and Beyond

> **Status as of 2026-10-09:** **R1–R7 complete.** 45+ R-backed analyses and
> calculators ship behind the bundled runtime (`engine/r/<platform>/`); R7 adds a
> **Trial Design** page (group-sequential, prediction-model sample size, cluster
> randomised power). The finder uses the objective-driven schema in
> `engine/finder_schema.py`; see "Catalog & Finder coverage" below.

Authoritative plan for extending the R bridge beyond meta-analysis. Decisions:

- **Dependency policy:** pure-CRAN only — no JAGS, Stan, Bioconductor, or Gurobi.
- **Surfacing:** expand the existing Analyze workflow for spec-driven tests; add a
  dedicated page only where data entry is heavy (model builders, syntax editors,
  report/table builders).
- **Runtime:** the existing bundled R (`engine/r/<platform>/`) plus the
  multi-domain dispatcher and adapter described in Phase R1.

This document complements `docs/META_ANALYSIS_PLAN.md` (the meta-analysis
section) and supersedes the R sketches in
`docs/MEDICAL_RESEARCH_EXPANSION_PLAN.md`.

---

## 0. Architecture reuse

Everything builds on the Phase 0/1 meta-analysis foundation:

| Concern | Location |
|---|---|
| R subprocess bridge | `engine/r_bridge.py` |
| Multi-domain dispatcher | `engine/r_scripts/dispatch.R` |
| Domain handlers | `engine/r_scripts/<domain>.R` |
| Python wrappers | `engine/r_modules/<domain>.py` |
| Result assembly + Plotly | `engine/r_result.py`, `engine/r_plots/` |
| R-backed test adapter | `engine/r_runner.py` |
| Generic endpoints | `engine/routers/r_compute.py` (`/api/r/*`) |
| Pinned runtime manifest | `engine/r/manifest.json` |
| Bundle build | `scripts/build_r_bundle.ps1` / `.sh` |

### How an R-backed test is added

1. Add handlers to `engine/r_scripts/<domain>.R` and register them with
   `.register_actions(list(...))`.
2. Add a thin Python wrapper in `engine/r_modules/<domain>.py`.
3. Register the analysis in `engine/analyzer.py::TEST_REGISTRY` with
   `"kind": "r"` and a `run` produced by `r_runner.make_r_test(...)`.
4. Map it in `engine/finder.py::_SUB` and `_WORKFLOW` so it appears in the
   Analyze workflow and Finder.
5. (Optional) add a dedicated page for heavy data entry.

---

## Phase R1 — Shared infrastructure (~1–2 weeks)

- **Multi-domain dispatcher** — `dispatch.R` auto-sources every
  `engine/r_scripts/*.R` and resolves actions from a shared registry
  (`.register_actions`), so each domain is one file. Built-ins
  (`ping`, `version`, `session`, `packages`) remain in the dispatcher.
- **R-backed test adapter** — `engine/r_runner.py`:
  - `collect_data(df, params, roles)` serializes the selected columns to
    JSON-safe lists.
  - `make_r_test(action, roles, options, builder)` returns a
    `run(df, dataset_id, **params)` that calls the bridge, maps failures to
    `error_result`, and hands the R payload to a result builder.
- **Analyzer/Finder integration** — `kind: "r"` behaves like `kind: "dataset"`
  in `_analyze_locked`; new registry entries are grouped via `_SUB`/`_WORKFLOW`.
- **Generic endpoints** — `POST /api/r/compute` (any action) and
  `POST /api/r/file` (base64 file export for DOCX/PDF/PPTX) in
  `engine/routers/r_compute.py`.
- **Export plumbing** — frontend `rCompute` / `rFile` helpers and a base64
  download utility.
- **Demonstrator** — register the existing `pool` action as an R-backed test
  (`r_meta_pool`) to prove the full path (workflow → bridge → result contract).

---

## Phase R2 — Survival + clinical prediction (~3–4 weeks)

**Packages (pure-CRAN):** `survival`, `survminer`, `cmprsk`, `riskRegression`,
`survRM2`, `timeROC`, `rms`, `glmnet`, `dcurves`, `pROC`, `prodlim`.

**New analyses (Analyze → Survival):**
`cox_assumptions` (`cox.zph`), `cox_time_varying` (`tt()`), `cox_frailty`,
`competing_risks_finegray` (`cmprsk::crr`), `competing_risks_cause_specific`,
`rmst` (`survRM2`), `aft_parametric` (`survreg`), `time_dependent_roc`.

**Dedicated "Clinical Prediction" page:** nomogram (`rms::nomogram`),
bootstrapped internal validation (`rms::validate`), calibration
(`rms`/`CalibrationCurves`), decision curves (`dcurves`), penalized Cox
(`glmnet`).

**Graphs:** KM + risk table (`survminer`), cumulative incidence, nomogram,
calibration, decision curve.

**Anchors:** `engine/tests/misc.py` (`kaplan_meier`, `cox_regression`,
`parametric_survival`), `engine/graphs/survival.py`.

---

## Phase R3 — Reporting & publication export (~2–3 weeks, cross-cutting)

**Packages:** `gtsummary`, `tableone`, `gt`, `flextable`, `officer`,
`rmarkdown`, `knitr`, `patchwork`, `ggpubr`, `broom`, `broom.helpers`.

- New **Reporting** page: Table 1 (`gtsummary`/`tableone`) and model tables,
  returned as normal table blocks, with DOCX/PDF/HTML/PPTX export.
- **Report builder:** collect Output runs and render a full report.
- **Anchors:** existing APA tables + figure export; no PDF/Word today.

---

## Phase R4 — Mixed models + missing data (~2–3 weeks)

**Packages:** `lme4`, `nlme`, `glmmTMB`, `geepack`, `ordinal`, `emmeans`,
`performance`, `DHARMa`, `mice`, `naniar`, `broom.mixed`.

**New analyses:** `linear_mixed` (`lmer`), `glmm` (`glmer`), `glmm_nb`
(`glmmTMB`), `gee` (`geepack`), `ordinal_mixed` (`clmm`), `emmeans_posthoc`,
`mixed_diagnostics` (`performance`/`DHARMa`), `multiple_imputation` (`mice`) +
Rubin pooling, `missing_patterns` (`naniar`).

**Dedicated "Mixed Models" page** with a model builder (dependent / fixed /
random terms), since `GenericDialog` has no formula field.

---

## Phase R5 — Psychometrics / SEM / IRT (~2–3 weeks)

**Packages:** `psych`, `lavaan`, `semTools`, `mirt`, `ltm`, `eRm`, `difR`,
`lordif`, `GPArotation`.

**New analyses:** `cfa`, `sem`, `growth_curve`/`mediation_lavaan` (fit indices),
`reliability_omega`, `efa_enhanced` (polychoric), `irt_rasch`, `irt_2pl`,
`irt_grm`, `dif_detection`, `item_analysis`.

**Dedicated "Psychometrics" page:** model-syntax editor, fit-index table,
Plotly path diagram, item parameter/ICC plots.

**Anchor:** `engine/tests/factor.py` (single `factor_analysis` today).

---

## Phase R6 — Causal inference (~3 weeks, new module)

**Packages:** `MatchIt`, `WeightIt`, `cobalt`, `survey`, `sandwich`, `lmtest`,
`mediation`, `CMAverse`, `dagitty`, `ggdag`, `estimatr`.

**New analyses:** `propensity_matching`, `propensity_weighting` (IPTW/SMR/
overlap), `doubly_robust`/`tmle`, `mediation`, `g_computation`/MSM,
`difference_in_differences`, DAG guidance.

**Dedicated "Causal Inference" page:** treatment/outcome/covariates + method,
love plot, effect table, E-value sensitivity (E-value already in
`engine/epidemiology.py`).

Also unlocks survey-weight support (`survey`) flagged in `MISSING_TESTS.md`.

---

## Phase R7 — Power & adaptive trial design (~2–3 weeks)

**Packages:** `rpact`, `gsDesign`, `Superpower`, `simr`, `pmsampsize`,
`clusterPower`, `WebPower`, `powerSurvEpi`, `samplesizeCMH`, `TrialSize`.

**Extend Power & Sample Size / new "Trial Design" page:** group-sequential
design + boundary plot (`rpact`/`gsDesign`), adaptive sample-size
re-estimation, simulation power for mixed models (`simr`), prediction-model
sample size (`pmsampsize`), cluster/stepped-wedge power, SEM power.

**Anchor:** 34 closed-form calculators in `engine/calculators/power.py` — keep
those; add R only for simulation/sequential designs.

---

## Where R adds little (keep Python)

Basic descriptives, t-tests/ANOVA/chi-square/correlation/simple regression,
most normality/variance diagnostics, and the closed-form power calculators.
Re-implementing these in R doubles maintenance for no credibility gain.

---

## Footprint & packaging

- Pure-CRAN keeps the runtime free of JAGS/Stan/Bioconductor/Gurobi.
  `glmmTMB` ships CRAN binaries on Windows; macOS/Linux CI needs build tools at
  install time only.
- Estimated bundle growth: ~+180–220 MB across all domains (332 MB → ~520 MB).
- Per-domain CI install lists keep failures isolated.

---

## Sequencing

R1 infra → R2 survival/prediction → R3 reporting → R4 mixed/missing →
R5 psych/SEM/IRT → R6 causal → R7 power/adaptive, with the meta section now
**complete through Phase 5** (pairwise core, diagnostics incl. Baujat/influence +
RVE, NMA, DTA, dose-response, risk-of-bias + robvis, GRADE, RevMan import/export).

---

## Status

- [x] Phase R1 — infrastructure (dispatcher registry, `r_runner`, `kind: "r"`,
  generic endpoints, export plumbing, `r_meta_pool` demonstrator).
- [x] Phase R2 — survival + clinical prediction. Backend actions in
  `engine/r_scripts/survival.R`, assembly in `engine/survival_methods.py`,
  14 R-backed tests registered (9 survival, 5 clinical prediction). Packages
  installed and pinned in `engine/r/manifest.json`; bundle rebuilt (R 4.6.1).
  Validated end-to-end against the bundled runtime and over live HTTP.
- [x] Phase R3 — reporting & export. Backend actions in
  `engine/r_scripts/reporting.R` (`summary_table`, `cross_table`,
  `continuous_table`, `univariate_regression`, `regression_table`,
  `survival_table`, `export_table`, `export_report`) built on `gtsummary`,
  assembly in `engine/reporting_methods.py`, endpoints `/api/report/compute`
  and the generic `/api/r/file`. R-backed tests `r_summary_table`,
  `r_cross_table`, `r_continuous_table`, `r_univariate_regression`,
  `r_regression_table`, `r_survival_table` under **Reporting**.
  - **Report composer** (`ReportingPage.svelte`): assemble sections from curated
    R tables, any of the 227 analyses (`GenericDialog` capture mode), the
    Tabulation page, or the Output log; reorder/annotate; export one report to
    Word/PowerPoint/HTML/CSV; "Save to Output".
  - Shared `frontend/src/lib/tableUtils.ts` and `reportSections` store.
  - `Tabulation` added to `finder._WORKFLOW`; `tableone` retired in favour of
    `gtsummary`. Packages pinned in `engine/r/manifest.json`; bundle rebuilt.
- [x] Phase R4 — mixed models + missing data. Backend actions in
  `engine/r_scripts/mixed.R` (`linear_mixed`, `glmm`, `gee`, `ordinal_mixed`,
  `emmeans_compare`, `mixed_diagnostics`, `missing_patterns`,
  `multiple_imputation`), assembly in `engine/mixed_methods.py`, R-backed tests
  under **Mixed Models** in the Analyze workflow (the dedicated page was folded
  into Analyze). Packages pinned in `engine/r/manifest.json`; bundle rebuilt.
  - Shared fix: dispatcher now preserves JSON `null` as `NA` (`.as_column`) and
    suppresses stray package stdout (`capture.output`), and the adapter aliases
    single-role columns by their real names for formula building.
- [x] Phase R4.5 — mixed-model completeness. Closed the SPSS/SAS/Stata gaps:
  - **Multiple / nested / crossed random effects** — multi grouping variables
    plus a free-text `re_terms` field (e.g. `1 | school/class`).
  - **Satterthwaite / Kenward–Roger p-values** (`lmerTest`, `pbkrtest`) and
    **Type III tests** (`car::Anova`).
  - **Repeated measures (MMRM)** via `mmrm` (unstructured, AR(1), CS, Toeplitz,
    ante-dependence).
  - **Broader families & zero-inflation** via `glmmTMB` (NB1/NB2, gamma, beta,
    Tweedie).
  - **Contrasts / simple slopes** (`emmeans` with contrast methods and slicing;
    `emtrends`), **cluster-robust SE** (`clubSandwich` CR2), and **cluster
    influence** (delete-one Cook's distance).
  - Tests `r_mmrm`, `r_mixed_slopes`, `r_mixed_influence` added; packages
    pinned in the manifest; bundle rebuilt.
- [x] Phase R5 — psychometrics / SEM / IRT. Backend actions in
  `engine/r_scripts/psych.R` (`efa`, `reliability`, `item_analysis`, `cfa`,
  `sem`, `growth`, `irt`, `dif`), assembly in `engine/psych_methods.py`,
  R-backed tests under **Psychometrics** in the Analyze workflow (folded into
  Analyze; the modal provides the lavaan syntax editor). Packages pinned in
  `engine/r/manifest.json`; bundle rebuilt.
- [x] Phase R6 — causal inference. Backend actions in
  `engine/r_scripts/causal.R` (`ps_match`, `ps_weight`, `aipw`, `mediation`,
  `did`, `dag`), assembly in `engine/causal_methods.py`, R-backed tests under
  **Causal Inference** in the Analyze workflow (folded into Analyze). `lalonde`
  preset added. Packages pinned in `engine/r/manifest.json`; bundle rebuilt.
- [x] Phase R7 — power & adaptive trial design. A dedicated **Trial Design** page
  (Calculators group) covering **seven** methods: **group-sequential design**
  (`gsDesign`, cross-checked with `rpact`), **prediction-model sample size**
  (`pmsampsize`), **cluster-randomised power** (`WebPower::wp.crt2arm`),
  **stepped-wedge cluster design** (`swdpwr`), **mixed-model simulation power**
  (`simr`), **SEM power via RMSEA** and **mediation power** (`WebPower`).
  Backend actions in `engine/r_scripts/trial_design.R`, calculator in
  `engine/calculators/trial_design.py`, page
  `frontend/src/lib/components/TrialDesignPage.svelte`; packages pinned in
  `engine/r/manifest.json` (`gsDesign`, `rpact`, `pmsampsize`, `WebPower`,
  `simr`, `swdpwr`).

### Catalog & Finder coverage (all phases)

The **45** R-backed analyses now have full detail entries
(`engine/registry_details_r.py`, merged into `REGISTRY_DETAILS`), so they render
in the **Test Catalog** with the same layout as the comparative/diagnostic
tests; the six Reporting tables are catalog-only and their section is hidden.
Colors/order are centralised in `frontend/src/lib/sectionColors.ts` (distinct
accent per category; used by both Analyze and the Catalog) and the workflow
steps are numbered 1–14.

**Finder (2026 rewrite).** The wizard is now driven by an authored,
objective-first schema (`engine/finder_schema.py`): each of the **12 objectives**
declares which input fields it asks and their allowed values, and only those
fields constrain matching. `finder.py` treats user `"any"`/missing as a
wildcard, normalises legacy sentinel values, and returns canonical matches
(definition names for legacy tests, registry ids for R-backed tests). Refinement
questions are **intersected with the matched set** (they narrow, never
introduce), and the R-backed objectives — *Causal Inference*, *Multilevel /
Longitudinal*, *Missing Data* — surface their analyses from the same
registry-detail criteria. A continuous predictor under *Comparison* raises a
hint to switch to Association/Correlation or Prediction. Meta-analysis is
intentionally absent from the Catalog/Finder — it lives in its own
**Meta-Analysis** tab. Tests: `engine/tests_auto/test_finder.py`.

### R2 test ids

Survival (`Advanced / Specialized → Survival Analysis`): `r_cox_assumptions`,
`r_cox_time_varying`, `r_cox_frailty`, `r_finegray`, `r_cause_specific`,
`r_rmst`, `r_aft`, `r_tdroc`, `r_survival_curves`.

Clinical prediction (`Prediction & Accuracy → Clinical Prediction Models`):
`r_prediction_validate`, `r_prediction_calibration`, `r_decision_curve`,
`r_penalized_cox`, `r_roc_compare`.

### R3 test ids

`Reporting → Descriptive Tables`: `r_summary_table`, `r_cross_table`,
`r_continuous_table`.
`Reporting → Model Tables`: `r_univariate_regression`, `r_regression_table`.
`Reporting → Survival Tables`: `r_survival_table`.

### R4 test ids

`Mixed Models → Linear Mixed`: `r_linear_mixed`.
`Mixed Models → Generalized Mixed`: `r_glmm`.
`Mixed Models → Repeated Measures`: `r_mmrm`.
`Mixed Models → GEE`: `r_gee`.
`Mixed Models → Ordinal`: `r_ordinal_mixed`.
`Mixed Models → Estimated Marginal Means`: `r_emmeans_compare`, `r_mixed_slopes`.
`Mixed Models → Diagnostics`: `r_mixed_diagnostics`, `r_mixed_influence`.
`Mixed Models → Missing Data`: `r_missing_patterns`, `r_multiple_imputation`.

### R5 test ids

`Psychometrics → Factor Analysis`: `r_efa`.
`Psychometrics → Reliability`: `r_reliability`, `r_item_analysis`.
`Psychometrics → SEM / CFA`: `r_cfa`, `r_sem`, `r_growth`.
`Psychometrics → IRT`: `r_irt`.
`Psychometrics → DIF`: `r_dif`.

### R6 test ids

`Causal Inference → Matching & Weighting`: `r_ps_match`, `r_ps_weight`.
`Causal Inference → Doubly-Robust`: `r_aipw`.
`Causal Inference → Mediation`: `r_mediation`.
`Causal Inference → Difference-in-Differences`: `r_did`.
`Causal Inference → DAG`: `r_dag`.

### R7 actions (Trial Design page)

Group-sequential: `gs_design` (boundaries, nominal p, alpha spent, N per look),
`rpact_design` (information rates, critical values, inflation factor).
Prediction-model sample size: `pmsampsize` (binary/continuous/survival).
Cluster-randomised power: `crt_power` (power or clusters per arm, design effect).
Stepped-wedge: `stepped_wedge` (`swdpwr`, complete design). Mixed-model
simulation power: `mixed_power` (`simr`). SEM / mediation power: `sem_power`,
`mediation_power` (`WebPower`). Surfaced at
`/api/calculators/trial_design/{spec,calculate}`; no dataset needed.

### R2/R3 follow-ups

- Dedicated "Clinical Prediction" page with a model builder and an interactive
  nomogram (`rms::nomogram`); currently these run through the spec-driven
  GenericDialog.
- Extend the report builder (`export_report`) to assemble a full report from
  Output runs, and add HTML export.

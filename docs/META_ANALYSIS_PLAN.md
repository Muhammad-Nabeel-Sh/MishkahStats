> **Status as of 2026-10-09:** Phases 0–2 done (plus the R2–R6 sibling modules);
> Phases 3–5 (NMA/DTA/dose-response, RoB/GRADE/RevMan) remain. Engine suite is
> now **363 pass**. Retained below as the authoritative meta-analysis plan.

# Meta-Analysis Section — Implementation Plan

R-backed evidence synthesis, built on `metafor` / `meta` / `netmeta` / `mada` / `robvis`.
This document is the authoritative plan for the **Evidence Synthesis** section of
Statistics Desktop. It supersedes the R-related sketches in
`docs/MEDICAL_RESEARCH_EXPANSION_PLAN.md` (which remains useful background).

---

## 1. Why

The app currently ships **meta-analysis visuals only** (`engine/graphs/meta_analysis.py`
draws seeded synthetic forest/funnel/Galbraith/Baujat/leave-one-out plots) and a
fixed-effect-only OR helper in `engine/study_designs.py:520` that returns
`I-squared: "N/A"`. There is **no pooling engine, no heterogeneity, no bias testing,
no R integration**.

Meta-analysis is the single largest credibility gap for medical/scientific users.
The tools researchers trust — `metafor`, `meta`, `netmeta` — are R packages.
Building an approximation in Python would produce results that disagree with the
literature and destroy trust. The plan is therefore to **bundle R** and drive it.

### Reference tool

[metaanalysisonline.com](https://metaanalysisonline.com/) (Fekete & Győrffy,
*J Med Internet Res* 2025; PMID 39928123) is the closest competitor. It offers:
7 input modes (HR/OR/RR + 95% CI; events + total; mean ± SD two-group; mean ± SD
one-group; proportion; single-arm incidence rate; comparative incidence rate);
named cohorts + subgroups; fixed/random models with MH, Peto, Bakbergenuly,
inverse-variance; DerSimonian-Laird / REML / Paule-Mandel / Sidik-Jonkman;
Knapp-Hartung; prediction intervals; forest (RevMan/JAMA/B&W), funnel, **Z-score
(trial sequential)** plots; trim-and-fill; a network mode; permanent links; and
Excel paste.

**Gaps we target:** it is a forest-plot/publication-bias tool, not a full evidence
synthesis platform. It lacks meta-regression depth, multilevel/robust-variance
models, dose-response, diagnostic-accuracy bivariate models (Reitsma/HSROC),
risk-of-bias, GRADE, RevMan import, and verifiable reproducibility export.

---

## 2. Locked decisions

| Decision | Choice |
|---|---|
| R distribution | **Fully bundled portable R** (per platform, shipped via Tauri resources) |
| First release scope | **Pairwise core + advanced diagnostics** (Phases 2–3) |
| UI placement | **New top-level "Evidence Synthesis" nav group with dedicated pages** |
| Bridge scope | **Meta-analysis first, extensible dispatcher** (SEM/IRT later) |

---

## 3. R package stack

| Layer | Package(s) | Purpose |
|---|---|---|
| Core pooling | `metafor` (`escalc`, `rma`, `rma.mv`, `rma.glmm`), `meta` (`metabin`/`metacont`/`metaprop`/`metarate`/`metainc`) | Gold standard; MH/Peto/IV, DL/REML/PM/SJ, KH, prediction intervals |
| Network | `netmeta` (+ `metafor` `rma.mv`) | Frequentist NMA, SUCRA/P-scores, inconsistency |
| Diagnostic accuracy | `mada` (`reitsma`), `metadta` | Bivariate Reitsma / HSROC / SROC |
| Dose-response | `dosresmeta`, `metafor` | Nonlinear dose-response |
| Multilevel / RVE | `metafor::rma.mv`, `clubSandwich`, `robumeta` | Dependent effect sizes, cluster-robust |
| Publication bias | `metafor` (`regtest`, `trimfill`, `ranktest`), `metasens` | Egger/Begg, trim-fill, selection models |
| Effect-size conversion | `metafor::escalc`, `estmeansd` | Mean/SD from median/IQR/range |
| Risk of bias | `robvis` (RoB 2, ROBINS-I, QUADAS-2), `meta::rob` | Traffic-light/summary plots |
| Data / provenance | `metadat`, `jsonlite`, `sessioninfo` | Example datasets, JSON I/O, pinned versions |

---

## 4. Architecture

```
┌────────────────────────────────────────────────────────────┐
│ Frontend (Svelte 5) — Evidence Synthesis pages             │
│  study table · method panel · result blocks · Plotly       │
└──────────────────────────┬─────────────────────────────────┘
                           │ HTTP
┌──────────────────────────▼─────────────────────────────────┐
│ Engine (FastAPI)                                           │
│  /api/r/health · /api/r/packages                           │
│  /api/meta/methods · /convert · /compute · /r-script       │
└──────────────────────────┬─────────────────────────────────┘
                           │ subprocess (stdin JSON → stdout JSON)
┌──────────────────────────▼─────────────────────────────────┐
│ R bridge (engine/r_bridge.py)                              │
│  locate Rscript · process pool · timeout · error capture   │
└──────────────────────────┬─────────────────────────────────┘
                           │ Rscript --vanilla
┌──────────────────────────▼─────────────────────────────────┐
│ Bundled R (engine/r/<platform>/) + metafor/meta/netmeta…   │
│  engine/r_scripts/dispatch.R  → typed action handlers      │
└────────────────────────────────────────────────────────────┘
```

Key design rules:

- **JSON over stdin/stdout**, never string-interpolated into R source.
- Each handler builds **real fitted objects** (`rma`, `netmeta`, `reitsma`); the
  generic `do.call("funnel", yi, vi)` pattern in the old plan is wrong because
  `metafor` plotting functions operate on fitted objects.
- R returns **numerics**; interactive plots are drawn in **Python/Plotly** for a
  consistent dark theme, and static publication export is offered through R.
- Everything funnels through the existing **result contract**
  (`engine/results.py` `text`/`table`/`figure`/`step`), so OutputPage and
  StepByStepPanel render R results with no new rendering plumbing.

### File map

| File | Role |
|---|---|
| `engine/r_bridge.py` | Locate Rscript, run actions, health/packages, session capture |
| `engine/r_scripts/dispatch.R` | Single entrypoint; reads stdin JSON, dispatches, writes JSON |
| `engine/r_scripts/meta_analysis.R` | `escalc` conversion, `rma`, heterogeneity, subgroup, meta-reg, bias, sensitivity, TSA |
| `engine/r_modules/meta_analysis.py` | Typed Python wrappers over the bridge |
| `engine/meta_methods.py` | Method registry + Plotly figure builders from R numerics |
| `engine/routers/meta.py` | HTTP endpoints |
| `engine/data/meta_methods.json` | Data-driven method catalog for the UI |
| `engine/r/manifest.json` | Pinned R + package versions (single source of truth) |
| `frontend/src/lib/components/MetaAnalysisPage.svelte` | Page shell |
| `frontend/src/lib/components/meta/MetaStudyTable.svelte` | Editable study-data grid |
| `frontend/src/lib/components/meta/MetaMethodPanel.svelte` | Input mode / model / estimator / options |
| `frontend/src/lib/components/meta/RHealthBanner.svelte` | Bundled-R status + recovery |

---

## 5. Bundled R (Phase 0)

Layout, referenced by the engine and shipped via Tauri `bundle.resources`:

```
engine/r/
  manifest.json
  win-x64/{bin/Rscript.exe, bin/x64/*.dll, library/, etc/, VERSION}
  macos-arm64/…   macos-x64/…   linux-x64/…
  licenses/            # GPL notices + written source offer
```

- Minimal R install with the package stack above; strip `doc/`, `tests/`, `po/`,
  `html/` to reduce size.
- Always invoke `--vanilla`, set `R_HOME`, `R_LIBS_USER` to the bundled
  `library/`, and point `TMPDIR`/`tempdir` at a writable location. The library
  is treated as **read-only**.
- Rust launcher (`desktop/src-tauri/src/lib.rs`): add `r_home()` next to
  `engine_dir()` (line 25) and export `STATISTICS_R_HOME` into the spawned
  engine's environment in `spawn_engine()` (line 62).
- Tauri config (`desktop/src-tauri/tauri.conf.json`): add `bundle.resources` for
  `engine/r/**` (and, as a related existing gap, the Python engine).
- `scripts/build_r_bundle.ps1` / `.sh` build each platform bundle from
  `manifest.json` on CI runners; cached by manifest hash.
- macOS: sign/notarize `R.framework` and dynamic libs (hardened runtime) — the
  main schedule risk.

---

## 6. Engine API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/r/health` | R availability + pinned versions |
| GET | `/api/r/packages` | Installed package versions |
| GET | `/api/meta/methods` | Method catalog (input modes, models, estimators, help) |
| POST | `/api/meta/convert` | Raw study data → `yi`, `vi` via `escalc` |
| POST | `/api/meta/compute` | Pool / heterogeneity / subgroup / meta-reg / bias / sensitivity / TSA |
| POST | `/api/meta/r-script` | Reproducible R script export |

`POST /api/meta/compute` returns a normal result bundle
(`{result: {blocks, steps, ...}, r_session: {...}}`) plus the raw R payload for
debugging.

---

## 7. Frontend

- `frontend/src/lib/stores.ts:4` — add `"meta_analysis"` (later `"network_meta"`,
  `"risk_of_bias"`) to the `Page` union.
- `frontend/src/App.svelte` — new **Evidence Synthesis** nav group (`navGroups`
  lines 20–57), icons (59–81), render branches (164–188).
- `MetaAnalysisPage.svelte` composes the study table + method panel + results,
  and reuses `FigureBlock` for plots and the existing block/step rendering.
- `frontend/src/lib/api.ts` — new client functions next to
  `convertEffectSize` (line 519).
- `frontend/src/lib/types.ts` — meta request/result types.

---

## 8. Phases

| Phase | Deliverable | Exit criteria |
|---|---|---|
| **0** (1 wk) | R bundle layout, `manifest.json`, Rust `r_home()` + env plumbing, build scripts | Packaged `metafor::rma` runs from a clean machine |
| **1** (2 wk) | `r_bridge.py`, dispatcher, health/packages, engine router, CI R job, skip-tests | Green health endpoint + R round-trip tests |
| **2** (3–4 wk) | Pairwise core: all 7 input modes → `escalc`; fixed/random (DL/REML/PM/SJ; MH/Peto/IV); Q/I²/τ²/H²/prediction interval; forest/funnel/Egger/Begg/trim-fill/LOO/cumulative; page + study table | Side-by-side match vs direct R on golden fixtures |
| **3** (2–3 wk) | Subgroups, meta-regression + bubble, Baujat/influence, TSA Z-score, RVE/multilevel | Diagnostics reproduced vs `metafor` |
| **4** (3–4 wk) | NMA (`netmeta`), DTA (`mada`/`altmeta`), dose-response (`dosresmeta`), metaprop/metarate/metainc | NMA + SROC pages working |
| **5** (2–3 wk) | Risk of bias (`robvis`), GRADE summary-of-findings, RevMan import/export, reproducible report | Reproduction bundle re-runs |
| **6** (ongoing) | Signing/notarization, docs, citation/DOIs, community | Installable signed builds |

---

## 9. Testing

- `engine/tests_auto/test_meta_bridge.py` — health, JSON round-trip, timeout,
  missing-R path, method catalog, `/convert` + `/compute` envelope; **skips when R
  is absent** so the default CI job stays green.
- Golden fixtures in `engine/tests_auto/fixtures/meta_golden/` generated by direct
  `Rscript` at pinned versions; compare bridge output within tolerance.
- A dedicated CI job installs R and runs the R-backed tests
  (`.github/workflows/ci.yml`).
- Frontend Vitest for study-table parsing/validation.

---

## 10. Scientific contribution

1. **Reproducibility first** — every run can export the exact R script, the JSON
   data, and `sessioninfo` (pinned versions). Verifiable, Git-friendly, citable.
2. **Guideline alignment** — Cochrane Handbook methods, PRISMA 2020, MOOSE,
   QUADAS-2, RoB 2, ROBINS-I, GRADE, with equations and citations shown.
3. **Breadth** — DTA bivariate models, NMA, dose-response, multilevel/RVE,
   risk-of-bias, and GRADE in one free, offline, privacy-preserving desktop tool.
4. **Teaching layer** — the app already has step-by-step derivations and a
   glossary; meta-analysis gets a didactic mode (assumptions, pitfalls, formulas).
5. **Interoperability** — RevMan 5 import/export, `metadat` examples, CSV/Excel.
6. **Trust through verification** — golden tests against direct R, pinned versions,
   and optional upstream contributions to `metafor`/`meta`.

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| Bundle size (~150–250 MB) + macOS signing | Phase 0 spike; artifact cache; sign `R.framework` + libs |
| Golden drift across R versions | Pin in `manifest.json`; assert versions in CI |
| R write-permission issues | Read-only `library`; writable temp only |
| Duplicate fixed-effect helper in study_designs | Deprecate and route through the new engine |
| CI time for R setup | Dedicated cached job |

---

## 12. Graceful degradation

When R is unavailable the engine returns `r_available: false`; the page shows a
banner explaining the bundled runtime is missing and keeps the input modes usable
(conversion preview can fall back to the Python effect-size calculator). No
silent approximate pooling is presented as authoritative.

---

## 13. Implementation status

### Done (initial cut)

- **Phase 0/1 — R bridge + runtime plumbing**
  - `engine/r_bridge.py` (locate Rscript, JSON stdin/stdout, health, packages,
    reproducible script export) and `engine/r_scripts/dispatch.R` +
    `engine/r_scripts/meta_analysis.R` (typed handlers).
  - `engine/r/manifest.json`, `scripts/build_r_bundle.ps1`,
    `scripts/build_r_bundle.sh`.
  - Rust `r_home()` + `STATISTICS_R_HOME` export (`desktop/src-tauri/src/lib.rs`),
    Tauri `bundle.resources` entry (`engine/r` → `r`).
- **Phase 2 — core pairwise engine (backend)**
  - `POST /api/meta/convert`, `/compute`, `/r-script`; `GET /api/r/health`,
    `/api/r/packages`, `/api/meta/methods`.
  - All 8 input modes; fixed/random; DL/REML/PM/SJ/ML/EB + MH/Peto;
    Knapp–Hartung; forest, heterogeneity, subgroup, meta-regression, publication
    bias (Egger/Begg/trim-fill), sensitivity (leave-one-out/cumulative), TSA.
- **Frontend** — Evidence Synthesis nav group + `MetaAnalysisPage.svelte`
  (editable study table, method panel, R-health banner, result blocks, R script
  export).
- **Tests** — `engine/tests_auto/test_meta_bridge.py` (skips without R) and a
  dedicated `r-meta` CI job that installs R and runs the bridge for real.
- **Runtime built + validated (Windows)** — portable R 4.6.1 bundle at
  `engine/r/win-x64/` (built via `scripts/build_r_bundle.ps1`), located
  automatically by the bridge. All 11 pinned packages present; all 18 R actions
  verified; full engine suite **363 passed** (at that milestone 280); `/api/r/health` reports
  `r_available: true`, `bundled: true`; `/api/meta/compute` returns a forest
  figure + tables over HTTP.

### Remaining

- Build the macOS/Linux R bundles (`scripts/build_r_bundle.sh`) and wire baked
  bundle paths into release artifacts. (`altmeta` was dropped: it needs JAGS, a
  non-R system dependency; diagnostic accuracy uses `mada`.)
- Golden fixtures compared against direct R (`engine/tests_auto/fixtures/`).
- Retire the duplicate fixed-effect helper in `engine/study_designs.py`.

### Progress (2026-10-09)

- **Phase 2/3 complete** — pairwise core, heterogeneity, subgroups,
  meta-regression, publication bias, sensitivity, TSA, plus `baujat` (Baujat plot
  + influence) and `rve` (robust variance estimation via `metafor::rma.mv` +
  `clubSandwich` CR2).
- **Phase 4 complete** — `nma` (network meta-analysis via `netmeta`: P-scores,
  network graph, network estimates), `dta` (bivariate diagnostic accuracy via
  `mada::reitsma`: pooled Se/Sp, AUC, SROC), `dose_response` (restricted cubic
  spline via `metafor`). New input modes: network contrasts, diagnostic 2×2,
  dose-response.
- **Phase 5 complete** — `rob` (risk-of-bias **traffic light + summary rendered
  inline via the native robvis figures** as image blocks, plus a robvis-style
  Plotly fallback and a summary table; also a downloadable robvis PNG via the
  `rob_plot` R action and `/api/r/file`), `grade` (GRADE summary of findings),
  and **RevMan 5 CSV import/export** (`engine/revman.py`,
  `/api/meta/revman/{export,parse}`).
- Every input mode now ships demo data in the Meta-Analysis page.
- All analyses are in the meta catalog and reachable over `/api/meta/compute`;
  tests in `tests_auto/test_meta_bridge.py`. Engine suite: **363 pass**.


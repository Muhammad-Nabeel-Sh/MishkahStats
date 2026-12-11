# Competitive Position

**Status:** current snapshot · last updated 2026-12-11

Mishkah Stats is a free, open, cross-platform desktop statistics workbench
(Tauri 2 + Svelte 5 + Python/FastAPI + DuckDB, with a bundled R runtime). This
page records where it stands against SPSS, Minitab, MedCalc, GraphPad Prism,
jamovi, JASP and the Julia ecosystem, and what is still missing.

## At a glance

| Dimension | What ships |
|---|---|
| Registered analyses | **352** — 236 Python, 116 native R; plus 28 data-preparation steps |
| R standardization | 95 additional Python analyses migrated to R (same ids, Python fallback) |
| Data engine | DuckDB: import CSV/Excel/SPSS/text, SQL, transforms, checkpoints, Arrow/CSV export |
| Data tables | 8 Prism-style layouts with live configurable analyses, engine/project-backed library, replicate subcolumns, paste-in blocks; see [the data tables audit](DATA_TABLES_AUDIT.md) |
| Output | Typed blocks, engine-authored step-by-step for every analysis, validity cautions |
| Learning | Test Finder, Test Catalog (302 detail pages), Glossary (~200 terms), Study Designs + bias scoring |
| Calculators | 36 power/sample-size (34 tests + precision and pilot planners), 26 distributions, 28 epidemiology functions |
| Graphs | 76 teaching graphs + 56-chart builder |
| Advanced models | Mixed/GEE/MMRM, SEM/CFA/IRT, causal inference, meta-analysis, Bayesian, survival/clinical prediction |
| Automation | Python & R consoles, 166 examples, run history/replay/code export, recipes, batch CLI, pipelines, scheduler |

## Strengths

1. **Teaching-grade output everywhere** — every analysis derives its result from
   the same engine function that produced the tables; summary-statistics input
   (48 tests) reproduces a full derivation without raw data.
2. **Clinical and exact-test depth** — Boschloo/Barnard/CMH/Stuart–Maxwell,
   Gwet AC1/Krippendorff/ICC/SEM–MDC, ROC comparison/decision curves, a complete
   epidemiology calculator suite, and competing-risks survival.
3. **Safety-first data preparation** — preview, checkpoint/undo, and a recorded
   preparation log; long↔wide reshaping via tidyr.
4. **Modern data core** — DuckDB SQL over millions of rows, fast imports, live
   grid (Perspective/UNIVER), CSV/Arrow handoff.
5. **Grounded guidance** — Finder decisions, catalog explanations, glossary, and
   validity cautions that act on the actual data and fit (with one-click fixes).
6. **Reproducibility** — run history, replay, code/recipe export, headless CLI,
   pipelines and scheduling; Python/R SDKs can call any registered analysis.
7. **Breadth in one free tool** — meta-analysis, mixed models, SEM/IRT, causal
   inference, Bayesian, quality/SPC/DOE, and survival beyond what most free tools
   offer.

## Where competitors still lead

| Area | App | Leader | Note |
|---|---|---|---|
| Survey / complex samples | ○ | SPSS | Only split-file and frequency weights; no design effects, strata, PSUs |
| Data-table object model | ◐ | GraphPad Prism | No replicate subcolumns, parts-of-whole/multiple-variable/nested layouts, or table-level analysis picker; see the [data tables audit](DATA_TABLES_AUDIT.md) |
| Plugin / module ecosystem | ○ | jamovi, JASP, Julia | No user-installable analysis modules |
| Native PDF/LaTeX report export | ◐ | SPSS, Prism | R reporting exports DOCX/PDF/HTML/PPTX; the native Output log exports PNG/CSV, not a full PDF/LaTeX report |
| Deep DOE | ◐ | Minitab | Factorial/fractional/PB/Box–Behnken/CCD + RSM; no mixtures, Taguchi, definitive screening, desirability |
| Deep SPC / MSA | ◐ | Minitab | Core Shewhart/EWMA/CUSUM/T²/MEWMA + WE/Nelson rules, Gage R&R, capability; no short-run/acceptance sampling/zone charts/stability studies |
| Time-series breadth | ◐ | Minitab, SPSS | ARIMA/SARIMA, exponential smoothing, seasonal decomposition; no spectral analysis |
| Syntax language | ◐ | SPSS, Stata | Python/R scripting is stronger for power users, but there is no SPSS-style command syntax |
| Packaging & signing | ◐ | Incumbents | Windows R bundle built; macOS/Linux bundles, signing/notarization, auto-update and file associations pending |

## Remaining gaps (ordered)

### Credibility / completeness

1. **Survey weights / complex samples** — design effects, strata/PSU, replicate
   weights (the one open item in the generated backlog).
2. **Native PDF/LaTeX report export** of the Output log.
3. **RevMan round-trip depth** — richer field mapping beyond the common layouts.
4. **Meta-analysis depth** — NMA node-splitting/design-by-treatment, DTA
   meta-regression, network inconsistency plots.
5. **Effect-size extras** — Cliff's delta, Vargha–Delaney, common-language effect
   sizes (generalized η² and the core standardized effects already ship).

### Quality / DOE polish

6. **DOE depth** — mixture designs, Taguchi/robust parameter design, definitive
   screening, multi-response desirability, design augmentation.
7. **SPC extras** — zone charts, pre-control, short-run (Z-MR), acceptance
   sampling (OC curves), tolerance intervals, custom rule builder, phased
   baselines, T² contribution plots.
8. **MSA extras** — Gage R&R X̄-R variant, bias-only study, stability study,
   attribute within-appraiser replicates.

### Platform / infrastructure

9. macOS/Linux R bundles and release packaging.
10. Auto-updater, file associations, code-signing/notarization.
11. Golden fixtures vs direct R for meta/mixed/psych models.
12. Plugin/module ecosystem.
13. Tech debt — retire the duplicate fixed-effect helper in
    `engine/study_designs.py`, re-verify the concurrency model, accessibility and
    contrast pass.

## Positioning

The app is strongest as a **teaching-first, clinically aware workbench** for
researchers who want an SPSS-like workflow without licence cost, and who value
step-by-step derivations and reproducible scripting. It is not trying to replace
SPSS's survey/complex-samples ecosystem or Minitab's deep industrial DOE; those
remain deliberate gaps rather than missing fundamentals.

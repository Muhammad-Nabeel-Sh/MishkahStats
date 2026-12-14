# Documentation

| Doc | Covers |
|---|---|
| [RUNNING.md](RUNNING.md) | Install, run (desktop / browser / production), bundled R, tests, troubleshooting |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System and request flow, result contract, step-by-step, R bridge, data layer, scripting/automation |
| [R_MIGRATION.md](R_MIGRATION.md) | Which analyses run on R, the Python-fallback mechanism, cross-validation tolerances |
| [DATA_PREP_AND_EXPLORE.md](DATA_PREP_AND_EXPLORE.md) | Data Preparation and Explore/Describe operation reference (incl. long↔wide reshaping) |
| [DATA_VIEW.md](DATA_VIEW.md) | Data View, Spreadsheet and Variable View |
| [VALIDITY_GUARDRAILS.md](VALIDITY_GUARDRAILS.md) | Result cautions, the Check-data readiness scan, smart role defaults |
| [COMPETITIVE_AUDIT.md](COMPETITIVE_AUDIT.md) | Positioning vs SPSS/Minitab/MedCalc/Prism/jamovi/JASP/Julia, strengths and remaining gaps |
| [MISSING_TESTS.md](MISSING_TESTS.md) | Auto-generated coverage status and the remaining backlog |
| [VALIDATION.md](VALIDATION.md) | Generated accuracy dossier: NIST StRD certified values vs the app's analyses |
| [CRITICAL_REVIEW.md](CRITICAL_REVIEW.md) | Critical code-level review vs SPSS/Minitab/jamovi/JASP and the phased roadmap to research-grade |
| [POWER_CALCULATOR_AUDIT.md](POWER_CALCULATOR_AUDIT.md) | Complete audit of the 34 power/sample-size calculators, defect register, reference values and upgrade plan |
| [STATISTICAL_AND_FACTUAL_AUDIT.md](STATISTICAL_AND_FACTUAL_AUDIT.md) | Whole-app audit of statistical calculations and catalog/docs text: findings, reproductions and remediation |
| [ADDITIONS_BACKLOG.md](ADDITIONS_BACKLOG.md) | Candidate missing tests/analyses, chart types and study designs, with priorities, implementation paths and per-item burden estimates |

The root [README](../README.md) is the project overview and quick start.

The bundled R packages carry their own upstream documentation under
`engine/r/<platform>/library/`; it is not part of this directory.

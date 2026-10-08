# Preset datasets (bundled with the desktop app)

These CSVs ship with the app and are auto-registered as built-ins at startup
(`engine/datasets.py::_register_builtins`). They are self-contained (no
dependency on the legacy Streamlit repo's folder) and give every analysis a
worked illustrative example.

- **Registry:** `engine/data/datasets.json` — display metadata, provenance,
  license, variable labels/measures, and `recommended_for` (the test ids each
  dataset illustrates). The DatasetManager reads it for labels, provenance and
  the "Load example" button.
- **Licenses:** `LICENSES.md` (generated) lists each dataset's source, license
  and citation.
- **Regenerate:** `python scripts/fetch_datasets.py` re-exports the R-package
  datasets and downloads the UCI ones, then rewrites `LICENSES.md`.

## Domain coverage

| Domain / analysis | Dataset | Source | License |
|---|---|---|---|
| Meta-analysis | `bcg_meta`, `yusuf_meta` | Colditz 1994; Yusuf 1985 (`metadat`) | GPL-2/3 |
| Survival | `lung`, `veteran`, `pbc` | `survival` | GPL-2/3 |
| Clinical prediction | `gbsg`, `heart_disease` | `survival`; UCI Cleveland | GPL-2/3; CC BY 4.0 |
| Mixed / GEE / MMRM | `sleepstudy`, `orthodont`, `dietox`, `mmrm_trial` | `lme4`/`nlme`/`geepack`; synthetic | GPL-2/3; generated |
| Missing data | `nhanes` | `mice` (CDC NHANES) | public domain |
| Competing risks | `pbc`, `competing_risks` | `survival`; synthetic | GPL-2/3; generated |
| Psychometrics | `holzinger_swineford`, `big5_personality` | `lavaan`; bundled | public classic / bundled |
| IRT | `lsat6` | `mirt` (Thurstone) | public classic |
| DIF | `dif_items` | synthetic | generated |
| General / diagnostics | `breast_cancer`, `pima_diabetes`, `heart_disease` | UCI | CC BY 4.0 |
| Teaching | `iris`, `mtcars`, `us_arrests` | R `datasets` | public domain |
| Tabulation / exploration | `clinical_example` | generated in `datasets.py` | generated |

## Notes

- Built-ins are `CREATE OR REPLACE`d from CSV on every launch; user edits to a
  built-in are discarded on restart (Reset re-reads the embedded CSV first, then
  the legacy folder).
- Datasets are small (largest ~861 rows) to keep the engine bundle lean.

# Desktop installation and updating essentials

Quick checklist for installing, running offline, updating and troubleshooting the desktop app. Full details: [Introduction and interface](../manual/01-introduction-and-interface.md), [Troubleshooting and FAQ](../manual/15-troubleshooting-and-faq.md), [Settings, shortcuts and your data](../manual/24-settings-shortcuts-and-data.md), [Getting started](../guide/getting-started.md).

## Install and first launch

| Step | What to know |
|---|---|
| **Download the installer** | Get the release for your OS (Windows NSIS/MSI, macOS `.dmg`/package, Linux `.deb`/package) from the project releases page. No separate Python, R or DuckDB install is needed |
| **Install** | Run the installer with normal user permissions. The desktop app bundles its own Python engine, R runtime/packages and local DuckDB store |
| **First launch** | Engine starts locally; if you see **"Engine offline"**, wait a few seconds or restart. The app opens the **Data** page; choose a bundled dataset or **Import data** |
| **macOS unsigned/unnotarised warning** | If macOS blocks an unsigned/unnotarised build, right-click → **Open** (or allow in Privacy & Security). Prefer signed releases; verify source/licence (AGPL-3.0) from the About screen |
| **Linux** | Install the `.deb`/package; desktop environment/WebKit/GTK dependencies as listed in release notes. R runtime is bundled |
| **Where data goes** | `~/.mishkah-stats/` (Windows: `C:\Users\<you>\.mishkah-stats\`). Old `~/.statistics-desktop` data is used automatically when present and new folder empty. Custom path via `MISHKAH_DATA_DIR` or engine `--data-dir` |
| **First-run check** | Open **About** (logo button): confirm Version/Revision, Python/R versions, licence and update switch. Run a quick analysis (e.g., `mtcars` t-test) and confirm result badge/provenance |

## Offline use and network

- **Works offline:** all analyses, plots, reports and projects run locally; no account or sync. Network is used only for update checks/downloads and links you click (licence/source/citation/What's new).
- **Updates switch:** About → **Check for updates when the app starts** (remembered locally). Turn off to pause automatic checks; you can still press **Check for updates** manually.
- **No data upload:** datasets, results, projects and module files stay on your computer. Still handle `.mishkah`/exports per your data governance rules.
- **Modules/scripts caution:** modules run with app permissions and scripts with user permissions in a child process, not sandboxed. Install/run only trusted sources. Module install accepts `.zip` with valid manifest; unsafe paths/invalid manifests are rejected with an error.

## Updating

| Situation | Action |
|---|---|
| Update available | Notice offers **Update** or **Later**. NSIS/macOS/`.deb` installations download/install/restart automatically where supported; some formats (e.g., MSI) link to the download page instead |
| Check now | **About → Check for updates** |
| Signature check fails | App reports update **"could not be verified"** and discards it — do not bypass; download again later from official releases |
| Interrupted download | Check connection and press **Update again** / **Check for updates** |
| Installed but won't relaunch | Restart Mishkah Stats/computer; if update failed to install, restart and try again or use the release page |
| After updating | Reopen project → **Verify: re-run every result**. Results may show as differing or skipped if engine/R/package versions or modules changed — investigate before publishing; reproduce with **Copy code**/scripts |
| Project compatibility | Projects store results/report/data/settings; version changes can alter numerical output or module availability. Keep original `.mishkah` and exports; record versions from provenance |

## Troubleshooting quick table

| Message / symptom | Meaning / remedy |
|---|---|
| **Engine offline** | Local engine not answering yet; wait/restart app. Check antivirus/firewall not blocking local process. If persistent, reinstall |
| **R runtime unavailable: ...** | Bundled R runtime/package missing or failed to start; reinstall app (source checkout: rebuild runtime with scripts/build_r bundle script). Meta-Analysis page header shows R readiness |
| **R runtime not available. Missing packages: ...** | Bundled runtime lacks listed R packages; reinstall/rebuild with bundled packages |
| Update check failed / could not check for updates | Offline or update server unavailable; try later; app works offline |
| **Database locked / engine refuses open** | Another app instance/engine uses `datasets.duckdb` (or you tried to copy it while running). Close app/engine; copy `.mishkah-stats` only while closed |
| Module/script errors | See **Modules that did not load** or Console/Result error; invalid manifest/entry/zip rejected; only trusted code with app/user permissions |
| Result differs after update/data edit | Open project → **Verify**; compare provenance/versions/data settings; use Run history Code/Recipe or re-export data snapshot |
| Need to report a wrong result | Include app version/revision/provenance, analysis code/recipe, small reproducible dataset and expected vs actual output (see CONTRIBUTING/FAQ) |

## Backups and clean-up

- Save **`.mishkah` projects** to a backed-up folder; optionally set **Autosave file** + **Autosave here** (remember to **Stop autosave** when done). Projects include used datasets; unused datasets can be chosen explicitly on **Save project…**.
- Keep code/scripts (`Copy code`, Run history Code/Recipe, exported `.py`/`.R` scripts) and exported datasets (SPSS `.sav`/Stata `.dta`/Parquet keep labels better than CSV).
- Move to another computer: copy `.mishkah` → **Open project…** → **Verify**; install any needed modules and re-check.
- Whole-folder copy: close app first, copy entire `.mishkah-stats`. See [Where data lives and backup/restore](data-folder-backup-restore.md).

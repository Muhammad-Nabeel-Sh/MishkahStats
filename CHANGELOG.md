# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/). Each release also locks the default of
every option of every analysis ([docs/VALIDATION.md](docs/VALIDATION.md#5-release-defaults));
a change to a locked default is always listed under **Changed defaults**.

## [Unreleased]

### Changed

- The window can be moved by dragging anywhere along the top of the app, and double-clicking there maximises
  or restores it. The band stays in place when a page scrolls. The start-up screen can be dragged too.

### Added

- Update checks. About 5 seconds after start-up the app checks whether a newer version is out. This is on by
  default and can be switched off in the About screen; a failed check at start-up is silent. A notice
  "Mishkah Stats <version> is available" offers **Update** or **Later**, then **Restart to update** once the
  download has finished. Nothing downloads or restarts without a click.
- One-click updates for the Windows `.exe` installer, macOS and the Linux `.deb` (Linux asks for your password
  through the system prompt). Updates are signed, and the app installs only updates signed with the project's key.
- `.msi` installs show the update notice with a link to the release page instead of updating in place.
- An About screen, opened by clicking the logo: version, engine and R details, links, and **Check for updates**.
- Data features, described in [docs/guide/data.md](docs/guide/data.md):
  - Series fill in the Data Tables grid (Ctrl swaps copy and series).
  - A nested one-way ANOVA suggestion for the Nested layout of Data Tables.
  - **Draw a Sample (new dataset)**: simple, stratified, systematic and cluster samples with
    probability and weight columns.
  - **Survey Sample Size (Margin of Error)** on the Power & Sample Size page (46 calculators).
  - **Restructure: Wide → Long** with several variable groups.
  - Multiple-response sets (Variable View and `.sav` import) with **Multiple Response Frequencies**
    and **Multiple Response Crosstabs**.
  - **Add analysis** on Data Tables: any catalog analysis, rerun live, with Edit and Remove.
  - Two new analyses (357 in all) and one new data-preparation step (29). Their options are in the
    locked release defaults.

### Fixed

- A project reopened with a multiply-imputed dataset analysed the m imputed copies as one big sample
  (40 cases counted as 120, so p-values far too small). Projects now keep the imputation setting. An
  older project file is recognised when its imputation is certain; otherwise opening it warns.
- A pipeline with a data step ran its later analyses without the dataset's Weight Cases, Select Cases,
  Split File, imputation and user-missing settings, so weighted, filtered, split or pooled results came
  out unweighted, on all cases, or unpooled. The settings now carry over; if a step removes or renames a
  column a setting uses, the analysis stops and says so.
- Data Tables lost tables kept in the browser when the project store refused them while moving them over.
  They are kept, never replaced by the starter table, and a warning names them.
- Undo after changing a Data Table's type put the cells back under the wrong type and lost its analyses.
- **Save project…** was off while the Output was empty, and datasets that nothing in the project used
  (a sample, a cleaned copy, an import) were left out without a word. Saving now names them and asks.
- Exported code: a newline or similar character in a Select Cases condition, weight or split name, or a
  multiple-response set name, could turn text in a comment into code. A backslash or backtick in a
  column name could break the R code of the model builder.
- **Define Missing Values** erased the label, measurement level, value labels and type of every variable in
  the dataset, not only the ones it was used on. Pasting reshaped columns to the right of the data, and edits
  made in the spreadsheet (inserting or deleting a column or row), did the same to the columns they kept.
  Variables now keep their definitions; Define Missing Values changes only the missing-value codes.
- Undo, redo and **Undo last prep** (rollback) put back the data but not the variables' labels, measurement
  levels, value labels, types and missing-value codes: undoing a rename or a deleted column brought the column
  back with none of them, and undoing Define Missing Values left the codes declared. They now come back with the
  data, exactly as they were before the step; a Variable View edit made after the step is undone with it
  (Redo brings it back; "Undo last prep" has no Redo, so there the later edit is lost).
- A two-group analysis (22 of them, among them the t-tests, Mann-Whitney, Kaplan-Meier, log-rank, the
  two-sample proportion test and two-group effect sizes) asked for a group that was not in the data, for example after the level was renamed or
  removed by Select Cases, silently compared another group instead. It now stops and names the group, the
  variable and the levels present; under Split File only the splits without the group stop. The observed
  effect on the Power & Sample Size page does the same. With no group chosen, the first two levels are
  still used. When only Group 2 is chosen and it is the first level, that level is now group 2 and the next
  level group 1 (before, it was silently used as group 1), so the sign of a difference or effect from such a
  run is the opposite of before.
- **The sign of the Mann-Whitney rank-biserial r is reversed** to the usual convention (Kerby 2014, R
  `effectsize`, and the app's own Cliff's δ): it is now positive when group 1 tends to be higher, r = P(group 1
  > group 2) − P(group 1 < group 2). Results run before this version show the opposite sign; the size is
  unchanged. The footnote and the step-by-step formula say which way it points.

## [0.9.0-beta.2] — 2026-12-06

### Changed

- The app is now called **Mishkah Stats** (it was Statistics Desktop), with a new logo and start-up screen.
  Nothing you made with 0.9.0-beta.1 is lost:
  - Projects are saved as `.mishkah` files; `.sdproj` files still open.
  - Datasets stay in `~/.statistics-desktop` if that folder holds them; new installs use `~/.mishkah-stats`.
  - The environment variables are now `MISHKAH_DATA_DIR`, `MISHKAH_LEGACY_DATASETS`, `MISHKAH_TOKEN` and
    `MISHKAH_ALLOWED_ORIGINS`; the old `STATSDESKTOP_*` names still work.
  - Exported R scripts set `options(mishkah.r_scripts = ...)`; scripts exported earlier still run.
  - The installer installs Mishkah Stats as a new program; uninstall Statistics Desktop afterwards.

### Added

- Build scripts and a GitHub workflow for macOS (Apple silicon and Intel) and Linux (Ubuntu 24.04 `.deb`)
  installers. The bundled R is made relocatable, and the `.deb` declares the system libraries R and
  Python need.

### Fixed

- Installers include only the R runtime for their own platform, not every folder under `engine/r`.
- The test finder:
  - Kaplan–Meier and the log-rank test are now offered for more than two groups.
  - In survival analysis, a binary grouping (treatment vs control) no longer hides Kaplan–Meier, log-rank and Cox.
- The help for the Wilcoxon signed-rank, Mann–Whitney, Kruskal–Wallis and Friedman tests states what each
  one tests. They compare medians only when the groups' distributions have the same shape.
- The Kruskal–Wallis help gives the correct ε² formula.
- Evidence level II is no longer labelled "quasi-experimental" only. It also holds randomised designs other
  than the parallel-group RCT, such as crossover and cluster trials.

## [0.9.0-beta.1] — 2026-12-04

The first public beta.

### What it is

A desktop statistics workbench with an SPSS-like workflow (Data → Analyze → Output):
- **347 analyses** and 28 data-preparation steps, each with tables, charts, an
  interpretation and a step-by-step derivation;
- a model builder: linear, generalized linear, mixed, generalized mixed and survival
  models, GEE and MMRM;
- power and sample-size calculators, meta-analysis, trial design and design of
  experiments;
- publication tables (Word, PowerPoint, HTML), a graph builder and reproducible code
  export for every result;
- a bundled, version-pinned R runtime, so no separate R installation is needed;
- a frameless window with no title bar: small minimise, maximise and close icons
  in the top-right corner, and the app logo as the window, taskbar and installer
  icon.

### Validation

- Every analysis shows a **validation tier** in its dialog and on each result:
  - **33 validated:** published worked examples and all 58 NIST StRD datasets are
    reproduced to the printed digits;
  - **299 cross-checked:** an automated test compares the numbers with another
    calculation;
  - **15 experimental.**
- Cross-checking the analyses against R, scipy, statsmodels and the published formulas
  found and fixed **more than 100 wrong or misleading results** before this release.
  [docs/VALIDATION.md](docs/VALIDATION.md#2-audits-and-what-they-fixed) §2 lists them. Among them:
  - Holm's adjustment returned the largest p for every comparison.
  - Dunnett, Games–Howell, Cucconi, Fligner–Policello, Klotz and Siegel–Tukey were
    computed wrongly.
  - Breslow–Day and Jonckheere–Terpstra reversed their direction.
  - Gwet's AC2 used the wrong chance agreement.
  - ARIMA was not the exact maximum-likelihood fit.
  - The response-surface optimum dropped half of each interaction.
  - k-means stopped at local optima.
  - Several data-preparation steps turned missing values into numbers.

### Changed defaults

- Repeated-measures post-hoc tests now default to paired t-tests with **Holm**
  adjustment; the unadjusted paired t-tests and Fisher's LSD are labelled
  "(unadjusted)".

### Known limitations

- The 15 experimental analyses are listed in
  [docs/VALIDATION.md](docs/VALIDATION.md#6-validation-tiers): check important results from
  them against another package.
- Beta installers may not be code-signed yet; Windows SmartScreen and macOS Gatekeeper
  will warn. Check the published SHA-256 checksums.
- The interface and all results are in English only. The earlier partial
  translation (navigation and some buttons in four languages) was removed.
- A screen-reader audit of every dialog is still to do.

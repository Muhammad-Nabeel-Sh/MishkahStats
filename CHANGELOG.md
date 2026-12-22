# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/). Each release also locks the default of
every option of every analysis ([docs/VALIDATION.md](docs/VALIDATION.md#5-release-defaults));
a change to a locked default is always listed under **Changed defaults**.

## [Unreleased]

### Fixed

- **`show()` in a Python script prints tables with their columns aligned.** The spaces between columns were lost, so `show(data.head())` came out as run-together text. It is now shown in a monospaced box, on the page and in exported HTML.

## [1.0.0] — 2026-12-22

The first stable release. It is 1.0.0-rc.2 with the changes below.

### Changed

- **The logo animation plays while the app starts.** The first start-up screen showed only "Starting Mishkah Stats…". It now plays the logo animation above that text, and the next screen carries it on without starting over.

### Fixed

- **Check for updates no longer blames your internet connection when no update has been published.** Until a release is published there is no update list on GitHub, and the check said "Check your internet connection". It now says the app is up to date; the connection message is kept for real network failures.
- **Dialogs dim the whole window again.** In the desktop app a strip along the top stayed undimmed and sharp while a dialog was open, which cut the sidebar logo in half. The dim now covers the whole window; the dialog itself still starts below the window controls, and the strip beside the controls still moves the window while a dialog or full-window view is open.
- **The maximized spreadsheet's toolbar sits below the window controls.** They covered its Minimize button, and the strip that moves the window covered most of the other buttons.

## [1.0.0-rc.2] — 2026-12-19

### Changed

- **Test Finder: "Infer types from active dataset" asks which variables to use.** It used to pick an outcome and a predictor by itself from the types present. It now asks you to choose the outcome (Y) and any number of predictors or grouping variables (X); their types fill the answers, and a grouping variable's number of levels sets the number of groups. Several grouping variables are answered as a factorial design (two-way ANOVA), several numeric ones as Multiple Continuous, and a grouping variable with numeric covariates as ANCOVA when comparing groups, otherwise as a regression.

### Fixed

- **Pages with a side menu show results in the main column.** On Meta-Analysis, the Epidemiology Calculator, Power & Sample Size and Pipelines the results spanned both columns, under the narrow settings or menu too; they now sit in the wide column, under the inputs they belong to.
- **Test Finder keeps your refinement when you click Find My Test.** The choice under "Refine Test Selection" went back to "All matches" each time; it now stays, unless the new results no longer offer it.
- **Columns added in the spreadsheet store numbers as numbers.** They were always created as text, so typed numbers were stored as text (and a fill series stepped through them by 1). A column added in the spreadsheet is now numeric; it becomes text when text is typed into it, and numeric again when it holds only numbers, until a type or measure is set for it in Variable View. Setting a text column that holds only numbers to Continuous now stores them as numbers.
- **Spreadsheet undo and redo no longer empty the sheet.** Ctrl+Z, Ctrl+Y and the grid's own undo and redo arrows reached the grid's internal history, whose first step is the data being loaded, so undo blanked the sheet (the stored dataset was unaffected). They now run the dataset's undo and redo.
- **The window controls no longer cover dialogs and full-window views.** Dialogs, Maximize, expanded charts and other full-window views start below the band that holds minimise, maximise and close.
- **No black window at start-up.** The desktop app started its analysis engine before the window could draw, so it stayed black for a few seconds and the splash screen only flashed. The engine now starts in the background: the window opens at once on a start-up screen, and the splash shows until the engine is ready.
- **Charts draw without WebGL.** Some machines have no WebGL (virtual machines, Remote Desktop, some graphics drivers), and Plotly then showed "WebGL is not supported" instead of a scatter matrix. The Scatter Plot analysis now draws its matrix from ordinary scatter plots with histograms on the diagonal, as its note says (the diagonal used to plot each variable against itself). Other WebGL charts (Graph Builder's SPLOM, fast WebGL scatters) are redrawn the ordinary way when WebGL is missing.

## [1.0.0-rc.1] — 2026-12-19

The first release candidate for 1.0. It includes everything since 0.9.0-beta.2 (0.9.0-beta.3 was not released).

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
- `.mishkah` project files open by double-click (and "Open with"). The installer registers the file type. With
  the app already open, the project goes to that window instead of starting a second copy, and it asks before
  replacing results already on the Output page.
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
- A Test Catalog page for each of the 50 analyses that had none, so every analysis (357) now has one: the Explore
  graphs and summaries, the Tabulation tables, post-hoc tests, curve fitting, PROCESS, spectral analysis and
  cross-correlation, the laboratory and quality-control analyses, and others. The Test Finder can now recommend
  16 of them; the rest say on their page where to find them.

### Fixed

- A project reopened with a multiply-imputed dataset analysed the m imputed copies as one big sample
  (40 cases counted as 120, so p-values far too small). Projects now keep the imputation setting. An
  older project file is recognised when its imputation is certain; otherwise opening it warns.
- A pipeline with a data step ran its later analyses without the dataset's Weight Cases, Select Cases,
  Split File, imputation and user-missing settings, so weighted, filtered, split or pooled results came
  out unweighted, on all cases, or unpooled. The settings now carry over; if a step removes or renames a
  column a setting uses, the analysis stops and says so.
- `analyze()` in a Python script, and so in a script step of a pipeline, ignored the dataset's Select Cases,
  Weight Cases, Split File and imputation settings: it ran on every row, unweighted and unpooled. On the active
  dataset it now applies them as the Analyze page does. A data frame the script made itself is analysed as given,
  with a note when the dataset has settings. Python and R scripts can read the settings as `case_settings`.
- **Multiple Imputation (new dataset)** wrote a bare dataset: variable labels, measurement levels, value labels,
  user-missing codes and multiple-response sets were lost, and Weight Cases with them. It also imputed every
  row with Select Cases on. The new dataset now keeps the definitions and Weight Cases, and only the selected
  cases are imputed; the message says what carried over. Split File carries over too, and each split group is
  pooled on its own (see below).
- Split File on a multiply-imputed dataset was not pooled: each analysis showed the first imputation's tables,
  marked as differing between imputations. Each Split File group is now pooled over the imputations by Rubin's
  rules, as an unsplit analysis is, and checked against R's `mice::pool()`. Each group says how many cases it has
  in each imputation; tables without a standard error show their median and range for each group.
- **Zone Chart** with a subgroup column stopped with an error. It now charts the subgroup means, with the sigma
  of the mean.
- **Multiple Testing Correction** (Tabulation) showed no corrections with its default, "all". It now shows
  Bonferroni, Holm and Benjamini–Hochberg, as the option says.
- **Post-hoc Tests** counted significant pairs at 0.05 and drew 95% intervals whatever Alpha was set to. Both
  now follow Alpha, and the interval columns name their level.
- Post-hoc **Bonferroni**, **Holm** and **Šidák** intervals were plain t intervals, narrower than their adjusted
  p-values imply. They are now adjusted (Bonferroni at 1 − α/m, Šidák at (1 − α)^(1/m)); Holm's are Bonferroni's,
  as in R's emmeans. This also applies to the Tabulation post-hoc table and the repeated-measures versions.
- **Effect Size Table** and **Multiple Testing Correction** (Tabulation) silently used only the first two
  groups of the grouping variable. The Effect Size Table now compares every pair of groups; Multiple Testing
  Correction tests each variable across all groups (a one-way ANOVA when there are more than two).
- **Q-Q Plot** (Explore) drew its reference line as y = x, which fits only standardised data, so data on any
  other scale looked far from normal. The line now goes through the quartiles, as R's `qqline()`.
- On a multiply-imputed dataset, the **Independent Samples t-test** showed the median and range over the
  imputations instead of pooling. Student's and Welch's results are now each pooled by Rubin's rules.
- On a multiply-imputed dataset, pooled **Simple** and **Multiple Linear Regression** used Rubin's 1987
  degrees of freedom, so their p-values were slightly smaller than R's `mice`. They now use Barnard and
  Rubin's degrees of freedom with the residual df, as `mice::pool()` does.
- Edits to a built-in dataset (cells, added columns, labels and other variable definitions) were not saved in
  projects: a reopened project showed the dataset as shipped, and its results no longer matched its data. An
  edited built-in dataset is now saved with its data, and its definitions are always saved. Opening a project
  never overwrites a built-in dataset you have edited since the app started; the project's version opens under
  a new name instead.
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
- **The MEWMA chart did not subtract the mean**, so on an in-control process every point was flagged (all 80
  of `spc_multivariate`). The data are now centred and scaled by the sample mean and covariance, the
  simulated limit treats each simulated sample the same way, and the table shows the first and largest MEV
  and the seed.
- Random-effects meta-analysis never showed its **prediction interval**: metafor 5 no longer stores it on the
  fit. It now comes from `predict()` (BCG: OR 0.475, PI 0.144 to 1.570). Heterogeneity analysis's Overall
  effect table showed only dashes; it now carries the pooled estimate.
- Trim-and-fill, subgroup and network meta-analysis estimates were shown as log odds ratios without a label,
  beside pooled tables on the ratio scale. They are now exponentiated and the column names the measure.
  Network meta-analysis has a "Smaller effects are" option for its P-score ranking, which always treated
  larger effects as better.
- **Select Cases, Filter and Compute** gave an SQL error for a column named after a reserved word, such as
  `group = 'A'`. Such names are now quoted when the condition would not otherwise parse. The SQL examples on
  the Analyze page quote `"group"`.
- **Table 1** with Parametric or Non-parametric group tests and three or more groups left the p-values of
  continuous rows blank, and Parametric still showed median (Q1, Q3). Parametric now shows mean (SD) with
  Welch's t-test or Welch's one-way ANOVA, Non-parametric uses Wilcoxon or Kruskal-Wallis, and the footnote
  names the test for each row. Continuous Outcome by Group named its row `y`; it now uses the variable.
- The Bayesian analyses, Calibration Curve, Prediction Model Validation and Penalized Cox drew random numbers
  without a seed, so their values changed from run to run. Each has a **Random seed** option (default
  20261009) and reports the seed it used.
- The Bayesian option of the independent t-test ordered the groups itself, so its posterior difference had the
  opposite sign to the classical Difference (G1 - G2), and its table's n showed one group only. It now uses the
  classical test's groups and shows both sizes ("13 + 19").
- Installing a module that was refused (an unsafe path in the zip, or code that does not load) deleted the
  installed copy and could leave some files behind. The installed copy is now replaced only once the new one
  loads.
- **Reset to original** failed for the generated example datasets (`clinical_example`, `mmrm_trial`,
  `competing_risks`, `dif_items`) with "Original CSV not found". They now reset to their generated data and
  labels.
- The EWMA chart applied run rules to its own smoothed series, whose values are correlated, and so warned on
  in-control data; its rule 1 also used 3 sigma whatever L was. It now signals only beyond its limits, at the
  chosen L, and lists those points.
- **Define Missing Values** stored `90:99` as a text code, which matches nothing in a numeric variable. A
  colon now writes a range, and a text code for a numeric variable is refused with the accepted forms.
- Reliability printed omega hierarchical for a one-factor model, where it is not defined (it came out above
  omega total). It is now given only for two or more factors.
- ROC Criterion Analysis pointed to ROC Curve Analysis for the AUC's confidence interval, which it did not
  give. ROC Curve Analysis now reports the DeLong standard error and CI.
- Log-rank, Kaplan-Meier, Cox regression and the Graph Builder survival charts rejected status coded 1/2
  (2 = event, as in the `lung` data), which the Survival Models dialog accepts. They now read it as R's
  `Surv()` does.
- Gwet's AC1 message used other cut-offs than its table ("Moderate" beside "Substantial" at .672). The
  unequal-variance caution of the t-test called the median-centred test "Levene"; it now says Brown-Forsythe.
  The p and u charts no longer warn that a chosen sample-size column is constant. The data summary counted
  33 distinct names in mtcars's 32 rows (an estimate); counts are now exact. The Script editor exported R
  scripts as `.py` files with a Python header; they are now `.R` files.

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

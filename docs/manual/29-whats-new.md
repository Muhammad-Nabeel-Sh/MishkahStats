# 29. What's new

This page is a short, user-oriented tour of recent changes in Mishkah Stats.
The authoritative, complete list — including locked default changes — is in
[CHANGELOG.md](../../CHANGELOG.md); the installed version, revision and
engine versions are shown on the **About** screen (click the logo).

## Mishkah Stats name and continuity

The app was called **Statistics Desktop** until December 2026. The newer
releases renamed it to **Mishkah Stats** with a new logo and start-up screen.
Existing work carries over:

- projects are saved as **`.mishkah`** files; older **`.sdproj`** files still
  open;
- datasets from the earlier version stay in `~/.statistics-desktop` when that
  folder holds them; new installations use `~/.mishkah-stats`;
- the environment variables were renamed to `MISHKAH_*`; the older
  `STATSDESKTOP_*` names still work;
- the new app installs as a separate program from Statistics Desktop; you can
  uninstall the old one afterwards.

## Updates and the About screen

- About five seconds after start-up the app checks whether a newer version
  is out, unless you switch **Check for updates when the app starts** off on
  the **About** screen (opened from the logo). A failed check at start-up is
  silent.
- When an update exists, a notice **"Mishkah Stats <version> is available"**
  offers **Update** or **Later**; after the download, **Restart to update**.
  Nothing downloads or restarts without your click.
- One-click updates work for the Windows `.exe` installer, macOS and the
  Linux `.deb` (Linux prompts for your password through the system dialog).
  `.msi` installs show a link to the release page instead of updating in
  place.
- Updates are **signed**; the app installs only updates signed with the
  project's key. A package that fails verification is discarded and reported.
- The About screen shows version, revision, R/Python versions, the AGPL-3.0
  licence, source and citation links, and the update controls.

## Data and tables

Recent releases added data-entry and preparation features:

- **Series fill** in the Data Tables grid: drag the fill handle to continue
  numbers, dates and text ending in a number; **Ctrl** while dragging swaps
  copy/series behaviour.
- **Nested one-way ANOVA** suggestion for the **Nested** layout of Data
  Tables.
- **Draw a Sample (new dataset)** — simple, stratified, systematic and
  cluster samples, written to a new dataset with probability, weight,
  population and design columns. The chosen seed is reported and saved in run
  history.
- **Survey Sample Size (Margin of Error)** on **Power & Sample Size** (46
  calculators in total).
- **Restructure: Wide → Long** with several **Variable groups** (each group
  becomes a column) and an index column.
- **Multiple-response sets**: define them in Variable View (or import from
  `.sav`); analyse with **Multiple Response Frequencies** and **Multiple
  Response Crosstabs**.
- **Add analysis** on **Data Tables**: put any suitable catalogue analysis on
  a typed table; it reruns whenever the table values change, with **Edit** and
  **Remove**.
- Two new analyses (357 in all) and one new data-preparation step (29); their
  options are in the locked release defaults.
- Window dragging: the window can be moved by dragging anywhere along the top
  band (and double-clicking maximises/restores); the band stays in place while
  scrolling. The start-up screen can be dragged too.

## More analyses, same workflow

- The catalogue now has **357 built-in analyses** and **29 data-preparation
  steps** (plus the bundled **Weighted Kappa** module and any modules you
  install). Recent additions include the sample-size and survey features
  above and the capability to add any analysis to Data Tables.
- All analyses carry **validation tiers** — **Validated**, **Cross-checked**
  and **Experimental** — in their dialogs and results, with evidence under
  **Evidence** on the Output page.
- **Validity & assumptions** cautions computed from your actual data and fit
  suggest alternative methods (for example Welch's test, robust SEs, Fisher's
  exact test, negative binomial) with one-click **Run …** actions.
- **Model builder** dialogs (Linear, Generalized Linear, Mixed, Generalized
  Mixed, GEE, Survival) include multiple imputation and package compatibility
  presets.

## Reliability and correctness fixes

The release notes document many corrections found by independent
cross-checking before release — including wrong post-hoc adjustments,
several non-parametric tests, kappa coefficients, ARIMA and k-means
procedures. In the most recent update cycle:

- Reopening a `.mishkah` project with a multiply-imputed dataset now keeps
  the imputation setting, so the m imputed copies are pooled correctly (an
  older project is recognised when its imputation is certain; otherwise a
  warning appears).
- Pipelines and recipes carry the dataset's Select Cases, Weight Cases, Split
  File, imputation and user-missing settings through every later step; if a
  step removes or renames a column one of those settings needs, the analysis
  stops and says which.
- **Define Missing Values** no longer erases anything. It used to clear the
  label, measurement level, value labels and type of every variable in the
  dataset (and pasting reshaped columns, or inserting or deleting a column or
  row in the spreadsheet, did the same to the columns they kept). Variables now
  keep their definitions, and Define Missing Values changes only the
  missing-value codes.
- **Undo, redo and Undo last prep** now put back the variables' labels,
  measurement levels, value labels, types and missing-value codes along with
  the data. A Variable View edit made after the step is undone with it. Redo
  brings it back, but **Undo last prep** has no Redo, so there the later edit
  is lost.
- **Two-group analyses stop when a named group is not in the data** (22
  analyses, including the t-tests, Mann-Whitney, Kaplan-Meier, log-rank, the
  two-sample proportion test and two-group effect sizes). Before, a group that
  had been renamed or removed by Select Cases made the analysis silently
  compare another group. Now it stops and names the group, the variable and
  the levels present (under Split File only the splits without the group
  stop). With no group chosen, the first two levels are still used. When only
  **Group 2** is chosen and it is the first level, that level is now group 2
  and the next level group 1, so the sign of a difference or effect from such
  a run is the opposite of before.
- **The Mann-Whitney rank-biserial r has the usual sign**: positive when group
  1 tends to be higher, r = P(group 1 > group 2) − P(group 1 < group 2). Results
  run with earlier versions show the opposite sign; the size is unchanged.
- Data Tables backed by the browser/workspace are preserved if the server
  store temporarily refuses them, with a clear warning.
- Undo after changing a Data Table's type restores the cells and analyses
  together.
- **Save project…** now offers to include datasets created during the
  session that nothing in the project uses yet (such as samples or cleaned
  copies), instead of silently leaving them out.
- Exported R/Python code escapes special characters in Select Cases
  conditions, weight/split names and multiple-response set names, so a quote
  or newline in a name cannot turn into code.

## Validation

The validation programme checks every analysis against independent
implementations, published examples and NIST reference datasets and labels
each method as **Validated**, **Cross-checked** or **Experimental**. See
[VALIDATION.md](../VALIDATION.md) for the full tier lists, the evidence, the
known limitations (including the experimental analyses to check) and the
release-defaults lock.

## Known limitations

- **Experimental analyses** (15 of the 357) are listed in
  [VALIDATION.md](../VALIDATION.md#6-validation-tiers); check important results
  from them against another package.
- **Installers may not be code-signed yet.** Windows SmartScreen and macOS
  Gatekeeper can warn; verify the published SHA-256 checksums and follow your
  IT policy.
- **English only**; the earlier partial translation was removed.
- **A full screen-reader audit** of every dialog is still to do.
- **The road to 1.0:** plans for validation, code signing, clean-machine
  installs and 1.x features are in [ROADMAP.md](../ROADMAP.md).

## Staying current

- **About → Check for updates** checks on demand; the startup check can be
  toggled there.
- Read the full [CHANGELOG.md](../../CHANGELOG.md) for every change (including
  changed defaults); release notes and downloads are on the project's
  [releases page](https://github.com/Muhammad-Nabeel-Sh/MishkahStats/releases).
- Subscribe to the [Roadmap](../ROADMAP.md) for what is planned and
  [VALIDATION.md](../VALIDATION.md) for the evidence behind the counts.

Return to the [manual contents](README.md).

# 15. Troubleshooting and FAQ

This article covers the common things that go wrong and the questions users
ask most often. It refers to the app interface; developer-only commands are
marked as such.

## The local engine

Mishkah Stats runs its analysis engine as a local service beside the app.
Almost every page depends on that engine being reachable.

### The app shows "Starting local analysis engine…" for a long time

The splash screen displays **Starting local analysis engine…** while the
engine opens the data store and loads its modules. Normally this takes a few
seconds. If the engine fails to answer, the splash shows **"Engine offline —
you can continue and retry later."** with a **Continue anyway** button.

- Wait a few seconds: the first launch can take longer.
- If it stays offline, close the app and start it again.
- A banner across the top of the workspace appears whenever the engine is
  unreachable: **"The local analysis engine is unreachable. Pages may show
  failed requests until it comes back."** Press **Retry connection** in the
  banner once the engine is running.
- The dot at the bottom of the navigation rail shows **Engine online** or
  **Engine offline**.

If you run from source (see
[DEVELOPER.md](../DEVELOPER.md#2-running-from-source)) check the `[engine]`
output and `http://127.0.0.1:8765/health`. A port already used by an older
engine gives 404s on new endpoints: find the process on port 8765 and stop
it, or start the engine with a different port.

### "datasets.duckdb ... used by another process"

Only one engine can open a data folder at a time. This message appears (in
development) when two engines share the same data folder. Close the other
app or development engine, or give this one a separate data folder with
`--data-dir`.

### Where is my data stored?

By default in a **`.mishkah-stats`** folder in your user profile (Windows:
`C:\Users\<you>\.mishkah-stats`). If you used the earlier
**Statistics Desktop** app, its `.statistics-desktop` folder is used when it
holds data and the new folder does not, so existing datasets stay put.
Developers can override the location with `MISHKAH_DATA_DIR` (or the older
`STATSDESKTOP_DATA_DIR`).

Inside that folder are the app's own datasets and history (the DuckDB
`datasets.duckdb` file), and a `modules` folder for installed analysis
modules. Your `.mishkah` project files are saved wherever you choose them
(see **Save project…** on the Output page). To move your analysis to another
computer, save a `.mishkah` project and open it there (see
[Projects and automation](08-projects-and-automation.md)).

The app checks for updates online; otherwise your data stays on this
computer. Projects and exported files are only shared when you send them.

## The R runtime

Many analyses run in the bundled R runtime; you never install R yourself.

- The **Meta-Analysis** page shows whether the bundled R runtime is ready.
  If it is missing, its banner lists missing packages or an error and points
  to the remedy.
- An R-backed analysis result may say **"R runtime unavailable: …"** (for
  example multiple imputation needs `mice`). Some analyses have a Python
  fallback; if a fallback is used, the provenance line under the result says
  so and gives the reason.
- **Copy code** for R-backed analyses produces R you can run in the bundled
  runtime or in your own R installation.
- If you installed from a package, reinstall it to restore the runtime; if
  you run from source, rebuild it with
  `scripts\build_r_bundle.ps1` (Windows) or `scripts/build_r_bundle.sh`
  (macOS/Linux) — see [DEVELOPER.md](../DEVELOPER.md).

## Analyses and results

### A run does not start, or the Run button is disabled

- Check that every **required** role is filled and the dialog shows no
  validation message.
- The dataset must have a column suitable for the role. If a column is
  missing from a drop-down, check its type/measurement level in **Variable
  View** (for example numeric for a continuous variable, nominal or ordinal
  for a grouping variable) or use **Change Variable Type**.
- If No dataset is selected, go to the **Data** page and select or import one.

### A run takes long or looks stuck

The dialog shows **Queued…** while it waits for a worker and **Running…**
with elapsed seconds while it runs. Press **Cancel** to stop a queued or
running job where the dialog offers it. R-backed jobs can be slower on large
data, complex mixed models or simulations; the engine allows long R calls.
Data-preparation steps that change the data cannot be interrupted once
started. If the app itself is unresponsive, close and restart; results already
saved remain available.

### "N cell edit(s) could not be applied" in the Spreadsheet

The Spreadsheet coerces every value to the column's type. A value that does
not fit is refused: the cell is highlighted and listed below the grid. Fix
the value or change the variable's type in **Variable View** / **Change
Variable Type**, then try again. Pending edits are saved automatically; press
**Ctrl+S** to save immediately.

### "The grid is read-only" on Data View

**Data View** is a read-only preview. Press **Edit in Spreadsheet** (or switch
to the **Spreadsheet** tab) to change values.

### Why did a number differ / Verify shows "differs"?

When you reopen a project, **Verify: re-run every result** re-runs each
analysis and compares it with the saved result. It reports counts of
identical, equal to 9 digits, differs, failed and skipped. Numbers can change
when:

- the app, engine or an R/Python package version changed;
- the data underneath changed (including labels or categories renamed after
  the analysis was saved — for example some two-group analyses follow a group
  level that still exists);
- an analysis that uses random numbers ran with a different seed.

Use **Re-run** on the Output page for a single result, or check the
provenance line to see versions and seed. If you suspect a wrong number,
follow the reporting steps below.

### A result card says "Render error"

A value could not be drawn. Press **Retry render**; if it persists, remove or
re-run the result (the error panel says which). Removing a result only
deletes it from the Output log, not the dataset.

### The result shows "cached"

A badge **cached** means the engine returned a stored result for the same
analysis, dataset and options. It is normal; **Re-run** forces a fresh run if
the data changed in a way the cache did not see (usually an edit clears the
relevant cache).

### Missing values are being analysed as real numbers

Codes like `-99` are ordinary numbers unless you mark them as missing. Set
user-missing codes in **Variable View** (for example `-99, 999` or
`90:99`) or run **Define Missing Values** from **Analyze → Data
Preparation** (that step blanks the coded values in the dataset; **Undo last
prep** brings them back). Then check with **Missing Values Report**. Values from SPSS
`.sav` files usually arrive with their missing codes already defined.

### "The table is not saved yet" when adding an analysis to Data Tables

Press **Analyze now** on the Data Table toolbar first (and make sure the table
has enough values). **Add analysis** becomes available when the table has its
dataset. If a previously added analysis stops working after you renamed or
removed a column, its card shows the missing column or group; press **Edit**
(or **Configure**) and choose a replacement.

## Files, saving and the workspace

### My report or output was not saved

- **The report could not be saved: … Changes are kept in this window and
  saved when the engine answers.** Keep the app open; the report is retried
  when the engine reconnects.
- If **Output not saved:** appears on the Output page, the engine storage may
  be unavailable (disk full or engine offline). Free disk space and retry.
- Tables on **Data Tables** warn if the workspace write fails; they stay in
  memory for the session but will not persist until saving works again.
  Use **Copy table** or **Open in Data** to preserve them.
- Saving a project (**Save project…**) writes a `.mishkah` file directly; keep
  a copy on another drive if the work matters.

### An import note appeared

After importing a file, a blue note can report something the import could
not keep (for example a multiple-response set that could not be read safely,
or extra details). The dataset still imports; press **Dismiss** to close the
note. If critical metadata is missing, fix it in **Variable View**.

### I reset or deleted a dataset by accident

- **Reset to original** restores the imported dataset and discards edits
  (it asks for confirmation first).
- **Delete** removes the dataset only after you type its name to confirm.
- There is no recycle bin for deleted datasets in the app. The Output log and
  saved `.mishkah` projects may still hold results, and exports/backups are
  your safety net. Keeping a `.mishkah` project with **Autosave here** is the
  recommended protection for important work.

### Earlier results did not reappear at launch

Each launch starts with an empty Output log. If results from earlier sessions
are stored, a banner on the Output page says how many and offers **Import
them** or **Delete them**. Opening a `.mishkah` project restores its saved
results, tables and report.

## Updates

- The app checks for an update shortly after start-up unless you turn off
  **Check for updates when the app starts** on the About screen (open it from
  the logo). You can always press **Check for updates** there.
- When an update exists, a notice offers **Update** or **Later**. NSIS,
  macOS and `.deb` installations download and install the update and restart.
  Some formats (for example MSI) provide a link to the download page instead.
- If the connection is unavailable, the screen says **"Couldn't check for
  updates. Check your internet connection and try again."**
- If a package fails its signature check, the app reports that it **could
  not be verified and was discarded**. This protects you from a tampered
  download; download again later rather than trying to bypass it.
- If a download is interrupted, check your connection and use **Update
  again**. If installing fails, the notice says the update could not be
  installed (restart and try again, or use the release page); if the update
  installed but couldn't relaunch the app, it asks you to restart Mishkah
  Stats manually.

## Error messages and what they usually mean

| Message | Meaning / what to do |
|---|---|
| **The local analysis engine is unreachable** | The engine did not answer. Wait, press **Retry connection**, or restart the app. |
| **R runtime unavailable: …** | The bundled R runtime or a needed R package is missing or failed to start. Reinstall the app (or rebuild the runtime in a source checkout). |
| **R runtime not available. … Missing packages: …** (Meta-Analysis) | The R runtime could not be found or lacks listed packages. Reinstall/rebuild. |
| **This table has no suitable column … any more** | A Data Table analysis references a column or group that changed. Edit the analysis and choose again. |
| **This step has no preview — it applies to the dataset** | Normal note for preparation steps that cannot preview (for example reshape or impute); it applies when you confirm. |
| **This dataset is already imputed (it has Imputation_).** | Multiple Imputation refuses a dataset that already has the `Imputation_` column. Do not impute it again; use the existing imputed dataset or the original. |
| **This dataset holds multiply imputed copies of each case …** (Draw a Sample) | Draw the sample from the original dataset, then impute. |
| **unsafe path in the zip: …** (installing a module) | The module archive contains a path outside its folder; it was refused. Install only modules from sources you trust. |
| **This result could not be rendered / Render error** | A value could not be drawn; press **Retry**, or remove/re-run the result. |
| **Could not check for updates** | No internet connection or update server unavailable; try again later. |

## FAQ

**Do I need Python or R installed?**
No. The desktop app ships its own Python engine and R runtime. Python is only
needed if you run from source.

**Does the app send my data anywhere?**
No. Datasets, results and projects stay on this computer. The app goes
online only to check for and download updates.

**Why do some analyses show a validation badge?**
Every analysis is rated **Validated**, **Cross-checked** or **Experimental**
depending on how it has been checked. See
[Reading results](04-reading-results.md#validation-tiers) and
[VALIDATION.md](../VALIDATION.md). The badge describes the method's checks,
not whether your data meet its assumptions.

**What is the difference between the Test Catalog and Test Finder?**
The **Test Catalog** is the reference library of analyses (assumptions,
formulas, decision rules, interpretation). The **Test Finder** asks about
your study and recommends which analysis to use, then links to that page.
Both can send you to **Analyze** with the dialog open.

**How do I cite or report the software?**
See `CITATION.cff` and the About screen (version, revision, R and Python
versions). The provenance line at the bottom of every result gives the exact
engine and package versions for a specific analysis.

**Can I use a project from an older version?**
Yes — open `.mishkah` files, and the older `.sdproj` format is accepted by
**Open project…**. Older data folders are read from their previous location.
Use **Verify: re-run every result** after updating the app to check every
saved number still reproduces.

**Can I share a project with a co-author?**
Yes. Save a `.mishkah` project (**Save project…** on Output), include the
datasets it needs, and send the file. The recipient needs Mishkah Stats (the
same or a newer version) and can press **Verify** to re-run every analysis.
Remember that the file contains the data.

**Can I use Mishkah Stats offline?**
Yes, including analyses and reports. Only update checks and update downloads
need a connection.

**How do I install an analysis module?**
Use the **Modules** page in the **Reference** group and install a module
`.zip`. Modules run with the app's permissions, so install only modules you
trust. See [Writing an analysis module](../guide/modules.md).

**How do I report a wrong result or a bug?**
Follow [CONTRIBUTING.md](../../CONTRIBUTING.md). For a wrong result, include:
the analysis and options (the **Copy code** / Reproduce code gives both); a
small dataset that shows the problem; what you expected and where that
number comes from (package version, textbook page, hand calculation); and the
**provenance** line under the result. Do not report security problems in a
public issue; follow [SECURITY.md](../../SECURITY.md).

**Where can I learn more?**
The rest of this manual, the [Test Catalog](07-reference-pages.md), the
in-app **Glossary**, and the [developer guide](../DEVELOPER.md) for internals.
The [validation dossier](../VALIDATION.md) records how the analyses were
checked.

Next article: [16. Scripting with Python](16-scripting-python.md).

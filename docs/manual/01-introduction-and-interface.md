# 1. Introduction and the interface

## What Mishkah Stats is

Mishkah Stats is a free, open-source (AGPL-3.0) desktop statistics workbench
built around the familiar **Data → Analyze → Output** workflow. It runs on
Windows, macOS and Linux, works offline, and keeps your data on your own
computer.

Under the hood it combines a local Python analysis engine, a bundled R runtime
(no separate R installation is needed), and a DuckDB data store. For you, the
practical consequences are:

- **Everything is local.** There is no account and no cloud service; the
  analysis engine runs beside the app window.
- **Results are transparent.** Every result can show its tables, figures, a
  step-by-step derivation, validity cautions and a checklist, plus the software
  versions that produced it. **Copy code** gives runnable R or Python that
  reproduces the numbers.
- **Results are validated.** Analyses carry a validation tier, and many have a
  reference test against an independent package or published example.
- **Work is reproducible.** Projects (`.mishkah` files) store datasets,
  results, data tables and reports, and can re-run every analysis to verify
  nothing changed.

The app covers 357 analyses and 29 data-preparation steps, from basic
descriptive statistics and t-tests to clinical, survival, quality, mixed-model
and evidence-synthesis methods.

## Starting the app

When the app opens, a splash screen shows **"Starting local analysis engine…"**
while the engine starts. Once the engine answers, the workspace loads.

The first time the app is ready, it asks **"How would you like to start?"**
with three choices:

| Choice | What happens |
|---|---|
| **Use a built-in dataset** | Opens the dataset picker on the **Example datasets** tab. Bundled datasets are ready to explore and are sorted by domain and the tests they suit. |
| **Import your data** | Opens a file chooser for CSV, Excel, SPSS, Stata, SAS, R or Parquet files, then shows any import options before loading. |
| **Enter data by hand** | Opens **Define your variables** so you can name your variables and types, then type values into the spreadsheet. |

You can close the prompt (or press **Esc**) and switch datasets at any time
from the Data page.

The prompt remembers what you used last: the footer shows **"Last time: …"**
and **Esc** keeps that dataset active.

### If the engine does not start

If the local engine cannot be reached, an amber banner appears at the top of
the workspace:

> The local analysis engine is unreachable. Pages may show failed requests
> until it comes back. **Retry connection**

The status indicator at the bottom of the navigation rail also shows **"Engine
offline"**. Pages stay open, and you can press **Retry connection** once the
engine is available again. While the engine is starting, the splash screen
offers a way to skip waiting if the start times out.

## The window at a glance

The app window has four parts:

1. **The navigation rail** on the left: a narrow column of coloured icons
   grouped under headings. Hover or focus an icon to see its label in a
   tooltip; click it to switch pages.
2. **The workspace** on the right: the current page. Each page has its own
   header, toolbar and content. Only one page is shown at a time, and moving
   between pages does not cancel work you have started.
3. **The title bar**: in the desktop app, a thin strip across the top moves
   the window; double-click it to maximise. The sidebar's empty space also
   moves the window.
4. **Floating windows and dialogs**: for example the **Float data** viewer,
   which stays open and resizable while you move between pages.

At the top of the rail is the app logo. Click it to open the **About** screen
(look there for version information and update actions). If an update is
available, a small dot appears next to the logo.

At the bottom of the rail is a status dot and the label **"Engine online"**
(or **"Engine offline"** while the engine is unreachable).

## The navigation rail

The rail is organised into six groups, mirroring the order you might use them.

### Workflow

The core path for almost every session.

| Page | Purpose |
|---|---|
| **Data** | Import, browse, view and edit datasets; set variable metadata; run quick transforms; check the dataset before analysis. |
| **Data Tables** | Prism-style typed tables (column, XY, grouped, contingency, survival, and more) with analyses that rerun as you type. Tables become the active dataset only when you press **Open in Data**. |
| **Analyze** | Choose from the full catalogue of analyses and data-preparation steps, grouped by purpose. |
| **Output** | The running log of results: tables, figures, derivations, cautions, checklists, code, and project save/open/verify controls. |

### Calculators

| Page | Purpose |
|---|---|
| **Power & Sample Size** | 46 calculators for power, sample size, precision, survey sample size and pilot planning, with curves and a validation status badge. |
| **Distributions** | Interactive probability distributions, overlays, a CLT simulator, random/patterned data generation and distribution fitting. |
| **Meta-Analysis** | Evidence synthesis: fixed/random models, forest and funnel plots, heterogeneity, subgroups, meta-regression, publication bias, network meta-analysis, diagnostic accuracy, GRADE and RevMan import/export. |

### Design

| Page | Purpose |
|---|---|
| **Trial Design** | Group-sequential boundaries, prediction-model sample size, cluster/stepped-wedge and mixed-model simulation, SEM and mediation power. |
| **Design of Experiments** | Factorial, fractional, Plackett–Burman, Box–Behnken, CCD, optimal and other designs, with run sheets exportable or usable as datasets. |

### Reference

| Page | Purpose |
|---|---|
| **Test finder** | A guided wizard that suggests analyses from your study question and design. |
| **Test Catalog** | Reference pages for analyses: assumptions, formulae, decision rules and interpretation. |
| **Glossary** | Statistical terms with formulas, cross-references, search and favourites. |
| **Study designs** | Design recommendations, bias matrices/checklists and epidemiology calculators. |
| **Modules** | Installed analysis modules: list, install from a `.zip` and uninstall. |

### Reporting

| Page | Purpose |
|---|---|
| **Graph Builder** | Build charts from any dataset with axes, palettes, overlays and annotations; export in several formats. |
| **Graph Explorer** | Interactive teaching graphs across many categories. |
| **Report** | Assemble a publication document from tables and figures; export to Word, PowerPoint, HTML, Markdown, LaTeX or PDF. |
| **Tabulation** | Ready-made summary tables: frequencies, cross-tabulations, descriptives, pivot tables, and diagnostic-accuracy, agreement, regression and survival tables. |

### Automation

| Page | Purpose |
|---|---|
| **Script editor** | Write Python or R against the active dataset, with examples and an isolated run environment. |
| **Pipelines** | Saved chains of steps (prepare → analyse → script), including presets. |
| **Run history** | A log of analysis and script runs, with replay and code export. |
| **Scheduler** | Run pipelines or recipes on an interval, keeping the last output. |

## How pages are laid out

Most pages share the same visual vocabulary:

- **Cards** hold the main controls or content, separated by spacing on a dark
  surface.
- **Tabs** switch views inside a page — for example **Data View**,
  **Spreadsheet** and **Variable View** on the Data page.
- **Dialogs** collect inputs before an action and check them as you type.
- **Tables** in results and references are styled consistently, with numeric
  columns right-aligned.
- **Error and warning panels** use colour and are announced to screen readers;
  the app supports keyboard navigation, a **Skip to main content** link and
  focus trapping in dialogs.

The Workspace page for **Data** keeps its dataset bar at the top: a dataset
button (**Browse datasets ▾**) showing the active dataset's name and size,
import control, **Dataset actions** (**Reset to original**, **Delete**) and a
**Transforms** toggle. The sections below assume you have opened the app and
can see this rail.

## Your first five-minute walkthrough

1. **Start with data.** Accept **Use a built-in dataset** on the launch prompt,
   or import a file. On the Data page the active dataset's rows and columns
   appear in **Data View**.
2. **Check it.** Press **Check data** to run the readiness scan. It flags
   missingness, collinearity, constant columns, tiny groups and extreme skew
   before you analyse. Press **Summary** for per-column statistics.
3. **Run an analysis.** Open **Analyze**, find the method you need (the **Test
   finder** can suggest one), fill in the dialog and run it. Every result
   appears on the **Output** page.
4. **Read and check the result.** Each result keeps its tables, figures,
   step-by-step derivation, validity cautions and checklist. Use **Copy code**
   to reproduce it in R or Python.
5. **Save your work.** On the Output page choose **Save project…** to write a
   `.mishkah` file with your results, tables, reports and the datasets they
   use. **Open project…** reopens it; **Verify: re-run every result** reruns
   every analysis and compares the numbers with those saved. Autosave keeps
   the project up to date as you work.

## Projects and settings that carry across analyses

- A project (`.mishkah`) is the unit of saved work. It stores results, data
  tables, reports, and the datasets they use with their settings.
- **Select Cases**, **Weight Cases** and **Split File** (steps in **Analyze →
  Data Preparation**) stay on until you switch them off, as in SPSS. Each
  result says which were on, and settings are listed with the dataset they
  belong to.
- Page size, hidden columns, grouping and sort order in **Data View** are
  remembered per dataset.
- The Output log and the report are saved automatically and survive restarts.

## Where to get help inside the app

- **Test Catalog** — reference for each analysis.
- **Test finder** — suggests an analysis from what you want to do.
- **Glossary** — definitions and formulas.
- **Study designs** — design guidance and epidemiology references.
- **Validity cautions** on any result — what to check and what alternative
  test may be needed.
- **About** (the logo button) — version and update controls.

Next article: [2. Data entry and editing](02-data-entry.md).

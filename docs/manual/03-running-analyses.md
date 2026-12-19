# 3. Running analyses

This article covers the **Analyze** page: choosing an analysis, filling in its
dialog and running it. Results appear on the **Output** page, which the next
article explains.

## The Analyze page

**Analyze** is the third item in the **Workflow** group of the navigation
rail. Its heading is **Statistical Workflow**. The page opens with:

- a **Search tests** box (`Search tests — e.g. Chi-square, ANOVA,
  Shapiro-Wilk…`) that filters the whole catalogue live and shows how many
  tests match;
- a sequence of **numbered sections**, one per stage of an analysis, each
  showing how many tests it contains:
  1. Data Preparation
  2. Explore & Describe
  3. Tabulation
  4. Normality & Distribution
  5. Variance & Homogeneity
  6. Independence & Collinearity
  7. Outliers & Influence
  8. Parametric
  9. Non-parametric
  10. Categorical
  11. Association & Regression
  12. Reliability & Agreement
  13. Prediction & Accuracy
  14. Mixed Models
  15. Psychometrics
  16. Causal Inference
  17. Bayesian
  18. Reporting
  19. Dimension Reduction
  20. Advanced / Specialized
  21. Quality & SPC

Press a section header to expand or collapse it, then click the analysis you
want. Sections may contain sub-groups with their own headings (for example
several kinds of regression under **Association & Regression**).

If no dataset is selected, a notice appears at the top with **Go to Data
page** and **Dismiss**. Analyses need an active dataset.

### Search

Type part of a test name, an abbreviation or a method. The matching sections
open automatically and the count beside the search box updates. Press the
section headers again or clear the search to return to the normal view.

### The Data Preparation section

The **Data Preparation** section has three extra panels above the steps:

- **Dataset preview** — the first rows of the active dataset, so you can see
  what a step will act on. Cells with no value show as `∅`.
- **Preparation history** — every data-preparation command you have run on
  the dataset, newest first, with its syntax and time. Press **Undo last
  prep** to roll back the most recent step. A checkpoint is saved before each
  run, so the last few steps can be undone.
- **SQL console** — run a single DuckDB query that replaces the dataset with
  its result. Write one `SELECT` or `WITH … SELECT` statement, referring to
  the active dataset by name (`SELECT * FROM anscombe WHERE age >= 18`) or as
  `{src}`. Other saved datasets can be joined by their id. Press **Execute**;
  the result message or error appears below. The **?** button opens
  **Available SQL functions**: a grouped list of every function supported in
  `SELECT` statements, with examples. Press the `?` or double-check the
  function name if a query fails.

## Opening an analysis dialog

Clicking an analysis opens a dialog titled with the analysis name and its
validation badge. At the top are:

- **Choose dataset** — opens the dataset picker, with the bundled examples
  that suit this analysis listed first. Picking one makes it the active
  dataset without leaving the dialog.
- Tabs **Dataset** and **Summary statistics** — appear only for analyses
  that can also run from summary statistics (for example a t-test from means,
  SDs and sample sizes). The **Summary statistics** tab has its own input
  fields; the button becomes **Run analysis (summary statistics)**.

The **Dataset** tab lists the analysis's roles and options. Depending on the
analysis you will see one or more of:

| Field kind | How to fill it |
|---|---|
| **Single variable** | A drop-down of columns. Only columns the analysis can use are listed. |
| **Variables (several)** | A checklist of columns. When there are more than eight, a **Search variables…** box appears with **All** and **None** buttons. |
| **Terms / formula** (model dialogs) | A text box for a model formula, with **Full factorial**, **Main effects** and clickable interaction terms built from the chosen roles. |
| **Number** | A numeric input with the allowed range. Out-of-range values are marked. |
| **Select** | A drop-down of choices. |
| **Checkbox / radio** | A switch or a set of mutually exclusive choices. |
| **Text** | A text box. Some have a **Function library** you can expand and click to insert a function with its description. |
| **Variable groups** | For instance the Wide → Long restructure, where you name several groups and order their columns. |
| **Multiple-response set** | A drop-down of the sets defined in Variable View. Sets that need fixing are marked, and the help text explains when no sets exist. |

Roles are pre-filled with likely variables from your dataset's metadata where
the app can tell (for example numeric columns for a numeric role). Change
anything as needed. Errors are shown inline before the analysis runs; the
**Run analysis** button stays disabled until the dialog is valid.

### Model dialogs

Six model dialogs — **Linear Models**, **Generalized Linear Models**, **Mixed
Models**, **Generalized Mixed Models**, **GEE** and **Survival Models** — use
one model-builder specification: factors and covariates, a formula, tests of
model effects (Type I/II/III, likelihood-ratio or Wald), coefficient coding,
estimated marginal means, planned contrasts, missing-data handling (including
multiple imputation) and **Use the defaults of** SPSS, SAS, Stata or R. See
[The model builder](../guide/model-builder.md) for the full tour.

## Running and cancelling

Press **Run analysis**. While the engine works:

- the button shows progress (**Queued…**, **Running…** with elapsed time); a
  busy or queued run can be cancelled with **Cancel**;
- you can close the dialog with **Esc** or the ✕; the run continues in the
  background;
- when it finishes, the result is appended to the **Output** page, and the
  left-hand **Runs** list on that page grows.

Some results are fast and come back immediately; others (R-backed models,
bootstrap or simulation procedures) take longer. The job queue runs them in
order and lets you cancel a queued or running job.

## Running from buttons instead of the catalogue

An analysis can also be started without expanding the catalogue:

- **Test Finder** — after answering the wizard, open a recommended test and
  press **Open in Analyze ▶**; the dialog opens with your chosen dataset. The
  screening checks beside a recommendation open the recommended assumption
  test directly.
- **Test Catalog** — a detail page has a **Run Analysis** section at the
  bottom with an **Open in Analyze ▶** button.
- **Data Tables** — **Add analysis** (see the [data guide](../guide/data.md))
  puts any analysis on a typed table. Its dialog switches to **Add to table**
  (or **Save changes** when editing) and the analysis becomes a live card on
  the table.
- **Dataset picker** — recommended tests under a dataset can be run directly
  from the picker.

## Results, caching and re-running

Every finished analysis becomes an entry on the **Output** page. An unchanged
run may show a **cached** badge, meaning the engine returned a stored result
for the same inputs. On the Output page each result has **Re-run** (for
analyses, not graphs) to run it again with the same settings, and **Remove** to
take it out of the list. Removing a result is immediate after a confirmation
click.

## Running summary-statistics analyses

A number of analyses accept summary statistics instead of raw data (for
example mean, SD and n per group for a t-test, or events and totals for a
proportion test). In such a dialog, open the **Summary statistics** tab: the
fields are the statistics the method needs, and the button runs the analysis
without using the active dataset. In the Output entry the dataset column shows
`(summary statistics)`.

## Data preparation steps

Most steps under **Data Preparation** change the active dataset rather than
producing a result (the read-only **Missing Values Report**, **Validate Data**
and **CDISC Check** report on the data without changing it). Their dialog
buttons reflect that:

- if the step supports a preview, the first button is **Preview changes…**.
  A preview panel shows the row and column counts before and after, and the
  first rows of the result. Then press **Apply changes** or **Cancel**;
- a step with no preview applies directly with **Apply to dataset**.

Each applied step is logged in **Preparation history** and in **Run history**
with a generated code line. Use **Undo last prep** to roll back the most
recent step, up to the saved checkpoints. Destructive steps are best avoided
on your only copy of data unless you have a project or export to hand.

## Common problems

| Problem | What to do |
|---|---|
| The run button will not enable | Complete required roles and fix any inline validation message. |
| A required role has no matching columns | Check that the variable has the right type or measurement level in **Variable View**; the analysis only lists compatible columns. |
| A summary-statistics tab is missing | That analysis cannot run from summary values — use its **Dataset** tab. |
| The run fails | The error message names the variable or condition; adjust the selection/options and run again. Check **Validity & assumptions** on any previous result for hints. |
| The engine is offline | The banner on the workspace tells you; press **Retry connection**. |

## A short example

1. Open **Analyze** and expand **Explore & Describe** or **Parametric**.
2. Click **Student's t-test (Independent)** (or search `t-test` and pick the one you
   need).
3. Choose the dataset if the active one is not the right one.
4. Set the continuous test variable and the grouping variable; adjust
   options such as confidence level or tests for equal variance.
5. Press **Run analysis**. The result opens on **Output**; inspect its
   cautions, tables and derivation as described in the next article.

Next article: [4. Reading results](04-reading-results.md).

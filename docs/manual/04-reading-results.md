# 4. Reading results

Every analysis writes its result to the **Output** page. This article
explains each part of a result so you can check it, understand it and reuse
it.

## The Output page

**Output** is the last item in the **Workflow** group. It has two columns:

- on the left, **Runs (n)** lists every result in the current log, newest
  first, with its title, dataset name, time and a `cached` note when a stored
  result was reused. Click an entry to scroll to it. The **Export HTML**
  button at the top of the list saves the whole log as a single HTML page;
- on the right, the stacked results. Each result is a card with a header,
  optional sections, its blocks of tables/figures/text, and a provenance
  footer.

Above the log is the **Project notes, autosave and reproducibility** panel.
The **Project notes** box (`Aims, decisions, what each analysis is for`) is
saved with the project and keeps your rationale next to the numbers. The
other controls in that panel, and the project bar below it (**Save project…**,
**Open project…**), are described in the [projects and automation
article](08-projects-and-automation.md).

When results from earlier sessions are waiting to be restored, a banner tells
you how many are saved and offers **Import them** or **Delete them**. The
Output page itself starts empty at each launch unless you import them or open
a project.

## A result header

Each result's header shows:

- the **title** of the analysis;
- a **validation badge** — see [Validation tiers](#validation-tiers) below;
- a **cached** badge when the result was returned from the engine's cache;
- the **dataset name** and the date and time it ran;
- the actions:
  - **Add to report** — sends the result's tables to the Report page as
    numbered tables;
  - **Re-run** — runs the same analysis again with the same options (not
    shown for graphs);
  - **Collapse / Expand** — folds the result body while keeping its header;
  - **Remove** — deletes the entry from the log (asks for a confirmation
    click).

## Validity and assumptions

When an analysis detects something you should know about, an amber panel
appears above its tables. Its header reads **Validity & assumptions (n)** and
shows a count of the **high**-severity items. Expand it to read each caution:

- a **title** and **detail** explaining the condition found in your data;
- a **recommendation** where the app can make one;
- for some cautions, a button that runs an alternative test directly
  (**Run …**) or opens the test to run (**Open …**). The new result is added
  to the end of the log.

Cautions come from the data and the fitted model, not from fixed rules, so
read them every time. For example, unequal group sizes and variances may
suggest Welch's test; small expected counts in a cross-tabulation may suggest
Fisher's exact test. The full list of guardrails is in
[VALIDATION.md](../VALIDATION.md#4-validity-guardrails-readiness-and-smart-defaults).

## Result blocks

A result's content is built from typed blocks:

- **Tables** — usually with a title, column headings that reflect variable
  labels, and a footnote explaining abbreviations, statistics or formatting.
  Numbers are formatted according to the active **number style** (APA, AMA or
  NEJM; choose it in the project bar on this page or on the Report page).
- **Figures** — interactive Plotly charts. Use the figure controls to expand
  the chart, open **Publication figure** (print-sized export), **Export**
  (PNG/JPEG/SVG at 1×–4×, HTML, CSV, or **Copy Python code**), or add it to
  the report. These controls are described with the graphs in the [reports and
  graphs article](05-reports-and-graphs.md).
- **Text and callouts** — interpretation paragraphs, blue information notes,
  green success notes, amber warnings and red errors. They explain the
  numbers and state what the analysis found.
- **Steps** — the step-by-step derivation, shown separately below.

### The checklist

When an analysis provides one, a collapsible checklist appears under the
blocks (for example assumptions to verify before trusting a model). Expand it
to see the items.

### Prediction profiler

For the linear model and generalized linear model results, a **Prediction
profiler** panel appears. Expand it to move one predictor at a time and see
the predicted outcome and its interval update.

## Step-by-step explanation

The **Step-by-step explanation** button expands a numbered derivation: each
step has a title, the formula in typeset mathematics, intermediate values and
sometimes a small table of the intermediate quantities. The steps are
produced by the engine from the same values used for the result tables, so
the derivation and the numbers cannot disagree.

If an older or experimental analysis does not emit steps, the panel says
**"Step-by-step is not yet available for this test."**

## Reproducible code

Press **Copy code** at the bottom of a result to copy runnable code that
reproduces the analysis outside the app:

- model-builder dialogs give readable **R** using the equivalent standard
  functions (`lm`, `glm`, `lmer`, `mmrm`, `coxph`, `geeglm`, `glmer`);
- other analyses give R or Python code matching the engine's own procedure.

The code is produced from the same settings the analysis ran with, so it
matches the result above it. If the analysis has a companion analysis you can
open with your chosen settings, an **Open in model builder: …** button appears
just above the steps.

## Validation tiers

Every analysis carries a validation badge in its dialog and on its result.
The badge tells you how well the number is checked:

| Badge | Meaning |
|---|---|
| **✓ Validated** | The analysis reproduces values printed in a published reference. |
| **≈ Cross-checked** | An automated test compares its numbers with another calculation. |
| **! Experimental** | Not yet checked against an independent reference — treat with extra care. |

Under the steps at the bottom of a result is a second badge line with an
**Evidence (n)** control when evidence items exist. Expand it to read the
specific tests or references that support that tier. The meaning of each tier
and the list of experimental analyses are in
[VALIDATION.md](../VALIDATION.md).

## Provenance

The last line of every result is its provenance: the app version, engine and
R/Python package versions, and the random seed when one was used. If a result
that normally runs in R fell back to its Python implementation, the line is
marked and gives the reason, so a silent change of implementation cannot go
unnoticed. This line is the one to quote when reporting a suspected wrong
result.

## Reading a result critically

A practical routine:

1. **Check which analysis ran** — title, dataset and time in the header.
2. **Read the caution panel first**, especially any **high** items. Run the
   suggested alternative if the assumptions are clearly violated.
3. **Read the headline table and its footnote**, then the interpretation
   text.
4. **Open the step-by-step explanation** to connect the statistic to its
   formula and intermediate values.
5. **Check the validation badge and evidence** to see how the method is
   checked.
6. **Copy the code** if you need to archive it, or **Add to report** to build
   the publication output.
7. If a number looks wrong, use the provenance line (versions, seed) and the
   code when [reporting the problem](../../CONTRIBUTING.md).

## If a result fails to display

If a result contains a value the interface cannot render, the card shows
**Render error** with **Retry render**. Removing or re-running the result
clears the problem.

## Results and saved work

Results stay in the current Output log while the app is open. They are saved
automatically so they can be restored later, and a full working session is
best kept as a project: **Save project…** writes a `.mishkah` file holding
the results, tables, report and datasets they use. The next article covers
reports and graphs; [projects and automation](08-projects-and-automation.md)
covers projects, verification, scripts, pipelines, history and scheduling.

Next article: [5. Reports and graphs](05-reports-and-graphs.md).

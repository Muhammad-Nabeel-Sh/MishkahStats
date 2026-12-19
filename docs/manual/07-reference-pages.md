# 7. Reference pages

The **Reference** group of the navigation rail holds the learning and lookup
tools. None of them changes your data; most can open an analysis or add
content to the report.

## Test Catalog

**Test Catalog** is the library of reference pages for the analyses in the
app, one for each analysis. The page has a **Search tests** box and the same
workflow sections as **Analyze**; expand a section to list its analyses and
click one to open its detail page.

A detail page can include:

- **Core Assumptions**
- **Explanation**
- **Formulae**
- **Decision Rules**
- **Interpretation**
- **Available Post-Hoc Tests**
- **Recommended Assumption Checks** — each with a button to run that check
- **Example**
- **Real-world Applications**
- a **Test Finder** note, shown only for analyses the finder does not offer
- a **Run Analysis** section at the bottom whose **Open in Analyze ▶**
  button switches to **Analyze** with that test's dialog open
- **Add to report** for the methods references (so the report's References
  block cites them)

Some analyses do not yet have a catalog page; they simply do not appear in
the catalogue list. A page's **← Back to catalog** button returns you to the
list you came from.

## Test Finder

**Test Finder** asks a few questions and recommends analyses, best match
first.

1. **Research Objective** — choose your goal from the drop-down (for example comparing groups, testing association or
   prediction, agreement, survival, quality control, Bayesian inference).
2. **Study Characteristics** — answer the questions that appear for
   that objective. **Infer types from active dataset** fills the answers from
   the variable types of the current dataset where it can, and a note says
   what it inferred. Some characteristics are fixed for an objective and are
   listed under the form.
3. Optionally, answer the refining question (**3. Refine Test Selection
   (optional)**) — choose one radio answer to narrow the list, or **All
   matches** to keep the full set.
4. Press **Find My Test**.

The **Results** panel then shows the ranked recommendations. Each result
gives:

- the **rank** and the test name, with an **R** badge when the test needs
  the bundled R runtime;
- **reasons** (✓) why it matches;
- **caveats** (⚠) to consider;
- **guidance** (◎) on using it.

Beside the list are shortcuts: **Plan sample size / power →** opens the
Power & Sample Size calculator with the chosen test, and for Quality/SPC or
Bayesian objectives a **Browse … tests →** button jumps to that catalogue
section. Under **Screening**, each recommended assumption check has a button
that runs that test directly from the current dataset. Click a recommendation
to open its full detail page (the same content as the Test Catalog), where
**Open in Analyze ▶** opens the test's dialog.

## Glossary

**Glossary** is an A–Z reference of several hundred statistical terms. Use
the **Search** box to filter terms as you type; arrow keys move through the
matches. Entries contain a definition, sometimes a formula, when-to-use
advice, pitfalls and links to a related calculator. The sidebar has an A–Z
index to jump to a letter, and each term can be marked as a **favourite**
(stored on the local browser/computer and shown separately) so the terms you
use most stay at hand.

## Study Designs

**Study Designs** describes study designs, their biases and how to reduce
them. Its left sidebar has:

- **Design Wizard** — answer questions about your study and get design
  recommendations;
- **Bias Matrix** — compare the main bias types across designs, with
  suggestions for reducing each bias;
- **Bias Checklist** — choose a design and rate each bias for your study
  (**Not Addressed**, **Partially**, **Fully Addressed**); the checklist
  summarises what is left;
- **Epi Calculator** — the built-in epidemiology functions (for example
  misclassification-bias OR correction), with an interpretation and **Add to
  report** for the results;
- **Design families** — browse the 71 design pages by family; open a design
  to read its description, suitability, biases and methods, and add its
  printable design blocks to the report.

## Modules

**Modules** lists installed **analysis modules** — optional analyses added
without changing the app. The page shows:

- an **Install a module (.zip)** file chooser — select a module archive; a
  message reports whether it installed or why not;
- a table of loaded modules with **Module** (name and description),
  **Version**, **Author**, **License**, **Source** (`bundled` or `installed`)
  and a **Remove** button for installed modules;
- **Modules that did not load** — any folder with a manifest problem is listed
  with the reason and is never half-loaded.

A loaded module appears in **Analyze** under the **Modules** category and
gets the same dialog, result page, citations and provenance as built-in
analyses. Modules run with the app's permissions, like an R package: install
only modules you trust. For how to write one, see
[Writing an analysis module](../guide/modules.md).

## Using the reference pages with analyses

- **Test Finder → Open in Analyze ▶** carries the chosen test into the Analyze
  dialog.
- **Test Catalog → Open in Analyze ▶** does the same.
- **Recommended Assumption Checks** and the finder's **Screening** buttons
  run checks directly on the active dataset and add their result to the
  Output log.
- **Add to report** on a test detail page adds the methods references; the
  report's **References** block then compiles them automatically.
- **Glossary** and **Study Designs** are quick lookups while you interpret a
  result; the **Output** page is where the result stays.

Next article: [8. Projects and automation](08-projects-and-automation.md).

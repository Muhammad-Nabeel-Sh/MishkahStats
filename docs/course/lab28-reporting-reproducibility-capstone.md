# Lab 28: Reporting and reproducibility capstone

> **Level:** Core · **Time:** 60–75 min · **Datasets:** `clinical_example` ·
> **Prerequisites:** Labs 4 and 8 (and preferably a regression lab 11/12)
> **Manual links:** [Publication tables and exports](../manual/20-publication-tables-and-exports.md) ·
> [Reading results](../manual/04-reading-results.md) ·
> [Projects and automation](../manual/08-projects-and-automation.md)

## Learning goals

By the end of this lab, students should be able to:

- assemble a formatted report from curated tables, analysis output and
  figures;
- edit report blocks, captions, footnotes and notes, and explain automatic
  numbering and references;
- choose template, number style and page setup appropriately and export to
  Word/PDF/HTML;
- copy reproducible code and save, reopen and verify a project so the report
  can be reproduced.

## Before you start

On **Data**, choose **Clinical Example (synthetic)** (`clinical_example`,
240 rows, 21 variables; recall `score` = Outcome Score, `group` = Treatment
Group, `age` = Age (years), `response` = Treatment Response). In **Variable
View**, confirm the labels and measurement types (`group` nominal, `score`/
`age` scale); add any value labels your instructor specifies. Turn off any
Select Cases/Weight Cases setting before running analyses so the whole
dataset is used.

## Part 1 — Collect results

1. Open **Analyze → Parametric → One-way ANOVA** with Test variable `score`
   and Grouping variable `group`. Run (or find the result you already ran).
   Record group n, mean and SD, F with df, p and η²/p effect size from
   Lab 8's answers.
2. On the **Output** page, find the result card. Press **Add to report** (this
   sends its tables to the Report page); also try **Copy code** and paste into
   a text editor: what language and analysis does it reproduce? (Do not paste
   it yet if you want to use it in Part 5.)
3. Confirm **Copy code** exists under the result and that **Step-by-step
   explanation** opens the derivation; this is the evidence you will cite in
   your report.

**Questions.**

- Confirm the one-way ANOVA group summaries and overall test from Part 1.
  Does the `Validity & assumptions` panel flag anything?
- What does **Add to report** take from an Output result? What does
  **Copy code** produce and why is that useful for reproducibility?
- Which parts of an analysis can you cite in a report: tables, figures,
  step-by-step derivation, validity cautions, validation badge, provenance?
  List at least four.

## Part 2 — Set up the report and add tables

1. Open **Report** (Reporting group of the navigation rail). Type a title in
   the report title box (for example `Clinical example report`).
2. Set **Template** = **APA 7** and **Number style** = **APA 7**. Open
   **Page setup** and choose paper A4 (or US Letter), portrait, margins (for
   example 1 inch), and tick **Page numbers**.
3. In the left panel, **Curated → Table 1 — Baseline characteristics**. Set
   **Group / strata (optional)** = `group`. Select variables `age` and
   `score` (and optionally `sex`, `response`). Keep **p-value**, **Overall**
   and **N** ticked; keep Missing = **If any** and Group test = **Automatic**.
   Press **Generate & add**.
4. Click the added table on the canvas to edit it. Read its caption, the
   analysis footnote and your own note controls. Set a caption (for example
   `Baseline characteristics by treatment group`), and add a note if needed
   (for example abbreviations). Record the first rows and the overall N.
5. In **Report → Sources**, click **From output**; find the One-way ANOVA
   result and press **Add tables**. (Alternatively use **From analysis** to
   configure another analysis.) Note that tables are numbered automatically.
6. Add another curated table if you want: **Continuous outcome by group**
   with Outcome `score`, Group by `group`, tick **p-value**, **Generate &
   add**.

**Questions.**

- What is the overall N in Table 1, and what are the group counts? Do they
  match the Lab 4 dataset counts?
- What are the age and score summaries in your table(s)? Compare the
  `Continuous outcome by group` p-value with the one-way ANOVA p-value from
  Part 1.
- What is the difference between the **caption**, the analysis **footnote**
  and **Your note**? Why should all three be considered separately?
- How are tables numbered if you add or delete or reorder them? Are figures
  numbered in the same sequence or separately?

## Part 3 — Structure the document and add a figure

1. On the Report canvas, click the `+` button between blocks (or use the
   empty-report buttons) and insert a **Heading** (level 1) with the text
   `Methods` (or `Results`). Add a **Text** block below it and write 2–3
   sentences comparing groups, using **bold**, *italic*, `code` or `$...$`
   math and a `- ` or `1. ` list at least once. Example:
   - `The one-way ANOVA compared Outcome Score across the four treatment groups (F(3,236) = ..., p < .001; η² = ...).`
   - Put a short list of follow-up items or a mathematical expression
     `$F(3,236)$`.
2. Optional: insert another **Heading** (level 2), for example `Figures`, or
   simply return to **Graph Builder** to create a figure.
3. Open **Graph Builder**, choose Chart = **Means Plot (CI)**, Dataset =
   `clinical_example`, X = `group`, Y = `score`, optional **Color by** =
   `response` or leave blank. Press **Render**.
4. Open the figure's **Publication figure** dialog. Choose preset **Single
   column (85 × 65 mm)** (or **Double column**), resolution **300 dpi**,
   **Text size** Auto (or 8 pt), **Typeface** Times New Roman (serif), tick
   **Include the title**, and check the preview. Press **Add to report** (not
   Save PNG, unless you also want a file).
5. In **Report**, select the added figure block: set a caption (for example
   `Mean Outcome Score by treatment group with 95% confidence intervals`),
   optional note, and width (for example 5.5 in). Add a **Page break** before
   the figure or tables if it improves layout.
6. Optional: insert a **References** block (only if your report's analyses or
   methods include citations; otherwise it says none cite sources). Move
   blocks with the tools or **Alt+↑/↓**; duplicate or remove a block as
   needed.

**Questions.**

- What did you change in the Publication figure dialog, and why does this
  matter for a journal (size, resolution, fonts, title)?
- What is the difference between pressing **Add to report** vs **Save PNG**
  in the Publication figure dialog?
- How does **APA 7** differ from **Plain** template in fonts, spacing and
  captions? What do number styles control (APA 7 / AMA / NEJM / Exact)?
- Does the report print the figure caption above or below the figure in APA
  7, and in Plain? Where do table captions go?
- Why does the References block update automatically if you add/remove an
  analysis? What does it list?

## Part 4 — Export the report

1. Press **Export ▾** on the Report toolbar. Choose **Word (.docx)**; save the
   file, open it, and inspect headings, tables, footnotes, figure caption,
   page numbers and figure sizing. Check the file is readable.
2. Export one more format of your choice: **PDF (print)…** (choose Save as PDF
   in the print dialog), **HTML**, **Markdown**, **LaTeX**, **PowerPoint**
   (one slide per table) or **Tables as CSV**. Open it and compare the
   formatting.
3. If you want the report content in the Output log, use **Export ▾ → Save
   to Output**; or return to Output and use **Export HTML** for the full
   result log.

**Questions.**

- List at least four export formats available from **Export ▾** and one
  appropriate use for each.
- Which layout differences do you see between Word and HTML/PDF? What does
  the template/page setup control across them?
- Why should you inspect the exported file rather than trusting the in-app
  preview alone (especially for a thesis or journal submission)?

## Part 5 — Save, reopen and verify the project

1. Return to **Output**. In **Project notes, autosave and reproducibility**,
   type a short note (for example `Capstone report: one-way ANOVA of score
   by group`) and wait for it to save.
2. Click **Save project…**, choose a location and name (for example
   `capstone.mishkah`). If the dialog asks which datasets to include, include
   the datasets the report/analysis uses. Save.
3. In the same details panel, click **Verify: re-run every result**. Read the
   summary counts (`identical`, equal to 9 digits, `differs`, `failed`,
   `skipped`). Record what you see for this unchanged project.
4. Close the project or restart the app, open **Output**, choose **Open
   project…** and load `capstone.mishkah`. (If prompted to replace existing
   output, confirm only if it is your throwaway output.) Find the report and
   results; click **Verify: re-run every result** again.
5. Optional: use **Autosave file** with a path and **Autosave here**; make a
   trivial change (for example edit a report heading), wait for autosave,
   and check the project file was written. Press **Stop autosave** to turn it
   off.
6. Finally, open the code you copied with **Copy code** in Part 1 (it comes
   from the Output result, not from the report); describe how you would reproduce the main result outside the app
   (R/Python script, package versions from provenance, seed if relevant).

**Questions.**

- What items are stored in a `.mishkah` project? Which datasets does
  **Save project…** include when some of your datasets are not used?
- What does **Verify** do, and what do the five counts mean? For an unchanged
  project in the same app version, which counts do you expect to be zero?
  What could make `differs` nonzero?
- What is **Autosave here** for? How is it different from pressing **Save
  project…** once?
- Why must a report include **Copy code**/script and the provenance line if
  someone wants to reproduce it independently? What does **Copy code**
  produce from a one-way ANOVA result?

## Discussion questions

- A journal asks for editable tables, vector figures, and a reproducible
  analysis file. Which export/figure options from this lab would you use?
- You update the app to a newer version and reopen `capstone.mishkah`;
  **Verify** reports one result `differs`. What steps would you take before
  trusting or publishing the new number?
- Why is "save the Word/PDF report" alone insufficient for reproducibility?
  What else is needed and how does this lab support it?

## Instructor notes and answers

**Answers.**

- **Analysis:** One-way ANOVA `score` by `group` on all 240 cases: group
  n/mean(SD) A 73 / 30.06 (6.85), B 57 / 42.18 (7.29), C 55 / 53.30 (6.50),
  D 55 / 66.17 (7.97); F(3,236) = 291.05, p < .001; η² ≈ .79; Levene p ≈ .46 (not shown in this result; compute it from the
  assumption tests if you want it); all Tukey comparisons p < .001. The
  result carries no Validity & assumptions cautions. Add to
  report sends the result's tables (Group Statistics, ANOVA, Tukey) and
  records their source; Copy code gives runnable code (e.g. R/Python
  depending on analysis) with the same variables/options.
- **Report:** Table 1 overall N = **240**; group column counts A 73, B 57,
  C 55, D 55; the table gives continuous variables as median (Q1, Q3): age 48 (29, 64)
  overall and p = .185 between groups; Outcome Score 46 (34, 58) overall,
  A 30 (25, 35), B 44 (38, 46), C 52 (50, 58), D 66 (62, 71), p < .001 (the
  raw age mean and SD are 47.85 and 18.55, but they are not in this table;
  set Group test = **Parametric** to get mean (SD) with Welch's one-way ANOVA,
  age p = .196). The footnote names the test used for each row.
  **Continuous outcome by group** reports mean (SD) per group (A 30 (7),
  B 42 (7), C 53 (7), D 66 (8)) with p < .001 from a Welch one-way ANOVA, so
  it agrees with the Fisher one-way ANOVA in conclusion, not in the exact F. The exact
  formatted cells depend on your selected variables and options; accept
  close variants. Caption = display title (number generated automatically);
  analysis footnote = methods/statistics note inherited from source; Your
  note = your custom footnote text printed after it. Tables and figures are
  numbered separately in document order and renumber automatically when
  blocks move/add/delete. Caption placement: in both templates table captions go above the table;
  APA 7 puts the figure caption above the figure and Plain puts it below,
  and APA 7 prints "Table 1" on its own line with the title below, while
  Plain uses "Table 1. Title" on one line; APA 7 uses Times New Roman 12 pt, double
  spacing; Plain uses Calibri 11 pt, 1.15 spacing. Number styles:
  APA 7 (`p = .031`, `p < .001`), AMA (JAMA) (`P = .03`, `P < .001`), NEJM
  (`P = 0.03`, `P<0.001`), Exact (15 significant digits); they control
  number/p formatting, not fonts/spacing.
- **Publication figure:** dialog controls width/height/unit, dpi
  (150/300/600/1200), text size (Auto or 6–24 pt), typeface (Times New
  Roman, Georgia, Palatino, Cambria, Arial/Helvetica) and include title;
  **Save PNG/SVG/JPEG** downloads an image, while **Add to report** inserts
  the figure block in the report with a caption/number. **Single column
  (85 × 65 mm)** at 300 dpi is a standard journal width; vector SVG is best
  for line art; Word export embeds figures at 300 dpi (guide). Report
  exports: Word, PowerPoint (one slide per table), PDF via print, HTML,
  Markdown, LaTeX, Tables as CSV, Save to Output; Output **Export HTML**.
  Always open exports to check pagination, table headers, and figure
  legibility.
- **Project:** `.mishkah` contains results/output, report blocks, data
  tables, notes, and the datasets used (and their settings). If there are
  datasets not used, Save project… names them and asks which to include.
  **Verify** re-runs every result and compares with saved numbers: zero
  `differs`/`failed` expected for unchanged project/same version; `identical`
  for exact values, `same` for values equal to 9 digits, `skipped` for
  results that cannot be re-run (for example graphs or modules removed);
  version/package changes, edited data, changed defaults, or random seeds can
  make `differs` nonzero. Empty counts may show as 0.
  **Autosave here** saves the project repeatedly to a chosen path as you work;
  **Stop autosave** disables it. Project notes are saved with project.
- **References:** lists citations from analyses/methods in order of first use;
  only shows sources when analyses carry citations; otherwise note says none.
  The Report's **Save project** and Verify workflow achieve reproducibility
  beyond a static Word/PDF report: code, versions (provenance), settings,
  data, and re-run comparison.

**Teaching notes.** Students should choose a **Title** in the report title
box first, then Template and Number style; a common error is typing "Table 1"
inside a caption (the number is generated automatically — title only).
Reinforce that **Add to report** (not Save PNG) is needed for a numbered
figure; remind them that in the APA 7 template the figure caption is printed above the figure (in Plain, below). If time is
short, skip the optional `Continuous outcome by group` and References
extension. Collect the exported `.docx` plus `.mishkah` as the assignment;
the instructor can open the project and press **Verify**.

**Extension.** Try exporting to LaTeX or Markdown and inspect how tables and
list syntax render. Or change Template to **Plain** and Number style to
**NEJM**, observe caption/formatting differences, then return to **APA 7**.
Or add a publication figure for the survival/regression lab and place it
appropriately.

**Checklist for marking.**

- [ ] Correct analysis, Table 1 total/group sizes, captions/notes, and
      automatic numbering explained.
- [ ] Report includes heading/text/figure with a journal-ready publication
      figure and both table types; separate table/figure numbering.
- [ ] Template vs number style, APA caption placement, publication export
      differences explained.
- [ ] Save project/Verify counts, autosave, Copy code/provenance and
      reproducibility rationale complete.

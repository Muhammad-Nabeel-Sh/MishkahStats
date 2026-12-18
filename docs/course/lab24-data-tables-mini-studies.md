# Lab 24: Data Tables mini-studies

> **Level:** Intro · **Time:** 45–60 min · **Datasets:** none (created in the lab) ·
> **Prerequisites:** Lab 4 recommended
> **Manual links:** [Data Tables: typed tables](../manual/12-data-tables.md) ·
> [Data entry and editing](../manual/02-data-entry.md)

## Learning goals

By the end of this lab, students should be able to:

- create and edit typed data tables in the **Column**, **Grouped** and
  **Nested** layouts;
- use paste, fill handle, copy/fill shortcuts and formatting controls;
- run the analyses the table type suggests and add another analysis;
- read the replicate summary and explain when a nested analysis is offered.

## Before you start

Open **Data Tables** (second item in the **Workflow** group). Tables live in
the workspace independently of the active dataset on **Data**; changing a
table here never changes that dataset unless you press **Open in Data**.

## Part 1 — Column layout: compare two groups

1. The starter Column table has two groups (`Control`, `Treated`) and four
   rows of values. Rename the table in **Name** to `Pilot comparison` and
   inspect the starter values (you can use **Reset template** if you change
   them by mistake).
2. With **Recompute as I type** on, look at the cards under **Analyses for
   this table**: which analyses are suggested? Run the **Unpaired t test**
   card and record group means/SDs, t, df, p, effect size and Levene's test.
3. Change one Treated value (for example set `6.0` to `6.4`) and watch the
   result card update (it may briefly show **Updating…**). Change it back to
   `6.0`.
4. Press **+ Add row** at the bottom once, then select a Treated value (for
   example `5.6`), click the single cell and press **Ctrl+D** to copy it down
   one row (or drag the fill handle from a selected cell). What value was
   copied into the new row? Press **Ctrl+Z** to undo the edit and remove the
   extra row if you added one.
5. Select a cell and use the formatting controls: bold, italic, underline,
   alignment (Left/Centre/Right), and the column's dropdown format (try
   `0.00`). Press **Copy table** and paste into a text editor to see the
   formatted table text.

**Questions.**

- Which analysis cards are suggested for a two-group Column table? What are
  the group means/SDs and the Student's and Welch's t-test results for the
  starter values?
- What is Cohen's d for the starter values? Is the difference large by the
  app's interpretation?
- After changing the Treated value, which results change? Does the Levene
  p-value change?
- What does **Copy table** put on the clipboard? Does the column format
  affect it?

## Part 2 — Grouped layout and replicate summary

1. Click **New** (or change type to **Grouped** after duplicating the
   current table). Choose the **Grouped** layout; look at the hint line. The
   starter table has rows `Young`, `Old`, columns `Male`, `Female`, with two
   replicate values per cell separated by commas (for example `5.1, 4.8`).
2. Check the **Replicate summary** card below the toolbar: it shows, for
   each row × column cell, the mean ± SD, n and SEM of the replicate values.
3. Note that each cell's replicates are expanded into separate observations
   for the suggested **Two-way ANOVA** card. With the starter table there are
   only 4 cells × 2 replicates = 8 observations, and the card reports **"Need
   at least 10 complete observations"**. To make it run, add a third replicate
   to two cells (for example change `5.1, 4.8` to `5.1, 4.8, 5.0` and `5.9,
   6.2` to `5.9, 6.2, 6.0`, giving 10 observations). Run the Two-way ANOVA
   card and look at the result; then undo your edits or press **Reset
   template** if you prefer.
4. Read the replicate summary values for `Young × Male` from the starter
   table (before adding a third replicate).

**Questions.**

- How do you enter two replicates in one Grouped cell? What separator would
  you use if your decimal mark is a comma?
- What statistics does the replicate summary show for each cell?
- Why is a Grouped table suitable for a two-factor ANOVA, and why did the
  starter table not yet run it?

## Part 3 — Nested layout and the nested one-way ANOVA

1. Create a **Nested** table (New → type **Nested**). Replace the starter
   rows with the following eight rows (each inner class has two values):

   | Outer factor | Inner factor | Value |
   |---|---|---|
   | School A | Class 1 | 72 |
   | School A | Class 1 | 74 |
   | School A | Class 2 | 68 |
   | School A | Class 2 | 70 |
   | School B | Class 3 | 77 |
   | School B | Class 3 | 79 |
   | School B | Class 4 | 74 |
   | School B | Class 4 | 76 |

   Remove unneeded starter rows, enter the data (or paste from a
   spreadsheet), and confirm the table has issues = 0.
2. Look at **Analyses for this table**. Which cards appear now? (Hint: one
   card describes outer/inner levels; the second appears only because at
   least one outer factor has ≥ 2 inner levels with ≥ 2 observations each.)
3. Run the **Nested one-way ANOVA (inner level random)** card. Record the
   fixed-effect test for `outer`, the variance estimates, the model info line
   and any caution. (If a card does not appear, check that your Inner factor
   names differ between School A and School B and that each class has at
   least two rows.)

**Questions.**

- Which two analysis cards appear? Why is the inner level treated as random
  rather than fixed?
- In the nested model, report the test of `outer` (F, df, p), the random
  group variance and residual variance, and the model formula shown in the
  info line.
- Does School B differ from School A at α = .05? What caution appears because
  of the small dataset size?
- What changes if each inner class has only one observation? Why is the
  nested test not offered then?

## Part 4 — Add analysis, Open in Data and workspace saving

1. Return to your Column table (use the Table dropdown). Click **Add
   analysis**; search for **One-way ANOVA**, choose it, assign Test variable
   `value` and Grouping variable `group`, and press **Add to table**.
2. Read the added One-way ANOVA card for the starter values (or after
   restoring the original values). Record F, df and p. Use its **Add tables
   to report** button if you want it in the Report.
3. Delete the added analysis with **Remove** (or edit it with **Edit**).
4. Close and reopen the Data Tables page (or restart the app) and find your
   saved tables in the **Table** dropdown; confirm the last table is
   remembered. Press **Open in Analyze** or **Copy table** if you want to
   take the table's dataset elsewhere; do **not** press **Open in Data**
   until you are ready to make it the active dataset on the Data page.

**Questions.**

- What F value from the added One-way ANOVA do you get for the starter
  Column values? Is it consistent with the t-test (for two groups, F = t²)?
- Which analyses are excluded from **Add analysis** and why?
- What is the difference between **Open in Data** and **Open in Analyze**?
  What happens to the Data page's active dataset when you edit a data table
  without pressing either button?

## Instructor notes and answers

**Answers.**

- **Column starter values:** Control n=4, mean **4.10**, SD **0.216**;
  Treated n=4, mean **5.625**, SD **0.386**. Unpaired t-test: Student's t =
  **−6.892**, df 6, **p < .001** (p = .00046); Welch t = −6.892, df 4.71,
  p = **.00125**; mean difference Control − Treated = **−1.525**, Tukey/CI
  Student −2.066 to −0.984, Welch −2.104 to −0.946; Levene F = .962, p =
  **.365**. Cohen's d = **−4.87** (large; sign depends on group ordering;
  Control lower). Suggested analyses for a two-group Column table:
  **Descriptive statistics**, **Unpaired t test**, **Mann–Whitney** (the app
  labels the t-test card "Unpaired t test"; the engine title is Student's
  t-test (Independent)).
- Changing a value updates the dependent statistics; Levene p and SDs may
  change. **Ctrl+D** copies the selected cell value down (the copied cell
  shows `5.6` until changed); series continuation needs at least two numbers
  with a fixed step or dates/text ending in a number, and a fill-handle drag
  follows the same copy rules for one cell. **Copy table** puts tab-separated
  text on the clipboard with column formats applied.
- **Grouped:** enter replicates in one cell separated by commas (use
  semicolons when decimal commas are used, e.g. `5,1; 4,8`). The **Replicate
  summary** card shows mean ± SD, n and SEM per cell. Young × Male starter
  (5.1, 4.8): mean **4.95**, SD ≈ **0.212**, n = 2, SEM ≈ .15. Adding rows
  or values updates the card. The starter table has only 8 observations
  (4 cells × 2), below the two-way ANOVA minimum of 10, so running its
  suggested Two-way ANOVA card gives "Need at least 10 complete
  observations"; after adding a third replicate to two cells (10
  observations), the card runs.
- **Nested table (8 rows):** suggested cards are **Descriptives by outer /
  inner level** and **Nested one-way ANOVA (inner level random)**. The engine
  runs a mixed model with `outer` as fixed factor and the combined
  outer/inner `group` as random intercept:
  - fixed effect **outer**: **F(1, 2.00) = 4.84, p = .159** (not significant
    at .05);
  - coefficients: intercept 71.00 (SE 1.768, p < .001), outer School B +
    5.50 (SE 2.50, p = .159, 95% CI −5.257 to 16.257);
  - random effects: group variance **5.25** (SD 2.291), residual variance
    **2.00** (SD 1.414); ICC .724; LRT random group χ²(1) = 2.40, p = .121;
    marginal R² .544, conditional R² .874; AIC 35.62;
  - caution: **data.small_n** — "Very small sample: Only 8 rows — estimates
    will be imprecise." Model info: `value ~ outer + (1 | group)`; REML.
  - If each inner class had only one row, there would be no within-class
    variance to estimate (the random-intercept residual df problem), so the
    nested analysis is omitted; only descriptives remain.
- **Add analysis:** **One-way ANOVA** on the starter Column values gives
  F(1, 6) = **47.50, p < .001** (F = t² = 6.892² = 47.50; overall p equals
  the two-sided t-test p). Tukey/group comparison same difference 1.525, CI
  0.984 to 2.066, p < .001. **Add analysis** excludes data-preparation steps
  (they mutate data) and does not offer save-back options; it lists
  non-mutating catalogue analyses. **Open in Data** makes the table's dataset
  active on the Data page; **Open in Analyze** opens Analyze on that
  dataset. Editing a table alone leaves the Data page's active dataset
  unchanged; tables are saved in the workspace and restored; **Delete**
  requires a second confirming click; **Reset template** restores starter
  values.

**Teaching notes.** Students new to Data Tables may
think typing in a table changes the active dataset. Demonstrate the
independence by noting the Data page still shows the previously active
dataset while editing; only **Open in Data** changes it. Use the fill handle
and Ctrl+D/R as quick wins. In the nested example, the design has only 4
inner units and 2 outer units, so power is tiny — use it to discuss why a
non-significant F does not prove no school effect. The **Add analysis** flow
needs a saved table; if the button is disabled, make sure values are entered
and click **Analyze now**.

**Extension.** With the Column table, use **Add analysis** to add **Mann–Whitney**
or **One-way ANOVA**; export the table with **Copy table**; or make a Column
table with three groups and run the suggested **One-way ANOVA**.

**Checklist for marking.**

- [ ] Correct starter Column group statistics, t/Welch/p, d and Levene.
- [ ] Correct explanation of fill/copy, formats, replicate separator/summary.
- [ ] Nested table cards and mixed-model values (F, p, variances, caution)
      reported; explains why nested design may not be offered.
- [ ] Add analysis F = 47.50 (F=t²) and Open in Data/Analyze distinction clear.

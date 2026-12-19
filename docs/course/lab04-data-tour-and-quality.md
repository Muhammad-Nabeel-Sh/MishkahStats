# Lab 4: Data tour and data quality

> **Level:** Intro · **Time:** 45–60 min · **Datasets:** `clinical_example` ·
> **Prerequisites:** Lab 1 recommended
> **Manual links:** [Data entry and editing](../manual/02-data-entry.md) ·
> [Preparing and cleaning data](../manual/10-preparing-and-cleaning-data.md)

## Learning goals

By the end of this lab, students should be able to:

- find their way around **Data View**, **Spreadsheet** and **Variable View**;
- read a dataset's size, variable types and metadata;
- run **Check data** and **Summary** and explain what they do and do not mean;
- use **Select Cases** as a session-wide condition and turn it off again;
- locate data-preparation history and reset settings safely.

## Before you start

Open the app and choose **Clinical Example (synthetic)**
(`clinical_example`):

- from the launch prompt: **Use a built-in dataset**, then the example
  dataset; or
- on **Data**: **Browse datasets ▾ → Example datasets → Clinical Example
  (synthetic)**.

This synthetic dataset has 240 fictional patients with group (`A`–`D`),
demographics, scores, binary outcomes, two raters and basic tests. No real
patients are represented.

## Part 1 — Tour the Data page

1. Stay on **Data → Data View**. Confirm the dataset line shows the number of
   rows and columns. Note the **Read-only** badge: this view is for looking,
   not editing.
2. Use **Columns** to hide a column and show it again; try **Search all
   columns** with a value or word.
3. Press **Summary**. Look at the column summary dialog: types, missing
   percentages, distinct counts and summary statistics. Find the mean and SD
   of `age`, the counts of `group` and the counts of `response`.
4. Close the summary and switch to **Variable View**. Look at the headers
   **Name**, **Storage**, **Label**, **Type**, **Value Labels**, **Missing**.
   Which variables carry helpful **Labels**? What measurement types do
   `group`, `age`, `score` and `event` have?

**Questions.**

- How many rows and columns does `clinical_example` have?
- Give three examples of labels shown in Variable View, and name one nominal,
  one scale and one ordinal/binary variable.
- What is the `age` mean and SD (1 decimal place)?
- How many patients are in each `group`, and what is `score`'s mean and SD in
  each group (2 decimal places)?

## Part 2 — Check data before analysis

1. On **Data → Data View**, press **Check data**. Read the **Analysis
   readiness** dialog carefully: how many issues are listed, and at what
   level (warning/info)?
2. Close the dialog and look at the **Summary** for `event` or `age` to see
   why the scan flags what it does. (Hint: look at the distribution of
   `event`.)

**Questions.**

- What single issue does **Check data** report for this dataset?
- Does an informational check mean the dataset is unusable? Why or why not?
- Why would a data-quality scan flag a variable that is highly correlated
  with another (as happens with other datasets)?

## Part 3 — Select Cases, clearing, and reset

1. Open **Analyze** and expand **Data Preparation**. Choose **Select Cases**.
   Enter the condition `"group" = 'A'` and apply it (`group` is a reserved
   SQL word; the app accepts it without the double quotes too, but quoting it
   is the safe SQL habit). Read the confirmation: how
   many cases are selected?
2. Open **Analyze → Explore & Describe → Summary Statistics** (or return to
   Data → Summary) with the selection on. Look for the note that a case
   setting is active; the results should use only the selected cases.
3. Turn the selection off: run **Select Cases** again, leave the condition
   empty and apply. The result should confirm all cases are used again.
4. Open **Data Preparation → Preparation history** and find the two Select
   Cases commands. Notice each preparation step is recorded. If you had
   changed data (not just a setting), **Undo last prep** would roll back the
   most recent step.
5. On **Data** (Data View), the **Read-only** badge reminds you to use
   **Edit in Spreadsheet** for edits. You do not need to edit anything in
   this lab.

**Questions.**

- How many of the 240 cases satisfy `"group" = 'A'`?
- What is the difference between **Select Cases** (a setting) and **Filter
  Cases** (a preparation step that removes rows)?
- How would you turn Select Cases off after finishing a subgroup analysis?

## Discussion questions

- The readiness scan is a heuristic. Name one finding it reports here and one
  it does not tell you about the research quality of the data.
- Why might an automated quality check flag `event` as highly skewed? What
  analysis decision could that affect?
- If you wanted to save this dataset for a co-author without its synthetic
  changes, what is the difference between **Reset to original** and deleting
  the dataset?

## Instructor notes and answers

**Answers.**

- Dataset size: **240 rows × 21 columns**. Labels include `Treatment Group`
  (`group`), `Age (years)` (`age`), `Outcome Score` (`score`) and `Event
  Indicator` (`event`). `group`, `sex`, `site`, `response`, `exposure`,
  `outcome` and `reference` are nominal; `age`, `score`, `test_marker`,
  `reaction`, `bp`, `cholesterol` are scale; `rater1`/`rater2` are ordinal
  and `event` is ordinal/binary-coded.
- `age`: mean **47.9**, SD **18.6**.
- Group counts: **A 73, B 57, C 55, D 55**. `score` mean (SD): **A 30.06
  (6.85), B 42.18 (7.29), C 53.30 (6.50), D 66.17 (7.97)**.
- `response`: **Success 171, Fail 69**. Sites: Clinic B 88, Clinic C 79,
  Clinic A 73.
- **Check data:** one **info** issue — `event` is highly skewed (skewness
  **2.4**), with the hint to consider a transformation or non-parametric
  method. There are no missing values, no constant columns and no
  high-collinearity warnings in this dataset.
- **Select Cases** `"group" = 'A'`: **73 of 240 cases**. The message notes the
  other cases stay in the dataset; the selection is a setting, and analyses
  record it. `group = 'A'` without the double quotes gives the same result: the app
  quotes reserved-word column names when a condition would not parse. Running Select Cases with an empty condition reports **"Select
  cases off: analyses use all cases."** Filter Cases instead changes the
  dataset's rows (and is saved in preparation history/undo).
- **Reset to original** restores the imported data (and discards edits);
  deleting removes the dataset after you type its name.

**Teaching notes.** The readiness scan is intentionally advisory: one
informational skew finding does not stop analysis, but it prompts students to
think about model choice. Ask students not to delete the synthetic `event`
column. Keep the distinction between read-only Data View, editable
Spreadsheet and metadata Variable View explicit.

**Extension.** Ask students to add a value label in **Variable View** for
`response` (`Success`/`Fail`) and confirm the labels appear in **Summary** /
Tabulation; then switch back to **Part 3** to practise turning settings off.

**Checklist for marking.**

- [ ] Correct dataset, rows/columns and metadata identified.
- [ ] `age` mean/SD and group counts/score summaries correct.
- [ ] Readiness finding correctly described as informational skew in `event`.
- [ ] Select Cases applied and cleared; explains setting vs filter.

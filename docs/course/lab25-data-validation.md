# Lab 25: Data validation and regulated-style checks

> **Level:** Core · **Time:** 45–60 min · **Datasets:** `clinical_example` ·
> **Prerequisites:** Lab 4 and Lab 6 recommended
> **Manual links:** [Preparing and cleaning data](../manual/10-preparing-and-cleaning-data.md) ·
> [Troubleshooting and FAQ](../manual/15-troubleshooting-and-faq.md)

## Learning goals

By the end of this lab, students should be able to:

- write validation rules for ranges, allowed values and required fields;
- run **Validate Data**, read its report, and explain why nothing is changed;
- explain the scope and limits of **CDISC Check (SDTM / ADaM)** and XPT
  transport;
- distinguish data validation, readiness scanning and analysis assumption
  checks in the evidence workflow.

## Before you start

On **Data**, choose **Clinical Example (synthetic)** (`clinical_example`,
240 rows, 21 columns). It has no missing values but contains deliberately
spread-out synthetic values across groups and scores. Ensure Select Cases and
Weight Cases are off.

## Part 1 — Write and run validation rules

1. Open **Analyze → Data Preparation → Validate Data**.
2. For this first run, leave **Case identifiers (optional)** empty. In
   **Rules (optional)** enter the following rule string (semicolon-separated
   rules; each is `variable: rule`):

   ```text
   age: 18-90; group: A, B, C, D; score: 0-100; response: Success, Fail; site: required
   ```

3. Press **Apply to dataset**. Read the result: the success/warning message
   and the **Validation** table (Check, Cases, Rows). Note that the last
   column lists the first 10 row numbers only when a rule fails.
4. Does this step alter the dataset? Check **Preparation history**; it will
   record the command. Use **Undo last prep** only if needed (Validate does
   not modify rows, so undo is mostly harmless; reset if unsure).

**Questions.**

- How many problems does the first validation run find? List the checks
  performed (including the built-in duplicate check).
- What does "Cases" mean in the validation table? Does a value of 0 mean the
  rule was skipped?
- Why does the app say "Nothing was changed"? How does Validate Data differ
  from **Replace Missing Values** or **Drop Cases with Missing**?

## Part 2 — Deliberately fail rules and read the report

1. Run **Validate Data** again, this time with the single strict rule:

   ```text
   score: 0-50
   ```

2. Read the warning message and the **Validation** table: note the first ten
   failing row numbers and the summary "… and N more".
3. Run once more with both rules combined:

   ```text
   age: 18-40; score: 0-50
   ```

   Record the per-check counts; compare their sum with the warning's total.
   A case can fail more than one rule, so the total problem count can exceed
   the number of unique cases.
4. Restore/finish: the dataset still has all rows and original values (check
   Data View row count remains 240 and no edits appear in the spreadsheet).

**Questions.**

- With `age: 18-40; score: 0-50`, how many problems are reported in total?
  How many cases violate the age range and how many violate score?
- Are the first ten failing row numbers shown for each check? What does the
  message "… and 93 more" mean?
- If two rules fail on the same row, is that row counted once or twice in the
  total? What does that imply about interpreting the "problems" total?
- How would you use this report in a data-management workflow before locking
  a database?

## Part 3 — Validation versus readiness and CDISC checks

1. Return to **Data → Check data** for `clinical_example` and compare the
   **Analysis readiness** scan with **Validate Data**: which checks are
   statistical/readiness (skewness, collinearity, missingness, small groups)
   and which are rule-based?
2. Open **Analyze → Data Preparation → CDISC Check (SDTM / ADaM)** and run it
   on `clinical_example` with no extra roles/options. Read the information
   message.
3. If you have access to a CDISC-labeled dataset (for example with `STUDYID`,
   `USUBJID`, ISO 8601 date variables), run **CDISC Check** on it; discuss
   which variables are required and the XPT v5 transport limits when exporting
   via **Data**'s export list (choose **SAS transport (.xpt)**, then **Export**).

**Questions.**

- What does **Check data** report for `clinical_example`, and why is it not a
  substitute for **Validate Data**?
- What does **CDISC Check** say about `clinical_example`? Why can't it validate
  this synthetic dataset as SDTM/ADaM?
- Name three things a CDISC SDTM/ADaM check might verify for a real clinical
  trial dataset (hint: identifiers, variable names, dates, required fields,
  XPT limits).
- Is passing **CDISC Check** the same as regulatory validation of the entire
  dataset or SAS analysis? Explain.

## Part 4 — Putting quality checks in order

Put these steps in the order you would use them in a study and briefly justify:

A. **Validate Data** (rules, duplicates, ranges, required fields)
B. **Check data** readiness scan (missingness, collinearity, small groups,
   skewness)
C. **Select Cases / Split File / Weight Cases** set deliberately
D. **Analyze** with assumption checks and read **Validity & assumptions**
E. **Save project**, reopen and **Verify**

**Questions.**

- Which checks catch data-entry errors, and which flag statistical concerns
  that may require a method decision?
- Why does the app record provenance/version/seed on every result and allow
  **Verify** after reopening a project? How does this relate to good clinical
  data practice?

## Instructor notes and answers

**Answers.**

- **Passing rules** (`age: 18-90; group: A, B, C, D; score: 0-100; response:
  Success, Fail; site: required`): **"No problems found in 240 cases."** The
  Validation table includes **Duplicate cases (every value equal): 0** plus
  the five rules above with 0 cases each. Validation is read-only: no rows
  or cells change; it creates no edits (and no case setting). It differs from
  cleaning steps that modify the dataset.
- **Failing rules:** single rule `score: 0-50` reports **103 problem(s) found
  in 240 cases** — score fails in **103** cases (first ten rows: 1, 3, 4, 6,
  7, 11, 12, 15, 16, 18 and 93 more). Combined `age: 18-40; score: 0-50`
  reports **249 problem(s) found in 240 cases** — **age** fails in **146**
  cases (first ten rows: 1, 2, 3, 4, 5, 8, 9, 10, 11, 12 and 136 more) and
  **score** fails in **103** cases. The per-rule counts sum to 103 + 146 =
  249 > 240 because the same case can violate both rules; the warning total
  is violation instances across rules, not unique cases. Duplicate check
  remains 0. Nothing is changed in the data.
- **Validate Data vs Check data:** `Check data` (readiness scan) reports
  statistical concerns: for `clinical_example` one **info** issue — `event`
  highly skewed (skewness 2.4). It does not enforce domain rules such as valid
  ranges/allowed codes; by contrast `Validate Data` checks explicitly listed
  rules and exact duplicates. Assumption diagnostics (normality, variance,
  outliers) attach to specific analyses and are yet another layer.
- **CDISC Check** on `clinical_example` reports: **"This dataset does not look
  like CDISC SDTM or ADaM (it has no STUDYID and USUBJID)."** The synthetic
  dataset uses clinical-style variable names (`group`, `score`, `event`) not
  SDTM domains with required identifiers. On real CDISC data, the check looks
  for required identifier variables and structures, ISO 8601 date formats and
  XPT v5 limits; it is an aid, not a validated SAS replacement or regulatory
  submission validation.
- **Order:** A (validate source data rules) → B (readiness scan) → C (case
  settings) → D (analysis + assumption checks/cautions) → E (save/verify
  project). Some iterative loops may occur; missingness handling (Lab 6) sits
  between A/B and D as needed. Rule-based validation catches data-entry
  problems; readiness/assumption checks inform statistical method choices.
- Provenance records app/engine/package versions/seed; **Verify** re-runs and
  compares saved numbers to detect drift after edits/updates — core
  reproducibility/audit principles, though the app is not a regulated SAS
  replacement or certified eCRF system.

**Teaching notes.** Make clear that **Validate Data** never modifies data:
students sometimes expect it to delete invalid rows. If they want to act on
invalid values, use **Select Cases**/filtering or correct data separately.
The combined failing rule demonstrates double counting of cases. For CDISC,
keep expectations realistic: the check is a lightweight structural aid, not a
full SDTM/ADaM validator; do not overclaim regulatory compliance. Link this
lab to Lab 6's missing-value handling and Lab 4's data-quality tour.

**Extension.** Add a case-identifier role (for example `age` is numeric but
might not be unique — try `site` or leave blank) and see the effect on the
report; or write a rule with an allowed set for `group` that omits one level
(for example `group: A, B`) to see failing rows. Or validate `event` with an allowed-values rule such as `event: 0, 1`
(first check which codes exist, for example with **Frequencies**).

**Checklist for marking.**

- [ ] Correct passing-run output (no problems; read-only; table checks).
- [ ] Failing-run counts (249 total, 146 age, 103 score), first rows and
      double-count explanation correct.
- [ ] Distinguishes Validate Data, Check data and analysis assumptions.
- [ ] CDISC Check output and realistic limitations explained; correct order
      of quality checks.

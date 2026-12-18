# Nested one-way ANOVA in Data Tables

> **Level:** Core · **Time:** 10–15 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Data Tables: typed tables](../../manual/12-data-tables.md) · [Data entry and editing](../../manual/02-data-entry.md)

## Goal

Enter a nested design in a **Nested** Data Table and run the suggested **Nested one-way ANOVA (inner level random)**.

## Steps

1. Open **Data Tables** (Workflow group). Press **New**, then choose the table type **Nested** in the row of type buttons. The table starts with four example rows.
2. Replace the starter values with these eight rows (use **+ Add row** for the extra rows, or paste the block with Ctrl+V):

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

3. Confirm the line under the table reads `2 outer × 4 inner levels · 8 values` and `No cell issues`.
4. With **Recompute as I type** on (or after pressing **Analyze now**), read the cards under **Analyses for this table**. In **Nested one-way ANOVA (inner level random)** read the fixed-effect test for `outer`, the random-effect variances, the model fit and the cautions.

## What you should see

- Two analysis cards: **Descriptives by outer / inner level** (four groups, each n = 2; means 73, 69, 78 and 75) and **Nested one-way ANOVA (inner level random)**. The nested card appears when there are at least two outer levels, at least one outer level has two inner levels, and at least one inner class has two or more values; all of this holds here.
- Nested model `value ~ outer + (1 | group)` (REML):
  - fixed effect **outer**: **F(1, 2.00) = 4.84, p = .159** (School B estimated +5.50, SE 2.50, 95% CI −5.257 to 16.257; the denominator df of 2 reflects that there are only four classes)
  - random class variance **5.25** (SD 2.291), residual variance **2.00** (SD 1.414), ICC **.724**; marginal R² .544, conditional R² .874, AIC 35.62
  - caution: **Very small sample** — “Only 8 rows — estimates will be imprecise.” (code `data.small_n`)
- Because each inner class has replicates, the within-class variance is estimable. If no inner class had two or more values, the nested card would not be offered.

## Common pitfalls

- Entering only one row per inner class: there is no within-class variance, so the nested analysis card is left out.
- Treating inner classes as fixed treatments crossed with outer: inner classes are nested within outer (Class 1/2 only in School A); the random inner level accounts for that clustering.
- Over-interpreting a non-significant p-value from 8 rows: the CI is wide and power is very low.

## Next steps

- [Two factors, interactions and marginal means](../../course/lab09-two-way-anova-and-interactions.md)
- [Data Tables mini-studies](../../course/lab24-data-tables-mini-studies.md)

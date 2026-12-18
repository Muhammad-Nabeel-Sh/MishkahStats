# Creating and using multiple-response sets

> **Level:** Core · **Time:** 10 min ·
> **Datasets:** none (created in the tutorial) ·
> **Manual links:** [Data entry and editing — Multiple-response sets](../../manual/02-data-entry.md) · [Preparing and cleaning data](../../manual/10-preparing-and-cleaning-data.md)

## Goal

Define a multiple-response set from three snack-choice columns and run **Multiple Response Frequencies** on it.

## Steps

1. Save the following as `snack_survey.csv` (blank slots stay empty) and import it with **Import data** on the **Data** page. The dataset gets the name `snack_survey`.

   ```csv
   id,snack1,snack2,snack3
   1,Fruit,Nuts,
   2,Chips,Fruit,
   3,Nuts,Chips,Fruit
   4,Fruit,,
   5,Chips,Nuts,
   ```

2. Open **Variable View** and click **Multiple-response sets…**, then **New set**.
3. Set **Set name** = `snacks`, **Label (optional)** = `Snack choices`, **Type** = **Category**. Tick `snack1`, `snack2` and `snack3` under **Variables**, then press **Save set** and **Close**.
4. Open **Analyze → Explore & Describe → Frequencies → Multiple Response Frequencies**, choose the set `snacks`, and run it.

## What you should see

- A **Case Summary** (5 valid cases, 100%) and a **Frequencies: Snack choices** table with the columns Response, Count, % of Responses and % of Cases.
- Chips **3** (30% of responses, 60% of cases), Fruit **4** (40%, 80%), Nuts **3** (30%, 60%); **Total 10** responses, 100% of responses and **200% of cases**. Fruit is chosen by respondents 1, 2, 3 and 4, Nuts by 1, 3 and 5, Chips by 2, 3 and 5.
- Percentages of cases add to more than 100% because respondents may choose several answers. Blank slots are not counted as a category.
- Renaming or deleting a variable that belongs to a set updates the set definition.

## Common pitfalls

- Choosing **Dichotomy** with counted value `1` for text categories: dichotomy expects yes/no indicator columns, category type expects each column to hold one choice label.
- Interpreting percentages of responses as percentages of people; report both base types.
- Leaving blank slots as the text `"None"` and then counting “None” as a chosen snack.

## Next steps

- [Frequency tables, crosstabs and Table 1](../descriptives/frequency-tables-crosstabs-table1.md)
- [Exporting CSV, Excel, SPSS, Stata, SAS XPT and Parquet](export-formats.md)

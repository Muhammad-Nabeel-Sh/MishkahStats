# Getting started

Mishkah Stats works in three steps, shown down the left-hand rail:

1. **Data**: import a file (CSV, Excel, OpenDocument, SPSS, Stata, SAS, R or Parquet), or open a bundled
   dataset. Value labels, variable labels and SPSS missing-value codes come with it.
   **Data Tables** offers Prism-style tables (column, XY, grouped, contingency, survival) whose type picks the
   analyses, which rerun as you type. Tables are kept in the project workspace, accept blocks pasted from
   Excel/Sheets/Prism, and only become the active dataset when you press **Open in Data**.
2. **Analyze**: choose an analysis from the catalogue, or let the **Test finder** suggest one from your design.
   Each dialog checks its inputs and explains what it needs.
3. **Output**: every result keeps its tables, figures, step-by-step derivation, validity cautions, a checklist,
   and the software versions that produced it. **Copy code** gives R or Python that reproduces it.

## Reproducing a session

Save the session as a project (`.mishkah`, on the Output page): it holds the results, data tables and reports,
with the datasets they use and their settings. If you have other datasets, such as a sample or an imported file
you have not analysed yet, **Save project…** names them and asks which to include. On another computer, open it and press **Verify**: every result is rerun and compared with the
saved numbers. Autosave keeps a project file up to date as you work; it does not ask, and leaves out datasets that nothing uses.

## Settings that apply to every analysis

On the Data page, **Select Cases**, **Weight Cases** (frequency weights) and **Split File** stay on until you
turn them off, as in SPSS. Each result says which were on.

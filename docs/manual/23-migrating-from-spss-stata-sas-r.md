# 23. Coming from SPSS, Stata, R or SAS

Mishkah Stats follows an SPSS-like workflow (**Data → Analyze → Output**) and
can import and export files from the major packages. This article maps common
tasks and explains how to get numbers close to what your package reports.

## Importing and exporting files

Import from the **Data** page with **Import data**; export from **Data View**
(choose the format in the **Export format** list, then press **Export**) or from
the Spreadsheet (**Export CSV**).

| Package / format | Import | Export | What comes along |
|---|---|---|---|
| **SPSS** `.sav`, `.zsav`, `.por` | Yes | `.sav` | Variable labels, value labels, user-missing codes, measurement levels, multiple-response sets (when readable) |
| **Stata** `.dta` | Yes | `.dta` | Data and types |
| **SAS** `.sas7bdat`, `.xpt` | Yes | `.xpt` (transport v5) | Data; XPT variable-name and length limits apply |
| **R** `.rds` | Yes | — | Data; factor levels become value labels |
| **Excel** `.xlsx`, `.xlsm` | Yes (sheet, optional cell range `A1:F200`, first row = names) | `.xlsx` (with a Variables sheet) | Data |
| **CSV / text** | Yes (delimiter, decimal mark, thousands separator, encoding, missing codes) | Yes | Data |
| **OpenDocument** `.ods` | Yes (sheet) | — | Data |
| **Parquet** | Yes | Yes (labels in the file's metadata) | Data and labels |

**Import notes.** After an import the app may show a blue note about something
it could not keep (for example an SPSS multiple-response set it could not read
safely). The dataset still imports; fix metadata in **Variable View** if
needed. Values marked as missing in an imported file stay masked in analyses
while remaining visible in the grid.

**SPSS metadata.** **Variable View** is the place to edit **Label** (variable
label), **Value Labels** (`1 = male; 2 = female`), **Missing** user codes
(such as `-99, 999` or `90:99`) and the **Type**/measurement level. SPSS
user-missing codes behave like SPSS: excluded from analyses but visible in the
grid and exports.

## Tasks, mapped

| You did this in SPSS / Stata / SAS / R | In Mishkah Stats |
|---|---|
| Open a file | **Data → Import data**; pick the sheet/range or delimiter/encoding options |
| Variable properties, value labels, missing codes | **Data → Variable View** or **Analyze → Data Preparation → Define Missing Values / Rename Variable(s) / Change Variable Type** |
| Compute variable | **Data Preparation → Compute New Variable**, or the **Transforms** tools on the Data page |
| Recode values | **Data Preparation → Recode Values** (JSON mapping) or quick transform |
| Select cases | **Analyze → Data Preparation → Select Cases** (session setting) or **Filter Cases** (permanent filter); brush selection in a graph can **Use as Select Cases** on the Data page |
| Weight cases | **Data Preparation → Weight Cases** |
| Split file | **Data Preparation → Split File / Group Processing** |
| Frequencies, crosstabs, descriptives | **Analyze → Explore & Describe**, or **Tabulation** |
| t-test, ANOVA, non-parametrics | **Analyze → Parametric / Non-parametric / Compare Groups** |
| Regression, GLM, mixed models, survival | **Analyze → model builder dialogs** (Linear Models, Generalized Linear Models, Mixed Models, Generalized Mixed Models, GEE, Survival Models) |
| Syntax / do-file / script | **Automation → Script editor** (Python or R) with the `statsdesk` / `sd_*` SDKs |
| Save data in another format | **Data View → Export** (CSV, `.sav`, `.dta`, `.xlsx`, Parquet, `.xpt`) |
| Save the whole analysis | **Output → Save project…** (`.mishkah` file); export the report to Word/PowerPoint/PDF/HTML/LaTeX |

There is **no SPSS-style command syntax** and no Stata/SAS syntax interpreter:
automation is done with **Python or R scripts**, **Pipelines** and
**Schedules**. **Copy code** gives runnable R or Python — not SPSS syntax,
Stata code or SAS code.

## Replicating package results: defaults and differences

The six model-builder dialogs start with **Use the defaults of** — **Mishkah
Stats (recommended settings)**, **SPSS**, **SAS**, **Stata** or **R**. Choosing
a package sets that procedure's defaults before the analysis runs. The result
then **says which options were changed and which package conventions are not
available here**, so read that note.

The matched procedures and main effects of the presets are approximately:

| Dialog | SPSS | SAS | Stata | R |
|---|---|---|---|---|
| **Linear Models** | Type III SS, last-level reference coding, Levene centred on mean | Type III SS, last-level coding (PROC GLM also prints Type I, not shown) | Type III SS, first-level coding, Levene mean | Type I (sequential) SS, first-level coding |
| **Generalized Linear Models** | Type III, Wald tests, Wald coefficient intervals, last-level coding | Type III, likelihood-ratio tests, Wald intervals, last-level coding (SAS LOGISTIC models the lower-ordered response unless EVENT=/DESCENDING; signs differ) | Type III, Wald tests/intervals, first-level coding | Type I, likelihood-ratio tests, profile-likelihood intervals, first-level coding |
| **Mixed Models** | REML, Satterthwaite df, Type III, last-level coding | REML, Satterthwaite df, Type III, last-level coding (SAS PROC MIXED default containment df not available) | ML, asymptotic z/χ², Type III, first-level coding | REML, Satterthwaite df, Type III, first-level coding (as lmerTest) |
| **Generalized Mixed Models** | Laplace, Type III, last-level coding (SPSS GENLINMIXED's PQL not available) | Laplace, Type III, last-level coding (PROC GLIMMIX default RSPL not available) | Laplace, Type III, first-level coding | Type II, Laplace, first-level coding |
| **GEE** | Independence working correlation, robust sandwich SEs, last-level coding | Independence, robust sandwich SEs, last-level coding (Type 3 generalized score tests not available; robust Wald shown) | Exchangeable, robust SEs, first-level coding | Independence, robust SEs, first-level coding |
| **Survival Models** | Breslow ties, Wald tests, Type III, last-level coding | Breslow ties, Wald tests, Type III, last-level coding | Breslow ties, Wald tests, Type III, first-level coding | Efron ties, likelihood-ratio tests, Type I, first-level coding |

These presets are conveniences for familiar conventions, not a claim that
every procedure in those packages is replicated. Where the result notes a
convention that is not available (for example PROC MIXED containment df or
PROC GLIMMIX pseudo-likelihood), the app uses the nearest available method and
says so.

### Other compatibility points

- **Variable types.** Check numeric/string types after importing; SPSS
  numeric columns can hold value labels (for example 1 = male). Use **Change
  Variable Type** or **Variable View** to make them categorical or numeric as
  intended.
- **Missing values.** SPSS `.sav` missing codes come in; define missing codes
  for data from other packages via **Variable View** or **Define Missing
  Values**.
- **0/1 coding.** Some analyses take an **Event/positive category** option
  (for example GLM binomial, Survival Models event value, ROC outcome); set
  the value that means an event/positive explicitly if it is not the last
  sorted level.
- **R `.rds` files.** Factor levels become value labels. Excel files with
  variable labels in a separate sheet are not read automatically; set labels
  in Variable View.
- **SAS XPT v5.** Export uses SAS transport version 5, which has restrictions
  on variable names, labels and lengths. Use **CDISC Check (SDTM / ADaM)** in
  **Data Preparation** to check required variables, date formats and XPT
  limits. The app is useful for CDISC-style checks and XPT transport but is
  **not a validated SAS replacement**.
- **SPSS multiple-response sets.** Brought in when readable; sets the app
  cannot read safely are skipped with an import note. You can define them again
  in **Variable View → Multiple-response sets…**.

## Per-package quick start

### Coming from SPSS

1. **Import** your `.sav` (or `.zsav` / `.por`) file. Check that value labels
   and missing codes arrived (Variable View).
2. Use **Select Cases**, **Weight Cases** and **Split File** as session settings
   under **Analyze → Data Preparation**; each result records when they were
   active, just as you would say "split by sex" in an SPSS output.
3. For common procedures map:
   - Explore/Descriptives → **Explore & Describe** (summary statistics,
     histograms, boxplots, Q-Q) and **Tabulation**;
   - Compare Means → **Parametric** (t-tests, ANOVA with post-hoc), **Non-parametric**
     (Mann–Whitney, Wilcoxon, Kruskal–Wallis);
   - Crosstabs → **Categorical** (chi-square, Fisher's exact);
   - Regression → **Association & Regression** (Linear Models, Generalized
     Linear Models);
   - Mixed/GLM repeated → **Mixed Models** / **Generalized Mixed Models**;
   - Cox regression → **Survival Models**.
4. In a model dialog, choose **Use the defaults of: SPSS**; after the run,
   read the compatibility note. Tables and dialogs differ visually, but the
   statistical output is labelled by test, effect and interval.
5. Export your results with **Report → Export ▾** (Word/PowerPoint/PDF) and
   optionally the dataset as `.sav` from **Data View → Export**.

### Coming from Stata

1. Import `.dta` via **Import data**. Variable labels and value labels in the
   file are imported; check them in Variable View and set any others you need.
2. In model dialogs choose **Use the defaults of: Stata** (ML for mixed models
   with asymptotic z tests; robust GEE with exchangeable correlation; Type III
   with first-level coding; Breslow ties for Cox).
3. If you want Stata-like command-style automation, use **Script editor →
   Python or R**; there is no Stata do-file interpreter. Scripts and
   pipelines can be saved, run in the job queue and scheduled.
4. Use **Data View → Export → Stata (.dta)** to move data back, if needed.

### Coming from SAS

1. Import `.sas7bdat` or `.xpt`; if you need to create transport files, export
   as `.xpt`.
2. Use **Use the defaults of: SAS** in the model dialogs. Read the note that
   appears with the result — for example PROC MIXED containment df is not
   available and Satterthwaite is used; PROC GLIMMIX default pseudo-likelihood
   is not available and Laplace is used; SAS Type 3 tests for GEE are not
   available and robust Wald tests are shown.
3. For regulated-style data work, use **CDISC Check (SDTM / ADaM)** and
   **Validate Data**; keep in mind the XPT v5 limits.
4. SAS code export is not provided; **Copy code** gives R or Python.

### Coming from R

1. Import `.rds` (factor levels become value labels) or read in the data via
   CSV/Excel.
2. For the model dialogs choose **Use the defaults of: R** (Type I sums of
   squares, first-level coding, profile-likelihood coefficient intervals;
   mixed models REML/Satterthwaite/Type III as `lmerTest::anova`; Cox Efron
   ties with likelihood-ratio tests; GLMM Type II Laplace as `glmer` + `car::Anova`;
   GEE independence with robust SEs as `geepack::geeglm`).
3. For R programming beyond the GUI, use **Automation → Script editor** with
   **Language: R** and the `sd_*` helpers (`data`, `sd_table`, `sd_figure`,
   `sd_plot`, `sd_save`). The bundled runtime includes a fixed library of R
   packages; a system R installation is not required.
4. **Copy code** from the Output page gives runnable R (readable `lm`, `glm`,
   `lmer`, `coxph`, `geepack` code in the model dialogs) or Python for the
   other analyses. Every result's **Step-by-step explanation** shows the
   computation.

## Migration checklist

- [ ] Import the data; check row/column count and types.
- [ ] Check labels, value labels and missing-value codes in **Variable View**.
- [ ] Run **Check data** for missingness, constants, collinearity and tiny
      groups.
- [ ] Map each analysis and set **Use the defaults of** the package you came
      from; read the compatibility note in the result.
- [ ] Check the definition of "positive/event" level in binary-outcome dialogs.
- [ ] Compare one or two key numbers against the original package, then save a
      **`.mishkah` project**.
- [ ] For repeated/reproducible workflows, use **Script editor** or
      **Pipelines** (Python or R).

The [data guide](../guide/data.md) has detailed notes on formats, missing
codes, multiple-response sets and reshapes; the
[validation dossier](../VALIDATION.md) records how each analysis is checked
against independent implementations and published examples.

Next article: [24. Settings, shortcuts and your data](24-settings-shortcuts-and-data.md).

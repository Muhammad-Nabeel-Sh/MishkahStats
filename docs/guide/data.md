# Data, cases and formats

| Format | Import | Export |
|---|---|---|
| CSV / text (delimiter, decimal mark, encoding, missing codes) | ✓ | ✓ |
| Excel `.xlsx` (sheet and cell range) | ✓ | ✓ (with a Variables sheet) |
| OpenDocument `.ods` | ✓ | |
| SPSS `.sav`, `.zsav`, `.por` | ✓ (labels, missing codes) | `.sav` (labels, measurement levels) |
| Stata `.dta` | ✓ | ✓ |
| SAS `.sas7bdat`, `.xpt` | ✓ | `.xpt` (transport v5) |
| R `.rds` | ✓ (factor levels become value labels) | |
| Parquet | ✓ | ✓ (labels in the file's metadata) |

**Compute New Variable** evaluates an SQL expression (DuckDB) and lists a function library: row statistics
that skip missing values (`list_avg([a, b, c])`, as SPSS `MEAN`), missing-value tests, text, dates
(`date_diff('day', d1, d2)`) and statistics across cases (`LAG(x) OVER ()`).

## Fill a series in a data table

The grid on the **Data Tables** page has a fill handle: a small square at the corner of the
selected cells. Drag it down or to the right to fill the cells it passes over.

- Select two or more numbers and drag. The step continues. Select `1` and `3`, drag down two
  rows, and you get `5` and `7`.
- Dates written as `2026-01-15` continue by day or by month, whichever the selected cells
  follow.
- Text that ends in a whole number continues too: `Day 1` gives `Day 2`, `Day 3`. A number
  with leading zeros keeps its width: `001`, `002` gives `003`.
- A single plain number is copied, not counted up. Hold **Ctrl** while you drag to swap:
  a single number then counts up by 1, and a run of numbers or dates is copied in a cycle.
- **Ctrl+D** and **Ctrl+R** always copy the cell down or to the right.

Limits. If the selected cells do not follow one fixed step (`1, 2, 4`), or mix text and
numbers, they are copied in a cycle. The app never guesses a step. A blank among the selected cells also makes it a copy.
Series fill works in the Data Tables grid. The Spreadsheet on the Data page has its own fill.

## A nested one-way ANOVA in a data table

Use this when each value belongs to an inner group that sits inside an outer group. An
example is classes inside schools, or plots inside fields.

1. On **Data Tables**, choose the **Nested** layout.
2. Fill the three columns: outer factor, inner factor and value.
3. Under **Analyses for this table**, find the card **Nested one-way ANOVA (inner level
   random)** and run it.

The outer factor is tested against the variation between the inner groups, with the inner
groups treated as random. That is the usual nested test: a school effect is judged against how
much classes differ, not against how much pupils differ.

The card only appears when there are at least two outer levels and at least one of them has
two or more inner levels. With fewer, there is nothing to nest and you get the descriptives
card only. The numbers come from a mixed model (`lmerTest`), so with unequal group sizes
the degrees of freedom are not whole numbers.

## Draw a sample

**Draw a Sample (new dataset)** is in **Analyze**, under **Data Preparation**. It picks
cases from the active dataset and writes them to a **new** dataset. The dataset you started
from is not changed.

| Method | What it does | What you give |
|---|---|---|
| Simple random | Every case has the same chance. | **Sample size**, or a **sampling fraction** (0 to 1). |
| Stratified | Draws inside each group of a variable. | **Strata** variable, the size, and an allocation: proportional to the group size, equal, or a fixed number per group. For equal and fixed, the number goes in **Cases per stratum (equal / fixed)**. |
| Systematic (every k-th case) | Takes every k-th case after a random start. | The interval **k**, or the size (then k is the whole part of cases divided by size, so the sample can have more rows than you asked for, up to nearly twice as many). |
| Cluster (whole clusters) | Draws whole groups and keeps every case in them. | The **Cluster** variable and **Clusters to draw**. |

**Draw with replacement** is available for simple and stratified samples. Choosing Strata
without the Stratified method, or Cluster without the Cluster method, is an error that tells you
which to change.

The new dataset has extra columns that Complex Samples can use as they are:

| Column | Holds |
|---|---|
| `sample_prob` | The chance that the case was drawn. |
| `sample_weight` | One divided by that chance. |
| `sample_population` | The size of what it was drawn from: all cases, the stratum, or the number of clusters. Use it for the finite population correction. |
| `sample_stratum` | The stratum (stratified samples). |
| `sample_cluster` | The cluster (cluster samples). |

Labels, types, value labels, missing-value codes and multiple-response sets are copied to the
sample.

**Case settings.** With **Select Cases** on, the sample is drawn only from the selected cases, and
the result says how many there are and the condition. `sample_prob` and `sample_population` refer to
them. **Weight Cases** and **Split File** are not used: each row is one case, and the result says
so. None of these settings is switched on in the sample. A dataset made by Multiple
Imputation is refused, because its rows are copies of cases: draw from the original first, then impute.

**The seed.** Leave **Seed** empty and the app draws one and shows it in the result. Run
the step again with that seed, on the same data and Select Cases condition, and you get the same sample. The seed is also saved in the run
history.

Example. A file has 12 respondents, 6 in each of two regions. Choose Stratified, Strata
`region`, Sample size 6, proportional, Seed 7. The new dataset has 6 rows, 3 from each region.
Each has `sample_prob` 0.5, `sample_weight` 2 and `sample_population` 6.

Limits.
- A case with no value in the stratum or cluster variable cannot be drawn. It is left out, and
  the result says how many were left out.
- A stratum with fewer cases than you asked for is an error that names the stratum. So is a
  stratum whose share rounds to zero cases.
- A dataset that already has a `sample_*` column is refused, so nothing is overwritten.
- Drawing with replacement has no finite population correction, so give Complex Samples the
  weight only.

## How many people to survey

**Survey Sample Size (Margin of Error)** is on the **Power & Sample Size** page. It gives the
number of respondents needed to estimate a proportion or a mean within a margin of error. It
does not use power. It solves for the sample size only.

1. Choose **Estimate a** Proportion or Mean.
2. Enter the **Margin of error (e)**, the **Confidence level (%)**, and the expected proportion
   (**p**) or the **SD**. If you do not know p, use 0.5. It gives the largest n.
3. Set what applies to your survey:
   - **Design effect (DEFF)**: 1 for a simple random sample. Use more for clustering or weights.
     The sample size is multiplied by it.
   - **Population size N**: leave 0 for a very large population. A smaller population needs
     fewer respondents.
   - **Expected response rate (%)**: the number to contact is n divided by the rate, rounded up.
     With strata it is applied and rounded up in each stratum, and the number to contact is
     the sum of those.
   - **Allocate across strata**: No strata, Proportional, or Neyman. For strata, write one
     per line: name, stratum size, and for Neyman also the SD. Write numbers without
     thousands separators (`1200`, not `1,200`). Then N is the sum of the stratum sizes.

Examples, all with 95% confidence:

| Inputs | Sample size | To contact |
|---|---|---|
| p 0.5, margin 0.05 | 385 | 385 |
| the same, population 3,000 | 341 | 341 |
| the same, DEFF 1.5, response rate 60% | 577 | 962 |
| the same as the first, proportional strata North 1,200 and South 800 | 323 (194 and 129) | 323 |

Limits. The calculation is for a simple formula (Cochran), with the design effect as a
multiplier. It does not plan a complex design in detail. Neyman allocation is the best split
before rounding to whole people. The sample size is never more than the population. If the
allocation gives a stratum no cases, a warning names it.

## Restructure: Wide to Long with variable groups

**Restructure: Wide → Long** is in **Analyze**, under **Data Preparation**. It turns columns
that hold repeated measures into rows, so there is one row per measurement.

With one set of columns, use **Columns to stack**: they become one value column and one name
column. When you have **several** measures taken at each time, use **Variable groups**
instead. Each group becomes one new column.

Example. Each person has three readings of systolic and diastolic pressure: `sbp1`, `sbp2`,
`sbp3` and `dbp1`, `dbp2`, `dbp3`.

1. Open **Restructure: Wide → Long**.
2. In **Variable groups (several new columns)**, choose **Add group**. Name it `sbp`.
   Under **Add a column**, choose `sbp1`, then `sbp2`, then `sbp3`.
3. Add a second group named `dbp` with `dbp1`, `dbp2`, `dbp3`.
4. Set **Index column (groups only)** to `visit`, and choose an **Output**: replace the
   dataset, add a new dataset, or add as new columns.

For 12 people this gives 36 rows. Each person's other columns are repeated, `visit` runs 1, 2,
3, and `sbp` and `dbp` hold the matching readings. The first column of every group goes into
visit 1, the second into visit 2, and so on, so list the columns in the same order in each group.
The up and down buttons change the order.

Tick **Drop rows where every group value is missing** to remove empty visits.

Limits.
- Every group needs the same number of columns. A column can be in one group only. The error
  names the group.
- A group name or the index name cannot be the name of a column that stays.
- A group that mixes numbers and text is stacked as text, and a note says so. A date mixed
  with a number is an error.
- Labels and user-missing codes of the columns that stay are kept. A group column keeps the
  value labels its columns share, and a note says when they differed.

## Multiple-response sets

Some questions allow several answers ("Which media do you use?"). Each choice is a variable. A
**multiple-response set** groups those variables, so they are counted as one question.

**Define a set.** On the **Data** page, open **Variable View** and choose
**Multiple-response sets…**, then **New set**.

1. Give the **Set name** and, if you like, a **Label (optional)**.
2. Choose the **Type**:
   - **Dichotomy**: one yes/no variable per choice. Enter the **Counted value**, the value that
     means "chosen" (for example `1`).
   - **Category**: each variable holds one answer from the same list of categories.
3. Tick the **Variables**. A set needs at least two.
4. Choose **Save set**. **Edit** and **Remove** change a set later.

A rename of a variable updates the sets that use it. Deleting a variable removes it from
the set, and removes the set if fewer than two variables are left. An SPSS `.sav` file brings
its sets with it. A set the app cannot read safely is skipped, and a note after the import
says which.

**Analyses.** In **Analyze**, under **Explore & Describe**:

- **Multiple Response Frequencies**: choose the set.
- **Multiple Response Crosstabs**: choose the set for the rows, and for the columns either a
  variable or another set.

Example. Twelve respondents answer yes (1) or no (0) for `tv`, `radio` and `web`. Two of them
chose none. Frequencies for the set gives:

| Response | Count | % of Responses | % of Cases |
|---|---|---|---|
| tv | 5 | 29.4 | 50.0 |
| radio | 4 | 23.5 | 40.0 |
| web | 8 | 47.1 | 80.0 |
| Total | 17 | 100.0 | 170.0 |

The **Case Summary** says there are 10 valid cases out of 12. The two cases with no response
are listed as excluded.

Read the two percentages like this.
- **% of Responses** divides by all 17 responses. It adds to 100%.
- **% of Cases** divides by the 10 valid cases: 8 of 10 people use the web, so 80%. It can
  add to more than 100%, because one person gives several responses. Here it adds to 170%.

Limits.
- Both analyses are **unweighted**. Weight Cases is ignored, and the result says so. Select
  Cases and Split File still apply.
- There is no chi-square test. A person can be in several cells, so the usual test is not
  valid, and the app gives none.
- A case with no response in the set is excluded and counted in the Case Summary.
- In a category set, text codes are matched after trimming spaces, and `1`, `1.0` and `"1"` are
  the same code.
- At most 100 different codes in one dimension. More is refused with a message that names the
  set. This usually means the variables hold measurements, not categories.
- A set that no longer fits its variables shows its problem in the list of sets. It is left
  out of the analyses until you fix it.

## Add any analysis to a data table

The analyses a table proposes cover the common case. **Add analysis** puts any other analysis
of the catalog on the table.

1. On **Data Tables**, choose **Add analysis**.
2. Search the list, and choose an analysis.
3. Fill in the dialog. Its variables are the columns of this table. Choose **Add to table**.

The analysis gets its own card under **Analyses for this table**, after the proposed ones. It runs again whenever the
values change, like the proposed ones, and the card shows **Updating…** or **Out of date**
while it does. **Edit** opens the dialog with your choices, and **Remove** deletes the card.

If a column or a group the analysis uses is gone (for example you renamed a column), the card
does not run. It shows an error that names the column or group, with **Edit** and **Remove** so
you can fix it. The other cards keep running.

**Open in Analyze** still opens the Analyze page on the table's dataset, as before.

Limits.
- The list leaves out steps that change data, such as the Data Preparation steps. The options
  that save residuals or fitted values back to a dataset are not offered either.
- **Add analysis** is off when the table has too little data to analyse, and until the table
  has been saved.
- A run that has already started is not cancelled when you edit the table again. Its result is
  dropped when the newer one arrives.

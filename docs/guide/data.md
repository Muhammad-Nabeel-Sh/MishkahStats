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

"""The function library shown in Compute New Variable.

Compute expressions are SQL expressions evaluated by DuckDB (checked by
``sql_guard``), so every DuckDB function is available. This catalog lists the
ones a statistics user reaches for, grouped as SPSS's Compute dialog groups
them, each with an example that the tests run on a small dataset (``x``, ``y``,
``z``: numbers with missing values; ``name``: text; ``born``, ``seen``: dates).
"""

from __future__ import annotations

FUNCTIONS: list[dict[str, str]] = [
    # Arithmetic
    {"group": "Arithmetic", "name": "+ - * / ^ %", "example": "(x + y) / 2", "desc": "Arithmetic; ^ is a power, % the remainder."},
    {"group": "Arithmetic", "name": "abs", "example": "abs(x - y)", "desc": "Absolute value."},
    {"group": "Arithmetic", "name": "round", "example": "round(x, 1)", "desc": "Round to k decimals (half away from zero)."},
    {"group": "Arithmetic", "name": "trunc", "example": "trunc(x)", "desc": "Drop the fraction (SPSS TRUNC)."},
    {"group": "Arithmetic", "name": "floor / ceil", "example": "floor(x)", "desc": "Round down / up to a whole number."},
    {"group": "Arithmetic", "name": "sqrt", "example": "sqrt(abs(x))", "desc": "Square root."},
    {"group": "Arithmetic", "name": "ln / log10 / log2", "example": "ln(abs(x) + 1)", "desc": "Natural, base-10 and base-2 logarithms."},
    {"group": "Arithmetic", "name": "exp", "example": "exp(x / 10)", "desc": "e to the power x."},
    {"group": "Arithmetic", "name": "greatest / least", "example": "greatest(x, y)", "desc": "Largest / smallest of the arguments, ignoring missing ones."},
    # Across variables (row statistics)
    {"group": "Row statistics", "name": "list_avg", "example": "list_avg([x, y, z])",
     "desc": "Mean of the non-missing values in the row (SPSS MEAN)."},
    {"group": "Row statistics", "name": "list_sum", "example": "list_sum([x, y, z])",
     "desc": "Sum of the non-missing values (SPSS SUM)."},
    {"group": "Row statistics", "name": "list_count", "example": "list_count([x, y, z])",
     "desc": "How many of the values are present (SPSS NVALID)."},
    {"group": "Row statistics", "name": "list_stddev_samp", "example": "list_stddev_samp([x, y, z])",
     "desc": "Standard deviation of the row's values (SPSS SD)."},
    {"group": "Row statistics", "name": "list_min / list_max", "example": "list_max([x, y, z])",
     "desc": "Smallest / largest of the row's values (SPSS MIN, MAX)."},
    {"group": "Row statistics", "name": "mean if enough are present",
     "example": "CASE WHEN list_count([x, y, z]) >= 2 THEN list_avg([x, y, z]) END",
     "desc": "SPSS MEAN.2: the mean only when at least 2 values are present."},
    # Missing values and conditions
    {"group": "Missing values and conditions", "name": "IS NULL", "example": "CASE WHEN x IS NULL THEN 1 ELSE 0 END",
     "desc": "Whether a value is missing (SPSS MISSING / SYSMIS)."},
    {"group": "Missing values and conditions", "name": "coalesce", "example": "coalesce(x, y, 0)",
     "desc": "The first non-missing argument."},
    {"group": "Missing values and conditions", "name": "nullif", "example": "nullif(x, -99)",
     "desc": "Missing when the value equals a code, e.g. -99."},
    {"group": "Missing values and conditions", "name": "CASE WHEN", "example": "CASE WHEN x < 0 THEN 'low' WHEN x < 1 THEN 'mid' ELSE 'high' END",
     "desc": "Values by condition (SPSS IF / RECODE)."},
    {"group": "Missing values and conditions", "name": "BETWEEN / IN", "example": "x BETWEEN -1 AND 1",
     "desc": "Range and set tests (SPSS RANGE, ANY)."},
    # Text
    {"group": "Text", "name": "upper / lower", "example": "upper(name)", "desc": "Change case."},
    {"group": "Text", "name": "trim", "example": "trim(name)", "desc": "Remove leading and trailing spaces."},
    {"group": "Text", "name": "length", "example": "length(name)", "desc": "Number of characters."},
    {"group": "Text", "name": "substr", "example": "substr(name, 1, 3)", "desc": "Part of a string (start, length)."},
    {"group": "Text", "name": "concat / ||", "example": "name || '-' || CAST(round(x) AS VARCHAR)", "desc": "Join strings."},
    {"group": "Text", "name": "contains / regexp_matches", "example": "regexp_matches(name, '^[A-M]')",
     "desc": "Whether text contains a substring or matches a pattern."},
    {"group": "Text", "name": "regexp_extract", "example": "regexp_extract(name, '[a-z]+')",
     "desc": "The part of the text that matches a pattern."},
    {"group": "Text", "name": "TRY_CAST", "example": "TRY_CAST(name AS DOUBLE)",
     "desc": "Convert, giving missing where it cannot (SPSS NUMBER)."},
    # Dates
    {"group": "Dates", "name": "date_diff", "example": "date_diff('day', born, seen)",
     "desc": "Whole units between two dates: 'day', 'month', 'year' (SPSS DATEDIFF)."},
    {"group": "Dates", "name": "age in years", "example": "date_diff('day', born, seen) / 365.25",
     "desc": "Elapsed years, with fractions."},
    {"group": "Dates", "name": "year / month / day", "example": "year(born)", "desc": "Parts of a date (SPSS XDATE)."},
    {"group": "Dates", "name": "dayofweek", "example": "dayofweek(seen)", "desc": "0 = Sunday ... 6 = Saturday."},
    {"group": "Dates", "name": "date + INTERVAL", "example": "seen + INTERVAL 30 DAY", "desc": "Shift a date."},
    {"group": "Dates", "name": "make_date", "example": "make_date(2024, 1, 15)", "desc": "A date from year, month and day."},
    {"group": "Dates", "name": "strptime", "example": "strptime('15/01/2024', '%d/%m/%Y')",
     "desc": "Read a date written in a given format."},
    {"group": "Dates", "name": "strftime", "example": "strftime(born, '%Y-%m')", "desc": "Write a date in a given format."},
    # Across cases
    {"group": "Across cases", "name": "LAG / LEAD", "example": "LAG(x) OVER ()", "desc": "The previous / next case's value (SPSS LAG)."},
    {"group": "Across cases", "name": "ROW_NUMBER", "example": "ROW_NUMBER() OVER ()", "desc": "Case number ($CASENUM)."},
    {"group": "Across cases", "name": "AVG ... OVER", "example": "x - AVG(x) OVER ()", "desc": "Centre on the mean of all cases."},
    {"group": "Across cases", "name": "... PARTITION BY", "example": "AVG(x) OVER (PARTITION BY name)",
     "desc": "A statistic within each group, on every row (AGGREGATE)."},
    # Random numbers
    {"group": "Random numbers", "name": "random", "example": "random()", "desc": "Uniform on [0, 1) (SPSS RV.UNIFORM); set a seed with setseed first for reproducible draws."},
]


def help_text() -> str:
    """A short, plain-text summary for the dialog's hint."""
    return ("SQL expression (DuckDB). Row statistics: list_avg([a, b, c]) ignores missing values like SPSS MEAN; "
            "missing values: x IS NULL, coalesce(x, 0); dates: date_diff('day', d1, d2). "
            "See the function library below.")

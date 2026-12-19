"""Typed data tables (GraphPad Prism style): a table's type decides its analyses.

A typed table is entered in the layout its design suggests and stored as an
ordinary long-format dataset, so every analysis can use it. Each type proposes
the analyses that fit it; the Tables page reruns them whenever a value changes.

* ``xy``: X in the first column, one or more Y replicate columns.
* ``column``: one column per group.
* ``grouped``: rows are the levels of one factor, columns the levels of another;
  replicate values in a cell are separated by commas.
* ``contingency``: row labels, column labels, counts.
* ``survival``: time, event (1 = event, 0 = censored) and group per subject.
* ``parts``: category labels and whole-number counts of a whole.
* ``multiple``: rows are variables, columns are subjects (wide matrix).
* ``nested``: outer factor, inner nested factor and value per observation.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

TYPES = {
    "xy": "XY (X with Y replicates)",
    "column": "Column (one column per group)",
    "grouped": "Grouped (two factors, replicates in a cell)",
    "contingency": "Contingency (counts)",
    "survival": "Survival (time, event, group)",
    "parts": "Parts of whole (category, count)",
    "multiple": "Multiple variables (variables × subjects)",
    "nested": "Nested (outer factor, inner factor, value)",
}


def _column_name(value: str, seen: set[str]) -> str:
    """A safe, unique DataFrame column name (matches the dataset store rules)."""
    base = re.sub(r"[^A-Za-z0-9_]", "_", str(value).strip()).strip("_") or "variable"
    if base[0].isdigit():
        base = f"v_{base}"
    name = base
    i = 2
    while name.casefold() in seen:
        name = f"{base}_{i}"
        i += 1
    seen.add(name.casefold())
    return name


def _num(v: Any) -> float | None:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        raise ValueError(f"'{v}' is not a number")


def to_long(kind: str, columns: list[str], rows: list[list[Any]]) -> tuple[pd.DataFrame, list[dict]]:
    """The long-format dataset and the analyses that fit this table type."""
    columns = [str(c).strip() or f"Column {i + 1}" for i, c in enumerate(columns)]
    rows = [list(r) + [None] * (len(columns) - len(r)) for r in rows if any(str(v).strip() for v in r if v is not None)]
    if kind == "xy":
        recs = []
        for r in rows:
            x = _num(r[0])
            if x is None:
                continue
            for j, cell in enumerate(r[1:], start=1):
                # XY replicate subcolumns are semicolon-separated; a comma is
                # left alone because it may be a decimal comma.
                parts = str(cell).split(";") if cell is not None else []
                for k, part in enumerate(parts):
                    y = _num(part) if part.strip() else None
                    if y is not None:
                        recs.append((x, y, f"{j}.{k + 1}"))
        df = pd.DataFrame(recs, columns=["X", "Y", "replicate"])
        return df, [
            {"test_id": "simple_linear_regression", "params": {"dv": "Y", "predictor": "X"}, "title": "Linear regression"},
            {"test_id": "curve_fit_pro", "params": {"x_col": "X", "y_col": "Y", "equation": "logistic4"},
             "title": "Curve fit (4PL)"},
        ]
    if kind == "column":
        recs = [(columns[j], _num(v)) for r in rows for j, v in enumerate(r) if _num(v) is not None]
        df = pd.DataFrame(recs, columns=["group", "value"])
        k = df.group.nunique()
        suggest = [{"test_id": "explore_summary_by_group", "params": {"variables": ["value"], "group": "group"},
                    "title": "Descriptive statistics"}]
        if k == 2:
            suggest += [{"test_id": "independent_ttest", "params": {"dv": "value", "group": "group"}, "title": "Unpaired t test"},
                        {"test_id": "mann_whitney", "params": {"dv": "value", "group": "group"}, "title": "Mann–Whitney"}]
        elif k > 2:
            suggest += [{"test_id": "one_way_anova", "params": {"dv": "value", "group": "group"}, "title": "One-way ANOVA"},
                        {"test_id": "kruskal_wallis", "params": {"dv": "value", "group": "group"}, "title": "Kruskal–Wallis"}]
        return df, suggest
    if kind == "grouped":
        recs = []
        for r in rows:
            row_label = str(r[0]).strip()
            for j, cell in enumerate(r[1:], start=1):
                for part in str(cell if cell is not None else "").split(";" if ";" in str(cell) else ","):
                    v = _num(part) if part.strip() else None
                    if v is not None and row_label:
                        recs.append((row_label, columns[j], v))
        df = pd.DataFrame(recs, columns=["row_factor", "column_factor", "value"])
        return df, [{"test_id": "two_way_anova",
                     "params": {"dv": "value", "factor_a": "row_factor", "factor_b": "column_factor"},
                     "title": "Two-way ANOVA"}]
    if kind == "contingency":
        recs = []
        for r in rows:
            for j, cell in enumerate(r[1:], start=1):
                n = _num(cell)
                if n is None:
                    continue
                if n < 0 or n != int(n):
                    raise ValueError("counts must be whole numbers")
                if n > 1_000_000:
                    raise ValueError("counts are limited to 1,000,000 per cell")
                recs += [(str(r[0]).strip(), columns[j])] * int(n)
        df = pd.DataFrame(recs, columns=["row", "column"])
        two = df["row"].nunique() == 2 and df["column"].nunique() == 2
        return df, [{"test_id": "chi_square_2x2" if two else "chi_square_independence",
                     "params": {"col1": "row", "col2": "column"}, "title": "Chi-square test"}] + (
            [{"test_id": "fisher_exact_test", "params": {"col1": "row", "col2": "column"}, "title": "Fisher's exact test"}]
            if two else [])
    if kind == "survival":
        recs = []
        for r in rows:
            t, e = _num(r[0]), _num(r[1])
            if t is None or e is None:
                continue
            if e not in (0, 1):
                raise ValueError("the event column takes 1 (event) or 0 (censored)")
            recs.append((t, int(e), str(r[2]).strip() if len(r) > 2 and r[2] not in (None, "") else "All"))
        df = pd.DataFrame(recs, columns=["time", "event", "group"])
        return df, [{"test_id": "kaplan_meier", "params": {"time_col": "time", "event_col": "event", "group": "group"},
                     "title": "Kaplan–Meier and log-rank"}]
    if kind == "parts":
        recs: list[str] = []
        for r in rows:
            label = str(r[0]).strip()
            n = _num(r[1]) if len(r) > 1 else None
            if not label or n is None:
                continue
            if n < 0 or n != int(n):
                raise ValueError("parts-of-whole counts must be whole numbers")
            if n > 1_000_000:
                raise ValueError("counts are limited to 1,000,000 per cell")
            recs.extend([label] * int(n))
        df = pd.DataFrame({"category": recs})
        return df, [{"test_id": "g_test_gof", "params": {"dv": "category"},
                     "title": "Goodness-of-fit G-test"}]
    if kind == "nested":
        recs = []
        for r in rows:
            outer = str(r[0]).strip()
            inner = str(r[1]).strip()
            value = _num(r[2]) if len(r) > 2 else None
            if outer and inner and value is not None:
                recs.append((outer, inner, f"{outer} / {inner}", value))
        df = pd.DataFrame(recs, columns=["outer", "inner", "group", "value"])
        suggest = [{
            "test_id": "explore_summary_by_group",
            "params": {"variables": ["value"], "group": "group"},
            "title": "Descriptives by outer / inner level",
        }]
        if (df["outer"].nunique() >= 2
                and (df.groupby("outer")["inner"].nunique() >= 2).any()
                and (df.groupby("group").size() >= 2).any()):  # else nothing estimates the within variance
            suggest.append({
                "test_id": "r_mixed_model",
                "params": {"dv": "value", "factors": ["outer"], "groups": ["group"]},
                "title": "Nested one-way ANOVA (inner level random)",
            })
        return df, suggest
    if kind == "multiple":
        variables: list[tuple[str, list[float | None]]] = []
        seen: set[str] = set()
        width = 0
        for r in rows:
            label = str(r[0]).strip()
            if not label:
                continue
            vals = [_num(v) for v in r[1:]]
            variables.append((_column_name(label, seen), vals))
            width = max(width, len(vals))
        data = {
            name: vals + [None] * (width - len(vals))
            for name, vals in variables
        }
        df = pd.DataFrame(data)
        names = list(df.columns)
        suggest = (
            [{"test_id": "explore_corr_matrix", "params": {"variables": names},
              "title": "Correlation matrix"}]
            if len(names) >= 2 else []
        )
        return df, suggest
    raise ValueError(f"unknown table type '{kind}' (types: {', '.join(TYPES)})")


def save(manager, kind: str, name: str, columns: list[str], rows: list[list[Any]], dataset_id: str | None = None) -> dict:
    """Create the table's dataset, or replace its contents when it already exists."""
    df, suggest = to_long(kind, columns, rows)
    if df.empty:
        raise ValueError("the table has no values yet")
    if dataset_id and dataset_id in {d["id"] for d in manager.list_datasets()}:
        records = [[(None if (isinstance(v, float) and np.isnan(v)) else v) for v in row] for row in df.itertuples(index=False)]
        meta = manager.replace_dataset(dataset_id, list(df.columns), records)
    else:
        did = manager.register_dataframe(df, name or f"{kind}_table", {})
        meta = manager.meta(did)
    return {"dataset": meta, "analyses": suggest}

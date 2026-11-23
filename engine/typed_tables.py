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
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

TYPES = {
    "xy": "XY (X with Y replicates)",
    "column": "Column (one column per group)",
    "grouped": "Grouped (two factors, replicates in a cell)",
    "contingency": "Contingency (counts)",
    "survival": "Survival (time, event, group)",
}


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
        recs = [(_num(r[0]), _num(v), j) for r in rows for j, v in enumerate(r[1:], start=1)
                if _num(r[0]) is not None and _num(v) is not None]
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

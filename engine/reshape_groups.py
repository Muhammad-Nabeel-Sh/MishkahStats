"""Variables to cases with several groups (SPSS VARSTOCASES, "several variables per case").

Each group is a list of wide columns that become ONE output column; the i-th
column of every group lands in the same output row, with ``index_name`` = i.
Pure pandas, no R: the single-group stack stays on the tidyr path.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def validate_groups(columns: list[str], groups: list[dict], index_name: str) -> list[dict]:
    """Check the groups against the dataset's columns; return them cleaned.

    Raises ``ValueError`` with a message that names the offending group.
    """
    clean: list[dict] = []
    seen_names: set[str] = set()
    owner: dict[str, str] = {}
    for g in groups or []:
        name = str(g.get("name") or "").strip()
        cols = [str(c) for c in (g.get("columns") or [])]
        if not name:
            raise ValueError("Every group needs a name for its new column.")
        if name in seen_names:
            raise ValueError(f"Group name '{name}' is used twice.")
        seen_names.add(name)
        if not cols:
            raise ValueError(f"Group '{name}' has no columns.")
        for c in cols:
            if c not in columns:
                raise ValueError(f"Group '{name}': column '{c}' is not in the dataset.")
            if c in owner:
                where = ("twice in group" if owner[c] == name else "in groups")
                other = f"'{name}'" if owner[c] == name else f"'{owner[c]}' and '{name}'"
                raise ValueError(f"Column '{c}' appears {where} {other}; "
                                 "a column can belong to one group only.")
            owner[c] = name
        clean.append({"name": name, "columns": cols})
    if not clean:
        raise ValueError("Add at least one group of columns to restructure.")

    first = clean[0]
    for g in clean[1:]:
        if len(g["columns"]) != len(first["columns"]):
            raise ValueError(
                f"Group '{g['name']}' has {len(g['columns'])} column(s) but group "
                f"'{first['name']}' has {len(first['columns'])}; every group needs "
                "the same number of columns."
            )

    index_name = (index_name or "index").strip() or "index"
    fixed = [c for c in columns if c not in owner]
    taken = set(fixed)
    for label in [index_name] + [g["name"] for g in clean]:
        if label in taken:
            raise ValueError(f"The new column name '{label}' clashes with another "
                             "column; choose a different name.")
        taken.add(label)
    return clean


def _family(series: pd.Series) -> str | None:
    """numeric / datetime / boolean / text; None for an all-missing column."""
    from pandas.api import types as t

    s = series.dropna()
    if s.empty:
        return None
    if t.is_bool_dtype(series):
        return "boolean"
    if t.is_numeric_dtype(series):
        return "numeric"
    if t.is_datetime64_any_dtype(series):
        return "datetime"
    kinds = set()
    for v in s:
        if isinstance(v, (bool, np.bool_)):
            kinds.add("boolean")
        elif isinstance(v, (int, float, np.number)):
            kinds.add("numeric")
        elif hasattr(v, "year") and hasattr(v, "month"):
            kinds.add("datetime")
        else:
            kinds.add("text")
    return kinds.pop() if len(kinds) == 1 else "mixed"


def group_families(df: pd.DataFrame, group: dict) -> list[tuple[str, str]]:
    """(column, family) for the columns of a group that hold any data."""
    out = []
    for c in group["columns"]:
        f = _family(df[c])
        if f is not None:
            out.append((c, f))
    return out


def text_groups(df: pd.DataFrame, groups: list[dict]) -> list[dict]:
    """Groups that stack as text because their columns mix numbers, text or
    booleans: ``[{"name", "columns"}]`` (the columns that get converted)."""
    out = []
    for g in groups:
        fams = group_families(df, g)
        if len({f for _, f in fams}) > 1:
            out.append({"name": g["name"], "columns": [c for c, f in fams if f != "text"]})
    return out


def _check_families(df: pd.DataFrame, clean: list[dict]) -> None:
    for g in clean:
        fams = group_families(df, g)
        kinds = {f for _, f in fams}
        if "datetime" in kinds and len(kinds) > 1:
            d = next(c for c, f in fams if f == "datetime")
            o = next(c for c, f in fams if f != "datetime")
            raise ValueError(
                f"Group '{g['name']}' mixes a date column ('{d}') with a column of "
                f"another type ('{o}'); a date cannot be stacked with numbers or "
                "text. Put them in different groups or convert one of them first."
            )


def _as_text(v):
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v)


def cases_from_groups(df: pd.DataFrame, groups: list[dict], index_name: str = "index",
                      drop_empty: bool = False) -> pd.DataFrame:
    """Restructure wide columns into cases, one output column per group.

    Output columns: the fixed columns (in no group, original order), then
    ``index_name`` (1..k), then one column per group. Rows run case by case,
    index 1..k within each case. With ``drop_empty`` the rows whose group
    values are all missing are dropped.
    """
    index_name = (index_name or "index").strip() or "index"
    clean = validate_groups([str(c) for c in df.columns], groups, index_name)
    k = len(clean[0]["columns"])
    grouped = {c for g in clean for c in g["columns"]}
    fixed = [c for c in df.columns if str(c) not in grouped]

    _check_families(df, clean)
    df = df.reset_index(drop=True)
    n = len(df)
    mixed = {g["name"] for g in text_groups(df, clean)}
    out = df[fixed].loc[np.repeat(np.arange(n), k)].reset_index(drop=True) if fixed \
        else pd.DataFrame(index=range(n * k))
    out[index_name] = np.tile(np.arange(1, k + 1), n)
    for g in clean:
        # row-major flatten of an n x k block = case by case, index 1..k within case
        block = df[g["columns"]]
        if g["name"] in mixed:
            block = block.astype(object).map(_as_text)
        arr = block.to_numpy()
        if arr.dtype == object and g["name"] not in mixed and \
                all(_family(df[c]) in (None, "numeric") for c in g["columns"]):
            arr = block.astype("float64").to_numpy()
        out[g["name"]] = pd.Series(arr.reshape(-1))
    if drop_empty and n:
        keep = out[[g["name"] for g in clean]].notna().any(axis=1)
        out = out[keep].reset_index(drop=True)
    return out

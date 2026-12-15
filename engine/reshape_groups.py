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

    df = df.reset_index(drop=True)
    n = len(df)
    out = df[fixed].loc[np.repeat(np.arange(n), k)].reset_index(drop=True) if fixed \
        else pd.DataFrame(index=range(n * k))
    out[index_name] = np.tile(np.arange(1, k + 1), n)
    for g in clean:
        # row-major flatten of an n x k block = case by case, index 1..k within case
        block = df[g["columns"]]
        out[g["name"]] = pd.Series(block.to_numpy().reshape(-1))
    if drop_empty and n:
        keep = out[[g["name"] for g in clean]].notna().any(axis=1)
        out = out[keep].reset_index(drop=True)
    return out

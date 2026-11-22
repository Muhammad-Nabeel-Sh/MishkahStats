"""Data Preparation tests (workflow step 1).

Each mutating recipe is split into two layers:

- a pure **builder** ``_build_<id>(params) -> (ops, success_msg, syntax)``
  that converts dialog params into DatasetManager transform ops — this is
  also what the preview endpoint uses, so preview and apply can never
  diverge;
- a thin **run** function that applies the ops through the manager.

Read-only reports receive the dataframe instead.
"""

from __future__ import annotations

import json
import math
from typing import Any, Callable

import r_bridge

from results import error_result, info, result, success, table, warning

# ---------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------


def _apply_prep(
    manager: Any,
    dataset_id: str,
    test_id: str,
    title: str,
    ops: list[dict],
    success_msg: str,
    syntax: str,
    warn: str | None = None,
) -> dict:
    """Apply mutating ops through the manager and package the result."""
    try:
        meta = manager.transform(dataset_id, ops)
    except ValueError as exc:
        return error_result(test_id, str(exc))
    blocks = [success(success_msg)]
    if warn:
        blocks.append(warning(warn))
    blocks.append(
        info(
            f"Dataset now has {meta['n']:,} rows and {len(meta['variables'])} "
            "variables. This step is recorded in the preparation history."
        )
    )
    head = manager.window(dataset_id, limit=8, offset=0)
    if head["total"] and head["rows"]:
        blocks.append(_head_table(head))
    return result(test_id, title, blocks, dataset_id=dataset_id)


def _head_table(head: dict) -> dict:
    """Package a short preview of the resulting dataset as a result table."""
    return table(
        f"Result — first {len(head['rows'])} of {head['total']:,} rows",
        [{"name": c, "type": "str"} for c in head["columns"]],
        head["rows"],
        footnote="Current state of the dataset after this preparation step.",
    )


def _split_text(text: str) -> list[str]:
    return [p.strip() for p in (text or "").split(",") if p.strip()]


# ---------------------------------------------------------------------------
# builders (params -> (ops, success_msg, syntax))
# ---------------------------------------------------------------------------


def _build_filter(params):
    expr = (params.get("expr") or "").strip()
    if not expr:
        raise ValueError("Provide a filter expression.")
    return (
        [{"op": "filter", "expr": expr}],
        f"Filter applied: kept cases where {expr}.",
        f"FILTER CASES WHERE {expr}.",
    )


def _build_select_vars(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one variable to keep.")
    return (
        [{"op": "select_columns", "columns": cols}],
        f"Kept {len(cols)} variable(s).",
        f"KEEP VARIABLES {' '.join(cols)}.",
    )


def _build_drop_vars(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one variable to delete.")
    return (
        [{"op": "drop_columns", "columns": cols}],
        f"Deleted {len(cols)} variable(s).",
        f"DELETE VARIABLES {' '.join(cols)}.",
    )


def _build_rename(params):
    mapping: dict[str, str] = {}
    for line in (params.get("rename_map") or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.replace("=", " ").split()]
        if len(parts) != 2:
            raise ValueError(f"Bad line (expected 'old = new'): {line!r}")
        mapping[parts[0]] = parts[1]
    if not mapping:
        raise ValueError("Provide at least one 'old = new' pair.")
    return (
        [{"op": "rename", "mapping": mapping}],
        f"Renamed {len(mapping)} variable(s).",
        f"RENAME VARIABLES ({' '.join(f'{k}={v}' for k, v in mapping.items())}).",
    )


def _build_type_convert(params):
    column = params.get("column")
    if not column:
        raise ValueError("Select a variable.")
    type_map = {
        "numeric": "DOUBLE", "text": "VARCHAR", "date": "DATE", "datetime": "TIMESTAMP",
        "integer": "BIGINT", "boolean": "BOOLEAN",
    }
    duck = type_map.get(params.get("to") or "numeric")
    if not duck:
        raise ValueError(f"Unknown target type: {params.get('to')}")
    fmt = (params.get("format") or "").strip()
    op = {"op": "alter_type", "column": column, "to": duck}
    if fmt:
        op["format"] = fmt
    return (
        [op],
        f"Variable '{column}' converted.",
        f"ALTER TYPE {column} ({duck}{', ' + fmt if fmt else ''}).",
    )


def _build_compute(params):
    column = (params.get("column") or "").strip()
    expr = (params.get("expr") or "").strip()
    if not column or not expr:
        raise ValueError("Provide a variable name and an expression.")
    return (
        [{"op": "compute", "column": column, "expr": expr}],
        f"Computed variable '{column}' = {expr}.",
        f"COMPUTE {column} = {expr}.",
    )


def _build_recode(params):
    column = params.get("column")
    if not column:
        raise ValueError("Select a variable to recode.")
    try:
        m = json.loads(params.get("mapping") or "{}")
    except json.JSONDecodeError:
        raise ValueError('Mapping must be valid JSON, e.g. {"a": "1"}.')
    if not isinstance(m, dict) or not m:
        raise ValueError("Mapping must be a non-empty JSON object.")
    ops: dict = {"op": "recode", "column": column, "mapping": m}
    into_new = (params.get("into_new") or "").strip()
    target = into_new or column
    if into_new:
        ops["into_new"] = into_new
    return (
        [ops],
        f"Recoded {len(m)} value(s) of '{column}' into '{target}'.",
        f"RECODE {column} ({' '.join(f'{k}={v}' for k, v in m.items())}) INTO {target}.",
    )


def _build_bin(params):
    column = params.get("column")
    if not column:
        raise ValueError("Select a numeric variable.")
    new_name = (params.get("new_name") or "").strip()
    if not new_name:
        raise ValueError("Provide a name for the binned variable.")
    strat_map = {
        "Equal-width": "equal_width",
        "Equal-count": "equal_count",
        "Custom cut-points": "custom",
    }
    strat = strat_map.get(params.get("strategy"))
    if not strat:
        raise ValueError(f"Unknown bin strategy: {params.get('strategy')}")
    ops: dict = {"op": "bin", "column": column, "new_column": new_name, "strategy": strat}
    if strat == "custom":
        try:
            cps = [float(x) for x in _split_text(params.get("cutpoints") or "")]
        except ValueError:
            raise ValueError("Cut-points must be numbers, e.g. 10, 20, 30.")
        if not cps:
            raise ValueError("Provide at least one cut-point.")
        ops["cutpoints"] = cps
        labs = _split_text(params.get("labels") or "")
        if labs:
            ops["labels"] = labs
    else:
        ops["n"] = int(params.get("n") or 4)
        labs = _split_text(params.get("labels") or "")
        if labs:
            ops["labels"] = labs
    return (
        [ops],
        f"Binned '{column}' into '{new_name}'.",
        f"RECODE {column} INTO {new_name} (BINNED, {strat.upper()}).",
    )


def _build_standardize(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one numeric variable.")
    ops: dict = {"op": "standardize", "columns": cols}
    group_by = params.get("group_by")
    if group_by:
        ops["group_by"] = group_by
    return (
        [ops],
        f"Standardized {len(cols)} variable(s) to z-scores"
        + (f" within groups of '{group_by}'." if group_by else "."),
        f"ZSCORE VARIABLES {' '.join(cols)}" + (f" BY {group_by}." if group_by else "."),
    )


def _build_scale_range(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one numeric variable.")
    to = params.get("to") or "01"
    return (
        [{"op": "rescale", "columns": cols, "to": to}],
        f"Rescaled {len(cols)} variable(s).",
        f"RESCALE VARIABLES {' '.join(cols)} TO {to.upper()}.",
    )


def _build_math_transform(params):
    cols = params.get("columns") or []
    fn = params.get("fn") or "log"
    if not cols:
        raise ValueError("Select at least one numeric variable.")
    ops: dict = {"op": "math_transform", "columns": cols, "fn": fn}
    if fn == "winsorize":
        ops["winsorize_pct"] = float(params.get("winsorize_pct") or 0.05)
    return (
        [ops],
        f"Applied {fn} transform to {len(cols)} variable(s).",
        f"COMPUTE {' '.join(cols)} = {fn.upper()}() IN PLACE.",
    )


def _build_rank(params):
    column = params.get("column")
    if not column:
        raise ValueError("Select a numeric variable.")
    new_name = (params.get("new_name") or "").strip()
    if not new_name:
        raise ValueError("Provide a name for the rank variable.")
    return (
        [{"op": "rank", "column": column, "new_column": new_name,
          "ties": params.get("ties") or "mean", "direction": params.get("direction") or "asc"}],
        f"Ranked '{column}' into '{new_name}'.",
        f"RANK VARIABLES={column} INTO {new_name}.",
    )


def _build_dummy_code(params):
    column = params.get("column")
    if not column:
        raise ValueError("Select a categorical variable.")
    ops: dict = {"op": "indicator", "column": column}
    if (params.get("prefix") or "").strip():
        ops["prefix"] = params["prefix"].strip()
    if (params.get("reference") or "").strip():
        ops["reference"] = params["reference"].strip()
    return (
        [ops],
        f"Created indicator variables for '{column}'.",
        f"DUMMY CODE {column}.",
    )


def _build_drop_missing(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one variable.")
    mode = params.get("mode") or "any"
    return (
        [{"op": "drop_na", "columns": cols, "mode": mode}],
        f"Dropped cases with missing values ({mode}).",
        f"SELECT IF (NOT MISSING({' '.join(cols)})) ({mode.upper()}).",
    )


def _build_fill_missing(params):
    column = params.get("column")
    if not column:
        raise ValueError("Select a variable.")
    strategy = params.get("strategy") or "mean"
    ops: dict = {"op": "fill_na", "column": column, "strategy": strategy}
    if strategy == "constant":
        if not (params.get("value") or "").strip():
            raise ValueError("Provide a constant value.")
        ops["value"] = params["value"]
    return (
        [ops],
        f"Replaced missing values of '{column}' using {strategy}.",
        f"MISSING VALUES {column} ({strategy.upper()}).",
    )


def _build_missing_indicator(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one variable.")
    return (
        [{"op": "missing_indicator", "columns": cols}],
        f"Created missing indicators for {len(cols)} variable(s).",
        f"MISSING INDICATOR {' '.join(cols)}.",
    )


def _build_sort(params):
    cols = params.get("columns") or []
    if not cols:
        raise ValueError("Select at least one variable to sort by.")
    direction = params.get("direction") or "asc"
    ops = [{"op": "sort", "columns": [{"col": c, "dir": direction} for c in cols]}]
    return (
        ops,
        f"Sorted cases by {', '.join(cols)} ({direction}).",
        f"SORT CASES BY {' '.join(cols)} ({direction.upper()}).",
    )


def _build_aggregate(params):
    groups = params.get("group_by") or []
    column = params.get("column")
    statistic = params.get("statistic") or "mean"
    if not groups or not column:
        raise ValueError("Select break variable(s) and a target variable.")
    ops: dict = {"op": "aggregate", "group_by": groups, "column": column,
                 "statistic": statistic}
    name = (params.get("new_dataset_name") or "").strip()
    if name:
        ops["new_dataset_name"] = name
    return (
        [ops],
        f"Aggregated '{column}' ({statistic}) by {' + '.join(groups)}.",
        f"AGGREGATE {column} ({statistic.upper()}) BY {' '.join(groups)}.",
    )


# ---------------------------------------------------------------------------
# run functions (apply via manager)
# ---------------------------------------------------------------------------


def _run_via_builder(manager, dataset_id, test_id, title, params):
    try:
        ops, msg, syntax = PREP_BUILDERS[test_id](params)
    except ValueError as exc:
        return error_result(test_id, str(exc))
    return _apply_prep(manager, dataset_id, test_id, title, ops, msg, syntax)


def prep_filter(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_filter", "Filter Cases", params)


def prep_select_vars(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_select_vars",
                            "Select / Keep Variables", params)


def prep_drop_vars(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_drop_vars", "Delete Variables", params)


def prep_rename(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_rename", "Rename Variable(s)", params)


def prep_type_convert(manager, dataset_id, **params):
    try:
        ops, _msg, syntax = _build_type_convert(params)
    except ValueError as exc:
        return error_result("prep_type_convert", str(exc))
    try:
        meta = manager.transform(dataset_id, ops)
    except ValueError as exc:
        return error_result("prep_type_convert", str(exc))
    warn = None
    if manager.syntax_log(dataset_id)[-1]["syntax"].find("COULD NOT BE CONVERTED") >= 0:
        warn = "Some values could not be converted and became missing (see history)."
    blocks = [success(f"Variable '{params.get('column')}' converted.")]
    if warn:
        blocks.append(warning(warn))
    blocks.append(info(f"Dataset now has {meta['n']:,} rows and {len(meta['variables'])} variables."))
    return result("prep_type_convert", "Change Variable Type", blocks,
                  dataset_id=dataset_id)


def prep_compute(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_compute", "Compute New Variable", params)


def prep_recode(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_recode", "Recode Values", params)


def prep_bin(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_bin", "Bin / Group into Intervals", params)


def prep_standardize(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_standardize", "Z-Score Standardize", params)


def prep_scale_range(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_scale_range", "Rescale Range", params)


def prep_math_transform(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_math_transform", "Math Transform", params)


def prep_rank(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_rank", "Rank Cases", params)


def prep_dummy_code(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_dummy_code",
                            "Dummy-Code Indicator Variables", params)


def prep_aggregate(manager, dataset_id, **params):
    try:
        ops, _msg, syntax = _build_aggregate(params)
    except ValueError as exc:
        return error_result("prep_aggregate", str(exc))
    try:
        meta = manager.transform(dataset_id, ops)
    except ValueError as exc:
        return error_result("prep_aggregate", str(exc))
    blocks = [
        success(
            f"Created derived dataset '{meta['id']}' with {meta['n']:,} rows "
            f"({params.get('statistic') or 'mean'} of '{params.get('column')}' "
            f"by {' + '.join(params.get('group_by') or [])})."
        ),
        info("Switch to the Data page to inspect the new dataset."),
    ]
    head = manager.window(meta["id"], limit=8, offset=0)
    if head["total"] and head["rows"]:
        blocks.append(_head_table(head))
    return result(
        "prep_aggregate", "Aggregate (Group Summary)", blocks,
        dataset_id=dataset_id,
    )


def _reshape_syntax(direction: str, params: dict) -> str:
    if direction == "wider":
        return (f"PIVOT WIDER ON {params.get('names_from')} "
                f"USING first({params.get('values_from')})")
    return (f"UNPIVOT ON {' '.join(params.get('cols') or [])} "
            f"INTO NAME {params.get('names_to') or 'variable'} "
            f"VALUE {params.get('values_to') or 'value'}")


def _jval(v):
    """JSON-safe scalar (NaN/NA -> None)."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if hasattr(v, "item"):
        try:
            return v.item()
        except (ValueError, AttributeError):
            pass
    return v


def _df_from_r(r) -> "object":
    import pandas as pd

    cols = list(r.get("columns") or [])
    data = r.get("data") or {}
    return pd.DataFrame({c: data.get(c) for c in cols}, columns=cols)


def _unique_columns(base_cols, new_cols) -> dict:
    """Map new column names to non-clashing names against the existing ones."""
    seen = set(base_cols)
    out: dict = {}
    for c in new_cols:
        name, i = c, 2
        while name in seen:
            name = f"{c}_{i}"
            i += 1
        seen.add(name)
        out[c] = name
    return out


def prep_run_reshape(manager, dataset_id, test_id, title, direction, params):
    """Long<->wide reshape via tidyr (R).

    * **wider** — unstack the key column: each distinct ``names_from`` value
      becomes its own column, filled with that group's ``values_from`` values in
      order (aligned by position within the group). E.g. ``(Values, Groups)`` ->
      ``(C1, C2)``. Nothing is aggregated.
    * **longer** — stack the chosen columns (``tidyr::pivot_longer``).

    Output: ``replace`` (the dataset becomes the reshaped table), ``new`` (a new
    dataset) or ``append`` (the reshaped columns are pasted to the right of the
    current dataset, Excel-style, row-aligned).
    """
    import pandas as pd

    output = str(params.get("output") or "replace").lower()
    try:
        df = manager.get_df(dataset_id)
    except ValueError as exc:
        return error_result(test_id, str(exc))
    if df.empty or not len(df.columns):
        return error_result(test_id, "The dataset is empty.")

    payload = {
        "data": {str(c): [_jval(v) for v in df[c].tolist()] for c in df.columns},
        "columns": [str(c) for c in df.columns],
    }
    if direction == "wider":
        names_from = params.get("names_from")
        values_from = params.get("values_from")
        if names_from not in df.columns or values_from not in df.columns:
            return error_result(test_id, "Select valid 'names from' and 'values from' columns.")
        action = "reshape_wider"
        payload["names_from"] = str(names_from)
        payload["values_from"] = str(values_from)
    elif direction == "longer":
        stack = [c for c in (params.get("cols") or []) if c in df.columns]
        if not stack:
            return error_result(test_id, "Select at least one column to stack.")
        action = "reshape_longer"
        payload["stack"] = [str(c) for c in stack]
        payload["names_to"] = (params.get("names_to") or "variable").strip() or "variable"
        payload["values_to"] = (params.get("values_to") or "value").strip() or "value"
    else:
        return error_result(test_id, f"Unknown direction: {direction}")

    syntax = _reshape_syntax(direction, params) + "."
    try:
        r = r_bridge.run_r(action, payload)
    except r_bridge.RNotAvailable:
        return error_result(test_id, "R runtime unavailable — reshaping needs tidyr.")
    except r_bridge.RComputationError as exc:
        return error_result(test_id, "; ".join(exc.errors))
    reshaped = _df_from_r(r)
    if reshaped.shape[1] == 0:
        return error_result(test_id, "The reshape produced no columns.")

    df = df.reset_index(drop=True)
    reshaped = reshaped.reset_index(drop=True)
    if output == "append":
        pasted = reshaped.rename(columns=_unique_columns(
            [str(c) for c in df.columns], [str(c) for c in reshaped.columns]))
        out = pd.concat([df, pasted], axis=1)
        manager.replace_dataframe(dataset_id, out, log=syntax + " (added columns).")
        target, verb = dataset_id, "pasted the reshaped columns to the right"
    elif output == "new":
        name = (params.get("new_dataset_name") or "").strip()
        suffix = "wide" if direction == "wider" else "long"
        target = manager.register_dataframe(reshaped, name or f"{dataset_id}_{suffix}")
        verb = f"created new dataset '{target}'"
    else:
        manager.replace_dataframe(dataset_id, reshaped, log=syntax)
        target, verb = dataset_id, "replaced the dataset"

    meta = manager.meta(target)
    blocks = [
        success(f"Reshaped ({'long → wide' if direction == 'wider' else 'wide → long'}): "
                f"{verb} → {meta['n']:,} rows and {len(meta['variables'])} variables."),
        info("This step is recorded in the preparation history (Undo reverts it)."),
    ]
    head = manager.window(target, limit=8, offset=0)
    if head["total"] and head["rows"]:
        blocks.append(_head_table(head))
    return result(test_id, title, blocks, dataset_id=dataset_id)


def prep_pivot_wider(manager, dataset_id, **params):
    return prep_run_reshape(manager, dataset_id, "prep_pivot_wider",
                            "Restructure: Long → Wide", "wider", params)


def prep_pivot_longer(manager, dataset_id, **params):
    return prep_run_reshape(manager, dataset_id, "prep_pivot_longer",
                            "Restructure: Wide → Long", "longer", params)


def prep_missing_profile(df, dataset_id, columns=None, **_):
    cols = columns or [c for c in df.columns]
    rows = []
    for c in cols:
        if c not in df.columns:
            continue
        n = int(len(df))
        miss = int(df[c].isna().sum())
        rows.append([c, n - miss, miss, miss / n if n else 0.0])
    if not rows:
        return error_result("prep_missing_profile", "No variables to report.")
    total_missing = sum(r[2] for r in rows)
    return result(
        "prep_missing_profile", "Missing Values Report",
        [
            table(
                "Missing Values",
                [
                    {"name": "Variable", "type": "str"},
                    {"name": "N Valid", "type": "float", "format": ".0f"},
                    {"name": "N Missing", "type": "float", "format": ".0f"},
                    {"name": "% Missing", "type": "float", "format": ".1%"},
                ],
                rows,
                footnote="Missing counts per variable.",
            ),
            info(
                f"{total_missing:,} missing value(s) across {len(rows)} variable(s). "
                "Use 'Replace Missing Values' or 'Drop Cases with Missing' to handle them."
            ),
        ],
        dataset_id=dataset_id,
    )


def prep_drop_missing(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_drop_missing",
                            "Drop Cases with Missing", params)


def prep_fill_missing(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_fill_missing",
                            "Replace Missing Values", params)


def prep_missing_indicator(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_missing_indicator",
                            "Create Missing-Value Indicators", params)


def prep_sort(manager, dataset_id, **params):
    return _run_via_builder(manager, dataset_id, "prep_sort", "Sort Cases", params)


def prep_merge(manager, dataset_id, **params):
    right = (params.get("right") or "").strip()
    if not right:
        return error_result("prep_merge", "Provide the dataset id to merge with.")
    try:
        meta = manager.merge(
            dataset_id, right, params.get("how") or "append",
            name=(params.get("name") or "").strip() or None,
            left_on=(params.get("left_on") or "").strip() or None,
            right_on=(params.get("right_on") or "").strip() or None,
        )
    except (KeyError, ValueError) as exc:
        return error_result("prep_merge", str(exc))
    return result(
        "prep_merge", "Merge / Append Datasets",
        [
            success(f"Merged '{dataset_id}' with '{right}' → '{meta['id']}' "
                    f"({meta['n']:,} rows)."),
            info("Switch to the Data page to inspect the merged dataset."),
        ],
        dataset_id=dataset_id,
    )


def prep_split_file(manager, dataset_id, **params):
    group = params.get("group") or []
    if isinstance(group, str):
        group = [group]
    group = [str(g) for g in group if g]
    if group:
        manager.set_state(dataset_id, "split", ",".join(group))
        blocks = [success(f"Split file: analyses now run separately for each group of {', '.join(group)}.")]
    else:
        manager.set_state(dataset_id, "split", "")
        blocks = [success("Split file off: analyses cover all cases.")]
    blocks.append(info("Every analysis of this dataset honours it until it is turned off."))
    return result("prep_split_file", "Split File", blocks,
                  dataset_id=dataset_id)


def prep_select_cases(manager, dataset_id, **params):
    expr = str(params.get("expr") or "").strip()
    if expr:
        try:
            mask = manager.case_mask(dataset_id, expr)
        except ValueError as exc:
            return error_result("prep_select_cases", str(exc))
        manager.set_state(dataset_id, "select", expr)
        blocks = [success(f"Select cases: {sum(mask):,} of {len(mask):,} cases where {expr}. "
                          "The other cases stay in the dataset.")]
    else:
        manager.set_state(dataset_id, "select", "")
        blocks = [success("Select cases off: analyses use all cases.")]
    blocks.append(info("Every analysis of this dataset honours it until it is turned off."))
    return result("prep_select_cases", "Select Cases", blocks, dataset_id=dataset_id)


def prep_weight(manager, dataset_id, **params):
    column = params.get("column")
    if column:
        manager.set_state(dataset_id, "weight", column)
        blocks = [success(f"Weight cases by '{column}': each case counts as many times as its weight "
                          "(frequency weights, which must be whole numbers).")]
    else:
        manager.set_state(dataset_id, "weight", "")
        blocks = [success("Weight off.")]
    blocks.append(info("Every analysis of this dataset honours it until it is turned off."))
    return result("prep_weight", "Weight Cases", blocks,
                  dataset_id=dataset_id)


# ---------------------------------------------------------------------------
# preview support
# ---------------------------------------------------------------------------

PREP_BUILDERS: dict[str, Callable] = {
    "prep_filter": _build_filter,
    "prep_select_vars": _build_select_vars,
    "prep_drop_vars": _build_drop_vars,
    "prep_rename": _build_rename,
    "prep_type_convert": _build_type_convert,
    "prep_compute": _build_compute,
    "prep_recode": _build_recode,
    "prep_bin": _build_bin,
    "prep_standardize": _build_standardize,
    "prep_scale_range": _build_scale_range,
    "prep_math_transform": _build_math_transform,
    "prep_rank": _build_rank,
    "prep_dummy_code": _build_dummy_code,
    "prep_drop_missing": _build_drop_missing,
    "prep_fill_missing": _build_fill_missing,
    "prep_missing_indicator": _build_missing_indicator,
    "prep_sort": _build_sort,
    "prep_aggregate": _build_aggregate,
}


def preview_prep(manager: Any, dataset_id: str, test_id: str, params: dict) -> dict:
    """Dry-run a preparation recipe (same param→ops path as apply)."""
    if test_id not in PREP_BUILDERS:
        return {
            "ok": False,
            "error": ("This step has no preview — it applies to the dataset "
                      "immediately when you run it."),
            "rows_before": None, "rows_after": None,
            "columns_before": None, "columns_after": None,
            "head": None,
        }
    ops, _msg, _syntax = PREP_BUILDERS[test_id](params or {})
    return manager.preview_transform(dataset_id, ops)

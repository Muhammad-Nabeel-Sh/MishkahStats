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


def _groups_syntax(groups, index_name, drop_empty) -> str:
    parts = " ".join(
        f"GROUP {str(g.get('name') or '').strip()} = {' '.join(g.get('columns') or [])}"
        for g in groups)
    return (f"VARSTOCASES {parts} INDEX {index_name}"
            f"{' DROP EMPTY' if drop_empty else ''}")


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

    suffix = "wide" if direction == "wider" else "long"
    label = "long → wide" if direction == "wider" else "wide → long"
    return _finish_reshape(manager, dataset_id, test_id, title, df, reshaped, params,
                           syntax, suffix, label)


def _finish_reshape(manager, dataset_id, test_id, title, df, reshaped, params, syntax,
                    suffix, label, notes=(), extra=None, user_missing=None):
    """Write a reshaped frame back (replace / new / append) and build the result.

    Shared by the tidyr reshape and the several-groups variables-to-cases step.
    ``notes`` are extra info blocks shown after the history note. ``extra`` is
    variable metadata for the reshaped columns and ``user_missing`` the user-missing
    spec to keep; both are given by the groups step, which carries labels over.
    """
    import pandas as pd

    output = str(params.get("output") or "replace").lower()
    df = df.reset_index(drop=True)
    reshaped = reshaped.reset_index(drop=True)
    if output == "append":
        pasted = reshaped.rename(columns=_unique_columns(
            [str(c) for c in df.columns], [str(c) for c in reshaped.columns]))
        out = pd.concat([df, pasted], axis=1)
        # The current columns are kept as they are, definitions included.
        keep = dict(manager.variable_metadata(dataset_id))
        if extra is not None:
            ren = _unique_columns([str(c) for c in df.columns],
                                  [str(c) for c in reshaped.columns])
            keep.update({ren[c]: m for c, m in extra.items() if c in ren})
        manager.replace_dataframe(dataset_id, out, log=syntax + " (added columns).",
                                  extra=keep)
        target, verb = dataset_id, "pasted the reshaped columns to the right"
    elif output == "new":
        name = (params.get("new_dataset_name") or "").strip()
        target = manager.register_dataframe(reshaped, name or f"{dataset_id}_{suffix}",
                                            extra=extra)
        if user_missing:
            manager._write_user_missing(target, user_missing)
        verb = f"created new dataset '{target}'"
    else:
        manager.replace_dataframe(dataset_id, reshaped, log=syntax, extra=extra,
                                  user_missing=user_missing if extra is not None else None)
        target, verb = dataset_id, "replaced the dataset"

    meta = manager.meta(target)
    blocks = [
        success(f"Reshaped ({label}): "
                f"{verb} → {meta['n']:,} rows and {len(meta['variables'])} variables."),
        info("This step is recorded in the preparation history (Undo reverts it)."),
        *notes,
    ]
    head = manager.window(target, limit=8, offset=0)
    if head["total"] and head["rows"]:
        blocks.append(_head_table(head))
    return result(test_id, title, blocks, dataset_id=dataset_id)


def _run_groups_reshape(manager, dataset_id, test_id, title, params):
    """Variables to cases with several groups (pure pandas, see reshape_groups)."""
    from reshape_groups import cases_from_groups

    try:
        df = manager.get_df(dataset_id)
    except ValueError as exc:
        return error_result(test_id, str(exc))
    if df.empty or not len(df.columns):
        return error_result(test_id, "The dataset is empty.")
    groups = params.get("groups") or []
    index_name = (params.get("index_name") or "index").strip() or "index"
    drop_empty = bool(params.get("drop_empty"))
    try:
        reshaped = cases_from_groups(df, groups, index_name=index_name,
                                     drop_empty=drop_empty)
    except ValueError as exc:
        return error_result(test_id, str(exc))

    from reshape_groups import family_description, text_groups, validate_groups

    clean = validate_groups([str(c) for c in df.columns], groups, index_name)
    k = len(clean[0]["columns"])
    cases = len(df)
    dropped = cases * k - len(reshaped)
    syntax = _groups_syntax(clean, index_name, drop_empty) + "."
    text = (f"{cases:,} case(s) in, {len(reshaped):,} row(s) out "
            f"({k} per case).")
    if drop_empty:
        text += f" {dropped:,} row(s) dropped because every group value was missing."
    text += (f" The index column '{index_name}' runs 1..{k} in the order the columns "
             "were listed in each group.")
    notes = [info(text)]
    for g in text_groups(df, clean):
        what = family_description(df, next(c for c in clean if c["name"] == g["name"]))
        notes.append(info(
            f"Group '{g['name']}' mixes {what} values, so it is stacked as text "
            f"(converted: {', '.join(g['columns'])})."))

    extra, user_missing, differed = _carry_metadata(manager, dataset_id, df, clean)
    for what, names in differed.items():
        if names:
            notes.append(info(
                f"The {what} of the columns differed within group(s) "
                f"{', '.join(repr(n) for n in names)}, so those new columns do not "
                f"carry a {what.rstrip('s')} from the source columns."))
    return _finish_reshape(manager, dataset_id, test_id, title, df, reshaped, params,
                           syntax, "long", "wide → long, several groups",
                           notes=notes, extra=extra, user_missing=user_missing)


def _carry_metadata(manager, dataset_id, df, clean):
    """Variable metadata for the output of a several-groups reshape.

    Fixed columns keep their label, measure, value labels and user-missing codes.
    A group column takes the value labels (and measure) its source columns share;
    when they differ nothing is carried and the group is reported.
    """
    meta = manager.variable_metadata(dataset_id)
    um = manager.user_missing(dataset_id)
    grouped = {c for g in clean for c in g["columns"]}
    extra, kept_um = {}, {}
    for c in df.columns:
        c = str(c)
        if c not in grouped:
            if c in meta:
                extra[c] = dict(meta[c])
            if c in um:
                kept_um[c] = um[c]
    differed = {"value labels": [], "measures": []}
    for g in clean:
        src = [meta.get(c) or {} for c in g["columns"]]
        vls = [m.get("value_labels") or None for m in src]
        measures = [m.get("measure") for m in src]
        entry = {}
        if all(v == vls[0] for v in vls):
            if vls[0]:
                entry["value_labels"] = vls[0]
        else:
            differed["value labels"].append(g["name"])
        if len(set(measures)) == 1 and measures[0]:
            entry["measure"] = measures[0]
        elif len(set(measures)) > 1:
            differed["measures"].append(g["name"])
        if entry:
            extra[g["name"]] = entry
    return extra, kept_um, differed


def prep_pivot_wider(manager, dataset_id, **params):
    return prep_run_reshape(manager, dataset_id, "prep_pivot_wider",
                            "Restructure: Long → Wide", "wider", params)


def prep_pivot_longer(manager, dataset_id, **params):
    if params.get("groups"):
        return _run_groups_reshape(manager, dataset_id, "prep_pivot_longer",
                                   "Restructure: Wide → Long", params)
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
    blocks = [success(f"Merged '{dataset_id}' with '{right}' → '{meta['id']}' ({meta['n']:,} rows).")]
    dg = meta.get("merge_diagnostics")
    if dg:
        blocks.append(table("Key diagnostics", [{"name": "Check", "type": "str"}, {"name": "Value", "type": "str"}], [
            ["Relationship", dg["relationship"]],
            [f"Repeated keys in '{dataset_id}'", f"{dg['duplicate_left']:,}"],
            [f"Repeated keys in '{right}'", f"{dg['duplicate_right']:,}"],
            [f"Rows of '{dataset_id}' with no match (dropped)", f"{dg['unmatched_left']:,}"],
            [f"Rows of '{right}' with no match (dropped)", f"{dg['unmatched_right']:,}"],
        ], footnote="An inner join keeps only matched keys. Missing keys never match."))
        if dg["relationship"] == "many-to-many":
            blocks.append(warning("Both datasets repeat some keys, so those rows are multiplied (every pairing is "
                                  "kept). This is rarely intended: check the key, or aggregate one side first."))
    blocks.append(info("Switch to the Data page to inspect the merged dataset."))
    return result("prep_merge", "Merge / Append Datasets", blocks, dataset_id=dataset_id)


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


def _parse_codes(text):
    """"99, -9, 90-99, 90:99, 'NA'" -> [{"lo": .., "hi": ..}] (a single code has lo == hi)."""
    import re

    out = []
    for part in [t.strip() for t in str(text or "").split(",") if t.strip()]:
        m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(?:-|:|to|thru)\s*(-?\d+(?:\.\d+)?)", part, re.IGNORECASE)
        if m:
            lo, hi = float(m.group(1)), float(m.group(2))
            if lo > hi:
                raise ValueError(f"Range {part}: the low end is above the high end.")
            out.append({"lo": lo, "hi": hi})
            continue
        try:
            v = float(part)
            out.append({"lo": v, "hi": v})
        except ValueError:
            out.append({"lo": part.strip("'\""), "hi": part.strip("'\"")})
    if not out:
        raise ValueError("Give the codes that mean missing, e.g. 99, -9 or 90-99.")
    return out


def prep_define_missing(manager, dataset_id, **params):
    """Declare user-missing codes (SPSS MISSING VALUES): the codes are blanked in the
    data, as in SPSS analyses, and the definition is kept so it shows in Variable View
    and is written back on .sav export. Undo restores the codes."""
    import pandas as pd

    test_id = "prep_define_missing"
    cols = params.get("columns") or []
    cols = [cols] if isinstance(cols, str) else list(cols)
    if not cols:
        return error_result(test_id, "Choose the variables the codes apply to.")
    try:
        ranges = _parse_codes(params.get("codes"))
    except ValueError as exc:
        return error_result(test_id, str(exc))
    df = manager.get_df(dataset_id).copy()
    spec = manager.user_missing(dataset_id)
    counts = []
    for c in cols:
        if c not in df.columns:
            return error_result(test_id, f"Column not found: {c}")
        if pd.api.types.is_numeric_dtype(df[c]):
            text = [r["lo"] for r in ranges if isinstance(r["lo"], str)]
            if text:
                return error_result(test_id, (
                    f"'{text[0]}' is not a number, and {c} is numeric. Give single codes "
                    "(99, -9) or a range written 90-99, 90:99 or 90 thru 99."))
        s = df[c]
        hit = pd.Series(False, index=s.index)
        for r in ranges:
            if isinstance(r["lo"], str):
                hit |= s.astype(str) == r["lo"]
            else:
                num = pd.to_numeric(s, errors="coerce")
                hit |= (num >= r["lo"]) & (num <= r["hi"])
        counts.append([c, int(hit.sum())])
        df.loc[hit, c] = None
        spec[c] = ranges
    # Only the user-missing spec changes: every variable keeps its definitions.
    manager.replace_dataframe(dataset_id, df, log="MISSING VALUES "
                              + " ".join(cols) + " (" + ", ".join(
                                  str(r["lo"]) if r["lo"] == r["hi"] else f"{r['lo']} THRU {r['hi']}"
                                  for r in ranges) + ").",
                              extra=manager.variable_metadata(dataset_id))
    manager._store_user_missing(dataset_id, spec)
    blocks = [success(f"User-missing codes declared for {len(cols)} variable(s); matching values are now missing."),
              table("Values set to missing", [{"name": "Variable", "type": "str"}, {"name": "Values", "type": "int"}],
                    counts),
              info("The definition shows in Variable View and is written back when you export to .sav. "
                   "Undo restores the original codes.")]
    return result(test_id, "Define Missing Values", blocks, dataset_id=dataset_id)


def prep_validate_data(manager, dataset_id, **params):
    """SPSS Validate Data: duplicate cases and identifiers, and rules on values.

    Rules, one per variable, separated by semicolons: ``age: 0-120`` (a numeric
    range), ``sex: F, M`` (allowed values), ``id: required``. Nothing is changed."""
    import re

    import pandas as pd

    test_id = "prep_validate_data"
    df = manager.get_df(dataset_id)
    ids = params.get("ids") or []
    ids = [ids] if isinstance(ids, str) else [c for c in ids if c in df.columns]
    rows, details = [], []

    def where(mask) -> str:
        idx = list(mask[mask].index[:10] + 1)
        more = int(mask.sum()) - len(idx)
        return ", ".join(map(str, idx)) + (f" and {more} more" if more > 0 else "")

    dup = df.duplicated(keep=False)
    rows.append(["Duplicate cases (every value equal)", int(df.duplicated().sum()), where(dup) if dup.any() else ""])
    if ids:
        d = df.duplicated(subset=ids, keep=False)
        rows.append([f"Duplicate identifiers ({', '.join(ids)})", int(df.duplicated(subset=ids).sum()),
                     where(d) if d.any() else ""])
        miss = df[ids].isna().any(axis=1)
        rows.append([f"Missing identifier ({', '.join(ids)})", int(miss.sum()), where(miss) if miss.any() else ""])
    for c in df.columns:
        s = df[c]
        if s.notna().sum() == 0:
            details.append([c, "every value is missing"])
        elif s.nunique(dropna=True) == 1:
            details.append([c, "constant (one value)"])
    for part in [t.strip() for t in str(params.get("rules") or "").split(";") if t.strip()]:
        if ":" not in part:
            return error_result(test_id, f"Write each rule as 'variable: rule' (got '{part}').")
        col, rule = [t.strip() for t in part.split(":", 1)]
        if col not in df.columns:
            return error_result(test_id, f"Column not found: {col}")
        s = df[col]
        m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(?:-|to)\s*(-?\d+(?:\.\d+)?)", rule)
        if rule.lower() == "required":
            bad = s.isna()
            label = f"{col}: required"
        elif m:
            lo, hi = float(m.group(1)), float(m.group(2))
            num = pd.to_numeric(s, errors="coerce")
            bad = s.notna() & ((num < lo) | (num > hi) | num.isna())
            label = f"{col}: between {lo:g} and {hi:g}"
        else:
            allowed = {t.strip().strip("'\"") for t in rule.split(",") if t.strip()}
            norm = s.map(lambda v: (f"{v:g}" if isinstance(v, float) else str(v)) if pd.notna(v) else None)
            bad = norm.notna() & ~norm.isin(allowed)
            label = f"{col}: one of {', '.join(sorted(allowed))}"
        rows.append([label, int(bad.sum()), where(bad) if bad.any() else ""])
    problems = sum(r[1] for r in rows)
    blocks = [(warning if problems else success)(
        f"{problems} problem(s) found in {len(df):,} cases." if problems else f"No problems found in {len(df):,} cases."),
        table("Validation", [{"name": "Check", "type": "str"}, {"name": "Cases", "type": "int"},
                             {"name": "Rows (first 10)", "type": "str"}], rows,
              footnote="Row numbers count from 1 in the dataset's order. Nothing was changed.")]
    if details:
        blocks.append(table("Variables to look at", [{"name": "Variable", "type": "str"},
                                                     {"name": "Note", "type": "str"}], details))
    return result(test_id, "Validate Data", blocks, dataset_id=dataset_id)


def prep_multiple_imputation(manager, dataset_id, **params):
    """Impute the selected variables m times (mice) into a new stacked dataset.

    The new dataset has every row m times, numbered by an ``Imputation_`` column,
    with the missing values of the selected variables filled in. Its imputation
    state makes every analysis run once per imputation and pool (``mi_pool``).

    With Select Cases on, only the selected cases are imputed (and the condition is not
    set on the new dataset). Weight Cases and Split File carry over (each split group is
    pooled on its own), as do the variables' definitions, user-missing codes and
    multiple-response sets.
    """
    import pandas as pd

    import case_state
    import mr_sets
    from mi_pool import IMPUTATION_COLUMN

    test_id = "prep_multiple_imputation"
    cols = params.get("variables") or []
    cols = [cols] if isinstance(cols, str) else [str(c) for c in cols]
    df = manager.get_df(dataset_id)
    state = case_state.read(manager, dataset_id)
    total = len(df)
    if state.select:
        try:
            df = df[manager.case_mask(dataset_id, state.select)].reset_index(drop=True)
        except ValueError as exc:
            return error_result(test_id, f"Select Cases: {exc}")
        if df.empty:
            return error_result(test_id, f"Select Cases keeps no cases: {state.select}")
    cols = [c for c in cols if c in df.columns]
    if len(cols) < 2:
        return error_result(test_id, "Select at least two variables: the ones to impute and those that predict them.")
    if IMPUTATION_COLUMN in df.columns:
        return error_result(test_id, f"This dataset is already imputed (it has {IMPUTATION_COLUMN}).")
    m = int(params.get("m") or 5)
    payload = {"columns": cols, "m": m, "maxit": int(params.get("maxit") or 10), "seed": int(params.get("seed") or 1),
               "data": {c: [None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in df[c].tolist()]
                        for c in cols}}
    try:
        r = r_bridge.run_r("dataset_impute", payload)
    except r_bridge.RNotAvailable:
        return error_result(test_id, "R runtime unavailable: multiple imputation needs mice.")
    except r_bridge.RComputationError as exc:
        return error_result(test_id, "; ".join(exc.errors))
    imps = r.get("imputations") or []
    imps = imps if isinstance(imps, list) else [imps]
    copies = []
    for i, filled in enumerate(imps, start=1):
        copy = df.copy()
        for name, values in (filled or {}).items():
            values = values if isinstance(values, list) else [values]
            if pd.api.types.is_numeric_dtype(df[name]):
                copy[name] = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy()
            else:
                copy[name] = pd.Series(values, dtype=object).to_numpy()
        copy.insert(0, IMPUTATION_COLUMN, i)
        copies.append(copy)
    stacked = pd.concat(copies, ignore_index=True)
    name = (params.get("new_dataset_name") or "").strip() or f"{dataset_id}_imputed"
    definitions = manager.variable_metadata(dataset_id)
    definitions[IMPUTATION_COLUMN] = {"label": "Imputation number", "measure": "nominal"}
    target = manager.register_dataframe(stacked, name, extra=definitions)
    user_missing = manager.user_missing(dataset_id)
    if user_missing:
        manager._write_user_missing(target, user_missing)
    mr_sets.copy_to(manager, dataset_id, target)
    manager.set_state(target, "imputation", IMPUTATION_COLUMN)
    kept = []
    if state.weight:
        manager.set_state(target, "weight", state.weight)
        kept.append(f"Weight Cases by {state.weight} is set on '{target}' too, so its analyses count each case by its "
                    "weight; the imputation model itself counted each row once.")
    if state.split:
        manager.set_state(target, "split", ",".join(state.split))
        kept.append(f"Split File by {', '.join(state.split)} carries over to '{target}': its analyses run within each "
                    "group and pool each group over the imputations. The imputation model used all the cases together.")
    variables = r.get("variables") or []
    variables = variables if isinstance(variables, list) else [variables]
    methods = r.get("methods") or []
    methods = methods if isinstance(methods, list) else [methods]
    counts = r.get("n_missing") or []
    counts = counts if isinstance(counts, list) else [counts]
    names = {"pmm": "Predictive mean matching", "logreg": "Logistic regression",
             "polyreg": "Multinomial logistic regression", "polr": "Proportional-odds logistic regression"}
    blocks = [
        success(f"Created '{target}': {len(imps)} imputed copies of '{dataset_id}' ({len(stacked):,} rows), "
                f"numbered by {IMPUTATION_COLUMN}."),
        table("Imputed Variables", [{"name": "Variable", "type": "str"}, {"name": "Missing", "type": "int"},
                                    {"name": "Method", "type": "str"}],
              [[v, int(n), names.get(str(mt), str(mt))] for v, n, mt in zip(variables, counts, methods)],
              footnote=(f"mice, {r.get('m')} imputations, {r.get('maxit')} iterations, seed {r.get('seed')}; "
                        f"each imputed variable is predicted by all the other selected variables "
                        f"({', '.join(cols)}). Include the outcome of later analyses here.")),
        *([info(f"Select Cases is on ({state.select}): only the {len(df):,} of the {total:,} cases that it selects "
                f"were imputed. The condition is not set on '{target}'.")] if state.select else []),
        *[info(note) for note in kept],
        info(f"Every analysis of '{target}' runs once per imputation and is pooled: Rubin's rules where a table "
             "gives an estimate with its standard error, otherwise the median and range over the imputations. "
             "The model builder's own imputation option is the better choice for regression models: it imputes "
             "compatibly with each model."),
    ]
    for note in (r.get("notes") or []):
        blocks.append(info(f"R reported: {note}"))
    return result(test_id, "Multiple Imputation", blocks, dataset_id=dataset_id)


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


def _optional_number(value, kind=int):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return kind(float(value))


def prep_draw_sample(manager, dataset_id, **params):
    """Draw a simple, stratified, systematic or cluster sample into a NEW dataset.

    The sample carries ``sample_prob``, ``sample_weight``, ``sample_population`` and
    the stratum / cluster, ready for Complex Samples. An empty seed draws one and
    reports it, so the draw can be repeated.

    With Select Cases on, the selected cases are the frame. The sample keeps the variables'
    definitions and the multiple-response sets but no case setting: a copied one would be
    applied a second time. Imputed datasets are refused (their rows are copies of cases)."""
    import secrets

    import case_state
    import mr_sets
    import sampling

    test_id = "prep_draw_sample"
    df = manager.get_df(dataset_id)
    state = case_state.read(manager, dataset_id)
    total = len(df)
    if state.select:
        try:
            df = df[manager.case_mask(dataset_id, state.select)]
        except ValueError as exc:
            return error_result(test_id, f"Select Cases: {exc}")
        if df.empty:
            return error_result(test_id, f"Select Cases keeps no cases: {state.select}")
    numbers = state.imputation if state.imputation in df.columns else case_state.IMPUTATION_COLUMN
    if (df[numbers].nunique() > 1) if numbers in df.columns else state.imputation:
        return error_result(test_id, (
            "This dataset holds multiply imputed copies of each case, so its rows are not cases to sample from. "
            "Draw the sample from the original dataset, then impute the sample."))
    method = str(params.get("method") or "simple")
    strata = params.get("strata") or None
    cluster = params.get("cluster") or None
    try:
        seed = _optional_number(params.get("seed"))
        if seed is None:
            seed = secrets.randbelow(2**31)
        sample, s = sampling.draw_sample(
            df, method=method,
            n=_optional_number(params.get("n")),
            fraction=_optional_number(params.get("fraction"), float),
            replace=bool(params.get("replace")),
            strata=strata, allocation=str(params.get("allocation") or "proportional"),
            n_per_stratum=_optional_number(params.get("n_per_stratum")),
            interval=_optional_number(params.get("interval")),
            cluster=cluster, n_clusters=_optional_number(params.get("n_clusters")),
            seed=seed)
    except ValueError as exc:
        return error_result(test_id, str(exc))
    name = (params.get("new_dataset_name") or "").strip() or f"{dataset_id}_sample"
    target = manager.register_dataframe(sample, name, extra=manager.variable_metadata(dataset_id))
    user_missing = manager.user_missing(dataset_id)
    if user_missing:
        manager._write_user_missing(target, user_missing)
    mr_sets.copy_to(manager, dataset_id, target)
    labels = {"simple": "simple random", "stratified": "stratified", "systematic": "systematic",
              "cluster": "cluster"}
    blocks = [success(f"Created '{target}': a {labels[method]} sample of {s['sample_n']:,} of the "
                      f"{s['frame_n']:,} {'selected ' if state.select else ''}cases of '{dataset_id}' "
                      f"(seed {s['seed']}).")]
    if state.select:
        blocks.append(info(f"Select Cases is on ({state.select}): the sample was drawn only from the {len(df):,} of the "
                           f"{total:,} cases that it selects. The condition is not set on '{target}'."))
    rows = [["Cases in the frame", s["frame_n"]], ["Sample size", s["sample_n"]],
            ["Cases excluded (missing stratum or cluster)", s["excluded_missing"]],
            ["Seed", s["seed"]]]
    blocks.append(table("Sample", [{"name": "Quantity", "type": "str"}, {"name": "Value", "type": "int"}], rows,
                        footnote="Draw again with the same seed to repeat this sample exactly."))
    if method in ("stratified", "cluster"):
        what = "Stratum" if method == "stratified" else "Cluster"
        cols = ([{"name": what, "type": "str"}, {"name": "Cases in frame", "type": "int"},
                 {"name": "Cases sampled", "type": "int"}] if method == "stratified"
                else [{"name": what, "type": "str"}, {"name": "Cases", "type": "int"},
                      {"name": "Cases sampled", "type": "int"}])
        blocks.append(table(f"Per {what.lower()}", cols, [[g, int(a), int(b)] for g, a, b in s["per_group"]]))
    if s["excluded_missing"]:
        blocks.append(warning(f"{s['excluded_missing']:,} case(s) with a missing "
                              f"{'stratum' if method == 'stratified' else 'cluster'} value were left out of the frame."))
    unused = ([f"Weight Cases by {state.weight}"] if state.weight else []) + (
        [f"Split File by {', '.join(state.split)}"] if state.split else [])
    if unused:
        blocks.append(warning(
            f"{' and '.join(unused)} {'was' if len(unused) == 1 else 'were'} not used: each row of the dataset is one "
            f"case in the frame, and the sample was drawn from all of them together. Not set on '{target}' either."))
    parts = ["weights `sample_weight`"]
    if method == "stratified":
        parts.append("strata `sample_stratum`")
    if method == "cluster":
        parts.append("clusters `sample_cluster`")
    if params.get("replace"):
        note = ("Drawn with replacement: give no population / finite population correction "
                "(a with-replacement design has none).")
    else:
        parts.append("population `sample_population`")
        note = ""
    blocks.append(info(f"Analyse it with Complex Samples: {', '.join(parts)}." + (f" {note}" if note else "")))
    res = result(test_id, "Draw a Sample", blocks, dataset_id=dataset_id)
    res["_seed"] = s["seed"]
    res["_logged_params"] = {"seed": s["seed"]}  # replaying the logged run redraws this exact sample
    return res

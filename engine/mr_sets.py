"""Multiple-response sets: groups of variables that answer one "choose all that apply" question.

A set is ``{name, label, type: "dichotomy"|"category", variables, counted_value}``.
Sets live in ``dataset_state`` under the key ``mr_sets`` as JSON. A dichotomy set
counts a variable as "chosen" when ``chosen(column, counted_value)`` says so. The counted
value is stored as a number when it was given as one (or typed for numeric columns) and as
text when it was typed for text columns; it is never rewritten when column types change,
because ``chosen`` compares each column by its own type. A
category set has no counted value.

The stored list is only ever changed by an explicit save, a variable rename or
a variable delete. Anything that replaces the table wholesale (undo, reset, a
spreadsheet edit, SQL, a reshape) is handled by ``load``, which returns only what
is valid against the dataset's current columns and leaves the stored definition
alone, so an undo that brings the columns back also brings the set back.

Undo, redo and rollback keep the stored sets with each snapshot (see
``snapshot``/``restore``). They put a snapshot's sets back only when the user has
not saved sets since (``save`` is the only thing that bumps the revision), so
undoing an unrelated edit never removes or reverts a set defined after it.
"""

from __future__ import annotations

import json
import math
import re
import struct
from decimal import Decimal

KEY = "mr_sets"
TYPES = ("dichotomy", "category")


def _kind(dtype: str) -> str:
    """"num", "bool" or "text": how a column's values are compared with a counted value."""
    from datasets import is_numeric_type

    if str(dtype or "").upper().split("(")[0].strip() in ("BOOLEAN", "BOOL"):
        return "bool"
    return "num" if is_numeric_type(dtype) else "text"


def _stored(manager, dataset_id: str) -> list[dict]:
    raw = manager.get_state(dataset_id, KEY)
    try:
        value = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        return []
    if not isinstance(value, list):
        return []
    # A set without a name (a damaged or hand-edited project) cannot be shown, used or
    # repaired, so it is skipped; saving the sets then drops it.
    return [s for s in value if isinstance(s, dict) and isinstance(s.get("name"), str) and s["name"].strip()]


def _write_raw(manager, dataset_id: str, raw: str) -> None:
    """Store the JSON text without writing a line to the syntax log."""
    manager.conn.execute(
        "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, ?, ?) "
        "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
        [dataset_id, KEY, raw],
    )


def _write(manager, dataset_id: str, sets: list[dict]) -> None:
    _write_raw(manager, dataset_id, json.dumps(sets))


def _present(manager, dataset_id: str) -> dict[str, str]:
    """Current column names by lower-cased name."""
    return {c.casefold(): c for c in manager._columns(dataset_id)}


def _dedupe(names) -> list[str]:
    seen, out = set(), []
    for v in names:
        if str(v).casefold() not in seen:
            seen.add(str(v).casefold())
            out.append(v)
    return out


# --- undo / redo / rollback -------------------------------------------------

def snapshot(manager, dataset_id: str) -> tuple:
    """The sets as they are now, with the revision of the user's last explicit save."""
    return (manager._mr_rev.get(dataset_id, 0), manager.get_state(dataset_id, KEY))


def restore(manager, dataset_id: str, snap: tuple) -> None:
    """Put a snapshot's sets back, unless the user has saved sets since it was taken."""
    rev, raw = snap
    if rev == manager._mr_rev.get(dataset_id, 0):
        _write_raw(manager, dataset_id, raw)


# --- reading ----------------------------------------------------------------

def _visible(manager, dataset_id: str) -> list[dict]:
    cols = _present(manager, dataset_id)
    out = []
    for s in _stored(manager, dataset_id):
        names = _dedupe(cols[str(v).casefold()] for v in s.get("variables") or []
                        if str(v).casefold() in cols)
        if len(names) >= 2:
            out.append({**s, "variables": names})
    return out


def load_with_problems(manager, dataset_id: str) -> list[dict]:
    """Every set that is valid against the current columns; one whose counted value no
    longer fits its variables' type carries a ``problem`` text (and is not usable)."""
    manager._validate_id(dataset_id)
    out = []
    for s in _visible(manager, dataset_id):
        if s.get("type") == "dichotomy":
            try:
                s["counted_value"] = _coerce_counted(
                    manager, dataset_id, s["variables"], s.get("counted_value"))
            except ValueError as exc:
                s["problem"] = (f"The counted value {s.get('counted_value')!r} no longer fits "
                                f"the variables ({exc}). Edit the set to fix it.")
        out.append(s)
    return out


def load(manager, dataset_id: str) -> list[dict]:
    """The sets analyses can use: valid against the dataset's current columns.

    A variable that is no longer a column is left out; a set with fewer than two
    variables left, or a counted value that no longer fits the data type, is
    left out. The stored definition is not changed.
    """
    return [s for s in load_with_problems(manager, dataset_id) if "problem" not in s]


# --- which values count as chosen -------------------------------------------

def _as_number(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    try:
        num = float(value.strip() if isinstance(value, str) else value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _as_bool(value) -> bool | None:
    if isinstance(value, bool):
        return value
    num = _as_number(value)
    if num in (0.0, 1.0):
        return bool(num)
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    return None


def chosen(series, counted_value):
    """Which rows of one variable pick the set's counted value: a boolean Series, same index.

    Each column is read by its own type, so converted columns that hold "1", "1.0" or "1.00"
    all work: a numeric column, or a numeric counted value, compares numbers (text values are
    parsed, anything unparseable or blank is not chosen); a boolean column compares true/false;
    text typed as the counted value on a text column must match exactly ("01" is not "1").
    A missing value is never chosen.
    """
    import numpy as np
    import pandas as pd
    from pandas.api import types as pt

    out = np.zeros(len(series), dtype=bool)
    present = series.notna().to_numpy()
    nan_value = isinstance(counted_value, float) and not math.isfinite(counted_value)
    if counted_value is None or nan_value or not present.any():
        return pd.Series(out, index=series.index)
    values = series[present]
    if pt.is_bool_dtype(series):
        want = _as_bool(counted_value)
        if want is not None:
            out[present] = (values.astype(bool) == want).to_numpy()
    elif pt.is_numeric_dtype(series):
        want = _as_number(counted_value)
        if want is not None:
            out[present] = (pd.to_numeric(values, errors="coerce") == want).to_numpy()
    elif isinstance(counted_value, bool):
        text = values.astype(str).str.strip().str.lower()
        out[present] = (text == ("true" if counted_value else "false")).to_numpy()
    elif _as_number(counted_value) is not None and not isinstance(counted_value, str):
        parsed = pd.to_numeric(values.astype(str).str.strip(), errors="coerce")
        out[present] = (parsed == _as_number(counted_value)).to_numpy()
    else:
        out[present] = (values.astype(str) == str(counted_value)).to_numpy()
    return pd.Series(out, index=series.index)


# --- analyses ---------------------------------------------------------------
#
# Both analyses are unweighted and count cases, so a set's rows can add to more than 100% of
# cases. Row order is fixed: a dichotomy set keeps the order of its variables; a category set
# lists its codes in code order (numbers ascending, then text alphabetically).

MAX_BY_VALUES = 100  # different codes in one dimension: more is a measurement, not a category
# A number as a column or a type conversion writes it; "01" and "1E5" are text codes.
_NUMBER_TEXT = re.compile(r"[-+]?(?:0|[1-9]\d*)(?:\.\d+)?(?:e[-+]\d+)?")


def resolve(manager, dataset_id: str, params: dict, spec: dict) -> dict:
    """The analysis's parameters with each set name replaced by the set's definition, plus the
    ``labels`` of the variables involved. Raises ValueError with the set's problem text."""
    roles = spec.get("roles") or []
    out = dict(params)
    used: list[str] = [str(params[r["name"]]) for r in roles
                       if r.get("kind") == "variable" and params.get(r["name"])]
    for role in roles:
        value = params.get(role["name"])
        if role.get("kind") != "mr_set" or not value:
            continue
        if not isinstance(value, dict):
            value = out[role["name"]] = _find(manager, dataset_id, str(value))
        used += [str(v) for v in value.get("variables") or []]
    labels = {}
    for v in manager.meta(dataset_id).get("variables", []):
        if v.get("name") in used:
            labels[v["name"]] = {"label": v.get("label") or v["name"], "values": v.get("value_labels") or {}}
    out["labels"] = labels
    return out


def _find(manager, dataset_id: str, name: str) -> dict:
    key = name.strip().casefold()
    for s in load_with_problems(manager, dataset_id):
        if s["name"].casefold() == key:
            if s.get("problem"):
                raise ValueError(f"Multiple-response set {s['name']}: {s['problem']}")
            return s
    if any(str(s.get("name", "")).casefold() == key for s in _stored(manager, dataset_id)):
        raise ValueError(f"Multiple-response set {name}: fewer than 2 of its variables are still in the "
                         "dataset. Edit the set in Variable View.")
    raise ValueError(f"There is no multiple-response set named {name} in this dataset. Define it in Variable View.")


def _check_set(df, s) -> dict:
    if isinstance(s, str):
        raise ValueError(f"{s} is the name of a multiple-response set; outside the app give its definition "
                         "{'name', 'type', 'variables', 'counted_value'} instead.")
    if not isinstance(s, dict) or s.get("type") not in TYPES or not s.get("variables"):
        raise ValueError("Choose a multiple-response set.")
    for v in s["variables"]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")
    return s


def _set_label(s: dict) -> str:
    return str(s.get("label") or s.get("name") or "set")


def code_key(value) -> tuple | None:
    """What makes two category codes the same: 1, 1.0, "1" and "1.0" are one code, and spaces
    around a text code do not count. Missing values and blank text give None (no response)."""
    import numpy as np
    import pandas as pd

    if value is None or pd.isna(value):
        return None
    if isinstance(value, (bool, np.bool_)):
        return (1, "true" if value else "false")
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if not _NUMBER_TEXT.fullmatch(text):
            return (1, text.lower() if text.lower() in ("true", "false") else text)
        value = int(text) if re.fullmatch(r"[-+]?\d+", text) else float(text)
    elif isinstance(value, np.float32):
        value = float(str(value))  # 0.1 stored in 4 bytes is still the code 0.1
    if isinstance(value, (int, np.integer)):
        return (0, int(value))
    if isinstance(value, (float, np.floating, Decimal)):
        num = float(value)
        return (0, int(num) if math.isfinite(num) and num == int(num) else num)
    return (1, str(value))


def _code_order(key: tuple) -> tuple:
    return (0, key[1], "") if key[0] == 0 else (1, key[1].casefold(), key[1])


def _distinct(names: list[str], ids: list[str], reserved=("Total",)) -> list[str]:
    """Labels that would repeat get their variable name or code added, so rows stay apart."""
    seen: dict[str, int] = {}
    for n in names:
        seen[n] = seen.get(n, 0) + 1
    return [f"{n} ({i})" if seen[n] > 1 or n in reserved else n for n, i in zip(names, ids)]


def _codes(df, variables: list[str], labels: dict, too_many) -> tuple[list[str], "object"]:
    """Row labels and the case-by-code matrix: True where any of the variables holds the code.

    ``too_many(n)`` words the error for more than ``MAX_BY_VALUES`` codes; they are counted before
    the matrix is made. Dates are shown without a time when all of them are at midnight.
    """
    import numpy as np
    import pandas as pd

    dates = [df[v].dropna() for v in variables if pd.api.types.is_datetime64_any_dtype(df[v])]
    days = bool(dates) and all((d == d.dt.normalize()).all() for d in dates)

    def key_of(value):
        key = code_key(value)
        if days and key is not None and key[0] == 1 and key[1].endswith((" 00:00:00", "T00:00:00")):
            return (1, key[1][:-len(" 00:00:00")])
        return key

    columns = []  # per variable: each row's value number, and the code of each value number
    for v in variables:
        numbers, uniques = pd.factorize(df[v])
        columns.append((numbers, [key_of(u) for u in uniques]))
    keys = sorted({k for _, found in columns for k in found if k is not None}, key=_code_order)
    if len(keys) > MAX_BY_VALUES:
        raise ValueError(too_many(len(keys)))
    matrix = np.zeros((len(df), len(keys)), dtype=bool)
    position = {k: j for j, k in enumerate(keys)}
    for numbers, found in columns:
        for i, key in enumerate(found):
            if key is not None:
                matrix[numbers == i, position[key]] = True
    names: dict[tuple, str] = {}
    for v in variables:
        for code, label in ((labels.get(v) or {}).get("values") or {}).items():
            key = key_of(code)
            if key is not None and str(label).strip():
                names.setdefault(key, str(label))
    return _distinct([names.get(k, str(k[1])) for k in keys], [str(k[1]) for k in keys]), matrix


def _none_of(df, many: str, one: str) -> str:
    """"None of the n cases analysed <many>", or "The one case analysed <one>"."""
    return f"The one case analysed {one}" if len(df) == 1 else f"None of the {len(df)} cases analysed {many}"


def _valid(n: int) -> str:
    return f"the {n} valid case{'' if n == 1 else 's'}"


def _part_note(settings) -> str:
    """Says that only part of the dataset was analysed, when case settings are on."""
    if not settings:
        return ""
    return (f" {' and '.join(settings)} {'is' if len(settings) == 1 else 'are'} on, so these are only part "
            "of the dataset's cases.")


def _responses(df, s: dict, labels: dict, settings=()) -> tuple[list[str], "object"]:
    """Row labels and the case-by-response matrix of a set. Raises if nobody responded."""
    import numpy as np

    _check_set(df, s)
    if s["type"] == "category":
        names, matrix = _codes(df, s["variables"], labels, lambda n: (
            f"The multiple-response set {s.get('name')} has {n} different codes; a table can show at most "
            f"{MAX_BY_VALUES}. Check in Variable View that its variables hold category codes, not measurements "
            "or free text."))
        if not matrix.any():
            where = f"in the multiple-response set {s.get('name')}"
            raise ValueError(f"{_none_of(df, 'has a response ' + where, 'has no response ' + where)}: "
                             f"all its variables are blank or missing.{_part_note(settings)}")
        return names, matrix
    matrix = np.column_stack([chosen(df[v], s.get("counted_value")).to_numpy(dtype=bool) for v in s["variables"]])
    if not matrix.any():
        what = (f"the counted value {_shown(s.get('counted_value'))} in any variable of "
                f"the multiple-response set {s.get('name')}")
        raise ValueError(f"{_none_of(df, 'has ' + what, 'does not have ' + what)}.{_part_note(settings)} "
                         + ("If that is not the reason, check" if settings else "Check")
                         + " the set's counted value in Variable View.")
    names = [str((labels.get(v) or {}).get("label") or v) for v in s["variables"]]
    return _distinct(names, list(s["variables"])), matrix


def frequencies(df, mr_set: dict, labels: dict | None = None, settings=()) -> dict:
    """Counts of each response, with % of responses and % of valid cases.

    ``rows`` holds (label, count, % of responses, % of cases). A case is valid when it has at
    least one response; ``n_cases_none`` counts the others. A code counts once per case.
    ``settings`` names the case settings that are on ("Select Cases", "Split File"), for messages.
    """
    names, matrix = _responses(df, mr_set, labels or {}, settings)
    counts = [int(c) for c in matrix.sum(axis=0)]
    valid = int(matrix.any(axis=1).sum())
    total = sum(counts)
    return {"rows": [(n, c, 100 * c / total, 100 * c / valid) for n, c in zip(names, counts)],
            "n_cases_valid": valid, "n_cases_none": len(df) - valid, "n_responses": total}


def crosstab(df, mr_set: dict, by, labels: dict | None = None, settings=()) -> dict:
    """Cases that gave each response, by a variable's values or by another set's responses.

    ``by`` is a column name or another set. ``table`` holds case counts (for two sets: cases
    that chose both). A case is used when it has a response in the set and a value (or a
    response) in ``by``. ``col_bases`` are the cases used in each column and ``row_totals`` the
    cases used in each row; ``reasons`` says why the ``excluded`` cases were left out.
    """
    import numpy as np

    labels = labels or {}
    names, rows = _responses(df, mr_set, labels, settings)
    no_row = f"no response in {_set_label(mr_set)}"
    if isinstance(by, dict):
        col_names, cols = _responses(df, by, labels, settings)
        no_col = f"no response in {_set_label(by)}"
        fixed = by["type"] == "dichotomy"
    else:
        if by not in df.columns:
            raise ValueError(f"Column not found: {by}")
        by_label = str((labels.get(by) or {}).get("label") or by)
        col_names, cols = _codes(df, [by], labels, lambda n: (
            f"{by_label} has {n} different values, too many for the columns of a table. "
            "Choose a categorical variable, or bin it first."))
        no_col, fixed = f"no value in {by_label}", False
    has_row, has_col = rows.any(axis=1), cols.any(axis=1)
    used = has_row & has_col
    if not used.any():
        why = f"{no_row} or {no_col}"
        raise ValueError(f"{_none_of(df, 'can be used: each has ' + why, 'cannot be used: it has ' + why)}."
                         f"{_part_note(settings)}")
    rows, cols = rows[used], cols[used]
    # Codes held only by excluded cases are not listed; a dichotomy set's variables always are.
    if mr_set["type"] == "category":
        keep = rows.any(axis=0)
        names, rows = [n for n, k in zip(names, keep) if k], rows[:, keep]
    if not fixed:
        keep = cols.any(axis=0)
        col_names, cols = [n for n, k in zip(col_names, keep) if k], cols[:, keep]
    both = rows.astype(np.int64).T @ cols.astype(np.int64)
    reasons = [(no_row, int((~has_row & has_col).sum())), (no_col, int((has_row & ~has_col).sum())),
               (f"{no_row} and {no_col}", int((~has_row & ~has_col).sum()))]
    return {"table": [[int(v) for v in r] for r in both], "row_labels": names, "col_labels": col_names,
            "n_cases": int(used.sum()), "excluded": int((~used).sum()), "reasons": reasons,
            "col_bases": [int(v) for v in cols.sum(axis=0)], "row_totals": [int(v) for v in rows.sum(axis=0)]}


def _describe(s: dict) -> str:
    how = (f"counted value {_shown(s.get('counted_value'))}" if s["type"] == "dichotomy"
           else "categories, each code counted once per case")
    return f"{_set_label(s)} = {', '.join(s['variables'])} ({how})"


def _case_table(valid: int, reasons: list[tuple[str, int]]) -> dict:
    from results import table

    total = valid + sum(n for _, n in reasons)
    rows = [["Valid cases", valid]] + [[f"Excluded: {why}", n] for why, n in reasons if n] + [["Total", total]]
    return table("Case Summary", [{"name": "Cases", "type": "str"}, {"name": "N", "type": "int"},
                                  {"name": "%", "type": "float", "format": ".1f"}],
                 [[name, n, 100 * n / total] for name, n in rows])


def mr_frequencies(df, dataset_id, set=None, labels=None, case_settings=(), **_) -> dict:
    """Multiple Response Frequencies."""
    from results import result, step, table

    _check_set(df, set)
    out = frequencies(df, set, labels, case_settings)
    valid, total = out["n_cases_valid"], out["n_responses"]
    none = (f"no variable has the counted value {_shown(set.get('counted_value'))}" if set["type"] == "dichotomy"
            else "all variables blank or missing")
    rows = [list(r) for r in out["rows"]] + [["Total", total, 100.0, 100 * total / valid]]
    blocks = [
        _case_table(valid, [(none, out["n_cases_none"])]),
        table(f"Frequencies: {_set_label(set)}",
              [{"name": "Response", "type": "str"}, {"name": "Count", "type": "int"},
               {"name": "% of Responses", "type": "float", "format": ".1f"},
               {"name": "% of Cases", "type": "float", "format": ".1f"}], rows,
              footnote=f"Unweighted. Percent of cases uses {_valid(valid)} with at least one response. "
                       "A case can give several responses, so it can add to more than 100%. "
                       f"Set: {_describe(set)}."),
    ]
    steps = [step(1, "Percent of responses", r"\% = 100\, n_j / \sum_k n_k"),
             step(2, "Percent of cases", r"\% = 100\, n_j / N_{\text{valid}}")]
    return result("mr_frequencies", f"Multiple Response Frequencies: {_set_label(set)}", blocks,
                  dataset_id=dataset_id, steps=steps)


def mr_crosstabs(df, dataset_id, set=None, by=None, by_set=None, labels=None, case_settings=(), **_) -> dict:
    """Multiple Response Crosstabs: a set by a variable, or by another set."""
    from results import result, step, table

    if bool(by) == bool(by_set):
        raise ValueError("Choose exactly one column dimension: a variable or another multiple-response set"
                         + (", not both." if by else "."))
    _check_set(df, set)
    out = crosstab(df, set, by_set or by, labels, case_settings)
    n, bases = out["n_cases"], out["col_bases"]
    col_label = _set_label(by_set) if by_set else str(((labels or {}).get(by) or {}).get("label") or by)

    def columns(kind: dict) -> list[dict]:
        return [{"name": _set_label(set), "type": "str"}, *({"name": c, **kind} for c in out["col_labels"]),
                {"name": "Total", **kind}]

    base_name = "Valid cases (column base)"
    counts = [[name, *row, t] for name, row, t in zip(out["row_labels"], out["table"], out["row_totals"])]
    pct = [[name, *(100 * v / b if b else "—" for v, b in zip(row, bases)), 100 * t / n]
           for name, row, t in zip(out["row_labels"], out["table"], out["row_totals"])]
    cell = "cases that chose both the row and the column response" if by_set else "cases that gave the row response"
    overlap = (" Cases can be in several columns, so the column bases can add to more than the total."
               if by_set else "")
    sets = "; ".join(_describe(s) for s in (set, by_set) if s)
    title = f"{_set_label(set)} by {col_label}"
    blocks = [
        _case_table(n, out["reasons"]),
        table(f"Counts: {title}", columns({"type": "int"}), counts + [[base_name, *bases, n]],
              footnote=f"Unweighted. Cells are numbers of {cell}. Total is {_valid(n)}.{overlap} "
                       f"Set{'s' if by_set else ''}: {sets}."),
        table(f"Column Percentages: {title}", columns({"type": "float", "format": ".1f"}), pct,
              footnote="Unweighted. Percent of the valid cases within each column. A case can give several "
                       "responses, so a column can add to more than 100%. No significance test is given: the "
                       "ordinary chi-square test is not valid when a case can be in several cells."),
    ]
    steps = [step(1, "Percent within a column", r"\%_{ij} = 100\, n_{ij} / N_j"
                     r" \quad (N_j = \text{valid cases in column } j)")]
    return result("mr_crosstabs", f"Multiple Response Crosstabs: {title}", blocks, dataset_id=dataset_id, steps=steps)


# --- validation and saving --------------------------------------------------

def _shown(value) -> str:
    """The text the dialog shows for a counted value and sends back: JavaScript's String(value),
    which writes some numbers differently from Python (1.0 is "1", 1e-07 is "1e-7")."""
    if isinstance(value, bool):
        return "true" if value else "false"
    num = None if isinstance(value, str) else _as_number(value)
    if num is None:
        return str(value)
    if num == 0:
        return "0"
    dec = Decimal(repr(num)).normalize()
    exponent = dec.adjusted()
    if -7 < exponent < 21:
        return f"{dec:f}"
    return f"{dec.scaleb(-exponent):f}e{exponent:+d}"


def _coerce_counted(manager, dataset_id: str, variables: list[str], value, previous=()):
    """Give the counted value the type of the data it is compared with.

    ``previous`` holds what an edited set counted before (as shown and as stored). The dialog
    sends every value back as text, so text that reads exactly as it was shown means the value
    was not edited, and a number or true/false stays one where text would count differently.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("a dichotomy set needs a counted value")
    if isinstance(value, str):
        kept = next((p for p in previous if isinstance(p, (bool, int, float))
                     and _shown(p) == value.strip()), value)
    else:
        kept = value
    kinds = {_kind(manager._col_type(dataset_id, v)) for v in variables}
    if kinds == {"num"}:
        if isinstance(value, bool):
            return int(value)
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"the counted value {value!r} is not a number, but the variables are numeric")
        if not math.isfinite(num):
            raise ValueError("the counted value must be a finite number")
        return int(num) if num == int(num) else num
    if kinds == {"bool"}:
        if isinstance(value, (bool, int, float)) and value in (0, 1):
            return bool(value)
        text = str(value).strip().lower()
        if text in ("true", "1"):
            return True
        if text in ("false", "0"):
            return False
        raise ValueError("the counted value must be true or false for yes/no columns")
    if kinds == {"text"}:
        # Text typed for text columns is kept as typed. A number stays a number: the columns
        # may hold "1", "1.0" or "1.00", and `chosen` compares those by value, so nothing is
        # guessed here.
        value = kept
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, (int, float)):
            if not math.isfinite(value):
                raise ValueError("the counted value must be a finite number")
            return int(value) if value == int(value) else value
        return str(value)
    return kept  # a mix of column types: `chosen` reads each column by its own type


def _validate(manager, dataset_id: str, sets: list[dict], previous: tuple = ()) -> list[dict]:
    cols = _present(manager, dataset_id)
    seen: set[str] = set()
    clean = []
    for s in sets:
        name = str(s.get("name") or "").strip()
        if not name:
            raise ValueError("every set needs a name")
        if name.casefold() in seen:
            raise ValueError(f"set name used twice: {name}")
        seen.add(name.casefold())
        kind = s.get("type")
        if kind not in TYPES:
            raise ValueError(f"{name}: type must be 'dichotomy' or 'category'")
        names = []
        for v in s.get("variables") or []:
            actual = cols.get(str(v).casefold())
            if actual is None:
                raise ValueError(f"{name}: variable not found: {v}")
            if actual in names:
                raise ValueError(f"{name}: variable listed twice: {actual}")
            names.append(actual)
        if len(names) < 2:
            raise ValueError(f"{name}: a set needs at least 2 variables")
        counted = None
        if kind == "dichotomy":
            try:
                counted = _coerce_counted(manager, dataset_id, names, s.get("counted_value"),
                                          previous=previous)
            except ValueError as exc:
                raise ValueError(f"{name}: {exc}")
        clean.append({"name": name, "label": str(s.get("label") or "").strip() or name,
                      "type": kind, "variables": names, "counted_value": counted})
    return clean


def _merge_members(old: list[str], new: list[str], cols: dict[str, str]) -> list[str]:
    """The new visible members, plus the stored members that are not columns right now."""
    old_visible = {str(v).casefold() for v in old if str(v).casefold() in cols}
    if old_visible == {v.casefold() for v in new}:
        return _dedupe(cols.get(str(v).casefold(), v) for v in old)  # unchanged: keep the order
    hidden = [v for v in old if str(v).casefold() not in cols]
    return _dedupe([*new, *hidden])


def _unchanged(sent: dict, old: dict, shown: dict | None, cols: dict[str, str]) -> bool:
    """True when the sent set is the stored one as the dialog showed it (nothing edited)."""
    if sent.get("type") != old.get("type"):
        return False
    visible = {str(v).casefold() for v in old.get("variables") or [] if str(v).casefold() in cols}
    if {str(v).casefold() for v in sent.get("variables") or []} != visible:
        return False
    if sent.get("type") != "dichotomy":
        return True
    given = _shown(sent.get("counted_value")).strip()
    return given in {_shown(s.get("counted_value")) for s in (old, shown) if s is not None}


def save(manager, dataset_id: str, sets: list[dict]) -> list[dict]:
    """Replace the dataset's visible sets. Raises ValueError naming the first problem.

    A set sent back exactly as it was shown passes through untouched, even with a problem
    (so one broken set never blocks repairing or removing another); a new or edited set is
    checked strictly. Nothing hidden is lost: a stored set that is not visible right now
    (fewer than 2 of its variables are columns) is kept unless the new list has a set of that
    name, and a set that is kept also keeps its stored members that are not columns right now.
    ``original_name`` says which stored set a renamed one came from. Only a set the user could
    see and left out of the list is removed.
    """
    manager._validate_id(dataset_id)
    stored = _stored(manager, dataset_id)
    old_by = {str(s.get("name", "")).casefold(): s for s in stored}
    cols = _present(manager, dataset_id)
    shown_by = {s["name"].casefold(): s for s in load_with_problems(manager, dataset_id)}
    visible = set(shown_by)
    merged, names, origins = [], set(), set()
    for s in sets:
        name = str(s.get("name") or "").strip()
        if not name:
            raise ValueError("every set needs a name")
        if name.casefold() in names:
            raise ValueError(f"set name used twice: {name}")
        names.add(name.casefold())
        origin = str(s.get("original_name") or name).strip().casefold()
        old = old_by.get(origin) if origin in visible else None
        if old is not None:
            origins.add(origin)
        if old is not None and _unchanged(s, old, shown_by.get(origin), cols):
            merged.append({**old, "name": name,
                           "label": str(s.get("label") or "").strip() or name})
            continue
        before = [p.get("counted_value") for p in (shown_by.get(origin), old) if p] if old else []
        clean = _validate(manager, dataset_id, [s], previous=tuple(before))[0]
        if old is not None:
            clean["variables"] = _merge_members(old.get("variables") or [], clean["variables"], cols)
        merged.append(clean)
    for old in stored:
        key = str(old.get("name", "")).casefold()
        if key not in names and key not in visible and key not in origins:
            merged.append(old)  # hidden entirely: not the user's to remove here
    _write(manager, dataset_id, merged)
    manager._mr_rev[dataset_id] = manager._mr_rev.get(dataset_id, 0) + 1
    return load_with_problems(manager, dataset_id)


# --- following renames and deletes -----------------------------------------

def on_rename(manager, dataset_id: str, old: str, new: str) -> None:
    """A variable was renamed: follow it in every set (a stale member of that name goes)."""
    stored = _stored(manager, dataset_id)
    changed = False
    for s in stored:
        out = []
        for v in s.get("variables") or []:
            if str(v).casefold() == old.casefold():
                out.append(new)
            elif str(v).casefold() == new.casefold():
                pass  # a hidden member that held the new name before
            else:
                out.append(v)
        out = _dedupe(out)
        if out != (s.get("variables") or []):
            s["variables"] = out
            changed = True
    if changed:
        _write(manager, dataset_id, stored)


def on_delete(manager, dataset_id: str, name: str) -> None:
    """A variable was deleted: drop it from every set, and drop a set left with under 2."""
    stored = _stored(manager, dataset_id)
    out, changed = [], False
    for s in stored:
        vs = [v for v in s.get("variables") or [] if str(v).casefold() != name.casefold()]
        if len(vs) != len(s.get("variables") or []):
            changed = True
        if len(vs) >= 2:
            out.append({**s, "variables": vs})
    if changed:
        _write(manager, dataset_id, out)


def copy_to(manager, source_id: str, target_id: str) -> None:
    """A copy of a dataset keeps its sets."""
    stored = _stored(manager, source_id)
    if stored:
        _write(manager, target_id, stored)


# --- .sav import ------------------------------------------------------------

def _parse_mr(data: bytes, encoding: str) -> dict[str, str | None]:
    """Counted values from the file's own record: ``$name=D<len> <value> <labellen> <label> vars\\n``
    (``C`` sets have no value). Raises ValueError if the record is not in that shape."""
    out: dict[str, str | None] = {}
    pos, n = 0, len(data)

    def number(p: int) -> tuple[int, int]:
        q = data.index(b" ", p)
        return int(data[p:q]), q + 1

    while pos < n:
        while pos < n and data[pos:pos + 1] in (b"\n", b"\r", b" ", b"\x00"):
            pos += 1
        if pos >= n:
            break
        if data[pos:pos + 1] != b"$":
            raise ValueError("bad set record")
        eq = data.index(b"=", pos)
        name = data[pos + 1:eq].decode(encoding)
        typ = data[eq + 1:eq + 2]
        pos = eq + 2
        counted = None
        if typ == b"D":
            length = int(re.match(rb"\d+", data[pos:pos + 12]).group())
            pos = data.index(b" ", pos) + 1
            counted = data[pos:pos + length].decode(encoding).rstrip()
            pos += length
        elif typ != b"C":
            raise ValueError("bad set type")
        if data[pos:pos + 1] != b" ":
            raise ValueError("bad set record")
        label_len, pos = number(pos + 1)
        pos += label_len
        end = data.find(b"\n", pos)
        pos = n if end < 0 else end + 1
        out[name.casefold()] = counted
    return out


def read_records(raw: bytes) -> dict | None:
    """What the .sav file's own extension records say that pyreadstat does not give right:
    ``{"counted": {set name: counted value as text}, "extended": [names]}``, or None if the
    dictionary cannot be read reliably (then a text set's counted value is not trusted)."""
    try:
        return _read_records(raw)
    except (struct.error, ValueError, IndexError, AttributeError, LookupError):
        return None


def _read_records(raw: bytes) -> dict | None:
    if raw[:4] not in (b"$FL2", b"$FL3"):
        return None
    end = "<"
    if struct.unpack("<i", raw[64:68])[0] not in (2, 3):
        end = ">"
        if struct.unpack(">i", raw[64:68])[0] not in (2, 3):
            return None
    pos = 176
    mr = ext = b""
    encoding = None
    while True:
        (rec,) = struct.unpack(end + "i", raw[pos:pos + 4])
        pos += 4
        if rec == 2:
            _t, has_label, n_missing, _p, _w = struct.unpack(end + "5i", raw[pos:pos + 20])
            pos += 28
            if has_label:
                (ln,) = struct.unpack(end + "i", raw[pos:pos + 4])
                pos += 4 + (ln + 3) // 4 * 4
            pos += abs(n_missing) * 8
        elif rec == 3:
            (cnt,) = struct.unpack(end + "i", raw[pos:pos + 4])
            pos += 4
            for _ in range(cnt):
                pos += 8 + (raw[pos + 8] + 8) // 8 * 8
        elif rec == 4:
            (cnt,) = struct.unpack(end + "i", raw[pos:pos + 4])
            pos += 4 + 4 * cnt
        elif rec == 6:
            (cnt,) = struct.unpack(end + "i", raw[pos:pos + 4])
            pos += 4 + 80 * cnt
        elif rec == 7:
            sub, size, cnt = struct.unpack(end + "3i", raw[pos:pos + 12])
            pos += 12
            data = raw[pos:pos + size * cnt]
            pos += size * cnt
            if sub == 7:
                mr += data
            elif sub == 19:
                ext += data
            elif sub == 20:
                encoding = data.decode("ascii", "replace").strip()
        elif rec == 999:
            break
        else:
            return None
    if encoding:
        import codecs
        try:
            codecs.lookup(encoding)
        except LookupError:
            encoding = None
    counted = _parse_mr(mr, encoding or "utf-8") if mr else {}
    extended = re.findall(r"\$([^=\s]+)=E", ext.decode("latin-1"))
    return {"counted": counted, "extended": extended}


def from_sav(mr_meta: dict, columns: list[str] | None = None,
             records: dict | None = None) -> tuple[list[dict], list[str]]:
    """Sets from pyreadstat's ``meta.mr_sets``, and a note for each one skipped or reduced.

    ``columns`` are the names stored in the dataset: SPSS names are matched to
    them ignoring case, and a variable that did not make it into the dataset
    is left out (and noted). ``records`` (``read_records``) supplies the real
    counted value and the extended sets pyreadstat does not return; a set whose
    value only pyreadstat gave is marked ``_guess`` for ``store_imported``.
    """
    cols = {c.casefold(): c for c in columns} if columns is not None else None
    sets, notes, used = [], [], set()
    for name in (records or {}).get("extended", []):
        notes.append(f"Multiple-response set {name} skipped: extended multiple-response sets are not supported.")
    for set_name, info in (mr_meta or {}).items():
        name = str(set_name).lstrip("$")
        kind = {"D": "dichotomy", "C": "category"}.get(str(info.get("type")))
        if kind is None:
            notes.append(f"Multiple-response set {name} skipped: unsupported set type {info.get('type')!r}.")
            continue
        variables, lost = [], []
        for v in info.get("variable_list") or []:
            actual = cols.get(str(v).casefold()) if cols is not None else str(v)
            (variables if actual else lost).append(actual or str(v))
        if lost:
            notes.append(f"Multiple-response set {name}: left out variables not in the data: {', '.join(lost)}.")
        if len(variables) < 2:
            notes.append(f"Multiple-response set {name} skipped: fewer than 2 of its variables are in the data.")
            continue
        counted, guess = None, False
        if kind == "dichotomy":
            from_file = ((records or {}).get("counted") or {}).get(name.casefold())
            if from_file not in (None, ""):
                counted = from_file
            else:
                counted, guess = info.get("counted_value"), True
            if counted is None or counted == "":
                notes.append(f"Multiple-response set {name} skipped: it has no counted value.")
                continue
        if name.casefold() in used:
            notes.append(f"Multiple-response set {name} skipped: its name is used by another set.")
            continue
        used.add(name.casefold())
        entry = {"name": name, "label": str(info.get("label") or "").strip() or name,
                 "type": kind, "variables": variables, "counted_value": counted}
        if guess:
            entry["_guess"] = True
        sets.append(entry)
    return sets, notes


def store_imported(manager, dataset_id: str, sets: list[dict], notes: list[str]) -> list[str]:
    """Store imported sets, one by one, so a bad one is noted and the rest still import."""
    good = []
    for s in sets:
        s = dict(s)
        guess = s.pop("_guess", False)
        try:
            if guess and any(_kind(manager._col_type(dataset_id, v)) != "num"
                             for v in s["variables"]):
                raise ValueError("its counted value could not be read from the file reliably")
            good.extend(_validate(manager, dataset_id, [s]))
        except ValueError as exc:
            notes.append(f"Multiple-response set {s['name']} skipped: {exc}")
    if good:
        _write(manager, dataset_id, good)
    return notes

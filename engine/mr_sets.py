"""Multiple-response sets: groups of variables that answer one "choose all that apply" question.

A set is ``{name, label, type: "dichotomy"|"category", variables, counted_value}``.
Sets live in ``dataset_state`` under the key ``mr_sets`` as JSON. A dichotomy set
counts a variable as "chosen" when it equals ``counted_value`` (a number when the
columns are numeric, text otherwise, so it compares directly with the data); a
category set has no counted value.

The stored list is only ever changed by an explicit save, a variable rename or
a variable delete. Anything that replaces the table wholesale (undo, reset, a
spreadsheet edit, SQL, a reshape) is handled by ``load``, which returns only what
is valid against the dataset's current columns and leaves the stored definition
alone, so an undo that brings the columns back also brings the set back.
"""

from __future__ import annotations

import json

KEY = "mr_sets"
TYPES = ("dichotomy", "category")
_NUMERIC = {
    "BIGINT", "HUGEINT", "INTEGER", "SMALLINT", "TINYINT", "UTINYINT", "UINTEGER",
    "UBIGINT", "USMALLINT", "DOUBLE", "FLOAT", "REAL", "DECIMAL",
}


def _stored(manager, dataset_id: str) -> list[dict]:
    raw = manager.get_state(dataset_id, KEY)
    try:
        value = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        return []
    return [s for s in value if isinstance(s, dict)] if isinstance(value, list) else []


def _write(manager, dataset_id: str, sets: list[dict]) -> None:
    """Store the list without writing a line to the syntax log."""
    manager.conn.execute(
        "INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, ?, ?) "
        "ON CONFLICT (dataset_id, key) DO UPDATE SET value = excluded.value",
        [dataset_id, KEY, json.dumps(sets)],
    )


def _present(manager, dataset_id: str) -> dict[str, str]:
    """Current column names by lower-cased name."""
    return {c.casefold(): c for c in manager._columns(dataset_id)}


def load(manager, dataset_id: str) -> list[dict]:
    """The sets that are valid against the dataset's current columns.

    A variable that is no longer a column is left out; a set with fewer than two
    variables left is left out. The stored definition is not changed.
    """
    manager._validate_id(dataset_id)
    cols = _present(manager, dataset_id)
    out = []
    for s in _stored(manager, dataset_id):
        names = [cols[str(v).casefold()] for v in s.get("variables") or []
                 if str(v).casefold() in cols]
        if len(names) >= 2:
            out.append({**s, "variables": names})
    return out


def _coerce_counted(manager, dataset_id: str, variables: list[str], value):
    """Give the counted value the type of the data it is compared with."""
    if isinstance(value, bool) or value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("a dichotomy set needs a counted value")
    kinds = {manager._col_type(dataset_id, v) in _NUMERIC for v in variables}
    if kinds == {True}:
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"the counted value {value!r} is not a number, but the variables are numeric"
            )
        return int(num) if num == int(num) else num
    if kinds == {False}:
        if isinstance(value, float) and value == int(value):
            value = int(value)
        return str(value)
    return value  # numeric and text columns mixed: keep what was given


def _validate(manager, dataset_id: str, sets: list[dict]) -> list[dict]:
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
                counted = _coerce_counted(manager, dataset_id, names, s.get("counted_value"))
            except ValueError as exc:
                raise ValueError(f"{name}: {exc}")
        clean.append({"name": name, "label": str(s.get("label") or "").strip() or name,
                      "type": kind, "variables": names, "counted_value": counted})
    return clean


def save(manager, dataset_id: str, sets: list[dict]) -> list[dict]:
    """Replace the dataset's sets. Raises ValueError naming the first problem."""
    manager._validate_id(dataset_id)
    clean = _validate(manager, dataset_id, sets)
    _write(manager, dataset_id, clean)
    return clean


def on_rename(manager, dataset_id: str, old: str, new: str) -> None:
    """A variable was renamed: follow it in every set."""
    stored = _stored(manager, dataset_id)
    changed = False
    for s in stored:
        vs = s.get("variables") or []
        for i, v in enumerate(vs):
            if str(v).casefold() == old.casefold():
                vs[i] = new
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


def from_sav(mr_meta: dict, columns: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """Sets from pyreadstat's ``meta.mr_sets``, and a note for each one skipped or reduced.

    ``columns`` are the names stored in the dataset: SPSS names are matched to
    them ignoring case, and a variable that did not make it into the dataset
    is left out (and noted).
    """
    cols = {c.casefold(): c for c in columns} if columns is not None else None
    sets, notes, used = [], [], set()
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
        counted = None
        if kind == "dichotomy":
            counted = info.get("counted_value")
            if counted is None or counted == "":
                notes.append(f"Multiple-response set {name} skipped: it has no counted value.")
                continue
            if isinstance(counted, float) and counted == int(counted):
                counted = int(counted)
        if name.casefold() in used:
            notes.append(f"Multiple-response set {name} skipped: its name is used by another set.")
            continue
        used.add(name.casefold())
        sets.append({"name": name, "label": str(info.get("label") or "").strip() or name,
                     "type": kind, "variables": variables, "counted_value": counted})
    return sets, notes


def store_imported(manager, dataset_id: str, sets: list[dict], notes: list[str]) -> list[str]:
    """Store imported sets, one by one, so a bad one is noted and the rest still import."""
    good = []
    for s in sets:
        try:
            good.extend(_validate(manager, dataset_id, [s]))
        except ValueError as exc:
            notes.append(f"Multiple-response set {s['name']} skipped: {exc}")
    if good:
        _write(manager, dataset_id, good)
    return notes

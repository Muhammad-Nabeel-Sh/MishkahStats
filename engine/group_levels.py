"""The two groups a two-group analysis compares.

A group the user named must be among the levels of the data analysed (after missing values,
Select Cases and Split File); otherwise the analysis stops and says so, rather than compare
another group. When no group is named, the first two levels are used, as before.
"""

from __future__ import annotations

import datetime as _dt
import numbers
from typing import Any, Iterable

MESSAGE = ("{which} '{name}' is not among the levels of '{group}' in the data analysed "
           "(levels present: {levels}). It may have been renamed or recoded, or its cases set to "
           "missing or left out by Select Cases or Split File. Choose a level that is present.")


def pick_named(value: Any) -> bool:
    """Whether a group parameter names a level (not empty or missing)."""
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return not (isinstance(value, float) and value != value)


def _is_number(v: Any) -> bool:
    return isinstance(v, numbers.Number) and not isinstance(v, bool)


def _is_date(v: Any) -> bool:
    return isinstance(v, (_dt.date, _dt.datetime)) or type(v).__name__ in ("Timestamp", "datetime64")


def _matches(level: Any, name: Any) -> bool:
    """Whether a level is the one named.

    Equal values match. A number also matches its text (1, 1.0, "1", "1.0"), and a date its
    text ("2020-01-01" names 2020-01-01 00:00:00), because the level picker sends JSON. Text
    is compared only as written: "1" does not name "01" or "1.0" in a text column.
    """
    try:
        if level == name and type(level == name) is bool:
            return True
    except Exception:
        pass
    if _is_number(level) or _is_number(name):
        try:
            return float(level) == float(name)
        except (TypeError, ValueError):
            return False
    if _is_date(level) or _is_date(name):
        import pandas as pd
        try:
            return pd.Timestamp(level) == pd.Timestamp(name)
        except (TypeError, ValueError):
            return False
    return False


def _shown(levels: list) -> str:
    text = ", ".join(str(v) for v in levels[:20])
    return text + (f" and {len(levels) - 20} more" if len(levels) > 20 else "") if levels else "none"


def _find(levels: list, group: str, name: Any, which: str) -> int:
    for i, level in enumerate(levels):
        if _matches(level, name):
            return i
    raise ValueError(MESSAGE.format(which=which, name=name, group=group, levels=_shown(levels)))


def pick_two_levels(levels: Iterable, group: str, group1: Any = None, group2: Any = None):
    """Return (level 1, level 2), each one of ``levels`` (in its own type), or None when there is none.

    Raises ValueError when a named group is not among ``levels``, or both name the same level.
    When only one is named, the other is the first remaining level. Callers keep their own check
    for fewer than two levels.
    """
    levels = list(levels)
    i1 = _find(levels, group, group1, "Group 1") if pick_named(group1) else None
    i2 = _find(levels, group, group2, "Group 2") if pick_named(group2) else None
    if i1 is not None and i1 == i2:
        raise ValueError(f"Group 1 and Group 2 are both '{levels[i1]}': choose two different levels of '{group}'.")
    if i1 is None:
        i1 = next((i for i in range(len(levels)) if i != i2), None)
    if i2 is None:
        i2 = next((i for i in range(len(levels)) if i != i1), None)
    return (levels[i1] if i1 is not None else None), (levels[i2] if i2 is not None else None)

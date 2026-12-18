"""The two groups a two-group analysis compares.

A group the user named must be among the levels of the data analysed (after missing values,
Select Cases and Split File); otherwise the analysis stops and says so, rather than compare
another group. When no group is named, the first two levels are used, as before.
"""

from __future__ import annotations

from typing import Any, Iterable


def _key(value: Any) -> str:
    """A level as text, with numbers normalised so 1, 1.0 and "1" are the same level."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if f != f:
        return "nan"
    return str(int(f)) if f.is_integer() else repr(f)


def pick_named(value: Any) -> bool:
    """Whether a group parameter names a level (not empty or missing)."""
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return not (isinstance(value, float) and value != value)


def _shown(levels: list) -> str:
    text = ", ".join(str(v) for v in levels[:20])
    return text + (f" and {len(levels) - 20} more" if len(levels) > 20 else "") if levels else "none"


def _find(levels: list, group: str, name: Any, which: str):
    for level in levels:
        if type(level) is type(name) and level == name:
            return level
    key = _key(name)
    for level in levels:
        if _key(level) == key:
            return level
    raise ValueError(
        f"{which} '{name}' is not among the levels of '{group}' in the data analysed "
        f"(levels present: {_shown(levels)}). It may have been renamed or recoded, or its cases set to "
        "missing or left out by Select Cases or Split File. Choose a level that is present.")


def pick_two_levels(levels: Iterable, group: str, group1: Any = None, group2: Any = None):
    """Return (level 1, level 2), each one of ``levels`` (in its own type), or None when there is none.

    Raises ValueError when a named group is not among ``levels``, or both name the same level.
    Callers keep their own check for fewer than two levels.
    """
    levels = list(levels)
    g1 = _find(levels, group, group1, "Group 1") if pick_named(group1) else None
    g2 = _find(levels, group, group2, "Group 2") if pick_named(group2) else None
    if g1 is not None and g2 is not None and _key(g1) == _key(g2):
        raise ValueError(f"Group 1 and Group 2 are both '{g1}': choose two different levels of '{group}'.")
    if g1 is None:
        g1 = next((v for v in levels if g2 is None or _key(v) != _key(g2)), None)
    if g2 is None:
        g2 = next((v for v in levels if g1 is None or _key(v) != _key(g1)), None)
    return g1, g2

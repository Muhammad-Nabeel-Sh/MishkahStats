"""Taguchi orthogonal arrays (Taguchi 1987; Phadke 1989, Quality Engineering Using
Robust Design, Appendix C).

Two-level arrays L4, L8 and L16 are the saturated 2^(k-p) fractions (every
interaction column of a full factorial in 2, 3 or 4 base factors), L12 is the
12-run Plackett–Burman design, and the three-level arrays L9 and L27 are built
over GF(3): each column is a linear combination of the base columns, one per
direction (first nonzero coefficient 1). Levels are coded -1/+1 or -1/0/+1;
Taguchi's 1/2/3 numbering is level + 2 (three levels) or (level + 3) / 2 (two).
"""

from __future__ import annotations

import itertools

import numpy as np


def _two_level(base: int) -> np.ndarray:
    runs = np.array(list(itertools.product([0, 1], repeat=base)))
    cols = []
    for r in range(1, base + 1):
        for combo in itertools.combinations(range(base), r):
            cols.append(runs[:, combo].sum(axis=1) % 2)
    # Taguchi's column order: base factors first in Yates order.
    order = sorted(range(len(cols)), key=lambda j: _yates_key(j, base))
    m = np.column_stack([cols[j] for j in order])
    return np.where(m == 0, -1, 1)


def _yates_key(j: int, base: int) -> int:
    combos = [c for r in range(1, base + 1) for c in itertools.combinations(range(base), r)]
    return sum(1 << (base - 1 - i) for i in combos[j])


def _three_level(base: int) -> np.ndarray:
    runs = np.array(list(itertools.product([0, 1, 2], repeat=base)))
    dirs = [v for v in itertools.product([0, 1, 2], repeat=base)
            if any(v) and v[next(i for i, x in enumerate(v) if x)] == 1]
    dirs.sort(key=lambda v: (sum(1 for x in v if x), v[::-1]))
    m = np.column_stack([(runs @ np.array(v)) % 3 for v in dirs])
    return m - 1


def _pb12() -> np.ndarray:
    gen = [1, 1, -1, 1, 1, 1, -1, -1, -1, 1, -1]
    rows = [np.roll(gen, i) for i in range(11)] + [np.full(11, -1)]
    return np.array(rows)


ARRAYS = {
    "L4": (lambda: _two_level(2), 2, 3),
    "L8": (lambda: _two_level(3), 2, 7),
    "L12": (_pb12, 2, 11),
    "L16": (lambda: _two_level(4), 2, 15),
    "L9": (lambda: _three_level(2), 3, 4),
    "L27": (lambda: _three_level(3), 3, 13),
}


def array(name: str) -> np.ndarray:
    if name not in ARRAYS:
        raise ValueError(f"Unknown orthogonal array {name!r}; available: {', '.join(ARRAYS)}.")
    return ARRAYS[name][0]()


def smallest(k: int, levels: int) -> str:
    """The smallest array with at least k columns of the given number of levels."""
    fits = [(array(n).shape[0], n) for n, (_, lv, cols) in ARRAYS.items() if lv == levels and cols >= k]
    if not fits:
        top = max(c for _, lv, c in ARRAYS.values() if lv == levels)
        raise ValueError(f"The built-in {levels}-level arrays take up to {top} factors.")
    return min(fits)[1]


def is_orthogonal(m: np.ndarray) -> bool:
    """Every pair of columns has every level combination equally often."""
    for a, b in itertools.combinations(range(m.shape[1]), 2):
        pairs = list(zip(m[:, a], m[:, b]))
        counts = {p: pairs.count(p) for p in set(pairs)}
        la, lb = len(set(m[:, a])), len(set(m[:, b]))
        if len(counts) != la * lb or len(set(counts.values())) != 1:
            return False
    return True


def sn_ratio(y: np.ndarray, kind: str) -> float:
    """Taguchi's signal-to-noise ratio (dB) of one run's replicates."""
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    if not len(y):
        return float("nan")
    if kind == "larger":
        if np.any(y == 0):
            return float("nan")
        return float(-10 * np.log10(np.mean(1 / y ** 2)))
    if kind == "smaller":
        return float(-10 * np.log10(np.mean(y ** 2)))
    if len(y) < 2:
        return float("nan")
    s2 = float(np.var(y, ddof=1))
    if s2 == 0:
        return float("inf")
    return float(10 * np.log10(np.mean(y) ** 2 / s2))

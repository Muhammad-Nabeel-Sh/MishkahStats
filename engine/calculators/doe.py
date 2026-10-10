"""Design of Experiments (DOE) — design generation (Phase Q3).

Pure-Python generator (numpy/itertools) for common experimental designs:
full factorial, fractional factorial 2^(k-p), Plackett-Burman, Box-Behnken,
and central composite (CCD). Surfaced through the generic calculator endpoints
(``/api/calculators/doe``) and the frontend Design of Experiments page.

Returns a run sheet (a table block) plus a design summary; the page can export
the run sheet to CSV or create a dataset from it.
"""

from __future__ import annotations

import itertools
from typing import Any

import numpy as np

from results import info, result, table, warning

# Defining relations for 2^(k-p) fractional factorials: (k, p) -> (resolution,
# generator strings over the base factors A, B, C, ...).
_FRACTIONS: dict[tuple[int, int], tuple[str, list[str]]] = {
    (3, 1): ("IV", ["ABC"]),
    (4, 1): ("IV", ["ABC"]),
    (5, 1): ("V", ["ABCD"]),
    (5, 2): ("III", ["AB", "AC"]),
    (6, 1): ("VI", ["ABCDE"]),
    (6, 2): ("IV", ["ABC", "BCD"]),
    (6, 3): ("III", ["AB", "AC", "BC"]),
    (7, 1): ("VII", ["ABCDEF"]),
    (7, 2): ("IV", ["ABCD", "ABDE"]),
    (7, 3): ("IV", ["ABC", "BCD", "ACD"]),
    (7, 4): ("III", ["AB", "AC", "BC", "ABC"]),
}

# Plackett-Burman designs (rows x (n-1) columns), +1/-1. Last row all -1.
_PB = {
    12: [
        [1, 1, -1, 1, 1, 1, -1, -1, -1, 1, -1],
        [-1, 1, 1, -1, 1, 1, 1, -1, -1, -1, 1],
        [1, -1, 1, 1, -1, 1, 1, 1, -1, -1, -1],
        [-1, 1, -1, 1, 1, -1, 1, 1, 1, -1, -1],
        [-1, -1, 1, -1, 1, 1, -1, 1, 1, 1, -1],
        [-1, -1, -1, 1, -1, 1, 1, -1, 1, 1, 1],
        [1, -1, -1, -1, 1, -1, 1, 1, -1, 1, 1],
        [1, 1, -1, -1, -1, 1, -1, 1, 1, -1, 1],
        [1, 1, 1, -1, -1, -1, 1, -1, 1, 1, -1],
        [-1, 1, 1, 1, -1, -1, -1, 1, -1, 1, 1],
        [1, -1, 1, 1, 1, -1, -1, -1, 1, -1, 1],
        [-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1],
    ],
}


def _factor_names(params) -> list[str]:
    raw = params.get("factors") or ""
    if isinstance(raw, list):
        names = [str(x).strip() for x in raw if str(x).strip()]
    else:
        names = [s.strip() for s in str(raw).replace(";", ",").split(",") if s.strip()]
    return names


def _finalize(rows, factor_names, params, *, note, resolution=None):
    center = int(params.get("center_points") or 0)
    reps = max(1, int(params.get("replicates") or 1))
    if center:
        rows = rows + [[0.0] * len(factor_names)] * center
    if reps > 1:
        rows = rows * reps
    if params.get("randomize", True):
        rng = np.random.default_rng(int(params.get("seed") or 20261009))
        order = rng.permutation(len(rows))
        rows = [rows[i] for i in order]
    return {"factors": factor_names, "rows": rows, "note": note,
            "resolution": resolution}


def _full_factorial(params):
    names = _factor_names(params)
    k = len(names)
    if k < 2:
        raise ValueError("Provide at least 2 factors (comma-separated).")
    levels = int(params.get("levels") or 2)
    if levels not in (2, 3):
        raise ValueError("Full factorial supports 2 or 3 levels.")
    grid = list(itertools.product([-1, 0, 1][:levels] if levels == 3 else [-1, 1],
                                  repeat=k))
    return _finalize([list(r) for r in grid], names, params,
                     note=f"Full factorial 2^{k}" if levels == 2 else f"Full factorial 3^{k}")


def _fractional(params):
    names = _factor_names(params)
    k = len(names)
    p = int(params.get("fraction") or 0)
    if p <= 0:
        raise ValueError("Specify the number of generators p (design is 2^(k-p)).")
    key = (k, p)
    if key not in _FRACTIONS:
        raise ValueError(f"No built-in generator for 2^({k}-{p}); "
                         f"choose another k/p (available: "
                         f"{sorted(_FRACTIONS)}).")
    resolution, generators = _FRACTIONS[key]
    base_k = k - p
    base_cols = list(itertools.product([-1, 1], repeat=base_k))
    letter_idx = {chr(65 + i): i for i in range(base_k)}
    rows = []
    for base in base_cols:
        row = list(base)
        for gen in generators:
            prod = 1
            for ch in gen:
                prod *= base[letter_idx[ch]]
            row.append(prod)
        rows.append(row)
    return _finalize(rows, names, params,
                     note=f"Fractional factorial 2^({k}-{p})",
                     resolution=resolution)


def _plackett_burman(params):
    names = _factor_names(params)
    k = len(names)
    for n, matrix in _PB.items():
        if k <= n - 1:
            rows = [row[:k] for row in matrix]
            return _finalize(rows, names, params, note=f"Plackett-Burman ({n} runs)")
    raise ValueError("Plackett-Burman supports up to 11 factors (12-run design).")


def _box_behnken(params):
    names = _factor_names(params)
    k = len(names)
    if k not in (3, 4):
        raise ValueError("Box-Behnken supports 3 or 4 factors.")
    rows = []
    for i, j in itertools.combinations(range(k), 2):
        for a in (-1, 1):
            for b in (-1, 1):
                row = [0.0] * k
                row[i], row[j] = a, b
                rows.append(row)
    return _finalize(rows, names, params, note=f"Box-Behnken ({k} factors)")


def _ccd(params):
    names = _factor_names(params)
    k = len(names)
    if not (2 <= k <= 5):
        raise ValueError("Central composite design supports 2–5 factors.")
    alpha_type = str(params.get("alpha_type") or "rotatable")
    if alpha_type == "face":
        alpha = 1.0
    else:
        alpha = (2 ** k) ** 0.25  # rotatable
    rows = [list(r) for r in itertools.product([-1, 1], repeat=k)]
    for i in range(k):
        for s in (-1, 1):
            row = [0.0] * k
            row[i] = s * alpha
            rows.append(row)
    return _finalize(rows, names, params,
                     note=f"Central composite (rotatable α={alpha:.3f})"
                     if alpha_type != "face" else "Central composite (face-centred)")


_METHODS = {
    "full_factorial": _full_factorial,
    "fractional_factorial": _fractional,
    "plackett_burman": _plackett_burman,
    "box_behnken": _box_behnken,
    "ccd": _ccd,
}


def _num(default, minimum=None, maximum=None, step=1.0):
    p = {"kind": "number", "default": default, "step": step}
    if minimum is not None:
        p["min"] = minimum
    if maximum is not None:
        p["max"] = maximum
    return p


def _select(default, options):
    return {"kind": "select", "default": default,
            "options": [{"value": v, "label": l} for v, l in options]}


def _p(name, label, **kw):
    return {"name": name, "label": label, **kw}


_COMMON = [
    _p("randomize", "Randomise run order", kind="checkbox", default=True),
    _p("center_points", "Centre points", **_num(0, 0, 20, 1)),
    _p("replicates", "Replicates", **_num(1, 1, 10, 1)),
    _p("seed", "Random seed", **_num(20261009, 1, 1e9, 1)),
]

SPEC: dict[str, Any] = {
    "meta": {
        "label": "Design of Experiments",
        "description": (
            "Generate factorial, fractional, Plackett-Burman, Box-Behnken and "
            "central composite run sheets (pure Python)."
        ),
    },
    "methods": {
        "full_factorial": {
            "label": "Full factorial (2^k / 3^k)",
            "action": "full_factorial",
            "params": [
                _p("factors", "Factor names (comma-separated)", kind="text",
                   default="A, B, C"),
                _p("levels", "Levels per factor", **_select("2", [
                    ("2", "2 levels (−1 / +1)"), ("3", "3 levels (−1 / 0 / +1)")])),
                *_COMMON,
            ],
        },
        "fractional_factorial": {
            "label": "Fractional factorial 2^(k−p)",
            "action": "fractional_factorial",
            "params": [
                _p("factors", "Factor names (comma-separated)", kind="text",
                   default="A, B, C, D, E"),
                _p("fraction", "Generators p (2^(k−p))", **_num(1, 1, 4, 1)),
                *_COMMON,
            ],
        },
        "plackett_burman": {
            "label": "Plackett-Burman (12-run)",
            "action": "plackett_burman",
            "params": [
                _p("factors", "Factor names (comma-separated)", kind="text",
                   default="A, B, C, D, E, F, G, H, I, J, K"),
                *_COMMON,
            ],
        },
        "box_behnken": {
            "label": "Box-Behnken (3–4 factors)",
            "action": "box_behnken",
            "params": [
                _p("factors", "Factor names (comma-separated)", kind="text",
                   default="A, B, C"),
                *_COMMON,
            ],
        },
        "ccd": {
            "label": "Central composite (CCD)",
            "action": "ccd",
            "params": [
                _p("factors", "Factor names (comma-separated)", kind="text",
                   default="A, B"),
                _p("alpha_type", "Axial distance α", **_select("rotatable", [
                    ("rotatable", "Rotatable"), ("face", "Face-centred")])),
                *_COMMON,
            ],
        },
    },
}


def doe_calculate(params: dict) -> dict:
    method = params.get("method")
    fn = _METHODS.get(method)
    if fn is None:
        return result("doe", "Design of Experiments",
                      [warning(f"Unknown method: {method!r}")])
    try:
        design = fn(params)
    except ValueError as exc:
        return result("doe", "Design of Experiments", [warning(str(exc))])

    factors = design["factors"]
    rows = design["rows"]
    n_runs = len(rows)

    columns = [{"name": "Run", "type": "int"}]
    columns += [{"name": f, "type": "float", "format": ".0f"} for f in factors]
    data = [[i + 1, *[float(v) for v in row]] for i, row in enumerate(rows)]

    summary = [["Design", design["note"]], ["Factors", str(len(factors))],
               ["Runs", str(n_runs)]]
    if design.get("resolution"):
        summary.append(["Resolution", design["resolution"]])

    blocks = [
        table("Design summary", [
            {"name": "Quantity", "type": "str"}, {"name": "Value", "type": "str"},
        ], summary),
        table("Run sheet", columns, data,
              footnote="Coded factor levels (−1 / 0 / +1). Edit in the table or "
                       "export to CSV / create a dataset."),
        info(f"Generated {n_runs} runs for {len(factors)} factors: {design['note']}."),
    ]
    return result("doe", "Design of Experiments", blocks, steps=[])


from calculators import register  # noqa: E402

register("doe", SPEC, doe_calculate)

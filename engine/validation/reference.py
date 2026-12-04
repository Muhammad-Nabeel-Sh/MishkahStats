"""Published worked examples: the app against independent software.

Each case reruns a worked example from the NIST/SEMATECH e-Handbook of
Statistical Methods (https://www.itl.nist.gov/div898/handbook/, a US
Government work in the public domain; computed with NIST's Dataplot) through
the registry analysis a user would run, and compares every published number.

Published numbers are rounded, and Dataplot sometimes truncates (Rosner's
R1 = 3.11890... is printed 3.118), so a value passes when the app's result,
rounded *or* truncated to the printed decimals, gives exactly the printed
number. Where an example's convention differs from the app's (e.g. no tie
correction), the case applies the documented conversion and says so.

Examples run on the Handbook's data files (``nist_handbook/``, unmodified
copies) expose Dataplot's single precision: its results agree with exact
arithmetic to about six significant digits (Bartlett's T is printed 20.78580;
SciPy and R give 20.78587). Those cases compare within ``rel_tol`` instead.

``run_all()`` returns ``strd.Check`` objects (suite "Published examples"), so
the tests and the dossier treat them like the NIST StRD checks.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from validation import strd

HANDBOOK = "https://www.itl.nist.gov/div898/handbook/"
DATA_DIR = Path(__file__).resolve().parent / "nist_handbook"
DATAPLOT_TOL = 1e-5  # relative: Dataplot's single-precision results vs exact


@dataclass
class Case:
    name: str
    section: str
    url: str
    analysis: str
    data: Callable[[], pd.DataFrame]
    params: dict[str, Any]
    # quantity -> (published value as printed, extractor(result) -> app value)
    expected: dict[str, tuple[str, Callable[[dict], Any]]]
    note: str = ""
    rel_tol: float | None = None  # compare within this instead of at the printed digits


# ── reading values out of a result ──────────────────────────────────────────

def _table(res: dict, title: str) -> dict:
    t = strd._table(res, title)
    if t is None:
        raise KeyError(f"no table '{title}'")
    return t


def cell(title: str, row: str, col: str) -> Callable[[dict], Any]:
    """The cell in row ``row`` (first column) and column ``col`` of a table."""
    def get(res):
        t = _table(res, title)
        names = [c["name"] for c in t["columns"]]
        for r in t["data"]:
            if str(r[0]) == row:
                return r[names.index(col)]
        raise KeyError(f"no row '{row}' in '{title}'")
    return get


def metric(title: str, name: str) -> Callable[[dict], Any]:
    """A Metric/Value table's value."""
    return cell(title, name, "Value")


def _number(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"[-+−]?\d*\.?\d+(?:[eE][-+]?\d+)?", str(value).replace("−", "-"))
    if not m:
        raise ValueError(f"no number in {value!r}")
    return float(m.group(0))


def _matches(published: str, value: float) -> bool:
    places = Decimal(published.replace("−", "-"))
    q = Decimal(1).scaleb(places.as_tuple().exponent)
    v = Decimal(repr(value))
    return any(v.quantize(q, rounding=mode) == places
               for mode in (ROUND_HALF_UP, ROUND_HALF_EVEN, ROUND_DOWN))


# ── the examples ────────────────────────────────────────────────────────────

def _tietjen_moore() -> pd.DataFrame:
    return pd.DataFrame({"x": [199.31, 199.53, 200.19, 200.82, 201.92, 201.95, 202.18, 245.57]})


_ROSNER = """-0.25 0.68 0.94 1.15 1.20 1.26 1.26 1.34 1.38 1.43 1.49 1.49 1.55 1.56
1.58 1.65 1.69 1.70 1.76 1.77 1.81 1.91 1.94 1.96 1.99 2.06 2.09 2.10
2.14 2.15 2.23 2.24 2.26 2.35 2.37 2.40 2.47 2.54 2.62 2.64 2.90 2.92
2.92 2.93 3.21 3.26 3.30 3.59 3.68 4.30 4.64 5.34 5.42 6.01"""
_ROSNER_TABLE = [  # i, R_i, lambda_i as printed (5% two-sided)
    (1, "3.118", "3.158"), (2, "2.942", "3.151"), (3, "3.179", "3.143"), (4, "2.810", "3.136"),
    (5, "2.815", "3.128"), (6, "2.848", "3.120"), (7, "2.279", "3.111"), (8, "2.310", "3.103"),
    (9, "2.101", "3.094"), (10, "2.067", "3.085"),
]


def _lew() -> pd.DataFrame:
    ds = next(d for d in strd.datasets("univ") if d.name == "Lew")  # = the Handbook's LEW.DAT
    return pd.DataFrame({"deflection": ds.data.iloc[:, 0].astype(float)})


def _groups(values: dict[str, list[float]], group: str = "group", dv: str = "y") -> pd.DataFrame:
    return pd.DataFrame([(g, v) for g, vs in values.items() for v in vs], columns=[group, dv])


_THREE = {"Level 1": [6.9, 5.4, 5.8, 4.6, 4.0], "Level 2": [8.3, 6.8, 7.8, 9.2, 6.5],
          "Level 3": [8.0, 10.5, 8.1, 6.9, 9.3]}
_FOUR = {"Group 1": [6.9, 5.4, 5.8, 4.6, 4.0], "Group 2": [8.3, 6.8, 7.8, 9.2, 6.5],
         "Group 3": [8.0, 10.5, 8.1, 6.9, 9.3], "Group 4": [5.8, 3.8, 6.1, 5.6, 6.2]}
# Kruskal-Wallis: the page's data table is flattened; the printed rank sums
# (65, 41.5, 17.5, 66) fix the assignment: firm A has 4 observations.
_FIRMS = {"A": [4.2, 4.6, 3.9, 4.0], "B": [3.3, 2.4, 2.6, 3.8, 2.8],
          "C": [1.9, 2.4, 2.1, 2.7, 1.8], "D": [3.5, 3.1, 3.7, 4.1, 4.4]}
_SHIFTS = {("Shift 1", "A"): 15, ("Shift 1", "B"): 21, ("Shift 1", "C"): 45, ("Shift 1", "D"): 13,
           ("Shift 2", "A"): 26, ("Shift 2", "B"): 31, ("Shift 2", "C"): 34, ("Shift 2", "D"): 5,
           ("Shift 3", "A"): 33, ("Shift 3", "B"): 17, ("Shift 3", "C"): 49, ("Shift 3", "D"): 20}
_LABS = {(1, 1): [4.1, 3.9, 4.3], (1, 2): [3.1, 2.8, 3.3], (1, 3): [3.5, 3.2, 3.6],
         (2, 1): [2.7, 3.1, 2.6], (2, 2): [1.9, 2.2, 2.3], (2, 3): [2.7, 2.3, 2.5]}


def _rows(name: str, skip: int) -> list[list[float]]:
    """The numeric rows of a Dataplot data file (after its ``skip`` header lines)."""
    lines = (DATA_DIR / name).read_text(encoding="latin-1").splitlines()[skip:]
    return [[float(p) for p in ln.split()] for ln in lines if ln.strip()]


def _auto83b() -> pd.DataFrame:
    rows = _rows("AUTO83B.DAT", 25)
    # -999 in the Japan column marks "no observation" (the file's own note).
    return pd.DataFrame([("U.S.", r[0]) for r in rows] + [("Japan", r[1]) for r in rows if r[1] >= 0],
                        columns=["origin", "mpg"])


def _zarr13() -> pd.DataFrame:
    return pd.DataFrame({"factor": [r[0] for r in _rows("ZARR13.DAT", 25)]})


def _jahanmi2() -> pd.DataFrame:
    rows = _rows("JAHANMI2.DAT", 50)  # column 5 = strength, column 14 = bar batch
    return pd.DataFrame({"strength": [r[4] for r in rows], "batch": [f"Batch {int(r[13])}" for r in rows]})


def _gear() -> pd.DataFrame:
    rows = _rows("GEAR.DAT", 25)
    return pd.DataFrame({"diameter": [r[0] for r in rows], "batch": [f"B{int(r[1])}" for r in rows]})


def _kw_tie_factor() -> float:
    values = [v for vs in _FIRMS.values() for v in vs]
    n = len(values)
    ties = pd.Series(values).value_counts()
    return 1 - float(((ties ** 3) - ties).sum()) / (n ** 3 - n)


def _tukey(pair: str, bound: str, flip: bool = False) -> Callable[[dict], float]:
    # The app lists "Gj-Gi" (j > i); the Handbook writes some pairs the other
    # way round, mu_i - mu_j, whose interval is the negated, swapped one.
    col = {"low": "CI lower", "high": "CI upper"}
    if not flip:
        return cell("Tukey HSD (95% family-wise)", pair, col[bound])
    other = cell("Tukey HSD (95% family-wise)", pair, col["high" if bound == "low" else "low"])
    return lambda res: -other(res)


CASES: list[Case] = [
    Case("Grubbs' test", "1.3.5.17.1", HANDBOOK + "eda/section3/eda35h1.htm", "grubbs",
         _tietjen_moore, {"dv": "x"},
         {"G": ("2.4687", metric("Grubbs' Test", "G"))},
         note="Tietjen & Moore mass-spectrometer data. The Handbook's critical value (2.032) is for "
              "a one-sided test of the maximum; the app's test is two-sided, so only G is compared."),
    Case("Generalized ESD (Rosner) test", "1.3.5.17.3", HANDBOOK + "eda/section3/eda35h3.htm", "rosner",
         lambda: pd.DataFrame({"x": [float(v) for v in _ROSNER.split()]}), {"dv": "x", "max_outliers": 10},
         {**{f"R{i}": (r, cell("Rosner's Test (Generalized ESD)", str(i), "Rᵢ")) for i, r, _ in _ROSNER_TABLE},
          **{f"λ{i}": (lam, cell("Rosner's Test (Generalized ESD)", str(i), "λᵢ")) for i, _, lam in _ROSNER_TABLE}},
         note="Rosner (1983) data, up to 10 outliers, α = 0.05."),
    Case("Runs test", "1.3.5.13", HANDBOOK + "eda/section3/eda35d.htm", "runs_test",
         _lew, {"dv": "deflection"},
         {"Z": ("2.6938", metric("Runs Test for Randomness", "z"))},
         note="LEW.DAT (identical to the NIST StRD Lew dataset); runs above/below the median."),
    Case("One-way ANOVA (3 groups)", "7.4.3.3", HANDBOOK + "prc/section4/prc433.htm", "one_way_anova",
         lambda: _groups(_THREE), {"dv": "y", "group": "group"},
         {"SS treatments": ("27.897", cell("ANOVA", "Between groups", "Sum of Squares")),
          "SS error": ("17.452", cell("ANOVA", "Within groups", "Sum of Squares")),
          "SS total": ("45.349", cell("ANOVA", "Total", "Sum of Squares")),
          "MS treatments": ("13.949", cell("ANOVA", "Between groups", "Mean Square")),
          "MS error": ("1.454", cell("ANOVA", "Within groups", "Mean Square")),
          "F": ("9.59", cell("ANOVA", "Between groups", "F"))}),
    Case("One-way ANOVA (4 groups)", "7.4.3.6", HANDBOOK + "prc/section4/prc436.htm", "one_way_anova",
         lambda: _groups(_FOUR), {"dv": "y", "group": "group"},
         {"SS treatments": ("38.820", cell("ANOVA", "Between groups", "Sum of Squares")),
          "SS error": ("21.292", cell("ANOVA", "Within groups", "Sum of Squares")),
          "SS total": ("60.112", cell("ANOVA", "Total", "Sum of Squares")),
          "MS treatments": ("12.940", cell("ANOVA", "Between groups", "Mean Square")),
          "MS error": ("1.331", cell("ANOVA", "Within groups", "Mean Square")),
          "F": ("9.724", cell("ANOVA", "Between groups", "F"))}),
    Case("Tukey's method", "7.4.7.1", HANDBOOK + "prc/section4/prc471.htm", "one_way_anova",
         lambda: _groups(_FOUR), {"dv": "y", "group": "group"},
         {"μ2 − μ1 lower": ("0.29", _tukey("Group 2-Group 1", "low")),
          "μ2 − μ1 upper": ("4.47", _tukey("Group 2-Group 1", "high")),
          "μ3 − μ1 lower": ("1.13", _tukey("Group 3-Group 1", "low")),
          "μ3 − μ1 upper": ("5.31", _tukey("Group 3-Group 1", "high")),
          "μ1 − μ4 lower": ("-2.25", _tukey("Group 4-Group 1", "low", flip=True)),
          "μ1 − μ4 upper": ("1.93", _tukey("Group 4-Group 1", "high", flip=True)),
          "μ2 − μ3 lower": ("-2.93", _tukey("Group 3-Group 2", "low", flip=True)),
          "μ2 − μ3 upper": ("1.25", _tukey("Group 3-Group 2", "high", flip=True)),
          "μ2 − μ4 lower": ("0.13", _tukey("Group 4-Group 2", "low", flip=True)),
          "μ2 − μ4 upper": ("4.31", _tukey("Group 4-Group 2", "high", flip=True)),
          "μ3 − μ4 lower": ("0.97", _tukey("Group 4-Group 3", "low", flip=True)),
          "μ3 − μ4 upper": ("5.15", _tukey("Group 4-Group 3", "high", flip=True))},
         note="95% simultaneous intervals for all pairs (data of §7.4.3.6)."),
    Case("Kruskal–Wallis test", "7.4.1", HANDBOOK + "prc/section4/prc41.htm", "kruskal_wallis",
         lambda: _groups(_FIRMS, "firm", "growth"), {"dv": "growth", "group": "firm"},
         {"H (no tie correction)": ("13.678",
                                    lambda res: _number(metric("Kruskal-Wallis Test", "H")(res)) * _kw_tie_factor())},
         note="The Handbook's H has no tie correction; the app (like R's kruskal.test) divides by "
              "C = 1 − Σ(t³ − t)/(N³ − N), so the app's H is multiplied back by C before comparing."),
    Case("Chi-square test of independence", "7.4.5", HANDBOOK + "prc/section4/prc45.htm",
         "chi_square_independence",
         lambda: pd.DataFrame([k for k, n in _SHIFTS.items() for _ in range(n)], columns=["shift", "defect"]),
         {"col1": "shift", "col2": "defect"},
         {"χ²": ("19.18", metric("Chi-Square Test of Independence", "χ²")),
          "df": ("6", metric("Chi-Square Test of Independence", "df")),
          "p": ("0.00387", metric("Chi-Square Test of Independence", "p-value"))},
         note="Defect type by production shift (309 items)."),
    Case("Two-way ANOVA", "7.4.3.8", HANDBOOK + "prc/section4/prc438.htm", "two_way_anova",
         lambda: pd.DataFrame([(f"Lab {a}", f"Material {b}", v) for (a, b), vs in _LABS.items() for v in vs],
                              columns=["lab", "material", "y"]),
         {"dv": "y", "factor_a": "lab", "factor_b": "material"},
         {"F (A: lab)": ("100.28", cell("Two-way ANOVA", "lab", "F")),
          "F (B: material)": ("21.81", cell("Two-way ANOVA", "material", "F")),
          "F (AB)": ("1.34", cell("Two-way ANOVA", "lab × material", "F"))},
         note="The Handbook's p-values were computed from the rounded F values (its AB p = .298 is "
              "the p of F = 1.34; F = 1.3444 gives 0.2973), so only F is compared."),
    Case("Fisher's exact test", "7.3.3", HANDBOOK + "prc/section3/prc33.htm", "fisher_exact_test",
         lambda: pd.DataFrame([("r1", "c1")] * 2 + [("r1", "c2")] * 5 + [("r2", "c1")] * 3
                              + [("r2", "c2")] * 2, columns=["row", "col"]),
         {"col1": "row", "col2": "col", "tails": "less"},
         {"one-sided p": ("0.31060", metric("Fisher's Exact Test", "p-value"))},
         note="2×2 table (2, 5 / 3, 2); one-sided p summing the observed and more extreme tables."),
    Case("Two-sample t-test", "1.3.5.3", HANDBOOK + "eda/section3/eda353.htm", "independent_ttest",
         _auto83b, {"dv": "mpg", "group": "origin"},
         {"Mean (U.S.)": ("20.14458", cell("Group Statistics", "U.S.", "Mean")),
          "SD (U.S.)": ("6.41470", cell("Group Statistics", "U.S.", "SD")),
          "SE mean (U.S.)": ("0.40652", cell("Group Statistics", "U.S.", "SE Mean")),
          "Mean (Japan)": ("30.48101", cell("Group Statistics", "Japan", "Mean")),
          "SD (Japan)": ("6.10771", cell("Group Statistics", "Japan", "SD")),
          "SE mean (Japan)": ("0.68717", cell("Group Statistics", "Japan", "SE Mean")),
          "T (pooled)": ("-12.62059", cell("Test Results", "t-statistic", "Student's (equal var)")),
          "df": ("326", cell("Test Results", "df", "Student's (equal var)"))},
         note="AUTO83B.DAT: miles per gallon, U.S. vs Japanese cars; the pooled-variance test.",
         rel_tol=DATAPLOT_TOL),
    Case("One-sample t-test and CI of the mean", "1.3.5.2", HANDBOOK + "eda/section3/eda352.htm",
         "one_sample_ttest", _zarr13, {"dv": "factor", "mu": 5.0},
         {"Mean": ("9.261460", metric("One-Sample Statistics", "Mean")),
          "SD": ("0.022789", metric("One-Sample Statistics", "SD")),
          "95% CI lower": ("9.258242", metric("One-Sample t-Test", "95% CI lower")),
          "95% CI upper": ("9.264679", metric("One-Sample t-Test", "95% CI upper")),
          "T (μ = 5)": ("2611.284", metric("One-Sample t-Test", "t")),
          "df": ("194", metric("One-Sample t-Test", "df"))},
         note="ZARR13.DAT: heat-flow-meter calibration factor.", rel_tol=DATAPLOT_TOL),
    Case("F-test for two variances", "1.3.5.9", HANDBOOK + "eda/section3/eda359.htm", "f_test_variances",
         _jahanmi2, {"dv": "strength", "group": "batch"},
         {"SD (batch 1)": ("65.54909", cell("Group Statistics", "Batch 1", "SD")),
          "SD (batch 2)": ("61.85425", cell("Group Statistics", "Batch 2", "SD")),
          "F": ("1.123037", metric("F-Test for Two Variances", "F-statistic (larger/smaller)")),
          "df1": ("239", metric("F-Test for Two Variances", "df1")),
          "df2": ("239", metric("F-Test for Two Variances", "df2"))},
         note="JAHANMI2.DAT: ceramic strength by bar batch.", rel_tol=DATAPLOT_TOL),
    Case("Bartlett's test", "1.3.5.7", HANDBOOK + "eda/section3/eda357.htm", "bartlett_test",
         _gear, {"dv": "diameter", "group": "batch"},
         {"T": ("20.78580", metric("Bartlett's Test", "χ²"))},
         note="GEAR.DAT: gear diameter in 10 batches.", rel_tol=DATAPLOT_TOL),
    Case("Levene's test (median)", "1.3.5.10", HANDBOOK + "eda/section3/eda35a.htm", "brown_forsythe",
         _gear, {"dv": "diameter", "group": "batch"},
         {"W": ("1.705910", metric("Brown-Forsythe Test", "F"))},
         note="GEAR.DAT. The Handbook's test is based on the median, which the app calls "
              "Brown-Forsythe; its *Levene's Test* uses group means.", rel_tol=DATAPLOT_TOL),
    Case("Chi-square test for a variance", "1.3.5.8", HANDBOOK + "eda/section3/eda358.htm", "chi2_variance",
         _gear, {"dv": "diameter", "sigma0": 0.1},
         {"T (σ² = 0.01)": ("0.3903", metric("χ² Test for a Population Variance", "χ²")),
          "df": ("99", metric("χ² Test for a Population Variance", "df"))},
         note="GEAR.DAT."),
]


def _check(case: Case, quantity: str, published: str) -> strd.Check:
    return strd.Check("Published examples", case.name, f"§{case.section}", case.analysis,
                      quantity, _number(published))


def run_case(case: Case) -> list[strd.Check]:
    checks = [_check(case, q, pub) for q, (pub, _) in case.expected.items()]
    try:
        res = strd._run(case.analysis, case.data(), **case.params)
    except Exception as exc:  # noqa: BLE001
        for c in checks:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    for c, (quantity, (published, get)) in zip(checks, case.expected.items()):
        c.engine = strd._engine(res)
        try:
            raw = get(res)
            value = _number(raw)
        except (KeyError, ValueError, IndexError) as exc:
            c.status, c.note = "error", f"not found in the result: {exc}"
            continue
        c.computed = raw if isinstance(raw, str) else value
        if case.rel_tol is not None:
            ok = _matches(published, value) or math.isclose(value, c.certified, rel_tol=case.rel_tol)
            c.status = "pass" if ok else "fail"
            c.note = f"within {case.rel_tol:g} (Dataplot is single precision)"
        elif isinstance(raw, str):
            # A pre-formatted cell can only be compared at the digits it shows.
            shown = Decimal(str(value))
            places = Decimal(published.replace("−", "-"))
            fewer = shown.as_tuple().exponent > places.as_tuple().exponent
            ok = _matches(str(shown), float(places)) if fewer else _matches(published, value)
            c.status = ("display" if fewer else "pass") if ok else "fail"
            c.note = "pre-formatted text cell" + (", fewer digits than published" if fewer else "")
        else:
            c.status = "pass" if _matches(published, value) else "fail"
        c.lre = strd.lre(value, c.certified) if math.isfinite(value) else 0.0
    return checks


def run_all() -> list[strd.Check]:
    from validation import textbook  # textbook worked examples, same rules

    return [c for case in [*CASES, *textbook.CASES] for c in run_case(case)]

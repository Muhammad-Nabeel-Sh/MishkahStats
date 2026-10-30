"""Validation against the NIST Statistical Reference Datasets (StRD).

https://www.itl.nist.gov/div898/strd/ — datasets with certified results
computed to 15 significant digits. The files in ``nist_strd/`` are unmodified
copies (US Government works, public domain).

Each case runs the registry analysis a user would run, on the NIST data, and
compares every certified quantity with what the analysis reports:

* a full-precision number is scored by its log relative error (LRE), the
  number of significant digits that agree with the certified value
  (McCullough 1998), capped at 15;
* a pre-formatted text cell can only be checked to the digits it shows, so it
  passes when it equals the certified value rounded the same way;
* a quantity the app cannot compute is reported as "not supported".

``run_all()`` returns one ``Check`` per certified quantity; the tests and the
dossier generator (``scripts/generate_validation_dossier.py``) both use it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "nist_strd"

# Minimum significant digits for a full-precision value to pass. NIST rates
# datasets by difficulty; ill-conditioned "higher" problems lose digits even in
# careful double-precision code, so the bar is lower there. For least squares
# with large residuals the error of any backward-stable double-precision solver
# grows with the square of the condition number: Wampler5 (Wampler4's design
# with 100x the noise) is left with about 6 digits, and the last of those
# differs between platforms (6.1 on Windows, 5.8 on Linux), so "higher" is 5.
# Tighter per-dataset floors live in tests_auto/test_validation_strd.py.
MIN_LRE = {"lower": 9.0, "average": 8.0, "higher": 5.0}


@dataclass
class Check:
    suite: str
    dataset: str
    difficulty: str
    analysis: str
    quantity: str
    certified: float | None
    computed: Any = None
    lre: float | None = None
    status: str = "pass"  # pass | fail | display | unsupported | error
    note: str = ""
    engine: str | None = None
    # Best LRE any double-precision program can reach: the value computed in
    # exact rational arithmetic from the data *as stored* (binary doubles). The
    # certified values assume exact decimal data, which some datasets (e.g.
    # SmLs07-09, 13 constant leading digits) cannot be stored as.
    ceiling: float | None = None

    @property
    def ok(self) -> bool:
        return self.status in ("pass", "display", "unsupported")


def lre(computed: float, certified: float) -> float:
    """Log relative error: agreeing significant digits, capped at 15."""
    if computed is None or not math.isfinite(computed):
        return 0.0
    if computed == certified:
        return 15.0
    denom = abs(certified) if certified != 0 else 1.0  # log absolute error at zero
    return max(0.0, min(15.0, -math.log10(abs(computed - certified) / denom)))


def _num(x: str) -> float:
    return float(x.replace("D", "E").replace("d", "e"))


# ── parsing ─────────────────────────────────────────────────────────────────

_DATA_RANGE = re.compile(r"Data\s*[(:]\s*lines\s+(\d+)\s+to\s+(\d+)")


@dataclass
class Dataset:
    suite: str
    name: str
    text: list[str]
    difficulty: str = "average"
    data: pd.DataFrame = field(default_factory=pd.DataFrame)

    def header(self) -> str:
        return "\n".join(self.text[:60])


def _load(suite: str, path: Path) -> Dataset:
    lines = path.read_text(encoding="latin-1").splitlines()
    head = "\n".join(lines[:60])
    m = _DATA_RANGE.search(head)
    if not m:
        raise ValueError(f"{path.name}: no data line range")
    start, end = int(m.group(1)), int(m.group(2))
    rows = [ln.split() for ln in lines[start - 1:end] if ln.strip()]
    level = re.search(r"(Lower|Average|Higher)\s+Level\s+of\s+Difficulty", head, re.I)
    ds = Dataset(suite, path.stem, lines, (level.group(1).lower() if level else "average"))
    ds.data = pd.DataFrame(rows)
    return ds


def datasets(suite: str) -> list[Dataset]:
    return [_load(suite, p) for p in sorted((DATA_DIR / suite).glob("*.dat"))]


# ── reading values back out of a result ─────────────────────────────────────

def _table(result: dict, title_prefix: str) -> dict | None:
    for b in result.get("blocks", []):
        if b.get("type") == "table" and str(b.get("title", "")).startswith(title_prefix):
            return b
    return None


def _score(check: Check, value: Any) -> Check:
    """Compare a reported cell (number or formatted text) with the certified value."""
    cert = check.certified
    if isinstance(value, str):
        txt = value.strip().replace("−", "-")
        try:
            shown = float(txt)
        except ValueError:
            check.status, check.note = "error", f"unreadable cell {value!r}"
            return check
        decimals = len(txt.split(".")[1]) if "." in txt else 0
        check.computed = txt
        check.lre = lre(shown, cert)
        expected = round(cert, decimals)
        check.status = "display" if math.isclose(shown, expected, abs_tol=0.51 * 10 ** -decimals) else "fail"
        check.note = f"pre-formatted text, {decimals} decimals shown"
        return check
    if value is None:
        check.status, check.note = "error", "value missing from the result"
        return check
    check.computed = float(value)
    check.lre = lre(float(value), cert)
    need = MIN_LRE.get(check.difficulty, 8.0)
    if check.ceiling is not None and check.ceiling < need + 1:
        # The stored data cannot support the full bar: require the engine to
        # lose at most one digit beyond what exact arithmetic on them gives.
        need = max(0.0, check.ceiling - 1.0)
        check.note = (f"limited by binary storage of the data: exact arithmetic on the "
                      f"stored values reaches {check.ceiling:.1f} digits")
    check.status = "pass" if check.lre >= need else "fail"
    return check


def _run(test_id: str, df: pd.DataFrame, **params) -> dict:
    from analyzer import TEST_REGISTRY

    res = TEST_REGISTRY[test_id]["run"](df=df, dataset_id="nist", **params)
    return res


def _engine(res: dict) -> str:
    return res.get("_engine") or "Python"


# ── linear least squares ────────────────────────────────────────────────────

_LLS_PARAM = re.compile(r"^\s*B(\d+)\s+(\S+)\s+(\S+)\s*$")


def _lls_checks(ds: Dataset) -> list[Check]:
    cert = {}
    for ln in ds.text[:60]:
        m = _LLS_PARAM.match(ln)
        if m:
            cert[int(m.group(1))] = (_num(m.group(2)), _num(m.group(3)))
    rsd = _num(re.search(r"Residual\s+Standard Deviation\s+(\S+)", ds.header()).group(1))
    r2 = _num(re.search(r"R-Squared\s+(\S+)", ds.header()).group(1))

    def make(quantity, value):
        return Check("Linear regression", ds.name, ds.difficulty, "multiple_linear_regression",
                     quantity, value)

    checks = [make(f"B{k} estimate", est) for k, (est, _) in sorted(cert.items())]
    checks += [make(f"B{k} SE", sd) for k, (_, sd) in sorted(cert.items())]
    checks += [make("Residual SD", rsd), make("R²", r2)]

    if 0 not in cert:  # y = B1*x (+ ...) with no intercept
        for c in checks:
            c.status, c.note = "unsupported", "regression through the origin is not available"
        return checks

    df = ds.data.astype(float)
    n_x = df.shape[1] - 1
    if n_x == 1 and len(cert) > 2:  # polynomial in a single x
        x = df.iloc[:, 1]
        frame = pd.DataFrame({"y": df.iloc[:, 0]})
        for p in range(1, len(cert)):
            frame[f"x{p}"] = x ** p
    else:
        frame = df.copy()
        frame.columns = ["y"] + [f"x{i}" for i in range(1, n_x + 1)]
    preds = [c for c in frame.columns if c != "y"]

    try:
        res = _run("multiple_linear_regression", frame, dv="y", predictors=preds)
    except Exception as exc:  # noqa: BLE001
        for c in checks:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    eng = _engine(res)
    coef = _table(res, "Regression Coefficients")
    fit = _table(res, "Model Fit")
    rows = coef["data"] if coef else []
    fit_rows = {r[0]: r[1] for r in (fit["data"] if fit else [])}
    for c in checks:
        c.engine = eng
        k = None
        if c.quantity.startswith("B"):
            k = int(c.quantity.split()[0][1:])
        if k is not None and k < len(rows):
            _score(c, rows[k][1] if c.quantity.endswith("estimate") else rows[k][2])
        elif c.quantity == "Residual SD":
            _score(c, fit_rows.get("RMSE"))
        elif c.quantity == "R²":
            _score(c, fit_rows.get("R²"))
        else:
            c.status, c.note = "error", "term missing from the coefficient table"
    return checks


# ── one-way ANOVA ───────────────────────────────────────────────────────────

def _anova_checks(ds: Dataset) -> list[Check]:
    head = ds.header()
    between = re.search(r"^Between\D*?(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$", head, re.M)
    within = re.search(r"^Within\D*?(\d+)\s+(\S+)\s+(\S+)\s*$", head, re.M)
    r2 = _num(re.search(r"Certified R-Squared\s+(\S+)", head).group(1))
    rsd = _num(re.search(r"Standard Deviation\s+(\S+)", head.split("Certified Residual")[1]).group(1))
    cert = {
        "SS between": _num(between.group(2)), "MS between": _num(between.group(3)),
        "F": _num(between.group(4)), "SS within": _num(within.group(2)),
        "MS within": _num(within.group(3)), "R² (= η²)": r2,
        "Residual SD (√MS within)": rsd,
    }
    checks = [Check("One-way ANOVA", ds.name, ds.difficulty, "one_way_anova", q, v)
              for q, v in cert.items()]
    df = pd.DataFrame({"g": ds.data.iloc[:, 0].astype(str), "y": ds.data.iloc[:, 1].astype(float)})
    exact = _exact_anova(df)
    for c in checks:
        c.ceiling = lre(exact[c.quantity], c.certified)
    try:
        res = _run("one_way_anova", df, dv="y", group="g")
    except Exception as exc:  # noqa: BLE001
        for c in checks:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    eng = _engine(res)
    t = _table(res, "ANOVA")
    rows = {r[0]: r for r in (t["data"] if t else [])}
    b, w = rows.get("Between groups"), rows.get("Within groups")
    tot = rows.get("Total")
    values = {
        "SS between": b and b[1], "MS between": b and b[3], "F": b and b[4],
        "SS within": w and w[1], "MS within": w and w[3],
        "R² (= η²)": (b[1] / tot[1]) if b and tot and tot[1] else None,
        "Residual SD (√MS within)": math.sqrt(w[3]) if w and w[3] is not None else None,
    }
    for c in checks:
        c.engine = eng
        _score(c, values[c.quantity])
        if c.quantity.startswith(("R²", "Residual")) and c.status in ("pass", "fail"):
            c.note = "derived from the reported table"
    return checks


def _exact_anova(df: pd.DataFrame) -> dict[str, float]:
    """One-way ANOVA in exact rational arithmetic on the stored (double) values."""
    from fractions import Fraction

    groups = [[Fraction(v) for v in g["y"]] for _, g in df.groupby("g", sort=False)]
    every = [v for g in groups for v in g]
    grand = sum(every) / len(every)
    means = [sum(g) / len(g) for g in groups]
    ss_b = sum(len(g) * (m - grand) ** 2 for g, m in zip(groups, means))
    ss_w = sum((v - m) ** 2 for g, m in zip(groups, means) for v in g)
    df_b, df_w = len(groups) - 1, len(every) - len(groups)
    ms_b, ms_w = ss_b / df_b, ss_w / df_w
    return {
        "SS between": float(ss_b), "MS between": float(ms_b), "F": float(ms_b / ms_w),
        "SS within": float(ss_w), "MS within": float(ms_w),
        "R² (= η²)": float(ss_b / (ss_b + ss_w)), "Residual SD (√MS within)": math.sqrt(ms_w),
    }


# ── univariate summary statistics ───────────────────────────────────────────

def _univ_checks(ds: Dataset) -> list[Check]:
    head = ds.header()

    def cert(label):
        return _num(re.search(rf"{label}\s+(\S+)", head).group(1))

    checks = [
        Check("Univariate", ds.name, ds.difficulty, "explore_summary", "Mean", cert(r"ybar:")),
        Check("Univariate", ds.name, ds.difficulty, "explore_summary", "SD (n − 1)", cert(r"\bs:")),
        Check("Univariate", ds.name, ds.difficulty, "explore_summary", "Lag-1 autocorrelation",
              cert(r"r\(1\):"), status="unsupported",
              note="no analysis reports the lag-1 sample autocorrelation"),
    ]
    df = pd.DataFrame({"y": ds.data.iloc[:, 0].astype(float)})
    try:
        res = _run("explore_summary", df, variables=["y"])
    except Exception as exc:  # noqa: BLE001
        for c in checks[:2]:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    t = _table(res, "Descriptive Statistics")
    cols = [c["name"] for c in t["columns"]]
    row = t["data"][0]
    for c, col in zip(checks[:2], ("Mean", "Std Dev")):
        c.engine = _engine(res)
        _score(c, row[cols.index(col)])
    return checks


# ── nonlinear least squares ─────────────────────────────────────────────────

# StRD models the app's curve-fit models can express exactly, with the mapping
# from the app's parameters to NIST's.
_NLS_MODELS: dict[str, tuple[str, Callable[[dict], dict]]] = {
    # y = b1 * x**b2
    "DanWood": ("power", lambda p: {"b1": p["a"], "b2": p["b"]}),
    # y = b1*b2*x / (1 + b2*x)  ==  Vmax x / (Km + x) with b1 = Vmax, b2 = 1/Km
    "Misra1d": ("michaelis_menten", lambda p: {"b1": p["Vmax"], "b2": 1 / p["Km"]}),
    # y = b1 / (1 + exp(b2 - b3*x))  ==  L / (1 + exp(-k (x - x0))): b1 = L, b2 = k*x0, b3 = k
    "Rat42": ("logistic", lambda p: {"b1": p["L"], "b2": p["k"] * p["x0"], "b3": p["k"]}),
}

_NLS_PARAM = re.compile(r"^\s*b(\d+)\s*=\s*(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$")


def _nls_checks(ds: Dataset) -> list[Check]:
    cert = {}
    for ln in ds.text[:60]:
        m = _NLS_PARAM.match(ln)
        if m:
            cert[f"b{m.group(1)}"] = _num(m.group(4))
    model_line = next((ln.strip() for ln in ds.text[:60] if ln.strip().startswith("y =")), "")
    checks = [Check("Nonlinear regression", ds.name, ds.difficulty, "nonlinear_curve_fit",
                    f"{k} estimate", v) for k, v in cert.items()]
    if ds.name not in _NLS_MODELS:
        for c in checks:
            c.status = "unsupported"
            c.note = f"model form not available ({model_line})"
        return checks
    model, to_nist = _NLS_MODELS[ds.name]
    df = pd.DataFrame({"y": ds.data.iloc[:, 0].map(_num), "x": ds.data.iloc[:, 1].map(_num)})
    try:
        res = _run("nonlinear_curve_fit", df, x_col="x", y_col="y", model=model)
    except Exception as exc:  # noqa: BLE001
        for c in checks:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    t = _table(res, "Fitted parameters")
    est = {r[0]: r[1] for r in t["data"]}
    nist = to_nist(est)
    for c in checks:
        c.engine = _engine(res)
        _score(c, nist[c.quantity.split()[0]])
        c.note = f"app model '{model}', reparameterised to NIST's form; app's own starting values"
    return checks


SUITES: dict[str, Callable[[Dataset], list[Check]]] = {
    "lls": _lls_checks,
    "anova": _anova_checks,
    "univ": _univ_checks,
    "nls": _nls_checks,
}


def run_all() -> list[Check]:
    checks: list[Check] = []
    for suite, fn in SUITES.items():
        for ds in datasets(suite):
            checks.extend(fn(ds))
    return checks

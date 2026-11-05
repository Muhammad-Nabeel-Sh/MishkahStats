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
    status: str = "pass"  # pass | fail | display | unsupported | nonconv | error
    note: str = ""
    engine: str | None = None
    # Best LRE any double-precision program can reach: the value computed in
    # exact rational arithmetic from the data *as stored* (binary doubles). The
    # certified values assume exact decimal data, which some datasets (e.g.
    # SmLs07-09, 13 constant leading digits) cannot be stored as.
    ceiling: float | None = None

    @property
    def ok(self) -> bool:
        # "nonconv": the fit reported that it did not converge (never a wrong answer).
        return self.status in ("pass", "display", "unsupported", "nonconv")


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
    """Run a registry analysis; an error result (R-only analyses) is raised."""
    from analyzer import TEST_REGISTRY

    entry = TEST_REGISTRY[test_id]
    res = entry["run"](df=df, dataset_id="nist", **params)
    if res.get("title") == "Error" and res.get("blocks", [{}])[0].get("type") == "error":
        raise RuntimeError(res["blocks"][0].get("content", "analysis failed"))
    res.setdefault("_engine", "R" if entry.get("kind") == "r" else "Python")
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

    intercept = 0 in cert  # NoInt1/NoInt2: y = B1*x, regression through the origin

    df = ds.data.astype(float)
    n_x = df.shape[1] - 1
    if n_x == 1:  # y on powers of a single x: x^1 .. x^d (Norris, Pontius, Filip, ...)
        x = df.iloc[:, 1]
        frame = pd.DataFrame({"y": df.iloc[:, 0]})
        for p in range(1, max(cert) + 1):
            frame[f"x{p}"] = x ** p
    else:
        frame = df.copy()
        frame.columns = ["y"] + [f"x{i}" for i in range(1, n_x + 1)]
    preds = [c for c in frame.columns if c != "y"]

    try:
        res = _run("multiple_linear_regression", frame, dv="y", predictors=preds,
                   intercept=intercept)
    except Exception as exc:  # noqa: BLE001
        for c in checks:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    eng = _engine(res)
    coef = _table(res, "Regression Coefficients")
    fit = _table(res, "Model Fit")
    # Bk is the coefficient of predictor xk; B0 is the intercept row.
    by_term = {("B0" if str(r[0]).startswith("Intercept") else f"B{str(r[0])[1:]}"): r
               for r in (coef["data"] if coef else [])}
    fit_rows = {r[0]: r[1] for r in (fit["data"] if fit else [])}
    for c in checks:
        c.engine = eng
        if not intercept:
            c.note = "regression through the origin (intercept off)"
        row = by_term.get(c.quantity.split()[0]) if c.quantity.startswith("B") else None
        if row is not None:
            _score(c, row[1] if c.quantity.endswith("estimate") else row[2])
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
              cert(r"r\(1\):")),
    ]
    df = pd.DataFrame({"y": ds.data.iloc[:, 0].astype(float)})
    exact = _exact_univ(df["y"].tolist())
    for c in checks:
        c.ceiling = lre(exact[c.quantity], c.certified)
    try:
        res = _run("explore_summary", df, variables=["y"], lag1_autocorrelation=True)
    except Exception as exc:  # noqa: BLE001
        for c in checks:
            c.status, c.note = "error", str(exc)[:160]
        return checks
    cells = []
    for title, col in (("Descriptive Statistics", "Mean"), ("Descriptive Statistics", "Std Dev"),
                       ("Lag-1 Autocorrelation", "Lag-1 r")):
        t = _table(res, title)
        cols = [c["name"] for c in t["columns"]] if t else []
        cells.append(t["data"][0][cols.index(col)] if col in cols else None)
    for c, value in zip(checks, cells):
        c.engine = _engine(res)
        _score(c, value)
    checks[2].note = (checks[2].note + "; " if checks[2].note else "") + "option 'Lag-1 autocorrelation' on"
    return checks


def _exact_univ(values: list[float]) -> dict[str, float]:
    """Mean, SD and lag-1 autocorrelation in exact rational arithmetic on the stored values."""
    from fractions import Fraction

    y = [Fraction(v) for v in values]
    mean = sum(y) / len(y)
    d = [v - mean for v in y]
    ss = sum(v * v for v in d)
    return {
        "Mean": float(mean),
        "SD (n − 1)": math.sqrt(ss / (len(y) - 1)),
        "Lag-1 autocorrelation": float(sum(a * b for a, b in zip(d, d[1:])) / ss),
    }


# ── nonlinear least squares ─────────────────────────────────────────────────

# NIST's model forms in the expression syntax users type into Nonlinear
# Regression: the data files' formulas with ** -> ^, [ ] -> ( ) and
# arctan -> atan. Nelson's response is log(y), a variable a user computes first.
_NLS_FORMULAS: dict[str, str] = {
    "Bennett5": "b1 * (b2 + x)^(-1/b3)",
    "BoxBOD": "b1 * (1 - exp(-b2 * x))",
    "Chwirut1": "exp(-b1 * x) / (b2 + b3 * x)",
    "Chwirut2": "exp(-b1 * x) / (b2 + b3 * x)",
    "DanWood": "b1 * x^b2",
    "Eckerle4": "(b1 / b2) * exp(-0.5 * ((x - b3) / b2)^2)",
    "ENSO": ("b1 + b2 * cos(2 * pi * x / 12) + b3 * sin(2 * pi * x / 12)"
             " + b5 * cos(2 * pi * x / b4) + b6 * sin(2 * pi * x / b4)"
             " + b8 * cos(2 * pi * x / b7) + b9 * sin(2 * pi * x / b7)"),
    "Gauss1": "b1 * exp(-b2 * x) + b3 * exp(-(x - b4)^2 / b5^2) + b6 * exp(-(x - b7)^2 / b8^2)",
    "Gauss2": "b1 * exp(-b2 * x) + b3 * exp(-(x - b4)^2 / b5^2) + b6 * exp(-(x - b7)^2 / b8^2)",
    "Gauss3": "b1 * exp(-b2 * x) + b3 * exp(-(x - b4)^2 / b5^2) + b6 * exp(-(x - b7)^2 / b8^2)",
    "Hahn1": "(b1 + b2 * x + b3 * x^2 + b4 * x^3) / (1 + b5 * x + b6 * x^2 + b7 * x^3)",
    "Kirby2": "(b1 + b2 * x + b3 * x^2) / (1 + b4 * x + b5 * x^2)",
    "Lanczos1": "b1 * exp(-b2 * x) + b3 * exp(-b4 * x) + b5 * exp(-b6 * x)",
    "Lanczos2": "b1 * exp(-b2 * x) + b3 * exp(-b4 * x) + b5 * exp(-b6 * x)",
    "Lanczos3": "b1 * exp(-b2 * x) + b3 * exp(-b4 * x) + b5 * exp(-b6 * x)",
    "MGH09": "b1 * (x^2 + x * b2) / (x^2 + x * b3 + b4)",
    "MGH10": "b1 * exp(b2 / (x + b3))",
    "MGH17": "b1 + b2 * exp(-x * b4) + b3 * exp(-x * b5)",
    "Misra1a": "b1 * (1 - exp(-b2 * x))",
    "Misra1b": "b1 * (1 - (1 + b2 * x / 2)^(-2))",
    "Misra1c": "b1 * (1 - (1 + 2 * b2 * x)^(-0.5))",
    "Misra1d": "b1 * b2 * x * ((1 + b2 * x)^(-1))",
    "Nelson": "b1 - b2 * x1 * exp(-b3 * x2)",
    "Rat42": "b1 / (1 + exp(b2 - b3 * x))",
    "Rat43": "b1 / ((1 + exp(b2 - b3 * x))^(1 / b4))",
    "Roszman1": "b1 - b2 * x - atan(b3 / (x - b4)) / pi",
    "Thurber": "(b1 + b2 * x + b3 * x^2 + b4 * x^3) / (1 + b5 * x + b6 * x^2 + b7 * x^3)",
}

# StRD models the curve-fit dialog's built-in models can express exactly, with
# the mapping from the app's parameters to NIST's.
_NLS_MODELS: dict[str, tuple[str, Callable[[dict], dict]]] = {
    # y = b1 * x**b2
    "DanWood": ("power", lambda p: {"b1": p["a"], "b2": p["b"]}),
    # y = b1*b2*x / (1 + b2*x)  ==  Vmax x / (Km + x) with b1 = Vmax, b2 = 1/Km
    "Misra1d": ("michaelis_menten", lambda p: {"b1": p["Vmax"], "b2": 1 / p["Km"]}),
    # y = b1 / (1 + exp(b2 - b3*x))  ==  L / (1 + exp(-k (x - x0))): b1 = L, b2 = k*x0, b3 = k
    "Rat42": ("logistic", lambda p: {"b1": p["L"], "b2": p["k"] * p["x0"], "b3": p["k"]}),
}

_NLS_PARAM = re.compile(r"^\s*b(\d+)\s*=\s*(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$")
_NONCONV = re.compile(r"converge|singular gradient|infinite values")


def _resid_ceiling(y: np.ndarray, rss: float) -> float:
    """Digits a double-precision residual sum of squares can have (and the SEs on it).

    A residual cannot be computed more accurately than about one rounding unit
    of the model value, eps * |y|. Lanczos1's residuals (~1e-13) are only a few
    hundred rounding units, which bounds the relative accuracy of their sum of
    squares, the residual SD and every SE to ~2-3 digits in any
    double-precision program; elsewhere the bound is far above the bar.
    """
    rms_r = math.sqrt(rss / len(y))
    rms_y = math.sqrt(float(np.mean(np.square(y))))
    if rms_r == 0:
        return 15.0
    return max(0.0, min(15.0, -math.log10(2 * np.finfo(float).eps * rms_y / rms_r)))


def _nls_checks(ds: Dataset) -> list[Check]:
    """Nonlinear Regression with NIST's model and both NIST starting points.

    Start 1 is far from the solution and start 2 near it. Failing to converge
    from a start is acceptable behaviour when the app says so ("no convergence");
    a converged fit must match the certified values.
    """
    rows = [m for m in (_NLS_PARAM.match(ln) for ln in ds.text[:60]) if m]
    names = [f"b{m.group(1)}" for m in rows]
    head = ds.header()
    rss = _num(re.search(r"Residual Sum of Squares:\s+(\S+)", head).group(1))
    rsd = _num(re.search(r"Residual Standard Deviation:\s+(\S+)", head).group(1))
    y = ds.data.iloc[:, 0].map(_num)
    if ds.name == "Nelson":  # log[y] = b1 - b2*x1 * exp[-b3*x2]
        df = pd.DataFrame({"y": np.log(y), "x1": ds.data.iloc[:, 1].map(_num),
                           "x2": ds.data.iloc[:, 2].map(_num)})
    else:
        df = pd.DataFrame({"y": y, "x": ds.data.iloc[:, 1].map(_num)})
    preds = [c for c in df.columns if c != "y"]
    ceiling = _resid_ceiling(df["y"].to_numpy(), rss)

    checks: list[Check] = []
    for start in (1, 2):
        def make(quantity, value):
            return Check("Nonlinear regression", ds.name, ds.difficulty, "r_nonlinear_regression",
                         f"{quantity} · start {start}", value)

        cs = [make(f"{n} estimate", _num(m.group(4))) for n, m in zip(names, rows)]
        cs += [make(f"{n} SE", _num(m.group(5))) for n, m in zip(names, rows)]
        cs += [make("Residual SS", rss), make("Residual SD", rsd)]
        for c in cs[len(names):]:
            c.ceiling = ceiling
        checks += cs
        values = ", ".join(f"{n} = {m.group(start + 1)}" for n, m in zip(names, rows))
        try:
            res = _run("r_nonlinear_regression", df, dv="y", predictors=preds,
                       model=_NLS_FORMULAS[ds.name], start=values, max_iter=1000)
        except Exception as exc:  # noqa: BLE001
            msg = str(exc).replace("R action 'nonlinear_regression' failed: ", "")
            for c in cs:
                c.status = "nonconv" if _NONCONV.search(msg) else "error"
                c.note = msg[:160]
            continue
        est = {r[0]: r for r in _table(res, "Parameter Estimates")["data"]}
        summary = {r[0]: r[1] for r in _table(res, "Model Summary")["data"]}
        for c in cs:
            c.engine = _engine(res)
            q = c.quantity.split(" · ")[0]
            if q.endswith(" estimate"):
                _score(c, est[q.split()[0]][1])
            elif q.endswith(" SE"):
                _score(c, est[q.split()[0]][2])
            else:
                _score(c, summary["Residual sum of squares" if q == "Residual SS" else "Residual SD (σ̂)"])
            if c.note.startswith("limited by"):
                c.note = (f"limited by rounding: the residuals are only ~{2 * 10 ** ceiling:.0f} "
                          f"rounding units of the data, so double precision supports {ceiling:.1f} digits")
            c.note = f"NIST start {start}" + (f"; {c.note}" if c.note else "")
    return checks


def _curve_fit_checks(ds: Dataset) -> list[Check]:
    """The curve-fit dialog's built-in models, where one expresses NIST's model."""
    if ds.name not in _NLS_MODELS:
        return []
    cert = {f"b{m.group(1)}": _num(m.group(4))
            for m in (_NLS_PARAM.match(ln) for ln in ds.text[:60]) if m}
    checks = [Check("Curve fit (built-in models)", ds.name, ds.difficulty, "nonlinear_curve_fit",
                    f"{k} estimate", v) for k, v in cert.items()]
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
    "nls": lambda ds: _nls_checks(ds) + _curve_fit_checks(ds),
}


def run_all() -> list[Check]:
    checks: list[Check] = []
    for suite, fn in SUITES.items():
        for ds in datasets(suite):
            checks.extend(fn(ds))
    return checks

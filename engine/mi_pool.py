"""Multiply imputed datasets: run an analysis on each imputation and pool the results.

A dataset made by *Multiple Imputation* (``prep_multiple_imputation``) stacks m
completed copies with an ``Imputation_`` column, and its ``imputation`` state names
that column. Every analysis of it then runs once per imputation (``case_state``) and
the m results are combined table by table, as SPSS does for its supported procedures:

* **Rubin's rules** (Rubin 1987) where a table gives an estimate and its standard
  error in columns (coefficients, mean differences): the pooled estimate is the mean,
  its variance is W̄ + (1 + 1/m)B, and the test statistic, df (Barnard & Rubin 1999
  when the table has a complete-data df, else Rubin's), p-value and confidence limits
  are recomputed from them.
* Everything else numeric (test statistics without a standard error, p-values,
  descriptive statistics) is shown as its **median and range over the imputations**.
  The median p-value is a usable rule for tests with no pooled form (Eekhout, van de
  Wiel & Heymans 2017), but it is labelled as such, not as a pooled test.

Figures come from the first imputation.
"""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
from scipy import stats as sps

from results import info, warning

IMPUTATION_COLUMN = "Imputation_"

_EST = {"b", "estimate", "coefficient", "coef.", "coef", "mean difference", "difference", "log odds",
        "log hr", "effect", "β"}
_SE = {"se", "std. error", "std. err.", "standard error", "se b", "se(b)", "s.e."}
_STAT = {"t", "z", "t value", "z value", "wald z", "t-statistic", "z-statistic"}
_P = {"p", "p-value", "p value", "sig.", "pr(>|t|)", "pr(>|z|)", "p (two-sided)"}
_DF = {"df", "d.f."}


def _num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(float(v)) else None
    if isinstance(v, str):
        t = v.strip().replace("−", "-").replace(",", "")
        if t.startswith("<"):
            return None
        if re.fullmatch(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", t):
            return float(t)
    return None


def _norm(name: Any) -> str:
    return str(name or "").strip().lower()


def _find(cols: list[str], names: set[str]) -> int | None:
    for i, c in enumerate(cols):
        if _norm(c) in names:
            return i
    return None


def rubin(q: np.ndarray, u: np.ndarray, dfcom: float | None = None) -> dict:
    """Rubin's rules for one scalar: estimates ``q`` and squared standard errors ``u``."""
    m = len(q)
    qbar = float(np.mean(q))
    ubar = float(np.mean(u))
    b = float(np.var(q, ddof=1)) if m > 1 else 0.0
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t if t > 0 else 0.0
    if lam <= 0:
        df = dfcom if dfcom else math.inf
    else:
        df_old = (m - 1) / lam ** 2
        if dfcom:
            df_obs = (dfcom + 1) / (dfcom + 3) * dfcom * (1 - lam)
            df = df_old * df_obs / (df_old + df_obs)
        else:
            df = df_old
    return {"est": qbar, "se": math.sqrt(t), "df": df, "riv": (1 + 1 / m) * b / ubar if ubar > 0 else 0.0,
            "fmi": lam}


def _p_two(stat: float, df: float) -> float:
    return float(2 * (sps.norm.sf(abs(stat)) if not math.isfinite(df) else sps.t.sf(abs(stat), df)))


def _summary(values: list[float], fmt: str = ".4g") -> str:
    lo, med, hi = min(values), float(np.median(values)), max(values)
    if lo == hi:
        return format(med, fmt)
    return f"{format(med, fmt)} ({format(lo, fmt)} to {format(hi, fmt)})"


def _row_kind(label: str) -> str | None:
    """What a Metric row holds, from its label ("Difference (G1 - G2)" reads as "difference")."""
    low = label.strip().lower()
    base = re.sub(r"\s*\(.*\)\s*$", "", low)
    if low in _EST or base in _EST:
        return "est"
    if re.match(r"(se|s\.e\.|std\. error|standard error)\b", low) or base in _SE:
        return "se"
    if low in _STAT or base in _STAT:
        return "stat"
    if low in _DF or base in _DF:
        return "df"
    if low in _P or base in _P:
        return "p"
    if re.search(r"\bci\b.*\blower\b|\blower\b.*\bci\b", low):
        return "lo"
    if re.search(r"\bci\b.*\bupper\b|\bupper\b.*\bci\b", low):
        return "hi"
    return None


def _pool_metric_table(tables: list[dict]) -> dict | None:
    """A Metric table with an estimate row and its SE row, in one or more value columns (a paired
    t-test has one; an independent t-test has Student's and Welch's). Each column is pooled on its own."""
    labels = [str(r[0]).strip() for r in tables[0]["data"]]
    kinds = [_row_kind(l) for l in labels]
    if "est" not in kinds or "se" not in kinds:
        return None
    ie, ise = kinds.index("est"), kinds.index("se")
    ncol = len(tables[0]["columns"])
    pooled = []
    for c in range(1, ncol):
        q = [_num(t["data"][ie][c]) for t in tables]
        se = [_num(t["data"][ise][c]) for t in tables]
        if any(v is None for v in q + se):
            continue
        # The complete-data df of the first imputation, as mice::pool() takes it.
        dfcom = _num(tables[0]["data"][kinds.index("df")][c]) if "df" in kinds else None
        pooled.append((c, rubin(np.array(q), np.array(se) ** 2, dfcom)))
    if not pooled:
        return None
    out = _pool_summary_table(tables)
    rows = out["data"]
    for c, r in pooled:
        stat = r["est"] / r["se"] if r["se"] > 0 else math.nan
        df = r["df"]
        for i, kind in enumerate(kinds):
            label = labels[i]
            if kind == "est":
                rows[i][c] = format(r["est"], ".6g")
            elif kind == "se":
                rows[i][c] = format(r["se"], ".6g")
            elif kind == "stat":
                rows[i][c] = format(stat, ".6g")
            elif kind == "df":
                rows[i][c] = format(df, ".4g") if math.isfinite(df) else "∞"
            elif kind == "p":
                rows[i][c] = format(_p_two(stat, df), ".4g")
            elif kind in ("lo", "hi"):
                level = re.search(r"(\d+(?:\.\d+)?)\s*%", label)
                conf = float(level.group(1)) / 100 if level else 0.95
                crit = sps.norm.ppf(0.5 + conf / 2) if not math.isfinite(df) else sps.t.ppf(0.5 + conf / 2, df)
                rows[i][c] = format(r["est"] + (-crit if kind == "lo" else crit) * r["se"], ".6g")
    out["title"] = f"{tables[0].get('title', '')} (pooled, Rubin's rules)"
    out["footnote"] = (str(tables[0].get("footnote") or "") + " "
                       + f"{labels[ie]}, its SE, the test, df, p and confidence limits are pooled over "
                         f"m = {len(tables)} imputations by Rubin's rules (df by Barnard & Rubin 1999); "
                         "other rows are the median (min to max).").strip()
    return out


def _pool_rubin_table(tables: list[dict], dfcom: float | None = None) -> dict | None:
    """``dfcom``: the complete-data df for tables without a df column (an analysis's residual df, as
    mice::pool() takes it); with it the df is Barnard & Rubin's, without it Rubin's (1987)."""
    cols = [c["name"] for c in tables[0]["columns"]]
    if _norm(cols[0]) == "metric" and len(cols) >= 2:
        return _pool_metric_table(tables)
    ie, ise = _find(cols, _EST), _find(cols, _SE)
    if ie is None or ise is None:
        return None
    ist, ip, idf = _find(cols, _STAT), _find(cols, _P), _find(cols, _DF)
    ilo = next((i for i, c in enumerate(cols) if re.search(r"\blower\b|\blow\b|ci low|lcl", _norm(c))), None)
    ihi = next((i for i, c in enumerate(cols) if re.search(r"\bupper\b|\bhigh\b|ci high|ucl", _norm(c))), None)
    m = len(tables)
    rows = []
    for r_i, row in enumerate(tables[0]["data"]):
        q = [_num(t["data"][r_i][ie]) for t in tables]
        s = [_num(t["data"][r_i][ise]) for t in tables]
        new = list(row)
        if any(v is None for v in q) or any(v is None for v in s):
            rows.append(new)
            continue
        r = rubin(np.array(q), np.array(s) ** 2, _num(row[idf]) if idf is not None else dfcom)
        stat = r["est"] / r["se"] if r["se"] > 0 else math.nan
        new[ie], new[ise] = r["est"], r["se"]
        if ist is not None:
            new[ist] = stat
        if idf is not None:
            new[idf] = r["df"] if math.isfinite(r["df"]) else "∞"
        if ip is not None:
            new[ip] = _p_two(stat, r["df"])
        if ilo is not None and ihi is not None:
            crit = sps.norm.ppf(0.975) if not math.isfinite(r["df"]) else sps.t.ppf(0.975, r["df"])
            new[ilo], new[ihi] = r["est"] - crit * r["se"], r["est"] + crit * r["se"]
        rows.append(new)
    out = dict(tables[0])
    out["data"] = rows
    out["title"] = f"{tables[0].get('title', '')} (pooled, Rubin's rules)"
    note = (f"Pooled over m = {m} imputations by Rubin's rules: estimate = mean; variance = W̄ + (1 + 1/m)B; "
            + ("df by Barnard & Rubin (1999)" if idf is not None else
               f"df by Barnard & Rubin (1999) with {dfcom:g} complete-data df" if dfcom else "df by Rubin (1987)")
            + "; test, p-value" + (" and confidence limits" if ilo is not None and ihi is not None else "")
            + " recomputed from them.")
    out["footnote"] = (str(tables[0].get("footnote") or "") + " " + note).strip()
    return out


def _pool_summary_table(tables: list[dict]) -> dict:
    m = len(tables)
    cols = [dict(c) for c in tables[0]["columns"]]
    names = [c["name"] for c in cols]
    rows = []
    for r_i, row in enumerate(tables[0]["data"]):
        new = list(row)
        for c_i in range(len(row)):
            vals = [_num(t["data"][r_i][c_i]) if r_i < len(t["data"]) and c_i < len(t["data"][r_i]) else None
                    for t in tables]
            if all(v is not None for v in vals):
                new[c_i] = _summary(vals)
            else:
                texts = {str(t["data"][r_i][c_i]) for t in tables if r_i < len(t["data"])}
                if len(texts) > 1:
                    new[c_i] = "varies"
        rows.append(new)
    for c in cols:
        c["type"] = "str"
        c.pop("format", None)
    pcol = any(_norm(n) in _P for n in names) or any(str(r[0]).strip().lower() in _P for r in tables[0]["data"])
    out = dict(tables[0])
    out["columns"] = cols
    out["data"] = rows
    out["title"] = f"{tables[0].get('title', '')} (median and range over {m} imputations)"
    out["footnote"] = (str(tables[0].get("footnote") or "") + " "
                       + f"Median (min to max) over m = {m} imputations; there is no pooled form for these values."
                       + (" A median p-value is a usable rule for tests with no pooled form (Eekhout, van de Wiel "
                          "& Heymans 2017), not a pooled test." if pcol else "")).strip()
    return out


def _same_shape(tables: list[dict]) -> bool:
    first = tables[0]
    cols = [c["name"] for c in first["columns"]]
    return all([c["name"] for c in t["columns"]] == cols and len(t["data"]) == len(first["data"])
               and [str(r[0]) for r in t["data"]] == [str(r[0]) for r in first["data"]] for t in tables)


def pool(results: list[dict], m: int, column: str, header: bool = True) -> dict:
    """One result from m per-imputation results of the same analysis. ``header=False`` leaves out the
    note that explains the pooling (Split File gives it once for all its groups)."""
    ok = [r for r in results if r.get("title") != "Error" and r.get("blocks") is not None]
    if not ok:
        return results[0]
    if len(ok) < len(results):
        failed = len(results) - len(ok)
    else:
        failed = 0
    base = {k: v for k, v in ok[0].items() if k not in ("blocks", "save_columns", "dfcom")}
    # An analysis may give its complete-data df (e.g. a regression's residual df); mice::pool() takes the
    # first imputation's.
    dfcom = ok[0].get("dfcom")
    by_title: dict[str, list[dict]] = {}
    for r in ok:
        for b in r["blocks"]:
            if b.get("type") == "table":
                by_title.setdefault(str(b.get("title")), []).append(b)
    blocks: list[dict] = [info(
        f"**Multiple imputation:** this dataset holds {m} imputed copies ({column}). The analysis ran on each "
        "and is pooled below: Rubin's rules where a table gives an estimate with its standard error, otherwise "
        "the median and range over the imputations. Figures are from imputation 1.")] if header else []
    if failed:
        blocks.append(warning(f"The analysis failed on {failed} of {m} imputations; the others are pooled."))
    done: set[str] = set()
    for b in ok[0]["blocks"]:
        kind = b.get("type")
        if kind == "table":
            title = str(b.get("title"))
            if title in done:
                continue
            done.add(title)
            group = by_title.get(title, [])
            if len(group) != len(ok) or not _same_shape(group):
                blocks.append(dict(b, title=f"{title} (imputation 1; the tables differ between imputations)"))
                continue
            pooled = _pool_rubin_table(group, dfcom)
            blocks.append(pooled if pooled is not None else _pool_summary_table(group))
        elif kind == "figure":
            blocks.append(b)
        elif kind in ("warning", "error"):
            blocks.append(b)
    base["blocks"] = blocks
    base["mi_pooled"] = {"m": m, "column": column}
    return base

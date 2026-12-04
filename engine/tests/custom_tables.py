"""Custom Tables: banner tables with nesting and significance letters (SPSS CTABLES).

Rows are categorical variables (stacked, or nested in one another) or scale
variables (summarised by mean, SD, median and n); columns are one or more
banner variables, side by side. Categorical cells show counts and column, row
or total percentages.

Significance letters follow SPSS's "compare column proportions" and "compare
column means": each banner category gets a letter (A, B, C, ...), and a cell
carries the letters of the columns it is significantly larger than.

* Proportions: two-sided z tests on the pooled proportion,
  z = (p1 - p2) / sqrt(p (1 - p) (1/n1 + 1/n2)).
* Means: two-sided t tests with the variance pooled over every column of the
  row (df = N - k), as SPSS does.
* Bonferroni adjustment over the k(k - 1)/2 pairs within each row (optional).

Columns with fewer than 2 cases, or proportions of 0 or 1 in both columns, are
not tested.
"""

from __future__ import annotations

import itertools
import math
import string
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from results import error_result, info, result, step, table


def _levels(s: pd.Series) -> list:
    vals = s.dropna().unique().tolist()
    try:
        return sorted(vals)
    except TypeError:
        return sorted(vals, key=str)


def _letters(k: int) -> list[str]:
    return list(string.ascii_uppercase[:k]) if k <= 26 else [f"C{i + 1}" for i in range(k)]


def _prop_letters(counts: np.ndarray, totals: np.ndarray, alpha: float, adjust: bool, letters: list[str]) -> list[str]:
    k = len(counts)
    pairs = k * (k - 1) // 2
    out = [""] * k
    for i, j in itertools.combinations(range(k), 2):
        n1, n2 = totals[i], totals[j]
        if n1 < 2 or n2 < 2:
            continue
        p1, p2 = counts[i] / n1, counts[j] / n2
        p = (counts[i] + counts[j]) / (n1 + n2)
        if p <= 0 or p >= 1:
            continue
        z = (p1 - p2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
        pv = 2 * stats.norm.sf(abs(z))
        if adjust:
            pv = min(1.0, pv * pairs)
        if pv < alpha:
            winner = i if p1 > p2 else j
            out[winner] += letters[j if winner == i else i]
    return out


def _mean_letters(groups: list[np.ndarray], alpha: float, adjust: bool, letters: list[str]) -> list[str]:
    k = len(groups)
    n = np.array([len(g) for g in groups])
    out = [""] * k
    ok = n >= 1
    dfe = int(n[ok].sum() - ok.sum())
    if dfe < 1:
        return out
    pooled = sum(((g - g.mean()) ** 2).sum() for g, good in zip(groups, ok) if good) / dfe
    if pooled <= 0:
        return out
    pairs = k * (k - 1) // 2
    for i, j in itertools.combinations(range(k), 2):
        if n[i] < 2 or n[j] < 2:
            continue
        diff = groups[i].mean() - groups[j].mean()
        t = diff / math.sqrt(pooled * (1 / n[i] + 1 / n[j]))
        pv = 2 * stats.t.sf(abs(t), dfe)
        if adjust:
            pv = min(1.0, pv * pairs)
        if pv < alpha:
            winner = i if diff > 0 else j
            out[winner] += letters[j if winner == i else i]
    return out


def _fmt(v: float, digits: int) -> str:
    return "—" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:.{digits}f}"


def custom_tables(df, dataset_id, rows=None, columns=None, scale=None, nesting="stacked", percent="column",
                  sig_test=True, alpha=0.05, adjust=True, totals=True, **_) -> dict:
    rows = [r for r in (rows or []) if r]
    scale = [s for s in (scale or []) if s]
    columns = [c for c in (columns or []) if c]
    if not columns:
        return error_result("custom_tables", "Choose at least one column (banner) variable.")
    if not rows and not scale:
        return error_result("custom_tables", "Choose row variables (categorical) or summary variables (scale).")
    for c in rows + columns + scale:
        if c not in df.columns:
            raise KeyError(f"Column not found: {c}")
    for c in scale:
        if not pd.api.types.is_numeric_dtype(df[c]):
            return error_result("custom_tables", f"'{c}' must be numeric to be summarised by its mean.")
    alpha = float(alpha)
    percent = str(percent)
    blocks: list[dict] = []
    keys = []
    for banner in columns:
        cats = _levels(df[banner])
        if len(cats) < 2:
            return error_result("custom_tables", f"The banner variable '{banner}' has fewer than two categories.")
        keys.append((banner, cats, _letters(len(cats))))
    header_note = "; ".join(f"{b}: " + ", ".join(f"{L} = {c}" for L, c in zip(letters, cats))
                            for b, cats, letters in keys)

    def banner_columns() -> list[dict]:
        cols = [{"name": "", "type": "str"}]
        for banner, cats, letters in keys:
            cols += [{"name": f"{banner}: {c} ({L})", "type": "str"} for c, L in zip(cats, letters)]
        if totals:
            cols.append({"name": "Total", "type": "str"})
        return cols

    # ── categorical rows ──────────────────────────────────────────────────
    if rows:
        if nesting == "nested" and len(rows) > 1:
            row_groups = [(" › ".join(rows), df[rows].astype(object).apply(
                lambda r: None if any(pd.isna(v) for v in r) else " › ".join(map(str, r)), axis=1))]
        else:
            row_groups = [(r, df[r]) for r in rows]
        data_rows = []
        for title, series in row_groups:
            cats_r = _levels(series)
            data_rows.append([f"**{title}**"] + [""] * (len(banner_columns()) - 1))
            for rc in cats_r:
                cells = [f"  {rc}"]
                for banner, cats, letters in keys:
                    keep = series.notna() & df[banner].notna()
                    tab = pd.crosstab(series[keep], df[banner][keep]).reindex(index=cats_r, columns=cats, fill_value=0)
                    col_tot = tab.sum(axis=0).to_numpy()
                    row_tot = tab.loc[rc].sum()
                    grand = tab.to_numpy().sum()
                    counts = tab.loc[rc].to_numpy()
                    marks = _prop_letters(counts, col_tot, alpha, adjust, letters) if sig_test else [""] * len(cats)
                    for j, n in enumerate(counts):
                        base = {"column": col_tot[j], "row": row_tot, "total": grand}.get(percent, col_tot[j])
                        pct = 100 * n / base if base else float("nan")
                        cells.append(f"{int(n)} ({_fmt(pct, 1)}%){(' ' + marks[j]) if marks[j] else ''}")
                if totals:
                    keep = series.notna()
                    n = int((series[keep] == rc).sum())
                    cells.append(f"{n} ({_fmt(100 * n / keep.sum(), 1)}%)")
                data_rows.append(cells)
        what = {"column": "column %", "row": "row %", "total": "% of the table"}.get(percent, "column %")
        foot = f"Count ({what})."
        if sig_test:
            foot += (f" Letters: the cell's proportion is significantly larger (p < {alpha:g}) than in the column with "
                     f"that letter; two-sided z tests on the pooled proportion"
                     + (", Bonferroni-adjusted within each row" if adjust else "") + ". " + header_note + ".")
        blocks.append(table("Custom Table", banner_columns(), data_rows, footnote=foot))

    # ── scale summaries ───────────────────────────────────────────────────
    if scale:
        data_rows = []
        for var in scale:
            data_rows.append([f"**{var}**"] + [""] * (len(banner_columns()) - 1))
            groups_by_banner = []
            for banner, cats, letters in keys:
                keep = df[var].notna() & df[banner].notna()
                groups_by_banner.append([df.loc[keep & (df[banner] == c), var].to_numpy(dtype=float) for c in cats])
            for stat in ("Mean", "SD", "Median", "n"):
                cells = [f"  {stat}"]
                for (banner, cats, letters), groups in zip(keys, groups_by_banner):
                    marks = (_mean_letters(groups, alpha, adjust, letters) if (sig_test and stat == "Mean")
                             else [""] * len(cats))
                    for g, mark in zip(groups, marks):
                        v = {"Mean": g.mean() if len(g) else float("nan"),
                             "SD": g.std(ddof=1) if len(g) > 1 else float("nan"),
                             "Median": float(np.median(g)) if len(g) else float("nan"), "n": len(g)}[stat]
                        cells.append(str(v) if stat == "n" else _fmt(v, 2) + ((" " + mark) if mark else ""))
                if totals:
                    allv = df[var].dropna().to_numpy(dtype=float)
                    v = {"Mean": allv.mean(), "SD": allv.std(ddof=1), "Median": float(np.median(allv)),
                         "n": len(allv)}[stat]
                    cells.append(str(v) if stat == "n" else _fmt(v, 2))
                data_rows.append(cells)
        foot = "Mean, SD, median and n by column."
        if sig_test:
            foot += (f" Letters: the mean is significantly larger (p < {alpha:g}) than in the column with that letter; "
                     "two-sided t tests with the variance pooled over the row's columns"
                     + (", Bonferroni-adjusted within each row" if adjust else "") + ". " + header_note + ".")
        blocks.append(table("Custom Table: Summaries", banner_columns(), data_rows, footnote=foot))

    blocks.append(info("Significance letters compare columns within one banner variable at a time, as SPSS's "
                       "Custom Tables do. Missing values are left out of each table separately."))
    steps = [
        step(1, "Cell counts and percentages", r"\%_{ij} = 100\, n_{ij} / n_{\cdot j} \quad (\text{column \%})"),
        step(2, "Compare column proportions (pooled z)",
             r"z = \frac{p_1 - p_2}{\sqrt{\bar p (1 - \bar p)(1/n_1 + 1/n_2)}}"),
        step(3, "Compare column means (pooled variance)",
             r"t = \frac{\bar y_1 - \bar y_2}{\sqrt{s_p^2 (1/n_1 + 1/n_2)}}, \quad df = N - k"),
        step(4, "Bonferroni within each row", r"p_{adj} = \min(1, p \cdot k(k-1)/2)"),
    ]
    return result("custom_tables", "Custom Tables", blocks, dataset_id=dataset_id, steps=steps)

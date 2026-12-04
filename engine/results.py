"""Result block model shared by all ported tests.

The engine never returns HTML. Every analysis produces a Result dict of
typed blocks (text, table, figure, callouts) rendered by the frontend.

Block kinds:
  text    {"type": "text", "content": str}
  table   {"type": "table", "title": str, "columns": [{"name", "type", "format"}],
           "data": [[...]], "cells": {"r,c": {"type", "format"}}?,
           "footnote": str|None, "style": str|None}
  figure  {"type": "figure", "title": str, "plotly": dict}
  info|success|warning|error  {"type": ..., "content": str}

Table cells hold raw values: numbers, p-values, [low, high] intervals, or
text (displayed verbatim). Formatting happens at render/export time in the
user's chosen style (APA, AMA, NEJM, exact): a cell's kind and format come
from its column ("type": "float"|"int"|"pvalue"|"ci", "format": ".3f") or,
in mixed columns such as Metric/Value tables, from the sparse "cells" map.
Builders keep writing display text with format_p_value(), num() and ci():
those return strings that remember their number, and table() stores the
number. format_cell() is the Python twin of the frontend's formatter.
"""

from __future__ import annotations

import math
import numbers
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import plotly.graph_objects as go


# Shared qualitative palette used for every chart, so grouped traces (boxes,
# violins, bars, …) are consistently "colored by group" across the app.
CHART_PALETTE = [
    "#4C78A8",  # blue
    "#F58518",  # orange
    "#54A24B",  # green
    "#E45756",  # red
    "#72B7B2",  # teal
    "#B279A2",  # purple
    "#EECA3B",  # yellow
    "#9D755D",  # brown
    "#FF9DA6",  # pink
    "#BAB0AC",  # gray
]


def group_color(i: int) -> str:
    return CHART_PALETTE[i % len(CHART_PALETTE)]


def group_colors(n: int) -> list[str]:
    return [group_color(i) for i in range(n)]


def text(content: str) -> dict[str, Any]:
    return {"type": "text", "content": content}


class Formatted(str):
    """Display text that remembers the number it shows.

    format_p_value(), num() and ci() return these: in a sentence they are the
    formatted text, and in a table table() keeps the number instead, so the
    frontend can format it in the user's style and copy/export full precision.
    """

    def __new__(cls, text: str, value: Any = None, kind: str = "float", fmt: str | None = None):
        obj = super().__new__(cls, text)
        obj.value, obj.kind, obj.fmt = value, kind, fmt
        return obj

    def __getnewargs__(self):  # pickle / deepcopy
        return str(self), self.value, self.kind, self.fmt

    def meta(self) -> dict[str, str]:
        return {"type": self.kind, **({"format": self.fmt} if self.fmt else {})}


def _finite(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def num(x: Any, fmt: str = ".4f") -> str:
    """A number for display (e.g. ".4f", ".3g", "d", ".1%"); "—" when missing."""
    v = _finite(x)
    if v is None:
        try:
            if math.isinf(float(x)):
                return "∞" if float(x) > 0 else "−∞"
        except (TypeError, ValueError):
            pass
        return "—"
    if fmt == "d":
        n = int(round(v))
        return Formatted(str(n), n, "int")
    return Formatted(format(v, fmt), v, "float", fmt)


def ci(low: Any, high: Any, fmt: str = ".4f") -> str:
    """An interval "[low, high]" for display; kept as [low, high] in tables."""
    lo, hi = _finite(low), _finite(high)
    if lo is None or hi is None:
        return f"[{num(low, fmt)}, {num(high, fmt)}]"
    return Formatted(f"[{format(lo, fmt)}, {format(hi, fmt)}]", [lo, hi], "ci", fmt)


_P_COLUMN = re.compile(r"^(p|p[- _]?value|sig\.?|asymp\. sig\.?|significance|p adj\.?|adjusted p)$", re.I)


def _raw_cells(columns: list[dict], data: list[list[Any]]) -> tuple[list[list[Any]], dict[str, dict]]:
    """Replace Formatted cells by their values; return the rows and the sparse cell formats.

    A column whose formatted cells all share one format takes that format
    (blank text cells become empty); otherwise each formatted cell keeps its
    own entry, keyed "row,col". Integers in text columns are marked "int".
    """
    def is_number(v):
        return isinstance(v, numbers.Real) and not isinstance(v, (bool, Formatted))

    rows = [list(r) for r in data]
    cells: dict[str, dict] = {}
    for j, col in enumerate(columns):
        metas = {i: row[j].meta() for i, row in enumerate(rows)
                 if j < len(row) and isinstance(row[j], Formatted) and row[j].value is not None}
        raw_numbers = any(j < len(row) and is_number(row[j]) for row in rows)
        kinds = {tuple(sorted(m.items())) for m in metas.values()}
        if metas and len(kinds) == 1 and not raw_numbers:
            meta = next(iter(metas.values()))
            col["type"] = meta["type"]
            if "format" in meta:
                col["format"] = meta["format"]
            else:
                col.pop("format", None)
            for row in rows:
                if j < len(row) and isinstance(row[j], str) and row[j] == "":
                    row[j] = None
        else:
            for i, meta in metas.items():
                cells[f"{i},{j}"] = meta
            if col.get("type") in ("str", "text", None):
                for i, row in enumerate(rows):
                    v = row[j] if j < len(row) else None
                    if isinstance(v, numbers.Integral) and is_number(v) and f"{i},{j}" not in cells:
                        cells[f"{i},{j}"] = {"type": "int"}
        for row in rows:
            if j < len(row) and isinstance(row[j], Formatted):
                row[j] = row[j].value if row[j].value is not None else str(row[j])
        if col.get("type") == "float" and _P_COLUMN.match(str(col.get("name", "")).strip()):
            col["type"] = "pvalue"
            col.pop("format", None)
    return rows, cells


def insert_row(block: dict[str, Any], index: int, row: list[Any]) -> None:
    """Insert a row into a built table, keeping the per-cell formats aligned."""
    rows, cells = _raw_cells([dict(c) for c in block["columns"]], [row])
    block["data"].insert(index, rows[0])
    shifted = {}
    for key, meta in (block.get("cells") or {}).items():
        r, c = (int(x) for x in key.split(","))
        shifted[f"{r + 1 if r >= index else r},{c}"] = meta
    for key, meta in cells.items():
        shifted[f"{index},{key.split(',')[1]}"] = meta
    if shifted:
        block["cells"] = shifted


def table(
    title: str,
    columns: list[dict[str, str]],
    data: list[list[Any]],
    footnote: str | None = None,
    style: str | None = "apa",
) -> dict[str, Any]:
    columns = [dict(c) for c in columns]
    rows, cells = _raw_cells(columns, data)
    block = {
        "type": "table",
        "title": title,
        "columns": columns,
        "data": rows,
        "footnote": footnote,
        "style": style,
    }
    if cells:
        block["cells"] = cells
    return block


# ── render-time formatting (the frontend's tableUtils.ts mirrors this) ──────
#
# Rounding is half-up on the exact binary value, as JavaScript's toFixed()
# and toExponential() do, so the app and its exports show the same digits.
# shared/format_vectors.json pins both implementations to the same outputs.

NUMBER_STYLES = ("apa", "ama", "nejm", "exact")
_FMT = re.compile(r"^(,?)\.(\d+)([fg%])$")


def _fixed(v: float, decimals: int) -> str:
    q = Decimal(abs(v)).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    text = f"{q:f}"
    return ("-" if v < 0 and q != 0 else "") + text


def _general(v: float, digits: int) -> str:
    """Python's "g" presentation (significant digits, trailing zeros removed)."""
    digits = max(digits, 1)
    if v == 0:
        return "0"
    d = Decimal(abs(v))
    exp = d.adjusted()
    q = d.quantize(Decimal(1).scaleb(exp - digits + 1), rounding=ROUND_HALF_UP)
    if q.adjusted() > exp:  # rounded up to the next power of ten
        exp += 1
        q = d.quantize(Decimal(1).scaleb(exp - digits + 1), rounding=ROUND_HALF_UP)
    sign = "-" if v < 0 else ""
    if -4 <= exp < digits:
        text = f"{q:f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return sign + text
    mantissa = f"{q.scaleb(-exp):f}"
    if "." in mantissa:
        mantissa = mantissa.rstrip("0").rstrip(".")
    return f"{sign}{mantissa}e{'-' if exp < 0 else '+'}{abs(exp):02d}"


def _grouped(text: str) -> str:
    sign, rest = ("-", text[1:]) if text.startswith("-") else ("", text)
    whole, dot, frac = rest.partition(".")
    whole = f"{int(whole):,}" if whole.isdigit() else whole
    return sign + whole + dot + frac


def format_number(v: float, fmt: str | None = None, style: str = "apa") -> str:
    if v == 0:
        v = 0.0  # no "-0"
    if style == "exact":
        return _general(v, 15)
    fmt = fmt or ".3f"
    if fmt == "d":
        return _fixed(v, 0)
    m = _FMT.match(fmt)
    if not m:
        return _general(v, 15)
    comma, n, kind = m.group(1), int(m.group(2)), m.group(3)
    if kind == "f":
        out = _fixed(v, n)
    elif kind == "g":
        out = _general(v, n or 1)
    else:
        out = _fixed(v * 100, n) + "%"
    return _grouped(out) if comma and kind == "f" else out


def format_p(p: float, style: str = "apa") -> str:
    """A p-value in a table, per style (no "p =" prefix; that is the column's job).

    apa:  APA 7 — 3 decimals, no leading zero, "< .001".
    ama:  AMA/JAMA — 2 decimals, 3 below .01, "< .001", "> .99", no leading zero.
    nejm: NEJM — as AMA but with the leading zero ("<0.001", "0.04").
    exact: 4 significant digits.
    """
    if style == "exact":
        # A p of exactly 0 is underflow, not certainty.
        return _general(p, 4) if p > 0 else "< 2.2e-308"
    if style == "nejm":
        if p < 0.001:
            return "<0.001"
        if p > 0.99:
            return ">0.99"
        return _fixed(p, 3 if p < 0.01 else 2)
    if p < 0.001:
        return "< .001"
    if style == "ama":
        if p > 0.99:
            return "> .99"
        text = _fixed(p, 3 if p < 0.01 else 2)
    else:
        text = _fixed(p, 3)
    return text[1:] if text.startswith("0.") else text


def format_cell(value: Any, column: dict | None = None, meta: dict | None = None,
                style: str = "apa") -> str:
    """Display text for one table cell (the frontend's formatCell)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    kind = (meta or {}).get("type") or (column or {}).get("type")
    fmt = (meta or {}).get("format") or (column or {}).get("format")
    if isinstance(value, (list, tuple)):
        if len(value) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in value):
            return f"[{format_number(value[0], fmt, style)}, {format_number(value[1], fmt, style)}]"
        return str(value)
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            return ""
        # Raw p-values in a float column named like one (results saved before
        # p-value columns had their own type) are p-values too.
        if kind == "pvalue" or (not meta and kind == "float"
                                and _P_COLUMN.match(str((column or {}).get("name", "")).strip())):
            return format_p(value, style)
        if kind == "int":
            return _fixed(value, 0) if value != 0 else "0"
        return format_number(value, fmt, style)
    return str(value)


def table_text(block: dict, style: str = "apa") -> list[list[str]]:
    """A table block's cells as display text: header row first."""
    cells = block.get("cells") or {}
    columns = block.get("columns") or []
    out = [[str(c.get("name", "")) for c in columns]]
    for i, row in enumerate(block.get("data") or []):
        out.append([format_cell(v, columns[j] if j < len(columns) else None, cells.get(f"{i},{j}"), style)
                    for j, v in enumerate(row)])
    return out


def _sanitize_nan(obj):
    """Recursively normalize values for JSON safety:
    - NaN/Inf floats -> None
    - numpy arrays -> plain Python lists (recursively sanitized)
    - numpy scalars -> plain Python scalars
    """
    import math

    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    try:
        import numpy as np

        if isinstance(obj, np.ndarray):
            return [_sanitize_nan(v) for v in obj.tolist()]
        if isinstance(obj, np.generic):
            return _sanitize_nan(obj.item())
    except ImportError:
        pass
    if isinstance(obj, dict):
        return {k: _sanitize_nan(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_nan(v) for v in obj]
    return obj


def figure(title: str, fig: go.Figure) -> dict[str, Any]:
    # Default qualitative colorway so traces without an explicit color are
    # colored by group.
    if not fig.layout.colorway:
        fig.update_layout(colorway=list(CHART_PALETTE))
    from figure_reduce import reduce_figure

    # Large datasets: summaries instead of every point (figure_reduce.py).
    return {"type": "figure", "title": title, "plotly": _sanitize_nan(reduce_figure(fig.to_dict()))}


def image(title: str, base64_data: str, mime: str = "image/png",
          caption: str | None = None) -> dict[str, Any]:
    """A base64-encoded raster image block (e.g. a robvis figure)."""
    return {
        "type": "image",
        "title": title,
        "base64": base64_data,
        "mime": mime,
        "caption": caption,
    }


def callout(kind: str, content: str) -> dict[str, Any]:
    return {"type": kind, "content": content}


def info(content: str) -> dict[str, Any]:
    return callout("info", content)


def success(content: str) -> dict[str, Any]:
    return callout("success", content)


def warning(content: str) -> dict[str, Any]:
    return callout("warning", content)


def error(content: str) -> dict[str, Any]:
    return callout("error", content)


def step(
    num: int,
    title: str,
    formula: str | None = None,
    subresult: str | None = None,
    table: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One entry of a step-by-step derivation (rendered by the frontend).

    `formula` is raw LaTeX (the frontend wraps it in math delimiters); `table`
    is a light `{columns: [str], data: [[...]]}` payload.
    """
    out: dict[str, Any] = {"num": num, "title": title}
    if formula is not None:
        out["formula"] = formula
    if subresult is not None:
        out["subresult"] = subresult
    if table is not None:
        out["table"] = table
    return out


def result(
    test_id: str,
    title: str,
    blocks: list[dict[str, Any]],
    dataset_id: str | None = None,
    citations: list[str] | None = None,
    steps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "test_id": test_id,
        "title": title,
        "dataset_id": dataset_id,
        "blocks": blocks,
        "citations": citations or [],
        "steps": steps or [],
    }


def error_result(test_id: str, message: str) -> dict[str, Any]:
    return result(
        test_id,
        "Error",
        [error(message)],
    )


def anova_table(ss_between, ss_within, df_between, df_within, f, p, eta2=None,
                title: str = "ANOVA") -> dict[str, Any]:
    """Standard one-way ANOVA table: Source, SS, df, MS, F, p (full-precision cells)."""
    def as_float(x):
        try:
            return None if x is None else float(x)
        except (TypeError, ValueError):
            return None

    ss_b, ss_w = as_float(ss_between), as_float(ss_within)
    df_b, df_w = int(df_between), int(df_within)
    ms_b = ss_b / df_b if ss_b is not None and df_b > 0 else None
    ms_w = ss_w / df_w if ss_w is not None and df_w > 0 else None
    ss_t = ss_b + ss_w if ss_b is not None and ss_w is not None else None
    eta = as_float(eta2)
    return table(
        title,
        [{"name": "Source", "type": "str"},
         {"name": "Sum of Squares", "type": "float", "format": ".4f"},
         {"name": "df", "type": "int"},
         {"name": "Mean Square", "type": "float", "format": ".4f"},
         {"name": "F", "type": "float", "format": ".4f"},
         {"name": "p-value", "type": "str"}],
        [["Between groups", ss_b, df_b, ms_b, as_float(f), format_p_value(as_float(p))],
         ["Within groups", ss_w, df_w, ms_w, None, ""],
         ["Total", ss_t, df_b + df_w, None, None, ""]],
        footnote=f"η² = {eta:.3f} (SS between / SS total)." if eta is not None else None,
    )


def format_p_value(p: float) -> str:
    """Single shared p-value formatter (thresholds suppress 0.000).

    The text is for sentences; in a table the cell keeps the exact p and the
    frontend formats it in the user's style (see Formatted).
    """
    v = _finite(p)
    if v is None:
        return "—"
    if v < 0.0001:
        text = "p < .0001"
    elif v < 0.001:
        text = f"p = {v:.4f}"
    else:
        text = f"p = {v:.3f}"
    return Formatted(text, v, "pvalue")

"""RevMan-compatible CSV import/export for meta-analysis study tables.

RevMan 5 Data & Analyses CSV layouts supported:
  * Dichotomous:      Study, Experimental events, Experimental total,
                      Control events, Control total
  * Continuous:       Study, Experimental mean, Experimental SD, Experimental total,
                      Control mean, Control SD, Control total
  * Generic inverse:  Study, Effect, SE            (and Effect + CI low/high)
  * Proportion / rate: Study, Events, Total / Person-time

The column names mirror the study-table modes used by the Meta-Analysis page
(``engine/data/meta_methods.json``), so an export can be re-imported verbatim.
"""

from __future__ import annotations

import csv
import io
from typing import Any

# mode id -> (revman headers, meta columns) for the dialysed study tables.
_EXPORT = {
    "events_total": (
        ["Study", "Experimental events", "Experimental total",
         "Control events", "Control total"],
        ["label", "ai", "n1i", "ci", "n2i"]),
    "mean_sd_2": (
        ["Study", "Experimental mean", "Experimental SD", "Experimental total",
         "Control mean", "Control SD", "Control total"],
        ["label", "m1i", "sd1i", "n1i", "m2i", "sd2i", "n2i"]),
    "mean_sd_1": (
        ["Study", "Mean", "SD", "Total"],
        ["label", "mi", "sdi", "ni"]),
    "proportion": (
        ["Study", "Events", "Total"],
        ["label", "xi", "ni"]),
    "rate": (
        ["Study", "Events", "Person-time"],
        ["label", "xi", "ti"]),
    "rate_compare": (
        ["Study", "Experimental events", "Experimental person-time",
         "Control events", "Control person-time"],
        ["label", "x1i", "t1i", "x2i", "t2i"]),
    "generic": (
        ["Study", "Effect", "SE"],
        ["label", "yi", "se"]),
    "effect_ci": (
        ["Study", "Effect", "CI low", "CI high"],
        ["label", "effect", "ci_low", "ci_high"]),
}


def mode_from_columns(data: dict[str, Any]) -> str | None:
    cols = set(data.keys())
    for mode, (_headers, meta_cols) in _EXPORT.items():
        if set(meta_cols) <= cols:
            return mode
    return None


def export_csv(request: dict[str, Any]) -> dict[str, str]:
    data = request.get("data") or {}
    mode = mode_from_columns(data)
    if mode is None:
        # Fall back to a generic effect + SE table.
        mode = "generic" if "se" in data else "effect_ci"
    headers, meta_cols = _EXPORT[mode]
    n = len(data.get("label") or data.get(meta_cols[1], []) or [])
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for i in range(n):
        row = []
        for col in meta_cols:
            vals = data.get(col) or []
            row.append("" if i >= len(vals) or vals[i] is None else vals[i])
        writer.writerow(row)
    label = (request.get("title") or "meta-analysis").strip() or "meta-analysis"
    safe = "".join(c if c.isalnum() or c in "-_ " else "_" for c in label)
    return {"filename": f"revman_{safe.strip().replace(' ', '_')}.csv",
            "csv": buf.getvalue()}


_IMPORT_ALIASES = {
    "study": "label", "trial": "label", "label": "label",
    "experimental events": "ai", "exp events": "ai", "events1": "ai",
    "experimental total": "n1i", "exp total": "n1i", "total1": "n1i",
    "control events": "ci", "ctrl events": "ci", "events2": "ci",
    "control total": "n2i", "ctrl total": "n2i", "total2": "n2i",
    "experimental mean": "m1i", "mean1": "m1i",
    "experimental sd": "sd1i", "sd1": "sd1i",
    "control mean": "m2i", "mean2": "m2i",
    "control sd": "sd2i", "sd2": "sd2i",
    "mean": "mi", "sd": "sdi", "total": "ni",
    "events": "xi", "person-time": "ti", "person time": "ti",
    "effect": "effect", "estimate": "effect",
    "se": "se", "standard error": "se",
    "ci low": "ci_low", "lower ci": "ci_low", "ci_lower": "ci_low",
    "ci high": "ci_high", "upper ci": "ci_high", "ci_upper": "ci_high",
}


def _detect_mode(meta_cols: set[str]) -> str:
    for mode, (_h, cols) in _EXPORT.items():
        if set(cols) <= meta_cols:
            return mode
    return "generic"


def parse_csv(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if not text:
        raise ValueError("No CSV content supplied.")
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if any(str(c).strip() for c in r)]
    if not rows:
        raise ValueError("CSV has no data rows.")
    header = [str(c).strip().lower() for c in rows[0]]
    mapped = [_IMPORT_ALIASES.get(h, h.replace(" ", "_")) for h in header]
    data: dict[str, list[str]] = {m: [] for m in mapped}
    for raw in rows[1:]:
        for i, cell in enumerate(raw):
            if i < len(mapped):
                data[mapped[i]].append(str(cell).strip())
    if "label" not in data:
        data["label"] = [f"Study {i + 1}" for i in range(len(rows) - 1)]
    mode = _detect_mode(set(data.keys()))
    return {"mode": mode, "data": data, "n": len(rows) - 1}

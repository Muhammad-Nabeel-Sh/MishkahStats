"""Result block model shared by all ported tests.

The engine never returns HTML. Every analysis produces a Result dict of
typed blocks (text, table, figure, callouts) rendered by the frontend.

Block kinds:
  text    {"type": "text", "content": str}
  table   {"type": "table", "title": str, "columns": [{"name", "type", "format"}],
           "data": [[...]], "footnote": str|None, "style": str|None}
  figure  {"type": "figure", "title": str, "plotly": dict}
  info|success|warning|error  {"type": ..., "content": str}

Table cells may be numbers (formatted per column `format`, e.g. ".3f")
or pre-formatted strings (displayed verbatim).
"""

from __future__ import annotations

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


def table(
    title: str,
    columns: list[dict[str, str]],
    data: list[list[Any]],
    footnote: str | None = None,
    style: str | None = "apa",
) -> dict[str, Any]:
    return {
        "type": "table",
        "title": title,
        "columns": columns,
        "data": data,
        "footnote": footnote,
        "style": style,
    }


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
    return {"type": "figure", "title": title, "plotly": _sanitize_nan(fig.to_dict())}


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


def format_p_value(p: float) -> str:
    """Single shared p-value formatter (APA-style, thresholds suppress 0.000)."""
    import numpy as _np

    if p is None or (isinstance(p, float) and _np.isnan(p)):
        return "—"
    if p < 0.0001:
        return "p < .0001"
    if p < 0.001:
        return f"p = {p:.4f}"
    return f"p = {p:.3f}"

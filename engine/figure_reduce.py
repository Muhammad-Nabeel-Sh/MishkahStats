"""Keep figures of large datasets small: summaries instead of every point.

A box plot of a million values needs five numbers per group, not the million;
a histogram needs its bin counts. Traces with more than ``LIMIT`` values are
replaced by what the chart actually draws:

* box and violin traces -> precomputed boxes (quartiles, Tukey fences, mean);
  outlying points are not drawn;
* histograms -> bars of the binned counts (same bins plotly would choose by
  default, Freedman-Diaconis, capped at 200), honouring ``histnorm``;
* scatter traces -> an evenly spaced subset of ``LIMIT`` points, which keeps the
  shape of lines and the spread of point clouds.

Each reduced figure says so in a note under the plot.
"""

from __future__ import annotations

import base64
from typing import Any

import numpy as np

LIMIT = 20_000


def _values(v: Any) -> np.ndarray | None:
    if v is None:
        return None
    if isinstance(v, dict) and "bdata" in v:
        arr = np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v.get("dtype", "f8")))
        shape = v.get("shape")
        if shape:
            arr = arr.reshape([int(s) for s in str(shape).split(",")])
        return arr
    if isinstance(v, (list, tuple, np.ndarray)):
        return np.asarray(v, dtype=object)
    return None


def _numeric(a: np.ndarray) -> np.ndarray:
    return np.asarray(a, dtype=float)


def _box_stats(y: np.ndarray) -> dict[str, float]:
    y = y[np.isfinite(y)]
    q1, med, q3 = np.percentile(y, [25, 50, 75])  # linear interpolation, as plotly's default
    iqr = q3 - q1
    lo = y[y >= q1 - 1.5 * iqr].min()
    hi = y[y <= q3 + 1.5 * iqr].max()
    return {"q1": float(q1), "median": float(med), "q3": float(q3), "lowerfence": float(lo),
            "upperfence": float(hi), "mean": float(y.mean())}


def _reduce_box(trace: dict) -> bool:
    horizontal = trace.get("orientation") == "h"
    val_key, cat_key = ("x", "y") if horizontal else ("y", "x")
    values = _values(trace.get(val_key))
    if values is None or len(values) <= LIMIT:
        return False
    values = _numeric(values)
    cats = _values(trace.get(cat_key))
    groups: list[tuple[Any, np.ndarray]]
    if cats is not None and len(cats) == len(values):
        keys = list(dict.fromkeys(cats.tolist()))
        cat_arr = np.asarray(cats.tolist(), dtype=object)
        groups = [(k, values[cat_arr == k]) for k in keys]
    else:
        groups = [(trace.get("name") or trace.get(cat_key + "0") or 0, values)]
    stats = [_box_stats(v) for _, v in groups]
    new = {k: v for k, v in trace.items() if k not in (val_key, cat_key, "boxpoints", "jitter", "pointpos",
                                                      "points", "box", "meanline", "side", "spanmode", "bandwidth")}
    new["type"] = "box"
    new[cat_key] = [g for g, _ in groups]
    for key in ("q1", "median", "q3", "lowerfence", "upperfence", "mean"):
        new[key] = [s[key] for s in stats]
    new["boxpoints"] = False
    if horizontal:
        new["orientation"] = "h"
    trace.clear()
    trace.update(new)
    return True


def _reduce_histogram(trace: dict) -> bool:
    horizontal = "y" in trace and "x" not in trace
    key = "y" if horizontal else "x"
    values = _values(trace.get(key))
    if values is None or len(values) <= LIMIT:
        return False
    values = _numeric(values)
    values = values[np.isfinite(values)]
    nbins = trace.get("nbinsx" if not horizontal else "nbinsy")
    edges = np.histogram_bin_edges(values, bins=int(nbins) if nbins else "fd")
    if len(edges) > 201:
        edges = np.histogram_bin_edges(values, bins=200)
    counts, edges = np.histogram(values, bins=edges)
    width = np.diff(edges)
    norm = trace.get("histnorm") or ""
    heights = counts.astype(float)
    if norm == "probability":
        heights = heights / counts.sum()
    elif norm == "percent":
        heights = 100 * heights / counts.sum()
    elif norm == "density":
        heights = heights / width
    elif norm == "probability density":
        heights = heights / (counts.sum() * width)
    centers = (edges[:-1] + edges[1:]) / 2
    keep = {k: v for k, v in trace.items() if k in ("name", "marker", "opacity", "legendgroup", "showlegend",
                                                    "xaxis", "yaxis", "hovertemplate")}
    trace.clear()
    trace.update(keep)
    trace.update({"type": "bar", ("y" if horizontal else "x"): centers.tolist(),
                  ("x" if horizontal else "y"): heights.tolist(), "width": width.tolist()})
    if horizontal:
        trace["orientation"] = "h"
    return True


def _reduce_scatter(trace: dict) -> bool:
    x, y = _values(trace.get("x")), _values(trace.get("y"))
    n = max(len(x) if x is not None else 0, len(y) if y is not None else 0)
    if n <= LIMIT:
        return False
    idx = np.unique(np.round(np.linspace(0, n - 1, LIMIT)).astype(int))
    for key in ("x", "y", "text", "customdata", "hovertext"):
        arr = _values(trace.get(key))
        if arr is not None and len(arr) == n:
            trace[key] = arr[idx].tolist()
    marker = trace.get("marker")
    if isinstance(marker, dict):
        for key in ("color", "size", "symbol"):
            arr = _values(marker.get(key))
            if arr is not None and len(arr) == n:
                marker[key] = arr[idx].tolist()
    return True


def reduce_figure(fig: dict) -> dict:
    """Reduce oversized traces in place; return the figure."""
    notes = []
    for trace in fig.get("data") or []:
        kind = trace.get("type") or "scatter"
        if kind in ("box", "violin") and _reduce_box(trace):
            notes.append("boxes drawn from summary statistics" + (" (violins as boxes)" if kind == "violin" else ""))
        elif kind == "histogram" and _reduce_histogram(trace):
            notes.append("histograms drawn from binned counts")
        elif kind in ("scatter", "scattergl") and _reduce_scatter(trace):
            notes.append(f"scatter plots thinned to {LIMIT:,} evenly spaced points")
    if notes:
        layout = fig.setdefault("layout", {})
        annotations = list(layout.get("annotations") or [])
        annotations.append({"text": "Large data: " + "; ".join(dict.fromkeys(notes)) + ".", "showarrow": False,
                            "xref": "paper", "yref": "paper", "x": 0, "y": -0.18, "xanchor": "left",
                            "font": {"size": 10}})
        layout["annotations"] = annotations
    return fig

"""Interactive Graph Builder compute engine — pure chart construction.

Faithful port of the original Streamlit ``features/graph_builder.py``
``_make_chart`` pipeline into engine-local pure functions. No ``streamlit``
dependency: every function here takes a pandas DataFrame and returns plain
Python/Plotly objects that the FastAPI layer serializes to JSON.

The frontend (Graph Builder page) supplies:
  * ``df``             — the user's data (uploaded or built-in / current)
  * ``graph_type``     — one of GRAPH_TYPES
  * ``mapping``        — {x, y, y2, z, color, facet, size}
  * ``opts``           — every styling/overlay option
and receives back a Plotly figure dict plus optional per-chart metadata.
"""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats as scipy_stats

from graph_builder_extra import EXTRA_CHARTS, ChartError  # noqa: F401  (ChartError re-exported)
from results import _sanitize_nan  # noqa: F401  (reused for JSON safety)

# ── Chart taxonomy: grouped by analytical objective ──────────────────────

CHART_CATEGORIES = [
    "Distribution",
    "Comparison",
    "Relationship",
    "Composition",
    "Multivariate",
    "Time Series",
    "Clinical / Diagnostic",
    "Quality / SPC",
]

CHARTS_BY_CATEGORY = {
    "Distribution": [
        "Histogram", "Box Plot", "Violin Plot", "Density Plot",
        "ECDF Plot", "Q-Q Plot", "Ridgeline Plot", "Individual Value Plot",
    ],
    "Comparison": [
        "Bar Chart", "Stacked Bar Chart", "Dot Plot",
        "Funnel Chart", "Radar / Spider Chart",
        "Pareto Chart", "Interval Plot",
    ],
    "Relationship": [
        "Scatter Plot", "Line Plot", "Bubble Plot",
        "Scatterplot Matrix (SPLOM)", "Contour Plot",
        "3D Scatter Plot", "Hexbin Plot",
        "Marginal Plot", "Dual Y-axis Combo",
    ],
    "Composition": [
        "Pie Chart", "Area Chart",
        "Sunburst", "Treemap", "Waterfall Chart",
    ],
    "Multivariate": [
        "Heatmap", "Correlation Heatmap",
        "Parallel Coordinates", "Parallel Categories",
        "Correlogram",
    ],
    "Time Series": [
        "Time Series Plot", "Run Chart",
    ],
    "Quality / SPC": [
        "Pareto Chart",
    ],
}

# Charts defined in graph_builder_extra join the category they declare.
for _name, _spec in EXTRA_CHARTS.items():
    CHARTS_BY_CATEGORY.setdefault(_spec["category"], []).append(_name)

GRAPH_TYPES = sum(CHARTS_BY_CATEGORY.values(), [])

SCALE_OPTIONS = ["linear", "log", "ln", "square root", "reversed"]
TICK_FORMATS = ["none", "comma", "percent", "scientific"]
LEGEND_POSITIONS = ["top", "bottom", "left", "right", "none"]
COLOR_PALETTES = {
    "Plotly": px.colors.qualitative.Plotly,
    "D3": px.colors.qualitative.D3,
    "G10": px.colors.qualitative.G10,
    "T10": px.colors.qualitative.T10,
    "Alphabet": px.colors.qualitative.Alphabet,
    "Dark2": px.colors.qualitative.Dark2,
    "Pastel1": px.colors.qualitative.Pastel1,
    "Set1": px.colors.qualitative.Set1,
    "Set2": px.colors.qualitative.Set2,
    "Bold": px.colors.qualitative.Bold,
}
COLORSCALES = ["Viridis", "Plasma", "Inferno", "Magma", "RdBu", "Blues", "Greens", "YlOrRd", "Portland", "Electric"]

AGGREGATIONS = [None, "Mean", "Sum", "Count", "Median", "Min", "Max"]

# Chart types that may pre-aggregate data. Dot Plot and Interval Plot compute
# their own group summaries from the raw rows, so pre-aggregating them would
# leave one value per group and nothing to summarise.
CAN_AGGREGATE = {"Bar Chart", "Line Plot"}

MISSING_LABEL = "(missing)"

# A numeric variable with at most this many distinct values is treated as a
# set of groups (coded arms, sites, visits) when used for Color by / Facet by.
MAX_NUMERIC_GROUPS = 12
MAX_COLOR_GROUPS = 50
MAX_FACETS = 12
FACET_WRAP = 3
# Charts that can shade by a continuous variable instead of grouping by it.
CONTINUOUS_COLOR_CHARTS = {"Scatter Plot", "Bubble Plot", "3D Scatter Plot",
                           "Parallel Coordinates", "Parallel Categories"}


# Charts with a numeric x-y plane where a fitted curve is meaningful.
TREND_CHARTS = {"Scatter Plot", "Line Plot", "Bubble Plot", "Area Chart", "Marginal Plot",
                "Time Series Plot", "Run Chart"}
# Charts without ordinary x/y axes: reference, mean and median lines are skipped.
NON_CARTESIAN = {"Pie Chart", "Sunburst", "Treemap", "Radar / Spider Chart",
                 "Parallel Coordinates", "Parallel Categories", "3D Scatter Plot",
                 "Scatterplot Matrix (SPLOM)", "Correlation Heatmap", "Correlogram", "Heatmap"}
REFLINE_CHARTS = set(GRAPH_TYPES) - NON_CARTESIAN - set(EXTRA_CHARTS) - {
    "Ridgeline Plot", "Funnel Chart", "Waterfall Chart", "Pareto Chart", "Dot Plot"}



def _trend_confidence_band(band, x_new):
    """Pointwise 95% confidence band for the mean of a least-squares trend.

    ``band`` is (design, x, response, log_response): the trend is the OLS fit of
    ``response`` on ``design(x)``. Returns (lower, upper) at ``x_new`` on the y
    scale, or None when the fit has no residual degrees of freedom.
    """
    if band is None:
        return None
    design, x_fit, r_fit, log_resp = band
    X = design(np.asarray(x_fit, dtype=float))
    n, p = X.shape
    if n <= p:
        return None
    beta, *_ = np.linalg.lstsq(X, r_fit, rcond=None)
    resid = r_fit - X @ beta
    s2 = float(resid @ resid) / (n - p)
    xtx_inv = np.linalg.pinv(X.T @ X)
    X0 = design(np.asarray(x_new, dtype=float))
    fit = X0 @ beta
    se = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", X0, xtx_inv, X0) * s2, 0.0))
    t = scipy_stats.t.ppf(0.975, n - p)
    lo, hi = fit - t * se, fit + t * se
    if log_resp:
        lo, hi = np.exp(lo), np.exp(hi)
    return lo, hi

def _linked(df, opts):
    """The rows with their table position (``__row__``) for linked brushing: the
    index, which the chart's row filters keep. Sampled previews have no positions."""
    if opts.get("_sampled") or opts.get("_no_link"):
        return df
    return df.assign(__row__=np.asarray(df.index, dtype=np.int64))


def _numeric_cols(df) -> list:
    """Every numeric column, whatever its width (int8..int64, float32/64)."""
    return [c for c in df.columns
            if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]


def _is_num(df, col) -> bool:
    return (bool(col) and col in df.columns and pd.api.types.is_numeric_dtype(df[col])
            and not pd.api.types.is_bool_dtype(df[col]))


def _is_ordered_axis(df, col) -> bool:
    return bool(col) and col in df.columns and (
        _is_num(df, col) or pd.api.types.is_datetime64_any_dtype(df[col]))


def _fill_missing(df, cols):
    """Give missing category values an explicit level so hierarchical and
    grouped charts keep those rows instead of crashing on None."""
    cols = [c for c in dict.fromkeys(cols)
            if c and c in df.columns and not _is_ordered_axis(df, c) and df[c].isna().any()]
    if not cols:
        return df
    df = df.copy()
    for c in cols:
        df[c] = df[c].astype(object).where(df[c].notna(), MISSING_LABEL)
    return df


def _points_opt(value, default="outliers"):
    """The UI sends the string "false"; Plotly needs the boolean."""
    if value in (False, "false", "False", "none"):
        return False
    return value or default


# Charts that accept several (X, Y) column pairs as separate series via
# ``mapping["series"]``. The pairs are stacked into one long frame with a
# series column, so every other option applies unchanged.
# The axes each series supplies, per chart: an (X, Y) pair for most charts,
# an (X, Y, Z) triple for 3-D, and just a Y column for box and violin plots,
# where the series themselves become the categories on the X axis.
SERIES_AXES = {
    "Scatter Plot": ["x", "y"],
    "Line Plot": ["x", "y"],
    "Area Chart": ["x", "y"],
    "Bar Chart": ["x", "y"],
    "Stacked Bar Chart": ["x", "y"],
    "Bubble Plot": ["x", "y"],
    "3D Scatter Plot": ["x", "y", "z"],
    "Box Plot": ["y"],
    "Violin Plot": ["y"],
    "Time Series Plot": ["x", "y"],
    "Run Chart": ["x", "y"],
}
SERIES_CHARTS = set(SERIES_AXES)
MAX_SERIES = 30
SERIES_COL = "Series"


def _series_pairs(raw, axes=("x", "y")) -> list:
    """The complete entries of ``mapping["series"]``: one dict per series with
    a column for each of ``axes`` plus its ``name`` ("" when not given)."""
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        cols = {a: item.get(a) for a in axes}
        if all(isinstance(c, str) and c for c in cols.values()):
            name = item.get("name")
            out.append({**cols, "name": name.strip() if isinstance(name, str) else ""})
    return out


def _stack_series(df, pairs, carry, axes=("x", "y")):
    """Stack several series (column pairs or triples) into one long frame.

    Returns ``(frame, {axis: column name}, series_col, names)``. Each axis
    column is named after the shared source column when every series uses the
    same one, otherwise a generic name ("X", "Value" for a 2-D Y, "Y", "Z");
    ``carry`` columns (colour, facet, size) ride along row by row. Rows missing
    one of their own values are dropped from that series only.
    """
    if len(pairs) > MAX_SERIES:
        raise ChartError(f"At most {MAX_SERIES} series can be drawn; {len(pairs)} were given.")
    for p in pairs:
        for a in axes:
            if p[a] not in df.columns:
                raise ChartError(f"Series variable '{p[a]}' is not in the dataset.")
    three_d = "z" in axes
    used = {a: list(dict.fromkeys(p[a] for p in pairs)) for a in axes}
    if three_d:
        # Every axis of a 3-D scatter is a number line.
        for a in axes:
            for col in used[a]:
                if not _is_num(df, col):
                    raise ChartError(f"Series {a.upper()} variable '{col}' is not numeric.")
    else:
        kinds = {("number" if _is_num(df, x) else "date" if pd.api.types.is_datetime64_any_dtype(df[x])
                  else "category") for x in used.get("x", [])}
        if len(kinds) > 1:
            raise ChartError("Every series needs the same kind of X variable "
                             f"(numbers, dates or categories); these mix {', '.join(sorted(kinds))}.")
        for y in used["y"]:
            if not _is_num(df, y):
                raise ChartError(f"Series Y variable '{y}' is not numeric.")

    generic = {"x": "X", "y": "Y" if three_d else "Value", "z": "Z"}
    names_by_axis, taken = {}, set()
    carry = [c for c in dict.fromkeys(carry) if c and c in df.columns]
    for a in axes:
        name = used[a][0] if len(used[a]) == 1 else generic[a]
        while name in taken or (a != "x" and name in carry):
            name += " "
        names_by_axis[a] = name
        taken.add(name)
    taken |= set(carry)
    series_col = SERIES_COL
    while series_col in taken:
        series_col += " "

    varying = [a for a in axes if a != "y" and len(used[a]) > 1]
    names, seen = [], {}
    for p in pairs:
        if p["name"]:
            base = p["name"]
        elif not varying:
            base = p["y"]
        elif three_d:
            base = " / ".join(p[a] for a in axes)
        else:
            base = f"{p['y']} vs {p['x']}"
        seen[base] = seen.get(base, 0) + 1
        names.append(base if seen[base] == 1 else f"{base} ({seen[base]})")

    # Each stacked row keeps its source row's index: linked brushing maps a
    # point back to its dataset row through it.
    parts = []
    for p, name in zip(pairs, names):
        part = pd.DataFrame({names_by_axis[a]: df[p[a]] for a in axes}, index=df.index)
        for c in carry:
            if c not in part.columns:
                part[c] = df[c]
        part[series_col] = name
        parts.append(part.dropna(subset=list(names_by_axis.values())))
    frame = pd.concat(parts)
    frame[series_col] = frame[series_col].astype(object)
    return frame, names_by_axis, series_col, names


def _with_alpha(color, alpha):
    """``color`` (hex or rgb()) as an rgba() string with the given opacity."""
    if isinstance(color, str):
        c = color.strip()
        if c.startswith("#") and len(c) == 7:
            r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
            return f"rgba({r},{g},{b},{alpha})"
        if c.startswith("rgb(") and c.endswith(")"):
            return "rgba(" + c[4:-1] + f",{alpha})"
    return f"rgba(255,165,0,{alpha})"


def _palette_color(palette, i, fallback=None):
    return palette[i % len(palette)] if palette else fallback


# Line styles that tell series apart when colour shows Color by.
LINE_DASHES = ["solid", "dash", "dot", "dashdot", "longdash", "longdashdot"]


def _grouped_lines(fig, df, xvals, y_col, color_col, split_col, series_names, series_col,
                   palette, mode):
    """One line per Color by level, and per series within it (told apart by
    line style), each drawn in X order. Series keep the order they were listed
    in; other levels are sorted."""
    def levels(col):
        if not col:
            return [None]
        present = list(df.groupby(col, sort=True).groups)
        if col == series_col and series_names:
            return [n for n in series_names if n in set(present)]
        return present

    colors, splits = levels(color_col), levels(split_col)
    for ci, c in enumerate(colors):
        for si, s in enumerate(splits):
            mask = pd.Series(True, index=df.index)
            if c is not None:
                mask &= df[color_col] == c
            if s is not None:
                mask &= df[split_col] == s
            grp = df[mask]
            if grp.empty:
                continue
            # Positional: the stacked series frame repeats source row labels.
            xs = xvals[mask.to_numpy()]
            ys = grp[y_col]
            try:
                pos = np.argsort(xs.to_numpy(), kind="stable")
                xs, ys = xs.iloc[pos], ys.iloc[pos]
            except TypeError:
                pass  # mixed values: keep the data order
            name = ", ".join(str(v) for v in (c, s) if v is not None) or None
            color = _palette_color(palette, ci, "#4C78A8")
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode=mode, name=name,
                legendgroup=None if c is None else str(c),
                marker_color=color,
                line=dict(color=color, dash=LINE_DASHES[si % len(LINE_DASHES)] if s is not None else None)))
    if series_names:
        title = ", ".join(str(c).rstrip() for c in (color_col, split_col) if c)
        fig.update_layout(legend_title_text=title)


def _group_errors(df, x_col, y_col, color_col, eb_type):
    """SE / SD / 95% CI half-width of ``y`` within every x (and colour) group,
    computed from the raw observations. Groups with n < 2 have no estimate."""
    keys = [x_col] + ([color_col] if color_col and color_col != x_col else [])
    out = {}
    try:
        for key, grp in df.dropna(subset=[y_col]).groupby(keys, sort=False, dropna=False):
            ys = grp[y_col]
            if not isinstance(key, tuple):
                key = (key,)
            if len(ys) < 2:
                continue
            sd = float(ys.std())
            if eb_type == "SD":
                e = sd
            elif eb_type == "SE":
                e = sd / np.sqrt(len(ys))
            else:
                e = sd / np.sqrt(len(ys)) * scipy_stats.t.ppf(0.975, len(ys) - 1)
            out[tuple(str(k) for k in key)] = float(e)
    except Exception:
        return {}
    return out


def _format_ticks(fig, axis, fmt):
    tickformat = ""
    ticksuffix = ""
    if fmt == "comma":
        tickformat = ","
    elif fmt == "percent":
        ticksuffix = "%"  # values already on a 0-100 scale
    elif fmt == "proportion":
        tickformat = ".0%"  # values on a 0-1 scale: 0.25 -> 25%
    elif fmt == "scientific":
        tickformat = ".2e"
    (fig.update_xaxes if axis == "x" else fig.update_yaxes)(tickformat=tickformat, ticksuffix=ticksuffix)


def _nice_ticks(lo, hi, n=6):
    """Return ~``n`` 'nice' numbers spanning ``[lo, hi]`` inclusive."""
    if lo >= hi or not (np.isfinite(lo) and np.isfinite(hi)):
        return [lo]
    raw = (hi - lo) / max(n, 1)
    mag = 10.0 ** np.floor(np.log10(raw)) if raw > 0 else 1.0
    step = mag
    for m in (1.0, 2.0, 2.5, 5.0, 10.0):
        if m * mag >= raw:
            step = m * mag
            break
    start = np.floor(lo / step) * step
    ticks = []
    v = start
    while v <= hi + step * 0.5 and len(ticks) < 25:
        if v >= lo - step * 1e-6:
            ticks.append(v)
        v += step
    return [float(t) for t in ticks]


_TRANSFORMABLE_TRACES = {"scatter", "scattergl", "line", "scatterpolar", "bar"}


def _apply_custom_axis_scale(fig, axis, scale):
    """Apply a non-native data transform ('ln' / 'square root') to an axis.

    Plotly only ships ``'log'``/``'linear'`` axis types, so these two options
    are implemented by transforming the numeric trace coordinates in place and
    pinning the axis to a linear scale whose tick *positions* are the
    transformed nice values while the *labels* keep the original data units.
    Traces without numeric coordinates (heatmaps, pies, box plots, …) are
    left untouched and the transform is a graceful no-op for them.
    """
    if scale not in ("ln", "square root"):
        return
    transform = np.log if scale == "ln" else np.sqrt
    domain = []
    for tr in fig.data:
        if getattr(tr, "type", "") not in _TRANSFORMABLE_TRACES:
            continue
        try:
            arr = np.asarray(getattr(tr, axis), dtype=float)
        except (TypeError, ValueError):
            continue
        if arr.size:
            domain.append(arr[np.isfinite(arr)])
    if not domain:
        return
    merged = np.concatenate(domain)
    merged = merged[merged > 0] if scale == "ln" else merged[merged >= 0]
    if merged.size == 0:
        return
    lo, hi = float(merged.min()), float(merged.max())

    for tr in fig.data:
        if getattr(tr, "type", "") not in _TRANSFORMABLE_TRACES:
            continue
        try:
            arr = np.asarray(getattr(tr, axis), dtype=float)
        except (TypeError, ValueError):
            continue
        if not arr.size:
            continue
        out = np.full_like(arr, np.nan)
        ok = arr > 0 if scale == "ln" else arr >= 0
        out[ok] = transform(arr[ok])
        if axis == "x":
            tr.x = out
        else:
            tr.y = out

    ticks = _nice_ticks(lo, hi)
    tpos, ttext = [], []
    for t in ticks:
        ok = t > 0 if scale == "ln" else t >= 0
        if ok:
            tpos.append(float(transform(t)))
            ttext.append(f"{t:g}")
    if tpos:
        (fig.update_xaxes if axis == "x" else fig.update_yaxes)(
            type="linear", tickvals=tpos, ticktext=ttext
        )


def _apply_series_formatting(fig, opts):
    """Apply per-series formatting overrides (colors)."""
    colors = opts.get("fmt_series_colors", {})
    if not colors:
        return
    for trace in fig.data:
        c = colors.get(trace.name)
        if not c:
            continue
        # Lines carry both a line and a marker colour; set whichever exist.
        for patch in (dict(marker=dict(color=c)), dict(line=dict(color=c))):
            try:
                trace.update(patch)
            except Exception:
                pass


def _apply_value_labels(fig, opts):
    """Add value / data labels to chart traces across all chart types.

    Covers both the global ``show_values`` flag and the richer ``data_labels``
    set (position / decimals / font size). Scatter-style traces also need
    ``text`` added to their ``mode`` before Plotly renders the labels, which is
    why this is applied in a dedicated pass rather than at construction time.
    """
    labels = opts.get("data_labels")
    values = opts.get("show_values")
    if not labels and not values:
        return
    position = opts.get("dl_position", "top center")
    font_size = opts.get("dl_font_size", 11)
    show = opts.get("dl_show", "value")
    decimals = opts.get("dl_decimals", 2)
    template = f"%{{y:.{decimals}f}}" if show == "value" else "%{label}"
    for trace in fig.data:
        try:
            t = trace.type
            if t == "pie":
                trace.update(textinfo="value+percent", insidetextorientation="horizontal")
                continue
            if t in ("bar", "barpolar", "waterfall"):
                bar_pos = "inside" if position in ("inside", "middle center") else "outside"
                trace.update(texttemplate=template if show == "value" else "%{x}",
                             textposition=bar_pos, textfont=dict(size=font_size))
            elif t in ("scatter", "scattergl", "line", "scatterpolar", "scatterternary", "scatter3d"):
                mode = str(getattr(trace, "mode", None) or "")
                parts = [p for p in mode.split("+") if p and p != "text"]
                parts.append("text")
                # Point traces only know compass positions.
                pt_pos = {"outside": "top center", "inside": "middle center"}.get(position, position)
                trace.update(mode="+".join(parts),
                             texttemplate=template if show == "value" else "%{x}",
                             textposition=pt_pos, textfont=dict(size=font_size))
        except Exception:
            pass


def _aggregate(df, y_col, agg, keys):
    """Collapse ``y`` to one value per combination of ``keys`` (x, colour,
    facet) so no grouping variable is lost."""
    if agg is None or agg == "None":
        return df
    if agg == "Count":
        return df.groupby(keys, sort=False)[y_col].count().reset_index(name=y_col)
    if not _is_num(df, y_col):
        raise ChartError(f"Aggregation '{agg}' needs a numeric Y variable; '{y_col}' is not numeric.")
    return df.groupby(keys, sort=False)[y_col].agg(agg.lower()).reset_index()


def _group_label(v) -> str:
    return f"{v:g}" if isinstance(v, (int, float, np.integer, np.floating)) else str(v)


def _as_groups(df, col, role, allow_continuous, limit):
    """Make ``col`` usable as a grouping variable for ``role``.

    Low-cardinality numeric codes become labelled groups; a variable with too
    many distinct values is rejected with a message the user can act on
    (unless the chart can shade continuously by it).
    """
    n = int(df[col].nunique(dropna=True))
    if _is_num(df, col):
        if n <= MAX_NUMERIC_GROUPS:
            df = df.copy()
            df[col] = df[col].map(lambda v: None if pd.isna(v) else _group_label(v)).astype(object)
            return df
        if allow_continuous:
            return df
        raise ChartError(
            f"{role} variable '{col}' has {n} distinct values. Choose a grouping variable "
            f"with at most {MAX_NUMERIC_GROUPS} groups, or bin it first.")
    if n > limit and not allow_continuous:
        raise ChartError(f"{role} variable '{col}' has {n} distinct values (limit {limit}).")
    return df


def _placeholder_fig(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=16),
                       x=0.5, y=0.5, xref="paper", yref="paper")
    fig.update_layout(template="plotly_dark", height=400)
    return fig


def _coerce_numeric(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column dtypes so Plotly Express never sees mixed-type wide data.

    CSV-imported datasets frequently keep numeric-looking columns as ``object``
    dtype (pandas falls back to object when a column is heterogeneous or has
    blank/missed cells). Passing such a frame to whole-frame Plotly Express
    calls (scatter_matrix, parallel_coordinates, correlation) then raises
    *"Plotly Express cannot process wide-form data with columns of different
    type"* — once an object column is coerced to a real numeric dtype the
    columns all agree and the chart renders.

    We     only coerce object columns that are *fully* convertible to numeric, and
    leave genuinely categorical/string columns alone. Nulls are preserved.
    """
    df = df.copy()
    for col in df.columns:
        if df[col].dtype == object:
            try:
                coerced = pd.to_numeric(df[col], errors="coerce")
                # Only keep the numeric coercion if nothing that was a real
                # string value got mangled to NaN (i.e. it was all numbers/blank).
                if coerced.notna().sum() >= df[col].notna().sum():
                    df[col] = coerced
            except Exception:
                continue
    return df


def _make_chart(df: pd.DataFrame, graph_type: str, mapping: dict, opts: dict) -> go.Figure:
    """Build a single Plotly figure for the requested graph type.

    Pure: no Streamlit, no side effects. Thread-safe (read-only on ``df``).
    """
    x_col = mapping.get("x") or None
    y_col = mapping.get("y") or None
    y2_col = mapping.get("y2") or None
    z_col = mapping.get("z") or None
    color_col = mapping.get("color") or None
    facet_col = mapping.get("facet") or None
    size_col = mapping.get("size") or None

    # Normalize object->numeric dtypes so Plotly Express wide-form calls never
    # trip over mixed-type columns (see _coerce_numeric).
    df = _coerce_numeric(df).reset_index(drop=True)

    _REQUIRES = {
        "Scatter Plot": ("x", "y"), "Line Plot": ("x", "y"),
        "Bar Chart": ("x",), "Stacked Bar Chart": ("x", "y"),
        "Histogram": ("x",), "Box Plot": (), "Violin Plot": (),
        "Density Plot": ("x", "y"), "Area Chart": ("x", "y"),
        "Pie Chart": ("x",), "Heatmap": ("x", "y"),
        "ECDF Plot": ("x",), "Bubble Plot": ("x", "y"),
        "Scatterplot Matrix (SPLOM)": (), "Hexbin Plot": ("x", "y"),
        "Correlation Heatmap": (), "Q-Q Plot": ("x",),
        "Parallel Coordinates": (), "Contour Plot": ("x", "y"),
        "Dot Plot": ("x", "y"), "Ridgeline Plot": ("y",),
        "3D Scatter Plot": ("x", "y", "z"),
        "Sunburst": ("x",), "Treemap": ("x",),
        "Radar / Spider Chart": (), "Funnel Chart": ("x", "y"),
        "Parallel Categories": (), "Waterfall Chart": ("x", "y"),
        "Pareto Chart": ("x",),
        "Individual Value Plot": ("y",),
        "Interval Plot": ("x", "y"),
        "Dual Y-axis Combo": ("x", "y", "y2"),
        "Marginal Plot": ("x", "y"),
        "Time Series Plot": ("x", "y"),
        "Run Chart": ("x", "y"),
        "Correlogram": (),
    }

    extra = EXTRA_CHARTS.get(graph_type)
    if extra:
        _REQUIRES[graph_type] = tuple(extra["required"])
    if graph_type not in _REQUIRES:
        raise ChartError(f"Unknown chart type: {graph_type!r}")
    for role, col in mapping.items():
        if isinstance(col, str) and col and col not in df.columns:
            raise ChartError(f"Could not build {graph_type}: variable '{col}' is not in the dataset.")

    # Several (X, Y) column pairs drawn as separate series (wide data).
    # Each series gets its own colour, unless Color by is set: then colour
    # follows that variable and the series are told apart by marker shape.
    series_names: list = []
    series_col = None
    if graph_type in SERIES_CHARTS and isinstance(mapping.get("series"), list):
        axes = SERIES_AXES[graph_type]
        pairs = _series_pairs(mapping["series"], axes)
        if not pairs:
            need = " and ".join(a.upper() for a in axes).replace(" and ", ", ", len(axes) - 2)
            return _placeholder_fig(f"Choose {need} variables for at least one series")
        df, cols, series_col, series_names = _stack_series(
            df, pairs, [facet_col, size_col, color_col], axes)
        # Y-only series (box, violin) are compared side by side: the series
        # are the categories on X, and Color by can split each one further.
        x_col = cols.get("x", series_col)
        y_col, z_col = cols["y"], cols.get("z", z_col)
        if not color_col:
            color_col = series_col
        mapping = {**mapping, **cols, "x": x_col, "color": color_col}

    required = _REQUIRES.get(graph_type, ())
    role_names = {"x": "X variable", "y": "Y variable", "z": "Z variable", "y2": "Y2 variable",
                  "color": "Color by", **(extra["labels"] if extra else {})}
    missing = [role_names.get(r, r) for r in required if not mapping.get(r)]
    if missing:
        return _placeholder_fig(f"Select {', '.join(missing)} to build chart")

    # Missing category values become an explicit level (charts that group or
    # nest by them would otherwise crash or silently drop the rows).
    if color_col and color_col not in (x_col, y_col):
        df = _as_groups(df, color_col, "Color by", graph_type in CONTINUOUS_COLOR_CHARTS, MAX_COLOR_GROUPS)
    if facet_col and facet_col not in (x_col, y_col):
        df = _as_groups(df, facet_col, "Facet by", False, MAX_FACETS)
    df = _fill_missing(df, [x_col, color_col, facet_col])

    # Many facets wrap onto rows instead of being squeezed into one strip.
    n_facets = int(df[facet_col].nunique()) if facet_col else 0
    facet_wrap = FACET_WRAP if n_facets > FACET_WRAP else 0
    facet_rows = int(np.ceil(n_facets / FACET_WRAP)) if facet_wrap else 1
    fig_height = 550 + 260 * (facet_rows - 1)

    light = opts.get("theme") == "light"
    ref_color = "#0077b6" if light else "cyan"
    mean_color = "#2a9d8f" if light else "lime"
    ink = "rgba(0,0,0,0.55)" if light else "rgba(255,255,255,0.2)"

    # Marker sizes must be finite and non-negative.
    if size_col and size_col in df.columns:
        if _is_num(df, size_col):
            df = df[df[size_col].notna() & (df[size_col] >= 0)]
        else:
            size_col = None

    raw_df = df  # un-aggregated rows: error bars and overlays summarise these

    # What each axis actually shows; branches override when it is not simply
    # the X / Y variable (counts, swapped axes, theoretical quantiles, ...).
    x_default, y_default = x_col or "", y_col or ""
    if series_names:
        x_default, y_default = x_col.rstrip(), y_col.rstrip()
    own_title = None

    # Pre-aggregate data for chart types that support it
    agg = opts.get("aggregation")
    eff_agg = agg if (agg and agg != "None" and graph_type in CAN_AGGREGATE) else None
    agg_keys = list(dict.fromkeys(c for c in (x_col, color_col, series_col, facet_col) if c and c != y_col))
    if (eff_agg is None and graph_type in ("Bar Chart", "Stacked Bar Chart") and x_col
            and _is_num(df, y_col) and df.duplicated(agg_keys).any()):
        # Plotly would stack one segment per row. The bar it draws is the
        # sum, so draw exactly that as a single bar and say so on the axis.
        eff_agg = "Sum"
    if eff_agg and x_col and y_col:
        df = _aggregate(df, y_col, eff_agg, agg_keys)
        y_default = (f"{eff_agg} of value" if series_names and y_col.rstrip() == "Value"
                     else f"{eff_agg} of {y_col.rstrip()}")

    fig = None
    palette = COLOR_PALETTES.get(opts.get("palette", "Plotly"))
    split_series = series_col if series_col and series_col != color_col else None
    series_order = {series_col: series_names} if series_col else None

    try:
        if extra:
            ctx = {"palette": palette, "light": light, "height": None}
            roles = {"x": x_col, "y": y_col, "y2": y2_col, "z": z_col, "color": color_col}
            fig, x_default, y_default, own_title = extra["build"](df, roles, opts, ctx)
            if ctx["height"]:
                fig_height = max(fig_height, int(ctx["height"])) if facet_rows > 1 else int(ctx["height"])
        elif graph_type == "Scatter Plot":
            # Each point carries its dataset row, for linked selection across graphs and the data
            # (customdata[0]); a sampled preview has no stable rows, so it carries none.
            linked = _linked(df, opts)
            fig = px.scatter(linked, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                             size=size_col, custom_data=["__row__"] if "__row__" in linked else None,
                             symbol=split_series, category_orders=series_order,
                             opacity=0.8, color_discrete_sequence=palette)
        elif graph_type == "Line Plot":
            line_df = df.sort_values(x_col, kind="stable") if _is_ordered_axis(df, x_col) else df
            fig = px.line(line_df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                          line_dash=split_series, category_orders=series_order,
                          markers=opts.get("show_markers", True), color_discrete_sequence=palette)
        elif graph_type == "Bar Chart":
            fig = px.bar(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                         pattern_shape=split_series, category_orders=series_order,
                         barmode="group", text_auto=opts.get("show_values", False),
                         color_discrete_sequence=palette)
            if not y_col:
                y_default = "Count"
        elif graph_type == "Stacked Bar Chart":
            fig = px.bar(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                         pattern_shape=split_series, category_orders=series_order,
                         barmode="stack", text_auto=opts.get("show_values", False),
                         color_discrete_sequence=palette)
        elif graph_type == "Histogram":
            nb = opts.get("nbins", 30)
            marginal = opts.get("marginal", "none")
            bm = opts.get("barmode", "overlay")
            is_subplot = marginal != "none"
            if is_subplot:
                fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                    vertical_spacing=0.02, row_heights=[0.75, 0.25])
            else:
                fig = go.Figure()
            vals = df[x_col].dropna()
            y_default = "Count"
            dist_overlay = opts.get("dist_overlay", "none")
            numeric_x = _is_num(df, x_col) and len(vals) > 1 and float(np.ptp(vals.values)) > 0
            want_curve = dist_overlay in ("normal", "kde", "both") and numeric_x
            # Explicit bins when a curve is overlaid: Plotly treats nbinsx as a
            # maximum, so the curve can only be scaled to bars of known width.
            xbins = None
            if want_curve:
                lo_v, hi_v = float(vals.min()), float(vals.max())
                bin_width = (hi_v - lo_v) / max(int(nb), 1)
                xbins = dict(start=lo_v, end=hi_v + bin_width * 1e-9, size=bin_width)
            if color_col:
                groups = df.groupby(color_col)[x_col]
                for i, (name, grp) in enumerate(groups):
                    c = palette[i % len(palette)] if palette else None
                    kw = dict(row=1, col=1) if is_subplot else {}
                    fig.add_trace(go.Histogram(x=grp.dropna(), nbinsx=nb, xbins=xbins, name=str(name),
                                               marker_color=c, opacity=0.75), **kw)
                    if is_subplot:
                        if marginal == "rug":
                            fig.add_trace(go.Scatter(x=grp.dropna(), y=[i]*len(grp.dropna()),
                                                     mode="markers", marker_color=c,
                                                     showlegend=False, name=str(name)),
                                          row=2, col=1)
                        elif marginal == "box":
                            fig.add_trace(go.Box(x=grp.dropna(), name=str(name),
                                                 marker_color=c, showlegend=False),
                                          row=2, col=1)
                        elif marginal == "violin":
                            fig.add_trace(go.Violin(x=grp.dropna(), name=str(name),
                                                    marker_color=c, showlegend=False),
                                          row=2, col=1)
                fig.update_layout(barmode=bm)
            else:
                kw = dict(row=1, col=1) if is_subplot else {}
                fig.add_trace(go.Histogram(x=vals, nbinsx=nb, xbins=xbins,
                                           marker_color=palette[0] if palette else None,
                                           opacity=0.75), **kw)
                if is_subplot:
                    if marginal == "rug":
                        fig.add_trace(go.Scatter(x=vals, y=[0]*len(vals), mode="markers",
                                                 marker_color=palette[0] if palette else None,
                                                 showlegend=False),
                                      row=2, col=1)
                    elif marginal == "box":
                        fig.add_trace(go.Box(x=vals, marker_color=palette[0] if palette else None,
                                             showlegend=False),
                                      row=2, col=1)
                    elif marginal == "violin":
                        fig.add_trace(go.Violin(x=vals, marker_color=palette[0] if palette else None,
                                                showlegend=False),
                                      row=2, col=1)
            if is_subplot:
                fig.update_xaxes(matches="x", row=2, col=1)

            # Distribution overlay (Normal / KDE)
            if want_curve:
                xv = vals.values.astype(float)
                x_lin = np.linspace(xv.min(), xv.max(), 200)
                ckw = dict(row=1, col=1) if is_subplot else {}
                if dist_overlay in ("normal", "both"):
                    n = scipy_stats.norm.pdf(x_lin, xv.mean(), xv.std(ddof=1))
                    fig.add_trace(go.Scatter(x=x_lin, y=n * len(xv) * bin_width, mode="lines",
                                             name="Normal", line=dict(color="red", width=2, dash="dash")), **ckw)
                if dist_overlay in ("kde", "both"):
                    kde = scipy_stats.gaussian_kde(xv)
                    fig.add_trace(go.Scatter(x=x_lin, y=kde(x_lin) * len(xv) * bin_width, mode="lines",
                                             name="KDE", line=dict(color="orange", width=2)), **ckw)
        elif graph_type == "Box Plot":
            if not x_col and not y_col:
                return _placeholder_fig("Select Y variable to build chart")
            fig = px.box(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                         points=_points_opt(opts.get("box_points")), notched=opts.get("notched", False),
                         category_orders=series_order, color_discrete_sequence=palette)
            if x_col and x_col == color_col:
                # One box per X category: centre it instead of leaving room for
                # the other colours' boxes in every slot.
                fig.update_layout(boxmode="overlay")
        elif graph_type == "Violin Plot":
            if not x_col and not y_col:
                return _placeholder_fig("Select Y variable to build chart")
            fig = px.violin(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                            box=opts.get("show_box", True), points=_points_opt(opts.get("violin_points")),
                            category_orders=series_order, color_discrete_sequence=palette)
            if x_col and x_col == color_col:
                fig.update_layout(violinmode="overlay")
        elif graph_type == "Density Plot":
            fig = px.density_contour(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                                     color_discrete_sequence=palette)
        elif graph_type == "Area Chart":
            # px.area draws each series in row order; unsorted x produces
            # zig-zag fill between out-of-order points, so reorder first.
            area_df = df
            if x_col and y_col:
                may_sort = pd.api.types.is_numeric_dtype(df[x_col]) or pd.api.types.is_datetime64_any_dtype(df[x_col])
                if may_sort:
                    area_df = df.sort_values(x_col, kind="stable")
            fig = px.area(area_df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                          pattern_shape=split_series, category_orders=series_order,
                          line_shape=opts.get("line_shape", "linear"), color_discrete_sequence=palette)
        elif graph_type == "Pie Chart":
            if y_col:
                vals = df.groupby(x_col)[y_col].sum().reset_index() if y_col != x_col else df
                fig = px.pie(vals, names=x_col, values=y_col, color_discrete_sequence=palette,
                             hole=opts.get("donut_hole", 0.0))
            else:
                counts = df[x_col].value_counts().rename("count").reset_index()
                counts.columns = [x_col, "count"]
                fig = px.pie(counts, names=x_col, values="count", color_discrete_sequence=palette,
                             hole=opts.get("donut_hole", 0.0))
        elif graph_type == "Heatmap":
            ct = pd.crosstab(df[x_col], df[y_col])
            fig = px.imshow(ct.values, x=ct.columns, y=ct.index,
                            color_continuous_scale=opts.get("colorscale", "Viridis"),
                            text_auto=opts.get("show_values", False), aspect="auto")
            # Columns of the crosstab (the Y variable) run along the x-axis.
            x_default, y_default = y_col, x_col
        elif graph_type == "ECDF Plot":
            fig = px.ecdf(df, x=x_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                          markers=opts.get("show_markers", False), color_discrete_sequence=palette)
            y_default = "Cumulative probability"
        elif graph_type == "Bubble Plot":
            # Without a size variable every bubble is the same size (sizing by
            # Y would double-encode it and fails for negative values).
            linked = _linked(df, opts)
            fig = px.scatter(linked, x=x_col, y=y_col, size=size_col,
                             color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                             symbol=split_series, category_orders=series_order,
                             custom_data=["__row__"] if "__row__" in linked else None,
                             size_max=opts.get("bubble_max_size", 40),
                             opacity=0.7, color_discrete_sequence=palette)
            if not size_col:
                fig.update_traces(marker=dict(size=max(6, opts.get("bubble_max_size", 40) / 3)))
        elif graph_type == "Scatterplot Matrix (SPLOM)":
            dims = opts.get("splom_dims", [x_col, y_col] if x_col and y_col else [])
            if len(dims) >= 2:
                fig = px.scatter_matrix(df, dimensions=dims, color=color_col,
                                        color_discrete_sequence=palette)
        elif graph_type == "Hexbin Plot":
            fig = px.density_heatmap(df, x=x_col, y=y_col, nbinsx=opts.get("hex_bins", 20),
                                     nbinsy=opts.get("hex_bins", 20),
                                     color_continuous_scale=opts.get("colorscale", "Viridis"))
        elif graph_type == "Correlation Heatmap":
            num_df = df[_numeric_cols(df)]
            if num_df.shape[1] > 1:
                x_default = y_default = ""
                corr = num_df.corr()
                fig = px.imshow(corr.values, x=corr.columns, y=corr.index,
                                color_continuous_scale=opts.get("colorscale", "RdBu"),
                                text_auto=".2f", aspect="auto", zmin=-1, zmax=1)
        elif graph_type == "Q-Q Plot":
            if not _is_num(df, x_col):
                return _placeholder_fig("Q-Q Plot needs a numeric X variable")
            vals = df[x_col].dropna().values.astype(float)
            n = len(vals)
            if n < 3:
                return _placeholder_fig("Q-Q Plot needs at least 3 values")
            # Hazen plotting positions (i - 0.5)/n retain the distribution
            # tails instead of truncating at the 1st/99th percentiles.
            probs = (np.arange(1, n + 1) - 0.5) / n
            theoretical = scipy_stats.norm.ppf(probs, vals.mean(), vals.std(ddof=1))
            sorted_vals = np.sort(vals)
            r, _ = scipy_stats.pearsonr(theoretical, sorted_vals)
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=theoretical, y=sorted_vals, mode="markers",
                                     marker=dict(color=palette[0] if palette else "#4C78A8", size=5),
                                     name="Observed"))
            lm = min(theoretical.min(), sorted_vals.min())
            lx = max(theoretical.max(), sorted_vals.max())
            fig.add_trace(go.Scatter(x=[lm, lx], y=[lm, lx], mode="lines", name="Expected",
                                     line=dict(color="red", dash="dash")))
            own_title = f"Q-Q Plot of {x_col} (r = {r:.4f})"
            x_default, y_default = "Theoretical quantiles (normal)", f"Sample quantiles: {x_col}"
        elif graph_type == "Parallel Coordinates":
            num_cols = _numeric_cols(df)
            dims_list = [d for d in (opts.get("pc_dims") or num_cols[:8]) if d in num_cols]
            if len(dims_list) >= 2:
                # The line colour must be numeric; a categorical colour
                # variable is encoded by its level order.
                pc_df, pc_color = df, color_col or dims_list[0]
                if color_col and not _is_num(df, color_col):
                    pc_df = df.copy()
                    pc_color = f"{color_col} (level)"
                    pc_df[pc_color] = pd.factorize(df[color_col], sort=True)[0]
                x_default = y_default = ""
                fig = px.parallel_coordinates(pc_df, dimensions=dims_list, color=pc_color,
                                              color_continuous_scale=opts.get("colorscale", "Viridis"))
        elif graph_type == "Contour Plot":
            fig = px.density_contour(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col, facet_col_wrap=facet_wrap,
                                     color_discrete_sequence=palette)
        elif graph_type == "Dot Plot":
            if y_col:
                agg2 = df.groupby(x_col)[y_col].mean().reset_index()
                err = df.groupby(x_col)[y_col].sem().fillna(0)
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=agg2[y_col], y=agg2[x_col], mode="markers",
                                         marker=dict(size=10, color=palette[0] if palette else "#4C78A8"),
                                         error_x=dict(type="data", array=err.values, visible=True)))
                x_default, y_default = f"Mean of {y_col} (\u00b1 SE)", x_col
            else:
                x_default, y_default = "Count", x_col
                agg2 = df[x_col].value_counts().rename("count").reset_index()
                agg2.columns = [x_col, "count"]
                fig = px.scatter(agg2, x=agg2["count"], y=agg2[x_col], color_discrete_sequence=palette)
        elif graph_type == "Ridgeline Plot":
            if not _is_num(df, y_col):
                return _placeholder_fig("Ridgeline Plot needs a numeric Y variable")
            # One ridge per level of the grouping variable (Color by, else a
            # categorical X); a single ridge when neither is given.
            group_col = color_col or (x_col if x_col and not _is_num(df, x_col) else None)
            groups = list(df.groupby(group_col, sort=True)) if group_col else [(y_col, df)]
            dens = []
            for name, grp in groups:
                vals2 = grp[y_col].dropna().values.astype(float)
                if len(vals2) > 1 and float(np.ptp(vals2)) > 0:
                    dens.append((str(name), vals2, scipy_stats.gaussian_kde(vals2)))
            if dens:
                lo_r = min(v.min() for _, v, _ in dens)
                hi_r = max(v.max() for _, v, _ in dens)
                pad = (hi_r - lo_r) * 0.1
                xs = np.linspace(lo_r - pad, hi_r + pad, 300)
                curves = [(name, k(xs)) for name, _, k in dens]
                peak = max(ys.max() for _, ys in curves)
                step = peak * 0.6
                fig = go.Figure()
                for i, (name, ys) in enumerate(curves):
                    base = i * step
                    c = _palette_color(palette, i)
                    fig.add_trace(go.Scatter(
                        x=np.concatenate([xs, xs[::-1]]),
                        y=np.concatenate([ys + base, np.full_like(xs, base)]),
                        fill="toself", name=name, mode="lines", line=dict(color=c),
                        hovertemplate=f"{name}<br>{y_col}=%{{x:.3g}}<extra></extra>"))
                fig.update_yaxes(tickvals=[i * step for i in range(len(curves))],
                                 ticktext=[name for name, _ in curves])
                x_default, y_default = y_col, group_col or ""
        elif graph_type == "3D Scatter Plot":
            opacity = max(0.0, min(1.0, opts.get("opacity_3d", 0.8)))
            linked = _linked(df, opts)
            fig = px.scatter_3d(linked, x=x_col, y=y_col, z=z_col, color=color_col,
                                custom_data=["__row__"] if "__row__" in linked else None,
                                symbol=split_series, category_orders=series_order,
                                size=size_col, opacity=opacity,
                                color_discrete_sequence=palette)
            fig.update_layout(scene=dict(
                xaxis_title=x_col.rstrip(), yaxis_title=y_col.rstrip(), zaxis_title=z_col.rstrip(),
            ))
        elif graph_type == "Sunburst":
            path = [x_col]
            if color_col and color_col != x_col:
                path.append(color_col)
            fig = px.sunburst(df, path=path, values=size_col or None,
                              color=color_col if color_col and color_col not in path else None,
                              color_discrete_sequence=palette)
        elif graph_type == "Treemap":
            path = [x_col]
            if color_col and color_col != x_col:
                path.append(color_col)
            fig = px.treemap(df, path=path, values=size_col or None,
                             color=color_col if color_col and color_col not in path else None,
                             color_discrete_sequence=palette)
        elif graph_type == "Radar / Spider Chart":
            rad_vars = opts.get("radar_vars", [])
            if not rad_vars:
                rad_vars = [c for c in [x_col, y_col] if c]
            if len(rad_vars) >= 2:
                fig = go.Figure()
                if color_col:
                    for name, grp in df.groupby(color_col):
                        rad_vals = [grp[v].mean() for v in rad_vars]
                        fig.add_trace(go.Scatterpolar(r=rad_vals + [rad_vals[0]],
                                                      theta=rad_vars + [rad_vars[0]],
                                                      fill="toself", name=str(name)))
                else:
                    rad_vals = [df[v].mean() for v in rad_vars]
                    fig.add_trace(go.Scatterpolar(r=rad_vals + [rad_vals[0]],
                                                  theta=rad_vars + [rad_vars[0]],
                                                  fill="toself"))
                fig.update_layout(polar=dict(radialaxis=dict(visible=True)))
        elif graph_type == "Funnel Chart":
            fig = px.funnel(df, x=x_col, y=y_col, color=color_col,
                            color_discrete_sequence=palette)
        elif graph_type == "Parallel Categories":
            dims_list = opts.get("pc_dims", [])
            if not dims_list:
                dims_list = [c for c in [x_col, y_col, color_col] if c]
            if len(dims_list) >= 2:
                color_cont = color_col if _is_num(df, color_col) else None
                x_default = y_default = ""
                fig = px.parallel_categories(df, dimensions=dims_list, color=color_cont,
                                             color_continuous_scale=opts.get("colorscale", "Viridis"))
        elif graph_type == "Waterfall Chart":
            agg2 = df.groupby(x_col)[y_col].sum().reset_index()
            fig = go.Figure()
            fig.add_trace(go.Waterfall(
                name="", orientation="v",
                measure=["relative"] * len(agg2) + ["total"],
                x=[str(v) for v in agg2[x_col].tolist()] + ["Total"],
                y=agg2[y_col].tolist() + [None],
                connector=dict(line=dict(color="rgb(63, 63, 63)")),
            ))
            own_title = f"Waterfall: {y_col} by {x_col}"
            y_default = f"Sum of {y_col}"

        elif graph_type == "Pareto Chart":
            if y_col:
                agg2 = df.groupby(x_col)[y_col].sum().reset_index()
                agg2.columns = [x_col, "value"]
            else:
                agg2 = df[x_col].value_counts().rename("count").reset_index()
                agg2.columns = [x_col, "value"]
            agg2 = agg2.sort_values("value", ascending=False).reset_index(drop=True)
            agg2["cum_pct"] = agg2["value"].cumsum() / agg2["value"].sum() * 100
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            y_default = f"Sum of {y_col}" if y_col else "Count"
            fig.add_trace(go.Bar(x=agg2[x_col], y=agg2["value"], name=y_default,
                                 marker_color=palette[0] if palette else "#4C78A8"), secondary_y=False)
            fig.add_trace(go.Scatter(x=agg2[x_col], y=agg2["cum_pct"], name="Cumulative %",
                                     mode="lines+markers", line=dict(color="red", width=2),
                                     marker=dict(size=6)), secondary_y=True)
            fig.update_yaxes(title_text="Cumulative %", secondary_y=True, range=[0, 105])

        elif graph_type == "Individual Value Plot":
            if not _is_num(df, y_col):
                return _placeholder_fig("Individual Value Plot needs a numeric Y variable")
            fig = go.Figure()
            rng = np.random.default_rng(42)
            # One jittered column per group: the X variable when given,
            # otherwise the colour variable, otherwise a single column.
            group_col = x_col if x_col and x_col != y_col else color_col
            if group_col:
                groups = [(str(k), g) for k, g in df.groupby(group_col, sort=True)]
            else:
                groups = [(y_col, df)]
            for i, (name, grp) in enumerate(groups):
                yv = grp[y_col].dropna()
                x_pos = i + rng.uniform(-0.25, 0.25, len(yv))
                fig.add_trace(go.Scatter(x=x_pos, y=yv.values, mode="markers", name=name,
                                         marker=dict(color=_palette_color(palette, i, "#4C78A8"),
                                                     size=5, opacity=0.7),
                                         hovertemplate=f"{name}<br>{y_col}=%{{y}}<extra></extra>"))
            fig.update_xaxes(tickvals=list(range(len(groups))), ticktext=[n for n, _ in groups])
            x_default = group_col or ""

        elif graph_type == "Interval Plot":
            fig = go.Figure()
            if color_col:
                groups = df.groupby([x_col, color_col])[y_col]
                for (x_val, c_val), grp in groups:
                    yv = grp.dropna()
                    if len(yv) > 1:
                        m, se = yv.mean(), yv.std() / np.sqrt(len(yv))
                        ci = se * scipy_stats.t.ppf(0.975, len(yv) - 1)
                        ci = 0 if np.isnan(ci) else ci
                        fig.add_trace(go.Scatter(
                            x=[str(x_val)], y=[m],
                            error_y=dict(type="data", array=[ci], visible=True),
                            mode="markers", name=str(c_val),
                            marker=dict(size=8, color=palette[len(fig.data) % len(palette)] if palette else None),
                            legendgroup=str(c_val),
                        ))
            else:
                for x_val in sorted(df[x_col].dropna().unique(), key=lambda v: (str(type(v)), v)):
                    yv = df.loc[df[x_col] == x_val, y_col].dropna()
                    if len(yv) > 1:
                        m, se = yv.mean(), yv.std() / np.sqrt(len(yv))
                        ci = se * scipy_stats.t.ppf(0.975, len(yv) - 1)
                        ci = 0 if np.isnan(ci) else ci
                        fig.add_trace(go.Scatter(
                            x=[str(x_val)], y=[m],
                            error_y=dict(type="data", array=[ci], visible=True),
                            mode="markers", name=str(x_val),
                            marker=dict(size=8, color=palette[len(fig.data) % len(palette)] if palette else None),
                        ))
            fig.update_layout(showlegend=color_col is not None)
            y_default = f"Mean of {y_col} (95% CI)"

        elif graph_type == "Dual Y-axis Combo":
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            if color_col:
                for gi, (name, grp) in enumerate(df.groupby(color_col)):
                    if _is_ordered_axis(df, x_col):
                        grp = grp.sort_values(x_col, kind="stable")
                    gc = _palette_color(palette, gi)
                    fig.add_trace(go.Bar(x=grp[x_col], y=grp[y_col], name=f"{y_col} ({name})",
                                         marker_color=gc, opacity=0.6, legendgroup=str(name)),
                                  secondary_y=False)
                    fig.add_trace(go.Scatter(x=grp[x_col], y=grp[y2_col], mode="lines+markers",
                                             name=f"{y2_col} ({name})", legendgroup=str(name),
                                             marker_color=gc, line=dict(color=gc, dash="dot")),
                                  secondary_y=True)
            else:
                fig.add_trace(go.Bar(x=df[x_col], y=df[y_col], name=y_col,
                                     marker_color=palette[0] if palette else "#4C78A8"),
                              secondary_y=False)
                fig.add_trace(go.Scatter(x=df[x_col], y=df[y2_col], mode="lines+markers",
                                         name=y2_col,
                                         marker_color=palette[1] if palette else "#E45756",
                                         line=dict(color=palette[1] if palette else "#E45756")),
                              secondary_y=True)
            fig.update_yaxes(title_text=y_col, secondary_y=False)
            fig.update_yaxes(title_text=y2_col, secondary_y=True)

        elif graph_type == "Marginal Plot":
            marginal = opts.get("marginal", "histogram")
            if marginal not in ("histogram", "box", "violin", "rug"):
                marginal = "histogram"
            linked = _linked(df, opts)
            fig = px.scatter(linked, x=x_col, y=y_col, color=color_col,
                             custom_data=["__row__"] if "__row__" in linked else None,
                             marginal_x=marginal, marginal_y=marginal,
                             opacity=0.7, color_discrete_sequence=palette)

        elif graph_type == "Time Series Plot":
            fig = go.Figure()
            try:
                time_vals = pd.to_datetime(df[x_col])
            except Exception:
                time_vals = df[x_col]
            _grouped_lines(fig, df, time_vals, y_col, color_col, split_series, series_names,
                           series_col, palette,
                           "lines+markers" if opts.get("show_markers", False) else "lines")

        elif graph_type == "Run Chart":
            fig = go.Figure()
            order = df[x_col] if x_col and x_col in df.columns else pd.Series(df.index, index=df.index)
            _grouped_lines(fig, df, order, y_col, color_col, split_series, series_names,
                           series_col, palette, "lines+markers")
            if series_names:
                # A run chart reads each series against its own centre line.
                spots = ["top right", "bottom right", "top left", "bottom left"]
                for i, name in enumerate(series_names):
                    vals = df.loc[df[series_col] == name, y_col]
                    if vals.empty:
                        continue
                    med = vals.median()
                    own = color_col == series_col
                    fig.add_hline(
                        y=med, line_width=1.5,
                        line_dash="dash" if own else LINE_DASHES[i % len(LINE_DASHES)],
                        line_color=_palette_color(palette, i, "#4C78A8") if own else "#888888",
                        annotation_text=f"{name} median={med:.2f}",
                        annotation_position=spots[i % len(spots)])
            else:
                med = df[y_col].median()
                fig.add_hline(y=med, line_dash="dash", line_color="red",
                              annotation_text=f"Median={med:.2f}")
            x_default = (x_col.rstrip() if x_col else "") or "Order"

        elif graph_type == "Correlogram":
            num_df = df[_numeric_cols(df)]
            if num_df.shape[1] > 1:
                x_default = y_default = ""
                corr = num_df.corr()
                names = corr.columns
                fig = go.Figure()
                for i, r in enumerate(names):
                    for j, c in enumerate(names):
                        if i == j:
                            continue
                        r_val = corr.iloc[i, j]
                        size = max(4, abs(r_val) * 30)
                        color = "red" if r_val < 0 else "#4C78A8"
                        fig.add_trace(go.Scatter(
                            x=[j], y=[i], mode="markers",
                            marker=dict(size=size, color=color, opacity=0.7,
                                        line=dict(width=1, color="white")),
                            text=f"{r} vs {c}: {r_val:.2f}",
                            hoverinfo="text", showlegend=False,
                        ))
                fig.update_xaxes(tickvals=list(range(len(names))), ticktext=names)
                fig.update_yaxes(tickvals=list(range(len(names))), ticktext=names,
                                 autorange="reversed")
                own_title = "Correlogram"
    except ChartError:
        raise
    except Exception as e:
        reason = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
        raise ChartError(f"Could not build {graph_type}: {reason}") from e

    if fig is None:
        return _placeholder_fig("Select variables to build chart")

    # ---- Apply style options ----
    subtitle = opts.get("subtitle", "")
    title_text = opts.get("title", "")
    if opts.get("font_title_bold", True) and title_text:
        title_text = f"<b>{title_text}</b>"
    if not title_text and own_title:
        title_text = own_title  # the chart's own caption, unless the user set one
    full_title = f"{title_text}<br><sup>{subtitle}</sup>" if subtitle else title_text
    legend_pos = opts.get("legend_position", "top")
    legend_kw = {
        "top": dict(orientation="h", x=0.5, xanchor="center", y=1.12, yanchor="bottom"),
        "bottom": dict(orientation="h", x=0.5, xanchor="center", y=-0.15, yanchor="top"),
        "left": dict(orientation="v", x=-0.12, xanchor="right", y=1, yanchor="top"),
    }.get(legend_pos, dict(orientation="v", x=1.02, xanchor="left", y=1, yanchor="top"))
    if opts.get("legend_title"):
        legend_kw["title"] = dict(text=opts["legend_title"])

    font_title = dict(
        family=opts.get("font_title_family", "Arial"),
        size=opts.get("font_title_size", 18),
        color=opts.get("font_title_color", "#111111" if light else "#FFFFFF"),
    )
    font_axis = dict(
        family=opts.get("font_axis_family", "Arial"),
        size=opts.get("font_axis_size", 13),
        color=opts.get("font_axis_color", "#222222" if light else "#CCCCCC"),
    )
    font_tick = dict(
        family=opts.get("font_tick_family", "Arial"),
        size=opts.get("font_tick_size", 11),
        color=opts.get("font_tick_color", "#333333" if light else "#AAAAAA"),
    )
    font_legend = dict(
        family=opts.get("font_legend_family", "Arial"),
        size=opts.get("font_legend_size", 11),
        color=opts.get("font_legend_color", "#222222" if light else "#CCCCCC"),
    )
    fig.update_layout(
        title=dict(text=full_title or None, font=font_title),
        xaxis=dict(
            title=dict(text=opts.get("x_title") or x_default, font=font_axis),
            tickfont=font_tick,
        ),
        yaxis=dict(
            title=dict(text=opts.get("y_title") or y_default, font=font_axis),
            tickfont=font_tick,
        ),
        template="plotly_white" if light else "plotly_dark", height=fig_height,
        margin=dict(l=60, r=30, t=60, b=60),
        hovermode="x unified" if graph_type in ("Line Plot", "Area Chart", "ECDF Plot", "Run Chart") else "closest",
        hoverlabel=dict(
            bgcolor="#23263a",
            bordercolor="#4d516a",
            font=dict(color="#ffffff", family="Arial", size=12),
        ),
        showlegend=legend_pos != "none",
        legend=dict(
            font=font_legend,
            title_font=font_legend,
            bgcolor="rgba(255,255,255,0.85)" if light else "rgba(20,23,32,0.72)",
            bordercolor="rgba(0,0,0,0.2)" if light else "rgba(255,255,255,0.14)",
            **legend_kw,
        ),
    )

    # Curve shape for the line-family charts (Area sets it at construction).
    shape = opts.get("line_shape")
    if shape and shape != "linear" and graph_type in ("Line Plot", "Time Series Plot", "Run Chart"):
        fig.update_traces(line_shape=shape, selector=dict(type="scatter"))

    # Force per-trace hover labels to the same dark theme so unified/closest
    # hover never shows a mismatched (default light) second label.
    try:
        for trace in fig.data:
            trace.update(hoverlabel=dict(
                bgcolor="#23263a", bordercolor="#4d516a",
                font=dict(color="#ffffff", family="Arial", size=12),
            ))
    except Exception:
        pass

    # Axis range
    xr, yr = opts.get("x_range"), opts.get("y_range")
    if xr and len(xr) == 2: fig.update_xaxes(range=list(xr))
    if yr and len(yr) == 2: fig.update_yaxes(range=list(yr))

    # Scale
    xs, ys = opts.get("x_scale"), opts.get("y_scale")
    if xs == "log": fig.update_xaxes(type="log")
    elif xs == "reversed": fig.update_xaxes(autorange="reversed")
    elif xs in ("ln", "square root"): _apply_custom_axis_scale(fig, "x", xs)
    if ys == "log": fig.update_yaxes(type="log")
    elif ys == "reversed": fig.update_yaxes(autorange="reversed")
    elif ys in ("ln", "square root"): _apply_custom_axis_scale(fig, "y", ys)

    _format_ticks(fig, "x", opts.get("x_tick_format", "none"))
    _format_ticks(fig, "y", opts.get("y_tick_format", "none"))

    if not opts.get("show_grid", True):
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=False)

    if opts.get("zero_baseline", False):
        fig.update_xaxes(zeroline=True, zerolinecolor=ink)
        fig.update_yaxes(zeroline=True, zerolinecolor=ink)

    # Axis options
    if opts.get("tick_angle"):
        fig.update_xaxes(tickangle=opts["tick_angle"])
        fig.update_yaxes(tickangle=opts["tick_angle"])
    if opts.get("tick_dir") and opts["tick_dir"] != "outside":
        fig.update_xaxes(ticks=opts["tick_dir"])
        fig.update_yaxes(ticks=opts["tick_dir"])
    if not opts.get("show_axis_line", True):
        fig.update_xaxes(showline=False)
        fig.update_yaxes(showline=False)
    else:
        fig.update_xaxes(showline=True, linewidth=opts.get("axis_line_width", 1), linecolor=ink)
        fig.update_yaxes(showline=True, linewidth=opts.get("axis_line_width", 1), linecolor=ink)

    # ---- Overlays ----
    if opts.get("error_bars") and y_col and graph_type in ("Scatter Plot", "Line Plot", "Bar Chart", "Dot Plot"):
        eb_type = opts.get("eb_type", "SE")
        eb_dir = opts.get("eb_direction", "both")
        sym = eb_dir == "both"

        # Per-group error from the raw rows: SE/SD/CI of the observations in
        # each x category (and colour group). Summarising the already
        # aggregated frame, or spreading one global value over every bar, is
        # statistically invalid. Points whose group has fewer than two
        # observations get no bar: there is nothing to estimate.
        errs_by_group = {}
        if x_col and y_col in raw_df.columns and _is_num(raw_df, y_col):
            errs_by_group = _group_errors(raw_df, x_col, y_col, color_col, eb_type)
        has_color = bool(color_col and color_col != x_col)

        for trace in fig.data:
            try:
                if trace.x is None or trace.y is None or not len(list(trace.y)):
                    continue
                keys = [(str(xv), str(trace.name)) if has_color else (str(xv),) for xv in list(trace.x)]
                errs = [errs_by_group.get(k) for k in keys]
                if not any(e is not None for e in errs):
                    continue
                upd = dict(type="data", array=errs, visible=True,
                           symmetric=sym, width=opts.get("eb_cap", 8))
                if eb_dir == "plus":
                    upd["arrayminus"] = [0.0] * len(errs)
                elif eb_dir == "minus":
                    upd["array"] = [0.0] * len(errs)
                    upd["arrayminus"] = errs
                trace.update(error_y=upd)
            except Exception:
                continue

    fit_ok = (graph_type in TREND_CHARTS and x_col != y_col
              and _is_num(raw_df, x_col) and _is_num(raw_df, y_col))

    def _fit_overlays(sub, label, index, color):
        """Regression line and trend curve for one set of points. ``label``
        names the series (None for an ordinary single-series chart)."""
        prefix = f"{label}: " if label else ""
        group = f"fit-{label}" if label else None
        reg_color = color or "red"
        trend_color = color or "orange"
        if opts.get("regression_line") and graph_type == "Scatter Plot":
            clean = sub[[x_col, y_col]].dropna().astype(float)
            if len(clean) > 2 and clean[x_col].nunique() > 1:
                xv, yv = clean[x_col].values, clean[y_col].values
                slope, intercept, r_val, _, _ = scipy_stats.linregress(xv, yv)
                x_line = np.linspace(xv.min(), xv.max(), 100)
                fig.add_trace(go.Scatter(x=x_line, y=slope * x_line + intercept, mode="lines",
                                         name=f"{prefix}Regression (R\u00b2={r_val**2:.3f})",
                                         legendgroup=group, showlegend=True,
                                         line=dict(color=reg_color, width=2, dash="dash")))

        if opts.get("trend_line"):
            clean = sub[[x_col, y_col]].dropna().astype(float)
            if len(clean) > 3 and clean[x_col].nunique() > 1:
                xv, yv = clean[x_col].values, clean[y_col].values
                ttype = opts.get("trend_type", "Polynomial")
                x_smooth = np.linspace(xv.min(), xv.max(), 200)
                y_smooth = None
                eq_str = ""
                name = "Trend"
                band = None  # (design(x) -> X, fit x, fit response, response is log y)
                if ttype == "Polynomial":
                    from numpy.polynomial.polynomial import polyfit
                    deg = int(min(max(opts.get("trend_degree", 2) or 2, 1), 6, len(np.unique(xv)) - 1))
                    coeffs = polyfit(xv, yv, deg)  # ascending powers: c0 + c1*x + ...
                    y_smooth = sum(c * x_smooth ** i for i, c in enumerate(coeffs))
                    terms = [(f"{c:.3f}x^{i}" if i > 1 else f"{c:.3f}x" if i == 1 else f"{c:.3f}")
                             for i, c in reversed(list(enumerate(coeffs))) if abs(c) > 1e-10]
                    eq_str = "y = " + " + ".join(terms).replace("+ -", "- ")
                    name = f"Trend (deg {deg})"
                    band = (lambda v, d=deg: np.column_stack([v ** i for i in range(d + 1)]),
                            xv, yv, False)
                elif ttype == "Exponential":
                    pos_mask = yv > 0
                    if pos_mask.sum() > 3:
                        log_y = np.log(yv[pos_mask])
                        a, b = np.polyfit(xv[pos_mask], log_y, 1)
                        y_smooth = np.exp(b) * np.exp(a * x_smooth)
                        eq_str = f"y = {np.exp(b):.3f} * e^({a:.3f}x)"
                        name = "Exponential trend"
                        band = (lambda v: np.column_stack([np.ones_like(v), v]),
                                xv[pos_mask], log_y, True)
                elif ttype == "Logarithmic":
                    pos_mask = xv > 0
                    if pos_mask.sum() > 3:
                        log_x = np.log(xv[pos_mask])
                        a, b = np.polyfit(log_x, yv[pos_mask], 1)
                        x_pos = x_smooth[x_smooth > 0]
                        y_smooth = a * np.log(x_pos) + b
                        x_smooth = x_pos
                        eq_str = f"y = {a:.3f} * ln(x) + {b:.3f}"
                        name = "Logarithmic trend"
                        band = (lambda v: np.column_stack([np.ones_like(v), np.log(v)]),
                                xv[pos_mask], yv[pos_mask], False)
                elif ttype == "Power":
                    pos_mask = (xv > 0) & (yv > 0)
                    if pos_mask.sum() > 3:
                        log_x = np.log(xv[pos_mask])
                        log_y = np.log(yv[pos_mask])
                        a, b = np.polyfit(log_x, log_y, 1)
                        x_pos = x_smooth[x_smooth > 0]
                        y_smooth = np.exp(b) * x_pos ** a
                        x_smooth = x_pos
                        eq_str = f"y = {np.exp(b):.3f} * x^{a:.3f}"
                        name = "Power trend"
                        band = (lambda v: np.column_stack([np.ones_like(v), np.log(v)]),
                                xv[pos_mask], log_y, True)

                if y_smooth is not None:
                    fig.add_trace(go.Scatter(x=x_smooth, y=y_smooth, mode="lines",
                                             name=f"{prefix}{name}", legendgroup=group,
                                             line=dict(color=trend_color, width=2)))

                    # 95% confidence band for the fitted mean, from the least-squares
                    # fit behind the trend (back-transformed when it was fitted to log y).
                    lo_hi = _trend_confidence_band(band, x_smooth) if opts.get("trend_ci") else None
                    if lo_hi is not None:
                        lo, hi = lo_hi
                        fig.add_trace(go.Scatter(
                            x=np.concatenate([x_smooth, x_smooth[::-1]]),
                            y=np.concatenate([hi, lo[::-1]]),
                            fill="toself", fillcolor=_with_alpha(trend_color, 0.15),
                            line=dict(color=_with_alpha(trend_color, 0)),
                            name=f"{prefix}95% confidence band", legendgroup=group,
                            showlegend=True, hoverinfo="skip",
                        ))

                    # Equation annotation
                    if opts.get("trend_eq") and eq_str:
                        fig.add_annotation(
                            xref="paper", yref="paper", x=0.98, y=0.05 + 0.08 * index,
                            text=f"{prefix}{eq_str}", showarrow=False,
                            font=dict(size=11, color=trend_color),
                            bgcolor="rgba(255,255,255,0.8)" if light else "rgba(0,0,0,0.5)",
                            bordercolor=trend_color, borderwidth=1,
                        )

    if fit_ok and (opts.get("regression_line") or opts.get("trend_line")):
        if series_names:
            # One fit per series, drawn in that series' colour.
            colors = {}
            if color_col == series_col:
                for t in fig.data:
                    if t.name in series_names and t.name not in colors:
                        line = getattr(t, "line", None)
                        marker = getattr(t, "marker", None)
                        c = getattr(marker, "color", None)
                        if not isinstance(c, str) and line is not None:
                            c = getattr(line, "color", None)
                        colors[t.name] = c
            for i, name in enumerate(series_names):
                sub = raw_df[raw_df[series_col] == name]
                c = colors.get(name)
                _fit_overlays(sub, name, i, c if isinstance(c, str) else _palette_color(palette, i))
        else:
            _fit_overlays(raw_df, None, 0, None)

    cartesian = graph_type not in NON_CARTESIAN
    if cartesian and opts.get("ref_line_x") is not None and isinstance(opts["ref_line_x"], (int, float)):
        try:
            fig.add_vline(x=opts["ref_line_x"], line_dash="dash", line_color=ref_color,
                          annotation_text=f"x={opts['ref_line_x']}")
        except ValueError:
            pass
    if cartesian and opts.get("ref_line_y") is not None and isinstance(opts["ref_line_y"], (int, float)):
        try:
            fig.add_hline(y=opts["ref_line_y"], line_dash="dash", line_color=ref_color,
                          annotation_text=f"y={opts['ref_line_y']}")
        except ValueError:
            pass

    if opts.get("mean_line"):
        use_col = y_col if y_col is not None else x_col
        if _is_num(raw_df, use_col) and graph_type in REFLINE_CHARTS:
            mv = raw_df[use_col].dropna().mean()
            dir_ = opts.get("mean_line_dir", "auto")
            if dir_ == "auto":
                use_h = y_col is not None
            else:
                use_h = dir_ == "horizontal"
            try:
                if use_h:
                    fig.add_hline(y=mv, line_dash="dot", line_color=mean_color, annotation_text=f"Mean={mv:.2f}")
                else:
                    fig.add_vline(x=mv, line_dash="dot", line_color=mean_color, annotation_text=f"Mean={mv:.2f}")
            except ValueError:
                pass
    if opts.get("median_line"):
        use_col = y_col if y_col is not None else x_col
        if _is_num(raw_df, use_col) and graph_type in REFLINE_CHARTS:
            mv = raw_df[use_col].dropna().median()
            dir_ = opts.get("median_line_dir", "auto")
            if dir_ == "auto":
                use_h = y_col is not None
            else:
                use_h = dir_ == "horizontal"
            try:
                if use_h:
                    fig.add_hline(y=mv, line_dash="dot", line_color="magenta", annotation_text=f"Median={mv:.2f}")
                else:
                    fig.add_vline(x=mv, line_dash="dot", line_color="magenta", annotation_text=f"Median={mv:.2f}")
            except ValueError:
                pass

    if opts.get("highlight_groups") and color_col and opts.get("highlight_vals"):
        for trace in fig.data:
            if trace.name in opts["highlight_vals"]:
                trace.update(marker=dict(size=10, line=dict(width=2, color="yellow")))

    # ---- Global formatting defaults ----
    if opts.get("fmt_opacity") is not None:
        for trace in fig.data:
            try:  # not every trace type (parcoords, parcats) has an opacity
                trace.update(opacity=opts["fmt_opacity"])
            except Exception:
                pass
    if opts.get("fmt_line_style") and opts["fmt_line_style"] != "solid":
        fig.update_traces(line=dict(dash=opts["fmt_line_style"]),
                          selector=dict(type='scatter'))
        fig.update_traces(line=dict(dash=opts["fmt_line_style"]),
                          selector=dict(type='scattergl'))
        fig.update_traces(line=dict(dash=opts["fmt_line_style"]),
                          selector=dict(type='scatterpolar'))
    if opts.get("fmt_marker_symbol") and opts["fmt_marker_symbol"] != "circle":
        fig.update_traces(marker=dict(symbol=opts["fmt_marker_symbol"]),
                          selector=dict(type='scatter'))
        fig.update_traces(marker=dict(symbol=opts["fmt_marker_symbol"]),
                          selector=dict(type='scattergl'))
        fig.update_traces(marker=dict(symbol=opts["fmt_marker_symbol"]),
                          selector=dict(type='scatterpolar'))
    if opts.get("fmt_marker_size") is not None:
        fig.update_traces(marker=dict(size=opts["fmt_marker_size"]),
                          selector=dict(type='scatter'))
        fig.update_traces(marker=dict(size=opts["fmt_marker_size"]),
                          selector=dict(type='scattergl'))
        fig.update_traces(marker=dict(size=opts["fmt_marker_size"]),
                          selector=dict(type='scatterpolar'))

    # Per-series color overrides
    _apply_series_formatting(fig, opts)

    # Data labels / show-values (universal across chart types)
    _apply_value_labels(fig, opts)

    # Annotation
    if opts.get("annotation_enable") and opts.get("annotation_text"):
        try:
            fig.add_annotation(
                x=opts.get("annotation_x", 0.5),
                y=opts.get("annotation_y", 0.5),
                xref=opts.get("annotation_xref", "paper"),
                yref=opts.get("annotation_yref", "paper"),
                text=opts["annotation_text"],
                showarrow=opts.get("annotation_arrow", True),
                ax=opts.get("annotation_ax", -40) if opts.get("annotation_arrow") else None,
                ay=opts.get("annotation_ay", -30) if opts.get("annotation_arrow") else None,
                arrowhead=opts.get("annotation_arrowhead", 2) if opts.get("annotation_arrow") else None,
                arrowwidth=opts.get("annotation_arrowwidth", 2) if opts.get("annotation_arrow") else None,
                arrowcolor=opts.get("annotation_arrowcolor", "#FFD700") if opts.get("annotation_arrow") else None,
                font=dict(size=opts.get("annotation_fontsize", 14), color=opts.get("annotation_fontcolor", "#FFFFFF")),
                bgcolor=opts.get("annotation_bgcolor", "#333333"),
                bordercolor=opts.get("annotation_border", "#FFD700"),
                borderwidth=1,
            )
        except Exception:
            pass

    # Transparent panel backgrounds (house convention) + dark font base
    # Light theme: an opaque white figure that exports cleanly for print.
    bg = "#ffffff" if light else "rgba(0,0,0,0)"
    try:
        fig.update_layout(paper_bgcolor=bg, plot_bgcolor=bg)
    except Exception:
        pass

    return fig


def make_chart(df: pd.DataFrame, graph_type: str, mapping: dict, opts: dict) -> dict:
    """Public entry point: build a chart and return a JSON-safe Plotly dict.

    ``mapping`` = {x, y, y2, z, color, facet, size}
    ``opts``    = {title, subtitle, palette, aggregation, ...} (all optional)
    """
    fig = _make_chart(df, graph_type, mapping, opts)
    return _sanitize_nan(fig.to_dict())


def get_chart_meta() -> dict[str, dict[str, Any]]:
    """Roles and options of the registry-driven charts, so the page can lay
    out their variable pickers and option controls without its own tables."""
    return {
        name: {k: spec[k] for k in ("required", "optional", "labels", "numeric", "hint", "options")}
        for name, spec in EXTRA_CHARTS.items()
    }


def get_catalog() -> list[dict[str, Any]]:
    """Describe the chart taxonomy for the frontend (category → chart list)."""
    return [
        {"category": cat, "charts": list(CHARTS_BY_CATEGORY[cat])}
        for cat in CHART_CATEGORIES
    ]

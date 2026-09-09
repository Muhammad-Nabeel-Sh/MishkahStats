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

from results import _sanitize_nan  # noqa: F401  (reused for JSON safety)

# ── Chart taxonomy: grouped by analytical objective ──────────────────────

CHART_CATEGORIES = [
    "Distribution",
    "Comparison",
    "Relationship",
    "Composition",
    "Multivariate",
    "Time Series",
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

# Chart types that may pre-aggregate data.
CAN_AGGREGATE = {"Bar Chart", "Line Plot", "Dot Plot", "Interval Plot"}


def _format_ticks(fig, axis, fmt):
    tickformat = ""
    ticksuffix = ""
    if fmt == "comma":
        tickformat = ","
    elif fmt == "percent":
        ticksuffix = "%"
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
        name = trace.name
        if name in colors:
            try:
                c = colors[name]
                if hasattr(trace, "marker") and trace.marker is not None:
                    trace.marker.color = c
                elif hasattr(trace, "line") and trace.line is not None:
                    trace.line.color = c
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
                trace.update(texttemplate=template, textposition="outside",
                             textfont=dict(size=font_size))
            elif t in ("scatter", "scattergl", "line", "scatterpolar", "scatterternary", "scatter3d"):
                mode = str(getattr(trace, "mode", None) or "")
                parts = [p for p in mode.split("+") if p and p != "text"]
                parts.append("text")
                trace.update(mode="+".join(parts), texttemplate=template,
                             textposition=position, textfont=dict(size=font_size))
        except Exception:
            pass


def _aggregate(df, x_col, y_col, agg, color_col=None):
    if agg is None or agg == "None":
        return df
    if agg == "Count":
        return df.groupby(x_col)[y_col].size().reset_index(name=y_col)
    if color_col:
        return df.groupby([x_col, color_col])[y_col].agg(agg.lower()).reset_index()
    return df.groupby(x_col)[y_col].agg(agg.lower()).reset_index()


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
    df = _coerce_numeric(df)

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
        "Dot Plot": ("x", "y"), "Ridgeline Plot": ("x", "y"),
        "3D Scatter Plot": ("x", "y", "z"),
        "Sunburst": ("x",), "Treemap": ("x",),
        "Radar / Spider Chart": (), "Funnel Chart": ("x", "y"),
        "Parallel Categories": (), "Waterfall Chart": ("x", "y"),
        "Pareto Chart": ("x",),
        "Individual Value Plot": ("x", "y"),
        "Interval Plot": ("x", "y"),
        "Dual Y-axis Combo": ("x", "y", "y2"),
        "Marginal Plot": ("x", "y"),
        "Time Series Plot": ("x", "y"),
        "Run Chart": ("x", "y"),
        "Correlogram": (),
    }

    required = _REQUIRES.get(graph_type, ())
    missing = [{"x": "X variable", "y": "Y variable", "z": "Z variable", "y2": "Y2 variable"}.get(r, r) for r in required if not mapping.get(r)]
    if missing:
        return _placeholder_fig(f"Select {', '.join(missing)} to build chart")

    # Pre-aggregate data for chart types that support it
    agg = opts.get("aggregation")
    if agg and agg != "None" and graph_type in CAN_AGGREGATE and x_col and y_col:
        df = _aggregate(df, x_col, y_col, agg, color_col)

    fig = None
    palette = COLOR_PALETTES.get(opts.get("palette", "Plotly"))

    try:
        if graph_type == "Scatter Plot":
            fig = px.scatter(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                             size=size_col,
                             opacity=0.8, color_discrete_sequence=palette)
        elif graph_type == "Line Plot":
            fig = px.line(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                          markers=opts.get("show_markers", True), color_discrete_sequence=palette)
        elif graph_type == "Bar Chart":
            fig = px.bar(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                         barmode="group", text_auto=opts.get("show_values", False),
                         color_discrete_sequence=palette)
        elif graph_type == "Stacked Bar Chart":
            fig = px.bar(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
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
            if color_col:
                groups = df.groupby(color_col)[x_col]
                for i, (name, grp) in enumerate(groups):
                    c = palette[i % len(palette)] if palette else None
                    kw = dict(row=1, col=1) if is_subplot else {}
                    fig.add_trace(go.Histogram(x=grp.dropna(), nbinsx=nb, name=str(name),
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
                fig.add_trace(go.Histogram(x=vals, nbinsx=nb, marker_color=palette[0] if palette else None,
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
            dist_overlay = opts.get("dist_overlay", "none")
            if dist_overlay != "none":
                xv = vals.values
                x_lin = np.linspace(xv.min(), xv.max(), 200)
                bin_width = np.ptp(xv) / nb
                if dist_overlay in ("normal", "both"):
                    n = scipy_stats.norm.pdf(x_lin, xv.mean(), xv.std())
                    fig.add_trace(go.Scatter(x=x_lin, y=n * len(xv) * bin_width, mode="lines",
                                             name="Normal", line=dict(color="red", width=2, dash="dash")))
                if dist_overlay in ("kde", "both"):
                    kde = scipy_stats.gaussian_kde(xv)
                    fig.add_trace(go.Scatter(x=x_lin, y=kde(x_lin) * len(xv) * bin_width, mode="lines",
                                             name="KDE", line=dict(color="orange", width=2)))
        elif graph_type == "Box Plot":
            fig = px.box(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                         points=opts.get("box_points", "outliers"), notched=opts.get("notched", False),
                         color_discrete_sequence=palette)
        elif graph_type == "Violin Plot":
            fig = px.violin(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                            box=opts.get("show_box", True), points=opts.get("violin_points", "outliers"),
                            color_discrete_sequence=palette)
        elif graph_type == "Density Plot":
            fig = px.density_contour(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                                     color_discrete_sequence=palette)
        elif graph_type == "Area Chart":
            # px.area draws each series in row order; unsorted x produces
            # zig-zag fill between out-of-order points, so reorder first.
            area_df = df
            if x_col and y_col:
                may_sort = pd.api.types.is_numeric_dtype(df[x_col]) or pd.api.types.is_datetime64_any_dtype(df[x_col])
                if may_sort:
                    area_df = df.sort_values(x_col, kind="stable")
            fig = px.area(area_df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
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
            fig.update_xaxes(title_text=y_col)
            fig.update_yaxes(title_text=x_col)
        elif graph_type == "ECDF Plot":
            fig = px.ecdf(df, x=x_col, color=color_col, facet_col=facet_col,
                          markers=opts.get("show_markers", False), color_discrete_sequence=palette)
        elif graph_type == "Bubble Plot":
            fig = px.scatter(df, x=x_col, y=y_col, size=size_col or df[y_col],
                             color=color_col, facet_col=facet_col,
                             size_max=opts.get("bubble_max_size", 40),
                             opacity=0.7, color_discrete_sequence=palette)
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
            num_df = df.select_dtypes(include=["float64", "int64"])
            if num_df.shape[1] > 1:
                corr = num_df.corr()
                fig = px.imshow(corr.values, x=corr.columns, y=corr.index,
                                color_continuous_scale=opts.get("colorscale", "RdBu"),
                                text_auto=".2f", aspect="auto", zmin=-1, zmax=1)
        elif graph_type == "Q-Q Plot":
            vals = df[x_col].dropna().values
            n = len(vals)
            # Hazen plotting positions (i - 0.5)/n retain the distribution
            # tails instead of truncating at the 1st/99th percentiles.
            probs = (np.arange(1, n + 1) - 0.5) / n
            theoretical = scipy_stats.norm.ppf(probs, vals.mean(), vals.std())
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
            fig.update_layout(title=f"Q-Q Plot (r={r:.4f})")
        elif graph_type == "Parallel Coordinates":
            num_cols = df.select_dtypes(include=["float64", "int64"]).columns.tolist()
            dims_list = opts.get("pc_dims", num_cols[:6])
            if len(dims_list) >= 2:
                fig = px.parallel_coordinates(df, dimensions=dims_list, color=color_col or dims_list[0],
                                              color_continuous_scale=opts.get("colorscale", "Viridis"))
        elif graph_type == "Contour Plot":
            fig = px.density_contour(df, x=x_col, y=y_col, color=color_col, facet_col=facet_col,
                                     color_discrete_sequence=palette)
        elif graph_type == "Dot Plot":
            if y_col:
                agg2 = df.groupby(x_col)[y_col].mean().reset_index()
                err = df.groupby(x_col)[y_col].sem().fillna(0)
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=agg2[y_col], y=agg2[x_col], mode="markers",
                                         marker=dict(size=10, color=palette[0] if palette else "#4C78A8"),
                                         error_x=dict(type="data", array=err.values, visible=True)))
            else:
                agg2 = df[x_col].value_counts().rename("count").reset_index()
                agg2.columns = [x_col, "count"]
                fig = px.scatter(agg2, x=agg2["count"], y=agg2[x_col], color_discrete_sequence=palette)
        elif graph_type == "Ridgeline Plot":
            if color_col:
                groups = df.groupby(color_col)
                fig = go.Figure()
                for i, (name, grp) in enumerate(groups):
                    vals2 = grp[y_col].dropna()
                    if len(vals2) > 1:
                        kde = scipy_stats.gaussian_kde(vals2)
                        xs = np.linspace(vals2.min(), vals2.max(), 200)
                        ys = kde(xs)
                        fig.add_trace(go.Scatter(x=xs, y=ys + i * ys.max() * 0.3, fill="tonexty",
                                                 name=str(name), mode="lines",
                                                 line=dict(color=palette[i % len(palette)] if palette else None)))
                fig.update_yaxes(showticklabels=False)
        elif graph_type == "3D Scatter Plot":
            opacity = max(0.0, min(1.0, opts.get("opacity_3d", 0.8)))
            fig = px.scatter_3d(df, x=x_col, y=y_col, z=z_col, color=color_col,
                                size=size_col, opacity=opacity,
                                color_discrete_sequence=palette)
            fig.update_layout(scene=dict(
                xaxis_title=x_col, yaxis_title=y_col, zaxis_title=z_col,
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
                color_cont = color_col if color_col and color_col in df.select_dtypes(include=["int64", "float64"]).columns else None
                fig = px.parallel_categories(df, dimensions=dims_list, color=color_cont,
                                             color_continuous_scale=opts.get("colorscale", "Viridis"))
        elif graph_type == "Waterfall Chart":
            agg2 = df.groupby(x_col)[y_col].sum().reset_index()
            fig = go.Figure()
            fig.add_trace(go.Waterfall(
                name="", orientation="v",
                measure=["relative"] * (len(agg2) - 1) + ["total"],
                x=agg2[x_col].tolist(),
                y=agg2[y_col].tolist(),
                connector=dict(line=dict(color="rgb(63, 63, 63)")),
            ))
            fig.update_layout(title=f"Waterfall: {y_col} by {x_col}")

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
            fig.add_trace(go.Bar(x=agg2[x_col], y=agg2["value"], name="Count",
                                 marker_color=palette[0] if palette else "#4C78A8"), secondary_y=False)
            fig.add_trace(go.Scatter(x=agg2[x_col], y=agg2["cum_pct"], name="Cumulative %",
                                     mode="lines+markers", line=dict(color="red", width=2),
                                     marker=dict(size=6)), secondary_y=True)
            fig.update_yaxes(title_text="Count", secondary_y=False)
            fig.update_yaxes(title_text="Cumulative %", secondary_y=True, range=[0, 105])

        elif graph_type == "Individual Value Plot":
            fig = go.Figure()
            rng = np.random.default_rng(42)
            if color_col:
                for name, grp in df.groupby(color_col):
                    yv = grp[y_col].dropna()
                    x_pos = np.full(len(yv), float(len(fig.data)), dtype=float) + rng.uniform(-0.3, 0.3, len(yv))
                    fig.add_trace(go.Scatter(x=x_pos, y=yv, mode="markers",
                                             name=str(name),
                                             marker=dict(color=palette[len(fig.data) % len(palette)] if palette else None,
                                                         size=5, opacity=0.7)))
            else:
                x_pos = np.ones(len(df)) + np.random.default_rng(42).uniform(-0.3, 0.3, len(df))
                fig.add_trace(go.Scatter(x=x_pos, y=df[y_col].dropna(),
                                         mode="markers",
                                         marker=dict(color=palette[0] if palette else "#4C78A8",
                                                     size=5, opacity=0.7)))
            fig.update_xaxes(showticklabels=False)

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
                for x_val in sorted(df[x_col].unique()):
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

        elif graph_type == "Dual Y-axis Combo":
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            if color_col:
                for name, grp in df.groupby(color_col):
                    fig.add_trace(go.Bar(x=grp[x_col], y=grp[y_col], name=f"{y_col} ({name})",
                                         marker_color=palette[0] if palette else None),
                                  secondary_y=False)
                    fig.add_trace(go.Scatter(x=grp[x_col], y=grp[y2_col], mode="lines+markers",
                                             name=f"{y2_col} ({name})",
                                             marker_color=palette[1] if palette else None,
                                             line=dict(color=palette[1] if palette else None)),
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
            fig = px.scatter(df, x=x_col, y=y_col, color=color_col,
                             marginal_x=marginal, marginal_y=marginal,
                             opacity=0.7, color_discrete_sequence=palette)

        elif graph_type == "Time Series Plot":
            fig = go.Figure()
            try:
                time_vals = pd.to_datetime(df[x_col])
            except Exception:
                time_vals = df[x_col]
            if color_col:
                for name, grp in df.groupby(color_col):
                    idx = grp.index
                    fig.add_trace(go.Scatter(x=time_vals.loc[idx], y=grp[y_col],
                                             mode="lines+markers" if opts.get("show_markers", False) else "lines",
                                             name=str(name),
                                             line=dict(color=palette[len(fig.data) % len(palette)] if palette else None)))
            else:
                fig.add_trace(go.Scatter(x=time_vals, y=df[y_col],
                                         mode="lines+markers" if opts.get("show_markers", False) else "lines",
                                         marker_color=palette[0] if palette else None,
                                         line=dict(color=palette[0] if palette else "#4C78A8")))
            fig.update_xaxes(title_text=x_col)

        elif graph_type == "Run Chart":
            fig = go.Figure()
            med = df[y_col].median()
            order = df[x_col] if x_col and x_col in df.columns else df.index
            if color_col:
                for name, grp in df.groupby(color_col):
                    idx = grp.index
                    fig.add_trace(go.Scatter(x=order.loc[idx], y=grp[y_col], mode="lines+markers",
                                             name=str(name),
                                             line=dict(color=palette[len(fig.data) % len(palette)] if palette else None)))
            else:
                fig.add_trace(go.Scatter(x=order, y=df[y_col], mode="lines+markers",
                                         marker_color=palette[0] if palette else None,
                                         line=dict(color=palette[0] if palette else "#4C78A8")))
            fig.add_hline(y=med, line_dash="dash", line_color="red",
                          annotation_text=f"Median={med:.2f}")
            fig.update_xaxes(title_text=x_col or "Order")

        elif graph_type == "Correlogram":
            num_df = df.select_dtypes(include=["float64", "int64"])
            if num_df.shape[1] > 1:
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
                fig.update_layout(height=500,
                                  title="Correlogram")
    except Exception as e:
        return _placeholder_fig(f"Chart error: {e}")

    if fig is None:
        return _placeholder_fig("Select variables to build chart")

    # ---- Apply style options ----
    subtitle = opts.get("subtitle", "")
    title_text = opts.get("title", "")
    if opts.get("font_title_bold", True) and title_text:
        title_text = f"<b>{title_text}</b>"
    full_title = f"{title_text}<br><sup>{subtitle}</sup>" if subtitle else title_text

    font_title = dict(
        family=opts.get("font_title_family", "Arial"),
        size=opts.get("font_title_size", 18),
        color=opts.get("font_title_color", "#FFFFFF"),
    )
    font_axis = dict(
        family=opts.get("font_axis_family", "Arial"),
        size=opts.get("font_axis_size", 13),
        color=opts.get("font_axis_color", "#CCCCCC"),
    )
    font_tick = dict(
        family=opts.get("font_tick_family", "Arial"),
        size=opts.get("font_tick_size", 11),
        color=opts.get("font_tick_color", "#AAAAAA"),
    )
    font_legend = dict(
        family=opts.get("font_legend_family", "Arial"),
        size=opts.get("font_legend_size", 11),
        color=opts.get("font_legend_color", "#CCCCCC"),
    )
    fig.update_layout(
        title=dict(text=full_title or None, font=font_title),
        xaxis=dict(
            title=dict(text=opts.get("x_title", x_col or ""), font=font_axis),
            tickfont=font_tick,
        ),
        yaxis=dict(
            title=dict(text=opts.get("y_title", y_col or ""), font=font_axis),
            tickfont=font_tick,
        ),
        template="plotly_dark", height=550,
        margin=dict(l=60, r=30, t=60, b=60),
        hovermode="x unified" if graph_type in ("Line Plot", "Area Chart", "ECDF Plot", "Run Chart") else "closest",
        hoverlabel=dict(
            bgcolor="#23263a",
            bordercolor="#4d516a",
            font=dict(color="#ffffff", family="Arial", size=12),
        ),
        showlegend=opts.get("legend_position", "top") != "none",
        legend=dict(
            title=dict(text=opts.get("legend_title", ""), font=font_legend),
            font=font_legend,
            bgcolor="rgba(20,23,32,0.72)",
            bordercolor="rgba(255,255,255,0.14)",
            orientation="h" if opts.get("legend_position") in ("top", "bottom") else "v",
            y=1.12 if opts.get("legend_position") == "top" else -0.15 if opts.get("legend_position") == "bottom" else 1,
            x=0.5 if opts.get("legend_position") in ("top", "bottom") else 1.02,
            xanchor="center" if opts.get("legend_position") in ("top", "bottom") else "left",
            yanchor="bottom" if opts.get("legend_position") == "top" else "top",
        ),
    )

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
        fig.update_xaxes(zeroline=True, zerolinecolor="rgba(255,255,255,0.3)")
        fig.update_yaxes(zeroline=True, zerolinecolor="rgba(255,255,255,0.3)")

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
        fig.update_xaxes(showline=True, linewidth=opts.get("axis_line_width", 1), linecolor="rgba(255,255,255,0.2)")
        fig.update_yaxes(showline=True, linewidth=opts.get("axis_line_width", 1), linecolor="rgba(255,255,255,0.2)")

    # ---- Overlays ----
    if opts.get("error_bars") and y_col and graph_type in ("Scatter Plot", "Line Plot", "Bar Chart", "Dot Plot"):
        eb_type = opts.get("eb_type", "SE")
        eb_dir = opts.get("eb_direction", "both")
        sym = eb_dir == "both"

        # Per-group error: compute SE/SD/CI separately for every x-axis
        # category from the observations in *that* category. Applying one
        # global variance to all bars/points (the old behaviour) is
        # statistically invalid.
        err_by_x: dict = {}
        if df is not None and x_col and y_col in df.columns:
            eff = df.dropna(subset=[y_col])
            try:
                for key, grp in eff.groupby(x_col, sort=False):
                    ys = grp[y_col].dropna()
                    if len(ys) < 2:
                        err_by_x[key] = None  # insufficient data → fall back
                        continue
                    sd = float(ys.std())
                    if eb_type == "SE":
                        e = sd / np.sqrt(len(ys))
                    elif eb_type == "SD":
                        e = sd
                    else:
                        e = sd / np.sqrt(len(ys)) * scipy_stats.t.ppf(0.975, len(ys) - 1)
                    err_by_x[key] = float(e)
            except Exception:
                err_by_x = {}

        # Global estimate, kept only as a fallback for categories with a
        # single observation (no within-group variance is estimable).
        y_vals = df[y_col].dropna() if df is not None else pd.Series(dtype=float)
        global_err = None
        if len(y_vals) > 1:
            if eb_type == "SE":
                global_err = float(y_vals.std() / np.sqrt(len(y_vals)))
            elif eb_type == "SD":
                global_err = float(y_vals.std())
            else:
                global_err = float(y_vals.std() / np.sqrt(len(y_vals)) * scipy_stats.t.ppf(0.975, len(y_vals) - 1))

        def _per_point_errors(xs):
            out = []
            for key in xs:
                try:
                    e = err_by_x.get(key)
                except Exception:
                    e = None
                out.append(e if e is not None else (global_err if global_err is not None else 0.0))
            return out

        for trace in fig.data:
            try:
                if trace.x is None or trace.y is None or not len(list(trace.y)):
                    continue
                errs = _per_point_errors(list(trace.x))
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

    if opts.get("regression_line") and graph_type == "Scatter Plot" and x_col and y_col:
        clean = df[[x_col, y_col]].dropna()
        if len(clean) > 1:
            xv, yv = clean[x_col].values, clean[y_col].values
            slope, intercept, r_val, _, _ = scipy_stats.linregress(xv, yv)
            x_line = np.linspace(xv.min(), xv.max(), 100)
            fig.add_trace(go.Scatter(x=x_line, y=slope * x_line + intercept, mode="lines",
                                     name=f"Regression (R\u00b2={r_val**2:.3f})",
                                     line=dict(color="red", width=2, dash="dash")))

    if opts.get("trend_line") and x_col and y_col:
        clean = df[[x_col, y_col]].dropna()
        if len(clean) > 3:
            xv, yv = clean[x_col].values, clean[y_col].values
            ttype = opts.get("trend_type", "Polynomial")
            x_smooth = np.linspace(xv.min(), xv.max(), 200)
            y_smooth = None
            eq_str = ""
            name = "Trend"
            if ttype == "Polynomial":
                from numpy.polynomial.polynomial import polyfit
                deg = opts.get("trend_degree", 2)
                coeffs = polyfit(xv, yv, deg)
                y_smooth = sum(c * x_smooth ** i for i, c in enumerate(coeffs))
                eq_str = f"y = " + " + ".join(f"{c:.3f}x^{i}" if i > 1 else f"{c:.3f}x" if i == 1 else f"{c:.3f}" for i, c in enumerate(reversed(coeffs)) if abs(c) > 1e-10)
                name = f"Trend (deg {deg})"
            elif ttype == "Exponential":
                pos_mask = yv > 0
                if pos_mask.sum() > 3:
                    log_y = np.log(yv[pos_mask])
                    a, b = np.polyfit(xv[pos_mask], log_y, 1)
                    y_smooth = np.exp(b) * np.exp(a * x_smooth)
                    eq_str = f"y = {np.exp(b):.3f} * e^({a:.3f}x)"
                    name = "Exponential trend"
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

            if y_smooth is not None:
                fig.add_trace(go.Scatter(x=x_smooth, y=y_smooth, mode="lines",
                                         name=name, line=dict(color="orange", width=2)))

                # Confidence band
                if opts.get("trend_ci"):
                    residuals = yv - np.interp(xv, x_smooth, y_smooth)
                    std_err = np.std(residuals)
                    ci = 1.96 * std_err
                    fig.add_trace(go.Scatter(
                        x=np.concatenate([x_smooth, x_smooth[::-1]]),
                        y=np.concatenate([y_smooth + ci, y_smooth[::-1] - ci]),
                        fill="toself", fillcolor="rgba(255,165,0,0.15)",
                        line=dict(color="rgba(255,165,0,0)"), name="95% CI", showlegend=True,
                    ))

                # Equation annotation
                if opts.get("trend_eq") and eq_str:
                    fig.add_annotation(
                        xref="paper", yref="paper", x=0.98, y=0.05,
                        text=eq_str, showarrow=False,
                        font=dict(size=11, color="orange"),
                        bgcolor="rgba(0,0,0,0.5)", bordercolor="orange", borderwidth=1,
                    )

    if opts.get("ref_line_x") is not None and isinstance(opts["ref_line_x"], (int, float)):
        try:
            fig.add_vline(x=opts["ref_line_x"], line_dash="dash", line_color="cyan",
                          annotation_text=f"x={opts['ref_line_x']}")
        except ValueError:
            pass
    if opts.get("ref_line_y") is not None and isinstance(opts["ref_line_y"], (int, float)):
        try:
            fig.add_hline(y=opts["ref_line_y"], line_dash="dash", line_color="cyan",
                          annotation_text=f"y={opts['ref_line_y']}")
        except ValueError:
            pass

    if opts.get("mean_line"):
        use_col = y_col if y_col is not None else x_col
        if use_col and pd.api.types.is_numeric_dtype(df[use_col]):
            mv = df[use_col].dropna().mean()
            dir_ = opts.get("mean_line_dir", "auto")
            if dir_ == "auto":
                use_h = y_col is not None
            else:
                use_h = dir_ == "horizontal"
            try:
                if use_h:
                    fig.add_hline(y=mv, line_dash="dot", line_color="lime", annotation_text=f"Mean={mv:.2f}")
                else:
                    fig.add_vline(x=mv, line_dash="dot", line_color="lime", annotation_text=f"Mean={mv:.2f}")
            except ValueError:
                pass
    if opts.get("median_line"):
        use_col = y_col if y_col is not None else x_col
        if use_col and pd.api.types.is_numeric_dtype(df[use_col]):
            mv = df[use_col].dropna().median()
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
        fig.update_traces(opacity=opts["fmt_opacity"])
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
    try:
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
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


def get_catalog() -> list[dict[str, Any]]:
    """Describe the chart taxonomy for the frontend (category → chart list)."""
    return [
        {"category": cat, "charts": list(CHARTS_BY_CATEGORY[cat])}
        for cat in CHART_CATEGORIES
    ]

"""Additional Graph Builder charts (statistical, clinical, SPC, time series).

Each chart is a pure function ``build(df, m, opts, ctx)``:

  * ``df``   — the prepared frame (numeric coercion, missing category levels
               and colour grouping are already applied by ``graph_builder``)
  * ``m``    — the role mapping ``{x, y, y2, z, color}`` (values may be None)
  * ``opts`` — styling / chart options from the page
  * ``ctx``  — ``{"palette": [...], "light": bool, "height": int | None}``;
               a builder may set ``ctx["height"]`` to ask for a taller figure

and returns ``(figure, x_title, y_title, own_title)``. ``graph_builder``
applies the shared styling (titles, fonts, legend, theme) afterwards.

``EXTRA_CHARTS`` is the registry the engine and the page are driven from: the
roles a chart needs, how to label them, and its chart-specific options all
live next to the code that draws it, so the frontend needs no per-chart table.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats


class ChartError(ValueError):
    """A chart could not be built from the chosen variables/options. The
    message is written for the user and is returned as an HTTP 400."""


# ── small helpers ───────────────────────────────────────────────────────────

def _is_num(df, col) -> bool:
    return (bool(col) and col in df.columns and pd.api.types.is_numeric_dtype(df[col])
            and not pd.api.types.is_bool_dtype(df[col]))


def _need_num(df, col, role, chart):
    if not _is_num(df, col):
        raise ChartError(f"{chart} needs a numeric {role}; '{col}' is not numeric.")


def _col(ctx, i, fallback="#4C78A8"):
    pal = ctx.get("palette")
    return pal[i % len(pal)] if pal else fallback


def _muted(ctx):
    return "rgba(0,0,0,0.45)" if ctx.get("light") else "rgba(255,255,255,0.45)"


def _groups(df, col, limit, chart):
    """(label, sub-frame) per level of ``col``; a single unnamed group if None."""
    if not col:
        return [(None, df)]
    out = [(str(k), g) for k, g in df.groupby(col, sort=True)]
    if len(out) > limit:
        raise ChartError(f"{chart}: '{col}' has {len(out)} groups (limit {limit}).")
    return out


def _alarm_trace(x, y, mask):
    return go.Scatter(x=np.asarray(x)[mask], y=np.asarray(y)[mask], mode="markers",
                      name="Out of control", marker=dict(color="#E45756", size=9, symbol="diamond"),
                      hovertemplate="%{x}<br>%{y:.4g}<extra>out of control</extra>")


# ── Distribution ────────────────────────────────────────────────────────────

def density_kde(df, m, opts, ctx):
    x, color = m["x"], m.get("color")
    _need_num(df, x, "X variable", "Density (KDE) Plot")
    bw = float(opts.get("kde_bw") or 1.0)
    series = []
    for name, g in _groups(df, color, 20, "Density (KDE) Plot"):
        v = g[x].dropna().to_numpy(dtype=float)
        if len(v) > 1 and np.ptp(v) > 0:
            series.append((name, v))
    if not series:
        raise ChartError(f"Density (KDE) Plot needs at least two distinct values of '{x}'.")
    lo = min(v.min() for _, v in series)
    hi = max(v.max() for _, v in series)
    pad = (hi - lo) * 0.1
    xs = np.linspace(lo - pad, hi + pad, 400)
    fig = go.Figure()
    for i, (name, v) in enumerate(series):
        kde = stats.gaussian_kde(v)
        kde.set_bandwidth(kde.factor * bw)
        fig.add_trace(go.Scatter(
            x=xs, y=kde(xs), mode="lines", fill="tozeroy", name=name or x,
            line=dict(color=_col(ctx, i), width=2), opacity=0.75,
            hovertemplate=f"{x}=%{{x:.4g}}<br>density=%{{y:.4g}}<extra>{name or ''} (n={len(v)})</extra>"))
    fig.update_layout(showlegend=bool(color))
    return fig, x, "Density", None


def raincloud(df, m, opts, ctx):
    y, group = m["y"], m.get("x")
    _need_num(df, y, "Y variable", "Raincloud Plot")
    fig = go.Figure()
    drawn = 0
    for i, (name, g) in enumerate(_groups(df, group, 30, "Raincloud Plot")):
        v = g[y].dropna().to_numpy(dtype=float)
        if not len(v):
            continue
        drawn += 1
        # Half-violin (cloud) above the line, box on it, raw points (rain) below.
        fig.add_trace(go.Violin(
            x=v, name=name or y, orientation="h", side="positive", width=1.4,
            points="all", pointpos=-0.55, jitter=0.35, box_visible=True, meanline_visible=True,
            line=dict(color=_col(ctx, i)), marker=dict(size=3, opacity=0.55),
            hoveron="violins+points"))
    if not drawn:
        raise ChartError(f"Raincloud Plot: '{y}' has no values.")
    fig.update_layout(showlegend=False, violinmode="overlay")
    ctx["height"] = max(450, 140 * drawn + 120)
    return fig, y, group or "", None


# ── Comparison ──────────────────────────────────────────────────────────────

def _spread(values, kind):
    n = len(values)
    if n < 2:
        return None
    sd = float(np.std(values, ddof=1))
    if kind == "SD":
        return sd
    se = sd / np.sqrt(n)
    return se if kind == "SE" else se * float(stats.t.ppf(0.975, n - 1))


def means_plot(df, m, opts, ctx):
    x, y, color = m["x"], m["y"], m.get("color")
    _need_num(df, y, "Y variable", "Means Plot (CI)")
    kind = opts.get("means_error") or "95% CI"
    levels = [str(k) for k, _ in df.groupby(x, sort=True)]
    fig = go.Figure()
    for i, (name, g) in enumerate(_groups(df, color if color != x else None, 20, "Means Plot (CI)")):
        by = {str(k): sub[y].dropna().to_numpy(dtype=float) for k, sub in g.groupby(x, sort=True)}
        xs = [lv for lv in levels if lv in by and len(by[lv])]
        means = [float(by[lv].mean()) for lv in xs]
        errs = [_spread(by[lv], kind) for lv in xs]
        ns = [len(by[lv]) for lv in xs]
        fig.add_trace(go.Scatter(
            x=xs, y=means, mode="lines+markers", name=name or f"Mean of {y}",
            line=dict(color=_col(ctx, i), width=2), marker=dict(size=9),
            error_y=dict(type="data", array=errs, visible=True, width=6),
            customdata=ns,
            hovertemplate=f"{x}=%{{x}}<br>mean=%{{y:.4g}}<br>n=%{{customdata}}<extra>{name or ''}</extra>"))
    fig.update_layout(showlegend=bool(color and color != x))
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=levels)
    return fig, x, f"Mean of {y} (± {kind})", None


def lollipop(df, m, opts, ctx):
    x, y = m["x"], m.get("y")
    if y:
        _need_num(df, y, "Y variable", "Lollipop Chart")
        summary = df.groupby(x, sort=True)[y].mean().dropna()
        label = f"Mean of {y}"
    else:
        summary = df.groupby(x, sort=True).size()
        label = "Count"
    if summary.empty:
        raise ChartError("Lollipop Chart: nothing to summarise.")
    if len(summary) > 80:
        raise ChartError(f"Lollipop Chart: '{x}' has {len(summary)} categories (limit 80).")
    if opts.get("lollipop_sort", True):
        summary = summary.sort_values(ascending=True)
    cats = [str(c) for c in summary.index]
    vals = summary.to_numpy(dtype=float)
    stem_x, stem_y = [], []
    for c, v in zip(cats, vals):
        stem_x += [0, v, None]
        stem_y += [c, c, None]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=stem_x, y=stem_y, mode="lines", showlegend=False, hoverinfo="skip",
                             line=dict(color=_muted(ctx), width=2)))
    fig.add_trace(go.Scatter(x=vals, y=cats, mode="markers", name=label,
                             marker=dict(size=12, color=_col(ctx, 0)),
                             hovertemplate=f"%{{y}}<br>{label}=%{{x:.4g}}<extra></extra>"))
    fig.update_layout(showlegend=False)
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=cats)
    ctx["height"] = max(450, 22 * len(cats) + 160)
    return fig, label, x, None


def dumbbell(df, m, opts, ctx):
    cat, a, b = m["y"], m["x"], m["y2"]
    _need_num(df, a, "first value", "Dumbbell Plot")
    _need_num(df, b, "second value", "Dumbbell Plot")
    summary = df.groupby(cat, sort=True)[[a, b]].mean().dropna()
    if summary.empty:
        raise ChartError("Dumbbell Plot: no category has both values.")
    if len(summary) > 60:
        raise ChartError(f"Dumbbell Plot: '{cat}' has {len(summary)} categories (limit 60).")
    summary = summary.assign(_d=summary[b] - summary[a]).sort_values("_d")
    cats = [str(c) for c in summary.index]
    lx, ly = [], []
    for c, va, vb in zip(cats, summary[a], summary[b]):
        lx += [va, vb, None]
        ly += [c, c, None]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=lx, y=ly, mode="lines", showlegend=False, hoverinfo="skip",
                             line=dict(color=_muted(ctx), width=3)))
    for i, col in enumerate((a, b)):
        fig.add_trace(go.Scatter(x=summary[col].to_numpy(), y=cats, mode="markers", name=col,
                                 marker=dict(size=12, color=_col(ctx, i)),
                                 hovertemplate=f"%{{y}}<br>{col}=%{{x:.4g}}<extra></extra>"))
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=cats)
    ctx["height"] = max(450, 24 * len(cats) + 160)
    return fig, f"{a} → {b}", cat, None


def paired_plot(df, m, opts, ctx):
    a, b, color = m["y"], m["y2"], m.get("color")
    _need_num(df, a, "first measurement", "Paired (Before-After) Plot")
    _need_num(df, b, "second measurement", "Paired (Before-After) Plot")
    clean = df.dropna(subset=[a, b])
    if clean.empty:
        raise ChartError("Paired (Before-After) Plot: no row has both measurements.")
    fig = go.Figure()
    for i, (name, g) in enumerate(_groups(clean, color, 12, "Paired (Before-After) Plot")):
        va, vb = g[a].to_numpy(dtype=float), g[b].to_numpy(dtype=float)
        xs = np.tile([0.0, 1.0, np.nan], len(g))
        ys = np.column_stack([va, vb, np.full(len(g), np.nan)]).ravel()
        c = _col(ctx, i)
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines+markers", name=name or "Pairs",
                                 legendgroup=name or "pairs", opacity=0.35,
                                 line=dict(color=c, width=1), marker=dict(size=4),
                                 hovertemplate="%{y:.4g}<extra></extra>"))
        fig.add_trace(go.Scatter(x=[0, 1], y=[va.mean(), vb.mean()], mode="lines+markers",
                                 name=f"Mean{f' ({name})' if name else ''}",
                                 legendgroup=name or "pairs",
                                 line=dict(color=c, width=4), marker=dict(size=11, symbol="diamond"),
                                 hovertemplate="mean=%{y:.4g}<extra></extra>"))
    diff = clean[b] - clean[a]
    fig.update_xaxes(tickvals=[0, 1], ticktext=[a, b], range=[-0.3, 1.3])
    title = f"Paired change: mean difference = {diff.mean():.4g} (n = {len(diff)} pairs)"
    return fig, "", "Value", title


def population_pyramid(df, m, opts, ctx):
    band, side, w = m["x"], m["color"], m.get("y")
    levels = sorted(str(v) for v in df[side].dropna().unique())
    if len(levels) != 2:
        raise ChartError(f"Population Pyramid needs a grouping variable with exactly 2 groups; "
                         f"'{side}' has {len(levels)}.")
    if w:
        _need_num(df, w, "count/weight variable", "Population Pyramid")
        tab = df.pivot_table(index=band, columns=side, values=w, aggfunc="sum", fill_value=0)
        label = f"Sum of {w}"
    else:
        tab = pd.crosstab(df[band], df[side])
        label = "Count"
    tab.columns = [str(c) for c in tab.columns]
    tab = tab.reindex(columns=levels, fill_value=0)
    bands = [str(i) for i in tab.index]
    left, right = tab[levels[0]].to_numpy(dtype=float), tab[levels[1]].to_numpy(dtype=float)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=bands, x=-left, orientation="h", name=levels[0], customdata=left,
                         marker_color=_col(ctx, 0),
                         hovertemplate=f"%{{y}}<br>{levels[0]}: %{{customdata:,.6g}}<extra></extra>"))
    fig.add_trace(go.Bar(y=bands, x=right, orientation="h", name=levels[1], customdata=right,
                         marker_color=_col(ctx, 1),
                         hovertemplate=f"%{{y}}<br>{levels[1]}: %{{customdata:,.6g}}<extra></extra>"))
    # Same scale on both sides, labelled with positive numbers.
    top = float(max(left.max(), right.max(), 1))
    ticks = np.linspace(-top, top, 9)
    fig.update_layout(barmode="relative", bargap=0.08)
    fig.update_xaxes(range=[-top * 1.05, top * 1.05], tickvals=ticks,
                     ticktext=[f"{abs(t):,.4g}" for t in ticks])
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=bands)
    return fig, label, band, None


# ── Composition ─────────────────────────────────────────────────────────────

def _crosstab(df, rows, cols, weight, chart):
    if weight:
        _need_num(df, weight, "weight variable", chart)
        tab = df.pivot_table(index=rows, columns=cols, values=weight, aggfunc="sum", fill_value=0)
    else:
        tab = pd.crosstab(df[rows], df[cols])
    tab = tab.loc[tab.sum(axis=1) > 0]
    if tab.empty:
        raise ChartError(f"{chart}: no data to tabulate.")
    if tab.shape[0] > 60 or tab.shape[1] > 30:
        raise ChartError(f"{chart}: too many categories ({tab.shape[0]} × {tab.shape[1]}).")
    return tab


def stacked_100(df, m, opts, ctx):
    x, color, w = m["x"], m["color"], m.get("y")
    tab = _crosstab(df, x, color, w, "100% Stacked Bar")
    pct = tab.div(tab.sum(axis=1), axis=0) * 100
    cats = [str(c) for c in tab.index]
    fig = go.Figure()
    for i, level in enumerate(tab.columns):
        fig.add_trace(go.Bar(x=cats, y=pct[level].to_numpy(), name=str(level),
                             marker_color=_col(ctx, i), customdata=tab[level].to_numpy(),
                             hovertemplate=f"%{{x}}<br>{level}: %{{y:.1f}}% (%{{customdata:,.6g}})<extra></extra>"))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(type="category")
    fig.update_yaxes(range=[0, 100], ticksuffix="%")
    return fig, x, f"Percent within {x}", None


def mosaic(df, m, opts, ctx):
    x, y = m["x"], m["y"]
    tab = _crosstab(df, x, y, None, "Mosaic Plot")
    total = float(tab.to_numpy().sum())
    widths = (tab.sum(axis=1) / total).to_numpy(dtype=float)
    centers = np.cumsum(widths) - widths / 2
    cond = tab.div(tab.sum(axis=1), axis=0)
    edge = "#ffffff" if ctx.get("light") else "#14171f"
    fig = go.Figure()
    for i, level in enumerate(tab.columns):
        fig.add_trace(go.Bar(
            x=centers, y=cond[level].to_numpy(dtype=float), width=widths, name=str(level),
            marker=dict(color=_col(ctx, i), line=dict(color=edge, width=2)),
            customdata=np.column_stack([tab[level].to_numpy(), [str(c) for c in tab.index]]),
            hovertemplate=(f"{x}=%{{customdata[1]}}<br>{y}={level}<br>"
                           "n=%{customdata[0]}<br>%{y:.1%} of column<extra></extra>")))
    fig.update_layout(barmode="stack", bargap=0)
    fig.update_xaxes(tickvals=centers, ticktext=[str(c) for c in tab.index], range=[0, 1])
    fig.update_yaxes(range=[0, 1], tickformat=".0%")
    chi2, p, dof, _ = stats.chi2_contingency(tab.to_numpy()) if min(tab.shape) > 1 else (np.nan, np.nan, 0, None)
    title = "Mosaic Plot"
    if np.isfinite(p):
        title += f": χ²({dof}) = {chi2:.2f}, p = {p:.3g}"
    return fig, f"{x} (width = share of rows)", f"Share of {y}", title


# ── Time series ─────────────────────────────────────────────────────────────

def calendar_heatmap(df, m, opts, ctx):
    x, y = m["x"], m.get("y")
    try:
        dates = pd.to_datetime(df[x], errors="coerce")
    except Exception as exc:  # noqa: BLE001
        raise ChartError(f"Calendar Heatmap: '{x}' could not be read as dates.") from exc
    if dates.notna().sum() == 0 or _is_num(df, x):
        raise ChartError(f"Calendar Heatmap needs a date variable; '{x}' holds no dates.")
    if y:
        _need_num(df, y, "value variable", "Calendar Heatmap")
        daily = df[y].groupby(dates.dt.normalize()).sum()
        label = f"Sum of {y}"
    else:
        daily = dates.dropna().groupby(dates.dt.normalize()).size()
        label = "Count"
    daily = daily[daily.index.notna()]
    first = daily.index.min() - pd.Timedelta(days=int(daily.index.min().weekday()))
    weeks = int((daily.index.max() - first).days // 7) + 1
    if weeks > 530:
        raise ChartError("Calendar Heatmap: the dates span more than 10 years.")
    z = np.full((7, weeks), np.nan)
    text = np.full((7, weeks), "", dtype=object)
    for wk in range(weeks):
        for wd in range(7):
            text[wd, wk] = (first + pd.Timedelta(days=wk * 7 + wd)).strftime("%a %d %b %Y")
    for day, value in daily.items():
        z[day.weekday(), (day - first).days // 7] = value
    week_starts = [first + pd.Timedelta(days=7 * wk) for wk in range(weeks)]
    fig = go.Figure(go.Heatmap(
        z=z, x=week_starts, y=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        text=text, colorscale=opts.get("colorscale", "Viridis"), xgap=2, ygap=2,
        hoverongaps=False, colorbar=dict(title=label),
        hovertemplate=f"%{{text}}<br>{label}: %{{z:,.6g}}<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    ctx["height"] = 380
    return fig, "Week starting", "", None


def _acf(y, nlags):
    d = y - y.mean()
    denom = float(np.dot(d, d))
    return np.array([1.0] + [float(np.dot(d[:-k], d[k:])) / denom for k in range(1, nlags + 1)])


def _pacf_from_acf(r):
    """Durbin-Levinson recursion on the autocorrelations ``r[0..L]``."""
    nlags = len(r) - 1
    phi = np.zeros((nlags + 1, nlags + 1))
    out = np.zeros(nlags + 1)
    out[0] = 1.0
    if nlags >= 1:
        phi[1, 1] = out[1] = r[1]
    for k in range(2, nlags + 1):
        num = r[k] - np.dot(phi[k - 1, 1:k], r[1:k][::-1])
        den = 1.0 - np.dot(phi[k - 1, 1:k], r[1:k])
        phi[k, k] = num / den if den else np.nan
        phi[k, 1:k] = phi[k - 1, 1:k] - phi[k, k] * phi[k - 1, 1:k][::-1]
        out[k] = phi[k, k]
    return out


def acf_pacf(df, m, opts, ctx):
    y, order = m["y"], m.get("x")
    _need_num(df, y, "series (Y variable)", "ACF / PACF Plot")
    frame = df
    if order and (_is_num(df, order) or pd.api.types.is_datetime64_any_dtype(df[order])):
        frame = df.sort_values(order, kind="stable")
    v = frame[y].dropna().to_numpy(dtype=float)
    n = len(v)
    if n < 8 or np.ptp(v) == 0:
        raise ChartError("ACF / PACF Plot needs at least 8 varying observations in order.")
    nlags = int(min(max(int(opts.get("acf_lags") or 20), 1), n // 2 - 1))
    r = _acf(v, nlags)
    pr = _pacf_from_acf(r)
    lags = np.arange(1, nlags + 1)
    band = 1.96 / np.sqrt(n)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                        subplot_titles=("Autocorrelation (ACF)", "Partial autocorrelation (PACF)"))
    for row, (name, vals) in enumerate((("ACF", r[1:]), ("PACF", pr[1:])), start=1):
        fig.add_trace(go.Bar(x=lags, y=vals, name=name, width=0.25, marker_color=_col(ctx, row - 1),
                             hovertemplate=f"lag %{{x}}<br>{name}=%{{y:.3f}}<extra></extra>"),
                      row=row, col=1)
        for lim in (band, -band):
            fig.add_hline(y=lim, line_dash="dash", line_color="#E45756", line_width=1, row=row, col=1)
        fig.add_hline(y=0, line_color=_muted(ctx), line_width=1, row=row, col=1)
        fig.update_yaxes(title_text=name, row=row, col=1)
    fig.update_xaxes(title_text="Lag", row=2, col=1)
    fig.update_layout(showlegend=False)
    ctx["height"] = 620
    return fig, "", "ACF", f"ACF / PACF of {y} (n = {n}; dashed = ±1.96/√n)"


# ── Quality / SPC ───────────────────────────────────────────────────────────

# Shewhart constants by subgroup size n: (A2, D3, D4, d2)
_SPC = {
    2: (1.880, 0.0, 3.267, 1.128), 3: (1.023, 0.0, 2.574, 1.693), 4: (0.729, 0.0, 2.282, 2.059),
    5: (0.577, 0.0, 2.114, 2.326), 6: (0.483, 0.0, 2.004, 2.534), 7: (0.419, 0.076, 1.924, 2.704),
    8: (0.373, 0.136, 1.864, 2.847), 9: (0.337, 0.184, 1.816, 2.970), 10: (0.308, 0.223, 1.777, 3.078),
}


def _ordered(df, y, order):
    frame = df.dropna(subset=[y])
    if order and (_is_num(frame, order) or pd.api.types.is_datetime64_any_dtype(frame[order])):
        frame = frame.sort_values(order, kind="stable")
    labels = frame[order].to_numpy() if order else np.arange(1, len(frame) + 1)
    return frame, labels


def _limit_lines(fig, row, center, ucl, lcl, ctx):
    fig.add_hline(y=center, line_color="#2a9d8f", line_width=1.5, row=row, col=1,
                  annotation_text=f"CL={center:.4g}", annotation_position="right")
    fig.add_hline(y=ucl, line_color="#E45756", line_dash="dash", line_width=1.5, row=row, col=1,
                  annotation_text=f"UCL={ucl:.4g}", annotation_position="right")
    if lcl is not None:
        fig.add_hline(y=lcl, line_color="#E45756", line_dash="dash", line_width=1.5, row=row, col=1,
                      annotation_text=f"LCL={lcl:.4g}", annotation_position="right")


def imr_chart(df, m, opts, ctx):
    y, order = m["y"], m.get("x")
    _need_num(df, y, "measurement (Y variable)", "I-MR Chart")
    frame, labels = _ordered(df, y, order)
    v = frame[y].to_numpy(dtype=float)
    if len(v) < 3:
        raise ChartError("I-MR Chart needs at least 3 observations.")
    mr = np.abs(np.diff(v))
    mr_bar, mean = float(mr.mean()), float(v.mean())
    ucl, lcl = mean + 2.66 * mr_bar, mean - 2.66 * mr_bar
    mr_ucl = 3.267 * mr_bar
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=("Individuals", "Moving range"))
    fig.add_trace(go.Scatter(x=labels, y=v, mode="lines+markers", name=y,
                             line=dict(color=_col(ctx, 0)), marker=dict(size=5)), row=1, col=1)
    out = (v > ucl) | (v < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, v, out), row=1, col=1)
    _limit_lines(fig, 1, mean, ucl, lcl, ctx)
    fig.add_trace(go.Scatter(x=labels[1:], y=mr, mode="lines+markers", name="Moving range",
                             line=dict(color=_col(ctx, 1)), marker=dict(size=5)), row=2, col=1)
    mr_out = mr > mr_ucl
    if mr_out.any():
        alarm = _alarm_trace(labels[1:], mr, mr_out)
        alarm.showlegend = False
        fig.add_trace(alarm, row=2, col=1)
    _limit_lines(fig, 2, mr_bar, mr_ucl, None, ctx)
    fig.update_yaxes(title_text="Moving range", row=2, col=1)
    fig.update_xaxes(title_text=order or "Observation", row=2, col=1)
    fig.update_layout(margin=dict(r=90))
    ctx["height"] = 640
    n_out = int(out.sum())
    return fig, "", y, f"I-MR Chart of {y}: {n_out} point{'s' if n_out != 1 else ''} beyond 3σ limits"


def xbar_r_chart(df, m, opts, ctx):
    y, sub = m["y"], m["x"]
    _need_num(df, y, "measurement (Y variable)", "Xbar-R Chart")
    frame = df.dropna(subset=[y, sub])
    grouped = frame.groupby(sub, sort=_is_num(frame, sub))[y]
    sizes = grouped.size()
    if sizes.empty:
        raise ChartError("Xbar-R Chart: no subgroups found.")
    n = int(sizes.mode().iloc[0])
    if n not in _SPC:
        raise ChartError(f"Xbar-R Chart needs subgroups of 2–10 observations; '{sub}' gives "
                         f"subgroups of {n}. Use an I-MR Chart for individual values.")
    keep = sizes[sizes == n].index
    dropped = len(sizes) - len(keep)
    means = grouped.mean().loc[keep]
    ranges = (grouped.max() - grouped.min()).loc[keep]
    if len(means) < 2:
        raise ChartError("Xbar-R Chart needs at least 2 complete subgroups.")
    a2, d3, d4, _ = _SPC[n]
    xbarbar, rbar = float(means.mean()), float(ranges.mean())
    ucl, lcl = xbarbar + a2 * rbar, xbarbar - a2 * rbar
    r_ucl, r_lcl = d4 * rbar, d3 * rbar
    labels = np.array([str(k) for k in means.index])
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=("Subgroup means (X̄)", "Subgroup ranges (R)"))
    mv, rv = means.to_numpy(dtype=float), ranges.to_numpy(dtype=float)
    fig.add_trace(go.Scatter(x=labels, y=mv, mode="lines+markers", name="Mean",
                             line=dict(color=_col(ctx, 0)), marker=dict(size=6)), row=1, col=1)
    out = (mv > ucl) | (mv < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, mv, out), row=1, col=1)
    _limit_lines(fig, 1, xbarbar, ucl, lcl, ctx)
    fig.add_trace(go.Scatter(x=labels, y=rv, mode="lines+markers", name="Range",
                             line=dict(color=_col(ctx, 1)), marker=dict(size=6)), row=2, col=1)
    r_out = (rv > r_ucl) | (rv < r_lcl)
    if r_out.any():
        alarm = _alarm_trace(labels, rv, r_out)
        alarm.showlegend = False
        fig.add_trace(alarm, row=2, col=1)
    _limit_lines(fig, 2, rbar, r_ucl, r_lcl if d3 > 0 else None, ctx)
    fig.update_xaxes(type="category")
    fig.update_xaxes(title_text=sub, row=2, col=1)
    fig.update_yaxes(title_text="Range", row=2, col=1)
    fig.update_layout(margin=dict(r=90))
    ctx["height"] = 640
    title = f"Xbar-R Chart of {y} (subgroup size {n}, {len(means)} subgroups)"
    if dropped:
        title += f"; {dropped} subgroup{'s' if dropped != 1 else ''} of another size left out"
    return fig, "", f"Mean of {y}", title


def _attribute_chart(df, m, ctx, chart, proportion):
    cnt, size, order = m["y"], m["y2"], m.get("x")
    _need_num(df, cnt, "count (Y variable)", chart)
    _need_num(df, size, "sample size", chart)
    frame = df.dropna(subset=[cnt, size])
    frame = frame[frame[size] > 0]
    if order and (_is_num(frame, order) or pd.api.types.is_datetime64_any_dtype(frame[order])):
        frame = frame.sort_values(order, kind="stable")
    if len(frame) < 2:
        raise ChartError(f"{chart} needs at least 2 samples with a positive size.")
    d, n = frame[cnt].to_numpy(dtype=float), frame[size].to_numpy(dtype=float)
    if (d < 0).any():
        raise ChartError(f"{chart}: '{cnt}' contains negative counts.")
    if proportion and (d > n).any():
        raise ChartError(f"{chart}: '{cnt}' exceeds '{size}' in some rows; a P Chart needs the "
                         "number of defective items out of the items inspected.")
    center = float(d.sum() / n.sum())
    sigma = np.sqrt(center * (1 - center) / n) if proportion else np.sqrt(center / n)
    ucl = center + 3 * sigma
    if proportion:
        ucl = np.minimum(ucl, 1.0)
    lcl = np.maximum(center - 3 * sigma, 0.0)
    stat = d / n
    labels = (np.array([str(v) for v in frame[order]]) if order and not _is_num(frame, order)
              else (frame[order].to_numpy() if order else np.arange(1, len(frame) + 1)))
    what = "Proportion defective" if proportion else "Defects per unit"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=labels, y=stat, mode="lines+markers", name=what,
                             line=dict(color=_col(ctx, 0)), marker=dict(size=6),
                             customdata=np.column_stack([d, n]),
                             hovertemplate="%{x}<br>%{y:.4g} (%{customdata[0]:g} / %{customdata[1]:g})<extra></extra>"))
    for name, lim in (("UCL", ucl), ("LCL", lcl)):
        fig.add_trace(go.Scatter(x=labels, y=lim, mode="lines", name=name, line_shape="hvh",
                                 line=dict(color="#E45756", dash="dash", width=1.5),
                                 showlegend=name == "UCL", legendgroup="limits",
                                 hovertemplate=f"{name}=%{{y:.4g}}<extra></extra>"))
    fig.add_hline(y=center, line_color="#2a9d8f", line_width=1.5,
                  annotation_text=f"CL={center:.4g}", annotation_position="right")
    out = (stat > ucl) | (stat < lcl)
    if out.any():
        fig.add_trace(_alarm_trace(labels, stat, out))
    fig.update_layout(margin=dict(r=90))
    n_out = int(out.sum())
    title = f"{chart}: centre line {center:.4g}, {n_out} point{'s' if n_out != 1 else ''} beyond limits"
    return fig, order or "Sample", what, title


def p_chart(df, m, opts, ctx):
    return _attribute_chart(df, m, ctx, "P Chart", proportion=True)


def u_chart(df, m, opts, ctx):
    return _attribute_chart(df, m, ctx, "U Chart", proportion=False)


def _spec(opts, key):
    v = opts.get(key)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v) else None


def capability_histogram(df, m, opts, ctx):
    x = m["x"]
    _need_num(df, x, "measurement (X variable)", "Capability Histogram")
    v = df[x].dropna().to_numpy(dtype=float)
    if len(v) < 5 or np.ptp(v) == 0:
        raise ChartError("Capability Histogram needs at least 5 varying measurements.")
    lsl, usl = _spec(opts, "spec_lsl"), _spec(opts, "spec_usl")
    if lsl is not None and usl is not None and lsl >= usl:
        raise ChartError("Capability Histogram: the lower spec limit must be below the upper one.")
    mean, s_overall = float(v.mean()), float(v.std(ddof=1))
    # Within (short-term) sigma from the average moving range, in data order.
    s_within = float(np.abs(np.diff(v)).mean() / 1.128) or s_overall
    nb = max(int(opts.get("cap_bins") or 30), 5)
    lo, hi = float(v.min()), float(v.max())
    width = (hi - lo) / nb
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=v, xbins=dict(start=lo, end=hi + width * 1e-9, size=width),
                               name=x, marker_color=_col(ctx, 0), opacity=0.75))
    span_lo = min(lo, lsl if lsl is not None else lo) - 3 * width
    span_hi = max(hi, usl if usl is not None else hi) + 3 * width
    xs = np.linspace(span_lo, span_hi, 300)
    for name, s, dash in (("Overall", s_overall, "solid"), ("Within", s_within, "dash")):
        fig.add_trace(go.Scatter(x=xs, y=stats.norm.pdf(xs, mean, s) * len(v) * width, mode="lines",
                                 name=f"Normal ({name.lower()} σ = {s:.4g})",
                                 line=dict(color="#E45756" if name == "Overall" else "#f4a261",
                                           width=2, dash=dash)))
    for label, lim in (("LSL", lsl), ("USL", usl)):
        if lim is not None:
            fig.add_vline(x=lim, line_color="#e9c46a", line_dash="dash", line_width=2,
                          annotation_text=f"{label}={lim:g}")
    fig.add_vline(x=mean, line_color="#2a9d8f", line_width=1.5, annotation_text=f"Mean={mean:.4g}",
                  annotation_position="bottom right")

    def indices(s):
        sides = [(usl - mean) / (3 * s)] if usl is not None else []
        sides += [(mean - lsl) / (3 * s)] if lsl is not None else []
        both = (usl - lsl) / (6 * s) if lsl is not None and usl is not None else None
        return both, (min(sides) if sides else None)

    cp, cpk = indices(s_within)
    pp, ppk = indices(s_overall)
    parts = []
    for label, val in (("Cp", cp), ("Cpk", cpk), ("Pp", pp), ("Ppk", ppk)):
        if val is not None:
            parts.append(f"{label} = {val:.2f}")
    if parts:
        below = float((v < lsl).mean() * 100) if lsl is not None else 0.0
        above = float((v > usl).mean() * 100) if usl is not None else 0.0
        title = f"Capability of {x}: " + ", ".join(parts) + f" ({below + above:.1f}% observed out of spec)"
    else:
        title = f"Capability of {x}: enter a lower and/or upper spec limit to get Cp, Cpk, Pp, Ppk"
    return fig, x, "Count", title


# ── Clinical / Diagnostic ───────────────────────────────────────────────────

def _km_table(t, e):
    """Kaplan-Meier estimate with a log-transformed 95% CI (R's default)."""
    times = np.unique(t)
    s, var = 1.0, 0.0
    xs, ys, lo, hi = [0.0], [1.0], [1.0], [1.0]
    for ti in times:
        at_risk = int((t >= ti).sum())
        d = int(e[t == ti].sum())
        if at_risk > 0 and d > 0:
            s *= 1 - d / at_risk
            if at_risk > d:
                var += d / (at_risk * (at_risk - d))
        se = np.sqrt(var)
        xs.append(float(ti))
        ys.append(s)
        lo.append(s * np.exp(-1.96 * se) if s > 0 else 0.0)
        hi.append(min(1.0, s * np.exp(1.96 * se)) if s > 0 else 0.0)
    return np.array(xs), np.array(ys), np.array(lo), np.array(hi)


def _median_survival(xs, ys):
    below = np.where(ys <= 0.5)[0]
    return float(xs[below[0]]) if len(below) else None


def _logrank(t, e, g):
    """k-sample log-rank test: returns (chi-square, df, p)."""
    levels = np.unique(g)
    k = len(levels)
    obs_minus_exp = np.zeros(k)
    cov = np.zeros((k, k))
    for ti in np.unique(t[e == 1]):
        at_risk = t >= ti
        n = at_risk.sum()
        d = ((t == ti) & (e == 1)).sum()
        nj = np.array([(at_risk & (g == lv)).sum() for lv in levels], dtype=float)
        dj = np.array([((t == ti) & (e == 1) & (g == lv)).sum() for lv in levels], dtype=float)
        obs_minus_exp += dj - d * nj / n
        if n > 1:
            frac = nj / n
            cov += d * (n - d) / (n - 1) * (np.diag(frac) - np.outer(frac, frac))
    z, v = obs_minus_exp[:-1], cov[:-1, :-1]
    chi2 = float(z @ np.linalg.pinv(v) @ z)
    return chi2, k - 1, float(stats.chi2.sf(chi2, k - 1))


def kaplan_meier(df, m, opts, ctx):
    time, event, color = m["x"], m["y"], m.get("color")
    _need_num(df, time, "time variable", "Kaplan-Meier Plot")
    frame = df.dropna(subset=[time, event])
    ev = frame[event]
    if pd.api.types.is_bool_dtype(ev):
        ev = ev.astype(int)
    if pd.api.types.is_numeric_dtype(ev):
        from event_coding import as_event01
        ev = pd.Series(as_event01(ev.to_numpy()), index=ev.index)
    if not pd.api.types.is_numeric_dtype(ev) or not set(np.unique(ev)) <= {0, 1}:
        raise ChartError(f"Kaplan-Meier Plot: the event variable '{event}' must be coded 0/1 "
                         "(1 = event occurred, 0 = censored) or 1/2 (2 = event).")
    if (frame[time] < 0).any():
        raise ChartError(f"Kaplan-Meier Plot: '{time}' contains negative times.")
    if frame.empty:
        raise ChartError("Kaplan-Meier Plot: no rows have both a time and an event value.")
    frame = frame.assign(**{event: ev.astype(int)})
    show_ci = opts.get("km_ci", True)
    show_cens = opts.get("km_censor", True)
    groups = _groups(frame, color, 12, "Kaplan-Meier Plot")
    fig = go.Figure()
    for i, (name, g) in enumerate(groups):
        t, e = g[time].to_numpy(dtype=float), g[event].to_numpy(dtype=int)
        xs, ys, lo, hi = _km_table(t, e)
        c = _col(ctx, i)
        med = _median_survival(xs, ys)
        label = f"{name or 'All'} (n={len(t)}, events={int(e.sum())}" + \
                (f", median={med:.4g})" if med is not None else ", median not reached)")
        if show_ci:
            # Step-shaped band: duplicate each time so the fill follows the stairs.
            sx = np.repeat(xs, 2)[1:]
            s_hi, s_lo = np.repeat(hi, 2)[:-1], np.repeat(lo, 2)[:-1]
            fig.add_trace(go.Scatter(
                x=np.concatenate([sx, sx[::-1]]), y=np.concatenate([s_hi, s_lo[::-1]]),
                fill="toself", mode="none", fillcolor=c, opacity=0.18, showlegend=False,
                legendgroup=label, hoverinfo="skip", name=f"95% CI {name or ''}".strip()))
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line_shape="hv", name=label,
                                 legendgroup=label, line=dict(color=c, width=2.5),
                                 hovertemplate=f"{time}=%{{x:.4g}}<br>S(t)=%{{y:.3f}}<extra>{name or ''}</extra>"))
        if show_cens and (e == 0).any():
            ct = np.sort(t[e == 0])
            cs = ys[np.searchsorted(xs, ct, side="right") - 1]
            fig.add_trace(go.Scatter(x=ct, y=cs, mode="markers", showlegend=False, legendgroup=label,
                                     name="Censored", marker=dict(symbol="line-ns-open", size=8, color=c,
                                                                  line=dict(width=1.5, color=c)),
                                     hovertemplate=f"censored at {time}=%{{x:.4g}}<extra></extra>"))
    fig.update_yaxes(range=[0, 1.02], tickformat=".0%")
    fig.update_xaxes(rangemode="tozero")
    title = "Kaplan-Meier survival estimate"
    if len(groups) > 1:
        t_all, e_all = frame[time].to_numpy(dtype=float), frame[event].to_numpy(dtype=int)
        chi2, dof, p = _logrank(t_all, e_all, frame[color].astype(str).to_numpy())
        title += f": log-rank χ²({dof}) = {chi2:.2f}, p = {p:.3g}"
    return fig, time, "Survival probability", title


def forest_plot(df, m, opts, ctx):
    label, est, lo, hi = m["y"], m["x"], m["y2"], m["z"]
    for col, role in ((est, "estimate"), (lo, "lower limit"), (hi, "upper limit")):
        _need_num(df, col, role, "Forest Plot")
    frame = df.dropna(subset=[est, lo, hi])
    if frame.empty:
        raise ChartError("Forest Plot: no row has an estimate with both limits.")
    if len(frame) > 100:
        raise ChartError(f"Forest Plot draws one row per study or subgroup; this data has "
                         f"{len(frame)} rows (limit 100). Use a summary table of estimates.")
    e, l, h = (frame[c].to_numpy(dtype=float) for c in (est, lo, hi))
    if ((l > e) | (h < e)).any():
        raise ChartError("Forest Plot: every estimate must lie between its lower and upper limit.")
    names = [str(v) for v in frame[label]]
    # Repeated labels would collapse onto one row; keep rows distinct.
    seen: dict[str, int] = {}
    rows = []
    for nm in names:
        seen[nm] = seen.get(nm, 0) + 1
        rows.append(nm if seen[nm] == 1 else f"{nm} ({seen[nm]})")
    null = float(opts.get("forest_null") or 0)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=e, y=rows, mode="markers", name=est,
        marker=dict(symbol="square", size=10, color=_col(ctx, 0)),
        error_x=dict(type="data", symmetric=False, array=h - e, arrayminus=e - l, width=4,
                     color=_muted(ctx)),
        customdata=np.column_stack([l, h]),
        hovertemplate="%{y}<br>%{x:.4g} [%{customdata[0]:.4g}, %{customdata[1]:.4g}]<extra></extra>"))
    fig.add_vline(x=null, line_dash="dash", line_color=_muted(ctx), line_width=1.5)
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=rows[::-1])
    fig.update_layout(showlegend=False)
    ctx["height"] = max(420, 26 * len(rows) + 170)
    return fig, f"{est} (95% interval: {lo} to {hi})", "", None


def bland_altman(df, m, opts, ctx):
    a, b, color = m["x"], m["y"], m.get("color")
    _need_num(df, a, "first method", "Bland-Altman Plot")
    _need_num(df, b, "second method", "Bland-Altman Plot")
    clean = df.dropna(subset=[a, b])
    if len(clean) < 3:
        raise ChartError("Bland-Altman Plot needs at least 3 paired measurements.")
    scale = opts.get("ba_scale", "Absolute")
    mean_ab = (clean[a] + clean[b]) / 2
    if scale == "Percentage of mean":
        if (mean_ab == 0).any():
            raise ChartError("Bland-Altman Plot: a pair has a mean of 0, so a percentage difference "
                             "is undefined.")
        diff, unit = (clean[a] - clean[b]) / mean_ab * 100, "%"
    elif scale == "Ratio (log scale)":
        if ((clean[a] <= 0) | (clean[b] <= 0)).any():
            raise ChartError("Bland-Altman Plot: ratios need positive measurements in both methods.")
        diff, unit = np.log(clean[a] / clean[b]), "ratio"
    else:
        diff, unit = clean[a] - clean[b], ""
    clean = clean.assign(_mean=mean_ab, _diff=diff)
    bias, sd = float(clean["_diff"].mean()), float(clean["_diff"].std(ddof=1))
    lower, upper = bias - 1.96 * sd, bias + 1.96 * sd
    fig = go.Figure()
    if unit == "ratio":
        # Limits are computed on log(A/B) and drawn back on the ratio scale.
        clean = clean.assign(_diff=np.exp(clean["_diff"]))
        bias, lower, upper = math.exp(bias), math.exp(lower), math.exp(upper)
    for i, (name, g) in enumerate(_groups(clean, color, 20, "Bland-Altman Plot")):
        fig.add_trace(go.Scatter(x=g["_mean"], y=g["_diff"], mode="markers", name=name or "Pairs",
                                 marker=dict(color=_col(ctx, i), size=6, opacity=0.75),
                                 hovertemplate="mean=%{x:.4g}<br>difference=%{y:.4g}<extra></extra>"))
    for value, text, colr, dash in ((upper, f"+1.96 SD = {upper:.3g}", "#E45756", "dash"),
                                    (bias, f"Bias = {bias:.3g}", "#2a9d8f", "solid"),
                                    (lower, f"−1.96 SD = {lower:.3g}", "#E45756", "dash")):
        fig.add_shape(type="line", xref="paper", x0=0, x1=1, yref="y", y0=value, y1=value,
                      line=dict(color=colr, dash=dash, width=1.5))
        fig.add_annotation(xref="paper", x=1, xanchor="right", yref="y", y=value, yanchor="bottom",
                           text=text, showarrow=False, font=dict(color=colr, size=11))
    fig.update_layout(showlegend=bool(color))
    what = {"%": "bias", "ratio": "mean ratio"}.get(unit, "bias")
    sfx = "%" if unit == "%" else ""
    title = (f"Bland-Altman: {what} = {bias:.3g}{sfx}, limits of agreement {lower:.3g}{sfx} to "
             f"{upper:.3g}{sfx} (n = {len(clean)})")
    y_title = {"%": f"Difference ({a} − {b}) as % of mean", "ratio": f"Ratio {a} / {b}"}.get(
        unit, f"Difference ({a} − {b})")
    if unit == "ratio":
        fig.update_yaxes(type="log")
    return fig, f"Mean of {a} and {b}", y_title, title


def roc_curve_chart(df, m, opts, ctx):
    from sklearn.metrics import auc as sk_auc, roc_curve

    score, outcome = m["x"], m["y"]
    _need_num(df, score, "score (X variable)", "ROC Curve")
    clean = df.dropna(subset=[score, outcome])
    levels = sorted(clean[outcome].unique(), key=lambda v: (str(type(v)), v))
    if len(levels) != 2:
        raise ChartError(f"ROC Curve needs an outcome with exactly 2 values; '{outcome}' has "
                         f"{len(levels)}.")
    positive = levels[1]
    truth = (clean[outcome] == positive).to_numpy().astype(int)
    fpr, tpr, thr = roc_curve(truth, clean[score].to_numpy(dtype=float))
    area = float(sk_auc(fpr, tpr))
    best = int(np.argmax(tpr - fpr))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance",
                             line=dict(color=_muted(ctx), dash="dash", width=1.5), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=fpr, y=tpr, mode="lines", name=f"ROC (AUC = {area:.3f})",
                             line=dict(color=_col(ctx, 0), width=2.5), customdata=thr,
                             hovertemplate=("1 − specificity=%{x:.3f}<br>sensitivity=%{y:.3f}"
                                            "<br>threshold=%{customdata:.4g}<extra></extra>")))
    fig.add_trace(go.Scatter(x=[fpr[best]], y=[tpr[best]], mode="markers",
                             name=f"Youden's J: {score} ≥ {thr[best]:.4g}",
                             marker=dict(color="#E45756", size=11, symbol="diamond"),
                             hovertemplate=(f"sensitivity={tpr[best]:.3f}<br>"
                                            f"specificity={1 - fpr[best]:.3f}<extra></extra>")))
    fig.update_xaxes(range=[-0.02, 1.02], constrain="domain")
    fig.update_yaxes(range=[-0.02, 1.02], scaleanchor="x", scaleratio=1)
    title = (f"ROC Curve: AUC = {area:.3f} (positive = {positive}, "
             f"n = {int(truth.sum())} of {len(truth)})")
    return fig, "1 − Specificity (false positive rate)", "Sensitivity (true positive rate)", title


# ── registry ────────────────────────────────────────────────────────────────

def _opt(key, label, kind, default, **extra):
    return {"key": key, "label": label, "kind": kind, "default": default, **extra}


def _chart(category, build, required, optional=(), labels=None, numeric=(), hint="", options=()):
    return {
        "category": category, "build": build,
        "required": list(required), "optional": list(optional),
        "labels": dict(labels or {}), "numeric": list(numeric),
        "hint": hint, "options": list(options),
    }


EXTRA_CHARTS = {
    "Density (KDE) Plot": _chart(
        "Distribution", density_kde, ["x"], ["color"], {"x": "Variable", "color": "Group by"}, ["x"],
        "Smoothed distribution of one variable, one curve per group.",
        [_opt("kde_bw", "Smoothing (×)", "number", 1.0, min=0.2, max=3, step=0.1)]),
    "Raincloud Plot": _chart(
        "Distribution", raincloud, ["y"], ["x"], {"y": "Variable", "x": "Group by"}, ["y"],
        "Density, box and raw points together for each group."),
    "Means Plot (CI)": _chart(
        "Comparison", means_plot, ["x", "y"], ["color"],
        {"x": "Factor (X)", "y": "Outcome", "color": "Second factor (lines)"}, ["y"],
        "Group means joined by lines; a second factor shows interactions.",
        [_opt("means_error", "Error bars", "select", "95% CI", options=["95% CI", "SE", "SD"])]),
    "Lollipop Chart": _chart(
        "Comparison", lollipop, ["x"], ["y"], {"x": "Category", "y": "Value (mean)"}, ["y"],
        "Mean of the value per category, or counts when no value is chosen.",
        [_opt("lollipop_sort", "Sort by value", "boolean", True)]),
    "Dumbbell Plot": _chart(
        "Comparison", dumbbell, ["y", "x", "y2"], [],
        {"y": "Category", "x": "First value", "y2": "Second value"}, ["x", "y2"],
        "Two values per category joined by a line (e.g. before and after)."),
    "Paired (Before-After) Plot": _chart(
        "Comparison", paired_plot, ["y", "y2"], ["color"],
        {"y": "First measurement", "y2": "Second measurement", "color": "Group by"}, ["y", "y2"],
        "One line per subject between two measurements, with the mean change."),
    "Population Pyramid": _chart(
        "Comparison", population_pyramid, ["x", "color"], ["y"],
        {"x": "Age band", "color": "Two groups (e.g. sex)", "y": "Count / weight"}, ["y"],
        "Back-to-back bars for two groups. Rows are counted unless a count variable is given."),
    "100% Stacked Bar": _chart(
        "Composition", stacked_100, ["x", "color"], ["y"],
        {"x": "Category", "color": "Stack by", "y": "Weight / count"}, ["y"],
        "Each bar shows the percentage split of the stacking variable."),
    "Mosaic Plot": _chart(
        "Composition", mosaic, ["x", "y"], [], {"x": "Column variable", "y": "Row variable"}, [],
        "Two categorical variables: column width and segment height are both proportions."),
    "Calendar Heatmap": _chart(
        "Time Series", calendar_heatmap, ["x"], ["y"], {"x": "Date", "y": "Value (summed per day)"}, ["y"],
        "Daily totals laid out by week and weekday; rows are counted when no value is chosen."),
    "ACF / PACF Plot": _chart(
        "Time Series", acf_pacf, ["y"], ["x"], {"y": "Series", "x": "Order by"}, ["y"],
        "Autocorrelation and partial autocorrelation by lag.",
        [_opt("acf_lags", "Lags", "number", 20, min=1, max=100, step=1)]),
    "I-MR Chart": _chart(
        "Quality / SPC", imr_chart, ["y"], ["x"], {"y": "Measurement", "x": "Order by"}, ["y"],
        "Individual values and moving ranges with 3σ control limits."),
    "Xbar-R Chart": _chart(
        "Quality / SPC", xbar_r_chart, ["y", "x"], [], {"y": "Measurement", "x": "Subgroup ID"}, ["y"],
        "Subgroup means and ranges; subgroups must hold 2–10 measurements each."),
    "P Chart": _chart(
        "Quality / SPC", p_chart, ["y", "y2"], ["x"],
        {"y": "Defective count", "y2": "Sample size", "x": "Sample label / order"}, ["y", "y2"],
        "Proportion defective per sample; limits widen for smaller samples."),
    "U Chart": _chart(
        "Quality / SPC", u_chart, ["y", "y2"], ["x"],
        {"y": "Defect count", "y2": "Units inspected", "x": "Sample label / order"}, ["y", "y2"],
        "Defects per unit per sample; limits widen for smaller samples."),
    "Capability Histogram": _chart(
        "Quality / SPC", capability_histogram, ["x"], [], {"x": "Measurement"}, ["x"],
        "Distribution against spec limits with Cp/Cpk (within σ) and Pp/Ppk (overall σ).",
        [_opt("spec_lsl", "Lower spec (LSL)", "number", None, step="any"),
         _opt("spec_usl", "Upper spec (USL)", "number", None, step="any"),
         _opt("cap_bins", "Bins", "number", 30, min=5, max=200, step=1)]),
    "Kaplan-Meier Plot": _chart(
        "Clinical / Diagnostic", kaplan_meier, ["x", "y"], ["color"],
        {"x": "Time", "y": "Event (1 = event, 0 = censored)", "color": "Group by"}, ["x", "y"],
        "Survival curves with 95% CI, censoring marks and a log-rank test across groups.",
        [_opt("km_ci", "95% CI band", "boolean", True),
         _opt("km_censor", "Censoring marks", "boolean", True)]),
    "Forest Plot": _chart(
        "Clinical / Diagnostic", forest_plot, ["y", "x", "y2", "z"], [],
        {"y": "Study / subgroup label", "x": "Estimate", "y2": "Lower limit", "z": "Upper limit"},
        ["x", "y2", "z"],
        "One row per study from a table of estimates and interval limits. "
        "Use a log X scale for ratios.",
        [_opt("forest_null", "No-effect line at", "select", "0", options=["0", "1"])]),
    "Bland-Altman Plot": _chart(
        "Clinical / Diagnostic", bland_altman, ["x", "y"], ["color"],
        {"x": "Method A", "y": "Method B", "color": "Group by"}, ["x", "y"],
        "Agreement between two measurement methods: bias and 95% limits of agreement.",
        [_opt("ba_scale", "Difference as", "select", "Absolute",
              options=["Absolute", "Percentage of mean", "Ratio (log scale)"])]),
    "ROC Curve": _chart(
        "Clinical / Diagnostic", roc_curve_chart, ["x", "y"], [],
        {"x": "Test score", "y": "Outcome (2 values)"}, ["x"],
        "Sensitivity against 1 − specificity with AUC; the higher outcome value is positive."),
}


# More charts live in graph_builder_more, which imports the helpers above.
from graph_builder_more import MORE_CHARTS  # noqa: E402

EXTRA_CHARTS.update(MORE_CHARTS)

from graph_builder_tier2 import TIER2_CHARTS  # noqa: E402

EXTRA_CHARTS.update(TIER2_CHARTS)

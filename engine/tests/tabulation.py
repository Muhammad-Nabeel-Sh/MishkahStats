"""Tabulation — comprehensive table generation for descriptive statistics,
cross-tabulation, diagnostic accuracy, agreement, regression, and effect sizes.

Pure functions `df, dataset_id, *roles, **options -> Result` following the
same conventions as all other test modules.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats as sps
from sklearn.metrics import roc_curve, auc as sk_auc

from results import (
    ci,
    figure,
    format_p_value,
    group_colors,
    info,
    num,
    result,
    step,
    success,
    table,
    warning,
)

# ─── colour palette ──────────────────────────────────────────────────
_PRIMARY = "#4C78A8"
_CONTRAST = "#E45756"
_DARK_BG = "rgba(0,0,0,0)"
_DARK_GRID = "#2e303b"


def _dark(fig, height=420, title=""):
    fig.update_layout(
        template="plotly_dark",
        height=height,
        title=title,
        paper_bgcolor=_DARK_BG,
        plot_bgcolor=_DARK_BG,
    )
    fig.update_xaxes(gridcolor=_DARK_GRID)
    fig.update_yaxes(gridcolor=_DARK_GRID)
    return fig


def _num_col(df, col):
    if col not in df.columns:
        raise ValueError(f"Column not found: {col}")
    return pd.to_numeric(df[col], errors="coerce")


def _cat_col(df, col):
    if col not in df.columns:
        raise ValueError(f"Column not found: {col}")
    return df[col]


# ====================================================================
# 1. DESCRIPTIVE TABULATION
# ====================================================================


def tab_frequency(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    nbins: int = 10,
    show_tally: bool = True,
    show_cumulative: bool = True,
    **_,
) -> dict:
    """Frequency table for one or more numeric variables (binned)."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    counts, labels, n, cum_pct = np.array([]), [], 0, np.array([0.0])
    for v in variables:
        raw = df[v].dropna()
        numeric = pd.api.types.is_numeric_dtype(raw) and raw.nunique() > 12
        if numeric:
            s = _num_col(df, v).dropna()
            n = len(s)
            if n == 0:
                blocks.append(warning(f"No valid data for {v}."))
                continue
            counts, edges = np.histogram(s, bins=nbins)
            labels = [f"{edges[i]:.2g} – {edges[i+1]:.2g}" for i in range(len(edges) - 1)]
        else:
            # Categories (or a few distinct numbers): one row per value, in sorted order.
            vc = raw.value_counts().sort_index()
            n = int(vc.sum())
            if n == 0:
                blocks.append(warning(f"No valid data for {v}."))
                continue
            counts = vc.to_numpy()
            labels = [str(x) for x in vc.index]
        cum = np.cumsum(counts)
        rel = counts / n
        cum_pct = cum / n * 100

        cols = [{"name": "Class Interval" if numeric else "Value", "type": "str"},
                {"name": "Frequency", "type": "float", "format": "d"},
                {"name": "Relative Freq", "type": "float", "format": ".4f"},
                {"name": "Percentage", "type": "float", "format": ".1f"}]
        if show_cumulative:
            cols.append({"name": "Cumulative %", "type": "float", "format": ".1f"})

        rows = []
        for i in range(len(counts)):
            row = [labels[i], int(counts[i]), round(rel[i], 4), round(rel[i] * 100, 1)]
            if show_cumulative:
                row.append(round(cum_pct[i], 1))
            rows.append(row)

        # Totals row
        total_row = ["Total", int(n), 1.0, 100.0]
        if show_cumulative:
            total_row.append(100.0)
        rows.append(total_row)

        blocks.append(table(f"Frequency Table — {v}", cols, rows))

        # Bar chart
        fig = go.Figure()
        fig.add_trace(go.Bar(x=labels, y=counts, marker_color=group_colors(len(labels)), name="Frequency"))
        fig.update_layout(template="plotly_dark", height=320,
                          title=f"Frequency Distribution — {v}",
                          xaxis_title="Class Interval", yaxis_title="Frequency",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
                          xaxis_tickangle=-45)
        blocks.append(figure(f"Frequency Chart — {v}", fig))

    blocks.append(info(
        f"Frequency tables for {len(variables)} variable(s). "
        f"Each class interval shows count, relative frequency, and percentage."
    ))
    steps = [
        step(1, "Class intervals or categories",
             subresult=f"numeric variables: {nbins} equal-width intervals; categorical: one row per value"),
        step(2, "Count observations per interval",
             subresult=f"Variable: {v}, N = {n}",
             table={"columns": ["Class Interval", "Frequency"],
                    "data": [[labels[i], str(int(counts[i]))] for i in range(len(counts))]}),
        step(3, "Relative frequency",
             rf"f_i^{{rel}} = \frac{{f_i}}{{N}} = \frac{{f_i}}{{{n}}}"),
        step(4, "Cumulative percentage",
             rf"F_i^{{\%}} = \frac{{\sum_{{j \leq i}} f_j}}{{N}} \times 100"),
        step(5, "Check the totals",
             subresult=(f"Total frequency = {int(counts.sum())}, final cumulative % = {cum_pct[-1]:.1f}%"
                        if len(counts) else "no data")),
    ]
    return result("tab_frequency", "Frequency Tables", blocks, dataset_id=dataset_id, steps=steps)


def _class_counts(df, v, nbins):
    """Counts per class: equal-width intervals for a numeric variable with more than
    12 distinct values, otherwise one row per value (sorted). Returns
    (counts, labels, upper-bound labels, n, numeric)."""
    raw = df[v].dropna()
    if pd.api.types.is_numeric_dtype(raw) and raw.nunique() > 12:
        s = _num_col(df, v).dropna()
        counts, edges = np.histogram(s, bins=nbins)
        labels = [f"{edges[i]:.2g} – {edges[i+1]:.2g}" for i in range(len(edges) - 1)]
        uppers = [f"≤ {edges[i+1]:.2g}" for i in range(len(edges) - 1)]
        return counts, labels, uppers, int(len(s)), True
    vc = raw.value_counts().sort_index()
    labels = [str(x) for x in vc.index]
    return vc.to_numpy(), labels, labels, int(vc.sum()), False


def tab_relative_frequency(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    nbins: int = 10,
    **_,
) -> dict:
    """Relative frequency table (numeric variables binned, categories one row each)."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    counts, labels, n, rel, numeric = np.array([0]), ["—"], 0, np.array([0.0]), True
    for v in variables:
        counts, labels, _, n, numeric = _class_counts(df, v, nbins)
        if n == 0:
            blocks.append(warning(f"No valid data for {v}."))
            continue
        rel = counts / n

        cols = [{"name": "Class Interval" if numeric else "Value", "type": "str"},
                {"name": "Frequency", "type": "float", "format": "d"},
                {"name": "Relative Freq", "type": "float", "format": ".4f"},
                {"name": "Percentage (%)", "type": "float", "format": ".2f"}]
        rows = [[labels[i], int(counts[i]), round(rel[i], 4), round(rel[i] * 100, 2)]
                for i in range(len(counts))]
        rows.append(["Total", int(n), 1.0, 100.0])

        blocks.append(table(f"Relative Frequency — {v}", cols, rows))

        fig = go.Figure()
        fig.add_trace(go.Bar(x=labels, y=rel * 100, marker_color=group_colors(len(labels)), name="Percentage"))
        fig.update_layout(template="plotly_dark", height=320,
                          title=f"Relative Frequency — {v}",
                          xaxis_title="Class Interval", yaxis_title="Percentage (%)",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
                          xaxis_tickangle=-45)
        blocks.append(figure(f"Relative Frequency Chart — {v}", fig))

    blocks.append(info(
        "Relative frequency = frequency / total N. "
        "Sum of all relative frequencies = 1.0 (100%)."
    ))
    steps = [
        step(1, "Choose the number of class intervals",
             rf"\text{{bins}} = {nbins}"),
        step(2, "Count observations per interval",
             subresult=f"Variable: {v}, N = {n}",
             table={"columns": ["Class Interval", "Frequency"],
                    "data": [[labels[i], str(int(counts[i]))] for i in range(len(counts))]}),
        step(3, "Divide each frequency by N",
             rf"\text{{rel}}_i = \frac{{f_i}}{{N}} = \frac{{f_i}}{{{n}}}"),
        step(4, "Convert to a percentage",
             rf"\%_i = \text{{rel}}_i \times 100"),
        step(5, "Check the totals",
             subresult=f"Sum of relative frequencies = {rel.sum():.4f} (100%)"),
    ]
    return result("tab_relative_frequency", "Relative Frequency Tables", blocks, dataset_id=dataset_id, steps=steps)


def tab_cumulative_frequency(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    nbins: int = 10,
    **_,
) -> dict:
    """Cumulative frequency table (numeric variables binned, categories one row each)."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    counts, labels, n, cum, cum_pct, numeric = np.array([0]), ["—"], 0, np.array([0]), np.array([0.0]), True
    for v in variables:
        counts, _, labels, n, numeric = _class_counts(df, v, nbins)
        if n == 0:
            blocks.append(warning(f"No valid data for {v}."))
            continue
        cum = np.cumsum(counts)
        cum_pct = cum / n * 100

        cols = [{"name": "Upper Bound" if numeric else "Value (≤)", "type": "str"},
                {"name": "Frequency", "type": "float", "format": "d"},
                {"name": "Cumulative Freq", "type": "float", "format": "d"},
                {"name": "Cumulative %", "type": "float", "format": ".1f"}]
        rows = [[labels[i], int(counts[i]), int(cum[i]), round(cum_pct[i], 1)]
                for i in range(len(counts))]

        blocks.append(table(f"Cumulative Frequency — {v}", cols, rows))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=labels, y=cum_pct, mode="lines+markers",
                                 marker_color=_PRIMARY, name="Cumulative %"))
        fig.update_layout(template="plotly_dark", height=320,
                          title=f"Cumulative Frequency — {v}",
                          xaxis_title="Upper Bound", yaxis_title="Cumulative %",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG,
                          xaxis_tickangle=-45)
        blocks.append(figure(f"Cumulative Frequency Chart — {v}", fig))

    blocks.append(info(
        "Cumulative frequency shows how many observations fall at or below each value."
    ))
    steps = [
        step(1, "Order the class intervals",
             subresult=f"Variable: {v}, N = {n}"),
        step(2, "Accumulate frequencies",
             rf"F_i = \sum_{{j=1}}^{{i}} f_j",
             table={"columns": ["Upper Bound", "Cum Freq", "Cum %"],
                    "data": [[labels[i], str(int(cum[i])), num(cum_pct[i], ".1f")] for i in range(len(counts))]}),
        step(3, "Express as a percentage",
             rf"F_i^{{\%}} = \frac{{F_i}}{{N}} \times 100"),
        step(4, "Final cumulative value",
             subresult=f"Total = {int(cum[-1])} of {n} observations ({cum_pct[-1]:.1f}%)"),
    ]
    return result("tab_cumulative_frequency", "Cumulative Frequency Tables", blocks, dataset_id=dataset_id, steps=steps)


def tab_pivot(
    df: pd.DataFrame,
    dataset_id: str,
    row: str | None = None,
    column: str | None = None,
    values: str | None = None,
    aggfunc: str = "mean",
    **_,
) -> dict:
    """Pivot table: aggregate a numeric variable by two categorical variables."""
    if not row:
        raise ValueError("Select a row variable.")
    if not column:
        raise ValueError("Select a column variable.")
    if not values:
        raise ValueError("Select a values (numeric) variable.")
    for v in [row, column, values]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    sub = df[[row, column, values]].dropna()
    if sub.empty:
        raise ValueError("No valid data after removing missing values.")

    agg_map = {"mean": "mean", "sum": "sum", "count": "count",
               "median": "median", "min": "min", "max": "max", "std": "std"}
    agg = agg_map.get(aggfunc, "mean")

    pivot = pd.pivot_table(sub, values=values, index=row, columns=column, aggfunc=agg)
    pivot = pivot.reset_index()
    pivot.columns = [str(c) if not isinstance(c, str) else c for c in pivot.columns]

    cols = [{"name": str(pivot.columns[0]), "type": "str"}]
    for c in pivot.columns[1:]:
        cols.append({"name": str(c), "type": "float", "format": ".3f"})
    rows = pivot.fillna("").values.tolist()

    blocks = [table(f"Pivot Table: {values} by {row} × {column} ({aggfunc})", cols, rows)]

    # Heatmap
    z = pivot.iloc[:, 1:].values.astype(float)
    fig = go.Figure(data=go.Heatmap(
        z=z, x=[str(c) for c in pivot.columns[1:]],
        y=[str(v) for v in pivot.iloc[:, 0]],
        text=np.round(z, 2), texttemplate="%{text}",
        colorscale="Viridis"))
    fig.update_layout(template="plotly_dark", height=350,
                      title=f"Pivot Heatmap: {values} ({aggfunc})",
                      paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    blocks.append(figure("Pivot Heatmap", fig))

    blocks.append(info(
        f"Pivot table aggregating '{values}' by {row} × {column} using {aggfunc}."
    ))
    steps = [
        step(1, "Select the aggregation",
             subresult=f"Aggregate '{values}' by {row} × {column} using {aggfunc}."),
        step(2, "Group and aggregate",
             rf"\hat{{x}}_{{rc}} = \mathrm{{{agg}}}\left( {values} \mid {row}=r,\ {column}=c \right)"),
        step(3, "Pivot grid",
             subresult=f"Grid = {len(rows)} row(s) × {max(len(rows[0]) - 1, 0) if rows else 0} value column(s).",
             table={"columns": [str(c) for c in pivot.columns],
                    "data": [[str(c) for c in rw] for rw in rows]}),
        step(4, "Interpretation",
             subresult=f"Each cell is the {aggfunc} of '{values}' within one {row} × {column} combination."),
    ]
    return result("tab_pivot", "Pivot Table", blocks, dataset_id=dataset_id, steps=steps)


def tab_distribution_summary(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    nbins: int = 10,
    **_,
) -> dict:
    """Distribution summary combining frequency, cumulative, and shape stats."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    for v in variables:
        s = _num_col(df, v).dropna()
        n = len(s)
        if n == 0:
            blocks.append(warning(f"No valid data for {v}."))
            continue

        counts, edges = np.histogram(s, bins=nbins)
        labels = [f"{edges[i]:.2g} – {edges[i+1]:.2g}" for i in range(len(edges) - 1)]
        cum = np.cumsum(counts)
        rel = counts / n

        cols = [{"name": "Interval", "type": "str"},
                {"name": "Freq", "type": "float", "format": "d"},
                {"name": "Rel Freq", "type": "float", "format": ".4f"},
                {"name": "Cum Freq", "type": "float", "format": "d"},
                {"name": "Cum %", "type": "float", "format": ".1f"}]
        rows = [[labels[i], int(counts[i]), round(rel[i], 4),
                 int(cum[i]), round(cum[i] / n * 100, 1)]
                for i in range(len(counts))]

        blocks.append(table(f"Distribution Summary — {v}", cols, rows))

        # Shape statistics
        mean = s.mean()
        sd = s.std(ddof=1)
        skew = s.skew() if n > 2 else np.nan
        kurt = s.kurtosis() if n > 4 else np.nan
        se_skew = np.sqrt(6 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3))) if n > 2 else np.nan
        se_kurt = np.sqrt(24 * n * (n - 1) ** 2 / ((n - 3) * (n - 2) * (n + 3) * (n + 5))) if n > 4 else np.nan

        shape_cols = [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "float", "format": ".4f"}]
        shape_rows = [
            ["N", n], ["Mean", round(mean, 4)], ["Std Dev", round(sd, 4)],
            ["Skewness", round(skew, 4) if not np.isnan(skew) else "—"],
            ["SE Skewness", round(se_skew, 4) if not np.isnan(se_skew) else "—"],
            ["Kurtosis", round(kurt, 4) if not np.isnan(kurt) else "—"],
            ["SE Kurtosis", round(se_kurt, 4) if not np.isnan(se_kurt) else "—"],
        ]
        blocks.append(table(f"Shape Statistics — {v}", shape_cols, shape_rows))

    blocks.append(info(
        f"Distribution summary for {len(variables)} variable(s) with shape statistics."
    ))
    steps = [
        step(1, "Summarize the distribution",
             subresult=f"{v}: N = {n}, Mean = {mean:.4f}, SD = {sd:.4f}"),
        step(2, "Standard deviation",
             rf"s = \sqrt{{\frac{{1}}{{N-1}} \sum_{{i=1}}^{{N}} (x_i - \bar{{x}})^2}} = {sd:.4f}"),
        step(3, "Skewness",
             rf"g_1 = {skew:.4f}" if not np.isnan(skew) else r"g_1 = \text{{—}}"),
        step(4, "Kurtosis",
             rf"g_2 = {kurt:.4f}" if not np.isnan(kurt) else r"g_2 = \text{{—}}"),
        step(5, "Frequency distribution",
             table={"columns": ["Interval", "Freq", "Rel Freq", "Cum Freq"],
                    "data": [[labels[i], str(int(counts[i])), num(rel[i], ".4f"), str(int(cum[i]))] for i in range(len(counts))]}),
    ]
    return result("tab_distribution_summary", "Distribution Summary", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 2. CROSS-TABULATION (enhanced)
# ====================================================================


def tab_crosstab_2x2(
    df: pd.DataFrame,
    dataset_id: str,
    row: str | None = None,
    column: str | None = None,
    show_expected: bool = True,
    show_heatmap: bool = True,
    show_deviations: bool = True,
    **_,
) -> dict:
    """2×2 contingency table with full statistics (chi-square, Fisher's, OR, etc.)."""
    if not row:
        raise ValueError("Select a row variable.")
    if not column:
        raise ValueError("Select a column variable.")
    for v in [row, column]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    sub = df[[row, column]].dropna()
    if sub.empty:
        raise ValueError("No valid data after removing missing values.")

    ct = pd.crosstab(sub[row], sub[column])
    if ct.shape[0] < 2 or ct.shape[1] < 2:
        raise ValueError("Both variables must have at least 2 levels.")

    # Take first 2 levels for 2×2
    table_arr = ct.iloc[:2, :2].values.astype(float)
    row_labels = [str(x) for x in ct.index[:2]]
    col_labels = [str(x) for x in ct.columns[:2]]
    n = int(table_arr.sum())

    a, b, c, d = table_arr.flatten()
    row_totals = table_arr.sum(axis=1)
    col_totals = table_arr.sum(axis=0)

    blocks = []

    # Main table with totals
    main_cols = [{"name": "", "type": "str"}] + [{"name": cl, "type": "float", "format": "d"} for cl in col_labels]
    main_cols.append({"name": "Total", "type": "float", "format": "d"})
    main_rows = []
    for i, rl in enumerate(row_labels):
        main_rows.append([rl] + [int(table_arr[i, j]) for j in range(2)] + [int(row_totals[i])])
    main_rows.append(["Total"] + [int(col_totals[j]) for j in range(2)] + [n])
    blocks.append(table(f"2×2 Contingency Table: {row} × {column}", main_cols, main_rows))

    # Expected frequencies
    if show_expected:
        _, _, _, expected = sps.chi2_contingency(table_arr)
        exp_cols = [{"name": "", "type": "str"}] + [{"name": cl, "type": "float", "format": ".2f"} for cl in col_labels]
        exp_rows = [[row_labels[i]] + [round(expected[i, j], 2) for j in range(2)] for i in range(2)]
        blocks.append(table("Expected Frequencies", exp_cols, exp_rows))

    # Deviations
    if show_deviations:
        deviations = table_arr - expected
        contrib = deviations ** 2 / expected
        dev_cols = [{"name": "Cell", "type": "str"},
                    {"name": "Observed", "type": "float", "format": "d"},
                    {"name": "Expected", "type": "float", "format": ".2f"},
                    {"name": "Deviation", "type": "float", "format": ".2f"},
                    {"name": "χ² Contrib", "type": "float", "format": ".3f"}]
        dev_rows = []
        for i, rl in enumerate(row_labels):
            for j, cl in enumerate(col_labels):
                dev_rows.append([f"({rl}, {cl})", int(table_arr[i, j]),
                                 round(expected[i, j], 2), round(deviations[i, j], 2),
                                 round(contrib[i, j], 3)])
        blocks.append(table("Observed vs Expected Comparison", dev_cols, dev_rows))

    # Statistics
    # Pearson's chi-square (no continuity correction), with Yates' corrected value alongside.
    chi2, p_chi2, dof, _ = sps.chi2_contingency(table_arr, correction=False)
    chi2_y, p_y, _, _ = sps.chi2_contingency(table_arr, correction=True)
    cramers_v = np.sqrt(chi2 / (n * min(2 - 1, 2 - 1))) if n > 0 else 0
    or_val = (a * d) / (b * c) if b > 0 and c > 0 else np.inf
    fisher_p = sps.fisher_exact(table_arr)[1] if n > 0 else np.nan

    stat_cols = [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}]
    stat_rows = [
        ["χ² (Pearson)", num(chi2, ".4f")],
        ["df", str(int(dof))],
        ["p-value", format_p_value(p_chi2)],
        ["χ² (Yates-corrected)", num(chi2_y, ".4f")],
        ["Yates p-value", format_p_value(p_y)],
        ["Cramér's V", num(cramers_v, ".4f")],
        ["Odds Ratio", f"{or_val:.4f}" if or_val != np.inf else "∞"],
        ["Fisher's Exact p", format_p_value(fisher_p)],
        ["N", str(n)],
    ]
    blocks.append(table("Test Statistics", stat_cols, stat_rows))

    # Heatmap
    if show_heatmap:
        fig = go.Figure(data=go.Heatmap(
            z=table_arr, x=col_labels, y=row_labels,
            text=table_arr.astype(int), texttemplate="%{text}",
            colorscale="Viridis"))
        fig.update_layout(template="plotly_dark", height=320,
                          title=f"2×2 Heatmap: {row} × {column}",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
        blocks.append(figure("2×2 Heatmap", fig))

        # Observed vs Expected bar chart
        cells = [f"({rl}, {cl})" for rl in row_labels for cl in col_labels]
        fig2 = go.Figure()
        fig2.add_trace(go.Bar(name="Observed", x=cells, y=table_arr.flatten(), marker_color=_PRIMARY))
        fig2.add_trace(go.Bar(name="Expected", x=cells, y=expected.flatten(), marker_color=_CONTRAST))
        fig2.update_layout(template="plotly_dark", height=300, barmode="group",
                           title="Observed vs Expected", yaxis_title="Count",
                           paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
        blocks.append(figure("Observed vs Expected", fig2))

    blocks.append(info(
        f"2×2 table: χ² = {chi2:.3f}, {format_p_value(p_chi2)}, Cramér's V = {cramers_v:.3f}. "
        f"Odds Ratio = {or_val:.3f}." + (
            " Significant association at α = 0.05." if p_chi2 < 0.05 else
            " No significant association at α = 0.05."
        )
    ))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the two variables are independent} \quad \text{vs} \quad H_1: \text{they are associated}"),
        step(2, "Tabulate the observed counts",
             subresult=f"a = {int(a)}, b = {int(b)}, c = {int(c)}, d = {int(d)}; N = {n}",
             table={"columns": ["", *col_labels, "Total"],
                    "data": [[row_labels[i], str(int(table_arr[i, 0])), str(int(table_arr[i, 1])), str(int(row_totals[i]))] for i in range(2)]
                             + [["Total", str(int(col_totals[0])), str(int(col_totals[1])), str(n)]]}),
        step(3, "Compute the expected counts",
             rf"E_{{ij}} = \frac{{R_i \, C_j}}{{N}}",
             table={"columns": ["", *col_labels],
                    "data": [[row_labels[i], num(expected[i, 0], ".2f"), num(expected[i, 1], ".2f")] for i in range(2)]}),
        step(4, "Calculate the chi-square statistic",
             rf"\chi^2 = \sum \frac{{(O_{{ij}} - E_{{ij}})^2}}{{E_{{ij}}}} = {chi2:.4f}"),
        step(5, "Degrees of freedom and p-value",
             rf"df = (r - 1)(c - 1) = {int(dof)}, \quad {format_p_value(p_chi2)}"),
        step(6, "Effect size and odds ratio",
             rf"V = \sqrt{{\frac{{\chi^2}}{{N \min(r-1, c-1)}}}} = {cramers_v:.4f}, \quad OR = \frac{{ad}}{{bc}} = {or_val:.4f}"),
    ]
    return result("tab_crosstab_2x2", "2×2 Contingency Table", blocks, dataset_id=dataset_id, steps=steps)


def tab_crosstab_rxc(
    df: pd.DataFrame,
    dataset_id: str,
    row: str | None = None,
    column: str | None = None,
    show_expected: bool = True,
    show_heatmap: bool = True,
    show_row_pct: bool = True,
    show_col_pct: bool = True,
    **_,
) -> dict:
    """R×C contingency table with chi-square test and percentages."""
    if not row:
        raise ValueError("Select a row variable.")
    if not column:
        raise ValueError("Select a column variable.")
    for v in [row, column]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    sub = df[[row, column]].dropna()
    if sub.empty:
        raise ValueError("No valid data after removing missing values.")

    ct = pd.crosstab(sub[row], sub[column])
    if ct.shape[0] < 2 or ct.shape[1] < 2:
        raise ValueError("Both variables must have at least 2 levels.")

    table_arr = ct.values.astype(float)
    row_labels = [str(x) for x in ct.index]
    col_labels = [str(x) for x in ct.columns]
    n = int(table_arr.sum())
    r, c = table_arr.shape

    blocks = []

    # Main table with row/col totals
    main_cols = [{"name": "", "type": "str"}] + [{"name": cl, "type": "float", "format": "d"} for cl in col_labels]
    main_cols.append({"name": "Total", "type": "float", "format": "d"})
    row_totals = table_arr.sum(axis=1)
    col_totals = table_arr.sum(axis=0)
    main_rows = []
    for i, rl in enumerate(row_labels):
        main_rows.append([rl] + [int(table_arr[i, j]) for j in range(c)] + [int(row_totals[i])])
    main_rows.append(["Total"] + [int(col_totals[j]) for j in range(c)] + [n])
    blocks.append(table(f"R×C Table: {row} × {column}", main_cols, main_rows))

    # Row percentages
    if show_row_pct:
        rpct = table_arr / row_totals[:, None] * 100
        rpct_cols = [{"name": "", "type": "str"}] + [{"name": f"{cl} %", "type": "float", "format": ".1f"} for cl in col_labels]
        rpct_rows = [[row_labels[i]] + [round(rpct[i, j], 1) for j in range(c)] for i in range(r)]
        blocks.append(table("Row Percentages", rpct_cols, rpct_rows))

    # Column percentages
    if show_col_pct:
        cpct = table_arr / col_totals[None, :] * 100
        cpct_cols = [{"name": "", "type": "str"}] + [{"name": f"{cl} %", "type": "float", "format": ".1f"} for cl in col_labels]
        cpct_rows = [[row_labels[i]] + [round(cpct[i, j], 1) for j in range(c)] for i in range(r)]
        blocks.append(table("Column Percentages", cpct_cols, cpct_rows))

    # Expected frequencies
    if show_expected:
        _, _, _, expected = sps.chi2_contingency(table_arr)
        exp_cols = [{"name": "", "type": "str"}] + [{"name": cl, "type": "float", "format": ".2f"} for cl in col_labels]
        exp_rows = [[row_labels[i]] + [round(expected[i, j], 2) for j in range(c)] for i in range(r)]
        blocks.append(table("Expected Frequencies", exp_cols, exp_rows))

    # Statistics
    chi2, p_chi2, dof, _ = sps.chi2_contingency(table_arr, correction=False)
    min_dim = min(r, c)
    cramers_v = np.sqrt(chi2 / (n * (min_dim - 1))) if n > 0 and min_dim > 1 else 0

    stat_cols = [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}]
    stat_rows = [
        ["χ² (Pearson)", num(chi2, ".4f")],
        ["df", str(int(dof))],
        ["p-value", format_p_value(p_chi2)],
        ["Cramér's V", num(cramers_v, ".4f")],
        ["N", str(n)],
        ["Rows × Columns", f"{r} × {c}"],
    ]
    blocks.append(table("Test Statistics", stat_cols, stat_rows))

    # Heatmap
    if show_heatmap:
        fig = go.Figure(data=go.Heatmap(
            z=table_arr, x=col_labels, y=row_labels,
            text=table_arr.astype(int), texttemplate="%{text}",
            colorscale="Viridis"))
        fig.update_layout(template="plotly_dark", height=max(300, r * 40 + 100),
                          title=f"R×C Heatmap: {row} × {column}",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
        blocks.append(figure("R×C Heatmap", fig))

    blocks.append(info(
        f"R×C table ({r}×{c}): χ² = {chi2:.3f}, {format_p_value(p_chi2)}, Cramér's V = {cramers_v:.3f}."
    ))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \text{the row and column variables are independent} \quad \text{vs} \quad H_1: \text{they are associated}"),
        step(2, "Tabulate the observed counts",
             subresult=f"{r} × {c} table with N = {n}",
             table={"columns": ["", *col_labels, "Total"],
                    "data": [[row_labels[i]] + [str(int(table_arr[i, j])) for j in range(c)] + [str(int(row_totals[i]))] for i in range(r)]
                             + [["Total"] + [str(int(col_totals[j])) for j in range(c)] + [str(n)]]}),
        step(3, "Compute the expected counts",
             rf"E_{{ij}} = \frac{{R_i \, C_j}}{{N}}"),
        step(4, "Calculate the chi-square statistic",
             rf"\chi^2 = \sum_{{i,j}} \frac{{(O_{{ij}} - E_{{ij}})^2}}{{E_{{ij}}}} = {chi2:.4f}"),
        step(5, "Degrees of freedom and p-value",
             rf"df = (r - 1)(c - 1) = {int(dof)}, \quad {format_p_value(p_chi2)}"),
        step(6, "Effect size (Cramér's V)",
             rf"V = \sqrt{{\frac{{\chi^2}}{{N \min(r-1, c-1)}}}} = {cramers_v:.4f}"),
    ]
    return result("tab_crosstab_rxc", "R×C Contingency Table", blocks, dataset_id=dataset_id, steps=steps)


def tab_proportion(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    **_,
) -> dict:
    """Proportion table for categorical variables."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    for v in variables:
        s = _cat_col(df, v)
        vc = s.value_counts(dropna=False)
        n = len(s)
        total = vc.sum()

        cols = [{"name": "Category", "type": "str"},
                {"name": "Count", "type": "float", "format": "d"},
                {"name": "Proportion", "type": "float", "format": ".4f"},
                {"name": "Percentage", "type": "float", "format": ".1f"},
                {"name": "Cumulative %", "type": "float", "format": ".1f"}]
        cum = 0.0
        rows = []
        for val, count in vc.items():
            prop = count / total
            cum += prop * 100
            rows.append([str(val), int(count), round(prop, 4), round(prop * 100, 1), round(cum, 1)])
        rows.append(["Total", int(total), 1.0, 100.0, 100.0])

        blocks.append(table(f"Proportion Table — {v}", cols, rows))

    blocks.append(info(f"Proportion tables for {len(variables)} variable(s)."))
    steps = [
        step(1, "Count each category",
             subresult=f"Variable: {v}, total N = {int(total)}",
             table={"columns": ["Category", "Count", "Proportion"],
                    "data": [[str(val), str(int(cnt)), num(cnt / total, ".4f")] for val, cnt in vc.items()]}),
        step(2, "Compute the proportion",
             rf"p_i = \frac{{n_i}}{{N}} = \frac{{n_i}}{{{int(total)}}}"),
        step(3, "Convert to a percentage",
             rf"\%_i = p_i \times 100"),
        step(4, "Check the totals",
             subresult=f"Sum of proportions = {sum(vc) / total:.4f} (100%); N = {int(total)}"),
    ]
    return result("tab_proportion", "Proportion Tables", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 3. DIAGNOSTIC ACCURACY TABLES
# ====================================================================


def tab_diagnostic_accuracy(
    df: pd.DataFrame,
    dataset_id: str,
    test: str | None = None,
    reference: str | None = None,
    cutoff: float | None = None,
    **_,
) -> dict:
    """Diagnostic accuracy table: sensitivity, specificity, PPV, NPV, ROC."""
    if not test:
        raise ValueError("Select a test/diagnostic variable.")
    if not reference:
        raise ValueError("Select a reference/gold standard variable.")
    for v in [test, reference]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    y_true = _cat_col(df, reference).dropna()
    y_score = _num_col(df, test).dropna()
    idx = y_true.index.intersection(y_score.index)
    y_true = y_true.loc[idx]
    y_score = y_score.loc[idx]

    if len(y_true) < 5:
        raise ValueError("Need at least 5 paired observations.")

    # Binary outcome
    unique = y_true.unique()
    if len(unique) != 2:
        raise ValueError(f"Reference must have exactly 2 levels (found {len(unique)}).")
    pos_label = unique[1] if unique[0] == 0 or str(unique[0]).lower() in ("neg", "false", "no") else unique[0]

    y_bin = (y_true == pos_label).astype(int)

    blocks = []

    if cutoff is not None:
        # Single cutoff
        y_pred = (y_score >= cutoff).astype(int)
        tp = int(((y_pred == 1) & (y_bin == 1)).sum())
        tn = int(((y_pred == 0) & (y_bin == 0)).sum())
        fp = int(((y_pred == 1) & (y_bin == 0)).sum())
        fn = int(((y_pred == 0) & (y_bin == 1)).sum())

        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        ppv = tp / (tp + fp) if (tp + fp) > 0 else 0
        npv = tn / (tn + fn) if (tn + fn) > 0 else 0
        acc = (tp + tn) / (tp + tn + fp + fn)
        youden = sens + spec - 1
        prev = (tp + fn) / (tp + tn + fp + fn)

        # Confusion matrix
        cm_cols = [{"name": "", "type": "str"}, {"name": "Predicted +", "type": "float", "format": "d"},
                   {"name": "Predicted −", "type": "float", "format": "d"}]
        cm_rows = [
            ["Actual +", tp, fn],
            ["Actual −", fp, tn],
        ]
        blocks.append(table("Confusion Matrix", cm_cols, cm_rows))

        # Accuracy metrics
        acc_cols = [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}]
        acc_rows = [
            ["Sensitivity (Recall)", num(sens, ".4f")],
            ["Specificity", num(spec, ".4f")],
            ["PPV (Precision)", num(ppv, ".4f")],
            ["NPV", num(npv, ".4f")],
            ["Accuracy", num(acc, ".4f")],
            ["Youden's J", num(youden, ".4f")],
            ["Prevalence", num(prev, ".4f")],
            ["N", str(len(y_true))],
            ["Cutoff", f"{cutoff}"],
        ]
        blocks.append(table("Diagnostic Accuracy Metrics", acc_cols, acc_rows))

    # ROC curve
    fpr, tpr, thresholds = roc_curve(y_bin, y_score)
    roc_auc = sk_auc(fpr, tpr)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fpr, y=tpr, mode="lines", name=f"AUC = {roc_auc:.3f}",
                             line=dict(color=_PRIMARY, width=2)))
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance",
                             line=dict(color="gray", width=1, dash="dash")))
    fig.update_layout(template="plotly_dark", height=400,
                      title=f"ROC Curve — {test}",
                      xaxis_title="False Positive Rate (1 − Specificity)",
                      yaxis_title="True Positive Rate (Sensitivity)",
                      paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    blocks.append(figure("ROC Curve", fig))

    # Optimal cutoff (Youden's J)
    youden_vals = tpr - fpr
    # roc_curve's first threshold is +inf (nothing called positive); a cutoff must be a
    # value that classifies someone, so only the finite thresholds are candidates.
    finite = np.flatnonzero(np.isfinite(thresholds))
    opt_idx = int(finite[np.argmax(youden_vals[finite])])
    opt_cutoff = thresholds[opt_idx]
    opt_sens = tpr[opt_idx]
    opt_spec = 1 - fpr[opt_idx]

    opt_cols = [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}]
    opt_rows = [
        ["AUC", num(roc_auc, ".4f")],
        ["Optimal Cutoff (Youden's J)", num(opt_cutoff, ".4f")],
        ["Sensitivity at Optimal", num(opt_sens, ".4f")],
        ["Specificity at Optimal", num(opt_spec, ".4f")],
    ]
    blocks.append(table("ROC Summary", opt_cols, opt_rows,
                        footnote="A result is called positive when the test value is ≥ the cutoff."))

    blocks.append(info(
        f"ROC analysis: AUC = {roc_auc:.3f}. "
        f"Optimal cutoff = {opt_cutoff:.2f} (Sens = {opt_sens:.3f}, Spec = {opt_spec:.3f})."
    ))
    if cutoff is not None:
        steps = [
            step(1, "State the diagnostic task",
                 subresult=f"Reference: {reference} (positive = {pos_label}); test: {test}; N = {len(y_true)}."),
            step(2, "Classify each case at the cutoff",
                 rf"\hat{{y}} = 1 \iff {test} \geq {cutoff}",
                 table={"columns": ["", "Predicted +", "Predicted −"],
                        "data": [["Actual +", str(tp), str(fn)],
                                 ["Actual −", str(fp), str(tn)]]}),
            step(3, "Sensitivity and specificity",
                 rf"Sens = \frac{{TP}}{{TP+FN}} = \frac{{{tp}}}{{{tp+fn}}} = {sens:.4f}, \quad "
                 rf"Spec = \frac{{TN}}{{TN+FP}} = \frac{{{tn}}}{{{tn+fp}}} = {spec:.4f}"),
            step(4, "Predictive values and overall accuracy",
                 rf"PPV = \frac{{TP}}{{TP+FP}} = {ppv:.4f}, \quad NPV = \frac{{TN}}{{TN+FN}} = {npv:.4f}, \quad "
                 rf"Acc = \frac{{TP+TN}}{{tp+tn+fp+fn}} = {acc:.4f}"),
            step(5, "Youden's J and prevalence",
                 rf"J = Sens + Spec - 1 = {youden:.4f}, \quad "
                 rf"\text{{prevalence}} = \frac{{TP+FN}}{{N}} = {prev:.4f}"),
            step(6, "ROC curve and AUC",
                 rf"AUC = \int_0^1 TPR(FPR)\, d(FPR) = {roc_auc:.4f}"),
            step(7, "Optimal cutoff by Youden's J",
                 rf"t^* = \arg\max_t (TPR_t - FPR_t) = {opt_cutoff:.4f}, \quad "
                 rf"Sens = {opt_sens:.4f}, \quad Spec = {opt_spec:.4f}"),
        ]
    else:
        steps = [
            step(1, "State the diagnostic task",
                 subresult=f"Reference: {reference} (positive = {pos_label}); test: {test}; N = {len(y_true)}."),
            step(2, "No fixed cutoff supplied",
                 subresult="The confusion matrix needs a cutoff; the ROC analysis evaluates every threshold."),
            step(3, "ROC curve and AUC",
                 rf"AUC = \int_0^1 TPR(FPR)\, d(FPR) = {roc_auc:.4f}"),
            step(4, "Optimal cutoff by Youden's J",
                 rf"t^* = \arg\max_t (TPR_t - FPR_t) = {opt_cutoff:.4f}, \quad "
                 rf"Sens = {opt_sens:.4f}, \quad Spec = {opt_spec:.4f}"),
            step(5, "Interpretation",
                 subresult=(f"AUC = {roc_auc:.3f}: "
                            + ("good discrimination" if roc_auc >= 0.7 else "limited discrimination")
                            + " (0.5 = chance).")),
        ]
    return result("tab_diagnostic_accuracy", "Diagnostic Accuracy", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 4. AGREEMENT TABLES
# ====================================================================


def _nn_row(a, b, c, d) -> list:
    """NNT/NNH row for a 2x2 table, rows = exposed/unexposed, first column = outcome."""
    from number_needed import number_needed
    if (a + b) <= 0 or (c + d) <= 0:
        return ["NNT/NNH", "—"]
    nn = number_needed(a / (a + b) - c / (c + d))
    return [nn["label"], f"{nn['value']:.1f}" if nn["value"] != float("inf") else "∞"]


def _kappa_se(matrix, kappa: float, pe: float) -> float:
    """Large-sample (non-null) SE of Cohen's kappa, Fleiss, Cohen & Everitt (1969)."""
    p = np.asarray(matrix, dtype=float)
    n = p.sum()
    p = p / n
    r, c = p.sum(axis=1), p.sum(axis=0)
    k = p.shape[0]
    a = sum(p[i, i] * (1 - (r[i] + c[i]) * (1 - kappa)) ** 2 for i in range(k))
    b = (1 - kappa) ** 2 * sum(p[i, j] * (c[i] + r[j]) ** 2
                               for i in range(k) for j in range(k) if i != j)
    cc = (kappa - pe * (1 - kappa)) ** 2
    return float(np.sqrt(max(a + b - cc, 0.0) / n) / (1 - pe))


def tab_agreement(
    df: pd.DataFrame,
    dataset_id: str,
    rater1: str | None = None,
    rater2: str | None = None,
    **_,
) -> dict:
    """Inter-rater agreement table: Cohen's Kappa, percentage agreement."""
    if not rater1:
        raise ValueError("Select Rater 1 variable.")
    if not rater2:
        raise ValueError("Select Rater 2 variable.")
    for v in [rater1, rater2]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    s1 = _cat_col(df, rater1).dropna()
    s2 = _cat_col(df, rater2).dropna()
    idx = s1.index.intersection(s2.index)
    s1, s2 = s1.loc[idx], s2.loc[idx]

    if len(s1) < 5:
        raise ValueError("Need at least 5 paired observations.")

    # Build agreement matrix
    cats = sorted(set(s1.unique()) | set(s2.unique()), key=str)
    n_cats = len(cats)
    matrix = np.zeros((n_cats, n_cats), dtype=int)
    cat_to_idx = {c: i for i, c in enumerate(cats)}
    for a, b in zip(s1, s2):
        matrix[cat_to_idx[a], cat_to_idx[b]] += 1

    n = len(s1)
    blocks = []

    # Agreement matrix
    mat_cols = [{"name": "", "type": "str"}] + [{"name": str(c), "type": "float", "format": "d"} for c in cats]
    mat_rows = [[str(cats[i])] + [int(matrix[i, j]) for j in range(n_cats)] for i in range(n_cats)]
    blocks.append(table(f"Agreement Matrix: {rater1} vs {rater2}", mat_cols, mat_rows))

    # Statistics
    po = np.trace(matrix) / n  # Observed agreement
    row_sums = matrix.sum(axis=1)
    col_sums = matrix.sum(axis=0)
    pe = np.sum(row_sums * col_sums) / (n * n)  # Expected agreement
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0

    # Prevalence and bias indices (Byrt, Bishop & Carlin 1993): defined for 2x2
    # tables with cells a, b / c, d as (a - d)/n and (b - c)/n.
    if n_cats == 2 and n > 0:
        pbar = (matrix[0, 0] - matrix[1, 1]) / n
        bias = (matrix[0, 1] - matrix[1, 0]) / n
    else:
        pbar = bias = None

    # Large-sample SE of kappa (Fleiss, Cohen & Everitt 1969).
    se_kappa = _kappa_se(matrix, kappa, pe) if n > 0 and pe < 1 else 0.0
    zc = sps.norm.ppf(0.975)
    ci_lo = max(-1, kappa - zc * se_kappa)
    ci_hi = min(1, kappa + zc * se_kappa)

    stat_cols = [{"name": "Statistic", "type": "str"}, {"name": "Value", "type": "str"}]
    stat_rows = [
        ["Observed Agreement (Po)", num(po, ".4f")],
        ["Expected Agreement (Pe)", num(pe, ".4f")],
        ["Cohen's Kappa (κ)", num(kappa, ".4f")],
        ["SE(κ)", num(se_kappa, ".4f")],
        ["95% CI for κ", ci(ci_lo, ci_hi, ".4f")],
        ["Prevalence Index (2×2)", num(pbar, ".4f") if pbar is not None else "— (2×2 only)"],
        ["Bias Index (2×2)", num(bias, ".4f") if bias is not None else "— (2×2 only)"],
        ["N", str(n)],
        ["Categories", str(n_cats)],
    ]
    blocks.append(table("Agreement Statistics", stat_cols, stat_rows))

    # Interpretation
    if kappa < 0:
        interp = "poor"
    elif kappa < 0.20:
        interp = "slight"
    elif kappa < 0.40:
        interp = "fair"
    elif kappa < 0.60:
        interp = "moderate"
    elif kappa < 0.80:
        interp = "substantial"
    else:
        interp = "almost perfect"

    # Heatmap
    fig = go.Figure(data=go.Heatmap(
        z=matrix, x=[str(c) for c in cats], y=[str(c) for c in cats],
        text=matrix, texttemplate="%{text}",
        colorscale="Blues"))
    fig.update_layout(template="plotly_dark", height=350,
                      title=f"Agreement Matrix: {rater1} vs {rater2}",
                      xaxis_title=f"{rater2} Rating", yaxis_title=f"{rater1} Rating",
                      paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
    blocks.append(figure("Agreement Heatmap", fig))

    blocks.append(info(
        f"Cohen's κ = {kappa:.3f} ({interp} agreement). "
        f"95% CI: [{ci_lo:.3f}, {ci_hi:.3f}]. "
        f"Observed agreement = {po:.1%}."
    ))
    steps = [
        step(1, "Cross-tabulate the ratings",
             subresult=f"{n} paired ratings across {n_cats} categories.",
             table={"columns": ["", *[str(c) for c in cats]],
                    "data": [[str(cats[i])] + [str(int(matrix[i, j])) for j in range(n_cats)]
                             for i in range(n_cats)]}),
        step(2, "Observed agreement",
             rf"P_o = \frac{{1}}{{N}}\sum_i n_{{ii}} = \frac{{{int(np.trace(matrix))}}}{{{n}}} = {po:.4f}"),
        step(3, "Expected agreement by chance",
             rf"P_e = \frac{{1}}{{N^2}}\sum_i R_i C_i = {pe:.4f}"),
        step(4, "Compute Cohen's kappa",
             rf"\kappa = \frac{{P_o - P_e}}{{1 - P_e}} = "
             rf"\frac{{{po:.4f} - {pe:.4f}}}{{1 - {pe:.4f}}} = {kappa:.4f}"),
        step(5, "Standard error and confidence interval",
             rf"SE(\kappa) = \frac{{\sqrt{{A + B - C}}}}{{(1 - P_e)\sqrt{{N}}}} = {se_kappa:.4f}"
             rf"\ \text{{(Fleiss, Cohen \& Everitt 1969)}}, \quad "
             rf"\kappa \pm 1.96\,SE(\kappa) = [{ci_lo:.4f},\ {ci_hi:.4f}]"),
        step(6, "Interpretation",
             subresult=f"κ = {kappa:.4f} indicates {interp} agreement (Landis & Koch benchmarks)."),
    ]
    return result("tab_agreement", "Inter-Rater Agreement", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 5. REGRESSION TABLES
# ====================================================================


def tab_regression_coefficients(
    df: pd.DataFrame,
    dataset_id: str,
    dependent: str | None = None,
    predictors: str | list[str] | None = None,
    include_intercept: bool = True,
    **_,
) -> dict:
    """Regression coefficients table with SE, t, p, CI."""
    if not dependent:
        raise ValueError("Select a dependent variable.")
    if not predictors:
        raise ValueError("Select at least one predictor.")
    if isinstance(predictors, str):
        predictors = [predictors]
    for v in [dependent] + predictors:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    sub = df[[dependent] + predictors].dropna()
    if len(sub) < len(predictors) + 2:
        raise ValueError("Insufficient data for regression.")

    y = sub[dependent].values.astype(float)
    X = sub[predictors].values.astype(float)
    n, k = X.shape

    if include_intercept:
        X_aug = np.column_stack([np.ones(n), X])
        var_names = ["Intercept"] + predictors
    else:
        X_aug = X
        var_names = predictors

    # OLS
    beta = np.linalg.lstsq(X_aug, y, rcond=None)[0]
    y_hat = X_aug @ beta
    resid = y - y_hat
    df_resid = n - X_aug.shape[1]
    mse = np.sum(resid ** 2) / df_resid if df_resid > 0 else 0
    cov = mse * np.linalg.inv(X_aug.T @ X_aug)
    se = np.sqrt(np.diag(cov))
    t_vals = beta / se
    p_vals = 2 * sps.t.sf(np.abs(t_vals), df_resid)
    tcrit = sps.t.ppf(0.975, df_resid) if df_resid > 0 else float("nan")
    ci_lo = beta - tcrit * se
    ci_hi = beta + tcrit * se

    blocks = []

    # Coefficients table
    cols = [{"name": "Predictor", "type": "str"},
            {"name": "β", "type": "float", "format": ".4f"},
            {"name": "SE", "type": "float", "format": ".4f"},
            {"name": "t", "type": "float", "format": ".3f"},
            {"name": "p", "type": "str"},
            {"name": "95% CI Low", "type": "float", "format": ".4f"},
            {"name": "95% CI High", "type": "float", "format": ".4f"}]
    rows = []
    for i, name in enumerate(var_names):
        rows.append([name, round(beta[i], 4), round(se[i], 4), round(t_vals[i], 3),
                     format_p_value(p_vals[i]), round(ci_lo[i], 4), round(ci_hi[i], 4)])
    blocks.append(table("Regression Coefficients", cols, rows))

    # Model fit
    ss_res = np.sum(resid ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0
    adj_r2 = 1 - (1 - r2) * (n - 1) / (n - k - 1) if n > k + 1 else r2
    f_stat = ((ss_tot - ss_res) / k) / (ss_res / df_resid) if df_resid > 0 and k > 0 else 0
    f_p = 1 - sps.f.cdf(f_stat, k, df_resid) if df_resid > 0 else np.nan

    fit_cols = [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}]
    fit_rows = [
        ["R²", num(r2, ".4f")],
        ["Adjusted R²", num(adj_r2, ".4f")],
        ["F-statistic", num(f_stat, ".4f")],
        ["F p-value", format_p_value(f_p)],
        ["Residual SE", num(np.sqrt(mse), ".4f")],
        ["N", str(n)],
        ["Predictors", str(k)],
    ]
    blocks.append(table("Model Fit Summary", fit_cols, fit_rows))

    blocks.append(info(
        f"OLS regression: R² = {r2:.3f}, Adj R² = {adj_r2:.3f}, "
        f"F({k}, {df_resid}) = {f_stat:.2f}, {format_p_value(f_p)}."
    ))
    steps = [
        step(1, "Specify the model",
             subresult=f"Predict {dependent} from {', '.join(predictors)} (N = {n}, predictors = {k})."),
        step(2, "Fit by ordinary least squares",
             rf"\hat{{\beta}} = (X^\top X)^{{-1}} X^\top y"),
        step(3, "Estimated coefficients",
             table={"columns": ["Predictor", "β", "SE", "t", "p"],
                    "data": [[var_names[i], num(beta[i], ".4f"), num(se[i], ".4f"), num(t_vals[i], ".3f"), format_p_value(p_vals[i])]
                             for i in range(len(var_names))]}),
        step(4, "Test each coefficient",
             rf"t_j = \frac{{\hat{{\beta}}_j}}{{SE(\hat{{\beta}}_j)}}, \quad df = n - p = {df_resid}"),
        step(5, "Assess model fit",
             rf"R^2 = 1 - \frac{{SS_{{res}}}}{{SS_{{tot}}}} = {r2:.4f}, \quad "
             rf"F = {f_stat:.4f}, \quad {format_p_value(f_p)}"),
    ]
    return result("tab_regression_coefficients", "Regression Coefficients", blocks, dataset_id=dataset_id, steps=steps)


def tab_anova(
    df: pd.DataFrame,
    dataset_id: str,
    dependent: str | None = None,
    factor: str | None = None,
    **_,
) -> dict:
    """One-way ANOVA table."""
    if not dependent:
        raise ValueError("Select a dependent variable.")
    if not factor:
        raise ValueError("Select a factor variable.")
    for v in [dependent, factor]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    groups = []
    group_labels = []
    for label, grp in df.groupby(factor):
        vals = pd.to_numeric(grp[dependent], errors="coerce").dropna()
        if len(vals) > 0:
            groups.append(vals.values)
            group_labels.append(str(label))

    if len(groups) < 2:
        raise ValueError("Need at least 2 groups.")

    f_stat, p_val = sps.f_oneway(*groups)
    n_total = sum(len(g) for g in groups)
    k = len(groups)
    grand_mean = np.concatenate(groups).mean()

    # SS between and within
    ss_between = sum(len(g) * (g.mean() - grand_mean) ** 2 for g in groups)
    ss_within = sum(np.sum((g - g.mean()) ** 2) for g in groups)
    ss_total = ss_between + ss_within
    df_between = k - 1
    df_within = n_total - k
    ms_between = ss_between / df_between if df_between > 0 else 0
    ms_within = ss_within / df_within if df_within > 0 else 0
    eta_sq = ss_between / ss_total if ss_total > 0 else 0

    blocks = []

    # ANOVA table
    a_cols = [{"name": "Source", "type": "str"},
              {"name": "SS", "type": "float", "format": ".4f"},
              {"name": "df", "type": "float", "format": "d"},
              {"name": "MS", "type": "float", "format": ".4f"},
              {"name": "F", "type": "float", "format": ".3f"},
              {"name": "p", "type": "str"},
              {"name": "η²", "type": "float", "format": ".4f"}]
    a_rows = [
        ["Between Groups", round(ss_between, 4), int(df_between), round(ms_between, 4),
         round(f_stat, 3), format_p_value(p_val), round(eta_sq, 4)],
        ["Within Groups", round(ss_within, 4), int(df_within), round(ms_within, 4), "", "", ""],
        ["Total", round(ss_total, 4), int(n_total - 1), "", "", "", ""],
    ]
    blocks.append(table("One-Way ANOVA", a_cols, a_rows))

    # Group statistics
    gs_cols = [{"name": "Group", "type": "str"},
               {"name": "N", "type": "float", "format": "d"},
               {"name": "Mean", "type": "float", "format": ".4f"},
               {"name": "SD", "type": "float", "format": ".4f"}]
    gs_rows = [[gl, len(g), round(g.mean(), 4), round(g.std(ddof=1), 4)]
               for gl, g in zip(group_labels, groups)]
    blocks.append(table("Group Statistics", gs_cols, gs_rows))

    blocks.append(info(
        f"One-way ANOVA: F({df_between}, {df_within}) = {f_stat:.3f}, {format_p_value(p_val)}, η² = {eta_sq:.3f}."
    ))
    steps = [
        step(1, "State the hypotheses",
             r"H_0: \mu_1 = \mu_2 = \cdots = \mu_k \quad \text{vs} \quad H_1: \text{at least one mean differs}"),
        step(2, "Group means",
             subresult="; ".join(f"{gl}: {g.mean():.4f}" for gl, g in zip(group_labels, groups))),
        step(3, "Partition the sums of squares",
             rf"SS_B = {ss_between:.4f}, \quad SS_W = {ss_within:.4f}, \quad SS_T = {ss_total:.4f}"),
        step(4, "Degrees of freedom",
             rf"df_B = k - 1 = {df_between}, \quad df_W = N - k = {df_within}"),
        step(5, "Mean squares and F-statistic",
             rf"MS_B = \frac{{SS_B}}{{df_B}} = {ms_between:.4f}, \quad "
             rf"MS_W = \frac{{SS_W}}{{df_W}} = {ms_within:.4f}, \quad F = {f_stat:.4f}"),
        step(6, "p-value and effect size",
             rf"{format_p_value(p_val)}, \quad \eta^2 = \frac{{SS_B}}{{SS_T}} = {eta_sq:.4f}"),
    ]
    return result("tab_anova", "One-Way ANOVA Table", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 6. EFFECT SIZE TABLES
# ====================================================================


def tab_effect_sizes(
    df: pd.DataFrame,
    dataset_id: str,
    group: str | None = None,
    variables: str | list[str] | None = None,
    **_,
) -> dict:
    """Effect size table: Cohen's d, Hedges' g for group comparisons."""
    if not group:
        raise ValueError("Select a grouping variable.")
    if variables is None:
        raise ValueError("Select at least one numeric variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in [group] + variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    groups = sorted(df[group].dropna().unique(), key=str)
    if len(groups) < 2:
        raise ValueError("Grouping variable must have at least 2 levels.")

    from itertools import combinations

    pairs = list(combinations(groups, 2))
    blocks = []
    first = None  # the first comparison made, shown in the steps
    for v in variables:
        for g1, g2 in pairs:
            s1 = _num_col(df[df[group] == g1], v).dropna()
            s2 = _num_col(df[df[group] == g2], v).dropna()

            if len(s1) < 2 or len(s2) < 2:
                blocks.append(warning(f"Insufficient data for {v} ({g1} vs {g2})."))
                continue

            n1, n2 = len(s1), len(s2)
            m1, m2 = s1.mean(), s2.mean()
            s1_std, s2_std = s1.std(ddof=1), s2.std(ddof=1)

            # Pooled SD
            pooled_sd = np.sqrt(((n1 - 1) * s1_std ** 2 + (n2 - 1) * s2_std ** 2) / (n1 + n2 - 2))
            cohens_d = (m1 - m2) / pooled_sd if pooled_sd > 0 else 0
            # Hedges' g correction
            hedges_g = cohens_d * (1 - 3 / (4 * (n1 + n2) - 9)) if (n1 + n2) > 2 else cohens_d
            # Glass's delta
            glass_delta = (m1 - m2) / s2_std if s2_std > 0 else 0

            # t-test
            t_stat, t_p = sps.ttest_ind(s1, s2, equal_var=True)

            # Common language effect size
            cles = sps.norm.cdf(cohens_d / np.sqrt(2)) if pooled_sd > 0 else 0.5

            es_cols = [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}]
            es_rows = [
                ["Group 1", str(g1)], ["Group 2", str(g2)],
                ["N₁", str(n1)], ["N₂", str(n2)],
                ["Mean₁", num(m1, ".4f")], ["Mean₂", num(m2, ".4f")],
                ["SD₁", num(s1_std, ".4f")], ["SD₂", num(s2_std, ".4f")],
                ["Cohen's d", num(cohens_d, ".4f")],
                ["Hedges' g", num(hedges_g, ".4f")],
                ["Glass's Δ", num(glass_delta, ".4f")],
                ["CLES", num(cles, ".4f")],
                ["t-statistic", num(t_stat, ".3f")],
                ["p-value", format_p_value(t_p)],
            ]

            # Interpretation of d
            abs_d = abs(cohens_d)
            if abs_d < 0.2:
                interp = "negligible"
            elif abs_d < 0.5:
                interp = "small"
            elif abs_d < 0.8:
                interp = "medium"
            else:
                interp = "large"
            es_rows.append(["Effect Size", interp])

            blocks.append(table(f"Effect Sizes — {v} ({g1} vs {g2})", es_cols, es_rows))
            if first is None:
                first = dict(g1=g1, g2=g2, n1=n1, n2=n2, m1=m1, m2=m2, pooled_sd=pooled_sd, cohens_d=cohens_d,
                             hedges_g=hedges_g, t_stat=t_stat, t_p=t_p, interp=interp, v=v)

    if first is None:
        raise ValueError("No comparison has at least 2 cases in each group.")
    which = (f"{pairs[0][0]} vs {pairs[0][1]}" if len(pairs) == 1 else
             f"each pair of the {len(groups)} groups of {group} ({len(pairs)} pairs)")
    blocks.append(info(
        f"Effect sizes comparing {which} across {len(variables)} variable(s). "
        "Cohen's d: < 0.2 negligible, 0.2–0.5 small, 0.5–0.8 medium, > 0.8 large."
        + (" The p-values are not adjusted for the number of pairs." if len(pairs) > 1 else "")
    ))
    g1, g2, n1, n2, m1, m2 = (first[k] for k in ("g1", "g2", "n1", "n2", "m1", "m2"))
    pooled_sd, cohens_d, hedges_g = first["pooled_sd"], first["cohens_d"], first["hedges_g"]
    t_stat, t_p, interp = first["t_stat"], first["t_p"], first["interp"]
    steps = [
        step(1, "Compare the group means",
             subresult=f"{g1}: M = {m1:.4f} (N = {n1}); {g2}: M = {m2:.4f} (N = {n2})."),
        step(2, "Pooled standard deviation",
             rf"s_p = \sqrt{{\frac{{(n_1 - 1)s_1^2 + (n_2 - 1)s_2^2}}{{n_1 + n_2 - 2}}}} = {pooled_sd:.4f}"),
        step(3, "Cohen's d",
             rf"d = \frac{{\bar{{x}}_1 - \bar{{x}}_2}}{{s_p}} = \frac{{{m1:.4f} - {m2:.4f}}}{{{pooled_sd:.4f}}} = {cohens_d:.4f}"),
        step(4, "Hedges' g correction",
             rf"g = d \left(1 - \frac{{3}}{{4(n_1 + n_2) - 9}}\right) = {hedges_g:.4f}"),
        step(5, "Significance test",
             rf"t = {t_stat:.3f}, \quad {format_p_value(t_p)}"),
        step(6, "Interpretation",
             subresult=f"|d| = {abs(cohens_d):.4f} → {interp} effect."),
    ]
    return result("tab_effect_sizes", "Effect Size Table", blocks, dataset_id=dataset_id, steps=steps)


def tab_odds_ratio(
    df: pd.DataFrame,
    dataset_id: str,
    exposure: str | None = None,
    outcome: str | None = None,
    **_,
) -> dict:
    """Odds ratio and relative risk table for 2×2 tables."""
    if not exposure:
        raise ValueError("Select an exposure variable.")
    if not outcome:
        raise ValueError("Select an outcome variable.")
    for v in [exposure, outcome]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    ct = pd.crosstab(df[exposure], df[outcome])
    if ct.shape[0] != 2 or ct.shape[1] != 2:
        raise ValueError("Both variables must have exactly 2 levels.")

    a = int(ct.iloc[1, 1])  # exposed + outcome
    b = int(ct.iloc[1, 0])  # exposed + no outcome
    c = int(ct.iloc[0, 1])  # unexposed + outcome
    d = int(ct.iloc[0, 0])  # unexposed + no outcome
    n = a + b + c + d

    blocks = []

    # Contingency table
    exp_labels = [str(x) for x in ct.index]
    out_labels = [str(x) for x in ct.columns]
    ct_cols = [{"name": "", "type": "str"}] + [{"name": ol, "type": "float", "format": "d"} for ol in out_labels]
    ct_rows = [[exp_labels[i]] + [int(ct.iloc[i, j]) for j in range(2)] for i in range(2)]
    blocks.append(table(f"2×2 Table: {exposure} × {outcome}", ct_cols, ct_rows))

    # Odds ratio
    or_val = (a * d) / (b * c) if b > 0 and c > 0 else np.inf
    or_se = np.sqrt(1/a + 1/b + 1/c + 1/d) if min(a, b, c, d) > 0 else np.nan
    or_lo = np.exp(np.log(or_val) - 1.96 * or_se) if or_se < np.inf else np.nan
    or_hi = np.exp(np.log(or_val) + 1.96 * or_se) if or_se < np.inf else np.nan

    # Relative risk
    rr = (a / (a + b)) / (c / (c + d)) if (a + b) > 0 and (c + d) > 0 else np.inf
    rr_se = np.sqrt(1/a - 1/(a+b) + 1/c - 1/(c+d)) if min(a, b, c, d) > 0 else np.nan
    rr_lo = np.exp(np.log(rr) - 1.96 * rr_se) if rr_se < np.inf else np.nan
    rr_hi = np.exp(np.log(rr) + 1.96 * rr_se) if rr_se < np.inf else np.nan

    # Chi-square
    chi2, p_val, _, _ = sps.chi2_contingency(np.array([[a, b], [c, d]]))

    stat_cols = [{"name": "Measure", "type": "str"}, {"name": "Value", "type": "str"}]
    stat_rows = [
        ["Odds Ratio (OR)", f"{or_val:.4f}" if or_val != np.inf else "∞"],
        ["95% CI for OR", ci(or_lo, or_hi, ".4f")],
        ["Relative Risk (RR)", f"{rr:.4f}" if rr != np.inf else "∞"],
        ["95% CI for RR", ci(rr_lo, rr_hi, ".4f")],
        ["Attributable Risk", f"{a/(a+b) - c/(c+d):.4f}" if (a+b) > 0 and (c+d) > 0 else "—"],
        _nn_row(a, b, c, d),
        ["χ² (Yates-corrected)", num(chi2, ".3f")],
        ["p-value", format_p_value(p_val)],
        ["N", str(n)],
    ]
    blocks.append(table("Odds Ratio & Relative Risk", stat_cols, stat_rows))

    blocks.append(info(
        f"OR = {or_val:.2f}, RR = {rr:.2f}, {format_p_value(p_val)}. "
        + ("Significant association." if p_val < 0.05 else "No significant association.")
    ))
    steps = [
        step(1, "Tabulate the 2×2 counts",
             subresult=f"a = {a}, b = {b}, c = {c}, d = {d}; N = {n}"),
        step(2, "Odds ratio",
             rf"OR = \frac{{a \, d}}{{b \, c}} = \frac{{{a} \times {d}}}{{{b} \times {c}}} = {or_val:.4f}"),
        step(3, "Relative risk",
             rf"RR = \frac{{{a}/{a + b}}}{{{c}/{c + d}}} = {rr:.4f}"),
        step(4, "Confidence intervals",
             rf"95\%\ CI_{{OR}} = [{or_lo:.4f}, {or_hi:.4f}], \quad 95\%\ CI_{{RR}} = [{rr_lo:.4f}, {rr_hi:.4f}]"),
        step(5, "Test for association",
             rf"\chi^2 = {chi2:.3f}, \quad {format_p_value(p_val)}"),
    ]
    return result("tab_odds_ratio", "Odds Ratio & Relative Risk", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 7. OUTLIER DETECTION TABLE
# ====================================================================


def tab_outliers(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    method: str = "iqr",
    threshold: float = 1.5,
    **_,
) -> dict:
    """Outlier detection table using IQR or Z-score method."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    for v in variables:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    blocks = []
    for v in variables:
        s = _num_col(df, v)
        x = s.dropna()
        n = len(x)
        if n < 4:
            blocks.append(warning(f"Insufficient data for {v}."))
            continue

        if method == "zscore":
            z = np.abs(sps.zscore(x))
            outlier_mask = z > threshold
            method_label = f"Z-score > {threshold}"
        else:  # IQR
            q1, q3 = x.quantile(0.25), x.quantile(0.75)
            iqr = q3 - q1
            lo = q1 - threshold * iqr
            hi = q3 + threshold * iqr
            outlier_mask = (x < lo) | (x > hi)
            method_label = f"IQR × {threshold}"

        n_outliers = int(outlier_mask.sum())
        outlier_vals = x[outlier_mask].sort_values()

        # Summary
        sum_cols = [{"name": "Metric", "type": "str"}, {"name": "Value", "type": "str"}]
        sum_rows = [
            ["Variable", v],
            ["Method", method_label],
            ["N (valid)", str(n)],
            ["Outliers Found", str(n_outliers)],
            ["Outlier %", f"{n_outliers/n*100:.1f}%"],
            ["Mean (excl. outliers)", f"{x[~outlier_mask].mean():.4f}" if n_outliers < n else "—"],
            ["SD (excl. outliers)", f"{x[~outlier_mask].std(ddof=1):.4f}" if n_outliers < n else "—"],
        ]
        if method == "iqr":
            sum_rows += [
                ["Q1", num(q1, ".4f")],
                ["Q3", num(q3, ".4f")],
                ["IQR", num(iqr, ".4f")],
                ["Lower Fence", num(lo, ".4f")],
                ["Upper Fence", num(hi, ".4f")],
            ]
        blocks.append(table(f"Outlier Summary — {v}", sum_cols, sum_rows))

        # Outlier values table
        if n_outliers > 0 and n_outliers <= 100:
            ov_cols = [{"name": "Index", "type": "float", "format": "d"},
                       {"name": "Value", "type": "float", "format": ".4f"}]
            ov_rows = [[int(idx), round(float(val), 4)] for idx, val in outlier_vals.items()]
            blocks.append(table(f"Outlier Values — {v}", ov_cols, ov_rows))

        # Boxplot
        fig = go.Figure()
        fig.add_trace(go.Box(y=x, name=v, boxmean=True, marker_color=_PRIMARY))
        fig.update_layout(template="plotly_dark", height=320,
                          title=f"Boxplot — {v} ({n_outliers} outliers)",
                          paper_bgcolor=_DARK_BG, plot_bgcolor=_DARK_BG)
        blocks.append(figure(f"Boxplot — {v}", fig))

    blocks.append(info(
        f"Outlier detection for {len(variables)} variable(s) using {method} method."
    ))
    steps = [
        step(1, "Select a detection rule",
             subresult=f"Method: {method_label}; variable: {v}; N = {n}."),
    ]
    if method == "iqr":
        steps += [
            step(2, "Quartiles and IQR",
                 rf"Q_1 = {q1:.4f}, \quad Q_3 = {q3:.4f}, \quad IQR = Q_3 - Q_1 = {iqr:.4f}"),
            step(3, "Compute the fences",
                 rf"L = Q_1 - {threshold} \times IQR = {lo:.4f}, \quad U = Q_3 + {threshold} \times IQR = {hi:.4f}"),
            step(4, "Flag the outliers",
                 rf"\text{{outlier if }} x < L \quad \text{{or}} \quad x > U",
                 subresult=f"{n_outliers} outlier(s) of {n} ({n_outliers / n * 100:.1f}%)."),
        ]
    else:
        steps += [
            step(2, "Standardize each value",
                 rf"z_i = \frac{{x_i - \bar{{x}}}}{{s}}"),
            step(3, "Flag the outliers",
                 rf"\text{{outlier if }} |z_i| > {threshold}",
                 subresult=f"{n_outliers} outlier(s) of {n} ({n_outliers / n * 100:.1f}%)."),
        ]
    steps.append(step(len(steps) + 1, "Summary",
                      subresult=f"{n_outliers} outlier(s) detected using {method_label}."))
    return result("tab_outliers", "Outlier Detection", blocks, dataset_id=dataset_id, steps=steps)


# ====================================================================
# 8. POST-HOC COMPARISONS TABLE
# ====================================================================


def tab_posthoc(
    df: pd.DataFrame,
    dataset_id: str,
    dependent: str | None = None,
    factor: str | None = None,
    method: str = "tukey",
    **_,
) -> dict:
    """Post-hoc pairwise comparison table after ANOVA."""
    if not dependent:
        raise ValueError("Select a dependent variable.")
    if not factor:
        raise ValueError("Select a factor variable.")
    for v in [dependent, factor]:
        if v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    groups_data = {}
    for label, grp in df.groupby(factor):
        vals = pd.to_numeric(grp[dependent], errors="coerce").dropna()
        if len(vals) > 0:
            groups_data[str(label)] = vals.values

    if len(groups_data) < 2:
        raise ValueError("Need at least 2 groups.")

    labels = sorted(groups_data.keys())
    k = len(labels)
    n_total = sum(len(v) for v in groups_data.values())
    mse = sum(np.sum((v - v.mean()) ** 2) for v in groups_data.values())
    df_within = n_total - k
    mse = mse / df_within if df_within > 0 else 0

    # The same implementations as the Post-hoc Tests analysis (checked against R):
    # Tukey–Kramer, Bonferroni, Scheffé, or unadjusted Fisher LSD.
    from tests.posthoc import POST_HOC_METHODS

    key = {"tukey": "tukey_hsd", "bonferroni": "bonferroni", "scheffe": "scheffe"}.get(method, "fisher_lsd")
    res_ph = POST_HOC_METHODS[key]["fn"]([np.asarray(groups_data[l], float) for l in labels])
    blocks = []
    comparisons = []
    for r_ in res_ph:
        g1, g2 = labels[r_["i"]], labels[r_["j"]]
        n1, n2 = len(groups_data[g1]), len(groups_data[g2])
        se_diff = np.sqrt(mse * (1 / n1 + 1 / n2))
        diff = float(r_["Diff"])
        t_stat = diff / se_diff if se_diff > 0 else 0
        comparisons.append([f"{g1} vs {g2}", round(diff, 4), round(se_diff, 4), round(t_stat, 3),
                            format_p_value(r_["p"]), round(float(r_["CI_low"]), 4), round(float(r_["CI_high"]), 4),
                            n1, n2])

    cols = [{"name": "Comparison", "type": "str"},
            {"name": "Mean Diff", "type": "float", "format": ".4f"},
            {"name": "SE", "type": "float", "format": ".4f"},
            {"name": "t", "type": "float", "format": ".3f"},
            {"name": "p", "type": "str"},
            {"name": "95% CI Low", "type": "float", "format": ".4f"},
            {"name": "95% CI High", "type": "float", "format": ".4f"},
            {"name": "N₁", "type": "float", "format": "d"},
            {"name": "N₂", "type": "float", "format": "d"}]
    blocks.append(table(f"Post-Hoc Comparisons ({method.title()})", cols, comparisons,
                        footnote="CIs are simultaneous for the chosen method (unadjusted for LSD)."))

    blocks.append(info(
        f"Pairwise comparisons using {method.title()} method. "
        f"Dependent: {dependent}, Factor: {factor}. "
        "Mean Diff = Group 1 Mean − Group 2 Mean."
    ))
    if method == "tukey":
        p_formula = r"q_{ij} = \frac{|\bar y_i - \bar y_j|}{\sqrt{MS_W/2\,(1/n_i + 1/n_j)}},\quad p_{ij} = P(Q_{k,\,N-k} > q_{ij})"
        p_note = "Tukey–Kramer HSD: studentized range distribution; controls the family-wise error over all pairs."
    elif method == "bonferroni":
        p_formula = r"p_{ij}^{adj} = \min\!\left(2\,P(T > |t_{ij}|) \cdot \frac{k(k-1)}{2},\ 1\right)"
        p_note = "Bonferroni correction."
    elif method == "scheffe":
        p_formula = r"p_{ij} = P\!\left(F_{k-1,\,N-k} > \frac{t_{ij}^2}{k-1}\right)"
        p_note = "Scheffé correction."
    else:
        p_formula = r"p_{ij} = 2\,P(T > |t_{ij}|)"
        p_note = "Uncorrected pairwise t-tests."

    n_sig = sum(1 for r in comparisons if r[5] > 0 or r[6] < 0)

    steps = [
        step(1, "Set up the post-hoc comparison",
             subresult=f"{k} groups, N = {n_total}, df_within = {df_within}, MSE = {mse:.4f}."),
        step(2, "Within-group mean square",
             rf"MS_W = \frac{{\sum_i \sum_j (y_{{ij}} - \bar{{y}}_i)^2}}{{N - k}} = {mse:.4f}"),
        step(3, "Standard error of each mean difference",
             rf"SE(\bar{{y}}_i - \bar{{y}}_j) = \sqrt{{MS_W \left(\frac{{1}}{{n_i}} + \frac{{1}}{{n_j}}\right)}}, \quad "
             rf"t_{{ij}} = \frac{{\bar{{y}}_i - \bar{{y}}_j}}{{SE}}"),
        step(4, "Pairwise comparisons",
             table={"columns": ["Comparison", "Mean Diff", "SE", "t", "p"],
                    "data": [[r[0], num(r[1], ".4f"), num(r[2], ".4f"), num(r[3], ".3f"), r[4]]
                             for r in comparisons]}),
        step(5, "Correct the p-values",
             p_formula,
             subresult=p_note),
        step(6, "Decision",
             subresult=(f"{n_sig} of {len(comparisons)} pairwise differences are significant at α = 0.05 "
                        f"using {method.title()}.")),
    ]
    return result("tab_posthoc", f"Post-Hoc Comparisons ({method.title()})", blocks,
                  dataset_id=dataset_id, steps=steps)


# ====================================================================
# 9. MULTIPLE TESTING CORRECTION TABLE
# ====================================================================


def tab_multiple_testing(
    df: pd.DataFrame,
    dataset_id: str,
    variables: str | list[str] | None = None,
    group: str | None = None,
    test: str = "ttest",
    corrections: str | list[str] | None = None,
    **_,
) -> dict:
    """Multiple testing correction table (Bonferroni, Holm, BH, etc.)."""
    if variables is None:
        raise ValueError("Select at least one variable.")
    if isinstance(variables, str):
        variables = [variables]
    if not group:
        raise ValueError("Select a grouping variable.")
    for v in [variables, group]:
        if isinstance(v, list):
            for vv in v:
                if vv not in df.columns:
                    raise ValueError(f"Column not found: {vv}")
        elif v not in df.columns:
            raise ValueError(f"Column not found: {v}")

    groups = sorted(df[group].dropna().unique(), key=str)
    if len(groups) < 2:
        raise ValueError("Grouping variable must have at least 2 levels.")

    if isinstance(corrections, str):
        corrections = [corrections]
    # The option's default, "all", means every correction (as its label says).
    if not corrections or "all" in corrections:
        corrections = ["bonferroni", "holm", "bh"]

    # One test per variable across all the groups: Student's t for two groups, one-way ANOVA for more.
    test_name = "Student's t-test" if len(groups) == 2 else "one-way ANOVA"
    pvals = []
    for v in variables:
        samples = [_num_col(df[df[group] == g], v).dropna() for g in groups]
        samples = [x for x in samples if len(x) >= 2]
        if len(samples) < 2:
            pvals.append(np.nan)
        elif len(groups) == 2:
            pvals.append(sps.ttest_ind(*samples)[1])
        else:
            pvals.append(sps.f_oneway(*samples)[1])

    pvals = np.array(pvals)
    m = np.sum(~np.isnan(pvals))
    valid_idx = ~np.isnan(pvals)

    blocks = []

    # Base results
    base_cols = [{"name": "Variable", "type": "str"}, {"name": "p-value", "type": "str"}]
    base_rows = [[variables[i], format_p_value(pvals[i])] for i in range(len(variables))]
    base_rows.append([f"(m = {m} tests)", ""])
    blocks.append(table("Uncorrected p-values", base_cols, base_rows))

    # Apply corrections
    for corr in corrections:
        if corr == "bonferroni":
            corrected = np.minimum(pvals * m, 1.0)
            label = "Bonferroni"
        elif corr == "holm":
            # Holm step-down
            order = np.argsort(pvals[valid_idx])
            corrected_valid = np.zeros(m)
            for rank, idx in enumerate(order):
                corrected_valid[idx] = min((m - rank) * pvals[valid_idx][idx], 1.0)
            # Enforce monotonicity
            for i in range(1, len(corrected_valid)):
                if corrected_valid[order[i]] < corrected_valid[order[i-1]]:
                    corrected_valid[order[i]] = corrected_valid[order[i-1]]
            corrected = np.full(len(variables), np.nan)
            corrected[valid_idx] = corrected_valid
            label = "Holm"
        elif corr == "bh":
            # Benjamini-Hochberg
            order = np.argsort(pvals[valid_idx])
            corrected_valid = np.zeros(m)
            for rank, idx in enumerate(order):
                corrected_valid[idx] = min(pvals[valid_idx][idx] * m / (rank + 1), 1.0)
            # Enforce monotonicity (from end)
            for i in range(len(corrected_valid) - 2, -1, -1):
                if corrected_valid[order[i]] > corrected_valid[order[i+1]]:
                    corrected_valid[order[i]] = corrected_valid[order[i+1]]
            corrected = np.full(len(variables), np.nan)
            corrected[valid_idx] = corrected_valid
            label = "Benjamini-Hochberg"
        else:
            continue

        sig = np.sum(corrected < 0.05)
        corr_cols = [{"name": "Variable", "type": "str"},
                     {"name": "p-value", "type": "str"},
                     {"name": f"{label} adj.", "type": "str"},
                     {"name": "Sig (α=.05)", "type": "str"}]
        corr_rows = []
        for i in range(len(variables)):
            sig_mark = "✓" if not np.isnan(corrected[i]) and corrected[i] < 0.05 else "✗"
            corr_rows.append([variables[i], format_p_value(pvals[i]),
                             format_p_value(corrected[i]) if not np.isnan(corrected[i]) else "—",
                             sig_mark])
        blocks.append(table(f"{label} Correction", corr_cols, corr_rows))

    blocks.append(info(
        f"Multiple testing correction across {m} tests, each a {test_name} of the variable across the "
        f"{len(groups)} groups of {group}. "
        f"Bonferroni: most conservative; BH: controls FDR; Holm: uniformly better than Bonferroni."
    ))
    steps = [
        step(1, "Collect the raw p-values",
             subresult=f"m = {m} test(s): {', '.join(variables)}.",
             table={"columns": ["Variable", "p-value"],
                    "data": [[variables[i], format_p_value(pvals[i])] for i in range(len(variables))]}),
        step(2, "Bonferroni correction",
             rf"p_i^{{adj}} = \min(m \, p_i,\ 1) = \min({m} \times p_i,\ 1)"),
        step(3, "Holm step-down correction",
             r"p_{(i)}^{adj} = \min\!\left( \max_{j \leq i} (m - j + 1)\, p_{(j)},\ 1 \right)"),
        step(4, "Benjamini-Hochberg correction",
             r"p_{(i)}^{adj} = \min\!\left( \min_{j \geq i} \frac{m}{j}\, p_{(j)},\ 1 \right)"),
        step(5, "Interpretation",
             subresult=f"Applied {len(corrections)} correction(s) across m = {m} tests at α = 0.05."),
    ]
    return result("tab_multiple_testing", "Multiple Testing Correction", blocks, dataset_id=dataset_id, steps=steps)

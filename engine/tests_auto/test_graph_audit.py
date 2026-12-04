"""Graph Builder / Graph Explorer audit regressions.

Each test pins one fault found by rendering every chart on a deliberately
messy dataset (missing values, int32/float32 columns, categorical X) with the
exact option values the frontend sends.
"""

import base64

import numpy as np
import pandas as pd
import pytest

from graph_builder import GRAPH_TYPES, make_chart
from graphs import get_catalog, render_graph
from graphs.shared import _gen_ph_data, _gen_surv_data


def _fa(v):
    if isinstance(v, dict) and "bdata" in v:
        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"])).astype(float)
    return np.asarray(v, dtype=float)


def _errors(res):
    out = []
    for a in res.get("layout", {}).get("annotations") or []:
        text = str(a.get("text", ""))
        if text.startswith("Chart error") or text.startswith("Select"):
            out.append(text)
    return out


def _ok(res):
    assert not _errors(res), _errors(res)
    assert res.get("data"), "chart rendered no traces"
    return res


# "cat" has levels a, b, c plus missing values, which charts keep as an
# explicit "(missing)" level rather than dropping or crashing on.
N_LEVELS = 4


@pytest.fixture(scope="module")
def df():
    rng = np.random.default_rng(1)
    n = 300
    frame = pd.DataFrame({
        "num1": rng.normal(50, 10, n),
        "num2": rng.normal(5, 2, n),
        "num3": rng.gamma(2, 2, n),
        "int1": rng.integers(0, 20, n).astype("int32"),
        "f32": rng.normal(0, 1, n).astype("float32"),
        "cat": rng.choice(["a", "b", "c"], n),
        "cat2": rng.choice(["x", "y"], n),
    })
    frame.loc[::17, "num1"] = np.nan
    frame.loc[::23, "cat"] = None
    return frame


# ── charts that could not render from the UI at all ─────────────────────────

def test_marginal_plot_renders_with_frontend_default(df):
    # The page always sends marginal="none" (its histogram default).
    _ok(make_chart(df, "Marginal Plot", {"x": "num1", "y": "num2"}, {"marginal": "none"}))


@pytest.mark.parametrize("chart,key", [("Box Plot", "box_points"), ("Violin Plot", "violin_points")])
def test_points_false_string_hides_points(df, chart, key):
    _ok(make_chart(df, chart, {"x": "cat", "y": "num1"}, {key: "false"}))


def test_ridgeline_groups_by_x_without_color(df):
    res = _ok(make_chart(df, "Ridgeline Plot", {"x": "cat", "y": "num1"}, {}))
    assert len(res["data"]) == N_LEVELS


def test_ridgeline_single_ridge_with_only_y(df):
    _ok(make_chart(df, "Ridgeline Plot", {"y": "num1"}, {}))


def test_radar_and_parallel_dims_from_picker(df):
    _ok(make_chart(df, "Radar / Spider Chart", {}, {"radar_vars": ["num1", "num2", "num3"]}))
    _ok(make_chart(df, "Parallel Categories", {}, {"pc_dims": ["cat", "cat2"]}))
    _ok(make_chart(df, "Parallel Coordinates", {}, {"pc_dims": ["num1", "num2", "int1"]}))


def test_parallel_coordinates_categorical_color_does_not_crash(df):
    _ok(make_chart(df, "Parallel Coordinates", {"color": "cat"}, {}))


# ── missing values / awkward sizes ──────────────────────────────────────────

@pytest.mark.parametrize("chart", ["Interval Plot", "Sunburst", "Treemap"])
def test_missing_categories_do_not_crash(df, chart):
    _ok(make_chart(df, chart, {"x": "cat", "y": "num1", "color": "cat2"}, {}))


def test_treemap_single_level_with_missing(df):
    _ok(make_chart(df, "Treemap", {"x": "cat"}, {}))


@pytest.mark.parametrize("size", ["num1", "f32"])
def test_size_role_tolerates_nan_and_negative(df, size):
    _ok(make_chart(df, "Scatter Plot", {"x": "num2", "y": "num3", "size": size}, {}))


def test_bubble_without_size_variable(df):
    _ok(make_chart(df, "Bubble Plot", {"x": "num1", "y": "f32"}, {}))


def test_individual_value_plot_groups_by_x_and_survives_nan(df):
    res = _ok(make_chart(df, "Individual Value Plot", {"x": "cat", "y": "num1"}, {}))
    assert len(res["data"]) == N_LEVELS
    for tr in res["data"]:
        assert len(_fa(tr["x"])) == len(_fa(tr["y"]))


# ── numeric detection ───────────────────────────────────────────────────────

def test_all_numeric_dtypes_are_used(df):
    res = make_chart(df, "Correlation Heatmap", {}, {})
    assert set(res["data"][0]["x"]) == {"num1", "num2", "num3", "int1", "f32"}
    res = make_chart(df, "Parallel Coordinates", {}, {})
    assert {d["label"] for d in res["data"][0]["dimensions"]} >= {"int1", "f32"}


# ── aggregation and error bars ──────────────────────────────────────────────

def test_count_aggregation_keeps_color(df):
    res = _ok(make_chart(df, "Bar Chart", {"x": "cat", "y": "num1", "color": "cat2"},
                         {"aggregation": "Count"}))
    assert len(res["data"]) == 2


@pytest.mark.parametrize("agg", ["Mean", "Sum", "Count"])
def test_interval_plot_ignores_pre_aggregation(df, agg):
    res = _ok(make_chart(df, "Interval Plot", {"x": "cat", "y": "num1"}, {"aggregation": agg}))
    assert len(res["data"]) == N_LEVELS


def test_error_bars_use_raw_group_spread_after_aggregation(df):
    res = make_chart(df, "Bar Chart", {"x": "cat", "y": "num1"},
                     {"aggregation": "Mean", "error_bars": True, "eb_type": "SD"})
    bar = res["data"][0]
    got = dict(zip(list(bar["x"]), _fa(bar["error_y"]["array"])))
    want = df.groupby("cat")["num1"].std()
    for level, sd in want.items():
        assert got[level] == pytest.approx(sd, rel=1e-6)


def test_error_bars_are_per_color_group(df):
    res = make_chart(df, "Bar Chart", {"x": "cat", "y": "num1", "color": "cat2"},
                     {"aggregation": "Mean", "error_bars": True, "eb_type": "SD"})
    want = df.fillna({"cat": "(missing)"}).groupby(["cat", "cat2"])["num1"].std()
    for tr in res["data"]:
        got = dict(zip(list(tr["x"]), _fa(tr["error_y"]["array"])))
        for level, sd in got.items():
            assert sd == pytest.approx(want[(level, tr["name"])], rel=1e-6)


# ── overlays ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("chart,mapping", [
    ("Bar Chart", {"x": "cat", "y": "num1"}),
    ("Box Plot", {"x": "cat", "y": "num1"}),
    ("Heatmap", {"x": "cat", "y": "cat2"}),
])
def test_trend_line_on_categorical_axis_is_skipped(df, chart, mapping):
    _ok(make_chart(df, chart, mapping, {"trend_line": True, "regression_line": True}))


def test_trend_equation_matches_fit(df):
    res = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2"},
                     {"trend_line": True, "trend_type": "Polynomial", "trend_degree": 1, "trend_eq": True})
    clean = df[["num1", "num2"]].dropna()
    slope, intercept = np.polyfit(clean["num1"], clean["num2"], 1)
    text = next(a["text"] for a in res["layout"]["annotations"])
    assert f"{slope:.3f}x" in text and f"{intercept:.3f}" in text
    assert f"{intercept:.3f}x" not in text


def test_opacity_does_not_crash_traces_without_it(df):
    _ok(make_chart(df, "Parallel Coordinates", {}, {"fmt_opacity": 0.5}))


def test_histogram_normal_overlay_matches_bin_width(df):
    res = _ok(make_chart(df, "Histogram", {"x": "num1"}, {"nbins": 30, "dist_overlay": "normal"}))
    hist = next(t for t in res["data"] if t["type"] == "histogram")
    curve = next(t for t in res["data"] if t.get("name") == "Normal")
    size = hist["xbins"]["size"]
    area = float(np.trapezoid(_fa(curve["y"]), _fa(curve["x"])))
    n = df["num1"].notna().sum()
    assert 0.9 * n * size < area <= n * size * 1.001


def test_histogram_overlay_on_categorical_is_skipped(df):
    _ok(make_chart(df, "Histogram", {"x": "cat"}, {"dist_overlay": "both"}))


def test_every_chart_survives_all_overlays(df):
    opts = {"show_values": True, "data_labels": True, "mean_line": True, "median_line": True,
            "error_bars": True, "ref_line_x": 1, "ref_line_y": 1, "fmt_opacity": 0.5,
            "fmt_marker_size": 9, "fmt_line_style": "dash", "fmt_marker_symbol": "square",
            "trend_line": True, "regression_line": True, "marginal": "none",
            "splom_dims": ["num1", "num2"], "radar_vars": ["num1", "num2", "num3"],
            "pc_dims": ["cat", "cat2"]}
    mappings = {
        "3D Scatter Plot": {"x": "num1", "y": "num2", "z": "num3"},
        "Dual Y-axis Combo": {"x": "num1", "y": "num2", "y2": "num3"},
        "Heatmap": {"x": "cat", "y": "cat2"},
        "Funnel Chart": {"x": "num2", "y": "cat"},
        "Parallel Coordinates": {},
        "Histogram": {"x": "num1"}, "Q-Q Plot": {"x": "num1"}, "ECDF Plot": {"x": "num1"},
    }
    from graph_builder_extra import EXTRA_CHARTS
    for chart in dict.fromkeys(GRAPH_TYPES):
        if chart in EXTRA_CHARTS:
            continue  # role-specific charts: covered in test_graph_new_charts.py
        o = dict(opts)
        if chart == "Parallel Coordinates":
            o.pop("pc_dims")
        mapping = mappings.get(chart, {"x": "cat", "y": "num1"})
        if chart in ("Scatter Plot", "Line Plot", "Bubble Plot", "Contour Plot", "Density Plot",
                     "Hexbin Plot", "Marginal Plot", "Area Chart", "Time Series Plot", "Run Chart"):
            mapping = {"x": "num1", "y": "num2"}
        res = make_chart(df, chart, mapping, o)
        assert not _errors(res), (chart, _errors(res))


# ── labels ──────────────────────────────────────────────────────────────────

def _title(res, axis):
    return (res["layout"][axis].get("title") or {}).get("text")


def test_axis_titles_describe_what_is_drawn(df):
    heat = make_chart(df, "Heatmap", {"x": "cat", "y": "cat2"}, {})
    assert (_title(heat, "xaxis"), _title(heat, "yaxis")) == ("cat2", "cat")
    dot = make_chart(df, "Dot Plot", {"x": "cat", "y": "num1"}, {})
    assert _title(dot, "yaxis") == "cat" and "num1" in _title(dot, "xaxis")
    assert _title(make_chart(df, "Histogram", {"x": "num1"}, {}), "yaxis") == "Count"
    assert _title(make_chart(df, "Pareto Chart", {"x": "cat"}, {}), "yaxis") == "Count"
    qq = make_chart(df, "Q-Q Plot", {"x": "num1"}, {})
    assert "Theoretical" in _title(qq, "xaxis") and "Q-Q Plot" in qq["layout"]["title"]["text"]


def test_user_axis_title_wins(df):
    res = make_chart(df, "Histogram", {"x": "num1"}, {"y_title": "Patients"})
    assert _title(res, "yaxis") == "Patients"


def test_line_plot_sorts_numeric_x(df):
    res = make_chart(df, "Line Plot", {"x": "num1", "y": "num2"}, {})
    xs = _fa(res["data"][0]["x"])
    xs = xs[np.isfinite(xs)]
    assert np.all(np.diff(xs) >= 0)


def test_line_shape_applies_to_line_charts(df):
    res = make_chart(df, "Line Plot", {"x": "num1", "y": "num2"}, {"line_shape": "hv"})
    assert res["data"][0]["line"]["shape"] == "hv"


def test_waterfall_total_is_the_sum(df):
    res = make_chart(df, "Waterfall Chart", {"x": "cat", "y": "num2"}, {})
    tr = res["data"][0]
    assert list(tr["measure"]) == ["relative"] * N_LEVELS + ["total"]
    assert list(tr["x"])[-1] == "Total"


def test_dual_axis_colors_differ_per_group(df):
    res = make_chart(df, "Dual Y-axis Combo", {"x": "num1", "y": "num2", "y2": "num3", "color": "cat2"}, {})
    bars = [t["marker"]["color"] for t in res["data"] if t["type"] == "bar"]
    assert len(set(bars)) == len(bars) == 2


def test_legend_left_is_not_right(df):
    left = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2", "color": "cat2"}, {"legend_position": "left"})
    right = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2", "color": "cat2"}, {"legend_position": "right"})
    assert left["layout"]["legend"]["x"] < 0 < right["layout"]["legend"]["x"]


# ── Graph Explorer ──────────────────────────────────────────────────────────

def test_holm_adjusted_p_values_are_monotone():
    pairs = _gen_ph_data(5, 20, "Small")["pairs"]
    ordered = sorted(pairs, key=lambda p: p["p"])
    holm = [p["p_holm"] for p in ordered]
    assert all(b >= a - 1e-12 for a, b in zip(holm, holm[1:]))
    assert all(p["p_holm"] >= p["p"] - 1e-12 for p in pairs)


def test_censoring_control_changes_censoring():
    _, e_low, _ = _gen_surv_data(200, 0.6, 0.0)
    _, e_high, _ = _gen_surv_data(200, 0.6, 0.5)
    assert e_low.mean() == 1.0, "0% censoring must leave every event observed"
    assert 0.35 < 1 - e_high.mean() < 0.65


def test_cox_significance_colour_agrees_with_interval():
    res = render_graph("cox-ph-effect-plot", {"num_covariates": 8})["plotly"]
    tr = res["data"][0]
    hr = _fa(tr["x"])
    lower = hr - _fa(tr["error_x"]["arrayminus"])
    upper = hr + _fa(tr["error_x"]["array"])
    excludes_one = (lower > 1) | (upper < 1)
    is_red = np.array([c == "#E45756" for c in tr["marker"]["color"]])
    assert np.array_equal(excludes_one, is_red)


def test_explorer_control_kinds_are_renderable():
    known = {"number", "boolean", "select", "select_slider", "text"}
    for cat in get_catalog():
        for g in cat["graphs"]:
            for c in g["controls"]:
                assert c["kind"] in known, (g["id"], c["name"], c["kind"])
                assert c.get("default") is not None, (g["id"], c["name"])


# ── second pass: remaining Builder faults ───────────────────────────────────

from graph_builder import ChartError  # noqa: E402


def test_construction_errors_raise_chart_error(df):
    with pytest.raises(ChartError):
        make_chart(df, "Scatter Plot", {"x": "nope", "y": "num2"}, {})
    with pytest.raises(ChartError):
        make_chart(df, "Not A Chart", {"x": "num1"}, {})


def test_bar_without_aggregation_draws_one_bar_per_category(df):
    res = _ok(make_chart(df, "Bar Chart", {"x": "cat", "y": "num1"}, {}))
    assert len(res["data"][0]["x"]) == N_LEVELS
    assert _title(res, "yaxis") == "Sum of num1"
    res = make_chart(df, "Bar Chart", {"x": "cat", "y": "num1"}, {"aggregation": "Mean"})
    assert _title(res, "yaxis") == "Mean of num1"


def test_numeric_group_codes_work_as_color(df):
    coded = df.assign(arm=df["int1"] % 3)
    res = _ok(make_chart(coded, "Box Plot", {"x": "cat", "y": "num1", "color": "arm"}, {}))
    assert sorted(t["name"] for t in res["data"]) == ["0", "1", "2"]


def test_too_many_color_groups_is_a_clear_error(df):
    with pytest.raises(ChartError, match="distinct values"):
        make_chart(df, "Box Plot", {"x": "cat", "y": "num1", "color": "num2"}, {})


def test_continuous_color_still_allowed_on_scatter(df):
    _ok(make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2", "color": "num3"}, {}))


def test_facets_wrap_onto_rows(df):
    wide = df.assign(site=df["int1"] % 5)
    res = _ok(make_chart(wide, "Scatter Plot", {"x": "num1", "y": "num2", "facet": "site"}, {}))
    bottoms = {round(v["domain"][0], 3) for k, v in res["layout"].items()
               if k.startswith("yaxis") and "domain" in v}
    assert len(bottoms) == 2, "5 facets must wrap onto 2 rows"


def test_series_colors_apply_to_lines_and_markers(df):
    res = make_chart(df, "Line Plot", {"x": "num1", "y": "num2", "color": "cat2"},
                     {"fmt_series_colors": {"x": "#ff0000"}})
    tr = next(t for t in res["data"] if t["name"] == "x")
    assert tr["line"]["color"] == "#ff0000" and tr["marker"]["color"] == "#ff0000"


@pytest.mark.parametrize("pos", ["outside", "inside", "top center", "middle center"])
def test_data_label_positions_are_valid_for_each_trace_type(df, pos):
    sc = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2"}, {"data_labels": True, "dl_position": pos})
    assert "text" in sc["data"][0]["mode"]
    assert sc["data"][0]["textposition"] in ("top center", "middle center")
    bar = make_chart(df, "Bar Chart", {"x": "cat", "y": "num1"}, {"data_labels": True, "dl_position": pos})
    assert bar["data"][0]["textposition"] in ("outside", "inside")


def test_proportion_tick_format_scales(df):
    res = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2"}, {"y_tick_format": "proportion"})
    assert res["layout"]["yaxis"]["tickformat"] == ".0%"


def test_light_theme_is_print_ready(df):
    res = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2"}, {"theme": "light", "title": "T"})
    lay = res["layout"]
    assert lay["paper_bgcolor"] == "#ffffff" and lay["plot_bgcolor"] == "#ffffff"
    assert lay["title"]["font"]["color"] == "#111111"
    assert lay["xaxis"]["tickfont"]["color"] != "#AAAAAA"


def test_axis_range_option(df):
    res = make_chart(df, "Scatter Plot", {"x": "num1", "y": "num2"}, {"x_range": [0, 100]})
    assert list(res["layout"]["xaxis"]["range"]) == [0, 100]


# ── second pass: remaining Explorer faults ──────────────────────────────────

def _fig_sig(graph_id, controls):
    import json
    return json.dumps(render_graph(graph_id, controls)["plotly"]["data"], sort_keys=True, default=str)


@pytest.mark.parametrize("graph_id,control,a,b", [
    ("scatterplot", "noise", 0.05, 1.0),
    ("cox-ph-effect-plot", "sample_size", 100, 1000),
    ("estimation-plot-(gardner-altman)", "alpha", 0.01, 0.10),
])
def test_formerly_dead_controls_change_the_figure(graph_id, control, a, b):
    assert _fig_sig(graph_id, {control: a}) != _fig_sig(graph_id, {control: b})


def test_cox_intervals_narrow_with_sample_size():
    def width(n):
        tr = render_graph("cox-ph-effect-plot", {"sample_size": n})["plotly"]["data"][0]
        return float(np.sum(_fa(tr["error_x"]["array"]) + _fa(tr["error_x"]["arrayminus"])))
    assert width(1000) < width(100)


def test_pdf_plot_controls_declare_their_distribution():
    pdf = next(g for c in get_catalog() for g in c["graphs"] if g["id"] == "pdf-plot")
    by_name = {c["name"]: c for c in pdf["controls"]}
    assert by_name["t_df"]["show_if"] == {"distribution": ["t (Student)"]}
    assert "show_if" not in by_name["distribution"] and "show_if" not in by_name["x_range"]
    options = set(by_name["distribution"]["options"])
    for c in pdf["controls"]:
        for vals in (c.get("show_if") or {}).values():
            assert set(vals) <= options


def test_rendering_leaves_global_rng_untouched():
    np.random.seed(123)
    before = np.random.get_state()[1].copy()
    render_graph("histogram", {})
    render_graph("scatterplot", {})
    assert np.array_equal(before, np.random.get_state()[1])

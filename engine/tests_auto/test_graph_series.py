"""Multi-series charts: several (X, Y) column pairs drawn as separate series.

Wide data is common in practice: one X with several Y columns (x, y1, y2, …)
or separate X columns per series (x1, y1, x2, y2, …). ``mapping["series"]``
lists the pairs; the engine stacks them into one long frame with a Series
column, so every existing option (colours, facets, overlays) applies.
"""

import base64

import numpy as np
import pandas as pd
import pytest

from graph_builder import SERIES_CHARTS, ChartError, make_chart


def _fa(v):
    if isinstance(v, dict) and "bdata" in v:
        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"])).astype(float)
    return np.asarray(v, dtype=float)


@pytest.fixture(scope="module")
def wide():
    rng = np.random.default_rng(3)
    n = 60
    x = np.linspace(0, 10, n)
    return pd.DataFrame({
        "dose": x,
        "resp_a": 2 * x + rng.normal(0, 1, n),
        "resp_b": -1 * x + 30 + rng.normal(0, 1, n),
        "resp_c": 0.5 * x + 5 + rng.normal(0, 1, n),
        "x2": x * 1.5,
        "y2": 3 * x * 1.5 + 1 + rng.normal(0, 0.5, n),
        "site": rng.choice(["North", "South"], n),
        "label": rng.choice(["p", "q"], n),
        "weight": rng.uniform(1, 5, n),
    })


def _scatter(res):
    return [t for t in res["data"] if t["type"] in ("scatter", "scattergl") and t.get("mode") == "markers"]


def test_scatter_supports_series():
    assert "Scatter Plot" in SERIES_CHARTS


def test_shared_x_several_y(wide):
    series = [{"x": "dose", "y": c} for c in ("resp_a", "resp_b", "resp_c")]
    res = make_chart(wide, "Scatter Plot", {"series": series}, {})
    traces = _scatter(res)
    assert [t["name"] for t in traces] == ["resp_a", "resp_b", "resp_c"]
    for t, col in zip(traces, ("resp_a", "resp_b", "resp_c")):
        assert _fa(t["x"]) == pytest.approx(wide["dose"].to_numpy())
        assert _fa(t["y"]) == pytest.approx(wide[col].to_numpy())
    colors = {t["marker"]["color"] for t in traces}
    assert len(colors) == 3, "each series gets its own colour"
    assert res["layout"]["xaxis"]["title"]["text"] == "dose"
    assert res["layout"]["yaxis"]["title"]["text"] == "Value"
    assert res["layout"]["legend"]["title"]["text"] == "Series"


def test_separate_x_per_series(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "x2", "y": "y2"}]
    res = make_chart(wide, "Scatter Plot", {"series": series}, {})
    a, b = _scatter(res)
    assert a["name"] == "resp_a vs dose" and b["name"] == "y2 vs x2"
    assert _fa(b["x"]) == pytest.approx(wide["x2"].to_numpy())
    assert _fa(b["y"]) == pytest.approx(wide["y2"].to_numpy())
    assert res["layout"]["xaxis"]["title"]["text"] == "X"


def test_custom_series_names_and_duplicates(wide):
    series = [{"x": "dose", "y": "resp_a", "name": "Drug A"},
              {"x": "dose", "y": "resp_a", "name": "Drug A"},
              {"x": "dose", "y": "resp_b", "name": "  "}]
    res = make_chart(wide, "Scatter Plot", {"series": series}, {})
    assert [t["name"] for t in _scatter(res)] == ["Drug A", "Drug A (2)", "resp_b"]


def test_missing_values_dropped_per_series_only(wide):
    frame = wide.copy()
    frame.loc[:9, "resp_a"] = np.nan
    res = make_chart(frame, "Scatter Plot",
                     {"series": [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]}, {})
    a, b = _scatter(res)
    assert len(_fa(a["y"])) == 50
    assert len(_fa(b["y"])) == 60


def test_incomplete_rows_are_ignored(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": ""}, {"x": "", "y": ""}]
    res = make_chart(wide, "Scatter Plot", {"series": series}, {})
    assert len(_scatter(res)) == 1


def test_no_complete_series_asks_for_one(wide):
    res = make_chart(wide, "Scatter Plot", {"series": [{"x": "dose", "y": ""}]}, {})
    texts = [a["text"] for a in res["layout"].get("annotations") or []]
    assert any("series" in t.lower() for t in texts)


def test_unknown_column_is_a_clear_error(wide):
    with pytest.raises(ChartError, match="nope"):
        make_chart(wide, "Scatter Plot", {"series": [{"x": "dose", "y": "nope"}]}, {})


def test_mixed_x_kinds_are_rejected(wide):
    with pytest.raises(ChartError, match="X"):
        make_chart(wide, "Scatter Plot",
                   {"series": [{"x": "dose", "y": "resp_a"}, {"x": "label", "y": "resp_b"}]}, {})


def test_too_many_series(wide):
    series = [{"x": "dose", "y": "resp_a"}] * 31
    with pytest.raises(ChartError, match="30"):
        make_chart(wide, "Scatter Plot", {"series": series}, {})


def test_series_override_single_xy(wide):
    res = make_chart(wide, "Scatter Plot",
                     {"x": "resp_c", "y": "resp_c",
                      "series": [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]}, {})
    assert [t["name"] for t in _scatter(res)] == ["resp_a", "resp_b"]


def test_facet_and_size_carry_over(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide, "Scatter Plot", {"series": series, "facet": "site", "size": "weight"}, {})
    traces = _scatter(res)
    assert len(traces) == 4, "two series in each of two facets"
    assert {t["xaxis"] for t in traces} == {"x", "x2"}
    assert all("size" in t["marker"] for t in traces)


def test_regression_is_fitted_per_series(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide, "Scatter Plot", {"series": series}, {"regression_line": True})
    lines = [t for t in res["data"] if t.get("mode") == "lines"]
    assert len(lines) == 2
    for line, col in zip(lines, ("resp_a", "resp_b")):
        assert line["name"].startswith(col)
        slope, intercept = np.polyfit(wide["dose"], wide[col], 1)
        xs, ys = _fa(line["x"]), _fa(line["y"])
        assert ys == pytest.approx(slope * xs + intercept, rel=1e-6)
    markers = {t["name"]: t["marker"]["color"] for t in _scatter(res)}
    for line, col in zip(lines, ("resp_a", "resp_b")):
        assert line["line"]["color"] == markers[col], "fit drawn in its series' colour"


def test_trend_line_and_equation_per_series(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide, "Scatter Plot", {"series": series},
                     {"trend_line": True, "trend_type": "Polynomial", "trend_degree": 1,
                      "trend_eq": True, "trend_ci": True})
    trends = [t for t in res["data"] if t.get("mode") == "lines" and t.get("fill") != "toself"]
    bands = [t for t in res["data"] if t.get("fill") == "toself"]
    assert len(trends) == 2 and len(bands) == 2
    notes = [a["text"] for a in res["layout"]["annotations"]]
    assert len(notes) == 2 and notes[0].startswith("resp_a") and notes[1].startswith("resp_b")
    ys = [a["y"] for a in res["layout"]["annotations"]]
    assert ys[0] != ys[1], "equations must not overlap"


def test_single_xy_mode_unchanged(wide):
    res = make_chart(wide, "Scatter Plot", {"x": "dose", "y": "resp_a"}, {"regression_line": True})
    lines = [t for t in res["data"] if t.get("mode") == "lines"]
    assert len(lines) == 1 and lines[0]["name"].startswith("Regression")
    assert res["layout"]["yaxis"]["title"]["text"] == "resp_a"


def test_series_ignored_by_charts_without_support(wide):
    res = make_chart(wide, "Histogram",
                     {"x": "dose", "series": [{"x": "dose", "y": "resp_a"}]}, {})
    assert [t["type"] for t in res["data"]] == ["histogram"]


def test_preview_endpoint_accepts_series(tmp_path):
    from fastapi.testclient import TestClient
    from main import create_app

    app = create_app(data_dir=str(tmp_path))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        csv = "x,a,b\n" + "\n".join(f"{i},{2 * i},{30 - i}" for i in range(20))
        r = client.post("/api/datasets/import", files={"file": ("s.csv", csv, "text/csv")})
        assert r.status_code == 200, r.text
        body = {"dataset_id": r.json()["id"], "chart_type": "Scatter Plot",
                "mapping": {"series": [{"x": "x", "y": "a"}, {"x": "x", "y": "b", "name": "B"}]},
                "opts": {}, "max_rows": 1000}
        res = client.post("/api/graph/builder/preview", json=body)
        assert res.status_code == 200, res.text
        names = [t["name"] for t in res.json()["plotly"]["data"]]
        assert names == ["a", "B"]


def test_points_link_back_to_their_dataset_rows(wide):
    frame = wide.copy()
    frame.loc[:4, "resp_b"] = np.nan
    res = make_chart(frame, "Scatter Plot",
                     {"series": [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]}, {})
    a, b = _scatter(res)
    rows_a = [int(v) for v in _fa(a["customdata"])]
    rows_b = [int(v) for v in _fa(b["customdata"])]
    assert rows_a == list(range(60))
    assert rows_b == list(range(5, 60)), "series B points keep their own dataset rows"
    assert _fa(b["y"]) == pytest.approx(frame.loc[rows_b, "resp_b"].to_numpy())


def test_color_by_still_applies_with_series(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide, "Scatter Plot", {"series": series, "color": "site"}, {"regression_line": True})
    pts = _scatter(res)
    assert len(pts) == 4, "two series × two sites"
    # Colour follows the Color by variable; the series is told apart by marker shape.
    by_site = {}
    for t in pts:
        site = "North" if "North" in t["name"] else "South"
        by_site.setdefault(site, set()).add(t["marker"]["color"])
    assert all(len(c) == 1 for c in by_site.values())
    assert by_site["North"] != by_site["South"]
    symbols = {("resp_a" in t["name"], t["marker"].get("symbol")) for t in pts}
    assert len({s for _, s in symbols}) == 2
    for t in pts:
        site = "North" if "North" in t["name"] else "South"
        col = "resp_a" if "resp_a" in t["name"] else "resp_b"
        rows = [int(v) for v in _fa(t["customdata"])]
        assert set(wide.loc[rows, "site"]) == {site}
        assert _fa(t["y"]) == pytest.approx(wide.loc[rows, col].to_numpy())
    fits = [t for t in res["data"] if t.get("mode") == "lines"]
    assert [f["name"].split(":")[0] for f in fits] == ["resp_a", "resp_b"], "still one fit per series"


def test_catalog_lists_series_charts(tmp_path):
    from fastapi.testclient import TestClient
    from main import create_app

    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as client:
        cat = client.get("/api/graph/builder/catalog").json()
        assert "Scatter Plot" in cat["series_charts"]


# ── 3D Scatter Plot: each series is an (X, Y, Z) triple ─────────────────────

def _scatter3d(res):
    return [t for t in res["data"] if t["type"] == "scatter3d"]


def test_3d_scatter_supports_series():
    from graph_builder import SERIES_AXES
    assert "3D Scatter Plot" in SERIES_CHARTS
    assert SERIES_AXES["3D Scatter Plot"] == ["x", "y", "z"]
    assert SERIES_AXES["Scatter Plot"] == ["x", "y"]


def test_3d_series_shared_x_and_z(wide):
    series = [{"x": "dose", "y": c, "z": "weight"} for c in ("resp_a", "resp_b")]
    res = make_chart(wide, "3D Scatter Plot", {"series": series}, {})
    traces = _scatter3d(res)
    assert [t["name"] for t in traces] == ["resp_a", "resp_b"]
    for t, col in zip(traces, ("resp_a", "resp_b")):
        assert _fa(t["x"]) == pytest.approx(wide["dose"].to_numpy())
        assert _fa(t["y"]) == pytest.approx(wide[col].to_numpy())
        assert _fa(t["z"]) == pytest.approx(wide["weight"].to_numpy())
    assert len({t["marker"]["color"] for t in traces}) == 2
    scene = res["layout"]["scene"]
    assert scene["xaxis"]["title"]["text"] == "dose"
    assert scene["yaxis"]["title"]["text"] == "Y"
    assert scene["zaxis"]["title"]["text"] == "weight"


def test_3d_series_separate_columns(wide):
    series = [{"x": "dose", "y": "resp_a", "z": "resp_c"}, {"x": "x2", "y": "y2", "z": "weight"}]
    res = make_chart(wide, "3D Scatter Plot", {"series": series}, {})
    a, b = _scatter3d(res)
    assert a["name"] == "dose / resp_a / resp_c" and b["name"] == "x2 / y2 / weight"
    assert _fa(b["z"]) == pytest.approx(wide["weight"].to_numpy())
    scene = res["layout"]["scene"]
    assert [scene[k]["title"]["text"] for k in ("xaxis", "yaxis", "zaxis")] == ["X", "Y", "Z"]


def test_3d_series_needs_z(wide):
    res = make_chart(wide, "3D Scatter Plot", {"series": [{"x": "dose", "y": "resp_a"}]}, {})
    texts = [a["text"] for a in res["layout"].get("annotations") or []]
    assert any("Z" in t for t in texts)


def test_3d_series_axes_must_be_numeric(wide):
    with pytest.raises(ChartError, match="label"):
        make_chart(wide, "3D Scatter Plot",
                   {"series": [{"x": "label", "y": "resp_a", "z": "weight"}]}, {})


def test_3d_series_with_color_by_uses_symbols(wide):
    series = [{"x": "dose", "y": c, "z": "weight"} for c in ("resp_a", "resp_b")]
    res = make_chart(wide, "3D Scatter Plot", {"series": series, "color": "site"}, {})
    traces = _scatter3d(res)
    assert len(traces) == 4
    assert len({t["marker"]["symbol"] for t in traces}) == 2
    assert len({t["marker"]["color"] for t in traces}) == 2
    for t in traces:
        rows = [int(v) for v in _fa(t["customdata"])]
        site = "North" if "North" in t["name"] else "South"
        col = "resp_a" if "resp_a" in t["name"] else "resp_b"
        assert set(wide.loc[rows, "site"]) == {site}
        assert _fa(t["y"]) == pytest.approx(wide.loc[rows, col].to_numpy())


def test_3d_series_drop_rows_missing_z_only_in_that_series(wide):
    frame = wide.copy()
    frame.loc[:9, "resp_c"] = np.nan
    series = [{"x": "dose", "y": "resp_a", "z": "resp_c"}, {"x": "dose", "y": "resp_b", "z": "weight"}]
    a, b = _scatter3d(make_chart(frame, "3D Scatter Plot", {"series": series}, {}))
    assert len(_fa(a["x"])) == 50 and len(_fa(b["x"])) == 60


def test_2d_scatter_ignores_z_in_series(wide):
    res = make_chart(wide, "Scatter Plot",
                     {"series": [{"x": "dose", "y": "resp_a", "z": "weight"}]}, {})
    assert [t["name"] for t in _scatter(res)] == ["resp_a"]


def test_catalog_lists_series_axes(tmp_path):
    from fastapi.testclient import TestClient
    from main import create_app

    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as client:
        cat = client.get("/api/graph/builder/catalog").json()
        assert cat["series_axes"]["3D Scatter Plot"] == ["x", "y", "z"]
        assert "3D Scatter Plot" in cat["series_charts"]


# ── more chart types ────────────────────────────────────────────────────────

XY_CHARTS = ["Line Plot", "Area Chart", "Bar Chart", "Stacked Bar Chart", "Bubble Plot"]
Y_CHARTS = ["Box Plot", "Violin Plot"]


def _named(res, names):
    return [t for t in res["data"] if t.get("name") in names]


def test_series_axes_for_new_charts():
    from graph_builder import SERIES_AXES
    for chart in XY_CHARTS:
        assert SERIES_AXES[chart] == ["x", "y"], chart
    for chart in Y_CHARTS:
        assert SERIES_AXES[chart] == ["y"], chart


@pytest.mark.parametrize("chart", XY_CHARTS)
def test_xy_charts_draw_one_trace_per_series(wide, chart):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b", "name": "B"}]
    res = make_chart(wide, chart, {"series": series}, {})
    traces = _named(res, {"resp_a", "B"})
    assert [t["name"] for t in traces] == ["resp_a", "B"], chart
    assert res["layout"]["legend"]["title"]["text"] == "Series"


def test_line_series_values_and_order(wide):
    shuffled = wide.sample(frac=1, random_state=1)
    series = [{"x": "x2", "y": "y2"}, {"x": "dose", "y": "resp_a"}]
    res = make_chart(shuffled, "Line Plot", {"series": series}, {})
    a, b = _named(res, {"y2 vs x2", "resp_a vs dose"})
    assert a["name"] == "y2 vs x2", "legend keeps the order the series were listed in"
    xs = _fa(b["x"])
    assert np.all(np.diff(xs) >= 0), "each line runs in X order"
    lookup = dict(zip(wide["dose"], wide["resp_a"]))
    assert _fa(b["y"]) == pytest.approx([lookup[x] for x in xs])


def test_bar_series_aggregate_per_series(wide):
    series = [{"x": "site", "y": "resp_a"}, {"x": "site", "y": "resp_b"}]
    res = make_chart(wide, "Bar Chart", {"series": series}, {"aggregation": "Mean"})
    for t, col in zip(_named(res, {"resp_a", "resp_b"}), ("resp_a", "resp_b")):
        want = wide.groupby("site")[col].mean()
        got = dict(zip(t["x"], _fa(t["y"])))
        assert got == pytest.approx(want.to_dict())


def test_bar_series_with_color_by_keeps_series_apart(wide):
    series = [{"x": "site", "y": "resp_a"}, {"x": "site", "y": "resp_b"}]
    res = make_chart(wide, "Bar Chart", {"series": series, "color": "label"}, {"aggregation": "Mean"})
    bars = [t for t in res["data"] if t["type"] == "bar"]
    assert len(bars) == 4, "two labels × two series"
    shapes = {t["marker"]["pattern"]["shape"] for t in bars}
    assert len(shapes) == 2, "series told apart by bar pattern"
    for t in bars:
        label = "p" if t["name"].startswith("p") else "q"
        col = "resp_a" if "resp_a" in t["name"] else "resp_b"
        want = wide[wide["label"] == label].groupby("site")[col].mean()
        assert dict(zip(t["x"], _fa(t["y"]))) == pytest.approx(want.to_dict())


def test_line_series_with_color_by_uses_dashes(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide, "Line Plot", {"series": series, "color": "site"}, {})
    lines = [t for t in res["data"] if t["type"] == "scatter"]
    assert len(lines) == 4
    assert len({t["line"]["dash"] for t in lines}) == 2


def test_bubble_series_with_color_by_uses_symbols(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide, "Bubble Plot", {"series": series, "color": "site", "size": "weight"}, {})
    pts = [t for t in res["data"] if t["type"] == "scatter"]
    assert len(pts) == 4 and len({t["marker"]["symbol"] for t in pts}) == 2
    assert all("size" in t["marker"] for t in pts)


def test_line_fit_per_series_matches_series_colour(wide):
    series = [{"x": "dose", "y": "resp_a"}, {"x": "dose", "y": "resp_b"}]
    res = make_chart(wide.sample(frac=1, random_state=2), "Line Plot", {"series": series},
                     {"regression_line": False, "trend_line": True, "trend_type": "Polynomial",
                      "trend_degree": 1})
    lines = {t["name"]: t["line"]["color"] for t in res["data"] if t["name"] in ("resp_a", "resp_b")}
    fits = [t for t in res["data"] if ":" in (t.get("name") or "") and t.get("fill") != "toself"]
    assert len(fits) == 2
    for f in fits:
        assert f["line"]["color"] == lines[f["name"].split(":")[0]]


@pytest.mark.parametrize("chart", Y_CHARTS)
def test_box_and_violin_compare_y_columns(wide, chart):
    series = [{"y": "resp_a"}, {"y": "resp_b"}, {"y": "resp_c", "name": "C"}]
    res = make_chart(wide, chart, {"series": series}, {})
    traces = [t for t in res["data"] if t["type"] in ("box", "violin")]
    assert [t["name"] for t in traces] == ["resp_a", "resp_b", "C"]
    for t, col in zip(traces, ("resp_a", "resp_b", "resp_c")):
        assert _fa(t["y"]) == pytest.approx(wide[col].to_numpy())
        assert set(t["x"]) == {t["name"]}, "each column gets its own slot on the X axis"
    assert res["layout"]["xaxis"]["title"]["text"] == "Series"
    assert res["layout"]["yaxis"]["title"]["text"] == "Value"
    mode = res["layout"].get("boxmode") or res["layout"].get("violinmode")
    assert mode == "overlay", "boxes sit centred on their own label"


@pytest.mark.parametrize("chart", Y_CHARTS)
def test_box_series_with_color_by_groups_within_each_column(wide, chart):
    series = [{"y": "resp_a"}, {"y": "resp_b"}]
    res = make_chart(wide, chart, {"series": series, "color": "site", "x": "label"}, {})
    traces = [t for t in res["data"] if t["type"] in ("box", "violin")]
    assert sorted(t["name"] for t in traces) == ["North", "South"]
    for t in traces:
        assert set(t["x"]) == {"resp_a", "resp_b"}, "X stays the series; a chosen X is replaced"
        rows = [int(v) for v in _fa(t["customdata"])] if "customdata" in t else None
        n = (wide["site"] == t["name"]).sum()
        assert len(_fa(t["y"])) == 2 * n


def test_y_only_series_need_numeric_columns(wide):
    with pytest.raises(ChartError, match="label"):
        make_chart(wide, "Box Plot", {"series": [{"y": "label"}]}, {})


def test_y_only_series_ask_for_y(wide):
    res = make_chart(wide, "Box Plot", {"series": [{"y": ""}]}, {})
    texts = [a["text"] for a in res["layout"].get("annotations") or []]
    assert any("Y" in t and "series" in t for t in texts)


# ── Time Series Plot and Run Chart ──────────────────────────────────────────
LINE_CHARTS = ["Time Series Plot", "Run Chart"]


@pytest.fixture(scope="module")
def dated(wide):
    out = wide.copy()
    out["day"] = pd.date_range("2026-01-01", periods=len(out), freq="D")
    out["day2"] = out["day"] + pd.Timedelta(days=3)
    return out


def _lines(res):
    return [t for t in res["data"] if t["type"] == "scatter"]


def test_line_charts_support_series():
    from graph_builder import SERIES_AXES
    for chart in LINE_CHARTS:
        assert chart in SERIES_CHARTS and SERIES_AXES[chart] == ["x", "y"]


@pytest.mark.parametrize("chart", LINE_CHARTS)
def test_line_charts_one_line_per_series_in_order(dated, chart):
    shuffled = dated.sample(frac=1, random_state=4)
    series = [{"x": "day", "y": "resp_b", "name": "B"}, {"x": "day", "y": "resp_a"}]
    res = make_chart(shuffled, chart, {"series": series}, {})
    lines = _lines(res)
    assert [t["name"] for t in lines] == ["B", "resp_a"], "legend keeps the listed order"
    assert res["layout"]["legend"]["title"]["text"] == "Series"
    assert lines[0]["line"]["color"] != lines[1]["line"]["color"]
    for t, col in zip(lines, ("resp_b", "resp_a")):
        xs = pd.to_datetime(pd.Series(t["x"]))
        assert xs.is_monotonic_increasing, "each line runs in time order"
        lookup = dict(zip(dated["day"], dated[col]))
        assert _fa(t["y"]) == pytest.approx([lookup[x] for x in xs])


def test_time_series_separate_dates_per_series(dated):
    series = [{"x": "day", "y": "resp_a"}, {"x": "day2", "y": "resp_b"}]
    res = make_chart(dated, "Time Series Plot", {"series": series}, {})
    a, b = _lines(res)
    assert pd.to_datetime(b["x"][0]) - pd.to_datetime(a["x"][0]) == pd.Timedelta(days=3)


@pytest.mark.parametrize("chart", LINE_CHARTS)
def test_line_charts_series_with_color_by_use_dashes(dated, chart):
    series = [{"x": "day", "y": "resp_a"}, {"x": "day", "y": "resp_b"}]
    res = make_chart(dated, chart, {"series": series, "color": "site"}, {})
    lines = _lines(res)
    assert len(lines) == 4, "two sites × two series"
    assert len({t["line"]["dash"] for t in lines}) == 2
    assert len({t["line"]["color"] for t in lines}) == 2
    for t in lines:
        site, col = t["name"].split(", ")
        sub = dated[dated["site"] == site]
        assert len(_fa(t["y"])) == len(sub) and _fa(t["y"]).sum() == pytest.approx(sub[col].sum())


def _hlines(res):
    return [s for s in res["layout"].get("shapes", []) if s.get("y0") == s.get("y1")
            and s.get("xref", "").endswith("domain")]


def test_run_chart_median_per_series(dated):
    series = [{"x": "day", "y": "resp_a"}, {"x": "day", "y": "resp_b"}]
    res = make_chart(dated, "Run Chart", {"series": series}, {})
    meds = sorted(s["y0"] for s in _hlines(res))
    assert meds == pytest.approx(sorted([dated["resp_a"].median(), dated["resp_b"].median()]))
    colors = {s["line"]["color"] for s in _hlines(res)}
    assert colors == {t["line"]["color"] for t in _lines(res)}, "median line in the series colour"
    texts = [a["text"] for a in res["layout"]["annotations"]]
    assert any(t.startswith("resp_a median=") for t in texts)


def test_run_chart_single_mode_unchanged(dated):
    res = make_chart(dated, "Run Chart", {"x": "day", "y": "resp_a"}, {})
    assert len(_lines(res)) == 1
    (h,) = _hlines(res)
    assert h["y0"] == pytest.approx(dated["resp_a"].median())


def test_time_series_color_by_single_mode_unchanged(dated):
    res = make_chart(dated, "Time Series Plot", {"x": "day", "y": "resp_a", "color": "site"}, {})
    assert [t["name"] for t in _lines(res)] == ["North", "South"]

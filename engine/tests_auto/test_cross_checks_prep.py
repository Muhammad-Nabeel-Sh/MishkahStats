"""Cross-checks for the Data Preparation steps: each one is run through the real
dataset manager (DuckDB) and its result compared with the same operation written
independently in pandas/numpy. Missing values are included on purpose: a data step
that turns a missing value into a number is a silent error in every later analysis."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import analyzer
from analyzer import TEST_REGISTRY
from datasets import DatasetManager


@pytest.fixture()
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path))


def _base():
    rng = np.random.default_rng(3)
    n = 40
    d = pd.DataFrame({
        "id": np.arange(1, n + 1),
        "x": np.round(rng.normal(10, 3, n), 3),
        "y": np.round(rng.normal(0, 1, n), 3),
        "pos": np.round(rng.uniform(0.5, 20, n), 3),
        "g": rng.choice(["a", "b", "c"], n),
        "k": rng.integers(1, 5, n).astype(float),
        "w": rng.integers(1, 4, n),
    })
    d.loc[[3, 11, 25], "x"] = np.nan
    d.loc[[5, 18], "g"] = None
    d.loc[[7, 8], "k"] = 2.0  # ties
    return d


def _run(manager, test_id, df=None, **params):
    did = manager.register_dataframe((_base() if df is None else df).copy(), "d")
    res = TEST_REGISTRY[test_id]["run"](manager, did, **params)
    assert res.get("title") != "Error", res
    return did, manager.get_df(did), res


def _num_eq(a, b, tol=1e-9):
    a, b = pd.to_numeric(pd.Series(a), errors="coerce").to_numpy(float), np.asarray(b, float)
    assert len(a) == len(b)
    assert np.array_equal(np.isnan(a), np.isnan(b)), (a, b)
    m = ~np.isnan(a)
    assert a[m] == pytest.approx(b[m], abs=tol)


# ── rows and columns ─────────────────────────────────────────────────────────
def test_filter_and_select_cases(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_filter", expr="x > 10 AND g = 'a'")
    ref = base[(base.x > 10) & (base.g == "a")]
    _num_eq(out.id, ref.id.to_numpy(float))
    did, out, res = _run(manager, "prep_select_cases", expr="y > 0")
    assert len(out) == len(base)  # select cases keeps every row
    mask = manager.case_mask(did, "y > 0")
    _num_eq(np.asarray(mask, float), (base.y > 0).to_numpy(float))


def test_select_drop_rename_and_sort(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_select_vars", columns=["x", "id"])
    assert sorted(out.columns) == ["id", "x"]
    _, out, _ = _run(manager, "prep_drop_vars", columns=["x", "y"])
    assert "x" not in out.columns and "y" not in out.columns
    _num_eq(out.pos, base.pos.to_numpy(float))
    _, out, _ = _run(manager, "prep_rename", rename_map="x = height\ny = z")
    _num_eq(out.height, base.x.to_numpy(float))
    _num_eq(out.z, base.y.to_numpy(float))
    _, out, _ = _run(manager, "prep_sort", columns=["y"], direction="desc")
    _num_eq(out.y, np.sort(base.y.to_numpy())[::-1])
    # The sort is stable: tied values of y keep their original order.
    _num_eq(out.id, base.sort_values("y", ascending=False, kind="stable").id.to_numpy(float))


def test_compute_type_convert_and_recode(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_compute", column="s", expr="x * 2 + y")
    _num_eq(out.s, (base.x * 2 + base.y).to_numpy())
    df = base.assign(t=base.k.map(lambda v: f"{v:g}").where(base.index != 2, "oops"))
    _, out, res = _run(manager, "prep_type_convert", df=df, column="t", to="numeric")
    _num_eq(out.t, pd.to_numeric(df.t, errors="coerce").to_numpy())
    _, out, _ = _run(manager, "prep_recode", column="g", mapping=json.dumps({"a": "A", "b": "B"}), into_new="g2")
    exp = base.g.map({"a": "A", "b": "B"}).where(~base.g.isin(["a", "b"]), base.g.map({"a": "A", "b": "B"}))
    exp = exp.where(base.g.isin(["a", "b"]), base.g)
    got = out.g2.where(out.g2.notna(), None)
    assert [v if isinstance(v, str) else None for v in got] == [v if isinstance(v, str) else None for v in exp]
    assert out.g2.notna().sum() == pytest.approx(float(base.g.notna().sum()))


# ── transformations ──────────────────────────────────────────────────────────
def test_standardize_overall_and_within_groups(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_standardize", columns=["x"])
    _num_eq(out.x, ((base.x - base.x.mean()) / base.x.std(ddof=1)).to_numpy())
    df = base.assign(g=base.g.fillna("z"))
    _, out, _ = _run(manager, "prep_standardize", df=df, columns=["y"], group_by="g")
    exp = df.groupby("g").y.transform(lambda s: (s - s.mean()) / s.std(ddof=1))
    _num_eq(out.sort_values("id").y, exp.to_numpy())


def test_rescale_to_unit_and_symmetric_ranges(manager):
    base = _base()
    lo, hi = base.x.min(), base.x.max()
    _, out, _ = _run(manager, "prep_scale_range", columns=["x"], to="01")
    _num_eq(out.x, ((base.x - lo) / (hi - lo)).to_numpy())
    _, out, _ = _run(manager, "prep_scale_range", columns=["x"], to="n1p1")
    _num_eq(out.x, (2 * (base.x - lo) / (hi - lo) - 1).to_numpy())


@pytest.mark.parametrize("fn,ref", [("log", np.log10), ("ln", np.log), ("sqrt", np.sqrt),
                                    ("square", np.square), ("reciprocal", lambda v: 1 / v)])
def test_math_transforms(manager, fn, ref):
    base = _base()
    _, out, _ = _run(manager, "prep_math_transform", columns=["pos"], fn=fn)
    _num_eq(out.pos, ref(base.pos.to_numpy()), tol=1e-9)


def test_winsorize_clips_at_the_interpolated_percentiles(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_math_transform", columns=["y"], fn="winsorize", winsorize_pct=0.1)
    lo, hi = np.percentile(base.y, [10, 90])
    _num_eq(out.y, np.clip(base.y.to_numpy(), lo, hi))


@pytest.mark.parametrize("ties,direction", [("mean", "asc"), ("low", "asc"), ("high", "asc"), ("mean", "desc")])
def test_rank_matches_scipy_rankdata(manager, ties, direction):
    base = _base()
    _, out, _ = _run(manager, "prep_rank", column="x", new_name="rx", ties=ties, direction=direction)
    out = out.sort_values("id")
    v = base.x.to_numpy()
    m = ~np.isnan(v)
    method = {"mean": "average", "low": "min", "high": "max"}[ties]
    r = np.full(len(v), np.nan)
    r[m] = stats.rankdata(v[m] if direction == "asc" else -v[m], method=method)
    _num_eq(out.rx, r)
    _, out, _ = _run(manager, "prep_rank", column="k", new_name="rk", ties=ties, direction=direction)
    k = base.k.to_numpy()
    _num_eq(out.sort_values("id").rk, stats.rankdata(k if direction == "asc" else -k, method=method))


def test_binning_keeps_missing_values_missing(manager):
    base = _base()
    lo, hi = base.x.min(), base.x.max()
    _, out, _ = _run(manager, "prep_bin", column="x", new_name="bx", strategy="Equal-width", n=4)
    out = out.sort_values("id")
    cuts = [lo + (hi - lo) * i / 4 for i in (1, 2, 3)]
    exp = np.where(base.x.isna(), np.nan, np.searchsorted(cuts, base.x.to_numpy(), side="left") + 1.0)
    _num_eq(out.bx, exp)
    _, out, _ = _run(manager, "prep_bin", column="x", new_name="bx", strategy="Custom cut-points",
                     cutpoints="8, 12")
    out = out.sort_values("id")
    exp = np.where(base.x.isna(), np.nan, np.searchsorted([8, 12], base.x.to_numpy(), side="left") + 1.0)
    _num_eq(out.bx, exp)
    _, out, _ = _run(manager, "prep_bin", column="x", new_name="bx", strategy="Equal-count", n=4)
    out = out.sort_values("id")
    got = pd.to_numeric(out.bx).to_numpy(float)
    assert np.array_equal(np.isnan(got), base.x.isna().to_numpy())
    counts = np.bincount(got[~np.isnan(got)].astype(int))[1:]
    assert counts.tolist() == pytest.approx([float(v) for v in np.array_split(np.arange(base.x.notna().sum()), 4)
                                            and [len(a) for a in np.array_split(np.arange(base.x.notna().sum()), 4)]])


def test_dummy_coding_keeps_missing_values_missing(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_dummy_code", column="g", reference="a")
    out = out.sort_values("id")
    for lvl in ("b", "c"):
        exp = np.where(base.g.isna(), np.nan, (base.g == lvl).astype(float))
        _num_eq(out[f"g_d_{lvl}"], exp)
    assert "g_d_a" not in out.columns


# ── missing values ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("strategy", ["mean", "median", "constant", "locf"])
def test_fill_missing(manager, strategy):
    base = _base()
    extra = {"value": "-1"} if strategy == "constant" else {}
    _, out, _ = _run(manager, "prep_fill_missing", column="x", strategy=strategy, **extra)
    fill = {"mean": base.x.fillna(base.x.mean()), "median": base.x.fillna(base.x.median()),
            "constant": base.x.fillna(-1.0), "locf": base.x.ffill()}[strategy]
    _num_eq(out.sort_values("id").x, fill.to_numpy())


def test_drop_missing_indicator_and_profile(manager):
    base = _base()
    _, out, _ = _run(manager, "prep_drop_missing", columns=["x", "g"], mode="any")
    _num_eq(out.id, base.dropna(subset=["x", "g"]).id.to_numpy(float))
    _, out, _ = _run(manager, "prep_drop_missing", columns=["x", "g"], mode="all")
    _num_eq(out.id, base.dropna(subset=["x", "g"], how="all").id.to_numpy(float))
    _, out, _ = _run(manager, "prep_missing_indicator", columns=["x"])
    col = next(c for c in out.columns if c.startswith("x") and c != "x")
    _num_eq(out.sort_values("id")[col], base.x.isna().astype(float).to_numpy())
    res = TEST_REGISTRY["prep_missing_profile"]["run"](base, "ds", columns=["x", "g", "y"])
    rows = {r[0]: r for r in res["blocks"][0]["data"]}
    for c in ("x", "g", "y"):
        assert rows[c][2] == pytest.approx(float(base[c].isna().sum()))
        assert rows[c][3] == pytest.approx(base[c].isna().mean())


def test_define_missing_blanks_the_codes(manager):
    df = _base().assign(q=[99, 1, 2, -9, 3, 95] * 6 + [1, 2, 3, 4])
    _, out, _ = _run(manager, "prep_define_missing", df=df, columns=["q"], codes="99, -9, 90-96")
    exp = df.q.astype(float).where(~df.q.isin([99, -9, 95]))
    _num_eq(out.sort_values("id").q, exp.to_numpy())


# ── restructure ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("stat", ["mean", "sum", "count", "sd", "median", "min", "max"])
def test_aggregate_matches_pandas_groupby(manager, stat):
    base = _base().dropna(subset=["g"])
    did = manager.register_dataframe(base.copy(), "d")
    res = TEST_REGISTRY["prep_aggregate"]["run"](manager, did, group_by=["g"], column="x", statistic=stat)
    assert res.get("title") != "Error", res
    new_id = next(m["id"] for m in manager.list() if m["id"] != did) if hasattr(manager, "list") else None
    if new_id is None:
        new_id = res["blocks"][0]["content"].split("'")[1]
    agg = manager.get_df(new_id)
    ref = base.groupby("g").x.agg({"mean": "mean", "sum": "sum", "count": "count", "sd": "std",
                                   "median": "median", "min": "min", "max": "max"}[stat])
    valcol = [c for c in agg.columns if c != "g"][-1]
    got = agg.set_index("g")[valcol].reindex(ref.index)
    _num_eq(got, ref.to_numpy())


def test_merge_append_and_join(manager):
    a = pd.DataFrame({"id": [1, 2, 3, 4], "v": [1.0, 2.0, 3.0, 4.0]})
    b = pd.DataFrame({"id": [3, 4, 5], "u": [30.0, 40.0, 50.0]})
    da = manager.register_dataframe(a, "a")
    db = manager.register_dataframe(b, "b")
    res = TEST_REGISTRY["prep_merge"]["run"](manager, da, right=db, how="join", left_on="id", right_on="id")
    assert res.get("title") != "Error", res
    new_id = res["blocks"][0]["content"].split("→ '")[1].split("'")[0]
    j = manager.get_df(new_id).sort_values("id")
    ref = a.merge(b, on="id")
    _num_eq(j.u, ref.u.to_numpy())
    _num_eq(j.v, ref.v.to_numpy())
    c = pd.DataFrame({"id": [9.0], "v": [9.0]})
    dc = manager.register_dataframe(c, "c")
    res = TEST_REGISTRY["prep_merge"]["run"](manager, da, right=dc, how="append")
    new_id = res["blocks"][0]["content"].split("→ '")[1].split("'")[0]
    _num_eq(manager.get_df(new_id).v, [1.0, 2.0, 3.0, 4.0, 9.0])


# ── case states honoured by analyses ─────────────────────────────────────────
def _desc_mean(manager, did, col):
    res = analyzer.analyze("explore_summary", did, {"variables": [col]}, manager)
    t = next(b for b in res["blocks"] if b.get("type") == "table" and b.get("title") == "Descriptive Statistics")
    names = [c["name"] for c in t["columns"]]
    return [float(r[names.index("Mean")]) for r in t["data"]]


def test_weight_select_and_split_states_change_analyses(manager):
    base = _base()
    did = manager.register_dataframe(base.copy(), "d")
    TEST_REGISTRY["prep_weight"]["run"](manager, did, column="w")
    assert _desc_mean(manager, did, "y")[0] == pytest.approx(np.average(base.y, weights=base.w), rel=1e-9)
    TEST_REGISTRY["prep_weight"]["run"](manager, did, column=None)
    TEST_REGISTRY["prep_select_cases"]["run"](manager, did, expr="y > 0")
    assert _desc_mean(manager, did, "x")[0] == pytest.approx(base.x[base.y > 0].mean(), rel=1e-9)
    TEST_REGISTRY["prep_select_cases"]["run"](manager, did, expr="")
    TEST_REGISTRY["prep_split_file"]["run"](manager, did, group=["g"])
    res = analyzer.analyze("explore_summary", did, {"variables": ["y"]}, manager)
    text = json.dumps(res, default=str)
    for lvl in ("a", "b", "c"):
        m = base.y[base.g == lvl].mean()
        assert f"{m:.4f}"[:6] in text or f"{m:.3f}" in text


def test_validate_data_counts_rule_breaks(manager):
    df = _base()
    df.loc[[0, 1], "id"] = 1  # duplicate identifier
    did, _, res = _run(manager, "prep_validate_data", df=df, ids=["id"], rules="x: 5-15; g: a, b")
    rows = {r[0]: r[1] for r in res["blocks"][1]["data"]}
    assert rows["Duplicate identifiers (id)"] == pytest.approx(1.0)
    bad_x = int((df.x.notna() & ((df.x < 5) | (df.x > 15))).sum())
    assert rows["x: between 5 and 15"] == pytest.approx(float(bad_x))
    assert rows["g: one of a, b"] == pytest.approx(float((df.g == "c").sum()))


def test_cdisc_check_flags_missing_required_variables(manager):
    dm = pd.DataFrame({"STUDYID": ["S1"] * 3, "DOMAIN": ["DM"] * 3, "USUBJID": ["S1-1", "S1-2", "S1-2"],
                       "SUBJID": ["1", "2", "2"], "SEX": ["F", "M", "M"]})
    _, _, res = _run(manager, "prep_cdisc_check", df=dm)
    text = json.dumps(res, default=str)
    n_missing = len({"SITEID", "ARMCD", "ARM", "COUNTRY"})
    found = sum(v in text for v in ("SITEID", "ARMCD", "ARM", "COUNTRY"))
    assert float(found) == pytest.approx(float(n_missing))
    assert "USUBJID repeats 1 times" in text


@pytest.mark.skipif(not __import__("r_bridge").r_available(), reason="R runtime not available")
def test_multiple_imputation_keeps_observed_values(manager):
    base = _base()[["id", "x", "y", "pos"]]
    did = manager.register_dataframe(base.copy(), "d")
    res = TEST_REGISTRY["prep_multiple_imputation"]["run"](manager, did, variables=["x", "y", "pos"], m=3)
    assert res.get("title") != "Error", res
    from mi_pool import IMPUTATION_COLUMN

    new_id = next(i for i in [b.get("content", "") for b in res["blocks"]] if "'" in str(i)).split("'")[1]
    imp = manager.get_df(new_id)
    assert len(imp) == 3 * len(base)
    for k, g in imp.groupby(IMPUTATION_COLUMN):
        g = g.sort_values("id")
        assert g.x.isna().sum() == 0
        obs = base.x.notna().to_numpy()
        _num_eq(g.x.to_numpy()[obs], base.x.to_numpy()[obs])

"""Compute's function library (compute_functions.py), dates, and column order.

Every example in the library must run through Compute New Variable on a small
dataset; the SPSS-equivalent ones must mean what they say.
"""

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from analyzer import analyze
from compute_functions import FUNCTIONS
from datasets import DatasetManager


@pytest.fixture()
def engine(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    df = pd.DataFrame({"x": [1.0, None, 3.0, -2.0], "y": [2.0, 4.0, None, 1.0], "z": [3.0, 6.0, None, None],
                       "name": ["Ann", "bob", "Cy", "Dee"],
                       "born": pd.to_datetime(["1990-01-15", "1985-06-30", "2000-02-29", "1970-12-31"]).date,
                       "seen": pd.to_datetime(["2024-01-15", "2024-06-29", "2024-03-01", "2024-12-31"]).date})
    did = m.register_dataframe(df, "f", {})
    return m, did


@pytest.mark.parametrize("i", range(len(FUNCTIONS)), ids=[f["name"] for f in FUNCTIONS])
def test_every_library_example_runs(engine, i):
    m, did = engine
    res = analyze("prep_compute", did, {"column": f"c{i}", "expr": FUNCTIONS[i]["example"]}, m)
    assert res["blocks"][0]["type"] != "error", (FUNCTIONS[i]["example"], res["blocks"][0].get("content"))
    assert f"c{i}" in m.get_df(did).columns


def _compute(m, did, expr):
    analyze("prep_compute", did, {"column": "out", "expr": expr}, m)
    return m.get_df(did)["out"].tolist()


def test_row_statistics_skip_missing_values_like_spss(engine):
    m, did = engine
    assert _compute(m, did, "list_avg([x, y, z])") == pytest.approx([2.0, 5.0, 3.0, -0.5])


def test_valid_counts_and_date_differences(engine):
    m, did = engine
    assert _compute(m, did, "list_count([x, y, z])") == [3, 2, 1, 2]
    m2, did2 = engine
    analyze("prep_compute", did2, {"column": "days", "expr": "date_diff('day', born, seen)"}, m2)
    born = pd.to_datetime(["1990-01-15", "1985-06-30", "2000-02-29", "1970-12-31"])
    seen = pd.to_datetime(["2024-01-15", "2024-06-29", "2024-03-01", "2024-12-31"])
    assert m2.get_df(did2)["days"].tolist() == list((seen - born).days)


def test_lag_takes_the_previous_case(engine):
    m, did = engine
    out = _compute(m, did, "LAG(y) OVER ()")
    assert pd.isna(out[0]) and out[1:3] == [2.0, 4.0] and pd.isna(out[3])  # y is missing in row 3


def test_compute_keeps_the_column_order(engine):
    m, did = engine
    before = list(m.get_df(did).columns)
    for k in range(3):
        analyze("prep_compute", did, {"column": f"n{k}", "expr": "x * 2"}, m)
    assert list(m.get_df(did).columns) == before + ["n0", "n1", "n2"]


def test_text_dates_convert_with_a_stated_format(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "d2"))
    did = m.register_dataframe(pd.DataFrame({"visit": ["15/01/2024", "29/02/2024", "31/04/2024", None]}), "v", {})
    res = analyze("prep_type_convert", did, {"column": "visit", "to": "date", "format": "%d/%m/%Y"}, m)
    assert res["blocks"][0]["type"] != "error", res["blocks"][0].get("content")
    got = m.get_df(did)["visit"].tolist()
    assert [pd.Timestamp(v).date() for v in got[:2]] == [dt.date(2024, 1, 15), dt.date(2024, 2, 29)]
    assert pd.isna(got[2]) and pd.isna(got[3])  # 31 April does not exist: missing, and reported
    assert "1 VALUE(S) COULD NOT BE CONVERTED" in " ".join(e["syntax"] for e in m.syntax_log(did))


def test_a_format_is_bound_not_spliced(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "d3"))
    did = m.register_dataframe(pd.DataFrame({"t": ["2024-01-01"]}), "t", {})
    res = analyze("prep_type_convert", did, {"column": "t", "to": "date", "format": "%Y'); DROP TABLE t; --"}, m)
    assert "t" in m.get_df(did).columns  # the table is still there
    assert res["blocks"][0]["type"] in ("error", "success", "info")

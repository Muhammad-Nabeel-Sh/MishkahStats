"""Binary column hand-off to R gives exactly the results of the JSON path.

r_bridge sends dataset columns of BINARY_MIN_ROWS rows or more to R as binary
blocks (dispatch.R .decode_binary_columns), and large numeric result vectors
come back the same way (.pack_large_vectors / _unpack_result_vectors). Both
must be invisible: identical numbers, missing values and text, and no
temporary files left behind.
"""

import json
import os

import numpy as np
import pandas as pd
import pytest

import r_bridge
from analyzer import TEST_REGISTRY

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")

N = 5000
_rng = np.random.default_rng(11)
DF = pd.DataFrame({
    "y": _rng.normal(50, 10, N),
    "x": _rng.normal(0, 1, N),
    "x2": _rng.normal(0, 1, N),
    "count": pd.array(_rng.integers(0, 20, N), dtype="Int64"),
    "grp": np.where(_rng.random(N) < 0.5, "control", "treated").astype(object),
    "site": pd.Categorical(_rng.choice(["north", "south", "east"], N)),
    "outcome": np.where(_rng.random(N) < 0.4, "Diseased", "Healthy").astype(object),
})
DF.loc[::37, "y"] = np.nan
DF.loc[::53, "grp"] = None
DF.loc[5::211, "outcome"] = ""          # empty text is a value, not missing
DF.loc[::97, "count"] = pd.NA
DF.loc[3::101, "site"] = None

CASES = [
    ("independent_ttest", {"dv": "y", "group": "grp"}),
    ("one_way_anova", {"dv": "y", "group": "site"}),
    ("multiple_linear_regression", {"dv": "y", "predictors": ["x", "x2", "count"]}),
    ("pearson_correlation", {"x_col": "x", "y_col": "y"}),
    ("chi_square_independence", {"col1": "site", "col2": "outcome"}),
    ("kruskal_wallis", {"dv": "y", "group": "site"}),
]


def _run(test_id, params):
    res = TEST_REGISTRY[test_id]["run"](df=DF, dataset_id="d", **params)
    assert res.get("_engine", "R") == "R", res.get("_fallback_reason")
    return json.dumps({k: v for k, v in res.items() if not k.startswith("_")},
                      sort_keys=True, default=str)


@pytest.mark.parametrize("test_id, params", CASES)
def test_binary_and_json_transfer_give_identical_results(test_id, params, monkeypatch):
    if test_id not in TEST_REGISTRY:
        pytest.skip(f"{test_id} not registered")
    monkeypatch.setattr(r_bridge, "BINARY_MIN_ROWS", 10**12)  # force JSON
    via_json = _run(test_id, params)
    monkeypatch.setattr(r_bridge, "BINARY_MIN_ROWS", 1)  # force binary
    via_binary = _run(test_id, params)
    assert via_binary == via_json


def test_binary_encoding_round_trips_every_column_type(monkeypatch, tmp_path):
    """Decode each binary block in Python and compare with the JSON form.

    (The equivalence test above covers the R side of the decoding.)
    """
    monkeypatch.setenv("STATISTICS_TMP", str(tmp_path))
    monkeypatch.setattr(r_bridge, "BINARY_MIN_ROWS", 1)
    payload = {"data": {c: r_bridge.RColumn(c, DF[c]) for c in ("y", "count", "grp", "site", "outcome")}}
    packed, path = r_bridge._pack_columns(payload)
    assert path and os.path.exists(path) and set(packed["data"]) == set()
    os.unlink(path)
    for col in ("y", "count", "grp", "site", "outcome"):
        expected = r_bridge.RColumn(col, DF[col]).tolist()
        packed, path = r_bridge._pack_columns({"data": {col: r_bridge.RColumn(col, DF[col])}})
        try:
            block = packed["data_binary"]["blocks"][0]
            raw = open(path, "rb").read()
            if block["kind"] == "f64":
                got = np.frombuffer(raw, "<f8", count=block["length"], offset=block["offset"]).tolist()
                got = [None if v != v else v for v in got]
                expected = [None if v is None else float(v) for v in expected]
            else:
                codes = np.frombuffer(raw, "<i4", count=block["length"], offset=block["offset"])
                got = [None if c < 0 else block["levels"][c] for c in codes]
            assert got == expected, col
        finally:
            os.unlink(path)
    assert os.listdir(tmp_path) == []


def test_large_result_vectors_come_back_binary_and_files_are_removed(monkeypatch):
    seen = []
    original = r_bridge._unpack_result_vectors

    def spy(envelope):
        seen.append(envelope.get("binary_path"))
        return original(envelope)

    monkeypatch.setattr(r_bridge, "_unpack_result_vectors", spy)
    res = TEST_REGISTRY["independent_ttest"]["run"](df=DF, dataset_id="d", dv="y", group="grp")
    assert res.get("_engine") == "R"
    assert seen and seen[-1], "R should have returned the raw values as binary"
    assert not os.path.exists(seen[-1])
    # The group values arrived intact (they drive the box plot).
    box = next(b for b in res["blocks"] if b.get("type") == "figure")
    ys = [v for trace in box["plotly"]["data"] for v in (trace.get("y") or [])]
    expected = DF.loc[DF["grp"].notna() & DF["y"].notna(), "y"].tolist()
    assert sorted(ys) == sorted(expected)

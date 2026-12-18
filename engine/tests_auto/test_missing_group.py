"""Two-group analyses stop when a named group is not in the data analysed.

Before, a group that was renamed, recoded or filtered out was silently replaced by another
level, so the wrong groups were compared. With no group named, the first two levels are used.
"""

import numpy as np
import pandas as pd
import pytest

from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager
from group_levels import pick_two_levels

rng = np.random.default_rng(7)
N = 60
FRAME = pd.DataFrame({
    "y": np.round(rng.normal(10, 2, N), 3),
    "y2": np.round(rng.normal(5, 1, N), 3),
    "grp": ["a", "b", "c"] * (N // 3),
    "num": [1, 2, 3] * (N // 3),
    "yes": ["yes", "no", "no", "yes", "no"] * (N // 5),
    "time": np.round(rng.exponential(10, N), 2) + 0.1,
    "event": ([1, 0, 1, 1] * N)[:N],
    "site": ["s1"] * 30 + ["s2"] * 30,
})

ROLES = {"time_col": "time", "event_col": "event"}
TWO_GROUP = [t for t, e in TEST_REGISTRY.items()
             if "group1" in [lv.get("name") for lv in ((e.get("spec") or {}).get("levels") or [])]]


def _params(test_id, **groups):
    roles = [r.get("name") for r in TEST_REGISTRY[test_id]["spec"]["roles"]]
    p = {"group": "grp", **groups}
    for r in roles:
        if r == "dv":
            p["dv"] = "yes" if test_id == "two_sample_proportion" else "y"
        elif r == "variables":
            p["variables"] = ["y", "y2"]
        elif r in ROLES:
            p[r] = ROLES[r]
    if test_id in ("cucconi_test", "permutation_test"):
        p.update({"permutations": 99, "n_perm": 99, "seed": 1})
    return p


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    m = DatasetManager(data_dir=str(tmp_path_factory.mktemp("missing-group")))
    return m, m.register_dataframe(FRAME.copy(), "groups")


def _text(res):
    return " ".join(str(b.get("content") or b.get("text") or "") for b in res.get("blocks") or [])


def test_every_two_group_analysis_is_covered():
    assert len(TWO_GROUP) >= 20 and "mann_whitney" in TWO_GROUP and "independent_ttest" in TWO_GROUP


@pytest.mark.parametrize("test_id", TWO_GROUP)
def test_a_named_group_that_is_not_in_the_data_stops_the_analysis(store, test_id):
    m, d = store
    res = analyze(test_id, d, _params(test_id, group1="a", group2="zzz"), m)
    assert res.get("title") == "Error", (test_id, _text(res)[:300])
    text = _text(res)
    assert "'zzz'" in text and "'grp'" in text and "a, b, c" in text, text


@pytest.mark.parametrize("test_id", TWO_GROUP)
def test_named_groups_that_are_present_run(store, test_id):
    m, d = store
    res = analyze(test_id, d, _params(test_id, group1="c", group2="a"), m)
    assert res.get("title") != "Error", (test_id, _text(res)[:300])


def test_select_cases_that_removes_the_named_group_stops_mann_whitney(store):
    m, d = store
    m.set_state(d, "select", "grp != 'b'")
    try:
        res = analyze("mann_whitney", d, _params("mann_whitney", group1="a", group2="b"), m)
    finally:
        m.set_state(d, "select", "")
    assert res.get("title") == "Error"
    assert "'b'" in _text(res) and "a, c" in _text(res)


def test_split_file_reports_the_missing_group_for_that_split_only(store):
    m, d = store
    frame = FRAME.copy()
    frame.loc[frame["site"] == "s2", "grp"] = frame.loc[frame["site"] == "s2", "grp"].replace("b", "c")
    d2 = m.register_dataframe(frame, "split_groups")
    m.set_state(d2, "split", "site")
    res = analyze("independent_ttest", d2, _params("independent_ttest", group1="a", group2="b"), m)
    text = _text(res)
    assert "Split File: site = s1" in text.replace("**", "") or "s1" in text
    assert "is not among the levels of 'grp'" in text          # the s2 split
    tables = [b for b in res["blocks"] if b.get("type") == "table" and b.get("title") == "Group Statistics"]
    assert len(tables) == 1                                     # the s1 split still ran


def test_no_named_group_keeps_the_first_two_levels(store):
    m, d = store
    res = analyze("mann_whitney", d, {"dv": "y", "group": "grp"}, m)
    assert res.get("title") != "Error"
    stats = next(b for b in res["blocks"] if b.get("title") == "Group Statistics")
    assert [r[0] for r in stats["data"]] == ["a", "b"]


def test_numeric_levels_match_their_text():
    assert pick_two_levels([1, 2, 3], "num", "3", 1.0) == (3, 1)
    assert pick_two_levels([1.0, 2.0], "num", 2, None) == (2.0, 1.0)
    assert pick_two_levels(["a", "b"], "g", "", None) == ("a", "b")
    with pytest.raises(ValueError, match="both 'a'"):
        pick_two_levels(["a", "b"], "g", "a", "a")
    with pytest.raises(ValueError, match="Group 1 '9' is not among the levels of 'num'"):
        pick_two_levels([1, 2], "num", 9, None)


def test_power_calculator_observed_effect_stops_on_a_missing_group(tmp_path):
    from fastapi.testclient import TestClient

    from main import create_app

    app = create_app(data_dir=str(tmp_path / "api"))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        _observed(client)


def _observed(client):
    did = client.post("/api/datasets/import", files={"file": ("g.csv", FRAME.to_csv(index=False), "text/csv")})
    assert did.status_code == 200, did.text
    ds = did.json()["id"]
    r = client.post("/api/calculators/observed-effect",
                    json={"dataset_id": ds, "dv": "y", "group": "grp", "group1": "a", "group2": "zzz"})
    assert r.status_code == 400 and "'zzz'" in r.json()["detail"], r.text

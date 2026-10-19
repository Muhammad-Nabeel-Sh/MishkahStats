"""Tests for long <-> wide restructuring (tidyr) in Data Preparation."""

import pandas as pd
import pytest

import r_bridge
from datasets import DatasetManager
from tests.preparation import prep_pivot_longer, prep_pivot_wider


def _tidyr_available() -> bool:
    try:
        return "tidyr" in r_bridge.r_packages_installed()
    except Exception:
        return False


pytestmark = [
    pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime unavailable"),
    pytest.mark.skipif(not _tidyr_available(), reason="tidyr not installed"),
]


@pytest.fixture()
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path))


LONG = pd.DataFrame({"id": [1, 1, 2, 2], "name": ["a", "b", "a", "b"],
                     "value": [10.0, 20.0, 30.0, 40.0]})


def _win(manager, did):
    return manager.window(did, limit=8, offset=0)


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("prep_pivot_wider", "prep_pivot_longer"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["kind"] == "prep"
        assert TEST_REGISTRY[tid]["group"] == "Data Preparation"


def test_pivot_wider_replace(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_wider(manager, did, names_from="name", values_from="value",
                           output="replace")
    assert res["test_id"] == "prep_pivot_wider"
    w = _win(manager, did)
    assert w["columns"] == ["id", "a", "b"]  # no ID column needed
    assert sorted(w["rows"]) == [[1, 10.0, 20.0], [2, 30.0, 40.0]]


def test_pivot_longer_roundtrip(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, names_from="name", values_from="value",
                     output="replace")
    prep_pivot_longer(manager, did, cols=["a", "b"], names_to="name",
                      values_to="value", output="replace")
    w = _win(manager, did)
    assert w["columns"] == ["id", "name", "value"]
    assert sorted(w["rows"]) == [[1, "a", 10.0], [1, "b", 20.0],
                                 [2, "a", 30.0], [2, "b", 40.0]]


def test_pivot_wider_new_dataset(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, names_from="name", values_from="value",
                     output="new", new_dataset_name="wide")
    assert _win(manager, did)["columns"] == ["id", "name", "value"]  # preserved
    assert _win(manager, "wide")["columns"] == ["id", "a", "b"]


def test_pivot_wider_append_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, names_from="name", values_from="value",
                     output="append")
    cols = _win(manager, did)["columns"]
    # original columns first, then the reshaped columns pasted to the right.
    assert cols[:3] == ["id", "name", "value"]
    assert "a" in cols and "b" in cols


def test_pivot_longer_append_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, names_from="name", values_from="value",
                     output="replace")
    prep_pivot_longer(manager, did, cols=["a", "b"], names_to="name",
                      values_to="value", output="append")
    cols = _win(manager, did)["columns"]
    assert cols[:3] == ["id", "a", "b"]
    assert "name" in cols and "value" in cols


def test_pivot_wider_requires_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_wider(manager, did, names_from="", values_from="value")
    text = " ".join(b.get("content", "") for b in res["blocks"])
    assert "names from" in text.lower()


def test_pivot_longer_requires_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_longer(manager, did, cols=[], output="replace")
    text = " ".join(b.get("content", "") for b in res["blocks"])
    assert "at least one column" in text

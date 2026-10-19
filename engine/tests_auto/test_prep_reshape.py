"""Tests for long <-> wide restructuring in Data Preparation."""

import pandas as pd
import pytest

from datasets import DatasetManager
from tests.preparation import prep_pivot_longer, prep_pivot_wider


@pytest.fixture()
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path))


LONG = pd.DataFrame({"id": [1, 1, 2, 2], "name": ["a", "b", "a", "b"],
                     "value": [10.0, 20.0, 30.0, 40.0]})


def _cols(manager, did):
    return manager.window(did, limit=5, offset=0)["columns"]


def _registered():
    from analyzer import TEST_REGISTRY
    return TEST_REGISTRY


def test_registered():
    reg = _registered()
    for tid in ("prep_pivot_wider", "prep_pivot_longer"):
        assert tid in reg, tid
        assert reg[tid]["kind"] == "prep"
        assert reg[tid]["group"] == "Data Preparation"


def test_pivot_wider_replace(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_wider(manager, did, id_cols=["id"], names_from="name",
                           values_from="value", aggregate="first", output="replace")
    assert res["test_id"] == "prep_pivot_wider"
    assert _cols(manager, did) == ["id", "a", "b"]


def test_pivot_longer_roundtrip(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, id_cols=["id"], names_from="name",
                     values_from="value", output="replace")
    assert _cols(manager, did) == ["id", "a", "b"]
    prep_pivot_longer(manager, did, cols=["a", "b"], names_to="name",
                      values_to="value", output="replace")
    assert _cols(manager, did) == ["id", "name", "value"]
    # Values survive the round-trip (order may differ).
    rows = sorted(manager.window(did, limit=10, offset=0)["rows"])
    assert rows == [[1, "a", 10.0], [1, "b", 20.0], [2, "a", 30.0], [2, "b", 40.0]]


def test_pivot_wider_new_dataset(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, id_cols=["id"], names_from="name",
                     values_from="value", output="new", new_dataset_name="wide")
    assert _cols(manager, did) == ["id", "name", "value"]  # original preserved
    assert _cols(manager, "wide") == ["id", "a", "b"]


def test_pivot_wider_append_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, id_cols=["id"], names_from="name",
                     values_from="value", output="append")
    cols = _cols(manager, did)
    assert {"id", "name", "value", "a", "b"} <= set(cols)


def test_pivot_wider_append_requires_id(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_wider(manager, did, id_cols=[], names_from="name",
                           values_from="value", output="append")
    text = " ".join(b.get("content", "") for b in res["blocks"])
    assert "ID column" in text


def test_pivot_longer_requires_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_longer(manager, did, cols=[], output="replace")
    text = " ".join(b.get("content", "") for b in res["blocks"])
    assert "at least one column" in text

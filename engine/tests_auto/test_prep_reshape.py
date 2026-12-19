"""Tests for long <-> wide restructuring (tidyr) in Data Preparation.

The canonical example is the ``Tidy vs Wide`` pair:
  Long:  Values, Groups   (all C1 values, then all C2 values)
  Wide:  C1, C2           (each group's values laid out side by side)
"""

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


LONG = pd.DataFrame({"Values": [1.0, 2.0, 3.0, 10.0, 20.0, 30.0],
                     "Groups": ["C1", "C1", "C1", "C2", "C2", "C2"]})
WIDE = pd.DataFrame({"C1": [1.0, 2.0, 3.0], "C2": [10.0, 20.0, 30.0]})


def _df(manager, did):
    return manager.get_df(did)


def test_registered():
    from analyzer import TEST_REGISTRY

    for tid in ("prep_pivot_wider", "prep_pivot_longer"):
        assert tid in TEST_REGISTRY, tid
        assert TEST_REGISTRY[tid]["kind"] == "prep"
        assert TEST_REGISTRY[tid]["group"] == "Data Preparation"


def test_wider_matches_example(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_wider(manager, did, names_from="Groups", values_from="Values",
                           output="replace")
    assert res["test_id"] == "prep_pivot_wider"
    out = _df(manager, did)
    assert list(out.columns) == ["C1", "C2"]
    pd.testing.assert_frame_equal(out.reset_index(drop=True), WIDE.reset_index(drop=True),
                                  check_dtype=False)


def test_wider_pads_unequal_groups(manager):
    long = pd.DataFrame({"Values": [1.0, 2.0, 3.0, 10.0, 20.0],
                         "Groups": ["C1", "C1", "C1", "C2", "C2"]})
    did = manager.register_dataframe(long, "long")
    prep_pivot_wider(manager, did, names_from="Groups", values_from="Values",
                     output="replace")
    out = _df(manager, did)
    assert list(out.columns) == ["C1", "C2"]
    assert len(out) == 3  # longest group
    assert out["C2"].isna().sum() == 1


def test_longer_matches_example(manager):
    did = manager.register_dataframe(WIDE.copy(), "wide")
    res = prep_pivot_longer(manager, did, cols=["C1", "C2"], names_to="Groups",
                            values_to="Values", output="replace")
    assert res["test_id"] == "prep_pivot_longer"
    out = _df(manager, did)
    assert list(out.columns) == ["Values", "Groups"]
    pd.testing.assert_frame_equal(out.reset_index(drop=True), LONG.reset_index(drop=True),
                                  check_dtype=False)


def test_wider_new_dataset(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, names_from="Groups", values_from="Values",
                     output="new", new_dataset_name="wide")
    assert list(_df(manager, did).columns) == ["Values", "Groups"]  # preserved
    assert list(_df(manager, "wide").columns) == ["C1", "C2"]


def test_wider_append_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    prep_pivot_wider(manager, did, names_from="Groups", values_from="Values",
                     output="append")
    cols = list(_df(manager, did).columns)
    assert cols[:2] == ["Values", "Groups"]
    assert "C1" in cols and "C2" in cols


def test_wider_append_keeps_the_current_columns_definitions(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    manager.update_variables(did, [
        {"name": "Groups", "label": "Treatment group", "measure": "nominal",
         "value_labels": {"C1": "Control", "C2": "Drug"}},
        {"name": "Values", "label": "Score", "kind": "continuous"},
    ])
    before = manager.variable_metadata(did)
    prep_pivot_wider(manager, did, names_from="Groups", values_from="Values",
                     output="append")
    after = manager.variable_metadata(did)
    assert after["Groups"] == before["Groups"] and after["Values"] == before["Values"]


def test_wider_requires_columns(manager):
    did = manager.register_dataframe(LONG.copy(), "long")
    res = prep_pivot_wider(manager, did, names_from="", values_from="Values")
    text = " ".join(b.get("content", "") for b in res["blocks"])
    assert "names from" in text.lower()


def test_longer_requires_columns(manager):
    did = manager.register_dataframe(WIDE.copy(), "wide")
    res = prep_pivot_longer(manager, did, cols=[], output="replace")
    text = " ".join(b.get("content", "") for b in res["blocks"])
    assert "at least one column" in text

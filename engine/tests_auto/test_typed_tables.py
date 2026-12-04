"""Typed data tables (typed_tables.py): each layout becomes a long dataset and
proposes the analyses that fit it; running them gives the usual results."""

import numpy as np
import pytest

from analyzer import analyze
from datasets import DatasetManager
from typed_tables import save, to_long


@pytest.fixture()
def m(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def test_column_table_two_groups_gives_a_t_test(m):
    out = save(m, "column", "c", ["Control", "Drug"], [[4.1, 5.2], [3.8, 5.9], [4.4, None], [4.0, 6.1]])
    df = m.get_df(out["dataset"]["id"])
    assert sorted(df.group.unique()) == ["Control", "Drug"] and len(df) == 7
    ids = [a["test_id"] for a in out["analyses"]]
    assert "independent_ttest" in ids
    a = next(a for a in out["analyses"] if a["test_id"] == "independent_ttest")
    res = analyze(a["test_id"], out["dataset"]["id"], a["params"], m)
    assert res["blocks"][0]["type"] != "error"


def test_editing_replaces_the_same_dataset(m):
    first = save(m, "column", "c", ["A", "B", "C"], [[1, 2, 3], [2, 3, 4]])
    did = first["dataset"]["id"]
    second = save(m, "column", "c", ["A", "B", "C"], [[1, 2, 3], [2, 3, 9], [1, 1, 1]], dataset_id=did)
    assert second["dataset"]["id"] == did and len(m.get_df(did)) == 9
    assert "one_way_anova" in [a["test_id"] for a in second["analyses"]]


def test_grouped_cells_hold_replicates_and_xy_rows_hold_y_replicates():
    df, sug = to_long("grouped", ["", "Male", "Female"], [["Young", "1, 2, 3", "4;5"], ["Old", "6", "7, 8"]])
    assert len(df) == 8 and sug[0]["test_id"] == "two_way_anova"
    df, _ = to_long("xy", ["X", "Y1", "Y2"], [[1, 2.0, 2.2], [2, 3.9, None], [3, 6.1, 5.9]])
    assert len(df) == 5 and df.X.tolist() == [1, 1, 2, 3, 3]


def test_contingency_counts_and_survival_rows():
    df, sug = to_long("contingency", ["", "Yes", "No"], [["Drug", 15, 35], ["Placebo", 28, 22]])
    assert len(df) == 100 and sug[0]["test_id"] == "chi_square_2x2"
    with pytest.raises(ValueError):
        to_long("contingency", ["", "Yes"], [["Drug", 1.5]])
    df, sug = to_long("survival", ["Time", "Event", "Group"], [[5, 1, "A"], [8, 0, "A"], [3, 1, "B"]])
    assert df.event.tolist() == [1, 0, 1] and sug[0]["test_id"] == "kaplan_meier"
    with pytest.raises(ValueError):
        to_long("survival", ["Time", "Event"], [[5, 2]])

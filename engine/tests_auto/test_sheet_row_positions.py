"""Spreadsheet edits address rows by position. After rows are deleted (from
the sheet or by dropping missing values) the next edit must still land on the
row shown at that position, not on a gap or a neighbouring row."""

import pytest

from datasets import DatasetManager


@pytest.fixture
def manager(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    m.create_dataset("Rows", [{"name": "name", "type": "text"}, {"name": "x", "type": "continuous"}])
    m.transform("Rows", [{"op": "insert_rows", "count": 5}])
    m.update_cells("Rows", [
        {"row": i + 1, "values": {"0": n, "1": (None if n == "c" else i)}}
        for i, n in enumerate("abcde")
    ])
    return m


def names(m):
    return [r[0] for r in m.conn.execute('SELECT name FROM "Rows"').fetchall()]


def test_edit_after_deleting_a_middle_row(manager):
    manager.transform("Rows", [{"op": "delete_rows", "rowids": [1]}])  # b
    assert names(manager) == ["a", "c", "d", "e"]
    res = manager.update_cells("Rows", [{"row": 2, "values": {"0": "C"}},
                                        {"row": 4, "values": {"0": "E"}}])
    assert res["errors"] == []
    assert names(manager) == ["a", "C", "d", "E"]


def test_delete_rows_takes_positions_after_an_earlier_delete(manager):
    manager.transform("Rows", [{"op": "delete_rows", "rowids": [0]}])  # a
    manager.transform("Rows", [{"op": "delete_rows", "rowids": [0]}])  # now b
    assert names(manager) == ["c", "d", "e"]


def test_edit_after_dropping_missing_values(manager):
    manager.transform("Rows", [{"op": "drop_na", "columns": ["x"]}])  # c
    assert names(manager) == ["a", "b", "d", "e"]
    manager.update_cells("Rows", [{"row": 3, "values": {"0": "D"}}])
    assert names(manager) == ["a", "b", "D", "e"]


def test_a_table_that_already_has_gaps_is_mended(manager):
    # Saved by an older version: rows deleted in place.
    manager.conn.execute('DELETE FROM "Rows" WHERE rowid = 0')
    manager.update_cells("Rows", [{"row": 1, "values": {"0": "B"}}])
    assert names(manager) == ["B", "c", "d", "e"]


def test_insert_rows_at_a_position(manager):
    manager.transform("Rows", [{"op": "insert_rows", "count": 2, "at": 1}])
    assert names(manager) == ["a", None, None, "b", "c", "d", "e"]
    # the new rows are editable by position
    manager.update_cells("Rows", [{"row": 2, "values": {"0": "new"}}])
    assert names(manager)[:3] == ["a", "new", None]


def test_insert_rows_at_the_end_and_bad_positions(manager):
    manager.transform("Rows", [{"op": "insert_rows", "count": 1, "at": 5}])
    assert names(manager) == ["a", "b", "c", "d", "e", None]
    with pytest.raises(ValueError):
        manager.transform("Rows", [{"op": "insert_rows", "count": 1, "at": 9}])
    with pytest.raises(ValueError):
        manager.transform("Rows", [{"op": "insert_rows", "count": 1, "at": -1}])


def test_types_survive_a_positional_insert(manager):
    manager.transform("Rows", [{"op": "insert_rows", "count": 1, "at": 0}])
    types = {r[0]: r[1] for r in manager.conn.execute('DESCRIBE "Rows"').fetchall()}
    assert types == {"name": "VARCHAR", "x": "DOUBLE"}

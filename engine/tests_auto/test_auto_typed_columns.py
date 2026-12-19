"""A column added in the spreadsheet stores numbers as numbers: it is numeric until
text is typed into it, and numeric again when it holds only numbers. Setting a
text column holding only numbers to Continuous stores them as numbers."""

import pandas as pd
import pytest

from datasets import DatasetManager


@pytest.fixture
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def _ds(manager):
    return manager.register_dataframe(
        pd.DataFrame({"id": [1, 2, 3], "code": ["001", "002", "003"]}), "auto")


def _type(manager, d, col):
    return next(v for v in manager.meta(d)["variables"] if v["name"] == col)


def _values(manager, d, col):
    return [r[0] for r in manager.conn.execute(f'SELECT "{col}" FROM "{d}" ORDER BY rowid').fetchall()]


def _write(manager, d, col_idx, values):
    edits = [{"row": i + 1, "values": {col_idx: v}} for i, v in enumerate(values)]
    return manager.update_cells(d, edits)


def test_a_spreadsheet_column_holding_numbers_is_numeric(manager):
    d = _ds(manager)
    manager.transform(d, [{"op": "add_column", "name": "x", "dtype": "AUTO"}])
    assert _type(manager, d, "x")["type"] == "DOUBLE"
    _write(manager, d, 2, [5, "7", 9])  # the grid sends numbers, or text it read as text
    assert _type(manager, d, "x")["type"] == "DOUBLE"
    assert _values(manager, d, "x") == [5.0, 7.0, 9.0]
    assert _type(manager, d, "x")["measure"] == "scale"


def test_text_makes_it_text_and_numbers_only_make_it_numeric_again(manager):
    d = _ds(manager)
    manager.transform(d, [{"op": "add_column", "name": "x", "dtype": "AUTO"}])
    _write(manager, d, 2, [5, 7, 9])
    _write(manager, d, 2, ["high"])
    v = _type(manager, d, "x")
    assert v["type"] == "VARCHAR" and v["measure"] == "nominal"
    assert _values(manager, d, "x") == ["high", "7", "9"]  # whole numbers read 7, not 7.0
    _write(manager, d, 2, [11])
    assert _type(manager, d, "x")["type"] == "DOUBLE"
    assert _values(manager, d, "x") == [11.0, 7.0, 9.0]


def test_an_imported_text_column_is_not_retyped_by_an_edit(manager):
    d = _ds(manager)
    _write(manager, d, 1, ["004"])
    assert _type(manager, d, "code")["type"] == "VARCHAR"
    assert _values(manager, d, "code")[0] == "004"


def test_a_type_set_in_variable_view_stays(manager):
    d = _ds(manager)
    manager.transform(d, [{"op": "add_column", "name": "x", "dtype": "AUTO"}])
    _write(manager, d, 2, ["a", "b", "c"])
    manager.update_variables(d, [{"name": "x", "measure": "nominal"}])
    _write(manager, d, 2, [1, 2, 3])
    assert _type(manager, d, "x")["type"] == "VARCHAR"


def test_continuous_stores_a_text_column_of_numbers_as_numbers(manager):
    d = _ds(manager)
    manager.update_variables(d, [{"name": "code", "measure": "scale"}])
    assert _type(manager, d, "code")["type"] == "DOUBLE"
    assert _values(manager, d, "code") == [1.0, 2.0, 3.0]


def test_continuous_leaves_a_column_with_text_as_it_is(manager):
    d = manager.register_dataframe(pd.DataFrame({"g": ["1", "two", "3"]}), "mixed")
    manager.update_variables(d, [{"name": "g", "measure": "scale"}])
    assert _type(manager, d, "g")["type"] == "VARCHAR"
    assert _values(manager, d, "g") == ["1", "two", "3"]


def test_a_renamed_spreadsheet_column_keeps_following_its_contents(manager):
    d = _ds(manager)
    manager.transform(d, [{"op": "add_column", "name": "x", "dtype": "AUTO"}])
    manager.transform(d, [{"op": "rename_column", "column": "x", "to": "y"}])
    _write(manager, d, 2, ["text"])
    assert _type(manager, d, "y")["type"] == "VARCHAR"

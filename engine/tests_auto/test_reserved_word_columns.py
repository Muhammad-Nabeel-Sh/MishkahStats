"""Conditions that name a column called after a reserved SQL word.

``group``, ``order`` and ``end`` are reserved in DuckDB, so ``group = 'A'``
does not parse. Select Cases, Filter and Compute now quote such column names
when the condition would otherwise fail, and leave every other condition as
typed (string literals and quoted names are never touched).
"""

import pandas as pd
import pytest

from datasets import DatasetManager


@pytest.fixture()
def dm(tmp_path):
    df = pd.DataFrame({"group": ["A", "B", "A", "C", "B", "A"],
                       "order": [1, 2, 3, 4, 5, 6],
                       "score": [10.0, 12.0, 9.0, 15.0, 11.0, 8.0],
                       "note": ["group", "x", "order", "y", "z", "group = 'A'"]})
    csv = tmp_path / "d.csv"
    df.to_csv(csv, index=False)
    manager = DatasetManager(data_dir=str(tmp_path / "data"))
    return manager, manager.import_file(csv.read_bytes(), "d.csv")["id"]


def test_select_cases_quotes_reserved_column(dm):
    manager, ds = dm
    assert manager.case_mask(ds, "group = 'A'") == [True, False, True, False, False, True]
    assert manager.case_mask(ds, "group IN ('A','B') AND order > 2") == [False, False, True, False, True, True]


def test_already_quoted_and_literals_are_untouched(dm):
    manager, ds = dm
    assert manager.case_mask(ds, '"group" = \'B\'') == [False, True, False, False, True, False]
    # The word inside a string literal must not be quoted.
    assert manager.case_mask(ds, "note = 'group'") == [True, False, False, False, False, False]
    assert manager.case_mask(ds, "note = 'group = ''A'''") == [False] * 5 + [True]


def test_select_cases_through_the_analysis(dm):
    from analyzer import analyze
    manager, ds = dm
    res = analyze("prep_select_cases", ds, {"expr": "group = 'A'"}, manager)
    assert res["blocks"][0]["type"] == "success", res["blocks"][0]
    assert "3 of 6" in res["blocks"][0]["content"]


def test_filter_and_compute_quote_reserved_columns(dm):
    manager, ds = dm
    manager.transform(ds, [{"op": "compute", "column": "g2", "expr": "group || '-' || CAST(order AS VARCHAR)"}])
    manager.transform(ds, [{"op": "filter", "expr": "group <> 'C'"}])
    df = manager.get_df(ds)
    assert list(df["g2"]) == ["A-1", "B-2", "A-3", "B-5", "A-6"]


def test_real_syntax_errors_still_fail(dm):
    manager, ds = dm
    with pytest.raises(ValueError):
        manager.case_mask(ds, "score >")

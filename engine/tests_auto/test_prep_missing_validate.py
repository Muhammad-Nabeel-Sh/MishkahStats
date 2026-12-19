"""Define Missing Values and Validate Data (Data preparation)."""

import io

import numpy as np
import pandas as pd
import pyreadstat
import pytest

from analyzer import analyze
from datasets import DatasetManager


@pytest.fixture()
def engine(tmp_path):
    df = pd.DataFrame({"id": [1, 2, 2, 4, 5], "age": [34, 99, 150, 41, -9], "sex": ["F", "M", "X", "F", "M"]})
    csv = tmp_path / "d.csv"
    df.to_csv(csv, index=False)
    m = DatasetManager(data_dir=str(tmp_path / "data"))
    return m, m.import_file(csv.read_bytes(), "d.csv")["id"]


def test_define_missing_blanks_codes_and_keeps_the_definition(engine, tmp_path):
    m, ds = engine
    res = analyze("prep_define_missing", ds, {"columns": ["age"], "codes": "99, -9"}, m)
    assert res.get("title") != "Error", res
    df = m.get_df(ds)
    assert df.age.isna().sum() == 2 and df.age.dropna().tolist() == [34, 150, 41]
    assert m.user_missing(ds)["age"] == [{"lo": 99.0, "hi": 99.0}, {"lo": -9.0, "hi": -9.0}]
    raw, _ = m.export_dataset(ds, "sav")
    path = tmp_path / "out.sav"
    path.write_bytes(raw)
    _, meta = pyreadstat.read_sav(str(path), user_missing=True)
    assert sorted(r["lo"] for r in meta.missing_ranges["age"]) == [-9.0, 99.0]


def test_validate_data_reports_duplicates_and_rule_violations(engine):
    m, ds = engine
    res = analyze("prep_validate_data", ds, {"ids": ["id"], "rules": "age: 0-120; sex: F, M"}, m)
    rows = {r[0]: r[1:] for r in next(b for b in res["blocks"] if b.get("title") == "Validation")["data"]}
    assert rows["Duplicate identifiers (id)"][0] == 1
    age = next(k for k in rows if k.startswith("age"))
    assert rows[age][0] == 2 and rows[age][1] == "3, 5"
    sex = next(k for k in rows if k.startswith("sex"))
    assert rows[sex][0] == 1 and rows[sex][1] == "3"
    assert m.get_df(ds).shape == (5, 3)  # nothing changed


def test_join_reports_key_diagnostics(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "data2"))
    left = pd.DataFrame({"id": [1, 2, 2, 3], "x": [1, 2, 3, 4]})
    right = pd.DataFrame({"id": [2, 2, 4], "y": [7, 8, 9]})
    ids = []
    for name, df in (("l.csv", left), ("r.csv", right)):
        p = tmp_path / name
        df.to_csv(p, index=False)
        ids.append(m.import_file(p.read_bytes(), name)["id"])
    res = analyze("prep_merge", ids[0], {"right": ids[1], "how": "join", "left_on": "id", "right_on": "id"}, m)
    rows = {r[0]: r[1] for r in next(b for b in res["blocks"] if b.get("title") == "Key diagnostics")["data"]}
    assert rows["Relationship"] == "many-to-many"
    assert any("multiplied" in str(b.get("content")) for b in res["blocks"])
    unmatched = [v for k, v in rows.items() if "no match" in k]
    assert unmatched == ["2", "1"]  # left ids 1 and 3; right id 4


def _labelled(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path / "defs"))
    ds = m.register_dataframe(pd.DataFrame({"age": [34, 99, 41, 99], "sex": [1, 2, 1, 2]}), "people")
    m.update_variables(ds, [
        {"name": "sex", "label": "Sex of person", "measure": "nominal",
         "value_labels": {"1": "Male", "2": "Female"}},
        {"name": "age", "label": "Age in years", "kind": "discrete"},
    ])
    return m, ds


def _defs(m, ds):
    return {k: dict(v) for k, v in m.variable_metadata(ds).items()}


def test_define_missing_keeps_every_variables_definitions(tmp_path):
    m, ds = _labelled(tmp_path)
    before = _defs(m, ds)
    res = analyze("prep_define_missing", ds, {"columns": ["age"], "codes": "99"}, m)
    assert res.get("title") != "Error", res
    assert m.get_df(ds).age.isna().sum() == 2
    assert _defs(m, ds) == before
    assert before["sex"] == {"label": "Sex of person", "measure": "nominal", "kind": None,
                             "value_labels": {"1": "Male", "2": "Female"}}
    assert m.user_missing(ds) == {"age": [{"lo": 99.0, "hi": 99.0}]}


def test_spreadsheet_replace_keeps_the_definitions_of_columns_it_keeps(tmp_path):
    m, ds = _labelled(tmp_path)
    before = _defs(m, ds)
    m.replace_dataset(ds, ["age", "sex", "new"], [[30, 1, "a"], [40, 2, "b"]])
    after = _defs(m, ds)
    assert after["age"] == before["age"] and after["sex"] == before["sex"]
    assert after["new"]["label"] == "new" and after["new"]["value_labels"] is None


def test_spreadsheet_replace_keeps_type_bound_definitions_only_for_the_same_kind_of_values(tmp_path):
    m, ds = _labelled(tmp_path)
    before = _defs(m, ds)
    m.replace_dataset(ds, ["age", "sex"], [[30.5, "x"], [40.25, "y"]])   # age stays numeric, sex becomes text
    after = _defs(m, ds)
    assert after["age"] == before["age"]
    assert after["sex"]["label"] == "Sex of person"
    assert after["sex"]["value_labels"] is None and after["sex"]["kind"] is None
    assert after["sex"]["measure"] == "nominal"                       # seeded for text, not carried


def test_colon_range_is_a_range_not_a_text_code(engine):
    """'90:99' used to be stored silently as the text code "90:99"."""
    m, ds = engine
    res = analyze("prep_define_missing", ds, {"columns": ["age"], "codes": "90:99, -9"}, m)
    assert res.get("title") != "Error", res
    assert m.user_missing(ds)["age"] == [{"lo": 90.0, "hi": 99.0}, {"lo": -9.0, "hi": -9.0}]
    assert m.get_df(ds).age.dropna().tolist() == [34, 150, 41]


def test_text_code_on_a_numeric_variable_is_refused(engine):
    m, ds = engine
    res = analyze("prep_define_missing", ds, {"columns": ["age"], "codes": "90..99"}, m)
    assert res["blocks"][0]["type"] == "error"
    assert "not a number" in res["blocks"][0]["content"]
    assert "age" not in m.user_missing(ds)

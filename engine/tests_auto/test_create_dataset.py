"""Creating an empty, typed dataset from a variable list (enter data by hand)."""

import pytest
from fastapi.testclient import TestClient

from datasets import DatasetManager
from main import create_app


def _cats(*pairs):
    return [{"code": c, "label": l} for c, l in pairs]


STUDY = [
    {"name": "patient_id", "type": "id"},
    {"name": "age", "label": "Age (years)", "type": "continuous"},
    {"name": "group", "type": "nominal", "categories": _cats((1, "Drug"), (2, "Placebo"))},
    {"name": "pain", "type": "ordinal", "categories": _cats((1, "Mild"), (2, "Moderate"), (3, "Severe"))},
    {"name": "smoker", "type": "binary", "categories": _cats((0, "No"), (1, "Yes"))},
    {"name": "visit", "type": "date"},
    {"name": "visits", "type": "discrete"},
    {"name": "notes", "type": "text"},
]


@pytest.fixture
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


@pytest.fixture
def client(tmp_path):
    app = create_app(data_dir=str(tmp_path / "api_data"))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def test_types_and_measures(manager):
    m = manager.create_dataset("My study", STUDY)
    v = {x["name"]: x for x in m["variables"]}
    assert [x["name"] for x in m["variables"]] == [s["name"] for s in STUDY]  # order kept
    assert (v["group"]["type"], v["group"]["measure"]) == ("BIGINT", "nominal")
    assert (v["pain"]["type"], v["pain"]["measure"]) == ("BIGINT", "ordinal")
    assert (v["visits"]["type"], v["visits"]["measure"]) == ("BIGINT", "scale")
    assert (v["age"]["type"], v["age"]["measure"]) == ("DOUBLE", "scale")
    assert (v["smoker"]["type"], v["smoker"]["measure"]) == ("BIGINT", "nominal")
    assert v["visit"]["type"] == "DATE" and v["visit"]["measure"] == "ordinal"
    assert (v["notes"]["type"], v["notes"]["measure"]) == ("VARCHAR", "nominal")
    assert (v["patient_id"]["type"], v["patient_id"]["measure"]) == ("VARCHAR", "nominal")
    assert v["age"]["label"] == "Age (years)" and v["notes"]["label"] == "notes"

def test_value_labels_keep_order(manager):
    v = {x["name"]: x for x in manager.create_dataset("s", STUDY)["variables"]}
    assert list(v["pain"]["value_labels"].items()) == [("1","Mild"),("2","Moderate"),("3","Severe")]
    assert v["smoker"]["value_labels"] == {"0": "No", "1": "Yes"}
    assert v["age"]["value_labels"] is None

def test_zero_rows_and_listed(manager):
    m = manager.create_dataset("My study", STUDY)
    assert m["n"] == 0 and m["id"] == "My_study" and m["label"] == "My study"
    entry = next(d for d in manager.list_datasets() if d["id"] == m["id"])
    assert entry["n"] == 0 and entry["hand_made"] is True and entry["source"] == "imported"
    assert all(d["hand_made"] is False for d in manager.list_datasets() if d["id"] != m["id"])

def test_create_log_and_snapshot(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    ops = manager.conn.execute("SELECT op, syntax FROM dataset_ops WHERE dataset_id = ?", [ds]).fetchall()
    assert ops == [("create", f"* Created dataset {ds} by hand (8 variables)")]
    one = manager.create_dataset("t", [{"name": "x", "type": "continuous"}])["id"]
    assert manager.conn.execute("SELECT syntax FROM dataset_ops WHERE dataset_id = ?", [one]).fetchone()[0].endswith("(1 variable)")
    assert manager.conn.execute(f'SELECT COUNT(*) FROM "__orig_{ds}"').fetchone()[0] == 0

def test_name_clash_gets_free_id(manager):
    a = manager.create_dataset("My study", STUDY)["id"]
    b = manager.create_dataset("my study", STUDY)["id"]
    c = manager.create_dataset("2025 trial", STUDY)["id"]
    assert (a, b, c) == ("My_study", "my_study_2", "ds_2025_trial")

def test_typing_into_the_empty_table(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.transform(ds, [{"op": "insert_rows", "count": 1}])
    res = manager.update_cells(ds, [{"row": 1, "values": {"2": "2", "5": "2025-03-01", "1": "41.5", "0": "P001"}}])
    assert not res.get("errors")
    df = manager.get_df(ds)
    assert len(df) == 1 and df["group"].iloc[0] == 2 and str(df["visit"].iloc[0])[:10] == "2025-03-01"

def test_date_serial_from_the_grid(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.transform(ds, [{"op": "insert_rows", "count": 1}])
    res = manager.update_cells(ds, [{"row": 1, "values": {"5": 45797}}])
    assert not res.get("errors")
    assert str(manager.get_df(ds)["visit"].iloc[0])[:10] == "2025-05-20"

def test_coerce_cell_serials():
    from datetime import date, datetime
    assert DatasetManager._coerce_cell(45797, "DATE") == date(2025, 5, 20)
    assert DatasetManager._coerce_cell(45797.5, "TIMESTAMP") == datetime(2025, 5, 20, 12, 0)
    assert DatasetManager._coerce_cell(45797.5, "TIMESTAMP WITH TIME ZONE") == datetime(2025, 5, 20, 12, 0)
    assert DatasetManager._coerce_cell("2025-05-20", "DATE") == "2025-05-20"
    assert DatasetManager._coerce_cell(True, "DATE") is True

def test_reset_restores_creation_metadata(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.update_variables(ds, [{"name": "group", "measure": "scale"}])
    manager.transform(ds, [{"op": "insert_rows", "count": 2}])
    m = manager.reset(ds)
    g = next(x for x in m["variables"] if x["name"] == "group")
    assert m["n"] == 0 and g["measure"] == "nominal" and g["value_labels"] == {"1": "Drug", "2": "Placebo"}

RENAME_VISIT = [{"op": "rename_column", "column": "visit", "to": "visit_date"}]

def test_reset_after_rename_allows_the_same_rename_again(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.transform(ds, RENAME_VISIT)
    manager.reset(ds)
    manager.transform(ds, RENAME_VISIT)
    cols = manager._column_set(ds)
    assert "visit_date" in cols and "visit" not in cols

def test_reset_removes_stale_variable_rows(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.transform(ds, RENAME_VISIT)
    manager.reset(ds)
    names = [r[0] for r in manager.conn.execute("SELECT name FROM dataset_vars WHERE dataset_id = ?", [ds]).fetchall()]
    assert sorted(names) == sorted(manager._column_set(ds))

def test_delete_forgets_label(manager):
    ds = manager.create_dataset("My study", STUDY)["id"]
    manager.delete_dataset(ds)
    assert manager.conn.execute("SELECT COUNT(*) FROM dataset_state WHERE dataset_id = ?", [ds]).fetchone()[0] == 0

@pytest.mark.parametrize("name,variables,message", [
    ("", [{"name": "x", "type": "continuous"}], "dataset name"),
    ("s", [], "at least one variable"),
    ("s", [{"name": "1x", "type": "continuous"}], "letters, digits and _"),
    ("s", [{"name": "a b", "type": "continuous"}], "letters, digits and _"),
    ("s", [{"name": "Age", "type": "continuous"}, {"name": "age", "type": "discrete"}], "more than once"),
    ("s", [{"name": "x", "type": "number"}], "unknown type"),
    ("s", [{"name": "g", "type": "nominal", "categories": [{"code": 1, "label": "A"}]}], "at least two categories"),
    ("s", [{"name": "g", "type": "binary", "categories": [{"code": 0, "label": "No"}]}], "exactly two categories"),
    ("s", [{"name": "g", "type": "nominal", "categories": [{"code": 1, "label": "A"}, {"code": 1, "label": "B"}]}], "used more than once"),
    ("s", [{"name": "g", "type": "nominal", "categories": [{"code": 1, "label": "A"}, {"code": 2, "label": " "}]}], "label"),
    ("s", [{"name": "p", "type": "ordinal", "categories": [{"code": 2, "label": "A"}, {"code": 1, "label": "B"}]}], "increase"),
])
def test_bad_input_is_rejected(manager, name, variables, message):
    with pytest.raises(ValueError, match=message):
        manager.create_dataset(name, variables)
    assert not any(d.get("hand_made") for d in manager.list_datasets())  # nothing half-made

def test_endpoint(client):
    r = client.post("/api/datasets/create", json={"name": "Api study", "variables": STUDY})
    assert r.status_code == 200 and r.json()["n"] == 0
    bad = client.post("/api/datasets/create", json={"name": "x", "variables": []})
    assert bad.status_code == 400 and "at least one variable" in bad.json()["detail"]


def _var_meta(manager, ds):
    return {v["name"]: (v["label"], v["measure"], v["value_labels"])
            for v in manager.meta(ds)["variables"]}

def test_undo_keeps_labels_and_measures(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    manager.transform(ds, [{"op": "insert_rows", "count": 1}])
    before = _var_meta(manager, ds)
    manager.mark(ds)
    manager.update_cells(ds, [{"row": 1, "values": {"1": "41.5"}}])
    manager.undo(ds)
    assert _var_meta(manager, ds) == before
    manager.redo(ds)
    assert _var_meta(manager, ds) == before
    assert before["pain"] == ("pain", "ordinal", {"1": "Mild", "2": "Moderate", "3": "Severe"})
    assert before["age"][:2] == ("Age (years)", "scale")

def test_add_column_keeps_labels_and_measures(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    before = _var_meta(manager, ds)
    manager.transform(ds, [{"op": "add_column", "name": "extra"}])
    after = _var_meta(manager, ds)
    assert "extra" in after
    del after["extra"]
    assert after == before
    manager.add_column(ds, "extra2")
    after = _var_meta(manager, ds)
    assert {k: v for k, v in after.items() if not k.startswith("extra")} == before

def test_reset_restores_original_value_labels(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    before = _var_meta(manager, ds)
    manager.update_variables(ds, [
        {"name": "visits", "value_labels": {"1": "one"}},
        {"name": "age", "label": "Changed", "measure": "ordinal"},
        {"name": "group", "value_labels": {"1": "X"}},
    ])
    manager.reset(ds)
    assert _var_meta(manager, ds) == before

def test_rename_undo_rename_again(manager):
    ds = manager.create_dataset("s", [{"name": "g", "type": "nominal", "categories": _cats((1, "A"), (2, "B"))}])["id"]
    rename = [{"op": "rename_column", "column": "g", "to": "grp"}]
    manager.mark(ds)
    manager.transform(ds, rename)
    manager.undo(ds)
    manager.transform(ds, rename)
    cols = manager._column_set(ds)
    assert "grp" in cols and "g" not in cols
    names = [r[0] for r in manager.conn.execute("SELECT name FROM dataset_vars WHERE dataset_id = ?", [ds]).fetchall()]
    assert sorted(names) == sorted(cols)

def test_update_on_missing_row_reports_an_error(manager):
    ds = manager.create_dataset("s", STUDY)["id"]
    res = manager.update_cells(ds, [{"row": 1, "values": {"1": "41.5"}}])
    assert res["updated"] == 0
    assert len(res["errors"]) == 1 and res["errors"][0]["column"] == "age"

def test_rowid_is_a_reserved_name(manager):
    with pytest.raises(ValueError, match="rowid is reserved"):
        manager.create_dataset("s", [{"name": "RowID", "type": "continuous"}])

def test_delete_forgets_all_state(manager):
    ds = manager.create_dataset("u", STUDY)["id"]
    for key in ("weight", "filter", "split"):
        manager.conn.execute("INSERT INTO dataset_state (dataset_id, key, value) VALUES (?, ?, 'x')", [ds, key])
    manager.delete_dataset(ds)
    again = manager.create_dataset("u", STUDY)["id"]
    assert again == ds
    keys = {r[0] for r in manager.conn.execute("SELECT key FROM dataset_state WHERE dataset_id = ?", [ds]).fetchall()}
    assert keys == {"label", "original_vars"}

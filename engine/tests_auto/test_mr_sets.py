"""Multiple-response sets: storage, rename/delete, projects, copies and .sav import."""

import struct

import pandas as pd
import pyreadstat
import pytest
from fastapi.testclient import TestClient

import mr_sets
from datasets import DatasetManager
from main import create_app


@pytest.fixture
def manager(tmp_path):
    return DatasetManager(data_dir=str(tmp_path / "data"))


def _ds(manager, name="survey"):
    df = pd.DataFrame({"a": [1, 0, 1], "b": [0, 0, 1], "c": [1, 1, 0], "t": ["x", "y", "x"]})
    return manager.register_dataframe(df, name)


def _set(**kw):
    base = {"name": "media", "label": "Media", "type": "dichotomy",
            "variables": ["a", "b", "c"], "counted_value": 1}
    return {**base, **kw}


def test_save_and_load_roundtrip(manager):
    d = _ds(manager)
    out = mr_sets.save(manager, d, [_set(), _set(name="cat", type="category", counted_value=None,
                                                variables=["a", "b"])])
    assert mr_sets.load(manager, d) == out
    assert out[0]["counted_value"] == 1 and out[1]["counted_value"] is None
    assert mr_sets.load(manager, "mtcars") == []


def test_counted_value_follows_the_column_type(manager):
    d = _ds(manager)
    # typed as text in a form, but the columns are numeric: stored as the number the data holds
    assert mr_sets.save(manager, d, [_set(counted_value="1")])[0]["counted_value"] == 1
    assert mr_sets.save(manager, d, [_set(counted_value="1.5")])[0]["counted_value"] == 1.5
    with pytest.raises(ValueError, match="not a number"):
        mr_sets.save(manager, d, [_set(counted_value="yes")])
    m2 = manager.register_dataframe(pd.DataFrame({"p": ["y", "n"], "q": ["n", "y"]}), "txt")
    s = mr_sets.save(manager, m2, [_set(variables=["p", "q"], counted_value=1)])
    assert s[0]["counted_value"] == "1"


@pytest.mark.parametrize("bad, msg", [
    (_set(variables=["a", "zzz"]), "zzz"),
    (_set(variables=["a"]), "at least 2"),
    (_set(type="other"), "type"),
    (_set(counted_value=None), "counted value"),
    (_set(variables=["a", "A"]), "twice"),
])
def test_save_rejects(manager, bad, msg):
    d = _ds(manager)
    with pytest.raises(ValueError, match=msg):
        mr_sets.save(manager, d, [bad])


def test_save_rejects_missing_variable(manager):
    d = _ds(manager)
    with pytest.raises(ValueError) as e:
        mr_sets.save(manager, d, [_set(variables=["a", "nope"])])
    assert "nope" in str(e.value)


def test_save_rejects_duplicate_names(manager):
    d = _ds(manager)
    with pytest.raises(ValueError, match="twice"):
        mr_sets.save(manager, d, [_set(), _set(name="MEDIA")])


def test_rename_updates_set(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    manager.transform(d, [{"op": "rename_column", "column": "b", "to": "bb"}])
    assert mr_sets.load(manager, d)[0]["variables"] == ["a", "bb", "c"]
    manager.transform(d, [{"op": "rename", "mapping": {"a": "aa"}}])
    assert mr_sets.load(manager, d)[0]["variables"] == ["aa", "bb", "c"]


def test_delete_drops_variable_then_set(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    manager.transform(d, [{"op": "drop_columns", "columns": ["c"]}])
    assert mr_sets.load(manager, d)[0]["variables"] == ["a", "b"]
    manager.transform(d, [{"op": "drop_columns", "columns": ["b"]}])
    assert mr_sets.load(manager, d) == []


def test_whole_table_changes_never_show_a_stale_set(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    # SQL that drops a column: load returns only what still exists, stored definition kept
    manager.mark(d)
    manager.transform(d, [{"op": "sql", "sql": 'SELECT a, b, t FROM {src}'}])
    assert mr_sets.load(manager, d)[0]["variables"] == ["a", "b"]
    manager.undo(d)  # the column is back, and so is the set
    assert mr_sets.load(manager, d)[0]["variables"] == ["a", "b", "c"]
    manager.mark(d)
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, t FROM {src}"}])
    assert mr_sets.load(manager, d) == []  # under 2 variables left
    # spreadsheet replacement with a renamed header
    manager.replace_dataset(d, ["a", "zz"], [[1, 2]])
    assert mr_sets.load(manager, d) == []


def test_clone_keeps_sets(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    c = manager.clone_dataset(d, "copy")
    assert mr_sets.load(manager, c) == mr_sets.load(manager, d)


def test_delete_dataset_clears_sets(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    manager.delete_dataset(d)
    d2 = _ds(manager)
    assert mr_sets.load(manager, d2) == []


def test_project_roundtrip_keeps_sets(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "src")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _ds(m, "trial")
        r = c.put(f"/api/datasets/{d}/mr_sets", json={"sets": [_set()]})
        assert r.status_code == 200, r.text
        entry = {"id": "e1", "ts": 1, "title": "T", "datasetId": d, "testId": "one_sample_ttest",
                 "params": {}, "result": {"test_id": "one_sample_ttest", "title": "t", "dataset_id": d,
                                          "blocks": [{"type": "text", "content": "r"}]}}
        assert c.put("/api/output/e1", json={"entry": entry}).status_code == 200
        raw = c.get("/api/project/export").content
    with TestClient(create_app(data_dir=str(tmp_path / "dst")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        _ds(m, "trial")  # same id taken: the project dataset gets a new id
        r = c.post("/api/project/import", files={"file": ("p.mishkah", raw, "application/zip")})
        body = r.json()
        new_id = body["datasets"]["trial"]
        assert new_id != "trial"
        got = c.get(f"/api/datasets/{new_id}/mr_sets").json()["sets"]
        assert got == [_set()]
        assert c.get("/api/datasets/trial/mr_sets").json()["sets"] == []


def test_endpoint_errors_are_400_and_name_the_variable(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        d = _ds(c.app.state.datasets)
        r = c.put(f"/api/datasets/{d}/mr_sets", json={"sets": [_set(variables=["a", "ghost"])]})
        assert r.status_code == 400 and "ghost" in r.text


def _sav_with_sets(path, extension: bytes):
    df = pd.DataFrame({"a": [1, 0, 1], "b": [0, 0, 1], "c": [1, 1, 0], "d": [2, 1, 2]})
    pyreadstat.write_sav(df, str(path))
    raw = bytearray(path.read_bytes())
    rec = struct.pack("<iiii", 7, 7, 1, len(extension)) + extension
    i = raw.rfind(struct.pack("<ii", 999, 0))
    path.write_bytes(bytes(raw[:i]) + rec + bytes(raw[i:]))


def test_sav_import_reads_sets(manager, tmp_path):
    p = tmp_path / "mr.sav"
    _sav_with_sets(p, b"$media=D1 1 5 Media a b\n$cat=C 3 Cat c d\n")
    meta = manager.import_file(p.read_bytes(), "mr.sav")
    got = {s["name"]: s for s in mr_sets.load(manager, meta["id"])}
    assert got["media"]["type"] == "dichotomy" and got["media"]["variables"] == ["a", "b"]
    assert got["media"]["counted_value"] == 1 and got["media"]["label"] == "Media"
    assert got["cat"]["type"] == "category" and got["cat"]["variables"] == ["c", "d"]
    assert "import_notes" not in meta


def test_sav_set_with_a_missing_variable_is_reported(manager, tmp_path):
    p = tmp_path / "mr2.sav"
    _sav_with_sets(p, b"$media=D1 1 5 Media a b zz\n$lone=C 3 Lone c zz\n")
    meta = manager.import_file(p.read_bytes(), "mr2.sav")
    sets = mr_sets.load(manager, meta["id"])
    assert [s["name"] for s in sets] == ["media"] and sets[0]["variables"] == ["a", "b"]
    notes = " ".join(meta["import_notes"])
    assert "zz" in notes and "lone" in notes


def test_from_sav_pure():
    sets, notes = mr_sets.from_sav(
        {"m": {"type": "D", "counted_value": 1, "label": "M", "variable_list": ["A", "b"]},
         "x": {"type": "Q", "variable_list": ["a", "b"]}}, ["a", "b"])
    assert sets[0]["variables"] == ["a", "b"] and len(sets) == 1
    assert len(notes) == 1 and "x" in notes[0]


def test_sav_without_sets_imports_cleanly(manager, tmp_path):
    p = tmp_path / "plain.sav"
    pyreadstat.write_sav(pd.DataFrame({"a": [1, 2], "b": [3, 4]}), str(p))
    meta = manager.import_file(p.read_bytes(), "plain.sav")
    assert mr_sets.load(manager, meta["id"]) == [] and "import_notes" not in meta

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
    assert s[0]["counted_value"] == 1          # a number stays a number; `chosen` reads the text columns
    typed = mr_sets.save(manager, m2, [_set(variables=["p", "q"], counted_value="y")])
    assert typed[0]["counted_value"] == "y"    # text typed for text columns is stored as typed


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


# ---------------------------------------------------------------- fix round 1

def _two_sets(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set(), _set(name="pair", variables=["a", "b"])])
    return d


def _vars(manager, d):
    return {s["name"]: s["variables"] for s in mr_sets.load(manager, d)}


def test_drop_then_undo_restores_both_sets(manager):
    d = _two_sets(manager)
    manager.mark(d)
    manager.transform(d, [{"op": "drop_columns", "columns": ["b"]}])
    assert _vars(manager, d) == {"media": ["a", "c"]}
    manager.undo(d)
    assert _vars(manager, d) == {"media": ["a", "b", "c"], "pair": ["a", "b"]}
    manager.redo(d)
    assert _vars(manager, d) == {"media": ["a", "c"]}


def test_rename_undo_redo(manager):
    d = _two_sets(manager)
    manager.mark(d)
    manager.transform(d, [{"op": "rename_column", "column": "b", "to": "bb"}])
    assert _vars(manager, d)["pair"] == ["a", "bb"]
    manager.undo(d)
    assert _vars(manager, d) == {"media": ["a", "b", "c"], "pair": ["a", "b"]}
    manager.redo(d)
    assert _vars(manager, d) == {"media": ["a", "bb", "c"], "pair": ["a", "bb"]}


def test_drop_then_rollback_restores_sets(manager):
    d = _two_sets(manager)
    manager.checkpoint(d)
    manager.transform(d, [{"op": "drop_columns", "columns": ["b"]}])
    manager.rollback(d)
    assert _vars(manager, d) == {"media": ["a", "b", "c"], "pair": ["a", "b"]}


def test_undoing_an_edit_keeps_a_set_defined_after_the_snapshot(manager):
    d = _ds(manager)
    manager.mark(d)
    mr_sets.save(manager, d, [_set()])
    manager.undo(d)
    assert _vars(manager, d) == {"media": ["a", "b", "c"]}


def test_snapshots_are_cleaned_up(manager):
    d = _two_sets(manager)
    for _ in range(12):
        manager.mark(d)
    manager.checkpoint(d)
    manager.discard_last_checkpoint(d)
    assert set(manager._mr_snaps[d]) == set(manager._undo[d])
    manager.delete_dataset(d)
    assert d not in manager._mr_snaps


def test_saving_the_visible_list_keeps_what_is_hidden(manager):
    d = _two_sets(manager)
    manager.mark(d)
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, c, t FROM {src}"}])
    visible = mr_sets.load(manager, d)
    assert [s["name"] for s in visible] == ["media"]
    mr_sets.save(manager, d, visible)
    manager.undo(d)
    assert _vars(manager, d) == {"media": ["a", "b", "c"], "pair": ["a", "b"]}


def test_removing_a_visible_set_removes_it_but_not_the_hidden_one(manager):
    d = _two_sets(manager)
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, c, t FROM {src}"}])
    mr_sets.save(manager, d, [])
    assert [s["name"] for s in mr_sets._stored(manager, d)] == ["pair"]


def test_a_new_set_with_a_hidden_sets_name_replaces_it(manager):
    d = _two_sets(manager)
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, c, t FROM {src}"}])
    mr_sets.save(manager, d, [_set(name="pair", variables=["a", "c"])])
    stored = {s["name"]: s["variables"] for s in mr_sets._stored(manager, d)}
    assert stored["pair"] == ["a", "c"]


def test_member_order_is_kept_when_the_visible_set_is_unchanged(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, c, t FROM {src}"}])
    mr_sets.save(manager, d, mr_sets.load(manager, d))
    assert mr_sets._stored(manager, d)[0]["variables"] == ["a", "b", "c"]


def test_a_duplicate_member_cannot_appear(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, c, t FROM {src}"}])
    manager.transform(d, [{"op": "rename_column", "column": "c", "to": "b"}])
    assert mr_sets._stored(manager, d)[0]["variables"] == ["a", "b"]
    assert _vars(manager, d) == {"media": ["a", "b"]}


def test_load_drops_a_repeated_member(manager):
    d = _ds(manager)
    mr_sets._write(manager, d, [_set(variables=["a", "b", "B", "c"])])
    assert _vars(manager, d) == {"media": ["a", "b", "c"]}


def test_counted_value_follows_a_type_change(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set(variables=["a", "b"])])
    manager.transform(d, [{"op": "sql", "sql":
                           "SELECT CAST(a AS VARCHAR) AS a, CAST(b AS VARCHAR) AS b, c, t FROM {src}"}])
    assert mr_sets.load(manager, d)[0]["counted_value"] == 1   # load does not rewrite it


def test_counted_value_that_no_longer_fits_is_reported_not_silent(manager):
    d = manager.register_dataframe(pd.DataFrame({"p": ["Yes", "No"], "q": ["No", "Yes"]}), "yn")
    mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value="Yes")])
    manager.transform(d, [{"op": "sql", "sql":
                           "SELECT CASE WHEN p = 'Yes' THEN 1 ELSE 0 END AS p, "
                           "CASE WHEN q = 'Yes' THEN 1 ELSE 0 END AS q FROM {src}"}])
    assert mr_sets.load(manager, d) == []          # analyses cannot use it
    shown = mr_sets.load_with_problems(manager, d)
    assert shown[0]["name"] == "media" and "Yes" in shown[0]["problem"]


def test_endpoint_reports_the_problem(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = m.register_dataframe(pd.DataFrame({"p": ["Yes", "No"], "q": ["No", "Yes"]}), "yn")
        mr_sets.save(m, d, [_set(variables=["p", "q"], counted_value="Yes")])
        m.transform(d, [{"op": "sql", "sql": "SELECT CASE WHEN p = 'Yes' THEN 1 ELSE 0 END AS p, "
                         "CASE WHEN q = 'Yes' THEN 1 ELSE 0 END AS q FROM {src}"}])
        got = c.get(f"/api/datasets/{d}/mr_sets").json()["sets"]
        assert got[0]["name"] == "media" and "problem" in got[0]


@pytest.mark.parametrize("text", ["Infinity", "nan", "-inf"])
def test_non_finite_counted_value_is_a_message(manager, text):
    d = _ds(manager)
    with pytest.raises(ValueError, match="finite"):
        mr_sets.save(manager, d, [_set(counted_value=text)])


def test_boolean_columns_store_a_boolean(manager):
    d = manager.register_dataframe(pd.DataFrame({"p": [True, False], "q": [False, True]}), "bools")
    for given in ("true", "True", 1, "1", True):
        assert mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value=given)])[0]["counted_value"] is True
    for given in ("false", 0, "0", False):
        assert mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value=given)])[0]["counted_value"] is False
    with pytest.raises(ValueError, match="true or false"):
        mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value="yes")])


def test_decimal_columns_count_as_numeric(manager):
    from datasets import is_numeric_type
    assert is_numeric_type("DECIMAL(10,2)") and is_numeric_type("BIGINT") and not is_numeric_type("VARCHAR")
    d = _ds(manager)
    manager.transform(d, [{"op": "sql", "sql":
                           "SELECT CAST(a AS DECIMAL(10,2)) AS a, CAST(b AS DECIMAL(10,2)) AS b, c, t FROM {src}"}])
    assert mr_sets.save(manager, d, [_set(variables=["a", "b"], counted_value="1")])[0]["counted_value"] == 1


def test_resaving_leaves_a_text_code_and_a_number_identical(manager):
    d = manager.register_dataframe(pd.DataFrame({"p": ["01", "00"], "q": ["00", "01"]}), "codes")
    first = mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value="01")])
    assert first[0]["counted_value"] == "01"
    assert mr_sets.save(manager, d, mr_sets.load(manager, d)) == first
    n = _ds(manager, "nums")
    one = mr_sets.save(manager, n, [_set(counted_value="1")])
    assert one[0]["counted_value"] == 1
    assert mr_sets.save(manager, n, mr_sets.load(manager, n)) == one


def _text_sav(path, extension: bytes, subtype=7):
    df = pd.DataFrame({"a": ["Yes", "No"], "b": ["No", "Yes"], "c": ["01", "00"], "d": ["00", "01"]})
    pyreadstat.write_sav(df, str(path))
    raw = path.read_bytes()
    rec = struct.pack("<iiii", 7, subtype, 1, len(extension)) + extension
    i = raw.rfind(struct.pack("<ii", 999, 0))
    path.write_bytes(raw[:i] + rec + raw[i:])


def test_sav_text_counted_values_come_from_the_file(manager, tmp_path):
    p = tmp_path / "t.sav"
    _text_sav(p, b"$q=D3 Yes 1 Q a b\n$z=D2 01 1 Z c d\n")
    meta = manager.import_file(p.read_bytes(), "t.sav")
    got = {s["name"]: s["counted_value"] for s in mr_sets.load(manager, meta["id"])}
    assert got == {"q": "Yes", "z": "01"}


def test_sav_numeric_counted_value_is_a_number(manager, tmp_path):
    p = tmp_path / "n.sav"
    _sav_with_sets(p, b"$media=D1 1 5 Media a b\n")
    meta = manager.import_file(p.read_bytes(), "n.sav")
    v = mr_sets.load(manager, meta["id"])[0]["counted_value"]
    assert v == 1 and not isinstance(v, str)


def _bare_sav(endian: str, records: bytes) -> bytes:
    """A dictionary with no variables: the 176-byte header, then the given records, then 999."""
    head = (b"$FL2" + b"X" * 60 + struct.pack(endian + "iiiii", 2, 0, 0, 0, 0)
            + struct.pack(endian + "d", 100.0) + b" " * 9 + b" " * 8 + b" " * 64 + b"\x00" * 3)
    assert len(head) == 176
    return head + records + struct.pack(endian + "ii", 999, 0)


def _ext(endian: str, sub: int, data: bytes) -> bytes:
    return struct.pack(endian + "iiii", 7, sub, 1, len(data)) + data


def test_read_records_reads_a_big_endian_record():
    raw = _bare_sav(">", _ext(">", 7, b"$q=D3 Yes 1 Q a b\n$z=D2 01 1 Z c d\n"))
    got = mr_sets.read_records(raw)
    assert got == {"counted": {"q": "Yes", "z": "01"}, "extended": []}
    little = mr_sets.read_records(_bare_sav("<", _ext("<", 7, b"$q=D3 Yes 1 Q a b\n")))
    assert little["counted"] == {"q": "Yes"}


def test_read_records_uses_the_files_encoding_and_trims_padding():
    value = "Sí ".encode("latin-1")            # 3 bytes: S, i-acute, a padding space
    data = b"$q=D3 " + value + b" 1 Q a b\n"
    raw = _bare_sav("<", _ext("<", 20, b"ISO-8859-1") + _ext("<", 7, data))
    assert mr_sets.read_records(raw)["counted"] == {"q": "Sí"}
    assert mr_sets.read_records(b"not an spss file") is None
    assert mr_sets.read_records(_bare_sav("<", _ext("<", 7, b"$q=D9 Yes 1 Q a b\n"))) is None


def test_sav_text_set_is_skipped_when_the_value_cannot_be_read(manager):
    d = manager.register_dataframe(
        pd.DataFrame({"a": ["Yes", "No"], "b": ["No", "Yes"], "x": [1, 0], "y": [0, 1]}), "txt")
    meta = {"q": {"type": "D", "counted_value": 0, "label": "Q", "variable_list": ["a", "b"]},
            "n": {"type": "D", "counted_value": 1, "label": "N", "variable_list": ["x", "y"]}}
    sets, notes = mr_sets.from_sav(meta, ["a", "b", "x", "y"], records=None)  # record unreadable
    notes = mr_sets.store_imported(manager, d, sets, notes)
    assert [s["name"] for s in mr_sets.load(manager, d)] == ["n"]  # numeric: pyreadstat's value is safe
    assert any("q" in n and "counted value" in n for n in notes)


def test_sav_extended_sets_are_reported(manager, tmp_path):
    p = tmp_path / "e.sav"
    _text_sav(p, b"$ext=E 1 3 Ext a b\n", subtype=19)
    meta = manager.import_file(p.read_bytes(), "e.sav")
    assert any("ext" in n and "extended" in n for n in meta["import_notes"])


# ---------------------------------------------------------------- fix round 2

def _converted(manager):
    """DOUBLE (with a blank), BIGINT, DECIMAL(6,2) and 1e16 columns, all turned into text."""
    df = pd.DataFrame({"dbl": [1.0, 0.0, None, 1.0], "big": [0, 1, 1, 0],
                       "dec": [1.0, 0.0, 1.0, 0.0], "huge": [1e16, 0.0, 1e16, 5.0]})
    d = manager.register_dataframe(df, "conv")
    manager.transform(d, [{"op": "sql", "sql":
                           "SELECT CAST(dbl AS VARCHAR) AS dbl, CAST(big AS VARCHAR) AS big, "
                           "CAST(CAST(dec AS DECIMAL(6,2)) AS VARCHAR) AS dec, "
                           "CAST(huge AS VARCHAR) AS huge FROM {src}"}])
    return d


def test_converted_columns_hold_different_text_forms_and_chosen_reads_each(manager):
    d = manager.register_dataframe(pd.DataFrame({"dbl": [1.0, 0.0, None, 1.0], "big": [0, 1, 1, 0],
                                                 "dec": [1.0, 0.0, 1.0, 0.0]}), "conv")
    mr_sets.save(manager, d, [_set(variables=["dbl", "big", "dec"], counted_value=1)])
    manager.transform(d, [{"op": "sql", "sql":
                           "SELECT CAST(dbl AS VARCHAR) AS dbl, CAST(big AS VARCHAR) AS big, "
                           "CAST(CAST(dec AS DECIMAL(6,2)) AS VARCHAR) AS dec FROM {src}"}])
    df = manager.get_df(d)
    assert set(df["dbl"].dropna()) == {"1.0", "0.0"} and set(df["big"]) == {"0", "1"}
    assert set(df["dec"]) == {"1.00", "0.00"}
    s = mr_sets.load(manager, d)[0]
    assert s["counted_value"] == 1 and "problem" not in s       # the number is kept as a number
    got = {c: mr_sets.chosen(df[c], s["counted_value"]).tolist() for c in ("dbl", "big", "dec")}
    assert got == {"dbl": [True, False, False, True], "big": [False, True, True, False],
                   "dec": [True, False, True, False]}


def test_chosen_reads_large_and_fractional_numbers_in_text(manager):
    d = _converted(manager)
    df = manager.get_df(d)
    assert "e+" in df["huge"][0]                                 # DuckDB writes 1e16 as 1e+16
    assert mr_sets.chosen(df["huge"], 1e16).tolist() == [True, False, True, False]
    assert mr_sets.chosen(df["huge"], 10000000000000000).tolist() == [True, False, True, False]
    half = pd.Series(["0.5", "0.50", "1", None, ""])
    assert mr_sets.chosen(half, 0.5).tolist() == [True, True, False, False, False]


def test_chosen_text_values_are_exact_and_numbers_are_not(manager):
    codes = pd.Series(["01", "1", "001", None, " 1 "])
    assert mr_sets.chosen(codes, "01").tolist() == [True, False, False, False, False]
    assert mr_sets.chosen(codes, "1").tolist() == [False, True, False, False, False]
    assert mr_sets.chosen(codes, 1).tolist() == [True, True, True, False, True]    # numeric equality
    yn = pd.Series(["Yes", "No", "yes", None])
    assert mr_sets.chosen(yn, "Yes").tolist() == [True, False, False, False]
    assert mr_sets.chosen(yn, 1).tolist() == [False, False, False, False]          # unparseable: not chosen


def test_chosen_numeric_and_boolean_columns():
    num = pd.Series([1, 0, None, 1.5, float("nan")])
    assert mr_sets.chosen(num, 1).tolist() == [True, False, False, False, False]
    assert mr_sets.chosen(num, "1").tolist() == [True, False, False, False, False]
    assert mr_sets.chosen(num, "01").tolist() == [True, False, False, False, False]
    assert mr_sets.chosen(num, "Yes").tolist() == [False] * 5
    flags = pd.Series([True, False, None], dtype="boolean")
    assert mr_sets.chosen(flags, True).tolist() == [True, False, False]
    assert mr_sets.chosen(flags, "false").tolist() == [False, True, False]
    assert mr_sets.chosen(flags, 1).tolist() == [True, False, False]
    assert mr_sets.chosen(pd.Series([True, False]), "true").tolist() == [True, False]
    assert mr_sets.chosen(flags, "maybe").tolist() == [False] * 3


def test_chosen_never_counts_missing_values_or_a_missing_counted_value():
    s = pd.Series([1.0, None, float("nan")])
    assert mr_sets.chosen(s, None).tolist() == [False] * 3
    assert mr_sets.chosen(s, float("nan")).tolist() == [False] * 3
    assert mr_sets.chosen(pd.Series(["a", None, "nan"]), float("nan")).tolist() == [False] * 3
    assert mr_sets.chosen(pd.Series([], dtype=object), "x").tolist() == []
    idx = pd.Series([1, 1], index=[5, 5])
    assert mr_sets.chosen(idx, 1).index.tolist() == [5, 5]


def test_alter_type_to_text_keeps_the_number_and_chosen_still_counts(manager):
    d = manager.register_dataframe(pd.DataFrame({"a": [1.0, 0.0], "b": [0.0, 1.0]}), "alt")
    mr_sets.save(manager, d, [_set(variables=["a", "b"], counted_value=1)])
    for col in ("a", "b"):
        manager.transform(d, [{"op": "alter_type", "column": col, "to": "VARCHAR"}])
    df = manager.get_df(d)
    assert set(df["a"]) == {"1.0", "0.0"}
    s = mr_sets.load(manager, d)[0]
    assert s["counted_value"] == 1
    assert mr_sets.chosen(df["a"], s["counted_value"]).tolist() == [True, False]


def test_mixed_numeric_and_text_set_counts_each_column_by_its_own_type(manager):
    df = pd.DataFrame({"n": [1, 0, 1], "t": ["1.0", "0.0", "x"]})
    d = manager.register_dataframe(df, "mix")
    saved = mr_sets.save(manager, d, [_set(variables=["n", "t"], counted_value=1)])
    assert saved[0]["counted_value"] == 1 and "problem" not in saved[0]
    out = manager.get_df(d)
    assert mr_sets.chosen(out["n"], 1).tolist() == [True, False, True]
    assert mr_sets.chosen(out["t"], 1).tolist() == [True, False, False]


def test_yes_on_numeric_columns_is_a_problem_but_a_number_on_text_is_not(manager):
    d = manager.register_dataframe(pd.DataFrame({"p": ["Yes", "No"], "q": ["No", "Yes"]}), "yn")
    mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value="Yes")])
    manager.transform(d, [{"op": "sql", "sql": "SELECT CASE WHEN p='Yes' THEN 1 ELSE 0 END AS p, "
                           "CASE WHEN q='Yes' THEN 1 ELSE 0 END AS q FROM {src}"}])
    shown = mr_sets.load_with_problems(manager, d)[0]
    assert "Yes" in shown["problem"] and mr_sets.load(manager, d) == []
    df = manager.get_df(d)
    assert mr_sets.chosen(df["p"], shown["counted_value"]).tolist() == [False, False]


def test_a_number_counted_on_now_text_columns_survives_an_unchanged_save(manager):
    d = _converted(manager)
    mr_sets.save(manager, d, [_set(variables=["dbl", "big"], counted_value="x")])  # typed text, kept as typed
    assert mr_sets._stored(manager, d)[0]["counted_value"] == "x"
    n = manager.register_dataframe(pd.DataFrame({"a": [1, 0], "b": [0, 1]}), "numstate")
    mr_sets.save(manager, n, [_set(variables=["a", "b"], counted_value=1)])
    manager.transform(n, [{"op": "sql", "sql":
                           "SELECT CAST(a AS VARCHAR) AS a, CAST(b AS VARCHAR) AS b FROM {src}"}])
    shown = mr_sets.load_with_problems(manager, n)
    assert shown[0]["counted_value"] == 1
    # the modal draft shows "1" and sends it back as text
    mr_sets.save(manager, n, [{**shown[0], "counted_value": "1"}])
    v = mr_sets._stored(manager, n)[0]["counted_value"]
    assert v == 1 and not isinstance(v, str)


def _two_problem_sets(manager):
    df = pd.DataFrame({k: ["Yes", "No"] for k in "pqrs"} | {"x": [1, 0], "y": [0, 1]})
    d = manager.register_dataframe(df, "pp")
    mr_sets.save(manager, d, [
        _set(name="one", variables=["p", "q"], counted_value="Yes"),
        _set(name="two", variables=["r", "s"], counted_value="Yes")])
    sel = ", ".join(f"CASE WHEN {c} = 'Yes' THEN 1 ELSE 0 END AS {c}" for c in "pqrs")
    manager.transform(d, [{"op": "sql", "sql": f"SELECT {sel}, x, y FROM {{src}}"}])
    shown = mr_sets.load_with_problems(manager, d)
    assert [s["name"] for s in shown if "problem" in s] == ["one", "two"]
    return d, shown


def test_two_problem_sets_do_not_block_saving(manager):
    d, shown = _two_problem_sets(manager)
    mr_sets.save(manager, d, shown)  # unchanged: passes through
    assert [s["name"] for s in mr_sets.load_with_problems(manager, d)] == ["one", "two"]
    fixed = [{**shown[0], "counted_value": "1"}, shown[1]]
    out = mr_sets.save(manager, d, fixed)
    by = {s["name"]: s for s in out}
    assert by["one"]["counted_value"] == 1 and "problem" not in by["one"]
    assert "problem" in by["two"]


def test_one_of_two_problem_sets_can_be_removed(manager):
    d, shown = _two_problem_sets(manager)
    out = mr_sets.save(manager, d, [shown[1]])
    assert [s["name"] for s in out] == ["two"] and "problem" in out[0]


def test_an_unrelated_set_can_be_added_beside_problem_sets(manager):
    d, shown = _two_problem_sets(manager)
    new = _set(name="fresh", variables=["x", "y"], counted_value="1")
    out = mr_sets.save(manager, d, [*shown, new])
    assert [s["name"] for s in out] == ["one", "two", "fresh"]
    assert mr_sets.load(manager, d)[0]["name"] == "fresh"


def test_a_changed_problem_set_is_still_checked(manager):
    d, shown = _two_problem_sets(manager)
    with pytest.raises(ValueError, match="not a number"):
        mr_sets.save(manager, d, [{**shown[0], "counted_value": "maybe"}, shown[1]])


def test_renaming_a_set_keeps_its_hidden_members(manager):
    d = _ds(manager)
    mr_sets.save(manager, d, [_set()])
    manager.transform(d, [{"op": "sql", "sql": "SELECT a, c, t FROM {src}"}])
    visible = mr_sets.load(manager, d)
    mr_sets.save(manager, d, [{**visible[0], "name": "media2", "original_name": "media"}])
    stored = mr_sets._stored(manager, d)
    assert [(s["name"], s["variables"]) for s in stored] == [("media2", ["a", "b", "c"])]
    assert "original_name" not in stored[0]


# ---------------------------------------------------------------- fix round 4

def _modal(shown, **edit):
    """A set counting 1 as the dialog sends it back: the counted value is always text."""
    assert shown["counted_value"] == 1
    return {**shown, "counted_value": "1", "original_name": shown["name"], **edit}


def _now_text(manager, value=1.0, name="nt", counted=None):
    """A set on numeric a, b counting `value`; then a, b and c are all converted to text."""
    df = pd.DataFrame({"a": [value, 0.0], "b": [0.0, value], "c": [value, value]}, dtype=float)
    d = manager.register_dataframe(df, name)
    mr_sets.save(manager, d, [_set(variables=["a", "b"], counted_value=counted or value)])
    for col in "abc":
        manager.transform(d, [{"op": "alter_type", "column": col, "to": "VARCHAR"}])
    return d


def _counts(manager, d):
    s = mr_sets.load(manager, d)[0]
    df = manager.get_df(d)
    return {v: mr_sets.chosen(df[v], s["counted_value"]).tolist() for v in s["variables"]}


def test_adding_a_member_after_conversion_to_text_keeps_the_number(manager):
    d = _now_text(manager)
    assert set(manager.get_df(d)["a"]) == {"1.0", "0.0"}
    mr_sets.save(manager, d, [_set(variables=["a", "b", "c"], counted_value="1", original_name="media")])
    v = mr_sets._stored(manager, d)[0]["counted_value"]
    assert v == 1 and not isinstance(v, str)
    assert _counts(manager, d) == {"a": [True, False], "b": [False, True], "c": [True, True]}


@pytest.mark.parametrize("value, text", [
    (1.0, "1"), (-1.0, "-1"), (0.5, "0.5"), (1e16, "10000000000000000"), (1e21, "1e+21"),
    (2.0 ** 60, "1152921504606847000"), (1e-5, "0.00001"), (1.5e-7, "1.5e-7"), (1e-7, "1e-7"),
])
def test_the_number_is_recognised_as_the_dialog_writes_it(manager, value, text):
    # `text` is String(value) in JavaScript
    d = _now_text(manager, value)
    mr_sets.save(manager, d, [_set(variables=["a", "b", "c"], counted_value=text)])
    v = mr_sets._stored(manager, d)[0]["counted_value"]
    assert v == value and not isinstance(v, str)
    assert _counts(manager, d) == {"a": [True, False], "b": [False, True], "c": [True, True]}


@pytest.mark.parametrize("variables", [["a", "b"], ["a", "b", "c"]])
@pytest.mark.parametrize("typed", ["01", "1.0", "2", "Yes"])
def test_a_really_typed_value_is_stored_as_typed(manager, typed, variables):
    d = _now_text(manager)
    mr_sets.save(manager, d, [_set(variables=variables, counted_value=typed)])
    assert mr_sets._stored(manager, d)[0]["counted_value"] == typed


def test_a_whole_float_in_storage_reads_as_the_dialog_shows_it(manager):
    d = _now_text(manager)
    stored = [{**mr_sets._stored(manager, d)[0], "counted_value": 1.0}]
    mr_sets._write(manager, d, stored)
    mr_sets.save(manager, d, [_set(variables=["a", "b"], counted_value="1", label="L")])
    assert isinstance(mr_sets._stored(manager, d)[0]["counted_value"], (int, float))
    mr_sets._write(manager, d, stored)
    mr_sets.save(manager, d, [_set(variables=["a", "b"], counted_value="1.0")])  # not what was shown
    assert mr_sets._stored(manager, d)[0]["counted_value"] == "1.0"


def test_other_edits_after_conversion_keep_the_number(manager):
    d = _now_text(manager)

    def edit(**kw):
        mr_sets.save(manager, d, [_modal(mr_sets.load(manager, d)[0], **kw)])
        v = mr_sets._stored(manager, d)[0]["counted_value"]
        assert v == 1 and not isinstance(v, str), kw

    edit(label="New label")
    edit(name="renamed")
    edit(name="again", label="Both", variables=["a", "b", "c"])
    edit(variables=["b", "c"])
    assert _counts(manager, d) == {"b": [False, True], "c": [True, True]}


def test_clone_and_project_copies_keep_the_number_when_edited(manager, tmp_path):
    from project import export_project, import_project

    d = _now_text(manager)
    other = DatasetManager(data_dir=str(tmp_path / "other"))
    import_project(other, export_project(manager, [d]))
    for m, did in ((manager, manager.clone_dataset(d, "nt_copy")), (other, d)):
        mr_sets.save(m, did, [_modal(mr_sets.load(m, did)[0], variables=["a", "b", "c"])])
        assert _counts(m, did) == {"a": [True, False], "b": [False, True], "c": [True, True]}


def test_a_set_saved_as_category_has_no_counted_value_to_keep(manager):
    d = _now_text(manager)
    out = mr_sets.save(manager, d, [_modal(mr_sets.load(manager, d)[0], type="category")])
    assert out[0]["counted_value"] is None
    # the dialog's field is now empty, so the user has to type a value: nothing is guessed
    with pytest.raises(ValueError, match="counted value"):
        mr_sets.save(manager, d, [{**out[0], "type": "dichotomy", "counted_value": ""}])
    mr_sets.save(manager, d, [{**out[0], "type": "dichotomy", "counted_value": "1.0"}])
    assert mr_sets._stored(manager, d)[0]["counted_value"] == "1.0"


def test_adding_a_member_of_another_type_keeps_the_number_or_boolean(manager):
    df = pd.DataFrame({"a": [1e-7, 0], "b": [0, 1e-7], "t": ["1e-07", "x"],
                       "p": [True, False], "q": [False, True], "n": [1, 0]})
    d = manager.register_dataframe(df, "mixed")
    mr_sets.save(manager, d, [_set(variables=["a", "b"], counted_value=1e-7)])
    mr_sets.save(manager, d, [_set(variables=["a", "b", "t"], counted_value="1e-7")])
    assert _counts(manager, d) == {"a": [True, False], "b": [False, True], "t": [True, False]}
    # yes/no columns counting true, plus a 1/0 column; also after the yes/no columns became text
    mr_sets.save(manager, d, [_set(variables=["p", "q"], counted_value="true")])
    flags = mr_sets._stored(manager, d)
    want = {"p": [True, False], "q": [False, True], "n": [True, False]}
    mr_sets.save(manager, d, [_set(variables=["p", "q", "n"], counted_value="true")])
    assert _counts(manager, d) == want
    mr_sets._write(manager, d, flags)
    for col in "pq":
        manager.transform(d, [{"op": "alter_type", "column": col, "to": "VARCHAR"}])
    mr_sets.save(manager, d, [_set(variables=["p", "q", "n"], counted_value="true")])
    assert _counts(manager, d) == want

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


# --- analyses: frequencies and crosstabs ------------------------------------
# Counts in the hand fixtures are literal numbers worked out on paper; the same quantities are
# compared with R's survey package (unit weights) in the *_against_r_survey tests.

import json  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402

import numpy as np  # noqa: E402

import r_bridge  # noqa: E402
from analyzer import TEST_REGISTRY, analyze  # noqa: E402

needs_r = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _ten():
    """10 cases. tv: 5 chose it; radio: 3; web: 3; 11 responses. Case 9 chose none, case 10 is blank."""
    return pd.DataFrame({
        "tv":    [1, 1, 1, 1, 1, 0, 0, 0, 0, np.nan],
        "radio": [1, 1, 0, 0, 0, 1, 0, 0, 0, np.nan],
        "web":   [1, 0, 0, 0, 0, 0, 1, 1, 0, np.nan],
        "paper": [0, 0, 0, 0, 0, 0, 0, 0, 0, np.nan],
        "sex":   ["f", "f", "f", "m", "m", "m", "m", None, "f", "f"],
    })


MEDIA = {"name": "media", "label": "Media", "type": "dichotomy",
         "variables": ["tv", "radio", "web", "paper"], "counted_value": 1}


def _table(res, start):
    return next(b for b in res["blocks"] if b.get("type") == "table" and b["title"].startswith(start))


def _text(res):
    return json.dumps(res["blocks"], ensure_ascii=False)


def _media(manager, df=None, name="ten", **kw):
    d = manager.register_dataframe(_ten() if df is None else df, name)
    mr_sets.save(manager, d, [{**MEDIA, **kw}])
    return d


def test_dichotomy_frequencies_hand_counts():
    out = mr_sets.frequencies(_ten(), MEDIA)
    assert [(r[0], r[1]) for r in out["rows"]] == [("tv", 5), ("radio", 3), ("web", 3), ("paper", 0)]
    assert (out["n_cases_valid"], out["n_cases_none"], out["n_responses"]) == (8, 2, 11)
    assert [r[2] for r in out["rows"]] == pytest.approx([500 / 11, 300 / 11, 300 / 11, 0])
    assert [r[3] for r in out["rows"]] == pytest.approx([62.5, 37.5, 37.5, 0])


def test_category_set_counts_code_once_per_case():
    df = pd.DataFrame({"m1": [1, 2, 3, np.nan, 1], "m2": ["1", "1.0", "", " ", "2"], "m3": [1.0, 2.0, 1.0, np.nan, 1.0]})
    s = {"name": "c", "label": "C", "type": "category", "variables": ["m1", "m2", "m3"], "counted_value": None}
    out = mr_sets.frequencies(df, s)
    # case 1: {1}; case 2: {1, 2}; case 3: {1, 3}; case 4: none; case 5: {1, 2}
    assert [(r[0], r[1]) for r in out["rows"]] == [("1", 4), ("2", 2), ("3", 1)]
    assert (out["n_responses"], out["n_cases_valid"], out["n_cases_none"]) == (7, 4, 1)


def test_category_codes_text_numbers_and_order():
    df = pd.DataFrame({"a": ["01", "tv", "10", "1E5"], "b": [1, 2, 10, 2]})
    s = {"name": "c", "label": "C", "type": "category", "variables": ["a", "b"], "counted_value": None}
    rows = [(r[0], r[1]) for r in mr_sets.frequencies(df, s)["rows"]]
    assert rows == [("1", 1), ("2", 2), ("10", 1), ("01", 1), ("1E5", 1), ("tv", 1)]


def test_no_response_cases_reported(manager):
    d = _media(manager)
    res = analyze("mr_frequencies", d, {"set": "media"}, manager)
    assert res["title"] != "Error", res
    cases = {r[0]: r[1] for r in _table(res, "Case Summary")["data"]}
    assert cases["Valid cases"] == 8 and cases["Total"] == 10
    assert sum(v for k, v in cases.items() if k.startswith("Excluded")) == 2
    t = _table(res, "Frequencies")
    assert t["data"][-1][0] == "Total" and t["data"][-1][1] == 11
    assert t["data"][-1][3] == pytest.approx(137.5)
    assert "Unweighted. Percent of cases uses the 8 valid cases with at least one response." in t["footnote"]


def test_crosstab_hand_counts(manager):
    d = _media(manager)
    out = mr_sets.crosstab(_ten(), MEDIA, "sex")
    assert out["row_labels"] == ["tv", "radio", "web", "paper"] and out["col_labels"] == ["f", "m"]
    assert out["table"] == [[3, 2], [2, 1], [1, 1], [0, 0]]
    assert out["n_cases"] == 7 and out["excluded"] == 3 and out["col_bases"] == [3, 4]
    res = analyze("mr_crosstabs", d, {"set": "media", "by": "sex"}, manager)
    pct = _table(res, "Column Percentages")["data"]
    assert pct[0][1:] == pytest.approx([100, 50, 500 / 7])
    excl = {r[0]: r[1] for r in _table(res, "Case Summary")["data"] if r[0].startswith("Excluded")}
    assert sorted(excl.values()) == [1, 2]
    assert "more than 100%" in _text(res) and "within" in _text(res)


def test_set_by_set_counts_cases_that_chose_both():
    df = pd.DataFrame({"a": [1, 1, 0, 1], "b": [0, 1, 1, 0], "x": [1, 0, 1, 0], "y": [1, 1, 0, 0]})
    s1 = {**MEDIA, "variables": ["a", "b"]}
    s2 = {**MEDIA, "name": "o", "label": "Other", "variables": ["x", "y"]}
    out = mr_sets.crosstab(df, s1, s2)
    assert out["table"] == [[1, 2], [1, 1]]
    assert out["n_cases"] == 3 and out["excluded"] == 1 and out["col_bases"] == [2, 2]


def test_exactly_one_of_by_and_by_set(manager):
    d = _media(manager)
    for extra in ({}, {"by": "sex", "by_set": "media"}):
        res = analyze("mr_crosstabs", d, {"set": "media", **extra}, manager)
        assert res["title"] == "Error" and "exactly one" in _text(res)


def test_nobody_has_the_counted_value_is_a_message(manager):
    d = _media(manager, counted_value=7)
    for tid, p in (("mr_frequencies", {}), ("mr_crosstabs", {"by": "sex"})):
        res = analyze(tid, d, {"set": "media", **p}, manager)
        assert res["title"] == "Error"
        assert "media" in _text(res) and "7" in _text(res) and "Variable View" in _text(res)


def test_a_problem_or_unknown_set_stops(manager):
    d = _media(manager)
    res = analyze("mr_frequencies", d, {"set": "nope"}, manager)
    assert res["title"] == "Error" and "nope" in _text(res) and "Variable View" in _text(res)
    mr_sets._write(manager, d, [{**MEDIA, "counted_value": "Yes"}])
    problem = mr_sets.load_with_problems(manager, d)[0]["problem"]
    res = analyze("mr_frequencies", d, {"set": "media"}, manager)
    assert res["title"] == "Error" and problem in res["blocks"][0]["content"]


def test_labels_name_the_rows_and_duplicates_stay_apart(manager):
    df = pd.DataFrame({"a": [1, 2], "b": ["2.0", None], "g": [1, 2], "x": [1, 0], "y": [1, 1]})
    d = manager.register_dataframe(df, "lab", {
        "a": {"value_labels": {"1.0": "Tea", "2": "Coffee"}}, "g": {"label": "Group", "value_labels": {"1": "One"}},
        "x": {"label": "Same"}, "y": {"label": "Same"}})
    mr_sets.save(manager, d, [
        {"name": "cat", "type": "category", "variables": ["a", "b"]},
        {"name": "di", "type": "dichotomy", "variables": ["x", "y"], "counted_value": 1}])
    res = analyze("mr_frequencies", d, {"set": "cat"}, manager)
    assert [r[:2] for r in _table(res, "Frequencies")["data"]][:2] == [["Tea", 1], ["Coffee", 2]]
    res = analyze("mr_crosstabs", d, {"set": "di", "by": "g"}, manager)
    t = _table(res, "Counts")
    assert [r[0] for r in t["data"]][:2] == ["Same (x)", "Same (y)"]
    assert [c["name"] for c in t["columns"]][1:3] == ["One", "2"]


def test_user_missing_codes_are_not_responses(manager):
    df = pd.DataFrame({"a": [1, 9, 2], "b": [9, 9, 1]})
    d = manager.register_dataframe(df, "um", {})
    mr_sets.save(manager, d, [{"name": "c", "type": "category", "variables": ["a", "b"]}])
    manager._store_user_missing(d, {"a": [{"lo": 9, "hi": 9}], "b": [{"lo": 9, "hi": 9}]})
    res = analyze("mr_frequencies", d, {"set": "c"}, manager)
    assert [r[:2] for r in _table(res, "Frequencies")["data"]] == [["1", 2], ["2", 1], ["Total", 3]]


def test_select_split_and_weight(manager):
    df = _ten().assign(w=3)
    d = _media(manager, df)
    manager.set_state(d, "select", "sex = 'f'")
    res = analyze("mr_frequencies", d, {"set": "media"}, manager)
    assert [r[1] for r in _table(res, "Frequencies")["data"]] == [3, 2, 1, 0, 6]
    manager.set_state(d, "select", "")
    manager.set_state(d, "split", "sex")
    res = analyze("mr_frequencies", d, {"set": "media"}, manager)
    tabs = [b for b in res["blocks"] if b.get("type") == "table" and b["title"].startswith("Frequencies")]
    assert [t["data"][0][1] for t in tabs] == [3, 2, 0]  # f, m, missing
    manager.set_state(d, "split", "")
    manager.set_state(d, "weight", "w")
    for tid, p in (("mr_frequencies", {}), ("mr_crosstabs", {"by": "sex"})):
        res = analyze(tid, d, {"set": "media", **p}, manager)
        assert "was not applied" in _text(res)
        assert {r[0]: r[1] for r in _table(res, "Case Summary")["data"]}["Total"] == 10


def test_editing_a_set_is_never_served_from_the_cache(manager):
    d = _media(manager)
    analyze("mr_frequencies", d, {"set": "media"}, manager)
    mr_sets.save(manager, d, [{**MEDIA, "variables": ["tv", "web"]}])
    res = analyze("mr_frequencies", d, {"set": "media"}, manager)
    assert [r[0] for r in _table(res, "Frequencies")["data"]] == ["tv", "web", "Total"]


def test_by_variable_with_very_many_values_is_refused():
    df = pd.DataFrame({"a": [1] * 300, "b": [0] * 300, "age": np.arange(300) / 7})
    with pytest.raises(ValueError, match="300 different values"):
        mr_sets.crosstab(df, {**MEDIA, "variables": ["a", "b"]}, "age")


def test_exported_code_runs_with_the_set_definition(tmp_path):
    import sys

    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        d = _media(c.app.state.datasets, _ten().assign(w=2))
        c.app.state.datasets.set_state(d, "weight", "w")
        r = c.post("/api/analyze/code", json={"test_id": "mr_crosstabs", "dataset_id": d,
                                              "params": {"set": "media", "by": "sex"}})
        assert r.status_code == 200 and "Weight Cases" not in r.json()["code"]
    _ten().to_csv(tmp_path / "data.csv", index=False)
    (tmp_path / "a.py").write_text(r.json()["code"], encoding="utf-8")
    run = subprocess.run([sys.executable, "a.py"], cwd=tmp_path, capture_output=True, text=True, timeout=300,
                         encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert run.returncode == 0, run.stderr[-2000:]
    assert "['tv', 3, 2, 5]" in run.stdout


def test_project_with_a_set_analysis_reproduces(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "a")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _media(m)
        p = {"set": "media", "by": "sex"}
        c.put("/api/output/e0", json={"entry": {"id": "e0", "ts": 0, "title": "t", "datasetId": d,
              "testId": "mr_crosstabs", "params": p, "result": analyze("mr_crosstabs", d, p, m)}})
        raw = c.get("/api/project/export").content
    with TestClient(create_app(data_dir=str(tmp_path / "b")), base_url="http://127.0.0.1") as c:
        assert c.post("/api/project/import", files={"file": ("p.mishkah", raw)}).status_code == 200
        assert [e["status"] for e in c.post("/api/project/verify").json()["entries"]] == ["identical"]


def test_registry_entries_and_catalog_pages():
    from checklists import checklist_for
    from registry_details import REGISTRY_DETAILS

    roles = {r["name"]: r for r in TEST_REGISTRY["mr_crosstabs"]["spec"]["roles"]}
    assert roles["set"]["kind"] == roles["by_set"]["kind"] == "mr_set" and roles["by"]["kind"] == "variable"
    assert roles["by"]["one_of"] == roles["by_set"]["one_of"]
    for tid in ("mr_frequencies", "mr_crosstabs"):
        assert TEST_REGISTRY[tid]["category"] == "Descriptive Statistics"
        assert tid in REGISTRY_DETAILS
        assert "contingency" not in (checklist_for(tid) or ("",))[0]
    assert "chi-square" in REGISTRY_DETAILS["mr_crosstabs"]["decision_rules"]


# The survey package computes the same quantities from the raw file; the indicators are built in R
# from the raw text (unique case-code pairs), not taken from Python.
_R_MR = r"""
suppressMessages(library(survey))
d <- read.csv("raw.csv", colClasses = "character", na.strings = character(0))
num <- function(x) suppressWarnings(as.numeric(x))
D <- sapply(c("q1", "q2", "q3", "q4"), function(v) as.integer(num(d[[v]]) %in% 1))
long <- unique(do.call(rbind, lapply(c("m1", "m2", "m3"), function(v)
  data.frame(id = seq_len(nrow(d)), code = num(d[[v]])))))
long <- long[!is.na(long$code), ]
C <- table(factor(long$id, seq_len(nrow(d))), long$code)
C <- matrix(as.integer(C), nrow(d), dimnames = list(NULL, paste0("k", colnames(C))))
out <- function(...) cat(paste(..., sep = "|"), "\n", sep = "")
f <- function(x) format(as.numeric(x), digits = 17)
freq <- function(tag, M) {
  z <- as.data.frame(M[rowSums(M) > 0, ]); z$resp <- rowSums(z)
  s <- svydesign(ids = ~1, weights = ~1, data = z)
  out("N", tag, nrow(z))
  for (v in colnames(M)) { fm <- as.formula(paste0("~", v))
    out("F", tag, v, f(coef(svytotal(fm, s))), f(100 * coef(svyratio(fm, ~resp, s))), f(100 * coef(svymean(fm, s)))) }
}
freq("D", D); freq("C", C)
byvar <- function(tag, M) {
  keep <- rowSums(M) > 0 & nzchar(d$g)
  z <- data.frame(M[keep, ], g = d$g[keep])
  s <- svydesign(ids = ~1, weights = ~1, data = z)
  out("N", paste0(tag, "g"), nrow(z))
  for (v in colnames(M)) { fm <- as.formula(paste0("~", v))
    a <- svyby(fm, ~g, s, svytotal); b <- svyby(fm, ~g, s, svymean)
    for (i in seq_len(nrow(a))) out("X", paste0(tag, "g"), v, a$g[i], f(a[i, 2]), f(100 * b[i, 2])) }
}
byvar("D", D); byvar("C", C)
keep <- rowSums(D) > 0 & rowSums(C) > 0
z <- as.data.frame(cbind(D, C)[keep, ])
s <- svydesign(ids = ~1, weights = ~1, data = z)
out("N", "DC", nrow(z))
for (v in colnames(D)) for (k in colnames(C)) {
  tb <- svytable(as.formula(paste0("~", v, "+", k)), s)
  both <- if (all(c("1") %in% rownames(tb)) && "1" %in% colnames(tb)) tb["1", "1"] else 0
  base <- sum(tb[, colnames(tb) == "1"])
  out("X", "DC", v, k, f(both), f(100 * both / base)) }
"""


def _survey_raw():
    rng = np.random.default_rng(20)
    n = 90

    def pick(values, p):
        return [None if v == "" else v for v in rng.choice(values, n, p=p)]

    blank = rng.random(n) < 0.1  # cases with no response at all
    df = pd.DataFrame({
        "q1": pd.to_numeric(pd.Series(pick(["1", "0", ""], [.4, .5, .1]))),
        "q2": pick(["1", "1.0", "0", ""], [.2, .1, .5, .2]),
        "q3": pick(["1.00", "2", " "], [.3, .6, .1]),
        "q4": pd.to_numeric(pd.Series(pick(["1", "0", ""], [.1, .8, .1]))),
        "m1": pd.to_numeric(pd.Series(pick(["1", "2", "3", ""], [.3, .3, .2, .2]))),
        "m2": pick(["1", "1.0", "3.0", "4", ""], [.2, .2, .2, .1, .3]),
        "m3": pd.to_numeric(pd.Series(pick(["1", "2", "5", ""], [.2, .2, .1, .5]))),
        "g": pick(["n", "s", "w", ""], [.4, .3, .2, .1]),
    })
    df.loc[blank, [c for c in df if c != "g"]] = None
    return df


@pytest.fixture(scope="module")
def r_reference(tmp_path_factory):
    folder = tmp_path_factory.mktemp("mr_r")
    _survey_raw().to_csv(folder / "raw.csv", index=False, na_rep="")
    (folder / "mr.R").write_text(_R_MR, encoding="utf-8")
    run = subprocess.run([r_bridge.find_rscript(), "--vanilla", "mr.R"], cwd=folder, capture_output=True,
                         text=True, env=r_bridge._r_env(), timeout=300)
    assert run.returncode == 0, run.stderr[-2000:]
    return [line.split("|") for line in run.stdout.splitlines() if "|" in line]


def _survey_ds(manager):
    df = _survey_raw()
    three = (pd.to_numeric(df[["m1", "m2", "m3"]].stack(), errors="coerce").groupby(level=0).agg(["size", "nunique"]))
    assert (three["size"] > three["nunique"]).any()  # a code repeated within a case is in the data
    d = manager.register_dataframe(df, "raw")
    mr_sets.save(manager, d, [
        {"name": "D", "type": "dichotomy", "variables": ["q1", "q2", "q3", "q4"], "counted_value": 1},
        {"name": "C", "type": "category", "variables": ["m1", "m2", "m3"]}])
    return d


@needs_r
def test_frequencies_against_r_survey(manager, r_reference):
    d = _survey_ds(manager)
    for tag in ("D", "C"):
        res = analyze("mr_frequencies", d, {"set": tag}, manager)
        want = {r[2].lstrip("k"): [float(x) for x in r[3:]] for r in r_reference if r[:2] == ["F", tag]}
        got = {r[0]: r[1:] for r in _table(res, "Frequencies")["data"] if r[0] != "Total"}
        assert set(got) == set(want) and len(want) >= 4
        for k in want:
            assert got[k] == pytest.approx(want[k], rel=1e-12)
        n = next(int(r[2]) for r in r_reference if r[:2] == ["N", tag])
        assert {r[0]: r[1] for r in _table(res, "Case Summary")["data"]}["Valid cases"] == n < 90


@needs_r
def test_crosstabs_against_r_survey(manager, r_reference):
    d = _survey_ds(manager)
    for tag, p in (("Dg", {"set": "D", "by": "g"}), ("Cg", {"set": "C", "by": "g"}),
                   ("DC", {"set": "D", "by_set": "C"})):
        res = analyze("mr_crosstabs", d, p, manager)
        want = {(r[2].lstrip("k"), r[3].lstrip("k")): (float(r[4]), float(r[5]))
                for r in r_reference if r[:2] == ["X", tag]}
        counts, pct = _table(res, "Counts"), _table(res, "Column Percentages")
        cols = [c["name"] for c in counts["columns"]][1:-1]
        rows = len(counts["data"]) - 1
        assert len(want) == rows * len(cols) > 0
        for a, b in zip(counts["data"][:rows], pct["data"][:rows]):
            for j, col in enumerate(cols, start=1):
                assert (a[j], b[j]) == pytest.approx(want[(a[0], col)], rel=1e-12)
        n = next(int(r[2]) for r in r_reference if r[:2] == ["N", tag])
        assert {r[0]: r[1] for r in _table(res, "Case Summary")["data"]}["Valid cases"] == n


def test_results_meet_the_contract_and_an_empty_column_has_no_percentage(manager):
    jsonschema = pytest.importorskip("jsonschema")
    from pathlib import Path

    schema = json.loads((Path(__file__).resolve().parents[2] / "shared" / "result.schema.json").read_text("utf-8"))
    d = _media(manager)
    for tid, p in (("mr_frequencies", {}), ("mr_crosstabs", {"by": "sex"}), ("mr_crosstabs", {"by_set": "media"})):
        res = json.loads(json.dumps(analyze(tid, d, {"set": "media", **p}, manager), default=str))
        jsonschema.validate(res, schema)
    # nobody chose paper: its column base is 0, so it has counts but no percentages
    assert _table(res, "Counts")["data"][-1][1:] == [5, 3, 3, 0, 8]
    assert [r[4] for r in _table(res, "Column Percentages")["data"]] == ["—"] * 4


CATS = {"name": "cats", "label": "Cats", "type": "category", "variables": ["a", "b"], "counted_value": None}


def test_category_set_with_too_many_codes_is_refused_before_any_matrix(monkeypatch):
    n = 2000
    df = pd.DataFrame({"a": np.arange(n) + 0.5, "b": np.arange(n) + 0.25, "x": [1] * n, "y": [0] * n})
    media = {**MEDIA, "variables": ["x", "y"]}

    def no_matrix(*_a, **_k):
        raise AssertionError("a matrix was allocated before the codes were counted")

    with monkeypatch.context() as m:
        m.setattr(np, "zeros", no_matrix)
        for run in (lambda: mr_sets.frequencies(df, CATS), lambda: mr_sets.crosstab(df, CATS, "x")):
            with pytest.raises(ValueError) as e:
                run()
            msg = str(e.value)
            assert "cats" in msg and "4000 different codes" in msg and "100" in msg and "Variable View" in msg
    with pytest.raises(ValueError, match="cats has 4000 different codes"):
        mr_sets.crosstab(df, media, CATS)


def test_the_code_limit_is_a_hundred_after_merging_equal_codes():
    codes = list(range(1, 101))
    df = pd.DataFrame({"a": codes, "b": [f"{c}.0" for c in codes]})
    assert len(mr_sets.frequencies(df, CATS)["rows"]) == 100
    df.loc[0, "b"] = "tea"
    with pytest.raises(ValueError, match="101 different codes"):
        mr_sets.frequencies(df, CATS)


def test_nobody_in_the_analysed_cases_does_not_blame_the_set(manager):
    d = _media(manager)
    manager.set_state(d, "select", "tv = 0 AND radio = 0 AND web = 0")
    msg = _text(analyze("mr_frequencies", d, {"set": "media"}, manager))
    assert "The one case analysed does not have the counted value 1" in msg and "media" in msg
    assert "None of the 1 case" not in msg
    assert "Select Cases is on" in msg and "Split File" not in msg
    manager.set_state(d, "select", "")
    df = _ten().assign(grp=["x"] * 8 + ["y"] * 2)
    d = _media(manager, df, name="grp")
    manager.set_state(d, "split", "grp")
    res = analyze("mr_frequencies", d, {"set": "media"}, manager)
    errors = [b["content"] for b in res["blocks"] if b["type"] == "error"]
    assert len(errors) == 1 and "None of the 2 cases analysed" in errors[0] and "Split File is on" in errors[0]
    assert _table(res, "Frequencies")["data"][0][1] == 5  # the other group still has its table
    manager.set_state(d, "select", "grp = 'y'")
    res = analyze("mr_crosstabs", d, {"set": "media", "by": "sex"}, manager)
    assert "Select Cases and Split File are on" in _text(res)
    manager.set_state(d, "split", "")
    manager.set_state(d, "select", "")
    d = _media(manager, name="plain", counted_value=7)
    msg = _text(analyze("mr_frequencies", d, {"set": "media"}, manager))
    assert "None of the 10 cases analysed" in msg and "Select Cases" not in msg and "Split File" not in msg


def test_date_headers_drop_the_time_only_when_every_value_is_at_midnight(manager):
    df = pd.DataFrame({"a": [1, 1, 1], "b": [0, 1, 0], "day": pd.to_datetime(["2020-01-02", "2020-01-01", None]),
                       "at": pd.to_datetime(["2020-01-01 09:30", "2020-01-01", "2020-01-01 09:30:00.5"], format="ISO8601")})
    d = manager.register_dataframe(df, "dates")
    manager.transform(d, [{"op": "sql", "sql": 'SELECT a, b, CAST(day AS DATE) AS day, "at" FROM {src}'}])
    frame = manager.get_analysis_df(d)
    s = {**MEDIA, "variables": ["a", "b"]}
    assert mr_sets.crosstab(frame, s, "day")["col_labels"] == ["2020-01-01", "2020-01-02"]
    for key in ("2020-01-02", "2020-01-02 00:00:00"):
        labels = {"day": {"label": "Day", "values": {key: "Day two"}}}
        assert mr_sets.crosstab(frame, s, "day", labels)["col_labels"] == ["2020-01-01", "Day two"]
    assert mr_sets.crosstab(frame, s, "at")["col_labels"] == [
        "2020-01-01 00:00:00", "2020-01-01 09:30:00", "2020-01-01 09:30:00.500000"]


def test_surrounding_spaces_do_not_split_a_text_code():
    df = pd.DataFrame({"a": ["tea", "tea ", " Tea", "  "], "b": ["tea ", None, "milk", None],
                       "g": ["n ", "n", " n", "s"], "x": [1, 1, 0, 1], "y": [0, 0, 1, 0]})
    labels = {"a": {"values": {"tea ": "Green tea"}}, "g": {"values": {"n": "North"}}}
    out = mr_sets.frequencies(df, CATS, labels)
    assert [r[:2] for r in out["rows"]] == [("milk", 1), ("Tea", 1), ("Green tea", 2)]
    media = {**MEDIA, "variables": ["x", "y"]}
    tab = mr_sets.crosstab(df, media, "g", labels)
    assert tab["col_labels"] == ["North", "s"] and tab["col_bases"] == [3, 1]
    assert mr_sets.chosen(df["a"], "tea").tolist() == [True, False, False, False]  # dichotomy matching is exact


# --- run history: code, recipe, replay, batch, pipeline ---------------------

def _unique():
    # the analysis result cache is shared by the process and a cached run is not logged
    import uuid

    return "h" + uuid.uuid4().hex[:8]


def _run_id(c, d, test_id, params):
    r = c.post("/api/analyze", json={"test_id": test_id, "dataset_id": d, "params": params})
    assert r.status_code == 200
    runs = [x for x in c.get("/api/runs").json()["runs"] if x["ref"] == test_id and x["dataset_id"] == d]
    return runs[0]["id"]


def _run_outside(tmp_path, code):
    import sys

    _ten().to_csv(tmp_path / "data.csv", index=False)
    (tmp_path / "h.py").write_text(code, encoding="utf-8")
    return subprocess.run([sys.executable, "h.py"], cwd=tmp_path, capture_output=True, text=True, timeout=300,
                          encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})


@pytest.mark.parametrize("test_id,params,shown", [
    ("mr_frequencies", {"set": "media"}, "['tv', 5,"),
    ("mr_crosstabs", {"set": "media", "by": "sex"}, "['tv', 3, 2, 5]"),
    ("mr_crosstabs", {"set": "media", "by_set": "media"}, "['tv', "),
])
def test_run_history_code_has_the_set_definition_and_runs(tmp_path, test_id, params, shown):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        d = _media(c.app.state.datasets, name=_unique())
        rid = _run_id(c, d, test_id, params)
        code = c.get(f"/api/runs/{rid}/code").json()["code"]
    assert "variables" in code and "counted_value" in code
    assert "Reproduces this analysis" not in code
    run = _run_outside(tmp_path, code)
    assert run.returncode == 0, run.stderr[-2000:]
    assert shown in run.stdout


def test_run_history_code_uses_the_definition_from_the_run_after_the_set_changes(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _media(m, name=_unique())
        rid = _run_id(c, d, "mr_frequencies", {"set": "media"})
        mr_sets.save(m, d, [{**MEDIA, "variables": ["tv", "radio"]}])
        body = c.get(f"/api/runs/{rid}/code")
    assert body.status_code == 200
    code = body.json()["code"]
    assert "web" in code and "paper" in code
    assert "current one" not in code
    assert _run_outside(tmp_path, code).returncode == 0


def test_run_history_code_of_an_old_record_uses_todays_definition_and_says_so(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _media(m, name=_unique())
        rid = m.log_run(kind="analysis", ref="mr_frequencies", dataset_id=d, language="engine",
                        params={"set": "media"})  # a record without the definition
        mr_sets.save(m, d, [{**MEDIA, "variables": ["tv", "radio"]}])
        code = c.get(f"/api/runs/{rid}/code").json()["code"]
    assert "current one" in "".join(code.split("\n")[:2]) and "may differ" in code.split("\n")[1]
    assert "web" not in code
    assert _run_outside(tmp_path, code).returncode == 0


@pytest.mark.parametrize("remove", ["set", "dataset"])
def test_run_history_code_when_the_set_or_dataset_is_gone_is_not_a_server_error(tmp_path, remove):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _media(m, name=_unique())
        rid = m.log_run(kind="analysis", ref="mr_frequencies", dataset_id=d, language="engine",
                        params={"set": "media"})
        if remove == "set":
            mr_sets.save(m, d, [])
        else:
            m.delete_dataset(d)
        r = c.get(f"/api/runs/{rid}/code")
    assert r.status_code == 200
    first = r.json()["code"].lstrip().split("\n")[0]
    assert first.startswith("#") and ("media" in first or "dataset" in first.lower())


def test_run_history_code_of_other_analyses_is_unchanged(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        rid = m.log_run(kind="analysis", ref="t_test", dataset_id="x", language="engine",
                        params={"variable": "v", "group": "g"})
        assert c.get(f"/api/runs/{rid}/code").json()["code"] == (
            "# Reproduces this analysis with the statsdesk SDK.\n"
            "# Load the dataset first, e.g. `data = pd.read_csv(...)`, then:\n"
            "analyze(\"t_test\", data=data, group='g', variable='v')\n")


def test_recipe_replay_batch_and_pipeline_run_a_set_analysis(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        d = _media(c.app.state.datasets, name=_unique())
        rid = _run_id(c, d, "mr_crosstabs", {"set": "media", "by": "sex"})
        recipe = c.get(f"/api/runs/{rid}/recipe").json()
        assert recipe["params"]["set"] == "media"
        assert c.post(f"/api/runs/{rid}/replay").json()["ok"] is True
        assert c.post("/api/script/batch", json={"recipes": [recipe]}).json()["summary"]["ok"] == 1
        assert c.post("/api/runs/batch", json={"run_ids": [rid]}).json()["summary"]["ok"] == 1
        import pipelines

        out = pipelines.run_pipeline({"dataset_id": d, "steps": [recipe]}, c.app.state.datasets)
        assert out["summary"]["ok"] == 1


def test_a_recipe_keeps_a_set_named_like_a_variable_label(tmp_path):
    import recipes

    m = DatasetManager(data_dir=str(tmp_path / "d"))
    d = _media(m, name=_unique())
    m.update_variables(d, [{"name": "sex", "label": "media"}])  # a column labelled like the set
    out = recipes.run_recipe({"kind": "analysis", "test_id": "mr_frequencies", "dataset_id": d,
                              "params": {"set": "media"}}, m)
    assert out["ok"], out["error"]


def test_run_history_code_uses_the_case_settings_of_the_run(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _media(m, name=_unique())
        m.set_state(d, "select", "sex = 'f'")
        rid = _run_id(c, d, "mr_frequencies", {"set": "media"})
        assert m.get_run(rid)["provenance"]["case_settings"] == {"select": "sex = 'f'", "weight": "", "split": [],
                                                                 "imputation": ""}
        m.set_state(d, "select", "")
        m.set_state(d, "split", "sex")
        code = c.get(f"/api/runs/{rid}/code").json()["code"]
    assert "Select Cases (sex = 'f')" in code and "Split File" not in code
    assert "current" not in code
    assert _run_outside(tmp_path, code).returncode == 0


def test_run_history_code_of_a_record_without_settings_says_they_are_todays(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path / "s")), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        d = _media(m, name=_unique())
        rid = _run_id(c, d, "mr_frequencies", {"set": "media"})
        prov = m.get_run(rid)["provenance"]
        prov.pop("case_settings")
        m.conn.execute("UPDATE run_history SET provenance_json = ? WHERE id = ?", [json.dumps(prov), rid])
        m.set_state(d, "split", "sex")
        code = c.get(f"/api/runs/{rid}/code").json()["code"]
    head = "".join(code.split("\n")[:3])
    assert "did not keep" in head and "Select Cases, Weight Cases and Split File" in head and "current" in head
    assert "Split File by sex" in code
    assert _run_outside(tmp_path, code).returncode == 0


def test_a_stored_set_without_a_name_is_skipped_and_the_rest_can_be_saved():
    m = DatasetManager()
    d = _media(m, name=_unique())
    good = {**MEDIA}
    nameless = {k: v for k, v in MEDIA.items() if k != "name"}
    mr_sets._write_raw(m, d, json.dumps([nameless, {**MEDIA, "name": ""}, {**MEDIA, "name": None}, good]))
    assert [s["name"] for s in mr_sets.load(m, d)] == ["media"]
    assert [s["name"] for s in mr_sets.load_with_problems(m, d)] == ["media"]
    mr_sets.save(m, d, [{**MEDIA, "label": "Media used"}])
    assert [s["label"] for s in mr_sets.load(m, d)] == ["Media used"]
    res = analyze("mr_frequencies", d, {"set": "media"}, m)
    assert not any(b.get("type") == "error" for b in res["blocks"])


def test_messages_about_one_case_are_singular(manager):
    d = _media(manager)
    manager.set_state(d, "select", "web = 1 AND radio = 1")
    freq = _text(analyze("mr_frequencies", d, {"set": "media"}, manager))
    assert "uses the 1 valid case with at least one response" in freq
    cross = _text(analyze("mr_crosstabs", d, {"set": "media", "by": "sex"}, manager))
    assert "Total is the 1 valid case." in cross and "1 valid cases" not in cross
    manager.set_state(d, "select", "sex IS NULL")  # case 8: a response, but no sex
    msg = _text(analyze("mr_crosstabs", d, {"set": "media", "by": "sex"}, manager))
    assert "The one case analysed cannot be used: it has" in msg, msg
    df = pd.DataFrame({"a": [np.nan], "b": [np.nan]})
    with pytest.raises(ValueError, match="The one case analysed has no response in the multiple-response set cats"):
        mr_sets.frequencies(df, CATS)

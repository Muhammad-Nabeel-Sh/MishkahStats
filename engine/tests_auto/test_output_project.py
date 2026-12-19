"""Persistent Output log and .mishkah project files (routers/output.py, project.py)."""

import io
import json
import zipfile

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from main import create_app


def _client(path):
    return TestClient(create_app(data_dir=str(path)), base_url="http://127.0.0.1")


def _entry(i, dataset_id, title="T"):
    return {"id": f"e{i}", "ts": 1000 + i, "title": f"{title} {i}", "datasetId": dataset_id,
            "testId": "one_sample_ttest", "params": {"dv": "x", "mu": 0},
            "result": {"test_id": "one_sample_ttest", "title": "t", "dataset_id": dataset_id,
                       "blocks": [{"type": "text", "content": f"result {i}"}]}}


def test_output_log_crud_and_order_survive_restart(tmp_path):
    with _client(tmp_path) as c:
        for i in range(3):
            assert c.put(f"/api/output/e{i}", json={"entry": _entry(i, "mtcars")}).status_code == 200
        c.put("/api/output/e1", json={"entry": _entry(1, "mtcars", title="Edited")})
        c.post("/api/output/order", json={"ids": ["e2", "e0", "e1"]})
        c.delete("/api/output/e0")
    with _client(tmp_path) as c:  # a new engine on the same store
        entries = c.get("/api/output").json()["entries"]
        assert [e["id"] for e in entries] == ["e2", "e1"]
        assert entries[1]["title"] == "Edited 1"
        assert entries[0]["result"]["blocks"][0]["content"] == "result 2"
        assert c.post("/api/output/clear").json() == {"cleared": 2}
        assert c.get("/api/output").json()["entries"] == []


def test_project_round_trip_into_fresh_store(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    with _client(src) as c:
        m = c.app.state.datasets
        df = pd.DataFrame({"score": [1.0, None, 3.5], "grp": ["a", "b", "a"]})
        did = m.register_dataframe(df, "trial", {"score": {"label": "Score", "measure": "scale"}})
        m.update_variables(did, [{"name": "grp", "label": "Group", "measure": "nominal"}])
        m._store_user_missing(did, {"score": [{"lo": 99.0, "hi": 99.0}]})
        c.put("/api/output/a", json={"entry": _entry(1, did)})
        c.put("/api/output/b", json={"entry": _entry(2, "mtcars")})  # bundled dataset
        resp = c.get("/api/project/export")
        assert resp.status_code == 200
        assert resp.headers["content-disposition"].endswith('.mishkah"')
        raw = resp.content

    names = set(zipfile.ZipFile(io.BytesIO(raw)).namelist())
    assert {"manifest.json", "output.json", f"datasets/{did}.parquet", f"datasets/{did}.json",
            "datasets/mtcars.json"} <= names
    assert "datasets/mtcars.parquet" not in names  # bundled: by reference only
    manifest = json.loads(zipfile.ZipFile(io.BytesIO(raw)).read("manifest.json"))
    assert manifest["format"] == "mishkah-stats-project" and manifest["output_entries"] == 2

    with _client(dst) as c:
        r = c.post("/api/project/import", files={"file": ("p.mishkah", raw, "application/zip")})
        assert r.status_code == 200, r.text
        body = r.json()
        new_id = body["datasets"][did]
        assert body["datasets"]["mtcars"] == "mtcars" and body["missing_builtin"] == []
        m = c.app.state.datasets
        data = m.get_df(new_id)
        assert data["score"].tolist()[0] == 1.0 and pd.isna(data["score"].iloc[1])
        meta = {v["name"]: v for v in m.meta(new_id)["variables"]}
        assert meta["score"]["label"] == "Score" and meta["grp"]["label"] == "Group"
        assert meta["score"]["user_missing"] == [{"lo": 99.0, "hi": 99.0}]
        entries = c.get("/api/output").json()["entries"]
        assert [e["id"] for e in entries] == ["a", "b"]
        assert entries[0]["datasetId"] == new_id == entries[0]["result"]["dataset_id"]


def test_import_into_store_with_same_dataset_id_gets_new_id(tmp_path):
    with _client(tmp_path) as c:
        m = c.app.state.datasets
        did = m.register_dataframe(pd.DataFrame({"x": [1, 2]}), "dup")
        c.put("/api/output/a", json={"entry": _entry(1, did)})
        raw = c.get("/api/project/export").content
        body = c.post("/api/project/import", files={"file": ("p.mishkah", raw)}).json()
        assert body["datasets"][did] != did  # the existing dataset is left untouched
        assert body["entries"][0]["datasetId"] == body["datasets"][did]


@pytest.mark.parametrize("payload", [b"not a zip", b"PK\x05\x06" + b"\0" * 18])
def test_import_rejects_non_projects(tmp_path, payload):
    with _client(tmp_path) as c:
        r = c.post("/api/project/import", files={"file": ("x.mishkah", payload)})
        assert r.status_code == 400


def test_projects_saved_before_the_rename_still_open(tmp_path):
    """0.9.0-beta.1 wrote .sdproj files with the format "statistics-desktop-project"."""
    with _client(tmp_path / "a") as c:
        did = c.app.state.datasets.register_dataframe(pd.DataFrame({"x": [1.0, 2.0]}), "old")
        c.put("/api/output/a", json={"entry": _entry(1, did)})
        raw = c.get("/api/project/export").content
    src = zipfile.ZipFile(io.BytesIO(raw))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        for name in src.namelist():
            data = src.read(name)
            if name == "manifest.json":
                m = json.loads(data)
                m["format"] = "statistics-desktop-project"
                data = json.dumps(m).encode()
            out.writestr(name, data)
    with _client(tmp_path / "b") as c:
        r = c.post("/api/project/import", files={"file": ("old.sdproj", buf.getvalue())})
        assert r.status_code == 200, r.text
        assert c.put("/api/project/autosave", json={"path": str(tmp_path / "keep.sdproj")}).status_code == 200


def test_data_folder_from_before_the_rename_is_kept(tmp_path, monkeypatch):
    import datasets

    monkeypatch.setattr(datasets.Path, "home", classmethod(lambda cls: tmp_path))
    assert datasets.default_data_dir() == tmp_path / ".mishkah-stats"
    (tmp_path / ".statistics-desktop").mkdir()
    (tmp_path / ".statistics-desktop" / "datasets.duckdb").write_bytes(b"")
    assert datasets.default_data_dir() == tmp_path / ".statistics-desktop"
    (tmp_path / ".mishkah-stats").mkdir()
    assert datasets.default_data_dir() == tmp_path / ".mishkah-stats"


def test_archive_starts_fresh_and_restore_brings_output_back(tmp_path):
    with _client(tmp_path) as c:
        for i in range(2):
            c.put(f"/api/output/e{i}", json={"entry": _entry(i, "mtcars")})
        c.put("/api/project/autosave", json={"path": str(tmp_path / "auto.mishkah")})
    with _client(tmp_path) as c:  # next launch
        res = c.post("/api/output/archive").json()
        assert res["archived"] == 2
        assert res["autosavePaused"] == str(tmp_path / "auto.mishkah")
        assert c.get("/api/output").json()["entries"] == []
        assert c.get("/api/project/autosave").json()["path"] is None
        assert c.get("/api/output/archive").json() == {"count": 2}
        c.put("/api/output/n0", json={"entry": _entry(9, "mtcars", title="New")})
        entries = c.post("/api/output/archive/restore").json()["entries"]
        assert [e["id"] for e in entries] == ["e0", "e1", "n0"]  # earlier output first
        assert c.get("/api/output/archive").json() == {"count": 0}
        assert c.get("/api/project/autosave").json()["path"] == str(tmp_path / "auto.mishkah")


def test_archive_keeps_earlier_sessions_and_can_be_deleted(tmp_path):
    with _client(tmp_path) as c:
        c.put("/api/output/e0", json={"entry": _entry(0, "mtcars")})
        assert c.post("/api/output/archive").json() == {"archived": 1, "autosavePaused": None}
        c.put("/api/output/e1", json={"entry": _entry(1, "mtcars")})
        assert c.post("/api/output/archive").json()["archived"] == 1
        assert c.post("/api/output/archive").json()["archived"] == 0  # an empty launch adds nothing
        assert c.get("/api/output/archive").json() == {"count": 2}
        assert c.delete("/api/output/archive").json() == {"deleted": 2}
        assert c.post("/api/output/archive/restore").json()["entries"] == []


def test_datasets_nothing_uses_are_named_and_saved_only_when_asked(tmp_path):
    def saved_ids(raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            return [d["id"] for d in json.loads(zf.read("manifest.json"))["datasets"]]

    with _client(tmp_path / "src") as c:
        m = c.app.state.datasets
        nothing = c.get("/api/project/contents").json()
        assert nothing == {"empty": True, "used": [], "unused": []}
        used = m.register_dataframe(pd.DataFrame({"x": [1.0, 2.0]}), "used")
        sample = m.register_dataframe(pd.DataFrame({"x": [1.0]}), "used_sample", {"x": {"label": "Dose"}})
        private = m.register_dataframe(pd.DataFrame({"x": [3.0]}), "private")
        assert c.get("/api/project/contents").json()["empty"] is False  # data alone can be saved
        c.put("/api/output/a", json={"entry": _entry(1, used)})
        c.put("/api/output/b", json={"entry": _entry(2, "mtcars")})
        contents = c.get("/api/project/contents").json()
        assert contents["used"] == [used, "mtcars"]
        assert contents["unused"] == [{"id": private, "label": m._label_for(private), "n": 1},
                                      {"id": sample, "label": m._label_for(sample), "n": 1}]
        # Nothing is included without being asked for; a bundled or unknown id is ignored.
        assert saved_ids(c.get("/api/project/export").content) == [used, "mtcars"]
        raw = c.get("/api/project/export", params={"include": [sample, "no_such"]}).content
        assert saved_ids(raw) == [used, "mtcars", sample]
    with _client(tmp_path / "dst") as c:
        opened = c.post("/api/project/import", files={"file": ("p.mishkah", raw)}).json()["datasets"]
        m = c.app.state.datasets
        assert m.get_df(opened[sample])["x"].tolist() == [1.0]
        assert m.variable_metadata(opened[sample])["x"]["label"] == "Dose"


@pytest.mark.parametrize("what", ["notes", "table", "report"])
def test_a_project_without_results_or_data_can_still_have_something_to_save(tmp_path, what):
    with _client(tmp_path) as c:
        m = c.app.state.datasets
        if what == "notes":
            c.put("/api/project/notes", json={"notes": "Plan"})
        elif what == "table":
            m.upsert_typed_table({"id": "t_1", "name": "T", "table": {"kind": "column"}})
        else:
            m.upsert_report({"id": "r_1", "title": "R", "blocks": []})
        assert c.get("/api/project/contents").json()["empty"] is False


def test_autosave_leaves_unused_datasets_out_without_asking(tmp_path):
    import project

    with _client(tmp_path / "data") as c:
        m = c.app.state.datasets
        m.register_dataframe(pd.DataFrame({"x": [1.0]}), "private")
        target = tmp_path / "auto.mishkah"
        assert c.put("/api/project/autosave", json={"path": str(target)}).status_code == 200
        project.write_autosave(m)
        with zipfile.ZipFile(target) as zf:
            assert json.loads(zf.read("manifest.json"))["datasets"] == []


# --- built-in datasets: edits are saved with the project ------------------------

def _edit_mtcars(c, label="Miles per gallon (US)"):
    m = c.app.state.datasets
    m.replace_dataframe("mtcars", m.get_df("mtcars").assign(kpl=lambda d: (d.mpg * 0.425).round(3)),
                        extra=m.variable_metadata("mtcars"))
    m.update_variables("mtcars", [{"name": "mpg", "label": label}])
    return m.get_df("mtcars")


def _open(c, raw):
    r = c.post("/api/project/import", files={"file": ("p.mishkah", raw, "application/zip")})
    assert r.status_code == 200, r.text
    return r.json()


def test_every_built_in_dataset_starts_as_its_original(tmp_path):
    with _client(tmp_path) as c:
        m = c.app.state.datasets
        assert [d for d in sorted(m.builtin_names) if not m.builtin_is_original(d)] == []


def test_an_edited_built_in_dataset_is_saved_with_its_data(tmp_path):
    with _client(tmp_path / "src") as c:
        edited = _edit_mtcars(c)
        c.put("/api/output/a", json={"entry": _entry(1, "mtcars")})
        raw = c.get("/api/project/export").content
    names = set(zipfile.ZipFile(io.BytesIO(raw)).namelist())
    assert "datasets/mtcars.parquet" in names
    with _client(tmp_path / "dst") as c:
        body = _open(c, raw)
        assert body["datasets"]["mtcars"] == "mtcars" and body["missing_builtin"] == []
        m = c.app.state.datasets
        pd.testing.assert_frame_equal(m.get_df("mtcars"), edited, check_dtype=False)
        meta = {v["name"]: v for v in m.meta("mtcars")["variables"]}
        assert meta["mpg"]["label"] == "Miles per gallon (US)"
        assert body["entries"][0]["datasetId"] == "mtcars"


def test_a_built_in_dataset_with_edited_definitions_only_gets_them_back(tmp_path):
    with _client(tmp_path / "src") as c:
        c.app.state.datasets.update_variables("mtcars", [{"name": "mpg", "label": "Fuel economy", "measure": "ordinal"}])
        c.put("/api/output/a", json={"entry": _entry(1, "mtcars")})
        raw = c.get("/api/project/export").content
    assert "datasets/mtcars.parquet" not in set(zipfile.ZipFile(io.BytesIO(raw)).namelist())
    with _client(tmp_path / "dst") as c:
        _open(c, raw)
        meta = {v["name"]: v for v in c.app.state.datasets.meta("mtcars")["variables"]}
        assert meta["mpg"]["label"] == "Fuel economy" and meta["mpg"]["measure"] == "ordinal"


def test_opening_never_overwrites_a_built_in_dataset_edited_in_this_session(tmp_path):
    with _client(tmp_path / "src") as c:
        c.put("/api/output/a", json={"entry": _entry(1, "mtcars")})
        pristine_project = c.get("/api/project/export").content
        _edit_mtcars(c)
        edited_project = c.get("/api/project/export").content
    with _client(tmp_path / "dst") as c:
        m = c.app.state.datasets
        mine = m.get_df("mtcars").assign(mpg=lambda d: d.mpg + 1)
        m.replace_dataframe("mtcars", mine, extra=m.variable_metadata("mtcars"))
        for raw, has_kpl in ((edited_project, True), (pristine_project, False)):
            body = _open(c, raw)
            new_id = body["datasets"]["mtcars"]
            assert new_id != "mtcars"
            assert ("kpl" in m.get_df(new_id).columns) is has_kpl
            assert body["entries"][0]["datasetId"] == new_id
            pd.testing.assert_frame_equal(m.get_df("mtcars"), mine, check_dtype=False)  # left as it was
        pristine = m.get_df(body["datasets"]["mtcars"])
        pd.testing.assert_frame_equal(pristine, m.builtin_original_df("mtcars"), check_dtype=False)


def test_an_edited_built_in_dataset_the_app_lacks_is_still_opened(tmp_path):
    with _client(tmp_path / "src") as c:
        edited = _edit_mtcars(c)
        c.put("/api/output/a", json={"entry": _entry(1, "mtcars")})
        raw = c.get("/api/project/export").content
    with _client(tmp_path / "dst") as c:
        m = c.app.state.datasets
        m.builtin_names.discard("mtcars")
        m.conn.execute('DROP TABLE "mtcars"')
        body = _open(c, raw)
        assert body["missing_builtin"] == []
        pd.testing.assert_frame_equal(m.get_df(body["datasets"]["mtcars"]), edited, check_dtype=False)

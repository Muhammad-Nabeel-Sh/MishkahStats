"""Project files keep case settings and notes, autosave, and verify they reproduce (project.py).

The Phase 1 exit test: a saved session reopened in a fresh store re-runs to
identical numbers, and a changed dataset is reported as differing.
"""

import io
import zipfile

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import project
import r_bridge
from analyzer import analyze
from main import create_app

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


def _client(path):
    return TestClient(create_app(data_dir=str(path)), base_url="http://127.0.0.1")


def _session(c):
    m = c.app.state.datasets
    rng = np.random.default_rng(5)
    df = pd.DataFrame({"y": rng.normal(1, 1, 80).round(4), "x": rng.normal(0, 1, 80).round(4),
                       "g": np.repeat(["a", "b"], 40)})
    did = m.register_dataframe(df, "study", {})
    runs = [("one_sample_ttest", {"dv": "y", "mu": 0}),
            ("r_linear_model", {"dv": "y", "factors": ["g"], "covariates": ["x"]}),
            ("r_linear_model", {"dv": "y", "covariates": ["x"], "save_fitted": True})]
    for i, (test_id, params) in enumerate(runs):
        res = analyze(test_id, did, params, m)
        c.put(f"/api/output/e{i}", json={"entry": {"id": f"e{i}", "ts": i, "title": test_id, "datasetId": did,
                                                   "testId": test_id, "params": params, "result": res}})
    return m, did


def test_a_reopened_project_reproduces_identical_numbers(tmp_path):
    with _client(tmp_path / "src") as c:
        _, did = _session(c)
        c.put("/api/project/notes", json={"notes": "Primary analysis, pre-registered."})
        raw = c.get("/api/project/export").content
    with _client(tmp_path / "dst") as c:
        r = c.post("/api/project/import", files={"file": ("p.mishkah", raw)})
        assert r.status_code == 200 and r.json()["notes"] == "Primary analysis, pre-registered."
        report = c.post("/api/project/verify").json()
        statuses = [e["status"] for e in report["entries"]]
        assert statuses == ["identical", "identical", "skipped"]
        assert c.get("/api/project/notes").json()["notes"] == "Primary analysis, pre-registered."


def test_a_changed_dataset_is_reported_as_differing(tmp_path):
    with _client(tmp_path) as c:
        m, did = _session(c)
        assert m.update_cells(did, [{"row": 1, "values": {0: 99.0}}])  # first data row, column y
        report = c.post("/api/project/verify").json()
        assert report["entries"][0]["status"] == "differs"
        assert report["counts"]["differs"] >= 1


def test_case_settings_travel_with_the_project(tmp_path):
    with _client(tmp_path / "src") as c:
        m, did = _session(c)
        m.set_state(did, "select", "x > 0")
        m.set_state(did, "split", "g")
        raw = c.get("/api/project/export").content
    with _client(tmp_path / "dst") as c:
        new = c.post("/api/project/import", files={"file": ("p.mishkah", raw)}).json()["datasets"][did]
        m = c.app.state.datasets
        assert m.get_state(new, "select") == "x > 0" and m.get_state(new, "split") == "g"
        assert m.get_state(new, "weight") == ""


def test_autosave_keeps_the_chosen_file_current(tmp_path, monkeypatch):
    monkeypatch.setattr(project, "AUTOSAVE_DELAY", 0.0)
    target = tmp_path / "work.mishkah"
    with _client(tmp_path / "store") as c:
        assert c.put("/api/project/autosave", json={"path": str(target.with_suffix(".zip"))}).status_code == 400
        assert c.put("/api/project/autosave", json={"path": str(target)}).json()["path"] == str(target)
        assert target.exists()
        _session(c)
        project._AUTOSAVE_TIMER[0].join(timeout=30)
        names = zipfile.ZipFile(io.BytesIO(target.read_bytes())).namelist()
        assert "output.json" in names and any(n.endswith(".parquet") for n in names)
        assert c.put("/api/project/autosave", json={"path": None}).json()["path"] is None

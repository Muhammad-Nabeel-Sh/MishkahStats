"""Report builder documents: /api/reports and their place in .mishkah (routers/report.py, project.py)."""

import base64
import io
import zipfile

from fastapi.testclient import TestClient

from main import create_app

PNG = base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000002000000020802000000fdd49a73"
    "0000001649444154789c63f8cfc0f01f0c18c0c0c0c0f01f0c1800004c0bf9c5d1aa1e8b0000000049454e44ae426082")).decode()


def _client(path):
    return TestClient(create_app(data_dir=str(path)), base_url="http://127.0.0.1")


def _doc(dataset_id="mtcars"):
    return {
        "id": "main", "version": 1, "title": "Trial report", "templateId": "apa",
        "blocks": [
            {"kind": "heading", "id": "h1", "level": 1, "text": "Results"},
            {"kind": "text", "id": "t1", "text": "Participants were **randomised**."},
            {"kind": "table", "id": "tb1", "caption": "Baseline", "columns": [{"name": "x"}], "rows": [[1.5]],
             "source": {"kind": "output", "label": "t-test", "testId": "one_sample_ttest",
                        "datasetId": dataset_id, "params": {"dv": "mpg"}}},
            {"kind": "figure", "id": "f1", "caption": "Curves", "png": PNG, "widthIn": 5, "heightIn": 3,
             "source": {"kind": "figure", "label": "figure"}},
        ],
    }


def test_reports_crud_survives_restart(tmp_path):
    with _client(tmp_path) as c:
        assert c.get("/api/reports").json() == {"reports": []}
        assert c.put("/api/reports/main", json={"doc": _doc()}).json() == {"id": "main"}
        edited = _doc()
        edited["title"] = "Edited"
        c.put("/api/reports/main", json={"doc": edited})
        c.put("/api/reports/second", json={"doc": {**_doc(), "id": "x", "title": "Second"}})
    with _client(tmp_path) as c:
        reports = c.get("/api/reports").json()["reports"]
        assert [r["id"] for r in reports] == ["main", "second"]  # the URL's id wins
        assert reports[0]["title"] == "Edited"
        assert reports[0]["blocks"][3]["png"] == PNG
        c.delete("/api/reports/second")
        assert [r["id"] for r in c.get("/api/reports").json()["reports"]] == ["main"]


def test_report_rejects_bad_ids_and_shapes(tmp_path):
    with _client(tmp_path) as c:
        assert c.put("/api/reports/bad%20id", json={"doc": _doc()}).status_code == 400
        assert c.put("/api/reports/ok", json={"doc": {"blocks": "nope"}}).status_code == 400


def test_project_carries_reports_with_figures_as_files(tmp_path):
    with _client(tmp_path / "a") as c:
        c.put("/api/reports/main", json={"doc": _doc()})
        raw = c.get("/api/project/export").content
    z = zipfile.ZipFile(io.BytesIO(raw))
    assert "reports/media/01-004.png" in z.namelist()
    assert PNG not in z.read("reports.json").decode("utf-8")  # the PNG is not inlined twice
    with _client(tmp_path / "b") as c:
        c.put("/api/reports/old", json={"doc": {**_doc(), "title": "Replaced"}})
        res = c.post("/api/project/import", files={"file": ("p.mishkah", raw, "application/zip")}).json()
        assert [r["id"] for r in res["reports"]] == ["main"]
        doc = c.get("/api/reports").json()["reports"][0]
        assert doc["blocks"][3]["png"] == PNG and "media" not in doc["blocks"][3]
        assert doc["blocks"][2]["source"]["datasetId"] == "mtcars"


def test_old_projects_without_reports_open_with_none(tmp_path):
    with _client(tmp_path / "a") as c:
        raw = c.get("/api/project/export").content
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(buf, "w") as dst:
        for name in src.namelist():
            if name != "reports.json":
                dst.writestr(name, src.read(name))
    with _client(tmp_path / "b") as c:
        c.put("/api/reports/main", json={"doc": _doc()})
        c.post("/api/project/import", files={"file": ("p.mishkah", buf.getvalue(), "application/zip")})
        assert c.get("/api/reports").json()["reports"] == []

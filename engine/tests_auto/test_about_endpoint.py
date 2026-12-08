"""GET /api/about reports the app, Python and R versions for the About screen."""

import json
import platform

import pytest
from fastapi.testclient import TestClient

import provenance
from main import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    app = create_app(data_dir=str(tmp_path_factory.mktemp("about_data")))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def test_about_reports_versions(client):
    r = client.get("/api/about")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"app_version", "git_sha", "python_version", "r_version", "r_snapshot"}
    assert body["app_version"] == provenance.APP_VERSION
    assert body["python_version"] == platform.python_version()
    lock = json.loads((provenance.ENGINE_DIR / "r" / "r-lock.json").read_text(encoding="utf-8"))
    assert body["r_snapshot"] == lock["snapshot"]
    assert body["r_version"] is None or isinstance(body["r_version"], str)

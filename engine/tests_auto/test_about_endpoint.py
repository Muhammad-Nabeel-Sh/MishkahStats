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


def test_a_slow_r_is_asked_once(monkeypatch):
    # R that hangs must not leave a stuck thread behind on every About call.
    import threading

    from routers import health

    calls = []
    release = threading.Event()

    def slow_r():
        calls.append(1)
        release.wait(5)
        return "4.4.1"

    monkeypatch.setattr(provenance, "r_version", slow_r)
    monkeypatch.setattr(health, "_r_future", None)
    assert health._r_version_limited(0.05) is None
    assert health._r_version_limited(0.05) is None
    assert len(calls) == 1
    release.set()
    assert health._r_version_limited(2) == "4.4.1"
    assert health._r_version_limited(0.01) == "4.4.1"  # kept
    assert len(calls) == 1


def test_a_failed_r_lookup_is_tried_again(monkeypatch):
    from routers import health

    def broken():
        raise RuntimeError("R crashed")

    monkeypatch.setattr(provenance, "r_version", broken)
    monkeypatch.setattr(health, "_r_future", None)
    assert health._r_version_limited(1) is None
    monkeypatch.setattr(provenance, "r_version", lambda: "4.4.1")
    assert health._r_version_limited(1) == "4.4.1"

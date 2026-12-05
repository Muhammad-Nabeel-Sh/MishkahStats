"""Engine request guard: token, Origin allow-list and Host check (security.py).

These are the regression tests for the "any web page can run code through the
localhost engine" hole: a foreign origin, a rebinding host, or a missing token
must never reach a route such as /api/script/run.
"""

import pytest
from fastapi.testclient import TestClient

from main import create_app
from security import TOKEN_ENV, take_token

TOKEN = "s3cret-token"
LOCAL = "http://127.0.0.1"
SCRIPT = {"code": "print('pwned')", "language": "python"}


@pytest.fixture(scope="module")
def secured(tmp_path_factory):
    app = create_app(data_dir=str(tmp_path_factory.mktemp("sec")), token=TOKEN)
    with TestClient(app, base_url=LOCAL) as c:
        yield c


@pytest.fixture(scope="module")
def devmode(tmp_path_factory):
    app = create_app(data_dir=str(tmp_path_factory.mktemp("sec_dev")))
    with TestClient(app, base_url=LOCAL) as c:
        yield c


def auth(**extra):
    return {"Authorization": f"Bearer {TOKEN}", **extra}


def test_token_required(secured):
    assert secured.get("/health").status_code == 401
    assert secured.post("/api/script/run", json=SCRIPT).status_code == 401


def test_wrong_token_rejected(secured):
    r = secured.get("/health", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_valid_token_accepted(secured):
    assert secured.get("/health", headers=auth()).status_code == 200


def test_tauri_origin_accepted(secured):
    r = secured.get("/health", headers=auth(Origin="http://tauri.localhost"))
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://tauri.localhost"


def test_foreign_origin_rejected_even_with_token(secured):
    r = secured.post("/api/script/run", json=SCRIPT, headers=auth(Origin="https://evil.example"))
    assert r.status_code == 403


def test_simple_cross_site_post_rejected_in_dev_mode(devmode):
    # A "simple" request (text/plain, no preflight) from a web page still
    # carries Origin, so it is stopped before the route runs.
    r = devmode.post(
        "/api/script/run",
        content=b'{"code": "print(1)"}',
        headers={"Origin": "https://evil.example", "Content-Type": "text/plain"},
    )
    assert r.status_code == 403


def test_preflight_from_foreign_origin_rejected(devmode):
    r = devmode.options(
        "/api/script/run",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 403


def test_dns_rebinding_host_rejected(devmode):
    r = devmode.get("/health", headers={"Host": "attacker.example:8765"})
    assert r.status_code == 403


def test_dev_mode_allows_vite_origin_and_local_clients(devmode):
    assert devmode.get("/health").status_code == 200
    assert devmode.get("/health", headers={"Origin": "http://localhost:1420"}).status_code == 200


def test_take_token_clears_environment(monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, " abc ")
    assert take_token() == "abc"
    import os

    assert TOKEN_ENV not in os.environ


def test_take_token_reads_the_name_used_before_the_rename(monkeypatch):
    import os

    from security import OLD_TOKEN_ENV

    monkeypatch.delenv(TOKEN_ENV, raising=False)
    monkeypatch.setenv(OLD_TOKEN_ENV, "xyz")
    assert take_token() == "xyz"
    assert OLD_TOKEN_ENV not in os.environ

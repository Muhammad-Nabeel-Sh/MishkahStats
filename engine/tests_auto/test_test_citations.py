"""References served for a test's methods paragraph."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from analyzer import TEST_REGISTRY

ENGINE = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from main import create_app

    # Pure read-only route: no lifespan, so no engine warm-up cost.
    data_dir = tmp_path_factory.mktemp("test_citations_api")
    app = create_app(data_dir=str(data_dir))
    yield TestClient(app, base_url="http://127.0.0.1")


def test_known_test_returns_its_references(client):
    r = client.get("/api/tests/mann_whitney/citations")
    assert r.status_code == 200
    assert any(c.startswith("Mann HB, Whitney DR.") for c in r.json()["citations"])


def test_unknown_test_returns_empty_list(client):
    r = client.get("/api/tests/no_such_test/citations")
    assert r.status_code == 200 and r.json() == {"citations": []}


def test_every_key_is_a_registered_test():
    data = json.loads((ENGINE / "data/test_citations.json").read_text(encoding="utf-8"))
    # Module tests ("mod_*") register at run time, not in TEST_REGISTRY.
    assert {k for k in data if not k.startswith("mod_")} <= set(TEST_REGISTRY)
    assert all(isinstance(v, list) and all(isinstance(c, str) and c for c in v)
               for v in data.values())

"""Tests for the R meta-analysis bridge (Phase 1).

These run without R installed: endpoints that need R assert the graceful 503
path, while catalog/script/format behaviour is exercised directly.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import r_bridge
from main import create_app

ENGINE_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("meta_api")
    app = create_app(data_dir=str(data_dir))
    with TestClient(app) as c:
        yield c


def _r_available() -> bool:
    return bool(r_bridge.r_health().get("r_available"))


def test_r_health_shape(client):
    r = client.get("/api/r/health")
    assert r.status_code == 200
    body = r.json()
    assert "r_available" in body
    assert isinstance(body.get("expected_packages"), list)
    assert "metafor" in body["expected_packages"]


def test_meta_methods_catalog(client):
    r = client.get("/api/meta/methods")
    assert r.status_code == 200
    body = r.json()
    mode_ids = {m["id"] for m in body["input_modes"]}
    assert {"effect_ci", "events_total", "mean_sd_2", "proportion", "rate", "generic"} <= mode_ids
    assert {a["id"] for a in body["analyses"]} >= {"pool", "heterogeneity", "subgroup", "metareg", "bias", "sensitivity", "tsa"}
    # every mode advertises at least one measure
    for m in body["input_modes"]:
        assert m["measures"], m["id"]


def test_dispatch_files_present():
    assert (ENGINE_DIR / "r_scripts" / "dispatch.R").exists()
    assert (ENGINE_DIR / "r_scripts" / "meta_analysis.R").exists()
    assert (ENGINE_DIR / "r" / "manifest.json").exists()


def test_r_script_export_embeds_action():
    script = r_bridge.r_source("pool", {"measure": "OR", "model": "random"})
    assert "dispatch_action" in script
    assert '"action": "pool"' in script
    assert "Rscript --vanilla" in script


def test_manifest_lists_core_packages():
    manifest = json.loads((ENGINE_DIR / "r" / "manifest.json").read_text(encoding="utf-8"))
    names = {p["name"] for p in manifest["packages"]}
    assert {"metafor", "meta", "netmeta", "mada", "jsonlite"} <= names


def test_convert_unknown_measure_is_400_or_503(client):
    r = client.post(
        "/api/meta/convert",
        json={"measure": "NOPE", "data": {"ai": [10], "bi": [40], "ci": [15], "di": [35]}},
    )
    # Without R: 503. With R: the unsupported measure surfaces as 400.
    assert r.status_code in (400, 503)


def test_compute_unknown_analysis_is_400(client):
    r = client.post("/api/meta/compute", json={"analysis": "does_not_exist"})
    assert r.status_code == 400


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_pool_computes_with_r(client):  # pragma: no cover - requires R
    data = {
        "label": ["A", "B", "C", "D"],
        "effect": [1.20, 0.85, 1.45, 0.95],
        "ci_low": [1.05, 0.70, 1.15, 0.80],
        "ci_high": [1.38, 1.04, 1.83, 1.13],
    }
    r = client.post(
        "/api/meta/compute",
        json={"analysis": "pool", "measure": "HR", "data": data, "model": "random", "method": "REML"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["r_result"]["k"] == 4
    assert body["result"]["blocks"]
    assert any(b["type"] == "figure" for b in body["result"]["blocks"])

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
    with TestClient(app, base_url="http://127.0.0.1") as c:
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


def test_installed_versions_covers_every_manifest_package():
    """r_health() reports a manifest package as missing unless dispatch.R's
    version scan asks for it, and the Meta-Analysis page then shows "R runtime
    not available" on a complete install (elliptic and contfrac did this)."""
    import re

    manifest = json.loads((ENGINE_DIR / "r" / "manifest.json").read_text(encoding="utf-8"))
    names = {p["name"] for p in manifest["packages"]}
    src = (ENGINE_DIR / "r_scripts" / "dispatch.R").read_text(encoding="utf-8")
    body = src[src.index(".scan_installed_versions <- function()"):]
    body = body[:body.index("installed.packages()")]
    wanted = set(re.findall(r'"([A-Za-z0-9.]+)"', body))
    assert sorted(names - wanted) == []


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

@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_study_intervals_follow_the_confidence_level(client):  # pragma: no cover - requires R
    # metafor keeps the error rate in fit$level (0.05), not 95. Reading it as a
    # percentage drew every study's interval about 0.0001 wide and labelled the
    # pooled interval "0% CI". Each study's 95% interval must give back the
    # interval it was entered with (to rounding), and the labels the level.
    data = {
        "label": ["A", "B", "C", "D"],
        "effect": [1.20, 0.85, 1.45, 0.95],
        "ci_low": [1.05, 0.70, 1.15, 0.80],
        "ci_high": [1.38, 1.04, 1.83, 1.13],
    }

    def run(level):
        r = client.post(
            "/api/meta/compute",
            json={"analysis": "pool", "measure": "HR", "data": data,
                  "model": "random", "method": "REML", "level": level},
        )
        assert r.status_code == 200, r.text
        return r.json()

    body = run(95)
    ps = body["r_result"]["per_study"]
    for lo, hi, want_lo, want_hi in zip(ps["display_ci_low"], ps["display_ci_high"],
                                        data["ci_low"], data["ci_high"]):
        assert abs(lo - want_lo) < 0.01 and abs(hi - want_hi) < 0.01
    assert body["r_result"]["conf_level"] == pytest.approx(95)
    tables = [b for b in body["result"]["blocks"] if b["type"] == "table"]
    text = json.dumps(tables)
    assert "95% CI" in text and "0% CI" not in text.replace("95% CI", "")

    # A 90% interval is narrower; the studies' SEs (from their 95% intervals)
    # and so the pooled estimate do not change with the level asked for.
    narrow = run(90)
    assert narrow["r_result"]["conf_level"] == pytest.approx(90)
    nps = narrow["r_result"]["per_study"]
    assert nps["display_ci_low"][0] > ps["display_ci_low"][0]
    assert nps["se"] == pytest.approx(ps["se"])
    assert narrow["r_result"]["estimate"] == pytest.approx(body["r_result"]["estimate"])
    assert narrow["r_result"]["ci_low"] > body["r_result"]["ci_low"]
    assert "90% CI" in json.dumps(narrow["result"]["blocks"])


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_baujat_and_rve_compute(client):  # pragma: no cover - requires R
    data = {
        "label": ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"],
        "ai": [10, 12, 8, 15, 9, 11, 7, 13],
        "n1i": [50] * 8,
        "ci": [20, 18, 22, 10, 19, 20, 25, 17],
        "n2i": [50] * 8,
        "cluster": ["c1", "c1", "c2", "c2", "c3", "c3", "c4", "c4"],
    }
    for analysis, expect in (("baujat", "figure"), ("rve", "table")):
        r = client.post(
            "/api/meta/compute",
            json={"analysis": analysis, "measure": "OR", "data": data,
                  "model": "random", "method": "REML"},
        )
        assert r.status_code == 200, r.text
        types = [b["type"] for b in r.json()["result"]["blocks"]]
        assert expect in types

@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_phase4_nma_dta_dose_response(client):  # pragma: no cover - requires R
    nma = {
        "label": ["S1", "S2", "S3", "S4", "S5", "S6"],
        "treat1": ["A", "A", "B", "C", "B", "C"],
        "treat2": ["B", "C", "D", "D", "D", "B"],
        "TE": [0.1, 0.2, 0.15, 0.25, 0.05, 0.12],
        "seTE": [0.05, 0.06, 0.05, 0.07, 0.04, 0.05],
    }
    dta = {
        "label": ["A", "B", "C", "D", "E", "F"],
        "tp": [45, 40, 50, 35, 42, 38], "fp": [10, 15, 8, 12, 9, 14],
        "fn": [5, 10, 3, 8, 6, 9], "tn": [90, 85, 95, 80, 88, 86],
    }
    dr = {
        "label": ["A", "A", "A", "B", "B", "B", "C", "C", "C"],
        "dose": [0, 10, 20] * 3,
        "yi": [0, 0.2, 0.45, -0.1, 0.1, 0.3, 0.05, 0.15, 0.35],
        "se": [0.1, 0.11, 0.12, 0.09, 0.1, 0.11, 0.1, 0.11, 0.12],
    }
    for analysis, measure, data, expect in (
        ("nma", "OR", nma, "figure"),
        ("dta", "DTA", dta, "figure"),
        ("dose_response", "GEN", dr, "figure"),
    ):
        r = client.post("/api/meta/compute", json={
            "analysis": analysis, "measure": measure, "data": data,
            "model": "random", "method": "REML"})
        assert r.status_code == 200, r.text
        assert expect in [b["type"] for b in r.json()["result"]["blocks"]]


def test_phase5_rob_and_grade(client):
    rob = {
        "label": ["S1", "S2", "S3", "S4"],
        "d1": ["Low", "High", "Some concerns", "Low"],
        "d2": ["Low", "Low", "High", "No information"],
        "d3": ["Some concerns", "High", "Low", "Low"],
    }
    r = client.post("/api/meta/compute", json={"analysis": "rob", "data": rob})
    assert r.status_code == 200, r.text
    types = [b["type"] for b in r.json()["result"]["blocks"]]
    assert "table" in types
    # Native robvis images when R is available; Plotly figures otherwise.
    assert ("image" in types) or ("figure" in types)

    grade = {
        "label": ["Mortality", "MI"],
        "effect": ["RR 0.85", "RR 0.92"],
        "ci": ["0.72-1.00", "0.80-1.06"],
        "k": ["5", "4"], "certainty": ["Moderate", "Low"],
    }
    r = client.post("/api/meta/compute", json={"analysis": "grade", "data": grade})
    assert r.status_code == 200, r.text
    assert "table" in [b["type"] for b in r.json()["result"]["blocks"]]


def test_meta_catalog_lists_phase4_phase5():
    from main import create_app
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=tmp)
        with TestClient(app, base_url="http://127.0.0.1") as c:
            body = c.get("/api/meta/methods").json()
            ids = {a["id"] for a in body["analyses"]}
            assert {"nma", "dta", "dose_response", "rob", "grade"} <= ids

def test_revman_export_parse_roundtrip(client):
    events = {"label": ["A", "B"], "ai": [15, 18], "n1i": [50, 55],
              "ci": [10, 12], "n2i": [50, 55]}
    ex = client.post("/api/meta/revman/export", json={
        "analysis": "pool", "measure": "OR", "data": events}).json()
    assert ex["filename"].endswith(".csv")
    assert "Experimental events" in ex["csv"]
    parsed = client.post("/api/meta/revman/parse", json={"csv": ex["csv"]}).json()
    assert parsed["mode"] == "events_total"
    assert parsed["n"] == 2
    assert parsed["data"]["ai"] == ["15", "18"]

    gen = {"label": ["X", "Y"], "yi": [0.2, -0.1], "se": [0.05, 0.07]}
    ex2 = client.post("/api/meta/revman/export", json={
        "analysis": "pool", "measure": "GEN", "data": gen}).json()
    p2 = client.post("/api/meta/revman/parse", json={"csv": ex2["csv"]}).json()
    assert p2["mode"] == "generic"


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_robvis_plot_file(client):  # pragma: no cover - requires R
    rob = {
        "label": ["S1", "S2", "S3", "S4"],
        "d1": ["Low", "High", "Some concerns", "Low"],
        "d2": ["Low", "Low", "High", "Some concerns"],
        "d3": ["Some concerns", "High", "Low", "Low"],
        "d4": ["Low", "Some concerns", "Low", "High"],
        "d5": ["Low", "Low", "Some concerns", "Low"],
    }
    r = client.post("/api/r/file", json={
        "action": "rob_plot", "params": {"tool": "ROB2", "data": rob}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"].endswith(".png")
    assert body["mime"] == "image/png"
    assert len(body["base64"]) > 1000

def test_meta_catalog_mode_analysis_consistency():
    from main import create_app
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(data_dir=tmp)
        with TestClient(app, base_url="http://127.0.0.1") as c:
            body = c.get("/api/meta/methods").json()
            modes = {m["id"]: m for m in body["input_modes"]}
            analyses = {a["id"] for a in body["analyses"]}
            for m in body["input_modes"]:
                assert m.get("default_analysis") in analyses, m["id"]
            for a in body["analyses"]:
                if a.get("mode"):
                    assert a["mode"] in modes, a["id"]


def test_r_actions_read_request_fields_with_exact_lookups():
    """R's ``$`` partially matches list names: ``params$oe`` returned ``oeciwidth``
    when ``oe`` was not sent. Request fields must be read as ``params[["name"]]``."""
    import re

    offenders = []
    for path in sorted((ENGINE_DIR / "r_scripts").glob("*.R")):
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if re.search(r"\bparams\$", code):
                offenders.append(f"{path.name}:{i}")
    assert offenders == []

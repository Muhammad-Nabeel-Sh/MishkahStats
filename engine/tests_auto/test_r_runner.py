"""Phase R1 infrastructure tests: dispatcher registry, R runner, generic endpoints.

R-dependent cases skip when the bundled runtime is absent so the default CI
engine job stays green; the dedicated ``r-meta`` CI job runs them for real.
"""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import r_bridge
from main import create_app
from r_runner import collect_data, make_r_test


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("r_runner_api")
    app = create_app(data_dir=str(data_dir))
    with TestClient(app) as c:
        yield c


def _r_available() -> bool:
    return bool(r_bridge.r_health().get("r_available"))


# ── pure-Python adapter behaviour ───────────────────────────────────────────

def test_collect_data_serializes_columns():
    df = pd.DataFrame({"e": [1.2, 0.9], "lo": [1.0, 0.7], "hi": [1.4, 1.1], "lab": ["A", "B"]})
    params = {"effect": "e", "ci_low": "lo", "ci_high": "hi", "label": "lab", "measure": "OR"}
    data = collect_data(df, params, ["label", "effect", "ci_low", "ci_high"])
    assert data["effect"] == [1.2, 0.9]
    assert data["label"] == ["A", "B"]
    # option fields are not part of the data payload
    assert "measure" not in data


def test_collect_data_missing_column_raises():
    df = pd.DataFrame({"e": [1.0]})
    with pytest.raises(ValueError):
        collect_data(df, {"effect": "nope"}, ["effect"])


def test_collect_data_data_map_renames():
    df = pd.DataFrame({"x": [1, 2]})
    data = collect_data(df, {"effect": "x"}, ["effect"], data_map={"effect": "yi"})
    assert data == {"yi": [1, 2]}


def test_make_r_test_reports_runtime_error(monkeypatch):
    from r_bridge import RNotAvailable

    def boom(*_a, **_k):
        raise RNotAvailable("no R")

    monkeypatch.setattr("r_runner.r_bridge.run_r", boom)
    run = make_r_test("pool", roles=["effect"], options=[])
    out = run(pd.DataFrame({"e": [1.0]}), "ds", effect="e")
    assert out["blocks"][0]["type"] == "error"
    assert "unavailable" in out["blocks"][0]["content"].lower()


# ── registry / endpoint wiring ──────────────────────────────────────────────

def test_registry_includes_r_meta_pool(client):
    tests = client.get("/api/tests").json()
    ids = {t["id"]: t for t in tests}
    assert "r_meta_pool" in ids
    assert ids["r_meta_pool"]["kind"] == "r"


def test_grouped_workflow_has_evidence_synthesis(client):
    grouped = client.get("/api/tests/grouped").json()
    mains = {g["main"] for g in grouped}
    assert "Evidence Synthesis" in mains
    ev = [g for g in grouped if g["main"] == "Evidence Synthesis"]
    assert any("r_meta_pool" in (g["tests"] or []) for g in ev)


def test_r_actions_endpoint_ok(client):
    r = client.get("/api/r/actions")
    assert r.status_code == 200
    assert isinstance(r.json().get("actions"), list)


def test_r_compute_requires_action(client):
    assert client.post("/api/r/compute", json={}).status_code == 400
    assert client.post("/api/r/file", json={}).status_code == 400


# ── end-to-end (requires R) ─────────────────────────────────────────────────

@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_r_actions_lists_pool(client):  # pragma: no cover - requires R
    actions = client.get("/api/r/actions").json()["actions"]
    assert "pool" in actions
    assert "convert_es" in actions


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_generic_r_compute(client):  # pragma: no cover - requires R
    r = client.post(
        "/api/r/compute",
        json={
            "action": "pool",
            "params": {
                "measure": "HR",
                "data": {
                    "label": ["A", "B", "C"],
                    "effect": [1.2, 0.9, 1.4],
                    "ci_low": [1.0, 0.7, 1.1],
                    "ci_high": [1.4, 1.1, 1.8],
                },
            },
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["result"]["k"] == 3


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_r_backed_test(client):  # pragma: no cover - requires R
    csv = "label,effect,ci_low,ci_high\nA,1.2,1.0,1.4\nB,0.9,0.7,1.1\nC,1.4,1.1,1.8\nD,1.0,0.85,1.2\n"
    imp = client.post(
        "/api/datasets/import",
        files={"file": ("meta.csv", csv, "text/csv")},
    )
    assert imp.status_code == 200, imp.text
    dataset_id = imp.json()["id"]
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_meta_pool",
                "dataset_id": dataset_id,
                "params": {
                    "label": "label",
                    "effect": "effect",
                    "ci_low": "ci_low",
                    "ci_high": "ci_high",
                    "measure": "OR",
                    "model": "random",
                    "method": "REML",
                    "level": 95,
                },
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["blocks"], body
        assert any(b["type"] == "figure" for b in body["blocks"])
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


# ── Phase R2: survival + clinical prediction ────────────────────────────────

SURVIVAL_IDS = [
    "r_cox_assumptions", "r_cox_time_varying", "r_cox_frailty", "r_finegray",
    "r_cause_specific", "r_rmst", "r_aft", "r_tdroc", "r_survival_curves",
]
PREDICTION_IDS = [
    "r_prediction_validate", "r_prediction_calibration", "r_decision_curve",
    "r_penalized_cox", "r_roc_compare",
]


def test_registry_includes_r2_tests(client):
    ids = {t["id"] for t in client.get("/api/tests").json()}
    assert set(SURVIVAL_IDS + PREDICTION_IDS) <= ids


def test_grouped_has_survival_and_prediction(client):
    grouped = client.get("/api/tests/grouped").json()
    by_main = {}
    for g in grouped:
        by_main.setdefault(g["main"], []).extend(g["tests"] or [])
    assert "r_survival_curves" in by_main.get("Advanced / Specialized", [])
    assert "r_decision_curve" in by_main.get("Prediction & Accuracy", [])


def _import_survival_dataset(client) -> str:
    import random

    random.seed(11)
    lines = ["time,status,group,age,bio,outcome,marker1,marker2,arm,cluster"]
    for i in range(120):
        t = round(random.uniform(1, 60), 1)
        s = 1 if random.random() < 0.6 else 0
        grp = random.choice(["A", "B"])
        age = round(random.gauss(60, 10), 1)
        bio = round(random.gauss(5, 1.5), 2)
        out = 1 if random.random() < 0.45 else 0
        m1 = round(random.gauss(0.5, 0.2), 3)
        m2 = round(random.gauss(0.5, 0.2), 3)
        arm = random.randint(0, 1)
        cl = random.randint(1, 10)
        lines.append(f"{t},{s},{grp},{age},{bio},{out},{m1},{m2},{arm},{cl}")
    csv = "\n".join(lines) + "\n"
    imp = client.post(
        "/api/datasets/import",
        files={"file": ("surv.csv", csv, "text/csv")},
    )
    assert imp.status_code == 200, imp.text
    return imp.json()["id"]


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_km_curves(client):  # pragma: no cover - requires R
    dataset_id = _import_survival_dataset(client)
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_survival_curves",
                "dataset_id": dataset_id,
                "params": {"time": "time", "status": "status", "group": "group"},
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "figure" for b in body["blocks"]), body
        assert any(b["type"] == "table" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_cox_assumptions(client):  # pragma: no cover - requires R
    dataset_id = _import_survival_dataset(client)
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_cox_assumptions",
                "dataset_id": dataset_id,
                "params": {"time": "time", "status": "status", "predictors": ["age", "bio"]},
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "table" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_decision_curve(client):  # pragma: no cover - requires R
    dataset_id = _import_survival_dataset(client)
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_decision_curve",
                "dataset_id": dataset_id,
                "params": {
                    "outcome": "outcome",
                    "predictors": ["age", "bio"],
                    "outcome_type": "binary",
                },
            },
        )
        assert r.status_code == 200, r.text
        assert any(b["type"] == "figure" for b in r.json()["blocks"])
    finally:
        client.delete(f"/api/datasets/{dataset_id}")

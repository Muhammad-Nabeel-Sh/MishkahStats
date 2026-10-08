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


# ── Phase R3: reporting / publication tables ────────────────────────────────

REPORTING_IDS = [
    "r_summary_table", "r_cross_table", "r_continuous_table",
    "r_univariate_regression", "r_regression_table", "r_survival_table",
]


def test_registry_includes_reporting_tests(client):
    ids = {t["id"] for t in client.get("/api/tests").json()}
    assert set(REPORTING_IDS) <= ids


def test_grouped_has_reporting(client):
    grouped = client.get("/api/tests/grouped").json()
    by_main = {}
    for g in grouped:
        by_main.setdefault(g["main"], []).extend(g["tests"] or [])
    assert "r_summary_table" in by_main.get("Reporting", [])
    assert "r_regression_table" in by_main.get("Reporting", [])


def test_grouped_has_tabulation(client):
    grouped = client.get("/api/tests/grouped").json()
    by_main = {}
    for g in grouped:
        by_main.setdefault(g["main"], []).extend(g["tests"] or [])
    assert "Tabulation" in by_main, "Tabulation section missing from the workflow tree"
    assert "tab_crosstab_2x2" in by_main["Tabulation"]
    assert "tab_diagnostic_accuracy" in by_main["Tabulation"]


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_report_compute_endpoint(client):  # pragma: no cover - requires R
    r = client.post(
        "/api/report/compute",
        json={
            "action": "summary_table",
            "params": {
                "data": {
                    "age": [61, 55, 70, 48, 66, 59, 72, 52],
                    "sex": ["F", "M", "F", "M", "F", "M", "F", "M"],
                    "strata": ["A", "B", "A", "B", "A", "B", "A", "B"],
                },
                "roles": {"variables": ["age", "sex"]},
                "add_p": True,
            },
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["result"]["blocks"]
    assert any(b["type"] == "table" for b in body["result"]["blocks"])


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_summary_table(client):  # pragma: no cover - requires R
    dataset_id = _import_survival_dataset(client)
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_summary_table",
                "dataset_id": dataset_id,
                "params": {
                    "variables": ["age", "bio", "group"],
                    "strata": "group",
                    "add_p": True,
                    "add_overall": True,
                },
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "table" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


# ── Phase R4: mixed models + missing data ───────────────────────────────────

MIXED_IDS = [
    "r_linear_mixed", "r_glmm", "r_mmrm", "r_gee", "r_ordinal_mixed",
    "r_emmeans_compare", "r_mixed_slopes", "r_mixed_influence",
    "r_mixed_diagnostics", "r_missing_patterns", "r_multiple_imputation",
]


def test_registry_includes_mixed_tests(client):
    ids = {t["id"] for t in client.get("/api/tests").json()}
    assert set(MIXED_IDS) <= ids


def test_grouped_has_mixed_models(client):
    grouped = client.get("/api/tests/grouped").json()
    by_main = {}
    for g in grouped:
        by_main.setdefault(g["main"], []).extend(g["tests"] or [])
    assert "Mixed Models" in by_main, "Mixed Models section missing"
    assert "r_linear_mixed" in by_main["Mixed Models"]
    assert "r_multiple_imputation" in by_main["Mixed Models"]


def _import_longitudinal_dataset(client) -> str:
    import random

    random.seed(21)
    lines = ["id,time,age,trt,y,ybin,yord,sex"]
    for i in range(1, 26):
        age = round(random.gauss(55, 8), 1)
        sex = random.choice(["F", "M"])
        trt = random.choice(["A", "B"])
        base = random.gauss(10, 2)
        for t in range(4):
            val = base + 0.8 * t + (1.5 if trt == "B" else 0) + random.gauss(0, 1)
            y = "" if random.random() < 0.08 else f"{val:.2f}"
            ybin = 1 if val > 12 else 0
            yord = min(3, max(1, int(round(val / 5))))
            lines.append(f"{i},{t},{age},{trt},{y},{ybin},{yord},{sex}")
    csv = "\n".join(lines) + "\n"
    imp = client.post("/api/datasets/import", files={"file": ("long.csv", csv, "text/csv")})
    assert imp.status_code == 200, imp.text
    return imp.json()["id"]


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_linear_mixed(client):  # pragma: no cover - requires R
    dataset_id = _import_longitudinal_dataset(client)
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_linear_mixed",
                "dataset_id": dataset_id,
                "params": {
                    "y": "y", "fixed": ["time", "age"], "random": ["time"],
                    "group": "id", "reml": True,
                },
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "figure" for b in body["blocks"]), body
        assert any(b["type"] == "table" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_multiple_imputation(client):  # pragma: no cover - requires R
    dataset_id = _import_longitudinal_dataset(client)
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_multiple_imputation",
                "dataset_id": dataset_id,
                "params": {
                    "outcome": "y", "predictors": ["time", "age", "trt"],
                    "model_type": "linear", "m": 3, "maxit": 3, "seed": 1,
                },
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "table" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


# ── Phase R5: psychometrics / SEM / IRT ─────────────────────────────────────

PSYCH_IDS = [
    "r_efa", "r_reliability", "r_item_analysis", "r_cfa", "r_sem",
    "r_growth", "r_irt", "r_dif",
]


def test_registry_includes_psych_tests(client):
    ids = {t["id"] for t in client.get("/api/tests").json()}
    assert set(PSYCH_IDS) <= ids


def test_grouped_has_psychometrics(client):
    grouped = client.get("/api/tests/grouped").json()
    by_main = {}
    for g in grouped:
        by_main.setdefault(g["main"], []).extend(g["tests"] or [])
    assert "Psychometrics" in by_main, "Psychometrics section missing"
    assert "r_efa" in by_main["Psychometrics"]
    assert "r_irt" in by_main["Psychometrics"]


def _import_psych_dataset(client) -> str:
    import random

    random.seed(31)
    n = 200
    f1 = [random.gauss(0, 1) for _ in range(n)]
    lines = ["x1,x2,x3,x4,x5,x6"]
    for i in range(n):
        vals = [round(f1[i] + random.gauss(0, 0.5), 3) for _ in range(6)]
        lines.append(",".join(str(v) for v in vals))
    csv = "\n".join(lines) + "\n"
    imp = client.post("/api/datasets/import", files={"file": ("psy.csv", csv, "text/csv")})
    assert imp.status_code == 200, imp.text
    return imp.json()["id"]


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_efa_and_reliability(client):  # pragma: no cover - requires R
    dataset_id = _import_psych_dataset(client)
    try:
        for test_id, params in [
            ("r_efa", {"variables": ["x1", "x2", "x3", "x4", "x5", "x6"], "nfactors": 1}),
            ("r_reliability", {"variables": ["x1", "x2", "x3", "x4", "x5", "x6"], "nfactors": 1}),
        ]:
            r = client.post(
                "/api/analyze",
                json={"test_id": test_id, "dataset_id": dataset_id, "params": params},
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert any(b["type"] in ("table", "figure") for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_cfa(client):  # pragma: no cover - requires R
    dataset_id = _import_psych_dataset(client)
    try:
        model = "F1 =~ x1 + x2 + x3\nF2 =~ x4 + x5 + x6"
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_cfa",
                "dataset_id": dataset_id,
                "params": {"variables": ["x1", "x2", "x3", "x4", "x5", "x6"], "model": model},
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "table" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


# ── Phase R6: causal inference ──────────────────────────────────────────────

CAUSAL_IDS = ["r_ps_match", "r_ps_weight", "r_aipw", "r_mediation", "r_did", "r_dag"]


def test_registry_includes_causal_tests(client):
    ids = {t["id"] for t in client.get("/api/tests").json()}
    assert set(CAUSAL_IDS) <= ids


def test_grouped_has_causal(client):
    grouped = client.get("/api/tests/grouped").json()
    by_main = {}
    for g in grouped:
        by_main.setdefault(g["main"], []).extend(g["tests"] or [])
    assert "Causal Inference" in by_main, "Causal Inference section missing"
    assert "r_ps_match" in by_main["Causal Inference"]
    assert "r_aipw" in by_main["Causal Inference"]


@pytest.mark.skipif(not _r_available(), reason="R runtime not available")
def test_analyze_ps_match(client):  # pragma: no cover - requires R
    import csv
    import io

    from datasets import EMBEDDED_DATASETS_DIR

    csv_text = (EMBEDDED_DATASETS_DIR / "lalonde.csv").read_text(encoding="utf-8")
    imp = client.post("/api/datasets/import", files={"file": ("lalonde.csv", csv_text, "text/csv")})
    assert imp.status_code == 200, imp.text
    dataset_id = imp.json()["id"]
    try:
        r = client.post(
            "/api/analyze",
            json={
                "test_id": "r_ps_match",
                "dataset_id": dataset_id,
                "params": {
                    "treatment": "treat", "outcome": "re78",
                    "covariates": ["age", "educ", "race", "married", "nodegree", "re74", "re75"],
                    "method": "nearest", "ratio": 1, "estimand": "ATT",
                },
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert any(b["type"] == "table" for b in body["blocks"]), body
        assert any(b["type"] == "figure" for b in body["blocks"]), body
    finally:
        client.delete(f"/api/datasets/{dataset_id}")

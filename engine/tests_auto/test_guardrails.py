"""Tests for validity guardrails and the analysis-readiness scan."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import guardrails
import readiness
from datasets import DatasetManager
from main import create_app


def codes(cautions: list[dict]) -> set[str]:
    return {c["code"] for c in cautions}


# ── guardrails ──────────────────────────────────────────────────────────────

def test_never_raises_on_junk():
    out = guardrails.check("whatever", pd.DataFrame({"a": [1, 2, 3]}), {"x": "a"})
    assert isinstance(out, list)
    assert guardrails.check("nope", pd.DataFrame()) == []


def test_ttest_unequal_variance():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "g": ["a"] * 8 + ["b"] * 40,
        "v": list(rng.normal(0, 1, 8)) + list(rng.normal(0, 8, 40)),
    })
    c = guardrails.check("independent_ttest", df, {"dv": "v", "group": "g"})
    assert "ttest.unequal_variance" in codes(c)
    action = next(x["action"] for x in c if x["code"] == "ttest.unequal_variance")
    assert action["test_id"] == "welch_ttest"


def test_anova_non_normal_small_groups():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({
        "g": ["a"] * 10 + ["b"] * 10 + ["c"] * 10,
        "v": list(rng.exponential(1, 10)) + list(rng.exponential(1, 10)) + list(rng.exponential(1, 10)),
    })
    c = guardrails.check("one_way_anova", df, {"dv": "v", "group": "g"})
    assert "anova.non_normal" in codes(c)


def test_chisq_small_expected():
    df = pd.DataFrame({"a": ["x", "x", "y", "y", "x"], "b": ["p", "q", "p", "q", "q"]})
    c = guardrails.check("chi_square_independence", df, {"col1": "a", "col2": "b"})
    assert "chisq.small_expected" in codes(c)


def test_logistic_epv():
    df = pd.DataFrame({"y": [1, 0, 0, 0, 0, 0, 0, 0, 0, 0], "x": list(range(10))})
    c = guardrails.check("logistic_regression", df, {"dv": "y", "predictor": "x"})
    assert "logistic.epv" in codes(c)


def test_cox_few_events_and_ph_hint():
    df = pd.DataFrame({"t": np.arange(10.0), "e": [1, 0, 0, 0, 0, 0, 0, 0, 0, 0]})
    c = guardrails.check("cox_regression", df, {"time_col": "t", "event_col": "e", "predictor": "t"})
    assert "cox.few_events" in codes(c)
    assert "cox.check_ph" in codes(c)


def test_generic_missing_and_constant():
    df = pd.DataFrame({"a": [1, None, None, None, None], "b": [3, 3, 3, 3, 3]})
    c = guardrails.check("pearson_correlation", df, {"x_col": "a", "y_col": "b"})
    assert "data.missing" in codes(c)
    assert "data.constant" in codes(c)


def test_poisson_overdispersion():
    rng = np.random.default_rng(3)
    x = np.arange(60.0)
    y = rng.negative_binomial(1, 0.3, 60).astype(float)  # heavily overdispersed
    df = pd.DataFrame({"x": x, "y": y})
    c = guardrails.check("poisson_regression", df, {"dv": "y", "predictor": "x"})
    assert "poisson.overdispersion" in codes(c)


# ── analyzer integration ────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client(tmp_path_factory):
    app = create_app(data_dir=str(tmp_path_factory.mktemp("guard")))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def test_analyze_attaches_cautions(client):
    rng = np.random.default_rng(0)
    rows = ["g,v"]
    for v in rng.normal(0, 1, 8):
        rows.append(f"a,{v:.4f}")
    for v in rng.normal(0, 8, 40):
        rows.append(f"b,{v:.4f}")
    csv = "\n".join(rows) + "\n"
    did = client.post("/api/datasets/import", files={"file": ("uv.csv", csv, "text/csv")}).json()["id"]

    res = client.post("/api/analyze", json={
        "test_id": "independent_ttest", "dataset_id": did,
        "params": {"dv": "v", "group": "g"},
    }).json()
    assert res.get("cautions"), res
    assert any(c["code"] == "ttest.unequal_variance" for c in res["cautions"])
    client.delete(f"/api/datasets/{did}")


# ── readiness ───────────────────────────────────────────────────────────────

def test_readiness_scan(tmp_path):
    mgr = DatasetManager(data_dir=str(tmp_path / "rd"))
    n = 30
    x = np.arange(n, dtype=float)
    df = pd.DataFrame({
        "x": x,
        "y": x * 2 + 1,  # collinear with x
        "z": [1.0] * 5 + [None] * (n - 5),  # 83% missing
    })
    did = mgr.register_dataframe(df, "rd_data")
    out = readiness.scan(mgr, did)
    assert out["rows"] == n
    found = {i["code"] for i in out["issues"]}
    assert "missing" in found
    assert "collinear" in found
    mgr.conn.close()


def test_readiness_endpoint(client):
    csv = "a,b\n1,2\n2,4\n3,6\n4,8\n5,10\n"
    did = client.post("/api/datasets/import", files={"file": ("rd.csv", csv, "text/csv")}).json()["id"]
    out = client.get(f"/api/datasets/{did}/readiness").json()
    assert out["dataset_id"] == did
    assert "issues" in out
    client.delete(f"/api/datasets/{did}")

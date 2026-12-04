"""The hash-chained audit trail (audit_trail.py)."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import audit_trail
from analyzer import analyze
from main import create_app


def test_runs_and_data_changes_are_chained_and_tampering_is_found(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        m = c.app.state.datasets
        ds = m.register_dataframe(pd.DataFrame({"x": [1.0, 2.0, 3.5, 4.0, 6.0]}), "d", {})
        analyze("one_sample_ttest", ds, {"dv": "x"}, m)
        r = c.get("/api/audit").json()
        actions = [e["action"] for e in r["entries"]]
        assert any(a.startswith("run:") for a in actions) and r["verification"]["intact"]
        assert c.post("/api/audit/sign", json={"ref": "e1", "signer": "Dr A. Reviewer",
                                               "meaning": "approved"}).status_code == 200
        assert c.post("/api/audit/sign", json={"ref": "e1", "signer": "x", "meaning": "liked"}).status_code == 400
        n = audit_trail.verify(m.conn)["entries"]
        m.conn.execute("UPDATE audit_log SET details = '{\"tampered\": true}' WHERE seq = 2")
        v = audit_trail.verify(m.conn)
        assert not v["intact"] and v["broken_at"] == 2 and n >= 3

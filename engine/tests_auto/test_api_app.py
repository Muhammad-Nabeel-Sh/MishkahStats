"""API-level smoke tests for the refactored FastAPI app (audit S4/S6).

Boots ``create_app`` via the ASGI transport and exercises representative
endpoints from every router, including the dataset lifecycle and an async job.
"""

import json

import pytest
from fastapi.testclient import TestClient

from main import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("api_data")
    app = create_app(data_dir=str(data_dir))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_dataset_roundtrip(client):
    csv = "species,score\na,1\na,2\nb,10\nb,11\nc,20\n"
    r = client.post(
        "/api/datasets/import",
        files={"file": ("sample.csv", csv, "text/csv")},
    )
    assert r.status_code == 200, r.text
    dataset_id = r.json()["id"]

    meta = client.get(f"/api/datasets/{dataset_id}/meta")
    assert meta.status_code == 200
    assert "species" in json.dumps(meta.json())

    # add a column, update variables, window, data, transform preview
    assert client.post(f"/api/datasets/{dataset_id}/add_column", json={"name": "flag", "dtype": "INTEGER"}).status_code == 200
    assert client.put(f"/api/datasets/{dataset_id}/variables", json={"variables": []}).status_code == 200
    win = client.get(f"/api/datasets/{dataset_id}/window")
    assert win.status_code == 200 and win.json()["total"] == 5
    preview = client.post(
        f"/api/datasets/{dataset_id}/transform/preview",
        json={"ops": [{"op": "filter", "column": "score", "operator": ">", "value": 1}]},
    )
    assert preview.status_code == 200

    # variable levels + cleanup
    levels = client.get(f"/api/datasets/{dataset_id}/levels", params={"column": "species"})
    assert levels.status_code == 200 and levels.json()["levels"] == ["a", "b", "c"]
    assert client.delete(f"/api/datasets/{dataset_id}").status_code == 200


def test_dataset_summary_labels_export(client):
    csv = "group,value\na,1\na,2\nb,10\n"
    imp = client.post(
        "/api/datasets/import", files={"file": ("summ.csv", csv, "text/csv")}
    )
    assert imp.status_code == 200, imp.text
    dataset_id = imp.json()["id"]

    summ = client.get(f"/api/datasets/{dataset_id}/summary")
    assert summ.status_code == 200, summ.text
    variables = summ.json()["variables"]
    by_name = {v["name"]: v for v in variables}
    assert {"group", "value"} <= set(by_name)
    assert by_name["value"]["distinct"] == 3
    assert by_name["value"]["null_pct"] == 0.0

    # friendly labels flow into the Arrow schema (read-only Data View)
    client.put(
        f"/api/datasets/{dataset_id}/variables",
        json={
            "variables": [
                {"name": "value", "label": "Value (units)", "measure": "scale"}
            ]
        },
    )
    import pyarrow as pa

    arc = client.get(
        f"/api/datasets/{dataset_id}/data", params={"labels": "true"}
    ).content
    schema = pa.ipc.open_stream(arc).schema
    assert "Value (units)" in schema.names
    assert "value" not in schema.names

    exp = client.get(f"/api/datasets/{dataset_id}/export")
    assert exp.status_code == 200
    assert exp.headers["content-type"].startswith("text/csv")
    assert "group,value" in exp.text

    assert client.delete(f"/api/datasets/{dataset_id}").status_code == 200


def test_dataset_search_count_and_state(client):
    csv = "g,v\na,1\nb,2\nc,10\na,3\n"
    imp = client.post(
        "/api/datasets/import", files={"file": ("sc.csv", csv, "text/csv")}
    )
    assert imp.status_code == 200, imp.text
    did = imp.json()["id"]

    assert client.get(f"/api/datasets/{did}/count").json() == {"total": 4, "matched": 4}
    assert client.get(
        f"/api/datasets/{did}/count", params={"search": "1"}
    ).json()["matched"] == 2

    import pyarrow as pa

    arc = client.get(
        f"/api/datasets/{did}/data", params={"search": "10"}
    ).content
    table = pa.ipc.open_stream(arc).read_all()
    assert table.num_rows == 1

    # persisted per-dataset view state
    assert client.get(
        f"/api/datasets/{did}/state", params={"key": "grid_view"}
    ).json()["value"] == ""
    put = client.put(
        f"/api/datasets/{did}/state",
        json={"key": "grid_view", "value": '{"pageSize":1000}'},
    )
    assert put.status_code == 200
    assert client.get(
        f"/api/datasets/{did}/state", params={"key": "grid_view"}
    ).json()["value"] == '{"pageSize":1000}'

    assert client.delete(f"/api/datasets/{did}").status_code == 200


def test_dataset_structural_ops_undo_redo(client):
    csv = "a,b\n1,x\n2,y\n3,z\n"
    imp = client.post(
        "/api/datasets/import", files={"file": ("struct.csv", csv, "text/csv")}
    )
    did = imp.json()["id"]

    # rename column
    r = client.post(
        f"/api/datasets/{did}/transform",
        json={"ops": [{"op": "rename_column", "column": "a", "to": "alpha"}]},
    )
    assert r.status_code == 200, r.text
    names = [v["name"] for v in r.json()["variables"]]
    assert "alpha" in names and "a" not in names

    # mark → insert rows → undo → redo
    assert client.post(f"/api/datasets/{did}/mark").status_code == 200
    assert client.post(
        f"/api/datasets/{did}/transform",
        json={"ops": [{"op": "insert_rows", "count": 2}]},
    ).status_code == 200
    assert client.get(f"/api/datasets/{did}/count").json()["total"] == 5
    assert client.get(f"/api/datasets/{did}/history").json()["undo"] == 1
    u = client.post(f"/api/datasets/{did}/undo")
    assert u.status_code == 200 and u.json()["n"] == 3
    assert client.get(f"/api/datasets/{did}/history").json()["redo"] == 1
    rd = client.post(f"/api/datasets/{did}/redo")
    assert rd.json()["n"] == 5

    # delete rows + add column
    assert client.post(
        f"/api/datasets/{did}/transform",
        json={"ops": [{"op": "delete_rows", "rowids": [0, 1]}]},
    ).status_code == 200
    assert client.get(f"/api/datasets/{did}/count").json()["total"] == 3
    client.post(
        f"/api/datasets/{did}/transform",
        json={"ops": [{"op": "add_column", "name": "c", "dtype": "DOUBLE"}]},
    )
    assert "c" in [v["name"] for v in client.get(f"/api/datasets/{did}/meta").json()["variables"]]

    assert client.delete(f"/api/datasets/{did}").status_code == 200


def test_update_cells_coercion_and_errors(client):
    csv = "n\n1\n2\n"
    imp = client.post(
        "/api/datasets/import", files={"file": ("coerce.csv", csv, "text/csv")}
    )
    did = imp.json()["id"]
    body = client.post(
        f"/api/datasets/{did}/cells",
        json={
            "edits": [
                {"row": 1, "values": {"0": "10"}},
                {"row": 2, "values": {"0": "abc"}},
            ],
            "offset": 0,
        },
    ).json()
    assert body["updated"] == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["column"] == "n"
    assert body["errors"][0]["row"] == 1
    client.delete(f"/api/datasets/{did}")


def test_unknown_dataset_is_404_via_handler(client):
    r = client.get("/api/datasets/nope/meta")
    assert r.status_code == 404


def test_registry_endpoints(client):
    assert client.get("/api/tests").status_code == 200
    grouped = client.get("/api/tests/grouped")
    assert grouped.status_code == 200
    assert client.get("/api/finder/catalog").status_code == 200
    assert client.post("/api/finder/match", json={}).status_code == 422
    m = client.post(
        "/api/finder/match",
        json={"objective": "Comparison", "groups": "2"},
    )
    assert m.status_code == 200 and "matches" in m.json()


def test_finder_recommends_r_backed_tests(client):
    cases = {
        "Causal Inference": "r_ps_match",
        "Multilevel / Longitudinal": "r_linear_mixed",
        "Missing Data": "r_missing_patterns",
        "Structure Discovery": "r_efa",
    }
    for objective, expected in cases.items():
        body = client.post("/api/finder/match", json={"objective": objective}).json()
        found = set(body.get("matches", []))
        cond = body.get("conditional")
        if cond:
            for opt in cond.get("options", []):
                found.update(opt.get("tests", []))
        assert expected in found, (objective, body)


def test_calculators_externality_convert(client):
    r = client.post(
        "/api/calculators/effect-size-convert",
        json={"conversion": "d_to_r", "params": {"d": 0.5}},
    )
    assert r.status_code == 200
    assert r.json()["label"] == "r"


def test_summary_compute_endpoint(client):
    r = client.post(
        "/api/summary/compute",
        json={"test_id": "one_sample_ttest", "params": {"xbar": 3.5, "mu0": 3.0, "s": 1.0, "n": 6}},
    )
    assert r.status_code == 200
    assert "error" not in r.json()


def test_summary_run_shapes(client):
    # The Analyze dialog's Summary tab drives these five engine test ids, which
    # now run through the ordinary engine test functions (synthetic dataset).
    cases = {
        "one_sample_ttest": {"xbar": 10, "s": 2, "n": 25, "mu0": 9},
        "one_sample_z_test": {"xbar": 10, "s": 2, "n": 25, "mu0": 9, "sigma": 2},
        "independent_ttest": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8},
        "welch_ttest": {"n1": 20, "mean1": 5, "s1": 1.5, "n2": 22, "mean2": 6, "s2": 1.8},
        "paired_ttest": {"mean_diff": 1, "sd_diff": 2, "n": 25},
    }
    for test_id, params in cases.items():
        r = client.post(
            "/api/summary/compute",
            json={"test_id": test_id, "params": params},
        )
        assert r.status_code == 200, test_id
        body = r.json()
        assert "error" not in body, (test_id, body)
        # Summary runs now return a normal Result (with engine steps), so the
        # frontend renders them exactly like a dataset run.
        assert body["dataset_id"] is None, test_id
        assert body["blocks"], test_id
        assert len(body["steps"]) > 0, test_id
        for i, s in enumerate(body["steps"], start=1):
            assert s["num"] == i, test_id
            assert s["title"], test_id


def test_graph_catalogs(client):
    assert client.get("/api/graph/explorer/catalog").status_code == 200
    assert client.get("/api/graph/builder/catalog").status_code == 200


def test_job_lifecycle(client):
    csv = "y\n1\n2\n3\n4\n5\n6\n"
    r = client.post(
        "/api/datasets/import",
        files={"file": ("tiny.csv", csv, "text/csv")},
    )
    dataset_id = r.json()["id"]
    try:
        jr = client.post(
            "/api/jobs",
            json={"test_id": "one_sample_ttest", "dataset_id": dataset_id, "params": {"mu": 3}},
        )
        assert jr.status_code == 200
        job_id = jr.json()["job_id"]
        status = client.get(f"/api/jobs/{job_id}")
        assert status.status_code == 200
        assert status.json()["status"] in ("running", "done", "error")
    finally:
        client.delete(f"/api/datasets/{dataset_id}")


def test_analyze_requires_ids(client):
    r = client.post("/api/analyze", json={"test_id": "", "dataset_id": ""})
    assert r.status_code == 400


def test_schema_rejects_wrong_types(client):
    r = client.post(
        "/api/datasets/merge",
        json={"left": 123, "right": "foo"},
    )
    assert r.status_code == 422

def test_graph_builder_preview_samples_and_render_uses_all_rows(client):
    rows = "\n".join(f"{i},{i % 7}" for i in range(500))
    r = client.post("/api/datasets/import", files={"file": ("g.csv", "x,y\n" + rows, "text/csv")})
    dataset_id = r.json()["id"]
    body = {"dataset_id": dataset_id, "chart_type": "Scatter Plot", "mapping": {"x": "x", "y": "y"}, "opts": {}}
    try:
        pv = client.post("/api/graph/builder/preview", json={**body, "max_rows": 100})
        assert pv.status_code == 200, pv.text
        assert pv.json()["sampled"] == {"shown": 100, "total": 500}
        full = client.post("/api/graph/builder/render", json=body)
        assert full.status_code == 200, full.text
        assert full.json().get("sampled") is None
        small = client.post("/api/graph/builder/preview", json={**body, "max_rows": 1000})
        assert small.json().get("sampled") is None
        bad = client.post("/api/graph/builder/render", json={**body, "mapping": {"x": "nope", "y": "y"}})
        assert bad.status_code == 400 and "Scatter Plot" in bad.json()["detail"]
    finally:
        client.delete(f"/api/datasets/{dataset_id}")

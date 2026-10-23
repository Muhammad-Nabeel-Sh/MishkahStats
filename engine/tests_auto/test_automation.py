"""Tests for automation: saved pipelines and the interval scheduler."""

import pytest
from fastapi.testclient import TestClient

from datasets import DatasetManager
from main import create_app
from scheduler import Scheduler


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("automation")
    app = create_app(data_dir=str(data_dir))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def _import(client, csv: str, name: str = "auto.csv") -> str:
    r = client.post("/api/datasets/import", files={"file": (name, csv, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


# ── pipelines ───────────────────────────────────────────────────────────────

def test_pipeline_crud_and_run(client):
    did = _import(client, "g,v\na,1\na,2\nb,5\nb,6\n", "pipe.csv")
    steps = [
        {"kind": "analysis", "test_id": "independent_ttest",
         "params": {"dv": "v", "group": "g"}, "title": "T-test"},
        {"kind": "script", "language": "python",
         "source": "table(data.describe().reset_index(), title='D')"},
    ]
    saved = client.post(
        "/api/pipelines", json={"name": "P1", "dataset_id": did, "steps": steps}
    ).json()
    pid = saved["id"]
    assert [s["test_id"] for s in saved["steps"] if s["kind"] == "analysis"] == ["independent_ttest"]

    listing = client.get("/api/pipelines").json()["pipelines"]
    assert any(p["id"] == pid and p["n_steps"] == 2 for p in listing)

    run = client.post(f"/api/pipelines/{pid}/run").json()
    assert run["summary"]["ok"] == 2, run
    assert run["summary"]["total"] == 2
    assert run["output_dataset_id"] is None  # no prep step → no clone

    adhoc = client.post(
        "/api/pipelines/run", json={"dataset_id": did, "steps": steps}
    ).json()
    assert adhoc["summary"]["ok"] == 2

    assert client.delete(f"/api/pipelines/{pid}").json()["deleted"] is True
    client.delete(f"/api/datasets/{did}")


def test_pipeline_prep_clones_source(client):
    did = _import(client, "g,v\na,1\na,2\nb,5\nb,6\nc,9\n", "prep.csv")
    steps = [{"kind": "prep", "test_id": "prep_filter",
              "params": {"expr": "v > 2"}, "title": "filter"}]
    run = client.post(
        "/api/pipelines/run", json={"dataset_id": did, "steps": steps}
    ).json()
    assert run["summary"]["ok"] == 1, run
    out = run["output_dataset_id"]
    assert out and out != did
    # The source is untouched; the clone holds the filtered rows.
    assert client.get(f"/api/datasets/{did}/count").json()["total"] == 5
    assert client.get(f"/api/datasets/{out}/count").json()["total"] == 3
    client.delete(f"/api/datasets/{out}")
    client.delete(f"/api/datasets/{did}")


def test_pipeline_run_requires_steps(client):
    assert client.post("/api/pipelines/run", json={"steps": []}).status_code == 400


def test_pipeline_accepts_variable_labels(client):
    # clinical_example's columns are `sex`/`exposure`; their labels are
    # "Sex"/"Exposure Status". Labels should resolve to the columns.
    run = client.post("/api/pipelines/run", json={
        "dataset_id": "clinical_example",
        "steps": [{
            "kind": "analysis", "test_id": "chi_square_independence",
            "params": {"col1": "Sex", "col2": "Exposure Status"},
        }],
    }).json()
    assert run["summary"]["ok"] == 1, run["results"][0].get("error")


def test_pipeline_presets_run(client):
    from pipeline_examples import PIPELINE_EXAMPLES

    listing = client.get("/api/pipelines/examples").json()["examples"]
    assert len(listing) >= 10
    assert [e["id"] for e in listing] == [e["id"] for e in PIPELINE_EXAMPLES]

    for preset in PIPELINE_EXAMPLES:
        run = client.post("/api/pipelines/run", json={
            "name": preset["title"],
            "dataset_id": preset["dataset"],
            "steps": preset["steps"],
        }).json()
        assert run["summary"]["failed"] == 0, (
            preset["id"], run["summary"],
            [r.get("error") for r in run["results"]],
        )
        if run.get("output_dataset_id"):
            client.delete(f"/api/datasets/{run['output_dataset_id']}")


# ── schedules ───────────────────────────────────────────────────────────────

def test_schedule_crud_and_run(client):
    did = _import(client, "v\n1\n2\n3\n", "sched.csv")
    pipe = client.post(
        "/api/pipelines",
        json={"name": "SP", "dataset_id": did, "steps": [
            {"kind": "script", "language": "python", "source": "table(data.head())"}
        ]},
    ).json()

    sched = client.post("/api/schedules", json={
        "name": "S", "kind": "pipeline", "ref_id": pipe["id"],
        "interval_minutes": 60, "enabled": True,
    }).json()
    assert sched["enabled"] is True

    run = client.post(f"/api/schedules/{sched['id']}/run").json()
    assert run["status"] == "done", run
    assert run["schedule"]["last_run_ts"]

    # The last run's output is persisted and retrievable.
    stored = client.get(f"/api/schedules/{sched['id']}/result").json()
    assert stored["result"] is not None
    assert stored["result"]["summary"]["ok"] == 1

    # disable via PUT
    upd = client.put(f"/api/schedules/{sched['id']}", json={
        "name": "S", "kind": "pipeline", "ref_id": pipe["id"],
        "interval_minutes": 120, "enabled": False,
    }).json()
    assert upd["enabled"] is False and upd["interval_minutes"] == 120

    # inline recipe schedule
    sched2 = client.post("/api/schedules", json={
        "name": "R", "kind": "recipe",
        "payload": {"kind": "script", "language": "python", "dataset_id": did,
                    "source": "info('hi')"},
        "interval_minutes": 5,
    }).json()
    run2 = client.post(f"/api/schedules/{sched2['id']}/run").json()
    assert run2["status"] == "done", run2

    client.delete(f"/api/schedules/{sched['id']}")
    client.delete(f"/api/schedules/{sched2['id']}")
    client.delete(f"/api/pipelines/{pipe['id']}")
    client.delete(f"/api/datasets/{did}")


def test_scheduler_tick_runs_due_schedules(tmp_path):
    manager = DatasetManager(data_dir=str(tmp_path / "sdata"))
    sched = manager.save_schedule(
        None, name="tick", kind="recipe",
        payload={"kind": "script", "language": "python", "source": "info('x')"},
        interval_minutes=60,
    )
    scheduler = Scheduler(manager, tick_seconds=9999)

    ran = scheduler.tick()
    assert sched["id"] in ran
    assert manager.get_schedule(sched["id"])["last_run_ts"] is not None
    # Not due again immediately.
    assert scheduler.tick() == []
    manager.conn.close()

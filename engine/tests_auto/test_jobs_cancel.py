"""Concurrent analyses, the job queue and cancellation.

Covers concurrency.ReadWriteLock, analyzer.analyze (analyses concurrent,
data-preparation steps exclusive), job_queue.JobManager (queueing, cancel of
queued / running jobs) and the R bridge (cancel kills the R computation and
never falls back to Python).
"""

import threading
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import analyzer
import cancellation
import job_queue
import r_bridge
import r_migration
from concurrency import ReadWriteLock
from datasets import DatasetManager
from main import create_app
from results import result, text

R_OK = r_bridge.r_available()


def _wait(predicate, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def _ok(test_id="fake"):
    return result(test_id, "Fake", [text("ok")])


def _entry(run, kind="dataset"):
    return {"name": "Fake", "category": "Test", "group": "Test", "kind": kind,
            "spec": {"roles": [], "levels": [], "options": []}, "run": run}


@pytest.fixture()
def store(tmp_path):
    m = DatasetManager(data_dir=str(tmp_path))
    m._register_df(pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0]}), "d")
    yield m
    m.conn.close()


@pytest.fixture()
def mgr():
    manager = job_queue.JobManager(workers=1)
    yield manager
    manager.shutdown()


# ── read-write lock ─────────────────────────────────────────────────────────

def test_readers_share_the_lock():
    lock, errors = ReadWriteLock(), []
    barrier = threading.Barrier(2, timeout=5)

    def reader():
        try:
            with lock.read():
                barrier.wait()  # both readers inside at the same time
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=reader) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert not errors


def test_writer_waits_for_readers_and_blocks_new_ones():
    lock, events = ReadWriteLock(), []
    inside, release = threading.Event(), threading.Event()

    def long_reader():
        with lock.read():
            inside.set()
            release.wait(5)
            events.append("reader 1 done")

    def writer():
        with lock.write():
            events.append("writer")

    def late_reader():
        with lock.read():
            events.append("reader 2")

    first = threading.Thread(target=long_reader)
    first.start()
    assert inside.wait(5)
    w = threading.Thread(target=writer)
    w.start()
    assert _wait(lambda: lock._writers_waiting == 1)
    late = threading.Thread(target=late_reader)
    late.start()
    time.sleep(0.2)
    assert events == []  # the writer waits; the new reader queues behind it
    release.set()
    for t in (first, w, late):
        t.join(10)
    assert events == ["reader 1 done", "writer", "reader 2"]


# ── analyses run concurrently; preparation steps run alone ──────────────────

def test_two_analyses_run_at_the_same_time(monkeypatch, store):
    # Under the old global analysis lock this deadlocks until the barrier
    # times out: both runs must be inside their computation at once.
    barrier = threading.Barrier(2, timeout=5)

    def run(df, dataset_id=None, **params):
        barrier.wait()
        return _ok()

    monkeypatch.setitem(analyzer.TEST_REGISTRY, "fake_concurrent", _entry(run))
    results = []

    def go(tag):
        results.append(analyzer.analyze("fake_concurrent", "d", {"tag": tag}, store))

    threads = [threading.Thread(target=go, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(15)
    assert len(results) == 2
    assert all(r["blocks"][0]["type"] == "text" for r in results), results


def test_preparation_step_waits_for_running_analyses(monkeypatch, store):
    state = {"running": 0, "seen_by_prep": None}
    lock = threading.Lock()

    def slow(df, dataset_id=None, **params):
        with lock:
            state["running"] += 1
        time.sleep(0.4)
        with lock:
            state["running"] -= 1
        return _ok()

    def prep(df, dataset_id=None, manager=None, **params):
        with lock:
            state["seen_by_prep"] = state["running"]
        return _ok("fake_prep")

    monkeypatch.setitem(analyzer.TEST_REGISTRY, "fake_slow", _entry(slow))
    monkeypatch.setitem(analyzer.TEST_REGISTRY, "fake_prep", _entry(prep, kind="prep"))
    analyses = [threading.Thread(target=analyzer.analyze, args=("fake_slow", "d", {"t": i}, store))
                for i in range(2)]
    for t in analyses:
        t.start()
    assert _wait(lambda: state["running"] == 2)
    p = threading.Thread(target=analyzer.analyze, args=("fake_prep", "d", {}, store))
    p.start()
    for t in (*analyses, p):
        t.join(15)
    assert state["seen_by_prep"] == 0  # it ran only after both analyses finished


# ── job queue ───────────────────────────────────────────────────────────────

def test_busy_queue_waits_and_a_queued_job_can_be_cancelled(mgr):
    release, ran = threading.Event(), []
    first = mgr.submit(lambda: (release.wait(5), {"n": 1})[1], {})
    second = mgr.submit(lambda: ran.append("second") or {"n": 2}, {})
    third = mgr.submit(lambda: {"n": 3}, {})
    assert _wait(lambda: mgr.get(first)["status"] == "running")
    assert mgr.get(second)["status"] == "queued"  # waits, is not rejected
    assert mgr.cancel(second)["status"] == "cancelled"
    assert [j["job_id"] for j in mgr.active()] == [first, third]
    release.set()
    assert _wait(lambda: mgr.get(third)["status"] == "done")
    assert mgr.get(first)["result"] == {"n": 1}
    assert ran == []  # the cancelled job never ran


def test_cancel_stops_a_python_loop_at_its_check_point(mgr):
    def spin():
        for _ in cancellation.checked(iter(int, 1)):  # endless
            time.sleep(0.001)

    job = mgr.submit(spin, {})
    assert _wait(lambda: mgr.get(job)["status"] == "running")
    assert mgr.cancel(job)["status"] == "cancelling"
    assert _wait(lambda: mgr.get(job)["status"] == "cancelled", 5)


def test_cancelled_analysis_is_discarded_not_reported(monkeypatch, store, mgr):
    started, proceed = threading.Event(), threading.Event()

    def run(df, dataset_id=None, **params):  # no check points: cannot be interrupted
        started.set()
        proceed.wait(5)
        return _ok()

    monkeypatch.setitem(analyzer.TEST_REGISTRY, "fake_uninterruptible", _entry(run))
    job = mgr.submit(lambda: analyzer.analyze("fake_uninterruptible", "d", {}, store), {})
    assert started.wait(5)
    mgr.cancel(job)
    proceed.set()
    assert _wait(lambda: mgr.get(job)["status"] == "cancelled", 5)
    assert mgr.get(job)["result"] is None
    assert not any(r["ref"] == "fake_uninterruptible" for r in store.list_runs())


def test_started_preparation_step_completes_despite_cancel(monkeypatch, store, mgr):
    started, proceed = threading.Event(), threading.Event()

    def prep(df, dataset_id=None, manager=None, **params):
        started.set()
        proceed.wait(5)
        cancellation.check()  # shielded: a dataset change is never interrupted
        return _ok("fake_prep_shielded")

    monkeypatch.setitem(analyzer.TEST_REGISTRY, "fake_prep_shielded", _entry(prep, kind="prep"))
    job = mgr.submit(lambda: analyzer.analyze("fake_prep_shielded", "d", {}, store), {})
    assert started.wait(5)
    assert mgr.cancel(job)["status"] == "cancelling"
    proceed.set()
    assert _wait(lambda: mgr.get(job)["status"] == "done", 5)
    assert mgr.get(job)["result"]["test_id"] == "fake_prep_shielded"


# ── R: cancel kills the computation and never falls back ────────────────────

@pytest.mark.skipif(not R_OK, reason="R runtime not available")
def test_cancel_kills_the_running_r_computation(mgr):
    job = mgr.submit(lambda: r_bridge.run_r("sleep", {"seconds": 30}, timeout=60), {})
    assert _wait(lambda: mgr.get(job)["status"] == "running")
    time.sleep(2.0)  # R is now inside the 30 s sleep
    started = time.time()
    mgr.cancel(job)
    assert _wait(lambda: mgr.get(job)["status"] == "cancelled", 10)
    assert time.time() - started < 5  # stopped, not waited out
    assert r_bridge.run_r("ping", {})["pong"] is True  # the pool recovers


@pytest.mark.skipif(not R_OK, reason="R runtime not available")
def test_cancelled_r_call_does_not_fall_back_to_python(monkeypatch, mgr):
    monkeypatch.setattr(r_migration, "_AVAILABLE", True)
    python_ran = []

    def py_run(df, dataset_id=None, **params):
        python_ran.append(True)
        return _ok()

    def r_run(df, dataset_id=None, **params):
        return r_bridge.run_r("sleep", {"seconds": 30}, timeout=60)

    wrapped = r_migration._wrap(py_run, r_run)
    job = mgr.submit(lambda: wrapped(pd.DataFrame()), {})
    assert _wait(lambda: mgr.get(job)["status"] == "running")
    time.sleep(2.0)
    mgr.cancel(job)
    assert _wait(lambda: mgr.get(job)["status"] == "cancelled", 10)
    assert python_ran == []


# ── HTTP API ────────────────────────────────────────────────────────────────

def test_job_endpoints(tmp_path):
    with TestClient(create_app(data_dir=str(tmp_path)), base_url="http://127.0.0.1") as c:
        r = c.post("/api/jobs", json={"test_id": "one_sample_ttest", "dataset_id": "mtcars",
                                      "params": {"dv": "mpg", "mu": 20}})
        assert r.status_code == 200, r.text
        job_id = r.json()["job_id"]
        assert _wait(lambda: c.get(f"/api/jobs/{job_id}").json()["status"] == "done", 120)
        job = c.get(f"/api/jobs/{job_id}").json()
        assert job["result"]["test_id"] == "one_sample_ttest"
        assert c.get("/api/jobs").json() == {"jobs": []}
        assert c.post(f"/api/jobs/{job_id}/cancel").json()["status"] == "done"  # too late
        assert c.post("/api/jobs/nope/cancel").status_code == 404
        assert c.get("/api/jobs/nope").status_code == 404

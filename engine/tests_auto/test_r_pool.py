"""Persistent R worker pool (r_bridge._RPool / r_scripts/worker.R)."""

import queue
import time

import pytest

import r_bridge

pytestmark = pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")


@pytest.fixture()
def pool():
    p = r_bridge._RPool(1)
    yield p
    p.shutdown()


def test_worker_is_reused_and_fast(pool):
    pool.run("ping", {}, 60)  # start-up + one-time package scan
    worker = pool._idle.queue[-1]
    start = time.perf_counter()
    for _ in range(5):
        assert pool.run("ping", {}, 30)["result"]["pong"] is True
    elapsed = (time.perf_counter() - start) / 5
    assert pool._idle.queue[-1] is worker and worker.served == 6
    assert elapsed < 0.5, f"warm request took {elapsed:.3f}s"


def test_r_error_is_reported_and_worker_survives(pool):
    with pytest.raises(r_bridge.RComputationError):
        r_bridge._check_envelope(pool.run("ttest_independent", {"data": {"dv": [], "group": []}}, 30), "ttest_independent")
    assert pool.run("ping", {}, 30)["ok"]
    assert pool._count == 1


def test_dead_worker_is_replaced(pool):
    pool.run("ping", {}, 60)
    worker = pool._idle.queue[-1]
    r_bridge._kill(worker.proc)
    worker.proc.wait(timeout=10)
    # The request on the dead worker falls back to a one-shot process and the
    # dead worker is dropped from the pool.
    assert pool.run("ping", {}, 60)["ok"]
    assert worker not in pool._all


def test_timeout_kills_worker(pool, monkeypatch):
    pool.run("ping", {}, 60)
    worker = pool._idle.queue[-1]
    class Silent(queue.Queue):  # the worker's reply never arrives
        def put(self, item, *a, **k):
            pass

    monkeypatch.setattr(worker, "_replies", Silent())
    with pytest.raises(r_bridge.RComputationError, match="timed out"):
        pool.run("ping", {}, 0.2)
    assert not worker.alive()
    assert pool._count == 0


def test_run_r_uses_pool_and_matches_one_shot():
    one_shot = r_bridge._check_envelope(r_bridge._run_once("version", {}, 60), "version")
    assert r_bridge.run_r("version", {}) == one_shot["result"]

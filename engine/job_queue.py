"""Background analysis jobs: a bounded queue with cancellation.

Jobs run on a fixed pool of worker threads. When every worker is busy a job
waits in the queue ("queued") instead of being rejected, and analyses run
concurrently (see analyzer.analyze for the dataset locking).

Each job carries a ``cancellation.CancelToken``. Cancelling

* a queued job removes it before it starts;
* a running R-backed job kills the R process computing for it;
* a running Python job stops at its next check point, or finishes and has its
  result discarded.

A queued job becomes ``cancelled`` at once; a running one shows
``cancelling`` until it actually stops (``cancelled``) or, for work that is
never interrupted half-way such as a data-preparation step, completes
(``done``). Finished job records expire after a TTL.
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

import cancellation
from results import _sanitize_nan

JOB_TTL_SECONDS = 600
MAX_FINISHED_JOBS = 200
WORKERS = int(os.environ.get("STATISTICS_JOB_WORKERS") or min(4, os.cpu_count() or 1))

QUEUED, RUNNING, DONE, ERROR, CANCELLED = "queued", "running", "done", "error", "cancelled"
CANCELLING = "cancelling"  # cancel requested while running; outcome still pending
_FINISHED = {DONE, ERROR, CANCELLED}
_ACTIVE = {QUEUED, RUNNING, CANCELLING}


class _Job:
    def __init__(self, kind: str, spec: dict[str, Any]):
        self.id = str(uuid.uuid4())
        self.kind = kind
        self.spec = spec
        self.status = QUEUED
        self.result: Any = None
        self.error: str | None = None
        self.created_at = time.time()
        self.started_at: float | None = None
        self.finished_at: float | None = None
        self.token = cancellation.CancelToken()

    def public(self) -> dict[str, Any]:
        return {
            "job_id": self.id,
            "status": self.status,
            "test_id": self.spec.get("test_id"),
            "dataset_id": self.spec.get("dataset_id"),
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


class JobManager:
    def __init__(self, workers: int = WORKERS):
        self._executor = ThreadPoolExecutor(max_workers=max(1, workers),
                                            thread_name_prefix="analysis-job")
        self._jobs: dict[str, _Job] = {}
        self._lock = threading.Lock()

    def submit(self, fn: Callable[[], Any], spec: dict[str, Any], kind: str = "analysis") -> str:
        job = _Job(kind, spec)
        with self._lock:
            self._purge()
            self._jobs[job.id] = job
        self._executor.submit(self._run, job, fn)
        return job.id

    def _run(self, job: _Job, fn: Callable[[], Any]) -> None:
        with self._lock:
            if job.status == CANCELLED:  # cancelled while queued
                return
            job.status = RUNNING
            job.started_at = time.time()
        status, result, error = DONE, None, None
        try:
            with cancellation.bound(job.token):
                result = _sanitize_nan(fn())
        except cancellation.JobCancelled:
            status = CANCELLED
        except Exception as exc:  # noqa: BLE001 — surface analysis failures to the client
            status, error = ERROR, str(exc)
        # The outcome decides the final status: work that stopped is
        # "cancelled"; work that completed despite a cancel request (e.g. a
        # data-preparation step, which is never interrupted half-way) is "done".
        with self._lock:
            job.status, job.result, job.error = status, result, error
            job.finished_at = time.time()

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            self._purge()
            job = self._jobs.get(job_id)
            return job.public() if job else None

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            if job.status in _FINISHED:
                return job.public()
            if job.status == QUEUED:  # never starts
                job.status = CANCELLED
                job.finished_at = time.time()
            else:
                job.status = CANCELLING
        job.token.cancel()  # outside the lock: may kill an R process
        return self.get(job_id)

    def active(self) -> list[dict[str, Any]]:
        """Queued and running jobs, oldest first (without results)."""
        with self._lock:
            jobs = [j for j in self._jobs.values() if j.status in _ACTIVE]
            jobs.sort(key=lambda j: j.created_at)
            return [{**j.public(), "result": None} for j in jobs]

    def _purge(self) -> None:
        now = time.time()
        finished = [j for j in self._jobs.values() if j.status in _FINISHED]
        for job in finished:
            if now - (job.finished_at or job.created_at) > JOB_TTL_SECONDS:
                self._jobs.pop(job.id, None)
        finished = sorted((j for j in self._jobs.values() if j.status in _FINISHED),
                          key=lambda j: j.created_at)
        for job in finished[:max(0, len(finished) - MAX_FINISHED_JOBS)]:
            self._jobs.pop(job.id, None)

    def shutdown(self) -> None:
        with self._lock:
            jobs = list(self._jobs.values())
        for job in jobs:
            if job.status not in _FINISHED:
                job.token.cancel()
        self._executor.shutdown(wait=False, cancel_futures=True)


_MANAGER: JobManager | None = None
_MANAGER_LOCK = threading.Lock()


def manager() -> JobManager:
    global _MANAGER
    with _MANAGER_LOCK:
        if _MANAGER is None:
            _MANAGER = JobManager()
        return _MANAGER


def shutdown() -> None:
    global _MANAGER
    with _MANAGER_LOCK:
        mgr, _MANAGER = _MANAGER, None
    if mgr is not None:
        mgr.shutdown()

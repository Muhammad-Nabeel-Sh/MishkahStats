"""Jobs + analysis endpoints (audit S4/S6).

Analysis jobs run as FastAPI background tasks (not a hand-rolled thread pool).
Concurrency is bounded to two in-flight analyses via a semaphore, and job
records expire after a TTL so the in-memory store cannot grow unboundedly.
"""

import threading
import time
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from analyzer import analyze
from datasets import DatasetManager
from routers.deps import get_datasets
from results import _sanitize_nan
from schemas import AnalyzeSpec

router = APIRouter()

_JOB_TTL_SECONDS = 600
_MAX_JOBS = 200
_MAX_IN_FLIGHT = 2

_JOBS: dict[str, dict] = {}
_slots = threading.Semaphore(_MAX_IN_FLIGHT)


def _purge(now: float | None = None) -> None:
    """Drop expired / over-capacity job records (best-effort, lock-free)."""
    now = now or time.time()
    for job_id in [
        j
        for j, r in _JOBS.items()
        if r["status"] != "running" and now - r["created_at"] > _JOB_TTL_SECONDS
    ]:
        _JOBS.pop(job_id, None)
    if len(_JOBS) > _MAX_JOBS:
        finished = sorted(
            (j for j, r in _JOBS.items() if r["status"] != "running"),
            key=lambda j: _JOBS[j]["created_at"],
        )
        for job_id in finished[: len(_JOBS) - _MAX_JOBS]:
            _JOBS.pop(job_id, None)


def _run_job(job_id: str, spec: dict, datasets: DatasetManager) -> None:
    """Run one analysis, guarded so at most ``_MAX_IN_FLIGHT`` run at once."""
    if not _slots.acquire(blocking=False):
        _JOBS[job_id] = {
            "status": "error",
            "result": None,
            "error": "server busy — analysis queue full",
            "created_at": _JOBS.get(job_id, {}).get("created_at", time.time()),
        }
        return
    try:
        try:
            result = analyze(
                spec.get("test_id"),
                spec.get("dataset_id"),
                spec.get("params") or {},
                datasets,
            )
            _JOBS[job_id] = {
                "status": "done",
                "result": _sanitize_nan(result),
                "error": None,
                "created_at": _JOBS[job_id]["created_at"],
            }
        except Exception as exc:  # noqa: BLE001 — surface analysis failures to the client
            _JOBS[job_id] = {
                "status": "error",
                "result": None,
                "error": str(exc),
                "created_at": _JOBS[job_id]["created_at"],
            }
    finally:
        _slots.release()


def _enqueue(spec: AnalyzeSpec, datasets: DatasetManager) -> dict:
    job_id = str(uuid.uuid4())
    _JOBS[job_id] = {
        "status": "running",
        "result": None,
        "error": None,
        "created_at": time.time(),
    }
    payload = spec.model_dump(by_alias=True)
    # The client's ``async`` flag no longer changes anything: analysis is
    # always backgrounded and polled via GET /api/jobs/{id}.
    return job_id, payload


@router.get("/api/jobs/{job_id}")
def jobs_get(job_id: str):
    _purge()
    job = _JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown job")
    if job.get("result"):
        job = {**job, "result": _sanitize_nan(job["result"])}
    return job


@router.post("/api/jobs")
def jobs_create(
    spec: AnalyzeSpec,
    background_tasks: BackgroundTasks,
    datasets: DatasetManager = Depends(get_datasets),
):
    if not spec.test_id or not spec.dataset_id:
        raise HTTPException(status_code=400, detail="test_id and dataset_id are required")
    job_id, payload = _enqueue(spec, datasets)
    background_tasks.add_task(_run_job, job_id, payload, datasets)
    return {"job_id": job_id}


@router.post("/api/analyze")
def analyze_endpoint(
    spec: AnalyzeSpec,
    background_tasks: BackgroundTasks,
    datasets: DatasetManager = Depends(get_datasets),
):
    if not spec.test_id or not spec.dataset_id:
        raise HTTPException(status_code=400, detail="test_id and dataset_id are required")
    if spec.async_:
        job_id, payload = _enqueue(spec, datasets)
        background_tasks.add_task(_run_job, job_id, payload, datasets)
        return {"job_id": job_id}
    return _sanitize_nan(analyze(spec.test_id, spec.dataset_id, spec.params or {}, datasets))
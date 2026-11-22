"""Jobs + analysis endpoints.

Analyses submitted as jobs run on the engine's job queue (``job_queue.py``): a
fixed pool of workers, jobs wait their turn instead of being rejected when it
is busy, and any queued or running job can be cancelled.
"""

from fastapi import APIRouter, Depends, HTTPException

import job_queue
from analyzer import analyze
from datasets import DatasetManager
from routers.deps import get_datasets
from results import _sanitize_nan
from schemas import AnalyzeSpec

router = APIRouter()


def _submit(spec: AnalyzeSpec, datasets: DatasetManager) -> dict:
    payload = spec.model_dump(by_alias=True)
    test_id, dataset_id = payload.get("test_id"), payload.get("dataset_id")
    params = payload.get("params") or {}
    job_id = job_queue.manager().submit(
        lambda: analyze(test_id, dataset_id, params, datasets),
        {"test_id": test_id, "dataset_id": dataset_id},
    )
    return {"job_id": job_id}


@router.get("/api/jobs")
def jobs_active():
    """Queued and running jobs, oldest first."""
    return {"jobs": job_queue.manager().active()}


@router.get("/api/jobs/{job_id}")
def jobs_get(job_id: str):
    job = job_queue.manager().get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown job")
    return job


@router.post("/api/jobs/{job_id}/cancel")
def jobs_cancel(job_id: str):
    job = job_queue.manager().cancel(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown job")
    return job


@router.post("/api/jobs")
def jobs_create(spec: AnalyzeSpec, datasets: DatasetManager = Depends(get_datasets)):
    if not spec.test_id or not spec.dataset_id:
        raise HTTPException(status_code=400, detail="test_id and dataset_id are required")
    return _submit(spec, datasets)


@router.post("/api/analyze")
def analyze_endpoint(spec: AnalyzeSpec, datasets: DatasetManager = Depends(get_datasets)):
    if not spec.test_id or not spec.dataset_id:
        raise HTTPException(status_code=400, detail="test_id and dataset_id are required")
    if spec.async_:
        return _submit(spec, datasets)
    return _sanitize_nan(analyze(spec.test_id, spec.dataset_id, spec.params or {}, datasets))


@router.post("/api/analyze/code")
def analyze_code(spec: AnalyzeSpec, datasets: DatasetManager = Depends(get_datasets)):
    """Code that reproduces an analysis outside the app (see syntax_export.py)."""
    import case_state
    import syntax_export
    from analyzer import TEST_REGISTRY

    if not spec.test_id:
        raise HTTPException(status_code=400, detail="test_id is required")
    state = case_state.read(datasets, spec.dataset_id) if spec.dataset_id else None
    try:
        return syntax_export.export(spec.test_id, spec.params or {}, TEST_REGISTRY, state=state)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

"""Automation endpoints: saved pipelines + interval schedules.

Pipelines are ordered step lists (prep / analysis / script) run over a dataset;
schedules run a pipeline or an inline recipe/batch on an interval (see
``engine/scheduler.py``). Both reuse the recipe/pipeline runners so results match
the interactive experience exactly.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

import pipelines
from concurrency import SLOTS
from routers.deps import get_datasets
from schemas import PipelineRequest, ScheduleRequest

router = APIRouter()


# ── pipelines ───────────────────────────────────────────────────────────────

@router.get("/api/pipelines")
def pipelines_list(datasets=Depends(get_datasets)):
    return {"pipelines": datasets.list_pipelines()}


@router.get("/api/pipelines/examples")
def pipelines_examples():
    """Bundled preset pipelines (the Pipelines gallery)."""
    from pipeline_examples import PIPELINE_EXAMPLES

    return {"examples": PIPELINE_EXAMPLES}


@router.post("/api/pipelines")
def pipelines_save(req: PipelineRequest, datasets=Depends(get_datasets)):
    return datasets.save_pipeline(req.id, req.name, req.dataset_id, req.steps)


@router.get("/api/pipelines/{pipeline_id}")
def pipelines_get(pipeline_id: str, datasets=Depends(get_datasets)):
    pipe = datasets.get_pipeline(pipeline_id)
    if pipe is None:
        raise HTTPException(status_code=404, detail="Unknown pipeline")
    return pipe


@router.delete("/api/pipelines/{pipeline_id}")
def pipelines_delete(pipeline_id: str, datasets=Depends(get_datasets)):
    return {"deleted": datasets.delete_pipeline(pipeline_id)}


def _run_pipeline(pipeline: dict, datasets) -> dict:
    if not SLOTS.acquire(timeout=1):
        raise HTTPException(status_code=429, detail="server busy — try again shortly")
    try:
        return pipelines.run_pipeline(pipeline, datasets)
    finally:
        SLOTS.release()


@router.post("/api/pipelines/{pipeline_id}/run")
def pipelines_run(pipeline_id: str, datasets=Depends(get_datasets)):
    pipe = datasets.get_pipeline(pipeline_id)
    if pipe is None:
        raise HTTPException(status_code=404, detail="Unknown pipeline")
    return _run_pipeline(pipe, datasets)


@router.post("/api/pipelines/run")
def pipelines_run_adhoc(req: PipelineRequest, datasets=Depends(get_datasets)):
    """Run a pipeline that has not been saved (the builder's 'Run' button)."""
    if not req.steps:
        raise HTTPException(status_code=400, detail="steps is required")
    return _run_pipeline(
        {"name": req.name, "dataset_id": req.dataset_id, "steps": req.steps},
        datasets,
    )


# ── schedules ───────────────────────────────────────────────────────────────

@router.get("/api/schedules")
def schedules_list(datasets=Depends(get_datasets)):
    return {"schedules": datasets.list_schedules()}


@router.post("/api/schedules")
def schedules_create(req: ScheduleRequest, datasets=Depends(get_datasets)):
    return datasets.save_schedule(
        req.id, name=req.name, kind=req.kind, ref_id=req.ref_id,
        payload=req.payload, interval_minutes=req.interval_minutes, enabled=req.enabled,
    )


@router.put("/api/schedules/{schedule_id}")
def schedules_update(
    schedule_id: str, req: ScheduleRequest, datasets=Depends(get_datasets)
):
    if datasets.get_schedule(schedule_id) is None:
        raise HTTPException(status_code=404, detail="Unknown schedule")
    return datasets.save_schedule(
        schedule_id, name=req.name, kind=req.kind, ref_id=req.ref_id,
        payload=req.payload, interval_minutes=req.interval_minutes, enabled=req.enabled,
    )


@router.delete("/api/schedules/{schedule_id}")
def schedules_delete(schedule_id: str, datasets=Depends(get_datasets)):
    return {"deleted": datasets.delete_schedule(schedule_id)}


@router.get("/api/schedules/{schedule_id}/result")
def schedules_result(schedule_id: str, datasets=Depends(get_datasets)):
    """The stored output of a schedule's most recent run."""
    sched = datasets.get_schedule(schedule_id)
    if sched is None:
        raise HTTPException(status_code=404, detail="Unknown schedule")
    return {
        "result": datasets.get_schedule_result(schedule_id),
        "last_run_ts": sched.get("last_run_ts"),
        "last_status": sched.get("last_status"),
    }


@router.post("/api/schedules/{schedule_id}/run")
def schedules_run(schedule_id: str, request: Request, datasets=Depends(get_datasets)):
    sched = datasets.get_schedule(schedule_id)
    if sched is None:
        raise HTTPException(status_code=404, detail="Unknown schedule")
    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler is not None:
        return {"status": scheduler.run_schedule(sched), "schedule": datasets.get_schedule(schedule_id)}
    # Fallback (scheduler not wired): run inline.
    if not SLOTS.acquire(timeout=1):
        raise HTTPException(status_code=429, detail="server busy — try again shortly")
    try:
        payload = pipelines.run_pipeline(
            datasets.get_pipeline(sched["ref_id"]) or {}, datasets
        ) if sched["kind"] == "pipeline" else None
    finally:
        SLOTS.release()
    datasets.mark_schedule_run(schedule_id, "done")
    return {"status": "done", "payload": payload}
